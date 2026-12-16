# Agent Delegation release notes / Agent Delegation 发布说明

[English](#english) | [简体中文](#中文)

Stable releases use the [ai-code marketplace](https://github.com/Zack-Zz/ai-code).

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
