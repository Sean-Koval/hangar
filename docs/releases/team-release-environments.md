# The team release: steps 10b–10e, sandbox settings

For the admin upgrading to the [team release](team-release.md) (#75–#117): cloud credentials, environments that live with the repo, preview ports and the agent's computer.

Step 10a is on [egress allowlists](team-release-egress.md); step 10 continues on [the heavy tier and build caches](team-release-heavy.md).

## 10b. Short-lived cloud credentials

**Optional**; required for environments with `cloud:` ([security/credentials.md](../security/credentials.md#short-lived-cloud-credentials)).

1. Set `HANGAR_OIDC_ISSUER` if `HANGAR_PUBLIC_URL` isn't the https URL to use. AWS fetches `<issuer>/.well-known/openid-configuration` itself, so for AWS it must be public.
2. Trust the issuer in the cloud. On GCP, that is a workload identity pool with the JWKS from `/oidc/jwks.json` uploaded, granting `principal://…/subject/hangar:env:<env>`. On AWS, it is a role whose trust policy checks `:sub`.
3. Re-upload the JWKS after each `POST /api/cloud/rotate`.

`lifetime_minutes` is now at most 60, and tokens are renewed while the sandbox runs. Lower any environment that sets more.

Where the cloud fetches the JWKS itself, set `HANGAR_OIDC_KEY_ROTATION_DAYS` (90, say) to rotate the signing key on a schedule. Where it is uploaded, upload it again after each `cloud.key.next` audit entry.

## 10c. Environments that live with the repo

Nothing to set: a repo opts in by committing `.hangar/environment.yaml` ([environments.md](../environments.md)).

- **Build secrets** are **required** for a repo whose file names `build_secrets`. Its builds fail, naming the id, until an admin maps it: `build_secrets: {NPM_TOKEN: npm-ci-token}` on the environment or the repo policy. Preferably also run `hangar cred exposure npm-ci-token control_plane`.
- **Service images (optional):** `HANGAR_ENV_SERVICE_IMAGES` lists what `services:` may run (Docker's official images by default). `HANGAR_ENV_SERVICES_MAX_CPUS` and `_MAX_MEMORY_GB` (2 and 2) bound them per sandbox.

## 10d. Preview ports

**Optional** (off until set). Preview ports need:

- a registrable domain of its own, not a subdomain of your company's or hangar's, with wildcard DNS pointing at hangar;
- on GKE, a wildcard certificate for `*.<domain>` on hangar's ingress;
- on GKE, `deploy/k8s/preview-network.yaml`'s `allow-hangar-sandbox-ports` NetworkPolicy.

```bash
hangar config set HANGAR_PREVIEW_DOMAIN hangar-preview.example.net    # restart
```

## 10e. The agent's computer

Nothing to set: an environment opts in with `computer: true` (its image gets a layer).

**Optional:** `HANGAR_PR_MEDIA_LINKS=signed` embeds screenshots and demos in PRs through expiring links anyone holding them can open. Leave it `off` for private repos.

## Next

<div class="af-next" markdown>

- [Steps 10f–10g, the heavy tier and build caches](team-release-heavy.md) Docker in a VM of the sandbox's own, and where caches are stored.
- [Short-lived cloud credentials](../security/credentials.md#short-lived-cloud-credentials) How a sandbox gets a cloud token without a stored key.

</div>
