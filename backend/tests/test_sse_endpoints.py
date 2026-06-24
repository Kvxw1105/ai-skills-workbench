"""Tests for scan root CRUD and SSE project discovery endpoints."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _make_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("HOME", str(tmp_path))
    # Reset module-level state for test isolation
    from app import main
    main.store = main.SkillStore(tmp_path / "workbench.sqlite")
    main.registry = main.SkillRegistry(main.builtin_platforms(), store=main.store)
    main.installer = main.SkillInstaller(main.registry)
    return TestClient(main.app)


def test_scan_roots_crud(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _make_client(tmp_path, monkeypatch)

    # List (empty)
    resp = client.get("/api/scan-roots")
    assert resp.status_code == 200
    assert resp.json() == []

    # Add
    resp = client.post("/api/scan-roots", json={"path": str(tmp_path / "projects"), "label": "Projects"})
    assert resp.status_code == 200
    root = resp.json()
    assert root["label"] == "Projects"
    root_id = root["id"]

    # Disable
    resp = client.put(f"/api/scan-roots/{root_id}", json={"is_active": False})
    assert resp.status_code == 200
    assert resp.json()["is_active"] == 0

    # Delete
    resp = client.delete(f"/api/scan-roots/{root_id}")
    assert resp.status_code == 200
    assert client.get("/api/scan-roots").json() == []


def test_scan_roots_duplicate_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    client.post("/api/scan-roots", json={"path": "/dup/path", "label": "First"})
    resp = client.post("/api/scan-roots", json={"path": "/dup/path", "label": "Second"})
    assert resp.status_code == 409


def test_project_results_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    resp = client.get("/api/discover/projects/results")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert len(resp.json()) == 0


def test_project_scan_sse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Set up a project with a skill
    project = tmp_path / "projects" / "my-app"
    project.mkdir(parents=True)
    skill_dir = project / ".claude" / "skills" / "test-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: Test Skill\ndescription: For testing.\n---\n\n# Test\n",
        encoding="utf-8",
    )

    client = _make_client(tmp_path, monkeypatch)
    # Add scan root
    client.post("/api/scan-roots", json={"path": str(tmp_path / "projects"), "label": "Projects"})

    # Trigger SSE scan and consume all events
    with client.stream("GET", "/api/discover/projects") as resp:
        assert resp.status_code == 200
        events = []
        current_event = ""
        for line in resp.iter_lines():
            if line.startswith("event: "):
                current_event = line[7:]
            elif line.startswith("data: "):
                import json
                data = json.loads(line[6:])
                events.append({"event": current_event, **data})
            if any(e.get("event") == "complete" for e in events):
                break

    # Should have received a complete event
    complete_events = [e for e in events if e.get("event") == "complete"]
    assert len(complete_events) >= 1
    assert complete_events[0]["total_projects"] >= 1


def test_cancel_scan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    resp = client.post("/api/discover/projects/cancel")
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"
