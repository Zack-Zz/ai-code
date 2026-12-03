"""Repository commands, kept separate from individual plugin commands."""

import argparse
import json
from pathlib import Path
import sys

from .io import DataError, ToolError
from .registry import HOSTS, load_catalog, select_plugins


def _selection(parser):
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--all", action="store_true")
    choice.add_argument("--plugin")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    root_default = Path(__file__).resolve().parents[2]
    parser.add_argument("--root", default=str(root_default))
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list")
    validating = commands.add_parser("validate")
    _selection(validating)
    building = commands.add_parser("build")
    _selection(building)
    building.add_argument("--host", choices=(*HOSTS, "all"), default="all")
    building.add_argument("--output", required=True)
    package = commands.add_parser("package")
    package_commands = package.add_subparsers(dest="package_command", required=True)
    checking = package_commands.add_parser("check")
    checking.add_argument("--path", required=True)
    checking.add_argument("--host", choices=HOSTS, required=True)
    checking.add_argument("--plugin")
    markets = commands.add_parser("marketplace")
    market_commands = markets.add_subparsers(dest="market_command", required=True)
    syncing = market_commands.add_parser("sync")
    syncing.add_argument("--output", required=True)
    market_check = market_commands.add_parser("check")
    market_check.add_argument("--source-root", action="append", default=[], metavar="REPOSITORY=PATH")
    market_initialize = market_commands.add_parser("initialize")
    market_initialize.add_argument("--migrate", action="store_true")
    releases = commands.add_parser("release")
    release_commands = releases.add_subparsers(dest="release_command", required=True)
    release_check = release_commands.add_parser("check")
    release_prepare = release_commands.add_parser("prepare")
    release_verify = release_commands.add_parser("verify")
    release_version = release_commands.add_parser("prepare-version", help="preview or apply local version and bilingual notes edits")
    release_version.add_argument("--plugin", required=True)
    release_version.add_argument("--version", help="explicit target version (default: this plugin's suggested version)")
    release_version.add_argument("--notes-file", required=True,
                                 help="UTF-8 Markdown body with ### English and ### 中文 sections")
    release_version.add_argument("--apply", action="store_true")
    release_status = release_commands.add_parser("version-status", help="compare one plugin with its own release baseline")
    release_status.add_argument("--plugin", required=True)
    release_acceptance = release_commands.add_parser("acceptance-export")
    release_acceptance.add_argument("--plugin", required=True)
    release_acceptance.add_argument("--replace", action="store_true")
    for command in (release_check, release_prepare, release_verify):
        command.add_argument("--plugin", required=True)
        command.add_argument("--previous")
        command.add_argument("--committed-acceptance", action="store_true")
    release_check.add_argument("--mode", choices=("draft", "stable"), default="draft")
    release_prepare.add_argument("--mode", choices=("draft", "stable"), default="draft")
    release_prepare.add_argument("--output", required=True)
    release_prepare.add_argument("--tag")
    release_verify.add_argument("--path", required=True)
    release_verify.add_argument("--mode", choices=("draft", "stable"))
    distribution = commands.add_parser("distribution")
    distribution_commands = distribution.add_subparsers(dest="distribution_command", required=True)
    distribution_plan = distribution_commands.add_parser("plan")
    distribution_plan.add_argument("--plugin", required=True)
    distribution_plan.add_argument("--bundle", required=True)
    distribution_plan.add_argument("--release-info", required=True)
    distribution_plan.add_argument("--channel", choices=("preview", "stable"), required=True)
    distribution_plan.add_argument("--market")
    distribution_plan.add_argument("--base-commit", required=True)
    distribution_plan.add_argument("--control-root")
    distribution_plan.add_argument("--output", required=True)
    distribution_check = distribution_commands.add_parser("check")
    distribution_check.add_argument("--plan", required=True)
    distribution_check.add_argument("--expected-plan-hash")
    distribution_check.add_argument("--expected-market-commit")
    for command in (listing, validating, building, checking, syncing, market_check, market_initialize,
                    release_check, release_prepare, release_verify, release_version, release_status, release_acceptance, distribution_plan, distribution_check):
        command.add_argument("--root", default=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        if args.command == "marketplace":
            from .markets import sync_markets, check_public_markets, initialize_public_market
            if args.market_command == "sync":
                result = sync_markets(args.root, output=args.output)
            elif args.market_command == "check":
                from .distribution import repository_url
                sources = {}
                for entry in args.source_root:
                    repository, separator, path = entry.partition("=")
                    if not separator or not path or repository_url(repository) in sources:
                        raise DataError("source-root requires unique REPOSITORY=PATH mappings")
                    sources[repository_url(repository)] = Path(path).resolve()
                result = check_public_markets(args.root, source_roots=sources)
            else:
                result = initialize_public_market(args.root, migrate=args.migrate)
        elif args.command != "distribution" or args.distribution_command == "plan":
            specs = load_catalog(args.root)
        if args.command == "distribution":
            from . import io
            from .distribution import plan_distribution, check_plan
            from .release.integrity import read_tree
            if args.distribution_command == "check":
                path = Path(args.plan).absolute()
                plan = io.parse_json(io.read_file(path.parent, path.name, limit=256 * 1024 * 1024), what="distribution plan")
                result = check_plan(plan, args.expected_plan_hash, args.expected_market_commit)
            else:
                metadata_path = Path(args.release_info).absolute()
                public_release, _ = io.read_json(metadata_path.parent, metadata_path.name)
                from .markets import read_public_files
                existing = read_public_files(args.market) if args.market else None
                result = plan_distribution(args.root, select_plugins(specs, args.plugin)[0], args.bundle,
                    public_release, args.channel, existing, args.base_commit, control_root=args.control_root)
                output = Path(args.output).absolute()
                if output.exists() or output.is_symlink():
                    raise io.ConflictError("distribution plan output already exists")
                output.write_bytes(io.dump_json(result))
                result = {"ok": True, "status": result["status"], "plan_hash": result["plan_hash"],
                    "base_commit": result["base_commit"], "output": str(output)}
        if args.command == "release":
            from .release import check_release, prepare_release, verify_release
            spec = select_plugins(specs, args.plugin)[0]
            if args.release_command == "version-status":
                from .release.version_changes import version_status
                result = version_status(args.root, spec)
            elif args.release_command == "prepare-version":
                from .release.preparation import prepare_version
                result = prepare_version(args.root, spec, args.version, args.notes_file, apply=args.apply)
            elif args.release_command == "acceptance-export":
                from .release.acceptance import export_acceptance
                result = export_acceptance(spec, replace=args.replace)
            elif args.release_command == "check":
                result = check_release(args.root, spec, mode=args.mode, previous=args.previous,
                                       committed_acceptance=args.committed_acceptance)
            elif args.release_command == "prepare":
                result = prepare_release(args.root, spec, args.output, mode=args.mode,
                                         tag=args.tag, previous=args.previous,
                                         committed_acceptance=args.committed_acceptance)
            else:
                result = verify_release(args.root, spec, args.path, mode=args.mode,
                                        previous=args.previous, committed_acceptance=args.committed_acceptance)
        elif args.command == "list":
            result = {"plugins": [{"product_id": spec.product_id, "version": spec.version,
                                  "display_name": spec.manifest["display_name"],
                                  "path": spec.catalog_path, "hosts": spec.hosts}
                                 for spec in specs]}
        elif args.command == "validate":
            selected = select_plugins(specs, args.plugin)
            result = {"ok": True, "plugins": [{"product_id": spec.product_id,
                                               "version": spec.version, "files_count": len(spec.files),
                                               "source_tree_hash": spec.source_tree_hash}
                                              for spec in selected]}
        elif args.command == "build":
            from .build import build_plugins
            selected = select_plugins(specs, args.plugin)
            hosts = HOSTS if args.host == "all" else (args.host,)
            result = build_plugins(args.root, selected, args.output, hosts)
        elif args.command == "package":
            from .package_check import check_package, read_artifact
            identity = args.plugin or read_artifact(Path(args.path).absolute())["product_id"]
            spec = select_plugins(specs, identity)[0]
            result = check_package(args.path, args.host, spec)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result.get("ok", True) else 1
    except ToolError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    except (OSError, UnicodeError) as exc:
        print(f"cannot process plugin inputs: {exc}", file=sys.stderr)
        return 2
