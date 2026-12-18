#!/usr/bin/env python3
"""Encode bounded Bridge CLI operations; no engine execution or task state lives here."""

import argparse
import json
import math
import re
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time

API_VERSION = "agent-bridge/v1"
ENGINES = ("claude-code", "zcode", "codex")
OPERATIONS = {
    "engine.list": ("engine", "list"), "preflight": ("preflight",),
    "task.start": ("task", "start"), "task.get": ("task", "get"),
    "task.list": ("task", "list"), "task.watch": ("task", "watch"),
    "task.continue": ("task", "continue"), "task.cancel": ("task", "cancel"),
    "artifact.list": ("artifact", "list"), "artifact.read": ("artifact", "read"),
}
DESKTOP_VERBS = ("preflight", "create", "get", "watch", "claim", "report", "feedback", "cancel", "verify", "review", "wait-decision", "ack", "finish-decision", "reconcile-notice")
DESKTOP_WRITES = {"desktop." + verb for verb in ("create", "claim", "report", "feedback", "cancel", "verify", "review", "ack", "finish-decision", "reconcile-notice")}
WRITES = {"task.start", "task.continue", "task.cancel"} | DESKTOP_WRITES


def _checkout_root(directory):
    """Resolve subdirectories to the actual checkout, independently of Git environment overrides."""
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    try:
        result = subprocess.run(["git", "-C", directory, "rev-parse", "--show-toplevel"],
                                capture_output=True, text=True, encoding="utf-8", timeout=10,
                                env=environment, check=False)
        if result.returncode == 0 and result.stdout.strip():
            return os.path.realpath(result.stdout.strip())
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        pass
    raise ClientError("INVALID_PLAN", "workspace must resolve to an existing Git checkout")


def assess_plan(plan):
    """Compare bounded estimates. Results describe a plan and grant no execution permission."""
    if not isinstance(plan, dict) or not isinstance(plan.get("tasks"), list) or not 1 <= len(plan["tasks"]) <= 16:
        raise ClientError("INVALID_PLAN", "provide between one and sixteen tasks")
    def number(value):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 10080:
            raise ClientError("INVALID_PLAN", "estimates must be finite minutes between zero and 10080")
        return value
    for key in ("delegationRequested", "resourcesAvailable"):
        if key in plan and type(plan[key]) is not bool:
            raise ClientError("INVALID_PLAN", "plan decisions must be booleans")
    tasks = plan["tasks"]
    minutes, workspaces, ids = [], [], []
    for task in tasks:
        if not isinstance(task, dict):
            raise ClientError("INVALID_PLAN", "task must be an object")
        for key in ("id", "workspace"):
            if not isinstance(task.get(key), str) or not task[key].strip():
                raise ClientError("INVALID_PLAN", "task id and workspace must be nonempty")
        ids.append(task["id"])
        workspaces.append(_checkout_root(task["workspace"]))
        minutes.append(number(task.get("estimatedMinutes")))
        for key in ("writeAuthorized", "independentAcceptance"):
            if type(task.get(key)) is not bool:
                raise ClientError("INVALID_PLAN", "explicit boolean task decisions are required")
    if len(set(ids)) != len(ids):
        raise ClientError("INVALID_PLAN", "task ids must be unique")
    graph = {}
    for task in tasks:
        dependencies = task.get("dependsOn", [])
        if not isinstance(dependencies, list) or any(not isinstance(item, str) or item not in ids or item == task["id"] for item in dependencies):
            raise ClientError("INVALID_PLAN", "dependencies must name other registered tasks")
        if len(set(dependencies)) != len(dependencies):
            raise ClientError("INVALID_PLAN", "dependencies must be unique")
        graph[task["id"]] = dependencies
        if "engine" in task and task["engine"] not in ("zcode", "antigravity"):
            raise ClientError("INVALID_PLAN", "desktop engine must be zcode or antigravity")
    visited, active = set(), set()
    def visit(task_id):
        if task_id in active:
            raise ClientError("INVALID_PLAN", "task dependencies contain a cycle")
        if task_id in visited:
            return
        active.add(task_id)
        for dependency in graph[task_id]:
            visit(dependency)
        active.remove(task_id)
        visited.add(task_id)
    for task_id in ids:
        visit(task_id)
    overhead = number(plan.get("coordinationMinutes", 0)) + number(plan.get("extraReworkMinutes", 0))
    # Schedule only ready outcomes. Each application and actual checkout has one
    # execution lane. This describes estimates, never dispatches or selects targets.
    lanes = {"zcode": 0, "antigravity": 0}
    checkout_available, finished, schedule = {}, {}, []
    pending = list(range(len(tasks)))
    while pending:
        candidates = []
        for index in pending:
            task = tasks[index]
            dependencies = graph[task["id"]]
            if any(dependency not in finished for dependency in dependencies):
                continue
            ready = max((finished[dependency] for dependency in dependencies), default=0)
            engines = [task["engine"]] if task.get("engine") else list(lanes)
            for engine in engines:
                start = max(ready, lanes[engine], checkout_available.get(workspaces[index], 0))
                candidates.append((start, index, engine))
        start, index, engine = min(candidates)
        task = tasks[index]
        end = start + minutes[index]
        schedule.append({"id": task["id"], "engine": task.get("engine"),
                         "startMinute": start, "endMinute": end,
                         "afterAcceptanceOf": graph[task["id"]]})
        finished[task["id"]] = end
        lanes[engine] = end
        checkout_available[workspaces[index]] = end
        pending.remove(index)
    scheduled = max(finished.values()) + overhead
    serial = sum(minutes)
    saving = serial - scheduled
    mode, reason = "parallel", "ready independent outcomes exceed additional coordination cost"
    if plan.get("delegationRequested") is not True:
        mode, reason = "local", "no explicit external delegation request"
    elif not isinstance(plan.get("scopeReference"), str) or not plan["scopeReference"].strip() or any(not t["writeAuthorized"] for t in tasks):
        mode, reason = "clarify", "confirm the request reference and allowed workspaces"
    elif any(not t["independentAcceptance"] for t in tasks):
        mode, reason = "merge", "combine internal steps into one independently accepted outcome"
    elif len(tasks) == 1:
        mode, reason = "single", "one independently accepted deliverable"
    elif plan.get("resourcesAvailable") is not True or saving <= 0:
        mode, reason = "serial", "resources or expected benefit do not justify parallel execution"
    if mode in ("serial", "single"):
        position = 0
        ordered = []
        for item in schedule:
            duration = item["endMinute"] - item["startMinute"]
            ordered.append({**item, "startMinute": position, "endMinute": position + duration})
            position += duration
        schedule = ordered
    if mode in ("local", "clarify", "merge"):
        schedule = []
    return {"mode": mode, "reason": reason,
            "schedule": schedule,
            "taskPolicy": "Delegate a complete outcome once; the executor plans its internal steps and tests.",
            "estimatedSavedMinutes": saving if mode == "parallel" else 0,
            "estimatedScheduledMinutes": scheduled if mode == "parallel" else serial,
            "estimatedSerialMinutes": serial,
            "coordinationAndReworkMinutes": overhead,
            "authorizationVerified": False,
            "limitations": ["Estimates are supplied assumptions, not measured token savings.",
                "Schedule times exclude unpredictable desktop focus, resource waits and acceptance delays.",
                "An unspecified engine is a capacity estimate only; choose the authorized target before dispatch.",
                "The coordinator must verify original user intent, scope and task identities before dispatch."]}



class ClientError(Exception):
    """A structured failure, including uncertain execution after transport errors."""

    def __init__(self, code, message, *, exit_code=2, execution_disposition=None):
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code
        self.execution_disposition = execution_disposition

    def envelope(self, operation, request_id=None):
        error = {"code": self.code, "message": str(self)}
        if self.execution_disposition is not None:
            error["executionDisposition"] = self.execution_disposition
        result = {"apiVersion": API_VERSION, "operation": operation, "error": error}
        if request_id:
            result["requestId"] = request_id
        return result


def _value(value, name):
    if not isinstance(value, str) or not value.strip() or value.startswith("-") or "\x00" in value:
        raise ClientError("INVALID_INPUT", f"{name} must be a nonempty value, not an option")
    return value


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse failures also preserve the documented JSON/exit-2 interface.
        print(json.dumps(ClientError("INVALID_INPUT", message).envelope("client.parse")))
        raise SystemExit(2)


def _read_json(path):
    try:
        value = json.loads(sys.stdin.read(4 * 1024 * 1024 + 1) if path == "-" else Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ClientError("INVALID_INPUT", "input must be a readable JSON file") from None
    if not isinstance(value, dict):
        raise ClientError("INVALID_INPUT", "input JSON must be an object")
    return value


class BridgeClient:
    def __init__(self, executable=None, config=None, caller_ref=None):
        # This is one executable, not an executable plus caller-supplied shell text.
        self.executable = executable or os.environ.get("AGENT_BRIDGE_BIN", "agent-bridge")
        self.config = config or os.environ.get("AGENT_BRIDGE_CONFIG")
        self.caller_ref = caller_ref or os.environ.get("AGENT_BRIDGE_CALLER_REF")

    def invoke(self, operation, *, engine=None, project=None, spec=None, request_id=None,
               independent_session=False, task_id=None, message=None, cursor=None,
               wait_ms=None, artifact_id=None, offset=None, limit=None, workspace_policy=None):
        """Send exactly one CLI operation. No retry, target substitution or installation."""
        if operation not in OPERATIONS:
            raise ClientError("UNKNOWN_OPERATION", "unsupported Bridge operation")
        if workspace_policy is not None and (operation not in ("task.start", "preflight") or workspace_policy not in ("isolated", "existing")):
            raise ClientError("INVALID_INPUT", "workspace_policy is a preflight/task.start choice: isolated or existing")
        if operation in WRITES:
            _value(request_id, "request_id")
        if operation in ("task.start", "preflight"):
            if engine not in ENGINES:
                raise ClientError("INVALID_ENGINE", "a canonical engine ID is required")
            _value(project, "project")
        if operation == "task.start" and not isinstance(spec, dict):
            raise ClientError("INVALID_INPUT", "task start requires a TaskSpec object")
        if spec is not None and message is not None:
            raise ClientError("INVALID_INPUT", "one Bridge operation accepts only one stdin payload")
        if operation in ("task.get", "task.watch", "task.continue", "task.cancel", "artifact.list", "artifact.read"):
            _value(task_id, "task_id")
        if operation == "artifact.read":
            _value(artifact_id, "artifact_id")
        if operation == "task.continue":
            if not isinstance(message, str) or not message.strip() or "\x00" in message:
                raise ClientError("INVALID_INPUT", "message must be nonempty text")
        for number, name in ((wait_ms, "wait_ms"), (offset, "offset"), (limit, "limit")):
            if number is not None and (type(number) is not int or number < 0):
                raise ClientError("INVALID_INPUT", f"{name} must be a nonnegative integer")
        argv = [self.executable]
        for flag, value in (("--config", self.config), ("--caller-ref", self.caller_ref)):
            if value is not None:
                argv.extend([flag, _value(value, flag)])
        argv.extend(OPERATIONS[operation])
        if task_id is not None:
            argv.extend(["--task", task_id] if operation.startswith("artifact.") else [task_id])
        if artifact_id is not None:
            argv.append(artifact_id)
        for flag, value in (("--engine", engine), ("--project", project), ("--request-id", request_id),
                            ("--cursor", cursor), ("--wait-ms", wait_ms), ("--offset", offset), ("--limit", limit)):
            if value is not None:
                argv.extend([flag, str(value)])
        if workspace_policy is not None:
            argv.extend(["--workspace-policy", workspace_policy])
        if independent_session:
            argv.append("--independent-session")
        stdin = None
        for flag, value in (("--spec-file", spec), ("--message-file", message)):
            if value is not None:
                stdin = json.dumps(value, ensure_ascii=False) if flag == "--spec-file" else value
                argv.extend([flag, "-"])
        argv.append("--json")
        try:
            process = subprocess.run(argv, input=stdin, capture_output=True, text=True, encoding="utf-8", shell=False,
                                     timeout=max(30, (wait_ms or 0) / 1000 + 5))
        except subprocess.TimeoutExpired:
            raise ClientError("BRIDGE_TIMEOUT", "Bridge response timed out; query before retrying with the same request ID",
                              exit_code=1, execution_disposition="unknown" if operation in WRITES else None) from None
        except UnicodeError:
            raise ClientError("INVALID_BRIDGE_RESPONSE", "Bridge stdout must be UTF-8 JSON", exit_code=1,
                              execution_disposition="unknown" if operation in WRITES else None) from None
        except OSError:
            raise ClientError("BRIDGE_UNAVAILABLE", "Bridge executable could not be run; check the controlled executable configuration",
                              exit_code=1, execution_disposition="not_started" if operation in WRITES else None) from None
        return self._response(process, operation, request_id)

    def guard(self, payload):
        """Check only the assistant-owned draft against the currently claimed action."""
        fields = {"groupId", "slot", "actionId", "marker", "desktopProject", "engine", "draft", "focus", "sessionId"}
        if not isinstance(payload, dict) or set(payload) - fields:
            raise ClientError("DRAFT_NOT_VERIFIED", "invalid local guard input")
        for name in ("groupId", "slot", "actionId", "marker", "desktopProject"):
            _value(payload.get(name), name)
        if payload.get("engine") not in ("zcode", "antigravity"):
            raise ClientError("DRAFT_NOT_VERIFIED", "verify the actual target application before sending")
        if payload.get("focus") != "clear" or not isinstance(payload.get("draft"), str):
            raise ClientError("DRAFT_NOT_VERIFIED", "check target focus and the assistant-owned draft before sending")
        view = self.desktop("get", {"groupId": payload["groupId"]})["data"]
        tasks = view.get("tasks") if isinstance(view, dict) else None
        if not isinstance(tasks, list) or any(not isinstance(task, dict) for task in tasks):
            raise ClientError("DRAFT_NOT_VERIFIED", "desktop task response is malformed")
        matches = [task for task in tasks if task.get("slot") == payload["slot"]]
        if len(matches) != 1:
            raise ClientError("DRAFT_NOT_VERIFIED", "desktop task binding is unavailable")
        task = matches[0]
        action = task.get("action")
        if not isinstance(action, dict):
            raise ClientError("DRAFT_NOT_VERIFIED", "desktop action response is malformed")
        expiry = action.get("expiresAt")
        valid = task.get("phase") == "claimed" and task.get("desktopProject") == payload["desktopProject"] and task.get("engine") == payload["engine"]
        valid = valid and action.get("actionId") == payload["actionId"] and action.get("marker") == payload["marker"]
        valid = valid and type(expiry) in (int, float) and expiry > time.time() * 1000
        valid = valid and (not task.get("cancelling") or action.get("kind") == "stop")
        valid = valid and action.get("kind") in ("check", "work", "feedback", "stop")
        valid = valid and (not view.get("recoveryOnly") or (task.get("cancelling") and action.get("kind") == "stop"))
        if task.get("sessionId"):
            valid = valid and payload.get("sessionId") == task["sessionId"]
        prompt = action.get("prompt")
        valid = valid and isinstance(prompt, str) and bool(prompt) and payload["draft"].replace("\r\n", "\n") == prompt.replace("\r\n", "\n")
        if not valid:
            raise ClientError("DRAFT_NOT_VERIFIED", "draft or desktop action no longer matches; do not send")
        return {"apiVersion": API_VERSION, "operation": "desktop.guard", "data": {
            "groupId": payload["groupId"], "slot": payload["slot"], "actionId": payload["actionId"], "canSend": True}}

    def wait_decision(self, payload, *, timeout_ms=300000):
        """Continue bounded local waits without emitting empty progress to the model."""
        if type(timeout_ms) is not int or not 1 <= timeout_ms <= 3600000:
            raise ClientError("INVALID_INPUT", "total wait must be between 1 and 3600000 ms")
        if not isinstance(payload, dict) or set(payload) != {"groupId"}:
            raise ClientError("INVALID_INPUT", "wait requires only groupId")
        deadline = time.monotonic() + timeout_ms / 1000
        while True:
            remaining = max(0, int((deadline - time.monotonic()) * 1000))
            response = self.desktop("wait-decision", {**payload, "waitMs": min(45000, remaining)})
            if not isinstance(response.get("data"), dict) or "batch" not in response["data"]:
                raise ClientError("INVALID_BRIDGE_RESPONSE", "decision response is missing its batch", exit_code=1)
            batch = response["data"].get("batch")
            if batch is not None:
                if not isinstance(batch, dict) or not isinstance(batch.get("batchId"), str) or not batch["batchId"] or not isinstance(batch.get("events"), list) or not batch["events"] or any(not isinstance(e, dict) or not all(isinstance(e.get(k), str) and e[k] for k in ("slot", "kind", "at")) for e in batch["events"]):
                    raise ClientError("INVALID_BRIDGE_RESPONSE", "malformed decision batch", exit_code=1)
                return response
            if response["data"].get("complete") is True or remaining <= 0 or time.monotonic() >= deadline:
                return response
            time.sleep(min(0.1, max(0, deadline - time.monotonic())))

    def pickup(self, payload):
        """Treat a machine notice as a lookup key, never as delegation authority."""
        if not isinstance(payload, dict) or set(payload) != {"groupId", "notice", "requestId"}:
            raise ClientError("INVALID_INPUT", "pickup requires groupId, notice and stable requestId")
        group = _value(payload["groupId"], "groupId")
        request = _value(payload["requestId"], "requestId")
        notice = payload["notice"]
        expression = r"\[Agent Bridge\] event=([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}) group=([A-Za-z0-9_.:-]{1,128}) batch=([a-f0-9]{64}) \| Machine notice only\. Read the bound Bridge decision\. No new authority\."
        match = re.fullmatch(expression, notice) if isinstance(notice, str) else None
        if not match or match[2] != group:
            raise ClientError("INVALID_NOTICE", "machine notice does not match the bound group")
        notification, _, batch = match.groups()
        view = self.desktop("get", {"groupId": group})["data"]
        if view.get("recoveryOnly") is True:
            raise ClientError("STALE_NOTICE", "registration changed; inspect the original state before continuing")
        co = view.get("coordination", {})
        if not isinstance(co, dict) or co.get("transport") != "codex-queue":
            raise ClientError("STALE_NOTICE", "original group is not waiting on this transport")
        if co.get("status") == "claimed" and co.get("decisionId") == batch and co.get("notificationId") == notification:
            return {"apiVersion": API_VERSION, "operation": "desktop.pickup", "data": {
                "groupId": group, "batchId": batch, "resumed": True, "events": co.get("events", [])}}
        if co.get("notificationId") != notification or co.get("batchId") != batch or co.get("status") not in ("queued", "dispatching"):
            raise ClientError("STALE_NOTICE", "notification changed or was already handled")
        try:
            receipt = self.desktop("ack", {"groupId": group, "batchId": batch,
                                           "notificationId": notification, "requestId": request})
        except ClientError as exc:
            if exc.code not in ("CONFIG_MISMATCH", "STALE_NOTICE", "STATE_CONFLICT"):
                raise
            raise ClientError("STALE_NOTICE", "pickup changed during acknowledgement; recheck the original group",
                              exit_code=exc.exit_code, execution_disposition=exc.execution_disposition) from None
        data = receipt["data"]
        if data.get("batchId") != batch or data.get("decisionId") != batch:
            raise ClientError("INVALID_TASK_BINDING", "receipt does not match the original decision",
                              exit_code=1, execution_disposition="unknown")
        return receipt

    def desktop(self, verb, payload, *, intent=None):
        """Consume the host-assisted desktop extension without owning UI or task state."""
        if verb not in DESKTOP_VERBS:
            raise ClientError("UNKNOWN_OPERATION", "unsupported desktop operation")
        if not isinstance(payload, dict) or "coordinatorSessionId" in payload:
            raise ClientError("INVALID_INPUT", "desktop input must omit host-owned session identity")
        _value(payload.get("groupId"), "groupId")
        if "quietMode" in payload and type(payload["quietMode"]) is not bool:
            raise ClientError("INVALID_INPUT", "quietMode must be boolean")
        if "completionPolicy" in payload and payload["completionPolicy"] not in ("all-complete", "dependency-ready", "exception-only"):
            raise ClientError("INVALID_INPUT", "invalid completion policy")
        if "wakeTransport" in payload and payload["wakeTransport"] not in ("codex-queue", "app-server", "host"):
            raise ClientError("INVALID_INPUT", "invalid wake transport")
        operation = "desktop." + verb
        request_id = payload.get("requestId")
        if operation in DESKTOP_WRITES:
            _value(request_id, "requestId")
        if verb == "reconcile-notice":
            keys = {"groupId", "batchId", "notificationId", "requestId", "evidenceRef"}
            if (set(payload) != keys | {"resolution", "senderStopped"} or
                    payload.get("senderStopped") is not True or
                    payload.get("resolution") not in ("received", "not-sent", "discarded") or
                    any(not isinstance(payload[k], str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", payload[k])
                        for k in keys)):
                raise ClientError("INVALID_INPUT", "expected a verified outcome for one exact notice")
            if (not isinstance(intent, dict) or intent.get("source") != "current-user" or
                    intent.get("kind") != "notice-reconciliation" or intent.get("senderStopped") is not True or
                    any(intent.get(k) != v for k, v in payload.items())):
                raise ClientError("RECONCILIATION_INTENT_REQUIRED",
                                  "verify the current user's decision for this notice and outcome")
        if verb == "create":
            if not isinstance(intent, dict) or intent.get("source") != "current-user" or intent.get("kind") != "delegation":
                raise ClientError("NO_DELEGATION_INTENT", "desktop create requires explicit current-user delegation")
            if payload.get("wakeTransport") == "codex-queue" and intent.get("allowQueueWake") is not True:
                raise ClientError("QUEUE_WAKE_INTENT_REQUIRED", "Codex queue machine notices require explicit current-user consent")
            reference = intent.get("scopeReference")
            tasks = payload.get("tasks")
            if not reference or not isinstance(tasks, list) or not tasks or any(
                not isinstance(task, dict) or not isinstance(task.get("taskSpec"), dict) or task["taskSpec"].get("scopeReference") != reference
                for task in tasks
            ):
                raise ClientError("INTENT_REFERENCE_MISMATCH", "all task scopes must reference the current-user request")
        wait_ms = payload.get("waitMs", 0)
        if type(wait_ms) is not int or not 0 <= wait_ms <= 45000:
            raise ClientError("INVALID_INPUT", "waitMs must be an integer between 0 and 45000")
        encoded = json.dumps(payload, ensure_ascii=False)
        if len(encoded.encode("utf-8")) > 4 * 1024 * 1024:
            raise ClientError("INVALID_INPUT", "desktop input exceeds its size limit")
        argv = [self.executable]
        for flag, value in (("--config", self.config), ("--caller-ref", self.caller_ref)):
            if value is not None:
                argv.extend([flag, _value(value, flag)])
        argv.extend(["desktop", verb, "--spec-file", "-", "--json"])
        try:
            process = subprocess.run(argv, input=encoded, capture_output=True, text=True, encoding="utf-8", shell=False,
                                     timeout=max(65, wait_ms / 1000 + 5))
        except subprocess.TimeoutExpired:
            raise ClientError("BRIDGE_TIMEOUT", "desktop response timed out; query the same group before retrying",
                              exit_code=1, execution_disposition="unknown" if operation in DESKTOP_WRITES else None) from None
        except UnicodeError:
            raise ClientError("INVALID_BRIDGE_RESPONSE", "Bridge stdout must be UTF-8 JSON", exit_code=1,
                              execution_disposition="unknown" if operation in DESKTOP_WRITES else None) from None
        except OSError:
            raise ClientError("BRIDGE_UNAVAILABLE", "Bridge executable could not be run", exit_code=1,
                              execution_disposition="not_started" if operation in DESKTOP_WRITES else None) from None
        response = self._response(process, operation, request_id)
        if not isinstance(response["data"], dict) or response["data"].get("groupId") != payload.get("groupId"):
            raise ClientError("INVALID_TASK_BINDING", "desktop response belongs to another group", exit_code=1,
                              execution_disposition="unknown" if operation in DESKTOP_WRITES else None)
        if verb == "reconcile-notice":
            data = response["data"]
            if (any(data.get(k) != payload[k] for k in ("notificationId", "batchId", "resolution")) or
                    (payload["resolution"] == "received" and data.get("decisionId") != payload["batchId"]) or
                    (payload["resolution"] != "received" and "decisionId" in data)):
                raise ClientError("INVALID_TASK_BINDING", "inspect the original notice and active decision",
                                  exit_code=1, execution_disposition="unknown")
        return response

    @staticmethod
    def _response(process, operation, request_id):
        try:
            result = json.loads(process.stdout)
        except ValueError:
            raise ClientError("INVALID_BRIDGE_RESPONSE", "Bridge stdout must contain one JSON envelope", exit_code=1,
                              execution_disposition="unknown" if operation in WRITES else None) from None
        if not isinstance(result, dict) or result.get("apiVersion") != API_VERSION:
            raise ClientError("UNSUPPORTED_API_VERSION", "Bridge must implement agent-bridge/v1", exit_code=1,
                              execution_disposition="unknown" if operation in WRITES else None)
        if result.get("operation") != operation or (request_id is not None and result.get("requestId") != request_id):
            raise ClientError("INVALID_BRIDGE_RESPONSE", "Bridge operation/request identity does not match", exit_code=1,
                              execution_disposition="unknown" if operation in WRITES else None)
        if process.returncode == 0 and "data" in result and "error" not in result:
            return result
        error = result.get("error")
        if process.returncode in (1, 2) and "data" not in result and isinstance(error, dict) and \
                isinstance(error.get("code"), str) and isinstance(error.get("message"), str):
            raise ClientError(error["code"], error["message"], exit_code=process.returncode,
                              execution_disposition=error.get("executionDisposition"))
        raise ClientError("INVALID_BRIDGE_RESPONSE", "Bridge exit status and JSON envelope disagree", exit_code=1,
                          execution_disposition="unknown" if operation in WRITES else None)

    def dispatch(self, spec, intent=None, *, target_engine=None, caller_engine=None, project=None,
                 request_id=None, independent_session=False, receipt_path=None, workspace_policy=None):
        """Gate an organized current-user intent. This input is not identity attestation."""
        if not isinstance(intent, dict) or intent.get("source") != "current-user" or intent.get("kind") != "delegation":
            return {"disposition": "skipped", "reason": "no explicit current-user delegation"}
        if target_engine is None:
            return {"disposition": "needs-target", "reason": "choose a target from actual engine capabilities"}
        if target_engine not in ENGINES or caller_engine not in ENGINES:
            raise ClientError("INVALID_ENGINE", "caller and target must use canonical engine IDs")
        if not isinstance(spec, dict) or not intent.get("scopeReference") or intent.get("scopeReference") != spec.get("scopeReference"):
            raise ClientError("INTENT_REFERENCE_MISMATCH", "TaskSpec must reference the same current-user request as intent")
        if caller_engine == target_engine and not independent_session:
            raise ClientError("SAME_ENGINE_INTENT_REQUIRED", "same-engine dispatch requires explicit independent-session intent")
        _value(request_id, "request_id")
        self.invoke("preflight", engine=target_engine, project=project, spec=spec, independent_session=independent_session, workspace_policy=workspace_policy)
        response = self.invoke("task.start", engine=target_engine, project=project, spec=spec,
                               request_id=request_id, independent_session=independent_session, workspace_policy=workspace_policy)
        self._task_binding(response, target_engine, project)
        if receipt_path is not None:
            self._receipt(receipt_path, response, target_engine, project, intent)
        return {"disposition": "dispatched", "response": response}

    def _receipt(self, path, response, engine, project, intent):
        task = self._task_binding(response, engine, project)
        receipt = {"apiVersion": API_VERSION, "requestId": response["requestId"], "callerRef": self.caller_ref,
                   "engine": engine, "projectId": project, "taskId": task["taskId"], "sessionId": task.get("sessionId"),
                   "scopeReference": intent["scopeReference"]}
        self._write_receipt(path, receipt)

    @staticmethod
    def _task_binding(response, engine, project):
        task = response["data"]
        if not isinstance(task, dict) or not task.get("taskId") or task.get("engine") != engine or task.get("projectId") != project:
            raise ClientError("INVALID_TASK_BINDING", "start response lacks the exact task/engine/project binding; query the same request ID",
                              exit_code=1, execution_disposition="unknown")
        return task

    def refresh_receipt(self, path):
        """Fetch the exact saved task; queued tasks may acquire a session ID later."""
        previous = _read_json(path)
        if previous.get("apiVersion") != API_VERSION or previous.get("callerRef") != self.caller_ref:
            raise ClientError("INVALID_TASK_BINDING", "receipt caller/API does not match this client")
        response = self.invoke("task.get", task_id=previous.get("taskId"))
        return self.update_receipt(path, response)

    def update_receipt(self, path, response):
        """Update only a matching receipt from an already obtained exact get response."""
        previous = _read_json(path)
        if previous.get("apiVersion") != API_VERSION or previous.get("callerRef") != self.caller_ref:
            raise ClientError("INVALID_TASK_BINDING", "receipt caller/API does not match this client")
        if response.get("operation") != "task.get":
            raise ClientError("INVALID_TASK_BINDING", "receipt refresh requires a task.get response")
        task = response["data"]
        if not isinstance(task, dict) or any(task.get(key) != previous.get(key) for key in ("taskId", "engine", "projectId")):
            raise ClientError("INVALID_TASK_BINDING", "queried task does not match the saved binding", exit_code=1)
        receipt = {**previous, "sessionId": task.get("sessionId")}
        self._write_receipt(path, receipt)
        return receipt

    @staticmethod
    def _write_receipt(path, receipt):
        destination = Path(path)
        temporary = None
        lock_fd = None
        try:
            # Keep one stable lock inode: removing it would let later writers lock a new inode.
            # The kernel releases this lock after a crash; no PID-based lock recovery is needed.
            import fcntl
            lock_path = destination.with_name(f".{destination.name}.agent-bridge-lock")
            lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            owned = os.fstat(lock_fd)
            if not stat.S_ISREG(owned.st_mode) or owned.st_nlink != 1 or \
                    owned.st_uid != os.getuid() or stat.S_IMODE(owned.st_mode) & 0o077:
                raise OSError("receipt lock must be a private owned regular file")
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if destination.is_symlink():
                raise OSError("receipt is a symlink")
            if destination.exists():
                previous = _read_json(destination)
                if any(previous.get(key) != receipt.get(key) for key in receipt if key != "sessionId") or \
                        (previous.get("sessionId") is not None and previous.get("sessionId") != receipt.get("sessionId")):
                    raise OSError("receipt already belongs to another dispatch/session")
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=destination.parent, delete=False) as stream:
                temporary = Path(stream.name)
                json.dump(receipt, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(destination)
        except (OSError, ClientError, ImportError):
            raise ClientError("RECEIPT_WRITE_FAILED", "Task started but receipt could not be saved; recover using the same request ID",
                              exit_code=1, execution_disposition="unknown") from None
        finally:
            try:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            finally:
                if lock_fd is not None:
                    os.close(lock_fd)


def main(argv=None):
    parser = JsonArgumentParser(description=__doc__)
    parser.add_argument("--config")
    parser.add_argument("--caller-ref")
    parser.add_argument("--json", action="store_true", help="JSON is always emitted")
    groups = parser.add_subparsers(dest="group", required=True)
    planning = groups.add_parser("plan")
    planning.add_argument("--spec-file", required=True)
    engines = groups.add_parser("engine").add_subparsers(dest="verb", required=True)
    parsers = [planning, engines.add_parser("list")]
    preflight = groups.add_parser("preflight")
    task = groups.add_parser("task").add_subparsers(dest="verb", required=True)
    start = task.add_parser("start")
    parsers.extend([preflight, start])
    for selected in (preflight, start):
        selected.add_argument("--engine", choices=ENGINES, required=True)
        selected.add_argument("--project", required=True)
        selected.add_argument("--spec-file", required=True)
        selected.add_argument("--independent-session", action="store_true")
        selected.add_argument("--workspace-policy", choices=("isolated", "existing"))
    start.add_argument("--caller-engine", choices=ENGINES, required=True)
    start.add_argument("--intent-file", required=True)
    start.add_argument("--receipt-file")
    start.add_argument("--request-id", required=True)
    for name in ("get", "watch", "continue", "cancel"):
        selected = task.add_parser(name)
        parsers.append(selected)
        selected.add_argument("task_id")
        if name in ("continue", "cancel"):
            selected.add_argument("--request-id", required=True)
        if name == "get":
            selected.add_argument("--receipt-file")
        if name == "continue":
            selected.add_argument("--message-file", required=True)
        if name == "watch":
            selected.add_argument("--cursor")
            selected.add_argument("--wait-ms", type=int)
    parsers.append(task.add_parser("list"))
    desktop = groups.add_parser("desktop").add_subparsers(dest="verb", required=True)
    for verb in (*DESKTOP_VERBS, "guard", "pickup"):
        selected = desktop.add_parser(verb)
        selected.add_argument("--spec-file", required=True)
        if verb == "wait-decision":
            selected.add_argument("--timeout-ms", type=int, default=300000)
        if verb in ("create", "reconcile-notice"):
            selected.add_argument("--intent-file", required=True)
        parsers.append(selected)
    artifacts = groups.add_parser("artifact").add_subparsers(dest="verb", required=True)
    for name in ("list", "read"):
        selected = artifacts.add_parser(name)
        parsers.append(selected)
        selected.add_argument("--task", dest="task_id", required=True)
        if name == "read":
            selected.add_argument("artifact_id")
            selected.add_argument("--offset", type=int)
            selected.add_argument("--limit", type=int)
    for selected in parsers:
        selected.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    operation = args.group if args.group in ("preflight", "plan") else f"{args.group}.{args.verb}"
    values = vars(args)
    consumer = BridgeClient(config=args.config, caller_ref=args.caller_ref)
    try:
        if args.group == "plan":
            response = {"apiVersion": API_VERSION, "operation": "plan", "data": assess_plan(_read_json(args.spec_file))}
        elif args.group == "desktop" and args.verb == "wait-decision":
            response = consumer.wait_decision(_read_json(args.spec_file), timeout_ms=args.timeout_ms)
        elif args.group == "desktop" and args.verb == "pickup":
            response = consumer.pickup(_read_json(args.spec_file))
        elif args.group == "desktop" and args.verb == "guard":
            response = consumer.guard(_read_json(args.spec_file))
        elif args.group == "desktop":
            response = consumer.desktop(args.verb, _read_json(args.spec_file),
                                        intent=_read_json(args.intent_file) if args.verb in ("create", "reconcile-notice") else None)
        elif operation == "task.start":
            result = consumer.dispatch(_read_json(args.spec_file), _read_json(args.intent_file), target_engine=args.engine,
                                       caller_engine=args.caller_engine, project=args.project, request_id=args.request_id,
                                       independent_session=args.independent_session, receipt_path=args.receipt_file,
                                       workspace_policy=args.workspace_policy)
            if result["disposition"] != "dispatched":
                raise ClientError("NO_DELEGATION_INTENT", result["reason"])
            response = result["response"]
        else:
            options = {key: values[key] for key in ("engine", "project", "request_id", "independent_session", "task_id", "cursor", "wait_ms", "artifact_id", "offset", "limit", "workspace_policy") if key in values}
            if "spec_file" in values:
                options["spec"] = _read_json(args.spec_file)
            if "message_file" in values:
                try:
                    options["message"] = Path(args.message_file).read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    raise ClientError("INVALID_INPUT", "message must be a readable UTF-8 file") from None
            response = consumer.invoke(operation, **options)
            if operation == "task.get" and args.receipt_file:
                consumer.update_receipt(args.receipt_file, response)
        print(json.dumps(response, ensure_ascii=False))
        return 0
    except ClientError as error:
        print(json.dumps(error.envelope(operation, values.get("request_id")), ensure_ascii=False))
        return error.exit_code


if __name__ == "__main__":
    sys.exit(main())
