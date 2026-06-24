from __future__ import annotations

import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from .models import InstallMode, InstallRecord, SkillRecord
from .skill_registry import SkillRegistry


def copy_tree(src: Path, dst: Path) -> None:
    if dst.exists() or dst.is_symlink():
        raise FileExistsError(f"destination already exists: {dst}")
    shutil.copytree(src, dst, symlinks=True)


def relative_symlink_target(link_parent: Path, target: Path) -> str:
    return os.path.relpath(target.resolve(), link_parent.resolve())


class SkillInstaller:
    def __init__(self, registry: SkillRegistry) -> None:
        self.registry = registry

    def _record_install(self, record: InstallRecord) -> InstallRecord:
        if self.registry.store:
            self.registry.store.upsert_installation(record)
        return record

    def centralize(self, skill: SkillRecord) -> Path:
        central_root = self.registry.central_root.expanduser()
        central_root.mkdir(parents=True, exist_ok=True)
        canonical_dir = central_root / skill.id
        if canonical_dir.exists() or canonical_dir.is_symlink():
            return canonical_dir
        copy_tree(Path(skill.dir_path), canonical_dir)
        return canonical_dir

    def install(self, skill_id: str, agent_id: str, mode: InstallMode = InstallMode.AUTO) -> InstallRecord:
        if agent_id == "central":
            skill = self.registry.get_skill(skill_id)
            canonical = self.centralize(skill)
            return self._record_install(InstallRecord(skill_id, agent_id, str(canonical), "native", None))

        platform = self.registry.get_platform(agent_id)
        skill = self.registry.get_skill(skill_id)
        canonical_dir = self.centralize(skill)
        target_root = Path(platform.global_skills_dir).expanduser()
        target_root.mkdir(parents=True, exist_ok=True)
        target_path = target_root / skill_id

        if target_path.exists() or target_path.is_symlink():
            if target_path.is_symlink():
                target_path.unlink()
            else:
                raise FileExistsError(f"refusing to overwrite real file or directory: {target_path}")

        selected_mode = mode
        if selected_mode == InstallMode.AUTO:
            selected_mode = InstallMode.SYMLINK

        if selected_mode == InstallMode.SYMLINK:
            try:
                target = relative_symlink_target(target_root, canonical_dir)
                target_path.symlink_to(target, target_is_directory=True)
                return self._record_install(InstallRecord(skill_id, agent_id, str(target_path), "symlink", str(canonical_dir)))
            except OSError:
                if mode != InstallMode.AUTO:
                    raise
                copy_tree(canonical_dir, target_path)
                return self._record_install(InstallRecord(skill_id, agent_id, str(target_path), "copy", None))

        copy_tree(canonical_dir, target_path)
        return self._record_install(InstallRecord(skill_id, agent_id, str(target_path), "copy", None))

    def batch_install(
        self,
        skill_ids: list[str],
        agent_ids: list[str],
        mode: InstallMode = InstallMode.AUTO,
    ) -> dict:
        succeeded: list[dict] = []
        failed: list[dict] = []
        for skill_id in skill_ids:
            for agent_id in agent_ids:
                try:
                    record = self.install(skill_id, agent_id, mode)
                    succeeded.append({
                        "skill_id": record.skill_id,
                        "agent_id": record.agent_id,
                        "installed_path": record.installed_path,
                        "mode": record.mode,
                    })
                except Exception as exc:
                    failed.append({
                        "skill_id": skill_id,
                        "agent_id": agent_id,
                        "error": str(exc),
                    })
        return {"succeeded": succeeded, "failed": failed}

    def uninstall(self, skill_id: str, agent_id: str) -> dict:
        platform = self.registry.get_platform(agent_id)
        record = self.registry.store.get_installation(skill_id, agent_id) if self.registry.store else None
        target_path = Path(record["installed_path"] if record else Path(platform.global_skills_dir).expanduser() / skill_id)
        if not target_path.exists() and not target_path.is_symlink():
            if self.registry.store:
                self.registry.store.delete_installation(skill_id, agent_id)
            return {"status": "not_installed", "path": str(target_path)}
        if target_path.is_symlink():
            target_path.unlink()
            if self.registry.store:
                self.registry.store.delete_installation(skill_id, agent_id)
            return {"status": "removed_symlink", "path": str(target_path)}
        if record and record["mode"] == "copy" and target_path.is_dir():
            backup_root = (self.registry.store.path.parent if self.registry.store else target_path.parent) / "backups"
            backup_root.mkdir(parents=True, exist_ok=True)
            backup_path = backup_root / f"{skill_id}-{agent_id}-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
            shutil.copytree(target_path, backup_path, symlinks=True)
            shutil.rmtree(target_path)
            if self.registry.store:
                self.registry.store.delete_installation(skill_id, agent_id)
            return {"status": "removed_copy", "path": str(target_path), "backup_path": str(backup_path)}
        raise PermissionError(
            f"refusing to delete real directory without an install record and backup: {target_path}"
        )
