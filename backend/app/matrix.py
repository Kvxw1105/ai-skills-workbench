from __future__ import annotations

from pathlib import Path

from .skill_registry import SkillRegistry


def build_install_matrix(registry: SkillRegistry) -> dict:
    platforms = registry.list_platforms()
    platform_ids = [platform["id"] for platform in platforms if platform["id"] != "central"]
    central_skills = [skill for skill in registry.scan() if skill.is_central]
    rows = []

    for skill in central_skills:
        statuses = {}
        for platform_id in platform_ids:
            platform = registry.get_platform(platform_id)
            target_path = Path(platform.global_skills_dir).expanduser() / skill.id
            record = registry.store.get_installation(skill.id, platform_id) if registry.store else None
            if record:
                statuses[platform_id] = {
                    "status": "installed",
                    "mode": record["mode"],
                    "path": record["installed_path"],
                }
            elif target_path.exists() or target_path.is_symlink():
                statuses[platform_id] = {"status": "external", "path": str(target_path)}
            else:
                statuses[platform_id] = {"status": "not_installed"}
        rows.append({"skill_id": skill.id, "name": skill.name, "platforms": statuses})

    return {"platforms": platforms, "skills": rows}
