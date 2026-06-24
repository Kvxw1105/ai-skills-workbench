"""Tests for ProjectScanner recursive walker and platform pattern matching."""
from __future__ import annotations

import threading
from pathlib import Path

from app.discovery import ProjectScanner


def make_project_skill(project_dir: Path, platform_rel: str, skill_name: str) -> Path:
    skill_dir = project_dir / platform_rel / skill_name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: {skill_name}\ndescription: A test skill.\n---\n\n# {skill_name}\n",
        encoding="utf-8",
    )
    return skill_dir


def test_scan_finds_skill_in_project(tmp_path: Path) -> None:
    project = tmp_path / "my-project"
    project.mkdir()
    make_project_skill(project, ".claude/skills", "my-skill")
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[("claude-code", "Claude Code", Path(".claude/skills"))],
    )
    results = scanner.scan()
    assert len(results) == 1
    assert results[0]["project_name"] == "my-project"
    assert results[0]["skills"][0]["name"] == "my-skill"
    assert results[0]["skills"][0]["platform_id"] == "claude-code"


def test_scan_skips_hidden_dirs_at_root(tmp_path: Path) -> None:
    hidden = tmp_path / ".hidden-project"
    hidden.mkdir()
    make_project_skill(hidden, ".claude/skills", "hidden-skill")
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[("claude-code", "Claude Code", Path(".claude/skills"))],
    )
    results = scanner.scan()
    assert len(results) == 0


def test_scan_allows_hidden_dirs_deep(tmp_path: Path) -> None:
    project = tmp_path / "visible-project"
    project.mkdir()
    make_project_skill(project, ".claude/skills", "deep-skill")
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[("claude-code", "Claude Code", Path(".claude/skills"))],
    )
    results = scanner.scan()
    assert len(results) == 1


def test_scan_respects_max_depth(tmp_path: Path) -> None:
    deep = tmp_path / "a" / "b" / "c" / "d" / "e" / "f" / "g" / "h" / "project"
    deep.mkdir(parents=True)
    make_project_skill(deep, ".claude/skills", "deep-skill")
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[("claude-code", "Claude Code", Path(".claude/skills"))],
        max_depth=4,
    )
    results = scanner.scan()
    assert len(results) == 0


def test_scan_skips_heavy_dirs(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    inside_node = project / "node_modules" / "some-pkg"
    inside_node.mkdir(parents=True)
    make_project_skill(inside_node.parent, ".claude/skills", "node-skill")
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[("claude-code", "Claude Code", Path(".claude/skills"))],
    )
    results = scanner.scan()
    found_names = [s["name"] for p in results for s in p["skills"]]
    assert "node-skill" not in found_names


def test_scan_multiple_platform_patterns(tmp_path: Path) -> None:
    project = tmp_path / "multi-project"
    project.mkdir()
    make_project_skill(project, ".claude/skills", "claude-skill")
    make_project_skill(project, ".cursor/skills", "cursor-skill")
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[
            ("claude-code", "Claude Code", Path(".claude/skills")),
            ("cursor", "Cursor", Path(".cursor/skills")),
        ],
    )
    results = scanner.scan()
    assert len(results) == 1
    skills = results[0]["skills"]
    assert len(skills) == 2
    ids = {s["platform_id"] for s in skills}
    assert ids == {"claude-code", "cursor"}


def test_cancel_stops_scan(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    make_project_skill(project, ".claude/skills", "test-skill")
    cancel = threading.Event()
    cancel.set()  # pre-cancelled
    scanner = ProjectScanner(
        scan_roots=[{"path": str(tmp_path), "is_active": True}],
        platform_patterns=[("claude-code", "Claude Code", Path(".claude/skills"))],
        cancel_event=cancel,
    )
    results = scanner.scan()
    assert len(results) == 0
