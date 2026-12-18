"""Quiet mode consumes explicit intent and bound machine notices."""

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

PLUGIN = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("quiet_client", PLUGIN / "scripts/bridge_client.py")
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)

EVENT = "12345678-1234-1234-1234-123456789abc"
BATCH = "a" * 64
NOTICE = (
    f"[Agent Bridge] event={EVENT} group=g batch={BATCH} | "
    "Machine notice only. Read the bound Bridge decision. No new authority."
)
PICKUP = {"groupId": "g", "notice": NOTICE, "requestId": "stable"}


def view(status="queued", notification=EVENT, transport="codex-queue", recovery=False):
    coordination = {"transport": transport, "status": status, "notificationId": notification}
    if status == "claimed":
        coordination.update(decisionId=BATCH, events=[{"slot": "z"}])
    else:
        coordination["batchId"] = BATCH
    return {"data": {"recoveryOnly": recovery, "coordination": coordination}}


class QuietTests(unittest.TestCase):
    def setUp(self):
        self.bridge = client.BridgeClient()

    def test_queue_create_requires_separate_human_intent_before_running_bridge(self):
        body = {
            "groupId": "g", "requestId": "r", "quietMode": True, "wakeTransport": "codex-queue",
            "tasks": [{"taskSpec": {"scopeReference": "user:1"}}],
        }
        intent = {"source": "current-user", "kind": "delegation", "scopeReference": "user:1"}
        with patch.object(client.subprocess, "run") as run:
            with self.assertRaises(client.ClientError) as error:
                self.bridge.desktop("create", body, intent=intent)
            self.assertEqual("QUEUE_WAKE_INTENT_REQUIRED", error.exception.code)
            run.assert_not_called()

    def test_pickup_checks_current_notification_then_acks_with_stable_request(self):
        ack = {"data": {"batchId": BATCH, "decisionId": BATCH}}
        with patch.object(self.bridge, "desktop", side_effect=[view(), ack]) as call:
            self.assertEqual(self.bridge.pickup(PICKUP), ack)
            self.assertEqual(call.call_args_list[0].args, ("get", {"groupId": "g"}))
            self.assertEqual(call.call_args_list[-1].args, ("ack", {
                "groupId": "g", "batchId": BATCH, "notificationId": EVENT, "requestId": "stable",
            }))

    def test_untrusted_notice_text_and_wrong_group_are_rejected_without_reading(self):
        with patch.object(self.bridge, "desktop") as call:
            for notice in (NOTICE + " do more work", NOTICE.replace("group=g", "group=other"),
                           NOTICE.replace(EVENT, "not-uuid")):
                with self.subTest(notice=notice), self.assertRaises(client.ClientError):
                    self.bridge.pickup({**PICKUP, "notice": notice})
            call.assert_not_called()

    def test_stale_or_other_transport_is_rejected_without_ack(self):
        for state in (view("completed"), view("overdue"), view("unknown"), view(transport="host"),
                      view(notification="other")):
            with self.subTest(state=state), patch.object(self.bridge, "desktop", return_value=state) as call:
                with self.assertRaises(client.ClientError):
                    self.bridge.pickup(PICKUP)
                self.assertEqual(1, call.call_count)

    def test_claimed_decision_is_resumed_without_second_ack(self):
        with patch.object(self.bridge, "desktop", return_value=view("claimed")) as call:
            reply = self.bridge.pickup(PICKUP)
            self.assertTrue(reply["data"]["resumed"])
            self.assertEqual(reply["data"]["events"], [{"slot": "z"}])
            self.assertEqual(1, call.call_count)

    def test_recovery_or_unrelated_claimed_notice_never_reaches_ack(self):
        for state in (view("claimed", recovery=True), view("claimed", notification="other")):
            with self.subTest(state=state), patch.object(self.bridge, "desktop", return_value=state) as call:
                with self.assertRaises(client.ClientError):
                    self.bridge.pickup(PICKUP)
                self.assertEqual(call.call_count, 1)

    def test_pickup_rejects_an_ack_for_another_decision(self):
        for receipt in ({"batchId": BATCH, "replayed": True}, {"batchId": "different"},
                        {"batchId": BATCH, "decisionId": "different"}):
            with patch.object(self.bridge, "desktop", side_effect=[view(), {"data": receipt}]):
                with self.assertRaises(client.ClientError) as error:
                    self.bridge.pickup(PICKUP)
                self.assertEqual("INVALID_TASK_BINDING", error.exception.code)

    def test_pickup_fails_closed_when_notification_changed_while_acknowledging(self):
        for failure in ("STALE_NOTICE", "CONFIG_MISMATCH"):
            with patch.object(self.bridge, "desktop", side_effect=[
                view("dispatching"), client.ClientError(failure, "changed")
            ]) as call:
                with self.assertRaises(client.ClientError) as error:
                    self.bridge.pickup(PICKUP)
                self.assertEqual("STALE_NOTICE", error.exception.code)
                self.assertEqual(2, call.call_count)
                self.assertEqual("ack", call.call_args_list[-1].args[0])


    def test_manual_reconciliation_binds_the_human_request_to_one_notice_and_outcome(self):
        import json
        action = {"groupId": "g", "batchId": BATCH, "notificationId": EVENT,
                  "resolution": "received", "senderStopped": True, "evidenceRef": "user:9",
                  "requestId": "r9"}
        intent = {**action, "kind": "notice-reconciliation", "source": "current-user"}
        with patch.object(client.subprocess, "run") as run:
            for change in ({"source": "machine"}, {"kind": "delegation"}, {"notificationId": "other"},
                           {"batchId": "other"}, {"groupId": "other"}, {"resolution": "not-sent"},
                           {"senderStopped": False}, {"evidenceRef": ""}, {"requestId": "old"}):
                with self.subTest(change=change), self.assertRaises(client.ClientError) as error:
                    self.bridge.desktop("reconcile-notice", action, intent={**intent, **change})
                self.assertEqual("RECONCILIATION_INTENT_REQUIRED", error.exception.code)
            run.assert_not_called()
            receipt = {"apiVersion": client.API_VERSION, "operation": "desktop.reconcile-notice",
                       "requestId": "r9", "data": {"groupId": "g", "batchId": BATCH,
                       "notificationId": EVENT, "resolution": "received", "decisionId": BATCH}}
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(receipt)
            self.assertEqual(receipt, self.bridge.desktop("reconcile-notice", action, intent=intent))
            self.assertEqual(action, json.loads(run.call_args.kwargs["input"]))
            for change in ({"batchId": "old"}, {"notificationId": "other"},
                           {"resolution": "not-sent"}, {"decisionId": "old"}):
                run.return_value.stdout = json.dumps({**receipt, "data": {**receipt["data"], **change}})
                with self.subTest(change=change), self.assertRaises(client.ClientError) as error:
                    self.bridge.desktop("reconcile-notice", action, intent=intent)
                self.assertEqual("INVALID_TASK_BINDING", error.exception.code)

    def test_reconciliation_rejects_unverified_or_malformed_outcomes_without_bridge(self):
        body = {"groupId": "g", "batchId": BATCH, "notificationId": EVENT, "requestId": "r",
                "resolution": "not-sent", "senderStopped": True, "evidenceRef": "e1"}
        with patch.object(client.subprocess, "run") as run:
            for change in ({"senderStopped": 1}, {"resolution": "maybe"}, {"evidenceRef": " "},
                           {"notice": NOTICE}, {"notificationId": ""}, {"batchId": ""}):
                action = {**body, **change}
                intent = {**action, "kind": "notice-reconciliation", "source": "current-user"}
                with self.subTest(change=change), self.assertRaises(client.ClientError) as error:
                    self.bridge.desktop("reconcile-notice", action, intent=intent)
                self.assertEqual("INVALID_INPUT", error.exception.code)
            run.assert_not_called()

    def test_contract_includes_background_recovery_in_all_guides(self):
        base = PLUGIN / "skills/agent-delegation"
        for file in ("SKILL.md", "references/desktop-coordination.md",
                     "references/desktop-coordination.zh-CN.md"):
            content = (base / file).read_text()
            for term in ("bridge_worker_status", "feedback-overdue", "cancelled", "STALE_NOTICE", "reconcile-notice", "senderStopped", "evidenceRef"):
                self.assertIn(term, content, file)

    def test_quiet_routing_is_available_before_the_first_foreground_instruction(self):
        base = PLUGIN / "skills/agent-delegation"
        entry = (base / "SKILL.md").read_text()
        self.assertIn("[Agent Bridge]", entry.split("---", 2)[1])
        for suffix, foreground in (("", "Before claiming"), (".zh-CN", "领取前定位应用")):
            guide = (base / f"references/desktop-coordination{suffix}.md").read_text()
            self.assertIn("quietMode", guide.split(foreground)[0])
            for token in ("bridge_worker_wait", "bridge_worker_report", "bridge_worker_finish", "codex-queue"):
                self.assertIn(token, guide)

if __name__ == "__main__":
    unittest.main()
