# Jobs only fetch; hangar delivers

Why a job's sandbox never holds a push grant at the [git gateway](../git-gateway.md), and how its work reaches GitHub anyway.

A job's agent never needs to push. It commits and ends its turn, and hangar verifies, scans for secrets, runs the landing checks and pushes. The rules below follow from least privilege.

## Every job's sandbox gets a fetch-only grant

That is every kind of job:

- a plain job, its follow-ups and auto-fix rounds, and each best-of-N attempt;
- env setup's goal and setup agents;
- the Cloud Doctor's root-cause job (which reads untrusted evidence) and fix job.

The gateway answers a fetch-only grant's push with `403` at its first request, before anything reaches GitHub. It audits the refusal (`gw.git.deny`, `fetch-only grant`). No job kind needs a push grant.

## Delivery pushes as hangar, after the checks

hangar mints a second grant for the sandbox, pinned to one ref and one commit. The ref is the job's branch, or an attempt's `<branch>-attempt-<n>`; the commit is the head hangar checked. The grant is good for 10 minutes and dropped when the push ends (`gateway.grant`, `delivery: true`, with the commit).

hangar runs `git push <commit>:<branch>` in the sandbox, with the sandbox's hooks off. The grant goes in an HTTP header for the gateway's URL only. It comes from a 0600 file, read and removed first, never from a command line or `~/.git-credentials`.

The gateway refuses anything else with that grant (another commit, another ref, a tag, a delete) and scans the pack like every push. Upstream the push is made with the gateway's credential (the GitHub App). A copy the agent lifts while the push runs can push only that commit to that branch, which hangar is doing anyway.

## `credential_mode: direct` doesn't reopen it

With the gateway configured, a job's sandbox is in gateway mode whatever its environment's `credential_mode` (or `HANGAR_GATEWAY_FOR_JOBS`) says. So no git credential is written into it. A git credential the environment's `secrets:` map is left out, with a warning on the sandbox.

That holds for a job with no repo too, and for a repo on a host the gateway doesn't serve (`HANGAR_GATEWAY_UPSTREAMS`). Such a repo gets no grant and no credential at all: a job can't clone a private repo there.

Without the gateway (`HANGAR_GATEWAY_URL` unset) a job's sandbox holds the environment's git token and can push wherever it reaches. Consistently, landing never lands such a job ([landing.md](../../landing.md)) and `hangar doctor` warns (`landing: agent tokens`).

## Grants from before

At startup the gateway narrows every grant whose sandbox is a job's, a build's or a validation's to fetch-only (`gateway.narrow`). The token stays, so a job's sandbox kept for follow-ups across an upgrade keeps fetching. The gateway also drops delivery grants a restart cut short.

## What the pin doesn't stop

The pin names the commit, not the branch's value before it, and the gateway has no repository to tell a fast-forward from a force push.

So an agent that lifts the grant while hangar's push runs could force-push that same commit over the job's branch. That would overwrite commits someone else added to the branch since. hangar's own push isn't forced, and fails then.

Auto-fix already pauses when someone else pushed to the branch. Branch protection on `hangar/**` that refuses force pushes closes it.

The commit itself is named by the sandbox's git (`rev-parse`), like everything the in-sandbox checks see. The checks the agent can't influence are the gateway's [scan of the pack](../secret-scanning.md#the-agents-own-pushes) and, for landing, GitHub's view of the PR.

## Sessions keep a branch-scoped grant

Pushing their own branch is what a session's agent is for. Their pushes are scanned in the gateway ([the agent's own pushes](../secret-scanning.md#the-agents-own-pushes)). To push from a job's work by hand, fork its session (`fork_session`): the fork is a session.

## Repo builds and env setup's validation

Both run the repo's `install`; the validation's is unmerged and agent-written. Their sandbox gets:

- the fetch-only grant for its clone;
- the [build secrets](../credentials.md#build-secrets) an admin mapped (a build's only, in `install`'s environment);
- egress per policy.

Nothing else: no credential of the environment (no harness login, no `git_token`, no tool key), none of its `secrets:`, no OIDC cloud token. Without the gateway it gets no git credential at all, so a private repo's build fails and says why.

## Next

<div class="af-next" markdown>

- [What the git gateway covers](coverage.md) What changes for agents, and what the gateway leaves to other controls.
- [How a PR lands](../../landing/how-a-pr-lands.md) What happens to a job's branch after hangar pushes it.

</div>
