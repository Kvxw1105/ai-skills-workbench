# KV Codex Feishu Fusion MVP

This incubator record tracks a locally verified integration slice that combines:

- semantic project memory for fuzzy Chinese project references;
- safe Lark/Feishu workspace routing before Agent execution;
- isolated session reset on project switch;
- ambiguity confirmation and alias learning;
- a local-only cc-connect Bridge WebSocket client for the later Codex App Server phase.

## User outcome

The user can send messages such as:

- “那个笔记软件继续改星图”
- “做剪映草稿的项目看看字幕时间轴”
- “保存 ChatGPT 对话的工具继续做”

The resolver selects the correct local repository when confidence is high. When several projects match, it returns a small numbered choice and does not execute the original task until the user confirms. Cancellation discards the pending task.

## Verified slice

The standalone source package currently has 18 passing Node.js tests covering project scanning, fuzzy matching, current-project continuity, ambiguity, numeric confirmation, cancellation safety, alias persistence, Lark routing hooks, cc-connect registration, task sending, server events, and permission actions.

Local commits:

- `e848d61` — semantic project routing and cc-connect Bridge client
- `2fc02c5` — engineering rules and Windows CI

## Repository placement

This branch stores the durable incubator record and the Windows deployment prompt. The complete standalone source package remains isolated until it is applied and tested against the user's actual Windows Lark Bridge installation. This avoids mixing an unaccepted TypeScript integration into the Python/FastAPI runtime of AI Skills Workbench.

## External acceptance still required

- locate the actual installed/running Lark Bridge repository and profile;
- dry-run and apply the guarded integration script;
- run upstream `pnpm typecheck`, `pnpm test`, and `pnpm build`;
- restart the existing Windows background task without creating a duplicate instance;
- perform real mobile Feishu tests;
- keep cc-connect Phase 2 disabled until project routing passes acceptance.

See `AGENT_PROMPT.md` for the ready-to-run SwitchC/Codex handoff and `DELIVERY.md` for completion boundaries and rollback.
