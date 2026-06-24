from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .discovery import scan_home_for_agents, set_builtin_dirs
from .installer import SkillInstaller
from .matrix import build_install_matrix
from .models import InstallMode, PlatformTarget
from .platforms import builtin_platforms
from .skill_registry import SkillRegistry
from .store import SkillStore
from .validator import SkillValidator

store = SkillStore(Path.home() / ".skillsworkbench" / "workbench.sqlite")
registry = SkillRegistry(builtin_platforms(), store=store)
installer = SkillInstaller(registry)
validator = SkillValidator(registry)

builtin_dirs = [str(Path(p.global_skills_dir).expanduser().resolve()) for p in builtin_platforms() if p.id != "central"]
set_builtin_dirs(builtin_dirs)
for agent in store.list_discovered_agents(confirmed=True):
    if agent["agent_id"] not in registry.platforms:
        registry.platforms[agent["agent_id"]] = PlatformTarget(
            id=agent["agent_id"],
            display_name=agent["display_name"],
            category="discovered",
            global_skills_dir=agent["global_skills_dir"],
            is_builtin=False,
        )
mcp = FastMCP("ai-skills-workbench")


@mcp.tool()
def runtimes_list() -> list[dict[str, Any]]:
    """List known runtime targets and detection status."""
    return registry.list_platforms()


@mcp.tool()
def skills_list() -> list[dict[str, Any]]:
    """List scanned skills."""
    return [skill.__dict__ for skill in registry.scan()]


@mcp.tool()
def skills_info(name: str, source_platform_id: str | None = None) -> dict[str, Any]:
    """Get one skill by id, preferring central copy when available."""
    return registry.get_skill(name, source_platform_id).__dict__


@mcp.tool()
def skills_search(query: str) -> list[dict[str, Any]]:
    """Search skills by id, name, or description."""
    return [skill.__dict__ for skill in registry.search(query)]


@mcp.tool()
def skills_centralize(name: str) -> dict[str, str]:
    """Copy a skill into the central library if needed."""
    skill = registry.get_skill(name)
    canonical = installer.centralize(skill)
    registry.scan()
    return {"skill_id": name, "canonical_path": str(canonical)}


@mcp.tool()
def skills_install(name: str, agent_id: str, mode: str = "auto") -> dict[str, Any]:
    """Install a skill to a target runtime using symlink, copy, or auto."""
    record = installer.install(name, agent_id, InstallMode(mode))
    return record.__dict__


@mcp.tool()
def skills_uninstall(name: str, agent_id: str) -> dict[str, Any]:
    """Uninstall a skill from a target runtime using installation records for safety."""
    return installer.uninstall(name, agent_id)


@mcp.tool()
def skills_install_matrix() -> dict[str, Any]:
    """Return install status for each central skill across runtimes."""
    return build_install_matrix(registry)


@mcp.tool()
def skills_validate(name: str) -> dict[str, Any]:
    """Run the built-in skill validator and return issues."""
    return validator.validate(name).__dict__


def main() -> None:
    mcp.run(transport="stdio")


@mcp.tool()
def agents_discover() -> dict:
    """Scan home for unknown agent skills directories and return candidates."""
    candidates = scan_home_for_agents(Path.home())
    for c in candidates:
        store.upsert_discovered_agent(c)
    return {"candidates": candidates, "count": len(candidates)}


@mcp.tool()
def agents_confirm(agent_ids: list[str]) -> dict:
    """Confirm discovered agents so they appear in the runtime list."""
    confirmed = store.confirm_discovered_agents(agent_ids)
    for agent in confirmed:
        if agent["agent_id"] not in registry.platforms:
            registry.platforms[agent["agent_id"]] = PlatformTarget(
                id=agent["agent_id"],
                display_name=agent["display_name"],
                category="discovered",
                global_skills_dir=agent["global_skills_dir"],
                is_builtin=False,
            )
    return {"confirmed": len(confirmed)}


if __name__ == "__main__":
    main()
