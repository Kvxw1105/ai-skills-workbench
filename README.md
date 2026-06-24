# AI Skills Workbench Handoff v2

这是给下一位开发 AI / Codex / Claude Code / Cursor 的交接包。

## 内容

- `docs/PRD.md`：完整 PRD v2。
- `prompts/NEXT_AI_PROMPT.md`：可直接复制给开发 AI 的提示词。
- `backend/`：FastAPI 后端 MVP 骨架。

## 运行后端

```bash
cd backend
pip install -r requirements.txt
pytest -q
uvicorn app.main:app --reload --host 127.0.0.1 --port 8717
```

然后打开浏览器访问：`http://127.0.0.1:8717/`

### MCP 服务器（分离进程）

```bash
cd backend
python -m app.mcp_server
```

## 已实现

- Runtime Target 列表。
- skill 扫描。
- frontmatter 解析。
- checksum。
- centralize。
- install to agent。
- symlink/copy/auto。
- validator。
- REST API。
- SQLite 持久化 skills/installations 快照。
- install matrix API。
- Python stdio MCP server。
- 本地 Web UI（概览 / 运行平台 / Skills 库 / 安装矩阵 / Skill 详情）。
- Proma 全局 MCP 注册。
- pytest 单元测试。

## MCP MVP

当前已提供一个最小 Python stdio MCP server：

- 启动命令：`python -m app.mcp_server`
- 文件：`backend/app/mcp_server.py`
- 通信方式：stdio（适合本地工具与 Proma / Claude Desktop / 其他 MCP Host）

当前暴露的 tools：

- `runtimes_list`
- `skills_list`
- `skills_info`
- `skills_search`
- `skills_centralize`
- `skills_install`
- `skills_uninstall`
- `skills_install_matrix`
- `skills_validate`

Proma 全局 MCP 注册建议配置：

```json
{
  "type": "stdio",
  "command": "C:\\Users\\kvxkf\\AppData\\Local\\Programs\\Python\\Python312\\python.exe",
  "args": ["-m", "app.mcp_server"],
  "env": {
    "PYTHONPATH": "D:\\A-Project\\ai-skills-workbench-handoff-v2\\backend"
  }
}
```

## 快速启动

### REST API + Web UI（推荐，一个命令全开）

```bash
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8717
```

打开浏览器访问 `http://127.0.0.1:8717/` 即可进入本地 Web 管理平台。

### MCP 服务器（分离进程，供 Proma / Claude 等使用）

```bash
cd backend
python -m app.mcp_server
```

### 运行测试

```bash
cd backend
pytest -q
```

## 项目结构

```text
backend/
├── app/
│   ├── main.py            # FastAPI 应用 + REST API + Web UI 挂载
│   ├── mcp_server.py      # Python stdio MCP server
│   ├── skill_registry.py  # skills 扫描、搜索、central 优先取 skill
│   ├── installer.py       # centralize / install / uninstall
│   ├── store.py           # SQLite 持久化
│   ├── matrix.py          # Install Matrix 数据生成
│   ├── validator.py       # skill 质量验证
│   ├── models.py          # 数据模型
│   └── platforms.py       # 内置平台定义
├── tests/                 # pytest 测试
└── requirements.txt
web/
└── static/
    ├── index.html          # SPA 入口
    ├── app.js              # 前端应用逻辑
    └── style.css           # 样式
```
