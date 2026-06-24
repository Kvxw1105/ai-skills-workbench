from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.installer import SkillInstaller
from app.models import InstallMode, InstallRecord, PlatformTarget, SkillRecord
from app.skill_registry import SkillRegistry
from app.store import SkillStore


def _setup(tmp_path: Path):
    db = tmp_path / "test.sqlite"
    store = SkillStore(db)

    central_dir = tmp_path / "central"
    central_dir.mkdir()
    agent_a_dir = tmp_path / "agent_a"
    agent_a_dir.mkdir()
    agent_b_dir = tmp_path / "agent_b"
    agent_b_dir.mkdir()

    platforms = [
        PlatformTarget("central", "Central", "central", str(central_dir)),
        PlatformTarget("agent_a", "Agent A", "test", str(agent_a_dir)),
        PlatformTarget("agent_b", "Agent B", "test", str(agent_b_dir)),
    ]
    registry = SkillRegistry(platforms, store=store)
    installer = SkillInstaller(registry)

    # Create skills in central
    for name in ("alpha", "beta", "gamma"):
        skill_dir = central_dir / name
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(f"---\nname: {name}\n---\n")

    return installer, store, agent_a_dir, agent_b_dir


class TestBatchInstall:
    def test_all_succeed(self, tmp_path):
        installer, store, agent_a, agent_b = _setup(tmp_path)
        result = installer.batch_install(
            skill_ids=["alpha", "beta"],
            agent_ids=["agent_a", "agent_b"],
        )
        assert len(result["succeeded"]) == 4  # 2 skills x 2 agents
        assert len(result["failed"]) == 0
        # Verify actual files
        assert (agent_a / "alpha").exists() or (agent_a / "alpha").is_symlink()
        assert (agent_b / "beta").exists() or (agent_b / "beta").is_symlink()

    def test_partial_failure_unknown_skill(self, tmp_path):
        installer, store, agent_a, agent_b = _setup(tmp_path)
        result = installer.batch_install(
            skill_ids=["alpha", "nonexistent"],
            agent_ids=["agent_a"],
        )
        assert len(result["succeeded"]) == 1
        assert len(result["failed"]) == 1
        assert result["failed"][0]["skill_id"] == "nonexistent"
        assert result["failed"][0]["agent_id"] == "agent_a"

    def test_partial_failure_unknown_agent(self, tmp_path):
        installer, store, agent_a, agent_b = _setup(tmp_path)
        result = installer.batch_install(
            skill_ids=["alpha"],
            agent_ids=["agent_a", "unknown_agent"],
        )
        assert len(result["succeeded"]) == 1
        assert len(result["failed"]) == 1
        assert result["failed"][0]["agent_id"] == "unknown_agent"

    def test_already_installed_symlink_replaced_or_copy_conflict(self, tmp_path):
        installer, store, agent_a, agent_b = _setup(tmp_path)
        # First install
        result1 = installer.batch_install(
            skill_ids=["alpha"],
            agent_ids=["agent_a"],
        )
        assert len(result1["succeeded"]) == 1
        mode = result1["succeeded"][0]["mode"]
        target = agent_a / "alpha"

        # Second batch install
        result2 = installer.batch_install(
            skill_ids=["alpha"],
            agent_ids=["agent_a"],
        )
        if mode == "symlink":
            # Symlinks get replaced on re-install
            assert len(result2["succeeded"]) == 1
            assert len(result2["failed"]) == 0
        else:
            # Copy-mode: re-install refuses to overwrite real dir
            assert len(result2["failed"]) == 1
        assert target.exists() or target.is_symlink()

    def test_skip_central_target(self, tmp_path):
        installer, store, agent_a, agent_b = _setup(tmp_path)
        result = installer.batch_install(
            skill_ids=["alpha"],
            agent_ids=["central", "agent_a"],
        )
        # central is auto-centralized, agent_a gets the install
        assert len(result["succeeded"]) == 2
        assert len(result["failed"]) == 0

    def test_empty_lists(self, tmp_path):
        installer, store, agent_a, agent_b = _setup(tmp_path)
        result = installer.batch_install(skill_ids=[], agent_ids=["agent_a"])
        assert len(result["succeeded"]) == 0
        assert len(result["failed"]) == 0

    def test_mode_passed_through(self, tmp_path):
        installer, store, agent_a, agent_b = _setup(tmp_path)
        result = installer.batch_install(
            skill_ids=["alpha"],
            agent_ids=["agent_a"],
            mode=InstallMode.COPY,
        )
        assert len(result["succeeded"]) == 1
        rec = store.get_installation("alpha", "agent_a")
        assert rec is not None
        assert rec["mode"] == "copy"
