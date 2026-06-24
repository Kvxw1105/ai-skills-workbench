from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Optional, TYPE_CHECKING

from .models import PlatformTarget, SkillRecord

if TYPE_CHECKING:
    from .store import SkillStore


FRONTMATTER_PATTERN = re.compile(r"\A---\s*\n(?P<body>.*?)\n---\s*\n", re.DOTALL)


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip().lower()).strip("-")
    return slug or "unnamed-skill"


def sha256_directory(path: Path) -> str:
    h = hashlib.sha256()
    for file_path in sorted(p for p in path.rglob("*") if p.is_file()):
        rel = file_path.relative_to(path).as_posix()
        h.update(rel.encode("utf-8"))
        try:
            h.update(file_path.read_bytes())
        except OSError:
            continue
    return h.hexdigest()


def find_skill_markdown(skill_dir: Path) -> Optional[Path]:
    for name in ("SKILL.md", "skill.md"):
        candidate = skill_dir / name
        if candidate.exists() and candidate.is_file():
            return candidate
    md_files = sorted(skill_dir.glob("*.md"))
    return md_files[0] if md_files else None


def parse_frontmatter(markdown: str) -> tuple[Optional[str], Optional[str]]:
    match = FRONTMATTER_PATTERN.match(markdown)
    if not match:
        return None, None
    name = None
    description = None
    for raw_line in match.group("body").splitlines():
        line = raw_line.strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip().strip('"').strip("'")
        if key.strip() == "name":
            name = value
        elif key.strip() == "description":
            description = value
    return name, description


def detect_link_type(path: Path, central_root: Path) -> tuple[str, Optional[str]]:
    try:
        if path.is_symlink():
            return "symlink", os.readlink(path)
    except OSError:
        pass
    try:
        if path.resolve() == central_root.resolve() or central_root.resolve() in path.resolve().parents:
            return "native", None
    except OSError:
        pass
    return "copy", None


class SkillRegistry:
    def __init__(self, platforms: list[PlatformTarget], store: "SkillStore | None" = None) -> None:
        self.platforms = {platform.id: platform for platform in platforms}
        self.store = store

    @property
    def central_root(self) -> Path:
        central = self.platforms.get("central")
        if not central:
            raise RuntimeError("central platform is not configured")
        return Path(central.global_skills_dir).expanduser()

    def list_platforms(self) -> list[dict]:
        return [platform.with_detection() for platform in self.platforms.values()]

    def get_platform(self, platform_id: str) -> PlatformTarget:
        platform = self.platforms.get(platform_id)
        if not platform:
            raise KeyError(f"unknown platform: {platform_id}")
        return platform

    def scan(self) -> list[SkillRecord]:
        records: dict[tuple[str, str], SkillRecord] = {}
        for platform in self.platforms.values():
            if not platform.is_enabled:
                continue
            root = Path(platform.global_skills_dir).expanduser()
            if not root.exists() or not root.is_dir():
                continue
            for record in self._scan_root(platform, root):
                records[(record.source_platform_id, record.id)] = record
                if self.store:
                    self.store.upsert_skill(record)
        return sorted(records.values(), key=lambda item: (item.source_platform_id, item.id))

    def search(self, query: str) -> list[SkillRecord]:
        q = query.strip().lower()
        if not q:
            return self.scan()
        return [
            record for record in self.scan()
            if q in record.id.lower()
            or q in record.name.lower()
            or (record.description and q in record.description.lower())
        ]

    def get_skill(self, skill_id: str, source_platform_id: Optional[str] = None) -> SkillRecord:
        matches = [
            record for record in self.scan()
            if record.id == skill_id and (source_platform_id is None or record.source_platform_id == source_platform_id)
        ]
        if not matches:
            raise KeyError(f"skill not found: {skill_id}")
        central_matches = [record for record in matches if record.is_central]
        return central_matches[0] if central_matches else matches[0]

    def _scan_root(self, platform: PlatformTarget, root: Path) -> list[SkillRecord]:
        central_root = self.central_root.expanduser()
        records: list[SkillRecord] = []
        for entry in sorted(root.iterdir()):
            if not entry.is_dir():
                continue
            skill_md = find_skill_markdown(entry)
            if not skill_md:
                continue
            try:
                content = skill_md.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            frontmatter_name, frontmatter_description = parse_frontmatter(content)
            skill_id = slugify(entry.name)
            link_type, symlink_target = detect_link_type(entry, central_root)
            records.append(
                SkillRecord(
                    id=skill_id,
                    name=frontmatter_name or entry.name,
                    description=frontmatter_description,
                    file_path=str(skill_md),
                    dir_path=str(entry),
                    source_platform_id=platform.id,
                    is_central=platform.id == "central",
                    link_type=link_type,  # type: ignore[arg-type]
                    symlink_target=symlink_target,
                    checksum=sha256_directory(entry),
                )
            )
        return records
