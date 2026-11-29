# Break-glass: once Tower decides (planned)

The planned half of [the break-glass runbook](break-glass.md): what to do once hangar asks Tower and Tower is down or
wrong.

Spec 0015 (§5–§8, §14) plans it. The modes are built for every kind; `hangar governance local` isn't yet. Check the
CHANGELOG for what has shipped before you rely on a step.

## The modes

| Mode | Who decides | Tower |
| --- | --- | --- |
| `off` (the default) | hangar's own rules, as today | not asked |
| `shadow` | hangar's own rules | asked the same question as a dry run, in the background; a different answer is audited `governance.disagree` and counted in `hangar_governance_disagreements_total{kind}` |
| `enforce` | Tower, failing closed | asked; an `allow` must carry a receipt |

`HANGAR_GOVERNANCE` sets the default mode and `HANGAR_GOVERNANCE_MODES` overrides it per kind
(`tool.call=shadow,landing.approve=enforce`). The kinds are `job.release`, `tool.call`, `landing.approve`,
`egress.request` and `secret.request`. hangar refuses to start in `shadow` or `enforce` without
`HANGAR_GOVERNANCE_URL`.

## When Tower is unreachable

In `enforce`, hangar fails closed, kind by kind (spec 0015 §6):

<div class="af-table--names" markdown>

| Kind | What people see |
| --- | --- |
| `job.release` | The job stays `awaiting_approval`; its issue or ticket says "approval service unavailable" once per outage |
| `landing.approve` | The PR isn't armed; `landing.note` says "approval service unavailable" |
| `tool.call` | The call is denied with "approval service unavailable", and asked again while the driver's deadline allows |
| `egress.request`, `secret.request` | The request stays pending; its owner is told once |

</div>

A `5xx` from Tower, whatever its body (including a `503` that says `deny`), counts as *unavailable*. So do a `429` and
an open circuit: never a policy decision. Pending things are polled again every 60 s and settle by themselves when
Tower answers.

1. **Confirm it is Tower.** `hangar doctor` checks the URL, the credential and the webhook secret (planned, spec 0015
   §7). A `401` that a fresh token doesn't fix, or a `403`, is a credential problem. The doctor fails `governance` and
   hangar doesn't retry until the credential changes. Fix the credential instead of breaking glass.
2. **A short outage:** wait. Nothing is allowed meanwhile, and nothing is lost: jobs keep their place, landings are
   evaluated again on the next push, approval or poll.
3. **An outage that blocks the team:** either put the blocked kinds back to `shadow` (below), or break glass.

## Putting a kind back from `enforce`

Set the kind to `shadow` (hangar decides; Tower is still asked as a dry run, so disagreements keep being counted) or
`off` (Tower isn't asked):

```bash
HANGAR_GOVERNANCE_MODES='job.release=shadow,landing.approve=shadow'   # read on every decision: applies live
```

Nothing is migrated, and receipts Tower already wrote stay (spec 0015 §14). hangar's own checks run in every mode.
`enforce` never makes hangar more permissive than its own rules, so going back to `shadow` or `off` loosens nothing
those rules hold.

Go back to `enforce` once Tower answers again; the spec's bar for a kind's first `enforce` is a week with no
disagreements (§14).

## Break-glass

```bash
hangar governance local --until 4h --reason "Tower down since 14:10, its on-call paged"   # an admin
hangar governance local --confirm                                                     # a second admin
hangar governance status
hangar governance local --end                                                         # once Tower answers
```

An admin starts it, and a **second admin** confirms it: another person, not another token. hangar records who could
hold each token: its person, plus whoever held the token that minted it. The two steps need tokens no one person could
hold both of.

So confirm with your own sign-in (the console or `hangar login --sso`) or a token minted on the server's host
(`hangar token create --person <you>`). A token an admin minted for you through the API counts as theirs too.

**Do this now, not during an outage.** No token from before this release can take a step, admin tokens included.
Each admin signs in once with `hangar login --sso`, or gets a host-minted token, and runs `hangar governance status`
with it. Restart any break-glass started before the upgrade.

Without single sign-on, own-person tokens come only from the host. Anyone with a shell there, or the server's admin
token from the deploy secrets, can mint one for anyone. So two people then rest on host and secret access.

`--until` takes a duration or an RFC 3339 time, at most 24 hours ahead, and it ends by itself. Each step is
audited `governance.break_glass`, and `hangar doctor` warns while it is started or active.

While it is active, hangar's own rules decide an admin's approval of a job release or a landing in `enforce`. That
happens only when Tower can't answer. A Tower that answers still decides, and a member's approval still waits. Each such
decision is audited `governance.break_glass.decision`.

Each decision is also kept to replay to Tower as a record, so its receipts have no gap. That replay isn't built on
either side yet (spec 0015 §16). Break-glass never applies to kinds in `off` or `shadow`, which are local already.

## When Tower denies what it shouldn't

A `deny` whose status is `blocked` or `denied` is Tower's policy, or a person, saying no. The job is rejected with
Tower's reason, the call denied, the landing not armed. Don't break glass to get around a decision.

Fix the rule in Tower, or put the kind back to `shadow` while the policy is tuned. Read the `governance.disagree` audit
entries for the requests where hangar's rules and Tower's differ. An `expired` or `withdrawn` approval means nobody
decided: hangar treats it like its own expiry, and the next request opens a new approval.
