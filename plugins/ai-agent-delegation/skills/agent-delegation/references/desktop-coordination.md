# Desktop coordination

English | [简体中文](desktop-coordination.zh-CN.md)

Use this extension when the current user asks Codex to coordinate ZCode,
Antigravity or both desktop clients. Keep the user's selected clients, repositories,
local checkout and permitted work. The originating Codex conversation owns the
coordination. Installation alone never starts external work.

**Select the execution mode first.** For `quietMode: true`, follow
[Quiet background execution](#quiet-background-execution). Keep the scope,
preflight and acceptance checks. Skip all window selection, draft handling,
GUI claim/report and input recovery steps. The foreground sequence below
applies only when the user explicitly requested desktop assistance.

## Prepare and dispatch

1. Read the actual user request and existing authorization. Bind one group to
   the originating Codex session. The Bridge CLI obtains `CODEX_THREAD_ID` from
   the host environment. Do not invent it, put it in request JSON or reuse
   another conversation's caller credentials.
2. Prefer one complete, independently accepted long task per registered Git repository. Select `engine`, `projectId`,
   `slot`, `taskSpec` and optional `dependsOn` from the authorized plan. Include
   acceptance criteria, permitted paths, constraints and the real request's
   `scopeReference`. Preserve dirty initial work. Share the same contract version.
3. Call `desktop preflight`, then `desktop create` with explicit delegation
   intent. The configured `desktopProfiles` map engine and repository to the
   desktop project and tested application version. A CLI capability does not
   satisfy a required desktop session.
4. Before claiming, use the host computer tools to locate the stated application
   and project, check the local repository, branch and HEAD, and find or create
   the dedicated session. Prepare the target while no input reservation is held.
   Then claim one short input action and recheck focus and target. The first action is a read-only check.
   Read back its unique marker and repository reply before reporting confirmed.
5. A subsequent work action carries the actual task. Send it once, read back the
   outgoing marker and immediately report `sent` or `queued` as observed. This
   releases the shared input reservation so the other application can receive
   work while this model thinks. Do not wait for the model reply before this
   report. Save the exact session locator.
   A title or the most recent conversation is insufficient. No background Bridge
   process can call a tool owned only by the current Codex conversation.

## Keep coordination comfortable

Batch passive reads and use `desktop watch` with its cursor and bounded wait.
Read workspace changes and verification records without activating applications.
Prefer events and checkpoints over constant screenshots. Group pending actions
by application when dependencies allow, while retaining fair scheduling.

Only one short focus/input/readback action may hold desktop input at a time.
Check the target again immediately before typing. Yield when the user is typing,
the focus changes, an unrelated draft exists, a modal obscures the target or the
session is ambiguous. Preserve drafts and clipboard contents. A focus conflict
must suspend input attempts. Resume only after the user has finished and the
actual input context is clear, using an explicit resume claim. Polling must not
repeatedly activate a suspended window. Continue useful independent work.

A yielded report means no message was sent. If a click might have sent it, report
unknown and reconcile the original marker and native queue before any resend.
Message insertion, queue admission and execution are distinct observations.
Report sent, queued, running or blocked only when visible evidence supports it.
Never promise exact-once external clicks after an uncertain transport failure.

## Correct and verify

Assign a stable issue ID to reproducible defects. Send `desktop feedback` with
actual behavior, expected behavior, affected paths, evidence and regression
criteria. Use a new request ID for each new operation and reuse it for that
operation's uncertain retry. Recheck group and session before each action.
Keep feedback in the original session and original scope. Do not send it again
when it already exists in the native queue. No output alone does not mean failure.

Cancel only the bound task's round. Check its pending messages, background tools
and build commands. Stopped means the round, queue and associated tools are all
idle. Application PID or a completion sentence is insufficient. Preserve the
workspace lease when stop is unknown. Do not kill the whole desktop application.

After a stopped checkpoint, call `desktop verify` to run registered verification
commands through Bridge. Heavy builds, including coordinator regression runs,
share the same queue. Commands launched outside this entry point have no enforced
resource guarantee. Review final diffs, test assertions, dependency versions and
contract behavior. Use `desktop review` for the exact delivery ID. Changed inputs
invalidate related results. A passing local test does not prove real environment
integration. Commit, push, deployment and installation need their own grants.

## Client protocol

All requests use a JSON object on stdin. Every object has `groupId`. Mutations
also have `requestId`. Do not add `coordinatorSessionId`; the Bridge CLI binds it.

```sh
python3 -B tools/bridge_client.py desktop preflight --spec-file preflight.json
python3 -B tools/bridge_client.py desktop create --spec-file create.json --intent-file intent.json
python3 -B tools/bridge_client.py desktop watch --spec-file watch.json
python3 -B tools/bridge_client.py desktop claim --spec-file claim.json
python3 -B tools/bridge_client.py desktop report --spec-file report.json
```

`--spec-file -` reads stdin. `create` checks every task's `scopeReference` against
`intent.json` with `source=current-user` and `kind=delegation`. This is an intent
check, not human identity authentication. Other verbs are `get`, `feedback`,
`cancel`, `verify` and `review`. The client sends one structured argv call to
`agent-bridge desktop <verb> --spec-file - --json`. It never retries or switches
engines. Unsupported extension, identity mismatch and unknown effects stay errors.

| Verb | Request fields beyond groupId and mutation requestId |
|---|---|
| preflight/create | tasks with slot, engine, projectId, taskSpec and optional dependsOn |
| get | none |
| watch | optional numeric cursor and waitMs from 0 to 45000 |
| claim | slot, focus clear or busy, optional resume true |
| report | slot, actionId, marker, sessionId, status and optional note |
| feedback | slot, issueId, message |
| cancel/verify | slot |
| review | slot, deliveryId, verdict accept or rework, note |

A confirmed read-only check also reports repoRoot and head. Confirmed and stopped
reports require stopped, queueEmpty and toolsIdle all true. A cancelled stopped
report may include cancelled true. Report statuses include sent, queued, running,
blocked, unknown and yielded. Follow the versioned Bridge schema for exact bounds.
Returned data must match groupId. Use the tasks list's slot, taskId, projectId,
sessionId and current action marker for all UI work. Do not infer success from a
CLI exit code when the returned task is failed or waiting.

This client extension and its fixture tests do not prove host loading, native
session control, model availability or desktop acceptance. Keep real evidence
bound to application version, connection mode and final package bytes.

A small `create.json` can use the following shape. Replace the example project IDs,
paths and request reference with registered values from the current task.

```json
{
  "groupId": "sample-login",
  "requestId": "sample-login-create-1",
  "tasks": [
    {
      "slot": "backend",
      "engine": "zcode",
      "projectId": "sample-backend",
      "taskSpec": {
        "taskSpecVersion": "1",
        "objective": "Implement the agreed login contract",
        "acceptanceCriteria": ["The agreed invalid-input test passes"],
        "writeScope": ["src/login/**", "tests/login/**"],
        "constraints": ["Preserve existing changes", "Do not commit or push"],
        "contextRefs": [],
        "verificationIds": ["login-unit"],
        "scopeReference": "current-user-message-reference"
      }
    }
  ]
}
```

For `preflight.json`, copy the plan and omit requestId. `intent.json` contains
`{"source":"current-user","kind":"delegation","scopeReference":"current-user-message-reference"}`.
A claim contains `{"groupId":"sample-login","slot":"backend","requestId":"claim-1","focus":"clear"}`.
Use the returned action's exact actionId and marker when reporting. Never copy a
sample session ID into a real report. Replace the backend engine and project with
`antigravity` and the frontend registration to add an independent frontend task.

An expired UI action must not send new input. Keep its input reservation until the
original marker is reconciled, then report observed facts through the original
action. A recovered verification may expose a `reconcile` action. It is read-only
and accepts only a fully stopped report for the original session before reverify.
For a feedback action's stopped report, include `appliedIssueId` equal to its
issueId after checking the correction was processed. A blocked status does not
close a correction. Pending application evidence prevents verification.

## Check an assistant-owned draft before sending

First check the exact target and ensure its composer is empty without reading or
collecting the user's private draft. If another draft exists, yield and leave it
untouched. Insert the claimed prompt once. Read back only this assistant-owned
text and use the local `desktop guard --spec-file -` before clicking send.
The JSON contains groupId, slot, actionId, marker, desktopProject, engine (zcode or antigravity), focus clear,
draft and the bound sessionId when one exists. Guard queries `desktop.get` and
requires a claimed, unexpired matching action and an exactly matching prompt.
Only CRLF normalization is allowed. Truncation, altered Chinese text, duplicate
insertion, wrong focus and stale identity are rejected without echoing the draft.

Guard is a local client operation, not a Bridge service verb. It does not send
the draft to Bridge or save it. Recheck focus immediately before clicking send,
since it may change after guard. A true canSend only describes the checked
snapshot and does not prove a message was delivered. Read back the outgoing
marker and report its actual state after sending.

Guard requires the observed engine even for the initial check before a session
is bound. Obtain it from the actual application identity in the current desktop
view and verify its project, rather than copying the planned target into the
observation. Two applications may share the same project name. Missing or wrong
engine and malformed Bridge task/action responses produce structured refusals.
This remains a caller-reported observation, not an OS-attested identity check.

## Interrupted input and quiet progress

During a bounded watch, a `workspace-activity` event indicates a change in Git
status or file metadata. Use it to prioritize a review without activating a
window. Neither activity nor silence establishes completion. Avoid sending
another message just to check progress.

After an unknown outcome, reconcile the marker in the same session and its queue.
Only if the message was definitely never sent and the original turn, queue and
tools have all stopped, report `yielded` with `notSent`, `stopped`, `queueEmpty`
and `toolsIdle` all true. Then acquire a fresh action after checking focus again.
Do not send any old draft after expiry. On input corruption or an unexpected
window, keep the action on hold and avoid pasting again over unverified text.

A claimed stop that was definitely never sent may report `yielded` with
`notSent: true`. Cancellation remains pending and the original session and
workspace stay occupied. After focus is clear, use `resume: true` to claim a
fresh stop action. An uncertain stop must report `unknown` and be reconciled
in the original session before any further input.

When a response has `recoveryOnly: true`, configuration has changed. Inspect
the original binding and cancel or confirm that its tools are stopped. Send
only a pending stop action for that binding. New work and corrections require
a valid configuration. A watch response with `resync: true` supplies current
tasks after a cursor gap. Continue from its new cursor and read the workspace
again. Workspace activity hints may be coalesced or lost across restart.

The desktop client allows 65 seconds for the Bridge CLI, whose request deadline
is at most 60 seconds. A timeout still requires querying the same group and
request before retrying. Never infer that a timed-out write was not applied.

## Event-driven execution and task size

Plan one independently accepted outcome per task. Keep SQL, service, interface and
tests inside the same backend task. Give a frontend task fixed interface examples
so it can develop independently. The current desktop path allows one active task
per actual checkout. Resolve shared rules before parallel development. Preserve
the user's selected engines and existing authorization.

Run the local planner before dispatch, using the packaged client:

```sh
python3 -B tools/bridge_client.py plan --spec-file plan.json
```

A complete example follows. Time values are assumptions in minutes. The result
does not authenticate user intent or authorize execution.

```json
{
  "scopeReference": "actual-current-user-request",
  "delegationRequested": true,
  "resourcesAvailable": true,
  "coordinationMinutes": 4,
  "extraReworkMinutes": 3,
  "tasks": [
    {"id":"api","engine":"zcode","workspace":"/actual/backend-checkout","writeAuthorized":true,"independentAcceptance":true,"estimatedMinutes":24},
    {"id":"ui","engine":"antigravity","workspace":"/actual/frontend-checkout","writeAuthorized":true,"independentAcceptance":true,"estimatedMinutes":18}
  ]
}
```

Use actual registered checkout paths. The planner suggests local, single,
parallel, serial, merge or clarify. A dependsOn edge waits for upstream acceptance.
Independent ready outcomes can still run in parallel. Tasks sharing an engine or
actual checkout serialize only on that resource. Resource pressure or insufficient
expected benefit selects serial execution. A merge suggestion combines steps that
cannot be independently accepted into a complete outcome before dispatch. Supplied estimates do not
measure token consumption. The coordinator still checks original authorization.

After creating and binding a group, start its read-only dashboard in a separate
host-managed background process. Do not run the long-lived dashboard inside the
thin client's synchronous subprocess call.

```sh
agent-bridge --config /actual/private/bridge.json --caller-ref actual-controller desktop dashboard --group actual-group --json
```

Read the first JSON line for data.url, then ask the host's native panel tool to
open that URL on the right of the originating chat. The UI displays allocation,
dependencies, blockers, verification and events without invoking a model. If the
host cannot open a panel, return the local URL. Closing a panel does not cancel
tasks. Never expose control credentials, full prompts or unrestricted file logs
to the browser.

Wait for an actionable batch rather than reading full snapshots repeatedly:

```sh
python3 -B tools/bridge_client.py desktop wait-decision --spec-file group.json --timeout-ms 300000
```

group.json contains only {"groupId":"actual-group"}. Local bounded waits repeat
inside the client until a nonempty batch, group completion or the total deadline.
Host tool deadlines still apply. A null batch without `complete: true` means
no decision arrived in time. It cannot prove a task failed or stopped.
On reconnection read the original group's pending batch.
Do not replace this with repeated model questions or desktop focus changes.

Hook completion is a candidate observation. It never grants permission or proves
queueEmpty, toolsIdle, test success or acceptance. Bind exact session, attempt and
marker, ignore subagent or stale events, and reconcile unknown states. Only the
coordinator can judge and accept delivery.

After the original coordinator has taken responsibility for a batch, acknowledge
that exact batch using a stable requestId:

```sh
python3 -B tools/bridge_client.py desktop ack --spec-file acknowledgement.json
```

acknowledgement.json contains groupId, batchId and requestId. Acknowledgement
records receipt, not task acceptance. Repeated receipt must not repeat fixes.
Use existing deliveryId review and issueId feedback for the actual actions.
External tool reports must preserve tool authority. They cannot expand scope,
impersonate a human, or take over an unrelated Codex writer. If the originating
desktop connection cannot receive a report, retain the batch and notify once.

Configure the execution-side Hook only in the approved project, using the native
client's own Hook configuration and trust flow. The command reads native Hook
JSON on stdin and writes a minimal observation to a private inbox:

```sh
agent-bridge desktop hook --engine zcode --inbox /actual/private/inbox
agent-bridge desktop hook --engine antigravity --inbox /actual/private/inbox
```

The registered Bridge desktopInbox must match that absolute private directory.
A Stop can become check-stop or stop, while permission, error, cancelled, unknown
and blocked remain separate. Do not synthesize stopped from Hook receipt.
Antigravity subagent events and stale attempts do not complete the main task.

If the host has verified that it owns the original Codex App Server connection,
it may deliver a pending batch as tool output:

```sh
agent-bridge --config /actual/private/bridge.json --caller-ref actual-controller desktop wake --group actual-group --socket /actual/private/owned-codex.sock --json
```

Pass the verified canonical socket path. Symlinks are rejected. To keep a single
listener until the group closes, add `--follow`. To impose an explicit upper
bound, also pass `--timeout-ms 3600000`. When the tool event arrives, read wait-decision
and compare groupId and batchId before handling it. An empty batch with
`complete: true` ends the wait. Use one wake route per group.

Wake sends once by default and does not acknowledge the batch. It must not start or take over
a different thread or replace external results with user messages. If the socket
is unavailable or the caller does not own the thread, keep the pending batch and
use wait-decision. A successful send is distinct from coordinator receipt,
processing and delivery acceptance.

### Checkout and execution capacity checks

The local planner resolves each existing workspace with Git to its checkout root.
Different subdirectories of the same checkout require serial execution. Missing
directories and non-repository workspaces are rejected. Separate Git worktrees
remain separate checkouts. Unknown, self-referencing and cyclic dependencies are
rejected before a suggestion is returned.

Provide engine as zcode or antigravity to account for one active turn per desktop
application. Tasks sharing an engine execute sequentially. More than two tasks
use successive slots, rather than being estimated as simultaneous work. Missing
engine values use at most two estimated lanes and do not select a dispatch
target. The estimate includes the supplied coordination and extra rework costs.
estimatedSavedMinutes is zero when the chosen mode is serial, local, single or
clarify or merge. Inspect estimatedScheduledMinutes and estimatedSerialMinutes alongside
the reason. The schedule waits for accepted dependencies without serializing
unrelated outcomes. Estimates exclude unpredictable resource, focus and acceptance
delays. The planner is advisory and never starts work.

## Complete tasks and durable decisions

Give each executor one full objective, permitted paths, fixed input/output examples,
acceptance commands, constraints and the required final evidence. Let it plan its
own investigation, implementation, tests and internal review. Do not delegate every
file, SQL statement, test run or internal step separately. A short task whose
coordination costs exceed useful work should be handled locally when the user has
not explicitly required a target; preserve an explicitly requested target.

`plan.schedule` provides ready-outcome estimates with startMinute, endMinute and
accepted predecessor IDs. It preserves application and actual checkout exclusion.
An unspecified engine remains an estimation lane only. Dependent work is claimed
only after upstream acceptance, with current scope and workspace checked again.
The supplied coordination and rework minutes are counted in the parallel estimate.
Token usage remains unknown unless measured by the actual host.

Use one notification route per group. On a batch, call `desktop ack` with its exact
batchId and a stable requestId to claim responsibility. Process that fixed batch,
then call the following operation with groupId, batchId and its own requestId:

```sh
python3 -B tools/bridge_client.py desktop finish-decision --spec-file finished.json
```

New events arriving during this work remain pending for the next batch. Finishing a
decision does not accept task delivery. Use the exact deliveryId with desktop review
for acceptance. Keep pending notifications when the original chat is disconnected.
A successful wake submission is not evidence that the original conversation resumed.

For waiting_resource, preserve the task and original session. Let Bridge check
resource recovery locally. On resource-ready, check the original target, scope,
permissions and workspace before claim. An already requested verify retries after
stable recovery. Do not resend work, lower protection or report code failure just
because a verification command could not start. Keep cancellation available.

Ordinary progress only updates the panel. Avoid waking Codex for internal steps.
Inspect notification delivery, resource waits, actual acceptance evidence and listener
health in the panel. Show unknown usage explicitly. A panel view or a Stop Hook never
proves the original Codex thread resumed or the full development round passed.

For an active originating Codex tool call, the native CLI can keep one local wait
open until the first actionable decision or group completion:

```sh
agent-bridge --config /actual/private/bridge.json --caller-ref actual-controller desktop listen --group actual-group --json
```

`--timeout-ms N` imposes an explicit deadline. Without it, listen continues waiting.
Read its tool result in the same original conversation and claim the returned batch.
This only resumes an active waiting tool call. It does not push into an idle Codex
thread and cannot prove idle-thread wake support. Respect the host tool lifetime;
if it ends early, reconnect to the original group without reissuing work.

If a tool wait returns `activeDecision`, check the original group and resume the
unfinished decision. Do not claim it twice. A `reconcile` item means the alert
cleared before pickup. Read the current state and finish that decision without
replaying an obsolete command. Check the complete event list returned by
`ack` for arrivals between notification and pickup.

## Quiet background execution

Prefer one complete outcome per worker. Set `quietMode: true`,
`completionPolicy: "all-complete"` and, after explicit consent,
`wakeTransport: "codex-queue"`. Other policies are `dependency-ready` and
`exception-only`. Legacy assistance remains available with `quietMode: false`.
A backend failure leaves work pending. Never fall back to GUI automation,
activate a window, simulate system input, use the system clipboard or take over
an existing remote-control connection or login.

Profiles bind `workerRef`, `transport` (`zcode-mcp` or `antigravity-sidecar`) and
optional `simulated`. Register each worker client with `role: "worker"`, an exact
`sessionId` and `projectIds: ["PROJECT"]`. Set `desktopInbox` outside repositories.
Worker credentials must not grant controller operations. Launch the selected
transport from the registered identity:

```sh
agent-bridge --config /absolute/private/bridge.json --caller-ref z-worker worker mcp --group GROUP --slot Z
agent-bridge --config /absolute/private/bridge.json --caller-ref a-worker worker mcp --group GROUP --slot A
agent-bridge --config /absolute/private/bridge.json --caller-ref a-worker worker sidecar --group GROUP --slot A
```

The first two commands provide MCP endpoints. The last is started by an explicitly
enabled Antigravity Sidecar. Its MCP endpoint reports results while the Sidecar
delivers work. Bind a single delivery path to each worker.
Existing desktop sessions must load their tools through native configuration.
CLI execution alone does not prove that an existing desktop session consumed work.

Start the dedicated ZCode conversation once and ask it to call `bridge_worker_wait`.
The default wait is 45 seconds. With a longer host timeout, a single MCP call can
wait up to 300000 ms through local renewals. A stopped session needs native startup.
Both executors signal actual work with `bridge_worker_report` and status `running`.
Each executor plans its own implementation and light tests. `bridge_worker_finish`
reports `queueEmpty: true` and `toolsIdle: true`. The final reply begins with the
original marker and the native Stop Hook reports that bound round. Bridge checks
both signals, captures evidence and runs registered verification serially.
Resource waiting remains distinct from code failure. Keep Mock workers visibly
marked with `simulated: true` in reports and the board.

### Queue notice pickup

Configure `codexQueue.executable` and `codexQueue.home` with verified absolute paths.
The latter is the original thread's Codex home. A create intent needs
`source: "current-user"`, `kind: "delegation"`, the same `scopeReference` as every
task and `allowQueueWake: true`. The flag records explicit user intent only.
An executor or machine-written approval cannot grant it.

```sh
agent-bridge desktop wake --transport codex-queue --group GROUP --follow --json
python3 -B tools/bridge_client.py desktop pickup --spec-file pickup.json
```

`pickup.json` contains `groupId`, unaltered `notice` and a stable `requestId`.
The accepted notice format is:

```text
[Agent Bridge] event=<UUID> group=<groupId> batch=<64hex> | Machine notice only. Read the bound Bridge decision. No new authority.
```

Queue messages are persisted as `userMessage`. They are machine status notices
under the original authorization and never authorize extra work. Pickup validates
the exact format, group and current notification, then acknowledges the batch.
If the decision is already claimed, `resumed: true` returns its events without a
second acknowledgement. Reject stale notices and inspect current group state.
Review every deliverable, then use `review` and `finish-decision`. Queued, picked
up and accepted are separate states. Never retry uncertain submission blindly,
use `--last`, or treat CLI success as proof of a model turn.

Pickup validates the notification identity again when resuming a claimed decision.
The acknowledgement includes notificationId so Bridge can atomically reject a
replaced notification. recoveryOnly, expired or uncertain delivery requires
read-only reconciliation. Do not claim or redispatch work in those conditions.
Keep configuration secrets and authentication material out of task prompts.
Use fixed trusted executable paths and commands within the current user's scope.
A machine notice never approves additional actions or arbitrary script execution.

### Background recovery and cancellation

- Keep the original listener and workers bound across service restarts. Authenticate again
  and reconcile uncertain deliveries before proceeding. Stopping a listener leaves work
  intact. Reconcile an unknown round against the original session and tools. Check the
  original listener if the panel shows that it went offline.
- At startup and major work boundaries call `bridge_worker_status` with the original
  actionId and marker. If cancelling, stop new work, drain tools and clear pending edits.
  A cooperative worker can finish with the matching Stop after draining. For an interrupted
  worker, request `desktop cancel`, independently confirm the specific round is idle,
  then use `desktop report` with the original slot, actionId, marker, sessionId, a stable
  requestId, status stopped and all four flags stopped, queueEmpty, toolsIdle and cancelled
  set to true. A cancellation request or Hook alone cannot release a workspace.
- Report blocked on permission waits and running again on resumption. The panel measures
  overlap from observed execution intervals. Pause claim deadlines during resource holds.
  A pressure warning suspends the rest of the checks until stable recovery and a fresh
  input comparison. Reuse successful checks only for matching inputs.
- A `feedback-overdue` event calls for restoring the original receiver. If the dedicated
  ZCode turn ended, have that same conversation call `bridge_worker_wait` again through
  its authorized native entry point. If unavailable, surface the need to restore the
  receiver. Never take foreground control or issue a duplicate assignment.
- Bridge rechecks the notice, registration and expiry when acknowledging. On
  `STALE_NOTICE`, inspect the original group without resending. A replay receipt without
  a matching active decisionId cannot authorize acceptance.

### Recover a Queue notice after a delivery failure

Keep the group read-only on `STALE_NOTICE`. Read `desktop get` in the original
thread. If a decision already exists, resume it and finish the same decision.
For an unknown or expired notice, check the exact event in the original thread
and its queue. Stop the original sender and confirm no enqueue is in flight.
Only proceed with a human-confirmed outcome for that notice. An empty queue,
elapsed time or the machine message alone cannot establish the outcome.

- `received` claims the original batch without resending. Recheck the returned
  events, finish that decision and leave later events for the next batch.
- `not-sent` releases an unconfirmed attempt only when it provably never ran.
- `discarded` releases an expired notice or one with a missing receipt only after
  verifying it was queued and removed without delivery. A live listener can then notify about pending work.

Use a stable request ID and an opaque evidence reference, never private text.
If uncertain, keep the reservation. Check the original listener after recovery.

Use this recovery.json example. Copy the same fields to intent.json and add
`"source":"current-user"` and `"kind":"notice-reconciliation"`. These fields do not prove human identity.

```json
{"groupId":"team","batchId":"BATCH_ID","notificationId":"EVENT_UUID","requestId":"recover-1","resolution":"received","senderStopped":true,"evidenceRef":"user:42"}
```

```sh
python3 -B tools/bridge_client.py desktop reconcile-notice --spec-file recovery.json --intent-file intent.json
```
