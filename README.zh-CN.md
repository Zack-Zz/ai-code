# ai-code

[English](README.md) | 简体中文

> CodeVow、CodeStack 和 Agent Delegation 均可从 `ai-code` 市场安装。
> 旧插件 ID 已退役。[已发布记录](published/index.json)是可安装版本的权威来源，
> 已发行快照保持不可变。已有用户的重新安装步骤见
> [身份迁移](docs/migrations/2026-10-27-plugin-identities.zh-CN.md)。

ai-code 是一个 AI 编码插件项目，帮助你在 Claude Code、Codex、ZCode 和 DeepSeek Harness 中
规划任务、开发代码、审查改动，以及与其他编码助手协作。

项目把可复用的技能、规则和辅助工具组织成独立插件。你可以按需要选择插件，
也可以开发自己的插件。各插件独立维护功能和配置，共用安装包构建与分发工具。

## 项目内容

| 插件 | 用途 | 使用说明 |
|---|---|---|
| **CodeVow** | 规划改动、测试驱动开发、排查问题、审查代码与验证结果 | [CodeVow](plugins/codevow/README.zh-CN.md) |
| **Agent Delegation** | 将任务交给独立的 Claude Code、Codex 或 ZCode 会话，并收回结果；需要 Agent Bridge | [Agent Delegation](plugins/ai-agent-delegation/README.zh-CN.md) |
| **CodeStack** | 为当前改动或审查应用精选的 Rust、Java、数据访问和多语言前端约定 | [CodeStack](plugins/codestack/README.zh-CN.md) |

| 目录或文件 | 内容 |
|---|---|
| `plugins/` | 插件源码、使用说明、配置、适配与测试 |
| `tooling/` | 通用校验、构建、包检查和分发工具 |
| `tests/` | 公共工具测试和插件测试汇总 |
| `docs/` | 安装、开发、维护及参考文档 |
| `catalog.json` | 注册的插件目录 |
| `published/` | 市场分发所需的正式记录与安装内容 |

## 安装与使用

通过 ai-code 插件市场安装，或从 GitHub Release 下载对应编码助手的安装包。
插件市场名为 `ai-code`，来源是 `Zack-Zz/ai-code` 的 `main` 分支。
正式可用版本以仓库当前的[发行记录](published/index.json)和各宿主市场清单为准。
**CodeVow**（`codevow`）与 **CodeStack**（`codestack`）
共享同一个市场，分别安装、分别发布。选择插件前先在宿主中刷新市场。
**Agent Delegation**（`ai-agent-delegation`）可在 Codex、Claude Code 和 ZCode 中从同一市场安装。

按宿主选择桌面端或 CLI 安装步骤：

| 宿主 | 安装指南 |
|---|---|
| Codex | [桌面端与 CLI](docs/installation.zh-CN.md#codex) |
| Claude Code | [桌面端与 CLI](docs/installation.zh-CN.md#claude-code) |
| ZCode | [桌面端与 macOS 应用内置 CLI](docs/installation.zh-CN.md#zcode) |
| DeepSeek Harness | [桌面端与独立 npm CLI](docs/installation.zh-CN.md#deepseek-harness) |
| Google Antigravity | [桌面端与 CLI 的 GitHub 安装方式](docs/installation.zh-CN.md#google-antigravity) |

在系统终端执行以下 CLI 命令，每条成功后再执行下一条。如果已使用正确来源
添加 `ai-code`，从第二条命令的刷新市场步骤继续。

### Codex CLI 快速开始

```sh
codex plugin marketplace add Zack-Zz/ai-code --ref main
codex plugin marketplace upgrade ai-code
codex plugin add codevow@ai-code
```

### Claude Code CLI 快速开始

使用 **Claude Code 2.1.224 或以上版本**：

```sh
claude plugin marketplace add https://raw.githubusercontent.com/Zack-Zz/ai-code/refs/heads/main/.claude-plugin/marketplace.json
claude plugin marketplace update ai-code
claude plugin install codevow@ai-code --scope user
```

安装后重新开启会话，或在 Claude Code 会话内执行 `/reload-plugins`。
也支持 GitHub 简写，详见[安装指南](docs/installation.zh-CN.md#claude-code)。

### ZCode

在桌面端插件市场使用
[ZCode 专用索引](https://raw.githubusercontent.com/Zack-Zz/ai-code/refs/heads/main/marketplace.json)。
桌面端步骤与 macOS 应用内置 CLI 命令见
[ZCode 安装指南](docs/installation.zh-CN.md#zcode)。

完整安装步骤和插件用法见以下指南：

- [安装指南](docs/installation.zh-CN.md)：各宿主的市场与 GitHub 安装、更新、卸载及故障处理。
- [CodeVow 使用说明](plugins/codevow/README.zh-CN.md)：任务示例、协作模式和项目配置。
- [Agent Delegation 使用说明](plugins/ai-agent-delegation/README.zh-CN.md)：依赖准备、任务派发、续接和取消。
- [CodeStack 使用说明](plugins/codestack/README.zh-CN.md)：支持的规则范围、自动选择和市场可用状态。

安装后新建会话，告诉编码助手你要完成什么任务。

### DeepSeek Harness

[DSH 自定义市场索引](https://raw.githubusercontent.com/Zack-Zz/ai-code/main/published/dsh/index.json)
和两个插件包均已发布。桌面端自带 Node.js 与 pnpm，无需另行安装 npm CLI。
桌面端与独立 npm CLI 的安装路径见
[Harness 安装说明](docs/installation.zh-CN.md#deepseek-harness)。CodeVow 1.0.8 和
CodeStack 1.0.1 的 `engines.dsh` 与 DSH peerDependencies 均声明最低
`>=0.2.1-rc.2`。RC3 及更高版本可通过此版本门槛；范围匹配不代表未来 API
兼容已经验证。[有界 RC3 桌面探针](plugins/codevow/docs/verification/2026-10-28-dsh-reviewer-startup.md)
已验证发布前的 1.0.8 候选版重启加载和一次只读 Reviewer 委派；完整宿主验收仍为 pending。

## 开发与贡献

从[开发指南](CONTRIBUTING.zh-CN.md)开始：准备环境、修改现有插件、运行测试、
构建安装包和在本地试用。

新增插件请继续阅读[插件作者指南](docs/plugin-authoring.zh-CN.md)。项目结构见
[总体架构](docs/architecture.zh-CN.md)，发行维护见[维护者发布指南](docs/publishing.zh-CN.md)。

## 常见问题与其他说明

**需要安装 Node.js 或 Python 吗？** CodeVow 的 Markdown 技能无需这两个运行时；
可选管理工具需要 Python 3.11+。Agent Delegation 需要 Python 3 和外置 Agent
Bridge。CodeStack 只提供 Markdown 指令，无需额外运行时。完整要求见各插件说明。
源码开发环境见开发指南。

**三个插件必须一起使用吗？** 每个插件都可以独立使用。CodeVow 组织当前编码工作，
Agent Delegation 负责你明确要求的独立会话任务；CodeStack 提供精选的代码和项目约定，
无需依赖前两个插件。功能上的独立关系不代表三个插件都已进入正式市场。

**如何更新或报告问题？** 更新步骤见安装指南；问题和建议请提交到
[GitHub Issues](https://github.com/Zack-Zz/ai-code/issues)，注明所用插件、编码助手
及复现步骤。[文档导航](docs/README.zh-CN.md)汇总当前指南和参考资料。

## 许可证与来源

[MIT](LICENSE)，另见 [NOTICE](NOTICE)。仓库早期历史派生自 Affaan Mustafa
的 ai-code。CodeVow 演进自 backend-engineering-lite，其许可证保留在
[插件目录](plugins/codevow/LICENSES/backend-engineering-lite.txt)。
