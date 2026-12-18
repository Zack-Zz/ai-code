# 桌面协调

[English](desktop-coordination.md) | 简体中文

用户明确让 Codex 指挥 ZCode 和 Antigravity 桌面客户端时使用。当前 Codex
会话负责分工、进度、纠偏和验收。每张任务单只绑定一个登记的 Git 仓库。
执行目标、现有检出和允许写入的范围按本次授权确定。

**先选择执行方式。** quietMode:true 走[后台安静执行](#后台安静执行)，保留授权、
预检和验收步骤，跳过所有窗口定位、草稿核对、界面 claim/report 及输入恢复操作。
下文前台操作只用于用户明确指定的桌面辅助模式。

1. 读取真实用户指令与既有授权。CLI 从宿主环境读取 `CODEX_THREAD_ID`，不要
   编造、复制其他会话身份，或在请求正文填写 `coordinatorSessionId`。
2. 制订任务及依赖，写清验收、修改范围、约束、共享契约版本和真实请求引用。
   先调用 `desktop preflight`，再按同一引用的 delegation intent 创建任务组。
3. 领取前定位应用、项目及专用会话，核对本地仓库、分支和 HEAD。准备好目标后
   再领取一次短界面动作，并重新核对焦点和目标。先发只读确认，
   回读唯一标记和仓库答复，再领取正式开发动作。Bridge 不会直接获得 Codex
   当前会话的电脑操作工具，实际界面操作由宿主完成。
4. 尽量通过工作区、验证记录、增量事件了解进度，批量被动读取并有界等待。
   只在派单、纠偏和必要核对时切窗。用户输入、焦点冲突、未发送草稿、遮挡
   或会话歧义出现时让路，保留草稿和剪贴板。挂起后不能通过轮询反复抢焦点。
   用户结束输入、实际上下文重新清楚后才用 resume claim 恢复。
5. 发出消息后回读原编号，立即按实际观测报告 sent 或 queued，释放共享输入占用，
   让另一应用在本端模型思考期间收到任务。不要等模型回复后才报告。
   确认没发送才报告 yielded。可能已发出则报告 unknown，
   查原会话和消息队列，避免重复派发。已排队、已送达和已开始执行分别记录。
6. 发现问题先复现，给稳定 issueId，说明实际值、期望值、证据、允许修改位置
   和回归用例。向原会话反馈，不重复发送队列中已有消息。原范围内查询、返工
   和验证沿用已有授权，无需每一步询问用户。新操作用新 requestId，同次操作
   响应不明时保留原 ID 对账。
7. 取消只针对绑定轮次。核对排队消息、后台工具和构建都已停止，才释放工作区。
   无输出、应用 PID、回复“完成”均不足以证明停止。不要结束整个桌面应用。
8. 通过 `desktop verify` 运行已登记验证，统一安排重型构建及 Codex 的独立回归。
   绕过此入口启动的命令无法保证资源互斥。最后检查差异、断言、接口及依赖版本，
   用准确 deliveryId 验收。代码或依赖变化后重新判断相关证据。本地通过、真实
   环境联调和发布分别报告。提交、推送、安装和部署继续按各自授权处理。

配置、请求字段和命令参见同目录的[协议说明](bridge-client.md)。下表列出请求字段。fixture 测试只证明
客户端行为，真实桌面能力须按应用版本、接入方式和发行包逐项实测。

| 操作 | 除 groupId 和写操作 requestId 外的字段 |
|---|---|
| preflight/create | tasks，每项 slot、engine、projectId、taskSpec，可选 dependsOn |
| get | 无 |
| watch | 可选 cursor、waitMs，最多 45000 毫秒 |
| claim | slot、focus（clear/busy），可选 resume true |
| report | slot、actionId、marker、sessionId、status，可选 note |
| feedback | slot、issueId、message |
| cancel/verify | slot |
| review | slot、deliveryId、verdict（accept/rework）、note |

confirmed 需另报 repoRoot 和 head，confirmed/stopped 均需 stopped、queueEmpty、
toolsIdle 为 true。请求正文不得包含 coordinatorSessionId。每次只调用一次外部 CLI，
通过 stdin 发送 JSON。响应 groupId 必须与请求一致。

```sh
python3 -B tools/bridge_client.py desktop preflight --spec-file preflight.json
python3 -B tools/bridge_client.py desktop create --spec-file create.json --intent-file intent.json
python3 -B tools/bridge_client.py desktop watch --spec-file watch.json
python3 -B tools/bridge_client.py desktop claim --spec-file claim.json
python3 -B tools/bridge_client.py desktop report --spec-file report.json
```

create 的 intent 为 `{"source":"current-user","kind":"delegation","scopeReference":"真实本轮请求引用"}`，
每项 taskSpec.scopeReference 须与该引用相同。preflight.json 不含 requestId，
create.json 使用同一计划内容加稳定 requestId。claim 例如
`{"groupId":"sample-login","slot":"backend","requestId":"claim-1","focus":"clear"}`。
回报只能用实际返回的 actionId、marker 及已核对的会话定位。

界面动作过期后禁止继续发送，保持互斥并按原 marker 对账。验证重启后的
reconcile 动作只读，只允许向原会话核实全停并报告 stopped，然后重新验证。
反馈动作报告 stopped 时附 appliedIssueId，值等于原 issueId，表示已核对处理
结果。blocked 不关闭问题，未处理反馈不能进入 verify。

发送前先核对准确目标并确认输入框为空，不采集用户私人草稿。已有无关草稿时
直接让路，保留原文。只插入一次本次领取的 prompt，回读自己插入的内容后调用
本地 `desktop guard --spec-file -`。正文包含 groupId、slot、actionId、marker、
desktopProject、engine（zcode 或 antigravity）、focus clear、draft，以及已有绑定的 sessionId。guard 查询当前
desktop.get，检查 claimed、有效期、项目、绑定和正文完全一致，只允许 CRLF
归一化。中文丢失、截断、重复插入、焦点不符及旧动作一律拒绝，错误不回显正文。

guard 是本地客户端校验，不是 Bridge 服务操作，草稿不上传或保存。canSend
仅描述当时检查结果，点击前仍需确认焦点，发送后回读消息标记再报告实际状态。

首次尚未绑定 session 时也必须提供实际观测的 engine，核对本机目标应用身份
及其项目后再填入，不能直接复制计划里的客户端名称。两个应用可能有同名项目。
engine 缺失或不符、Bridge 任务或动作响应格式异常均返回结构化拒绝。该值属于
调用者观测，不是操作系统证明。无需安装额外工具或修改全局配置。

## 中断对账与后台进度

有界等待时，`workspace-activity` 表示 Git 状态或文件元数据有变化。可据此优先
在后台核对工作区，无须激活窗口。活动或静默都不能证明完成，不为催进度重复发消息。

发送结果不明时先在原会话和队列查找标记。只有确认消息从未发出且原轮次、队列和工具
都已停止时，才报告 `yielded`，并将 `notSent`、`stopped`、`queueEmpty` 和
`toolsIdle` 全部设为 true。重新核对焦点后再领取新动作。过期草稿不得再发。
文本不完整或窗口异常时先暂停，不能重复粘贴或覆盖未经核实的文本。

已经领取的停止动作若确认从未发送，可报告 `yielded` 并附 `notSent: true`。
取消请求继续有效，原会话和工作区保持占用。焦点恢复后用 `resume: true` 领取
新的停止动作。停止点击结果不明时报告 `unknown`，先在原会话核实，禁止重发。

响应含 `recoveryOnly: true` 时说明配置发生变化。核对原绑定，只执行取消或确认
关联工具已停止。只可发送原绑定中待取消的 stop 动作。新任务和纠偏需有效配置。
watch 响应含 `resync: true` 时，以返回的完整 tasks 和新 cursor 继续，并重新读取
工作区。文件活动提示可合并，重启后也可能丢失，不作为完成依据。

桌面薄客户端最多等待 65 秒，覆盖 Bridge CLI 最长 60 秒请求期限。超时后仍须查询
同一任务组和请求，再决定是否以原 requestId 重试。超时不能证明写操作尚未生效。

## 事件回报、任务粒度与看板

每单负责一份可独立验收的成果。后端的 SQL、服务、接口和测试归入同一任务，
前端使用固定接口样例独立实现。当前桌面通道同一实际检出只允许一张活动单。
保留用户指定客户端，先约定共享规则，再决定并行顺序。

派单前通过包内客户端在本地评估：

```sh
python3 -B tools/bridge_client.py plan --spec-file plan.json
```

完整样例使用分钟估算。换成实际登记目录和真实原请求引用：

```json
{
  "scopeReference": "真实当前用户请求",
  "delegationRequested": true,
  "resourcesAvailable": true,
  "coordinationMinutes": 4,
  "extraReworkMinutes": 3,
  "tasks": [
    {"id":"api","engine":"zcode","workspace":"/实际/后端检出","writeAuthorized":true,"independentAcceptance":true,"estimatedMinutes":24},
    {"id":"ui","engine":"antigravity","workspace":"/实际/前端检出","writeAuthorized":true,"independentAcceptance":true,"estimatedMinutes":18}
  ]
}
```

返回 local、single、parallel、serial、merge 或 clarify。dependsOn 仅要求下游等待上游验收，
其他就绪成果仍可并行。相同引擎或实际检出只占用对应执行资源，不阻止无关任务。
资源不足或预期收益不足时建议串行。不能独立验收的内部步骤建议 merge，合并为完整成果。
输入中的授权字段只供规划，不能代替主协调者核对原始意图和允许写入范围。
时间估算不能推导 Token 节省。

创建并绑定任务组后，在宿主管理的独立后台进程中启动只读看板：

```sh
agent-bridge --config /实际私有路径/bridge.json --caller-ref 实际控制者 desktop dashboard --group 实际任务组 --json
```

读取首行 JSON 的 data.url，使用宿主原生面板工具在原对话右侧打开。看板展示
分工、依赖、阻塞、验证和事件，刷新不调用模型。宿主无法开面板时返回本地地址。
不要在薄客户端同步 subprocess.run 中等待常驻看板。关闭面板不取消任务，
不向网页暴露控制凭据、完整提示词或任意日志文件。

使用按组等待，避免主模型反复读取完整快照：

```sh
python3 -B tools/bridge_client.py desktop wait-decision --spec-file group.json --timeout-ms 300000
```

group.json 仅含 {"groupId":"实际任务组"}。客户端在本地按总截止时间续等，
收到非空 batch、组已结束或达到期限时返回。宿主工具自身仍有限时。
batch 为 null 且没有 `complete: true` 表示等待到期，不能推断失败或停止。
重连查询原任务组的未处理批次，不重新派单或反复切窗。

Hook 结束回报只形成候选事实。必须核对原会话、轮次、标记，忽略子代理和过期事件。
它不能证明队列清空、后台停止、测试通过或任务已验收。状态不明时保留占用。

原协调者接手批次后，使用稳定 requestId 确认准确的 batchId：

```sh
python3 -B tools/bridge_client.py desktop ack --spec-file acknowledgement.json
```

acknowledgement.json 包含 groupId、batchId、requestId。确认收到不表示验收，
实际返工与验收继续使用 issueId 和 deliveryId。重复收到同批次不能重复修改。
机器回报保留工具身份，不能扩大人类授权或接管其他 Codex 写入者。原桌面对话
没有接收能力时保留批次并提醒一次，恢复后沿用准确任务组。

执行端在获准项目通过客户端原生配置和信任流程启用 Hook。命令从 stdin 读取
原生 JSON，向私有收件目录写入最小观测：

```sh
agent-bridge desktop hook --engine zcode --inbox /实际私有目录/inbox
agent-bridge desktop hook --engine antigravity --inbox /实际私有目录/inbox
```

Bridge 登记的 desktopInbox 必须匹配该绝对目录。Stop 可能生成 check-stop 或
stop，permission、error、cancelled、unknown、blocked 等分别处理。
不能仅因 Hook 已收到就合成 stopped。Antigravity 子代理及旧轮事件不能结束主任务。

宿主已验证自己持有原 Codex App Server 连接时，可以把待办作为工具回报投递：

```sh
agent-bridge --config /实际私有路径/bridge.json --caller-ref 实际控制者 desktop wake --group 实际任务组 --socket /实际私有目录/owned-codex.sock --json
```

wake 默认单次投递。增加 `--follow` 持续跟随到任务组结束，需要显式上限时增加 `--timeout-ms 3600000`，
任务组结束即退出。命令不会自动 ack，不启动或接管其他线程，不把机器事件转成用户消息。
传入已核实的真实套接字路径，拒绝符号链接。收到工具通知后，用 wait-decision
读取当前待办并核对 groupId 和 batchId，旧通知不能代替新决定。空批次且
`complete: true` 表示任务组已结束，停止续等。对同一组选择一种唤醒方式，避免重复处理。
套接字不可达或控制权不匹配时保留批次，使用 wait-decision。投递成功、协调者
收到、完成处理和验收通过分别判断。

### 检出目录与执行名额

本地规划器通过 Git 把实际存在的工作目录解析到检出根目录。同一检出下的
不同子目录也必须串行。目录不存在或不属于 Git 仓库时拒绝评估。
独立 Git worktree 按各自检出处理。未知依赖、自依赖和循环依赖均拒绝。

提供 engine 为 zcode 或 antigravity，规划器按每种桌面应用同时一个活动轮次
估算。同引擎的任务顺次执行，超过两项时分批使用名额，不把所有任务同时计入。
缺少 engine 时只按最多两个名额估算，并不自动选择执行目标。
预计成本包含输入的协调和额外返工分钟数。建议 serial、local、single 或
clarify 时 estimatedSavedMinutes 返回 0，避免把无法实施的并行收益显示为
真实节省。结合 estimatedScheduledMinutes、estimatedSerialMinutes 和 reason
查看估算。前置依赖只约束下游，不将无关成果一并串行。估算不包含不可预测的资源、焦点及验收等待，
计划本身不会启动任务。

## 完整任务与持久化决策

优先一次委派一个可独立验收的长任务。一次给全目标、允许修改范围、固定接口示例、
验收命令、约束和最终证据要求，让执行智能体自己安排调查、实现、测试和内部复审。
不要逐文件、逐 SQL、逐步骤或逐次测试派单。用户未指定执行目标且协调成本超过工作量时，
可以本地完成；用户已明确指定目标时保留目标，不用收益估算取消授权的委派。

plan.schedule 返回 startMinute、endMinute 和 afterAcceptanceOf，按就绪成果估算，
同一应用和实际检出只允许一个活跃任务。未指定引擎时仅估算容量，不选择实际执行目标。
下游领取前须确认上游验收通过并重新检查范围、工作区。并行估算计入协调和额外返工时间。
未取得真实宿主计量时，Token 消耗保持未知。

每个任务组只使用一种通知方式。收到批次后，用准确 batchId 与稳定 requestId 调用
`desktop ack` 领取该固定批次。完成该轮处理后，用 groupId、batchId 和新的稳定 requestId
调用以下操作：

```sh
python3 -B tools/bridge_client.py desktop finish-decision --spec-file finished.json
```

处理期间到达的新事件留给下一批。结束决策不等于交付验收，验收仍使用准确 deliveryId
调用 desktop review。原会话断开时保留待处理通知。wake 投递成功不证明 Codex 原会话恢复。

waiting_resource 表示资源等待。保留原任务和会话，由 Bridge 本地检查恢复。收到
resource-ready 后重新核对目标、范围、权限和工作区，再 claim。已请求的 verify 在
稳定恢复后自动重试。不要因为命令没有启动就认定代码失败、重派任务或降低保护。
等待期间继续允许取消。

普通进度只更新看板，执行者内部步骤不需要唤醒 Codex。看板展示通知投递、资源等待、
真实验收证据及监听在线状态，无法取得的消耗明确显示未知。看板可见或收到 Stop Hook
都不能单独证明原会话恢复和双端开发闭环通过。

原 Codex 会话中有一个活跃工具调用时，可以用原生 CLI 一次等待到首个决策或任务组结束：

```sh
agent-bridge --config /实际/私有/bridge.json --caller-ref 实际控制器 desktop listen --group 实际任务组 --json
```

`--timeout-ms N` 显式设置期限，不提供时持续等待。工具结果回到原会话后领取返回的批次。
此方式只恢复正在等待的工具调用，不能向空闲 Codex 线程推送，也不能证明空闲会话唤醒。
遵守宿主工具生命周期；提前退出时重新连接原组，不重新派发工作。

等待返回 `activeDecision` 时，先核对原组状态并继续未处理完的决策，不重复领取。
`reconcile` 表示原告警在领取前已解除，复查后结束本次决策，禁止重放旧操作。
核对 `ack` 返回的完整事件列表，处理从通知发出到领取期间合并的变化。

## 后台安静执行

每个执行端一次领取完整长任务，自行编排实现与测试。建组推荐 quietMode:true、
completionPolicy:all-complete，用户同意机器通知后选择 wakeTransport:codex-queue。
其他完成策略为 dependency-ready、exception-only，旧桌面辅助须明确 quietMode:false。
后台失败保留待办，禁止自动回退 GUI、激活窗口、模拟系统输入、使用系统剪贴板或抢远控。

desktopProfiles 绑定 workerRef、transport（zcode-mcp 或 antigravity-sidecar）及可选
simulated。对应 clients 使用 role:worker、精确 sessionId、projectIds 列表。配置仓库外的
desktopInbox。执行端身份不得拥有协调者写权限。使用登记身份启动对应通道：

```sh
agent-bridge --config /absolute/private/bridge.json --caller-ref z-worker worker mcp --group GROUP --slot Z
agent-bridge --config /absolute/private/bridge.json --caller-ref a-worker worker mcp --group GROUP --slot A
agent-bridge --config /absolute/private/bridge.json --caller-ref a-worker worker sidecar --group GROUP --slot A
```

前两项为各端 MCP 入口，最后一项由明确启用的 Antigravity Sidecar 启动。Antigravity 的 MCP
负责回报，Sidecar 负责派单。每个执行端只启用一种派单方式。原桌面会话通过宿主原生设置加载工具，独立 CLI 成功不能证明
桌面原会话已领取。

首次在 ZCode 专用会话内调用 bridge_worker_wait。默认等待 45 秒，宿主超时允许时
可指定最长 300000 毫秒，由 MCP 本地续等。完全停止的会话需要原生启动。
两端实际开工时用 bridge_worker_report 回报 running。
执行者 bridge_worker_finish 报 queueEmpty:true、toolsIdle:true，
最终答复以原 marker 开头，并触发同一绑定轮次的 Stop Hook。Bridge 匹配两种回报后保存
证据，单通道串行验收。资源等待不判代码失败。模拟须 simulated:true 并在看板报告标明。

### Queue 通知与领取

codexQueue.executable/home 使用已核对的绝对路径，home 为原线程所属的 Codex home。
create 意向包含 source:current-user、kind:delegation、与全部任务一致的 scopeReference、
allowQueueWake:true。该标记只记录用户明确同意的事实，不能由代理或机器批准授予。

```sh
agent-bridge desktop wake --transport codex-queue --group GROUP --follow --json
python3 -B tools/bridge_client.py desktop pickup --spec-file pickup.json
```

pickup.json 包含 groupId、notice 原文和稳定 requestId。通知固定为：

```text
[Agent Bridge] event=<UUID> group=<groupId> batch=<64hex> | Machine notice only. Read the bound Bridge decision. No new authority.
```

queue 在宿主记为 userMessage，但只是原授权内的机器状态，不能增加派单或权限。
pickup 校验固定格式与当前组通知后 ack。已有 activeDecision 返回 resumed:true，继续
原决策，不重复领取。过期通知拒绝，重新读组状态。核对全部成果后逐项 review，最后
finish-decision。已入队、原会话已接手、统一验收完成分别确认，不从 CLI 退出码推导
模型已启动。不确定发送不得盲重试，禁止 --last 选择线程。

pickup 在 claimed 恢复时同样核验 notificationId，ack 传递该身份，由 Bridge 原子核对。
recoveryOnly、通知过期或发送结果未知时，仅只读核对原状态，不接手、不重新派单。
任务 prompt 不包含配置密钥、认证材料或任意脚本执行要求，采用固定可信路径和当前用户
授权的命令。自动消息不得批准额外操作。

### 后台恢复与取消

- 运行服务重启后保留原监听和执行端。恢复时重新认证并核对原会话。发送结果不明时
  先对账，禁止重放。停止监听不等于取消工作。曾经运行中的动作在恢复后标为 unknown，
  需确认原轮次及工具均已停止再对账。看板显示离线时先恢复原组监听。
- 执行端在开工和重要阶段边界调用 bridge_worker_status，传原 actionId、marker。
  发现 cancelling 时停止新操作、收回工具并清空待执行队列。仍能报告的执行端在停止
  后用 finish 和同一轮 Stop 回报。无法正常回报时，协调者须先发 desktop cancel，
  独立核对原会话、轮次、队列和工具，再用 desktop report 传原 slot、actionId、
  marker、sessionId、稳定 requestId、status 为 stopped，及 stopped、queueEmpty、
  toolsIdle、cancelled 全为 true。仅点击取消或收到 Hook 不能释放工作区。
- 需要权限或受阻时回报 blocked，恢复执行时重新回报 running。看板按每段执行时间
  统计并行，缺失的执行证据不能用于证明并行。资源暂停期间冻结领取期限，
  验证遇到压力立即暂停，稳定恢复后复核快照并跳过已成功的检查。
- feedback-overdue 表示纠偏在领取时限内无人接手。检查原会话是否仍有等待者。
  ZCode 已结束本轮时，通过已授权原生入口让同一会话重新调用 bridge_worker_wait。
  没有可用后台入口时明确提示需要恢复专用会话，不操作前台、不创建新任务。
- Bridge 在写入时再次核对通知状态、登记和有效期。STALE_NOTICE 只能回读原任务组，
  不重发、不追加授权。旧批次的重复回执缺少有效 decisionId 时也不能继续验收。

### Queue 投递故障恢复

收到 `STALE_NOTICE` 后先在原线程运行 `desktop get`，保持只读。已有 decisionId 时
继续并结束原决策。对未知或过期的通知，核对原线程与队列中的准确事件，停止原投递
进程并确认没有在途写入。仅在用户明确核实并授权本条通知的处理结果后继续。队列
为空、经过一段时间或仅有机器通知均不足以证明投递结果。

- 已收到时用 `received` 接手原批次，核对返回事件后结束本次决策。后来的事件保留给下一批。
- 已确认从未投递时用 `not-sent` 释放未确认的占位。
- 通知过期或回执丢失时，仅在确认原消息已入队、未送达且已移除后用 `discarded` 释放。监听器可再通知待处理事件。

使用稳定 requestId。evidenceRef 只填核实记录编号，不含私密正文。无法核实时保留占位。
恢复后检查原监听器是否在线。

下例为 recovery.json。intent.json 复制同一组字段，另加
`"source":"current-user"` 和 `"kind":"notice-reconciliation"`。这些字段不能证明用户身份。

```json
{"groupId":"team","batchId":"BATCH_ID","notificationId":"EVENT_UUID","requestId":"recover-1","resolution":"received","senderStopped":true,"evidenceRef":"user:42"}
```

```sh
python3 -B tools/bridge_client.py desktop reconcile-notice --spec-file recovery.json --intent-file intent.json
```
