# Discovery Enhancement Design

> 2026-06-24 | Status: Approved | Phase: Discovery Enhancement

## Context

The current `discovery.py` performs a shallow one-level scan of the home directory, looking for directories containing a `skills/` subdirectory with at least one SKILL.md. This is insufficient for discovering project-level skills scattered across user projects.

The reference project (skills-manage v0.10.0) has a rich discovery system with: scan root management, deep recursive project scanning, Obsidian vault support, cancellable scans with progress events, and cache reconciliation. This design adapts those patterns for our Python/FastAPI stack.

## Data Model

### New Table: `scan_roots`

```sql
CREATE TABLE IF NOT EXISTS scan_roots (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    path       TEXT NOT NULL UNIQUE,
    label      TEXT,
    is_active  BOOLEAN NOT NULL DEFAULT 1,
    is_builtin BOOLEAN NOT NULL DEFAULT 0,
    added_at   TEXT NOT NULL
);
```

- Default candidates generated from home directory: `~/projects`, `~/Documents`, `~/Desktop`, `~/Developer`, `~/work`, `~/src`, `~/code`, `~/repos`
- Only directories that exist on disk are marked `is_active = 1`
- Builtin roots cannot be deleted, only disabled
- Custom roots added by user can be deleted

### New Table: `discovered_skills`

```sql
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
);
```

- Composite ID format: `{platform_id}__{project_slug}__{skill_id}`
- For Obsidian: `obsidian__{path_hash_16hex}__{skill_id}`
- `project_slug` is derived from project directory name (lowercase, spaces→hyphens)

### Existing Tables: No Changes

- `discovered_agents` (already exists) remains unchanged — it tracks unknown Agent platforms, not project-level skills
- `skills`, `installations` remain unchanged

## Scan Engine

### Two-Layer Architecture

**Layer 1: Global Platform Scan** (existing, `skill_registry.py`)
- Scans each RuntimeTarget's `global_skills_dir`
- Shallow (one level deep)
- Produces SkillAsset records in `skills` table
- No changes

**Layer 2: Project-Level Discovery** (new, extends `discovery.py`)
- Scans user-configured scan roots recursively
- Produces `discovered_skills` records

### Recursive Walker Rules

- **Max depth**: 8 levels
- **Always skip**: `node_modules`, `.git`, `target`, `build`, `dist`, `.cache`, `__pycache__`, `.venv`, `.next`, `.idea`, `.vscode`
- **Depth 0**: Skip hidden directories (dot-prefixed) — these are user config dirs, not projects
- **Depth > 0**: Allow hidden directories — platform dirs like `.claude/skills/` are hidden
- **Cancel check**: Check `threading.Event` flag before each directory entry
- **Deduplication**: Track seen project paths to avoid duplicates across overlapping scan roots

### Platform Pattern Matching

- Derive relative path patterns from `project_skills_dir` field in platforms registry
- Example: Claude Code's `project_skills_dir` is `.claude/skills`, so check `project_dir/.claude/skills/` for each project directory
- Dedup: Same relative pattern matched only once even if multiple platforms share it

### Obsidian Vault Handling

- **Detection**: Directory contains `.obsidian` subdirectory
- **Scan priority**: `.skills/` > `.agents/skills/` > `.claude/skills/` — first match wins per skill ID
- **ID generation**: `obsidian__{fnv1a_hash_of_vault_path}__{skill_id}`
- **Vaults are exclusive**: An Obsidian vault is treated as a single discovery project; its inner `.agents/skills/` or `.claude/skills/` are NOT also treated as regular platform projects

### Reconciliation

- After a complete scan of a root, compare `discovered_skills` rows whose `project_path` falls under that root
- If `dir_path` no longer exists on disk → delete the record
- IDs found in the current scan are always preserved
- Only fully-scanned roots trigger reconciliation; cancelled roots leave their records untouched

## API Endpoints

### Scan Root Management (4 endpoints)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/scan-roots` | List all scan roots (builtin + custom, with enabled state) |
| POST | `/api/scan-roots` | Add custom scan root `{ path, label? }` |
| PUT | `/api/scan-roots/{id}` | Update label or enabled state `{ label?, is_active? }` |
| DELETE | `/api/scan-roots/{id}` | Delete custom root (builtin cannot be deleted) |

### Project Discovery (3 endpoints)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/discover/projects` | SSE stream: start scan, stream progress/found/complete events |
| GET | `/api/discover/projects/results` | Get cached results from `discovered_skills` table |
| POST | `/api/discover/projects/import` | Import discovered skill `{ skill_id, target, method? }` |

### SSE Event Format

```
event: progress
data: {"percent": 35, "current_path": "...", "skills_found": 12, "projects_found": 3}

event: found
data: {"project_path": "...", "project_name": "myapp", "skills": [...]}

event: complete
data: {"total_projects": 8, "total_skills": 23}
```

### SSE Implementation

- FastAPI `StreamingResponse` with async generator
- Scan runs in `asyncio.to_thread()`, events passed via `asyncio.Queue`
- Cancel: client disconnect detected via `Request.is_disconnected()`
- Each `found` event written to DB immediately for durability

### Import Endpoint

- `target = "central"`: Copy skill dir to `~/.agents/skills/`, trigger rescan
- `target = {agent_id}`: Centralize first if needed, then install via existing installer
- Returns `{ skill_id, target, success, error? }`

## Test Strategy

1. **Scan Root Management** (3-4 tests): default candidates, CRUD, persistence
2. **Deep Recursive Scan** (4-5 tests): fake project structures, depth limits, hidden dir rules, skip dirs, multi-pattern matching
3. **Obsidian** (2-3 tests): vault detection, ID generation, priority rules
4. **Reconciliation** (2 tests): cleanup stale records, cancel safety
5. **SSE Integration** (2 tests): event sequence verification, import to central

All tests use `tempfile.TemporaryDirectory` for filesystem isolation and `:memory:` SQLite for DB isolation.

## Implementation Order

| Step | Content | Est. Lines |
|------|---------|-----------|
| 1 | `scan_roots` table + CRUD + default init | ~200 |
| 2 | Recursive walker + platform pattern matching | ~250 |
| 3 | `discovered_skills` table + persistence + reconciliation | ~150 |
| 4 | Obsidian vault detection and special scan | ~100 |
| 5 | SSE endpoint + cancel mechanism | ~150 |
| 6 | Import endpoint (to central / platform) | ~100 |
| 7 | All tests + frontend Discover page update | ~300 |

Total: ~1250 lines Python + ~300 lines frontend.
