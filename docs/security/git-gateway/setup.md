# Turning the git gateway on

For an admin: store the credential the [git gateway](../git-gateway.md) uses upstream, tell hangar where sandboxes reach it, and choose which sandboxes use it.

## Turning it on

1. Store the credential the gateway uses upstream. Either a fine-grained PAT limited to the repos agents work on (Contents read & write):

   ```sh
   hangar cred add github-pat --harness git --kind git_token --file ~/.hangar/gh-token
   ```

   or a GitHub App (recommended; [below](#creating-a-github-app)).
2. Tell hangar where sandboxes reach the gateway, and which credential to use when an environment doesn't attach one:

   | Where | Settings |
   | --- | --- |
   | GKE | `HANGAR_GATEWAY_URL=http://hangar-gateway.hangar.svc:8788` (`deploy/k8s/gateway.yaml` adds the Service and the NetworkPolicy) |
   | Docker on a laptop | `HANGAR_GATEWAY_URL=http://host.docker.internal:8788` and `HANGAR_GATEWAY_HOST=172.17.0.1` (the docker bridge; `0.0.0.0` also works but listens on every interface) |
   | Both | `HANGAR_GATEWAY_CREDENTIAL=github-app` (optional when environments list a `git_token`/`github_app` credential) |

3. Choose which sandboxes use it ([below](#which-sandboxes-use-it)).
4. Run `hangar doctor`: it checks that the gateway answers and that every GitHub App credential can mint a token.

## The gateway's port

The gateway listens on its own port (`HANGAR_GATEWAY_PORT`, default 8788) and serves nothing but `/git` and `/healthz`. So a network policy can let sandboxes reach it without reaching the API, dashboard or MCP endpoint.

`HANGAR_GATEWAY_PORT=0` serves `/git` on the main port instead. Then `/git` is reachable wherever the main port is, through your ingress too. A grant copied out of a sandbox works from there for as long as the sandbox lives.

## Which sandboxes use it

With the gateway configured, **jobs, repo builds and env setup's validation always use it**, fetch-only, whatever their environment says. That holds for every repo on a gateway host (`HANGAR_GATEWAY_UPSTREAMS`).

**Sessions use it by default** (`HANGAR_GATEWAY_FOR_JOBS=true`, which now governs sessions only). For other sandboxes, or to opt a session environment out, set it on the environment:

```yaml
name: api
credential_mode: gateway   # or: direct
credentials: [claude-api, github-app]
repo: {url: https://github.com/me/api.git}
```

In gateway mode no git secret is written into the sandbox, by any path:

- `git_token` and `github_app` credentials are not injected, and SSH keys are left out (with a warning);
- an environment whose `secrets:` maps a git credential into an env var fails to start.

A `github_app` credential is never injected in direct mode either. If an environment asks for the gateway and `HANGAR_GATEWAY_URL` isn't set, its sandboxes fail to start rather than fall back to the token.

## Creating a GitHub App

1. GitHub → Settings → Developer settings → GitHub Apps → **New GitHub App** (under the organization if the repos are an org's).
2. Name it (e.g. `hangar-agents`), set any homepage URL, and turn **Webhook** off.
3. Repository permissions: **Contents: Read and write**, **Pull requests: Read and write** (Metadata: read is added automatically). Leave everything else at *No access*, in particular **Workflows** and **Administration**. Without Workflows, GitHub refuses pushes that change `.github/workflows/`.
4. Create it, note the **App ID**, then **Generate a private key** (a `.pem` file downloads).
5. **Install App** on only the repositories agents work on. The installation id is the number at the end of the installation's settings URL; it's optional (hangar looks it up per repo).
6. Store it without printing the key:

   ```sh
   jq -n --arg id 123456 --rawfile key ~/Downloads/hangar-agents.*.private-key.pem \
     '{app_id: $id, private_key: $key}' | hangar cred add github-app --harness git --kind github_app
   rm ~/Downloads/hangar-agents.*.private-key.pem
   ```

The push is made as the App; commits keep the agent's git identity.

Set `HANGAR_GITHUB_APP_CREDENTIAL` to the same credential and the App also opens the jobs' PRs and lands them on approval. The gateway then uses it for sandboxes that have no git credential of their own, so `HANGAR_GATEWAY_CREDENTIAL` can stay unset ([landing.md](../../landing.md#1-the-github-app)).

## Next

<div class="af-next" markdown>

- [What the git gateway covers](coverage.md) What changes for agents once it is on, and what it leaves open.
- [Jobs only fetch; hangar delivers](delivery.md) How a job's work reaches GitHub without a push grant in its sandbox.

</div>
