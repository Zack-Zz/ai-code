# Desktop coordination

English | [简体中文](desktop-coordination.zh-CN.md)

Use this extension when the current user asks Codex to coordinate ZCode,
Antigravity or both desktop clients. Keep the user's selected clients, repositories,
local checkout and permitted work. The originating Codex conversation owns the
coordination. Installation alone never starts external work.

## Prepare and dispatch

1. Read the actual user request and existing authorization. Bind one group to
   the originating Codex session. The Bridge CLI obtains `CODEX_THREAD_ID` from
   the host environment. Do not invent it, put it in request JSON or reuse
   another conversation's caller credentials.
2. Make one task per registered Git repository. Select `engine`, `projectId`,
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
