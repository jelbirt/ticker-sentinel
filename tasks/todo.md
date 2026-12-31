# ticker-sentinel: workstream state

This file has a pen: the COORDINATING SESSION opens and closes workstream
entries here as small direct-to-main commits (adopted 2026-08-16). Workstream
branches must not edit this file; parallel branches editing the same bullets
made every second merge conflict here.

## Pen registry (serialized shared state)
- `data/cache/` (committed parquet fundamentals cache AND `run_history.json`,
  the cross-run change-detection state added in Phase 4): pen held by the
  **scheduled GitHub Actions job**, which commits `cache: refresh fundamentals`
  straight to main after scheduled runs (the existing `git add data/cache` step
  picks up both). Workstream branches must not modify `data/cache/` contents;
  expect to rebase over bot commits before merging. Local real runs write
  `run_history.json`; discard that change rather than committing it.

## Active workstreams
- none open.

  One branch per workstream via `scripts/new-worktree.sh <branch>`; main is the
  review inbox; merge back via PR.

## Accepted residuals (2026-08-14 audit; considered and deliberately not fixed)
- Neighbour rank shifts on partial basis-flip days: a same-basis name's rank
  row can move mechanically when a neighbour's basis flips; suppressing it
  would hide real moves. Accepted as informational noise.
- `universe_removed` renders a bare "dropped from scored universe" when a
  ticker vanishes with no scorecard to carry an unscored reason. Accepted:
  the reason is only ever known when a scorecard exists.
- One config test pins `week_window_runs == 5` as a literal. Accepted as a
  deliberate config-value pin; the retention test asserts the derived
  relation instead.

## Done
- `rotation-rounds-19-20` (2026-12-31, merged as PR #68, worktree torn
  down, apply `ba78703`): refreshes #19 and #20 (issues #66 and #67). No
  swap: SNOW and IOT qualified at 3 of 3 (round 18's revenue-fallback steps
  backed out of the streak count, owner decision 2026-12-31), and no
  eligible bench name cleared KVYO's 35.8. The screen's pick, QLYS (63.2,
  growth 10.4 percent), joined the bench and left `screen.candidates`; its
  apply took it from 6 to 16 quarters. Round 20 waited for QLYS's first
  window instead of screening again.
- `schedule-heartbeat` (2026-12-12, merged as PR #63 on 2026-12-13 02:09
  UTC, worktree torn down): GitHub's cron for daily-report started 11.5 to
  16.7h late the week of 2026-12-07, and the weekly digest's `workflow_run`
  chain behind a UTC-weekday gate could skip silently. An hourly heartbeat
  (`heartbeat.yml`, :41) now dispatches daily-report once per Tue to Sat
  slot (first tick at or after 05:23 UTC, titled `daily-report slot
  YYYY-MM-DD`), and Saturday's slot run dispatches weekly-refresh as its
  last step. Merged on Sunday UTC, so no Saturday redispatch.
- `claude/revenue-alias-fix-4ee6e7` (2026-12-12, merged as PR #65,
  worktree torn down): Yahoo stopped serving the "Total Revenue" row for
  all 28 configured names and the alias fell back to Operating Revenue (1
  to 7 percent low for ADSK, TEAM, RBRK, IOT, APPF). Revenue now reads Gross
  Profit + Cost Of Revenue (matched the cached totals on all 140 overlapping
  quarters); Operating Revenue is a flagged last resort reconciled against
  the cache in both directions. The cache repairs itself: an entry without
  `revenue_label` refetches once on the next real run. No apply.
- `rotation-round-18` (2026-12-12, merged as PR #64, worktree torn down):
  refresh #18 (issue #62). GTLB out to the bench (4th consecutive bottom-3
  window, fundamental 30.7) and KVYO in (35.8, growth 27.0 percent, first
  full window done), clearing the tail on either reading of the revenue
  defect (33.3 as reported, 35.7 backed out). KVYO's cache already held 16
  quarters, so no backfill apply. SPEC 7.0.1 gains a rubric line: a step
  with the newest column unchanged is a source change.
- `rotation-round-17` (2026-12-06, merged as PR #61, worktree torn down):
  refresh #17 (issue #59), the first round worked through the
  `weekly-refresh` skill. No changes: GTLB qualified at 3 of 3, but no
  eligible bench name cleared; KVYO would clear by 0.14 and was still in its
  first window on the bench. SNOW's count follows the digest (owner
  decision, 2026-12-06): 1 of 3. No backfill apply.
- `weekly-refresh-skill` (2026-12-06, merged as PR #60, worktree torn
  down; no issue): adds the `weekly-refresh` skill
  (`.claude/skills/weekly-refresh/`), which works the Saturday refresh issue
  end to end with one owner stop at the round's decision, and its read-only
  evidence helper, which takes its verdicts from `digest.py` and is covered
  by `tests/test_weekly_refresh_evidence.py`. Two review passes, 19 findings
  fixed. Refresh #17 (issue #59) is the first round run through it.
- `claude/rotation-rounds-15-16-994aaa` (2026-11-28, merged as PR #58,
  worktree torn down): refreshes #15 and #16 (issues #55, #56) recorded
  together. Round 15 swapped OKTA out for ZETA; round 16, read against the
  list after round 15, swapped RBRK out for GWRE; KVYO joined the bench from
  the screen (35.8, clearing HUBS by 0.14). Apply `ce97220` (owner-approved,
  run on main after the merge): KVYO 7 to 16 quarters, 20 of 20 overlap
  checks matched; scored from the new cache at 35.8, `r40_trend` -0.047,
  live.
- `claude/fix-fixed-asof-date-c331c0` (2026-11-28, merged as PR #57,
  worktree torn down): from 2026-11-17 five tests and the hand-run
  `--dry-run` read the real clock while the fixture statements (newest
  quarter 2026-04-30) passed the 200-day staleness limit, so nothing scored.
  The dry run and the tests that reach it now run as of a fixed moment
  (`FIXTURE_NOW`, 2026-08-15 11:00 UTC); a real run reads its date once at
  startup. CI also runs weekly (Sunday 06:17 UTC). CI on main green again at
  `5a8ec3d`.
- `bench-zeta` (2026-11-14, merged as PR #54, worktree torn down; no
  issue): ZETA joins the bench from the first growth-first screen and
  leaves `screen.candidates`. Apply `041030e` (owner-approved): 7 to 16
  quarters, 20 of 20 overlap checks matched; scored from the new cache at
  fundamental 63.3, `r40_trend` +0.073, live.
- `bench-refresh` (2026-11-14, merged as PR #53, worktree torn down; no
  issue): growth-first swap rule (owner, 2026-11-14: the best clearing bench
  name growing 15 percent or more, a slower grower only as fallback;
  `changes.swap_min_growth`), a weekly swap check and bench-depth line in
  the digest, and the dry-run `python -m sentinel.screen` over
  `screen.candidates`. Five review passes before merge (809 tests). First
  live screen: ZETA is the rule's pick (63.3, growth 41.0), KVYO second;
  benching ZETA is a separate owner-gated PR.
- `rotation-round-14` (2026-11-14, merged as PR #52, worktree torn down;
  closes issue #50): retired the round-7 `r40_fcf` hold. A level-rule
  qualifier is now swapped for the top bench name if that name enters
  above the bottom 3 (one swap per round, longest-standing first, counted
  in consecutive bottom-3 windows, ties to the lower score). First swap
  under it: ZS (10 windows, F 16.7) to the bench, APPF (F 55.5) in, 5th
  of 20. OKTA next in line with GWRE as its replacement; after that no
  bench name clears the tail on entry.
- `rotation-round-13` (2026-11-14, merged as PR #51, worktree torn down;
  closes issues #48 and #49): round-12 catch-up record (issue #48 had been
  skipped) and round-13 record in SPEC 7.0.1, plus the "a quarter lands
  when Yahoo posts it, not when the company reports" rubric line. No
  changes in either round: ZS, OKTA and TEAM qualified and passed
  `r40_fcf`, so the round-7 hold kept all three. Round 14 retired that
  hold and found the records had counted ZS by qualifying round (5th to
  7th) instead of bottom-3 window (7th to 9th). NOW, PLTR and TEAM
  quarters waited 8 days because Yahoo rolled `next_earnings` forward
  before posting the quarter (refetch gap; noted, no fix scheduled).
- `rotation-round-11` (2026-10-25, merged as PR #47, worktree torn down;
  closes issue #46): round-11 record in SPEC 7.0.1 plus the "a scoring-
  method switch steps fundamentals on the switch run" rubric line. No
  changes: ZS (5th window), OKTA and TEAM all qualify at 3 of 3 and all
  pass the rule, so all held; the absolute floor is deferred by owner
  decision (every qualifier is low on SBC or dilution penalties, so a raw-F
  floor would count them twice). PR #45 stepped CRWD, DDOG and IOT +10 F on
  10-21 as predicted, no other F moved. Stay manual. Fact-check pass moved
  MNDY's 11-09 report to round 14 and marked PLTR's 11-02 as a boundary
  step.
- `spec/p2-methodology` (2026-10-21, merged as PR #45, worktree torn down):
  the two P2 findings of the 2026-10-20 audit, spec in
  `tasks/spec-p2-methodology.md`. Dilution now reads basic average shares
  (diluted as a disclosed fallback); CRWD, IOT and DDOG lose a false dilution
  flag and gain 10 F. The SBC gap penalty is restated as an explicit second
  tier (-10 above 15 percent of revenue, a further -10 above 20); no score
  changes, and SBC-inflated now renders instead of High SBC, never beside it.
  Runs carry a scoring `method` (now 2) and the first run on a new method gets
  one note. Amendment 1 (owner approved 2026-10-20): a cache without a
  `basic_shares` row refetches once, so every name switches on the same run.
  The switch lands on the first scheduled run after the merge (2026-10-21
  10:13 UTC; no 10-21 daily run had fired by then); refresh #11 should read
  the CRWD, IOT and DDOG steps as the method change (SPEC 7.0.1 round-11
  watch line).
- `fix/audit-p3` (2026-10-21, merged as PR #44, worktree torn down): P3
  findings of the 2026-10-20 methodology audit. Fixed: earnings refetch capped
  at 14 days past a report date, relative strength date-aligned, market cap
  repriced on shares outstanding gated within 10 percent of guarded diluted,
  annual revenue through ALIASES, stale config comment. Not a bug (documented
  in code): EV takes the newest debt and cash independently because Yahoo
  leaves debt empty in non-disclosing quarters.
- `rotation-round-10` (2026-10-20, merged as PR #43, worktree torn down;
  closes issue #42): round-10 record in SPEC 7.0.1 plus the "read breadth
  before names" rubric line. No changes: all 8 attention names fell on the
  technical leg in the 10-14 and 10-16 software selloff with every
  fundamental flat, ZS (4th window) held as a passing qualifier, OKTA and
  TEAM at 2 of 3. Stay manual. Fact-check pass fixed where the T cliffs
  landed (PANW and NET on the quiet 10-15 close, not the sector day).
- `rotation-round-9` (2026-10-10, merged as PR #41, worktree torn down;
  closes issue #38): round-9 record in SPEC 7.0.1. No changes: ZS (3 of 3
  windows) held as a passing qualifier, OKTA and TEAM at 1 of 3. Stay
  manual, revisit when the decay gate first fires. Fact-check pass fixed
  the gate run count (25 retained runs, not 30) and three wording points.
- `fix/deterioration-double-count` (2026-10-10, merged as PR #40, worktree
  torn down): one price event counts once in the Deterioration watch. A
  technical breakdown merges with its own 1-run drop, and the week drop
  counts beside a 1-run drop only when the decline was underway before
  today. Replay over 24 runs: 22 listings to 12. Rule in SPEC section 4.
- `fix/tone-rejection-logging` (2026-10-10, merged as PR #39, worktree torn
  down): `_llm_brief` logs why a tone narrative was rejected (no usable
  `<REPORT>` block, dropped digest ticker, claim or sentence opener naming
  a name with no headlines). Accept/reject behavior unchanged.
- `fix/edgar-capex-addend` (2026-10-04, merged as PR #35, worktree torn
  down; apply commit `5c71174`): two capex derivation fixes in
  `data/edgar.py`. An addend filed only cumulatively with nothing else
  filed inside its span (HUBS 10-K-only intangibles, OKTA nine-month 0)
  carries its value into the quarter it ends on instead of dropping it,
  guarded against a mid-year addend tag switch and disagreeing facts. A
  fiscal Q4 filed only under the sibling base tag (FTNT's 10-K
  ProductiveAssets) is that year minus the chosen base's nine months, only
  when the start dates match and any sibling nine months agree within 1
  percent. The apply filled 18 empty capex cells across 10 names, overwrote
  nothing; HUBS, OKTA and FTNT leave warm-up (coverage 15 to 18 of 20; MNDY
  and SHOP remain).
- `rotation-round-8` (2026-10-04, merged as PR #36, worktree torn down):
  refresh #8 (issue #34, closed). ESTC (level rule 3 of 3, the only live
  name failing the Rule of 40) to the bench, ADSK promoted (F 73.6,
  `passes_all_r40`, technical leg 0 in a downtrend; the tape does not veto
  a promotion). ZS held as a penalty case.
- `fix/schedule-drift` (2026-10-04, merged as PR #37, worktree torn down):
  the daily cron moved 10:00 to 05:23 UTC (scheduled starts had drifted 3
  to 11 hours late, past the open), `fetch_prices` drops an unfinished
  same-day bar before 16:30 New York time with a note, the weekly digest
  chains off the scheduled Saturday daily run via `workflow_run` (known
  gap: if GitHub drops that run, no digest and no alert, dispatch by hand),
  and the digest's attention list splits into "Persistent decay" and
  "Persistently weak" subheadings.
- `rotation-round-7` (2026-09-29, merged as PR #33, worktree torn down):
  refresh #7 (issue #31, closed). No watchlist change; bench refreshed from
  an in-memory screen of 28 candidates: ADSK, APPF, GWRE in (all
  r40_trend-live, pass r40_fcf, 18 to 23 percent growth), TWLO out (fails
  r40_fcf on corrected data). ZS held (passes r40, low on penalties); ESTC
  (fails r40) not swapped because no bench name entered above the bottom 3,
  decided at round 8 against the new bench. Four rubric lines added in SPEC
  7.0.1. Post-merge apply `3001feb` seeded the three adds (7 to 16 quarters
  each).
- `fix/edgar-revenue-tag` (2026-09-29, merged as PR #32, worktree torn
  down): the backfill's EDGAR revenue tag choice took a pre-2018 `Revenues`
  series over the live contract-revenue tag, so WDAY, TWLO, MDB, HUBS and
  NOW never got revenue history; the most recent deriving tag now wins.
  Apply commit `3001feb` (with the round-7 bench seeds, 7 accepted, 0
  rejected) filled 41 revenue cells for WDAY, MDB, HUBS, NOW with no
  existing value changed (TWLO left out, dropped from the bench). Rescored:
  MDB 44.1 and NOW 63.2 go r40_trend-live (coverage 13 to 15 of 20), WDAY
  24.1 live, HUBS 35.8 still insufficient_history on capex holes (open
  follow-up: missing capex quarters, mostly fiscal Q4, also block OKTA,
  FTNT, TWLO).
- `digest-persistently-weak` (2026-09-20, merged as PR #30, worktree torn
  down): the digest computes the level-rule "persistently weak" table (bottom
  N fundamental scores on the last run of N consecutive full windows,
  r40_trend-live with no data-quality flag at each, r40_fcf pass/fail against
  the shared `R40_BAR`), and the bench table carries the fundamental leg.
  Config keys `changes.weak_bottom_n` and `changes.weak_windows` (both 3).
  Rebuilt on the 2026-09-19 history it matched the round-6 hand read line
  for line. Review fix landed: bench rows pair last observed fundamentals
  with the last observed composite. Left cosmetic: the parent heading still
  reads "(persistent decay)" above a row that is not decay.
- `rotation-round-6` (2026-09-20, merged as PR #29, worktree torn down): the
  refresh #6 round (issue #28, closed) and the first swap under the level
  rule: S demoted to the bench (reversible, its cache history survives the
  prune), SHOP promoted; MNDY and HUBS held as technical noise on flat
  fundamentals; ESTC surfaced and held. Window membership fixed as bottom 3
  on the window's LAST run, and the row must print `r40_fcf` pass/fail (ZS
  is bottom 3 on penalties with a passing r40). SHOP backfill dry run: 10 of
  10 quarters already cached, EDGAR holds nothing older, no post-merge
  `--apply`; `r40_trend` goes live around 2027-02. Coverage 13 of 20 live
  until then. Stay manual.
- `rotation-round-2` (2026-08-23, merged as PR #23, worktree torn down): the
  refresh #2 calibration round recorded in SPEC 7.0.1 (issue #22, closed with
  no watchlist changes). All five attention names held: fundamentals,
  revisions and short interest are identical across a window by construction
  (they only step at the weekly refresh boundary), so the whole composite move
  was technical and the bench did not fall with it. Three rubric lines added:
  a zero decay-gate hit count is silence rather than reassurance for a name
  still in `r40_trend` warm-up; an in-window composite delta is always
  technical; the attention list detects change, not level. The decay gate was
  investigated and deliberately left unchanged: it was structurally unfirable
  universe-wide until the EDGAR backfill fed the 2026-08-18 run (0 of 20 names
  had an `r40_trend`, now 11 of 20), so its zero hit count is a warm-up plus a
  quiet month, not a defect. Round-1 open item closed: TEAM was the cache gap,
  not alias drift. Carried to refresh #3: every attention name qualified via
  the composite-drop leg that round 1 discounts while the gate leg contributed
  nothing, so the rubric as written leaves nothing actionable, which the
  automate-vs-manual call has to resolve. Watch item logged, not acted on: S
  sits at the `fundamental_score` 0.0 clamp, so its decay is censored.
- `ops-hygiene-3` (2026-08-16, merged as PR #19, worktree torn down): the
  audit backlog closer, ending the 2026-08-14 audit list. `constraints.txt`
  pins the transitive dependency set for every install path (the three
  workflows, CI, local setup, worktree venvs; regenerate per its header
  comment when upgrading deps). `report.timezone` is wired display-only into
  the report header ("built HH:MM ZONE"); persisted run dates, directory
  naming and change detection are provably unaffected, and an unloadable
  zone degrades to UTC with a data note. MNDY's skip reason now names the
  real blocker in all four sites: 20-F/6-K filer, XBRL facts annual and
  half-year only, no 3-month periods (per the 2026-08-16 EDGAR
  investigation; owner accepted the warm-up path, no 6-K parser).
- `guard-escape-anchor` (2026-08-16, merged as PRs #17 and #18, worktree torn
  down; #18 re-landed the content a stacked merge base made #17 miss): the
  last escape-detection hole in `.claude/hooks/pre-commit-guard.sh`. An
  override (`ALLOW_MAIN_COMMIT=1`, `SKIP_CHECKS=1`) now counts only in
  command-prefix position, quoted spans are masked before the scan, heredoc
  bodies are dropped unconditionally, and every ambiguous case is decided
  toward NOT escaping. Merely naming an escape in a commit message no longer
  switches the guard off.
- `commit-guard-attribution` (2026-08-16, merged as PR #16, worktree torn
  down): the guard blocked worktree commits as main commits whenever shlex
  could not tokenize the message quoting; heredoc bodies are now stripped
  before parsing and an unparseable command has its `cd`s replayed so the
  commit is judged against the directory it actually runs in. Adds
  `tests/test_pre_commit_guard.py`.
- `rotation-evidence` (2026-08-16, merged as PR #15, worktree torn down):
  bench shadow-scoring, structurally quarantined (never in ranking, diffs,
  alerts, the baseline gate or the watchlist median) and persisted under a
  new sibling `bench` key in `run_history.json` at schema version 1
  (additive; the key first appears in the wild with the next scheduled bot
  run). Digest rotation groundwork: coverage-gap and decay-streak counters,
  data-quality vs business flag split, `--json` twin uploaded as a
  weekly-refresh artifact, `retention_runs` 12 -> 25 (the one authorized
  watchlist.yaml line).
- `ops-hygiene-2` (2026-08-16, merged as PR #14, worktree torn down):
  weekly-refresh failure alerting on the daily-report pattern, the LLM news
  prompt now fits the char cap by construction (per-ticker round-robin trim,
  fail-open when even one headline each cannot fit), and the rotation
  promotion step (seed plus backfill) written into SPEC 7.0 and the digest
  owner checklist.
- `twelvedata-check` (2026-08-16, merged as PR #13, worktree torn down): the
  Twelve Data fallback now requests `adjust=all` (its default is split-only
  while yfinance serves split and dividend adjusted; verified empirically on
  AAPL) and honours the run's period depth (`--deep` 2y maps to 520 bars,
  was hardcoded 260). The degradation note states the basis as requested,
  not guaranteed, since Twelve Data silently ignores unsupported adjust
  values.
- `backfill-amendment` (2026-08-15, merged as PR #11, worktree torn down;
  final apply commit `4cd9d67`): Amendments 1+2 to the backfill spec, plus
  three main-session verification fixes (tag precedence on derived quarters,
  gate-arbitrated composite capex base). Amendment 2's diluted_shares
  exclusion satisfies the share-count-guard standing requirement below. The
  apply accepted 23 of 24 (MNDY structurally excluded), +159 quarters, 135
  holes filled, TEAM restored to pre-2621e02 first; 11 names r40_trend-live
  and 18 of 24 on true TTM growth as of the apply, remainder self-heals as
  quarters accumulate.
- `share-count-guard` (2026-08-15, merged as PR #12, worktree torn down):
  `diluted_shares` integrity at two layers, after investigating the PR #10
  dry-run CRWD/NOW mismatch and finding the cache CORRECT (CRWD split 4:1 on
  2026-07-02, NOW 5:1 on 2025-12-18; yfinance restates every served quarter
  and auto-adjusted prices agree, so those cached values must never be
  rescaled). Merge time: cached share history is rebased by the factor the
  overlapping quarters agree on, so a split cannot leave the row half
  restated. Read time: cells outside 0.33x to 3x of shares outstanding (new
  meta key) are dropped, and a >1.5x neighbour step keeps the side closer to
  shares outstanding, dropping every reading when no reference can arbitrate.
  The scrub never touches the cache, so a false positive cannot destroy
  accumulated history. Related data fix landed direct to main as `b33044c`:
  PANW's 4 pre-split cells from the `2621e02` backfill (2023-10 back to
  2022-10) rescaled x2, verified per cell against SEC filings. Standing
  requirement for any future backfill apply: split-adjust `diluted_shares` or
  exclude the field per ticker, since the overlap gate cannot see basis
  breaks beyond its window.
- `hygiene` (2026-08-15, merged as PR #9, worktree torn down): audit items 3,
  4, 5, 7, 8, 9: test/config decoupling, unknown-config-key warnings, digest
  coverage false positive, run-history schema-version guard, market-holiday
  note, and the docs/packaging nits.
- `news-quality` (2026-08-15, merged as PR #8, worktree torn down): the dead
  company-name matching path revived by normalizing yfinance legal names to
  their trading name.
- `history-backfill` (2026-08-15, merged as PR #10, apply commit `2621e02`
  landed, worktree torn down): one-time SEC EDGAR backfill tool deepening the
  committed cache behind a per-ticker verification gate, plus the R40-trend
  warm-up disclosure and the bench keep-set fix. Spec:
  `tasks/spec-history-backfill.md`. The live apply run accepted 6 tickers and
  rejected 17; the follow-up findings are the `backfill-amendment` workstream
  above.
- `run-integrity` (2026-08-15, merged as PR #7, worktree torn down): audit
  fixes 1, 3, 7 shipped: TTM windows anchor on the newest complete quarter
  (bounded 2-column skip, "scored as of" note), windows spanning a >120-day
  column gap degrade to insufficient data, degraded runs are reported but
  neither diffed nor saved as baseline (`changes.baseline_min_fraction`),
  diffs compare like for like across a basis change, and universe_removed
  rows carry the unscored reason.
- `news-matching` (2026-08-15, merged as PR #5, worktree torn down): 1-2 char
  tickers now need explicit symbol context, so macro headlines ("U.S.",
  "S&P 500") stop being attributed to SentinelOne; the narrative fabrication
  guard is split from the coverage check; rendered hrefs are restricted to an
  http(s) allowlist; the headless claude call runs with no tools.
- `ops-alerting` (2026-08-15, merged as PR #4, worktree torn down): silent run
  failures made loud: a requested email that does not send exits non-zero, and
  daily-report.yml gained a failure-alert issue, a concurrency group,
  artifact/cache steps that survive that non-zero exit, a rebase-and-retry
  cache push, and step-scoped secrets with no raw input interpolation.
- `weekly-refresh-digest` (2026-08-14, merged as PR #2, worktree torn down):
  Phase 4.1 shipped: sentinel.digest module + Saturday weekly-refresh workflow
  opening the owner-assigned watchlist-refresh issue; bench now a structured
  `bench:` key; review findings fixed (degraded-run deltas, calibration label,
  test coupling, workflow concurrency). First digest issue expected Sat
  2026-08-15 12:00 UTC.
- `variety-deterioration` (2026-08-06, merged as PR #1, worktree torn down):
  Phase 4 shipped: run-history state file, What-changed and Deterioration-watch
  sections, watchlist 8 -> 20 (CYBR/CFLT swapped for FTNT/ESTC after
  delisting), Twelve Data pacing. Spec/plan: SPEC.md + tasks/plan.md. Note: PR
  checks were absent due to the 2026-08-06 GitHub Actions outage; local bar was
  green with the same script.

## Next gates (owner)
- Weekly watchlist candidate refresh: live since 2026-08-15. A digest issue
  opens Saturdays (label `watchlist-refresh`, owner-assigned); do the refresh
  from the issue. Bench: WDAY, ZM, S, ESTC, ZS, OKTA, RBRK, GTLB, QLYS (a structured `bench:`
  key in watchlist.yaml). Calibration complete: rounds 1-5 (issues #6, #22, #24, #25, #26)
  all closed with no changes; the option-3 decision (2026-08-31, SPEC 7.0.1
  round 3) is STAY MANUAL, reaffirmed 2026-09-17 (round 5: 14 of 20
  r40_trend-live, gate 0 hits in 25 runs), revisit when the remaining
  warm-up names go r40_trend-live or the decay gate first fires. Round 6
  (issue #28, 2026-09-19) made the first swap: S out to the bench, SHOP in
  (PR #29). Round 7 (issue #31, 2026-09-26) read the computed level table
  (it matched the expectation: ESTC and ZS qualify), held ZS as a
  penalty case and refreshed the bench instead of swapping ESTC (PR #33).
  Round 8 (issue #34, 2026-10-03) swapped ESTC for ADSK (PR #36) and the
  capex fix (PR #35, apply `5c71174`) took HUBS, OKTA and FTNT out of
  warm-up. Round 9 (issue #38, 2026-10-10) made no changes (PR #41): the
  first chained digest arrived on schedule, ZS held again, automation stays
  manual. Round 10 (issue #42, 2026-10-17) made no changes (PR #43): a
  sector selloff moved the whole attention list on the technical leg,
  PR #40's Deterioration watch and PR #39's tone logging checked out (10
  listings, 0 rejections in 30 calls). Round 11 (issue #46, 2026-10-24) made no changes (PR #47): the level
  table became three held qualifiers (ZS, OKTA, TEAM), the absolute floor
  is deferred until TEAM (11-05) and ZS (11-24) report or a qualifier
  fails the rule, and PR #45's method switch stepped CRWD, DDOG and IOT on
  10-21 as predicted. Rounds 12 and 13 (issues #48 and #49, recorded
  together 2026-11-14, PR #51) made no changes: an earnings-season and
  market selloff moved the attention list on the technical leg, and the
  same three qualifiers held. Round 14 (issue #50, 2026-11-14, PR #52)
  retires the round-7 `r40_fcf` hold, which had left no path to a swap,
  and swaps ZS for APPF under the amended rule. PR #53 (2026-11-14) made the
  swap growth-first and added the weekly bench check and the screen; its
  first screen picked ZETA, benched by PR #54 with its history applied
  (041030e). Rounds 15 and 16 (issues #55 and #56,
  recorded together 2026-11-28, PR #58) made two swaps, one per round: OKTA
  out for ZETA, then RBRK out for GWRE; KVYO joined the bench (apply
  `ce97220`). Round 17 (issue #59, 2026-12-06, PR #61) made no changes: GTLB
  qualified at 3 of 3, but KVYO, the only bench name that clears behind it,
  was still in its first window. Round 18 (issue #62, 2026-12-12, PR #64)
  swapped GTLB out for KVYO; the same day PR #65 fixed the revenue source
  (Yahoo dropped "Total Revenue"; five steps that week were that fallback,
  not business). Rounds 19 and 20 (issues #66 and #67, recorded together
  2026-12-31, PR #68) made no swap: SNOW and IOT qualified, no eligible
  bench name cleared, and QLYS joined the bench from the screen (apply
  `ba78703`). Standing watch items for refresh #21 (Sat 2027-01-02): QLYS is
  first shadow-scored by the next daily run after the 12-31 merge, so its
  first full 5-run window ends with refresh #22 (Sat 2027-01-09) at the
  earliest; until then the rule waits rather than screening again, and once
  eligible it is the likely pick with SNOW out first (it cleared the tail by
  27.4 in the screen). HUBS at 2 of 3: a third qualifier if it holds a
  bottom slot. The October quarters for the eleven names still on July (ten
  January-year names and GWRE) and CRWD's and ZS's hollow columns, from the
  next weekly refetch (01-01 or 01-02). No report in the next window (NOW on
  2027-01-27 is the first). The LLM tone rejection count. Heartbeat
  coverage: the 12-15 slot never ran (one tick that day, before 05:23 UTC,
  and a day with no later tick is skipped by design), so check each window
  for a missing slot.
- (done) First scheduled run after merge created `data/cache/run_history.json`
  on 2026-08-07; change detection live since 2026-08-08.
