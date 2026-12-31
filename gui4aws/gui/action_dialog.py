"""ActionDialog: single popup covering form, live scripts, and result output."""

from __future__ import annotations

import json
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from gui4aws.gui.action_form import ActionForm
from gui4aws.gui.json_viewer_dialog import JsonViewerDialog
from gui4aws.gui.review_dialog import (
    confirmation_text_for,
    needs_review,
    needs_typed_confirmation,
    warning_banner,
)
from gui4aws.models import ActionDefinition

__all__ = ["ActionDialog"]


def size_and_center(win: tk.Toplevel) -> None:
    """Size the dialog to 80% of its parent root window and center it on screen."""
    win.update_idletasks()
    root = win.winfo_toplevel() if win.master is None else win.master.winfo_toplevel()
    rw = root.winfo_width()
    rh = root.winfo_height()
    if rw < 100:
        rw = win.winfo_screenwidth()
    if rh < 100:
        rh = win.winfo_screenheight()
    w = int(rw * 0.80)
    h = int(rh * 0.80)
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    x = max(0, (sw - w) // 2)
    y = max(0, (sh - h) // 2)
    win.geometry(f"{w}x{h}+{x}+{y}")


class ActionDialog(tk.Toplevel):
    """Configure an operation, review writes and view the result in one window."""

    def __init__(
        self,
        parent: tk.Misc,
        action: ActionDefinition,
        *,
        prefill: dict[str, str] | None = None,
        destination: str = "",
        operation_label: str = "",
        on_run: Callable[[ActionDefinition, dict[str, str]], None] | None = None,
        on_generate_scripts: Callable[[ActionDefinition, dict[str, str]], tuple[str, str]] | None = None,
    ) -> None:
        super().__init__(parent)
        self.action = action
        self._on_run_cb = on_run
        self._on_generate_scripts_cb = on_generate_scripts
        self.running = False
        self.stage = "Configure"
        self.operation_label = operation_label or action.display_name
        self.reviewed_inputs: dict[str, str] = {}
        self._raw_result: Any = None

        self.title(action.display_name)
        self.resizable(True, True)
        self.transient(parent.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.on_cancel)
        self.bind("<Escape>", lambda _e: self.on_cancel())

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        header = ttk.Frame(self, padding=(12, 8), style="Header.TFrame")
        header.grid(row=0, column=0, sticky="ew")
        self.step_label = ttk.Label(header, text="Configure", style="Title.Header.TLabel")
        self.step_label.pack(side="left")
        ttk.Label(header, text=destination, style="Header.TLabel").pack(side="right")
        self.configure_page = ttk.Frame(self)
        self.review_page = ttk.Frame(self, padding=10)
        self.result_page = ttk.Frame(self, padding=10)
        for page in (self.configure_page, self.review_page, self.result_page):
            page.grid(row=1, column=0, sticky="nsew")
        top_canvas_frame = self.configure_page
        top_canvas_frame.grid_columnconfigure(0, weight=1)
        top_canvas_frame.grid_rowconfigure(0, weight=1)

        canvas = tk.Canvas(top_canvas_frame, highlightthickness=0, borderwidth=0)
        canvas.grid(row=0, column=0, sticky="nsew")
        top_scroll = ttk.Scrollbar(top_canvas_frame, orient="vertical", command=canvas.yview)
        top_scroll.grid(row=0, column=1, sticky="ns")
        canvas.configure(yscrollcommand=top_scroll.set)

        form_container = ttk.Frame(canvas)
        form_container.grid_columnconfigure(0, weight=1)
        _win_id = canvas.create_window((0, 0), window=form_container, anchor="nw")

        def sync_scroll(_e: Any) -> None:
            canvas.configure(scrollregion=canvas.bbox("all"))

        def stretch(_e: Any) -> None:
            canvas.itemconfigure(_win_id, width=_e.width)

        form_container.bind("<Configure>", sync_scroll)
        canvas.bind("<Configure>", stretch)

        form_row = 0

        # Risk banner
        banner = warning_banner(action)
        if banner:
            ttk.Label(
                form_container,
                text=banner,
                foreground="#a04000",
                wraplength=680,
                justify="left",
            ).grid(row=form_row, column=0, sticky="ew", padx=12, pady=(8, 0))
            form_row += 1

        # Form
        self.form = ActionForm(form_container, action, prefill=prefill)
        self.form.grid(row=form_row, column=0, sticky="nsew", padx=8, pady=4)
        form_row += 1
        for control in self.form.winfo_children():
            if isinstance(control, ttk.Entry) and not isinstance(control, ttk.Combobox):
                control.bind("<Return>", lambda _: self.on_run())

        # Description
        if action.description:
            ttk.Label(
                form_container,
                text=action.description,
                wraplength=680,
                foreground="gray",
                justify="left",
            ).grid(row=form_row, column=0, sticky="ew", padx=12, pady=(0, 4))
            form_row += 1

        self.review_page.columnconfigure(0, weight=1)
        self.review_page.rowconfigure(2, weight=1)
        summary_frame = ttk.Frame(self.review_page)
        summary_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.summary = tk.Text(summary_frame, height=5, width=40, wrap="word", state="disabled")
        self.summary.pack(side="left", fill="x", expand=True)
        summary_scroll = ttk.Scrollbar(summary_frame, command=self.summary.yview)
        summary_scroll.pack(side="right", fill="y")
        self.summary.configure(yscrollcommand=summary_scroll.set)
        self.confirmation = tk.StringVar()
        self.confirm_entry: ttk.Entry | None = None
        self.confirm_prompt = tk.StringVar()
        if needs_typed_confirmation(action):
            confirm = ttk.Frame(self.review_page)
            confirm.grid(row=1, column=0, sticky="ew", pady=4)
            ttk.Label(confirm, textvariable=self.confirm_prompt).pack(side="left")
            self.confirm_entry = ttk.Entry(confirm, textvariable=self.confirmation)
            self.confirm_entry.pack(side="left", padx=8)
            self.confirm_entry.bind("<Return>", lambda _: self.on_run())
        scripts = ttk.Notebook(self.review_page)
        scripts.grid(row=2, column=0, sticky="nsew")
        self.cli_text = self.script_page(scripts, "AWS CLI", self.copy_cli)
        self.python_text = self.script_page(scripts, "Python (boto3)", self.copy_python)

        self.result_page.columnconfigure(0, weight=1)
        self.result_page.rowconfigure(1, weight=1)
        self.json_button = ttk.Button(
            self.result_page, text="View JSON", command=self._open_json_viewer, state="disabled"
        )
        self.json_button.grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.result_text = tk.Text(self.result_page, wrap="word", state="disabled")
        self.result_text.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(self.result_page, command=self.result_text.yview)
        scroll.grid(row=1, column=1, sticky="ns")
        self.result_text.configure(yscrollcommand=scroll.set)

        footer = ttk.Frame(self, padding=(12, 8))
        footer.grid(row=2, column=0, sticky="ew")
        self.status_var = tk.StringVar()
        ttk.Label(footer, textvariable=self.status_var, wraplength=420).pack(side="left", fill="x", expand=True)
        self.cancel_btn = ttk.Button(footer, text="Cancel", command=self.on_cancel)
        self.cancel_btn.pack(side="right", padx=4)
        self.run_btn = ttk.Button(
            footer,
            text="Review" if needs_review(action) else self.operation_label,
            style="Primary.TButton",
            command=self.on_run,
        )
        self.run_btn.pack(side="right", padx=4)
        self.back_btn = ttk.Button(footer, text="Back", command=self.show_configure)
        self.review_page.grid_remove()
        self.result_page.grid_remove()
        self.configure_page.grid()
        size_and_center(self)
        first = self.form.tk_focusNext()
        if first is not None:
            first.focus_set()

    @staticmethod
    def script_page(notebook: ttk.Notebook, label: str, copy: Callable[[], None]) -> tk.Text:
        """Put a copyable and scrollable script in a dedicated tab."""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text=label)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        widget = tk.Text(frame, height=5, width=40, wrap="word", state="disabled")
        widget.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, command=widget.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        widget.configure(yscrollcommand=scroll.set)
        ttk.Button(frame, text=f"Copy {label}", command=copy).grid(row=1, column=0, sticky="e")
        return widget

    def show_configure(self) -> None:
        """Return to the editable form and invalidate the previous confirmation."""
        self.stage = "Configure"
        self.step_label.configure(text=self.stage)
        self.reviewed_inputs.clear()
        self.confirmation.set("")
        self.status_var.set("")
        self.review_page.grid_remove()
        self.result_page.grid_remove()
        self.configure_page.grid()
        self.back_btn.pack_forget()
        self.run_btn.configure(text="Review")
        self.run_btn.focus_set()

    # ── Script helpers ───────────────────────────────────────────────────────

    def refresh_scripts(self) -> bool:
        """Update the script preview panels based on current form values."""
        if self._on_generate_scripts_cb is None:
            return True
        try:
            cli, python = self._on_generate_scripts_cb(self.action, self.form.values())
        except (ValueError, KeyError, TypeError) as exc:
            self.status_var.set(f"Check your inputs: {exc}")
            return False
        self.set_text(self.cli_text, cli)
        self.set_text(self.python_text, python)
        return True

    @staticmethod
    def set_text(widget: tk.Text, content: str) -> None:
        """Update a read-only text widget with the given content."""
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    def copy_cli(self) -> None:
        """Copy the generated AWS CLI script to the system clipboard."""
        self.clipboard_clear()
        self.clipboard_append(self.cli_text.get("1.0", "end").strip())

    def copy_python(self) -> None:
        """Copy the generated Python (boto3) script to the system clipboard."""
        self.clipboard_clear()
        self.clipboard_append(self.python_text.get("1.0", "end").strip())

    # ── Button actions ───────────────────────────────────────────────────────

    def on_run(self) -> None:
        """Validate the form, confirm destructive intent, then trigger execution."""
        if self.stage == "Result":
            return
        inputs = self.form.values()
        if self.stage == "Configure":
            errors = self.form.validate()
            if errors:
                self.status_var.set(" · ".join(errors))
                return
            if needs_review(self.action):
                self.reviewed_inputs = inputs.copy()
                if not self.refresh_scripts():
                    return
                summary = [self.operation_label]
                for field in self.action.input_fields:
                    value = inputs.get(field.name)
                    if value:
                        summary.append(f"{field.label}: {'••••' if field.is_secret else value}")
                self.set_text(self.summary, "\n".join(summary))
                self.stage = "Review"
                self.step_label.configure(text=self.stage)
                self.configure_page.grid_remove()
                self.review_page.grid()
                self.status_var.set(warning_banner(self.action) or "")
                self.run_btn.configure(text=self.operation_label)
                self.back_btn.pack(side="right", padx=4)
                self.back_btn.focus_set()
                if self.confirm_entry:
                    token = confirmation_text_for(self.action, inputs)
                    self.confirm_prompt.set(f"Type {token} to confirm")
                    self.confirm_entry.focus_set()
                return
        else:
            inputs = self.reviewed_inputs.copy()
            if needs_typed_confirmation(self.action) and self.confirmation.get() != confirmation_text_for(
                self.action, inputs
            ):
                self.status_var.set("Enter the exact identifier to confirm.")
                return

        self.stage = "Result"
        self.step_label.configure(text=self.stage)
        self.configure_page.grid_remove()
        self.review_page.grid_remove()
        self.result_page.grid()
        self.running = True
        self.run_btn.pack_forget()
        self.back_btn.pack_forget()
        self.cancel_btn.configure(text="Close", state="disabled")
        self.status_var.set("Running…")
        if self._on_run_cb is not None:
            self._on_run_cb(self.action, inputs)

    def on_cancel(self) -> None:
        """Close the dialog without running the action."""
        if not self.running:
            self.destroy()

    # ── External API (called by MainWindow) ──────────────────────────────────

    def set_status(self, text: str) -> None:
        """Update the status label and enable the Close button once done."""
        self.status_var.set(text)
        if self.running:
            self.running = False
            self.cancel_btn.configure(state="normal")
            self.cancel_btn.focus_set()

    def _open_json_viewer(self) -> None:
        """Open the full-screen JSON tree viewer for the current result payload."""
        if self._raw_result is None:
            return
        JsonViewerDialog(self, self._raw_result, title=f"JSON — {self.action.display_name}")

    def set_result(self, raw: Any) -> None:
        """Display raw result data in the result panel."""
        self._raw_result = raw
        self.json_button.state(["!disabled"])
        try:
            text = json.dumps(raw, indent=2, default=str)
        except TypeError:
            text = repr(raw)
        self.set_result_text(text)

    def set_result_text(self, text: str) -> None:
        """Update the result text panel with the given content."""
        self.result_text.configure(state="normal")
        self.result_text.delete("1.0", "end")
        self.result_text.insert("1.0", text)
        self.result_text.configure(state="disabled")
