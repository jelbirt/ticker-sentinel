#!/usr/bin/env python3
"""Read-only evidence helper for the weekly-refresh skill.

Neither subcommand touches the network or writes a file.

  history  The latest digest window from data/cache/run_history.json, with
           the per-name detail the issue leaves out: fundamental scores at
           the last `weak_windows` window ends (bottom N marked), the level
           streak, liveness, decay-gate hits, every fundamental step on the
           boundary run and inside the window, composite movers split into
           fundamental and technical legs, and the bench with its shadow
           scoring spell, eligibility and the on-entry test.
  watch    Deterioration watch rows from downloaded daily report artifacts
           (`gh run download {id} -D {dir}`), one line per report.

The rule itself (liveness, decay gate, window ends, bottom N, the level
streak, bench eligibility, the on-entry test and the pick) is imported from
sentinel.digest and sentinel.rotation, never restated here, so on the same
history and config its verdicts are the digest's. Like the digest, the level
table ranks each run as recorded and the swap check reads the configured
roles: to read the list after a swap that is not configured yet, pass an
edited copy of the config with --config. tests/test_weekly_refresh_evidence.py
pins the imports, the verdicts against build_digest, and the report parser
against the real template.

Run with the repo venv (sentinel installed editable); paths default to the
checkout's own config and history:
  .venv/bin/python .claude/skills/weekly-refresh/scripts/evidence.py history
  .venv/bin/python .claude/skills/weekly-refresh/scripts/evidence.py watch reports/refresh-17
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from sentinel.config import ChangesCfg, load_config
from sentinel.data.history import load_history
from sentinel.digest import (
    BenchWeek,
    WeakWeek,
    _bench_stretch_start,
    _bench_weeks,
    _bottom_n,
    _level_watch,
    _swap_check,
    _window,
    _window_ends,
    snapshot_decaying,
    snapshot_live,
    swap_universe,
)
from sentinel.report.changes import RunSnapshot, TickerSnapshot
from sentinel.rotation import enters_above_tail

STEP_MIN = 0.05    # fundamental moves smaller than this are float noise
MOVER_MIN = 3.0    # composite moves worth splitting into their two legs


def fmt(v: float | None, pct: bool = False, digits: int = 1) -> str:
    if v is None:
        return "n/a"
    return f"{v * 100:.{digits}f}" if pct else f"{v:.{digits}f}"


def end_cell(run: RunSnapshot, bottom: list[str], ticker: str) -> str:
    """One window-end cell: the fundamental score, then '*' when the name was
    bottom N at that end, 'b' when the run scored it on the bench, or '-'
    alone when the run did not score it at all (a fetch miss, or not listed
    yet). A bench score is shown for context and never ranked."""
    if ticker in run.tickers:
        return fmt(run.tickers[ticker].score) + ("*" if ticker in bottom else " ")
    if ticker in run.bench:
        return fmt(run.bench[ticker].score) + "b"
    return "- "


def gate_hits(window: list[RunSnapshot], ticker: str, threshold: float) -> int:
    """Runs in the window where the decay gate held for a universe name."""
    return sum(
        1 for run in window
        if ticker in run.tickers and snapshot_decaying(run.tickers[ticker], threshold)
    )


@dataclass(frozen=True)
class Step:
    date: str
    where: str              # "boundary" (first window run) or "in window"
    role: str               # "univ" or "bench" in the later run
    ticker: str
    before: TickerSnapshot
    after: TickerSnapshot


def fundamental_steps(baseline: RunSnapshot | None, window: list[RunSnapshot]) -> list[Step]:
    """Every fundamental score change of at least STEP_MIN between adjacent
    runs. The boundary step (the run before the window to its first run) is
    the one a first-vs-last window delta cannot see."""
    seq = ([baseline] if baseline is not None else []) + window
    steps: list[Step] = []
    for i, (prev, cur) in enumerate(zip(seq, seq[1:])):
        where = "boundary" if baseline is not None and i == 0 else "in window"
        for t in sorted(set(cur.tickers) | set(cur.bench)):
            a = prev.tickers.get(t) or prev.bench.get(t)
            b = cur.tickers.get(t) or cur.bench.get(t)
            if a is None or b is None or a.score is None or b.score is None:
                continue
            if abs(b.score - a.score) >= STEP_MIN:
                steps.append(Step(cur.date, where, "bench" if t in cur.bench else "univ", t, a, b))
    return steps


@dataclass(frozen=True)
class Mover:
    ticker: str
    delta: float              # composite, last minus first appearance in the window
    d_fund: float | None
    d_tech: float | None
    trend_first: str | None
    trend_last: str | None


def _diff(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else b - a


def composite_movers(window: list[RunSnapshot], names: list[str]) -> list[Mover]:
    """Universe names whose composite moved at least MOVER_MIN across the
    window, with the move split into its fundamental and technical legs."""
    movers: list[Mover] = []
    for t in names:
        # observed composites only, as the digest anchors its deltas: a run
        # that scored the name without a composite neither starts nor ends it
        seen = [run.tickers[t] for run in window
                if t in run.tickers and run.tickers[t].composite is not None]
        if len(seen) < 2:
            continue
        a, b = seen[0], seen[-1]
        delta = b.composite - a.composite
        if abs(delta) >= MOVER_MIN:
            movers.append(Mover(
                t, delta, _diff(a.score, b.score), _diff(a.technical_score, b.technical_score),
                a.trend_state, b.trend_state,
            ))
    return sorted(movers, key=lambda m: (m.delta, m.ticker))


def tail_score(scores: dict[str, float], outgoing: str | None, n: int) -> float | None:
    """The score an entrant has to beat: the n-th lowest once `outgoing`
    leaves. rotation.enters_above_tail() is the test; this is the number."""
    rest = sorted(v for t, v in scores.items() if t != outgoing)
    return rest[n - 1] if n >= 1 and len(rest) >= n else None


@dataclass(frozen=True)
class BenchRow:
    week: BenchWeek              # filled by the digest's own swap check
    spell_runs: int | None       # runs since the current bench spell opened
    clears: bool | None          # on-entry test against the outgoing name used here
    r40_trend: float | None      # latest bench snapshot in the window


@dataclass(frozen=True)
class Evidence:
    runs: list[RunSnapshot]
    window: list[RunSnapshot]
    baseline: RunSnapshot | None
    ends: list[RunSnapshot]          # oldest first
    bottoms: list[list[str]]         # bottom N at each end, oldest first
    names: list[str]                 # configured universe, then anything else the latest run scored
    universe: list[str]
    bench: list[str]
    level_watch: list[WeakWeek]
    outgoing: str | None
    outgoing_why: str
    rule_outgoing: str | None
    pick: str | None                 # the rule's pick, against rule_outgoing
    tail: float | None
    bench_rows: list[BenchRow]


def build(
    runs: list[RunSnapshot],
    universe: list[str],
    bench: list[str],
    cfg: ChangesCfg,
    outgoing: str | None = None,
) -> Evidence:
    """Everything `history` prints, computed with the digest's functions.
    `outgoing` reruns the on-entry test against another name; the rule's
    own outgoing name and pick are kept alongside."""
    window = _window(runs, cfg)
    baseline = runs[-len(window) - 1] if len(runs) > len(window) else None
    ends = list(reversed(_window_ends(runs, cfg)))
    bottoms = [_bottom_n(run, cfg.weak_bottom_n) for run in ends]
    latest = runs[-1]
    level = _level_watch(runs, cfg)
    weeks = _bench_weeks(runs, window, bench)
    filled, rule_outgoing, qualifies, pick = _swap_check(
        latest, level, weeks, universe, bench, cfg
    )
    scores, _, _ = swap_universe(latest, universe)
    if outgoing and outgoing not in scores:
        raise ValueError(f"--outgoing {outgoing}: not a configured universe name "
                         "the latest run scored")
    if outgoing:
        why = "--outgoing"
    else:
        outgoing = rule_outgoing
        why = ("the longest-standing qualifier" if qualifies
               else "no qualifier: the lowest score, as a what-if")
    rows: list[BenchRow] = []
    for w in filled:
        start = _bench_stretch_start(runs, w.ticker)
        if why != "--outgoing":
            clears = w.clears_tail
        elif w.ticker in bench and w.ticker not in universe and w.score_last is not None:
            clears = enters_above_tail(w.score_last, scores, outgoing, cfg.weak_bottom_n)
        else:
            clears = None
        snap = next((run.bench[w.ticker] for run in reversed(window) if w.ticker in run.bench), None)
        rows.append(BenchRow(
            w, None if start is None else len(runs) - start, clears,
            None if snap is None else snap.r40_trend,
        ))
    return Evidence(
        runs=runs, window=window, baseline=baseline, ends=ends, bottoms=bottoms,
        names=list(dict.fromkeys(list(universe) + sorted(latest.tickers))),
        universe=list(universe), bench=list(bench), level_watch=level,
        outgoing=outgoing, outgoing_why=why, rule_outgoing=rule_outgoing, pick=pick,
        tail=tail_score(scores, outgoing, cfg.weak_bottom_n), bench_rows=rows,
    )


def render(ev: Evidence, cfg: ChangesCfg) -> list[str]:
    n, k, thr = cfg.weak_bottom_n, cfg.weak_windows, cfg.deteriorating_r40_trend
    latest = ev.runs[-1]
    out = [f"History: {len(ev.runs)} runs, {ev.runs[0].date} to {latest.date}."]
    out.append(f"Window (last {len(ev.window)} runs): " + ", ".join(
        f"{r.date} ({r.run_type or '?'}, method {r.method})" for r in ev.window))
    if ev.baseline is not None:
        out.append(f"Run before the window (baseline for boundary steps): {ev.baseline.date}")
    methods = sorted({r.method for r in ([ev.baseline] if ev.baseline else []) + ev.window})
    if len(methods) > 1:
        out.append(f"NOTE: the scoring method changes at or inside the window: {methods}")
    out.append(f"Window ends (oldest first), bottom {n} at each:")
    for run, bottom in zip(ev.ends, ev.bottoms):
        out.append(f"  {run.date}: " + ", ".join(f"{t} {fmt(run.tickers[t].score)}" for t in bottom))
    if len(ev.ends) < k:
        out.append(f"  only {len(ev.ends)} of {k} window ends are in history")

    streaks = {w.ticker: w.windows for w in ev.level_watch}
    out += ["", "UNIVERSE (configured, plus anything else the latest run scored), "
            "lowest fundamental first.",
            f"F at ends: '*' bottom {n} at that end, 'b' scored on the bench then, '-' not scored."]
    out.append(f"{'ticker':7}{'F at ends':>{7 * len(ev.ends)}}{'strk':>5}{'live':>6}{'growth%':>8}"
               f"{'r40fcf':>7}{'r40trnd':>8}{'gate':>5}{'comp first>last':>17}  flags (latest)")

    def order(t: str) -> tuple:
        s = latest.tickers.get(t)
        return (s is None or s.score is None, s.score if s is not None and s.score is not None else 0.0, t)

    for t in sorted(ev.names, key=order):
        cells = "".join(f"{end_cell(run, b, t):>7}" for run, b in zip(ev.ends, ev.bottoms))
        note = "" if t in ev.universe else "  (not configured in the universe now)"
        s = latest.tickers.get(t)
        if s is None:
            where = "scored on the bench" if t in latest.bench else "NOT SCORED (coverage gap?)"
            out.append(f"{t:7}{cells}  {where} on the latest run{note}")
            continue
        first = next((r.tickers[t].composite for r in ev.window if t in r.tickers), None)
        out.append(
            f"{t:7}{cells}{streaks.get(t, 0):>5}{'yes' if snapshot_live(s) else 'NO':>6}"
            f"{fmt(s.growth, pct=True):>8}{fmt(s.r40_fcf, pct=True):>7}{fmt(s.r40_trend, digits=3):>8}"
            f"{gate_hits(ev.window, t, thr):>5}{fmt(first) + '>' + fmt(s.composite):>17}  "
            f"{','.join(s.flags) or '-'}{note}"
        )
    out.append(f"strk = consecutive latest window ends in the bottom {n} while live ({k} qualifies). "
               f"gate = decay-gate hits in the window (r40_trend < {thr} and downtrend or death cross).")
    qualifiers = [w.ticker for w in ev.level_watch if w.qualifies]
    out.append("Qualifiers: " + (", ".join(qualifiers) or "none")
               + f". The digest counts at most {k} windows; the full streak is in the SPEC round records.")

    out += ["", f"FUNDAMENTAL STEPS (|change| >= {STEP_MIN}; boundary = first window run vs the run before):"]
    steps = fundamental_steps(ev.baseline, ev.window)
    for st in steps:
        a, b = st.before, st.after
        extra = [f"{key} {fmt(getattr(a, key), pct, dg)}>{fmt(getattr(b, key), pct, dg)}"
                 for key, pct, dg in (("r40_fcf", True, 1), ("growth", True, 1), ("r40_trend", False, 3))
                 if getattr(a, key) != getattr(b, key)]
        fa, fb = set(a.flags), set(b.flags)
        if fa != fb:
            extra.append("flags " + " ".join([f"+{x}" for x in sorted(fb - fa)]
                                             + [f"-{x}" for x in sorted(fa - fb)]))
        out.append(f"  {st.date} {st.where:9} {st.role:5} {st.ticker:6} F {fmt(a.score)}>{fmt(b.score)}"
                   + (f"  ({'; '.join(extra)})" if extra else ""))
    if not steps:
        out.append("  none")

    out += ["", f"COMPOSITE MOVERS (first to last observed composite in the window, |change| >= {MOVER_MIN}). "
            "F and T are each leg's own change on its 0-100 scale; the composite weights them, "
            "so they do not sum to it:"]
    movers = composite_movers(ev.window, ev.names)
    for m in movers:
        dF = "n/a" if m.d_fund is None else f"{m.d_fund:+.1f}"
        dT = "n/a" if m.d_tech is None else f"{m.d_tech:+.1f}"
        out.append(f"  {m.ticker:6} composite {m.delta:+.1f}  (F {dF}, T {dT}; "
                   f"trend {m.trend_first}>{m.trend_last})")
    if not movers:
        out.append("  none")

    out.append("")
    if ev.outgoing is None:
        out.append("BENCH: the latest run scored no configured universe name; no on-entry test.")
    else:
        out.append(f"BENCH (configured roles). Outgoing: {ev.outgoing} ({ev.outgoing_why}). "
                   f"Tail to clear: {fmt(ev.tail)}, the bottom-{n} line once {ev.outgoing} "
                   "leaves (a tie does not clear).")
    out.append(f"{'ticker':7}{'F':>6}{'growth%':>8}{'tier':>9}{'r40fcf':>7}{'r40trnd':>8}{'live':>6}"
               f"{'spell':>6}{'clears':>7}  eligibility; flags")
    for row in ev.bench_rows:
        w = row.week
        clears = "n/a" if row.clears is None else ("yes" if row.clears else "no")
        if row.spell_runs is None:
            spell = "n/a"
        elif row.spell_runs == len(ev.runs):        # opened before the kept history
            spell = f">={row.spell_runs}"
        else:
            spell = str(row.spell_runs)
        out.append(
            f"{w.ticker:7}{fmt(w.score_last):>6}{fmt(w.growth_last, pct=True):>8}"
            f"{w.growth_tier or 'n/a':>9}{fmt(w.r40_fcf_last, pct=True):>7}"
            f"{fmt(row.r40_trend, digits=3):>8}{'yes' if w.live_latest else 'NO':>6}{spell:>6}"
            f"{clears:>7}  {w.entry_block or 'eligible'}; {','.join(w.flags_latest) or '-'}"
        )
    shown = {row.week.ticker for row in ev.bench_rows}
    for t in ev.bench:
        if t not in shown:
            out.append(f"{t:7} configured on the bench but not scored in the window "
                       "(added since, or every fetch failed)")
    out.append(f"Rule's pick: {ev.pick or 'none (refresh the bench, or wait for a name in its first window)'}"
               + (f", against {ev.rule_outgoing}" if ev.outgoing_why == "--outgoing" else "") + ".")
    out.append(f"spell = runs since the current bench spell opened (a fetch miss does not end it; >= when it opened before the kept history). "
               f"Eligible = a spell covering the whole {len(ev.window)}-run window, then live on the "
               f"latest snapshot. tier: growth >= {cfg.swap_min_growth * 100:.0f} percent.")
    return out


def cmd_history(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    raw, notes = load_history(args.history)
    for note in notes:
        print(f"note: {note}")
    runs = [RunSnapshot.from_dict(r) for r in raw]
    if not runs:
        print("no runs in history")
        return 1
    outgoing = args.outgoing.upper() if args.outgoing else None
    try:
        ev = build(runs, config.r40_tickers, list(config.bench), config.changes, outgoing)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    print("\n".join(render(ev, config.changes)))
    return 0


def watch_rows(page: str) -> list[list[str]] | None:
    """Deterioration watch rows (ticker, comp, 1 run, week, why) from one
    report.html. [] when the section is absent: the report renders it only
    when at least one name is listed. None when the section is there but its
    table did not parse (the template changed: read that report by hand)."""
    text = html.unescape(re.sub(r"<[^>]+>", "\n", page))
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    i = next((k for k, ln in enumerate(lines) if ln.startswith("Deterioration watch")), None)
    if i is None:
        return []
    j = next((k for k in range(i + 1, len(lines)) if lines[k] == "Strong performers"), len(lines))
    body = lines[i + 1:j]
    if "Why" not in body:
        return None
    cells = body[body.index("Why") + 1:]
    if not cells or len(cells) % 5:
        return None
    return [cells[k:k + 5] for k in range(0, len(cells), 5)]


def cmd_watch(args: argparse.Namespace) -> int:
    files = sorted(args.dir.glob("**/report/*/report.html"),
                   key=lambda p: (p.parent.name, str(p)))
    if not files:
        print(f"no report/{{date}}/report.html under {args.dir}")
        return 1
    total = 0
    for f in files:
        label = f"{f.parent.name} (from {f.relative_to(args.dir).parts[0]})"
        rows = watch_rows(f.read_text(errors="replace"))
        if rows is None:
            print(f"{label}: section found but its table did not parse; read {f} by hand")
            continue
        if not rows:
            print(f"{label}: 0 listings (no Deterioration watch section: nothing listed)")
            continue
        total += len(rows)
        print(f"{label}: {len(rows)} listing(s)")
        for r in rows:
            print(f"    {r[0]:6} comp {r[1]:>5}  1run {r[2]:>6}  week {r[3]:>6}  {r[4]}")
    print(f"total: {total} listing(s) in {len(files)} report(s)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Read-only evidence for the weekly-refresh skill.")
    sub = p.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("history", help="window detail from run_history.json")
    h.add_argument("--history", type=Path, default=None,
                   help="run history (default data/cache/run_history.json)")
    h.add_argument("--config", type=Path, default=None,
                   help="config (default config/watchlist.yaml)")
    h.add_argument("--outgoing", default=None, help="rerun the on-entry test against this name")
    w = sub.add_parser("watch", help="Deterioration watch rows from report artifacts")
    w.add_argument("dir", type=Path)
    args = p.parse_args(argv)
    return cmd_history(args) if args.cmd == "history" else cmd_watch(args)


if __name__ == "__main__":
    sys.exit(main())
