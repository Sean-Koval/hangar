# The team release: step 9, front doors

For the admin upgrading to the [team release](team-release.md) (#75–#117): what to set up on GitHub and Jira so work reaches hangar and approved PRs land.<span id="the-team-release-steps-911-front-doors-and-sandboxes"></span>

Steps 1–8 are on [the procedure](team-release-procedure.md). Step 10 starts with [egress allowlists](team-release-egress.md), and steps 12–14 and the rollback are on [operations](team-release-operations.md).

## 9. Front doors

### 9a. The GitHub webhook

**Required.** Landing needs the `pull_request` event on each mapped repo's webhook. Hooks set up before don't have it:

```bash
hangar doctor --fix      # adds pull_request to every mapped repo's hook
```

### 9b. The GitHub App and landing

**Optional**; required for an approval to land the PR. Until then agent PRs come from the control token and are merged by hand. [landing.md](../landing.md) has the details.

1. Create a GitHub App under the organization with exactly **Contents: Read and write**, **Pull requests: Read and write** and **Metadata: Read**, its webhook off. Generate a private key, and install the App on only the repos agents work on. Don't put it on any bypass list.
2. Store it and point hangar at it:
   ```bash
   jq -n --arg id 123456 --rawfile key ~/Downloads/hangar-agents.*.private-key.pem \
     '{app_id: $id, private_key: $key}' | hangar cred add github-app --harness git --kind github_app
   hangar config set HANGAR_GITHUB_APP_CREDENTIAL github-app
   ```
3. On each repo that should land (**required** for it), set the protection under Settings → Branches or Rules. Require a pull request with at least 1 approval, and dismiss stale approvals on new commits. Require approval of the most recent push, and require status checks. Under Settings → General, turn on **Allow auto-merge**.
4. Turn it on per repo: `hangar repo set acme/app --land auto_after_approval --approver alice --risk-path 'infra/**'`. Then `hangar doctor` checks the protection for every such repo.

### 9c. Jira

**Optional.** [intake.md](../intake/jira.md#jira-cloud) has the details, and Data Center's differences.

```bash
hangar cred add jira-api --harness webhook --kind generic        # the hangar account's API token (Ctrl-D)
hangar cred add jira-webhook --harness webhook --kind generic    # the webhook's secret
hangar config set jira '{"url": "https://acme.atlassian.net", "email": "hangar@acme.com",
  "token_credential": "jira-api", "webhook_secret_credential": "jira-webhook",
  "projects": {"ABC": {"repo": "acme/api"}}, "trigger": {"status": "Ready for agent"},
  "statuses": {"started": "In Progress", "needs_input": "Blocked", "delivered": "In Review"}}'
```

In Jira, under *Settings → System → WebHooks*, create a webhook:

- URL `https://<your hangar>/api/hooks/jira`, with the same secret;
- events Issue created and updated and Comment created, with JQL `project in (ABC)`.

Prefer this signed webhook to an Automation rule.

**Already using an Automation rule (#128)?** An Automation request now starts a job only when all of these hold:

- the issue's history shows the trigger transition within the last 10 minutes (`automation_max_transition_age_minutes`);
- the issue has started at most 3 jobs that day (`automation_max_starts_per_issue_per_day`);
- the request is `"webhookEvent": "hangar:automation"`.

A rule that fires on a schedule or long after the transition is now ignored, audited and alerted to admins. So is one that sends any other event with the token.

`hangar doctor` warns on a token older than 90 days and while issue events don't arrive through the signed webhook. Move issue events to the signed webhook if you can. Otherwise rotate the token (`hangar cred add jira-automation --rotate`) and update the rule's header.

Mapped repos must be in `HANGAR_GITHUB_REPOS`. Then link your teammates' Jira accounts (`hangar person link alice jira <account id>`). An unlinked Jira sender's job always waits for a linked teammate's `/hangar approve`.

### 9d. GitHub Projects

**Optional.** [intake.md](../intake.md#github-projects) has the details.

1. An **organization** webhook, since repository webhooks never get project events. Its payload URL is `https://<your hangar>/api/hooks/github`, as `application/json`, with the same secret as the repository webhooks. It sends only the **Projects v2 items** event.
2. The control token (`HANGAR_GITHUB_TOKEN_CREDENTIAL`) needs the organization's projects: the `project` scope on a classic token, or **Projects: Read and write** on a fine-grained one. To redeliver the board moves hangar missed while down, it also needs the organization's **Webhooks: Read and write** (classic: `admin:org_hook`).
3. The boards:
   ```bash
   hangar config set github_projects '{"acme/7": {"trigger": "Ready for agent", "repos": ["acme/api"],
     "statuses": {"started": "In progress", "needs_input": "Blocked", "delivered": "In review"}}}'
   ```

A board mover is trusted when linked to a person or listed in `HANGAR_GITHUB_TRUSTED`; anyone else's job waits for approval on the issue.

## Moved from this page

| Section | Now on |
| --- | --- |
| <span id="10-sandboxes"></span>10. Sandboxes | [Step 10a, egress allowlists](team-release-egress.md) |
| <span id="10a-egress-allowlists"></span>10a. Egress allowlists | [Step 10a, egress allowlists](team-release-egress.md#10a-egress-allowlists) |
| <span id="10b-short-lived-cloud-credentials"></span>10b. Short-lived cloud credentials | [Steps 10b–10e, sandbox settings](team-release-environments.md#10b-short-lived-cloud-credentials) |
| <span id="10c-environments-that-live-with-the-repo"></span>10c. Environments that live with the repo | [Steps 10b–10e, sandbox settings](team-release-environments.md#10c-environments-that-live-with-the-repo) |
| <span id="10d-preview-ports"></span>10d. Preview ports | [Steps 10b–10e, sandbox settings](team-release-environments.md#10d-preview-ports) |
| <span id="10e-the-agents-computer"></span>10e. The agent's computer | [Steps 10b–10e, sandbox settings](team-release-environments.md#10e-the-agents-computer) |
| <span id="10f-the-heavy-tier"></span>10f. The heavy tier | [Steps 10f–10g, the heavy tier and build caches](team-release-heavy.md#10f-the-heavy-tier) |
| <span id="10g-build-caches"></span>10g. Build caches | [Steps 10f–10g, the heavy tier and build caches](team-release-heavy.md#10g-build-caches) |
| <span id="10h-test-results"></span>10h. Test results | [Steps 10h–11, test results, models and the canary](team-release-models.md#10h-test-results) |
| <span id="11-models-the-canary-and-environment-setup"></span>11. Models, the canary and environment setup | [Steps 10h–11, test results, models and the canary](team-release-models.md#11-models-the-canary-and-environment-setup) |
| <span id="11a-model-list-keys"></span>11a. Model list keys | [Steps 10h–11, test results, models and the canary](team-release-models.md#11a-model-list-keys) |
| <span id="11b-the-harness-canary"></span>11b. The harness canary | [Steps 10h–11, test results, models and the canary](team-release-models.md#11b-the-harness-canary) |
| <span id="11c-agent-led-environment-setup"></span>11c. Agent-led environment setup | [Steps 10h–11, test results, models and the canary](team-release-models.md#11c-agent-led-environment-setup) |
| <span id="11d-the-sister-tools-interfaces"></span>11d. The sister tool's interfaces | [Steps 10h–11, test results, models and the canary](team-release-models.md#11d-the-sister-tools-interfaces) |

## Next

<div class="af-next" markdown>

- [Step 10a, egress allowlists](team-release-egress.md) The intake posture, the egress proxy and package mirrors.
- [The team release](team-release.md) What the four waves add and what you configure.

</div>
