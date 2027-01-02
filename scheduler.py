"""Non-patterned monthly upload scheduler targeting 21 uploads per calendar month."""

from __future__ import annotations

import argparse
import calendar
import json
import os
import random
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

STATE_FILE = Path("schedule_state.json")
TARGET_UPLOADS_PER_MONTH = int(os.getenv("TARGET_UPLOADS_PER_MONTH", "21"))

# Allowed UTC hours skewed gently toward varied global peak Shorts hours (India/EU/US).
# Still covers almost the entire day minus a tiny slice so upload times look natural and varied.
MIN_GAP_HOURS = 11.5


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _month_key(dt: datetime) -> str:
    return dt.strftime("%Y-%m")


def _month_end_utc(dt: datetime) -> datetime:
    last_day = calendar.monthrange(dt.year, dt.month)[1]
    return datetime(dt.year, dt.month, last_day, 23, 30, 0, tzinfo=timezone.utc)


def _parse_iso(ts: str) -> datetime:
    parsed = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _generate_random_slots(start_dt: datetime, end_dt: datetime, count: int) -> list[str]:
    """Generate `count` strictly random, non-patterned UTC ISO timestamps inside [start_dt, end_dt]."""
    if count <= 0 or start_dt >= end_dt:
        return []

    rng = random.SystemRandom(secrets.randbits(128))
    total_seconds = max(3600.0, (end_dt - start_dt).total_seconds())

    # Guarantee minimum separation if enough time exists; otherwise relax proportionally.
    desired_min_gap = MIN_GAP_HOURS * 3600.0
    max_feasible_gap = total_seconds / max(1, count * 1.45)
    min_gap = min(desired_min_gap, max_feasible_gap)
    slack = max(0.0, total_seconds - min_gap * max(0, count - 1))

    # Draw random exponential weights (Dirichlet-like spacing) so gaps vary organically (e.g., 12h–60h).
    raw_weights = [rng.gammavariate(1.6, 1.0) for _ in range(count + 1)]
    weight_sum = sum(raw_weights) or 1.0
    fractions = [w / weight_sum for w in raw_weights]

    slots: list[datetime] = []
    cursor = start_dt + timedelta(seconds=fractions[0] * slack)
    for i in range(count):
        # Jitter hour/minute slightly while keeping strict order and within month bounds.
        jitter_sec = rng.randint(-1200, 1200)
        candidate = cursor + timedelta(seconds=jitter_sec)
        if candidate < start_dt:
            candidate = start_dt + timedelta(minutes=rng.randint(5, 35))
        if candidate > end_dt:
            candidate = end_dt - timedelta(minutes=rng.randint(5, 35))
        # Avoid round :00 / :15 / :30 / :45 minutes so patterns never emerge.
        if candidate.minute % 15 == 0:
            candidate = candidate.replace(minute=(candidate.minute + rng.randint(2, 13)) % 60)
        candidate = candidate.replace(second=rng.randint(3, 56), microsecond=0)
        if slots and candidate <= slots[-1] + timedelta(seconds=min(min_gap, 1800)):
            candidate = slots[-1] + timedelta(seconds=max(1800, int(min_gap * 0.6)))
        if candidate <= end_dt:
            slots.append(candidate)
        if i + 1 < count:
            cursor = cursor + timedelta(seconds=min_gap + fractions[i + 1] * slack)

    # Top up if clamping dropped any slot.
    while len(slots) < count:
        ts = start_dt + timedelta(seconds=rng.uniform(0, total_seconds))
        ts = ts.replace(second=rng.randint(3, 56), microsecond=0)
        slots.append(ts)

    slots.sort()
    return [dt.isoformat().replace("+00:00", "Z") for dt in slots[:count]]


def load_state(path: Path = STATE_FILE) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_state(state: dict[str, Any], path: Path = STATE_FILE) -> None:
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def ensure_month_plan(
    state: dict[str, Any],
    now: datetime | None = None,
    target_uploads: int = TARGET_UPLOADS_PER_MONTH,
) -> tuple[dict[str, Any], bool]:
    """Ensure `state` has a fresh non-patterned plan for the current month."""
    now = now or _now_utc()
    month = _month_key(now)
    changed = False

    if state.get("month") != month or not isinstance(state.get("planned_runs"), list):
        month_end = _month_end_utc(now)
        # Scale down proportionally only if initialized very late in the month (< 21 days remaining).
        days_left = max(1, (month_end - now).days + 1)
        total_days = calendar.monthrange(now.year, now.month)[1]
        effective_target = target_uploads
        if days_left < total_days - 2:
            effective_target = max(1, round(target_uploads * (days_left / total_days)))

        start_dt = now + timedelta(hours=random.SystemRandom().uniform(0.5, 4.0))
        if start_dt >= month_end:
            start_dt = now + timedelta(minutes=15)

        state = {
            "month": month,
            "target_uploads": effective_target,
            "completed_uploads": [],
            "planned_runs": _generate_random_slots(start_dt, month_end, effective_target),
            "last_failure_at": None,
            "updated_at": now.isoformat().replace("+00:00", "Z"),
        }
        changed = True
    return state, changed


def check_due(path: Path = STATE_FILE, now: datetime | None = None) -> tuple[bool, str, dict[str, Any], bool]:
    """Return (should_run, reason, state, state_changed)."""
    now = now or _now_utc()
    state, changed = ensure_month_plan(load_state(path), now=now)

    completed = state.get("completed_uploads") or []
    target = int(state.get("target_uploads") or TARGET_UPLOADS_PER_MONTH)
    planned = sorted(state.get("planned_runs") or [])

    if len(completed) >= target:
        return False, f"Monthly target reached ({len(completed)}/{target}).", state, changed

    if not planned:
        remaining = target - len(completed)
        month_end = _month_end_utc(now)
        state["planned_runs"] = _generate_random_slots(now + timedelta(hours=2), month_end, remaining)
        state["updated_at"] = now.isoformat().replace("+00:00", "Z")
        changed = True
        return False, f"Replenished {remaining} randomized slot(s) for {state['month']}.", state, changed

    next_slot = _parse_iso(planned[0])
    if now >= next_slot:
        return True, f"Due slot reached ({planned[0]}).", state, changed

    wait_hours = (next_slot - now).total_seconds() / 3600.0
    return False, f"Next randomized upload at {planned[0]} (~{wait_hours:.1f}h away).", state, changed


def mark_completed(path: Path = STATE_FILE, now: datetime | None = None) -> dict[str, Any]:
    """Pop the earliest slot (if any) and record a completed upload timestamp."""
    now = now or _now_utc()
    state, _ = ensure_month_plan(load_state(path), now=now)
    completed = list(state.get("completed_uploads") or [])
    planned = sorted(state.get("planned_runs") or [])

    if planned:
        planned.pop(0)
    completed.append(now.isoformat().replace("+00:00", "Z"))

    state["completed_uploads"] = completed
    state["planned_runs"] = planned
    state["last_failure_at"] = None
    state["updated_at"] = now.isoformat().replace("+00:00", "Z")
    save_state(state, path)
    return state


def mark_failed(path: Path = STATE_FILE, now: datetime | None = None) -> dict[str, Any]:
    """Push the current due slot forward by 6-14 random hours to avoid hourly failure spam."""
    now = now or _now_utc()
    state, _ = ensure_month_plan(load_state(path), now=now)
    rng = random.SystemRandom()
    planned = sorted(state.get("planned_runs") or [])
    month_end = _month_end_utc(now)
    retry_dt = min(month_end, now + timedelta(hours=rng.uniform(6.0, 14.0), minutes=rng.randint(3, 52)))
    retry_iso = retry_dt.replace(second=rng.randint(4, 55), microsecond=0).isoformat().replace("+00:00", "Z")

    if planned:
        planned[0] = retry_iso
        planned.sort()
    else:
        planned = [retry_iso]

    state["planned_runs"] = planned
    state["last_failure_at"] = now.isoformat().replace("+00:00", "Z")
    state["updated_at"] = now.isoformat().replace("+00:00", "Z")
    save_state(state, path)
    return state


def _write_github_output(key: str, value: str) -> None:
    gh_out = os.getenv("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as fh:
            fh.write(f"{key}={value}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Hypothesis Labs randomized monthly scheduler")
    parser.add_argument("--check", action="store_true", help="Check if a scheduled run is due now")
    parser.add_argument("--init", action="store_true", help="Initialize or print the current month's schedule")
    parser.add_argument("--mark-completed", action="store_true", help="Record a completed upload")
    parser.add_argument("--mark-failed", action="store_true", help="Reschedule current slot after failure")
    args = parser.parse_args()

    if args.init:
        state, changed = ensure_month_plan(load_state())
        if changed or not STATE_FILE.exists():
            save_state(state)
        print(json.dumps(state, indent=2))
        return

    if args.mark_completed:
        state = mark_completed()
        print(f"Recorded upload ({len(state['completed_uploads'])}/{state['target_uploads']} for {state['month']}).")
        return

    if args.mark_failed:
        state = mark_failed()
        print(f"Rescheduled next attempt to {state['planned_runs'][0]}.")
        return

    if args.check:
        due, reason, state, changed = check_due()
        if changed:
            save_state(state)
        print(f"Scheduler check: should_run={due} | {reason}")
        _write_github_output("should_run", "true" if due else "false")
        _write_github_output("state_changed", "true" if changed else "false")
        _write_github_output("reason", reason)
        sys.exit(0)

    parser.print_help()


if __name__ == "__main__":
    main()
