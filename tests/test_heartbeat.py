"""Heartbeat slot decision (sentinel/heartbeat.py) and the workflow wiring it
relies on: the slot run name, and no second scheduler left to double a slot."""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from sentinel.heartbeat import SLOT_TITLE, decide, main, slot_title
from sentinel.run import _run_type

AT = time(5, 23)
TUE_SAT = frozenset({2, 3, 4, 5, 6})
SAT = 6
WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def _utc(y: int, m: int, d: int, hh: int, mm: int = 0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=timezone.utc)


def _run(slot: str, conclusion: str = "success", status: str = "completed") -> dict:
    return {"displayTitle": f"daily-report slot {slot}", "status": status, "conclusion": conclusion}


def test_first_tick_after_the_slot_dispatches_today():
    d = decide(_utc(2026, 12, 8, 5, 41), AT, TUE_SAT, SAT, [])
    assert d.slot == date(2026, 12, 8)
    assert d.digest is False


def test_tick_before_the_slot_waits():
    assert decide(_utc(2026, 12, 8, 5, 22), AT, TUE_SAT, SAT, []).slot is None


def test_slot_time_itself_is_due():
    assert decide(_utc(2026, 12, 8, 5, 23), AT, TUE_SAT, SAT, []).slot == date(2026, 12, 8)


@pytest.mark.parametrize("day", [13, 14])   # Sunday and Monday, 2026-12
def test_no_slot_on_sunday_or_monday(day):
    assert decide(_utc(2026, 12, day, 12), AT, TUE_SAT, SAT, []).slot is None


def test_saturday_slot_carries_the_digest():
    d = decide(_utc(2026, 12, 12, 6, 41), AT, TUE_SAT, SAT, [])
    assert d.slot == date(2026, 12, 12)
    assert d.digest is True


def test_late_tick_still_dispatches_the_same_day():
    # no upper bound: a day whose ticks all ran late still gets its report
    assert decide(_utc(2026, 12, 12, 23, 59), AT, TUE_SAT, SAT, []).slot == date(2026, 12, 12)


def test_a_missed_slot_is_not_caught_up_the_next_day():
    # Tuesday's slot was never dispatched; 00:30 UTC Wednesday is before
    # Wednesday's slot, and Tuesday's is not caught up
    assert decide(_utc(2026, 12, 9, 0, 30), AT, TUE_SAT, SAT, []).slot is None


@pytest.mark.parametrize(
    "conclusion,status",
    [("success", "completed"), ("failure", "completed"), ("", "in_progress"), ("", "queued")],
)
def test_already_dispatched_slot_is_not_doubled(conclusion, status):
    # a failed run counts too: retrying hourly could resend an email that went
    # out before the step that failed
    runs = [_run("2026-12-08", conclusion, status)]
    d = decide(_utc(2026, 12, 8, 9, 41), AT, TUE_SAT, SAT, runs)
    assert d.slot is None
    assert "already dispatched" in d.reason


def test_cancelled_run_beside_a_live_one_is_not_dispatched_again():
    runs = [_run("2026-12-08", "cancelled"), _run("2026-12-08", "", "queued")]
    assert decide(_utc(2026, 12, 8, 9, 41), AT, TUE_SAT, SAT, runs).slot is None


def test_cancelled_run_is_dispatched_again():
    runs = [_run("2026-12-08", "cancelled")]
    assert decide(_utc(2026, 12, 8, 9, 41), AT, TUE_SAT, SAT, runs).slot == date(2026, 12, 8)


def test_other_days_and_ad_hoc_runs_do_not_count():
    runs = [
        _run("2026-12-07"),
        {"displayTitle": "daily-report", "status": "completed", "conclusion": "success"},
    ]
    assert decide(_utc(2026, 12, 8, 9, 41), AT, TUE_SAT, SAT, runs).slot == date(2026, 12, 8)


def test_clock_is_read_in_utc():
    # 01:00 EST Tuesday is 06:00 UTC Tuesday: due
    est = timezone(timedelta(hours=-5))
    now = datetime(2026, 12, 8, 1, 0, tzinfo=est)
    assert decide(now, AT, TUE_SAT, SAT, []).slot == date(2026, 12, 8)


def _cli(tmp_path, capsys, now: str, runs: list[dict] | None = None) -> dict[str, str]:
    path = tmp_path / "runs.json"
    path.write_text(json.dumps(runs or []))
    assert main([
        "--runs", str(path), "--at", "05:23", "--days", "tue,wed,thu,fri,sat",
        "--digest-day", "sat", "--now", now,
    ]) == 0
    out = capsys.readouterr().out.splitlines()
    return dict(line.split("=", 1) for line in out)


def test_cli_prints_github_output_lines(tmp_path, capsys):
    out = _cli(tmp_path, capsys, "2026-12-12T06:41:00+00:00")
    assert out == {
        "slot": "2026-12-12", "digest": "true", "title": "daily-report slot 2026-12-12",
    }


def test_cli_prints_empty_slot_when_nothing_is_due(tmp_path, capsys):
    out = _cli(tmp_path, capsys, "2026-12-12T06:41:00", [_run("2026-12-12")])
    assert out == {"slot": "", "digest": "false", "title": ""}


def test_cli_rejects_a_digest_day_outside_the_slot_days(tmp_path):
    path = tmp_path / "runs.json"
    path.write_text("[]")
    with pytest.raises(SystemExit):
        main(["--runs", str(path), "--at", "05:23", "--days", "tue,wed",
              "--digest-day", "sat"])


def test_cli_rejects_an_unknown_day(tmp_path):
    path = tmp_path / "runs.json"
    path.write_text("[]")
    with pytest.raises(SystemExit):
        main(["--runs", str(path), "--at", "05:23", "--days", "tue,funday",
              "--digest-day", "tue"])


# --- workflow wiring -------------------------------------------------------

def _workflow(name: str) -> dict:
    wf = yaml.safe_load((WORKFLOWS / name).read_text())
    # PyYAML reads the bare key `on` as the boolean True (YAML 1.1)
    wf["on"] = wf.pop(True, wf.get("on"))
    return wf


def test_daily_report_run_name_matches_the_heartbeat_title():
    run_name = _workflow("daily-report.yml")["run-name"]
    template = SLOT_TITLE.replace("{}", "{0}")
    assert f"format('{template}', inputs.slot)" in run_name
    assert slot_title(date(2026, 12, 12)) == "daily-report slot 2026-12-12"


def test_heartbeat_is_the_only_scheduler_of_the_daily_and_weekly_runs():
    # a cron or workflow_run left on either would double a slot or a digest
    for name in ("daily-report.yml", "weekly-refresh.yml"):
        assert set(_workflow(name)["on"]) == {"workflow_dispatch"}, name
    assert "schedule" in _workflow("heartbeat.yml")["on"]


def _heartbeat_run(step_name: str) -> str:
    steps = _workflow("heartbeat.yml")["jobs"]["tick"]["steps"]
    return next(s["run"] for s in steps if s.get("name") == step_name)


def test_heartbeat_dispatches_with_the_inputs_daily_report_declares():
    inputs = _workflow("daily-report.yml")["on"]["workflow_dispatch"]["inputs"]
    assert {"slot", "digest"} <= set(inputs)
    assert inputs["digest"]["type"] == "boolean"
    dispatch = _heartbeat_run("dispatch daily-report")
    assert '-f slot="$SLOT"' in dispatch
    assert '-f digest="$DIGEST"' in dispatch


def test_heartbeat_lists_the_fields_decide_reads():
    # decide() reads displayTitle, status and conclusion; a field dropped from
    # the list would make every run look undispatched (or every one cancelled)
    listing = _heartbeat_run("list recent daily-report runs")
    assert "--json displayTitle,status,conclusion" in listing


def test_heartbeat_poll_skips_cancelled_runs_like_decide():
    # the cancelled run that caused a redispatch must not count as the new one
    poll = _heartbeat_run("dispatch daily-report")
    assert 'select(.conclusion != "cancelled")' in poll


def test_digest_dispatch_needs_a_checked_slot():
    steps = _workflow("daily-report.yml")["jobs"]["run"]["steps"]
    check = next(s for s in steps if s.get("name") == "check the slot input")
    digest = next(s for s in steps if "digest" in s.get("name", ""))
    assert "inputs.slot != ''" in digest["if"]
    assert f"steps.{check['id']}.outcome == 'success'" in digest["if"]


# --- run type --------------------------------------------------------------

def _args(dry_run: bool = False) -> argparse.Namespace:
    return argparse.Namespace(dry_run=dry_run)


def test_slot_run_is_scheduled(monkeypatch):
    monkeypatch.setenv("SENTINEL_SLOT", "2026-12-12")
    assert _run_type(_args()) == "scheduled"


@pytest.mark.parametrize("slot", [None, "", "  "])
def test_run_without_a_slot_is_ad_hoc(monkeypatch, slot):
    if slot is None:
        monkeypatch.delenv("SENTINEL_SLOT", raising=False)
    else:
        monkeypatch.setenv("SENTINEL_SLOT", slot)
    # the old trigger no longer makes a run scheduled on its own
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    assert _run_type(_args()) == "ad hoc"


def test_dry_run_stays_dry_with_a_slot(monkeypatch):
    monkeypatch.setenv("SENTINEL_SLOT", "2026-12-12")
    assert _run_type(_args(dry_run=True)) == "dry"
