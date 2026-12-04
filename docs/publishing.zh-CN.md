# ai-code 维护者发布指南

[English](publishing.md) | 简体中文

先在本地准备版本和说明，审阅并提交源码，再使用 GitHub Actions 的
[Build & publish plugins / 构建与发布插件](../.github/workflows/release.yml)。
这是构建制品、公开 Release 和更新正式市场的唯一手动入口。用户安装见
[安装指南](installation.zh-CN.md)，源码开发见
[开发指南](../CONTRIBUTING.zh-CN.md)。

## 插件版本升级规范

本规范独立适用于每个插件，包括从外部仓库登记的产品：

- 按 `product_id` 独立选择版本。仓库和共享市场没有统一的插件版本；其他产品
  保持自己的版本，同一产品的各宿主包共用该产品版本。
- 选版本前，对照目标产品最近已公开正式 Release 的发行内容。发行内容包括
  白名单资源、宿主适配及生成内容、公开产品元数据和发行 README。仅改版本号、
  仅为升号编写的发行说明和验收记录维护，不单独构成内容变化。测试/CI、这些
  输入以外的维护文档、其他插件变更，也不构成发行内容变化；仓库 HEAD 或源码
  来源哈希变化本身也不构成变化。
- 相同发行内容已公开时，保留已发布版本，不创建新 Release。仅市场登记缺失时，
  使用原 Release 和原已验证事实恢复，不为重跑构建或通知市场而升号。
- 新插件的初始正式版本为 `1.0.0`。已有已发布 `0.x` 版本及历史记录不回写；
  继续沿用其既有序列，除非用户明确指定目标版本或升级级别。
- 有发行内容变化时，默认只升级一个补丁版本，即 `X.Y.Z → X.Y.(Z+1)`，例如
  `1.0.5 → 1.0.6`、`0.1.0 → 0.1.1`。
- 以该插件最近已发布正式版为基线。同一轮未发布改动共用一个候选版本，
  不因每次提交、Review、修复或重复验证而继续加号。
- 插件 ID 或名称迁移时，沿用原插件的版本序列。改名、新增宿主、新功能或
  不兼容改动，都不构成 AI 自行提升主版本、次版本或跳号的授权。
- 只有用户明确指定目标版本或升级级别时，才偏离默认规则。实现、Git 交付或
  发布授权，不等于允许 AI 自行选择更大的版本增量。
- 仅在用户要求时使用 preview。同一目标版本继续发布 preview，且用户未指定
  序号时，只将 `preview.N` 加 1。已发布版本及历史记录保持不可变。

准备版本前先只读检查发行内容状态：

```sh
python3 tooling/plugin_tool.py release version-status --plugin ID
```

结果报告 `first_release`、`changed` 或 `unchanged`、基线版本/提交、当前版本和
`suggested_version`。外部产品使用已更新 ai-code 的工具并传入 `--root /源仓绝对路径`。
基线可来自规范标签或市场记录，须与远端事实核对：中断发布预留的标签不代表
Release 已公开。内容未变但 Release 缺失/draft 时，复用预留版本继续发布；已公开
但市场未同步时恢复登记；已公开且市场一致时跳过发布。本地 Git 对象不全或远端
状态未核实，不能证明首次发布。`prepare-version` 省略 `--version` 时使用
`suggested_version`，显式传入时仍按内容规则核对；preview 仍需明确选择。
制品构建继续使用产品固定的工具版本，本地使用新版本准备工具不意味着更新工具锁。

## 让 AI 准备版本

例如：“帮我准备 CodeVow 1.0.3：增加本地版本准备命令，简化发布流程。”
给出目标插件和改动说明即可，目标版本可选；未指定时先核对发行内容，再按上述规则选择。
由 AI 起草中英说明并准备源码 diff 供审阅。

可使用本仓库的项目技能
[$ai-code-plugin-release](../.agents/skills/ai-code-plugin-release/SKILL.md)，例如：
“用 $ai-code-plugin-release 准备 CodeVow 1.0.3，检查并审阅改动后按本次授权交付 Git。”

本地 helper 读取非空 UTF-8 Markdown 正文，包含 `### English` 和 `### 中文`
两个段落，不含版本标题。例如由 AI 写入 `/private/tmp/codevow-1.0.3-notes.md`：

```markdown
### English

- Add local version preparation and simplify publishing.

### 中文

- 增加本地版本准备命令，简化发布流程。
```

从仓库根目录先预览，再应用本地修改：

```sh
python3 tooling/plugin_tool.py release prepare-version --plugin codevow --version 1.0.3 --notes-file /private/tmp/codevow-1.0.3-notes.md
python3 tooling/plugin_tool.py release prepare-version --plugin codevow --version 1.0.3 --notes-file /private/tmp/codevow-1.0.3-notes.md --apply
```

默认命令不写文件。`--apply` 只更新目标插件的 `product.json` 版本和
`release.json` 声明的说明文件，插入该版本章节并保留历史。已有完全相同章节
幂等。可修订当前未打标签的候选版本说明，保留其他历史章节和冻结版本的说明。若新字节使旧宿主证据失效，计划明确
列出要重置的验收槽，以及要移除的有效生成摘要
`release/acceptance-proof.json`；私有材料和已发布记录保留。每项变更提供
old/new 字节和哈希，宿主验收仍报告 `unverified`。输入路径须安全且无符号
链接；macOS 临时文件可用 `/private/tmp` 等物理路径。

helper 不自动 commit、push、tag、构建、发布或安装。审阅源码 diff 与验证报告
后，明确授权本次 commit 和 push，再运行 Actions。根 private `package.json`
与适配器模板不作为插件版本来源。

## 版本与本地检查

`product.json` 是插件身份、版本、宿主、publisher 和资源白名单的唯一来源。
`release.json` 声明说明、双语 readme 和可选宿主证据路径，不复制版本。
版本只接受 `X.Y.Z` 或 `X.Y.Z-preview.N`，数字无前导零，不接受其他后缀或
build metadata；preview 序号按数字比较。标签 `ID/vVERSION` 和发行种类自动
派生。

| 版本 | GitHub Release | 市场 |
|---|---|---|
| `X.Y.Z-preview.N` | 公开 Prerelease | 不更新 |
| `X.Y.Z` | 公开正式 Release | 公开成功后自动同步 |

准备 Node.js 22.12+、Python 3.11+ 和支持 POSIX 文件操作的环境。本地检查与制品
准备也可独立于 Actions 执行：

```sh
npm ci --no-audit --no-fund
python3 tooling/plugin_tool.py validate --all
PYTHONDONTWRITEBYTECODE=1 npm test
npm run lint
python3 .github/scripts/check_no_dist.py --root .
python3 tooling/plugin_tool.py release check --plugin codevow --mode draft
python3 tooling/plugin_tool.py release prepare --plugin codevow --mode draft --output /private/tmp/codevow-release
python3 tooling/plugin_tool.py release verify --plugin codevow --path /private/tmp/codevow-release
```

输出目录必须不存在或为空。`verify` 从可信源码独立重建资源与 ZIP 闭包。
`--previous /path/to/verified-bundle/release.json` 可对照经过完整校验的参考
套件检查版本推进。本地准备不执行发布或安装。

正式版的技术就绪要求干净且冻结的 Git 源码、规范标签、有效公开输入和独立
验证的制品。宿主验收通过 `pending_acceptance`、`accepted_hosts` 和
`limitations` 独立报告，pending 不阻断技术发布。已提供的证据与摘要仍严格
核验字节。格式见[发行证据契约](release-evidence.zh-CN.md)。

## 运行唯一 Actions 入口

在 GitHub Actions 选择 **Build & publish plugins / 构建与发布插件**，
从 **main** 运行，选择以下输入：

| 输入 | 选项 |
|---|---|
| `plugin` | `codevow`、`ai-agent-delegation`、`codestack` |
| `operation` | `build`、`publish` |
| `runner_mode` | `hosted`（默认）、`local`（专用 macOS self-hosted runner） |
| `expected_sha` | 可选的已复核 main 完整 SHA；local publish 填本地 build 成功时的 SHA |

版本和说明读取已提交的插件源码，无需填写源码标签、计划哈希或证据路径。

- `build` 执行检查，构建完整 release bundle、原生安装 ZIP、下载包和投稿
  套件，独立复验并保存 Actions artifacts，不远端写入 tag、Release 或市场。
- `publish` 执行相同检查与构建，创建或复用规范标签，核验冻结源码，上传
  完整附件并逐件回读字节，公开对应种类的 Release。正式版随后自动调用内部
  可复用市场工作流；预览版到公开 Release 为止。

发布使用 `plugin-release` 环境，市场部署使用 `plugin-marketplace` 环境。
环境若配置 required reviewers，运行会暂停等待其批准；统一入口不绕过环境
审批。内部市场流程生成计划，将计划哈希和 main 基础提交带入部署，维护者
无需手填。

以上是 workflow 声明，不代表线上设置已经就绪。执行已授权运行前，核对 Actions
开关、分支/环境限制、required reviewers，以及操作账号调度与批准运行的权限。
Agent 可在用户授权内准备和启动运行；配置了环境审核人时，须由有资格的审核人
在 GitHub 批准待部署作业。缺少批准或权限时保留待处理状态，不绕过保护。

默认使用 GitHub-hosted runner。云端资源不可用时，按[runner 配置与恢复指南](release-runners.zh-CN.md)
显式切换 `local`：同一 Actions 工作流在专用 Mac 上执行真实测试和打包，继续保留
环境审批，再发布 GitHub Release 并更新共享 `ai-code` 市场。这里不是向 GitHub
Actions Marketplace 发布 Action。切换 runner 或仅改 CI 不构成插件升号理由。
内部市场工作流沿用发布运行的 `runner_mode`。

Hosted 旧运行已到终态且有明确的 runner 容量告警时，先看只读 fallback 计划，
再在用户本次构建授权内调度 local **build**：

```sh
python3 .github/scripts/release_fallback.py --repo Zack-Zz/ai-code --run-id OLD_RUN --plugin codevow
python3 .github/scripts/release_fallback.py --repo Zack-Zz/ai-code --run-id OLD_RUN --plugin codevow --dispatch
```

产品和 run ID 替换为本次目标。辅助程序不安装 runner、不取消运行、不发布。
只有旧终态运行仍与 main 同一 SHA、工作流支持 local，且确认是 runner 未分配
而非业务检查失败时才切换。main 已前进时，复核当前 main 后显式构建该 SHA：

```sh
gh workflow run release.yml --repo Zack-Zz/ai-code --ref main -f plugin=codevow -f operation=build -f runner_mode=local -f expected_sha=REVIEWED_MAIN_SHA
```

旧版运行名未绑定产品时，`manual_review` 表示即使资源故障属实，也要先核对原
产品和源码，再用上面的显式 local build 绑定已审 main SHA。已到终态的运行
不再发送取消请求。

Local build 成功后，使用该运行的确切 `head_sha` 执行已授权的正式发布；中途
main 变化则重新核对：

```sh
gh workflow run release.yml --repo Zack-Zz/ai-code --ref main -f plugin=codevow -f operation=publish -f runner_mode=local -f expected_sha=LOCAL_BUILD_HEAD_SHA
```

保留 build/publish 链接并跟到终态。旧运行停止和发布中断处理见
[runner 恢复指南](release-runners.zh-CN.md)。新 AI 会话可使用内部
[交接 Prompt](publish-handoff.zh-CN.txt)，发送前替换目标及本次授权范围。

## 制品、市场记录与重试

schema 2 release bundle 包含 `packages/`、
`installers/ID-VERSION-HOST-plugin.zip`、`downloads/ID-VERSION-HOST.zip`、
`submissions/`、`release.json`、`SHA256SUMS` 与 `release-notes.md`。
公开 Release 附件包括完整 `ID-VERSION-release-bundle.zip` 及其校验文件、
各宿主下载包和原生安装 ZIP，以及发行记录。投稿套件不代表官方目录收录。

需要原生单插件包时，选择 `installers/ID-VERSION-HOST-plugin.zip`，其中是
插件目录，不额外附带本地市场清单。`downloads/ID-VERSION-HOST.zip` 是包含
本地市场与 `artifact.json` 的开发下载包。两类输出均保留，公开市场分发使用
单插件 installer。

`distribution.json` 固定 main、市场名 `ai-code` 和 latest-stable 策略；
每个插件只有一个当前正式入口。Claude Code 和 ZCode 使用固定 Release
附件；Codex 的 `published/codex/ID/VERSION/` 安装内容绑定实际分发提交。
`published/index.json`、`published/releases/ID/VERSION.json` 和
`published/marketplaces.lock.json` 保存公开记录及所有权哈希。
`product.json` 的开发版本允许与已发布版本不同。

Google Antigravity 使用 schema 4 发行包，其中的单插件 ZIP 包含原生清单、技能和
其他已登记资源。正式发布沿用 Git 分发流程，将相同内容写入
`published/antigravity/ID/VERSION/`，然后用正式记录绑定分发提交和文件哈希。
CLI 从 `main` 的版本目录安装，桌面端也可使用 GitHub Release ZIP。
Antigravity 不为本仓库生成市场清单。参见[安装指南](installation.zh-CN.md#google-antigravity)。

公开清单由工具生成，不手工编辑。只读检查：

```sh
python3 tooling/plugin_tool.py marketplace check --root .
```

独立开发市场使用 `marketplace sync --output /private/tmp/ai-code-development`，
输出目录须不存在或为空，市场名为 `ai-code-local`。`dist/` 保持忽略、不提交；
公开 ZIP 保存为 Release 附件。

同版本的标签、Release 附件和已发布记录不可变。公开字节改变必须升级版本，
不能只保留原 `product.json` 版本。重跑只有在完整核验通过后才复用相同标签
和 Release。若 Release 已公开而市场更新失败，分别报告两者状态，并以相同
未变版本重跑 `publish` 继续同步；当前可用市场入口保留到验证成功的更新。
若发布结果不确定或附件不完整，先检查远端状态再重试，不能覆盖附件、移动
标签或 force push。只有 Release 与正式版市场记录均回读一致才报告完成；
宿主安装与运行验收仍独立。

## DSH 制品与身份替换

未发布源码的两个 ID 为 codevow、codestack，当前候选版本为 1.0.6、1.0.0。
新版本完成验证并同步前，公开记录继续使用旧身份；不得手工修改 published 或
市场清单来模拟切换。

包含 DSH 的 Release bundle 和包索引均须使用 schema 3。可信源码验证和历史制品验证
都会拒绝 DSH 制品声明旧格式；旧发行格式兼容仅适用于未包含 DSH 的产品。原生安装器为
`installers/ID-VERSION-dsh-plugin.tgz`，下载为 `downloads/ID-VERSION-dsh.tgz`；
其他宿主保留 ZIP。安装器使用 npm package/ 前缀，不含本地索引或安装脚本。
Git 安装使用 published/dsh/ID/VERSION 下的相同文件。公开 format-1 插件索引
位于 published/dsh/index.json，绑定固定提交、子目录、真实 Unix 秒发布时间及
一致的 engines；preview 永不进入索引。

分发 schema 3 通过 git_installs 分别绑定 Codex 和 DSH。第一阶段提交 D 保存
精确安装文件与 published/staged/ID/VERSION.json 闭字段回执；公开检查回到冻结
源码和原计划验证 pending 状态，拒绝无回执孤立目录。提交 C 绑定实际 D，
原子更新指针和各端清单，并消费暂存回执。远端 Release 回读单独核验；离线源
检查不声称已核验远端附件。

索引 schema 3 区分 active plugins 与永久 retired 旧到新映射。稳定替代版本只在
同一次成功同步中退役自身旧 ID，历史记录、标签和安装字节不改写。lock schema 2
绑定四份清单并单独绑定 published index；旧 schema-2 records、schema-1 receipt
按原字节验证。失败时保留旧入口；已退役身份通过新 ID 的更高版本修复。

DSH Web profile 的加载、显式/自动调用、引用读取、Reviewer 权限、长会话与
生命周期须分别提供实测证据，见[迁移说明](migrations/2026-10-27-plugin-identities.zh-CN.md)。

## 登记外部仓库的正式版本

中央市场可登记独立公开仓库的产品。`catalog.json` 继续只登记本仓产品。
分发配置 schema 5 将外部产品 ID 绑定到源仓、产品登记路径、允许宿主及可信
ai-code 工具完整提交。首个登记为 `codex-plugin-any`，来源
`Zack-Zz/codex-plugin-any`、路径 `plugins/codex`，允许 Claude Code、ZCode 和
Antigravity。本地、外部与退役 ID 不能冲突。源产品的公共资源白名单必须包含
`release/toolchain.lock.json`；该文件仅含 `repository`（`Zack-Zz/ai-code`）和
`revision`（已登记的完整提交）。

源仓先公开并回读 stable Release，再向中央 **main** 调度
[Register external plugin release](../.github/workflows/register-external-release.yml)。
入口有五个公开事实字符串字段，另可选择 runner：

| 字段 | 必须对应的公开事实 |
|---|---|
| `plugin`、`version` | 已登记产品 ID 与源仓正式版本 |
| `release_id` | 源仓公开 Release ID |
| `source_sha` | 源仓 main 可达的冻结完整提交 |
| `bundle_sha256` | 实际下载的完整 release bundle ZIP 的 SHA256 |
| `runner_mode` | `hosted`（默认）或 `local`，同时用于 plan 和受保护的 deploy |

资源恢复时保持五个公开事实不变，按[runner 指南](release-runners.zh-CN.md)操作；
不能只因中央作业缺 runner 就重新公开源仓版本。

旧登记运行终态后，已授权的 local 恢复沿用原已验证回执字段：

```sh
gh workflow run register-external-release.yml --repo Zack-Zz/ai-code --ref main -f plugin=codex-plugin-any -f version=VERSION -f release_id=RELEASE_ID -f source_sha=SOURCE_SHA -f bundle_sha256=BUNDLE_SHA256 -f runner_mode=local
```

维护者可在同一入口提交相同字段，补登记遗漏的通知。源仓通知作业需要由安装到
目标中央仓、具有 Actions 写权限的 GitHub App 生成短期令牌。生产端 workflow
读取 Actions 变量 `MARKETPLACE_APP_ID` 和 `plugin-release` 作业可用的密钥
`MARKETPLACE_APP_PRIVATE_KEY`，运行时生成仅用于中央 `ai-code` 的令牌。
通过已授权的设置入口核对实际安装、权限和变量/密钥是否存在；YAML 不能证明
已经配置。不要在聊天中输出或索取私钥和访问令牌。
源仓自身 `GITHUB_TOKEN` 不提供跨仓调度权限。启用 Actions、安装 App 和配置
`plugin-marketplace` 保护环境属于首次联调前提；本地测试不会建立这些配置或发版。

只读作业从可信中央配置解析来源，逐件下载 bundle 与独立附件，核对 Release ID、
tag、源码提交和哈希，再使用源仓锁定且中央允许的 ai-code 工具重验完整 bundle
和每端独立安装包。外部源码仅作输入；写市场使用中央控制程序，通知不能通过 URL、
脚本、分支或字段指定写入目的地。工具子进程不接收 GitHub 写令牌。

新记录的 `repository` 仍表示源仓 **S**，新增 `market_repository` 表示中央仓，
并保存 `toolchain` 与 `bundle_sha256`。市场基准 **B**、安装字节提交 **D**、
正式清单提交 **C** 均属于中央仓。C 在最终回读后由部署结果返回。旧同仓记录与
schema 保持原字节读取，不迁移历史。S 只在源仓校验 main 可达性，不对两个独立
Git 历史中的 S 和 B 做祖先比较。

计划绑定中央基准与完整计划哈希。部署经过 `plugin-marketplace` 环境保护，
与本仓发版共用 `queue: max` 串行并发组。先在 D 写入版本安装目录和暂存回执并
回读，再在 C 写记录、指针和原生清单。C 成功前保留原有可用入口。D 后重试会
按原 B 的配置重放回执，向每条回执所属源仓重验公开 Release，再基于当前 main
生成新计划。市场基准变化需重新计划；可信配置变化需从当前 main 新建运行。

公开事实完全一致时返回 `already_deployed`；已被更高版本取代的旧通知返回
`superseded`，不倒退正式指针。同版本 Release ID、源码提交、安装字节、工具锁
或 bundle 哈希变化均拒绝。C 后回读结果不明时，用相同通知重跑，核对正式记录、
原生入口和固定字节后才报告完成。不得移动标签、覆盖附件或强推来绕过不可变冲突。

离线检查需明确提供已取回的源仓对象：

```sh
python3 tooling/plugin_tool.py marketplace check --root . --source-root https://github.com/Zack-Zz/codex-plugin-any=/path/to/codex-plugin-any
```

源仓需包含记录中的 tag/提交和 `origin/main`；中央需包含 B/D 及所有允许工具
版本的 Git 对象。缺失时报告所需源仓与 SHA。CI 通过
`register_external_release.py --check-market` 只读取回配置来源。升级生产工具前，
先在中央登记新完整提交并保留旧版本，让旧发行仍可复验。Release 公开、中央登记、
原生安装和官方目录收录分别验收。
