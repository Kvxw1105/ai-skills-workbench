from __future__ import annotations

import threading
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .discovery import default_scan_roots, scan_home_for_agents, set_builtin_dirs
from .installer import SkillInstaller
from .matrix import build_install_matrix
from .models import InstallMode, PlatformTarget
from .platforms import builtin_platforms
from .project_discovery import stream_project_scan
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


class BatchInstallRequest(BaseModel):
    skill_ids: list[str]
    agent_ids: list[str]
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


@app.post("/api/installations/batch")
def batch_install_skills(request: BatchInstallRequest) -> dict:
    return installer.batch_install(request.skill_ids, request.agent_ids, request.mode)


@app.delete("/api/installations/{agent_id}/{skill_id}")
def uninstall_skill(agent_id: str, skill_id: str) -> dict:
    try:
        return installer.uninstall(skill_id, agent_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


# ── Scan Root CRUD ──────────────────────────────────────────────────────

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


@app.get("/api/scan-roots")
def list_scan_roots_api() -> list[dict]:
    return store.list_scan_roots()


@app.post("/api/scan-roots")
def add_scan_root_api(req: ScanRootRequest) -> dict:
    try:
        return store.add_scan_root(req.path, req.label)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.put("/api/scan-roots/{root_id}")
def update_scan_root_api(root_id: int, req: ScanRootUpdate) -> dict:
    try:
        store.update_scan_root(root_id, label=req.label, is_active=req.is_active)
        roots = store.list_scan_roots()
        return next(r for r in roots if r["id"] == root_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StopIteration as exc:
        raise HTTPException(status_code=404, detail=f"scan root not found: {root_id}") from exc


@app.delete("/api/scan-roots/{root_id}")
def delete_scan_root_api(root_id: int) -> dict:
    try:
        store.delete_scan_root(root_id)
        return {"status": "deleted"}
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ── Project Discovery (SSE) ──────────────────────────────────────────────

_cancel_event = threading.Event()


@app.get("/api/discover/projects")
async def scan_projects(request: Request) -> StreamingResponse:
    _cancel_event.clear()
    roots = store.list_scan_roots()
    if not roots:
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


@app.post("/api/discover/projects/import")
def import_discovered_skill(req: ImportDiscoveredRequest) -> dict:
    discovered = store.get_discovered_skill(req.skill_id)
    if not discovered:
        raise HTTPException(
            status_code=404,
            detail=f"discovered skill not found: {req.skill_id}",
        )
    source_dir = Path(discovered["dir_path"])
    skill_dir_name = source_dir.name

    if req.target == "central":
        central_root = registry.central_root.expanduser()
        central_root.mkdir(parents=True, exist_ok=True)
        target_dir = central_root / skill_dir_name
        if target_dir.exists():
            raise HTTPException(
                status_code=409,
                detail=f"skill '{skill_dir_name}' already in central",
            )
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
        raise HTTPException(
            status_code=409, detail=f"already installed to {req.target}"
        )

    # Centralize first
    central_root = registry.central_root.expanduser()
    central_root.mkdir(parents=True, exist_ok=True)
    canonical = central_root / skill_dir_name
    if not canonical.exists():
        from .installer import copy_tree
        copy_tree(source_dir, canonical)

    # Symlink to target
    from .installer import relative_symlink_target
    from .models import InstallRecord
    rel = relative_symlink_target(target_root, canonical)
    try:
        target_path.symlink_to(rel, target_is_directory=True)
        mode = "symlink"
    except OSError:
        from .installer import copy_tree
        copy_tree(canonical, target_path)
        mode = "copy"

    record = InstallRecord(
        skill_dir_name, req.target, str(target_path), mode,
        str(canonical) if mode == "symlink" else None,
    )
    store.upsert_installation(record)
    store.delete_discovered_skill(req.skill_id)
    registry.scan()
    return {
        "skill_id": skill_dir_name,
        "target": req.target,
        "mode": mode,
        "path": str(target_path),
    }


# ── Collections ──────────────────────────────────────────────────────

class CollectionRequest(BaseModel):
    name: str
    description: str = ""

class CollectionUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None

class CollectionItemRequest(BaseModel):
    skill_id: str

class CollectionInstallRequest(BaseModel):
    agent_ids: list[str]
    mode: InstallMode = InstallMode.AUTO

class CollectionImportRequest(BaseModel):
    data: dict


@app.get("/api/collections")
def list_collections_api() -> list[dict]:
    return store.list_collections()


@app.post("/api/collections")
def create_collection_api(req: CollectionRequest) -> dict:
    return store.create_collection(req.name, req.description)


@app.get("/api/collections/{cid}")
def get_collection_api(cid: str) -> dict:
    c = store.get_collection(cid)
    if c is None:
        raise HTTPException(status_code=404, detail=f"collection not found: {cid}")
    c["items"] = store.list_collection_items(cid)
    return c


@app.put("/api/collections/{cid}")
def update_collection_api(cid: str, req: CollectionUpdateRequest) -> dict:
    try:
        store.update_collection(cid, name=req.name, description=req.description)
        return store.get_collection(cid)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.delete("/api/collections/{cid}")
def delete_collection_api(cid: str) -> dict:
    try:
        store.delete_collection(cid)
        return {"status": "deleted"}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/collections/{cid}/items")
def add_collection_item_api(cid: str, req: CollectionItemRequest) -> dict:
    try:
        return store.add_collection_item(cid, req.skill_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.delete("/api/collections/{cid}/items/{skill_id}")
def remove_collection_item_api(cid: str, skill_id: str) -> dict:
    try:
        store.remove_collection_item(cid, skill_id)
        return {"status": "removed"}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/collections/{cid}/install")
def install_collection_api(cid: str, req: CollectionInstallRequest) -> dict:
    c = store.get_collection(cid)
    if c is None:
        raise HTTPException(status_code=404, detail=f"collection not found: {cid}")
    items = store.list_collection_items(cid)
    skill_ids = [item["skill_id"] for item in items]
    if not skill_ids:
        return {"succeeded": [], "failed": [], "message": "collection is empty"}
    return installer.batch_install(skill_ids, req.agent_ids, req.mode)


@app.get("/api/collections/{cid}/export")
def export_collection_api(cid: str) -> dict:
    c = store.get_collection(cid)
    if c is None:
        raise HTTPException(status_code=404, detail=f"collection not found: {cid}")
    items = store.list_collection_items(cid)
    return {
        "version": 1,
        "name": c["name"],
        "description": c["description"] or "",
        "skills": [item["skill_id"] for item in items],
        "createdAt": c["created_at"],
        "exportedFrom": "skills-manage",
    }


@app.post("/api/collections/import")
def import_collection_api(req: CollectionImportRequest) -> dict:
    data = req.data
    name = data.get("name")
    if not name:
        raise HTTPException(status_code=400, detail="missing 'name' in import data")
    description = data.get("description", "")
    c = store.create_collection(name, description)
    imported_skills = []
    skipped_skills = []
    for skill_id in data.get("skills", []):
        # Only add skills that exist in the local database
        if store.get_skill(skill_id) is not None:
            store.add_collection_item(c["id"], skill_id)
            imported_skills.append(skill_id)
        else:
            skipped_skills.append(skill_id)
    return {
        "collection_id": c["id"],
        "name": c["name"],
        "imported": imported_skills,
        "skipped": skipped_skills,
    }
