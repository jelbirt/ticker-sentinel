"""Hourly heartbeat: decide whether today's daily-report slot is due.

GitHub's own cron for daily-report ("23 5 * * 2-6") started 11 to 17 hours
late in the week of 2026-12-07, and one run went missing the week before:
scheduled events queue behind GitHub-wide load. The delay looks shared rather
than per-schedule (CI's Sunday cron ran about as late as that weekend's daily
run), so an hourly tick still lands roughly once an hour whatever the delay.
The heartbeat workflow fires every hour, and each tick reads the REAL clock:
daily-report goes out on the first tick after its slot instead of whenever its
own late cron would have fired.

This module is the tick's decision, kept pure: the workflow does the gh calls
and hands in the recent daily-report runs as JSON. Stdlib only, so a tick runs
it with the runner's python3 and no install.

    python -m sentinel.heartbeat --runs runs.json --at 05:23 \\
        --days tue,wed,thu,fri,sat --digest-day sat >> "$GITHUB_OUTPUT"

prints `slot=YYYY-MM-DD` (empty when nothing is due), `digest=true|false` and
`title=<run name>`; the reason goes to stderr for the run log.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from pathlib import Path

# The run name of a slot run. daily-report.yml renders the same string with
# format('daily-report slot {0}', inputs.slot), and a test keeps the two in
# step: the run name is how a tick sees that a slot was already dispatched,
# because `gh run list` does not return dispatch inputs.
SLOT_TITLE = "daily-report slot {}"

DAYS = {"mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6, "sun": 7}

# A cancelled run never produced the day's report (daily-report's concurrency
# group cancels a pending run when a newer one queues), so the next tick
# dispatches the slot again. Every other outcome, failure included, counts as
# the day's attempt: a failed run has already raised its own alert, and
# redispatching it hourly could resend an email that went out before the step
# that failed.
RETRY_CONCLUSIONS = frozenset({"cancelled"})


@dataclass(frozen=True)
class Decision:
    slot: date | None   # the slot to dispatch now; None = nothing to do
    digest: bool        # the slot is the week's digest day
    reason: str


def slot_title(slot: date) -> str:
    return SLOT_TITLE.format(slot.isoformat())


def decide(
    now: datetime,
    at: time,
    days: frozenset[int],
    digest_day: int,
    runs: list[dict],
) -> Decision:
    """Today's slot when it is a slot day, past `at` (UTC), and not yet
    dispatched; otherwise nothing.

    There is no upper bound on the hour: a slot whose ticks all ran late still
    goes out the same day, late, rather than not at all. A day with no tick at
    all is skipped, not caught up: the next slot's run scores the same prior
    session anyway (the one exception is the Saturday digest, which the
    weekly-refresh workflow documents as a manual dispatch).
    """
    now = now.astimezone(timezone.utc)
    today = now.date()
    if now.isoweekday() not in days:
        return Decision(None, False, f"{today} ({today:%a}) is not a slot day")
    if now.time() < at:
        return Decision(None, False, f"before today's {at:%H:%M} UTC slot")
    title = slot_title(today)
    for run in runs:
        if run.get("displayTitle") != title:
            continue
        conclusion = run.get("conclusion") or ""
        if conclusion in RETRY_CONCLUSIONS:
            continue
        state = conclusion or run.get("status") or "unknown"
        return Decision(None, False, f"slot {today} already dispatched ({state})")
    return Decision(today, today.isoweekday() == digest_day, f"slot {today} due")


def _day(text: str) -> int:
    try:
        return DAYS[text.strip().lower()]
    except KeyError:
        raise argparse.ArgumentTypeError(
            f"unknown day {text!r} (use {','.join(DAYS)})"
        ) from None


def _days(text: str) -> frozenset[int]:
    days = frozenset(_day(part) for part in text.split(",") if part.strip())
    if not days:
        raise argparse.ArgumentTypeError("no days given")
    return days


def _at(text: str) -> time:
    try:
        return time.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an HH:MM time: {text!r}") from None


def _now(text: str) -> datetime:
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an ISO 8601 time: {text!r}") from None
    # a bare time is read as UTC, the zone every slot is defined in
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m sentinel.heartbeat",
        description="Decide whether today's daily-report slot is due (no network).",
    )
    p.add_argument(
        "--runs", type=Path, required=True,
        help="recent daily-report runs: gh run list --json displayTitle,status,conclusion",
    )
    p.add_argument("--at", type=_at, required=True, help="slot time, HH:MM UTC")
    p.add_argument("--days", type=_days, required=True, help="slot days, e.g. tue,wed,thu")
    p.add_argument(
        "--digest-day", type=_day, required=True,
        help="the slot day whose run also opens the weekly digest",
    )
    p.add_argument("--now", type=_now, help="override the clock (ISO 8601), for a dry check")
    args = p.parse_args(argv)
    if args.digest_day not in args.days:
        p.error("--digest-day must be one of --days")
    # an unreadable runs file fails the tick rather than dispatching blind,
    # which could double a slot; the next tick an hour later tries again
    runs = json.loads(args.runs.read_text())
    decision = decide(
        args.now or datetime.now(timezone.utc), args.at, args.days, args.digest_day, runs
    )
    print(decision.reason, file=sys.stderr)
    print(f"slot={decision.slot.isoformat() if decision.slot else ''}")
    print(f"digest={'true' if decision.digest else 'false'}")
    print(f"title={slot_title(decision.slot) if decision.slot else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
