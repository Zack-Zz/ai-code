"""Local release routing must cover every job without weakening main-only writes."""

from pathlib import Path
import os
import re
import subprocess
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
LOCAL = '["self-hosted","macOS","ai-code-release-local"]'


class LocalRunnerWorkflowTests(unittest.TestCase):
    def test_release_queues_all_pending_runs_for_the_same_plugin(self):
        text = (ROOT / '.github/workflows/release.yml').read_text()
        concurrency = text.split('\nconcurrency:\n', 1)[1].split('\njobs:', 1)[0]
        self.assertIn('group: plugin-release-${{ github.repository }}-${{ inputs.plugin }}', concurrency)
        self.assertIn('cancel-in-progress: false', concurrency)
        self.assertIn('queue: max', concurrency)

    def test_release_run_name_can_be_matched_without_a_fallback_identifier(self):
        text = (ROOT / '.github/workflows/release.yml').read_text()
        self.assertIn("run-name: Release ${{ inputs.plugin }} / ${{ inputs.operation }} / ${{ inputs.runner_mode || 'hosted' }}", text)

    def test_expected_sha_is_optional_and_checked_before_checkout(self):
        text = (ROOT / '.github/workflows/release.yml').read_text()
        self.assertIn('      expected_sha:\n', text)
        expected = text.split('      expected_sha:\n', 1)[1].split('\n\n', 1)[0]
        for field in ('required: false', "default: ''", 'type: string'):
            self.assertIn(field, expected)
        prepare = text.split('  prepare:\n', 1)[1].split('\n  publish:', 1)[0]
        first = prepare.split('    steps:\n', 1)[1].split('      - uses:', 1)[0]
        self.assertTrue(first.startswith('      - name: Verify expected source commit\n'))
        self.assertIn('EXPECTED_SHA: ${{ inputs.expected_sha }}', first)
        self.assertIn('ACTUAL_SHA: ${{ github.sha }}', first)
        body = textwrap.dedent(first.split('        run: |\n', 1)[1])
        for expected_sha, status in (('', 0), ('a' * 40, 0), ('b' * 40, 1)):
            with self.subTest(expected_sha=expected_sha):
                result = subprocess.run(['bash', '-e', '-c', body], capture_output=True, text=True,
                    env=dict(os.environ, EXPECTED_SHA=expected_sha, ACTUAL_SHA='a' * 40))
                self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                if status:
                    self.assertIn('::error::expected_sha does not match', result.stdout)

    def test_dispatch_mode_is_optional_and_defaults_to_hosted(self):
        for name in ('release.yml', 'register-external-release.yml'):
            with self.subTest(workflow=name):
                text = (ROOT / '.github/workflows' / name).read_text()
                self.assertIn('      runner_mode:\n', text)
                mode = text.split('      runner_mode:\n', 1)[1].split('\n\n', 1)[0]
                self.assertIn('required: false', mode)
                self.assertIn('default: hosted', mode)
                self.assertIn('type: choice', mode)
                self.assertIn('options: [hosted, local]', mode)

    def test_every_executing_job_routes_local_and_retains_main_guard(self):
        for name, expected_jobs in (
                ('release.yml', ['prepare', 'publish', 'sync-marketplace']),
                ('marketplace.yml', ['plan', 'deploy']),
                ('register-external-release.yml', ['plan', 'deploy'])):
            text = (ROOT / '.github/workflows' / name).read_text()
            jobs = dict(re.findall(r'^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)',
                                   text.split('\njobs:\n', 1)[1], re.M | re.S))
            self.assertEqual(list(jobs), expected_jobs)
            for job, body in jobs.items():
                with self.subTest(workflow=name, job=job):
                    self.assertIn("github.ref == 'refs/heads/main'", body.split('    steps:', 1)[0])
                    if job == 'sync-marketplace':
                        self.assertIn('runner_mode: ${{ inputs.runner_mode }}', body)
                    else:
                        selector = "runs-on: ${{ fromJSON(inputs.runner_mode == 'local' && '" + LOCAL + "' || '[\"macos-latest\"]') }}"
                        self.assertIn(selector, body)

    def test_reusable_marketplace_accepts_omitted_runner_mode(self):
        text = (ROOT / '.github/workflows/marketplace.yml').read_text()
        self.assertIn('      runner_mode:\n', text)
        mode = text.split('      runner_mode:\n', 1)[1].split('\n\n', 1)[0]
        self.assertIn('type: string', mode)
        self.assertIn('required: false', mode)
        self.assertIn('default: hosted', mode)
