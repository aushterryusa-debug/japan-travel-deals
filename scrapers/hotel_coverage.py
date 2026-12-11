"""Record bounded hotel searches separately from selected or published quotes."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta, timezone
from threading import Event
from typing import Any, Callable

HK_TZ = timezone(timedelta(hours=8))
VERIFIED = {"OK", "EMPTY"}
BLOCKED = {"BLOCKED_CAPTCHA", "BLOCKED_ACCESS", "BLOCKED_WAF"}


def make_report(expected: list[list[str]], outcomes: list[tuple[list[str], str]]) -> dict[str, Any]:
    recorded = {tuple(key): state for key, state in outcomes}
    plan = {tuple(key) for key in expected}
    if len(recorded) != len(outcomes) or len(plan) != len(expected) or not recorded.keys() <= plan:
        raise ValueError("Hotel coverage contains duplicate or unplanned searches")
    rows = [{"key": key, "state": recorded.get(tuple(key), "NOT_ATTEMPTED")} for key in expected]
    states = {row["state"] for row in rows}
    blocked = states & BLOCKED
    status = "BLOCKED_CAPTCHA" if "BLOCKED_CAPTCHA" in blocked else next(iter(sorted(blocked)), "PARTIAL")
    if rows and states <= VERIFIED:
        status = "OK"
    return {"status": status, "expected_keys": expected, "coverage": rows}


def verify_report(report: dict[str, Any], required: list[list[str]]) -> bool:
    expected, rows = report.get("expected_keys"), report.get("coverage")
    if report.get("status") != "OK" or not isinstance(expected, list) or not isinstance(rows, list) or not required:
        return False
    if any(not isinstance(key, list) or not key or not all(isinstance(part, str) for part in key) for key in expected):
        return False
    if any(not isinstance(row, dict) or not isinstance(row.get("key"), list) or row.get("state") not in VERIFIED
           or not all(isinstance(part, str) for part in row["key"]) for row in rows):
        return False
    planned = {tuple(key) for key in expected}
    completed = {tuple(row["key"]) for row in rows}
    return (
        len(planned) == len(expected) == len(completed) == len(rows) and planned == completed
        and {key for key in planned if key[0] == "search"} == {tuple(key) for key in required}
        and all(key[0] in ("search", "page", "detail") for key in planned)
    )


def run_checked_tasks(tasks: list, fetch: Callable, workers: int = 1) -> list[tuple[Any, str]]:
    """Start no new provider work after a challenge. Retry only a transient timeout once."""
    stopped = Event()

    def run(task):
        if stopped.is_set():
            return None, "NOT_ATTEMPTED"
        value, state = fetch(task)
        if state == "TIMEOUT" and not stopped.is_set():
            value, state = fetch(task)
        if state in BLOCKED:
            stopped.set()
        return value, state

    if workers == 1:
        return [run(task) for task in tasks]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(run, tasks))


def http_failure(status: int, body: str, path: str) -> str | None:
    signals = ("verify you are human", "please verify that you are a real user", "人間であることを確認")
    if "captcha" in path.lower() or any(signal in body[:3500].lower() for signal in signals):
        return "BLOCKED_CAPTCHA"
    if status in (403, 429):
        return "BLOCKED_ACCESS"
    return None if status == 200 else "ERROR"
