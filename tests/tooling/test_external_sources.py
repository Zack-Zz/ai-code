"""Cross-repository ownership and immutable external release bindings."""

import copy
import unittest
from plugin_tools import distribution, io

REVISION = 'f9cd27be07a28e21c969625d9529c5e25202f23f'


def config():
    return {'schema_version': 5, 'source_branch': 'main', 'marketplace': distribution.MARKETPLACE,
            'transports': distribution.TRANSPORTS, 'identity_replacements': {},
            'external_sources': {'codex-plugin-any': {
                'repository': 'https://github.com/Zack-Zz/codex-plugin-any',
                'path': 'plugins/codex', 'hosts': ['claude', 'zcode', 'antigravity'],
                'toolchain_revisions': [REVISION]}}}


class ExternalConfigTests(unittest.TestCase):
    def test_external_config_binds_source_path_hosts_and_trusted_toolchain(self):
        value = config()
        self.assertEqual(distribution.validate_config(value), value)

    def test_external_registration_rejects_unsafe_and_ambiguous_ownership(self):
        for changes in ({'path': '../plugins/codex'}, {'repository': 'https://evil.invalid/repo'},
                        {'hosts': ['unknown']}, {'toolchain_revisions': ['main']},
                        {'toolchain_revisions': [REVISION, REVISION]}):
            value = config()
            value['external_sources']['codex-plugin-any'].update(changes)
            with self.subTest(changes=changes), self.assertRaises(io.DataError):
                distribution.validate_config(value)
        value = config()
        value['identity_replacements'] = {'codex-plugin-any': 'replacement'}
        with self.assertRaises(io.DataError):
            distribution.validate_config(value)

class ExternalPlanningTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        from tests.tooling.test_distribution import HostedMarketTests
        from tests.tooling.test_registry import add_plugin, write_json
        self.case = HostedMarketTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.root = self.case.root
        self.control = Path(tempfile.mkdtemp(dir=self.case.case.base))
        local = add_plugin(self.control, 'central')
        write_json(self.control / 'catalog.json', {'schema_version': 1, 'plugins': [{'path': 'plugins/central'}]})
        product = __import__('json').loads((local / 'product.json').read_text())
        product['repository'] = 'https://github.com/Example/market'
        write_json(local / 'product.json', product)
        value = config()
        value['external_sources'] = {'ai-one': {'repository': 'https://github.com/Example/ai-code',
            'path': 'plugins/ai-one', 'hosts': ['claude', 'codex', 'zcode'], 'toolchain_revisions': [REVISION]}}
        write_json(self.control / 'distribution.json', value)
        # The source product's directory intentionally differs from its product ID.
        (self.root / 'plugins/ai-one').rename(self.root / 'plugins/codex')
        self.case.case.plugin = self.root / 'plugins/codex'
        write_json(self.root / 'catalog.json', {'schema_version': 1, 'plugins': [{'path': 'plugins/codex'}]})
        value['external_sources']['ai-one']['path'] = 'plugins/codex'
        write_json(self.control / 'distribution.json', value)
        # Bind the toolchain lock as an ordinary allowlisted common resource.
        product_path = self.root / 'plugins/codex/product.json'
        product = __import__('json').loads(product_path.read_text())
        product['resources'].append({'source': 'release/toolchain.lock.json', 'target': 'release/toolchain.lock.json', 'include': []})
        write_json(product_path, product)
        write_json(self.root / 'plugins/codex/release/toolchain.lock.json', {'repository': 'Zack-Zz/ai-code', 'revision': REVISION})
        self.case.git('tag', '-d', 'ai-one/v1.0.0')
        self.case.git('add', '-A')
        self.case.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'lock toolchain')
        self.case.git('tag', 'ai-one/v1.0.0')
        # Rebuild fixture without stale evidence claims.
        from tests.tooling.test_distribution import accept_fixture
        from plugin_tools.release import prepare_release
        import shutil
        accept_fixture(self.root, 'ai-one')
        self.case.git('add', '-A')
        self.case.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'refresh fixture evidence')
        self.case.git('tag', '-f', 'ai-one/v1.0.0')
        shutil.rmtree(self.case.case.output)
        report = prepare_release(self.root, self.case.case.spec(), self.case.case.output, mode='stable')
        self.assertTrue(report['ok'], report)
        self.case.release_info = self.case.info(self.case.case.spec(), self.case.case.output)

    def test_external_plan_and_record_keep_market_and_source_identities_separate(self):
        plan = self.case.plan(control_root=self.control, toolchain_root=__import__("pathlib").Path(__file__).resolve().parents[2])
        self.assertEqual(plan['repository'], 'https://github.com/Example/market')
        self.assertEqual(plan['record']['repository'], 'https://github.com/Example/ai-code')
        self.assertEqual(plan['record']['market_repository'], plan['repository'])
        self.assertEqual(plan['record']['toolchain']['revision'], REVISION)
        final = distribution.finalize_files(plan, 'd' * 40)
        distribution._existing(final, 'stable', plan['repository'])
        repeated = self.case.plan(control_root=self.control, market_files=final, toolchain_root=__import__("pathlib").Path(__file__).resolve().parents[2])
        self.assertEqual(repeated['status'], 'already_deployed')
        self.assertEqual(distribution.finalize_files(repeated), final)

    def test_codevow_history_regression_remains_offline_after_external_listing(self):
        from pathlib import Path
        from unittest import mock
        from plugin_tools import markets
        from tests.tooling.test_host_listings import HostListingTests

        root = Path(__file__).resolve().parents[2]
        original_config = distribution.load_config(root)
        registered = distribution.load_config(self.control)['external_sources']
        config = dict(original_config, external_sources=registered)
        with mock.patch.object(distribution, 'load_config', return_value=config):
            plan = self.case.plan(control_root=root, toolchain_root=root,
                market_files=markets.read_public_files(root))
            listed = distribution.finalize_files(plan, 'd' * 40)
            with mock.patch.object(markets, 'read_public_files', return_value=listed):
                # The full production check must still require the other repository.
                with self.assertRaisesRegex(io.DataError, 'missing external source objects'):
                    markets.check_public_markets(root)
                # npm test also runs this historical branding regression in release.yml.
                HostListingTests().test_previously_published_codevow_still_checks_from_its_frozen_source()

    def test_staged_recovery_uses_independent_source_history_and_preserves_old_listing(self):
        import subprocess
        from pathlib import Path
        from plugin_tools.markets import verify_staged_sources, verify_public_sources
        from tests.tooling.test_registry import write_json
        def git(*args):
            return subprocess.check_output(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', *args], cwd=self.control, stderr=subprocess.DEVNULL).decode().strip()
        git('init', '-q', '-b', 'main')
        git('add', '.')
        git('commit', '-qm', 'independent central history')
        base = git('rev-parse', 'HEAD')
        # Read the frozen verifier objects without joining the repositories' histories.
        git('fetch', '-q', str(Path(__file__).resolve().parents[2]), REVISION)
        self.case.git('update-ref', 'refs/remotes/origin/main', self.case.git('rev-parse', 'HEAD'))
        plan = self.case.plan(control_root=self.control, base_commit=base)
        staged = distribution.stage_files(plan)
        self.assertNotIn('.claude-plugin/marketplace.json', staged)
        for name, raw in staged.items():
            target = self.control / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        git('add', '.')
        git('commit', '-qm', 'D only')
        d = git('rev-parse', 'HEAD')
        sources = {'https://github.com/Example/ai-code': self.root}
        pending = verify_staged_sources(self.control, staged, source_roots=sources)
        self.assertEqual(pending[0]['version'], '1.0.0')
        resumed = self.case.plan(control_root=self.control, market_files=staged, base_commit=d)
        self.assertEqual(distribution.stage_files(resumed), {})
        final = distribution.finalize_files(resumed, d)
        records = {name: __import__('json').loads(raw) for name, raw in final.items() if name.startswith('published/releases/')}
        verify_public_sources(self.control, records, final, source_roots=sources)
        # Corruption cannot be accepted by recomputing public ownership hashes.
        broken = dict(staged)
        receipt_name = 'published/staged/ai-one/1.0.0.json'
        receipt = __import__('json').loads(broken[receipt_name])
        receipt['plan_hash'] = 'f' * 64
        broken[receipt_name] = io.dump_json(receipt)
        with self.assertRaisesRegex(io.DataError, 'reviewed original plan'):
            verify_staged_sources(self.control, broken, source_roots=sources)

    def test_registered_owner_host_and_toolchain_changes_are_rejected(self):
        import json
        path = self.control / 'distribution.json'
        original = json.loads(path.read_text())
        for changes in ({'repository': 'https://github.com/Example/other'}, {'path': 'plugins/other'},
                        {'hosts': ['claude']}, {'toolchain_revisions': ['a' * 40]}):
            value = copy.deepcopy(original)
            value['external_sources']['ai-one'].update(changes)
            path.write_bytes(io.dump_json(value))
            with self.subTest(changes=changes), self.assertRaisesRegex(io.DataError, 'external'):
                self.case.plan(control_root=self.control)
        path.write_bytes(io.dump_json(original))
        with self.assertRaisesRegex(io.DataError, 'missing external source objects'):
            from plugin_tools.markets import verify_public_sources
            plan = self.case.plan(control_root=self.control, toolchain_root=__import__('pathlib').Path(__file__).resolve().parents[2])
            final = distribution.finalize_files(plan, 'd' * 40)
            records = {name: json.loads(raw) for name, raw in final.items() if name.startswith('published/releases/')}
            verify_public_sources(self.control, records, final)

    def test_same_version_changed_release_identity_is_rejected(self):
        from pathlib import Path
        tool = Path(__file__).resolve().parents[2]
        plan = self.case.plan(control_root=self.control, toolchain_root=tool)
        final = distribution.finalize_files(plan, 'd' * 40)
        info = copy.deepcopy(self.case.release_info)
        info['id'] += 1
        with self.assertRaisesRegex(io.DataError, 'same-version'):
            distribution.plan_distribution(self.root, self.case.case.spec(), self.case.case.output,
                info, 'stable', market_files=final, base_commit='b' * 40,
                control_root=self.control, toolchain_root=tool)

    def test_cross_repository_deploy_recovery_repeat_upgrade_and_old_notification(self):
        import json
        from pathlib import Path
        import subprocess
        import tempfile
        from tests.test_marketplace_deploy import implementation
        from plugin_tools.markets import _public_files_at
        from plugin_tools.release.integrity import read_tree
        from plugin_tools.release.layout import zip_bytes
        from plugin_tools.external import run_toolchain
        from tests.tooling.test_distribution import accept_fixture
        from tests.tooling.test_registry import write_json
        module = implementation()
        def central_git(*args):
            return subprocess.check_output(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', *args], cwd=self.control, stderr=subprocess.DEVNULL).decode().strip()
        central_git('init', '-q', '-b', 'main')
        central_git('add', '.')
        central_git('commit', '-qm', 'independent market source')
        central_git('fetch', '-q', str(Path(__file__).resolve().parents[2]), REVISION)
        central_git('update-ref', 'refs/remotes/origin/main', central_git('rev-parse', 'HEAD'))
        self.case.git('update-ref', 'refs/remotes/origin/main', self.case.git('rev-parse', 'HEAD'))
        owner = self
        history = {}
        def remember(bundle):
            spec = owner.case.case.spec()
            files = read_tree(bundle)
            prefix = f'{spec.product_id}-{spec.version}-release-bundle'
            archive = zip_bytes(files)
            # The outer bundle is also created by the locked tool.
            lock = json.loads((spec.root / 'release/toolchain.lock.json').read_text())
            if lock['revision'] != REVISION:
                value = run_toolchain(owner.control, lock['revision'],
                    "import json\nfrom pathlib import Path\nfrom plugin_tools.release.layout import zip_bytes\nfrom plugin_tools.release.integrity import read_tree\nfrom plugin_tools.distribution import _encode\nprint(json.dumps(_encode({'bundle': zip_bytes(read_tree(Path(sys.argv[1])))})))", [bundle])
                archive = distribution._decode(value)['bundle']
            payloads = {prefix + '.zip': archive, prefix + '.sha256': f'{io.sha256(archive)}  {prefix}.zip\n'.encode()}
            payloads.update({name: files[name] for name in ('release.json', 'release-notes.md', 'SHA256SUMS')})
            payloads.update({Path(name).name: raw for name, raw in files.items() if name.startswith(('installers/', 'downloads/'))})
            info = owner.case.info(spec, bundle)
            info['id'] = len(history) + 21
            info['assets'] = [dict(id=number, name=name, size=len(raw), browser_download_url=f"https://github.com/Example/ai-code/releases/download/{info['tag_name'].replace('/', '%2F')}/{name}") for number, (name, raw) in enumerate(payloads.items(), 1)]
            history[spec.version] = (owner.case.git('rev-parse', 'HEAD'), info, payloads)
        remember(self.case.case.output)
        class SourceAPI:
            repository = 'Example/ai-code'
            def release(self, tag): return history[tag.split('/v')[1]][1]
            def tag(self, tag): return history[tag.split('/v')[1]][0]
            def download(self, asset, tag): return history[tag.split('/v')[1]][2][asset['name']]
        class MarketAPI:
            repository = 'Example/market'
            writes = 0
            fail_catalog = True
            def market(self, revision):
                sha = central_git('rev-parse', 'HEAD') if revision == 'main' else revision
                return sha, _public_files_at(owner.control, sha)
            def publish(self, branch, expected, files, message, removals=()):
                if self.fail_catalog and message.startswith('Deploy'):
                    raise io.ConflictError('injected failure after D')
                if central_git('rev-parse', 'HEAD') != expected:
                    raise io.ConflictError('stale market base')
                for path in removals:
                    (owner.control / path).unlink()
                for path, raw in files.items():
                    target = owner.control / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(raw)
                central_git('add', '.')
                central_git('commit', '-qm', message)
                self.writes += 1
                sha = central_git('rev-parse', 'HEAD')
                central_git('update-ref', 'refs/remotes/origin/main', sha)
                return sha
        source, market = SourceAPI(), MarketAPI()
        def call(version='1.0.0', **options):
            return module.deploy(self.root, 'ai-one', f'ai-one/v{version}', 'stable', source,
                control_root=self.control, market_api=market, writer=market,
                source_roots={'https://github.com/Example/ai-code': self.root},
                source_apis={'https://github.com/Example/ai-code': source}, **options)
        notice = {'plugin': 'ai-one', 'version': '1.0.0', 'release_id': '21',
                  'source_sha': history['1.0.0'][0], 'bundle_sha256': io.sha256(history['1.0.0'][2]['ai-one-1.0.0-release-bundle.zip'])}
        for field, value in (('release_id', '99'), ('source_sha', 'f' * 40), ('bundle_sha256', 'f' * 64)):
            wrong = dict(notice, **{field: value})
            with self.subTest(notification_field=field), self.assertRaisesRegex(io.DataError, 'notification'):
                call(notification=wrong)
            self.assertEqual(market.writes, 0)
        first = call(notification=notice)
        with self.assertRaises(module.DeploymentFailure):
            call(action='deploy', expected_plan_hash=first['plan_hash'], expected_market_commit=first['base_commit'])
        self.assertEqual(market.writes, 1)
        market.fail_catalog = False
        resumed = call()
        deployed = call(action='deploy', expected_plan_hash=resumed['plan_hash'], expected_market_commit=resumed['base_commit'])
        self.assertEqual(deployed['status'], 'marketplace_deployed')
        self.assertEqual(market.writes, 2)
        repeated = call()
        self.assertEqual(repeated['status'], 'already_deployed')
        # Make a second trusted tool commit that emits different archive bytes.
        toolrepo = self.control.parent / 'new-toolchain'
        subprocess.run(['git', 'clone', '-q', '--shared', str(Path(__file__).resolve().parents[2]), str(toolrepo)], check=True, capture_output=True)
        layout = toolrepo / 'tooling/plugin_tools/release/layout.py'
        layout.write_text(layout.read_text().replace('(1980, 1, 1, 0, 0, 0)', '(1981, 1, 1, 0, 0, 0)'))
        build = toolrepo / 'tooling/plugin_tools/build.py'
        build.write_text(build.read_text().replace('(1980, 1, 1, 0, 0, 0)', '(1981, 1, 1, 0, 0, 0)'))
        subprocess.run(['git', 'add', 'tooling'], cwd=toolrepo, check=True, capture_output=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'different archive bytes'], cwd=toolrepo, check=True, capture_output=True)
        tool_v2 = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=toolrepo).decode().strip()
        central_git('fetch', '-q', str(toolrepo), tool_v2)
        value = json.loads((self.control / 'distribution.json').read_text())
        value['external_sources']['ai-one']['toolchain_revisions'].append(tool_v2)
        write_json(self.control / 'distribution.json', value)
        central_git('add', '.')
        central_git('commit', '-qm', 'allow new tool, retaining old verifier')
        central_git('update-ref', 'refs/remotes/origin/main', central_git('rev-parse', 'HEAD'))
        self.assertEqual(call()['status'], 'already_deployed')
        # A real next version uses T1 while the historical record still uses T0.
        product_path = self.root / 'plugins/codex/product.json'
        product = json.loads(product_path.read_text())
        product['version'] = '1.0.1'
        write_json(product_path, product)
        write_json(self.root / 'plugins/codex/release/toolchain.lock.json', {'repository': 'Zack-Zz/ai-code', 'revision': tool_v2})
        accept_fixture(self.root, 'ai-one')
        self.case.git('add', '.')
        self.case.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'next external source')
        self.case.git('tag', 'ai-one/v1.0.1')
        self.case.git('update-ref', 'refs/remotes/origin/main', self.case.git('rev-parse', 'HEAD'))
        next_bundle = self.control.parent / 'next-bundle'
        result = run_toolchain(self.control, tool_v2, "import json\nfrom pathlib import Path\nfrom plugin_tools.registry import load_catalog\nfrom plugin_tools.release import prepare_release\nroot=Path(sys.argv[1])\nprint(json.dumps(prepare_release(root, load_catalog(root)[0], Path(sys.argv[2]), mode='stable')))", [self.root, next_bundle])
        self.assertTrue(result['ok'], result)
        remember(next_bundle)
        next_plan = call('1.0.1')
        self.assertEqual(next_plan['record']['toolchain']['revision'], tool_v2)
        staged_newer = distribution.stage_files(next_plan)
        market.publish('main', next_plan['base_commit'], {**market.market('main')[1], **staged_newer}, 'Stage next version')
        self.case.git('checkout', '--detach', '-q', 'ai-one/v1.0.0')
        self.assertEqual(call()['status'], 'already_deployed')
        self.case.git('checkout', '--detach', '-q', 'ai-one/v1.0.1')
        next_plan = call('1.0.1')
        call('1.0.1', action='deploy', expected_plan_hash=next_plan['plan_hash'], expected_market_commit=next_plan['base_commit'])
        self.case.git('checkout', '--detach', '-q', 'ai-one/v1.0.0')
        superseded = call()
        self.assertEqual(superseded['status'], 'superseded')
        self.assertEqual(distribution.stage_files(superseded), {})
        self.assertEqual(json.loads(market.market('main')[1]['published/index.json'])['plugins']['ai-one']['version'], '1.0.1')

    def test_external_antigravity_uses_central_git_directory_and_source_release_assets(self):
        import json
        from pathlib import Path
        from tests.tooling.test_registry import write_json
        from plugin_tools.release import prepare_release
        product_path = self.root / 'plugins/codex/product.json'
        product = json.loads(product_path.read_text())
        product['hosts'] = ['claude', 'zcode', 'antigravity']
        product['version'] = '1.0.1'
        write_json(product_path, product)
        write_json(self.root / 'plugins/codex/adapters/antigravity/plugin.json', {
            '$schema': 'https://antigravity.google/schemas/v1/plugin.json',
            'description': 'Useful external skills', 'logo': 'assets/icon.svg', 'suggestedPrompts': ['Use ask.']})
        release_path = self.root / 'plugins/codex/release.json'
        release = json.loads(release_path.read_text())
        release['acceptance'] = {host: None for host in product['hosts']}
        write_json(release_path, release)
        self.case.git('add', '-A')
        self.case.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'external antigravity source')
        self.case.git('tag', 'ai-one/v1.0.1')
        value = json.loads((self.control / 'distribution.json').read_text())
        value['external_sources']['ai-one']['hosts'] = product['hosts']
        write_json(self.control / 'distribution.json', value)
        bundle = self.control.parent / 'antigravity-bundle'
        self.assertTrue(prepare_release(self.root, self.case.case.spec(), bundle, mode='stable')['ok'])
        info = self.case.info(self.case.case.spec(), bundle)
        plan = distribution.plan_distribution(self.root, self.case.case.spec(), bundle, info, 'stable',
            base_commit='b' * 40, control_root=self.control, toolchain_root=Path(__file__).resolve().parents[2])
        self.assertEqual(set(plan['git_install_files']), {'antigravity'})
        final = distribution.finalize_files(plan, 'd' * 40)
        self.assertTrue(any(name.startswith('published/antigravity/ai-one/1.0.1/') for name in final))
        for native in ('.claude-plugin/marketplace.json', 'marketplace.json'):
            self.assertIn('https://github.com/Example/ai-code/releases/download/', final[native].decode())
        self.assertNotIn('https://github.com/Example/market/releases/download/', final['marketplace.json'].decode())
