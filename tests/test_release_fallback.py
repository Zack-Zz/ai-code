"""A fallback may start a local build, never a publication or a second live writer."""

import base64
import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / ".github/scripts/release_fallback.py"
SPEC = importlib.util.spec_from_file_location("release_fallback", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.repo = "Zack-Zz/codex-plugin-any"
        self.plugin = "codex-plugin-any"
        self.run = dict(id=12, head_sha=self.sha, head_branch="main", event="workflow_dispatch",
                        path=".github/workflows/release.yml", status="completed", conclusion="failure",
                        repository={"full_name": self.repo}, head_repository={"full_name": self.repo},
                        display_title="Release codex-plugin-any / build / hosted", run_attempt=2)
        self.job = dict(id=91, run_attempt=2, name="prepare", steps=[], labels=["macos-26-intel"],
                        runner_name="", runner_id=0, conclusion="cancelled")
        self.annotation = dict(annotation_level="failure", message="The job was not acquired by Runner of type hosted even after multiple attempts")
        self.main = self.sha
        self.existing = []
        self.jobs = [self.job]
        self.earlier_jobs = []
        self.posts = []
        self.workflow = (PATH.parents[1] / "workflows/release.yml").read_bytes()

    def get(self, path):
        if path == "actions/runs/12":
            return self.run
        if path.startswith(f"actions/runs/12/attempts/{self.run['run_attempt']}/jobs?"):
            return {"jobs": self.jobs}
        if path.startswith("actions/runs/12/jobs?filter=all&"):
            return {"jobs": self.earlier_jobs + self.jobs}
        if path.startswith("check-runs/91/annotations?"):
            return [self.annotation]
        if path == "commits/main":
            return {"sha": self.main}
        if path == f"contents/.github/workflows/release.yml?ref={self.sha}":
            return {"encoding": "base64", "content": base64.b64encode(self.workflow).decode()}
        if path.startswith("actions/workflows/release.yml/runs?"):
            return {"workflow_runs": self.existing}
        self.fail("unexpected GET " + path)

    def check(self, dispatch=False):
        def post(payload):
            self.posts.append(payload)
            return {"workflow_run_id": 501}
        return MODULE.fallback(self.repo, 12, self.plugin, self.get, post if dispatch else None)

    def test_legacy_title_or_unsupported_main_requires_manual_review(self):
        self.workflow = b"name: old workflow without local mode\n"
        self.assertEqual(self.check(True)["status"], "manual_review")
        self.workflow = (PATH.parents[1] / "workflows/release.yml").read_bytes()
        self.run["display_title"] = MODULE.LEGACY_TITLE
        self.assertEqual(self.check(True)["status"], "manual_review")
        self.assertEqual(self.posts, [])

    def test_ambiguous_post_is_attempted_only_once(self):
        def lost(payload):
            self.posts.append(payload)
            raise TimeoutError("receipt unavailable")
        result = MODULE.fallback(self.repo, 12, self.plugin, self.get, lost)
        self.assertEqual(result["status"], "dispatch_unconfirmed")
        self.assertEqual(len(self.posts), 1)

    def test_exact_hosted_capacity_failure_only_dispatches_a_sha_bound_build(self):
        self.assertEqual(self.check()["status"], "local_build_available")
        self.assertEqual(self.posts, [])
        self.assertEqual(self.check(True)["run_id"], 501)
        self.assertEqual(self.posts, [{"ref": "main", "inputs": {"plugin": self.plugin, "operation": "build",
                          "runner_mode": "local", "expected_sha": self.sha}}])

    def test_queue_approval_and_started_test_failures_do_not_switch(self):
        for status in ("queued", "waiting", "in_progress"):
            self.run["status"] = status
            self.assertEqual(self.check(True)["status"], "wait_for_run")
        self.run["status"] = "completed"
        self.jobs.append(dict(self.job, id=92, name="test", conclusion="failure", steps=[
            {"name": "Run native tests", "conclusion": "failure"}]))
        self.assertEqual(self.check(True)["status"], "diagnose_failure")
        self.assertEqual(self.posts, [])

    def test_incidental_capacity_notice_and_missing_annotation_are_insufficient(self):
        self.annotation.update(annotation_level="notice", message="Due to capacity constraints, jobs may queue.")
        self.assertEqual(self.check(True)["status"], "diagnose_failure")
        self.annotation.update(annotation_level="failure", message="Process completed with exit code 1.")
        self.assertEqual(self.check(True)["status"], "diagnose_failure")
        self.assertEqual(self.posts, [])

    def test_changed_main_and_unrelated_or_already_local_run_do_not_dispatch(self):
        self.main = "b" * 40
        self.assertEqual(self.check(True)["status"], "source_changed")
        self.main = self.sha
        for update in ({"head_branch": "feature"}, {"path": ".github/workflows/ci.yml"},
                       {"display_title": "Release another / build / hosted"},
                       {"display_title": "Release codex-plugin-any / publish / local"},
                       {"event": "pull_request"}, {"head_repository": {"full_name": "elsewhere/fork"}}):
            with self.subTest(update=update):
                original = self.run.copy()
                self.run.update(update)
                self.assertEqual(self.check(True)["status"], "not_hosted_release")
                self.run = original
        self.assertEqual(self.posts, [])

    def test_existing_local_build_is_reused_and_publication_is_reconciled(self):
        self.existing = [dict(self.run, id=19, status="in_progress", conclusion=None,
                              display_title="Release codex-plugin-any / build / local")]
        self.assertEqual(self.check(True)["run_id"], 19)
        self.assertEqual(self.posts, [])
        self.existing[0].update(status="completed", conclusion="failure")
        self.assertEqual(self.check(True)["status"], "inspect_local_failure")
        self.assertEqual(self.posts, [])
        self.jobs.append(dict(self.job, name="publish", conclusion="success"))
        self.assertEqual(self.check(True)["status"], "check_publication")
        self.assertEqual(self.posts, [])

    def test_rerun_with_capacity_failure_reconciles_writes_from_a_previous_attempt(self):
        for title in (MODULE.LEGACY_TITLE, "Release codex-plugin-any / publish / hosted"):
            self.run["display_title"] = title
            for name, conclusion in (("publish", "success"), ("publish", "failure"),
                                     ("sync-marketplace / deploy", "cancelled")):
                with self.subTest(title=title, job=name, conclusion=conclusion):
                    self.earlier_jobs = [dict(self.job, run_attempt=1, name=name, conclusion=conclusion,
                        steps=[{"name": "Write release or market", "conclusion": "success"}])]
                    self.assertEqual(self.check(True)["status"], "check_publication")
                    self.assertEqual(self.posts, [])

    def test_rerun_keeps_prior_failed_checks_visible_until_the_job_passes(self):
        self.earlier_jobs = [dict(self.job, run_attempt=1, name="prepare", conclusion="failure",
            steps=[{"name": "Test frozen source", "conclusion": "failure"}]),
            dict(self.job, run_attempt=1, name="publish", conclusion="skipped")]
        self.assertEqual(self.check(True)["status"], "diagnose_failure")
        self.assertEqual(self.posts, [])
        self.earlier_jobs.append(dict(self.job, run_attempt=2, name="prepare", conclusion="success"))
        self.run["run_attempt"] = self.job["run_attempt"] = 3
        self.assertEqual(self.check()["status"], "local_build_available")
