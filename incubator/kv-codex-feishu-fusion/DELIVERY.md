# Delivery Status

## MODE

IMPLEMENT → VERIFY → HANDOFF

## TARGET

在飞书自然语言消息进入 Lark Bridge Agent 队列前，自动解析用户所指项目，必要时进行轻量确认，切换正确工作目录并隔离旧会话；同时为后续接入 cc-connect Codex App Server 内核提供真实 Bridge WebSocket 客户端。

## COMPLETED

- 本地项目自动扫描与身份证生成；
- 项目语义匹配、当前项目连续对话、最近活动加权；
- 高置信度自动路由；
- 多候选确认与数字选择；
- 用户确认别名学习与持久化；
- 取消选择时不执行原任务；
- Lark Bridge 消息入口集成钩子；
- 安全合入脚本、备份与锚点校验；
- cc-connect Bridge WebSocket 注册、任务发送、事件接收和权限卡片回传协议客户端；
- SwitchC/Codex 接管提示词与真实飞书验收清单。

## VERIFICATION

- `npm test`：18/18 通过；
- `node --check scripts/apply-to-lark-bridge.mjs`：通过；
- 模拟 `lark-channel-bridge` 仓库执行 dry-run + apply：通过；
- 验证自动备份、新文件复制与 `channel.ts` 锚点修改：通过；
- `git diff --check`：通过。

## ENGINEERING STATUS

- EDITED: yes
- LOCALLY_VERIFIED: yes
- COMMITTED: local commit `2fc02c5`
- PUSHED: staging handoff only
- PR_UPDATED: draft PR planned from `codex/feishu-fusion-mvp`
- CI_PASSED: local Windows-oriented CI command passed; GitHub CI pending
- RELEASED / SWITCHC DEPLOYED: no
- REAL FEISHU E2E: no

## SOURCE ARTIFACT

The complete source package is maintained as a standalone local Git repository and downloadable ZIP during this handoff. It includes project-memory routing, Lark integration hooks, cc-connect Bridge client, tests, Windows CI, and a safe apply script.

## BLOCKED EXTERNAL ACCEPTANCE

当前运行环境无法访问用户 Windows、SwitchC、本地飞书 App、现有 Lark Bridge 源码目录和 cc-connect 进程，因此无法完成真实部署、后台任务重启和手机飞书往返验收。

## ROLLBACK

自动合入脚本会把原始 `src/bot/channel.ts` 保存到：

```text
<lark-bridge>/.kv-fusion-backup/<timestamp>/src/bot/channel.ts
```

删除新增的 `src/project-memory/` 与 `src/integration/lark-project-routing-hook.ts`，再恢复该备份即可。
