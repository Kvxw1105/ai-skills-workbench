"""Tests for Obsidian vault detection and special scanning."""
from __future__ import annotations

from pathlib import Path

from app.discovery import ProjectScanner, fnv1a_path_hash


def make_vault_skill(vault_dir: Path, rel_source: str, skill_name: str) -> None:
    skill_dir = vault_dir / rel_source / skill_name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: {skill_name}\ndescription: Obsidian skill.\n---\n\n# {skill_name}\n",
        encoding="utf-8",
    )


def test_fnv1a_hash_deterministic() -> None:
    h1 = fnv1a_path_hash("/home/user/vault")
    h2 = fnv1a_path_hash("/home/user/vault")
    assert h1 == h2
    assert len(h1) == 16
    assert all(c in "0123456789abcdef" for c in h1)


def test_obsidian_vault_detected(tmp_path: Path) -> None:
    vault = tmp_path / "my-vault"
    vault.mkdir()
    (vault / ".obsidian").mkdir()
    make_vault_skill(vault, ".agents/skills", "vault-skill")
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[("claude-code", "Claude Code", Path(".claude/skills"))],
    )
    results = scanner.scan()
    assert len(results) == 1
    assert results[0]["project_name"] == "my-vault"
    skills = results[0]["skills"]
    assert len(skills) == 1
    assert skills[0]["platform_id"] == "obsidian"
    assert skills[0]["id"].startswith("obsidian__")


def test_obsidian_priority_skills_wins(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / ".obsidian").mkdir()
    make_vault_skill(vault, ".skills", "same-skill")
    make_vault_skill(vault, ".claude/skills", "same-skill")
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[("claude-code", "Claude Code", Path(".claude/skills"))],
    )
    results = scanner.scan()
    skills = results[0]["skills"]
    assert len(skills) == 1
    assert ".skills" in skills[0]["dir_path"]


def test_obsidian_vault_exclusive(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / ".obsidian").mkdir()
    make_vault_skill(vault, ".claude/skills", "vault-only")
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[("claude-code", "Claude Code", Path(".claude/skills"))],
    )
    results = scanner.scan()
    assert len(results) == 1
    assert results[0]["skills"][0]["platform_id"] == "obsidian"
