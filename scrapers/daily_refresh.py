"""4x daily scheduled flight (Sources 1+2) and 7-source hotel refresh pipeline with Firebase deploy."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import importlib
import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
import tempfile
from urllib.request import Request, urlopen
from urllib.error import URLError
import subprocess
import sys
from typing import Any

from analysis.value_ranker import write_outputs
from scrapers.config import DATA_DIR, PROJECT_ROOT, load_json, validate_window_date
from scrapers.flights_scraper import _complete_source, required_query_keys
from scrapers.refresh_workspace import _commit_snapshot, _copy_snapshot, _refresh_lock
from scrapers.hotel_coverage import verify_report

logger = logging.getLogger(__name__)

HK_TZ = timezone(timedelta(hours=8))
SCHEDULE_HOURS_HKT: frozenset[int] = frozenset({6, 10, 14, 19})
MAX_FLIGHT_QUOTE_AGE_HOURS = 14.0
HOSTING_ORIGIN = "https://japan-family-deals-hk.web.app"
APP_ASSETS = ("index.html", "deals_live.json", "sw.js", "manifest.webmanifest", "icon.svg")
HOTEL_FILE_TO_MODULE: dict[str, str] = {
    "hotels_rakuten.json": "scrapers.hotels_scraper",
    "hotels_ikyu.json": "scrapers.ikyu_scraper",
    "hotels_jtb.json": "scrapers.jtb_scraper",
    "hotels_jalan.json": "scrapers.jalan_hotel_scraper",
    "hotels_booking.json": "scrapers.booking_hotel_scraper",
}
HOTEL_SCRAPER_MODULES: tuple[str, ...] = tuple(HOTEL_FILE_TO_MODULE.values())
LOG_FILE_PATH = DATA_DIR / "scheduled_refresh.log"


def _is_headless(explicit_headless: bool = False) -> bool:
    if explicit_headless or os.environ.get("JP_DEALS_HEADLESS") == "1":
        return True
    return Path(sys.executable).name.lower().startswith("pythonw") or sys.stderr is None


def resolve_python_cli() -> str:
    """Resolve console python.exe alongside pythonw.exe so child processes have valid std streams."""
    exe = Path(sys.executable)
    if exe.name.lower().startswith("pythonw"):
        candidate = exe.with_name("python.exe")
        if candidate.is_file():
            return str(candidate)
    return str(exe)


def _run_subproc(cmd: list[str], headless: bool, cwd: Path | None = None) -> int:
    kwargs: dict[str, Any] = {"cwd": str(cwd or PROJECT_ROOT), "check": False}
    if headless and sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        kwargs["stdin"] = subprocess.DEVNULL
    if headless:
        LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE_PATH.open("a", encoding="utf-8") as log_fp:
            return subprocess.run(cmd, stdout=log_fp, stderr=subprocess.STDOUT, **kwargs).returncode
    return subprocess.run(cmd, **kwargs).returncode


def parse_utc(raw_ts: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp string into an aware UTC datetime."""
    text = str(raw_ts or "").strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def fmt_hkt(raw_ts: Any) -> str:
    """Format an ISO-8601 timestamp string as YYYY-MM-DD HH:MM HKT."""
    dt = parse_utc(raw_ts)
    return dt.astimezone(HK_TZ).strftime("%Y-%m-%d %H:%M HKT") if dt else "未知"


def _is_within_hours(raw_ts: Any, now_utc: datetime, max_hours: float = MAX_FLIGHT_QUOTE_AGE_HOURS) -> bool:
    dt = parse_utc(raw_ts)
    return dt is not None and timedelta() <= (now_utc - dt) <= timedelta(hours=max_hours)


def _run_module(mod: str, extra_args: tuple[str, ...] = (), headless: bool = False) -> int:
    """Run a Python module in PROJECT_ROOT and return its exit code."""
    logger.info("Starting %s %s ...", mod, " ".join(extra_args))
    rc = _run_subproc([resolve_python_cli(), "-m", mod, *extra_args], headless=headless)
    logger.info("Finished %s (exit=%d)", mod, rc)
    return rc


def _is_target_flight(deal: dict[str, Any], today_s: str) -> bool:
    dep, ret = str(deal.get("outbound_date", "")), str(deal.get("return_date", ""))
    return dep >= today_s and validate_window_date(dep) and validate_window_date(ret)


def _has_required_flight_meta(deal: dict[str, Any]) -> bool:
    return bool(deal.get("return_arrival_date")) and isinstance(deal.get("school_safe_arrival"), bool)


def _validate_flights(path: Path, today_s: str, started_at: datetime | None = None) -> int:
    data = load_json(path)
    reports = data.get("sources_status") or {}
    if not all(_complete_source(reports.get(source) or {}) for source in ("google_flights_hk", "kayak_hk")):
        raise RuntimeError("Flight snapshot does not cover all required searches")
    if data.get("refresh_mode") != "full":
        raise RuntimeError("Only a full flight snapshot may be published")
    ts = parse_utc(data.get("scrape_timestamp"))
    now = datetime.now(timezone.utc)
    if ts is None or (started_at is not None and ts < started_at.replace(microsecond=0)) or not _is_within_hours(ts, now):
        raise RuntimeError("Flight snapshot was not generated by this run")
    for source, expected in required_query_keys(ts.astimezone(HK_TZ).date().isoformat()).items():
        if expected != {(kind, repr(key)) for kind, key in reports[source]["expected_keys"]}:
            raise RuntimeError(f"Flight coverage does not match the required search plan: {source}")
    deals = data.get("deals")
    if not isinstance(deals, list) or data.get("deals_count") != len(deals):
        raise RuntimeError("Flight snapshot count does not match its contents")
    if any(not _is_target_flight(d, today_s) or not _has_required_flight_meta(d)
           or not _is_within_hours(d.get("scraped_at"), now) for d in deals):
        raise RuntimeError("Flight snapshot contains stale or invalid quotes")
    return len(deals)


def _enrich_hotel_links(headless: bool = False) -> None:
    """Attach Official Website, Google Hotels, Booking.com, and Jalan multi-source links across all hotel JSONs."""
    if not (PROJECT_ROOT / "scrapers" / "hotel_source_links.py").is_file():
        return
    try:
        mod = importlib.import_module("scrapers.hotel_source_links")
        fn = getattr(mod, "enrich_all_hotel_files", None)
        if callable(fn):
            fn()
            return
    except Exception as exc:  # noqa: BLE001
        logger.warning("Direct enrich_all_hotel_files import skipped (%s); running via CLI.", exc)
    if _run_module("scrapers.hotel_source_links", (), headless) != 0:
        raise RuntimeError("Hotel link enrichment failed")


def _should_refresh_hotels(fast_hourly: bool, flights_only: bool, force_full: bool) -> bool:
    """Run full 5-scraper (7-source) hotel refresh on 4x daily schedule (06, 10, 14, 19 HKT) or --full."""
    if force_full:
        return True
    if flights_only:
        return False
    if not fast_hourly:
        return True
    now_utc = datetime.now(timezone.utc)
    if now_utc.astimezone(HK_TZ).hour not in SCHEDULE_HOURS_HKT:
        return False
    htl_path = DATA_DIR / "hotels_deals.json"
    return not htl_path.is_file() or not _is_within_hours(load_json(htl_path).get("scrape_timestamp"), now_utc, 2.5)


def _extract_inline_deals_data(public_html_path: Path) -> dict[str, Any] | None:
    if not public_html_path.is_file():
        return None
    marker = "window.DEALS_DATA = "
    for line in public_html_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith(marker) and s.endswith(";"):
            parsed = json.loads(s[len(marker):-1])
            return parsed if isinstance(parsed, dict) else None
    return None


def _verify_hosting(expected: dict[str, bytes]) -> bool:
    cache_key = datetime.now(timezone.utc).timestamp()
    try:
        for name, content in expected.items():
            route = "/" if name == "index.html" else f"/{name}"
            request = Request(f"{HOSTING_ORIGIN}{route}?refresh_verify={cache_key}", headers={"Cache-Control": "no-cache"})
            with urlopen(request, timeout=20) as response:
                if response.status != 200 or response.read(len(content) + 1) != content:
                    logger.error("Hosted asset differs from candidate: %s", route)
                    return False
    except (URLError, OSError) as exc:
        logger.error("Cannot verify the deployed assets: %s", exc)
        return False
    return True


def _deploy_firebase_hosting(stage: Path, expected: dict[str, bytes], headless: bool = False) -> None:
    fb_bin, npx_bin = shutil.which("firebase"), shutil.which("npx")
    flags = ["deploy", "--only", "hosting:japan-family-deals-hk", "--project", "ai-agent-platform-hk", "--non-interactive"]
    cmd = [fb_bin, *flags] if fb_bin else ([npx_bin, "-y", "firebase-tools@latest", *flags] if npx_bin else [])
    if not cmd:
        raise RuntimeError("Firebase CLI / npx not found")
    for attempt in range(1, 3):
        if any((stage / "public" / name).read_bytes() != data for name, data in expected.items()):
            raise RuntimeError("Validated bundle changed before hosting deployment")
        rc = _run_subproc(cmd, headless=headless, cwd=stage)
        logger.info("Hosting deploy attempt %d returned %d", attempt, rc)
        if rc == 0 and _verify_hosting(expected):
            return
    raise RuntimeError("Firebase deployment or hosted content verification failed after two attempts")


def _stage_build(fast_hourly: bool, flights_only: bool, force_full: bool, with_spot_media: bool,
                 headless: bool, skip_flights: bool = False) -> None:
    start = datetime.now(timezone.utc)
    run_hotels = _should_refresh_hotels(fast_hourly, flights_only, force_full)
    modules = ([] if skip_flights else ["scrapers.flights_scraper"]) + (list(HOTEL_SCRAPER_MODULES) if run_hotels else [])
    before = {name: (DATA_DIR / name).stat().st_mtime_ns for name in HOTEL_FILE_TO_MODULE if (DATA_DIR / name).is_file()}
    if modules:
        with ThreadPoolExecutor(max_workers=len(modules)) as pool:
            codes = list(pool.map(lambda mod: _run_module(mod, (), headless), modules))
    else:
        codes = []
    bad = [mod for mod, code in zip(modules, codes) if code != 0]
    if bad:
        raise RuntimeError(f"Refresh subprocess failed: {', '.join(bad)}")
    _validate_flights(DATA_DIR / "flights_deals.json", start.astimezone(HK_TZ).date().isoformat(),
                      None if skip_flights else start)
    if run_hotels:
        for name in HOTEL_FILE_TO_MODULE:
            path = DATA_DIR / name
            if not path.is_file() or path.stat().st_mtime_ns == before.get(name):
                raise RuntimeError(f"Hotel source did not write a new snapshot: {name}")
            hotel = load_json(path)
            report = hotel.get("query_coverage") or {}
            day = hotel.get("coverage_day_hkt")
            ts = parse_utc(hotel.get("scrape_timestamp"))
            valid_days = {start.astimezone(HK_TZ).date().isoformat(), datetime.now(HK_TZ).date().isoformat()}
            if ts is None or ts < start or day not in valid_days:
                raise RuntimeError(f"Hotel source has no new valid coverage timestamp: {name}")
            required = importlib.import_module(HOTEL_FILE_TO_MODULE[name]).required_search_keys(day)
            if not verify_report(report, required):
                raise RuntimeError(f"Hotel source coverage incomplete ({report.get('status')}): {name}")
        _enrich_hotel_links(headless)
        if _run_module("scrapers.photo_scraper", ("--mode", "incremental"), headless) != 0:
            raise RuntimeError("Hotel photo refresh failed")
    if with_spot_media or not (DATA_DIR / "verified_spot_media.json").is_file():
        if _run_module("scrapers.spot_media_scraper", (), headless) != 0:
            raise RuntimeError("Spot media refresh failed")
    write_outputs()
    _candidate_assets(PROJECT_ROOT)


def _candidate_assets(stage: Path) -> dict[str, bytes]:
    public = stage / "public"
    expected = {p.relative_to(public).as_posix(): p.read_bytes() for p in public.rglob("*") if p.is_file()}
    if any(not expected.get(name) for name in APP_ASSETS):
        raise RuntimeError("Public candidate is missing a required app asset")
    inline = _extract_inline_deals_data(public / "index.html")
    live = json.loads(expected["deals_live.json"])
    if inline is None or inline != live:
        raise RuntimeError("Public HTML and JSON are not from the same build")
    return expected


def _validated_public(stage: Path) -> dict[str, bytes]:
    _validate_flights(stage / "data" / "flights_deals.json", datetime.now(HK_TZ).date().isoformat())
    expected = _candidate_assets(stage)
    live = json.loads(expected["deals_live.json"])
    snapshot = load_json(stage / "data" / "flights_deals.json")
    meta = live.get("refresh_meta") or {}
    if meta.get("flights_scraped_at_utc") != snapshot["scrape_timestamp"] or live.get("flights") != snapshot["deals"]:
        raise RuntimeError("Public bundle does not match the validated flight snapshot")
    flight_ids = {flight["deal_id"] for flight in snapshot["deals"]}
    if any(pkg.get("flight_id") not in flight_ids for pkg in live["packages"]):
        raise RuntimeError("Public package refers to a flight outside the validated snapshot")
    return expected


def _bundle_digest(expected: dict[str, bytes]) -> str:
    records = [[name, hashlib.sha256(content).hexdigest()] for name, content in sorted(expected.items())]
    return hashlib.sha256(json.dumps(records, separators=(",", ":")).encode()).hexdigest()


def _publish_reviewed(digest: str, headless: bool) -> None:
    with _refresh_lock(PROJECT_ROOT), tempfile.TemporaryDirectory(prefix=".refresh-", dir=PROJECT_ROOT) as tmp:
        stage = Path(tmp)
        _copy_snapshot(PROJECT_ROOT, stage)
        expected = _validated_public(stage)
        if _bundle_digest(expected) != digest:
            raise RuntimeError("Public bundle differs from the reviewed digest")
        _deploy_firebase_hosting(stage, expected, headless)


def run_daily_refresh(
    open_app: bool = False, skip_flights: bool = False, deploy_web: bool = True,
    with_spot_media: bool = False, fast_hourly: bool = False, flights_only: bool = False,
    force_full: bool = False, headless: bool = False,
) -> dict[str, int]:
    active_headless = _is_headless(headless)
    with _refresh_lock(PROJECT_ROOT), tempfile.TemporaryDirectory(prefix=".refresh-", dir=PROJECT_ROOT) as tmp:
        stage = Path(tmp)
        _copy_snapshot(PROJECT_ROOT, stage)
        cmd = [resolve_python_cli(), "-m", "scrapers.daily_refresh", "--_stage-build"]
        for enabled, option in ((fast_hourly, "--fast-hourly"), (flights_only, "--flights-only"),
                                (force_full, "--full"), (with_spot_media, "--with-spot-media"),
                                (active_headless, "--headless"), (skip_flights, "--skip-flights")):
            if enabled:
                cmd.append(option)
        if _run_subproc(cmd, active_headless, cwd=stage) != 0:
            raise RuntimeError("Candidate build failed; last good snapshot unchanged")
        expected = _validated_public(stage)
        summary = load_json(stage / "data" / "matched_packages.json")["summary"]
        raw_quotes = load_json(stage / "data" / "hotels_deals.json")["total_deals"]
        flights = load_json(stage / "data" / "flights_deals.json")["deals_count"]
        if deploy_web:
            _deploy_firebase_hosting(stage, expected, active_headless)
        _commit_snapshot(PROJECT_ROOT, stage)
    if open_app and not active_headless and sys.platform == "win32":
        os.startfile(HOSTING_ORIGIN if deploy_web else str(PROJECT_ROOT / "Japan_Deals_App.html"))
    return {"flights": flights, "hotels": int(summary["hotels_count"]),
            "raw_quotes": int(raw_quotes), "packages": int(summary["total_packages"])}


def main() -> None:
    """CLI entry point for 4x daily scheduled multi-source flight and hotel refresh."""
    parser = argparse.ArgumentParser(description="Refresh live HKG-Japan family deals and deploy WebApp.")
    parser.add_argument("--no-open", action="store_true", help="Do not launch browser after refresh.")
    parser.add_argument("--skip-flights", action="store_true", help="Reuse a complete, still-fresh full flight snapshot.")
    parser.add_argument("--no-deploy", action="store_true", help="Skip Firebase Hosting deployment.")
    parser.add_argument("--with-spot-media", action="store_true", help="Re-scrape verified_spot_media.json.")
    parser.add_argument("--fast-hourly", action="store_true", help="Refresh flights on each invocation, with hotels eligible at 06/10/14/19 HKT.")
    parser.add_argument("--flights-only", action="store_true", help="Refresh live flights, packages, and deals_live.json only.")
    parser.add_argument("--full", action="store_true", help="Force full 7-source hotel + flight refresh immediately.")
    parser.add_argument("--headless", action="store_true", help="Run silently without console windows.")
    parser.add_argument("--publish-validated", metavar="SHA256", help="Deploy the exact reviewed public bundle without rebuilding.")
    parser.add_argument("--bundle-digest", action="store_true", help="Print the digest of the validated current public bundle.")
    parser.add_argument("--_stage-build", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    active_headless = _is_headless(args.headless)
    if active_headless:
        LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=str(LOG_FILE_PATH), encoding="utf-8", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    else:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args._stage_build:
        if not PROJECT_ROOT.name.startswith(".refresh-"):
            parser.error("Candidate build must run in a staging workspace")
        _stage_build(args.fast_hourly, args.flights_only, args.full, args.with_spot_media, active_headless, args.skip_flights)
        return
    if args.bundle_digest:
        print(_bundle_digest(_validated_public(PROJECT_ROOT)))
        return
    if args.publish_validated:
        if args.no_deploy:
            parser.error("--publish-validated cannot be combined with --no-deploy")
        _publish_reviewed(args.publish_validated, active_headless)
        return
    should_open = not (args.no_open or args.fast_hourly or args.flights_only or active_headless)
    run_daily_refresh(
        open_app=should_open, skip_flights=args.skip_flights, deploy_web=not args.no_deploy,
        with_spot_media=args.with_spot_media, fast_hourly=args.fast_hourly,
        flights_only=args.flights_only, force_full=args.full, headless=active_headless,
    )


if __name__ == "__main__":
    main()
