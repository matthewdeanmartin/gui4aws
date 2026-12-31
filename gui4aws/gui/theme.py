"""Shared desktop styles for the AWS resource browser."""

import tkinter as tk
from tkinter import ttk

__all__ = ["apply_theme"]


def apply_theme(root: tk.Tk) -> None:
    """Use the system typeface with a clear hierarchy for navigation and actions."""
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background="#f3f6fa", foreground="#192f46")
    style.configure("TButton", background="#ffffff", padding=(9, 4))
    style.map("TButton", background=[("active", "#dce9f5")])
    style.configure("Primary.TButton", background="#185984", foreground="white")
    style.map(
        "Primary.TButton",
        background=[("disabled", "#657785"), ("active", "#104669")],
        foreground=[("disabled", "white")],
    )
    style.configure("Header.TFrame", background="#162e46")
    style.configure("Header.TLabel", background="#162e46", foreground="#ffffff")
    style.configure("Title.Header.TLabel", font=("TkDefaultFont", 15, "bold"))
    style.configure("Section.TLabel", font=("TkDefaultFont", 12, "bold"))
    style.configure(
        "Treeview",
        fieldbackground="white",
        background="white",
        rowheight=max(24, round(root.winfo_fpixels("18p"))),
        borderwidth=0,
    )
    style.configure("Treeview.Heading", background="#e6edf4", padding=(4, 3))
    style.map("Treeview", background=[("selected", "#185984")], foreground=[("selected", "white")])
    style.configure("TNotebook.Tab", background="#e2e9f0", padding=(12, 5))
    style.map("TNotebook.Tab", background=[("selected", "#ffffff"), ("active", "#d5e4f0")])
    style.configure("TEntry", padding=3)
    style.configure("TCombobox", padding=3)
