from __future__ import annotations

import re
from pathlib import Path

from .models import ValidationIssue, ValidationReport
from .skill_registry import SkillRegistry


class SkillValidator:
    def __init__(self, registry: SkillRegistry) -> None:
        self.registry = registry

    def validate(self, skill_id: str) -> ValidationReport:
        skill = self.registry.get_skill(skill_id)
        content = Path(skill.file_path).read_text(encoding="utf-8", errors="ignore")
        issues: list[ValidationIssue] = []

        if len(content.strip()) < 300:
            issues.append(ValidationIssue("too_short", "warning", "Skill 内容过短，可能不足以稳定复现任务。", "补充触发条件、流程、示例和验收标准。"))
        if "description:" not in content[:800].lower():
            issues.append(ValidationIssue("missing_description", "error", "缺少 frontmatter description。", "在 YAML frontmatter 中添加可触发该 skill 的清晰 description。"))
        if not re.search(r"input|输入|用户提供|需要提供", content, re.I):
            issues.append(ValidationIssue("missing_input_contract", "warning", "缺少输入契约。", "说明用户或 Agent 需要提供哪些输入。"))
        if not re.search(r"output|输出|产出|交付", content, re.I):
            issues.append(ValidationIssue("missing_output_contract", "warning", "缺少输出契约。", "说明 skill 应产出什么格式的结果。"))
        if not re.search(r"example|示例|例子", content, re.I):
            issues.append(ValidationIssue("missing_examples", "warning", "缺少示例。", "至少添加 1 个输入示例和 1 个输出示例。"))
        if re.search(r"api[_-]?key|secret|password|token\s*[:=]", content, re.I):
            issues.append(ValidationIssue("possible_secret", "error", "疑似包含密钥或敏感字段。", "移除真实 secret，只保留占位符和读取环境变量的说明。"))

        score = max(0, 100 - sum(25 if issue.severity == "error" else 12 for issue in issues))
        return ValidationReport(skill_id=skill_id, score=score, issues=issues)
