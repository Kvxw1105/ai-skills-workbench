# AI Skills Workbench PRD v2

## 0. 一句话定位

AI Skills Workbench 是一个本地优先的 Agentic Desktop Control Plane。它统一识别本机 AI Agent、运行时、skills 目录与 MCP 工具，并由一个专门的 AI Agent 帮用户完成 skills 的扫描、统一、安装、卸载、诊断、重构、分发、回滚和团队同步。

第一阶段不是做大而全的 AI 平台，而是先打穿一个最重要的闭环：

> 本机所有 Agent 的 skills 都能被识别、集中管理，并可一键安装到任意目标 Agent 的 skills 目录。

## 1. 背景与参考对象

参考项目 `skills-manage` 已经验证了一个核心需求：用户需要从一个地方跨多个 AI coding agent 平台管理 skills。公开 README 明确说明它是 Tauri 桌面应用，用于从一个地方管理多个平台的 AI coding agent skills；它以 `~/.agents/skills/` 作为中央目录，并通过 symlink 将同一个 skill 安装到不同平台。

公开 README 还列出其已有功能：中央 skills 库、按平台安装/卸载、skill 详情、Markdown 预览、源码视图、AI explanation、collections、项目级 scan、Obsidian vault skills、marketplace、GitHub import、大规模搜索、懒加载、虚拟列表、多语言、主题和导航。

本产品可以学习这些功能边界和产品行为，但不复制源码、UI 结构、函数命名、数据库结构或具体实现。开发 AI 必须先阅读参考项目源码，总结功能行为，然后基于本 PRD 的独立领域模型重新实现。

## 2. 产品目标

### 2.1 MVP 目标

MVP 必须完成：

1. 自动识别本机常见 AI Agent / Runtime 的 skills 目录。
2. 支持中央 skills 库。
3. 支持从任意已发现位置将 skill 归一化到中央库。
4. 支持将任意中央 skill 一键安装到任意目标 Agent。
5. 安装方式支持 symlink、copy、auto fallback。
6. 支持卸载由本产品安装的 skill。
7. 支持扫描所有 Agent 当前已安装的 skills。
8. 支持 skill 详情预览和原始 Markdown 查看。
9. 支持 AI Agent 对 skill 进行质量诊断。
10. AI 只能生成 patch proposal，用户确认后才允许改文件。
11. 暴露本地 API，并预留 MCP server。

### 2.2 中长期目标

1. 从 skills 管理器升级为桌面 Agent 控制台。
2. 管理本机所有 Agent、MCP server、模型 provider、项目工作流。
3. 通过云端 relay 管理多设备 skills。
4. 支持团队共享、审批、版本、私有 registry。
5. 支持 skill marketplace 或团队内部模板市场。

## 3. 非目标

MVP 阶段不做：

1. 不做完整云同步。
2. 不做远程电脑命令执行。
3. 不做 marketplace 商业化。
4. 不直接操控其他 AI 工具 GUI。
5. 不让 AI 自动无审批写入或删除文件。
6. 不存储用户真实 API key 到云端。

## 4. 用户画像

### 4.1 AI 超级个体

用户同时使用 ChatGPT、Claude Code、Codex CLI、Cursor、Gemini CLI、Qwen、Trae、Windsurf 等工具，电脑里 scattered skills 很多，需要统一整理、安装、升级。

### 4.2 AI 创作者 / 自媒体人

用户会把选题、脚本、剪辑、营销、产品、复盘等方法沉淀为 skills，希望形成个人技能资产库。

### 4.3 独立开发者

用户希望给不同 coding agent 分发同一套 coding skills、review skills、test skills、release skills。

### 4.4 团队管理员

用户希望让团队共用一套标准 skills，并有版本、权限、审核和回滚。

## 5. 核心概念

### 5.1 Workspace

一个用户或团队的本地工作空间。包含平台配置、skills、collections、安装状态、日志、AI settings。

### 5.2 Runtime Target

一个可被安装 skill 的目标。可以是 Claude Code、Codex CLI、Cursor、Gemini CLI、自定义 Agent，也可以是某个项目目录的 `.skills`。

字段：

- id
- display_name
- category
- global_skills_dir
- project_skills_dir
- icon_name
- is_builtin
- is_enabled
- is_detected

### 5.3 Skill Asset

一个 skill 资产。通常是包含 `SKILL.md` 的目录，也可兼容 `skill.md` 或普通 Markdown skill。

字段：

- id
- slug
- name
- description
- dir_path
- file_path
- canonical_path
- source_runtime_id
- is_central
- link_type
- checksum
- tags
- created_at
- updated_at

### 5.4 Canonical Library

中央技能库。默认路径建议为：

```text
~/.agents/skills
```

但产品必须允许用户改成其他目录。

### 5.5 Installation

某个 skill 安装到某个 Runtime Target 的记录。

字段：

- skill_id
- runtime_id
- installed_path
- install_mode
- symlink_target
- status
- created_at
- updated_at

### 5.6 Collection

一组 skills 的组合。用于一键分发到多个 Runtime Target。

### 5.7 Patch Proposal

AI 生成的修改建议。不能直接写入文件，必须用户确认。

字段：

- proposal_id
- target_skill_id
- summary
- rationale
- diff
- risk_level
- created_by_model
- status

## 6. 参考项目源码学习清单

开发 AI 接手后必须先阅读源码并写一份 `SOURCE_LEARNING_NOTES.md`，但不得复制代码。重点看以下模块：

1. `README.md`
   - 学习产品范围、平台列表、中央目录、隐私策略、技术栈。

2. `src-tauri/src/commands/agents.rs`
   - 学习如何维护 Agent 列表。
   - 学习如何检测某个 Agent 是否存在。
   - 学习自定义 Agent 配置的产品需求。

3. `src-tauri/src/commands/scanner.rs`
   - 学习如何扫描 `SKILL.md`。
   - 学习如何解析 frontmatter。
   - 学习如何区分 native、copy、symlink。
   - 学习如何跳过无效目录。

4. `src-tauri/src/commands/linker.rs`
   - 学习一键安装的行为。
   - 学习 centralize 逻辑。
   - 学习相对 symlink 的必要性。
   - 学习 Windows symlink 失败后 fallback copy 的需求。
   - 学习拒绝覆盖真实目录的安全边界。

5. `src-tauri/src/commands/collections.rs`
   - 学习 collection 批量安装行为。
   - 学习部分失败返回结构。

6. `src-tauri/src/commands/discover.rs`
   - 学习 project-level skills、Obsidian vault skills、`.skills`、`.agents/skills`、`.claude/skills` 的发现逻辑。
   - 学习从 discovered skill 导入中央库或目标平台的需求。

7. `src-tauri/src/commands/skills.rs`
   - 学习 skill 详情、目录列表、读取内容、删除预览等需求。

8. `src-tauri/src/db.rs`
   - 学习应该持久化哪些实体：agents、skills、installations、observations、collections、settings、explanations。

9. `src-tauri/src/lib.rs`
   - 学习桌面端需要暴露哪些命令给前端。

10. `src/pages/*`
   - 学习界面信息架构，但不要复刻 UI。

## 7. 独立实现原则

必须执行：

1. 只学习公开功能和行为。
2. 不复制源码。
3. 不复制命名、模块结构、组件结构。
4. 不逐行翻译 Rust 到 Python / Go / TypeScript。
5. 使用本 PRD 定义的独立领域模型。
6. 所有高风险文件操作必须有 backup、diff、audit log。
7. AI 只生成 proposal，不直接执行 destructive 操作。
8. 支持 Apache 2.0 合规参考。如果 fork 原项目，必须保留 LICENSE / NOTICE；如果独立实现，则不要搬源码。

## 8. 功能需求

### 8.1 Runtime Target 自动检测

系统启动后扫描内置 runtime 列表。

内置目标至少包括：

- Central Skills: `~/.agents/skills`
- Claude Code: `~/.claude/skills`
- Codex CLI: `~/.agents/skills`
- Cursor: `~/.cursor/skills`
- Gemini CLI: `~/.gemini/skills`
- Qwen Code: `~/.qwen/skills`
- Trae: `~/.trae/skills`
- Windsurf: `~/.codeium/windsurf/skills` 或用户配置路径
- OpenCode: `~/.opencode/skills`
- Aider: `~/.aider/skills`

检测规则：

1. 如果 global_skills_dir 存在，则 `is_detected = true`。
2. 如果 global_skills_dir 不存在但父目录存在，也可视为该 agent 可能已安装。
3. 用户可手动添加自定义 Runtime Target。
4. 用户可禁用某个 Runtime Target。

验收标准：

- 用户打开 Runtime Targets 页面时能看到所有已支持平台。
- 每个平台显示 detected / missing / disabled。
- 自定义平台可添加、编辑、删除。

### 8.2 全局扫描 skills

系统扫描所有已启用 Runtime Target 的 skills 目录。

规则：

1. 每个 skill 优先识别子目录中的 `SKILL.md`。
2. 其次兼容 `skill.md`。
3. 再其次可识别单个 `.md` 文件作为 lightweight skill。
4. 解析 frontmatter 中的 `name` 和 `description`。
5. 计算 checksum。
6. 识别 link_type：native、symlink、copy。
7. 中央目录中的真实目录标记为 central native。
8. 平台目录中的 symlink 标记为 installed symlink。
9. 平台目录中的真实目录标记为 copy/native external。

验收标准：

- Central 页面能显示中央库所有 skills。
- Runtime 页面能显示某个 Agent 当前安装的 skills。
- 重复 skill 能以相同 slug / checksum / description 相似度识别。

### 8.3 Skill 统一 / Centralize

用户可以从任意 Agent 的 skill 目录中选中一个 skill，并执行“加入中央库”。

逻辑：

1. 如果 skill 已在中央库存在且 checksum 相同，建立引用关系。
2. 如果中央库不存在该 skill，复制整个 skill 目录到中央库。
3. 如果中央库存在同名但 checksum 不同，提示冲突：
   - 覆盖禁止；
   - 可创建 `skill-name-2`；
   - 可打开 Diff；
   - 可创建 merge proposal。
4. 中央化后更新 canonical_path。

验收标准：

- 从 Cursor 中发现的 skill 能加入中央库。
- 从 Claude Code 中发现的 skill 能加入中央库。
- 同名冲突不会静默覆盖。

### 8.4 一键安装到任意 Agent

用户可以选中一个中央 skill，选择一个或多个目标 Agent，一键安装。

安装逻辑：

1. 目标 Agent 为 Central 时无需安装。
2. 如果 skill 不在中央库，先 centralize。
3. 创建目标 skills 目录。
4. 优先使用 symlink。
5. symlink 目标使用相对路径，增强目录迁移兼容性。
6. 如果 symlink 创建失败且 install_mode=auto，则 fallback copy。
7. 如果目标路径已有 symlink，允许替换。
8. 如果目标路径已有真实目录或真实文件，拒绝覆盖并提示用户处理。
9. 持久化 installation 记录。

验收标准：

- 一个 skill 可安装到 Claude Code。
- 一个 skill 可安装到 Cursor。
- 一个 skill 可安装到 Codex CLI。
- 一个从 Cursor 发现的 skill 可先 centralize 再安装到 Claude Code。
- 批量安装部分失败时，成功和失败分别展示。

### 8.5 卸载

用户可以从某个 Agent 卸载 skill。

规则：

1. 如果安装记录显示是 symlink，删除 symlink。
2. 如果安装记录显示是 copy，先生成备份，再删除。
3. 如果没有安装记录但目标是 symlink，可以删除 symlink。
4. 如果没有安装记录且目标是真实目录，默认拒绝删除。
5. Central skill 删除必须走删除预览。

验收标准：

- 卸载不会误删中央库。
- 卸载不会误删用户手动创建的真实目录。
- 卸载 copy 前会生成备份。

### 8.6 Collection 批量安装

用户可创建 collection，并将多个 skills 加入 collection。

功能：

1. 创建 / 编辑 / 删除 collection。
2. 添加 / 移除 skill。
3. 一键安装 collection 到多个 Runtime Target。
4. 返回 succeeded 和 failed 列表。
5. 支持导出 / 导入 collection JSON。

验收标准：

- 一个 collection 可安装到多个 Agent。
- 部分失败不影响其他成功安装。

### 8.7 Skill 详情与预览

功能：

1. Markdown 预览。
2. Raw source 视图。
3. 文件树视图。
4. 元数据视图。
5. 安装状态视图。
6. AI explanation。
7. Quality Report。

### 8.8 AI Skill Doctor

AI Agent 分析 skill 质量。

能力：

1. 判断 description 是否适合作为触发条件。
2. 判断输入/输出契约是否清楚。
3. 判断流程是否可执行。
4. 判断是否缺示例。
5. 判断是否过长，应拆分。
6. 判断是否与其他 skill 重复。
7. 判断是否疑似包含 secret。
8. 生成修复建议。
9. 生成 patch proposal。

约束：

- AI 不得直接写文件。
- 所有修改进入 Patch Center。
- 用户确认后由 deterministic executor 写入。

### 8.9 Patch Center

功能：

1. 展示 AI 生成的 diff。
2. 展示风险等级。
3. 支持用户编辑 patch。
4. 支持 approve / reject。
5. approve 前创建备份。
6. apply 后写 audit log。
7. 支持 rollback。

### 8.10 MCP / API

MVP 先提供本地 REST API。

API：

- `GET /api/health`
- `GET /api/platforms`
- `GET /api/skills`
- `GET /api/skills/{skill_id}`
- `POST /api/skills/search`
- `POST /api/skills/{skill_id}/validate`
- `POST /api/installations`
- `DELETE /api/installations/{agent_id}/{skill_id}`

后续 MCP tools：

- `skills.search`
- `skills.read`
- `skills.validate`
- `skills.centralize`
- `skills.install`
- `skills.uninstall`
- `skills.propose_patch`
- `skills.apply_patch`
- `runtimes.list`
- `runtimes.detect`
- `collections.install`

## 9. UI 信息架构

### 9.1 Home

展示：

- 已检测 Agent 数量。
- 中央 skills 数量。
- 平台安装状态。
- 重复 skills。
- 低质量 skills。
- 最近安装 / 卸载 / patch。
- AI 推荐动作。

### 9.2 Runtime Targets

展示：

- Agent 名称。
- skills 路径。
- 检测状态。
- skill 数量。
- 支持 install/uninstall。
- 自定义平台管理。

### 9.3 Skills Library

展示：

- 中央库 skills。
- 所有平台发现的 skills。
- source runtime。
- link type。
- 安装到哪些 Agent。
- 一键安装按钮。

### 9.4 Skill Detail

展示：

- Markdown preview。
- Raw source。
- 文件树。
- Quality Report。
- Install matrix。
- AI Doctor。

### 9.5 Install Matrix

核心页面。

表格行是 skill，列是 Runtime Target。

状态：

- installed
- not installed
- symlink
- copy
- conflict
- missing

操作：

- install
- uninstall
- repair
- centralize
- diff conflict

### 9.6 Agent Doctor

聊天式界面，支持选择上下文：

- 单个 skill。
- 多个 skills。
- 一个 collection。
- 全部 skills。
- 某个平台的 skills。

### 9.7 Patch Center

所有待审批改动集中处理。

## 10. 数据模型

建议 SQLite 表：

### runtime_targets

- id TEXT PRIMARY KEY
- display_name TEXT
- category TEXT
- global_skills_dir TEXT
- project_skills_dir TEXT
- icon_name TEXT
- is_builtin BOOLEAN
- is_enabled BOOLEAN
- created_at TEXT
- updated_at TEXT

### skills

- id TEXT PRIMARY KEY
- slug TEXT
- name TEXT
- description TEXT
- file_path TEXT
- dir_path TEXT
- canonical_path TEXT
- source_runtime_id TEXT
- is_central BOOLEAN
- checksum TEXT
- content TEXT
- scanned_at TEXT

### skill_observations

- id TEXT PRIMARY KEY
- skill_id TEXT
- runtime_id TEXT
- observed_path TEXT
- link_type TEXT
- symlink_target TEXT
- checksum TEXT
- scanned_at TEXT

### installations

- skill_id TEXT
- runtime_id TEXT
- installed_path TEXT
- install_mode TEXT
- symlink_target TEXT
- status TEXT
- created_at TEXT
- updated_at TEXT
- PRIMARY KEY(skill_id, runtime_id)

### collections

- id TEXT PRIMARY KEY
- name TEXT
- description TEXT
- created_at TEXT
- updated_at TEXT

### collection_items

- collection_id TEXT
- skill_id TEXT
- sort_order INTEGER
- added_at TEXT
- PRIMARY KEY(collection_id, skill_id)

### patch_proposals

- id TEXT PRIMARY KEY
- skill_id TEXT
- summary TEXT
- rationale TEXT
- diff TEXT
- risk_level TEXT
- status TEXT
- model TEXT
- created_at TEXT
- updated_at TEXT

### audit_logs

- id TEXT PRIMARY KEY
- actor TEXT
- action TEXT
- target_type TEXT
- target_id TEXT
- before_snapshot TEXT
- after_snapshot TEXT
- created_at TEXT

### settings

- key TEXT PRIMARY KEY
- value TEXT

## 11. 技术选型

### MVP Backend

- Python 3.11+
- FastAPI
- SQLite
- pytest
- pathlib / shutil / os

### Desktop App

- Tauri v2
- React
- TypeScript
- Tailwind CSS
- Zustand or Jotai
- TanStack Query
- Monaco Editor
- diff viewer

### Later Core

- Rust or Go daemon
- SQLite WAL
- file watcher
- local MCP server
- REST + SSE / WebSocket

## 12. 安全要求

1. 默认只监听 localhost。
2. 文件写入前必须创建备份。
3. 拒绝覆盖真实目录。
4. symlink 删除必须确认目标是 symlink。
5. copy 删除必须有安装记录和备份。
6. secrets 不写日志。
7. AI 生成 patch 不自动 apply。
8. 用户可查看每次写入的 diff。
9. 后续云端同步必须端到端加密。

## 13. MVP 开发阶段

### Phase 0：源码学习与需求确认

交付：

- `SOURCE_LEARNING_NOTES.md`
- 平台路径清单
- 安装行为清单
- 风险清单

### Phase 1：Backend Core

交付：

- RuntimeTarget registry
- skill scanner
- centralize
- install
- uninstall
- validate
- REST API
- unit tests

### Phase 2：Desktop GUI

交付：

- Runtime Targets 页面
- Skills Library 页面
- Skill Detail 页面
- Install Matrix 页面
- Patch Center 页面

### Phase 3：Agent Doctor

交付：

- AI provider settings
- skill quality analysis
- patch proposal
- diff preview

### Phase 4：MCP Server

交付：

- MCP tools
- local permission policy
- Codex / Claude Code / Cursor 调用文档

### Phase 5：Team / Remote

交付：

- team registry
- git sync
- approval workflow
- remote node agent

## 14. 后端 MVP 骨架说明

交接包中包含 `backend/`，已经实现：

- 平台列表。
- skills 扫描。
- frontmatter 解析。
- checksum。
- centralize。
- install to agent。
- symlink/copy/auto。
- validator。
- REST API。
- pytest 测试。

运行：

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8717
```

测试：

```bash
cd backend
pytest -q
```

## 15. 验收清单

MVP 完成时必须通过：

1. 能显示所有内置 Runtime Target。
2. 能识别本机已存在的 Agent skills 目录。
3. 能扫描中央库 skill。
4. 能扫描 Claude Code skill。
5. 能扫描 Cursor skill。
6. 能把非中央 skill 复制到中央库。
7. 能把中央 skill 安装到任意目标 Agent。
8. symlink 安装失败时 auto fallback 到 copy。
9. 目标路径有真实目录时拒绝覆盖。
10. 能批量安装 collection。
11. 能卸载 symlink。
12. 不能误删真实目录。
13. 能生成质量报告。
14. API 有测试覆盖。
15. README 能让新开发者 10 分钟内启动。
