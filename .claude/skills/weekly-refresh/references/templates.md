# Weekly refresh: output templates

Shapes taken from rounds 11 to 16 (SPEC.md 7.0.1, PRs #47 and #58, the
issue #46 comment). Copy the shape, not the wording: every figure is read
fresh from this round's evidence. No em or en dashes anywhere; missing values
are `n/a`.

## 1. SPEC.md round record

Goes after the previous round's record in 7.0.1, before the first
"What the digest carries" block. Bump the rubric header
`**Working rubric (as of round N):**` in the same edit. Add a rubric line only
when this round taught something general; a round-specific fact stays in the
record.

```
**Round N (issue #I, YYYY-MM-DD, window YYYY-MM-DD to YYYY-MM-DD, K runs):**
- Outcome: {no changes | one swap: X out (demoted to the bench, still
  shadow-scored and keeps its cache) and Y in | bench refresh}. {Run health
  in one clause: every daily-report and weekly-refresh run succeeded, or
  which did not and what it cost the window.}
- Reading the digest: {only when the issue needed reinterpreting, e.g. it
  compared against a configured list a pending swap changes; name the replay
  command and what it reported}.
- Level table: {each bottom-N row: ticker (F, `r40_fcf`, Nth consecutive
  window, windows a to b), flags, `r40_trend`; who qualifies; bottom N on the
  window-end run}.
- Replacement: {the pick and why: F, growth percent, `r40_fcf`, `r40_trend`
  live, flags; who else was eligible and why not; where it enters on the
  fundamental leg; cache depth and whether a backfill is needed; its next
  report date}.
- Boundary: {fundamental steps on the first window run, invisible to the
  window delta, and in-window steps, each with its cause (report posted,
  method switch, backfill apply)}.
- Attribution: {composite movers split into F and T legs; market context if
  it explains a shared move}.
- Bench (and refresh): {bench F scores; how many eligible names clear the
  tail against the next outgoing name; screen pick and margin if refreshed;
  backfill dry-run result}.
- Deterioration watch: {N listings in K runs (per-run counts); notable rows}.
- LLM tone (PR #39): {R rejections in C calls (dates, what was dropped)}.
- Decay gate: {hits; lowest `r40_trend` in universe and bench against
  -0.10}. Coverage {L of U live} ({warm-up names}).
- Automate-vs-manual: stay manual.
- Watch items for round N+1: {qualifier counts approaching 3 of 3; names in
  their first windows; earnings dates in the next window (quarters may post
  days later); the tone rejection count}.
- What mattered: {...}. What was noise: {...}.
```

## 2. config/watchlist.yaml (only when the round changes roles)

Swap: move the names between `universe:` and `bench:`, and add a comment in
the universe block next to the previous round comments:

```
  # rotation round N (YYYY-MM-DD, SPEC 7.0.1): X demoted to bench, Y
  # promoted. X {why: N consecutive bottom-3 windows, F}; Y, {why: the
  # highest-scoring eligible growth-tier bench name, growth}, enters {k}th on
  # the fundamental leg.
```

Bench refresh: add the name to `bench:`, remove it from `screen.candidates`
(a test fails on overlap), and comment above `bench:`:

```
# bench refresh (YYYY-MM-DD, SPEC 7.0): Z added from the round N screen
# ({F, growth, flags}), the screen's rule pick once no bench name cleared the
# tail. Eligible to swap in after one full digest window on the bench.
```

`PROJECT_PLAN.md` names no current list; leave it alone.

## 3. Commit messages

Subject, blank line, body. Git reads everything up to the first blank line
as the subject, so the body needs that blank line to stay out of it.

- Round branch, record only: `spec: record watchlist refresh round N ({outcome})`,
  for example `spec: record watchlist refresh round 14 (swap ZS for APPF under the amended rule)`.
  A round that also edits config: `rotation round N: swap X for Y` (add `; bench Z`
  for a bench refresh), like `rotation rounds 15 and 16: swap OKTA for ZETA, then RBRK for GWRE; bench KVYO`.
- Review fixes: a follow-up commit, never an amend: `rotation round N: review fixes ({what})`.
- Registry open (main, `ALLOW_MAIN_COMMIT=1`): `registry: open {BR} (PR #M)`.
- Registry close (main, `ALLOW_MAIN_COMMIT=1`):
  `registry: close {BR} (PR #M), watch items for refresh #N+1`,
  adding `, Z apply {sha}` when an apply landed.
- Backfill apply (main, owner-approved, `ALLOW_MAIN_COMMIT=1`):
  `cache: EDGAR backfill apply after PR #M (Z bench seed, A to B quarters)`.
- Several rounds at once (missed weeks): one branch `rotation-rounds-A-B`, one
  record per round, each read against the list after the previous round.

No `Co-Authored-By` or any Claude attribution in any of these.

## 4. Pull request body

Decisions first, mechanics below. `Closes #I` goes in Decisions so merging
closes the issue.

```
## Decisions

- **{The round's decision in one bold sentence} (owner decision, YYYY-MM-DD).**
  - {The qualifier or the held rows: F, windows, `r40_fcf`, `r40_trend`.}
  - {The pick, or why no swap: F, growth, liveness, where it enters.}
  - {Anything the digest said that the record reads differently, and the
    replay that settles it.}
- **{Bench decision, if any.}**
- **Owner step after merge:** {`python -m sentinel.backfill --apply --tickers Z`
  on main and when it must land, or "none"}.
- Refresh stays manual. {No rubric line or rule change | the new rubric line}.

Closes #I.

## Cost / risk

- {What the first scheduled run after merge will score differently.}
- {Cache state of incoming names; warm-up until an apply lands.}
- {"No scoring formula, weight or threshold changed." when true.}

## Mechanics

- `SPEC.md`: Round N record after Round N-1; rubric header to "as of round N".
- `config/watchlist.yaml`: {exact edits, or "not edited"}.
- {Backfill dry-run output in a fenced block, when a name joins.}
- Evidence read: `data/cache/run_history.json` (runs a to b), the digest
  (issue #I and its `digest-N` artifact), the daily report artifacts
  (Deterioration watch listings) and the Actions logs (LLM tone rejections)
  for all K runs.
- {Offline digest replays, each with its exact command and what it reported.}
- `data/cache/` is untouched on this branch.
- `scripts/checks.sh`: green, {P} passed, on every commit.
- Review: {who reviewed, how many findings, what was fixed in which commit,
  and any finding judged not worth fixing with the reason}.
```

## 5. Issue comment (drafted, shown, posted only on the owner's OK)

Plain language for the owner reading on a phone: one bold outcome line, then
one bullet per section that moved, then the watch list.

```
Refresh #N done: **{outcome}** (PR #M). The process stays manual, and the
round is recorded in SPEC 7.0.1{, with one new rubric line}.

- **Level table: {headline}.** {Rows with F, Rule of 40, window count.}
- **{Swap / bench}:** {...}
- **Technical moves:** {sector or name-specific, with the closes that show it}.
- **Deterioration watch:** {count and the notable row}.
- **Tone:** {R rejections in C calls}.
- **Decay gate:** {hits; lowest r40_trend vs -0.10}. Coverage is {L of U}.
- **Watch for round N+1:**
  - {...}
```

Check before showing it: `grep -cP "[\x{2013}\x{2014}]" {file}` prints 0.

## 6. tasks/todo.md registry (main checkout, coordinating session's pen)

Open, under `## Active workstreams`, in the same direct-to-main commit as
nothing else:

```
- `{BR}` (opened YYYY-MM-DD, PR #M, worktree
  `../ticker-sentinel.{BR}`): refresh #N (issue #I). {Outcome in
  one sentence.} Touches {files} only.
- Owner gate after merge: {apply command, or none}.
```

Close: move the entry to `## Done` rewritten in the past tense (merged as
PR #M, worktree torn down, apply sha), set Active back to `- none open.` when
empty, and refresh the round summary and standing watch items under
`## Next gates (owner)` so the next round starts from them.
