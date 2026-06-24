from __future__ import annotations

from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path
from typing import Optional, Literal


class InstallMode(str, Enum):
    SYMLINK = "symlink"
    COPY = "copy"
    AUTO = "auto"


@dataclass(frozen=True)
class PlatformTarget:
    id: str
    display_name: str
    category: str
    global_skills_dir: str
    project_skills_dir: Optional[str] = None
    icon_name: Optional[str] = None
    is_builtin: bool = True
    is_enabled: bool = True

    def expanded_global_path(self) -> Path:
        return Path(self.global_skills_dir).expanduser().resolve()

    def with_detection(self) -> dict:
        target_dir = Path(self.global_skills_dir).expanduser()
        is_detected = target_dir.exists() or (target_dir.parent.exists() if target_dir.parent else False)
        payload = asdict(self)
        payload["is_detected"] = is_detected
        payload["expanded_global_skills_dir"] = str(target_dir)
        return payload


@dataclass(frozen=True)
class SkillRecord:
    id: str
    name: str
    description: Optional[str]
    file_path: str
    dir_path: str
    source_platform_id: str
    is_central: bool
    link_type: Literal["native", "symlink", "copy"]
    symlink_target: Optional[str]
    checksum: str


@dataclass(frozen=True)
class InstallRecord:
    skill_id: str
    agent_id: str
    installed_path: str
    mode: str
    symlink_target: Optional[str]


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    severity: Literal["info", "warning", "error"]
    message: str
    suggestion: str


@dataclass(frozen=True)
class ValidationReport:
    skill_id: str
    score: int
    issues: list[ValidationIssue]


@dataclass
class ScanRoot:
    path: str
    label: str
    is_active: bool = True
    is_builtin: bool = False
