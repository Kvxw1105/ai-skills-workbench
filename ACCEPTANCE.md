# ACCEPTANCE

## 当前版本验收标准

### 一、后端
- [x] `pytest -q` 通过
- [x] 扫描、centralize、install、uninstall、matrix、validator 可用
- [x] persistence 生效

### 二、REST API
- [x] `/api/health`
- [x] `/api/scan`
- [x] `/api/overview`
- [x] `/api/platforms`
- [x] `/api/discover/scan`
- [x] `/api/discover/confirm`
- [x] `/api/discover/list`
- [x] `/api/skills`
- [x] `/api/skills/search`
- [x] `/api/skills/{id}`
- [x] `/api/skills/{id}/content`
- [x] `/api/skills/{id}/validate`
- [x] `/api/skills/{id}/centralize`
- [x] `/api/install-matrix`
- [x] `/api/installations`
- [x] `DELETE /api/installations/{agent_id}/{skill_id}`

### 三、MCP
- [x] stdio 启动成功
- [x] MCP 已注册到 Proma 全局
- [x] tools 可 import / smoke test

### 四、Web UI
- [x] 本地启动后浏览器可访问
- [x] 概览页
- [x] 运行平台页
- [x] 发现页
- [x] Skills 库页
- [x] 安装矩阵页
- [x] Skill 详情页

### 五、当前数字
- 测试结果：`15 passed`

## 不在本轮验收范围
- marketplace
- collections
- batch install
- 桌面壳
- AI Doctor
- Patch Center
