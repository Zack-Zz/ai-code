"""Read configured public sources, verify the notification, and reuse market deployment."""

import argparse
from pathlib import Path
import re
import subprocess

from deploy_marketplace import GitHub, deploy
from plugin_tools import io
from plugin_tools.distribution import load_config
from plugin_tools.external import market_repository
from plugin_tools.versions import release_kind
from plugin_tools.markets import read_public_files, check_public_markets


from plugin_tools.external import source_checkouts


def check_market(root):
    config = load_config(root)
    files = read_public_files(root)
    repositories = set()
    for path, raw in files.items():
        if path.startswith(('published/releases/', 'published/staged/')):
            record = io.parse_json(raw, what=path)
            record = record.get('record', record)
            if record.get('schema_version') == 5:
                source = config.get('external_sources', {}).get(record['product_id'])
                if source is None or source['repository'] != record['repository']:
                    raise io.DataError('published external owner differs from current trusted configuration')
                repositories.add(source['repository'])
    with source_checkouts(root, repositories) as sources:
        return check_public_markets(root, source_roots=sources)


def register(root, notification, **options):
    config = load_config(root)
    identity, version = notification['plugin'], notification['version']
    entry = config.get('external_sources', {}).get(identity)
    if entry is None:
        raise io.DataError('plugin is not a registered external source')
    if release_kind(version) != 'stable':
        raise io.DataError('external registration accepts stable releases only')
    if not re.fullmatch(r'[1-9][0-9]*', notification['release_id']) or not re.fullmatch(r'[0-9a-f]{40}', notification['source_sha']) or not re.fullmatch(r'[0-9a-f]{64}', notification['bundle_sha256']):
        raise io.DataError('invalid external notification Release ID, source SHA or bundle digest')
    repositories = {item['repository'] for item in config['external_sources'].values()}
    with source_checkouts(root, repositories) as sources:
        source = sources[entry['repository']]
        tag = f'{identity}/v{version}'
        result = subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'checkout', '--quiet',
            '--detach', notification['source_sha']], cwd=source, capture_output=True, timeout=60)
        if result.returncode:
            raise io.DataError('notified source SHA is unavailable in registered repository')
        clients = {repo: GitHub(repo.removeprefix('https://github.com/')) for repo in repositories}
        return deploy(source, identity, tag, 'stable', clients[entry['repository']], control_root=root,
            market_api=GitHub(market_repository(root).removeprefix('https://github.com/')),
            source_roots=sources, source_apis=clients, notification=notification, **options)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--check-market', action='store_true')
    for name in ('plugin', 'version', 'release-id', 'source-sha', 'bundle-sha256'):
        parser.add_argument('--' + name)
    parser.add_argument('--action', choices=('plan', 'deploy'), default='plan')
    parser.add_argument('--expected-plan-hash')
    parser.add_argument('--expected-market-commit')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        if args.output and (args.output.exists() or args.output.is_symlink() or not args.output.parent.is_dir()):
            raise io.DataError('output must be absent in an existing directory')
        if args.check_market:
            result = check_market(args.root.resolve())
        else:
            notification = {name: getattr(args, name) for name in ('plugin', 'version', 'release_id', 'source_sha', 'bundle_sha256')}
            if any(not isinstance(value, str) or not value for value in notification.values()):
                raise io.DataError('all notification fields are required strings')
            result = register(args.root.resolve(), notification, action=args.action,
                expected_plan_hash=args.expected_plan_hash, expected_market_commit=args.expected_market_commit)
        code = 0 if result.get('ok', True) else 1
    except (io.ToolError, OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        result = getattr(exc, 'result', {'ok': False, 'status': 'blocked', 'error': str(exc)})
        code = 1
    if args.output and not args.output.exists() and not args.output.is_symlink():
        args.output.write_bytes(io.dump_json(result))
    print(io.dump_json({key: value for key, value in result.items() if key not in {'existing_files', 'git_install_files'}}).decode())
    return code


if __name__ == '__main__':
    raise SystemExit(main())
