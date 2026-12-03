"""Trusted source ownership and frozen toolchain reads for external products.

Only allowlisted ai-code Git objects are executable. Product repositories supply
source data, never a verifier, command, workflow, or market destination.
"""

from contextlib import contextmanager
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from . import io

TOOL_REPOSITORY = 'Zack-Zz/ai-code'


def market_repository(root):
    from .distribution import repository_url
    from .registry import load_catalog
    repositories = {repository_url(spec.manifest['repository']) for spec in load_catalog(root)}
    if len(repositories) != 1:
        raise io.DataError('local catalog must have one market repository')
    return repositories.pop()


def binding(config, spec, market):
    """Return the frozen lock after checking registered ownership and resources."""
    from .distribution import repository_url
    entry = config.get('external_sources', {}).get(spec.product_id)
    source = repository_url(spec.manifest['repository'])
    if entry is None:
        if source != market:
            raise io.DataError('source product is not registered as an external source')
        return None
    if source != entry['repository'] or spec.catalog_path != entry['path'] or not set(spec.hosts) <= set(entry['hosts']):
        raise io.DataError('external source repository/path/hosts differ from trusted registration')
    lock, raw = io.read_json(spec.root, 'release/toolchain.lock.json')
    if not isinstance(lock, dict) or set(lock) != {'repository', 'revision'} or lock['repository'] != TOOL_REPOSITORY or lock['revision'] not in entry['toolchain_revisions']:
        raise io.DataError('external toolchain lock is not trusted')
    # The lock must be in every installer, not merely adjacent to product.json.
    if not any(item['source'] == 'release/toolchain.lock.json' and item['target'] == 'release/toolchain.lock.json' and not item['include'] for item in spec.manifest['resources']):
        raise io.DataError('external toolchain lock must be a common allowlisted resource')
    return lock


def _git(root, *arguments):
    result = subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', *arguments], cwd=root,
                            capture_output=True, timeout=60)
    if result.returncode:
        raise io.DataError('required Git objects unavailable: ' + ' '.join(arguments[:2]))
    return result.stdout


def run_toolchain(control_root, revision, code, arguments):
    """Execute an isolated export of allowlisted tooling, without write tokens."""
    raw = _git(control_root, 'archive', '--format=zip', revision, '--', 'tooling')
    with tempfile.TemporaryDirectory(prefix='ai-trusted-toolchain-') as temporary:
        destination = Path(temporary)
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            for item in archive.infolist():
                name = io.relative_path(item.filename.rstrip('/'))
                if not name.startswith('tooling/') and name != 'tooling':
                    raise io.DataError('toolchain export escaped tooling')
                if item.is_dir():
                    continue
                path = destination / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.read(item))
        worker = destination / 'worker.py'
        worker.write_text('import sys\nsys.path.insert(0, ' + repr(str(destination / 'tooling')) + ')\n' + code)
        env = {key: value for key, value in os.environ.items() if key not in {
            'GH_TOKEN', 'GITHUB_TOKEN', 'PYTHONPATH', 'GIT_CONFIG_COUNT', 'GIT_CONFIG_KEY_0', 'GIT_CONFIG_VALUE_0'}}
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        result = subprocess.run([sys.executable, '-I', str(worker), *map(str, arguments)],
                                cwd=destination, env=env, capture_output=True, timeout=180)
        if result.returncode:
            raise io.DataError('trusted frozen toolchain verification failed: ' + result.stderr.decode(errors='replace')[-2000:])
        return io.parse_json(result.stdout, what='frozen toolchain result')


def verify_bundle(control_root, lock, root, identity, bundle):
    return run_toolchain(control_root, lock['revision'], '''
import json
from pathlib import Path
from plugin_tools.registry import load_catalog, select_plugins
from plugin_tools.release import verify_release
from plugin_tools.package_check import check_package
root, identity, bundle = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
spec = select_plugins(load_catalog(root), identity)[0]
report = verify_release(root, spec, bundle, mode='stable', committed_acceptance=True)
if report['ok']:
    for host in spec.hosts:
        check = check_package(bundle / 'packages' / host / identity, host, spec)
        if not check['ok']:
            raise ValueError('independent package verification failed: ' + host)
from plugin_tools.release.layout import zip_bytes
from plugin_tools.release.integrity import read_tree
from plugin_tools import io
report['bundle_sha256'] = io.sha256(zip_bytes(read_tree(bundle)))
from plugin_tools.distribution import _source_entry
report['native_entries'] = {host: _source_entry(spec, host) for host in spec.hosts}
print(json.dumps(report))
''', [root, identity, bundle])


def frozen_outputs(control_root, lock, snapshot, identity, revision):
    from .distribution import _decode
    value = run_toolchain(control_root, lock['revision'], '''
import json
from pathlib import Path
from plugin_tools.registry import load_catalog, select_plugins
from plugin_tools.release.layout import package_outputs
from plugin_tools.distribution import _encode, _source_entry
from plugin_tools.archives import installer_bytes
spec = select_plugins(load_catalog(Path(sys.argv[1])), sys.argv[2])[0]
files = package_outputs(spec, {'source_revision': sys.argv[3], 'working_tree_dirty': False})
installers = {host: installer_bytes({name.removeprefix(host + '/' + spec.product_id + '/'): raw for name, raw in files.items() if name.startswith(host + '/' + spec.product_id + '/')}, spec.product_id, host) for host in spec.hosts}
print(json.dumps({'files': _encode(files), 'installers': _encode(installers), 'entries': {host: _source_entry(spec, host) for host in spec.hosts}}))
''', [snapshot, identity, revision])
    return _decode(value['files']), value['entries'], _decode(value['installers'])


@contextmanager
def source_checkouts(root, repositories):
    """Fetch only trusted configured repositories; never run their files."""
    with tempfile.TemporaryDirectory(prefix='ai-external-sources-') as temporary:
        sources = {}
        for number, repository in enumerate(sorted(repositories)):
            destination = Path(temporary) / str(number)
            result = subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'clone', '--quiet',
                '--no-checkout', repository + '.git', str(destination)], capture_output=True, timeout=120)
            if result.returncode:
                raise io.DataError('cannot read external source Git objects: ' + repository)
            sources[repository] = destination
        yield sources
