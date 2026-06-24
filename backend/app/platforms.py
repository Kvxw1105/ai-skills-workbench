from __future__ import annotations

from .models import PlatformTarget


def builtin_platforms() -> list[PlatformTarget]:
    """Built-in platform directory map.

    Keep this list data-driven. In the full desktop app it should be editable
    from Settings and persisted in SQLite.
    """
    return [
        PlatformTarget("central", "Central Skills", "central", "~/.agents/skills", None, "box"),
        PlatformTarget("claude-code", "Claude Code", "coding", "~/.claude/skills", ".claude/skills", "claude"),
        PlatformTarget("codex", "Codex CLI", "coding", "~/.agents/skills", None, "codex"),
        PlatformTarget("cursor", "Cursor", "coding", "~/.cursor/skills", None, "cursor"),
        PlatformTarget("gemini-cli", "Gemini CLI", "coding", "~/.gemini/skills", None, "gemini"),
        PlatformTarget("qwen", "Qwen Code", "coding", "~/.qwen/skills", ".qwen/skills", "qwen"),
        PlatformTarget("trae", "Trae", "coding", "~/.trae/skills", ".trae/skills", "trae"),
        PlatformTarget("windsurf", "Windsurf", "coding", "~/.codeium/windsurf/skills", ".windsurf/skills", "windsurf"),
        PlatformTarget("opencode", "OpenCode", "coding", "~/.opencode/skills", None, "opencode"),
        PlatformTarget("aider", "Aider", "coding", "~/.aider/skills", None, "aider"),
    ]


UNIVERSAL_AGENTS_SKILLS_TARGETS = {
    "central",
    "codex",
    "opencode",
}
