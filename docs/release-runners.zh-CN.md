# 发布 runner 与资源不足恢复

[English](release-runners.md) | 简体中文

默认 `runner_mode=hosted`。`runner_mode=local` 让同一发布及市场工作流在专用
macOS self-hosted runner 上运行，保留真实测试、独立验包、GitHub Release、市场
回执和环境审批。发版规则见[发布指南](publishing.zh-CN.md)。这里的市场是
**ai-code 插件市场**，与 GitHub Actions Marketplace 分开。

## 准备隔离 Mac

优先使用可重建 VM，或专用非管理员 macOS 账号；其中不放个人工作区、SSH agent、
云凭证、共享钥匙串及宿主账号配置。只允许经过审阅的 main 发布工作流使用本地
runner；PR/fork 作业继续用 GitHub-hosted runner。这台机器不运行其他不可信作业。
两个安装目录不构成作业隔离，环境审批也不会把自建机器变成隔离环境。机器可信性
不明时重建 VM/专用账号环境。[GitHub 安全指引](https://docs.github.com/en/actions/reference/security/secure-use#hardening-for-self-hosted-runners)
说明了持久污染风险，尤其不建议公开仓库使用未隔离的 self-hosted runner。

安装 runner、创建账号及修改机器配置另需操作人员明确授权，发布 fallback 辅助
程序不会代做。按各工作流配置准备当前 Node、Python、Codex 等依赖，并保证能
出站访问 GitHub 与包仓库。本地模式仍依赖 GitHub Actions、认证和环境审批可用。

当前固定的 `actions/setup-python` 在 macOS 上使用
`/Users/runner/hostedtoolcache`。在构建机中准备这个目录，授予 runner 账号写权限，
并在该账号下执行 `test -w /Users/runner/hostedtoolcache` 核对。外部源工作流将固定版本的
Codex CLI 安装在本作业的临时目录中。[setup-python 的 macOS 配置说明](https://github.com/actions/setup-python/blob/a26af69be951a213d495a4c3e4e4022e16d87065/docs/advanced-usage.md#macos)

## 分别登记两仓

个人账号仓库由仓库所有者进入 **Settings → Actions → Runners → New self-hosted
runner**，选择 macOS 和真实 CPU 架构。在私密终端执行页面当前下载、校验命令，
使用该仓库的短期注册令牌。不把令牌放到聊天、源码或采集日志中。
[GitHub 登记说明](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners)
列明了权限和安装步骤。

`Zack-Zz/ai-code` 与 `Zack-Zz/codex-plugin-any` 各需一次注册；单仓 runner 不能接
另一仓的作业。分别解压全新的 runner 程序，不复制已经注册实例的隐藏配置或
凭证。runner 名称与工作目录也分别配置：

| 仓库 | 安装目录示例 | Runner 名称 | 工作目录 |
|---|---|---|---|
| `ai-code` | `/Users/RELEASE_ACCOUNT/runners/ai-code` | `mac-ai-code-release` | `_work-ai-code` |
| `codex-plugin-any` | `/Users/RELEASE_ACCOUNT/runners/codex-plugin-any` | `mac-codex-any-release` | `_work-codex-plugin-any` |

在各安装目录用下载的 `./config.sh --url` 登记对应仓库，在交互提示中输入该仓库
注册令牌：

```sh
./config.sh --url https://github.com/Zack-Zz/ai-code
```

另一安装目录改用 `https://github.com/Zack-Zz/codex-plugin-any`。交互时输入上表中
各自的 runner 名称与工作目录，以及工作流本地 `runs-on` 要求的自定义标签
`ai-code-release-local`。
保留自动生成的 `self-hosted`、`macOS` 标签，所有请求标签必须匹配。自定义标签
只用于路由，不是权限边界。

两仓以后归入组织时，可改用限制到指定仓库的组织 runner group。公开仓库还需
相应 group 访问策略；不能假定个人账号 runner 具有组织共享能力。
[GitHub runner group 权限](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access)
提供了相关控制。

个人公开仓库的仓库级 runner 可能接到其他工作流的作业。若机器也可能
执行未经审阅的代码，使用一次作业一台的干净 VM，配置 `--ephemeral`，作业完成后销毁
实例和可写缓存。多作业发布需要为后续作业补充实例。使用支持工作流访问限制的组织
runner group 时，按实际调用关系允许两个发布工作流及中央市场工作流的受信 main 引用。
[GitHub 的临时 runner 说明](https://docs.github.com/en/actions/reference/runners/self-hosted-runners#ephemeral-runners-for-autoscaling)

## 手动启动、查看与停用

在专用账号下，各开一个终端，从对应安装目录前台启动：

```sh
cd /Users/RELEASE_ACCOUNT/runners/ai-code
./run.sh
```

源仓 runner 同样从自己的目录运行。调度前分别在两仓 Runners 设置核对标签与
`Idle` 状态；`Offline` 无法接单。同时核对磁盘空间和工作流依赖。

本 fallback 保持前台手动运行，不安装自动启动服务。运行均到终态后，在两个
runner 终端分别按 Ctrl-C，确认两仓显示 `Offline`。之前若已安装服务，在各自目录
运行 `./svc.sh stop`，有明确授权时再用 `./svc.sh uninstall` 禁止服务自动启动。
作业还在上传或部署时，不能用杀 runner 进程代替取消并核查 workflow。
[GitHub 移除指南](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/remove-runners)
区分了临时停机与永久移除；永久移除按对应仓库 Remove runner 页面及其临时令牌
操作。

## 先判定原因，再切换

工作流重跑后，辅助程序使用最新一次尝试判断 runner 是否分配失败，并核对该发布运行
历次尝试中的写入作业。返回 `check_publication` 时，先回读原 Release 和市场登记结果。
较早尝试中已有步骤失败时，后续同一作业通过才清除该失败。在此之前，
`diagnose_failure` 会给出待诊断的作业、步骤和尝试编号。

| 观察到的状态 | 下一步 |
|---|---|
| 测试、lint、原生沙箱或打包失败 | 调查/修复真实失败，不能通过切 runner 声称检查通过 |
| 等待环境审批 | 保留 pending，由有资格的审核人在 GitHub 批准 |
| 通知在查找期限内未找到中央运行 | 查已有中央运行与回执，当前结果未知 |
| Hosted 作业明确提示容量不可用，或确认存在容量故障 | 准备本地 runner，再按下面步骤切换 |
| 仅显示 queued | 核对 annotations、匹配 runner 和并发运行，排队本身不能证明资源不足 |

若作业已获得 runner、失败点是 macOS 原生能力，可在已有构建授权下显式运行同一 SHA
的 `operation=build, runner_mode=local, expected_sha=原提交` 作对照，保留两边日志。
本地运行同样需要通过完整测试。定位到环境差异后，可依据该项目接受的本地环境
验证结果继续正式发布。涉及代码或测试修复时，对修复后的提交重新构建。

1. 读取源仓与中央旧运行状态、发布回执、tag、Release 附件和市场记录，保留原版本
   与哈希。
2. 本产品旧运行仍活跃时，取消并等待终态，再启动替代运行；已经到终态时不再
   取消。确认旧运行是否已经调度中央；
   替换相同登记时也先处理该中央运行。不取消其他产品，不并发 hosted/local 发布。
3. 尚未完成公开时，用 `runner_mode=local` 构建已复核 main SHA；成功后再发布，
   并把成功 build 的 `head_sha` 填入 `expected_sha`。Release 已公开时，只使用
   原五个已验证事实恢复缺失的中央登记。保留 `plugin-release`
   和 `plugin-marketplace` 审批。
4. 跟进替代运行和中央运行到终态，回读公开附件与市场记录。中断后先重新核对
   远端状态再重试；取消不等于回滚。

通过现有已授权 GitHub 登录查看或取消确认过的运行；替换两个占位值，取消后
再次读取状态：

```sh
gh run view OLD_RUN --repo OWNER/REPO --json status,conclusion,headSha,jobs,url
# 仅在该运行仍活跃时：
gh run cancel OLD_RUN --repo OWNER/REPO
gh run view OLD_RUN --repo OWNER/REPO --json status,conclusion,url
```

取消请求成功不等于已经到终态，也不能只因辅助程序查找超时就取消健康运行。

不要为恢复 runner 资源升插件版本、移动 tag、覆盖同版资产或手改市场清单。
分别报告本地检查、Actions、Release 和市场结果。runner 执行不证明插件安装、
原生搜索或宿主运行时验收通过。

只读 fallback plan 与显式 dispatch 命令见[发布指南](publishing.zh-CN.md)，保持
计划中的 runner 选择和输入一致。
辅助程序只接受有明确 hosted runner 未分配告警的旧终态运行，且 main SHA
不能改变。它不自动取消、不发布，不把超时或测试失败推断为资源不足。main 已
前进时，复核新 SHA 后显式运行 local build。
旧版运行名只有 `Build & publish plugins / 构建与发布插件`，不能识别产品。即使
资源告警属实，也不足以自动调度，辅助程序返回 `manual_review`。先根据原运行
输入/日志和源码核对产品，再手动以 `expected_sha` 绑定已审 main SHA 运行 local
build。不能用辅助程序的 `--plugin` 参数反推原产品；main 已变化则先复核新内容。
