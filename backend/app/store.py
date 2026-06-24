from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .models import InstallRecord, SkillRecord


class SkillStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS skills (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT,
                    file_path TEXT NOT NULL,
                    dir_path TEXT NOT NULL,
                    source_platform_id TEXT NOT NULL,
                    is_central INTEGER NOT NULL,
                    link_type TEXT NOT NULL,
                    symlink_target TEXT,
                    checksum TEXT NOT NULL,
                    scanned_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS installations (
                    skill_id TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    installed_path TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    symlink_target TEXT,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (skill_id, agent_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS discovered_agents (
                    agent_id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    global_skills_dir TEXT NOT NULL,
                    resolved_path TEXT NOT NULL,
                    skill_count INTEGER NOT NULL DEFAULT 0,
                    is_confirmed INTEGER NOT NULL DEFAULT 0,
                    discovered_at TEXT NOT NULL
                )
                """
            )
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
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS collections (
                    id          TEXT PRIMARY KEY,
                    name        TEXT NOT NULL,
                    description TEXT,
                    created_at  TEXT NOT NULL,
                    updated_at  TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS collection_items (
                    collection_id TEXT NOT NULL,
                    skill_id      TEXT NOT NULL,
                    sort_order    INTEGER NOT NULL DEFAULT 0,
                    added_at      TEXT NOT NULL,
                    PRIMARY KEY (collection_id, skill_id),
                    FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE
                )
                """
            )

    def upsert_discovered_agent(self, agent: dict[str, object]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO discovered_agents
                (agent_id, display_name, global_skills_dir, resolved_path,
                 skill_count, is_confirmed, discovered_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (agent["agent_id"], agent["display_name"], agent["global_skills_dir"],
                 agent["resolved_path"], agent["skill_count"],
                 1 if agent.get("confirmed") else 0,
                 datetime.now(UTC).isoformat()),
            )

    def confirm_discovered_agents(self, agent_ids: list[str]) -> list[dict[str, object]]:
        with self._connect() as conn:
            for aid in agent_ids:
                conn.execute(
                    "UPDATE discovered_agents SET is_confirmed = 1 WHERE agent_id = ?",
                    (aid,),
                )
            placeholders = ",".join("?" for _ in agent_ids)
            rows = conn.execute(
                f"SELECT * FROM discovered_agents WHERE agent_id IN ({placeholders})",
                agent_ids,
            ).fetchall()
        return [dict(r) for r in rows]

    def remove_discovered_agent(self, agent_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM discovered_agents WHERE agent_id = ?", (agent_id,))

    def list_discovered_agents(self, confirmed: bool | None = None) -> list[dict[str, object]]:
        with self._connect() as conn:
            if confirmed is None:
                rows = conn.execute("SELECT * FROM discovered_agents ORDER BY discovered_at").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM discovered_agents WHERE is_confirmed = ? ORDER BY discovered_at",
                    (1 if confirmed else 0,),
                ).fetchall()
        return [dict(r) for r in rows]

    def upsert_skill(self, record: SkillRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO skills
                (id, name, description, file_path, dir_path, source_platform_id,
                 is_central, link_type, symlink_target, checksum, scanned_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    description = excluded.description,
                    file_path = excluded.file_path,
                    dir_path = excluded.dir_path,
                    source_platform_id = excluded.source_platform_id,
                    is_central = max(skills.is_central, excluded.is_central),
                    link_type = excluded.link_type,
                    symlink_target = excluded.symlink_target,
                    checksum = excluded.checksum,
                    scanned_at = excluded.scanned_at
                """,
                (
                    record.id,
                    record.name,
                    record.description,
                    record.file_path,
                    record.dir_path,
                    record.source_platform_id,
                    int(record.is_central),
                    record.link_type,
                    record.symlink_target,
                    record.checksum,
                    datetime.now(UTC).isoformat(),
                ),
            )

    def get_skill(self, skill_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM skills WHERE id = ?", (skill_id,)).fetchone()
        return dict(row) if row else None

    def upsert_installation(self, record: InstallRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO installations
                (skill_id, agent_id, installed_path, mode, symlink_target, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(skill_id, agent_id) DO UPDATE SET
                    installed_path = excluded.installed_path,
                    mode = excluded.mode,
                    symlink_target = excluded.symlink_target
                """,
                (
                    record.skill_id,
                    record.agent_id,
                    record.installed_path,
                    record.mode,
                    record.symlink_target,
                    datetime.now(UTC).isoformat(),
                ),
            )

    def get_installation(self, skill_id: str, agent_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM installations WHERE skill_id = ? AND agent_id = ?",
                (skill_id, agent_id),
            ).fetchone()
        return dict(row) if row else None

    def list_installations(self, skill_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if skill_id is None:
                rows = conn.execute("SELECT * FROM installations").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM installations WHERE skill_id = ?", (skill_id,)
                ).fetchall()
        return [dict(row) for row in rows]

    def delete_installation(self, skill_id: str, agent_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM installations WHERE skill_id = ? AND agent_id = ?",
                (skill_id, agent_id),
            )

    def list_scan_roots(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scan_roots ORDER BY is_builtin DESC, label"
            ).fetchall()
        return [dict(r) for r in rows]

    def add_scan_root(
        self, path: str, label: str | None = None, is_builtin: bool = False
    ) -> dict[str, Any]:
        resolved_label = label or Path(path).name
        with self._connect() as conn:
            try:
                conn.execute(
                    "INSERT INTO scan_roots (path, label, is_active, is_builtin, added_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (path, resolved_label, 1, int(is_builtin), datetime.now(UTC).isoformat()),
                )
                row = conn.execute(
                    "SELECT * FROM scan_roots WHERE path = ?", (path,)
                ).fetchone()
            except sqlite3.IntegrityError:
                raise ValueError(f"scan root already exists: {path}")
        return dict(row)

    def update_scan_root(
        self, root_id: int, label: str | None = None, is_active: bool | None = None
    ) -> None:
        with self._connect() as conn:
            if label is not None:
                conn.execute(
                    "UPDATE scan_roots SET label = ? WHERE id = ?", (label, root_id)
                )
            if is_active is not None:
                conn.execute(
                    "UPDATE scan_roots SET is_active = ? WHERE id = ?",
                    (int(is_active), root_id),
                )

    def delete_scan_root(self, root_id: int) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT is_builtin FROM scan_roots WHERE id = ?", (root_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"scan root not found: {root_id}")
            if row["is_builtin"]:
                raise PermissionError("cannot delete builtin scan root")
            conn.execute("DELETE FROM scan_roots WHERE id = ?", (root_id,))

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
            rows = conn.execute(
                "SELECT * FROM discovered_skills ORDER BY project_name, name"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_discovered_skill(self, skill_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM discovered_skills WHERE id = ?", (skill_id,)
            ).fetchone()
        return dict(row) if row else None

    def delete_discovered_skill(self, skill_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM discovered_skills WHERE id = ?", (skill_id,))

    def reconcile_discovered_skills(
        self, scan_root_path: str, found_skill_ids: list[str]
    ) -> None:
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
                conn.execute(
                    "DELETE FROM discovered_skills WHERE id = ?", (row["id"],)
                )

    # ── Collections ──────────────────────────────────────────────────────

    def _gen_id(self) -> str:
        import uuid
        return uuid.uuid4().hex[:12]

    def create_collection(self, name: str, description: str = "") -> dict[str, Any]:
        cid = self._gen_id()
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO collections (id, name, description, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (cid, name, description or None, now, now),
            )
            row = conn.execute(
                "SELECT * FROM collections WHERE id = ?", (cid,)
            ).fetchone()
        return dict(row)

    def list_collections(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT c.*, COUNT(ci.skill_id) AS item_count"
                " FROM collections c LEFT JOIN collection_items ci ON c.id = ci.collection_id"
                " GROUP BY c.id ORDER BY c.updated_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_collection(self, collection_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM collections WHERE id = ?", (collection_id,)
            ).fetchone()
        return dict(row) if row else None

    def update_collection(
        self, collection_id: str, name: str | None = None, description: str | None = None
    ) -> None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM collections WHERE id = ?", (collection_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"collection not found: {collection_id}")
            if name is not None:
                conn.execute(
                    "UPDATE collections SET name = ?, updated_at = ? WHERE id = ?",
                    (name, now, collection_id),
                )
            if description is not None:
                conn.execute(
                    "UPDATE collections SET description = ?, updated_at = ? WHERE id = ?",
                    (description, now, collection_id),
                )

    def delete_collection(self, collection_id: str) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM collections WHERE id = ?", (collection_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"collection not found: {collection_id}")
            conn.execute(
                "DELETE FROM collection_items WHERE collection_id = ?", (collection_id,)
            )
            conn.execute(
                "DELETE FROM collections WHERE id = ?", (collection_id,)
            )

    def add_collection_item(self, collection_id: str, skill_id: str) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM collections WHERE id = ?", (collection_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"collection not found: {collection_id}")
            max_order = conn.execute(
                "SELECT COALESCE(MAX(sort_order), -1) AS mx FROM collection_items"
                " WHERE collection_id = ?",
                (collection_id,),
            ).fetchone()["mx"]
            try:
                conn.execute(
                    "INSERT INTO collection_items (collection_id, skill_id, sort_order, added_at)"
                    " VALUES (?, ?, ?, ?)",
                    (collection_id, skill_id, max_order + 1, now),
                )
            except sqlite3.IntegrityError:
                raise ValueError(f"skill '{skill_id}' already in collection '{collection_id}'")
            conn.execute(
                "UPDATE collections SET updated_at = ? WHERE id = ?", (now, collection_id)
            )
            item = conn.execute(
                "SELECT * FROM collection_items WHERE collection_id = ? AND skill_id = ?",
                (collection_id, skill_id),
            ).fetchone()
        return dict(item)

    def remove_collection_item(self, collection_id: str, skill_id: str) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT skill_id FROM collection_items WHERE collection_id = ? AND skill_id = ?",
                (collection_id, skill_id),
            ).fetchone()
            if row is None:
                raise KeyError(f"skill '{skill_id}' not in collection '{collection_id}'")
            conn.execute(
                "DELETE FROM collection_items WHERE collection_id = ? AND skill_id = ?",
                (collection_id, skill_id),
            )
            conn.execute(
                "UPDATE collections SET updated_at = ? WHERE id = ?",
                (datetime.now(UTC).isoformat(), collection_id),
            )

    def list_collection_items(self, collection_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM collection_items WHERE collection_id = ? ORDER BY sort_order",
                (collection_id,),
            ).fetchall()
        return [dict(r) for r in rows]
