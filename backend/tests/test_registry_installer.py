from __future__ import annotations

from pathlib import Path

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
        "description: Use this when testing skill install behavior.\n"
        "---\n\n"
        "# Test Skill\n\n"
        "Input: a request.\n\n"
        "Output: a result.\n\n"
        "Example: user asks for testing and receives a report.\n",
        encoding="utf-8",
    )
    return skill_dir


def test_scan_and_install_to_agent(tmp_path: Path) -> None:
    central = tmp_path / "central"
    claude = tmp_path / "claude"
    make_skill(central, "test-skill")
    platforms = [
        PlatformTarget("central", "Central", "central", str(central)),
        PlatformTarget("claude-code", "Claude Code", "coding", str(claude)),
    ]
    registry = SkillRegistry(platforms)
    skills = registry.scan()
    assert len(skills) == 1
    assert skills[0].id == "test-skill"

    installer = SkillInstaller(registry)
    result = installer.install("test-skill", "claude-code")
    installed = claude / "test-skill"
    assert installed.exists() or installed.is_symlink()
    assert result.skill_id == "test-skill"
    assert result.agent_id == "claude-code"


def test_noncentral_skill_auto_centralizes(tmp_path: Path) -> None:
    central = tmp_path / "central"
    cursor = tmp_path / "cursor"
    claude = tmp_path / "claude"
    make_skill(cursor, "imported-skill")
    platforms = [
        PlatformTarget("central", "Central", "central", str(central)),
        PlatformTarget("cursor", "Cursor", "coding", str(cursor)),
        PlatformTarget("claude-code", "Claude Code", "coding", str(claude)),
    ]
    registry = SkillRegistry(platforms)
    installer = SkillInstaller(registry)
    result = installer.install("imported-skill", "claude-code")
    assert (central / "imported-skill" / "SKILL.md").exists()
    assert (claude / "imported-skill").exists() or (claude / "imported-skill").is_symlink()
    assert result.agent_id == "claude-code"


def test_scan_persists_skill_snapshot(tmp_path: Path) -> None:
    central = tmp_path / "central"
    make_skill(central, "stored-skill")
    store = SkillStore(tmp_path / "workbench.sqlite")
    registry = SkillRegistry([PlatformTarget("central", "Central", "central", str(central))], store=store)

    registry.scan()

    assert store.get_skill("stored-skill") is not None


def test_install_persists_installation_record(tmp_path: Path) -> None:
    central = tmp_path / "central"
    claude = tmp_path / "claude"
    make_skill(central, "recorded-skill")
    store = SkillStore(tmp_path / "workbench.sqlite")
    registry = SkillRegistry([
        PlatformTarget("central", "Central", "central", str(central)),
        PlatformTarget("claude-code", "Claude Code", "coding", str(claude)),
    ], store=store)
    registry.scan()

    result = SkillInstaller(registry).install("recorded-skill", "claude-code")

    row = store.get_installation("recorded-skill", "claude-code")
    assert row is not None
    assert row["installed_path"] == result.installed_path


def test_uninstall_copy_requires_record_and_creates_backup(tmp_path: Path) -> None:
    central = tmp_path / "central"
    claude = tmp_path / "claude"
    make_skill(central, "copy-skill")
    store = SkillStore(tmp_path / "workbench.sqlite")
    registry = SkillRegistry([
        PlatformTarget("central", "Central", "central", str(central)),
        PlatformTarget("claude-code", "Claude Code", "coding", str(claude)),
    ], store=store)
    registry.scan()
    installer = SkillInstaller(registry)
    installer.install("copy-skill", "claude-code", mode="copy")

    result = installer.uninstall("copy-skill", "claude-code")

    assert result["status"] == "removed_copy"
    assert Path(result["backup_path"]).joinpath("SKILL.md").exists()
    assert store.get_installation("copy-skill", "claude-code") is None


def test_uninstall_real_directory_without_record_is_refused(tmp_path: Path) -> None:
    central = tmp_path / "central"
    claude = tmp_path / "claude"
    make_skill(central, "protected-skill")
    make_skill(claude, "protected-skill")
    store = SkillStore(tmp_path / "workbench.sqlite")
    registry = SkillRegistry([
        PlatformTarget("central", "Central", "central", str(central)),
        PlatformTarget("claude-code", "Claude Code", "coding", str(claude)),
    ], store=store)

    try:
        SkillInstaller(registry).uninstall("protected-skill", "claude-code")
    except PermissionError:
        pass
    else:
        raise AssertionError("real directory without copy record should be refused")

    assert (claude / "protected-skill" / "SKILL.md").exists()


def test_validator_scores_reasonable_skill(tmp_path: Path) -> None:
    central = tmp_path / "central"
    make_skill(central, "valid-skill")
    registry = SkillRegistry([PlatformTarget("central", "Central", "central", str(central))])
    report = SkillValidator(registry).validate("valid-skill")
    assert report.score >= 70
