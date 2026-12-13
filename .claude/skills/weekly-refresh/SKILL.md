---
name: weekly-refresh
description: Work this week's ticker-sentinel watchlist refresh issue end to end. Checks last week's follow-through and run health, gathers the window's evidence, applies the SPEC 7.0.1 rotation rubric, and recommends the round's decision; after the owner decides, lands the round (SPEC record, config edit, PR, registry, issue comment, post-merge backfill apply). Use when the user says "weekly refresh", "weekly review", "do this week's issue", "watchlist refresh", "rotation round", "refresh #N", or opens a session to handle the Saturday digest issue.
argument-hint: "[issue number, optional]"
---

# weekly-refresh (ticker-sentinel)

Every Saturday the `weekly-refresh` workflow (dispatched by the Saturday daily
report run) opens an issue labelled `watchlist-refresh`, titled "Watchlist
candidate refresh #N: week of YYYY-MM-DD", carrying the weekly digest. A round
decides whether the universe or the bench changes under the SPEC 7.0.1
rubric, records the round in `SPEC.md` through a PR, and closes the issue. The
process is manual on purpose (each round records "Automate-vs-manual: stay
manual"). This skill is that round, in the order past rounds settled on.

Output shapes (SPEC record, config comments, commit subjects, PR body, issue
comment, registry entries) are in
[references/templates.md](references/templates.md). Read it before Phase 4.

Placeholders used below, fixed once in Phase 0:

| | Meaning |
| --- | --- |
| `{N}` | refresh number, which is also the round number |
| `{I}` | the refresh issue number |
| `{MAIN}` | absolute path of the main checkout (`git rev-parse --show-toplevel` there) |
| `{R}` | `{MAIN}/reports/refresh-{N}`, the evidence folder (gitignored) |
| `{BR}` | the round branch: `rotation-round-{N}`, or `rotation-rounds-{A}-{B}` when rounds are stacked |
| `{WT}` | its worktree, `{MAIN}/../ticker-sentinel.{BR}` (what `scripts/new-worktree.sh` creates) |
| `{M}` | the round PR number, once it exists |

## Ground rules (learned the hard way; they override speed)

1. **Nothing changes until the owner decides.** Phases 0 to 3 are read-only:
   no branch, no edit, no fix, no new session or task card. A bug found on
   the way is reported with evidence and a recommendation; fixing it is a
   separate owner decision, asked for in Phase 3. Once the owner decides,
   Phase 4 runs through the PR and the registry open without stopping again;
   it asks before posting the issue comment and before the backfill apply.
2. **Short and calm.** The owner wants where things stand, what the rule
   says, and what you recommend, in that order, in a message that fits on a
   screen. No alarmist framing ("the method is broken"). A surprising number
   gets its cause settled from code and data first (bug or expected?), then
   is said plainly once.
3. **Apply the rule as written.** The rubric once drifted into
   explain-it-away hold lines (retired in round 14). If the rule's answer
   looks wrong, raise that as its own rubric question; do not bend the
   reading to avoid it.
4. **Decisions go through AskUserQuestion**, recommended option first, each
   option saying what happens next.
5. **Every figure traces to a source read this session** (run history,
   artifact, log, digest, cache). Anything not checked is marked unverified
   or left out.
6. **No em or en dashes** in anything: SPEC, config comments, commits, PR,
   issue comment, chat. **No Claude attribution** in commits, PRs or
   comments.
7. **`data/cache/` belongs to the bot.** Never edit it on a branch. A local
   real run rewrites `data/cache/run_history.json`: discard that before any
   commit. `backfill --apply` runs only on main, after the merge, with the
   owner's OK (Phase 5).
8. **The digest compares against the configured list.** When a swap is
   pending or rounds are stacked, read it against the list after the earlier
   swap with an offline replay (Phase 2, step 6) before quoting it.

## Phase 0: Orient (read-only)

```bash
git fetch --prune && git status -sb && git worktree list
```

Main is routinely behind (the bot commits `data/cache/` daily). If it is
clean and only behind, `git merge --ff-only origin/main`. Anything else
(dirty tree, ahead, a leftover round worktree): report it and ask.

```bash
gh issue list --label watchlist-refresh --state open --json number,title,createdAt
```

- `$ARGUMENTS` names an issue: use it.
- One open: that is the round.
- None open: find out which of three cases it is. Saturday's slot run of
  daily-report (dispatched by the hourly heartbeat with `digest` set)
  dispatches the weekly-refresh workflow as its last step.
  1. The digest ran and failed: a failed `weekly-refresh` run around the
     last Saturday (`gh run list --workflow weekly-refresh.yml --limit 8`).
     Report it with its log.
  2. The digest never ran: the last Saturday's slot run
     (`daily-report slot YYYY-MM-DD`) is missing because no heartbeat tick
     arrived that Saturday, or its digest step failed, so no `digest-*`
     artifact exists for this week (`gh` fills in
     `{owner}/{repo}` itself)
     (`gh api "repos/{owner}/{repo}/actions/artifacts?per_page=10" --jq '.artifacts[] | select(.name|startswith("digest-")) | "\(.name) \(.created_at)"'`).
     `weekly-refresh.yml` documents this gap. Tell the owner and recommend
     dispatching it by hand (`gh workflow run weekly-refresh.yml`, a write:
     ask first).
  3. The last issue is closed and its round recorded in SPEC: nothing to do.
- Several open (missed weeks): work them together on one branch, oldest
  first, each round read against the list after the previous one (rounds
  12 and 13, 15 and 16 did this).

Then read, in this order:

1. The issue body: `gh issue view {I}`.
2. `tasks/todo.md`: `## Active workstreams` (anything still open from last
   round?) and `## Next gates (owner)` (last round's summary and its watch
   items for this round).
3. `SPEC.md` 7.0 (rotation process, promotion step, bench refresh) and all of
   7.0.1's `**Working rubric (as of round N):**`. The rubric changes from
   round to round; read it every time rather than trusting the summary in
   Phase 3. Then the last round record:
   `grep -n '^\*\*Round ' SPEC.md | tail -2`.
4. `config/watchlist.yaml`: `universe:`, `bench:`, `screen.candidates`,
   `changes:` (window and rule parameters).
5. The previous refresh issue's closing comment, if there is one:
   `gh issue view {I-1} --comments`.

## Phase 1: Last week's follow-through and run health

Report each item as fine or not, one line each.

- **Owner gates from last round.** Did the backfill apply land
  (`git log --oneline -8 -- data/cache` shows `cache: EDGAR backfill apply
  after PR #M`)? Is the registry entry closed, the round branch merged, its
  worktree gone?
- **Scheduled runs.**
  `gh run list --workflow daily-report.yml --limit 8 --json databaseId,displayTitle,createdAt,conclusion,event`.
  Since 2026-12-12 there is no cron on daily-report: the hourly `heartbeat`
  workflow dispatches one slot run per day, Tue to Sat, on its first tick
  after 05:23 UTC, named `daily-report slot YYYY-MM-DD` (before that, runs
  came from a cron that started up to 17 hours late; their event is
  `schedule`). GitHub can still delay or drop ticks
  (`gh run list --workflow heartbeat.yml --limit 30`). History labels each
  run with the runner's UTC date at startup, so a run that starts after
  midnight UTC carries the next day's date. Five
  new runs since the last digest is a full week; with fewer, the 5-run window
  reaches back into last week and the earlier window ends shift by a run
  (documented digest behavior, `_window_ends` in `src/sentinel/digest.py`).
  Name the gap and what it shifts; it is not a bug by itself.
- **Other health.** `gh run list --workflow weekly-refresh.yml --limit 2`,
  `gh run list --workflow ci.yml --limit 3`,
  `gh issue list --label run-failure --state open`, `gh pr list`.
- **Last round's watch items.** List them now; each one gets an explicit
  answer from Phase 2's evidence.

## Phase 2: Evidence (read-only)

Run Phase 2 from the main checkout. Downloads go to `{R}` (gitignored).

1. **Window table** from the committed history and config:

   ```bash
   .venv/bin/python .claude/skills/weekly-refresh/scripts/evidence.py history
   ```

   It calls the digest's own rule functions (`src/sentinel/digest.py`,
   `rotation.py`), so its verdicts are the digest's, and
   `tests/test_weekly_refresh_evidence.py` holds it to that. What it adds is
   the detail around them: the window's runs, the bottom 3 at each of the
   last 3 window ends, a per-name table (window-end scores, streak, liveness,
   growth, `r40_fcf`, `r40_trend`, decay-gate hits, composite first to last,
   flags), configured names the latest run did not score, every fundamental
   step on the boundary run and inside the window, composite movers split
   into F and T legs, and the bench with its shadow-scoring spell, the
   on-entry test and each name's eligibility. `--outgoing X` reruns the
   on-entry test against a different outgoing name; `--config` and
   `--history` take the replay copies from step 6. If it disagrees with the
   issue, the cause is the inputs (a role change since the digest ran, a
   newer run in the history), so settle that before quoting either.

2. **The digest's JSON** (machine-readable form of the issue), by artifact
   name, since most weekly-refresh runs (every non-Saturday one) carry none:

   ```bash
   gh run download -n digest-{N} -D {R}/digest
   ```

3. **Daily artifacts and logs** for every scheduled run in the window (pick K
   so all of them are covered; the artifact folder `report/{date}/` maps id
   to date). Ad hoc runs are left out: they never write history. Slot runs
   are the ones named `daily-report slot ...`; runs before 2026-12-12 came
   from the cron (event `schedule`).

   ```bash
   mkdir -p {R}
   for id in $(gh run list --workflow daily-report.yml --limit 100 --json databaseId,displayTitle,event --jq '.[] | select(.event == "schedule" or (.displayTitle | startswith("daily-report slot "))) | .databaseId' | head -n {K}); do
     [ -d "{R}/$id" ] || gh run download "$id" -D "{R}/$id" >/dev/null 2>&1 || echo "no artifact $id"
     L=$(gh run view "$id" --log 2>/dev/null)
     echo "$id calls=$(grep -c 'claude responded' <<<"$L") rejected=$(grep -c 'narrative rejected' <<<"$L")"
     grep 'narrative rejected' <<<"$L" | sed -E 's/.*(news tone.*)/   \1/'
     grep 'incomplete at the source' <<<"$L" | sed -E 's/.*(WARNING|INFO)/   \1/' | cut -c1-200
   done
   .venv/bin/python .claude/skills/weekly-refresh/scripts/evidence.py watch {R}
   ```

   That gives the Deterioration watch listings per run (a report with no
   section listed nothing: the section only renders when a name is listed),
   the LLM tone count (rejections in calls), and statements the source
   posted incomplete.

4. **Earnings and posting lag.** For names that reported in the window (last
   round's watch items list them), `data/cache/{T}.meta.json` has
   `next_earnings` and `fetched_at`; once a report passes, `next_earnings`
   moves to the next quarter. A report reaches the fundamental score only
   when the source posts the quarter, often days later, so "reported but F
   flat" is normally lag, not a bug. Every step in the evidence table gets a
   cause: report posted, method switch (the run's `method` field), or a
   backfill apply.

5. **Market context**, only when a shared move needs explaining. Each run
   reads the prior session's close.

   ```bash
   .venv/bin/python -c "import yfinance as yf; c=yf.download(['QQQ','SPY','IGV'], period='15d', progress=False)['Close']; print(c.pct_change().mul(100).round(1).tail(8))"
   ```

6. **Replays** (when a swap is pending, rounds are stacked, or to test a
   config before committing it). Nothing is written to the repo:

   ```bash
   cp data/cache/run_history.json {R}/history.json
   cp config/watchlist.yaml {R}/after.yaml   # edit roles in the copy
   .venv/bin/python -m sentinel.digest --config {R}/after.yaml \
     --history {R}/history.json --refresh-number {N} --date YYYY-MM-DD
   ```

   The digest always reads the last `week_window_runs` runs of the history it
   is given; `--date` only sets the label, and `--refresh-number` the
   heading (it defaults to 1). For an older round, take the history as of
   that round's last run:
   `git log --oneline -- data/cache/run_history.json`, then
   `git show {sha}:data/cache/run_history.json > {R}/history-{date}.json`.

7. **Bench screen**, only when the rule calls for a bench refresh (no
   eligible bench name clears the tail and none is waiting out its first
   window): `.venv/bin/python -m sentinel.screen` (network, writes nothing;
   `--tickers A,B` for a subset). Read its pick against the rule, not just
   its ranking.

## Phase 3: Apply the rubric and recommend (then stop)

The rubric's current shape, for orientation only (as of round 16; the SPEC
text read in Phase 0 wins):

- Act on decay-gate hit counts, not composite deltas.
- **Level rule:** a name in the bottom 3 by fundamental score on the last run
  of 3 consecutive windows, `r40_trend`-live at each, is persistently weak and
  a swap candidate (round 14). A passing `r40_fcf` is context, not a hold.
  Warm-up names (no `r40_trend`, or a data-quality flag) are not a level to
  act on.
- **Replacement:** the highest-scoring eligible bench name growing at least
  `changes.swap_min_growth` (0.15) that clears the tail on entry; a slower
  grower only when no growth-tier name clears. Eligible means live and one
  full window of shadow scoring on the bench. One swap per round, longest
  standing qualifier first.
- **No eligible name clears:** bench refresh via the screen (SPEC 7.0). The
  new name joins the bench and leaves `screen.candidates`, gets a backfill
  dry run on the branch and an owner-gated apply after merge, then waits one
  full window. If a bench name would clear but is still waiting out its
  first window, recheck next round before refreshing.

Possible outcomes: no change; one swap; a swap plus a bench refresh; a bench
refresh alone; a hold with a rubric question for the owner.

Tell the owner, in about this shape and no longer:

```
Refresh #N, window a to b, K runs. Run health: {one line}.
Last week's gates: {done, or what is missing}.
What the rule says: {qualifier or none; pick or why none; bench state}.
Recommendation: {the round's decision}.
Also seen: {at most three short bullets, each with its cause settled}.
```

Then AskUserQuestion: question 1 is the round decision (your recommendation
first, then the alternatives the rubric allows). Add a second question only
for something that needs a decision of its own (a suspected bug: fix in its
own PR, note it in the record, or leave it). **Stop until answered.**

## Phase 4: Land the round (after the decision)

Steps 1 to 8 run without further stops; step 9 asks.

1. **Worktree:** from `{MAIN}`, `scripts/new-worktree.sh {BR}`. Work in
   `{WT}` with its own `.venv` (the script builds it).
2. **Edits**, per the templates: the SPEC.md round record after the previous
   one, the rubric header bumped to this round, a rubric line only if the
   round taught something general; `config/watchlist.yaml` only when roles
   change. Never `data/cache/`. A "no changes" round still gets a record and
   a PR.
3. **A name joining the bench**, or an incoming name with a short cache:
   `.venv/bin/python -m sentinel.backfill --dry-run --tickers {Z}` (network,
   writes nothing). Its output goes in the PR's Mechanics.
4. **Confirm the committed config reads as intended:** replay the digest
   with `--config config/watchlist.yaml` against a copy of the history.
5. **Green bar and dashes:** `scripts/checks.sh` green;
   `git diff main | grep -nP '^\+.*[\x{2013}\x{2014}]'` prints nothing.
   Commit: subject, blank line, body, no trailer.
6. **Review pass, once, before pushing.** Dispatch the `code-reviewer` agent
   with `model: opus` as an independent fact-checker. Its brief names: the
   branch diff (`git diff main...{BR}`), every evidence source and its
   absolute path (`{MAIN}/data/cache/run_history.json`, `{R}`, the
   digest JSON, the issue number), the rule text (SPEC 7.0.1 working rubric),
   and the job: check every figure and every rule application in the diff
   against those sources, and report each mismatch with file and line. The
   brief also states the no-dash rule, the no-attribution rule, and that
   `data/cache/` must be untouched. Fix confirmed findings in a follow-up
   commit (never an amend), rerun the green bar, and note any finding judged
   not worth fixing, with the reason, in the PR's Mechanics.
7. **PR:** write the body from the template to `{R}/pr.md` (with
   `Closes #{I}`, one line per issue when stacked) and dash-check it. From
   `{WT}`: `git push -u origin {BR}`, then
   `gh pr create --base main --head {BR} --title "..." --body-file {R}/pr.md`.
8. **Registry open**, in `{MAIN}`: `git pull --ff-only` (bot commits), add
   the entry under `## Active workstreams` in `tasks/todo.md`, then

   ```bash
   scripts/checks.sh
   git add tasks/todo.md
   ALLOW_MAIN_COMMIT=1 git commit -m "registry: open {BR} (PR #{M})"
   git pull --rebase origin main && git push origin main
   ```

9. **Issue comment:** draft it from the template into `{R}/comment.md`,
   dash-check it, show it to the owner, and post it only on their OK:
   `gh issue comment {I} --body-file {R}/comment.md`.
10. **Stop.** The owner reviews and merges the PR. Never merge it.

## Phase 5: After the owner says it merged

1. In `{MAIN}`: `git pull --ff-only`, and confirm the PR shows merged
   (`gh pr view {M} --json state,mergeCommit`).
2. **Backfill apply**, only if the PR named one, and only after asking. The
   skill runs it on the owner's OK, right after a pull and well clear of the
   daily run (the first hourly heartbeat tick after 05:23 UTC; check
   `gh run list --workflow daily-report.yml --limit 1`), since the bot holds the `data/cache/`
   pen. Once the apply has run, write the commit message to
   `{R}/apply-msg.txt` and dash-check it: subject
   `cache: EDGAR backfill apply after PR #{M} ({Z} bench seed, A to B quarters)`,
   a blank line, then the apply command, its ACCEPT line and overlap counts,
   and which run first scores the name from the deeper cache.

   ```bash
   .venv/bin/python -m sentinel.backfill --apply --tickers {Z}
   git status --short    # only data/cache/{Z}.parquet and {Z}.meta.json may change
   scripts/checks.sh
   git add data/cache/{Z}.parquet data/cache/{Z}.meta.json
   ALLOW_MAIN_COMMIT=1 git commit -F {R}/apply-msg.txt
   git pull --rebase origin main && git push origin main
   ```

   Liveness is read from the latest snapshot, so the apply has to land before
   the next Saturday run for the name to count in the next round.
3. **Registry close:** move the entry to `## Done` in the past tense (merged
   as PR #M, worktree torn down, apply sha), set Active back to
   `- none open.` when empty, and rewrite the round summary and standing watch
   items under `## Next gates (owner)` for round N+1. Then

   ```bash
   scripts/checks.sh
   git add tasks/todo.md
   ALLOW_MAIN_COMMIT=1 git commit -m "registry: close {BR} (PR #{M}), watch items for refresh #{N+1}"
   git pull --rebase origin main && git push origin main
   ```

4. Confirm the issue closed (`gh issue view {I} --json state`); if the PR
   body missed `Closes`, close it with a one-line comment pointing at the PR.
5. From `{MAIN}`: `scripts/rm-worktree.sh {BR}`, then `git fetch --prune`.

## Where things are

| What | Where |
| --- | --- |
| Run history (25 runs kept) | `data/cache/run_history.json`: per run `date`, `run_type`, `method`, `tickers` and `bench`, each name with `score` (fundamental), `composite`, `technical_score`, `r40_fcf`, `r40_trend`, `growth`, `flags`, `rank`, `trend_state`, `death_cross` |
| Per-name cache | `data/cache/{T}.parquet` (quarters), `{T}.meta.json` (`next_earnings`, `fetched_at`, `source`) |
| Digest, rules, screen, backfill | `src/sentinel/digest.py`, `rotation.py`, `screen.py`, `backfill.py` |
| Evidence helper | `.claude/skills/weekly-refresh/scripts/evidence.py`, tested by `tests/test_weekly_refresh_evidence.py` (part of `scripts/checks.sh`) |
| Daily run | `.github/workflows/daily-report.yml`, dispatched Tue to Sat by `.github/workflows/heartbeat.yml` on its first tick after 05:23 UTC; artifact `report` with `report/{date}/report.html`, `scores.csv`, `raw.json` |
| Weekly digest | `.github/workflows/weekly-refresh.yml`, dispatched by the Saturday slot run as its last step; artifact `digest-{N}` (`digest.json`, `digest.md`); opens the issue |
| Process and rubric | `SPEC.md` 7.0 and 7.0.1 (rubric, then one record per round) |
| Registry | `tasks/todo.md`; main only, coordinating session's pen |
