# AI Skills Workbench — 项目交接说明

## 当前状态
本项目已经从纯后端/MCP MVP推进到“本地可操作平台 MVP”：

- FastAPI 后端可运行
- Python stdio MCP server 可运行
- Proma 全局 MCP 已注册并启用
- 本地 Web UI 可通过 `http://127.0.0.1:8717/` 操作
- 当前测试：`15 passed`

## 当前能力
### 后端 API
- `GET /api/health`
- `POST /api/scan`
- `GET /api/overview`
- `GET /api/platforms`
- `POST /api/discover/scan`
- `POST /api/discover/confirm`
- `GET /api/discover/list`
- `GET /api/skills`
- `POST /api/skills/search`
- `GET /api/skills/{skill_id}`
- `GET /api/skills/{skill_id}/content`
- `POST /api/skills/{skill_id}/validate`
- `POST /api/skills/{skill_id}/centralize`
- `GET /api/install-matrix`
- `POST /api/installations`
- `DELETE /api/installations/{agent_id}/{skill_id}`

### MCP tools
- `runtimes_list`
- `skills_list`
- `skills_info`
- `skills_search`
- `skills_centralize`
- `skills_install`
- `skills_uninstall`
- `skills_install_matrix`
- `skills_validate`
- `agents_discover`
- `agents_confirm`

### Web UI
- 概览
- 运行平台
- 发现
- Skills 库
- 安装矩阵
- Skill 详情（含 `SKILL.md` 原文）

## 下一位 Agent 建议先读
1. `README.md`
2. `docs/PRD.md`
3. `prompts/NEXT_AI_PROMPT.md`
4. `docs/plans/2026-06-24-mcp-mvp.md`
5. `workspace-files-note.md`（本次验收记录）
6. `SOURCE_LEARNING_NOTES.md`

## 下一阶段最合理的方向
建议不要再回头重做后端基础架构，直接在现有基础上往下做：

### 优先级 A
1. 发现页体验细化
   - 候选结果排序/去重/状态标记
   - “已确认 / 未确认 / 已是内置平台”显示区分
2. Install Matrix 交互增强
   - 单元格直接 install/uninstall
   - 支持单 skill 对多平台批量安装
3. Runtime Targets 页增强
   - 展示 discovered 平台来源
   - path/open folder 交互

### 优先级 B
4. batch install API
5. collections
6. discover 的更深层 project 扫描

### 优先级 C
7. 桌面壳封装（Tauri/Electron）
8. AI Skill Doctor / Patch Center
9. marketplace

## 当前明确未做
- Marketplace
- Collections
- Batch install
- 自定义 Runtime CRUD
- 真正的桌面壳
- AI Doctor 接模型
- Patch proposal / rollback workflow

## 运行方式
### 启动 Web UI + REST
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8717
```
浏览器访问：`http://127.0.0.1:8717/`

### 启动 MCP server
```bash
cd backend
python -m app.mcp_server
```

### 测试
```bash
cd backend
pytest -q
```

## 注意事项
- 发现逻辑目前是 **home 目录一层扫描**，不是全盘扫描
- 发现页采用“默认全进，用户做减法”的确认策略
- `store.py` 是当前状态持久化核心，后续加能力优先复用它
- Web UI 是最小静态 SPA，挂在 FastAPI 下，没有独立前端构建链
