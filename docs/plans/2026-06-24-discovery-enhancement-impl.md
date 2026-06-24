# Discovery Enhancement Implementation Plan

**Goal:** Build a full project-level skill discovery system with scan root management, deep recursive scanning, Obsidian vault support, SSE progress streaming, and skill import.

**Architecture:** Two-layer scan (existing global scan + new project discovery). New `scan_roots` and `discovered_skills` tables in the existing SQLite store. SSE via FastAPI `StreamingResponse` with scan running in a background thread. Import reuses existing `installer.py` centralize + install logic.

**Tech Stack:** Python 3.11+, FastAPI, SQLite (stdlib sqlite3), pytest, `sse-starlette` (optional, or hand-rolled SSE).

**Design Doc:** `docs/plans/2026-06-24-discovery-enhancement-design.md`

---

## Task 1: `scan_roots` Table + CRUD

**Files:**
- Modify: `backend/app/store.py` — add `scan_roots` table creation and CRUD methods
- Modify: `backend/app/models.py` — add `ScanRoot` dataclass
- Test: `backend/tests/test_scan_roots.py`

### Step 1: Write failing test

Create `backend/tests/test_scan_roots.py`:

```python
from __future__ import annotations

from pathlib import Path
from app.store import SkillStore


def test_scan_roots_table_created(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    roots = store.list_scan_roots()
    assert isinstance(roots, list)
    assert len(roots) == 0


def test_add_custom_scan_root(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    root = store.add_scan_root("/some/path", label="My Projects")
    assert root["path"] == "/some/path"
    assert root["label"] == "My Projects"
    assert root["is_active"] == 1
    assert root["is_builtin"] == 0
    assert root["id"] is not None


def test_add_duplicate_path_rejected(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    store.add_scan_root("/some/path", label="First")
    try:
        store.add_scan_root("/some/path", label="Second")
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate path should be rejected")


def test_update_scan_root_active(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    root = store.add_scan_root("/some/path", label="Test")
    store.update_scan_root(root["id"], is_active=False)
    roots = store.list_scan_roots()
    updated = [r for r in roots if r["id"] == root["id"]][0]
    assert updated["is_active"] == 0


def test_delete_custom_scan_root(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    root = store.add_scan_root("/some/path", label="Test")
    store.delete_scan_root(root["id"])
    assert len(store.list_scan_roots()) == 0


def test_cannot_delete_builtin_scan_root(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    # Manually insert a builtin root for testing
    store.add_scan_root("/builtin/path", label="Builtin", is_builtin=True)
    roots = store.list_scan_roots()
    builtin = [r for r in roots if r["is_builtin"] == 1][0]
    try:
        store.delete_scan_root(builtin["id"])
    except PermissionError:
        pass
    else:
        raise AssertionError("builtin scan root should not be deletable")


def test_default_scan_roots_for_home(tmp_path: Path) -> None:
    from app.discovery import default_scan_roots
    (tmp_path / "projects").mkdir()
    (tmp_path / "Documents").mkdir()
    roots = default_scan_roots(tmp_path)
    assert len(roots) >= 2
    active = [r for r in roots if r["is_active"]]
    assert len(active) >= 2  # projects and Documents exist
    labels = {r["label"] for r in active}
    assert "projects" in labels
```

### Step 2: Run test, confirm failure

Run: `cd backend && python -m pytest tests/test_scan_roots.py -v`
Expected: FAIL — `AttributeError: 'SkillStore' object has no attribute 'list_scan_roots'`

### Step 3: Add `ScanRoot` dataclass to `models.py`

Add after the existing dataclasses:

```python
@dataclass
class ScanRoot:
    path: str
    label: str
    is_active: bool = True
    is_builtin: bool = False
```

### Step 4: Add `scan_roots` table + CRUD to `store.py`

In `_init_db()`, add after the `discovered_agents` table creation:

```python
conn.execute(
    """
    CREATE TABLE IF NOT EXISTS scan_roots (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        path       TEXT NOT NULL UNIQUE,
        label      TEXT,
        is_active  INTEGER NOT NULL DEFAULT 1,
        is_builtin INTEGER NOT NULL DEFAULT 0,
        added_at   TEXT NOT NULL
    )
    """
)
```

Add CRUD methods to `SkillStore`:

```python
def list_scan_roots(self) -> list[dict[str, Any]]:
    with self._connect() as conn:
        rows = conn.execute("SELECT * FROM scan_roots ORDER BY is_builtin DESC, label").fetchall()
    return [dict(r) for r in rows]

def add_scan_root(self, path: str, label: str | None = None, is_builtin: bool = False) -> dict[str, Any]:
    resolved_label = label or Path(path).name
    with self._connect() as conn:
        try:
            conn.execute(
                "INSERT INTO scan_roots (path, label, is_active, is_builtin, added_at) VALUES (?, ?, ?, ?, ?)",
                (path, resolved_label, 1, int(is_builtin), datetime.now(UTC).isoformat()),
            )
            row = conn.execute("SELECT * FROM scan_roots WHERE path = ?", (path,)).fetchone()
        except sqlite3.IntegrityError:
            raise ValueError(f"scan root already exists: {path}")
    return dict(row)

def update_scan_root(self, root_id: int, label: str | None = None, is_active: bool | None = None) -> None:
    with self._connect() as conn:
        if label is not None:
            conn.execute("UPDATE scan_roots SET label = ? WHERE id = ?", (label, root_id))
        if is_active is not None:
            conn.execute("UPDATE scan_roots SET is_active = ? WHERE id = ?", (int(is_active), root_id))

def delete_scan_root(self, root_id: int) -> None:
    with self._connect() as conn:
        row = conn.execute("SELECT is_builtin FROM scan_roots WHERE id = ?", (root_id,)).fetchone()
        if row is None:
            raise KeyError(f"scan root not found: {root_id}")
        if row["is_builtin"]:
            raise PermissionError("cannot delete builtin scan root")
        conn.execute("DELETE FROM scan_roots WHERE id = ?", (root_id,))
```

### Step 5: Add `default_scan_roots()` to `discovery.py`

Add after existing functions:

```python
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
```

### Step 6: Run tests, confirm pass

Run: `cd backend && python -m pytest tests/test_scan_roots.py -v`
Expected: All 7 tests PASS

### Step 7: Commit

```bash
git add backend/app/models.py backend/app/store.py backend/app/discovery.py backend/tests/test_scan_roots.py
git commit -m "feat: add scan_roots table with CRUD and default roots"
```

---

## Task 2: Recursive Walker + Platform Pattern Matching

**Files:**
- Modify: `backend/app/discovery.py` — add `ProjectScanner` class with recursive walker
- Test: `backend/tests/test_project_scanner.py`

### Step 1: Write failing test

Create `backend/tests/test_project_scanner.py`:

```python
from __future__ import annotations

from pathlib import Path
from app.discovery import ProjectScanner
from app.platforms import builtin_platforms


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
    # node_modules at project level should be skipped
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
    assert len(results) == 1  # one project
    skills = results[0]["skills"]
    assert len(skills) == 2
    ids = {s["platform_id"] for s in skills}
    assert ids == {"claude-code", "cursor"}


def test_cancel_stops_scan(tmp_path: Path) -> None:
    import threading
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
```

### Step 2: Run test, confirm failure

Run: `cd backend && python -m pytest tests/test_project_scanner.py -v`
Expected: FAIL — `ImportError: cannot import name 'ProjectScanner'`

### Step 3: Implement `ProjectScanner` in `discovery.py`

Add to `discovery.py`:

```python
import threading
from dataclasses import dataclass, field

PROJECT_SCAN_SKIP_DIRS = frozenset({
    "node_modules", ".git", "target", "dist", "build",
    "__pycache__", ".cache", ".venv", "venv", ".next",
    ".nuxt", ".mypy_cache", ".pytest_cache", ".tox",
    ".idea", ".vscode",
})

MAX_SCAN_DEPTH = 8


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
        # Check for Obsidian vault first (handled in Task 4)
        if (current / ".obsidian").is_dir():
            self._scan_obsidian_vault(current, projects, seen)
            return
        # Check for platform patterns in this directory
        project_skills = self._check_platform_patterns(current)
        if project_skills:
            seen.add(current_str)
            projects.append({
                "project_path": current_str,
                "project_name": current.name,
                "skills": project_skills,
            })
        # Recurse into subdirectories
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
                })
        return skills

    def _scan_obsidian_vault(self, vault_dir: Path, projects: list[dict], seen: set[str]) -> None:
        # Placeholder for Task 4
        pass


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
    import re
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
```

### Step 4: Add `platform_patterns_from_registry()` helper

Add to `discovery.py`:

```python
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
```

### Step 5: Run tests, confirm pass

Run: `cd backend && python -m pytest tests/test_project_scanner.py -v`
Expected: All 7 tests PASS

### Step 6: Run full suite

Run: `cd backend && python -m pytest -q`
Expected: 22 passed (15 existing + 7 new)

### Step 7: Commit

```bash
git add backend/app/discovery.py backend/tests/test_project_scanner.py
git commit -m "feat: add ProjectScanner with recursive walker and platform pattern matching"
```

---

## Task 3: `discovered_skills` Table + Persistence + Reconciliation

**Files:**
- Modify: `backend/app/store.py` — add `discovered_skills` table and methods
- Modify: `backend/app/discovery.py` — add reconciliation logic
- Test: `backend/tests/test_discovered_skills.py`

### Step 1: Write failing test

Create `backend/tests/test_discovered_skills.py`:

```python
from __future__ import annotations

from pathlib import Path
from app.store import SkillStore


def test_discovered_skills_table_created(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    skills = store.list_discovered_skills()
    assert isinstance(skills, list)
    assert len(skills) == 0


def test_upsert_and_get_discovered_skill(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    store.upsert_discovered_skill({
        "id": "claude-code__my-project__test-skill",
        "name": "Test Skill",
        "description": "A test",
        "file_path": "/some/path/SKILL.md",
        "dir_path": "/some/path",
        "platform_id": "claude-code",
        "project_path": "/some/project",
        "project_name": "project",
    })
    skills = store.list_discovered_skills()
    assert len(skills) == 1
    assert skills[0]["name"] == "Test Skill"


def test_delete_discovered_skill(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    store.upsert_discovered_skill({
        "id": "test-id", "name": "Test", "description": None,
        "file_path": "/a", "dir_path": "/b",
        "platform_id": "x", "project_path": "/c", "project_name": "c",
    })
    store.delete_discovered_skill("test-id")
    assert len(store.list_discovered_skills()) == 0


def test_reconcile_removes_stale_records(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    # Create a project dir that exists
    project = tmp_path / "project"
    project.mkdir()
    # Insert two discovered skills under this root
    store.upsert_discovered_skill({
        "id": "skill-a", "name": "A", "description": None,
        "file_path": str(project / "a.md"), "dir_path": str(project / "skill-a"),
        "platform_id": "claude-code", "project_path": str(project), "project_name": "project",
    })
    store.upsert_discovered_skill({
        "id": "skill-b", "name": "B", "description": None,
        "file_path": str(project / "b.md"), "dir_path": str(project / "skill-b"),
        "platform_id": "claude-code", "project_path": str(project), "project_name": "project",
    })
    # Reconcile: skill-a still found, skill-b not found
    store.reconcile_discovered_skills(
        scan_root_path=str(tmp_path),
        found_skill_ids=["skill-a"],
    )
    skills = store.list_discovered_skills()
    assert len(skills) == 1
    assert skills[0]["id"] == "skill-a"


def test_reconcile_ignores_other_roots(tmp_path: Path) -> None:
    store = SkillStore(tmp_path / "workbench.sqlite")
    other_root = tmp_path / "other"
    other_root.mkdir()
    store.upsert_discovered_skill({
        "id": "other-skill", "name": "Other", "description": None,
        "file_path": str(other_root / "a.md"), "dir_path": str(other_root / "skill"),
        "platform_id": "x", "project_path": str(other_root), "project_name": "other",
    })
    # Reconcile a different root — should not touch other-skill
    store.reconcile_discovered_skills(
        scan_root_path=str(tmp_path / "scanned"),
        found_skill_ids=[],
    )
    assert len(store.list_discovered_skills()) == 1
```

### Step 2: Run test, confirm failure

Run: `cd backend && python -m pytest tests/test_discovered_skills.py -v`
Expected: FAIL — `AttributeError: 'SkillStore' object has no attribute 'list_discovered_skills'`

### Step 3: Add `discovered_skills` table to `store.py`

In `_init_db()`, add:

```python
conn.execute(
    """
    CREATE TABLE IF NOT EXISTS discovered_skills (
        id             TEXT PRIMARY KEY,
        name           TEXT NOT NULL,
        description    TEXT,
        file_path      TEXT NOT NULL,
        dir_path       TEXT NOT NULL,
        platform_id    TEXT NOT NULL,
        project_path   TEXT NOT NULL,
        project_name   TEXT NOT NULL,
        discovered_at  TEXT NOT NULL
    )
    """
)
```

Add methods:

```python
def upsert_discovered_skill(self, skill: dict[str, Any]) -> None:
    with self._connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO discovered_skills
            (id, name, description, file_path, dir_path, platform_id,
             project_path, project_name, discovered_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (skill["id"], skill["name"], skill.get("description"),
             skill["file_path"], skill["dir_path"], skill["platform_id"],
             skill["project_path"], skill["project_name"],
             datetime.now(UTC).isoformat()),
        )

def list_discovered_skills(self) -> list[dict[str, Any]]:
    with self._connect() as conn:
        rows = conn.execute("SELECT * FROM discovered_skills ORDER BY project_name, name").fetchall()
    return [dict(r) for r in rows]

def get_discovered_skill(self, skill_id: str) -> dict[str, Any] | None:
    with self._connect() as conn:
        row = conn.execute("SELECT * FROM discovered_skills WHERE id = ?", (skill_id,)).fetchone()
    return dict(row) if row else None

def delete_discovered_skill(self, skill_id: str) -> None:
    with self._connect() as conn:
        conn.execute("DELETE FROM discovered_skills WHERE id = ?", (skill_id,))

def reconcile_discovered_skills(self, scan_root_path: str, found_skill_ids: list[str]) -> None:
    with self._connect() as conn:
        all_rows = conn.execute(
            "SELECT id, project_path FROM discovered_skills"
        ).fetchall()
        found_set = set(found_skill_ids)
        for row in all_rows:
            if row["id"] in found_set:
                continue
            if not row["project_path"].startswith(scan_root_path):
                continue
            conn.execute("DELETE FROM discovered_skills WHERE id = ?", (row["id"],))
```

### Step 4: Run tests, confirm pass

Run: `cd backend && python -m pytest tests/test_discovered_skills.py -v`
Expected: All 5 tests PASS

### Step 5: Commit

```bash
git add backend/app/store.py backend/tests/test_discovered_skills.py
git commit -m "feat: add discovered_skills table with persistence and reconciliation"
```

---

## Task 4: Obsidian Vault Detection and Special Scan

**Files:**
- Modify: `backend/app/discovery.py` — implement `_scan_obsidian_vault` and FNV-1a hash
- Test: `backend/tests/test_obsidian.py`

### Step 1: Write failing test

Create `backend/tests/test_obsidian.py`:

```python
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
    # Should appear as Obsidian vault, not as regular Claude project
    assert len(results) == 1
    assert results[0]["skills"][0]["platform_id"] == "obsidian"
```

### Step 2: Run test, confirm failure

Run: `cd backend && python -m pytest tests/test_obsidian.py -v`
Expected: FAIL — `ImportError: cannot import name 'fnv1a_path_hash'`

### Step 3: Implement Obsidian support in `discovery.py`

Add the hash function and implement `_scan_obsidian_vault`:

```python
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
```

Replace the placeholder `_scan_obsidian_vault` in `ProjectScanner`:

```python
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
            }
    if selected:
        seen.add(vault_str)
        projects.append({
            "project_path": vault_str,
            "project_name": vault_dir.name,
            "skills": list(selected.values()),
        })
```

### Step 4: Run tests, confirm pass

Run: `cd backend && python -m pytest tests/test_obsidian.py -v`
Expected: All 4 tests PASS

### Step 5: Run full suite

Run: `cd backend && python -m pytest -q`
Expected: 26 passed

### Step 6: Commit

```bash
git add backend/app/discovery.py backend/tests/test_obsidian.py
git commit -m "feat: add Obsidian vault detection with priority rules and FNV-1a ID"
```

---

## Task 5: SSE Endpoint + Cancel Mechanism

**Files:**
- Modify: `backend/app/main.py` — add scan root CRUD endpoints and SSE project scan
- Create: `backend/app/project_discovery.py` — SSE handler and orchestration
- Test: `backend/tests/test_sse_endpoints.py`

### Step 1: Write failing test

Create `backend/tests/test_sse_endpoints.py`:

```python
from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("HOME", str(tmp_path))
    from app import main
    # Reset module-level state for isolation
    main.store = main.SkillStore(tmp_path / "workbench.sqlite")
    main.registry = main.SkillRegistry(main.builtin_platforms(), store=main.store)
    main.installer = main.SkillInstaller(main.registry)
    return TestClient(main.app)


def test_scan_roots_crud(tmp_path: Path, monkeypatch) -> None:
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
    # Disable
    resp = client.put(f"/api/scan-roots/{root['id']}", json={"is_active": False})
    assert resp.status_code == 200
    # Delete
    resp = client.delete(f"/api/scan-roots/{root['id']}")
    assert resp.status_code == 200
    assert client.get("/api/scan-roots").json() == []


def test_project_scan_sse(tmp_path: Path, monkeypatch) -> None:
    # Set up a project with a skill
    project = tmp_path / "projects" / "my-app"
    project.mkdir(parents=True)
    skill_dir = project / ".claude" / "skills" / "test-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: Test Skill\ndescription: For testing.\n---\n\n# Test\n", encoding="utf-8"
    )
    client = _make_client(tmp_path, monkeypatch)
    # Add scan root
    client.post("/api/scan-roots", json={"path": str(tmp_path / "projects"), "label": "Projects"})
    # Trigger SSE scan
    with client.stream("GET", "/api/discover/projects") as resp:
        assert resp.status_code == 200
        events = []
        for line in resp.iter_lines():
            if line.startswith("data: "):
                import json
                events.append(json.loads(line[6:]))
            if len(events) >= 3:
                break
    # Should have received at least progress and complete
    assert any("percent" in e for e in events) or any("total_projects" in e for e in events)


def test_project_results_cached(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    resp = client.get("/api/discover/projects/results")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
```

### Step 2: Run test, confirm failure

Run: `cd backend && python -m pytest tests/test_sse_endpoints.py -v`
Expected: FAIL — endpoint not found (404)

### Step 3: Create `project_discovery.py` orchestration module

Create `backend/app/project_discovery.py`:

```python
from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path
from typing import AsyncGenerator

from .discovery import ProjectScanner, platform_patterns_from_registry
from .store import SkillStore


async def stream_project_scan(
    store: SkillStore,
    scan_roots: list[dict],
    platforms: list,
    cancel_event: threading.Event,
) -> AsyncGenerator[str, None]:
    event_queue: asyncio.Queue[dict | None] = asyncio.Queue()
    found_skill_ids: list[str] = []
    completed_roots: list[str] = []

    def run_scan() -> None:
        scanner = ProjectScanner(
            scan_roots=scan_roots,
            platform_patterns=platform_patterns_from_registry(platforms),
            cancel_event=cancel_event,
        )
        results = scanner.scan()
        for project in results:
            for skill in project["skills"]:
                found_skill_ids.append(skill["id"])
                store.upsert_discovered_skill(skill)
            event_queue.put_nowait({
                "event": "found",
                "data": project,
            })
        for root_info in scan_roots:
            if root_info.get("is_active", True) and not cancel_event.is_set():
                completed_roots.append(root_info["path"])
        event_queue.put_nowait({
            "event": "complete",
            "data": {
                "total_projects": len(results),
                "total_skills": sum(len(p["skills"]) for p in results),
            },
        })
        event_queue.put_nowait(None)

    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, run_scan)

    while True:
        item = await event_queue.get()
        if item is None:
            break
        yield f"event: {item['event']}\ndata: {json.dumps(item['data'])}\n\n"

    # Reconciliation for completed roots
    for root_path in completed_roots:
        store.reconcile_discovered_skills(root_path, found_skill_ids)
```

### Step 4: Add endpoints to `main.py`

Add imports:

```python
from .project_discovery import stream_project_scan
from fastapi.responses import StreamingResponse
from fastapi import Request
```

Add Pydantic models:

```python
class ScanRootRequest(BaseModel):
    path: str
    label: str | None = None

class ScanRootUpdate(BaseModel):
    label: str | None = None
    is_active: bool | None = None

class ImportDiscoveredRequest(BaseModel):
    skill_id: str
    target: str  # "central" or agent_id
    method: str = "auto"
```

Add scan root CRUD endpoints:

```python
@app.get("/api/scan-roots")
def list_scan_roots() -> list[dict]:
    return store.list_scan_roots()

@app.post("/api/scan-roots")
def add_scan_root(req: ScanRootRequest) -> dict:
    try:
        return store.add_scan_root(req.path, req.label)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

@app.put("/api/scan-roots/{root_id}")
def update_scan_root(root_id: int, req: ScanRootUpdate) -> dict:
    try:
        store.update_scan_root(root_id, label=req.label, is_active=req.is_active)
        roots = store.list_scan_roots()
        return next(r for r in roots if r["id"] == root_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.delete("/api/scan-roots/{root_id}")
def delete_scan_root(root_id: int) -> dict:
    try:
        store.delete_scan_root(root_id)
        return {"status": "deleted"}
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
```

Add project discovery endpoints:

```python
_cancel_event = threading.Event()

@app.get("/api/discover/projects")
async def scan_projects(request: Request) -> StreamingResponse:
    _cancel_event.clear()
    roots = store.list_scan_roots()
    if not roots:
        from .discovery import default_scan_roots
        roots = default_scan_roots(Path.home())
    return StreamingResponse(
        stream_project_scan(store, roots, list(registry.platforms.values()), _cancel_event),
        media_type="text/event-stream",
    )

@app.post("/api/discover/projects/cancel")
def cancel_scan() -> dict:
    _cancel_event.set()
    return {"status": "cancelled"}

@app.get("/api/discover/projects/results")
def get_discovered_results() -> list[dict]:
    return store.list_discovered_skills()
```

### Step 5: Run tests, confirm pass

Run: `cd backend && python -m pytest tests/test_sse_endpoints.py -v`
Expected: All 3 tests PASS

### Step 6: Run full suite

Run: `cd backend && python -m pytest -q`
Expected: 29 passed

### Step 7: Commit

```bash
git add backend/app/project_discovery.py backend/app/main.py backend/tests/test_sse_endpoints.py
git commit -m "feat: add SSE project scan endpoint with cancel and scan root CRUD"
```

---

## Task 6: Import Endpoint

**Files:**
- Modify: `backend/app/main.py` — add import endpoint
- Test: `backend/tests/test_import_discovered.py`

### Step 1: Write failing test

Create `backend/tests/test_import_discovered.py`:

```python
from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient


def _setup(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("HOME", str(tmp_path))
    from app import main
    main.store = main.SkillStore(tmp_path / "workbench.sqlite")
    main.registry = main.SkillRegistry(main.builtin_platforms(), store=main.store)
    main.installer = main.SkillInstaller(main.registry)
    return TestClient(main.app)


def test_import_to_central(tmp_path: Path, monkeypatch) -> None:
    client = _setup(tmp_path, monkeypatch)
    # Create a source skill in a project
    project_skill = tmp_path / "projects" / "app" / ".claude" / "skills" / "import-me"
    project_skill.mkdir(parents=True)
    (project_skill / "SKILL.md").write_text(
        "---\nname: Import Me\ndescription: To central.\n---\n\n# Import\n", encoding="utf-8"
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


def test_import_unknown_skill_returns_404(tmp_path: Path, monkeypatch) -> None:
    client = _setup(tmp_path, monkeypatch)
    resp = client.post("/api/discover/projects/import", json={
        "skill_id": "nonexistent",
        "target": "central",
    })
    assert resp.status_code == 404
```

### Step 2: Run test, confirm failure

Run: `cd backend && python -m pytest tests/test_import_discovered.py -v`
Expected: FAIL — 404 (endpoint not found)

### Step 3: Add import endpoint to `main.py`

```python
@app.post("/api/discover/projects/import")
def import_discovered_skill(req: ImportDiscoveredRequest) -> dict:
    discovered = store.get_discovered_skill(req.skill_id)
    if not discovered:
        raise HTTPException(status_code=404, detail=f"discovered skill not found: {req.skill_id}")
    source_dir = Path(discovered["dir_path"])
    skill_dir_name = source_dir.name

    if req.target == "central":
        central_root = registry.central_root.expanduser()
        central_root.mkdir(parents=True, exist_ok=True)
        target_dir = central_root / skill_dir_name
        if target_dir.exists():
            raise HTTPException(status_code=409, detail=f"skill '{skill_dir_name}' already in central")
        from .installer import copy_tree
        copy_tree(source_dir, target_dir)
        store.delete_discovered_skill(req.skill_id)
        registry.scan()
        return {"skill_id": skill_dir_name, "target": "central", "path": str(target_dir)}

    # Install to a specific agent
    try:
        platform = registry.get_platform(req.target)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"unknown agent: {req.target}")
    target_root = Path(platform.global_skills_dir).expanduser()
    target_root.mkdir(parents=True, exist_ok=True)
    target_path = target_root / skill_dir_name
    if target_path.exists() or target_path.is_symlink():
        raise HTTPException(status_code=409, detail=f"already installed to {req.target}")
    # Centralize first
    central_root = registry.central_root.expanduser()
    central_root.mkdir(parents=True, exist_ok=True)
    canonical = central_root / skill_dir_name
    if not canonical.exists():
        from .installer import copy_tree
        copy_tree(source_dir, canonical)
    # Symlink to target
    from .installer import relative_symlink_target
    rel = relative_symlink_target(target_root, canonical)
    try:
        target_path.symlink_to(rel, target_is_directory=True)
        mode = "symlink"
    except OSError:
        from .installer import copy_tree
        copy_tree(canonical, target_path)
        mode = "copy"
    from .models import InstallRecord
    record = InstallRecord(skill_dir_name, req.target, str(target_path), mode, str(canonical) if mode == "symlink" else None)
    store.upsert_installation(record)
    registry.scan()
    return {"skill_id": skill_dir_name, "target": req.target, "mode": mode, "path": str(target_path)}
```

### Step 4: Run tests, confirm pass

Run: `cd backend && python -m pytest tests/test_import_discovered.py -v`
Expected: All 2 tests PASS

### Step 5: Run full suite

Run: `cd backend && python -m pytest -q`
Expected: 31 passed

### Step 6: Commit

```bash
git add backend/app/main.py backend/tests/test_import_discovered.py
git commit -m "feat: add discovered skill import to central or platform"
```

---

## Task 7: Frontend Discover Page Update

**Files:**
- Modify: `web/static/app.js` — update Discover page with scan root management + SSE scan
- Modify: `web/static/index.html` — add navigation item if needed

### Step 1: Update Discover page in `app.js`

Replace the existing Discover page rendering with:

```javascript
// In the route/page rendering section, update the discover page:

async function renderDiscover() {
  const [rootsResp, resultsResp] = await Promise.all([
    fetch(`${API}/scan-roots`),
    fetch(`${API}/discover/projects/results`),
  ]);
  const roots = await rootsResp.json();
  const discovered = await resultsResp.json();

  return `
    <h2>Project Discovery</h2>
    <section>
      <h3>Scan Roots</h3>
      <div id="scan-roots-list">
        ${roots.map(r => `
          <div class="scan-root-item" style="display:flex;align-items:center;gap:8px;margin:4px 0">
            <input type="checkbox" ${r.is_active ? 'checked' : ''}
              onchange="toggleScanRoot(${r.id}, this.checked)">
            <strong>${r.label || r.path}</strong>
            <span style="color:#888;font-size:12px">${r.path}</span>
            ${r.is_builtin ? '<span class="badge">builtin</span>' : `<button onclick="deleteScanRoot(${r.id})" style="margin-left:auto">✕</button>`}
          </div>
        `).join('')}
      </div>
      <div style="margin-top:8px;display:flex;gap:8px">
        <input id="new-root-path" placeholder="/path/to/projects" style="flex:1;padding:6px;border:1px solid #ddd;border-radius:6px">
        <button onclick="addScanRoot()">Add Root</button>
      </div>
    </section>
    <section style="margin-top:24px">
      <h3>Project Scan</h3>
      <button id="scan-btn" onclick="startProjectScan()">Scan Projects</button>
      <button onclick="cancelProjectScan()" style="margin-left:8px">Cancel</button>
      <div id="scan-progress" style="margin-top:8px"></div>
    </section>
    <section style="margin-top:24px">
      <h3>Discovered Skills (${discovered.length})</h3>
      ${discovered.length === 0 ? '<p>No project skills discovered yet. Add scan roots and run a scan.</p>' :
        discovered.map(s => `
          <div class="card" style="margin:8px 0;padding:12px">
            <div style="display:flex;justify-content:space-between">
              <strong>${s.name}</strong>
              <span class="badge">${s.platform_id}</span>
            </div>
            <p style="color:#666;font-size:13px">${s.description || ''}</p>
            <div style="font-size:12px;color:#999">${s.project_name} — ${s.dir_path}</div>
            <button onclick="importSkill('${s.id}', 'central')" style="margin-top:4px">Import to Central</button>
          </div>
        `).join('')}
    </section>
  `;
}

// Add helper functions:
window.toggleScanRoot = async (id, active) => {
  await fetch(`${API}/scan-roots/${id}`, { method: 'PUT', headers: {'Content-Type':'application/json'}, body: JSON.stringify({is_active: active}) });
  route();
};

window.deleteScanRoot = async (id) => {
  await fetch(`${API}/scan-roots/${id}`, { method: 'DELETE' });
  route();
};

window.addScanRoot = async () => {
  const path = document.getElementById('new-root-path').value.trim();
  if (!path) return;
  await fetch(`${API}/scan-roots`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({path}) });
  route();
};

let scanSource = null;
window.startProjectScan = () => {
  const prog = document.getElementById('scan-progress');
  prog.innerHTML = 'Scanning...';
  scanSource = new EventSource(`${API}/discover/projects`);
  scanSource.addEventListener('progress', (e) => {
    const d = JSON.parse(e.data);
    prog.innerHTML = `<progress value="${d.percent}" max="100"></progress> ${d.percent}% — ${d.current_path} (${d.skills_found} skills, ${d.projects_found} projects)`;
  });
  scanSource.addEventListener('found', (e) => {
    const d = JSON.parse(e.data);
    prog.innerHTML += `<br>Found: ${d.project_name} (${d.skills.length} skills)`;
  });
  scanSource.addEventListener('complete', (e) => {
    const d = JSON.parse(e.data);
    prog.innerHTML = `✓ Done: ${d.total_projects} projects, ${d.total_skills} skills`;
    scanSource.close();
    setTimeout(route, 1000);
  });
  scanSource.onerror = () => { scanSource.close(); prog.innerHTML = 'Scan cancelled or error.'; };
};

window.cancelProjectScan = () => {
  if (scanSource) { scanSource.close(); scanSource = null; }
  fetch(`${API}/discover/projects/cancel`, { method: 'POST' });
};

window.importSkill = async (skillId, target) => {
  const resp = await fetch(`${API}/discover/projects/import`, {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ skill_id: skillId, target }),
  });
  if (resp.ok) {
    alert('Imported successfully!');
    route();
  } else {
    const err = await resp.json();
    alert('Import failed: ' + err.detail);
  }
};
```

### Step 2: Update `route()` to call `renderDiscover`

Ensure the route handler for `#/discover` calls `renderDiscover()` instead of the old function.

### Step 3: Test manually

Run: `cd backend && python -m uvicorn app.main:app --port 8717`
Open: `http://127.0.0.1:8717/#/discover`
Verify: Scan roots panel, add root, toggle, scan button, progress display, discovered skills list, import button.

### Step 4: Commit

```bash
git add web/static/app.js web/static/index.html
git commit -m "feat: update Discover page with scan root management and SSE scan"
```

---

## Final Verification

Run full test suite:

```bash
cd backend && python -m pytest -q
```

Expected: **31 passed** (15 original + 7 scan roots + 7 project scanner + 5 discovered skills + 4 obsidian + 3 SSE + 2 import)
