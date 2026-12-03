"""Decide version changes for one catalog product using its own frozen source."""

from dataclasses import replace
from pathlib import Path
import re
import subprocess
import tempfile

from .. import io
from ..distribution import load_config
from ..markets import _source_snapshot
from ..rendering import file_hashes, package_files
from ..versions import VERSION_PATTERN, release_kind, version_key


def _git(root, *args):
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise io.DataError("cannot verify plugin version history: " + " ".join(args))
    return result.stdout.strip()


def _baseline(root, identity, target_version):
    if _git(root, "rev-parse", "--is-shallow-repository") == "true":
        raise io.DataError("plugin version comparison requires full source history and release tags")
    prefix = f"{identity}/v"
    names = _git(root, "tag", "--list", prefix + "*").splitlines()
    versions = {tag[len(prefix):] for tag in names if VERSION_PATTERN.fullmatch(tag[len(prefix):])}
    pointer = None
    index_path = "published/index.json"
    if (root / index_path).exists() or (root / index_path).is_symlink():
        index, _ = io.read_json(root, index_path)
        if not isinstance(index, dict) or not isinstance(index.get("plugins"), dict):
            raise io.DataError("published index must contain a plugins mapping")
        if identity in index["plugins"]:
            pointer = index["plugins"][identity]
            if not isinstance(pointer, dict) or not isinstance(pointer.get("source_revision"), str) or not re.fullmatch(
                    r"[0-9a-f]{40}|[0-9a-f]{64}", pointer["source_revision"]):
                raise io.DataError("invalid published source revision for " + identity)
            version_key(pointer.get("version"))
            versions.add(pointer["version"])
    if release_kind(target_version) == "stable":
        # Promotion compares against the previous stable delivery, even if an
        # identical preview of the new content has already been distributed.
        versions = {v for v in versions if release_kind(v) == "stable"}
    if not versions:
        return None
    version = max(versions, key=version_key)
    tag = prefix + version
    published = pointer and pointer["version"] == version
    reference = "refs/tags/" + tag if tag in names else pointer["source_revision"]
    revision = _git(root, "rev-parse", "--verify", reference + "^{commit}")
    if published and pointer["source_revision"] != revision:
        raise io.DataError("plugin release tag and published source revision disagree: " + tag)
    _git(root, "merge-base", "--is-ancestor", revision, "HEAD")
    return version, revision


def _release_content(spec):
    # Native manifests and generated resources are evaluated at the same
    # version on both sides. A bookkeeping bump alone cannot change the result.
    normalized = replace(spec, manifest={**spec.manifest, "version": "0.0.0"})
    config, _ = io.read_json(spec.root, "release.json", boundary_root=spec.boundary_root)
    if not isinstance(config, dict) or not isinstance(config.get("readmes"), dict) or set(config["readmes"]) != {"en", "zh-CN"}:
        raise io.DataError("release readmes must declare exactly en and zh-CN")
    readmes = {language: io.sha256(io.read_file(spec.root, path, boundary_root=spec.boundary_root))
               for language, path in config["readmes"].items()}
    # Resource mappings are represented by their actual installed paths and
    # bytes, including host-only adapters. Keep public listing metadata too.
    rendered = {"version", "resources", "host_resources", "generated_agents", "generated_resources"}
    product = {key: value for key, value in spec.manifest.items() if key not in rendered}
    return product, readmes, {host: file_hashes(package_files(normalized, host)) for host in spec.hosts}


def plugin_change_status(root, spec, *, target_version=None, allow_source_export=False):
    root = Path(root).resolve()
    if not (root / ".git").exists() and not (root / ".git").is_symlink():
        # Keep explicit draft preparation available for offline source exports.
        if allow_source_export:
            return None
        raise io.DataError("automatic version selection requires a Git checkout with its release history")
    identity = spec.product_id
    target_version = target_version or spec.version
    baseline = _baseline(root, identity, target_version)
    if baseline is None and (root / "distribution.json").exists():
        replacements = load_config(root).get("identity_replacements", {})
        predecessor = next((old for old, new in replacements.items() if new == identity), None)
        if predecessor:
            identity = predecessor
            baseline = _baseline(root, identity, target_version)
    if baseline is None:
        return None
    version, revision = baseline
    with tempfile.TemporaryDirectory(prefix="ai-plugin-version-") as directory:
        frozen = _source_snapshot(root, {"product_id": identity, "source_revision": revision}, Path(directory))
        if frozen.version != version:
            raise io.DataError(f"frozen plugin version differs from its release baseline: {spec.product_id}/v{version}")
        changed = _release_content(frozen) != _release_content(spec)
    return {"baseline_product_id": identity, "baseline_version": version, "baseline_revision": revision, "changed": changed}


def suggested_version(spec, baseline):
    if baseline is None:
        if release_kind(spec.version) == "stable" and version_key(spec.version) < version_key("1.0.0"):
            return "1.0.0"
        return spec.version
    version = baseline["baseline_version"]
    if not baseline["changed"]:
        return version
    if version_key(spec.version) > version_key(version):
        return spec.version
    major, minor, patch, stable, preview = version_key(version)
    return f"{major}.{minor}.{patch + 1}" if stable else f"{major}.{minor}.{patch}-preview.{preview + 1}"


def version_status(root, spec):
    baseline = plugin_change_status(root, spec)
    result = {"ok": True, "product_id": spec.product_id, "version": spec.version}
    result["suggested_version"] = suggested_version(spec, baseline)
    if baseline is None:
        return dict(result, status="first_release", baseline_version=None, baseline_revision=None)
    return dict(result, **baseline, status="changed" if baseline["changed"] else "unchanged")
