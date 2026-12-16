# 桌面协调

[English](desktop-coordination.md) | 简体中文

用户明确让 Codex 指挥 ZCode 和 Antigravity 桌面客户端时使用。当前 Codex
会话负责分工、进度、纠偏和验收。每张任务单只绑定一个登记的 Git 仓库。
执行目标、现有检出和允许写入的范围按本次授权确定。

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
