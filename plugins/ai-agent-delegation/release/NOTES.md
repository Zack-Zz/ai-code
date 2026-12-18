# Agent Delegation release notes / Agent Delegation 发布说明

[English](#english) | [简体中文](#中文)

Stable releases use the [ai-code marketplace](https://github.com/Zack-Zz/ai-code).

## 1.0.1

### English

- Give ZCode and Antigravity one independently testable outcome each. With registered background workers, both can work in parallel without taking over the keyboard or switching windows.
- Follow assignments, resource waits and verification in the read-only dashboard. Hooks report progress, and the coordinator checks the original session and delivery before acceptance.
- Opt in to Codex Queue to notify the original loaded thread when the group is ready for review. Interrupted deliveries stay available for reconciliation. Session reuse, cancellation and reconnection now preserve the original task binding.

Install [Agent Bridge 1.0.1](https://github.com/Zack-Zz/ai-mcp/releases/tag/agent-bridge/v1.0.1) separately from GitHub Releases. Background workers require explicit project configuration. The end-to-end checks used simulated workers and an isolated Codex thread. Native desktop acceptance remains unverified.

### 中文

- 给 ZCode 和 Antigravity 各分配一个可以独立验收的完整任务。登记后台执行端后，两个会话可以并行工作，无需切换窗口或占用键盘。
- 在只读看板中查看任务分配、资源等待和验证进度。Hook 回报状态，协调者核对原会话与交付结果后再验收。
- 按需启用 Codex Queue，任务组准备好后通知已加载的原线程统一验收。投递中断后可核对恢复，连续复用会话、取消和重连时仍绑定原任务。

请从 GitHub Release 单独安装 [Agent Bridge 1.0.1](https://github.com/Zack-Zz/ai-mcp/releases/tag/agent-bridge/v1.0.1)，并为项目配置后台执行端。端到端检查使用模拟执行端与隔离的 Codex 线程，真实桌面宿主验收仍待完成。

## 1.0.0

### English

- Delegate a scoped task to a dedicated Claude Code, Codex or ZCode session. A follow-up or cancellation stays bound to that session.
- Ask Codex to coordinate ZCode and Antigravity desktop projects. The coordinator checks each project before sending, yields to user input and tracks work in the background. It checks ambiguous sends before retrying.
- Review the recorded changes and verification results before accepting a delivery. Agent Bridge keeps task state across restarts and serializes registered verification commands.

Install Agent Delegation from the ai-code marketplace or use the host package for Claude Code, Codex or ZCode. Configure Agent Bridge 1.0.0 separately. Desktop coordination also requires computer access in Codex. Antigravity is an execution target. Full host acceptance remains unverified.

### 中文

- 将限定范围的任务交给 Claude Code、Codex 或 ZCode 的独立会话。后续纠偏与取消都绑定原会话。
- 由 Codex 协调 ZCode 和 Antigravity 桌面项目。发送前核对项目，遇到用户输入时让路，在后台跟踪进度。发送结果不明时先核查原消息。
- 验收前可检查实际改动和验证结果。Agent Bridge 在重启后保留任务状态，统一排队执行已登记的验证命令。

从 ai-code 插件市场安装，或选用 Claude Code、Codex、ZCode 对应的安装包。需单独配置 Agent Bridge 1.0.0。协调桌面客户端还需要 Codex 的电脑操作能力。Antigravity 是执行目标。三个宿主的完整验收仍待完成。
