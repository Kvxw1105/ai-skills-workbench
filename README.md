# AI Skills Workbench

A local-first Agentic Desktop Control Plane for managing AI Agent skills across multiple platforms.

## Features

- **Runtime Target Registry** — Auto-detect Claude Code, Cursor, Codex CLI, Qwen Code, and custom agents
- **Central Skills Library** — Centralize skills from any platform into a single canonical store
- **Project-Level Discovery** — Recursive scanner finds skills in project directories (`.claude/skills/`, `.cursor/skills/`, `.qwen/skills/`, Obsidian vaults), with SSE streaming progress
- **Install Matrix** — Visual overview of which skills are installed where, with batch install support
- **Batch Install** — Select multiple skills x multiple platforms, install in one click with partial-failure tolerance
- **Collections** — Group skills into collections, install entire collections to multiple platforms, export/import as JSON
- **Skill Validator** — Quality scoring with structured issue reports
- **MCP Server** — Python stdio MCP server for integration with Claude Desktop, Proma, and other MCP hosts
- **REST API** — Full CRUD for all resources
- **Web UI** — Single-page app with overview, platforms, discovery, skills library, install matrix, and collections pages

## Quick Start

```bash
# Clone
git clone https://github.com/Kvxw1105/ai-skills-workbench.git
cd ai-skills-workbench/backend

# Install dependencies
pip install -r requirements.txt

# Run server (REST API + Web UI)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8717

# Open browser
# http://127.0.0.1:8717
```

### MCP Server (separate process)

```bash
cd backend
python -m app.mcp_server
```

### Run Tests

```bash
cd backend
python -m pytest -v
# 79 tests passing
```

## Architecture

```
backend/
  app/
    main.py              # FastAPI application + all REST endpoints
    models.py            # Dataclasses: PlatformTarget, SkillRecord, InstallRecord, etc.
    store.py             # SQLite persistence (skills, installations, scan_roots,
                         #   discovered_skills, collections, collection_items)
    platforms.py         # Built-in platform definitions
    skill_registry.py    # Global platform scanner + slug/checksum/link detection
    installer.py         # Install / uninstall / centralize / batch_install
    discovery.py         # Agent discovery + ProjectScanner recursive walker
    project_discovery.py # SSE streaming orchestration for project scans
    matrix.py            # Install matrix builder
    validator.py         # Skill quality validator
    mcp_server.py        # Python stdio MCP server
  tests/                 # 79 pytest tests

web/
  static/
    index.html           # Single-page app shell
    app.js               # All frontend logic (vanilla JS, hash router)
    style.css            # Apple-inspired design system

docs/
  PRD.md                 # Full product requirements document
  HANDOFF_STATUS.md      # Implementation status tracking
  PROJECT_PROGRESS.md    # Feature progress
  SOURCE_LEARNING_NOTES.md
prompts/
  NEXT_AI_PROMPT.md      # Prompt for continuing development
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/overview` | Dashboard stats |
| GET | `/api/platforms` | List runtime targets |
| POST | `/api/scan` | Scan all platforms |
| GET | `/api/skills` | List all skills |
| POST | `/api/skills/search` | Search skills |
| GET | `/api/skills/{id}` | Get skill detail |
| POST | `/api/skills/{id}/centralize` | Centralize a skill |
| POST | `/api/skills/{id}/validate` | Validate skill quality |
| GET | `/api/install-matrix` | Build install matrix |
| POST | `/api/installations` | Install skill to platform |
| POST | `/api/installations/batch` | Batch install multiple skills |
| DELETE | `/api/installations/{agent}/{skill}` | Uninstall |
| GET | `/api/scan-roots` | List scan roots |
| POST | `/api/scan-roots` | Add scan root |
| PUT | `/api/scan-roots/{id}` | Update scan root |
| DELETE | `/api/scan-roots/{id}` | Delete scan root |
| GET | `/api/discover/projects` | SSE project scan |
| POST | `/api/discover/projects/cancel` | Cancel scan |
| GET | `/api/discover/projects/results` | Discovered skills |
| POST | `/api/discover/projects/import` | Import discovered skill |
| GET | `/api/collections` | List collections |
| POST | `/api/collections` | Create collection |
| GET | `/api/collections/{id}` | Get collection with items |
| PUT | `/api/collections/{id}` | Update collection |
| DELETE | `/api/collections/{id}` | Delete collection |
| POST | `/api/collections/{id}/items` | Add skill to collection |
| DELETE | `/api/collections/{id}/items/{skill}` | Remove skill from collection |
| POST | `/api/collections/{id}/install` | Install collection to platforms |
| GET | `/api/collections/{id}/export` | Export collection as JSON |
| POST | `/api/collections/import` | Import collection from JSON |

## MCP Tools

Available via stdio MCP server (`python -m app.mcp_server`):

- `runtimes_list` — List runtime targets
- `skills_list` — List all skills
- `skills_info` — Get skill detail
- `skills_search` — Search skills
- `skills_centralize` — Centralize a skill
- `skills_install` — Install skill to platform
- `skills_uninstall` — Uninstall skill
- `skills_install_matrix` — Get install matrix
- `skills_validate` — Validate skill quality

## Tech Stack

- **Backend**: Python 3.11+, FastAPI, SQLite (stdlib)
- **Frontend**: Vanilla JS, hash router, Apple-inspired CSS
- **MCP**: Python stdio MCP server
- **Testing**: pytest (79 tests)

## License

MIT
