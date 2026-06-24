from __future__ import annotations

import re
import threading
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


PROJECT_SCAN_SKIP_DIRS = frozenset({
    "node_modules", ".git", "target", "dist", "build",
    "__pycache__", ".cache", ".venv", "venv", ".next",
    ".nuxt", ".mypy_cache", ".pytest_cache", ".tox",
    ".idea", ".vscode",
})

MAX_SCAN_DEPTH = 8

OBSIDIAN_PLATFORM_ID = "obsidian"
OBSIDIAN_PLATFORM_NAME = "Obsidian"
OBSIDIAN_SCAN_SOURCES = [
    Path(".skills"),
    Path(".agents/skills"),
    Path(".claude/skills"),
]


def fnv1a_path_hash(path: str) -> str:
    h = 0xCBF29CE484222325
    for byte in path.encode("utf-8"):
        h ^= byte
        h = (h * 0x00000100000001B3) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def _find_skill_md(skill_dir: Path) -> Path | None:
    for name in ("SKILL.md", "skill.md"):
        candidate = skill_dir / name
        if candidate.exists() and candidate.is_file():
            return candidate
    md_files = sorted(skill_dir.glob("*.md"))
    return md_files[0] if md_files else None


def _parse_skill_md(skill_md: Path) -> tuple[str | None, str | None]:
    try:
        content = skill_md.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None, None
    match = re.match(r"\A---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    if not match:
        return None, None
    name = None
    description = None
    for line in match.group(1).splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip().strip('"').strip("'")
        if key.strip() == "name":
            name = value
        elif key.strip() == "description":
            description = value
    return name, description


def platform_patterns_from_registry(platforms: list) -> list[tuple[str, str, Path]]:
    patterns = []
    seen: set[Path] = set()
    for p in platforms:
        if p.id == "central" or not p.project_skills_dir:
            continue
        rel = Path(p.project_skills_dir)
        if rel in seen:
            continue
        seen.add(rel)
        patterns.append((p.id, p.display_name, rel))
    return patterns


class ProjectScanner:
    def __init__(
        self,
        scan_roots: list[dict],
        platform_patterns: list[tuple[str, str, Path]],
        max_depth: int = MAX_SCAN_DEPTH,
        cancel_event: threading.Event | None = None,
    ) -> None:
        self.scan_roots = scan_roots
        self.platform_patterns = platform_patterns
        self.max_depth = max_depth
        self.cancel = cancel_event or threading.Event()

    def scan(self) -> list[dict]:
        projects: list[dict] = []
        seen_project_paths: set[str] = set()
        for root_info in self.scan_roots:
            if not root_info.get("is_active", True):
                continue
            root_path = Path(root_info["path"])
            if not root_path.is_dir():
                continue
            self._scan_root(root_path, projects, seen_project_paths)
        return projects

    def _scan_root(self, root: Path, projects: list[dict], seen: set[str]) -> None:
        self._walk(root, projects, seen, depth=0)

    def _walk(self, current: Path, projects: list[dict], seen: set[str], depth: int) -> None:
        if depth > self.max_depth or self.cancel.is_set():
            return
        current_str = str(current)
        if current_str in seen:
            return
        if (current / ".obsidian").is_dir():
            self._scan_obsidian_vault(current, projects, seen)
            return
        project_skills = self._check_platform_patterns(current)
        if project_skills:
            seen.add(current_str)
            projects.append({
                "project_path": current_str,
                "project_name": current.name,
                "skills": project_skills,
            })
        try:
            entries = sorted(current.iterdir())
        except (OSError, PermissionError):
            return
        for entry in entries:
            if self.cancel.is_set():
                break
            if not entry.is_dir():
                continue
            name = entry.name
            if name in PROJECT_SCAN_SKIP_DIRS:
                continue
            if depth == 0 and name.startswith("."):
                continue
            self._walk(entry, projects, seen, depth + 1)

    def _check_platform_patterns(self, project_dir: Path) -> list[dict]:
        skills: list[dict] = []
        seen_patterns: set[Path] = set()
        for platform_id, display_name, rel_pattern in self.platform_patterns:
            if rel_pattern in seen_patterns:
                continue
            seen_patterns.add(rel_pattern)
            skill_root = project_dir / rel_pattern
            if not skill_root.is_dir():
                continue
            for entry in sorted(skill_root.iterdir()):
                if not entry.is_dir():
                    continue
                skill_md = _find_skill_md(entry)
                if not skill_md:
                    continue
                name, description = _parse_skill_md(skill_md)
                project_slug = project_dir.name.lower().replace(" ", "-")
                skill_id = entry.name
                qualified_id = f"{platform_id}__{project_slug}__{skill_id}"
                skills.append({
                    "id": qualified_id,
                    "name": name or skill_id,
                    "description": description,
                    "file_path": str(skill_md),
                    "dir_path": str(entry),
                    "platform_id": platform_id,
                    "platform_name": display_name,
                    "project_path": str(project_dir),
                    "project_name": project_dir.name,
                })
        return skills

    def _scan_obsidian_vault(self, vault_dir: Path, projects: list[dict], seen: set[str]) -> None:
        vault_str = str(vault_dir)
        if vault_str in seen:
            return
        vault_hash = fnv1a_path_hash(vault_str)
        selected: dict[str, dict] = {}
        for rel_source in OBSIDIAN_SCAN_SOURCES:
            source_dir = vault_dir / rel_source
            if not source_dir.is_dir():
                continue
            for entry in sorted(source_dir.iterdir()):
                if not entry.is_dir():
                    continue
                skill_md = _find_skill_md(entry)
                if not skill_md:
                    continue
                skill_id = entry.name
                if skill_id in selected:
                    continue
                name, description = _parse_skill_md(skill_md)
                qualified_id = f"{OBSIDIAN_PLATFORM_ID}__{vault_hash}__{skill_id}"
                selected[skill_id] = {
                    "id": qualified_id,
                    "name": name or skill_id,
                    "description": description,
                    "file_path": str(skill_md),
                    "dir_path": str(entry),
                    "platform_id": OBSIDIAN_PLATFORM_ID,
                    "platform_name": OBSIDIAN_PLATFORM_NAME,
                    "project_path": vault_str,
                    "project_name": vault_dir.name,
                }
        if selected:
            seen.add(vault_str)
            projects.append({
                "project_path": vault_str,
                "project_name": vault_dir.name,
                "skills": list(selected.values()),
            })
