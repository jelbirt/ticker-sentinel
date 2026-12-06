#!/usr/bin/env python3
"""Read-only evidence helper for the weekly-refresh skill.

Neither subcommand touches the network or writes a file.

  history  The latest digest window, read straight from
           data/cache/run_history.json: each name's fundamental score at the
           last `weak_windows` window ends (bottom N marked), liveness, decay
           gate hits, every fundamental step on the boundary run and inside
           the window, composite movers split into fundamental and technical
           legs, and the bench with its shadow-scoring streak and the
           on-entry test. Written independently of sentinel.digest so it can
           cross-check the digest issue; where the two disagree, find out why
           before trusting either. It reads roles as recorded in each run;
           to read the list after a swap that has not run yet, use the
           digest replay (`python -m sentinel.digest --config {cfg}`).
  watch    Deterioration watch rows from downloaded daily report artifacts
           (`gh run download {id} -D {dir}`), one line per report date.

Run from the repo root with the repo venv:
  .venv/bin/python .claude/skills/weekly-refresh/scripts/evidence.py history
  .venv/bin/python .claude/skills/weekly-refresh/scripts/evidence.py watch reports/refresh-17
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

DATA_QUALITY_FLAGS = {
    "insufficient_data", "insufficient_history", "growth_from_annual", "stale_fundamentals",
}
DEFAULTS = {
    "week_window_runs": 5, "weak_windows": 3, "weak_bottom_n": 3,
    "deteriorating_r40_trend": -0.10, "swap_min_growth": 0.15,
}
STEP_MIN = 0.05  # fundamental moves smaller than this are float noise


def load_changes(config: Path) -> dict:
    cfg = dict(DEFAULTS)
    try:
        import yaml  # the repo venv has it; fall back to defaults without it
        data = yaml.safe_load(config.read_text()) or {}
        cfg.update({k: v for k, v in (data.get("changes") or {}).items() if k in DEFAULTS})
        cfg["_bench"] = list(data.get("bench") or [])
    except Exception as exc:  # degrade, never crash: defaults are documented
        print(f"note: config not read ({exc}); using defaults", file=sys.stderr)
        cfg["_bench"] = []
    return cfg


def fmt(v: float | None, pct: bool = False, digits: int = 1) -> str:
    if v is None:
        return "n/a"
    return f"{v * 100:.{digits}f}" if pct else f"{v:.{digits}f}"


def live(s: dict) -> bool:
    return s.get("r40_trend") is not None and not (set(s.get("flags") or []) & DATA_QUALITY_FLAGS)


def decaying(s: dict, threshold: float) -> bool:
    t = s.get("r40_trend")
    return t is not None and t < threshold and (
        s.get("trend_state") == "downtrend" or bool(s.get("death_cross"))
    )


def bottom_n(run: dict, n: int) -> list[str]:
    pool = run["tickers"]
    scored = [(s["score"], t) for t, s in pool.items()
              if s.get("score") is not None]
    return [t for _, t in sorted(scored)[:n]]


def cmd_history(args: argparse.Namespace) -> int:
    cfg = load_changes(args.config)
    runs = json.loads(args.history.read_text())["runs"]
    step, k_windows, n = cfg["week_window_runs"], cfg["weak_windows"], cfg["weak_bottom_n"]
    thr, min_growth = cfg["deteriorating_r40_trend"], cfg["swap_min_growth"]
    if len(runs) < step:
        print(f"only {len(runs)} runs in history; a window needs {step}")
        return 1
    window = runs[-step:]
    before = runs[-step - 1] if len(runs) > step else None
    latest = runs[-1]
    universe = sorted(latest["tickers"])  # each run ranks its universe as recorded

    print(f"History: {len(runs)} runs, {runs[0]['date']} to {latest['date']}.")
    print("Window (last {} runs): {}".format(
        step, ", ".join(f"{r['date']} ({r.get('run_type', '?')}, method {r.get('method', '?')})"
                        for r in window)))
    if before:
        print(f"Run before the window (baseline for boundary steps): {before['date']}")
    methods = {r.get("method") for r in ([before] if before else []) + window}
    if len(methods) > 1:
        print(f"NOTE: scoring method changes inside or at the window: {sorted(methods, key=str)}")

    ends = []
    for k in range(k_windows):
        idx = len(runs) - 1 - k * step
        if idx < step - 1:
            break
        ends.append(runs[idx])
    ends.reverse()  # oldest first
    bottoms = [bottom_n(r, n) for r in ends]
    print(f"Window ends (oldest first): {', '.join(r['date'] for r in ends)}; bottom {n} at each:")
    for r, b in zip(ends, bottoms):
        print(f"  {r['date']}: " + ", ".join(f"{t} {fmt(r['tickers'][t]['score'])}" for t in b))

    print("\nUNIVERSE (as scored on the latest run),"
          " lowest fundamental first. '*' = bottom N at that window end; 'b' = on the bench then.")
    hdr = (f"{'ticker':7}{'F at ends':>22}{'strk':>5}{'live':>6}{'growth%':>8}{'r40fcf':>7}"
           f"{'r40trnd':>8}{'gate':>5}{'comp first>last':>17}  flags (latest)")
    print(hdr)
    order = sorted(universe, key=lambda t: (
        latest["tickers"].get(t, {}).get("score") is None,
        latest["tickers"].get(t, {}).get("score") or 0, t))
    qualifiers = []
    for t in order:
        s = latest["tickers"].get(t)
        if s is None:
            print(f"{t:7} missing from the latest run")
            continue
        cells, streak = [], 0
        for r, b in zip(ends, bottoms):
            if t in r["tickers"]:
                cells.append(fmt(r["tickers"][t].get("score")) + ("*" if t in b else " "))
            else:  # on the bench (or unscored) at that run: shown, never ranked
                cells.append(fmt(r.get("bench", {}).get(t, {}).get("score")) + "b")
        for r, b in zip(reversed(ends), reversed(bottoms)):
            snap = r["tickers"].get(t)
            if t in b and snap is not None and live(snap):
                streak += 1
            else:
                break
        if streak >= k_windows:
            qualifiers.append(t)
        hits = sum(1 for r in window if t in r["tickers"] and decaying(r["tickers"][t], thr))
        c0 = next((r["tickers"][t].get("composite") for r in window if t in r["tickers"]), None)
        c1 = s.get("composite")
        comp = f"{fmt(c0)}>{fmt(c1)}"
        print(f"{t:7}{' '.join(cells):>22}{streak:>5}{'yes' if live(s) else 'NO':>6}"
              f"{fmt(s.get('growth'), pct=True):>8}{fmt(s.get('r40_fcf'), pct=True):>7}"
              f"{fmt(s.get('r40_trend'), digits=3):>8}{hits:>5}{comp:>17}  "
              f"{','.join(s.get('flags') or []) or '-'}")
    print(f"strk = consecutive latest window ends in the bottom {n} while live; "
          f"{k_windows} qualifies. gate = decay-gate hits in the window "
          f"(r40_trend < {thr} and downtrend or death cross).")
    print("Qualifiers by this count: " + (", ".join(qualifiers) or "none")
          + ". The rule swaps the longest-standing; the full streak beyond "
          f"{k_windows} windows lives in the SPEC round records.")

    print("\nFUNDAMENTAL STEPS (|change| >= 0.05; boundary = first window run vs the run before):")
    seq = ([before] if before else []) + window
    any_step = False
    for prev, cur in zip(seq, seq[1:]):
        tag = "boundary" if prev is before else "in window"
        for t in sorted(set(cur["tickers"]) | set(cur.get("bench", {}))):
            a = prev["tickers"].get(t) or prev.get("bench", {}).get(t)
            b = cur["tickers"].get(t) or cur.get("bench", {}).get(t)
            if not a or not b or a.get("score") is None or b.get("score") is None:
                continue
            if abs(b["score"] - a["score"]) >= STEP_MIN:
                any_step = True
                role = "bench" if t in cur.get("bench", {}) else "univ"
                extra = []
                for key, pct, dg in (("r40_fcf", True, 1), ("growth", True, 1), ("r40_trend", False, 3)):
                    if a.get(key) != b.get(key):
                        extra.append(f"{key} {fmt(a.get(key), pct, dg)}>{fmt(b.get(key), pct, dg)}")
                fa, fb = set(a.get("flags") or []), set(b.get("flags") or [])
                if fa != fb:
                    extra.append("flags " + " ".join([f"+{x}" for x in sorted(fb - fa)]
                                                     + [f"-{x}" for x in sorted(fa - fb)]))
                print(f"  {cur['date']} {tag:9} {role:5} {t:6} F {fmt(a['score'])}>{fmt(b['score'])}"
                      + (f"  ({'; '.join(extra)})" if extra else ""))
    if not any_step:
        print("  none")

    print("\nCOMPOSITE MOVERS (first to last window run, |change| >= 3.0), split by leg:")
    movers = []
    for t in universe:
        a = next((r["tickers"][t] for r in window if t in r["tickers"]), None)
        b = latest["tickers"].get(t)
        if not a or not b or a.get("composite") is None or b.get("composite") is None:
            continue
        d = b["composite"] - a["composite"]
        if abs(d) >= 3.0:
            dF = (b.get("score") or 0) - (a.get("score") or 0)
            dT = (b.get("technical_score") or 0) - (a.get("technical_score") or 0)
            movers.append((d, t, dF, dT, a.get("trend_state"), b.get("trend_state")))
    for d, t, dF, dT, s0, s1 in sorted(movers):
        print(f"  {t:6} composite {d:+.1f}  (F {dF:+.1f}, T {dT:+.1f}; trend {s0}>{s1})")
    if not movers:
        print("  none")

    print("\nBENCH (configured bench; on-entry test against the outgoing name):")
    scores = {t: s["score"] for t, s in latest["tickers"].items()
              if s.get("score") is not None}
    if args.outgoing:
        outgoing, why = args.outgoing, "--outgoing"
    elif qualifiers:
        outgoing, why = qualifiers[0], "first qualifier by this count; confirm longest-standing"
    else:
        outgoing, why = min(scores, key=lambda t: (scores[t], t)), "no qualifier: lowest score, what-if"
    rest = sorted(v for t, v in scores.items() if t != outgoing)
    tail = rest[n - 1] if len(rest) >= n else None
    print(f"Outgoing: {outgoing} ({why}). Tail to clear: {fmt(tail)}, the bottom-{n} line "
          f"once {outgoing} leaves (a tie does not clear).")
    print(f"{'ticker':7}{'F':>6}{'growth%':>8}{'tier':>9}{'r40fcf':>7}{'r40trnd':>8}{'live':>6}"
          f"{'bench runs':>11}{'clears':>8}  flags")
    bench = cfg["_bench"] or sorted(latest.get("bench", {}))
    for t in bench:
        s = latest.get("bench", {}).get(t)
        if s is None:
            print(f"{t:7} not in the latest run's bench (newly configured, or dropped)")
            continue
        streak = 0
        for r in reversed(runs):
            if t in r.get("bench", {}):
                streak += 1
            else:
                break
        g = s.get("growth")
        tier = "n/a" if g is None else ("growth" if g >= min_growth else "fallback")
        sc = s.get("score")
        clears = "n/a" if sc is None or tail is None else ("yes" if sc > tail else "no")
        print(f"{t:7}{fmt(sc):>6}{fmt(g, pct=True):>8}{tier:>9}{fmt(s.get('r40_fcf'), pct=True):>7}"
              f"{fmt(s.get('r40_trend'), digits=3):>8}{'yes' if live(s) else 'NO':>6}"
              f"{streak:>11}{clears:>8}  {','.join(s.get('flags') or []) or '-'}")
    print(f"bench runs = consecutive latest runs shadow-scored on the bench; a full window is "
          f"{step} and is required before a swap-in. tier: growth >= {min_growth * 100:.0f} percent.")
    return 0


def cmd_watch(args: argparse.Namespace) -> int:
    files = sorted(args.dir.glob("**/report/*/report.html"), key=lambda p: p.parent.name)
    if not files:
        print(f"no report/{{date}}/report.html under {args.dir}")
        return 1
    total = 0
    for f in files:
        text = html.unescape(re.sub(r"<[^>]+>", "\n", f.read_text(errors="replace")))
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        i = next((k for k, ln in enumerate(lines) if ln.startswith("Deterioration watch")), None)
        if i is None:
            print(f"{f.parent.name}: no Deterioration watch section")
            continue
        j = next((k for k in range(i + 1, len(lines)) if lines[k] == "Strong performers"), len(lines))
        body = lines[i + 1:j]
        if any("nothing cleared" in ln.lower() for ln in body):
            print(f"{f.parent.name}: 0 listings (nothing cleared a threshold)")
            continue
        try:
            start = body.index("Why") + 1  # header row: Ticker, Comp, 1 run, Week, Why
        except ValueError:
            print(f"{f.parent.name}: section found but no table; read it by hand")
            continue
        cells = body[start:]
        rows = [cells[k:k + 5] for k in range(0, len(cells) - 4, 5)]
        total += len(rows)
        print(f"{f.parent.name}: {len(rows)} listing(s)")
        for r in rows:
            print(f"    {r[0]:6} comp {r[1]:>5}  1run {r[2]:>6}  week {r[3]:>6}  {r[4]}")
    print(f"total: {total} listing(s) in {len(files)} report(s)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("history", help="window table from run_history.json")
    h.add_argument("--history", type=Path, default=Path("data/cache/run_history.json"))
    h.add_argument("--config", type=Path, default=Path("config/watchlist.yaml"))
    h.add_argument("--outgoing", default=None, help="name to test bench entry against")
    w = sub.add_parser("watch", help="Deterioration watch rows from report artifacts")
    w.add_argument("dir", type=Path)
    args = p.parse_args(argv)
    return cmd_history(args) if args.cmd == "history" else cmd_watch(args)


if __name__ == "__main__":
    sys.exit(main())
