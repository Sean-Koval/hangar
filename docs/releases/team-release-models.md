# The team release: steps 10h–11, test results, models and the canary

For the admin upgrading to the [team release](team-release.md) (#75–#117): test reports, model lists, and the canary's setup on hangar's own repository.

Earlier parts of step 10 are on [the heavy tier and build caches](team-release-heavy.md); steps 12–14 and the rollback are on [operations](team-release-operations.md).

## 10h. Test results

**Optional**, nothing to set: every check now leaves structured results ([jobs.md §8](../jobs/test-results.md)).

- Where a runner writes its report somewhere hangar doesn't look, name it in the repo's file or policy: `hangar repo set acme/app --verify-report 'build/**/TEST-*.xml'`.
- `--rerun-flaky` lets a check that failed only on the repo's known-flaky tests run once more.
- `HANGAR_TEST_REPORTS=collect` stops hangar setting the reporter variables; `off` stops it reading reports too.

## 11. Models, the canary and environment setup

### 11a. Model list keys

**Optional.** `frontier` and `balanced` resolve from each provider's live model list. Without a key for a provider, hangar uses the last id it resolved, else a built-in one, and the session says so.

| Policy | Built-in ids |
| --- | --- |
| `balanced` | `claude-opus-5-5`, `gpt-6.1-sol` |
| `frontier` | `claude-fable-5-1`, `gpt-6-astra` |

To list with your accounts (the keys are control-plane credentials: they never reach a sandbox):

```bash
hangar cred add anthropic-models --harness webhook --kind generic   # an Anthropic API key (Ctrl-D)
hangar cred add openai-models --harness webhook --kind generic
hangar config set HANGAR_MODEL_LIST_CREDENTIALS '{"anthropic": "anthropic-models", "openai": "openai-models"}'
hangar env list                                                      # each harness's model, its policy and list price
```

Env setup (`hangar env setup`) uses the same lists; it used to list with the team's harness API keys. [harnesses.md](../harnesses/models.md) has how each provider's strongest model is picked.

### 11b. The harness canary

This step is on **hangar's own repository**, not the repos agents work on ([harnesses.md](../harnesses/canary.md#setup)). The contract tests (`harness-contract.yml`) run on their own. The nightly canary (`harness-canary.yml`, 03:17 ET) opens a lock-bump PR that lands on one approval (`harness-canary-land.yml`).

1. **Branch protection on `main`** is **required** before the first bump lands: a required approval, dismiss stale approvals, and **`contract` as a required check**. Under Settings → General, turn on **Allow auto-merge**. Without required approvals, auto-merge would merge a bump nobody approved.
2. **A dedicated GitHub App (optional, recommended):** Contents and Pull requests: Read and write, no Workflows permission, installed on this repository only. It is not hangar's own App. Store it as repository secrets `CANARY_APP_CLIENT_ID` and `CANARY_APP_PRIVATE_KEY`.
3. **`CANARY_APPROVERS` (optional):** a repository variable with the logins that may approve a bump; the repository's owner otherwise.

Without the dedicated App, the bump PR comes from the workflow token. Then no checks run on it (close and reopen it), and `images` doesn't run on its merge (run it by hand).

### 11c. Agent-led environment setup

**Optional**, nothing to set. `hangar env setup acme/app [--wait | --drift | --every CRON]` starts it. So does `POST /api/env/setup`, or an issue labelled `hangar-env-setup` on GitHub, Jira or GitHub Projects.

It runs a goal agent and a setup agent on `balanced`. It validates the `.hangar/environment.yaml` they write in a clean sandbox with no secrets, and opens a PR through the landing path ([environments.md](../environments/agent-led-setup.md)).

Its budget is the job's, else the repo policy's, else `HANGAR_ENV_SETUP_MAX_COST_USD` ($30) and `_MAX_TURNS` (16). `HANGAR_ENV_SETUP_MODELS` pins a model or policy per harness.

### 11d. The sister tool's interfaces

**Optional**, nothing to set ([spec 0014](../specs/0014-sister-tool-interfaces.md)). These work as soon as it starts, owner-scoped like the rest:

- harness manifests (`hangar session|job|env manifest`);
- trace export (`hangar trace export`, `GET /api/jobs/{id}/trace`);
- experiment jobs (`hangar experiment run`).

`HANGAR_TRACE_LIVE_TOOLS=true` also sends each turn's tool spans to the configured OpenTelemetry collector. `HANGAR_EXPERIMENT_MAX_TRIALS` (200) and `HANGAR_EXPERIMENT_PARALLEL` (8) bound an experiment.

## Next

<div class="af-next" markdown>

- [Steps 12–14 and the rollback](team-release-operations.md) The Cloud Doctor, the console, the vault key, clients and proof.
- [The harness canary](../harnesses/canary.md) The nightly check that moves each harness version forward.

</div>
