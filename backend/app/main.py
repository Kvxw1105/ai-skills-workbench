from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .discovery import scan_home_for_agents, set_builtin_dirs
from .installer import SkillInstaller
from .matrix import build_install_matrix
from .models import InstallMode, PlatformTarget
from .platforms import builtin_platforms
from .skill_registry import SkillRegistry
from .store import SkillStore
from .validator import SkillValidator

app = FastAPI(title="AI Skills Workbench Core", version="0.2.0")
store = SkillStore(Path.home() / ".skillsworkbench" / "workbench.sqlite")
registry = SkillRegistry(builtin_platforms(), store=store)
installer = SkillInstaller(registry)
validator = SkillValidator(registry)

# Seed builtin agent dirs for discovery exclusion
builtin_dirs = [str(Path(p.global_skills_dir).expanduser().resolve()) for p in builtin_platforms() if p.id != "central"]
set_builtin_dirs(builtin_dirs)

# Load previously confirmed discovered agents into registry
for agent in store.list_discovered_agents(confirmed=True):
    if agent["agent_id"] not in registry.platforms:
        registry.platforms[agent["agent_id"]] = PlatformTarget(
            id=agent["agent_id"],
            display_name=agent["display_name"],
            category="discovered",
            global_skills_dir=agent["global_skills_dir"],
            is_builtin=False,
        )

web_root = (Path(__file__).parent.parent.parent / "web" / "static").resolve()
if web_root.exists():
    app.mount("/static", StaticFiles(directory=str(web_root)), name="static")
    from fastapi.responses import FileResponse
    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(str(web_root / "index.html"))


class SearchRequest(BaseModel):
    query: str = ""


class InstallRequest(BaseModel):
    skill_id: str
    agent_id: str
    mode: InstallMode = InstallMode.AUTO


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "service": "ai-skills-workbench-core"}


@app.post("/api/scan")
def scan_all() -> dict:
    skills = registry.scan()
    return {
        "status": "done",
        "skills_found": len(skills),
    }


@app.get("/api/overview")
def overview() -> dict:
    platforms = registry.list_platforms()
    central_root = registry.central_root
    central_dir = central_root.expanduser()
    central_skill_dirs = sum(1 for p in central_dir.iterdir() if p.is_dir()) if central_dir.exists() else 0

    skills = registry.scan()
    central_skills = [s for s in skills if s.is_central]
    installations = store.list_installations() if store else []

    return {
        "platforms": {"total": len(platforms), "detected": sum(1 for p in platforms if p.get("is_detected"))},
        "skills": {"total": len(skills), "central": len(central_skills)},
        "installations": len(installations),
    }


class ConfirmAgentsRequest(BaseModel):
    agent_ids: list[str]
    remove_ids: list[str] = []


@app.post("/api/discover/scan")
def discover_agents() -> dict:
    """Scan home directory for unknown agent skills directories."""
    candidates = scan_home_for_agents(Path.home())
    for c in candidates:
        store.upsert_discovered_agent(c)
    unconfirmed = store.list_discovered_agents(confirmed=False)
    confirmed = store.list_discovered_agents(confirmed=True)
    return {"candidates": unconfirmed, "confirmed": confirmed, "new": len(unconfirmed)}


@app.post("/api/discover/confirm")
def confirm_agents(req: ConfirmAgentsRequest) -> dict:
    """Confirm discovered agents and add them to the platform list."""
    confirmed = store.confirm_discovered_agents(req.agent_ids)
    for agent in confirmed:
        store.remove_discovered_agent(agent["agent_id"])  # clean unconfirmed row
        store.upsert_discovered_agent({**agent, "confirmed": True})
        if agent["agent_id"] not in registry.platforms:
            registry.platforms[agent["agent_id"]] = PlatformTarget(
                id=agent["agent_id"],
                display_name=agent["display_name"],
                category="discovered",
                global_skills_dir=agent["global_skills_dir"],
                is_builtin=False,
            )
    for rid in req.remove_ids:
        store.remove_discovered_agent(rid)
    return {"confirmed": len(confirmed), "removed": len(req.remove_ids)}


@app.get("/api/discover/list")
def list_discovered() -> dict:
    unconfirmed = store.list_discovered_agents(confirmed=False)
    confirmed = store.list_discovered_agents(confirmed=True)
    return {"unconfirmed": unconfirmed, "confirmed": confirmed}


@app.get("/api/platforms")
def list_platforms() -> list[dict]:
    return registry.list_platforms()


@app.get("/api/skills")
def list_skills() -> list[dict]:
    return [asdict(record) for record in registry.scan()]


@app.post("/api/skills/search")
def search_skills(request: SearchRequest) -> list[dict]:
    return [asdict(record) for record in registry.search(request.query)]


@app.get("/api/skills/{skill_id}")
def get_skill(skill_id: str, source_platform_id: Optional[str] = None) -> dict:
    try:
        return asdict(registry.get_skill(skill_id, source_platform_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/skills/{skill_id}/content")
def read_skill_content(skill_id: str) -> dict:
    try:
        skill = registry.get_skill(skill_id)
        path = Path(skill.file_path)
        if not path.exists():
            raise HTTPException(status_code=404, detail=f"SKILL.md not found at {path}")
        return {"skill_id": skill_id, "content": path.read_text(encoding="utf-8", errors="ignore")}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/skills/{skill_id}/validate")
def validate_skill(skill_id: str) -> dict:
    try:
        return asdict(validator.validate(skill_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/skills/{skill_id}/centralize")
def centralize_skill(skill_id: str) -> dict:
    try:
        skill = registry.get_skill(skill_id)
        canonical = installer.centralize(skill)
        registry.scan()
        return {"skill_id": skill_id, "canonical_path": str(canonical)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/install-matrix")
def install_matrix() -> dict:
    return build_install_matrix(registry)


@app.post("/api/installations")
def install_skill(request: InstallRequest) -> dict:
    try:
        return asdict(installer.install(request.skill_id, request.agent_id, request.mode))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/api/installations/{agent_id}/{skill_id}")
def uninstall_skill(agent_id: str, skill_id: str) -> dict:
    try:
        return installer.uninstall(skill_id, agent_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
