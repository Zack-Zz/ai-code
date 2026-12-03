"""Check each plugin's version before freezing new release source."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tests.tooling.test_release import release_plugin
from tests.tooling.test_registry import write_json

ROOT = Path(__file__).resolve().parents[1]
MODULE = importlib.util.spec_from_file_location("version_gate_prepare", ROOT / ".github/scripts/prepare_release.py")
manager = importlib.util.module_from_spec(MODULE)
MODULE.loader.exec_module(manager)


class PrepareReleaseVersionGateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "repo"
        self.plugin = release_plugin(self.root)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")
        self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True, stderr=subprocess.DEVNULL).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-m", "fixture")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def version(self, value):
        path = self.plugin / "product.json"
        write_json(path, dict(json.loads(path.read_text()), version=value))
        self.commit()

    def freeze(self):
        return manager.freeze_current(self.root, "ai-one", self.git("rev-parse", "HEAD"))

    def status(self, changed=False):
        return {"baseline_version": "1.0.0", "baseline_revision": "a" * 40, "changed": changed}

    def test_new_version_without_plugin_changes_fails_before_creating_tag(self):
        self.version("1.0.1")
        before = self.git("rev-parse", "HEAD")
        with mock.patch.object(manager, "plugin_change_status", return_value=self.status()) as check:
            with self.assertRaisesRegex(ValueError, "ai-one.*unchanged.*1.0.0"):
                self.freeze()
        self.assertEqual(check.call_args.args[1].product_id, "ai-one")
        self.assertEqual(self.git("tag"), "")
        self.assertEqual(self.git("rev-parse", "HEAD"), before)

    def test_rename_at_predecessor_version_requests_a_new_version(self):
        status = dict(self.status(True), baseline_product_id="previous-name")
        with mock.patch.object(manager, "plugin_change_status", return_value=status):
            with self.assertRaisesRegex(ValueError, "previous-name.*newer version"):
                self.freeze()
        self.assertEqual(self.git("tag"), "")

    def test_changed_plugin_and_first_release_can_freeze_a_new_version(self):
        self.version("1.0.1")
        for status in (self.status(changed=True), None):
            with self.subTest(status=status):
                with mock.patch.object(manager, "plugin_change_status", return_value=status):
                    self.assertEqual(self.freeze()["version"], "1.0.1")
                self.git("tag", "-d", "ai-one/v1.0.1")

    def test_unreadable_baseline_fails_before_creating_tag(self):
        with mock.patch.object(manager, "plugin_change_status", side_effect=manager.io.DataError("invalid baseline")):
            with self.assertRaisesRegex(manager.io.DataError, "invalid baseline"):
                self.freeze()
        self.assertEqual(self.git("tag"), "")

    def test_identical_frozen_retry_keeps_original_revision_without_reading_new_baselines(self):
        original = self.git("rev-parse", "HEAD")
        self.git("tag", "ai-one/v1.0.0")
        (self.root / "unrelated.txt").write_text("Unrelated repository maintenance")
        self.commit()
        with mock.patch.object(manager, "plugin_change_status", side_effect=AssertionError("must reuse frozen version")):
            self.assertEqual(self.freeze()["revision"], original)
        self.assertEqual(self.git("rev-parse", "HEAD"), original)

    def test_version_only_cli_never_creates_a_tag_or_changes_head(self):
        self.version("1.0.1")
        before = self.git("rev-parse", "HEAD")
        args = ["prepare_release.py", "--root", str(self.root), "--plugin", "ai-one",
                "--check-version-only", "--revision", before]
        outputs = self.root.parent / "outputs"
        outputs.write_text("existing=value\n")
        with mock.patch.object(sys, "argv", args), mock.patch.object(manager, "plugin_change_status", return_value=self.status(True)), \
                mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(outputs)}):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(manager.main(), 0)
        self.assertEqual(json.loads(output.getvalue())["tag"], "ai-one/v1.0.1")
        self.assertEqual(self.git("tag"), "")
        self.assertEqual(self.git("rev-parse", "HEAD"), before)
        self.assertEqual(outputs.read_text(), "existing=value\n")

    def test_version_only_cli_rejects_unchanged_plugin_before_old_packager_runs(self):
        self.version("1.0.1")
        args = ["prepare_release.py", "--root", str(self.root), "--plugin", "ai-one",
                "--check-version-only", "--revision", self.git("rev-parse", "HEAD")]
        with mock.patch.object(sys, "argv", args), mock.patch.object(manager, "plugin_change_status", return_value=self.status()):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(manager.main(), 1)
        self.assertIn("unchanged", json.loads(output.getvalue())["error"])
        self.assertEqual(self.git("tag"), "")

    def test_version_only_retry_checks_frozen_bytes_but_does_not_checkout(self):
        original = self.git("rev-parse", "HEAD")
        self.git("tag", "ai-one/v1.0.0")
        (self.root / "unrelated.txt").write_text("Unrelated repository maintenance")
        self.commit()
        dispatched = self.git("rev-parse", "HEAD")
        with mock.patch.object(manager, "plugin_change_status", side_effect=AssertionError("must reuse frozen version")):
            result = manager.freeze_current(self.root, "ai-one", dispatched, check_version_only=True)
        self.assertEqual(result["revision"], original)
        self.assertEqual(self.git("rev-parse", "HEAD"), dispatched)
        (self.plugin / "release/NOTES.md").write_text("Changed public release notes")
        self.commit()
        with self.assertRaisesRegex((ValueError, manager.io.ToolError), "version|bytes differ"):
            manager.freeze_current(self.root, "ai-one", self.git("rev-parse", "HEAD"), check_version_only=True)

    def test_real_frozen_baseline_rejects_version_only_change(self):
        self.git("tag", "ai-one/v1.0.0")
        self.version("1.0.1")
        with self.assertRaisesRegex(ValueError, "ai-one.*unchanged.*1.0.0"):
            self.freeze()
        self.assertEqual(self.git("tag"), "ai-one/v1.0.0")

    def test_real_frozen_baseline_accepts_changed_plugin_content(self):
        self.git("tag", "ai-one/v1.0.0")
        (self.plugin / "README.md").write_text("Plugin now provides a new capability\n")
        self.version("1.0.1")
        self.assertEqual(self.freeze()["tag"], "ai-one/v1.0.1")

    def test_known_version_with_missing_tag_requires_restoring_original_tag(self):
        original = self.git("rev-parse", "HEAD")
        write_json(self.root / "published/index.json", {"schema_version": 3, "retired": {}, "plugins": {
            "ai-one": {"version": "1.0.0", "source_revision": original}}})
        self.commit()
        dispatched = self.git("rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "restore.*tag|tag.*restore"):
            self.freeze()
        self.assertEqual(self.git("tag"), "")
        self.assertEqual(self.git("rev-parse", "HEAD"), dispatched)

    def test_changed_plugin_cannot_create_a_tag_older_than_its_baseline(self):
        self.version("0.9.9")
        with mock.patch.object(manager, "plugin_change_status", return_value=self.status(True)):
            with self.assertRaisesRegex(ValueError, "older|downgrade|lower"):
                self.freeze()
        self.assertEqual(self.git("tag"), "")


if __name__ == "__main__":
    unittest.main()
