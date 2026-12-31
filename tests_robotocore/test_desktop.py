"""Exercise keyboard navigation and write review against the local Robotocore target."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from tkinter import ttk

import boto3
import pytest

from gui4aws.app import AppContext
from gui4aws.demo_resources.aurora import seed_aurora
from gui4aws.demo_resources.ecs import seed_ecs
from gui4aws.execution.endpoint_config import EndpointConfig, EndpointMode
from gui4aws.gui.main_window import MainWindow
from gui4aws.robotocore_server import RobotocoreManager


@pytest.fixture
def desktop(robotocore: RobotocoreManager) -> Iterator[MainWindow]:
    """Run the actual widgets and serialized executor at laptop size."""
    assert robotocore.endpoint_url == "http://localhost:4566"
    context = AppContext(endpoint_config=EndpointConfig.for_mode(EndpointMode.ROBOTOCORE, robotocore.endpoint_url))
    win = MainWindow(context)
    win.root.state("normal")
    win.root.geometry("1280x720")
    win.root.update()
    try:
        yield win
    finally:
        win.action_queue.close()
        win.root.destroy()


def wait_for(win: MainWindow, predicate: Callable[[], bool]) -> None:
    """Pump Tk until the worker's result reaches the widgets."""
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        win.root.update()
        if predicate():
            return
        time.sleep(0.02)
    pytest.fail(f"Timed out: {win.status_bar.status_var.get()} / {win.main_panel.empty.cget('text')}")


def open_collection(win: MainWindow, query: str) -> None:
    """Open the first matching collection using the sidebar keyboard path."""
    win.sidebar.search.focus_force()
    win.root.update()
    win.sidebar.search.delete(0, "end")
    win.sidebar.search.insert(0, query)
    win.sidebar.search.event_generate("<Return>")
    win.root.update()


def press(win: MainWindow, button: ttk.Button) -> None:
    """Activate a visible action using its keyboard binding."""
    assert button.winfo_viewable()
    button.focus_force()
    win.root.update()
    button.event_generate("<KeyPress-space>")
    if button.winfo_exists():
        button.event_generate("<KeyRelease-space>")
    win.root.update()


def test_snapshot_from_cluster_inspector(desktop: MainWindow, robotocore: RobotocoreManager) -> None:
    """Review and execute a snapshot, then verify its source with RDS."""
    rds = boto3.client("rds", endpoint_url=robotocore.endpoint_url)
    seeded = seed_aurora(rds)
    source = seeded["aurora_clusters"][0]
    open_collection(desktop, "Aurora Clusters")
    panel = desktop.main_panel
    wait_for(desktop, lambda: bool(panel.sub_rows))
    assert panel.current_row.cluster_identifier == source
    assert panel.current_sub_row.cluster_identifier == source
    assert panel.selection_title.cget("text") == source
    assert not panel.output_panel.winfo_ismapped()
    assert not desktop.toolbar.settings.winfo_ismapped()
    assert len(desktop.content_tabs.tabs()) == 3
    button = next(b for b in panel.row_action_bar.winfo_children() if isinstance(b, ttk.Button))
    assert button.cget("text") == "Create Snapshot"
    assert button.winfo_rootx() + button.winfo_width() <= desktop.root.winfo_rootx() + 1280
    press(desktop, button)
    dialog = desktop.active_dialog
    assert dialog is not None
    assert dialog.form.values()["cluster_identifier"] == source
    snapshot = "desktop-reviewed-snapshot"
    dialog.form.variables["snapshot_identifier"].set(snapshot)
    press(desktop, dialog.run_btn)
    assert dialog.stage == "Review"
    assert snapshot in dialog.summary.get("1.0", "end")
    assert source in dialog.cli_text.get("1.0", "end")
    assert robotocore.endpoint_url in dialog.python_text.get("1.0", "end")
    press(desktop, dialog.run_btn)
    wait_for(desktop, lambda: dialog.stage == "Result" and not dialog.running)
    assert dialog.status_var.get() == "Done."
    result = rds.describe_db_cluster_snapshots(DBClusterSnapshotIdentifier=snapshot)
    assert result["DBClusterSnapshots"][0]["DBClusterIdentifier"] == source
    press(desktop, dialog.cancel_btn)


def test_find_service_within_cluster(desktop: MainWindow, robotocore: RobotocoreManager) -> None:
    """Choose a parent cluster, find a service, and clear an unmatched search."""
    ecs = boto3.client("ecs", endpoint_url=robotocore.endpoint_url)
    seeded = seed_ecs(ecs, extended=True)
    ecs.create_cluster(clusterName="empty-demo")
    assert seeded["ecs_services"]
    open_collection(desktop, "ECS Services")
    panel = desktop.main_panel
    combo = panel.filter_bar.comboboxes["cluster"]
    wait_for(desktop, lambda: len(combo.cget("values")) >= 2)
    values = combo.cget("values")
    combo.current(next(i for i, value in enumerate(values) if value.endswith("empty-demo")))
    combo.event_generate("<<ComboboxSelected>>")
    wait_for(desktop, lambda: panel.empty.cget("text") == "No services found.")
    assert any(b.cget("text") == "Create Service" for b in panel.collection_bar.winfo_children())
    combo.current(next(i for i, value in enumerate(values) if value.endswith("demo-cluster")))
    combo.event_generate("<<ComboboxSelected>>")
    wait_for(desktop, lambda: len(panel.resource_table.rows) == len(seeded["ecs_services"]))
    panel.filter_bar.search_entry.insert(0, "demo-web")
    wait_for(desktop, lambda: len(panel.resource_table.rows) == 1)
    assert panel.current_row.service_name == "demo-web-svc"
    panel.filter_bar.search_entry.insert("end", ".missing")
    wait_for(desktop, lambda: panel.current_row is None)
    assert not panel.inspector.winfo_ismapped()
    panel.filter_bar.search_entry.delete(0, "end")
    wait_for(desktop, lambda: len(panel.resource_table.rows) == len(seeded["ecs_services"]))

    # A list refresh must not discard the dependent service choices for ECS tasks.
    open_collection(desktop, "ECS Tasks")
    parent = panel.filter_bar.comboboxes["cluster"]
    wait_for(desktop, lambda: len(parent.cget("values")) >= 2)
    parent.current(next(i for i, value in enumerate(parent.cget("values")) if value.endswith("demo-cluster")))
    parent.event_generate("<<ComboboxSelected>>")
    services = panel.filter_bar.comboboxes["service_name"]
    wait_for(desktop, lambda: any(value.endswith("demo-web-svc") for value in services.cget("values")))
