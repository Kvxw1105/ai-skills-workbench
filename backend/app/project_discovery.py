"""Project-level discovery SSE streaming and orchestration."""
from __future__ import annotations

import asyncio
import json
import queue
import threading
from typing import AsyncGenerator

from .discovery import ProjectScanner, platform_patterns_from_registry
from .store import SkillStore

_SENTINEL = object()


async def stream_project_scan(
    store: SkillStore,
    scan_roots: list[dict],
    platforms: list,
    cancel_event: threading.Event,
) -> AsyncGenerator[str, None]:
    event_queue: queue.Queue = queue.Queue()
    found_skill_ids: list[str] = []
    completed_roots: list[str] = []

    def run_scan() -> None:
        try:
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
                event_queue.put({
                    "event": "found",
                    "data": project,
                })
            for root_info in scan_roots:
                if root_info.get("is_active", True) and not cancel_event.is_set():
                    completed_roots.append(root_info["path"])
            event_queue.put({
                "event": "complete",
                "data": {
                    "total_projects": len(results),
                    "total_skills": sum(len(p["skills"]) for p in results),
                },
            })
        except Exception as exc:
            event_queue.put({
                "event": "error",
                "data": {"message": str(exc)},
            })
        finally:
            event_queue.put(_SENTINEL)

    thread = threading.Thread(target=run_scan, daemon=True)
    thread.start()

    while True:
        try:
            item = await asyncio.get_event_loop().run_in_executor(
                None, event_queue.get, True, 5.0
            )
        except queue.Empty:
            continue
        if item is _SENTINEL:
            break
        yield f"event: {item['event']}\ndata: {json.dumps(item['data'])}\n\n"

    thread.join(timeout=2)

    # Reconciliation for completed roots
    for root_path in completed_roots:
        store.reconcile_discovered_skills(root_path, found_skill_ids)
