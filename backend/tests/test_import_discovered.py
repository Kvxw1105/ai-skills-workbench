"""Tests for discovered skill import endpoint."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("HOME", str(tmp_path))
    from app import main
    from app.models import PlatformTarget

    main.store = main.SkillStore(tmp_path / "workbench.sqlite")

    # Override platform dirs to use tmp_path for test isolation
    platforms = []
    for p in main.builtin_platforms():
        platforms.append(PlatformTarget(
            id=p.id,
            display_name=p.display_name,
            category=p.category,
            global_skills_dir=str(tmp_path / f"_platforms_{p.id}"),
            project_skills_dir=p.project_skills_dir,
            icon_name=p.icon_name,
            is_builtin=p.is_builtin,
            is_enabled=p.is_enabled,
        ))

    main.registry = main.SkillRegistry(platforms, store=main.store)
    main.installer = main.SkillInstaller(main.registry)
    return TestClient(main.app)


def test_import_to_central(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app import main
    client = _setup(tmp_path, monkeypatch)

    # Create a source skill in a project
    project_skill = tmp_path / "projects" / "app" / ".claude" / "skills" / "import-me"
    project_skill.mkdir(parents=True)
    (project_skill / "SKILL.md").write_text(
        "---\nname: Import Me\ndescription: To central.\n---\n\n# Import\n",
        encoding="utf-8",
    )

    # Seed a discovered skill record
    main.store.upsert_discovered_skill({
        "id": "claude-code__app__import-me",
        "name": "Import Me",
        "description": "To central.",
        "file_path": str(project_skill / "SKILL.md"),
        "dir_path": str(project_skill),
        "platform_id": "claude-code",
        "project_path": str(tmp_path / "projects" / "app"),
        "project_name": "app",
    })

    resp = client.post("/api/discover/projects/import", json={
        "skill_id": "claude-code__app__import-me",
        "target": "central",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["target"] == "central"
    assert data["skill_id"] == "import-me"

    # Verify central directory was created with the skill
    central = Path(main.registry.central_root)
    assert (central / "import-me" / "SKILL.md").exists()


def test_import_unknown_skill_returns_404(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _setup(tmp_path, monkeypatch)
    resp = client.post("/api/discover/projects/import", json={
        "skill_id": "nonexistent",
        "target": "central",
    })
    assert resp.status_code == 404
