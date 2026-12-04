# ai-code Maintainer Publishing Guide

English | [简体中文](publishing.zh-CN.md)

Prepare the version and notes locally, review and commit the source, then use
[Build & publish plugins / 构建与发布插件](../.github/workflows/release.yml)
in GitHub Actions. This is the single manual entry for building artifacts,
publishing a Release, and updating the stable marketplace. Installation is
covered by the [installation guide](installation.md); source development by the
[development guide](../CONTRIBUTING.md).

## Plugin version increments

These rules apply independently to every plugin, including products registered
from external repositories:

- Select versions by `product_id`. A repository or shared marketplace has no
  collective plugin version. Other products keep their own versions; all host
  packages of one product share that product's version.
- Compare the target product's release content with its latest public stable
  Release before choosing a version. Release content includes allowlisted
  resources, host adapters and generated contents, public product metadata, and
  release readmes. Version-only edits, release notes written only to announce a
  bump, and acceptance bookkeeping do not independently establish a content
  change. Test/CI changes, maintenance documents outside those inputs and other
  plugins do not establish a release-content change. A new repository HEAD or source provenance
  hash alone does not establish one either.
- If the same content is already public, keep the published version and do not
  create a new Release. If only marketplace registration is missing, recover
  with that unchanged Release and its original verified facts. Do not bump a
  version to retry a build or market notification.
- Start a new plugin at stable version `1.0.0`. Existing published `0.x` versions
  and historical records remain unchanged; continue their existing sequence
  unless the user explicitly specifies a target version or increment level.
- When release content changes, advance exactly one patch version by default:
  `X.Y.Z → X.Y.(Z+1)`.
  For example, `1.0.5 → 1.0.6` and `0.1.0 → 0.1.1`.
- Use the plugin's latest published stable version as the baseline. Keep one
  candidate version for the same unreleased change; commits, reviews, fixes and
  repeated checks do not each trigger another increment.
- Continue the original plugin's version sequence when its ID or name changes.
  A rename, new host, new feature or incompatible change does not authorize the
  AI to choose a major/minor increment or skip version numbers.
- Depart from the default only when the user explicitly specifies a target
  version or increment level. Implementation, Git delivery and publication
  authorization do not imply permission to choose a larger increment.
- Keep preview releases opt-in. When the user requests another preview of the
  same target version without specifying a sequence, increase `preview.N` by one.
  Published versions and their history remain immutable.

Inspect the content status before preparing a version:

```sh
python3 tooling/plugin_tool.py release version-status --plugin ID
```

The read-only result reports `first_release`, `changed`, or `unchanged`, the
baseline version/revision, current version and `suggested_version`. For an external
product, run the updated ai-code tool with `--root /absolute/path/to/source`.
Verify that the baseline matches remote facts. It can come from a canonical tag
or market record; a tag reserved by an interrupted publication is not proof that
a Release is public. For unchanged content with a missing/draft Release, reuse
the reserved version to finish publication. For a public Release, recover missing
registration or skip publication when market records already match. Incomplete
local Git objects or unverified remote state are not proof of a first release.
`prepare-version` uses `suggested_version` when `--version` is omitted; an explicit
value is checked against the content rules. Preview selection remains explicit.
Artifact builds continue to use the product's pinned
toolchain; using an updated local version helper does not change that pin.

## Prepare a version with AI

Ask, for example: “Help me prepare CodeVow 1.0.3: add local version preparation
and simplify publishing.” Give the plugin and changes; a target version is
optional and otherwise follows the content check and patch rule above. The AI
drafts the English and Chinese notes and prepares the source diff for review.

Use the repository skill
[$ai-code-plugin-release](../.agents/skills/ai-code-plugin-release/SKILL.md)
to apply this flow, for example: “Use $ai-code-plugin-release to prepare CodeVow
1.0.3; review the changes before any authorized Git delivery.”

The local helper reads a nonempty UTF-8 Markdown body with `### English` and
`### 中文` sections, without a version heading. For example, the AI can write
`/private/tmp/codevow-1.0.3-notes.md` containing:

```markdown
### English

- Add local version preparation and simplify publishing.

### 中文

- 增加本地版本准备命令，简化发布流程。
```

From the repository root, preview first, then apply the local edits:

```sh
python3 tooling/plugin_tool.py release prepare-version --plugin codevow --version 1.0.3 --notes-file /private/tmp/codevow-1.0.3-notes.md
python3 tooling/plugin_tool.py release prepare-version --plugin codevow --version 1.0.3 --notes-file /private/tmp/codevow-1.0.3-notes.md --apply
```

The default command writes nothing. `--apply` updates only the selected plugin's
`product.json` version and the notes declared by `release.json`, inserting the
version section while preserving history. Identical existing sections are
idempotent. A Git checkout can revise the notes of its current untagged candidate
while retaining frozen notes and other historical sections. If the
new bytes invalidate old host evidence, the plan lists acceptance slots to reset
and a recognized generated `release/acceptance-proof.json` to remove. Private
materials and published records are preserved. All changes include old/new bytes
and hashes; host acceptance remains `unverified`. Inputs must use safe paths
without symbolic links; on macOS use a physical path such as `/private/tmp`.

The helper does not commit, push, tag, build, publish, or install. Review the
source diff and verification report, then explicitly authorize commit and push
for this change before running Actions. The root private `package.json` and
adapter templates are not plugin version sources.

## Versions and local checks

`product.json` is the sole source for plugin identity, version, hosts, publisher,
and resource allowlist. `release.json` declares notes, bilingual readmes, and
optional host evidence paths without duplicating the version. Versions are
`X.Y.Z` or `X.Y.Z-preview.N`, with no leading zeros, other suffixes, or build
metadata. Preview numbers compare numerically. The tag `ID/vVERSION` and release
kind are derived automatically.

| Version | GitHub Release | Marketplace |
|---|---|---|
| `X.Y.Z-preview.N` | Public prerelease | No update |
| `X.Y.Z` | Public stable release | Automatically synchronize after publication |

Use Node.js 22.12+, Python 3.11+, and POSIX file operations. Local checks and artifact
preparation are available independently of Actions:

```sh
npm ci --no-audit --no-fund
python3 tooling/plugin_tool.py validate --all
PYTHONDONTWRITEBYTECODE=1 npm test
npm run lint
python3 .github/scripts/check_no_dist.py --root .
python3 tooling/plugin_tool.py release check --plugin codevow --mode draft
python3 tooling/plugin_tool.py release prepare --plugin codevow --mode draft --output /private/tmp/codevow-release
python3 tooling/plugin_tool.py release verify --plugin codevow --path /private/tmp/codevow-release
```

Output directories must be absent or empty. `verify` independently rebuilds the
resource and ZIP closure from trusted source. `--previous
/path/to/verified-bundle/release.json` checks version progression against a fully
verified reference bundle. Local preparation does not publish or install.

Stable technical readiness requires clean, frozen Git source, a canonical tag,
valid public inputs, and independently verified artifacts. Host acceptance is
reported separately through `pending_acceptance`, `accepted_hosts`, and
`limitations`; pending hosts do not block technical publication. Provided evidence
and summaries still undergo strict byte verification. See the
[release evidence contract](release-evidence.md).

## Run the single Actions entry

On GitHub Actions, select **Build & publish plugins / 构建与发布插件** and run it
on **main**. Select these inputs:

| Input | Choices |
|---|---|
| `plugin` | `codevow`, `ai-agent-delegation`, `codestack` |
| `operation` | `build`, `publish` |
| `runner_mode` | `hosted` (default), `local` (dedicated macOS self-hosted runner) |
| `expected_sha` | Optional full reviewed main SHA; use the successful local build's SHA for local publish |

Version and notes come from the committed plugin source. There is no source-tag,
plan-hash, or evidence-path input.

- `build` runs checks, builds the complete release bundle, native installer ZIPs,
  download packages, and submission bundles, independently verifies them, and
  saves Actions artifacts. It performs no remote tag, Release, or marketplace
  writes.
- `publish` runs the same checks and build, creates or reuses the canonical tag,
  verifies the frozen source, uploads all Release attachments, reads their full
  bytes back, and publishes the version's release kind. For stable versions it
  automatically calls the internal reusable marketplace workflow; previews end
  at the public Release.

Publication uses `plugin-release`; marketplace deployment uses
`plugin-marketplace`. If these environments configure required reviewers, the
run pauses for their approval. A single workflow entry does not bypass those
approvals. The internal marketplace flow generates its plan and carries the plan
hash and main baseline into deployment; maintainers do not enter them manually.

These are workflow declarations, not proof of live repository settings. Before
an authorized run, inspect Actions enablement, branch/environment restrictions,
required reviewers and the acting account's permission to dispatch and approve.
An agent may prepare and dispatch within the user's authorization; a configured
environment reviewer must approve the pending deployment through GitHub. Keep
the run pending if that approval or permission is unavailable.

GitHub-hosted runners are the default. When runner capacity is unavailable, use
the [runner setup and recovery guide](release-runners.md) to switch explicitly
to `local`. The same Actions workflow then runs real checks and packaging on
the dedicated Mac, retains environment approvals, and publishes to GitHub
Release and the shared `ai-code` marketplace. It does not publish a GitHub Action
to GitHub Actions Marketplace. Runner changes and CI-only changes do not by
themselves justify a plugin version increment. The internal marketplace workflow
inherits `runner_mode` from the release run.

For a terminal hosted run with an explicit runner-capacity annotation, inspect
the read-only fallback plan, then dispatch a local **build** within the user's
build authorization:

```sh
python3 .github/scripts/release_fallback.py --repo Zack-Zz/ai-code --run-id OLD_RUN --plugin codevow
python3 .github/scripts/release_fallback.py --repo Zack-Zz/ai-code --run-id OLD_RUN --plugin codevow --dispatch
```

Replace the product and run ID with the intended release. The helper never
installs runners, cancels jobs or publishes. It only switches when the terminal
run and main still bind the same SHA, the workflow supports local mode, and the
failure is confirmed runner allocation rather than failed business checks. If
main advanced, review current main and explicitly build that SHA instead:

```sh
gh workflow run release.yml --repo Zack-Zz/ai-code --ref main -f plugin=codevow -f operation=build -f runner_mode=local -f expected_sha=REVIEWED_MAIN_SHA
```

For a legacy run whose title does not bind the product, `manual_review` requires
checking its original product and source even when capacity failure is genuine.
Then use the explicit local build above, bound to the reviewed main SHA. An
already terminal run does not need another cancellation request.

After the local build succeeds, use its exact `head_sha` for an authorized
publication; recheck main if it changed in between:

```sh
gh workflow run release.yml --repo Zack-Zz/ai-code --ref main -f plugin=codevow -f operation=publish -f runner_mode=local -f expected_sha=LOCAL_BUILD_HEAD_SHA
```

Keep the build and publish run URLs and follow both to terminal status. See the
[runner recovery guide](release-runners.md) for stopping old runs and handling
partial publication. An internal handoff prompt is available in
[Chinese](publish-handoff.zh-CN.txt); replace its target and authorization scope
before sending it to a new AI session.

## Artifacts, marketplace records, and retries

The schema 2 release bundle contains `packages/`,
`installers/ID-VERSION-HOST-plugin.zip`, `downloads/ID-VERSION-HOST.zip`,
`submissions/`, `release.json`, `SHA256SUMS`, and `release-notes.md`. Public Release
attachments include the complete `ID-VERSION-release-bundle.zip` with its checksum,
per-host download and native installer ZIPs, and release records. Submission
bundles do not imply inclusion in an official directory.

For a native single-plugin package, choose
`installers/ID-VERSION-HOST-plugin.zip`; it contains the plugin directory without
an extra local marketplace manifest. `downloads/ID-VERSION-HOST.zip` is the
development download with a local marketplace and `artifact.json`. Both outputs
are retained; public marketplace distribution uses the single-plugin installer.

`distribution.json` fixes main, the marketplace name `ai-code`, and the
latest-stable policy. Each plugin has one current stable entry. Claude Code and
ZCode use fixed Release attachments; Codex installation contents are pinned to
the actual distribution commit under `published/codex/ID/VERSION/`.
`published/index.json`, `published/releases/ID/VERSION.json`, and
`published/marketplaces.lock.json` retain the public records and ownership hashes.
The development version in `product.json` can differ from the published version.

For Google Antigravity, schema 4 bundles contain a single-plugin ZIP with the
native manifest, skills, and other registered resources. For a stable release,
the existing Git distribution flow also stages the same bytes under
`published/antigravity/ID/VERSION/`. The finalized release record binds that
directory to the distribution commit and hashes. The CLI reads the versioned
directory on `main`, and the desktop app can also use the GitHub Release ZIP.
Antigravity adds no marketplace listing to this repository. See the
[installation guide](installation.md#google-antigravity).

Public manifests are generated, not edited manually. To check them read-only:

```sh
python3 tooling/plugin_tool.py marketplace check --root .
```

For an isolated development marketplace, use `marketplace sync --output
/private/tmp/ai-code-development` with an absent or empty directory. Its name is
`ai-code-local`. `dist/` stays ignored and out of commits; public ZIPs are Release
attachments.

Same-version tags, Release assets, and published records are immutable. Changed
public bytes require a new version, even if `product.json` was left unchanged.
A rerun can reuse a matching tag and Release only after complete verification.
If the Release is public but its marketplace update failed, report both states
and rerun `publish` for that same unchanged version to resume synchronization.
The previous usable marketplace entry remains until a verified update succeeds.
If publication itself is uncertain or uploads are incomplete, inspect the remote
state before retrying; never overwrite assets, move tags, or force push. A run is
complete only after its Release and, for stable versions, marketplace records
read back consistently. Host installation and runtime acceptance remain separate.

## DSH artifacts and identity replacement

The unreleased source IDs are `codevow` and `codestack`. Their current candidate
versions are 1.0.6 and 1.0.0. Existing public records keep their old identities
until a verified replacement release is synchronized. Do not edit `published/`
or marketplace manifests to simulate that transition.

A bundle containing DSH requires release schema 3 and package index schema 3.
Both source-bound and historical verification reject older schema declarations
for DSH; legacy release formats remain valid only for products without DSH.
Its native asset is
`installers/ID-VERSION-dsh-plugin.tgz`; its qualified download is
`downloads/ID-VERSION-dsh.tgz`. Other hosts keep ZIPs. The installer has the npm
`package/` prefix and no local index or install script. Native Git installation
uses the same files under `published/dsh/ID/VERSION/`. The public format-1 plugin
index lives at `published/dsh/index.json`, with a fixed commit, subdirectory,
actual Unix-seconds publish time and matching engines. Preview releases never
enter this index.

Distribution schema 3 records `git_installs` separately for Codex and DSH.
The first marketplace commit D contains exact installation files and a closed
`published/staged/ID/VERSION.json` receipt. Public checking verifies this pending
state against its frozen source and original plan; orphan directories are
rejected. Commit C binds the actual D, updates pointers and all native listings,
then consumes the staged receipt. Remote Release verification remains a distinct
check; an offline source check does not claim it has read remote assets.

`published/index.json` schema 3 separates active `plugins` and permanent
`retired` old-to-new mappings. A stable replacement retires only its own old ID
in the same successful update. Historical records, tags and installation bytes
are not rewritten. Lock schema 2 hashes four listing files and separately hashes
the published index. Legacy schema-2 records and schema-1 receipts are verified
without rewriting their bytes. Failed publication leaves old active entries
usable; a completed retirement is repaired with a higher version of the new ID.

Real DSH Web-profile loading, explicit/automatic skill invocation, reference
reading, Reviewer restrictions, long conversations and lifecycle still require
separate evidence. See the [migration guide](migrations/2026-10-27-plugin-identities.md).

## Register a release from an external repository

The central market may register a product from a separately maintained public
repository. `catalog.json` continues to list only local products. Distribution
schema 5 binds each external product ID to its source repository, registered
product path, allowed hosts, and trusted full ai-code toolchain revisions.
The initial binding for `codex-plugin-any` is `Zack-Zz/codex-plugin-any`,
`plugins/codex`, and Claude Code, ZCode, and Antigravity. Local, external, and
retired identities must not conflict. The source product must include its
`release/toolchain.lock.json` in common package resources. The lock has exactly
`repository` (`Zack-Zz/ai-code`) and `revision` (an allowlisted full commit).

The source repository publishes and reads back its stable Release first. It then
dispatches [Register external plugin release](../.github/workflows/register-external-release.yml)
on central **main**, with five public-fact string inputs and a runner choice:

| Input | Required fact |
|---|---|
| `plugin`, `version` | Registered product ID and stable source version |
| `release_id` | Public source Release ID |
| `source_sha` | Full frozen source commit, reachable from source main |
| `bundle_sha256` | SHA256 of the downloaded complete release bundle ZIP |
| `runner_mode` | `hosted` (default) or `local`, for both plan and protected deploy |

Maintainers can use the same workflow and fields to repair a missed notification.
For runner recovery, preserve all five public facts and follow the
[runner recovery guide](release-runners.md); do not restart source publication
solely because a central job lacks a runner.

After the old registration is terminal, an authorized local recovery uses the
same verified receipt fields:

```sh
gh workflow run register-external-release.yml --repo Zack-Zz/ai-code --ref main -f plugin=codex-plugin-any -f version=VERSION -f release_id=RELEASE_ID -f source_sha=SOURCE_SHA -f bundle_sha256=BUNDLE_SHA256 -f runner_mode=local
```

The notifier needs a short-lived token from a GitHub App installed on the central
repository with Actions write permission. The producer workflow uses
`MARKETPLACE_APP_ID` as an Actions variable and `MARKETPLACE_APP_PRIVATE_KEY` as a
secret available to its `plugin-release` notification job; the token is generated
at runtime and scoped to central `ai-code`. Check the actual installation,
permissions and variable/secret presence through authorized settings access;
workflow YAML alone does not establish them. Do not print or request private
keys or access tokens in chat. The source `GITHUB_TOKEN` alone does not
authorize dispatch to another repository. Enabling Actions, installing the App,
and configuring the `plugin-marketplace` environment are integration prerequisites;
local tests do not establish those settings or trigger a publication.

The read-only job resolves repository and product ownership from trusted central
configuration. It downloads the public bundle and every standalone asset, checks
the Release ID, tag, source commit and digest, and verifies the complete bundle
and individual packages with the source's allowlisted frozen ai-code toolchain.
External source files are data; market write steps run central control code.
No notification URL, script, branch, or input can choose the market destination.
Toolchain workers receive no GitHub write token.

New records retain `repository` for source **S** and add `market_repository` for
the central repository, plus the frozen `toolchain` and `bundle_sha256`. Market
baseline **B**, installation commit **D**, and catalog commit **C** belong to the
central repository. C is returned in the deployment result after final readback.
Old same-repository records and schemas are read without rewriting their bytes.
Source S is checked against source main; it is never compared as an ancestor of B
in the unrelated central Git history.

The plan binds the central base and its full hash. Deployment is protected by
`plugin-marketplace` and shares a serialized `queue: max` concurrency group with
local releases. It stages versioned installation bytes and a receipt at D,
reads them back, then writes the records, pointers, and native listings at C.
The previous usable listing remains in place until C succeeds. A retry after D
replays the original base configuration and receipt, rechecks each pending
Release in its own source repository, and creates a fresh reviewed plan from
current main. A changed main base requires a new plan/run. A changed trusted
configuration requires a new run from current main.

Identical public facts return `already_deployed`; an older verified notification
returns `superseded` without moving the latest pointer. Changed same-version
Release IDs, source commits, installer bytes, toolchain locks, or bundle hashes
are rejected. After an uncertain final readback, rerun the same notification:
central rechecks the formal record, native listings, and pinned bytes before
reporting success. Never move a tag, overwrite an asset, or force push to repair
an immutable-version conflict.

For offline checks, provide fetched source objects explicitly:

```sh
python3 tooling/plugin_tool.py marketplace check --root . --source-root https://github.com/Zack-Zz/codex-plugin-any=/path/to/codex-plugin-any
```

The source checkout needs the recorded tags/commits and `origin/main`; central
needs its recorded B/D commits and all allowlisted ai-code toolchain objects.
Missing objects report the required repository and SHA. CI obtains configured
public source objects read-only through `register_external_release.py
--check-market`. Before switching producer toolchains, add the new trusted full
revision centrally and retain old revisions so historical releases remain
verifiable. Release publication, central registration, native installation, and
official directory inclusion remain separate acceptance results.
