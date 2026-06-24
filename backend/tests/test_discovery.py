from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

import app.main as main_module
from app.discovery import scan_home_for_agents, set_builtin_dirs
from app.installer import SkillInstaller
from app.models import PlatformTarget
from app.skill_registry import SkillRegistry
from app.store import SkillStore
from app.validator import SkillValidator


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


def make_skill(root: Path, name: str) -> Path:
    skill_dir = root / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\n" f"name: {name}\n" "description: Test skill.\n" "---\n\n# Test\n",
        encoding="utf-8",
    )
    return skill_dir


def test_discovery_module_finds_candidate(tmp_path: Path):
    """Ensure the scanner can detect a mock agent dir."""
    set_builtin_dirs([])
    agent_dir = tmp_path / ".my-agent"
    skill_sub = agent_dir / "skills" / "test"
    skill_sub.mkdir(parents=True)
    (skill_sub / "SKILL.md").write_text("---\nname: test\n---\n", encoding="utf-8")
    result = scan_home_for_agents(tmp_path)
    ids = [r["agent_id"] for r in result]
    assert "my-agent" in ids, f"Expected my-agent in {ids}"


def test_discovery_module_skips_known_builtins(tmp_path: Path):
    """Ensure known builtin dirs are excluded."""
    agent_dir = tmp_path / ".known-agent"
    skill_sub = agent_dir / "skills" / "test"
    skill_sub.mkdir(parents=True)
    (skill_sub / "SKILL.md").write_text("---\nname: test\n---\n", encoding="utf-8")
    resolved = str((agent_dir / "skills").resolve())
    set_builtin_dirs([resolved])
    result = scan_home_for_agents(tmp_path)
    assert "known-agent" not in [r["agent_id"] for r in result]


def test_discover_api_returns_200(tmp_path: Path, monkeypatch):
    install_test_state(tmp_path, monkeypatch)
    client = TestClient(main_module.app)
    r = client.post("/api/discover/scan")
    assert r.status_code == 200
    body = r.json()
    assert "candidates" in body
