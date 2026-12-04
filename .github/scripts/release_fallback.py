"""Inspect a hosted release failure and optionally dispatch a local build."""

import argparse
import base64
import json
import re
import subprocess
import sys
from urllib.request import Request, urlopen

API_VERSION = "2026-03-10"
LEGACY_TITLE = "Build & publish plugins / 构建与发布插件"
CAPACITY = re.compile(r"job was not acquired by runner of type hosted|"
                      r"no (?:github[- ]hosted|hosted) runners? (?:are |were )?available|"
                      r"failed to acquire a (?:github[- ]hosted|hosted) runner", re.I)


def pages(get, path, collection=None):
    separator = "&" if "?" in path else "?"
    number = 1
    while True:
        data = get(f"{path}{separator}per_page=100&page={number}")
        items = data[collection] if collection else data
        yield from items
        if len(items) < 100:
            return
        number += 1


def runner_failure(get, job):
    if job.get("steps") or job.get("runner_id") or job.get("runner_name"):
        return None
    labels = job.get("labels", [])
    if not labels or "self-hosted" in [label.lower() for label in labels]:
        return None
    for annotation in pages(get, f"check-runs/{int(job['id'])}/annotations"):
        msg = annotation.get("message", "")
        if annotation.get("annotation_level") == "failure" and CAPACITY.search(msg):
            return {"job": job["name"], "labels": labels, "message": msg}
    return None


def outstanding_step_failures(jobs):
    failures = {}
    for job in sorted(jobs, key=lambda item: item["run_attempt"]):
        name = job["name"]
        if job["conclusion"] == "success":
            failures.pop(name, None)
        elif job["conclusion"] in ("failure", "timed_out", "cancelled"):
            steps = [s["name"] for s in (job.get("steps") or []) if s.get("conclusion") in ("failure", "timed_out")]
            if steps:
                failures[name] = {"job": name, "attempt": job["run_attempt"], "steps": steps}
    return list(failures.values())


def fallback(repo, run_id, plugin, get, post=None):
    run = get(f"actions/runs/{run_id}")
    sha = run["head_sha"]
    base = {"repository": repo, "hosted_run_id": run_id, "head_sha": sha, "plugin": plugin}
    titles = {LEGACY_TITLE, f"Release {plugin} / build / hosted", f"Release {plugin} / publish / hosted"}
    if (run["id"] != run_id or run["event"] != "workflow_dispatch" or run["head_branch"] != "main"
            or run["path"] != ".github/workflows/release.yml" or run["display_title"] not in titles
            or not re.fullmatch(r"[0-9a-f]{40}", sha)
            or any((run.get(key) or {}).get("full_name") != repo for key in ("repository", "head_repository"))):
        return dict(base, status="not_hosted_release")
    if run["status"] != "completed":
        return dict(base, status="wait_for_run")
    if run["conclusion"] not in ("cancelled", "failure", "timed_out", "startup_failure"):
        return dict(base, status="no_fallback")
    attempt = int(run["run_attempt"])
    jobs = list(pages(get, f"actions/runs/{run_id}/attempts/{attempt}/jobs", "jobs"))
    # A later attempt can fail to acquire a runner even after an earlier
    # publisher has uploaded the Release. Classify capacity from this attempt
    # only, but reconcile potential remote writes across the whole run.
    history = list(pages(get, f"actions/runs/{run_id}/jobs?filter=all", "jobs")) if attempt > 1 else jobs
    writer_jobs = {"publish", "notify-marketplace", "deploy"}
    if any(j["name"].split(" / ")[-1] in writer_jobs and
           (j["conclusion"] == "success" or j.get("steps") and j["conclusion"] != "skipped") for j in history):
        return dict(base, status="check_publication")
    failures = [j for j in jobs if j["conclusion"] not in ("skipped", "success", "neutral")]
    evidence = [runner_failure(get, j) for j in failures]
    if not failures or not all(evidence):
        return dict(base, status="diagnose_failure", jobs=[j["name"] for j in failures])
    if attempt > 1:
        unresolved = outstanding_step_failures(history)
        if unresolved:
            return dict(base, status="diagnose_failure", prior_step_failures=unresolved)
    base["evidence"] = evidence
    tip = get("commits/main")["sha"]
    if tip != sha:
        return dict(base, status="source_changed", current_main=tip)
    if run["display_title"] == LEGACY_TITLE:
        return dict(base, status="manual_review", reason="The original run does not identify its plugin and operation.")
    definition = get(f"contents/.github/workflows/release.yml?ref={sha}")
    workflow = base64.b64decode(definition["content"]).decode("utf-8")
    if not all(re.search(rf"^      {key}:\s*$", workflow, re.M) for key in ("runner_mode", "expected_sha")):
        return dict(base, status="manual_review", reason="The release workflow at this commit lacks local build inputs.")
    inputs = {"plugin": plugin, "operation": "build", "runner_mode": "local", "expected_sha": sha}
    payload = {"ref": "main", "inputs": inputs}
    local_runs = pages(get, f"actions/workflows/release.yml/runs?branch=main&event=workflow_dispatch&head_sha={sha}",
                       "workflow_runs")
    for candidate in local_runs:
        if candidate["head_sha"] == sha and candidate["display_title"] == f"Release {plugin} / build / local":
            failed = candidate["status"] == "completed" and candidate.get("conclusion") != "success"
            return dict(base, status="inspect_local_failure" if failed else "existing_build", run_id=candidate["id"],
                        run_url=f"https://github.com/{repo}/actions/runs/{candidate['id']}",
                        build_status=candidate["status"], conclusion=candidate.get("conclusion"))
    if post is None:
        return dict(base, status="local_build_available", dispatch=payload, runner_availability="not_checked",
                    required_runner_labels=["self-hosted", "macOS", "ai-code-release-local"])
    # A failed response need not mean the POST failed. Never retry it here.
    try:
        receipt = post(payload)
        new_id = receipt.get("workflow_run_id") if isinstance(receipt, dict) else None
        if type(new_id) is not int or new_id < 1:
            raise ValueError("missing workflow run ID")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return dict(base, status="dispatch_unconfirmed", error=str(exc),
                    next_step="Inspect matching workflow runs before trying another dispatch.")
    return dict(base, status="build_dispatched", run_id=new_id,
                run_url=f"https://github.com/{repo}/actions/runs/{new_id}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, choices=("Zack-Zz/ai-code", "Zack-Zz/codex-plugin-any"))
    parser.add_argument("--run-id", required=True, type=int)
    parser.add_argument("--plugin", required=True)
    parser.add_argument("--dispatch", action="store_true", help="submit the local build after rechecking its hosted run")
    args = parser.parse_args()
    if args.run_id < 1 or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", args.plugin):
        parser.error("a positive run ID and a valid plugin ID are required")
    def get(path):
        request = Request(f"https://api.github.com/repos/{args.repo}/{path}", headers={
            "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "ai-code-release-fallback"})
        with urlopen(request, timeout=20) as response:
            return json.load(response)

    def post(payload):
        result = subprocess.run(["gh", "api", "--hostname", "github.com", "--method", "POST",
            "-H", f"X-GitHub-Api-Version: {API_VERSION}",
            f"repos/{args.repo}/actions/workflows/release.yml/dispatches", "--input", "-"],
            input=json.dumps(payload), text=True, capture_output=True, timeout=30)
        if result.returncode:
            raise ValueError(result.stderr.strip() or "gh api dispatch failed")
        return json.loads(result.stdout)

    try:
        result = fallback(args.repo, args.run_id, args.plugin, get, post if args.dispatch else None)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "lookup_failed", "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(args.dispatch and result["status"] not in ("existing_build", "build_dispatched"))


if __name__ == "__main__":
    sys.exit(main())
