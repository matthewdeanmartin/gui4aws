"""Sidebar: a ttk.Treeview of registered services + their navigation items."""

# pylint: disable=too-many-ancestors

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from gui4aws.services.service_registry import ServiceRegistry

__all__ = ["Sidebar", "SidebarSelection"]


class SidebarSelection:
    """Identifies the currently-selected sidebar entry."""

    def __init__(self, service_id: str, item_id: str | None) -> None:
        self.service_id = service_id
        self.item_id = item_id

    def __repr__(self) -> str:
        return f"SidebarSelection(service_id={self.service_id!r}, item_id={self.item_id!r})"


class Sidebar(ttk.Frame):
    """Tree of services and their navigation items."""

    def __init__(
        self,
        parent: tk.Misc,
        registry: ServiceRegistry,
        *,
        on_select: Callable[[SidebarSelection], None] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, padding=(8, 8), **kwargs)
        self.registry = registry
        self.on_select = on_select or (lambda _: None)

        ttk.Label(self, text="Services", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(self, text="Find service or resource type").grid(row=1, column=0, sticky="w", pady=(8, 2))
        self.query = tk.StringVar()
        self.search = ttk.Entry(self, textvariable=self.query)
        self.search.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.tree = ttk.Treeview(self, show="tree", height=24)
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=3, column=0, sticky="nsew")
        scroll.grid(row=3, column=1, sticky="ns")
        self.grid_rowconfigure(3, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.node_to_selection: dict[str, SidebarSelection] = {}
        self.populate()
        self.query.trace_add("write", lambda *_: self.populate())
        self.search.bind("<Down>", self.focus_first_match)
        self.search.bind("<Return>", self.focus_first_match)
        self.search.bind("<Escape>", lambda _: self.query.set(""))
        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)

    def populate(self) -> None:
        """Rebuild the tree from the current registry."""
        for child in self.tree.get_children():
            self.tree.delete(child)
        self.node_to_selection.clear()
        query = self.query.get().strip().casefold()
        for service in self.registry:
            matches = [
                nav
                for nav in service.navigation_items
                if query in f"{service.display_name} {nav.display_name}".casefold()
            ]
            if not matches:
                continue
            service_node = self.tree.insert(
                "", "end", iid=service.service_id, text=service.display_name, open=bool(query)
            )
            self.node_to_selection[service_node] = SidebarSelection(service.service_id, None)
            for nav in matches:
                item_node = self.tree.insert(service_node, "end", text=nav.display_name)
                self.node_to_selection[item_node] = SidebarSelection(service.service_id, nav.item_id)

    def focus_first_match(self, event: tk.Event) -> str:
        """Move keyboard focus into the filtered navigation tree."""
        del event
        services = self.tree.get_children()
        if services:
            node = services[0]
            if self.query.get().strip():
                node = self.tree.get_children(node)[0]
            self.tree.focus_set()
            self.tree.focus(node)
            self.tree.selection_set(node)
        return "break"

    def on_tree_select(self, event: object = None) -> None:
        """Forward a tree selection to ``on_select``."""
        del event
        selected = self.tree.selection()
        if not selected:
            return
        node = selected[0]
        selection = self.node_to_selection.get(node)
        if selection is not None:
            self.on_select(selection)
