# PROJECT_PROGRESS

## 截止 2026-06-24 的里程碑

### Milestone 1 — Backend / MCP MVP
已完成：
- Runtime 列表
- skills 扫描 / 搜索 / detail
- centralize
- install / uninstall
- SQLite 持久化（skills / installations）
- install matrix
- validator
- Python stdio MCP server
- Proma 全局 MCP 注册
- REST / MCP smoke test

### Milestone 2 — 平台化 MVP
已完成：
- `POST /api/scan`
- `GET /api/overview`
- `GET /api/skills/{id}/content`
- 发现页 API
- 本地 Web UI：概览 / 平台 / 发现 / skills / matrix / detail
- 发现逻辑：home 一层扫描 + 默认全进、用户做减法确认
- 测试提升到 15 passed

## 当前版本结论
这是一个可运行、可使用、可验收的本地平台 MVP，不再只是 MCP/后端原型。

## 下一步 backlog
### 高优先级
- 发现页体验细化（候选去重、排序、状态）
- 安装矩阵直接 install/uninstall
- 批量安装

### 中优先级
- collections
- discover 深层 project 扫描
- runtime 自定义管理

### 低优先级
- 桌面壳
- AI Doctor
- Patch Center
- marketplace
