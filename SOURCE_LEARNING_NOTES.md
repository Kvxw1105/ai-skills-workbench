# SOURCE_LEARNING_NOTES.md

> 从参考项目 skills-manage v0.10.0 (Tauri + Rust + React) 提炼的功能行为笔记。
> 本文档仅记录"产品做了什么、为什么这么做"，不复制源码，不复用函数名/模块组织。
> 所有实现应基于 PRD.md 定义的领域模型 (RuntimeTarget, SkillAsset, Installation, Collection, PatchProposal, AuditLog) 独立设计。

---

## 1. Agent 检测逻辑 (→ RuntimeTarget)

### 功能行为

参考项目维护一个**静态的内置平台注册表**，每个条目包含：唯一 ID、显示名、分类（coding/lobster/central）、全局 skills 目录路径、项目级 skills 目录相对路径（可选）、图标名。

**检测方式**非常朴素：判断 `global_skills_dir` 是否存在于文件系统，或其父目录是否存在。存在则标记为 `is_detected = true`。不做进程检测、不做注册表检测、不做版本检测——纯文件系统探测。

**自定义 Agent**：用户可以添加自定义平台，需要提供显示名、分类、全局目录路径。ID 从显示名自动生成（转小写、空格替换为连字符）。内置平台不允许修改或删除。

**通用 Agent 概念**：有一组特定平台被标记为"通用 Agent"（codex、cursor、gemini-cli、opencode 等十几个），它们共享 `~/.agents/skills/` 目录。这些平台的 skills 目录在扫描时会被标记为只读兼容源，而不是可写安装目标。

### 设计启示

- RuntimeTarget 的 `is_detected` 应该是实时计算的，不应该持久化为可信状态——每次展示时重新检测。
- 平台注册表应该有"内置"和"自定义"的区分，内置条目由代码维护（版本升级时可以增删），自定义条目由用户管理。
- `project_skills_dir` 字段用于项目级发现（Discover），是相对路径，用于在任意项目目录下查找该平台是否已有 skills。

---

## 2. Skills 扫描逻辑 (→ SkillAsset)

### 功能行为

扫描分为三个层次：

**第一层：全局扫描（Scanner）**

对每个已启用平台的 `global_skills_dir` 进行扫描。扫描方式是遍历目录下一级子目录，每个子目录如果包含 SKILL.md 文件就被识别为一个 skill。

SKILL.md 解析规则：
- 第一行必须是 `---`，否则跳过
- 在 YAML frontmatter 中提取 `name`（必需）和 `description`（可选）
- `name` 缺失则整个 skill 被忽略

链接类型判定：
- 使用 `symlink_metadata`（即 lstat）判断条目是符号链接还是实际目录
- 符号链接 → link_type = "symlink"
- 实际目录且路径在 central root 下 → link_type = "native"
- 实际目录且路径不在 central root 下 → link_type = "copy"

**第二层：嵌套递归扫描（嵌套在 skill root 内）**

在全局扫描的基础上，对 skill root 内部支持更深层的递归扫描（最大深度 4 层）。使用 visited_dirs 集合跟踪已访问目录的 canonical path，防止符号链接循环。同一 ID 的 skill 如果在多个路径被发现，优先保留更浅路径的版本。

跳过目录列表：node_modules, target, .git, build, dist, .cache, __pycache__, .next, .venv 等。

**第三层：Claude 插件扫描（特殊处理）**

对 Claude Code 平台有额外处理：
- 读取 `~/.claude/settings.json` 中的 `enabled_plugins` 列表
- 读取 `~/.claude/plugins/installed_plugins.json` 获取已安装插件
- 插件目录下的 skills 被标记为 `source_kind = "plugin"`，`is_read_only = true`

**兼容根目录（Compatibility Roots）**

对于"通用 Agent"，如果它们的 skills 目录与 central 目录相同（都是 `~/.agents/skills/`），则在扫描时记录 `agent_skill_observations`，标记为 `source_kind = "compatibility"`，`is_read_only = true`。这表示这些平台"天然可见"central skills，不需要显式安装。

**协调/清理（Reconciliation）**

全量扫描完成后，执行清理：
- 删除不再存在于磁盘上的 skill 记录
- 删除不再存在的安装记录
- 删除不再存在的观察记录

### 设计启示

- SkillAsset 的 ID 应该使用 skill 目录名（slug），不是 UUID——这样跨平台天然去重。
- 扫描结果应该持久化到 SQLite，但每次全量扫描后要做 reconciliation 清理过期数据。
- link_type 的判定对后续安装/卸载逻辑至关重要，必须准确。
- 浅层扫描（一级）是 MVP 够用的；嵌套扫描是增强功能，可以后续迭代。

---

## 3. 安装逻辑 (→ Installation)

### 功能行为

安装操作将一个 SkillAsset 链接到指定的 RuntimeTarget。支持三种模式：

**symlink 模式**
- 在目标平台的 `global_skills_dir` 下创建一个符号链接，指向 skill 的 canonical_path（通常在 central 目录下）
- 使用**相对路径**符号链接，提高可移植性（比如 `../.agents/skills/my-skill` 而不是绝对路径）
- 如果目标位置已经有一个符号链接 → 替换（先删旧链接再创建新链接）
- 如果目标位置是一个实际目录 → **拒绝操作**，返回错误（不覆盖真实数据）

**copy 模式**
- 递归复制整个 skill 目录到目标位置
- 同样处理冲突：符号链接可替换，实际目录拒绝

**auto 模式（推荐默认）**
- 先尝试 symlink
- 如果 symlink 创建失败（Windows 上常见，需要管理员权限或开发者模式），降级为 copy
- 这是面向用户的默认行为

**通用 Agent 特殊处理**
- 如果目标平台是"通用 Agent"（共享 `~/.agents/skills/`），不创建实际链接
- 返回"central 目录中可用"的信息即可
- 因为这些平台天然能读取 central 目录下的 skills

**安装记录持久化**
- 每次安装成功后写入 `skill_installations` 表
- 主键是 (skill_id, agent_id)，同一 skill 在同一平台只有一条记录
- 记录字段：installed_path, link_type, symlink_target, created_at
- created_at 保留首次安装时间，后续重新扫描不覆盖

### 安全边界

- 绝不覆盖真实目录（只替换符号链接）
- 使用相对路径符号链接，避免绝对路径导致的跨机器失效
- Windows 下 symlink 失败时自动降级为 copy

### 设计启示

- Installation 实体需要记录 link_type 和 symlink_target，卸载时依赖这些信息做不同处理。
- "拒绝覆盖真实目录"是硬约束，不可绕过。

---

## 4. 中央化逻辑 (→ CanonicalLibrary)

### 功能行为

**自动中央化（Auto-Centralize）**

当用户试图将一个非 central 的 skill 安装到另一个平台时，系统先将该 skill 复制到 central 目录，再从 central 目录创建符号链接到目标平台。

具体流程：
1. 检查 central 目录下是否已存在同名 skill 目录
2. 如果不存在 → 将整个 skill 目录复制到 `~/.agents/skills/<skill_dir_name>/`
3. 在数据库中标记该 skill 为 `is_central = true`
4. 后续安装操作使用 central 目录下的副本作为 symlink 源

**Central Skills 删除**

删除 central skill 时的安全措施：
- 验证要删除的路径确实在 central root 下（防止路径穿越）
- 验证目录下有 SKILL.md 文件（确认是 skill 目录）
- 支持 cascade uninstall 选项：同时卸载所有已安装该 skill 的平台
- 跳过"共享安装"（即其他通用 Agent 因为共享目录而"看到"的情况）
- 删除操作：先删除安装记录、集合关联、解释缓存等数据库记录，再删除文件系统目录

### 设计启示

- CanonicalLibrary 路径默认为 `~/.agents/skills/`，可配置。
- 中央化是隐式操作——用户不需要显式"先归档再安装"，安装时自动完成。
- 删除 central skill 是高风险操作，必须有 cascade 选项和安全验证。

---

## 5. Collection 批量安装逻辑 (→ Collection)

### 功能行为

**Collection CRUD**

Collection 是 skill 的逻辑分组。支持创建（名称不可为空）、查看详情（含成员 skill 列表）、添加/移除 skill、更新名称/描述、删除（级联删除成员关系）。

**批量安装**

对一个 Collection 中的所有 skills，批量安装到指定的一个或多个 RuntimeTarget：
- 每个 (skill, agent) 对独立尝试安装
- 成功和失败分别收集，不因单个失败中断整个批次
- 返回结构：`{ succeeded: ["skill-a:claude-code", ...], failed: [{ agent_id, error }, ...] }`

**导出/导入**

Collection 可以导出为 JSON 文件：
```
{
  "version": 1,
  "name": "...",
  "description": "...",
  "skills": ["skill-id-1", "skill-id-2"],  // skill 的 slug ID，不是 UUID
  "createdAt": "...",
  "exportedFrom": "skills-manage"
}
```

导入时：
- 创建新的 Collection
- 遍历 JSON 中的 skill ID 列表，**只关联本地数据库中已存在的 skill**，不存在的静默跳过
- 这意味着导入一个 Collection 后可能只有部分 skill 被关联——这是预期行为

### 设计启示

- Collection 的导出格式使用 skill slug（人类可读的 ID），不是内部 UUID，确保跨机器可移植。
- 批量安装的"尽力而为"策略是正确的——用户可以在结果中看到哪些失败了。
- 导入时静默跳过不存在的 skill 是合理的，因为不同机器上安装的 skills 不同。

---

## 6. 数据实体

### 参考项目的实际数据模型（对照 PRD 领域模型）

| 参考项目实体 | PRD 领域模型 | 说明 |
|---|---|---|
| `agents` | RuntimeTarget | 平台注册表，含内置+自定义 |
| `skills` | SkillAsset | 扫描到的 skill 元数据 |
| `skill_installations` | Installation | skill ↔ agent 的安装关系 |
| `agent_skill_observations` | （PRD 未明确） | 只读/兼容性观察记录 |
| `collections` | Collection | skill 分组 |
| `collection_skills` | Collection ↔ SkillAsset | 多对多关联 |
| `scan_directories` | （PRD 未明确） | 扫描根目录配置 |
| `settings` | （通用 K/V） | 应用设置 |
| `discovered_skills` | （PRD Discover 功能） | 项目级发现的 skills |
| `skill_registries` | （Marketplace 源） | 远程 skill 仓库 |
| `marketplace_skills` | （Marketplace 缓存） | 远程 skill 缓存 |
| `skill_explanations` | （AI 解释缓存） | AI 生成的 skill 说明 |

### 关键设计点

**skills 表的 upsert 策略**：使用 `ON CONFLICT DO UPDATE`，但有一个重要细节——如果已有记录是 `is_central = true`，而新扫描到的是 `is_central = false`，则保留 central 版本的元数据（name, description, file_path 等）。这防止了扫描顺序导致的"降级"。

**skill_installations 的 created_at 保护**：upsert 时只更新 installed_path、link_type、symlink_target，**不更新 created_at**，保留首次安装时间。

**agent_skill_observations 的作用**：这是一个"观察"表，记录扫描时看到的 skill 状态，而非用户主动安装的关系。主要用于 Claude 插件 skills 和通用 Agent 的兼容性 skills。is_read_only 标记区分可写安装和只读观察。

**reconciliation 策略**：全量扫描后执行 `DELETE WHERE NOT IN (found_ids)`，清理不再存在的记录。这是一个"全量替换"策略，简单但要求每次扫描是完整的。

---

## 7. 需要保留的产品需求

从参考项目提炼的、PRD 中也应保留的关键产品行为：

1. **统一识别**：所有平台的 skills 使用同一个 ID（目录名 slug），跨平台天然去重。
2. **统一归档**：central 目录作为 canonical source of truth，所有安装操作的源头。
3. **自动中央化**：安装非 central skill 到其他平台时，自动先归档到 central。
4. **安全卸载**：symlink → 直接删除；copy + 有安装记录 → 备份后删除；真实目录 + 无记录 → 拒绝。
5. **链接类型透明**：前端展示每个 skill 的 link_type（native/symlink/copy），用户知道发生了什么。
6. **只读兼容性**：通用 Agent 天然看到 central skills，不创建冗余链接，标记为只读。
7. **批量安装尽力而为**：不因单个失败中断整批，收集成功/失败分别展示。
8. **Collection 跨机器可移植**：导出用 slug ID，导入静默跳过不存在的 skill。
9. **项目级发现**：递归扫描用户项目目录，发现散落在各处的 project-level skills。
10. **扫描后 reconciliation**：全量扫描后清理过期数据，保持数据库与文件系统一致。
11. **Claude 插件特殊处理**：插件目录下的 skills 是只读的，通过 observation 而非 installation 跟踪。
12. **符号链接循环防护**：使用 visited_dirs 跟踪 canonical path，防止递归扫描死循环。

---

## 8. 独立重实现的技术设计

### 架构决策

**MVP 后端栈**：Python 3.11+ / FastAPI / SQLite（stdlib sqlite3）/ pytest

**与参考项目的关键差异**：
- 参考项目是 Tauri 桌面应用（Rust + React），我们是 Python 后端 + MCP server + 未来桌面壳
- 参考项目使用 sqlx (Rust ORM)，我们使用 stdlib sqlite3（零依赖）
- 参考项目有 Marketplace 和 AI Explanation 功能，MVP 不包含

### 领域模型映射

按 PRD 定义的领域模型组织代码，而非照搬参考项目的模块划分：

```
RuntimeTarget   → platforms.py (注册表) + store.py (持久化)
SkillAsset      → registry.py (扫描/解析) + store.py (持久化)
Installation    → installer.py (安装/卸载) + store.py (持久化)
Collection      → collections.py (CRUD/批量) + store.py (持久化)
PatchProposal   → (MVP 后) patcher.py
AuditLog        → (MVP 后) audit.py
```

### 需要独立设计的部分（参考项目未覆盖）

1. **PatchProposal 系统**：参考项目完全没有此功能。AI 只能生成修改建议，用户审批后才执行——这是我们的核心差异化。
2. **AuditLog**：参考项目没有操作审计。我们需要记录每次文件写入操作，支持回滚。
3. **MCP Server 集成**：参考项目没有 MCP 接口。我们的 MCP tools 需要包装同样的核心逻辑。
4. **Validator**：参考项目没有 skill 质量验证。我们的 validator 检查内容长度、frontmatter 完整性、安全合约等。

### 测试策略

参考项目的测试模式值得借鉴：
- 使用内存 SQLite (`:memory:`) 做测试隔离
- 使用 tempfile 临时目录做文件系统操作测试
- 每个命令有独立的 `_impl` 函数，与 Tauri command handler 分离，方便单元测试

我们的 Python 实现应该：
- 核心逻辑与 FastAPI route handler 分离（已有此模式：`skill_registry.py`, `installer.py` 等）
- 测试使用 `:memory:` SQLite 或 tempfile
- 测试覆盖：扫描→安装→卸载全流程、自动中央化、copy 卸载需要记录+创建备份、拒绝删除无记录的真实目录、Collection 批量安装部分失败

### 性能注意事项

- 扫描应该跳过重型目录（node_modules, .git, target, build, dist 等）
- 根级扫描跳过隐藏目录（.开头的目录），但深层扫描允许隐藏目录（因为平台目录如 .claude/skills 是隐藏的）
- SQLite WAL 模式对并发读写很重要（参考项目已启用）
- Reconciliation 使用 `DELETE WHERE NOT IN (...)` 语句，skill 数量大时需要考虑参数限制
