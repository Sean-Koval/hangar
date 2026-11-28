# What the git gateway covers

What changes for an agent once the [git gateway](../git-gateway.md) is on, what the gateway stops, and what it leaves to other controls.

## What changes for agents

- **In a session**, `git push` works for its own branch and fails with a clear message elsewhere.
- **In a job**, every push fails with `hangar: this sandbox may fetch but not push`. The job's instructions already say to commit and let hangar deliver.
- **Other repositories.** All github.com git traffic goes through the gateway, so fetching *other* repositories over git is refused: a `git+https://github.com/...` dependency, a second clone. Bake those into the image or vendor them.

## The trade-off for `gh`

In gateway mode `gh` has no token and, in a proxied environment, no host. `github.com` and `api.github.com` aren't allowed hosts any more (the `packages` preset dropped `github`). GitHub takes writes from anyone's token, so it is a way out.

`gh` can't be pointed at the gateway either: it speaks to an Enterprise host over HTTPS only. What an agent needs from GitHub it gets another way:

- hangar opens, comments on and lands PRs for jobs;
- the agent reads its repo's PRs, reviews, issues and CI through the [read-only API](../git-gateway.md#the-repos-rest-api-read-only) (`curl -sn "$HANGAR_GITHUB_API/…"`).

An environment that wants `gh` with a token runs in `credential_mode: direct` with the `github` preset. It accepts that its agent can write anywhere that token reaches.

## What the gateway does and doesn't cover

It covers a prompt-injected agent:

- reading the GitHub token;
- pushing to `main` or another agent's branch, deleting branches or pushing tags;
- using a dead sandbox's grant.

It also covers a job's agent (or a build's `install`) pushing anything at all. So `push`-triggered workflows never run on a branch an agent pushed by itself. It covers secrets in what the agent pushes, as far as the [push scan](../secret-scanning.md#the-agents-own-pushes) recognizes them.

Grant tokens are bound to one sandbox, stored hashed, compared in constant time, and never accepted by the main API. hangar API tokens are never accepted by the gateway.

It doesn't cover:

- what else is *in* the pushed branch: review the PR, and keep secrets out of `push`-triggered workflows;
- egress filtering, which is the environment's `egress` mode ([egress allowlists](../egress.md));
- the model credential, which is still injected unless the environment records through the [model gateway](../../model-gateway.md).

**Force pushes** to the sandbox's own branch are allowed (agents rebase); force pushes anywhere else are refused like any other update. Keep branch protection on `main` as a second wall.

**Inside the cluster** the gateway speaks plain HTTP, so the grant crosses the pod network unencrypted. It is worth little: it dies with the sandbox and reaches one branch of one repo.

## Next

<div class="af-next" markdown>

- [Jobs only fetch; hangar delivers](delivery.md) The fetch-only grant, the pinned delivery grant and what the pin doesn't stop.
- [Secret scanning and redaction](../secret-scanning.md) What the scan of every push recognizes.
- [Egress allowlists](../egress.md) The control for where a sandbox may connect.

</div>
