# 给 Codex / Claude Code / Cursor 的开发提示词

你现在接手开发 **AI Skills Workbench**。

这不是简单复制某个开源项目，而是基于公开需求和参考行为，从零开发一个独立的本地优先 Agentic Desktop Control Plane。

## 你的第一任务

先阅读交接包中的：

1. `docs/PRD.md`
2. `backend/` 现有 MVP 骨架
3. 如果提供了参考项目源码压缩包 `skills-manage-main.zip`，请解压并阅读以下文件：
   - `README.md`
   - `src-tauri/src/commands/agents.rs`
   - `src-tauri/src/commands/scanner.rs`
   - `src-tauri/src/commands/linker.rs`
   - `src-tauri/src/commands/collections.rs`
   - `src-tauri/src/commands/discover.rs`
   - `src-tauri/src/commands/skills.rs`
   - `src-tauri/src/db.rs`
   - `src-tauri/src/lib.rs`

阅读源码的目的：学习产品行为和边界，不是复制实现。

你必须先产出：

```text
SOURCE_LEARNING_NOTES.md
```

内容包括：

1. 参考项目的 Agent 检测逻辑。
2. 参考项目的 skills 扫描逻辑。
3. 参考项目的一键安装逻辑。
4. 参考项目的 centralize 逻辑。
5. 参考项目的 collection 批量安装逻辑。
6. 参考项目的数据实体。
7. 我们需要保留的产品需求。
8. 我们要独立重构的技术设计。

## 严格约束

1. 不复制参考项目源码。
2. 不逐行翻译 Rust 到 Python / TypeScript / Go。
3. 不复用参考项目函数名和模块组织。
4. 只学习功能行为。
5. 按本 PRD 的领域模型实现：RuntimeTarget、SkillAsset、Installation、Collection、PatchProposal、AuditLog。
6. 所有写文件操作必须可审计、可回滚。
7. AI 不得自动写入 skill，只能生成 patch proposal。

## 当前 MVP 必须优先做的能力

核心闭环：

> 本机任意一个 Agent 目录里的 skill，都能被扫描、识别、加入中央库，并一键安装到任意其他 Agent 的 skills 目录。

优先级 P0：

1. Runtime Target registry。
2. 本机 Agent skills 路径检测。
3. 全局 skills 扫描。
4. `SKILL.md` / `skill.md` 识别。
5. frontmatter name / description 解析。
6. link_type 识别：native / symlink / copy。
7. centralize：从非中央目录复制到中央库。
8. install：中央库到任意 Runtime Target。
9. install mode：symlink / copy / auto。
10. uninstall：只安全删除本产品安装的 symlink/copy。
11. REST API。
12. 单元测试。

## 需要实现或完善的 API

```text
GET    /api/health
GET    /api/platforms
GET    /api/skills
GET    /api/skills/{skill_id}
POST   /api/skills/search
POST   /api/skills/{skill_id}/validate
POST   /api/installations
DELETE /api/installations/{agent_id}/{skill_id}
POST   /api/skills/{skill_id}/centralize
GET    /api/install-matrix
```

## 推荐下一步开发顺序

1. 跑通 backend 测试：`pytest -q`。
2. 补 SQLite 持久化层。
3. 增加 installation records。
4. 增加 `centralize` API。
5. 增加 install matrix API。
6. 增加 batch install API。
7. 增加 file watcher 和 SSE events。
8. 开始 Tauri + React UI。
9. 实现 Runtime Targets 页面。
10. 实现 Skills Library 页面。
11. 实现 Install Matrix 页面。
12. 实现 Skill Detail 页面。
13. 实现 AI Skill Doctor。
14. 实现 Patch Center。
15. 实现 MCP server。

## 代码交付格式

每轮开发后输出：

1. 修改了哪些文件。
2. 新增了哪些 API。
3. 测试结果。
4. 当前限制。
5. 下一步建议。

## 强制测试

至少覆盖：

1. 扫描中央库 skill。
2. 扫描平台目录 skill。
3. 从非中央目录 centralize。
4. 从中央库 install 到 Claude Code。
5. 从中央库 install 到 Cursor。
6. 目标已有真实目录时拒绝覆盖。
7. symlink 可卸载。
8. copy 不在无备份情况下删除。
9. validator 能识别缺少 description / examples / input / output。

## 运行命令

```bash
cd backend
pip install -r requirements.txt
pytest -q
uvicorn app.main:app --reload --host 127.0.0.1 --port 8717
```

## 最重要的一句话

不要只做一个 skills 列表。要做的是一个 **统一识别、统一归档、统一安装、统一诊断、统一分发** 的本机 Agent skills 控制台。
