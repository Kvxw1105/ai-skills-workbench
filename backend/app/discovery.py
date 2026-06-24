from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

SKIP_DIRS = frozenset({
    "node_modules", ".git", "target", "dist", "build", "__pycache__",
    ".cache", ".venv", "venv", ".next", ".nuxt", ".mypy_cache",
    ".pytest_cache", ".tox", ".idea", ".vscode", ".gem", ".npm",
    ".local", ".config", ".cargo", ".rustup", ".nvm",
    ".Trash", ".DS_Store", "Applications", "Desktop", "Documents",
    "Downloads", "Library", "Music", "Pictures", "Public", "Videos",
})

BUILTIN_AGENT_DIRS: set[str] = set()


def set_builtin_dirs(dirs: list[str]) -> None:
    BUILTIN_AGENT_DIRS.clear()
    BUILTIN_AGENT_DIRS.update(dirs)


def should_skip_dir(name: str) -> bool:
    """Skip known-heavy directories. Does NOT skip all dot-dirs --
    many agent dirs are hidden (.cursor etc)."""
    return name in SKIP_DIRS


AGENT_ID_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,48}[a-zA-Z0-9]$")


def infer_agent_id(dir_name: str) -> Optional[str]:
    """Derive a safe agent id from a directory path component."""
    cleaned = re.sub(r"[^a-zA-Z0-9._-]", "-", dir_name.strip().lower()).strip("-")
    cleaned = cleaned.lstrip(".")  # hidden dirs (.my-agent) -> my-agent
    if len(cleaned) < 1 or len(cleaned) > 50:
        return None
    if not AGENT_ID_PATTERN.match(cleaned):
        return None
    return cleaned


def infer_display_name(dir_name: str) -> str:
    name = dir_name.replace("-", " ").replace("_", " ").strip()
    return name.title() if name else dir_name


def scan_home_for_agents(home: Path) -> list[dict]:
    """Scan home one level deep for directories with skills/ containing SKILL.md."""
    candidates: list[dict] = []
    seen: set[Path] = set()
    if not home.exists():
        return candidates

    for entry in sorted(home.iterdir()):
        if not entry.is_dir():
            continue
        if should_skip_dir(entry.name):
            continue

        skills_dir = entry / "skills"
        if not skills_dir.exists() or not skills_dir.is_dir():
            continue

        try:
            resolved = skills_dir.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
        except OSError:
            continue

        skill_count = count_skills(skills_dir)
        if skill_count == 0:
            continue

        agent_id = infer_agent_id(entry.name)
        if agent_id is None:
            continue

        resolved_str = str(resolved)
        if resolved_str in BUILTIN_AGENT_DIRS:
            continue

        candidates.append({
            "agent_id": agent_id,
            "display_name": infer_display_name(entry.name.lstrip(".")),
            "global_skills_dir": str(skills_dir),
            "resolved_path": resolved_str,
            "skill_count": skill_count,
            "confirmed": False,
        })

    return candidates


def count_skills(skills_dir: Path, max_depth: int = 3, _depth: int = 0) -> int:
    if _depth > max_depth:
        return 0
    count = 0
    try:
        for entry in sorted(skills_dir.iterdir()):
            if not entry.is_dir():
                continue
            if entry.name in SKIP_DIRS:
                continue
            if (entry / "SKILL.md").exists():
                count += 1
            elif _depth < max_depth and not entry.is_symlink():
                count += count_skills(entry, max_depth, _depth + 1)
    except (OSError, PermissionError):
        pass
    return count


DEFAULT_SCAN_ROOT_CANDIDATES = [
    ("projects", "projects"),
    ("Documents", "Documents"),
    ("Desktop", "Desktop"),
    ("Developer", "Developer"),
    ("work", "work"),
    ("src", "src"),
    ("code", "code"),
    ("repos", "repos"),
]


def default_scan_roots(home: Path) -> list[dict]:
    roots = []
    for dirname, label in DEFAULT_SCAN_ROOT_CANDIDATES:
        full_path = home / dirname
        roots.append({
            "path": str(full_path),
            "label": label,
            "is_active": full_path.is_dir(),
            "is_builtin": True,
        })
    return roots
