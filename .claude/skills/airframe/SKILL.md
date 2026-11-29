---
name: airframe
description: Build or change web UI, docs pages, charts or marketing pages for the agent-factory suite (hangar, flightdeck, Tower, ai-dlc, Spaceport) with Airframe, the shared design system. Use whenever you write HTML, CSS, JSX, Markdown with HTML, or SVG for these products, or when a user mentions Airframe, af- classes, --af- tokens, the dark cockpit, tail numbers or the theme-vN releases.
license: Apache-2.0
metadata:
  source: https://github.com/Sean-Koval/agent-factory/tree/main/airframe
  docs: https://sean-koval.github.io/agent-factory/airframe/
---

# Airframe

Airframe is the design source of truth for every tool in the suite. It lives in `airframe/` of
Sean-Koval/agent-factory; the tool repos vendor its generated files unmodified (`theme/airframe.css`,
`theme/airframe-components.css`, `theme/airframe-icons.svg`) with `sh scripts/sync-airframe.sh theme-vN`. If
this project has an `airframe/` folder, these files were installed from the Airframe registry; read the
component contracts in `airframe/components/*.md` before writing markup.

## The five rules

1. **Tokens only.** Every color, font, radius, spacing and shadow is `var(--af-<name>)`; never a hex, `rgb()`,
   `hsl()` or a font name of your own. The repos' guard tests fail on a color literal in UI files.
2. **Dark cockpit.** Night is the default theme (true black canvas) and Day must work; switch with
   `data-theme="light"` on `<html>` or any element. Running and queued are grey. Color appears only for
   *needs approval* (`status-approval`, orange diamond), *failed* (`status-failed`, red triangle) and *denied*
   (`status-denied` placard). There is no green, no blue, no spinner, and a status never pulses (the heartbeat dot
   beside a live agent breathes: it is recency, not status).
3. **One hot color.** Signal yellow `brand` is for the one primary action per view and the focus ring. It is
   never a status and never a selection: selection is neutral (`selected`, a `fg` ring or edge).
4. **Tonal, soft, quiet.** Cards are `raised` on `canvas` with no border and no shadow; 8px controls, 12px
   cards, an 18px sheet, 1px lines. What is open or on top is `lifted` with `shadow-2`. **Attention is edge, mark,
   word**: a neutral ground, a 3px status edge on the leading side, the mark and the word; never a status color
   mixed into a surface, never an outline ring. No gloss, blur or gradients; the one glow is a live rail head.
5. **Data first.** Real IDs as tail numbers (`HGR-7Q2K`, `FDK-EXP-0142`, `TWR-APR-0391`) in `af-id` (a 4-character Crockford base32 hash of the real ID, longer only on a collision; the real ID on hover and copy; see guide/IDs.md), real
   numbers in DM Mono with tabular figures. Sentence case everywhere, labels and buttons included: they are
   sans, and mono is only for IDs, numbers and commands. Motion: `--af-dur` / `--af-dur-open` with
   `--af-ease-open`, no springs; reduced motion zeroes them.

## How to use the classes

- Load `airframe.css` (tokens) then `airframe-components.css` (classes). Icons: `<svg class="af-ic"
  aria-hidden="true"><use href="/airframe/airframe-icons.svg#af-<name>"/></svg>`.
- Compose markup from the `af-` classes exactly as the component README shows; do not restyle them. Put what
  Airframe has no component for in the product's own stylesheet, with tokens only, and propose anything shared
  as a variant in agent-factory rather than forking it.
- A product's hue (`--af-product-hangar` and the like) appears only in its mark, the docs header and the
  2px nav marker.
- Type: `.af-type-<style>` or the tokens `--af-font-display` (Archivo Expanded, `font-stretch:
  var(--af-display-stretch)`), `--af-font-sans` (Red Hat Text), `--af-font-mono` (DM Mono).
- Tailwind v4 projects: import `airframe-tailwind.css` after `airframe.css`; utilities are `bg-canvas`,
  `text-fg-muted`, `border-line`, `bg-brand text-on-brand`, `font-display`, `text-body`, `rounded-card`.

## Components (airframe/components/<Name>/README.md is the contract)

| Name | Group | What it is |
|---|---|---|
| Avatar | Foundations | `af-avatar af-avatar--person\|agent\|firm` + `--22\|28\|44`: people round, agents hexagonal, firms square; `af-avatars` stacks; `af-who` beside a name. No hue, no photos. |
| Button | Foundations | `af-btn af-btn--primary\|secondary\|ghost\|danger`, `af-btn--sm`, `af-btn--icon`; `af-btn--text` for sentence-case where people read. One primary per view; Deny is danger beside Approve. |
| Icons | Foundations | 57 stroke glyphs on a 20px grid from the sprite; `af-ic`, `af-ic--14\|20\|24`. |
| InlineData | Foundations | `af-meta` > `af-meta__item` > `af-meta__key` + `af-meta__val`: a sentence-case sans key, then a mono value; never "a · b · c". |
| Label | Foundations | `af-lbl` with optional `af-lbl__sub` and icon: small sentence-case sans naming a card or section. |
| ObjectChip | Foundations | `af-obj` (`a` with `af-obj--link`, or `span`) > source icon, `af-obj__key`, `__title`, `__state`; `af-obj--restricted` shows the key only; the approval mark is the one color; `af-obj__trust` on hover. Never a pill. |
| ProductMarks | Foundations | `af-mark af-hue--<product>`: outline tile with the product glyph; the hue's only other home is the nav marker. |
| Readout | Foundations | `af-readout af-readout--s\|m\|l`: mono digits on unlit cells in a recessed window. |
| Status | Foundations | `af-status af-status--running\|queued\|approval\|failed\|denied\|off` + `<i class="af-status__mark">` + word; `af-status--lit` colors the word. |
| Card | Cards | `af-card` with `af-card__top`, `__body`, `__title`, `__desc`, `__foot`; `af-card--lit` (3px orange edge) only while a person is needed, `--failed`/`--denied` (red edge); `af-grid af-grid--2\|3\|4`. |
| EnvironmentCard | Cards | An image a sandbox boots from: name, purpose, digest, harness; one failed build. |
| SummaryCards | Cards | The four numbers at the top of a console: running, waiting on you, spend today, turn to PR. `af-gauge` has a brand limit bug; `af-gauge--mini` (in a list) keeps it neutral. |
| Composer | Controls | `af-composer` > `af-composer__queued` (Queued · applies after this tool call, with a take-back), `af-composer__box` (textarea, `af-chip` suggestions, one primary Send), `af-composer__why`; `is-disabled` says why. |
| Controls | Controls | Switch, segmented control (`af-seg`), text input with key hint, select, `af-input--area` textarea, `af-chip` options; square and recessed. |
| Navigation | Navigation | 56px app header with product switcher, sentence-case tabs with the 2px product marker, `af-nav__badge` (the orange Needs-you count, never at zero), search, avatar; breadcrumb row. |
| PageHeader | Patterns | `af-page-head` (`--s` for 24 px, `--rule`) > `__text` (`__title`, `__lede`, `__sum` with status + `af-meta` + `af-cap`) + `__actions`. Stacks below 760 px. |
| EmptyState | Patterns | `af-empty[data-kind=no-data\|after-action\|error]`, `af-empty--clear` for "Nothing is waiting on you.", `af-empty--compact`; one primary, one link at most; errors: no icon, no second action. |
| Toast | Patterns | `af-toasts[role=status]` > `af-toast` (`--bad` with the failed mark, `__msg`, one `__act`); bottom centre; held while a dialog, drawer or field is active. `toast()` in airframe.js. |
| Dialog | Patterns | `<dialog class="af-dialog">` > `af-dialog__form` > `__head` (`__title`), `__body`, `__foot` in inspect, refuse, accept order; `--danger` makes the verb a danger button. `confirm()` in airframe.js replaces `window.confirm()`. |
| Drawer | Patterns | `af-scrim` + `af-drawer af-drawer--right\|bottom` > `__head`, `__body`, `__foot`; `is-open`; toast above drawer above scrim. `drawer.open/close` in airframe.js. |
| MasterCaution | Alerts | The one large block of color: flat caution (orange) or warning (red) lamp with a black legend; dark when clear. |
| ApprovalCard | Governance | A held action waiting on a reviewer: command, policy, checks, expiry; inspect / deny (reason required) / approve, approve edited, approve for the session; `af-approval__quorum`; waiting on others is the grey queued ring; verdict rows. |
| Question | Governance | `af-card af-card--lit af-question`: an agent asks a person; the approval diamond with the word Needs input; `af-question__q`, `__ctx`, `__opts` chips, `__free` text (dismisses the options), one primary Answer. |
| Diff | Data | `af-diff` > `__file` (`__path`, `__stat` +N −M), `__hunk` (`__hh`, `__line--ctx\|add\|del` with numbers, sign column, `__code`, `__cmt`), `__thread` with `af-comment` and a Composer; `af-diff__hunk--failed` carries the only color. Greyscale: no red, no green. |
| FleetTable | Data | Dense 32px rows on a tonal panel: tail number, environment, harness and model, status, CPU, age, cost. |
| Terminal | Data | Always dark in both themes; a sentence-case sans bar with the product name bright; quiet ✓ lines, red ✗ lines, prompt and cursor in brand. |
| TraceSpans | Data | One agent turn as a span tree on a timeline; the critical path in brand. |
| DecisionDeck | Fleet | `af-deck` > `af-deck__stack` of `af-decision` sheets (`data-k` 0 on top, 1–2 peek) + `af-deck__side` (n of N over the decisions only, prev/next, skip, up-next, then `af-deck__subtitle` "Stopped" and `af-deck__stopped` for failed and denied); peek cards carry no status edge; inline approve, deny with a required reason (`af-reason`), answer with chips, retry, acknowledge; `af-verdict-line`; calm empty. `deck` in airframe.js. |
| AgentRow | Fleet | `af-runway` > `af-agent` > `af-agent__line` (mark, tail, work + now-line + Heartbeat, owner, harness, StageRail, stage times, sparkline, cost, chevron) and `af-agent__body` > `af-console`; opens in place (`expand`). The **List** view. |
| AgentCard | Fleet | `af-board` > `af-agent af-agent--card` > `af-agent__face` (avatar, tail, ring, work, now-line, capsule, owner); opens in place full width. The **Board** view. |
| ActivityTimeline | Fleet | `af-timeline` > `af-timeline__ev` (`--stage`, `--hold`, `--fail`, `is-last` lit): wall-clock and relative time, the event. |
| StageRail | Fleet | `af-rail` / `af-ring` / `af-capsule` with `--p`; grey while running, status color on the head when lit; solid only for a reported pct, `--est` dotted for an estimate; `--none` not started. |
| Heartbeat | Fleet | `af-hb af-hb--live\|wait`: recency dot + time; breathes only for a live agent, still under reduced motion. |
| FleetConsole | Fleet | The composed Fleet page: headline in words, DecisionDeck on top, List (AgentRow) or Board (AgentCard) below over one selection, the key. The reference for hangar's Fleet. |
| FleetBays | Fleet | `af-bays` > `af-bay af-bay--<state>`: a box per sandbox with task, owner, `af-track` stage track, lease left, one action. |
| FleetColumns | Fleet | `af-statecols`: one column per state, attention first, Running two wide. |
| FleetOwners | Fleet | `af-owners`: people down, environments across, stand tiles in the cells, share of the per-person cap. |
| FleetView | Fleet | Pools of `af-stand` tiles, switchable to session lanes; the whole fleet at a glance. hangar's default pair is List + Board (AgentRow, AgentCard); Bays, Columns, Owners and this view share the neutral tile and the 3px edge. |
| SessionLanes | Fleet | One row per agent session over the last 60 minutes: stages, waits, outcomes. |
| Hero | Marketing | Display headline, lede, two actions and a display-window panel over the dot field. |
| Cover | Gallery | The gallery's 960×320 cover art, tokens only (tiles in brand, fg and the stage greys); not a part for product UI. |

## Docs pages (airframe-docs.css, Material for MkDocs / Zensical)

A docs site loads `airframe.css` then `airframe-docs.css`, not the component CSS, so a docs page uses these classes and
plain Markdown; never the console's `af-card` or `af-btn`. The stylesheet sets headings, the reading measure, tables,
captions and focus on its own: do not restyle them in a site. The classes need `attr_list` and `md_in_html`. Live
examples: https://sean-koval.github.io/agent-factory/airframe/docs-sites/

| Class | What it is |
|---|---|
| `af-eyebrow` | A `<span>` above the `# Title` naming the section. The first paragraph under the title is styled as the lede on its own. |
| `af-hero`, `af-hero--visual`, `af-lede`, `af-hero__visual` | The home page: eyebrow, one headline, one `<p class="af-lede">`, buttons; `--visual` adds a `<figure class="af-hero__visual">` with a real capture. |
| `af-actions` | `<div class="af-actions" markdown>` around a line of `{ .md-button }` links (one `.md-button--primary`): an even, wrapping row. |
| `af-tools` > `af-tool` | Product tiles with the product hue on top (`style="--af-tool: var(--af-product-hangar)"`): `<a class="af-tool"><small>Label</small><b>Title</b><span>Sentence.</span></a>`; `af-tools--2\|3\|4` fix the columns. |
| `af-tiles` > `af-tile` | A grid of link cards: `[<small>Label</small> **Title** One sentence. *Foot*](page.md){ .af-tile }` inside `<div class="af-tiles" markdown>`; a leading image is the tile's picture (`a.png#only-dark` + `a-day.png#only-light` for both themes); `af-tiles--2\|3\|4` fix the columns. |
| `af-steps` | `<div class="af-steps" markdown>` around an ordered list: a numbered procedure on a rail; start a step with `**Verb.**`. |
| `af-phases` > `af-phase` | A sequence grouped into phases: each `<div class="af-phase">` holds `<b>Name</b>`, an optional `<small>` note and an `<ol>` of steps (`start="4"` continues the count). On phones the phases stack. |
| `af-next` | `<div class="af-next" markdown>` around a list of `- [Page](page.md) One sentence.`: the page's way onward. |
| `af-figure` | A full-width `<figure>` with a sentence `<figcaption>`. A Night / Day pair is `shot.png#only-dark` + `shot-day.png#only-light`. |
| `af-figure--lead` | The screenshot a page leads with: `<a href=full><img></a>` (a pair allowed), card radius and a hairline. |
| `af-figure--frame` | A hairline around any other capture. |
| `af-figure--tile` | A poster in a row of figures (a clip's first frame): a 4:3 window on the top of the capture. |
| `af-figure--scroll` | A wide drawing or a terminal still: on phones the picture keeps 28rem (`--af-figure-min`) and the figure scrolls sideways under the scroll hint; the caption stays. One picture (or one Night / Day pair) per figure. |
| `af-figure--bleed` | On a page with `hide: toc`, a wide drawing runs 4rem into the margin from 1400px up. |
| `af-only-wide`, `af-only-narrow` | Show an element from 960px up, or only below it (a wide drawing and its stacked twin). |
| `af-table--compact` | A wrapper `<div markdown>` for a long reference table: tighter rows. |
| `af-table--stack` | A wrapper `<div markdown>` for an index table: on phones each row stacks, the first cell as its name. |
| `af-table--names` | A wrapper `<div markdown>` for a table of two or three columns whose first column is a code name: on phones each name gets its own line above its row, so nothing breaks mid-word or scrolls. Opt-in from theme-v20; not for a table whose first column is prose. |

Tables need no class for these: from 600px, and on phones in a table of four or more columns, a `code` name in the first column never breaks mid-word; on phones a
table of three or more columns scrolls in its frame with a fade on the edge that has more. A page prints in Day. A Mermaid diagram fits the column unless it is wrapped in
`<div class="af-diagram--scroll" markdown>`: then it keeps 28rem (`--af-diagram-min`) and scrolls the same way on phones. Do not add local no-break, scroll or previous / next footer rules to a site.

A table with an empty header row (`| | |`) is a fact sheet: no header, a key column. Admonitions are grey unless a
person must act: `!!! warning` is the approval role, `!!! danger` / `failure` the failed role. Long markup or lists go
in `??? note "Title"` (closed by default).

## Helpers (airframe.js, optional)

`theme/airframe.js` is one ES module with no dependencies: `status(role, word)`, `icon(name)`, `meta([[key, val]])`,
`btn(label, {kind, sm, icon, text})`, `avatar(kind, initials, {size})`, `obj({source, key, title, state, href, restricted,
approval, trust})`, `tag(text)` return markup matching the contracts with every value escaped; `toast(msg, {tone, action,
timeout, critical})`, `await confirm({title, body, ok, cancel, danger})`, `drawer.open/close(el)`,
`expand.open/close(agent)` (a row or card opening in place), `deck.next/prev/go/leave` (the decision deck),
`roving(root)` (arrow keys over rows and tiles) and `duration(name)` (0 under reduced motion) carry the behaviour,
including alert inhibition (non-critical toasts wait while a dialog or drawer is open or a field has focus). Use it instead
of writing your own `status()`/`btn()` builders; in a React app compose the same classes.

## Copy

Short, plain, specific: "HGR-3MX9 is holding at PR. Push to main needs your approval." Numbers are the proof
("38 of 41 passed"). No emoji, no exclamation marks, no lorem ipsum, no "we". Status words: Running, Queued,
Needs approval, Needs input (a question, same diamond), Waiting on 2 others (queued ring, grey: nobody here is needed),
Failed, Denied, Spun down. A deny needs a reason; an approve may carry a note. Diffs are greyscale. Live surfaces say
"Agent has control" (grey) or "You have control" (brand).

## When something is missing

Do not invent a color or a component. Say what Airframe lacks, build the minimum with tokens in the product's
own CSS, and note it for agent-factory. The brand book has the detailed rules, one page per question in
`airframe/guide/`: `brand.md` (the hub and the principles), `Writing.md` (voice, casing, words to avoid), `IDs.md`
(tail numbers, units, ratios), `Color.md` (roles, Night and Day), `People.md` (who has the controls, avatars),
`Type.md`, `Layout.md` (spacing, radius, borders, cards, texture), `Motion.md` (motion and focus), `Iconography.md`,
`Consume.md` (loading the theme). `Status.md` is a hub of its own: `Cockpit.md` (when a status takes color, the
accepted bends), `Attention.md` (edge, mark, word), `Grouping.md` (which status a group shows), `Examples.md` (status
words by product), `Decisions.md` (Needs approval, Needs input, Approve and Deny, waiting on others, alert inhibition).
So is `Data.md`: `Tables.md`, `Inline.md` (keyed inline data, objects by reference), `Charts.md` (readouts, charts,
sparklines, gauges), `Traces.md` (traces and lanes), `Fleet.md` (the fleet board), `Diffs.md`. `Products.md` is whole.
On the site they are
https://sean-koval.github.io/agent-factory/airframe/guide/brand/ and its siblings (lowercase). The gallery renders
every component in both themes:
https://sean-koval.github.io/agent-factory/airframe/gallery/
