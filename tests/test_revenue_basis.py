"""Revenue means total reported revenue (2026-12-12 alias fix).

Yahoo stopped serving the "Total Revenue" row; the old alias map then fell
back to "Operating Revenue", which runs 1 to 7 percent lower for five names,
and the weekly refetch mixed the two measures inside one TTM comparison.
These tests pin the repair: total revenue is restated as Gross Profit + Cost
Of Revenue, Operating Revenue is a flagged and guarded last resort, and a
cache written before the fix refetches once so the corrupted quarters heal.
"""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest
from pytest import approx

from sentinel.data import cache
from sentinel.data import fundamentals as fnd
from sentinel.data.fundamentals import (
    REVENUE_STANDIN,
    annual_revenue_from,
    normalize_statements,
    reconcile_revenue_basis,
    revenue_label,
    standin_revenue_gap,
)
from tests.conftest import make_canonical

DATES = pd.to_datetime(["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31"])
DERIVED = "Gross Profit + Cost Of Revenue"
DASHES = ("\u2014", "\u2013")

# TEAM as Yahoo served it on 2026-12-12 (millions): no Total Revenue row, and
# Operating Revenue below the reported total (1772.2, 1766.5, 1787.0, 1586.3)
GROSS_PROFIT = [1510.2, 1528.0, 1524.2, 1348.6]
COST_OF_REVENUE = [261.9, 238.5, 262.8, 237.7]
OPERATING_REVENUE = [1697.8, 1681.2, 1698.9, 1507.7]
TOTAL = [1772.1, 1766.5, 1787.0, 1586.3]


def _income(rows: dict[str, list[float]]) -> pd.DataFrame:
    return pd.DataFrame(
        {d: {label: values[i] for label, values in rows.items()} for i, d in enumerate(DATES)}
    )


def _team_income() -> pd.DataFrame:
    return _income({
        "Gross Profit": GROSS_PROFIT,
        "Cost Of Revenue": COST_OF_REVENUE,
        "Operating Revenue": OPERATING_REVENUE,
    })


class TestAliasResolution:
    def test_identity_restates_total_revenue_over_operating_revenue(self):
        out = normalize_statements(_team_income(), None, None)
        assert list(out.loc["revenue"]) == approx(TOTAL)

    def test_total_revenue_row_still_wins_when_served(self):
        income = _team_income()
        income.loc["Total Revenue"] = [1.0, 2.0, 3.0, 4.0]
        out = normalize_statements(income, None, None)
        assert list(out.loc["revenue"]) == approx([1.0, 2.0, 3.0, 4.0])
        assert revenue_label(income) == "Total Revenue"

    def test_a_quarter_missing_part_of_the_identity_stays_blank(self):
        # never filled from Operating Revenue: that would mix measures in one row
        income = _team_income()
        income.loc["Cost Of Revenue", DATES[0]] = np.nan
        out = normalize_statements(income, None, None)
        assert np.isnan(out.loc["revenue", DATES[0]])
        assert list(out.loc["revenue", DATES[1:]]) == approx(TOTAL[1:])

    def test_identity_needs_both_rows(self):
        income = _income({"Gross Profit": GROSS_PROFIT, "Operating Revenue": OPERATING_REVENUE})
        out = normalize_statements(income, None, None)
        assert list(out.loc["revenue"]) == approx(OPERATING_REVENUE)
        assert revenue_label(income) == REVENUE_STANDIN

    def test_labels(self):
        assert revenue_label(_team_income()) == DERIVED
        assert revenue_label(_income({"Net Income": [1.0] * 4})) is None
        assert revenue_label(None) is None
        assert revenue_label(pd.DataFrame()) is None

    def test_annual_revenue_uses_the_same_identity(self):
        cols = pd.to_datetime(["2026-06-30", "2025-06-30"])
        annual = pd.DataFrame({
            c: {"Gross Profit": gp, "Cost Of Revenue": cor, "Operating Revenue": op}
            for c, gp, cor, op in zip(cols, [5575.5, 4320.5], [996.8, 894.9], [6262.2, 4930.6])
        })
        assert annual_revenue_from(annual) == approx({"2026-06-30": 6572.3, "2025-06-30": 5215.4})


class TestStandinGap:
    def test_worst_gap_over_shared_quarters(self):
        cached = make_canonical({"revenue": [100.0, 100.0, 100.0]})
        fresh = make_canonical({"revenue": [99.0, 95.0]})
        assert standin_revenue_gap(fresh, cached) == approx(0.05)

    def test_no_shared_quarter(self):
        fresh = make_canonical({"revenue": [99.0, 95.0]})
        assert standin_revenue_gap(fresh, None) is None
        assert standin_revenue_gap(fresh, make_canonical({"ocf": [1.0, 1.0]})) is None
        cached = make_canonical({"revenue": [np.nan, np.nan, 100.0]})
        assert standin_revenue_gap(fresh, cached) is None

    def test_zero_cached_value_is_skipped(self):
        cached = make_canonical({"revenue": [0.0, 100.0]})
        fresh = make_canonical({"revenue": [5.0, 100.0]})
        assert standin_revenue_gap(fresh, cached) == approx(0.0)


class TestReconcileRevenueBasis:
    def _run(self, fresh_rev, cached_rev, label=REVENUE_STANDIN, cached_meta=None):
        fresh = make_canonical({"revenue": fresh_rev}, n_quarters=4)
        cached = None if cached_rev is None else make_canonical({"revenue": cached_rev}, n_quarters=4)
        if cached_meta is None:
            cached_meta = {"revenue_label": "Total Revenue"}
        meta = {"revenue_label": label}
        notes: list[str] = []
        out, base = reconcile_revenue_basis("X", fresh, cached, cached_meta, meta, notes)
        return out, base, meta, notes

    def test_same_measure_passes_untouched(self):
        out, base, meta, notes = self._run([90.0, 90.0], [100.0, 100.0], label=DERIVED)
        assert list(out.loc["revenue", out.columns[:2]]) == approx([90.0, 90.0])
        assert list(base.loc["revenue", base.columns[:2]]) == approx([100.0, 100.0])
        assert meta == {"revenue_label": DERIVED} and notes == []

    def test_cache_written_before_the_label_existed_passes_untouched(self):
        out, base, meta, notes = self._run([90.0, 90.0], [100.0, 100.0], label=DERIVED, cached_meta={})
        assert list(base.loc["revenue", base.columns[:2]]) == approx([100.0, 100.0])
        assert meta == {"revenue_label": DERIVED} and notes == []

    def test_agreeing_standin_passes(self):
        # 23 of the 28 names: Operating Revenue equals total revenue
        out, _, meta, notes = self._run([100.5, 99.5], [100.0, 100.0])
        assert list(out.loc["revenue", out.columns[:2]]) == approx([100.5, 99.5])
        assert meta == {"revenue_label": REVENUE_STANDIN} and notes == []

    def test_standin_with_no_cached_revenue_passes(self):
        out, _, meta, notes = self._run([95.0, 95.0], None)
        assert list(out.loc["revenue", out.columns[:2]]) == approx([95.0, 95.0])
        assert meta == {"revenue_label": REVENUE_STANDIN} and notes == []

    def test_disagreeing_standin_is_refused(self):
        out, base, meta, notes = self._run([95.0, 95.0], [100.0, 100.0])
        assert out.loc["revenue"].isna().all()
        assert list(base.loc["revenue", base.columns[:2]]) == approx([100.0, 100.0])
        assert meta["revenue_label"] == "Total Revenue"  # the merged row is the cache's
        assert meta["revenue_standin_refused"] == approx(0.05)
        assert notes == []  # said at read time, on every read

    def test_refusal_stands_once_the_window_holds_only_refused_quarters(self):
        # the newest two cached quarters were left blank by an earlier refusal
        prior = {"revenue_label": DERIVED, "revenue_standin_refused": 0.05}
        out, _, meta, _ = self._run([95.0, 95.0], [np.nan, np.nan, 100.0, 100.0], cached_meta=prior)
        assert out.loc["revenue"].isna().all()
        assert meta["revenue_label"] == DERIVED
        assert meta["revenue_standin_refused"] == approx(0.05)

    def test_standin_with_nothing_left_to_agree_with_is_refused(self):
        out, _, meta, _ = self._run([95.0, 95.0], [np.nan, np.nan, 100.0, 100.0])
        assert out.loc["revenue"].isna().all()
        assert "revenue_standin_refused" in meta and meta["revenue_standin_refused"] is None

    def test_refusal_clears_once_total_revenue_is_served_again(self):
        prior = {"revenue_label": DERIVED, "revenue_standin_refused": 0.05}
        out, _, meta, notes = self._run([101.0, 101.0], [np.nan, np.nan, 100.0, 100.0], label=DERIVED, cached_meta=prior)
        assert list(out.loc["revenue", out.columns[:2]]) == approx([101.0, 101.0])
        assert meta == {"revenue_label": DERIVED} and notes == []

    def test_unresolved_read_keeps_the_cached_label_and_refusal(self):
        prior = {"revenue_label": REVENUE_STANDIN}
        _, _, meta, _ = self._run([np.nan], [100.0], label=None, cached_meta=prior)
        assert meta == {"revenue_label": REVENUE_STANDIN}
        prior = {"revenue_label": DERIVED, "revenue_standin_refused": 0.05}
        _, _, meta, _ = self._run([np.nan], [100.0], label=None, cached_meta=prior)
        assert meta == prior

    def test_total_read_over_a_disagreeing_standin_cache_drops_it(self):
        prior = {"revenue_label": REVENUE_STANDIN}
        out, base, meta, notes = self._run([100.0, 100.0], [95.0, 95.0, 95.0, 95.0], label=DERIVED, cached_meta=prior)
        assert list(out.loc["revenue", out.columns[:2]]) == approx([100.0, 100.0])
        assert base.loc["revenue"].isna().all()
        assert meta == {"revenue_label": DERIVED}
        assert len(notes) == 1 and "up to 5.3% apart" in notes[0]
        assert not any(d in notes[0] for d in DASHES)

    def test_total_read_over_an_agreeing_standin_cache_keeps_it(self):
        prior = {"revenue_label": REVENUE_STANDIN}
        _, base, _, notes = self._run([100.0, 100.0], [99.5] * 4, label=DERIVED, cached_meta=prior)
        assert list(base.loc["revenue"]) == approx([99.5] * 4)
        assert notes == []

    def test_total_read_over_a_standin_cache_it_cannot_check_drops_it(self):
        prior = {"revenue_label": REVENUE_STANDIN}
        _, base, _, notes = self._run([100.0, 100.0], [np.nan, np.nan, 95.0, 95.0], label=DERIVED, cached_meta=prior)
        assert base.loc["revenue"].isna().all()
        assert len(notes) == 1 and "no quarter in common" in notes[0]


def _frame(revenue: list[float], n: int) -> pd.DataFrame:
    """`n` quarters ending 2026-04-30; `revenue` fills the newest first."""
    return make_canonical(
        {"revenue": revenue, "ocf": [30.0] * n, "capex": [5.0] * n}, n_quarters=n
    )


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_ROOT", str(tmp_path))
    return tmp_path


def _fetch_returning(frame: pd.DataFrame, label: str | None, calls: list[str]):
    def fetch(ticker):
        calls.append(ticker)
        return frame.copy(), {
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "company_name": "X Corp",
            "revenue_label": label,
        }
    return fetch


class TestCacheRepair:
    """The live defect: newest quarters cached as Operating Revenue, older
    quarters as total revenue, in one fresh cache entry."""

    TOTALS = [110.0, 108.0, 106.0, 104.0, 102.0, 100.0, 98.0, 96.0]
    OPERATING = [104.0, 102.0, 100.0, 98.0, 96.0]  # what the fallback wrote

    def _seed(self, monkeypatch, meta_extra: dict):
        cached = _frame(self.OPERATING + self.TOTALS[5:], 8)
        cache.save("X", cached, {
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "company_name": "X Corp",
            **meta_extra,
        })
        calls: list[str] = []
        fresh = _frame(self.TOTALS[:5], 5)  # Yahoo's five-quarter window, restated
        monkeypatch.setattr(fnd, "fetch_statements", _fetch_returning(fresh, DERIVED, calls))
        return calls

    def test_cache_written_before_the_fix_refetches_once_and_heals(self, root, monkeypatch):
        calls = self._seed(monkeypatch, {})
        fnd.get_fundamentals("X")
        assert calls == ["X"]
        saved, meta = cache.load("X")
        assert list(saved.loc["revenue"]) == approx(self.TOTALS)
        assert meta["revenue_label"] == DERIVED

        fnd.get_fundamentals("X")  # marker present now: served from cache
        assert calls == ["X"]

    def test_cache_carrying_the_marker_is_served(self, root, monkeypatch):
        calls = self._seed(monkeypatch, {"revenue_label": "Total Revenue"})
        fnd.get_fundamentals("X")
        assert calls == []


class TestStandinEndToEnd:
    def test_disagreeing_standin_never_reaches_the_cache(self, root, monkeypatch):
        totals = [100.0 + i for i in range(8, 0, -1)]
        cache.save("X", _frame([np.nan] + totals, 9).iloc[:, 1:], {
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "company_name": "X Corp",
            "revenue_label": "Total Revenue",
        })
        # a new quarter plus four cached ones, all 5 percent under the totals
        standin = [v * 0.95 for v in [109.0] + totals[:4]]
        fresh = _frame(standin, 9).iloc[:, :5]
        calls: list[str] = []
        monkeypatch.setattr(fnd, "fetch_statements", _fetch_returning(fresh, REVENUE_STANDIN, calls))

        inputs, notes = fnd.get_fundamentals("X", force_refresh=True)

        saved, meta = cache.load("X")
        assert np.isnan(saved.loc["revenue"].iloc[0])  # the new quarter waits
        assert list(saved.loc["revenue"].iloc[1:]) == approx(totals)
        assert meta["revenue_label"] == "Total Revenue"
        assert meta["revenue_standin_refused"] == approx(0.05)
        refused = [n for n in notes if "rather than mix the two measures" in n]
        assert len(refused) == 1 and "5.0%" in refused[0]
        assert not any(d in refused[0] for d in DASHES)
        assert not any("revenue read from" in n for n in notes)
        # scored on the newest quarter with total revenue, and says so
        assert inputs.statement_date == saved.columns[1].date()
        assert any("incomplete at the source" in n for n in notes)

        _, notes = fnd.get_fundamentals("X")  # served from cache, still explained
        assert calls == ["X"]
        assert any("rather than mix the two measures" in n for n in notes)

        # later the window holds only the refused quarter: nothing left to
        # agree with, and the stand-in still stays out
        only_refused = fresh.iloc[:, :1]
        monkeypatch.setattr(
            fnd, "fetch_statements", _fetch_returning(only_refused, REVENUE_STANDIN, calls)
        )
        fnd.get_fundamentals("X", force_refresh=True)
        saved, meta = cache.load("X")
        assert np.isnan(saved.loc["revenue"].iloc[0])
        assert meta["revenue_label"] == "Total Revenue"
        assert meta["revenue_standin_refused"] == approx(0.05)

    def test_standin_without_history_is_kept_and_flagged_on_every_read(self, root, monkeypatch):
        fresh = _frame([100.0] * 8, 8)
        calls: list[str] = []
        monkeypatch.setattr(fnd, "fetch_statements", _fetch_returning(fresh, REVENUE_STANDIN, calls))

        inputs, notes = fnd.get_fundamentals("X")
        assert inputs.statement_date == fresh.columns[0].date()
        flagged = [n for n in notes if f"revenue read from Yahoo's {REVENUE_STANDIN}" in n]
        assert len(flagged) == 1
        assert not any(d in flagged[0] for d in DASHES)

        _, notes = fnd.get_fundamentals("X")  # served from cache, still flagged
        assert calls == ["X"]
        assert any(f"revenue read from Yahoo's {REVENUE_STANDIN}" in n for n in notes)
