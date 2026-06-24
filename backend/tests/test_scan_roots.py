"""Tests for scan_roots table CRUD operations."""
from __future__ import annotations

from pathlib import Path

from app.store import SkillStore


def test_scan_roots_table_created(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    roots = store.list_scan_roots()
    assert isinstance(roots, list)
    assert len(roots) == 0


def test_add_custom_scan_root(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    root = store.add_scan_root("/some/path", label="My Projects")
    assert root["path"] == "/some/path"
    assert root["label"] == "My Projects"
    assert root["is_active"] == 1
    assert root["is_builtin"] == 0
    assert root["id"] is not None


def test_add_duplicate_path_rejected(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    store.add_scan_root("/some/path", label="First")
    try:
        store.add_scan_root("/some/path", label="Second")
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate path should be rejected")


def test_update_scan_root_active(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    root = store.add_scan_root("/some/path", label="Test")
    store.update_scan_root(root["id"], is_active=False)
    roots = store.list_scan_roots()
    updated = [r for r in roots if r["id"] == root["id"]][0]
    assert updated["is_active"] == 0


def test_delete_custom_scan_root(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    root = store.add_scan_root("/some/path", label="Test")
    store.delete_scan_root(root["id"])
    assert len(store.list_scan_roots()) == 0


def test_cannot_delete_builtin_scan_root(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    store.add_scan_root("/builtin/path", label="Builtin", is_builtin=True)
    roots = store.list_scan_roots()
    builtin = [r for r in roots if r["is_builtin"] == 1][0]
    try:
        store.delete_scan_root(builtin["id"])
    except PermissionError:
        pass
    else:
        raise AssertionError("builtin scan root should not be deletable")


def test_default_scan_roots_for_home(tmp_path: Path) -> None:
    from app.discovery import default_scan_roots

    (tmp_path / "projects").mkdir()
    (tmp_path / "Documents").mkdir()
    roots = default_scan_roots(tmp_path)
    assert len(roots) >= 2
    active = [r for r in roots if r["is_active"]]
    assert len(active) >= 2
    labels = {r["label"] for r in active}
    assert "projects" in labels
