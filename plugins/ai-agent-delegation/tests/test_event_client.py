"""Event waits and local planning never execute an agent."""
import contextlib
import io
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("event_client", Path(__file__).resolve().parents[1] / "scripts/bridge_client.py")
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)

class EventClientTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.roots = []
        for index in range(4):
            root = Path(temporary.name) / str(index)
            root.mkdir()
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            self.roots.append(str(root))

    def plan(self):
        return {"scopeReference": "user:1", "delegationRequested": True, "resourcesAvailable": True,
                "tasks": [{"id": "api", "workspace": self.roots[0], "engine": "zcode", "independentAcceptance": True, "writeAuthorized": True, "estimatedMinutes": 24},
                          {"id": "ui", "workspace": self.roots[1], "engine": "antigravity", "independentAcceptance": True, "writeAuthorized": True, "estimatedMinutes": 18}],
                "coordinationMinutes": 4, "extraReworkMinutes": 3}

    def test_same_checkout_subdirectories_are_serial_with_no_reported_savings(self):
        plan = self.plan()
        for index, task in enumerate(plan["tasks"]):
            child = Path(self.roots[0]) / str(index)
            child.mkdir()
            task["workspace"] = str(child)
        result = client.assess_plan(plan)
        self.assertEqual("serial", result["mode"])
        self.assertEqual(0, result["estimatedSavedMinutes"])

    def test_same_engine_serializes_and_third_task_uses_existing_lane(self):
        plan = self.plan()
        plan["tasks"][1]["engine"] = "zcode"
        self.assertEqual("serial", client.assess_plan(plan)["mode"])
        plan["tasks"][1]["engine"] = "antigravity"
        plan["tasks"].append({**plan["tasks"][0], "id": "extra", "workspace": self.roots[2], "estimatedMinutes": 12})
        result = client.assess_plan(plan)
        self.assertEqual(43, result["estimatedScheduledMinutes"])
        self.assertEqual(11, result["estimatedSavedMinutes"])

    def test_missing_engine_has_only_two_execution_lanes(self):
        plan = self.plan()
        for task in plan["tasks"]:
            del task["engine"]
        plan["tasks"] += [{**plan["tasks"][0], "id": "extra"+str(i), "workspace": self.roots[i+2], "estimatedMinutes": 24} for i in range(2)]
        result = client.assess_plan(plan)
        self.assertGreaterEqual(result["estimatedScheduledMinutes"], 48)

    def test_bad_dependencies_and_unrecognized_engine_rejected(self):
        for dependencies in (["missing"], ["api"], "ui"):
            plan = self.plan()
            plan["tasks"][0]["dependsOn"] = dependencies
            with self.assertRaises(client.ClientError):
                client.assess_plan(plan)
        plan = self.plan()
        plan["tasks"][0]["dependsOn"] = ["ui"]
        plan["tasks"][1]["dependsOn"] = ["api"]
        with self.assertRaises(client.ClientError):
            client.assess_plan(plan)
        plan = self.plan()
        plan["tasks"][0]["engine"] = "other"
        with self.assertRaises(client.ClientError):
            client.assess_plan(plan)

    def test_non_repository_is_not_a_registered_checkout(self):
        plan = self.plan()
        plan["tasks"][0]["workspace"] += "/missing"
        with self.assertRaises(client.ClientError):
            client.assess_plan(plan)

    def test_dependency_join_preserves_independent_parallel_work(self):
        plan = self.plan()
        plan["tasks"].append({**plan["tasks"][0], "id": "integration", "workspace": self.roots[2],
                              "dependsOn": ["api", "ui"], "estimatedMinutes": 6})
        result = client.assess_plan(plan)
        self.assertEqual("parallel", result["mode"])
        self.assertEqual(37, result["estimatedScheduledMinutes"])
        timeline = {item["id"]: item for item in result["schedule"]}
        self.assertEqual(0, timeline["ui"]["startMinute"])
        self.assertEqual(24, timeline["integration"]["startMinute"])
        self.assertEqual(["api", "ui"], timeline["integration"]["afterAcceptanceOf"])

    def test_shared_checkout_only_serializes_its_own_tasks(self):
        plan = self.plan()
        plan["tasks"].append({**plan["tasks"][0], "id": "followup", "estimatedMinutes": 12})
        result = client.assess_plan(plan)
        self.assertEqual("parallel", result["mode"])
        self.assertEqual(43, result["estimatedScheduledMinutes"])
        timeline = {item["id"]: item for item in result["schedule"]}
        self.assertGreaterEqual(timeline["followup"]["startMinute"], timeline["api"]["endMinute"])

    def test_dependency_order_is_not_input_order_and_keeps_explicit_targets(self):
        plan = self.plan()
        integration = {**plan["tasks"][0], "id": "integration", "workspace": self.roots[2],
                       "dependsOn": ["api", "ui"], "estimatedMinutes": 6}
        plan["tasks"].insert(0, integration)
        result = client.assess_plan(plan)
        timeline = {item["id"]: item for item in result["schedule"]}
        self.assertEqual(24, timeline["integration"]["startMinute"])
        self.assertEqual("zcode", timeline["integration"]["engine"])
        self.assertEqual("antigravity", timeline["ui"]["engine"])

    def test_serial_resource_policy_respects_dependency_order(self):
        plan = self.plan()
        plan["resourcesAvailable"] = False
        plan["tasks"].reverse()
        plan["tasks"][0]["dependsOn"] = ["api"]
        result = client.assess_plan(plan)
        self.assertEqual("serial", result["mode"])
        self.assertEqual(["api", "ui"], [item["id"] for item in result["schedule"]])
        self.assertEqual(24, result["schedule"][1]["startMinute"])
        self.assertEqual(0, result["estimatedSavedMinutes"])

    def test_steps_without_independent_acceptance_are_merged(self):
        plan = self.plan()
        plan["tasks"][1]["independentAcceptance"] = False
        result = client.assess_plan(plan)
        self.assertEqual("merge", result["mode"])
        self.assertEqual([], result["schedule"])
        self.assertIn("executor", result["taskPolicy"])

    def test_input_decisions_and_dependencies_are_unambiguous(self):
        for field in ("resourcesAvailable", "delegationRequested"):
            plan = self.plan()
            plan[field] = "true"
            with self.assertRaises(client.ClientError):
                client.assess_plan(plan)
        plan = self.plan()
        plan["tasks"][1]["dependsOn"] = ["api", "api"]
        with self.assertRaises(client.ClientError):
            client.assess_plan(plan)

    def test_wait_combines_empty_replies_without_model_progress(self):
        bridge = client.BridgeClient()
        batch = {"groupId": "g", "batch": {"batchId": "b", "events": [{"slot": "api", "kind": "stopped", "at": "now"}]}}
        with patch.object(bridge, "desktop", side_effect=[{"data": {"groupId": "g", "batch": None}}, {"data": batch}]) as call:
            with patch.object(client.time, "monotonic", side_effect=[0, 0, 45, 45, 45]), patch.object(client.time, "sleep"):
                result = bridge.wait_decision({"groupId": "g"}, timeout_ms=60000)
        self.assertEqual(batch, result["data"])
        self.assertEqual(45000, call.call_args_list[0].args[1]["waitMs"])
        self.assertEqual(15000, call.call_args_list[1].args[1]["waitMs"])

    def test_malformed_batch_is_not_a_completed_task(self):
        bridge = client.BridgeClient()
        with patch.object(bridge, "desktop", return_value={"data": {"groupId": "g", "batch": {"batchId": "b", "events": "wrong"}}}):
            with self.assertRaises(client.ClientError):
                bridge.wait_decision({"groupId": "g"}, timeout_ms=100)

    def test_missing_batch_is_a_protocol_error(self):
        bridge = client.BridgeClient()
        with patch.object(bridge, "desktop", return_value={"data": {"groupId": "g"}}):
            with self.assertRaises(client.ClientError):
                bridge.wait_decision({"groupId": "g"}, timeout_ms=1)

    def test_parallel_only_when_independent_and_worthwhile(self):
        plan = self.plan()
        self.assertEqual("parallel", client.assess_plan(plan)["mode"])
        plan["tasks"][1]["workspace"] = plan["tasks"][0]["workspace"]
        self.assertEqual("serial", client.assess_plan(plan)["mode"])
        plan["tasks"][1]["workspace"] = self.roots[1]
        plan["tasks"][1]["estimatedMinutes"] = 3
        self.assertEqual("serial", client.assess_plan(plan)["mode"])
        plan["delegationRequested"] = False
        self.assertEqual("local", client.assess_plan(plan)["mode"])

    def test_ack_preserves_identity_and_stable_request_id(self):
        reply = {"apiVersion": client.API_VERSION, "operation": "desktop.ack", "requestId": "a1",
                 "data": {"groupId": "g", "accepted": True}}
        payload = {"groupId": "g", "batchId": "b", "requestId": "a1"}
        with patch.object(client.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(reply), "")) as run:
            self.assertEqual(reply, client.BridgeClient(executable="bridge").desktop("ack", payload))
        self.assertEqual(payload, json.loads(run.call_args.kwargs["input"]))

    def test_finish_decision_forwards_exact_claimed_batch(self):
        payload = {"groupId": "g", "batchId": "stable-batch", "requestId": "finish-1"}
        reply = {"apiVersion": client.API_VERSION, "operation": "desktop.finish-decision",
                 "requestId": "finish-1", "data": {"groupId": "g"}}
        with patch.object(client.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(reply), "")) as run:
            self.assertEqual(reply, client.BridgeClient(executable="bridge").desktop("finish-decision", payload))
        self.assertEqual(payload, json.loads(run.call_args.kwargs["input"]))
        with self.assertRaises(client.ClientError):
            client.BridgeClient().desktop("finish-decision", {"groupId": "g", "batchId": "stable-batch"})

    def test_wait_cli_uses_bounded_wait_path(self):
        expected = {"data": {"groupId": "g", "batch": None}}
        with patch.object(client, "_read_json", return_value={"groupId": "g"}), patch.object(client.BridgeClient, "wait_decision", return_value=expected) as wait:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(0, client.main(["desktop", "wait-decision", "--spec-file", "-", "--timeout-ms", "100"]))
        self.assertEqual(expected, json.loads(output.getvalue()))
        wait.assert_called_once_with({"groupId": "g"}, timeout_ms=100)

    def test_completed_group_does_not_start_another_wait(self):
        finished = {"data": {"groupId": "g", "batch": None, "complete": True}}
        bridge = client.BridgeClient(executable="bridge")
        with patch.object(bridge, "desktop", side_effect=[finished, AssertionError("unexpected wait")]) as request:
            self.assertEqual(bridge.wait_decision({"groupId": "g"}, timeout_ms=5000), finished)
            request.assert_called_once()

    def test_planning_rejects_unbounded_or_invalid_numbers(self):
        for bad in ({}, {"tasks": []}, {"tasks": [{"estimatedMinutes": float("nan")}]}):
            with self.assertRaises(client.ClientError):
                client.assess_plan(bad)

if __name__ == "__main__":
    unittest.main()
