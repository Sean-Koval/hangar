# The team release: step 10a, egress allowlists

For the admin upgrading to the [team release](team-release.md) (#75–#117): what to set so intake jobs keep starting, and how to proxy an environment's sandboxes.

Step 9 is on [front doors](team-release-sandboxes.md); step 10 continues on [sandbox settings](team-release-environments.md).

## 10a. Egress allowlists

Egress stays `open` for people's own work until you say otherwise; intake jobs get at least `allowlist`. [security/egress.md](../security/egress.md) has how a proxied sandbox works.

### Intake posture (#123)

`deploy/k8s/config.yaml` now sets `HANGAR_GATEWAY_URL`, `HANGAR_EGRESS_URL` and `HANGAR_INTAKE_POSTURE: "enforce"`. If your `hangar-site` or database settings leave the gateway off, GitHub, Slack, Jira, Projects and webhook jobs are refused until it is on. Turn it on before you upgrade; the `warn` switch is [gone](../upgrading.md#removed-switches):

```bash
hangar doctor | grep -i intake                   # the gateway, the egress proxy, each intake environment's mode
```

Intake jobs in an `open` environment cold-start, since warm sandboxes there are on the open network. For warm starts, map intake repos to an environment with `egress: {mode: allowlist}` and its own `warm_pool` ([security/front-doors.md](../security/front-doors.md#intake-posture)).

On a laptop with Docker Desktop, proxied sandboxes can't start, so intake work needs Linux or GKE.

### Where the proxy runs

**GKE: `HANGAR_EGRESS_URL`** is **required** before any environment uses `allowlist` or `none`. Without it such sandboxes fail to start, saying so. Step 5 already applied the Service port and the NetworkPolicies:

```bash
hangar config set HANGAR_EGRESS_URL http://hangar-gateway.hangar.svc:3128   # or in hangar-site; restart
kubectl -n hangar rollout restart deploy/hangar
```

**Docker on a Linux host** has two requirements for proxied environments:

- Docker Engine 26.0.0 or later (or 25.0.4, 23.0.11). Older engines forward DNS out of internal networks (CVE-2024-29018), and hangar refuses them.
- A host firewall that drops input must accept TCP 3128 and 8788 from `hangar1`.

E2B and Docker Desktop can't enforce egress, so proxied environments don't start there.

### Which environments are proxied

- **Per environment (admin):** `egress: {mode: allowlist, presets: [packages], allow: [docs.python.org]}`. A repo policy can add hosts and tighten the mode (`hangar repo set acme/app --egress-mode none`).
- **`HANGAR_EGRESS_DEFAULT` (optional):** `allowlist` makes every environment that doesn't set a mode proxied. Turn it on only after the URL above works, and after checking what each environment's agents need.

Agents ask for a missing host with `hangar-agent env request egress HOST`, which waits for you in `hangar requests` and the inbox.

### Package mirrors (#107)

With `HANGAR_GATEWAY_URL` set, proxied sandboxes read PyPI, npm and Go through `/pkg/…` on the gateway ([security/package-mirrors.md](../security/package-mirrors.md)). There is nothing to do on Docker, where hangar caches files on the data volume (`HANGAR_PACKAGE_MIRROR_CACHE_MB`, 1024).

On GKE, optionally put Artifact Registry remote repositories behind it, so the cluster pulls from Google's cache:

```bash
gcloud artifacts repositories create pypi-remote --location=us --repository-format=python \
  --mode=remote-repository --remote-python-repo=pypi --remote-repo-config-desc="PyPI"
gcloud artifacts repositories create npm-remote --location=us --repository-format=npm \
  --mode=remote-repository --remote-npm-repo=npmjs --remote-repo-config-desc="npm"
for r in pypi-remote npm-remote; do
  gcloud artifacts repositories add-iam-policy-binding $r --location=us \
    --member="serviceAccount:$HANGAR_SA" --role=roles/artifactregistry.reader
done
hangar config set HANGAR_PACKAGE_MIRRORS \
  '{"pypi": "https://us-python.pkg.dev/PROJECT/pypi-remote", "npm": "https://us-npm.pkg.dev/PROJECT/npm-remote"}'
```

- **Go.** Keep Go on the public proxy unless an AR Go repository's fetches from origins are acceptable (security/README.md explains).
- **Direct mode.** Proxied environments in `credential_mode: direct` that clone from GitHub need `presets: [packages, github]` now.
- **The read-only GitHub API** through the gateway: give the GitHub App *Actions*, *Checks* and *Issues*: Read. Without them it falls back to the push token, reads only.

### Browsers (#107)

Rebuild computer environments' images (`hangar env build NAME`). Chromium sends GREASE ECH, which the proxy refuses, and the new image turns ECH off by policy.

## Next

<div class="af-next" markdown>

- [Steps 10b–10e, sandbox settings](team-release-environments.md) Cloud credentials, repo environments, preview ports and the agent's computer.
- [Egress allowlists](../security/egress.md) How a proxied sandbox reaches only the gateway and the proxy.

</div>
