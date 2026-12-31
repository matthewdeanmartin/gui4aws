"""Main panel: resource table + detail grid + contextual action bars; output on bottom."""

# pylint: disable=too-many-ancestors

from __future__ import annotations

import dataclasses
import logging
import tkinter as tk
from collections.abc import Callable, Iterable
from functools import partial
from tkinter import ttk
from typing import Any

from gui4aws.gui.detail_tree import DetailTree
from gui4aws.gui.filter_bar import FilterBar
from gui4aws.gui.output_panel import OutputPanel
from gui4aws.gui.resource_table import ResourceTable
from gui4aws.models import InputField, RowAction

__all__ = ["MainPanel", "ScriptDialog"]

logger = logging.getLogger(__name__)


class ScriptDialog(tk.Toplevel):
    """Popup window showing generated CLI and Python scripts."""

    def __init__(self, parent: tk.Misc, cli: str, python: str) -> None:
        super().__init__(parent)
        self.title("Generated Scripts")
        self.geometry("900x500")
        self.resizable(True, True)

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=4, pady=4)

        cli_frame = ttk.Frame(nb)
        nb.add(cli_frame, text="AWS CLI")
        cli_text = tk.Text(cli_frame, wrap="none", font=("Courier", 10))
        cli_text.insert("1.0", cli)
        cli_text.configure(state="disabled")
        cli_scroll = ttk.Scrollbar(cli_frame, orient="vertical", command=cli_text.yview)
        cli_text.configure(yscrollcommand=cli_scroll.set)
        cli_text.pack(side="left", fill="both", expand=True)
        cli_scroll.pack(side="right", fill="y")

        py_frame = ttk.Frame(nb)
        nb.add(py_frame, text="Python (boto3)")
        py_text = tk.Text(py_frame, wrap="none", font=("Courier", 10))
        py_text.insert("1.0", python)
        py_text.configure(state="disabled")
        py_scroll = ttk.Scrollbar(py_frame, orient="vertical", command=py_text.yview)
        py_text.configure(yscrollcommand=py_scroll.set)
        py_text.pack(side="left", fill="both", expand=True)
        py_scroll.pack(side="right", fill="y")

        btn_bar = ttk.Frame(self)
        btn_bar.pack(fill="x", padx=4, pady=4)
        ttk.Button(btn_bar, text="Copy CLI", command=lambda: copy(self, cli)).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Copy Python", command=lambda: copy(self, python)).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Close", command=self.destroy).pack(side="right", padx=8)


def copy(widget: tk.Misc, text: str) -> None:
    """Copy text to the system clipboard."""
    widget.clipboard_clear()
    widget.clipboard_append(text)


class MainPanel(ttk.Frame):
    """Resource collection with a resizable selection inspector and optional history."""

    def __init__(self, parent: tk.Misc, **kwargs: Any) -> None:
        super().__init__(parent, **kwargs)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.split = ttk.PanedWindow(self, orient="vertical")
        self.split.grid(row=0, column=0, sticky="nsew", padx=8, pady=6)
        top_frame = ttk.Frame(self.split)
        self.split.add(top_frame, weight=3)
        top_frame.columnconfigure(0, weight=1)
        top_frame.rowconfigure(2, weight=1)
        header = ttk.Frame(top_frame)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        self.collection_title = ttk.Label(header, text="Resource browser", style="Section.TLabel")
        self.collection_title.pack(side="left")
        self.collection_bar = ttk.Frame(header)
        self.collection_bar.pack(side="right")
        self.filter_bar = FilterBar(top_frame)
        self.resource_table = ResourceTable(top_frame, columns=("identifier", "status"), on_select=self.on_row_select)
        self.resource_table.grid(row=2, column=0, sticky="nsew")
        self.empty = ttk.Label(top_frame, text="Choose a resource type in Services.", anchor="center")
        self.empty.grid(row=2, column=0, sticky="nsew")
        self.resource_name = "Resource"

        # Pagination bar — hidden until a paginated result arrives.
        self.pagination_bar = ttk.Frame(top_frame)
        self.pagination_prev_btn = ttk.Button(self.pagination_bar, text="← Prev", state="disabled")
        self.pagination_page_label = ttk.Label(self.pagination_bar, text="Page 1")
        self.pagination_next_btn = ttk.Button(self.pagination_bar, text="Next →", state="disabled")
        self.pagination_prev_btn.pack(side="left", padx=4, pady=2)
        self.pagination_page_label.pack(side="left", padx=8)
        self.pagination_next_btn.pack(side="left", padx=4, pady=2)
        self.pagination_bar_visible = False

        self.inspector = ttk.Frame(self.split)
        self.inspector.columnconfigure(0, weight=1)
        self.inspector.rowconfigure(1, weight=1)
        inspector_header = ttk.Frame(self.inspector)
        inspector_header.grid(sticky="ew", pady=(4, 2))
        self.selection_title = ttk.Label(inspector_header, style="Section.TLabel")
        self.selection_title.pack(side="left", fill="x", expand=True)
        self.row_action_bar = ttk.Frame(inspector_header)
        self.row_action_bar.pack(side="right")
        self.details = ttk.Notebook(self.inspector)
        self.details.grid(row=1, column=0, sticky="nsew")
        self.detail_tree = DetailTree(self.details)
        self.detail_tree.tree.configure(height=4)
        self.details.add(self.detail_tree, text="Details")
        self.sub_frame = ttk.Frame(self.details)
        self.sub_frame.grid_columnconfigure(0, weight=1)
        self.sub_frame.grid_rowconfigure(0, weight=1)
        self.sub_tree = ttk.Treeview(self.sub_frame, show="headings", height=4)
        self.sub_scroll = ttk.Scrollbar(self.sub_frame, orient="vertical", command=self.sub_tree.yview)
        self.sub_tree.configure(yscrollcommand=self.sub_scroll.set)
        self.sub_tree.grid(row=0, column=0, sticky="nsew")
        self.sub_scroll.grid(row=0, column=1, sticky="ns")
        self.sub_tree.bind("<<TreeviewSelect>>", self.on_sub_table_select)
        self.sub_row_action_bar = ttk.Frame(self.sub_frame)
        self.sub_row_action_bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=4, pady=(0, 4))
        # Hidden by default; show_sub_table / clear_sub_table toggle visibility.
        self.sub_visible = False
        footer = ttk.Frame(self)
        footer.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 4))
        self.output_button = ttk.Button(footer, text="Show output and history", command=self.toggle_output)
        self.output_button.pack(side="left")
        self.scripts_cli = ""
        self.scripts_python = ""
        self.scripts_button = ttk.Button(footer, text="Show scripts", command=self.open_script_dialog, state="disabled")
        self.scripts_button.pack(side="right")
        self.output_panel = OutputPanel(self.split)
        self.output_panel.bind("<<OutputError>>", self.reveal_error)

        # State
        self.current_rows: list[Any] = []
        self.current_columns: list[str] = []
        self._current_row: Any = None
        self.current_client_filter: str = ""
        self.on_row_action: Callable[[RowAction, Any], None] | None = None
        self.on_sub_row_select: Callable[[Any], None] | None = None
        self.current_row_actions: tuple[RowAction, ...] = ()
        self.sub_rows: list[Any] = []
        self._current_sub_row: Any = None
        self.sub_menu: ttk.Menubutton | None = None
        self.sub_row_actions: tuple[RowAction, ...] = ()
        self.on_sub_row_action: Callable[[RowAction, Any], None] | None = None

    # ── Public API ───────────────────────────────────────────────────────────

    def set_location(self, service: str, resource: str) -> None:
        """Show the current collection and its loading state."""
        self.collection_title.configure(text=f"{service}  /  {resource}")
        self.resource_name = resource
        self.filter_bar.grid(row=1, column=0, sticky="ew", pady=(0, 4))
        self.set_empty_message("Loading…")

    def set_empty_message(self, message: str) -> None:
        """Describe the next step in the space reserved for resource rows."""
        self.empty.configure(text=message)
        self.empty.grid()
        self.empty.tkraise()

    def visible_panes(self) -> tuple[str, ...]:
        """Return the pane paths currently managed by the vertical splitter."""
        return tuple(self.split.panes())  # type: ignore[no-untyped-call]

    def reveal_error(self, event: tk.Event) -> None:
        """Surface the error in history and clear any loading placeholder."""
        del event
        self.set_output_visible(True)
        if not self.current_rows:
            self.set_empty_message("Request failed. See output below.")

    def toggle_output(self) -> None:
        """Toggle the resizable output pane."""
        self.set_output_visible(str(self.output_panel) not in self.visible_panes())

    def set_output_visible(self, visible: bool) -> None:
        """Reveal errors without forcing the user to open diagnostics."""
        if visible and str(self.output_panel) not in self.visible_panes():
            self.split.add(self.output_panel, weight=1)
        elif not visible and str(self.output_panel) in self.visible_panes():
            self.split.forget(self.output_panel)
        self.output_button.configure(text="Hide output and history" if visible else "Show output and history")

    def clear_selection(self) -> None:
        """Remove details and child operations when no resource matches."""
        self._current_row = None
        self.detail_tree.set_data({})
        self.clear_sub_table()
        if str(self.inspector) in self.visible_panes():
            self.split.forget(self.inspector)

    def clear_for_navigation(self) -> None:
        """Reset everything for a fresh navigation."""
        self.resource_table.set_rows([])
        self.clear_selection()
        self.scripts_button.state(["disabled"])
        self.output_panel.set_result("", None)
        self.scripts_cli = ""
        self.scripts_python = ""
        self._current_row = None
        self.current_rows = []
        self.current_client_filter = ""
        self.set_row_actions((), None)
        self.clear_pagination()

    def set_pagination(
        self,
        *,
        has_prev: bool,
        has_next: bool,
        page_num: int,
        on_prev: Callable[[], None] | None,
        on_next: Callable[[], None] | None,
    ) -> None:
        """Show the pagination bar with Prev/Next buttons."""
        self.pagination_prev_btn.configure(
            state="normal" if has_prev else "disabled",
            command=on_prev or (lambda: None),
        )
        self.pagination_next_btn.configure(
            state="normal" if has_next else "disabled",
            command=on_next or (lambda: None),
        )
        self.pagination_page_label.configure(text=f"Page {page_num}")
        if not self.pagination_bar_visible:
            self.pagination_bar.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 2))
            self.pagination_bar_visible = True

    def clear_pagination(self) -> None:
        """Hide the pagination bar."""
        if self.pagination_bar_visible:
            self.pagination_bar.grid_remove()
            self.pagination_bar_visible = False

    def configure_filter_bar(
        self,
        fields: Iterable[InputField],
        *,
        on_refresh: Callable[[dict[str, str]], None] | None = None,
        prefill: dict[str, str] | None = None,
    ) -> None:
        """Set up the filter bar for the active navigation item.

        Sets ``on_refresh`` and ``on_client_filter``. The per-field change
        handler is set separately via ``set_filter_field_change_handler``.
        """
        self.filter_bar.set_fields(fields, prefill)
        self.filter_bar.on_refresh = (lambda: on_refresh(self.filter_bar.values())) if on_refresh else None
        self.filter_bar.on_client_filter = self.on_client_filter_changed

    def set_filter_field_change_handler(self, handler: Callable[[str, str], None] | None) -> None:
        """Register a callback fired whenever any (non-client) filter field changes."""
        self.filter_bar.on_field_change = handler

    def set_filter_choices(self, field_name: str, choices: list[str], *, auto_select: bool = True) -> None:
        """Populate an eager-dropdown field on the filter bar."""
        self.filter_bar.set_choices(field_name, choices, auto_select=auto_select)

    def filter_values(self) -> dict[str, str]:
        """Current values from the filter bar (for the controller to use on refresh)."""
        return self.filter_bar.values()

    @property
    def current_row(self) -> Any:
        """Return the currently selected root row."""
        return self._current_row

    @property
    def current_sub_row(self) -> Any:
        """Return the currently selected sub-table row."""
        return self._current_sub_row

    def show_sub_table(self, label: str, rows: list[Any], columns: list[str]) -> None:
        """Populate and show the sub-table panel (e.g. instances for a cluster)."""
        previous_key = row_identity(self._current_sub_row)
        self.sub_rows = list(rows)
        self._current_sub_row = None
        self.sub_tree.configure(columns=columns)
        for col in columns:
            self.sub_tree.heading(col, text=col.replace("_", " ").capitalize())
            self.sub_tree.column(col, anchor="w", width=250 if col == columns[0] else 120, stretch=True)
        for child in self.sub_tree.get_children():
            self.sub_tree.delete(child)
        for idx, row in enumerate(rows):
            from gui4aws.gui.resource_table import format_cell

            values = tuple(format_cell(getattr(row, col, "")) for col in columns)
            self.sub_tree.insert("", "end", iid=str(idx), values=values)
        if self.sub_rows:
            selected_index = find_row_index_by_identity(self.sub_rows, previous_key)
            iid = str(selected_index)
            self.sub_tree.selection_set(iid)
            self.sub_tree.focus(iid)
            self._current_sub_row = self.sub_rows[selected_index]
        if self.sub_menu:
            self.sub_menu.configure(
                text="Instance actions" if label == "Instances" else "Selected item actions",
                state="normal" if rows else "disabled",
            )
        if not self.sub_visible:
            self.details.add(self.sub_frame, text=label)
            self.sub_visible = True

    def clear_sub_table(self) -> None:
        """Hide and empty the sub-table panel."""
        if self.sub_visible:
            self.details.forget(self.sub_frame)
            self.sub_visible = False
        for child in self.sub_tree.get_children():
            self.sub_tree.delete(child)
        self.sub_rows = []
        self._current_sub_row = None

    def show_table(self, rows: list[Any], columns: list[str]) -> None:
        """Replace the resource table with new rows and columns."""
        previous_key = row_identity(self._current_row)
        if tuple(columns) != self.resource_table.columns:
            old = self.resource_table
            old.grid_remove()
            old.destroy()
            self.resource_table = ResourceTable(old.master, columns=columns, on_select=self.on_row_select)
            self.resource_table.grid(row=2, column=0, sticky="nsew")
        self.current_rows = list(rows)
        self.current_columns = list(columns)
        # Apply any active client-side JMESPath filter immediately.
        visible = self.apply_client_filter(self.current_client_filter)
        self.resource_table.set_rows(visible)
        selected_index = find_row_index_by_identity(visible, previous_key)
        if visible and selected_index != 0:
            self.resource_table.set_selected_index(selected_index)
        self.update_empty_state(visible)

    def update_empty_state(self, visible: list[Any]) -> None:
        """Keep empty lists and filtered selections consistent with the inspector."""
        if visible:
            self.empty.grid_remove()
        else:
            self.clear_selection()
            self.set_empty_message(
                "No matching rows." if self.current_rows else f"No {self.resource_name.lower()} found."
            )

    def show_output(self, summary: str, raw: Any, cli: str = "") -> None:
        """Show an output summary in the output panel."""
        self.output_panel.set_result(summary, raw, cli=cli)

    def show_scripts(self, cli: str, python: str) -> None:
        """Store the latest generated scripts (opened on demand via Show Scripts)."""
        self.scripts_button.state(["!disabled"] if cli or python else ["disabled"])
        self.scripts_cli = cli
        self.scripts_python = python

    def set_row_actions(
        self,
        row_actions: tuple[RowAction, ...],
        on_row_action: Callable[[RowAction, Any], None] | None,
        on_row_select: Callable[[Any], None] | None = None,
    ) -> None:
        """Rebuild the row-action button bar for the current navigation item."""
        self.current_row_actions = row_actions
        self.on_row_action = on_row_action
        self.on_sub_row_select = on_row_select
        for action_bar in (self.collection_bar, self.row_action_bar):
            for child in action_bar.winfo_children():
                child.destroy()
        other = []
        for action in row_actions:
            if action.placement == "selection":
                other.append(action)
                continue
            action_bar = self.collection_bar if action.placement == "collection" else self.row_action_bar
            ttk.Button(
                action_bar,
                text=action.button_label,
                command=partial(self.fire_row_action, action),
                style="Primary.TButton",
            ).pack(side="left", padx=2)
        noun = {"Clusters": "Cluster", "Instances": "Instance"}.get(self.resource_name, "Resource")
        self.action_menu(self.row_action_bar, f"{noun} actions", other, self.fire_row_action)

    @staticmethod
    def action_menu(
        parent: ttk.Frame, label: str, actions: Iterable[RowAction], callback: Callable[[RowAction], None]
    ) -> ttk.Menubutton | None:
        """Build a keyboard-operable menu for operations on one selection."""
        actions = tuple(actions)
        if not actions:
            return None
        button = ttk.Menubutton(parent, text=label, takefocus=True)
        menu = tk.Menu(button, tearoff=False)
        for action in actions:
            menu.add_command(label=action.button_label, command=partial(callback, action))
        button.configure(menu=menu)
        button.pack(side="left", padx=2)
        return button

    def set_sub_row_actions(
        self,
        row_actions: tuple[RowAction, ...],
        on_row_action: Callable[[RowAction, Any], None] | None,
    ) -> None:
        """Rebuild the sub-row action button bar for the current sub-table."""
        self.sub_row_actions = row_actions
        self.on_sub_row_action = on_row_action
        for child in self.sub_row_action_bar.winfo_children():
            child.destroy()
        self.sub_menu = self.action_menu(
            self.sub_row_action_bar, "Selected item actions", row_actions, self.fire_sub_row_action
        )

    # ── Internal helpers ─────────────────────────────────────────────────────

    def on_row_select(self, row: Any) -> None:
        """Populate the detail grid when a table row is selected."""
        if row is self._current_row:
            return
        self.clear_sub_table()
        self._current_row = row
        if str(self.inspector) not in self.visible_panes():
            if len(self.visible_panes()) > 1:
                self.split.insert(1, self.inspector, weight=2)
            else:
                self.split.add(self.inspector, weight=2)
        identifier = next((getattr(row, column, "") for column in self.current_columns if getattr(row, column, "")), "")
        self.selection_title.configure(text=str(identifier) or "Selected resource")
        if dataclasses.is_dataclass(row) and not isinstance(row, type):
            data = dataclasses.asdict(row)
        elif hasattr(row, "__dict__"):
            data = vars(row)
        else:
            data = {"value": str(row)}
        self.detail_tree.set_data(data)
        if self.on_sub_row_select is not None:
            self.on_sub_row_select(row)

    def fire_row_action(self, row_action: RowAction) -> None:
        """Dispatch a row action click to the registered handler for the current row."""
        if self.on_row_action is not None:
            self.on_row_action(row_action, None if row_action.placement == "collection" else self._current_row)

    def on_sub_table_select(self, event: object = None) -> None:
        """Handle selection changes in the sub-table panel."""
        del event
        selected = self.sub_tree.selection()
        if not selected:
            self._current_sub_row = None
            return
        try:
            idx = int(selected[0])
            self._current_sub_row = self.sub_rows[idx]
        except (ValueError, IndexError):
            self._current_sub_row = None

    def fire_sub_row_action(self, row_action: RowAction) -> None:
        """Dispatch a sub-row action click to the registered handler."""
        if self.on_sub_row_action is not None and self._current_sub_row is not None:
            self.on_sub_row_action(row_action, self._current_sub_row)

    def open_script_dialog(self) -> None:
        """Show the generated CLI/Python scripts in a popup dialog."""
        if not self.scripts_cli and not self.scripts_python:
            return
        ScriptDialog(self, self.scripts_cli, self.scripts_python)

    # ── Client-side row filtering ────────────────────────────────────────────

    def on_client_filter_changed(self, expression: str) -> None:
        """Handle changes to the client-side filter expression and update the table view."""
        if expression == self.current_client_filter:
            return
        self.current_client_filter = expression
        visible = self.apply_client_filter(expression)
        self.resource_table.set_rows(visible)
        self.update_empty_state(visible)

    def apply_client_filter(self, expression: str) -> list[Any]:
        """Filter displayed values literally or evaluate the advanced JMESPath predicate."""
        self.filter_bar.set_feedback("")
        if not expression or not self.current_rows:
            return list(self.current_rows)
        if not self.filter_bar.advanced.get():
            needle = expression.lower()
            return [row for row in self.current_rows if row_substring_match(row, self.current_columns, needle)]
        try:
            import jmespath  # transitive dep of boto3

            compiled = jmespath.compile(expression)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            logger.debug("invalid JMESPath %r: %s", expression, exc)
            self.filter_bar.set_feedback("Invalid JMESPath expression. Edit the filter to see matches.")
            return []
        kept: list[Any] = []
        for row in self.current_rows:
            data = row_to_dict(row)
            try:
                if compiled.search(data):
                    kept.append(row)
            except Exception as exc:  # pylint: disable=broad-exception-caught
                logger.debug("JMESPath eval failed on row: %s", exc)
                self.filter_bar.set_feedback("The expression could not be evaluated for some rows.")
        return kept


def row_to_dict(row: Any) -> dict[str, Any]:
    """Convert a row object (dataclass or object with __dict__) to a dictionary."""
    if dataclasses.is_dataclass(row) and not isinstance(row, type):
        return dataclasses.asdict(row)
    if hasattr(row, "__dict__"):
        return dict(vars(row))
    return {"value": row}


def row_substring_match(row: Any, columns: list[str], needle: str) -> bool:
    """Check if any of the specified columns in a row contain the needle string (case-insensitive)."""
    data = row_to_dict(row)
    for col in columns or data.keys():
        value = data.get(col, "")
        if value is None:
            continue
        if needle in str(value).lower():
            return True
    return False


def row_identity(row: Any) -> tuple[str, str] | None:
    """Extract a stable identity (attribute name and value) from a row object.

    Used to maintain selection across refreshes.
    """
    if row is None:
        return None
    for attr in (
        "cluster_identifier",
        "instance_identifier",
        "snapshot_identifier",
        "identifier",
        "service_name",
        "cluster_name",
        "task_id",
        "name",
        "arn",
    ):
        value = getattr(row, attr, None)
        if value is not None and str(value):
            return (attr, str(value))
    return None


def find_row_index_by_identity(rows: list[Any], key: tuple[str, str] | None) -> int:
    """Find the index of a row that matches the provided identity key."""
    if key is None:
        return 0
    attr, value = key
    for index, row in enumerate(rows):
        if str(getattr(row, attr, "")) == value:
            return index
    return 0
