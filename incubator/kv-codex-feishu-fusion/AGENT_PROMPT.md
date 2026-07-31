你现在在我的 Windows 本机和 SwitchC 环境中执行工程任务。请把“KV Codex Feishu Fusion MVP”安全合入我当前正在使用的 Lark Coding Agent Bridge，并进行真实飞书验收。

目标：我在手机飞书中说“那个笔记软件”“做剪映草稿的项目”“保存 ChatGPT 对话的工具”等模糊描述时，机器人自动定位正确本地仓库；只有歧义时让我回复数字；确认后自动切换 cwd、清空旧 session、继续原始任务并学习该称呼。

执行纪律：

1. 先找到当前实际运行的 `lark-channel-bridge` 安装位置、源码仓库、版本、启动 profile、Windows 后台任务与配置目录。不要凭猜测新建第二套实例。
2. 检查 `git status`、分支、commit、AGENTS.md 和未提交修改。任何已有修改、配置和密钥都不可覆盖、删除、暂存或提交。
3. 阅读交付包的 `README.md`、`integration/APPLY_TO_LARK_BRIDGE.md` 和全部测试。
4. 先执行 `npm test`，确认交付包测试通过。
5. 在目标 Lark Bridge 仓库执行：
   `node <本包路径>\scripts\apply-to-lark-bridge.mjs <目标仓库路径> --dry-run`
6. 检查 dry-run 只涉及预期文件后再正式应用。脚本失败时不要绕过锚点校验，不要手工盲贴；先核对上游版本差异并做最小兼容修改。
7. 配置 `LARK_PROJECT_ROOTS` 为我真实的项目根目录，优先包含 `D:\A-Project`。不要扫描整个 C 盘、用户主目录、Windows 或 Program Files。
8. 运行目标仓库的 `pnpm typecheck`、`pnpm test`、`pnpm build`。修复本次引入的问题，但不要顺手升级依赖或重构无关代码。
9. 保留我当前 Codex 的登录、模型、API endpoint、provider 和权限配置。不要要求我重新登录，不要读取或打印凭据内容。
10. 重启当前实际使用的 Lark Bridge profile，确认只有一个实例消费该飞书 App。
11. 使用真实手机飞书完成以下验收：
    - “看看那个笔记软件，继续改星图”能定位正确项目；
    - “看看那个 bridge 最近还有什么问题”能返回候选；
    - 回复数字后自动继续原始任务；
    - `/status` 保持原有行为；
    - 项目切换后 cwd 正确且旧 session 已隔离；
    - 重启 Bridge 后项目别名仍存在。
12. 未经我明确同意，不启用 cc-connect Phase 2，不修改现有 cc-connect 机器人和飞书 App，不开放公网端口。

完成后输出：实际仓库、分支和 commit；修改文件；测试命令与结果；Windows 后台任务状态；真实飞书往返证据；尚未验证项；回滚路径。不得把“代码已写”表述成“真实部署已完成”。
