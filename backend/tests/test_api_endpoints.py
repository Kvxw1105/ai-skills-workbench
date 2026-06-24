from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

import app.main as main_module
from app.installer import SkillInstaller
from app.models import PlatformTarget
from app.skill_registry import SkillRegistry
from app.store import SkillStore
from app.validator import SkillValidator


def make_skill(root: Path, name: str) -> Path:
    skill_dir = root / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\n"
        f"name: {name}\n"
        "description: API test skill.\n"
        "---\n\n"
        "# API Test Skill\n\n"
        "Input: a request.\n\n"
        "Output: a result.\n\n"
        "Example: user asks for testing and receives a report.\n",
        encoding="utf-8",
    )
    return skill_dir


def install_test_state(tmp_path: Path, monkeypatch) -> SkillRegistry:
    central = tmp_path / "central"
    claude = tmp_path / "claude"
    cursor = tmp_path / "cursor"
    store = SkillStore(tmp_path / "workbench.sqlite")
    registry = SkillRegistry(
        [
            PlatformTarget("central", "Central", "central", str(central)),
            PlatformTarget("claude-code", "Claude Code", "coding", str(claude)),
            PlatformTarget("cursor", "Cursor", "coding", str(cursor)),
        ],
        store=store,
    )
    monkeypatch.setattr(main_module, "store", store)
    monkeypatch.setattr(main_module, "registry", registry)
    monkeypatch.setattr(main_module, "installer", SkillInstaller(registry))
    monkeypatch.setattr(main_module, "validator", SkillValidator(registry))
    return registry


def test_centralize_endpoint(tmp_path: Path, monkeypatch) -> None:
    registry = install_test_state(tmp_path, monkeypatch)
    make_skill(tmp_path / "cursor", "imported-skill")
    registry.scan()

    client = TestClient(main_module.app)
    response = client.post("/api/skills/imported-skill/centralize")

    assert response.status_code == 200
    body = response.json()
    assert body["skill_id"] == "imported-skill"
    assert (tmp_path / "central" / "imported-skill" / "SKILL.md").exists()


def test_install_matrix_endpoint_reports_installation_modes(tmp_path: Path, monkeypatch) -> None:
    registry = install_test_state(tmp_path, monkeypatch)
    make_skill(tmp_path / "central", "matrix-skill")
    registry.scan()
    main_module.installer.install("matrix-skill", "claude-code")

    client = TestClient(main_module.app)
    response = client.get("/api/install-matrix")

    assert response.status_code == 200
    body = response.json()
    row = next(skill for skill in body["skills"] if skill["skill_id"] == "matrix-skill")
    assert row["platforms"]["claude-code"]["status"] == "installed"
    assert row["platforms"]["claude-code"]["mode"] in {"symlink", "copy"}
    assert row["platforms"]["cursor"]["status"] == "not_installed"


def test_scan_endpoint(tmp_path: Path, monkeypatch) -> None:
    install_test_state(tmp_path, monkeypatch)
    client = TestClient(main_module.app)
    response = client.post("/api/scan")
    assert response.status_code == 200
    assert response.json()["status"] == "done"


def test_overview_endpoint(tmp_path: Path, monkeypatch) -> None:
    registry = install_test_state(tmp_path, monkeypatch)
    make_skill(tmp_path / "central", "alpha-skill")
    registry.scan()
    client = TestClient(main_module.app)
    response = client.get("/api/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["skills"]["total"] >= 1
    assert body["platforms"]["total"] >= 1


def test_skill_content_endpoint(tmp_path: Path, monkeypatch) -> None:
    registry = install_test_state(tmp_path, monkeypatch)
    make_skill(tmp_path / "central", "content-skill")
    registry.scan()
    client = TestClient(main_module.app)
    response = client.get("/api/skills/content-skill/content")
    assert response.status_code == 200
    body = response.json()
    assert body["skill_id"] == "content-skill"
    assert "---" in body["content"]
    assert "name: content-skill" in body["content"]
