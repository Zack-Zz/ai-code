# Release runners and capacity recovery

English | [简体中文](release-runners.zh-CN.md)

Use `runner_mode=hosted` by default. `runner_mode=local` runs the same release
and marketplace jobs on a dedicated macOS self-hosted runner. It retains real
tests, package verification, GitHub Release publication, marketplace receipts
and environment approvals. See the [publishing guide](publishing.md) for release
rules. The marketplace here is the **ai-code plugin marketplace**, separate from
GitHub Actions Marketplace.

## Prepare an isolated Mac

Use a disposable VM where possible, or a dedicated unprivileged macOS account
with no personal checkout, SSH agent, cloud credentials, shared Keychain or host
profiles. Permit only reviewed release workflows from trusted main; keep PR and
fork jobs on GitHub-hosted runners. Do not run unrelated/untrusted jobs on this
machine. Separate runner directories do not isolate jobs from each other, and
environment approval does not make a self-hosted machine an isolated environment.
Rebuild the VM/account environment if its integrity is uncertain.
[GitHub security guidance](https://docs.github.com/en/actions/reference/security/secure-use#hardening-for-self-hosted-runners)
warns about persistent compromise, especially in public repositories.

Runner installation and machine/account configuration require explicit operator
authorization. The release fallback helper does not perform them. Use the
current Node, Python, Codex and other prerequisites declared by each workflow;
the runner environment needs outbound access to GitHub and package registries.
Local mode still requires working GitHub Actions, authentication and approvals.

For the pinned `actions/setup-python` on macOS, provision
`/Users/runner/hostedtoolcache` inside the build machine and give the runner
account write access there. Verify this from the service account with
`test -w /Users/runner/hostedtoolcache`. The Code Agent plugin workflow installs
its pinned Codex CLI in a job-specific temporary directory.
[setup-python's macOS instructions](https://github.com/actions/setup-python/blob/a26af69be951a213d495a4c3e4e4022e16d87065/docs/advanced-usage.md#macos)

## Register both repositories

For a personal-account repository, its owner registers the runner through
**Settings → Actions → Runners → New self-hosted runner**. Choose macOS and the
actual CPU architecture. Use that page's current download/checksum commands and
short-lived registration token in a private terminal. Do not copy tokens into
chat, source files or captured logs.
[GitHub registration instructions](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners)
define the required permissions and installation steps.

`Zack-Zz/ai-code` and `Zack-Zz/codex-plugin-any` each need a registration. A
repository runner cannot serve the other repository. Extract a fresh runner
application into each directory; do not copy an already registered runner's
hidden configuration or credentials. Configure distinct names and work paths:

| Repository | Installation directory example | Runner name | Work directory |
|---|---|---|---|
| `ai-code` | `/Users/RELEASE_ACCOUNT/runners/ai-code` | `mac-ai-code-release` | `_work-ai-code` |
| `codex-plugin-any` | `/Users/RELEASE_ACCOUNT/runners/codex-plugin-any` | `mac-codex-any-release` | `_work-codex-plugin-any` |

In each directory run its downloaded `./config.sh --url` with the corresponding
repository URL, then supply that repository's registration token interactively:

```sh
./config.sh --url https://github.com/Zack-Zz/ai-code
```

Repeat in the other installation directory with
`https://github.com/Zack-Zz/codex-plugin-any`. Enter the distinct runner name,
work directory above and the custom label required by the workflow's local
`runs-on` expression: `ai-code-release-local`. Keep the automatic `self-hosted` and `macOS` labels. All
requested labels must match; a custom label is routing metadata, not an access
control boundary.

If these repositories later belong to an organization, an organization runner
group restricted to the selected repositories can replace separate repository
registrations. Public repository access requires the corresponding group policy;
do not assume an individual-account runner has organization sharing.
[GitHub runner-group access](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access)
describes the controls.

A repository-level runner in a personal public repository can receive jobs
from other workflows. If it can receive unreviewed code, use a fresh VM per
job with `--ephemeral` and discard the instance and writable caches after each
job. A multi-job release then needs replacement instances. On organization
runner groups with workflow access controls, allow the trusted main refs of
the two release workflows and their central marketplace workflows as applicable.
[GitHub ephemeral runners](https://docs.github.com/en/actions/reference/runners/self-hosted-runners#ephemeral-runners-for-autoscaling)

## Start, inspect and stop

Start each runner manually in its own terminal under the dedicated account:

```sh
cd /Users/RELEASE_ACCOUNT/runners/ai-code
./run.sh
```

Repeat from the source runner directory. In each repository's Runners settings,
check the matching labels and `Idle` status before dispatch; `Offline` cannot
accept jobs. Check available disk space and the workflow's prerequisites.

Keep the runners foreground-only; do not install an automatic service for this
fallback. After runs reach terminal status, press Ctrl-C in each runner terminal
and confirm `Offline`. If a service was previously installed, stop it with
`./svc.sh stop` in its own directory and, with explicit authorization, disable it
with `./svc.sh uninstall`. Never stop the runner process as a substitute for
cancelling and checking a workflow already uploading or deploying.
[GitHub removal guidance](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/remove-runners)
distinguishes temporary stopping from permanent removal. Permanent removal uses
the repository's Remove runner instructions, including its own temporary token.

## Diagnose before switching

For a rerun, the helper checks the latest attempt for runner allocation failures
and all attempts of the publication run for possible writes. A `check_publication`
result means to inspect the original Release and marketplace registration first.
If an earlier step failed, a subsequent pass of that job clears it. Until then,
`diagnose_failure` identifies the outstanding job, step and attempt.

| Observed state | Next step |
|---|---|
| Tests, lint, native sandbox or packaging failed | Fix/investigate that failure; switching runners is not evidence of a pass |
| Environment review required | Keep the run pending; authorized reviewer approves in GitHub |
| Notification cannot find a central run before its lookup deadline | Inspect existing central runs and receipts; the outcome is unknown |
| Hosted job explicitly reports unavailable capacity, or capacity incident is confirmed | Prepare local runners, then follow the controlled switch below |
| Job is only queued | Inspect annotations, matching runner availability and concurrent jobs; queued alone does not prove a capacity incident |

If a hosted job reached a native macOS check, an authorized diagnostic build
can run all checks on the local runner at the same commit. Set `operation=build`,
`runner_mode=local` and `expected_sha` to that commit and retain both logs.
Use a passing local build for publication once the failure has been attributed
to the environment and that local environment satisfies the release checks.
Build a fresh commit after any code or test changes.

1. Read the old source and central run states, publication receipts, tag, Release
   assets and marketplace record. Preserve their exact version and hashes.
2. If the old run for this product is active, cancel it and wait until it is
   terminal before starting its replacement; do not cancel an already terminal
   run. Check whether it already dispatched a central run;
   settle that run too when replacing the same registration. Do not cancel
   unrelated products or run hosted/local publishers concurrently.
3. If publication never completed, build the reviewed main SHA with
   `runner_mode=local`, then publish only after that build succeeds, passing its
   `head_sha` as `expected_sha`. If the Release is public, recover only the missing
   central registration using its original five verified facts. Keep all
   `plugin-release` and `plugin-marketplace` approvals.
4. Follow the replacement and central run to their terminal states. Read back
   public assets and marketplace records. After interruption, inspect remote
   state again before retrying; cancellation is not rollback.

Inspect or cancel the identified run with the existing authorized GitHub login;
replace both placeholders, and read the status again after cancellation:

```sh
gh run view OLD_RUN --repo OWNER/REPO --json status,conclusion,headSha,jobs,url
# Only when that run is still active:
gh run cancel OLD_RUN --repo OWNER/REPO
gh run view OLD_RUN --repo OWNER/REPO --json status,conclusion,url
```

Do not treat a successful cancellation request as terminal confirmation, and do
not cancel a healthy run merely because the helper returned a lookup timeout.

Do not bump a plugin version to recover runner capacity, move a tag, overwrite
same-version assets or hand-edit marketplace manifests. Report the actual local
checks, Actions result, Release and market result separately. Runner execution
does not establish installation, native discovery or host runtime acceptance.

Use the read-only fallback plan and explicit dispatch commands in the
[publishing guide](publishing.md); preserve the plan's runner choice and inputs.
The helper requires a terminal old run with an explicit hosted-runner allocation
failure and unchanged main SHA. It does not automatically cancel, publish, infer
capacity from a timeout, or treat failed tests as unavailable capacity. If main
has advanced, review the new SHA and dispatch an explicit local build instead.
Legacy runs named only `Build & publish plugins / 构建与发布插件` do not identify
their product. A real capacity warning is insufficient for automatic dispatch:
the helper returns `manual_review`. Verify the original product from its run
inputs/logs and source, then manually dispatch a local build of the reviewed main
SHA with `expected_sha`. Do not infer a product from the helper's `--plugin`
argument. If main advanced, review its new content before building.
