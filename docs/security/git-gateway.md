# The git credential gateway

The GitHub token stays in the control plane; a sandbox gets a grant that fetches, and pushes only where it is allowed. Part of the [security model](README.md).

By default (`credential_mode: direct`) a sandbox gets the GitHub token itself, in `GH_TOKEN` and `~/.git-credentials`. It can push to any branch that token reaches. With the gateway, the sandbox holds a grant instead. To use it, [turn the gateway on](git-gateway/setup.md).

## The grant

- The sandbox gets a **grant**: an `hgs_…` token that works only at hangar's gateway, only for the sandbox's repo, and only while the sandbox runs. hangar stores its hash; the token is written once, to the sandbox's `~/.git-credentials`.
- The sandbox's git is pointed at the gateway with `url.<gateway>/git/github.com/.insteadOf https://github.com/` (and the `git@github.com:` and `ssh://` forms). The usual URLs keep working.
- Allowed requests are streamed to GitHub with the real credential. That is a PAT from the vault, or a **GitHub App** installation token. The App's token is minted for that one repo with `contents: write` only, and cached until shortly before it expires.
- Pushes and refusals are in the audit log (`gw.git.push`, `gw.git.deny`) with the refs and the result.
- The grant is revoked when the sandbox is destroyed, expires or disappears; a fork gets its own grant.

## What a grant may push

**What a grant may push depends on the sandbox** ([least privilege](git-gateway/delivery.md)).

| Sandbox | Grant | Why |
| --- | --- | --- |
| A job's, a repo build's, env setup's validation | **fetch-only** | hangar pushes a job's work itself |
| A session's, and one a person creates | **branch-scoped** | its agent is meant to push its own branch |

The gateway reads each push's ref updates before any of the pack is forwarded. A branch-scoped grant allows two things:

- pushes to the sandbox's own branch (the session branch, or `work_branch`);
- *creating* new branches under `refs/heads/hangar/` (`HANGAR_GATEWAY_PUSH_REFS`).

A branch a sandbox created that way becomes its own, and nobody else can update it. The gateway records who created each branch, for [custom session branches](branch-creators.md). That rule never creates a branch under `hangar/session/`, another session's branch, or one that would block either.

The gateway refuses pushes to other branches, deletes, tags (`HANGAR_GATEWAY_ALLOW_TAGS`), push options and signed pushes. Git shows the reason:

```
! [remote rejected] main -> main (hangar: this sandbox may push only to hangar/job-…)
```

**Every push is scanned for secrets before any of it goes upstream** ([the agent's own pushes](secret-scanning.md#the-agents-own-pushes)). A hit refuses the push with the file and line, never the value.

## The repo's REST API, read-only

The same grant reads `GET /gh/api/repos/<owner>/<repo>/…` on the gateway (`ghapi.py`): PRs, review comments, issues, check runs and CI logs. It reads only the grant's own repository, with GET and HEAD only.

Upstream it uses an installation token that asks for read permissions only. If the App lacks one of them, it uses the push token; the gateway lets only reads through either way. The gateway follows redirects to CI logs and archives without the token, and only to GitHub's content hosts and Azure blob storage.

In the sandbox, `HANGAR_GITHUB_API` names it and `~/.netrc` holds the grant for the gateway's host:

```sh
curl -sn "$HANGAR_GITHUB_API/repos/acme/app/pulls/12/comments"
```

## hangar's own GitHub calls

The control plane's own GitHub calls don't go through the gateway. It opens and comments on agent PRs as the GitHub App when `HANGAR_GITHUB_APP_CREDENTIAL` is set. It comments on issues with `HANGAR_GITHUB_TOKEN_CREDENTIAL` ([landing.md](../landing.md#what-each-identity-does)).

## Moved from this page

| Section | Now on |
| --- | --- |
| <span id="turning-it-on"></span>Turning it on | [Turning the git gateway on](git-gateway/setup.md) |
| <span id="creating-a-github-app"></span>Creating a GitHub App | [Turning the git gateway on](git-gateway/setup.md#creating-a-github-app) |
| <span id="jobs-only-fetch-hangar-delivers"></span>Jobs only fetch; hangar delivers | [Jobs only fetch; hangar delivers](git-gateway/delivery.md) |
| <span id="what-the-gateway-does-and-doesnt-cover"></span>What the gateway does and doesn't cover | [What the git gateway covers](git-gateway/coverage.md) |

## Next

<div class="af-next" markdown>

- [Turning the git gateway on](git-gateway/setup.md) The credential, the settings and the GitHub App.
- [Jobs only fetch; hangar delivers](git-gateway/delivery.md) Why a job's sandbox never holds a push grant.
- [What the git gateway covers](git-gateway/coverage.md) What changes for agents, and what the gateway leaves open.

</div>
