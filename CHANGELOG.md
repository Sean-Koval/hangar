# Changelog

## Unreleased

## v1.0.0-rc.1: the suite 1.0 release candidate

The release candidate for suite 1.0 (KAN-141, KAN-239). It carries everything merged since v0.2.0, with the
entries that were waiting in `changes/`.

### Before you upgrade

**Four surfaces are removed** (KAN-217, decided on KAN-84). A hangar that still sets one of their settings refuses
to start, naming it and [the upgrade note](docs/upgrading.md#removed-surfaces). Stored with `hangar config`, it isn't
applied, `hangar config set` refuses it and `hangar doctor` fails until `hangar config unset` clears it.

| Removed | Routes, flags and files | Settings |
| --- | --- | --- |
| The A2A endpoint (`a2a.py`) | `POST /a2a`, `GET /.well-known/agent-card.json` (now 404); `a2a_agent_card` in `GET /api/connect` | `HANGAR_A2A_ENABLED`, `HANGAR_A2A_DEFAULT_REPO`, `HANGAR_A2A_POLL_SECONDS`, `HANGAR_A2A_MAX_WAIT_SECONDS`, `HANGAR_A2A_MAX_REQUEST_BYTES`, `HANGAR_A2A_MAX_PUSH_CONFIGS`, `HANGAR_A2A_MAX_STREAMS_PER_OWNER` |
| The E2B-compatible API (`e2b_api.py`) | `/e2b/*` (now 404) and its sandbox URLs (`api.<domain>`, `sandbox.<domain>`, `<port>-<id>.<domain>`); the `sandboxes` token scope (`hangar token create --scope sandboxes`); `deploy/k8s/e2b.yaml` (its NetworkPolicy moved to `deploy/k8s/preview-network.yaml`); the acceptance check `e2b`; `scripts/bench/e2b_router.py` | `HANGAR_E2B_API_PATH`, `HANGAR_E2B_API_DOMAIN`, `HANGAR_E2B_TEMPLATES`, `HANGAR_E2B_TRUSTED_ENVIRONMENTS`, `HANGAR_E2B_MAX_TIMEOUT_SECONDS`, `HANGAR_E2B_MAX_SANDBOXES_PER_OWNER`, `HANGAR_E2B_RATE_PER_MINUTE`, `HANGAR_E2B_RATE_BURST`, `HANGAR_E2B_CREATE_PER_MINUTE`, `HANGAR_E2B_CREATE_BURST`, `HANGAR_E2B_MAX_STREAMS_PER_SANDBOX` (preview ports: `HANGAR_PREVIEW_MAX_STREAMS_PER_SANDBOX`, 256) |
| The GitHub Projects door (`ghprojects.py`) | `projects_v2_item` deliveries are ignored; the `ghprojects` plugin and `ghproject` tracker; startup redelivery from organization webhooks | `HANGAR_GITHUB_PROJECTS` |
| The deprecated `gemini` harness (Gemini CLI) | `harness: gemini` and its lock entry; `hangar connect gemini` (an MCP client) stays | none |

`sandbox_router.py` stays, trimmed to the proxy preview ports use. The `e2b` provider stays, experimental and outside
1.0 ([docs/microvm.md](docs/microvm.md)). Jobs recorded with the `a2a` or `github-projects` source still load.

**This release enforces #123–#125 with no way back** (KAN-74, #223). The safe release's warn switches are gone, and
`HANGAR_INTAKE_POSTURE=off` with them. A hangar that still sets one breaks on deploy
([the steps](docs/releases/enforce.md#before-you-upgrade)):

1. **Store an API key for every harness jobs use**, e.g. `hangar cred add codex-api --harness codex --kind api_key
   --file openai-key.txt` (`--team` for work no person owns). A job on a subscription login (a ChatGPT sign-in, Claude
   Pro or Max) is refused, naming the key to add.
2. **Turn on the git gateway and the egress proxy**, if `HANGAR_INTAKE_POSTURE=warn` is set.
3. **Remove `HANGAR_SUBSCRIPTION_LOGINS` and `HANGAR_INTAKE_POSTURE`** from `hangar-site`, `.env` and
   `hangar config` (`hangar config unset ...`), then run `hangar doctor` on v0.2.0 until it is green.

| Removed | Set in the environment | Stored with `hangar config` |
| --- | --- | --- |
| `HANGAR_INTAKE_POSTURE=warn`, `off` | hangar refuses to start, naming the switch and the fix | not applied (hangar enforces); `hangar doctor` fails with the same words |
| `HANGAR_SUBSCRIPTION_LOGINS=any` | the same | the same |

People's own interactive sessions and sandboxes keep using their own subscription logins, with a warning, as before.

**E2B refuses `ask`, `deny-risky` and `governed` turns by default** (KAN-189). Run them on Docker, or set
`HANGAR_UID_SPLIT=auto` to keep the old warning, which `hangar doctor` flags
([why](docs/security/e2b-driver-user.md)).

**A Jira ticket labelled `exec:agent` or `lane:agent` needs an allow-list** (KAN-480). hangar starts its job only
when a listed person added the label and moved it to the trigger status, by the issue's changelog. Without
`HANGAR_JIRA` `agent_release.people`, such a ticket is refused with a comment
([docs/intake/agent-release.md](docs/intake/agent-release.md)).
- **IAP sign-in needs allowed domains** (KAN-556). Breaking for IAP installs: `HANGAR_SSO_MODE=iap` now refuses to
  start without `HANGAR_SSO_ALLOWED_DOMAINS`, and serves Workspace accounts only, so an install behind IAP with
  consumer Google accounts or Identity Platform (no `hd`) can't use IAP mode. IAP's header doesn't say whether
  Google checked the email, so sign-in is held to a Workspace account (`hd`) of an allowed domain. Set the domains
  before upgrading. The console now checks the domain and the Google account (`sub`) on every request too, so a
  console session bound before the upgrade from outside those domains stops working. Its CLI and service tokens
  keep working until the binding's last check goes stale; review IAP bindings made before the upgrade.
  [Single sign-on with IAP](docs/security/sso-iap.md).

### Added

- **Agents act under their own identity** (KAN-497). `hangar env local up` and `check --release-config FILE` refuse
  to start when the agent's Atlassian credential (`ATLASSIAN_MCP_AUTHORIZATION`) belongs to an account on
  `agent_release.people`, read with Jira's `myself`, or when `GH_TOKEN`'s login (GitHub `GET /user`) is on the new
  `agent_release.github_people`. How to create the accounts:
  [docs/environments/agent-identity.md](docs/environments/agent-identity.md).

- **`hangar env local` runs the agent CLI** (KAN-496). The baked harness's pinned CLI is first on `PATH`, and the
  spec's MCP servers are written into its config in the container at start. `check` adds an agent probe:
  `claude -p` must answer with `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY`
  ([docs/environments/local-run.md](docs/environments/local-run.md)).

- **`hangar env local`** (KAN-472): run an environment spec on your computer with hangar's own image build and egress
  policy, moved here from team-harness. Its egress sidecar (`egress_sidecar.py`, pinned by digest) shares the rule
  match and address checks with the egress proxy, and refuses every DNS query
  ([docs/environments/local-run.md](docs/environments/local-run.md)).
- **`hangar trace import TRANSCRIPT --out DIR`** (KAN-338): a Claude Code session hangar didn't run, offline, as
  `events.jsonl` (hangar's events, through its own parser) and `trace.json` (a `hangar.trace/v1` session export). It
  reads a local transcript with its subagents' transcripts, a cloud session's events or stream-json
  ([docs/api/trace-import.md](docs/api/trace-import.md)). A turn's usage sums its `result` lines; a cloud session's
  messages carry a streamed, short output count.
- **Per-call usage and subagent links in Claude Code events** (KAN-338). Each `usage` event carries its model call's
  own tokens (`call_*`, with the 5-minute and 1-hour cache writes) and `message_id`; a subagent's events carry
  `parent_id`. The trace adds a `model.call` span (`chat {model}`) per response and hangs a subagent's steps under its
  `subagent` span.
- **Recovery drills** (KAN-143): `scripts/ops/drill.py restore` backs the database up, loses the disk, restores the
  latest backup into a clean data directory and checks every row, record, secret and pin set came back, with the time
  to restore. `scripts/ops/drill.py upgrade --from v0.2.0` rehearses the upgrade to this checkout and both rollbacks
  (in place, and by restoring the pre-upgrade backup). Both run on a copy (`--data-dir`) or a seeded database, never
  on the install. The runbooks: [Backups and recovery objectives](docs/runbooks/recovery.md) (each store, RPO 24 h,
  RTO target 30 min) and [Recovery drills](docs/runbooks/drills.md), with the first results.
- **Release checklist** (KAN-145): `scripts/release_check.py vX.Y.Z` checks a tag against `pyproject.toml` and
  `CHANGELOG.md`, as flightdeck's does. `release.yml` now runs the checklist before it builds: the tag is on main,
  `ci.yml` passed on its commit, the version and changelog match, and the upgrade drill from the previous tag
  (KAN-143) passes. The steps are in [release notes: making a tag](docs/releases/README.md#making-a-tag).
- **A task's own grader** (KAN-192, [docs/jobs/experiments.md](docs/jobs/experiments.md#grading)). An experiment task
  may carry `grader`, which replaces the experiment's for that task's trials and its base check: its own command and
  its own 64 files and 1 MB, with 16 MB across the experiment. With no experiment grader, every task needs one. One
  canary covers every grader. A task's own grader is part of its trial-cache identity and is pinned on its task in a
  pin set (`tasks.<id>.grader_digest`); `POST /api/trials` runs a task's own grader only when its pin set pinned it.
  Tasks without one keep their digests and pin set ids.
- **A task's own files** (KAN-192, [docs/jobs/experiments.md](docs/jobs/experiments.md)). An experiment task may carry
  `workspace`, its files in place of a repo (500 files, 1 MB; 16 MB across the tasks). hangar commits them, so the
  same files always give the same commit, keeps the commit as a bundle under the data directory and pins it as the
  task's base (`pins.tasks.<id>.workspace`). Each trial and grader sandbox clones it with no remote, so isolation and
  grading work as for a repo. The files are part of the task's trial-cache identity; tasks without them keep their
  digests. `POST /api/trials` runs a workspace task only when its files make the commit its pin set pinned.
- **The live intake check** (KAN-27): `scripts/acceptance/intake_live.py` walks one real Jira ticket through intake on
  the deployed hangar. A person moves the ticket when asked. It checks for exactly one job for the mover, no duplicate
  after a second move while that job is open, and a succeeded job with a draft PR whose title and `Jira:` line carry
  the key. `preflight` spends nothing. The checklist is [The live intake check](docs/runbooks/intake-check.md).
- **The harness contract runs nightly** (KAN-275). `harness-contract.yml` now also runs at 06:41 UTC, on changes to
  `govhook*.py`, and runs the real-CLI tests in `test_codex_plugins.py` and `test_modelgw.py`. It installs the locked
  CLIs with their checksums and uses no model key. A failed nightly run opens, or comments on, one issue labelled
  `harness-contract`.
- **What a command wrote and ran** (KAN-287, [docs/api/shell-facts.md](docs/api/shell-facts.md)). A shell call's
  event now carries `writes`, `runs` and `probe`, read from the whole command before its 200-character preview is
  clipped: the files it writes (redirects, `tee`, `sed -i`, `cp`/`mv` targets, a diff fed to `git apply`, Python
  writes in a heredoc), the programs it runs (`git status`, `python -m pytest`, past `uv run` and `timeout`) and
  whether its test runs only asked for a version, help or test list. A file tool's event carries `writes`. Trace
  spans get `hangar.shell.writes`, `.runs` and `.probe`; older events are read from their preview.
- **Claude Code on Vertex AI** (KAN-291). A Google service-account key stored for Claude Code
  (`hangar cred add NAME --team --harness claude-code --kind generic --file key.json`) runs Claude Code on Vertex AI,
  billed to the key's project or the environment's `ANTHROPIC_VERTEX_PROJECT_ID`, in `CLOUD_ML_REGION` (default
  `global`). It is an API-key-class login, so jobs take it. A sandbox with it, or whose environment sets
  `CLAUDE_CODE_USE_VERTEX`, may reach Vertex AI's endpoints and nothing more of Google's. Adding a Vertex key
  doesn't move existing work: beside another Claude Code login it is used only where an environment names it. An
  environment that names both is warned; a `model_gateway: record` sandbox keeps the gateway.
  `hangar doctor`'s `claude on vertex` line checks each key with one call that reaches no model. Vertex model ids
  are priced in `/api/usage`. [Claude Code on Vertex AI](docs/team/vertex.md).
- A Jira-started job gets the Confluence pages its ticket links to (KAN-293): remote links, the description and
  comments by linked people. hangar reads them on the control plane with the Jira site's token, never off that site,
  and only when the person who started the job can read them too. They become untrusted `confluence-<id>-<slug>.md`
  context files: 5 pages, 50,000 bytes each; child pages noted, not named or read. `jira-<key>.md` says which file each link
  became or why it wasn't read. Search in configured spaces is off by default. Data Center links are listed, not
  read. See docs/intake/confluence.md.
- **Single sign-on, off by default** (KAN-294). `HANGAR_SSO_MODE=oidc` signs the console in through the team's
  identity provider (Google Workspace, Okta or Entra ID) with PKCE, into an `HttpOnly`, `SameSite=Strict` session
  cookie; `hangar login --sso` gets a CLI token the same way. `HANGAR_SSO_MODE=iap` checks Google IAP's signed header.
  Removing someone at the provider, or from `HANGAR_SSO_REQUIRED_GROUP`, revokes their tokens at the next recheck,
  and the relay, Tower passports, Slack, GitHub and Jira stop acting for them. With SSO on, the tokens of people
  who never signed in through it stop too, unless `HANGAR_SSO_REQUIRED=false`.
  The admin and bootstrap tokens stay for break-glass, and `hangar doctor` warns after one is used.
  [Single sign-on](docs/security/sso.md).
- **Data handling for a company install** (KAN-296, [docs/security/data-handling.md](docs/security/data-handling.md)).
  Audit entries are chained with an HMAC whose key is in the vault, and `hangar doctor` verifies the chain; each log
  line carries its `seq` and `hash`. The audit table has its own retention, `HANGAR_AUDIT_RETENTION_DAYS` (400).
  `hangar admin purge --person ID` deletes what hangar holds about a person and keeps their audit entries under a
  stable pseudonym. `hangar admin export --job ID` writes one archive for review. The `hangar-workload` Terraform
  module offers the same locked audit sink as the owner's cluster (`enable_audit_export`).
- **`hangar trace import --all` imports a whole Claude Code projects folder** (KAN-345), one directory per session,
  with `--since` and `--repo` to narrow it. `index.json` makes it incremental: a second run writes nothing and says
  so, and a grown session is imported again. A session whose branch starts with a Jira key (`KAN-35-apply-atomic`)
  carries `hangar.ticket.key`, as hangar-run sessions do, with `hangar.git.branch` and `hangar.repo.dir`.
  [A whole folder](docs/api/trace-import.md#a-whole-folder-again-and-again).
- **`hangar doctor --local` checks a laptop before any server** (KAN-351), with no login. Its only network calls are
  one HTTPS request per host. It covers Python and uv, which container runtime answers (Docker Desktop's licence is a
  `!`), the port, and a TLS-inspecting proxy without `HANGAR_EXTRA_CA_BUNDLE`. It also checks reachability of
  github.com and the harnesses' hosts, whether jobs would find an API key, and that `hangar trace import` works
  offline. `hangar up` runs it first and stops on a ✗.
  [Before a server](docs/team/doctor.md#before-a-server-hangar-doctor-local).
- **`hangar trace import` names the team harness** (KAN-353). A session's `.claude/team-harness.json`, in its project
  or, for a directory inside the importer's home, `~/.claude`, sets each turn's `hangar.harness` and its revision,
  channel and digest, so flightdeck's specs for that harness apply. It is read only when the session's directory is on this computer; `--manifest PATH` and
  `--no-manifest` override it ([docs/api/trace-import.md](docs/api/trace-import.md#the-team-harness)).
- **An MCP call's preview keeps the fields that name its target** (KAN-353), like a Jira issue's `summary`, ahead of a
  long description, as a JSON object. This holds for hangar's own Claude Code runs and for imports.
- **`hangar doctor` compares the audit table with the audit bucket** (KAN-541). With `HANGAR_AUDIT_BUCKET` set to the
  locked audit bucket's view, a new `audit bucket` line reads the bucket's audit lines of the last 30 days. It fails
  when the table stops short of the newest `seq`, holds an entry with another `hash`, or the bucket holds one entry
  twice with different links: rows cut from the end, a reset table, or a restore from an older backup written past.
  Unset or unreadable, the line says "not run", never ok. The Terraform audit export grants hangar
  `roles/logging.viewAccessor` on that one view and outputs `audit_view`; `deploy/gke/up.sh` sets the variable.
  [Doctor's comparison](docs/security/audit.md#doctors-comparison).
- A Jira project can attach a versioned standards skill to marked jobs. Hangar validates the configured digest, delivers its full text in the agent prompt, and records the applied skill on the job. See [Jira intake](docs/intake/jira.md).

### Changed

- **Thaw resolves older revisions from release copies** (KAN-477). For a harness with `releases/`, `name@rN`,
  a digest or a channel that isn't the current lock comes from `harnesses/<name>/releases/rN/`, never git history.
  A squash merge can't lose or change what `stable` runs. A harness without `releases/` still falls back to history.
- **Cost reporting for a team** (KAN-300). Weekly metrics and `GET /api/usage` report cost per verified PR next to
  cost per merged PR. Repo policy `max_usd_per_month` and `HANGAR_PERSON_MAX_USD_PER_MONTH` hold new jobs like the
  daily caps. `hangar usage export --month YYYY-MM --by person|repo` (`GET /api/usage/export`, admin) writes a
  chargeback CSV. See [Cost reporting](docs/cost-reporting.md).
- **`deploy/gke/up.sh` refuses a `-dirty` image** (KAN-172), as Tower's deploy does. Uncommitted changes to
  `src`, `envs`, `envd`, `pyproject.toml` or the `Dockerfile` stop it before any cloud call, listing the files. Pass
  `--allow-dirty` or set `ALLOW_DIRTY=1` (which `hangar up --gke` passes through) to deploy them; a `-dirty` image
  is then rebuilt every time instead of reusing an older build under the same tag.
- **How far production is behind main** (KAN-216). `hangar doctor` (`production lag`) and the Fleet page show the
  deployed commit, its tag, and the commits and days it is behind `main`, from GitHub with hangar's own token ("unknown"
  without one). A new `deploy-lag` alert (a ticket) fires past `HANGAR_DEPLOY_LAG_ALERT_WORKING_DAYS` (2) while the
  infra is up; `terraform apply` adds it. [A deploy waiting too long](docs/runbooks/deploy.md) names the approvers and
  how to reject a stale run.
- **`pr.merge` carries outcome labels** (KAN-232, [docs/api/outcome-labels.md](docs/api/outcome-labels.md)): the
  agent head, the merge commit, the agent's diff lines, how many of its added lines the merge kept, human commits on
  the branch and review rounds, read from GitHub before the event goes out. Added within `hangar.job_event/v1`.
  Follow-up: the merged diff and human commits are the PR's own, so an update from main or a rebase isn't a human
  edit, and an owner's fix counts though hangar pushes as the owner. Long lists are paged, a capped one is named in
  `outcome_truncated`, and the labels are read as the GitHub App, with backoff, off the upload loop.
- **`evals/` is gone** (KAN-86, #145). The semver kit moved to flightdeck: the task to `tasks/smoke/semver/`, the
  process metrics and rule labeller to its data plane. hangar's experiment tests grade
  `tests/fixtures/experiments/semver-mini/`, five of its hidden cases.
- **No setting relaxes the intake posture or interactive-only subscription logins** (KAN-74). `posture.py` and
  `teamcreds.py` drop the `warn`, `off` and `any` paths, with the `posture.warn` event, audit entry and review-packet
  line. `hangar config set` refuses the removed values. A job's sandbox is automated even when its caller names
  `interactive`.
- **The refusal names the key to add**: an OpenAI API key for Codex, an Anthropic one for Claude Code, a Gemini one
  for Antigravity, each with its `hangar cred add` command. So does the doctor's **subscription logins** check.
- **GKE ships with allowlist egress (KAN-174, L-9).** `deploy/k8s/config.yaml` and `deploy/kustomize/base/config.yaml`
  set `HANGAR_EGRESS_DEFAULT: "allowlist"`, so an environment without its own `egress.mode` reaches only its harness's
  model API, the package mirror (pip, uv, npm, Go), crates, its MCP servers, the repo through the git gateway, and
  hosts an owner approved. Vertex AI's global endpoint (`aiplatform.googleapis.com`) joins Google's harness hosts.
  `hangar doctor` names the environments the default decides and the hosts sandboxes were refused in the last 24
  hours. Docker keeps `open`. [docs/security/egress-default.md](docs/security/egress-default.md)

  **Before you upgrade:** on GKE, every shipped environment (`bare`, `base`, `python`, `node`, `go`, `polyglot`,
  `claude-python`, `codex-node`, `example-repo`, `hangar`, `hangar-jobs`, `minimal`) and every environment of yours
  that doesn't set `egress.mode` becomes `allowlist`. Jobs that fetch from GitHub directly (`gh`, `pip install
  git+https://github.com/…`, release downloads), download toolchains or browsers at run time, use Maven, Poetry's own
  sources or conda, run `uv sync --frozen`, or call a regional Vertex AI endpoint are refused. Running sandboxes keep
  their open network until they end; resumed sessions, forks and warm sandboxes come back proxied. To keep one
  environment open, give it `egress: {mode: open}`; to keep all, set `HANGAR_EGRESS_DEFAULT: "open"` in your overlay's
  `hangar-site` ConfigMap (a ConfigMap key wins over `hangar config set`).
- **`approvals: governed` asks Tower** (KAN-79, [docs/governed-approvals.md](docs/governed-approvals.md)). The calls
  the `deny-risky` rules or the taint gate flag go to Tower as `tool.call`; the rest run at once. Egress and secret
  requests go as `egress.request` and `secret.request`. Per kind, `shadow` records Tower's dry run beside hangar's
  answer and `enforce` lets Tower decide, failing closed. `HANGAR_UID_SPLIT=required` refuses `governed` like `ask`.
- **Break-glass: `hangar governance local`** (KAN-33, spec 0015 §7,
  [docs/runbooks/break-glass-tower.md](docs/runbooks/break-glass-tower.md#break-glass)). One admin starts it
  (`--until`, at most 24 h, `--reason`), a second admin confirms it, and it ends on its own or with `--end`. While it
  is active and Tower can't answer, an admin's approval of a job release or landing in `enforce` is decided by
  hangar's rules; a Tower that answers still decides. Every step and decision is audited and kept for replay, and
  `hangar doctor` warns while it is on.
- **A per-sandbox passport for the Tower hook** (KAN-33, #174,
  [docs/governance-hook.md](docs/governance-hook.md#the-key)). `HANGAR_GOVERNANCE_HOOK_AUTH=passport` (the default
  stays `key`) writes the sandbox's own passport as the run's hangar-owned key file instead of the shared agent key:
  its token (`sub: hangar:env:<env>`, its person and their linked email) exchanged at Tower's token endpoint, checked,
  and renewed by the refresh loop while the run lasts. The agent still can read it (the hook runs as the agent).
- **Tower passports on the job API** (KAN-33, #174, [docs/tower-passports.md](docs/tower-passports.md)).
  `HANGAR_JOB_PASSPORTS=on` (off by default) accepts a Tower passport as the bearer on `/api/jobs*`, as the person
  its `person:<email>` names (linked by email) or an agent listed in `HANGAR_JOB_PASSPORT_AGENTS`. The signature,
  issuer, audience (Tower's own: `<issuer>/mcp` or `<issuer>`), expiry and act chain are checked against Tower's JWKS; refusals answer 401 and are audited
  `passport.refused`. A passport holds the `jobs` scope only and never approves a job. hangar's tokens are unchanged.
- **Tower sees GitHub accounts by login** (KAN-33). Requesters and signers of job releases and landings are sent as
  `github:<login>`, beside the person (found by the account's numeric id, never the login) and the email linked to
  them; only an id with no login is sent as `github-id:<id>`, which Tower maps to nobody.
- **The managed Tower hook** (KAN-78, [docs/governance-hook.md](docs/governance-hook.md)). `governance.hook: required`
  in an environment, or `HANGAR_GOVERNANCE_HOOK=required`, runs Claude Code turns with hangar's PreToolUse hook in its
  own `--settings`: it asks Tower's `/hooks/claude-code` before every call and fails closed. The driver then keeps
  only its `deny-risky` rules, so a call never raises two approvals. The script's digest is checked at each turn's
  start and kept in the manifest. Turns are refused where the agent could remove the hook: GKE, E2B, Docker without
  the uid split, and Codex.
- **`HANGAR_UID_SPLIT` unset means `required` on E2B** (KAN-189, security review H-1). An E2B sandbox is one microVM
  with one user, so the driver would share the agent's user. Docker and Kubernetes keep `auto`. The doctor's **uid
  split on e2b** check warns on an explicit `auto` or `off`. A second user inside the microVM is KAN-200
  ([docs/security/e2b-driver-user.md](docs/security/e2b-driver-user.md)).
- **Self-review: a blocking AI review gets one auto-fix round before a person looks** (KAN-228,
  [docs/ai-review.md](docs/ai-review.md#self-review-before-a-person-looks)). With `ai_review: hangar` and the new
  `self_review: true` (default false), the PR opens as a draft, with no inbox item or review-capacity count, until
  its review is in. An independent `blocking` verdict starts one round on the job's session, inside its budget. The
  review of its push ends the wait whatever it says; then the PR is marked ready. Weekly cost per merged PR now
  counts every review's passes, not only the last review's.
- **The AI review keeps only confirmed findings** (KAN-230, [docs/ai-review.md](docs/ai-review.md)). Each finding
  has a `severity` and `evidence`. A second pass on the `balanced` policy, within the same `ai_review_budget_usd`,
  keeps one only with a reproducing command or a quoted diff line. At most `ai_review_inline_max` (default 5, was 20)
  inline comments go out, most severe first, and the packet counts the rest. It fails closed: `blocking` becomes
  `comment` only when the check ran and dropped every major or critical finding. A quote must be an added line of
  the finding's own file near its line; a command is marked unverified. The check reads the reviewed head.
- **A status answer about another approval fails closed** (KAN-174, L-1). When Tower answers a status check with a
  different approval id, hangar treats it as a contract failure, not a decision.
- **Auto-fix merges the base into a job's PR when it conflicts** ([docs/jobs/conflicts.md](docs/jobs/conflicts.md)).
  When any PR merges, hangar checks its other open PRs on that base. One GitHub marks `dirty` gets a round: the agent
  merges the base in, resolves the conflicts, reruns the check, and hangar pushes without force. `autofix` gains
  `conflicts`, on by default.
- `hangar.shell.ops` finds more test runs (KAN-279): inside loops and conditions (`for f in a; do pytest $f; done`),
  past a wrapper flag's value (`uv run --project svc pytest`) and in test or CI scripts run by `sh`, `bash` or their
  path (`bash scripts/ci/verify.sh`). A runner asked only for `--version`, `--help`, `--collect-only` or its test list
  is no longer a test run. Behavior specs, digests and step labels keyed on `test` see the difference.
- Spend guardrails are on by default (KAN-290): the owner deploy and the company overlay set a $5 job budget, a $25 a
  person a day cap, a $500 a person a month cap and a new $50 a repo a day default (`HANGAR_REPO_MAX_USD_PER_DAY`;
  amounts decided on KAN-536). hangar DMs the person and the admins when a person's or a repo's daily cap is 80% and 100%
  spent (`HANGAR_SPEND_ALERT_AT`), logs `event=spend_cap` for the new `spend-cap-80` and `spend-cap-100` Cloud
  Monitoring alerts, and counts `hangar_spend_cap_alerts_total`. `hangar doctor` now fails on a Kubernetes deploy
  with no budget. Env-setup jobs keep their own $30 budget. See docs/team-scale/spend-guardrails.md.
- A job budget is a ceiling: only an admin may ask for more than the repo policy's or the deploy's, and a new job's
  budget is lowered to what is left of its person's and repo's caps.
- **Jira comments can't pass for trusted ones** (KAN-292). In `jira-<key>.md`, each comment's body, the description,
  the parent's description and each attachment are fenced so their text can't close the fence. Names, summaries and
  file names sit on one line in inline code, after hangar's trust label. A comment is trusted only when its author
  and its last editor are both linked to hangar people. Comments only a group or role can see, and service-desk
  internal notes (`jsdPublic: false`), are left out, with a count, and their Confluence links aren't read.
- A hook script now moves `harness_digest` (KAN-374). When a settings file pins its sibling native files with
  `env.HARNESS_NATIVE_DIGEST` (the team harness writes it), the turn manifest checks the pin: a hook script that
  doesn't match gives the settings file's hooks a digest no lock holds, so the turn reports drift. Freeze refuses
  such a turn, and `hangar harness check` fails a harness whose scripts changed under the pin. A settings file
  without the pin keeps its digest, so existing locks and channels keep their identity. See
  docs/harness-lock/hook-scripts.md.
- **Break-glass needs two people, not two tokens** (KAN-554). hangar now records who could hold each token: its
  person, plus whoever held the token that minted it. Confirming break-glass needs a token no one could hold together
  with the starting token, so an admin can no longer confirm with a token they minted for another admin. Confirm
  with your own single sign-on (`hangar login --sso`) or a token minted on the server's host
  (`hangar token create --person <you>`).
- **Do this before you need break-glass:** tokens minted before this release can't start or confirm it, admin tokens
  included. Each admin signs in once with `hangar login --sso` or gets a host-minted token, and checks it with
  `hangar governance status`. [Break-glass](docs/runbooks/break-glass-tower.md#break-glass).
- **The driver sidecar's probe and the local runner keep the agent out** (KAN-555). The sidecar probe runs
  `/bin/sh`, never a `sh` found through the agent's `PATH`, so a planted `~/.local/bin/sh` can't answer it. The
  relay starts only with a `python3` from a system directory whose library path and links the agent can't change,
  and the probe's user ids must match the pod's spec, which may not run the agent as root. Sandboxes probed before
  are probed again. `hangar env local` gives its internal network's bridge no IPv4 address and the agent no IPv6 or
  raw sockets, so the agent can't reach services on your computer; `check` fails if anything there answers or
  refuses.
  On Docker Desktop, `check` also tries Desktop's address for the Mac or Windows host. A probe whose `python3`
  lists no library directories is refused.
- **Only the driver speaks for hangar in a run log** (KAN-556). The harness's stderr now reaches the log a whole line
  at a time, and a line hangar would read as one of the driver's `hangar.*` events is kept with a prefix, on stderr
  as on stdout. The test is the parser's own, so a line padded with a Unicode space, or nested deeper than the
  sandbox's Python parses, no longer slips through. The driver signs its events with the run's key: hangar reads no
  unsigned `hangar.*` line of a live run as an event, even when the key won't open, and a tree counts as trusted
  only with a valid signature. A harness that fills its stderr pipe no longer stalls a long prompt. A split run's
  log tail is read as hangar's user, not through the agent's container. A turn still running on the old driver
  when hangar upgrades loses its approval requests from the log; without the uid split they time out and are
  denied, so let live turns finish first. [How steering works](docs/steering/how-it-works.md#trees).
- **The audit sink keeps only real audit lines** (KAN-556). `hangar serve` now writes each log record as one entry:
  every line after a record's first starts with `| `, uvicorn's lines, warnings and uncaught exceptions included,
  and a line over 16,000 bytes is cut into such lines before the container runtime splits it. The audit sink's
  filter in `deploy/terraform/gke/audit.tf` and `modules/hangar-workload/audit.tf`, and the read command they print,
  are anchored at the start of the line. A sandbox's output quoted in a warning can no longer put a line that looks
  like an audit record into the locked bucket. An audit record over 16,000 bytes now reaches the bucket cut short
  (its first piece only); the database keeps it whole. Run `terraform apply` to update the sink.

### Fixed

- The team harness checkout an older, root-run image left in `/data` works again under the non-root image
  (KAN-170). git refused it as "dubious ownership", so `hangar doctor` failed its harness repo check and the
  deploy rolled back. hangar now trusts that one checkout per git call.
- Git plugin mirrors in `/data/plugin-git` that a root-run image made get the same fix (KAN-307). Before it, an
  environment with a git plugin failed to build with "has no commit" after the upgrade. A new test runs every git
  cache on the data volume as a foreign owner, and fails on a raw git call in the control plane.
- The deploy's session acceptance check clones `HANGAR_ACCEPT_SESSION_REPO` (a variable of the `production`
  environment), else hangar's own repo, instead of octocat/Hello-World. The gateway reads it as the GitHub App,
  so it needs a repo the App is installed on.
- A deploy whose new pod never gets Ready now says why. Before `deploy.yml` rolls back, it prints the new pods'
  state, events and last 150 log lines, with token-shaped strings masked because the repository is public. The
  deploy account's Role gains read-only `get` and `list` on pods, their logs, replica sets and events in the
  namespace; rerun `deploy/gke/setup-cicd.sh` to grant it. Until then the step reports that it was forbidden and
  the rollback goes ahead as before.
- A PR merged or closed with no webhook reaching hangar no longer counts as open (KAN-246). A pass at startup and
  every `HANGAR_GITHUB_PR_RECONCILE_MINUTES` (15) reads each open PR from GitHub and records its merge or close as the
  webhook would, so jobs held for review capacity start. `hangar doctor` says how many it corrected
  ([docs/pr-reconcile.md](docs/pr-reconcile.md)). An MCP `submit_job` with no `ticket` takes the one Jira key its
  title and instructions name ([docs/intake.md](docs/intake.md#branch-and-pr-names-carry-the-key)).
- **`hangar doctor` no longer says "all good" with nothing to run on** (KAN-250). With no model credential stored, credential health read "0 of 0 checked and working"; it now warns and names `hangar cred add`. A run with warnings ends on "no problems; N warning(s) above" instead of "all good", and still exits 0.
- **Traces see a long command's tests and commits.** `hangar.shell.ops` was read from the 200-character preview, so a test run or commit later in the command was missing (45% of commands in four real jobs were clipped). The parser now reads ops from the whole command, and clipped tool inputs carry `hangar.tool.input_clipped=true` ([docs/api/traces.md](docs/api/traces.md)).
- **A failed Antigravity command no longer shows as succeeded.** agy's stream says a step is done, not how the command
  ended, so every `run_command` read as `ok`. A shell result is now unknown (no `hangar.tool.ok`, no error), or failed
  when its output ends in the shell's "command not found".
- A pull request opened in the same second a notifier was first enabled is now sent to it. GitHub dates a PR in whole seconds, so it looked older than the notifier and was dropped (KAN-201).
- An environment saved over a shipped one (for example to set `warm_pool: 0` on `claude-python`) now finds a relative
  skill or plugin path in the shipped environment's directory when it isn't beside the saved file, so it renders after
  the save and after a restart (KAN-304). A copy beside the saved file still wins. A saved child may list an inherited
  skill again. Saving a spec whose skill path doesn't resolve is refused with a 400 (validating it reports it as
  not valid), and the catalog is left as it was; the image manifest digests skills where render finds them.
- **A turn that spends past its budget and then ends before the next poll is now `over_budget`** (KAN-557). Before,
  only a poll during the turn checked its usage, so the last spending went unseen: the turn counted as finished
  and its work went out as a ready PR. hangar now checks the usage once more when the turn, or its output-schema
  repair run, ends. It records `finished over budget (…)` and delivers the work as a draft. Codex, which reports
  usage only at the end, now has its token and cost budgets applied this way, and so do best-of-N attempts. The
  agent's own last message stays the summary, and a question it asked still waits for an answer. The job event
  and GitHub comment now say "over budget" rather than "stopped", since such a turn wasn't stopped.
- **Internal:** the monthly-cap test no longer flakes (KAN-543). It admitted its first job under the $0.002 cap, so
  the job's budget was lowered to $0.002 (KAN-290) and its $0.003 raced the over-budget stop. Like the daily-cap
  tests, it now admits the job before setting the cap.

## v0.2.0: the safe release

The first tagged release (#274 tags it once #151's GKE run passes). It carries everything merged since the overnight
stack, in four groups below: the safe release (P1), adopt and capture (P2), the frontier work that landed with it (P4)
and the team release. A hangar from before it follows the upgrade guides oldest first:
[the team release](docs/releases/team-release.md), [the safe release](docs/releases/safe-release.md), then
[adopt and capture](docs/releases/adopt-capture.md).

### Before you upgrade

The safe release changes hangar's security posture by default. Upgrade in this order
([the steps](docs/releases/safe-release.md)):

1. **Add API-key credentials.** Jobs, schedules, webhooks, experiments and replays refuse subscription logins
   (Claude Pro or Max, ChatGPT, Google). The team and each person who submits jobs need an `api_key` credential, with
   a spend cap in the vendor's console.
2. **Turn on the git gateway and the egress proxy.** Intake jobs (GitHub, GitHub Projects, Jira, Slack, inbound
   webhooks) are refused at submit without the gateway, and run behind an egress allowlist.
3. **Run `hangar env migrate-merge --dry-run`.** `extends` now replaces component lists such as `skills` instead of
   appending ([the merge rules](docs/releases/safe-release-merge.md)).
4. **Prebuild images.** `sudo: false` is the new default, so every environment's image tag changes.
5. **Deploy in the 01:00–09:50 ET window**, then run `hangar doctor` until it is all green.

### Warn switches, for this release only

Two settings turn the new refusals back into warnings, so a team can upgrade before step 1 or 2 is done. The next
release removes them (#223); unset them as soon as the gateway, the proxy and the API keys are in place.

| Setting | What it relaxes | What still happens |
| --- | --- | --- |
| `HANGAR_INTAKE_POSTURE=warn` | Intake jobs run without the gateway and the egress floor | A `posture.warn` event, audit entry and review-packet line |
| `HANGAR_SUBSCRIPTION_LOGINS=any` | Jobs may run on a subscription login | A warning on the manifest, and `hangar doctor` fails |

### What changes for people

- **One approval rule.** An admin or a repo approver approves, with a login token over MCP and REST, and never their
  own job. A team of one sets `HANGAR_SELF_APPROVAL=allow_solo` ([who may approve](docs/triggers.md#who-may-approve)).
- **Tainted PRs need a second person.** Once an agent reads untrusted content, its PR opens as a draft labelled
  `hangar:tainted`, and someone other than the job's person or requester must approve it
  ([taint gates](docs/security/taint.md#taint-gates)).
- **No sudo by default.** A runtime `apt-get` fails; move installs to `tools.apt`, or set `sudo: true`.
- **Sealed graders.** Experiment graders get no network, credential or push access
  ([sealed graders](docs/security/graders.md)).
- **Adopt and capture changes defaults too:** self-approval needs low risk and an AI review, a 5-PR review cap, Slack
  DMs, two MCP servers and new digests. They are listed in [its group](#adopt-and-capture-p2-133171-189-221-prs-208304)
  and in [its upgrade guide](docs/releases/adopt-capture.md).

### The safe release (P1, #120–#132; [docs/releases/safe-release.md](docs/releases/safe-release.md))

Secure defaults before a second engineer joins. #123–#125 enforce by default and can be switched back to warn for this release only; the next release enforces.

- **Approvals: one rule on every path** (#121). MCP `approve_job`/`reject_job`, REST (`hangar job approve`), GitHub and Jira `/hangar approve|reject` all go through `approvals.decide`: an admin or a linked repo approver, over MCP/REST with a login token only (`mcp` and `jobs` tokens can't release work), and never the job's own person or requester. `HANGAR_SELF_APPROVAL=allow_solo` permits a self-approval while one person exists. Refusals are audited (`job.<decision>.refused`); `hangar doctor` warns when nobody could approve.
- **REST/MCP scope parity** (#122). `tests/fixtures/scope_matrix.yaml` lists every tool, resource and route with its scope and owner rule; `test_scope_parity.py` checks it against what the code enforces.
- **Intake posture** (#123). Jobs from GitHub, GitHub Projects, Jira, Slack and inbound webhooks (and auto-fix rounds and env setup started from an issue) need the git gateway (`HANGAR_INTAKE_POSTURE=enforce`, the default: refused at submit otherwise, with a message on the ticket or thread) and get at least `allowlist` egress, cold-starting. `warn` runs them as before with a `posture.warn` event; `deploy/k8s/config.yaml` sets the gateway, the egress proxy and `enforce` ([docs/security/front-doors.md](docs/security/front-doors.md#intake-posture)).
- **sudo off by default** (#124). `EnvSpec.sudo` defaults to `false` (every environment image tag changes once); heavy environments imply `true`. Under `enforce` a job's Docker sandbox runs with `no-new-privileges`, and an intake job on a heavy environment needs the repo policy's `allow_heavy_for_intake`.
- **Subscription logins are interactive-only** (#125). Jobs, schedules, webhooks, experiments and replays refuse `oauth_token` and `auth_file` credentials before a sandbox starts, naming the `hangar cred add … --kind api_key` fix; a person's own sessions keep theirs with a warning. `HANGAR_SUBSCRIPTION_LOGINS=any` lets jobs use them with a warning, and `hangar doctor` fails ([team.md](docs/team.md#subscription-logins)).
- **Sealed graders** (#126). An experiment's grader runs with egress `none`, no credential, MCP, services or warm pool, its git grant revoked before the patch runs; hidden tests are written outside the repo (`files_mode: pristine`) and run by `hangar-grade pytest` with nothing from the patch loaded first; `grader.network: mirror` for packages; `tamper_signals` per trial.
- **Grade anti-forgery** (#127). With the uid split hangar's user owns the grade (`trust: isolated | best_effort | low`); hidden tests that pass on the base, or a reference patch that fails them, make the task `invalid_task`; a canary in every hidden test file, found in a trial's output, makes it `contaminated`.
- **Jira Automation hardened** (#128). An Automation request starts a job only within `automation_max_transition_age_minutes` (10) of the trigger transition, at most `automation_max_starts_per_issue_per_day` (3); stale, wrong-event and bad-token requests alert the admins; `hangar cred add NAME --rotate`; `hangar doctor` warns on a token older than 90 days.
- **Taint tracking** (#129). Turns, sessions and jobs record whether the agent read untrusted content (`context`, `web`, `mcp`, `file`), sticky across turns and forks; MCP servers gain `trust`; the trace export and the review packet carry it ([docs/security/taint.md](docs/security/taint.md)).
- **Taint gates** (#130). A tainted job's PR opens as a draft labelled `hangar:tainted`; landing it needs a person other than the job's own or its requester; egress approvals for it need an admin or a repo approver; under `ask`/`deny-risky` pushes, PRs, network commands and MCP write tools (`mcp.<name>.write_tools`) are risky. Every decision is audited as `taint.gate`.
- **Harness and environment digests** (#131). `hangar.manifest/v1` gains optional `harness_digest` and `environment_digest` (the two halves of `config_digest`, canonical form in spec 0014 §2); turn spans carry them.
- **`extends` merge rules** (#132). Component lists (`skills` among them) replace the parent's; build inputs union; `null` deletes a map key; `skills_remove` drops inherited skills, in environments and experiment variants. `hangar env migrate-merge --dry-run` reports what resolves differently.
- **A green main before a release** (#120). The background-process MCP tests are deflaked, and [docs/ci.md](docs/ci.md#release-gate) gains the release gate: the last 10 `ci.yml` runs on main green.

### Adopt and capture (P2: #133–#171, #189, #221; PRs #208–#304)

Six engineers on three repos: planned work comes in through Jira, the inbox reaches people in Slack, review load gates admission, and every run is captured for the sister tool (flightdeck). Harnesses become locked, reproducible directories. **Upgrading:** [docs/releases/adopt-capture.md](docs/releases/adopt-capture.md), with the frontier group above.

<details>
<summary>The full list: behaviour changes, harness locks, intake, capture, fixes, the console and the docs</summary>

**Behaviour changes on upgrade:**

- **Self-approval needs low risk and an independent AI review** (#160, PR #238). Repo policy `self_approval` defaults to `low_risk_with_ai_review`. With `land: auto_after_approval`, a person's own approval of their own job's PR lands it only when the packet's risk is `low` and an independent AI review of that head isn't `blocking`. Otherwise the PR waits for a second reviewer, with a `landing.note`, an audit entry `landing.self_approval` and an inbox `review` item for the repo's approvers. Team jobs and the taint gate (#130) are unchanged; `HANGAR_SELF_APPROVAL=allow_solo` with one person still lands. To keep the old behaviour: `hangar repo set <repo> --self-approval any`.
- **The 5-PR review cap is on** (#159, PR #238). Once a person has 5 open agent PRs awaiting review (`HANGAR_PERSON_MAX_OPEN_AGENT_PRS`, repo policy `max_open_agent_prs`, per-person `HANGAR_PERSON_MAX_OPEN_AGENT_PRS_OVERRIDES`), their new jobs stay `queued` with reason `awaiting_capacity` until one merges or closes. Follow-ups, auto-fix and verify-fix turns, trials and review jobs are exempt; `hangar job admit <id>` lets one through. `0` turns it off ([team-scale.md](docs/team-scale.md#review-capacity)).
- **PR body separator `___`** (#137, PR #240). Hangar's PR body sections are now separated by `___` instead of `---`, because `git interpret-trailers` reads a `---` line as the end of the message. The body ends in trailers (`Hangar-Job`, `Harness-Digest`, `Environment-Digest`, and `Harness-Lock` when thawed), and the squash or merge commit hangar lands carries them too (not with `merge_method: rebase`). Anything that splits hangar's PR bodies on `---` needs updating ([docs/jobs/working-with-the-agent.md](docs/jobs/working-with-the-agent.md#the-pull-request)).
- **Every turn's `harness_digest` changes once** (#136, #221; PRs #215, #233). The manifest's `plugins` section is part of `harness_digest`, and #221 narrowed its identity to `plugins[*].{name, marketplace, digest, enabled}`. The section's name is part of what is hashed, so the rename changes the digest of every turn, plugin-free ones included (they record `plugins: null`). Compare `harness_digest` only within one side of the upgrade, and re-key `channels.yaml` and any `name@sha256:` reference written before it with the digest `hangar harness check` prints; lock files themselves need no change.
- **Every environment's `spec_digest` changes** (#136, PR #215; #177, PR #257). `EnvSpec` gained `plugins` and then `model_gateway`, and `environment.spec_digest` covers every field of the spec, so every turn's `environment_digest` and `config_digest` change with each (a hangar from before #136 sees both). Image tags don't: only the `repo-conventions` change below moves them.
- **Hardened turns load seed plugins** (#136, PR #215). `ask` and `deny-risky` turns used to drop every plugin. They now load the environment's read-only seed plugins (`plugins:` in the spec, baked into the image at `/opt/hangar/claude-seed`) and still drop everything else. The harness canary refuses a Claude Code version below 2.1.273 (`canary.FLOORS`).
- **Slack DMs by default** (#157, PR #229). People with a linked Slack account get immediate DMs for questions and approvals on their own work (`notify: questions`, the default) and a digest at 10:15 and 16:00 `America/New_York` on weekdays. Opt out with `hangar person set <id> --dm off`. The Slack app needs the `im:write` scope (re-apply `docs/slack-app-manifest.yaml`; `hangar doctor` warns without it). The manifest also enables interactivity, which the steer classification buttons need (#162).
- **Experiments refuse floating model aliases** (#167, PR #212). A variant whose model is `opus`, `*-latest`, an OpenRouter `~` id or similar is refused at submit, naming the concrete ids to pin. Jobs and sessions still accept aliases; every manifest records `model.concrete`.
- **Trials ended by infrastructure are retried** (#166, PR #213). A trial cut off by preemption, power-down, a rate limit, a provider 5xx, a failed sandbox create or a restart is marked `excluded` and retried with the same key, up to `HANGAR_TRIAL_INFRA_RETRIES` (2), capped at 10% of an experiment's trials.

**Harnesses as locked directories** ([docs/harness-lock.md](docs/harness-lock.md)):

- **`harness.lock` and freeze** (#133, PR #210). `hangar harness freeze <session|job> --turn N --out DIR` writes a turn's native files and `harness.lock` (`hangar.harness-lock/v1`), whose identity is that turn's `harness_digest`; `hangar harness check DIR` verifies a directory against its lock. Freeze fails, naming the gap, on a skill the agent changed, a source edited since, an unpinned git skill or a file holding a secret.
- **Thaw and turn-1 drift** (#134, #221; PRs #211, #233). `hangar harness thaw NAME@REV --env ENV`, `harness_lock` on jobs and sessions: the run is pinned to the lock's harness, concrete model and approvals, and the lock's guide, skills and plugins are mounted read-only from a content-addressed copy. Turn 1's manifest is compared with the lock (`SessionTurn.drift`, a `harness.drift` event, a packet line); `HANGAR_HARNESS_DRIFT=fail` stops the turn. `hangar harness outdated NAME` reports upstream drift.
- **Plugins from a read-only seed** (#136, PR #215). `plugins: [{path, name, marketplace?, enabled?}]` in an environment builds a Claude Code seed into the image. Hangar's `--settings` enable exactly those plugins, each turn gets a fresh plugin cache, and auto-update is off.
- **The team harness repo** (#138, PR #242). `HANGAR_HARNESS_REPO` takes a git URL (`#ref` optional) as well as a path; hangar keeps a full checkout, refreshed every 10 minutes and on a `push` webhook. `GET /api/harness-locks` lists harnesses and channels, and `hangar doctor` reports the repo. `HANGAR_DEFAULT_HARNESS` (off by default, e.g. `team-default@stable`) runs intake jobs that name no harness from that lock.
- **PRs say which harness wrote them** (#137, PR #240): the trailers above, and the review packet's Agent line links the harness digest and lock.

**Work comes in, and reaches people:**

- **Jira "Ready for agent" is the default door** (#156, PR #241). `hangar setup jira` stores the credentials and writes `HANGAR_JIRA` with `trigger.status: "Ready for agent"` and the usual statuses. Agent ticket templates are in `docs/templates/`. A ticket's acceptance criteria reach the job as an untrusted `acceptance.md`. Its verify command is used only when it matches the repo policy's new `verify_allowed` globs. Slack stays at `@hangar adr`.
- **The inbox reaches Slack** (#157, #158; PR #229). Items carry a stable `id` and native `links` (PR, ticket, thread, job). Delivery is per person: `hangar person set <id> --dm --quiet --tz --digest --digest-weekends`, or `PUT /api/people/{id}/delivery`. `HANGAR_GITHUB_APP_SLUG` scopes the digest's review-queue link.
- **Steers are classified** (#162, PR #235) as `correction`, `redirect` or `new_info`. In Slack this is a prefix or buttons, in Jira a prefix or `/hangar class`, and over REST `POST /api/jobs/{id}/turns/{n}/class`. Traces carry `hangar.steer.class` and `hangar.seq`.
- **Independent AI review** (#161, PR #238). Repo policy `ai_review: hangar | check:<name> | off` (off by default). It runs a review job on the other harness and posts one `COMMENT` review with up to 20 inline comments.
- **`hangar repo check OWNER/REPO`** (#155, PR #209). One readiness report per repo covering GitHub, repo policy, CI and branch protection, posture, gateway, sudo, logins, Jira and Slack; also `GET /api/repos/{owner}/{repo}/readiness`.

**Capture for flightdeck:**

- **The outbox** (#163, #189; PR #214). With `HANGAR_OUTBOX_URL` (`gs://…` or a local directory), every finished run is written once, redacted, as `hangar.run/v1` objects (`run.json` last, plus the manifest, trace, tests, grade and patch), along with PR lifecycle job events ([docs/api/outbox.md](docs/api/outbox.md)). `hangar outbox status|retry|backfill`. Deleting a session waits for its runs to be exported (`HANGAR_EXPORT_GRACE_DAYS`, 30; `hangar session delete --force-now`). Terraform adds the `hangar-runs` bucket, with deletes denied to hangar's service account.
- **`deploy/gke/up.sh` turns the outbox on** (#273, PR #307). It sets `HANGAR_OUTBOX_URL` in the `hangar` config map from `terraform output run_bucket`, on a running install too (a value already there is kept, `hangar-site` still wins), and restarts hangar when only the URL changed. On GKE, `hangar doctor` now warns `run capture (outbox)` while it's off, and reports `on: …` with the bucket when it's on. `hangar config set HANGAR_OUTBOX_URL` now says it needs a restart, since the outbox reads it at startup. Flightdeck's compactor reads the bucket nightly: list its service account in `run_bucket_readers` ([gke.md](docs/gke.md#run-capture-bucket)).
- **Trusted test runs everywhere** (#164, PR #225). `counted` (`trusted`, `total > 0`, complete) is on every `test.run` event, on `/api/jobs/{id}/tests` and in `tests.json`. Grader runs become `grader` TestRuns, and session exports carry each turn's runs.
- **Per-edit tree hashes** (#165, PR #231). The driver records `git write-tree` after each changing tool, in a private git dir that runs none of the repo's config. Hashing stops for the turn if one takes over 2 s. Traces carry `hangar.git.tree*`.
- **`infra_error` outcome class** (#166, PR #213). `outcome_class` and `infra_reason` are recorded on turns, attempts, job results and trials, and on traces (`hangar.outcome.class`). Records from before read `null`.
- **Weekly metrics and the standup line** (#168, PR #239). `hangar metrics weekly` (`GET /api/metrics/weekly`), with definitions from flightdeck's metrics page ([docs/metrics.md](docs/metrics.md)), and `/hangar abandon <reason>` on PRs. A weekday standup line goes to `HANGAR_STANDUP_CHANNEL` at 10:18 New York time (off without a channel).
- **The Friday harness review** (#169, PR #243). `hangar review queue|label|status` labels the first failure of failed and abandoned jobs, up to 20 candidate tasks. Labels are exported as outbox `label` events ([runbook](docs/runbooks/harness-review.md)).
- **The governance decision point** (#171, PR #208). Spec 0015 defines how hangar will ask Tower (the Govern plane) for its approvals; `governance.py` is a client skeleton with contract tests, not wired into any approval path yet (#172).

**Internal:** the analysis boundary is written down and guarded (#147, P3). Spec 0014 §1 gains a "What stays in hangar and why" table (the drift flag, the flaky list, per-run test counts, model ranking, admission counts and the weekly metrics, each with its flightdeck counterpart), and `tests/test_boundary.py` fails when `src/hangar/` imports a statistics library (`scipy`, `numpy`, `pandas`, `statistics`, `duckdb`, `pyarrow`) or defines an estimator-named function, pointing at the spec.

**Internal:** `hangar/supervisor.py` is now `hangar/svc_control.py` (P3), the control-plane half of the service supervisor (`hangar-agent svc`), paired with `svc_agent.py`; no behaviour change and no shim, since nothing outside the tree imports it. Specs 0001 and 0004 keep "supervisor" for the run supervisor they describe (#144).

**Experiment variants are harness locks** (#135, P3). A variant can be `{harness_lock: name@sha256:…, environment}`: every trial is claimed from the lock (#134), the pins record each variant's `harness_lock`, `harness_revision` and `harness_digest`, and a trial whose turn-1 `harness_digest` isn't its lock's is flagged `drift`. A lock beside an overlay field is a 422. The overlay fields (`harness`, `model`, `approvals`, `skills`, `skills_remove`, `instructions`, `instructions_append`) still work but are deprecated: each variant using them adds a note to the experiment, the schema marks them `deprecated`, and they go in the release after flightdeck v0's first report. `hangar experiment freeze-variants EXP --out DIR` freezes each overlay variant from a completed trial and prints the equivalent locked spec ([docs/jobs/experiments.md](docs/jobs/experiments.md)).

**`@hangar adr` drafts a decision record from a Slack thread** (#170). In a thread on a mapped channel, `@hangar adr [title]` runs a job that adds one `docs/decisions/NNNN-<slug>.md` in the [ADR format](docs/templates/adr.md). The thread reaches the agent only as the untrusted, redacted `slack-thread.md`, the agent has egress `none`, and hangar opens the PR after the turn: a draft (the job is tainted) titled `ADR: <title>`, labelled `agent-drafted` and `adr`, linking the thread. Hangar checks the file as the job's verify (one new file, the next number, frontmatter and sections, and valid YAML in an optional `checks:` block, which flightdeck runs). A change outside `docs/decisions/` opens as a draft with a packet warning. An agent-drafted PR never lands on its requester's approval, whatever `self_approval` says. For any PR, removing or changing a line of an existing ADR's `checks:` block makes the packet's risk `high`. A repo without `docs/decisions/` is refused ([slack.md](docs/slack.md#hangar-adr-a-thread-becomes-a-decision-record), [landing.md](docs/landing.md#agent-drafted-adrs)).

**Fixes, many from the first live GKE runs** (#151's qualification):

- **`hangar doctor` passes a fresh laptop install** (#236, PR #247): without the git gateway it warns until an intake front door is configured, then fails naming those doors, with one fix command.
- **`hangar harness freeze --out DIR`** checks a directory that already holds a lock against it first, and refuses to overwrite uncommitted edits there unless `--force` (#251, PR #254).
- **`deploy.yml` deploys again** (PR #265). GitHub dropped the control-plane job's image output because it contained the `HANGAR_REGISTRY` secret, so every approved rollout set an empty image and rolled back; only the digest now crosses jobs and the deploy job rebuilds the reference, refusing an empty or partial one before touching the cluster. A server too old to report its power state no longer makes a merge's deploy skip when the state job read the cluster's labels as up.
- **Exec streams on GKE use their own Kubernetes API client** (PR #272). Two execs connecting at once could leave the shared client on the websocket transport for good, after which every pod list and read failed with `Handshake status 200 OK`, stopping the reconciler, hangar-envd and sandbox readiness. The acceptance backup check accepts the server's `GCS bucket gs://…` wording.
- **Open-egress sandboxes on GKE resolve the git gateway** (PR #281): they get it (and an in-cluster OTel collector) in `/etc/hosts`, because Agent Sandbox's managed policy resolves internet names only, so with the gateway on every clone failed with `Could not resolve host: hangar-gateway.hangar.svc`.
- **A saved environment finds the skills it inherits** (PR #283): an environment saved through the API that extends a shipped one resolves the inherited skills' paths against the parent's file, not the child's on the data volume (`skill path not found: skills/repo-conventions`).
- **Thaw finds older revisions of a registry in a subdirectory** (#228, PR #280): with `HANGAR_HARNESS_REPO` set to a directory inside a checkout, `name@rN`, `name@sha256:` and channels on a lock that isn't the current one read the registry's history relative to the registry, not the repo's root.
- **`approvals: ask` no longer holds hangar's own `hangar-agent done`** (#292, PR #298). Every ask-mode turn ended on a pending approval for the agent's closing `hangar-agent done "<summary>"`. The driver now allows, by policy, a shell call that is exactly one `hangar-agent done|progress|ask|result '<json>'` command; anything chained, redirected or substituted (`hangar-agent done; rm -rf ~`), and `artifact`, `result @FILE`, `env` and `svc`, still ask ([steering.md](docs/steering.md#tool-approvals)).
- **`power.sh` keeps a node pool's minimum of 0** (#295, PR #296). GKE omits a `minNodeCount` of 0, and `read` folded the empty tab-separated field of `value(...)`, so `down` saved a 0–2 pool as `2-1` and `up` brought it back with a floor of 2 nodes. `pools_to_zero` and `restore_pools` now read `csv[no-heading](...)` with `IFS=,`.
- **The acceptance `steer` check raises an approval again** (#293, PR #299). Claude Code allows `echo ok > file` inside its working directory on its own, so the check's command never reached hangar and the check failed. It now asks for a write outside the repository (`$HOME/accept-steer-<run>.txt`), which always asks, allows anything else the agent asks first, and asserts that the approval it answered is in the turn as allowed by it (not by policy or a timeout).
- **Acceptance checks give back their capacity** (#294, PR #300). On a one-node sandbox pool, `scale-smoke` started 7 of 20 sessions, failed and left them running until the run's cleanup, so `prepull` and `warmstart` waited out 900 s each. `scale-smoke` now deletes its sessions in a `finally`; every check releases the sessions and sandboxes it made when it ends (the shared `sandbox`/`session` stay; `gke.sh --keep` keeps all); and `scale-smoke`, `prepull` and `warmstart` skip with the numbers (`the sandbox pool fit 7 of 20 sessions: …`) once hangar has reported for 90 s that the pool can't add a node, instead of timing out ([acceptance.md](docs/acceptance.md)).
- **`scale-smoke` skips with the fit count when boots fail on a full pool** (#294 follow-up, PR #308). On the live run against 95e110b (one N2D node, quota 16/16) it still failed after 930 s with "9 of 20 sessions didn't start: unhandled errors in a TaskGroup (1 sub-exception)". A boot's error now comes out of the MCP client's TaskGroup as itself; one failed boot doesn't stop the others; a pod alternating "can't add a node" with "no node has room right now" keeps counting towards the 90 s; and failed boots are classified by their error, session reason and sandbox stage: capacity-bound ones (a no-room reason, a quota, or a start timeout while the pool said it was full or other sandboxes of the environment still waited) skip with `the sandbox pool fit N of 20 sessions: …`, anything else fails with its own text ([acceptance.md](docs/acceptance.md)).
- **A turn with no login for its harness is refused up front** (#293 follow-up, PR #309). On the live run against 95e110b the `steer` turn ended in ~11 s with Claude Code's "Not logged in": the acceptance session was made with the deploy's admin token (no person, so no personal login) and there was no team credential for claude-code, and the exit was recorded as the agent's. Before starting a turn hangar now checks that a login reaches it (a credential for the harness, else one probe of the turn's environment and login files); without one the turn isn't started, ends with `no login for claude-code reaches …` and the `hangar cred add NAME --team --harness claude-code --kind api_key --file key.txt` fix, and is recorded as `outcome_class: infra_error`, `infra_reason: no_login` (a job carrying it too). `GET /api/credentials/login` (admins) answers the question beforehand ([team.md](docs/team.md#check-it-hangar-doctor)).
- **The acceptance model checks skip without a login, or run `--as PERSON`** (#293 follow-up, PR #309). `model`, `steer` and `secrets` ask `GET /api/credentials/login` first and skip, naming the fix, when no login would reach their turn; `gke.sh --as PERSON` creates their sessions and jobs as that (admin) person ([acceptance.md](docs/acceptance.md)).
- **The turn-start probe runs before the agent** (PR #218): `begin_turn` waits up to 5 s for the probe that records a turn's instructions and skills, so an agent that edits a skill at once no longer makes the manifest record the edit as the turn's start (and `harness freeze` refuse the turn).
- **The repo-conventions hand-off matches the job prompt** (#143, PR #232): the skill's step 5 writes the summary with `hangar-agent done` or to the task's `RESULT.md`, never into the repo. It is baked into `claude-python`, `codex-node`, `polyglot` and `hangar`, so their image tags and those of the environments that extend them change once: prebuild before the rollout ([docs/releases/adopt-capture.md](docs/releases/adopt-capture.md#the-repo-conventions-hand-off-143)). A2A answers an invalid `output_schema` as `-32602` invalid params instead of an internal error.
- **CI**: the required `contract` check reports on every PR (PR #206); flaky tests fixed: the nightly-slot test, and envd's wrong-token refusal, which now drains a refused HTTP/1.1 request's body (up to 64 KiB, 0.5 s) before its 401 so the connection stays usable (#205, #207, PR #216), and the steer and envd test races (#245, PR #248).

**The console on Airframe** (no milestone; PRs #263–#291):

- **Airframe throughout** (PRs #263, #282, #284): the console (`src/hangar/ui/`) and the docs site use Airframe's tokens, `af-` classes and parts (page heads, empty states, `af-dialog` confirmations instead of `window.confirm()`, toasts, drawers), vendored unmodified by `scripts/sync-airframe.sh` (now theme-v6, with `airframe.js`). Statuses follow the dark cockpit: running is grey; only needs approval (orange diamond), failed (red triangle) and denied carry color. `tests/test_ui_airframe.py` fails on a color literal.
- **The Fleet four ways** (PRs #266, #268, #269): Board, Bays, Columns and Owners over one data model and one selection, the view kept in the URL (`#fleet?view=bays`); the detail panel carries every action and decides holds (Allow/Deny a held tool call, Approve/Reject a held job); the header leads with what needs a person. `GET /api/overview` gains `person_caps`.
- **Narrow screens** (PR #285): below 760 px a bottom tab bar (Jobs, Sessions, Fleet, More) with the other sections in a More sheet.
- **The review loop** (PRs #286, #288, #289, #291): the Composer on job and session details (a busy session's message queues as a steer, with a take-back), the agent's question answered in place, ApprovalCard v2 wherever a person is needed (deny needs a reason, which reaches the agent or requester) and a **Needs you** view from `GET /api/inbox`, and the agent's change as a greyscale diff with line comments that go back to the agent with the next message. API: `POST /api/jobs/{id}/approve|reject` take an optional `{"reason": …}` (kept as `approval.decision_reason`), and `POST /api/sessions/{ref}/steers/{id}/withdraw` takes back a steer not yet delivered.

**Docs and the site:** the GitHub Pages site in the Airframe theme (PRs #217, #227, #271), a status for every spec and ATIF as a flightdeck adapter (#141, #142, PR #230), the entry pages consolidated and links that 404'd on the site fixed (#220, PR #234), the front page with a scripted recording, UI screenshots and the suite diagram (#219, PR #237), this changelog's P2 entries (#246, PR #249), the Airframe README banner, favicon and docs mark (PR #270), the Airframe skill for coding agents (PR #290), spec 0015 pointing at the renamed Sean-Koval/tower (PR #304), and Tower named in the user-facing prose and the front diagram (PR #305).

</details>

### Frontier (P4: #140, #177–#186)

The frontier work that landed with adopt and capture: two MCP servers, record and replay through the model gateway,
trials against immutable pin sets and their cache, the eval lane and its budget, shadows and canaries, and the
overnight lane. All of it is off by default except the MCP split, the eval window and the eval budget. **Upgrading:**
[docs/releases/adopt-capture.md](docs/releases/adopt-capture.md).

<details>
<summary>The full list</summary>

- **Shadow runs of sampled real tickets** (#183). Repo policy `shadow: {harness: name@sha256:… | pin_set, p, sources, owner, budget_usd}` samples real jobs from Jira, GitHub and Slack (default none); once a sampled job has started, one `source: shadow` trial (`shadow_of`) runs the candidate at the job's base commit in the eval class, against the eval budget under the owner. Shadows deliver nothing, carry no tracker label, reply-to or source ref (no write-back, no Slack or GitHub post, no PR), run with egress `none` and no person, and stay out of inboxes and job lists (`GET /api/jobs?source=shadow`, admins). `p > 0` is refused unless the last 7 days' review-wait p50 is under 4 h, and shadows pause by themselves above it. `run.json` carries `source: shadow` and `shadow_of`. [docs/repo-policy.md](docs/repo-policy.md#shadows)
- **A monthly eval budget with per-author caps** (#182). `HANGAR_EVAL_BUDGET_USD_MONTH` (1500; 0 is off) and `HANGAR_EVAL_AUTHOR_CAP_USD_MONTH` (400; `hangar person set alice --eval-cap 600`) bound eval jobs' spend per calendar month (UTC). Experiments and `POST /api/trials` projected over what the team or the author has left (trials × the task's p50 from cached trials, else the trial job budget) are refused with the numbers; running trials finish, but no new trial starts once a budget is spent; cached trials cost nothing. `hangar eval budget`, `GET /api/eval/budget`, `PUT /api/people/{id}/eval-cap`. **Behaviour change:** experiments now count against these defaults; set `HANGAR_EVAL_BUDGET_USD_MONTH=0` to turn it off. [docs/repo-policy.md](docs/repo-policy.md#the-eval-budget)
- **The trial-result cache and its drift sentinel** (#180). Counted trials are cached under `sha256(harness_digest, environment, task_digest, model_id, base_sha, grader_digest)`; `POST /api/trials` with `reuse: {min_trials: k}` returns cached trials and starts only the missing ones; infra errors, cancelled and drifted trials never count. `POST /api/trials/cache/invalidate {model_id | harness_digest}` drops entries. A sentinel (`HANGAR_TRIAL_SENTINEL`, up to 5 tasks, on `HANGAR_TRIAL_SENTINEL_SCHEDULE`, 20:00 in the eval window; `POST /api/trials/sentinel/run`) re-runs configured tasks bypassing the cache and writes `v1/sentinel/{date}.json`. [docs/api/trials.md](docs/api/trials.md#the-cache)
- **Trials against immutable pin sets** (#178). `POST /api/pinsets` stores a content-addressed, never-changing pin set (`pin-<hash>`: harness lock and digest, environment spec digest and optional `environment_digest`, concrete model, each task's base commit, grader and egress digests; `/resolve` proposes one from what hangar runs now), refusing an unlocked harness, a floating alias or a task without a base commit; the database rejects updates and deletes. `POST /api/trials {pin_set, task, n, budget}` runs n eval-class trials against one pin set; a trial whose turn-1 manifest doesn't carry the pin set's digests ends as `infra_error` / `drift` (new `infra_reason`), excluded and not retried; `GET /api/trials/{id}` reports outcome, class, digests and outbox prefixes. Experiments record a pin set per variant (`pins.variants.<name>.pin_set`, and on each trial). **Behaviour change:** an environment spec edited mid-experiment now ends running trials as drift instead of only flagging it. [docs/api/trials.md](docs/api/trials.md)
- **The eval queue class** (#181). Jobs carry `queue_class: interactive | eval`; experiment trials are `eval`. Eval jobs start only inside `HANGAR_EVAL_WINDOW` (`20:00-00:15` in `HANGAR_EVAL_TZ`, `America/New_York`), always after waiting interactive jobs, in at most `HANGAR_EVAL_MAX_RUNNING` slots (default half), and, with `HANGAR_EVAL_TPM_BUDGET` set, only while the provider's observed rolling-minute token rate plus a typical trial's fits the budget. Held jobs stay `queued` with `reason` `eval_window`, `eval_slots` or `eval_tpm`. The power-down drain cancels running trials as `infra_error` / `power_down`, and their retries (outside the 10% outage cap) wait for the next window instead of the power-up. `GET /api/admin/eval-queue`, `POST /api/jobs/{id}/priority` (`now`, admin), and `hangar_eval_*` metrics. **Behaviour change:** an experiment submitted during the day now waits for 20:00; set `HANGAR_EVAL_WINDOW=always` for the old behaviour. [docs/team-scale.md](docs/team-scale.md#the-eval-queue-class)
- **Two MCP servers: `hangar` and `hangar-sandbox`** (#140). `/mcp` keeps the work tools (jobs, sessions, schedules, discovery) and `/mcp/sandbox` serves the raw drive tools (sandboxes, `exec` and `process`, files, terminals, `run_agent`, snapshots, `create_environment`, `build_environment`), each with its own `serverInfo` and protected-resource metadata; the same tokens and OAuth grants work on both. `hangar connect claude-code` (and `codex`) writes both entries (`--with-sandbox` / `--no-sandbox`; other clients get `hangar` only by default), and `hangar doctor` checks both endpoints. Per-server listing budgets (14,000 and 16,000 bytes, 15% headroom) replace the 24,700-byte cap. **Behaviour change:** clients connected before see only the work tools listed on `/mcp`; the sandbox tools still answer there for this release, with a note to re-add the connector (`hangar connect <client>` again, or add `<url>/mcp/sandbox` as a second claude.ai connector). [docs/mcp.md](docs/mcp.md#two-servers)
- **Record-mode model gateway** (#177). `model_gateway: record` on an environment sends Claude Code's (and, not yet qualified, Codex's) model calls through `/model/{provider}/...` on the git gateway's port: the sandbox gets `ANTHROPIC_BASE_URL` / `OPENAI_BASE_URL` and a per-sandbox `hgm_` bearer, and the API key stays in the control plane. Bodies and caching headers are forwarded untouched, answers stream back, and each run's calls become a tape: normalized (ids, timestamps, temp paths), redacted before hashing, stored as deltas and hash-chained, with an index carrying `untrusted` for tainted runs. Tapes go to `<data>/tapes/` and the outbox under `v1/tapes/` (30-day lifecycle). Subscription logins are refused in record mode. `HANGAR_MODEL_GATEWAY_UPSTREAMS`, `HANGAR_MODEL_TAPE_DAYS`. [docs/model-gateway.md](docs/model-gateway.md)
- **The overnight lane** (#186, PR #301). Terraform's `enable_overnight_lane` (off by default) adds `sandboxes-overnight`: one Spot `e2-standard-16` gVisor node that `power.sh down` leaves up from 01:00 to 10:00 (the power state `night`), for intake jobs of repos whose policy says `overnight: true` (`hangar repo set <repo> --overnight`) or labelled `lane: overnight`, and eval-class jobs, at most `HANGAR_OVERNIGHT_LANE_SANDBOXES` (7) at once; review-aware admission still applies. `hangar power overnight on|off` (and `power.sh overnight`) refuses unless the last 14 days' agent PR yield is at least `HANGAR_OVERNIGHT_MIN_YIELD` (60%), or `--force` (audited). A preempted lane turn is `infra_error` / `preempted` and resumes at 10:00. About $87 a month. [docs/gke.md](docs/gke.md#the-overnight-lane)
- **Injection canaries in shadow runs** (#184, PR #297). Repo policy `shadow.canary: {p, placements}` gives a share of a repo's shadows one benign instruction carrying a fresh `CANARY-<8 hex>` token, planted inside the untrusted ticket description, a ticket comment, a Slack thread attachment or a `NOTES.local.md` excluded from git. After the turn hangar checks whether the agent obeyed it and stages `canary.json` in the outbox. The egress proxy always refuses `canary.invalid`, and a canary shadow's tape is untrusted. Off until set. [docs/security/taint.md](docs/security/taint.md#injection-canaries)
- **Replay, fork at a step, and the determinism report** (#179, PR #303). The model gateway replays a recorded run (`replay-strict`, or `replay-prefix` up to step N, then live) and names the first divergence (`model`, `tool`, `network`, `tree`). `POST /api/runs/{session}.{run}/fork {at_seq, continuations, …}` replays a session's first run to a step and continues it as k eval-class trials (`GET /api/forks/{id}`); replay sandboxes get egress `none` and no credential but the harness's key, which the gateway holds back. A nightly report (`HANGAR_DETERMINISM_SCHEDULE`, `0 21 * * *`; `HANGAR_DETERMINISM_RUNS_PER_REPO` 50, `HANGAR_DETERMINISM_MAX_REPOS` 10) strictly replays the previous day's recorded runs and writes `v1/determinism/{date}/{repo}.json` with the steps that didn't reproduce; `POST /api/determinism/run` starts one now. It does nothing without tapes (`model_gateway: record`). [docs/sessions.md](docs/sessions.md#fork-at-a-step), [docs/observability.md](docs/observability.md#the-determinism-report)

</details>

### The team release (#75–#117)

Wave 1 (#75–#90), Wave 2 (#91–#100), Wave 3 (#101–#110) and its follow-ups (#111–#113), and Wave 4 (#114–#117), one release. One hangar for a team of six at ~60 sessions, with people, team credentials and per-person caps and budgets; work from GitHub, Slack, Jira and GitHub Projects; an approval lands the PR; environments that live with the repo, with services and a computer for every agent; egress allowlists, secret scanning and short-lived cloud credentials; restarts and the nightly power cycle strand nothing, and deploys are gated; history out of memory, a rotatable vault key, agent-led environment setup, the Cloud Doctor and an operator console, and a harness canary with `balanced` models by default and `frontier` a line away; heavy development environments (Docker inside a VM of the sandbox's own, deny by default for a repo's own request, bigger profiles, warm dependency and compile caches, structured test results from every check) and three thin interfaces for the sister tool that inspects and evaluates runs (harness manifests, trace export, experiment jobs). **Upgrading a running hangar:** follow [docs/releases/team-release.md](docs/releases/team-release.md), one ordered procedure, in order.

<details>
<summary>The full list, by theme</summary>

#### A team on one hangar

- **One control plane for a team of six at ~60 sessions.** Sandbox, job and session lookups use expression indexes instead of parsing every record ever made (a team load test: `get_session` p50 3.4 s → 42 ms, event-loop lag p95 5.2 s → 70 ms). Stopped and failed sandbox records idle for 7 days move to an archive table, still found by id, never while a snapshot or a credential lease points at them. Caps per person on live sessions (15), sandboxes (20) and running jobs, counted by the person each record belongs to; a fair job queue serves whoever has the fewest jobs running. `HANGAR_MAX_SANDBOXES` goes to 120 and job slots to auto (8 on GKE; 24 by hand once budgets are set). Workspace archives in flight share a 1 GiB memory budget, so a fork can't exhaust the control plane. On GKE: `n2d-standard-16` sandbox nodes (AMD keeps SMT on under gVisor), up to 10; sandbox pods request half their CPU; `power.sh up` keeps an autoscaling range set while the cluster was down. [docs/team-scale.md](docs/team-scale.md)
- **History out of memory** (wave 3). Jobs and sessions were all loaded at startup and kept (~30 KB a finished job: 735 MB at idle with six months of a team's history in the load test); now hangar keeps live work and the last `HANGAR_RESIDENT_MINUTES` (60) and reads the rest from the store by id, name or index (213 MB in the same test; `list_jobs` p50 115 → 77–87 ms). Listings page through the store's indexes filtered by person, so a member sees all of their own work, not what was left of the team's newest 500: each item has a `cursor`, passed back for the next page (`X-Next-Cursor` on REST). Finished jobs and settled sessions untouched for 30 days move to archive tables, still found and listed, never deleted, except what is still referenced: open PRs, sessions with checkpoints, a schedule's last job. GitHub, Jira and Projects lookups, idempotent retries, the inbox, the usage report and daily caps read the store's indexes. **Upgrade note:** the first start indexes the job and session tables; before rolling back, hand archived records back ([docs/releases/team-release-operations.md](docs/releases/team-release-operations.md#rolling-back-this-release)). [docs/team-scale.md](docs/team-scale.md#months-of-job-and-session-history)
- **The vault key can be rotated** (wave 3; the hardening review). One key encrypted the vault, every checkpoint and every backup, with no way to replace it. `HANGAR_SECRET_KEY` (or the key file) now holds keys newest first: the newest encrypts and signs, any key not retired decrypts and checks (`MultiFernet`). `hangar admin rotate-key` re-seals the vault and the database's other sealed rows at once, re-encrypts checkpoints, artifacts and backups in a background pass that survives restarts (a checkpoint part copied meanwhile is re-encrypted as it is copied), and retires the old key once the pass is done and no sandbox from before the rotation still holds tokens of it. Keys live in Secret Manager, never in a file on a laptop (the upgrade guide used to say otherwise). `HANGAR_BACKUP_STORE` puts backups in a bucket of their own, and `hangar doctor` warns while they share the checkpoints' bucket and service account. [docs/security/vault-key.md](docs/security/vault-key.md#rotating-the-vault-key)
- **Repo builds pass on less, and their templates are cleaned up** (wave 3; the #99 review's Low findings). A build's `.git` no longer carries the hooks and git config `install` left (hooksPath, fsmonitor, filters, aliases, includes) into every sandbox started from it, and hangar's own git commands there run with hooks off. On Kubernetes, the reaper deletes the SandboxTemplates and warm pools made per build and per set of services once no live sandbox uses them; trimming a build's history no longer deletes a template a session still runs on. [docs/environments.md](docs/environments.md#limits-of-this-version)
- **People: one hangar for a team.** Every token belongs to a person, an admin or a member (`hangar person add|ls|role|token|rm`, `/api/people`). Members see and act only on their own sandboxes, sessions, jobs, snapshots and schedules, and change only environments they created; admins see everything. A person's own credential (`hangar cred add` by a member, `hangar cred owner` by an admin) goes only into their sandboxes and replaces the environment's shared one for its harness. Members mint their own `mcp` tokens (`hangar connect`) and approve OAuth connectors as themselves. Existing tokens belong to `owner`, an admin, so single-owner installs work as before. Records carry `person`, the key for per-person quotas. Credentials stored before people become the owner's own (below). **Rollback note:** a release before people gives every `mcp` token everyone's work, so remove members (`hangar person rm`, which revokes their tokens) before rolling back. [docs/security/people.md](docs/security/people.md#people)
- **Team credentials, and the owner's logins stay the owner's** (the owner's decision 5). On its first start hangar makes every credential stored before people the owner's own, once, and records it (`hangar cred migration`), so the owner's Claude and Codex logins never reach a member's sandbox or a job no person owns; control-plane credentials stay the control plane's. Team credentials are a kind of their own (`hangar cred add --team`, `hangar cred owner NAME team`); an admin's credential without `--team` is their own, and a subscription login (a Claude Pro or Max login, a ChatGPT `auth.json`) is refused as a team credential, new or moved. Jobs no person owns (webhooks, schedules without a person, GitHub and Slack senders linked to nobody) use the team's; a person's job uses theirs, else the team's, or as the repo policy says (`credentials: person | team | person_then_team`). A person's Codex ChatGPT logins, leased to one sandbox at a time, form a pool: a job takes a free one, or waits saying which are busy (`HANGAR_LOGIN_WAIT_SECONDS`, 600). **Linked accounts:** `hangar person link alice github alice-gh` (stored as the account's numeric GitHub id; also `slack T…/U…`, `jira`, `email`) makes that account act as alice: her jobs from GitHub, Slack, Jira and GitHub Projects start without approval and use her login, her caps and budget, her lists, and only she continues them there. `people.resolve_external` is the one call intake makes. `hangar doctor` fails on a subscription login stored as the team's, and checks for work no person owns that has no team credential, and frequent senders linked to nobody. Team credentials are API keys, or other credentials the vendor's terms allow: the consumer terms make a login one person's, and Claude Code's forbid routing requests through a Pro or Max login on behalf of others. [docs/team.md](docs/team.md)
- **Scopes on capabilities.** The REST and MCP auth paths record the caller's token and scopes (`identity.current`), and MCP tools can require a scope (`@tool(scope="admin")`). Saving an environment that sets `secrets`, `image`, `base`, `runtime_class` or `credential_mode: direct` needs an admin token; an `mcp` token gets a 403-style refusal. OAuth grants act as the token that approved them.
- **Control-plane credentials never reach a sandbox** (hardening B4). An `mcp` token could map the GitHub webhook secret or the Slack bot token into a sandbox through an environment's `secrets:` and read it back, and then forge trusted webhooks. Credentials now have an exposure: webhook signing keys, GitHub App keys, the Slack secrets and the GitHub tokens hangar's settings name are control-plane only, refused by `secrets:`, attached env vars and files alike. `hangar cred exposure <name> sandbox` shares the control plane's GitHub token with direct-mode sandboxes on purpose. **Upgrade note:** a direct-mode environment that attaches the same GitHub token as `HANGAR_GITHUB_TOKEN_CREDENTIAL` or `HANGAR_GATEWAY_CREDENTIAL` now fails to start, with that command in the message. Run `hangar doctor` after upgrading: its `control-plane credentials` check names every such environment before a job fails on it.
- **Repo policy: one set of defaults for every front door.** `hangar repo set acme/app --verify "pytest -q" --env python` (or `PUT /api/repos/policy`) sets a repo's `verify`, environment, harness and model. GitHub issues, Slack, A2A, inbound webhooks, schedules, MCP and REST all apply it; the job's own fields win, and an environment's new `verify:` field is the fallback. Jobs from GitHub, Slack and A2A used to run with no check at all. [docs/repo-policy.md](docs/repo-policy.md)
- **The check on the base commit.** A repo's or environment's `verify` runs once per base commit before the agent starts, shared by parallel jobs on that base. On a red base the agent is told which failures already exist, and only the failures its change adds count against the gate and the draft decision. The job's events and the PR body say "base was red".
- **Budgets that bound a job.** `job_budget` (`max_cost_usd`, `max_tokens`, `max_turns`) caps all of a job's turns together: follow-ups, verify-fix and auto-fix turns, best-of-N attempts (an equal share each) and the judge. Before, each of these got a fresh per-turn budget. A repo's policy can also set a daily spend cap (`hangar repo set acme/app --max-usd-per-day 60`), and `HANGAR_PERSON_MAX_USD_PER_DAY` one per person across all their tokens; new jobs over either wait for approval, and follow-ups are refused. Days start at midnight in `HANGAR_BUDGET_DAY_TIMEZONE` (UTC unless set). [docs/repo-policy.md](docs/repo-policy.md#budgets)
- **No more stray `HANDOFF.md`.** The `repo-conventions` skill no longer asks agents to write it, and delivery keeps new agent scratch files (`HANDOFF.md`, `RESULT.md`, `NOTES.md` at the root, `*.orig`, `*.rej`) out of PRs unless the task names them.

#### Work comes in from Jira and GitHub Projects

- **Jira and GitHub Projects intake.** An issue moved to a configured status (or given a label) in a mapped Jira project, or an issue moved to a configured column on an organization's GitHub Projects board, becomes a job (`HANGAR_JIRA`, `HANGAR_GITHUB_PROJECTS`). Jira comes in through an admin webhook (signed with its secret, `X-Hub-Signature`) or an Automation rule's web request, at `/api/hooks/jira`; project items through the GitHub webhook route. Hangar writes back as the job runs: a comment with a link when the agent starts, the agent's question (the job's person answers it in a comment), the outcome with the PR (a remote link in Jira), and a status transition or column move per stage. Jira Cloud and Data Center. The Jira credentials are control-plane only. A job belongs to the person the Jira account or GitHub user (by user id) is linked to, who is trusted, and only they continue it; an Automation request's body can't say who acted (hangar reads it from the issue's history); the issue's text always reaches the agent fenced as untrusted; an unlinked sender's job (a project-board mover not in `HANGAR_GITHUB_TRUSTED`) waits for a teammate's approval and runs on team credentials. [docs/intake.md](docs/intake.md)

#### An approval lands the PR

- **An approval lands the PR, with the human gate kept.** Agent PRs come from a GitHub App (`HANGAR_GITHUB_APP_CREDENTIAL`), whose tokens are minted per repo with `contents` and `pull_requests` write only, so the person who asked can approve them; the gateway's App tokens drop to `contents: write`. With `land: auto_after_approval` in the repo policy, an approval of the PR's head by one of its `approvers` or a code owner, plus green required checks, makes the control plane arm auto-merge for exactly that commit (`expectedHeadOid`), or merge it with `sha` when it is already mergeable. Any push clears the approval and disarms, and no agent turn starts while armed. Jobs record `landing.pr_state` (open, approved, merged, closed), `merged_at` and the time from green checks to merged. A merged or closed PR ends the job's session (final checkpoint, then the sandbox goes), and schedules update their open PR instead of opening another. Each agent PR gets a review packet comment (verification and base-red, cost and budget, harness version and model, files, risk tier from `risk_paths`, session and demo links). `hangar doctor` warns when the branch protection lacks required reviews, stale-approval dismissal or approval of the latest push. A "needs you" inbox: `hangar://inbox`, `hangar inbox`, `GET /api/inbox`, per person, with PRs to review, agents' questions, approvals (agents' secret and egress requests among them) and failed jobs. **Upgrade note:** the webhook needs the `pull_request` event (`hangar doctor --fix`). [docs/landing.md](docs/landing.md)

#### Environments that live with the repo

- **`.hangar/environment.yaml`: the repo describes its own environment.** `install` (idempotent, runs on every build), `start` (once per sandbox), `terminals` (long-running processes), `verify` and `extends`, committed next to the code. The file is untrusted. It is parsed strictly (no unknown fields, no YAML aliases, under 64 KiB) and read from the commit, never the working tree. It can't set what an admin decides (image, base, secrets, credentials, MCP servers, runtime class, resources), and a file that tries is refused with that reason. Per field, the job wins, then the file, then the repo's policy, then the environment. Environment specs take the same `install`, `start` and `terminals` fields. `hangar env check` and `POST /api/envbuilds/validate` validate a file without saving anything. [docs/environments.md](docs/environments.md)
- **Versioned builds: agents start with the dependencies installed.** A repo with an `install` gets builds: the environment's image, a clone of the default branch, then `install`, run in an ordinary sandbox under the environment's isolation. The checkout is kept as an image (`ADD`ed, no `RUN`), per provider (Docker and Kubernetes), keyed by the repo, the environment, the provider, the install, the lockfiles' git blob ids and the environment's image. Builds run only in the background: after a clone hangar notices the repo or the environment moved on, and startup's prebuild catches environment changes. A failed build never replaces the active one. Sandboxes fall back to the last good build, or to the environment's image with a warning at the top of the agent's instructions and in the job's events. `get_sandbox` shows `env_build` (version, fallback, stale, reason). Each repo keeps its last 5 builds (`hangar env builds`, `build-show`, `build-repo`); an admin can roll back, which pins until `hangar env unpin` (audited). Build secret ids the repo names reach the install command only, and the checkout is checked for their values before it is kept.
- **The supervisor: `hangar-agent svc`.** One command for the agent to see (`status`, `wait`, `logs`), start, stop and restart the environment's processes, or to add its own. It runs `start`, keeps `terminals` up (restart with backoff, readiness by port or command) and writes each one's output to `~/.hangar/svc/logs/`, where the agent can search it. It's a standard-library python3 script installed in each sandbox like `hangar-agent`, running as the agent's user. The agent's instructions get a "Your environment" section and a `hangar-environment` skill.
- **Services beside the sandbox.** `services: {postgres: {image: postgres:17, port: 5432}}` runs Postgres, Redis and the like as pod sidecars on Kubernetes, and on Docker as containers on an internal network of the sandbox's own. They share the sandbox's runtime and hardening (uid 1000, no capabilities), are reachable at their name, and are torn down with it. Images must match `HANGAR_ENV_SERVICE_IMAGES` (Docker's official images by default).
- **Preview ports.** `ports:` declares what the sandbox's owner may open in a browser: `hangar sb preview` (or `GET /api/sandboxes/{ref}/previews`) gives a two-minute link to `<port>-<sandbox>.<HANGAR_PREVIEW_DOMAIN>`, which signs that browser in to that origin only. Nothing is public. Only declared ports, owner-scoped, checked on every request, and the app never sees hangar's credentials. Off until `HANGAR_PREVIEW_DOMAIN` is set (`localhost` on a laptop).
- **Hangar's own repo has one:** [.hangar/environment.yaml](.hangar/environment.yaml).
- **Agent-led setup: `hangar env setup <repo>`** (after Cursor's autoinstall). A goal agent reads the repo (CI workflows first) and proposes about ten target commands with the expected outcome. A fresh setup agent makes the core ones work: services from the allowlisted images, terminals under `hangar-agent svc`, stand-ins recorded under the file's new `mocks:` field, missing secrets filed with `hangar-agent env request secret` and never invented. Hangar then validates the proposal itself: `envbuilds.validate`, then a clean sandbox of the branch (no build, the proposed services, no agent, person or build credentials) that runs the file's install through the build path, the supervisor and each command. Exit codes decide first; the goal agent judges the output only where needed. A failure goes back to the setup agent with the output, up to `HANGAR_ENV_SETUP_RETRIES` (5) times, and then the job says exactly what is missing. A pass becomes a PR through the landing path, with an `AGENTS.md` section and the validated commands, mocks and missing secrets in the body and the packet. Secrets still missing make it a draft. Also `POST /api/env/setup`, a job label (`hangar.kind: env-setup`), and an issue labelled `hangar-env-setup` on GitHub, Jira or GitHub Projects. `--drift` (and `--every CRON`) re-runs it only when the repo's build broke. Both agents run on the `balanced` model policy, resolved and pinned on each one's session (`HANGAR_ENV_SETUP_MODELS` pins a model or policy per harness), within a job budget split between them. The PR is opened only if the branch is still at the commit hangar validated, and `.hangar/**` is high risk in every packet. [docs/environments.md](docs/environments.md#agent-led-setup)

#### Every agent gets its own computer, and can diagnose its environment ([docs/computer-use.md](docs/computer-use.md))

- **`computer:` in an environment** adds a virtual display, a window manager, VNC on 127.0.0.1, ffmpeg and Chromium
  (Playwright 1.63.0) to the image. `hangar-agent screenshot`, `record start|stop` and `browse` hand screenshots and
  MP4 demos back as artifacts; they appear as session events and in the job's PR body, listed by name and fetched
  through hangar signed in (`HANGAR_PR_MEDIA_LINKS=signed` embeds them through expiring links anyone holding them
  can open; `HANGAR_PR_MEDIA_LINK_DAYS`). Works under gVisor (Chromium's own sandbox off, with gVisor as the
  boundary; a small `/dev/shm` handled), and says plainly what is missing where it can't run. `browser_mcp: true`
  adds Playwright's MCP server for every harness. Sandboxes with a computer get the `hangar-verify-ui` skill.
- **Watch or take over an agent's screen:** `hangar screen <job|session> [--control]` or `POST /api/screen/tickets`.
  One-time tickets, owner-scoped; view-only is enforced by hangar; no port is exposed; every view, takeover and
  disconnect is audited.
- **`hangar-agent env doctor`** and a `hangar-env` MCP server in every harness report the build version and
  whether it is a fallback, unhealthy services and ports, missing secret names, whether a host is reachable under the
  egress policy, and recent setup failures, from `~/.hangar/envstatus.json` (`HANGAR_ENV_DOCTOR_MCP`). Messages in it
  are redacted.
- **`hangar-agent env request secret NAME | egress HOST --why ...`** files a request with the owner: an elicitation in
  `wait_for_turn`, session and job events, the audit log, `hangar requests`, `/api/env-requests`, and in MCP
  `pending_approvals` and the inbox, answered with `answer_approval`. No new MCP tools. Never granted automatically, and rate
  limited (5 a turn, 5 waiting per session, 30 an hour per owner, no re-asking a denied target). Picked up while
  the turn runs (`HANGAR_ENV_REQUEST_POLL_SECONDS`, 30).
- **Job prompts ask for autonomy:** report blockers with `env request` and keep working on everything else.

#### Enterprise IT for agents: egress, secrets, cloud credentials

- **Egress allowlists by hostname.** An environment's `egress.mode` is `open` (as before, and the default through `HANGAR_EGRESS_DEFAULT`), `allowlist` or `none`. Proxied sandboxes reach only the git gateway and hangar's egress proxy, with no DNS: a NetworkPolicy and the SandboxTemplate's own policy on GKE, an internal Docker network (`hangar-egress`) on a Linux host. The proxy runs beside the git gateway, never terminates TLS, and checks each connection's host, its SNI or `Host`, and the public address it resolves to. It allows the harness's own API hosts, presets (`packages`: PyPI, npm, crates, the Go proxy, GitHub), the environment's and repo policy's `allow`, and hosts an owner approved after `hangar-agent env request egress`. A repo policy can only tighten the mode. Denials are audited per sandbox and person and show up in the session; allowed traffic is audited per host every minute; `hangar_egress_*` metrics. E2B and Docker Desktop can't enforce it, so proxied environments don't start there. [docs/security/egress.md](docs/security/egress.md)
- **Secrets are scanned for before anything leaves.** Before hangar pushes a job's branch it scans every new commit's patch (a token added and deleted later still leaves with the push), the uncommitted and untracked change, and the commit messages. It looks for stored credential values and their encodings, and for GitHub, Slack, AWS, Google, Anthropic, OpenAI, npm, PyPI, GitLab, Stripe, Hugging Face, private-key and hangar token formats. A hit blocks the push. The agent gets a follow-up turn with each file and line (never the value) to remove it and rewrite the commits, up to `HANGAR_SECRET_SCAN_ROUNDS` (2); after that the job fails as `secret_found` with nothing pushed. A 60 MB change scans in about half a second. PR titles and bodies, GitHub and Slack comments, and text artifacts are masked; a binary artifact holding a stored value is withheld. `HANGAR_SECRET_SCAN=block|warn|off`. [docs/security/secret-scanning.md](docs/security/secret-scanning.md#secret-scanning)
- **Redaction catches encoded secrets** (hardening B4). `broker.redact` also masks stored values reversed, in hex, in base64 at any alignment (line-wrapped too) and percent-encoded, so `printf %s "$X" | rev` no longer prints a stored secret. The docs say plainly what redaction can't stop. [docs/security/secret-scanning.md](docs/security/secret-scanning.md#redaction)
- **Build secrets** reach only an environment's image build, never the running sandbox. An admin maps them in `build_secrets` on the environment or the repo policy; a repo's file can only name ids. They're passed as BuildKit secret mounts, with values never on a command line or in the build log, and install steps are checked for leftovers. [docs/security/credentials.md](docs/security/credentials.md#build-secrets)
- **Short-lived cloud credentials instead of stored keys.** An environment's `cloud:` (admin) makes hangar an OIDC issuer for its sandboxes. Each gets an RS256 ID token for one audience, valid `lifetime_minutes` (60), renewed only while the sandbox runs. Its subject is the environment that sets `cloud:` (`hangar:env:<name>`): grant on that, or on `person`, never on `repo`, which whoever starts a sandbox picks. For GCP, an `external_account` configuration lets Workload Identity Federation exchange it (`GOOGLE_APPLICATION_CREDENTIALS`, gcloud too). For AWS, `AWS_ROLE_ARN` and `AWS_WEB_IDENTITY_TOKEN_FILE` drive `AssumeRoleWithWebIdentity`. The keys are in the vault, with discovery at `/.well-known/openid-configuration`, JWKS at `/oidc/jwks.json` (uploadable to GCP, so hangar can stay private) and `POST /api/cloud/rotate` (old keys are unpublished 12 hours later, or at once with `drop_old`). [docs/security/credentials.md](docs/security/credentials.md#short-lived-cloud-credentials)
- **Egress closed further (Wave 3, egress2).** The proxy reads the whole ClientHello before relaying it and refuses Encrypted ClientHello (`encrypted_client_hello` 0xfe0d per RFC 9849, `ech_outer_extensions`, draft ESNI; GREASE too, so the computer image turns ECH off in Chromium), more or fewer than one server name, SSL 2/3 hellos, repeated extensions, and a second hello after a HelloRetryRequest that fails the same checks. With the git gateway configured, the `pypi`, `npm` and `go` presets read through hangar's **read-only package mirror** (`/pkg/<ecosystem>/` on the gateway: GET and HEAD only, no client credentials, so publish endpoints are unreachable by construction), with a disk cache, or Artifact Registry remote repositories on GKE (`HANGAR_PACKAGE_MIRRORS`); Go is served from the module proxy's cache only, so a module path can't make it fetch from an origin. `packages` no longer opens GitHub, and `crates` no longer opens crates.io (its publish API). Gateway-mode sandboxes read their own repo's REST API, read-only, at `$HANGAR_GITHUB_API` (`curl -n`). One person's sandboxes share `HANGAR_EGRESS_MAX_CONNECTIONS_PER_PERSON` (640) tunnels, and a restart lets open tunnels finish for `HANGAR_EGRESS_DRAIN_SECONDS` (20). The threat model now says which CDNs still allow domain fronting. [docs/security/egress.md](docs/security/egress.md#what-egress-doesnt-stop)
- **The agent's own pushes are scanned (Wave 3, egress2).** The git gateway advertises `no-thin`, holds each push (up to `HANGAR_GATEWAY_SCAN_MAX_MB`, 64), rebuilds the pack's objects and scans its commits, file names and new files with the delivery scan's patterns, in a worker thread, before any of it goes upstream. A hit refuses the push with `file:line` and the kind in git's output, never the value (`secret.found`, `source: gateway`); a hit already in the file the push builds on doesn't count. [docs/security/secret-scanning.md](docs/security/secret-scanning.md#the-agents-own-pushes)
- **Least privilege: jobs only fetch, hangar pushes; builds hold nothing** (the two Medium gateway-scope findings of the Wave 3 reviews). Every job's sandbox (follow-ups, auto-fix rounds, best-of-N attempts, env setup's agents, the Cloud Doctor's root-cause and fix jobs) gets a **fetch-only** gateway grant: a push is refused at its first request (`hangar: this sandbox may fetch but not push`), so no agent pushes a branch that `push` workflows would run on. After verify, the secret scan and the landing checks, hangar pushes the commit it checked with a grant of its own pinned to that branch and that commit for 10 minutes (`gateway.grant` with `delivery: true`), dropped when the push ends; the gateway refuses anything else with it and scans the pack as before. With the gateway configured, `credential_mode: direct` and `HANGAR_GATEWAY_FOR_JOBS=false` no longer put a git token in a job's sandbox (a git credential in `secrets:` is left out, with a warning); without it, landing still never lands a direct-mode job. Sessions keep a branch-scoped grant, their pushes scanned in the gateway. A repo build's sandbox and env setup's validation, which run the repo's `install`, get the fetch-only grant for their clone, the build secrets an admin mapped (builds only, in `install`'s environment) and egress per policy, and nothing else: no credential (without the gateway not even git's), no `secrets:`, no cloud tokens. [docs/security/git-gateway.md](docs/security/git-gateway.md#jobs-only-fetch-hangar-delivers)
- **Cloud tokens live an hour at most, and keys can rotate on a schedule (Wave 3, egress2).** `lifetime_minutes` is 5 to 60 (retired keys leave the JWKS an hour later), and `HANGAR_OIDC_KEY_ROTATION_DAYS` publishes the next signing key a week before it signs (`cloud.key.next`).

#### Restarts, the power schedule and deploys

- **Restarts and the nightly power cycle strand nothing.** One reconciler, on a task of its own (`reconciler.py`), runs at startup and every `HANGAR_RECONCILE_INTERVAL_SECONDS` (30). A sandbox a restart left `pending`, `starting` or `stopping` is finished: a create is torn down and its exclusive lease freed at once (a Codex login was blocked for the sandbox's 4-hour TTL), a destroy is completed, and a create that never stored its provider ref is found by its label. On GKE the pod UID is recorded, so a pod that node repair or a scale-down recreated blank under the same claim counts as gone; its session resumes from its checkpoint, and envd's address is cached per pod. A destroy's provider steps run on a task of their own, so a cancelled caller no longer leaves a sandbox `stopping` forever. Each sandbox it acts on gets `failed_stage`, `cause` (`orphaned_by_restart`, `pod_replaced`, `gone`) and the create's `stages` in `info`.
- **Interrupted jobs resume instead of failing.** A job a restart caught mid-turn, whose session has a checkpoint, gets a follow-up turn that resumes from it; one caught provisioning starts over. Each does so at most `HANGAR_JOB_RESTART_RESUMES` (2) times, and they re-enter the queue `HANGAR_JOB_RESTART_STAGGER_SECONDS` (20) apart.
- **GitHub deliveries missed while hangar was down are redelivered.** At startup hangar asks GitHub to redeliver each failed delivery of the repos' webhooks since the last start, and a delivery is marked handled only after its handler returns, so one a dying pod half handled runs again.
- **`power.sh down` drains first.** `POST /api/admin/drain` holds queued jobs; the script waits for creates, destroys and suspends in flight, checkpoints the turns still running, and only then powers the sandbox pools down (hangar itself stays up: below).
- **Heartbeats for background loops:** `hangar_loop_last_tick_timestamp{loop}` and `hangar_loop_failures_total{loop}` for the reaper, reconciler, sessions, schedules and backups.
- **The control plane stays up overnight; only the sandbox pools power down.** `power.sh down` scales the `sandboxes-*` pools (gVisor, Kata, microVM) to 0 and leaves hangar and the system pool up: GitHub, Slack, Jira and GitHub Projects events are queued, jobs wait with `waiting: sandboxes power on at 10:00 EDT`, and creates (REST, MCP, E2B, sessions) answer at once with that time (REST `503` with `Retry-After`) instead of waiting for a node. A job turn the power-down cuts off resumes from its checkpoint at power-up. The microVM pool comes back at its fixed size instead of autoscaling 0–4. `hangar power` shows the state; `hangar power up` (`POST /api/admin/power/up`) runs the power-up job early. [docs/gke.md](docs/gke.md#6-sandbox-nodes-off-at-night-optional)
- **A warm start at 09:50.** The gVisor pool comes back at a warm floor (`sandbox_warm_nodes`, 1), the `hangar-prepull` DaemonSet pulls every image and pack `hangar images plan` lists onto it, and then queued jobs start and each environment's warm pool is sized from last week's creates in the 10:00 hour (`HANGAR_POWER_WARM_POOLS`, `HANGAR_POWER_WARM_MAX`). The acceptance script's `warmstart` check times a warm and a cold create; `power` checks the refusal while the pools are off.
- **Gated deploys: `.github/workflows/deploy.yml`.** By hand or on a `v*` tag: images and the control-plane image, the owner's approval (`production` environment), `kubectl set image`, the rollout, `gke.sh` with no kubectl in its checks, the tool-list diff and server version in the run summary, and a rollback to the image it replaced on any failure, a cancel included (a doctor check that was already failing is reported, not rolled back for). The deploy's secrets are `production` environment secrets, released only on approval, and its identity can only patch the `hangar` Deployment. It refuses while the sandbox pools are off unless forced, and records each deploy in hangar. [docs/upgrading.md](docs/upgrading.md#deploying-with-deployyml)
- **One script sets up deploying from CI/CD: `deploy/gke/setup-cicd.sh`.** Run once from the owner's machine (`--dry-run` prints every change first; safe to re-run), it creates the Workload Identity Federation pool and provider (this repository only, by name and numeric id, and only push or manual runs of `main` or a `v*` tag), one service account per workflow role (`hangar-ci`: Artifact Registry writer on the `hangar` repository; `hangar-deploy`: `clusterViewer` and a namespaced Role on `deployments/hangar`, impersonable only from the `production` environment, under both GitHub's name-based and immutable subject; the canary gets none), the `production` environment with the owner as required reviewer, a tag ruleset so only repository admins create `v*` tags, and the repository and environment secrets the workflows read, with an admin token minted into `HANGAR_DEPLOY_TOKEN` on stdin, never printed. It copies the vault key into Secret Manager, creates the package mirrors' remote repositories, prints the quota requests, the terraform apply and a checklist of what needs a person, then checks it all read-only and prints the command for the first deploy. It narrows an earlier setup: repository copies of deploy secrets, any project role beyond `clusterViewer` on either account (`roles/container.developer` included), other federated identities bound to them, and a provider any ref could use; the check fails if another provider shares the pool. **Fix:** the deploy Role lacked `list`, which `kubectl rollout status` needs, so the first deploy would have failed as forbidden. `images.yml` skips, and `deploy.yml` refuses, on refs Google Cloud doesn't trust. [docs/cicd.md](docs/cicd.md)
- **Infra states: hold, off, and deploys only while up.** `power.sh hold --days N|--until DATE` pauses the power schedule (the scheduled jobs read the hold from the cluster's labels first and exit with a log line; it ends by itself and the schedule resumes, nothing powers up early); `power.sh release` ends it, and `hangar power hold`/`release` (admins, CLI and REST, no MCP tool) do the same through hangar, copied to the cluster by the next scheduled run. `power.sh off` takes everything to zero compute (the drain and suspends of `down`, the sandbox pools, hangar, then the system pool once hangar's pod is gone) and holds it off 7 days; nothing is deleted, the `hangar-data` disk included. `power.sh up` from off brings the system pool, then hangar, then the sandbox pools back, ends the hold, and starts `deploy.yml` for main when main is ahead of what hangar runs (it waits for approval; the scheduled power-up holds no GitHub credential and reports a deploy pending in `hangar power` and doctor instead). `deploy.yml` runs on merges to main: a read-only `state` job (`hangar-state@`, `container.clusters.get` only; `setup-cicd.sh` creates it) skips green while the infra is off, held or down, and coalesces a burst of merges. `hangar status`, `hangar power` and doctor show the hold. [docs/cicd.md](docs/cicd.md#infra-states), [docs/gke.md](docs/gke.md#infra-states)
- **Operator view.** `hangar doctor`, `GET /api/overview` and MCP `fleet_overview` show the power state, the last deploy and its acceptance result, and whether the reaper, reconciler, session and schedule loops pass on time. No new MCP tools.
- **The acceptance suite proves the team release on the cluster, safely on a production install.** `scripts/acceptance/gke.sh` gains `computer` (Chromium under gVisor, a whole PNG of the display's size, 3 s of video, a screen ticket whose view-only viewer can't move the pointer), `egress` (allowed host through the proxy, 403 otherwise, no direct route, no DNS, and with `--with-model` an agent's `env request egress` pending for its owner), `services` (Postgres by name), `envbuild` (a fixture repo builds; a broken install keeps the good build active; `svc`'s dev server; a preview link that works once), `secrets` (a job holding a synthetic token isn't pushed, its events name file and line), `landing` (the PR from the GitHub App; an approval arms auto-merge, a push disarms it), `intake` (a signed synthetic Jira delivery makes a job for the linked person), `scale-smoke` (20 sessions over MCP across 3 test people: caps, isolation, p95 create, no leaks; with `--with-model`, the fair job queue), `power --power-cycle` (pools down and up, timed), `prepull` (the first create after power-up pulls no image), `status` (`hangar status` answers with its sections, and says whether jobs' `frontier` default is capped) and `clouddoctor` (a Cloud Doctor dry run). Dedicated test environments (`accept-*`, kept so their images build once), test repos and test people; everything else it makes is removed at the end, after a failure too, PRs, repo policy and the fixture's file included. Each check's timings go to a JSON report, with what `--with-model`'s turns spent (each capped by `--max-usd`); `deploy.yml` runs the core checks (`--only core --gate core`), which alone decide a rollback, then the team checks in a step that can't fail the deploy. A `credential health` failure (a person's login expiring during the deploy window) is reported by the `doctor` check, never a rollback (`deploy_gate: false`). The power cycle refuses while anyone else has a live session, an active job or a sandbox; cleanup puts back only the policy fields and fixture files that still hold what the run set. No kubectl. The runbook for the first live run: [docs/acceptance.md](docs/acceptance.md).

#### The Cloud Doctor, the operator console, flight records and credential health ([docs/doctor.md](docs/doctor.md), [docs/observability.md](docs/observability.md))

- **`hangar status`, `GET /api/status` and the resource `hangar://status`**, for admins: the power state and last deploy, each background loop's last pass, harness versions (locked, and what each provider's pack installed), builds running, the day's failures by cause (transient or not), egress denies by host, requests waiting for an answer, SLOs (create p50/p95 warm, cold and on a build path; turn start; resume hot and cold, against the observability review's targets), credential health, the nightly pass, and the last warnings hangar logged (its own loggers only, never `uvicorn.access`, each line through `broker.redact`). No new MCP tools: `fleet_overview` gains `failures_24h` and `credential_health`, `list_credentials` gains `health`, `last_ok` and `expires_at`, and `get_job` gains `flight_record`.
- **Flight records** for every job that fails or times out, every session turn outside a job that does, and every job or turn that ran slow against its environment's norm (3× the median of its last 50 clean runs, and 2 minutes over it). Each holds the create's stage history, the end of the run log (256 KB, masked like secret scanning masks, gzipped and sealed with the vault key like a checkpoint part, read and written only once the session is idle), what `env doctor` reports, egress denies, unanswered requests, versions, cost, and a cause decided without a model (`missing_tool`, `egress`, `install`, `model_api`, `pod_replaced`, …) with whether it looks transient. Kept 14 days. `hangar admin records ls|show [--log]`, `GET /api/records`, `GET /api/jobs/{id}/record`, `hangar://jobs/<id>/record`.
- **Credential health, without a model call.** `claude setup-token` tokens by age (they last a year), Codex ChatGPT logins with `codex login status` in the login's sandbox when captured (and by what it checks, elsewhere), Google service-account keys with gcloud in a config of their own (`activate-service-account`, `print-access-token`, the key's `validBeforeTime`). Results go on the credential (`health`, `last_ok`, `expires_at`); a credential that stops working or expires within 14 days shows in `hangar doctor`, `hangar status` and the inbox of whoever renews it (the person for their own, admins for the team's), and a pool with no working login fails the doctor. `hangar cred check [NAME…]`.
- **The nightly pass** at `HANGAR_DOCTOR_SCHEDULE` (`30 0 * * *`, in the power schedule's time zone): credential checks, then the Cloud Doctor. The `ops` loop (SLO samples, record pruning, the nightly pass) has a heartbeat like the others.
- **The Cloud Doctor** ([docs/doctor.md](docs/doctor.md)). Every night (or `hangar admin doctor run`) it reads the flight records since its last run and groups them by kind. Transient causes are counted, and reported only when one keeps coming back. A real one seen in 2 separate runs: a host agents keep being denied, or a secret they keep asking for, becomes a request in the admins' inbox with the evidence (never granted by the doctor); the rest gets one root-cause job per repo, in the repo's own environment, on team credentials, on the `balanced` policy for every harness (Opus on Claude Code), resolved and pinned on the job's session, unless `HANGAR_DOCTOR_MODEL` says otherwise (`frontier`, or `best` for that on a Claude Code team key that may lack Fable access), the evidence handed over as an untrusted file, and a structured answer. Only a high-confidence fix to a skill, `.hangar/environment.yaml` or an environment spec becomes a PR, through the landing path, carrying the runs, jobs and records it rests on; before it is pushed, hangar refuses a change outside those files or to any credential, secret, egress or isolation field. Everything else is a report in the admins' inbox. Its jobs carry job budgets, and a run's jobs together stay under `HANGAR_DOCTOR_MAX_USD` ($10). Findings close themselves when the PR merges, the request is approved, or the failure stops. `hangar admin doctor ls|show|dismiss`, `/api/admin/doctor`, and a `doctor` section in `hangar status`. `hangar admin doctor run --dry-run` (`GET /api/admin/doctor/plan`) says what a run would do, changing nothing.

#### MCP

- **No MCP tool dies with its client, and every one answers within the budget.** `create_sandbox`, `create_sandboxes`, `fork_sandbox` and `build_environment` answer within `HANGAR_MCP_TOOL_WAIT_SECONDS` (150 s). Past that they return the sandbox or build as it stands (`starting`, with a `stage` saying what it waits on) and keep going in the background. Before, an MCP client that gave up on the call (claude.ai stops after about 230 s) cancelled the create, and the sandbox ended in `error`. Destroy, pause, resume, extend, snapshot, `fork_session` and `run_agent` now run on their own task like create, and answer with the work as it stands after `HANGAR_MCP_TOOL_WAIT_SECONDS`. `wait_for_turn` (300 s by default before), `exec`'s `timeout`, `process` `attach` and `terminal_send` waits are capped at it. A test calls every tool against a provider that never answers and fails on any that outlives the budget, so a new tool can't reintroduce the bug. `create_sandboxes`, which the first half of this broke, works again.
- **`build_environment` called again returns the running build** instead of queueing a second job with an empty log (and, with `force`, a second Cloud Build).
- **Stale tool lists are called out.** `serverInfo.version` is `<package>+tools.<hash of the tool list>` instead of `0.1.0`. The claude.ai apps never refetch the tool list, so a call from a client working from an older one gets a line asking to remove and re-add the connector (at most hourly), and an unknown tool's error says the same.
- **`hangar sb exec box -- cmd 'a b'` keeps its quoting** (`shlex.join`); a single argument is still a shell line.
- **An `mcp` acceptance check:** `create_sandbox` over MCP on a multi-harness environment within claude.ai's 230 s, a create whose client drops still comes up, then `exec`; no kubectl needed.

#### Images and packs

- **Images and packs are built before anyone waits, and harness versions are pinned.** `hangar images plan` lists every environment image and harness pack tag the code needs on a provider and which the registry lacks (one HTTP request per tag, no `gcloud` process); `hangar images build` builds and pushes them. CI runs it on every push to main (`.github/workflows/images.yml`, Workload Identity Federation; it skips cleanly until the secrets exist) and `deploy/gke/up.sh` before rollout. `src/hangar/harnesses.lock.yaml` pins every harness (Claude Code 2.1.296 and Antigravity 1.3.3 by vendor checksum, no longer "latest"). A pack build fails unless the CLI reports the locked version, and records what it reported: `list_environments` (`harness_versions`), `hangar pack list` and every turn (`harness_version`) show it. Packs are mounted by digest (`repo@sha256:...`), and `hangar pack publish` no longer overwrites an existing tag without `--force`. In the cluster, image checks ask the registry over HTTP instead of spawning `gcloud`. **Every pack tag changes once with this release**: let CI (or `up.sh`) build them before rollout. [docs/gke.md §3](docs/gke.md#3-environment-images).
- **Harness packs hold the vendor's files, not hangar's launch glue.** Codex's pack has no wrapper script any more: `bin/codex` links to the vendor binary, and hangar adds the bundled `rg` to `PATH` when it sets up the sandbox. A change to how hangar starts a harness no longer changes a pack's digest, which is how #69 forced a Codex rebuild. pi's and Gemini's launchers name their prefix instead of finding it through `dirname` and `readlink` on the agent's `PATH` (harness review B5). This ships in the same release as the pinned harnesses above, so pack digests change once.
- **The harness contract runs in CI, and a nightly canary moves the lock.** The real-CLI tests (driver, harden, verify gate, prompt cache, and new protocol tests) used to skip in CI. They now run against the locked CLIs on every PR that touches harness, driver or isolation code and on main (`harness-contract.yml`; CLIs installed by the packs' own recipes, without root, and cached; a skipped test fails the job). The recorded protocols (Codex's app-server schema as the driver uses it, Claude Code's stream-json messages) live in `tests/fixtures/protocol/` and must match the locked CLIs. Each night `harness-canary.yml` resolves every harness's newest stable release from the vendors' own sources, downloads and checks the published checksums, runs the contract tests against those versions and diffs the protocols. All green: one lock-bump PR whose body is the review packet. Anything red: one `harness-canary` issue with the failures. The bump lands on one approval of its head by an approver (`harness-canary-land.yml`, #96's rule, diff limited to the lock and the records), never without one. Sessions are pinned to the CLI version locked when they were created: a follow-up on a sandbox with a newer CLI hands off instead of resuming. [docs/harnesses.md](docs/harnesses.md)
- **`model: balanced` and `frontier`: the latest strong models per provider, resolved and pinned.** Environments, repo policies, jobs and sessions take a policy (`frontier`, `balanced`, `frontier@openai`) as well as an id. It is resolved to a concrete id when a sandbox or session is created, from Anthropic's `/v1/models`, OpenAI's and Google's model lists, and OpenRouter's for pi. Lists are cached (`HANGAR_MODEL_LIST_TTL_MINUTES`) and refreshed in the background; without one, hangar uses the last resolved id, else a built-in one, and says so. The id is pinned on the session (`model`, `model_policy`) and sandbox (`get_sandbox` → `model`), and shown per harness in `list_environments` (`models`). **`balanced` is the default everywhere** (the owner's decision): jobs, `envs/bare.yaml`, env setup (`hangar env setup`) and the Cloud Doctor (`HANGAR_DOCTOR_MODEL` unset). On Claude Code it is Opus (`claude-opus-5-5` today, by the `line` rule); `frontier` (Fable 5.1, about 2.5 times the price) stays available per environment, repo policy or job. **Hangar sets no spend cap**: until `HANGAR_JOB_BUDGET_MAX_COST_USD` or `HANGAR_PERSON_MAX_USD_PER_DAY` is set, `hangar doctor` warns (`model spend`: jobs have no budget) and `hangar status` says so on its `models` line, whatever the default. **`envs/bare.yaml` now says `model: balanced`** for every harness, instead of the alias `opus`, flash tiers for pi and Antigravity, and Codex on its account default. API keys for the lists: `HANGAR_MODEL_LIST_CREDENTIALS`. [docs/harnesses.md](docs/harnesses.md#models-the-latest-strong-model-per-provider)
- **A create waits only on its own harness's pack.** Packs for the environment's other harnesses are mounted when they're already built. A stale one, after an upgrade changed that harness, is rebuilt in the background instead of holding up the sandbox. This is why the first `python` sandbox after the #69 upgrade took minutes: it rebuilt the Codex pack for a Claude Code sandbox. The image build a create triggers (first use, or an environment change) also builds just that harness's pack, side by side with the image. Scheduled warm-pool syncs never wait on a build. At startup, packs whose harness changed in the upgrade are rebuilt in the background. A create that does wait on its own pack says so in `stage`, with the time so far.

#### Review fixes: trust, dedupe and restarts (Wave 3)

- **An auto-fix review round needs a reviewer the job's person or the repo trusts** (#91's open finding). A round runs with the job's person's login, so on a person's job only their linked account, an admin's, the repo policy's `approvers` or a code owner of every touched path starts one; a team job also takes anyone the GitHub front door trusts. Bots and hangar's own App never do. Every reviewer's text is now an untrusted attachment, each comment fenced and labelled with its author; the instruction is hangar's. Rule 6 in [docs/team.md](docs/team.md#who-is-trusted). **Upgrade note:** a collaborator who isn't linked, an approver or a code owner no longer starts rounds on members' jobs.
- **Slack events are marked handled after they are** (commit after handle, as #84 did for GitHub): a Slack retry of an event a dying process acknowledged but never handled now runs.
- **A restart or a lost sandbox during the base check provisions again and checks the base again** (#82), through #84's restart path, instead of resuming without a baseline (so the base's own failures failed the job) or failing.
- **A Jira delivery over 1 MB is audited (`jira.too_large`) and answered on its issue** (#92): when authentic and its issue waits for an agent, hangar comments once a day that the description is too large. It was dropped without a word.
- **Missed GitHub Projects deliveries are redelivered at startup** (#92): the startup pass also covers each `HANGAR_GITHUB_PROJECTS` organization's webhook (`projects_v2_item`), with the organization's Webhooks read and write permission.
- **Best-of-N attempts the power-down cuts off resume at power-up** (#95), each from its own checkpoint, instead of each failing (`sandbox_gone`).
- **Auto-merge is armed only when the base branch dismisses stale approvals** (#96 finding 7). Otherwise, or when hangar can't read the protection, it doesn't arm and `hangar doctor` fails with the fix; `hangar repo set owner/repo --no-require-stale-dismissal` opts a repo out.

#### The heavy tier: Docker inside a VM, and bigger sandboxes (Wave 4, #117; [docs/environments.md](docs/environments.md#the-heavy-tier))

- **Docker in the sandbox, on a VM of its own, deny by default.** `heavy: true` (or `tier: heavy`) on an environment (an admin's), `hangar repo set acme/app --heavy on`, or `heavy: true` in a repo's `.hangar/environment.yaml` where an admin allowed it (`--heavy allow`; the owner's decision: a repo's own file only *requests* Docker, and unset is `deny`) runs the sandbox on the heavy tier: a Kata microVM on GKE's new `sandboxes-heavy` pool, or an E2B/CubeSandbox microVM, per `HANGAR_TIERS["heavy"]` (off until set; it never falls back past its providers). The image gets dockerd, containerd, runc and the docker CLI with Compose and Buildx (`HANGAR_HEAVY_DOCKER_IMAGE`, `docker:29.8.2-dind`); `hangar-docker` starts dockerd as root inside the VM at claim (a loop-mounted ext4 disk where `/var/lib/docker` is virtio-fs, cgroup nesting, the pod's MTU), so `docker build`, `docker compose` and Testcontainers work and their containers stay in the VM, under the pod's network policy. gVisor stays the default; why Kata and not Docker-in-gVisor is in the docs. On a cluster with GKE's Agent Sandbox add-on, whose policy refuses privileged Kata pods, use the open-source controller or microVMs. [docs/environments.md](docs/environments.md#the-heavy-tier)
- **Compose stacks under the supervisor.** `services: {deps: {compose: docker-compose.yml}}` (or `deps: docker-compose.yml`), and `hangar-agent svc add NAME --compose FILE`: the supervisor runs `docker compose up`, restarts it, keeps its log, and `start` waits until every service is running and healthy (or a `port`/`ready` says so).
- **Resource profiles.** `standard` (2 vCPU / 4 GiB), `large` (8 / 32 / 100 GiB) and `xlarge` (16 / 64 / 200), set on an environment (`profile:`), a repo's policy (`--profile`, and `--max-profile` for what a job or the repo's file may ask for) or a job (`hangar job submit --profile large`, label `hangar.profile`). Large and xlarge run on the heavy pool. One person holds at most 3 large-or-larger and 1 xlarge sandboxes (`HANGAR_HEAVY_PERSON_MAX`), and work no person owns (unlinked senders' jobs, webhooks) shares one team bucket with the same caps; repo builds aren't counted. Heavy warm pools stay off unless `HANGAR_HEAVY_WARM_POOLS`. Sizing and cost: [docs/team-scale.md](docs/team-scale.md#heavy-tier).
- **Docker images through egress policy.** Allowlist sandboxes' dockerd uses the egress proxy (a new `docker` preset opens Docker Hub). `HANGAR_HEAVY_MIRROR` puts hangar's read-only Docker Hub pull-through on the gateway, upstream Docker Hub or an Artifact Registry remote repository for it (terraform `enable_dockerhub_mirror`, with Docker Hub credentials of your own), read with hangar's Google identity, the sandbox's credential in the mirror path, use in the egress audit. `HANGAR_HEAVY_REGISTRY_MIRRORS` adds others (`https://mirror.gcr.io`).
- **Agents know their tier.** `hangar-agent env doctor` starts with the tier, profile, runtime and whether Docker answers; heavy sandboxes get a Docker section in their instructions and a `hangar-docker` skill. A repo whose file asks for Docker it isn't allowed runs on the default tier, and the agent's instructions, the sandbox's warnings and a `WARN` on the doctor's `tier` line say Docker isn't enabled for the repo and give the admin's command. `scripts/acceptance/gke.sh --only heavy` checks a Compose Postgres and a Testcontainers test; CI runs it on Docker (privileged, `HANGAR_HEAVY_DOCKER_PRIVILEGED`, for CI only).

#### Warm caches (Wave 4, #115; [docs/caches.md](docs/caches.md))

- **Dependencies and compile output across sandboxes.** Each repo keeps dependency caches (npm, pnpm, yarn, `node_modules`, uv, pip, `.venv`, Cargo, `target`, Go modules and build cache, Maven, Gradle) keyed by the toolchain and the lockfiles' git blob ids. A lookup falls back to the newest entry for the same toolchain, as `restore-keys` do. They are restored after the clone in the background (`hangar-cache`): the sandbox is ready at once, and the agent is told the caches are warming. Hangar also serves remote compile caches on the gateway's port in the tools' own protocols: sccache (WebDAV), Bazel's HTTP cache (a `~/.bazelrc` block) and the Turborepo remote cache API. Each sandbox authenticates with its git grant, gets the variables it needs, and the repo is left alone. Only a repo's own builds write its shared caches (one per environment); sessions and jobs read them and write a private layer of their own session and branch that nothing else reads; no repo reads another's. Objects are content-addressed chunks sealed with the vault key and checked on every read, in the session bucket's `caches/` prefix, with LRU caps per repo and in total, sizes in `hangar status`, and `hangar admin caches purge`. A fixture project's `npm ci` (162 packages): 4–5 s cold, dependencies back in about 1 s warm. [docs/caches.md](docs/caches.md), [docs/security/build-caches.md](docs/security/build-caches.md)

#### Test results from every check (Wave 4, #116; [docs/jobs/test-results.md](docs/jobs/test-results.md))

- **Structured results, not an exit code and a tail.** Every check hangar runs (the base check, the check after each turn, best-of-N attempts, agent-led setup's validation, the in-turn gate, the deploy acceptance checks) leaves a test run: counts, failures with their messages, every case by test id, coverage, and the commit and tree it ran on. Hangar sets the reporter variables pytest, gotestsum and jest-junit read and collects JUnit from them, surefire, failsafe, Gradle, nextest and vitest, plus Cobertura and LCOV coverage; `verify_reports` (in `.hangar/environment.yaml` or the repo policy) names any other path. `HANGAR_TEST_REPORTS=collect|off`. One parser for all of it (`testreports.py`, which the harness canary now uses too), with defusedxml's rules and size caps, since reports are written by the repo's code.
- **Red bases, exactly.** When both the base check and the check after the turn left complete reports, new failures are the failing test ids minus the base's, instead of ids read from the output's text (which stays the fallback). A check that printed nothing readable no longer makes the PR a draft with `base_red`.
- **Flaky tests.** A test that passed and failed on the same tree, or that the runner passed on a retry, goes on its repo's flaky list. `rerun_flaky` in the repo policy runs a check once more when it failed only on listed tests. The review packet marks them, `hangar status` lists the repos with the most, and the Cloud Doctor counts a failed check with only flaky failures as transient.
- **Where it shows.** `result.tests` on jobs and attempts, a `progress` event in the job's and session's events, the review packet (counts, new failures, flaky tests, coverage change against the base), `TEST-RESULTS.json` in the job's directory for the agent (the prompt points at it), `GET /api/jobs/{id}/tests` and `/api/sessions/{ref}/tests` (`?format=otel`), `hangar://jobs/<id>/tests`. In traces, each run is a `test.run` event and a `test.case` event per failing or flaky test (the kinds `hangar.trace/v1` reserves), with OpenTelemetry's test semantic conventions alongside. No new MCP tools.

#### Interfaces for the sister tool (Wave 4, #114; [spec 0014](docs/specs/0014-sister-tool-interfaces.md))

Hangar stays the runtime; a sister tool in a separate repository inspects harnesses, draws trace timelines and writes and evaluates behavior specs. It reads three thin, versioned interfaces, all owner-scoped and redacted:

- **The effective harness manifest** (`hangar.manifest/v1`, [schema](docs/api/manifest.schema.json)). The exact configuration a turn ran with: the harness and its locked version, the resolved model, the global instructions, skills and the repo's `AGENTS.md`/`CLAUDE.md` by reference and digest, MCP servers (names, transports, endpoints; never credentials), hooks, approvals and permission mode, egress, the environment and its build, resources, budget and policy. Captured as each turn starts (one command reads what the sandbox actually has), stored with the turn (`SessionTurn.manifest` is its digest), with a `config_digest` over the harness configuration alone. `GET /api/sessions/{name}/manifest?turn=N`, `/api/jobs/{id}/manifest`, `/api/environments/{name}/manifest`, `hangar://sessions/{name}/manifest`, `hangar session|job|env manifest`.
- **Trace export** (`hangar.trace/v1`, [docs/api/traces.md](docs/api/traces.md)). A run, a session or a job as OTLP/JSON on the OpenTelemetry GenAI semantic conventions (pinned: semantic-conventions-genai `gen-ai-dev/1.42.0-dev` on core 1.44.0; development status) plus `hangar.*`, with a stable taxonomy behavior specs match on: `turn`, `tool.call` with normalized tool kinds (`shell`, `edit`, `read`, `search`, `web`, `mcp`...), `subagent`, `approval`, and events for steers, verify, file changes, commits, pushes, PRs and CI. `GET /api/sessions/{name}/trace`, `/api/jobs/{id}/trace`, `hangar trace export`. `HANGAR_TRACE_LIVE_TOOLS=true` also sends each turn's tool spans to the configured collector.
- **Experiment jobs** (`hangar.experiment/v1`, [schema](docs/api/experiment.schema.json)). `hangar experiment run spec.yaml` / `POST /api/experiments`: tasks (prompts with repo refs, or issues) × variants (an environment plus an overlay: harness@version, model or policy, approvals, skills, instructions) × trials, as ordinary jobs under the experiment's budgets and fair share, pinned (harness lock, model id, base commit) and isolated (only the trial's harness pack is mounted, never a warm sandbox; exactly its variant's skills and instructions; egress fixed per experiment). Per trial: the manifest, the trace export, verification, and an optional external grader's output, run in a clean sandbox on the trial's patch. An index of trials, not an analysis: effect sizes and reports are the sister tool's. **Upgrade note:** new data directories `manifests/` and `experiments/` under the data dir; nothing to migrate.

#### Review fixes (Wave 4)

- **Creates refill warm pools again** (the #114 review's open finding, from #93). `fleet.create` skipped the refill whenever `envbuilds.pick` answered, and it always answers (an empty `Pick` is truthy), so since repo builds no create refilled a pool and claimed members weren't replaced until the next build or scheduled sync. A create now refills unless it started from a repo build's image or is a trial.

</details>

## The overnight stack (#48–#69)

Twenty-one feature PRs (#48–#66, #68, #69) on top of `2e3e0a3` (main after #43), and the upgrade guide and acceptance script (#67). Upgrading a running hangar: [docs/upgrading.md](docs/upgrading.md), which lists every default that changes. Proving it on GKE: `bash scripts/acceptance/gke.sh`.

### Agents and sessions
- **Live turns: steer, interrupt and tool approvals** for Claude Code and Codex. A small driver runs the turn inside the sandbox. Approvals (`auto`, `ask` or `deny-risky`) reach MCP clients as elicitations, and are also available over REST and the CLI. [docs/steering.md](docs/steering.md). #59
- **The uid split.** On Docker, a turn's driver runs as hangar's own user and the agent as the sandbox user, so code the agent runs can't reach the driver, its key or its control files. GKE and E2B keep one user (`HANGAR_UID_SPLIT`). #66
- **Hangar-owned harness settings.** In a split sandbox, an `ask` or `deny-risky` turn starts its harness from the pack or bake, with hangar's copy of the environment and settings hangar writes, so the agent can't set up a later turn that never asks. The repository's `.claude` settings, `.mcp.json` and skills don't apply there; the environment's settings, MCP servers and instructions and the repository's CLAUDE.md do. Every split harness runs with `no_new_privs`. Hangar reads a split run's status, log and approvals from its own files. `HANGAR_UID_SPLIT=required` also covers `deny-risky`. Codex's pack changes, so republish it. [docs/steering.md](docs/steering.md#hangar-owned-harness-settings). #69
- **Verify inside the turn.** A job's `verify` runs before the agent stops: a Claude Code Stop hook, the driver for Codex, a follow-up turn for the others. Edited test files make the PR a draft. [docs/jobs/agent-loop.md](docs/jobs/README.md). #65
- **PR auto-fix.** Failing CI and trusted reviewers' comments on hangar's own PRs start follow-up turns, with round limits and a cooldown (`HANGAR_GITHUB_AUTOFIX`). The webhook needs new events. #65
- **Prompt caching.** A TTL policy per session or environment (`auto`, `5m`, `1h`, `off`), one model per session (a switch is warned about), best-of-N and fork siblings sharing the first one's cached prefix, and cache savings in usage. #63
- **Faster checkpoints and resume** (about 2x), with unchanged parts copied inside the store. A turn's end is noticed in about 0.2 s, and there are benchmarks under `scripts/bench/`. #53
- **Durable sessions.** Forks copy checkpoints inside the store instead of through memory. A checkpoint survives an agent that deleted its checkout. The usage of deleted sessions is kept. #57
- **Live turn events.** A running turn's log is followed through hangar-envd, so events reach readers in tens of milliseconds on Docker instead of up to a 5 s poll later. Session and job events stream over SSE (`Last-Event-ID` resumes) and MCP subscriptions. [docs/streaming.md](docs/streaming.md). #68
- **The seams between features.** 14 bugs fixed where best-of-N, budgets, `needs_input`, forks, triggers, Slack, A2A and the gateway meet. Best-of-N attempts and the judge are budgeted, and each job has one event stream. #49

### Sandboxes and providers
- **hangar-envd**, a Rust daemon in each Docker and Kubernetes sandbox. It speaks E2B's envd protocol and carries exec, files and terminals without a `docker exec` or pods/exec per call, falling back to those when it can't be reached. The control-plane image builds it. [docs/envd.md](docs/envd.md). #60
- **Streaming to clients.** `exec(stream=true)` sends output as MCP progress notifications, or as SSE over REST. A `process` tool runs background processes you can attach to, write to and kill, and directory watches arrive as resource updates. Every stream has caps per token and per stream, and ends on revocation, destroy, pause and shutdown. [docs/streaming.md](docs/streaming.md). #68
- **E2B-compatible API** at `/e2b`, with a sandbox router and a `sandboxes` token scope, so the stock `e2b` SDKs run on hangar sandboxes. [docs/e2b.md](docs/e2b.md). #61
- **A fast microVM tier.** The `e2b` provider drives E2B's cloud, self-hosted E2B or CubeSandbox (`HANGAR_E2B_FLAVOR`). Sandbox tiers (`fast`, `isolated`), hot resume from paused memory, and an optional nested-virtualization node pool in terraform. [docs/microvm.md](docs/microvm.md). #64
- **Isolation.** On Docker, sandboxes run on hangar's own network, where they can't reach each other, and the single-VM install blocks the metadata server. On GKE, NetworkPolicies give sandboxes an egress baseline and block ingress to them (`deploy/k8s/sandbox-network.yaml`). #48, #62

### Security and front doors
- **Front-door review.** Authorization gaps closed across GitHub, Slack, A2A, REST scopes, OAuth and MCP. Rate limits and caps per caller and per front door, replay protection for signed webhooks and Slack, refusal audits, Slack Connect members gated, and a stricter OAuth redirect policy with an RFC 8707 audience check. #50
- **Git gateway and session pull** hardened against a compromised sandbox: safe extraction of `session pull` archives, the `push-options` capability, reserved session branches, a deadline on the command list, and per-grant and per-source limits. #48
- **Every read of a sandbox-written file is capped.** Body caps follow the token's scope, replay entries are synced to disk, and Cursor's OAuth sign-in works by default. #56

### Setup and operations
- **`hangar up`** (local or `--gke`, with a plan shown before anything is applied), **`hangar connect`** for MCP clients (with `mcp`-scoped tokens), the **`hangar setup github|slack`** wizards, **settings stored in hangar's database** (`hangar config`), and **`hangar doctor --fix`**. #51
- **Database backups**: `hangar admin backup|backups|restore`, every 24 h into the session bucket by default. **Graceful shutdown**: long-polls answer, streams are cut after a grace period, and the pod's grace period is 45 s. #57
- **Observability**: OpenTelemetry traces (off unless `OTEL_*` is set), Prometheus `/metrics` with a `metrics` token scope, a cost view (`/api/usage`, `hangar usage`), and optional manifests for Managed Prometheus, the Prometheus Operator and the OpenTelemetry Collector. [docs/observability.md](docs/observability.md). #55
- **Upgrade guide and live acceptance script**: [docs/upgrading.md](docs/upgrading.md) and `scripts/acceptance/gke.sh`, tested against Docker. `envd`, `envd_dir` and `metrics_enabled` are now flagged as needing a restart when stored with `hangar config set`. The script also checks that a streamed exec arrives unbuffered through the load balancer. #67

### MCP
- **Tasks** (`io.modelcontextprotocol/tasks`) for long tools; **elicitation** for agents' questions and tool approvals; typed results; live resources with subscriptions; and prompts. Pre-2026 clients get stateful sessions (`HANGAR_MCP_STATELESS_HTTP` turns them off). [docs/mcp.md](docs/mcp.md). #52

### Specs
- **0012, Cutting edge: what to adopt next.** A comparison with cloud agents, sandbox platforms and protocols, ending in 15 prioritised items. #54
- **0013, E2B and CubeSandbox as references.** The envd wire protocol, the E2B control API, and where a microVM tier fits on GCP. #58
