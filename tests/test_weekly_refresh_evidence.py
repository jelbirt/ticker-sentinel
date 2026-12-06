"""Tests for the weekly-refresh skill's evidence helper
(.claude/skills/weekly-refresh/scripts/evidence.py).

The helper lives with the skill, outside the package, so it is loaded by
path. It imports the digest's rule functions instead of restating them, and
these tests pin that wiring: a rename in sentinel.digest fails here rather
than in a Saturday session, its verdicts are checked against build_digest on
the same history, and the Deterioration watch parser is checked against the
real report template. Offline: nothing here touches the network.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from sentinel.config import ChangesCfg
from sentinel.digest import build_digest, build_from_files
from sentinel.report.builder import render_report
from sentinel.report.changes import DeteriorationRow, RunSnapshot, TickerSnapshot
from tests.test_report import _change_ctx, _changeset, scored  # noqa: F401 (scored is a fixture)

SCRIPT = (Path(__file__).resolve().parents[1]
          / ".claude" / "skills" / "weekly-refresh" / "scripts" / "evidence.py")
CFG = ChangesCfg()   # window 5 runs, bottom 3, 3 windows, growth floor 0.15


@pytest.fixture(scope="module")
def ev():
    name = "weekly_refresh_evidence"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module      # dataclasses resolve their module by name
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(name, None)


def _snap(score: float | None, *, growth: float | None = 0.20,
          r40_trend: float | None = 0.05, flags: list[str] | None = None) -> TickerSnapshot:
    return TickerSnapshot(
        composite=score, score=score, technical_score=50.0, r40_fcf=0.45,
        r40_trend=r40_trend, trend_state="uptrend", growth=growth, flags=list(flags or []),
    )


UNIVERSE = {"AAA": 90.0, "BBB": 80.0, "CCC": 10.0, "DDD": 20.0, "EEE": 30.0, "FFF": 40.0}


def _runs(n_runs: int = 15, bench=None, universe=None) -> list[RunSnapshot]:
    """n_runs runs dated 08-01 onward. `bench(i)` and `universe(i)` give run
    i's bench and universe as {ticker: snapshot}; by default the universe is
    UNIVERSE every run and the bench is empty."""
    return [
        RunSnapshot(
            f"2026-08-{1 + i:02d}", "scheduled",
            universe(i) if universe else {t: _snap(s) for t, s in UNIVERSE.items()},
            bench(i) if bench else {},
        )
        for i in range(n_runs)
    ]


def _bench_every_run(i: int) -> dict[str, TickerSnapshot]:
    b = {"GRO": _snap(50.0, growth=0.30), "SLO": _snap(60.0, growth=0.05)}
    if i >= 12:             # joined the bench three runs before the latest
        b["NEW"] = _snap(70.0, growth=0.40)
    return b


def test_verdicts_match_the_digest(ev):
    runs = _runs(bench=_bench_every_run)
    universe, bench = sorted(UNIVERSE), ["GRO", "SLO", "NEW"]
    got = ev.build(runs, universe, bench, CFG)
    digest = build_digest(runs, universe, bench, CFG)

    assert [w.ticker for w in got.level_watch if w.qualifies] == \
        [w.ticker for w in digest.level_watch if w.qualifies] == ["CCC", "DDD", "EEE"]
    assert got.outgoing == digest.swap_outgoing == "CCC"
    assert got.pick == digest.swap_pick == "GRO"     # growth tier first, over SLO's 60
    rows = {r.week.ticker: r for r in got.bench_rows}
    for b in digest.bench_weeks:
        assert rows[b.ticker].week.entry_block == b.entry_block
        assert rows[b.ticker].clears == b.clears_tail
    assert rows["NEW"].week.entry_block is not None   # mid-window: waits a full window
    assert rows["NEW"].spell_runs == 3
    assert got.tail == 40.0                           # 20, 30, 40 once CCC leaves


def test_bench_spell_survives_a_fetch_miss(ev):
    def bench(i: int) -> dict[str, TickerSnapshot]:
        return {} if i == 12 else {"GRO": _snap(50.0, growth=0.30)}

    got = ev.build(_runs(bench=bench), sorted(UNIVERSE), ["GRO"], CFG)
    (row,) = got.bench_rows
    assert row.spell_runs == 15
    assert row.week.entry_block is None
    assert got.pick == "GRO"


def test_growth_floor_uses_the_rotation_tolerance(ev):
    def bench(i: int) -> dict[str, TickerSnapshot]:
        return {"EDGE": _snap(50.0, growth=CFG.swap_min_growth - 1e-12)}

    got = ev.build(_runs(bench=bench), sorted(UNIVERSE), ["EDGE"], CFG)
    assert got.bench_rows[0].week.growth_tier == "growth"


def test_unscored_and_bench_names_stay_visible(ev):
    def universe(i: int) -> dict[str, TickerSnapshot]:
        names = {t: _snap(s) for t, s in UNIVERSE.items()}
        if i == 14:
            del names["FFF"]                          # a fetch miss on the latest run
        return names

    def bench(i: int) -> dict[str, TickerSnapshot]:
        return {"GRO": _snap(50.0, growth=0.30)} if i < 10 else {}

    runs = _runs(universe=universe, bench=bench)
    got = ev.build(runs, sorted(UNIVERSE) + ["GRO"], [], CFG)
    text = "\n".join(ev.render(got, CFG))
    assert "FFF" in got.names
    assert "NOT SCORED (coverage gap?) on the latest run" in text
    assert ev.end_cell(runs[4], [], "GRO") == "50.0b"     # on the bench then
    assert ev.end_cell(runs[14], [], "GRO") == "- "       # not scored at all
    assert ev.end_cell(runs[14], ["CCC"], "CCC") == "10.0*"


def test_outgoing_override_reruns_the_on_entry_test(ev):
    def bench(i: int) -> dict[str, TickerSnapshot]:
        return {**_bench_every_run(i), "MID": _snap(35.0, growth=0.30)}

    runs, universe = _runs(bench=bench), sorted(UNIVERSE)
    names = ["GRO", "SLO", "NEW", "MID"]
    rule = ev.build(runs, universe, names, CFG)
    over = ev.build(runs, universe, names, CFG, outgoing="AAA")

    def clears(e):
        return {r.week.ticker: r.clears for r in e.bench_rows}

    assert (rule.outgoing, rule.tail) == ("CCC", 40.0)
    assert (over.outgoing, over.rule_outgoing, over.tail) == ("AAA", "CCC", 30.0)
    assert clears(rule)["MID"] is False     # once CCC leaves only 20 and 30 sit below 35
    assert clears(over)["MID"] is True      # once AAA leaves 10, 20 and 30 do
    assert clears(rule)["GRO"] is True and clears(over)["GRO"] is True
    assert rule.pick == over.pick == "GRO"  # the rule's pick ignores the override


def test_outgoing_must_be_a_scored_universe_name(ev):
    runs = _runs(bench=_bench_every_run)
    for name in ("ZZZ", "GRO"):             # a typo, a bench name
        with pytest.raises(ValueError, match=name):
            ev.build(runs, sorted(UNIVERSE), ["GRO", "SLO", "NEW"], CFG, outgoing=name)


def test_steps_and_movers_split_the_legs(ev):
    runs = _runs(16)
    for run in runs[11:]:                            # boundary run: window is runs 11 to 15
        run.tickers["DDD"] = _snap(25.0)
    for run in runs[14:]:                            # a step inside the window
        run.tickers["FFF"] = _snap(41.0)
    runs[13].tickers["EEE"] = _snap(30.0, growth=0.25)
    runs[15].tickers["AAA"] = TickerSnapshot(
        composite=80.0, score=90.0, technical_score=30.0, r40_trend=0.05, growth=0.20,
    )
    runs[11].tickers["BBB"] = TickerSnapshot(score=80.0, technical_score=50.0)   # no composite
    runs[15].tickers["BBB"] = TickerSnapshot(composite=70.0, score=80.0, technical_score=25.0)
    got = ev.build(runs, sorted(UNIVERSE), [], CFG)
    steps = {(s.ticker, s.where) for s in ev.fundamental_steps(got.baseline, got.window)}
    assert steps == {("DDD", "boundary"), ("FFF", "in window")}   # EEE's growth moved, not its score
    movers = ev.composite_movers(got.window, got.names)
    assert [(m.ticker, m.delta, m.d_fund, m.d_tech) for m in movers] == [
        ("AAA", -10.0, 0.0, -20.0),
        ("BBB", -10.0, 0.0, -25.0),     # from the first observed composite, as the digest anchors
    ]


def test_history_on_the_committed_files_matches_the_digest(ev, capsys):
    digest, config = build_from_files()
    from sentinel.data.history import load_history

    raw, _ = load_history()
    runs = [RunSnapshot.from_dict(r) for r in raw]
    if not runs:
        pytest.skip("no committed run history")
    got = ev.build(runs, config.r40_tickers, list(config.bench), config.changes)
    assert got.outgoing == digest.swap_outgoing
    assert got.pick == digest.swap_pick
    assert [w.ticker for w in got.level_watch] == [w.ticker for w in digest.level_watch]
    assert ev.main(["history"]) == 0
    assert "Qualifiers:" in capsys.readouterr().out


def _report(scored, rows: list[DeteriorationRow]) -> str:
    return render_report(_change_ctx(scored, change_set=_changeset(), deterioration=rows, week_span=5))


def test_watch_parses_the_rendered_report(ev, scored):
    page = _report(scored, [
        DeteriorationRow(ticker="AAA", composite=31.0, delta_1run=-6.2, delta_week=-9.8,
                         reasons=["composite fell 6.2 since prior run", "estimates cut (4 down vs 0 up, 30d)"]),
        DeteriorationRow(ticker="BBB", composite=40.0, delta_1run=-3.0, delta_week=None,
                         reasons=["broke into downtrend"]),
    ])
    rows = ev.watch_rows(page)
    assert [r[0] for r in rows] == ["AAA", "BBB"]
    assert rows[0][4] == "composite fell 6.2 since prior run; estimates cut (4 down vs 0 up, 30d)"
    assert ev.watch_rows(_report(scored, [])) == []   # no section when nothing is listed


def test_watch_flags_a_table_it_cannot_parse(ev):
    page = ("<h2>Deterioration watch</h2><table><tr><td>AAA</td><td>31.0</td></tr></table>"
            "<h2>Strong performers</h2>")
    assert ev.watch_rows(page) is None


def test_watch_command_counts_listings_per_report(ev, scored, tmp_path, capsys):
    for run_id, day, rows in (
        ("101", "2026-08-14", []),
        ("102", "2026-08-15", [DeteriorationRow(ticker="AAA", composite=31.0, delta_1run=-6.2,
                                                delta_week=-9.8, reasons=["broke into downtrend"])]),
    ):
        path = tmp_path / run_id / "report" / day / "report.html"
        path.parent.mkdir(parents=True)
        path.write_text(_report(scored, rows))
    assert ev.main(["watch", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "2026-08-14 (from 101): 0 listings" in out
    assert "2026-08-15 (from 102): 1 listing(s)" in out
    assert "total: 1 listing(s) in 2 report(s)" in out
