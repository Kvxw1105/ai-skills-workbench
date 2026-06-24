"""Tests for discovered_skills table persistence and reconciliation."""
from __future__ import annotations

from pathlib import Path

from app.store import SkillStore


def test_discovered_skills_table_created(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    skills = store.list_discovered_skills()
    assert isinstance(skills, list)
    assert len(skills) == 0


def test_upsert_and_get_discovered_skill(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    store.upsert_discovered_skill({
        "id": "claude-code__my-project__test-skill",
        "name": "Test Skill",
        "description": "A test",
        "file_path": "/some/path/SKILL.md",
        "dir_path": "/some/path",
        "platform_id": "claude-code",
        "project_path": "/some/project",
        "project_name": "project",
    })
    skills = store.list_discovered_skills()
    assert len(skills) == 1
    assert skills[0]["name"] == "Test Skill"


def test_delete_discovered_skill(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    store.upsert_discovered_skill({
        "id": "test-id", "name": "Test", "description": None,
        "file_path": "/a", "dir_path": "/b",
        "platform_id": "x", "project_path": "/c", "project_name": "c",
    })
    store.delete_discovered_skill("test-id")
    assert len(store.list_discovered_skills()) == 0


def test_reconcile_removes_stale_records(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    project = tmp_path / "project"
    project.mkdir()
    store.upsert_discovered_skill({
        "id": "skill-a", "name": "A", "description": None,
        "file_path": str(project / "a.md"), "dir_path": str(project / "skill-a"),
        "platform_id": "claude-code", "project_path": str(project), "project_name": "project",
    })
    store.upsert_discovered_skill({
        "id": "skill-b", "name": "B", "description": None,
        "file_path": str(project / "b.md"), "dir_path": str(project / "skill-b"),
        "platform_id": "claude-code", "project_path": str(project), "project_name": "project",
    })
    store.reconcile_discovered_skills(
        scan_root_path=str(tmp_path),
        found_skill_ids=["skill-a"],
    )
    skills = store.list_discovered_skills()
    assert len(skills) == 1
    assert skills[0]["id"] == "skill-a"


def test_reconcile_ignores_other_roots(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    other_root = tmp_path / "other"
    other_root.mkdir()
    store.upsert_discovered_skill({
        "id": "other-skill", "name": "Other", "description": None,
        "file_path": str(other_root / "a.md"), "dir_path": str(other_root / "skill"),
        "platform_id": "x", "project_path": str(other_root), "project_name": "other",
    })
    store.reconcile_discovered_skills(
        scan_root_path=str(tmp_path / "scanned"),
        found_skill_ids=[],
    )
    assert len(store.list_discovered_skills()) == 1
