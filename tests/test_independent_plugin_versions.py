"""A plugin version belongs to one product and its shipped content."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.test_release_preparation import BODY
from tests.tooling.test_registry import TOOL, add_plugin, write_json
from tests.tooling.test_release import release_plugin
from plugin_tools.distribution import MARKETPLACE, TRANSPORTS


class IndependentVersionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "repo"
        self.plugin = release_plugin(self.root)
        (self.plugin / "release/NOTES.md").write_text("# History\n\n## 1.0.0\n\nFirst delivery.\n")
        self.other = add_plugin(self.root, "ai-two", version="9.0.0")
        write_json(self.root / "catalog.json", {"schema_version": 1, "plugins": [
            {"path": "plugins/ai-one"}, {"path": "plugins/ai-two"}]})
        self.notes = self.root.parent / "notes.md"
        self.notes.write_text(BODY)
        self.git("init", "-q", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-qm", "initial plugins")
        self.git("tag", "ai-two/v9.0.0")

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                                        *args], cwd=self.root, text=True).strip()

    def tool(self, command, *args):
        return subprocess.run([sys.executable, str(TOOL), "release", command, "--plugin", "ai-one",
                               "--root", str(self.root), *args], text=True, capture_output=True)

    def test_other_product_and_maintenance_changes_do_not_bump_or_write_notes(self):
        self.git("tag", "ai-one/v1.0.0")
        (self.other / "README.md").write_text("Changes to a different plugin")
        (self.plugin / "release/NOTES.md").write_text("# Release history\n\nDraft notes change")
        (self.root / "maintenance.txt").write_text("CI-only change")
        before = {p: p.read_bytes() for p in [self.plugin / "product.json", self.plugin / "release/NOTES.md",
                                               self.other / "product.json"]}
        result = self.tool("prepare-version", "--version", "1.0.1", "--notes-file", str(self.notes), "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "unchanged")
        self.assertEqual(report["version"], "1.0.0")
        self.assertEqual(report["changes"], [])
        self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_first_release_then_real_public_readme_change_and_candidate_reuse(self):
        result = self.tool("version-status")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "first_release")
        self.git("tag", "ai-one/v1.0.0")
        (self.plugin / "release/README_CN.md").write_text("公开安装说明已更新")
        result = self.tool("prepare-version", "--notes-file", str(self.notes), "--apply")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["version"], "1.0.1")
        report = self.tool("version-status")
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(json.loads(report.stdout)["suggested_version"], "1.0.1")
        repeated = self.tool("prepare-version", "--notes-file", str(self.notes), "--apply")
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual(json.loads(repeated.stdout)["changes"], [])
        updated = "### English\n\nUpdated installation instructions.\n\n### 中文\n\n更新安装说明。\n"
        self.notes.write_text(updated)
        revised = self.tool("prepare-version", "--notes-file", str(self.notes), "--apply")
        self.assertEqual(revised.returncode, 0, revised.stderr)
        self.assertEqual(json.loads(revised.stdout)["version"], "1.0.1")
        history = (self.plugin / "release/NOTES.md").read_text()
        self.assertEqual(history.count("## 1.0.1"), 1)
        self.assertIn(updated, history)
        self.assertIn("## 1.0.0", history)
        self.assertEqual(json.loads((self.other / "product.json").read_bytes())["version"], "9.0.0")

    def test_metadata_only_bump_is_visible_as_unchanged(self):
        self.git("tag", "ai-one/v1.0.0")
        manifest = json.loads((self.plugin / "product.json").read_bytes())
        write_json(self.plugin / "product.json", dict(manifest, version="1.0.1"))
        result = self.tool("version-status")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "unchanged")
        self.assertEqual(report["baseline_version"], "1.0.0")
        self.assertEqual(report["suggested_version"], "1.0.0")

    def test_market_pointer_covers_a_missing_tag_and_invalid_pointers_report_an_error(self):
        revision = self.git("rev-parse", "HEAD")
        index = self.root / "published/index.json"
        for entry in ({"version": "1.0.0", "source_revision": revision}, {"version": "1.0.0"}):
            write_json(index, {"plugins": {"ai-one": entry}})
            result = self.tool("version-status")
            if "source_revision" in entry:
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["status"], "unchanged")
            else:
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stderr)
        write_json(index, {"plugins": ["ai-one"]})
        result = self.tool("version-status")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)

    def test_release_status_reports_invalid_release_readme_mapping(self):
        self.git("tag", "ai-one/v1.0.0")
        config = json.loads((self.plugin / "release.json").read_bytes())
        write_json(self.plugin / "release.json", dict(config, readmes=[]))
        result = self.tool("version-status")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)

    def test_export_without_git_history_cannot_claim_a_first_release_or_pick_a_version(self):
        (self.root / ".git").rename(self.root.parent / "git-history")
        for operation in (("version-status",), ("prepare-version", "--notes-file", str(self.notes), "--apply")):
            result = self.tool(*operation)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Git", result.stderr)

    def test_configured_product_rename_inherits_only_its_predecessors_release(self):
        self.git("tag", "ai-one/v1.0.0")
        manifest_path = self.plugin / "product.json"
        manifest = json.loads(manifest_path.read_bytes())
        write_json(manifest_path, dict(manifest, product_id="renamed"))
        write_json(self.root / "distribution.json", {"schema_version": 5, "source_branch": "main",
            "marketplace": MARKETPLACE, "transports": TRANSPORTS, "external_sources": {},
            "identity_replacements": {"ai-one": "renamed"}})
        result = subprocess.run([sys.executable, str(TOOL), "release", "version-status", "--plugin", "renamed",
                                 "--root", str(self.root)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], report["suggested_version"]), ("changed", "1.0.1"))
