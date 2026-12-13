"""4x daily scheduled flight (Sources 1+2) and 4-OTA hotel refresh pipeline with Firebase deploy."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
import importlib
import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any, Iterator

from analysis.value_ranker import merge_hotel_sources, write_outputs
from scrapers.config import DATA_DIR, PROJECT_ROOT, load_json, save_json, validate_window_date

logger = logging.getLogger(__name__)

HK_TZ = timezone(timedelta(hours=8))
SCHEDULE_HOURS_HKT: frozenset[int] = frozenset({6, 10, 14, 19})
SCHEDULE_DESC_ZH = "每日 06:00 / 10:00 / 14:00 / 19:00 自動更新"
MAX_FLIGHT_QUOTE_AGE_HOURS = 14.0
HOTEL_FILE_TO_MODULE: dict[str, str] = {
    "hotels_rakuten.json": "scrapers.hotels_scraper",
    "hotels_ikyu.json": "scrapers.ikyu_scraper",
    "hotels_jtb.json": "scrapers.jtb_scraper",
    "hotels_jalan.json": "scrapers.jalan_hotel_scraper",
}
MIN_HEALTHY_BY_FILE: dict[str, int] = {
    "hotels_rakuten.json": 30,
    "hotels_ikyu.json": 50,
    "hotels_jtb.json": 25,
    "hotels_jalan.json": 12,
}
HOTEL_SCRAPER_MODULES: tuple[str, ...] = tuple(HOTEL_FILE_TO_MODULE.values())
LOG_FILE_PATH = DATA_DIR / "scheduled_refresh.log"
MODULE_LOGS_DIR = DATA_DIR / "logs"
LOCK_FILE_PATH = DATA_DIR / ".daily_refresh.lock"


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


def _try_lock_fd(fd: int) -> bool:
    try:
        if sys.platform == "win32":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock_fd(fd: int) -> None:
    try:
        if sys.platform == "win32":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError as exc:
        logger.debug("Could not unlock refresh lock fd: %s", exc)


@contextmanager
def _refresh_lock() -> Iterator[bool]:
    LOCK_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fp = LOCK_FILE_PATH.open("a+", encoding="utf-8")
    if not _try_lock_fd(fp.fileno()):
        fp.close()
        logger.warning("Another daily_refresh instance holds %s; skipping overlapping run.", LOCK_FILE_PATH.name)
        yield False
        return
    try:
        fp.seek(0)
        fp.truncate()
        fp.write(f"{os.getpid()}\n{datetime.now(timezone.utc).isoformat()}\n")
        fp.flush()
        yield True
    finally:
        _unlock_fd(fp.fileno())
        fp.close()


def _run_subproc(cmd: list[str], headless: bool, log_tag: str = "subproc") -> int:
    kwargs: dict[str, Any] = {"cwd": str(PROJECT_ROOT), "check": False}
    if headless and sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        kwargs["stdin"] = subprocess.DEVNULL
    if headless:
        MODULE_LOGS_DIR.mkdir(parents=True, exist_ok=True)
        mod_log = MODULE_LOGS_DIR / f"{log_tag}.log"
        with mod_log.open("a", encoding="utf-8") as log_fp:
            log_fp.write(f"\n--- {datetime.now(timezone.utc).isoformat()} CMD={' '.join(cmd)} ---\n")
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
    return dt is not None and (now_utc - dt) <= timedelta(hours=max_hours)


def _run_module(mod: str, extra_args: tuple[str, ...] = (), headless: bool = False) -> int:
    """Run a Python module in PROJECT_ROOT with isolated per-module log file and return its exit code."""
    logger.info("Starting %s %s ...", mod, " ".join(extra_args))
    rc = _run_subproc([resolve_python_cli(), "-m", mod, *extra_args], headless=headless, log_tag=mod.rsplit(".", 1)[-1])
    logger.info("Finished %s (exit=%d)", mod, rc)
    return rc


def _is_target_flight(deal: dict[str, Any], today_s: str) -> bool:
    dep, ret = str(deal.get("outbound_date", "")), str(deal.get("return_date", ""))
    return dep >= today_s and validate_window_date(dep) and validate_window_date(ret)


def _is_target_hotel(deal: dict[str, Any], today_s: str) -> bool:
    ci, co = str(deal.get("checkin", "")), str(deal.get("checkout", ""))
    return ci >= today_s and validate_window_date(ci) and validate_window_date(co)


def _is_xmas_hotel_quote(deal: dict[str, Any]) -> bool:
    ci, co = str(deal.get("checkin", "")), str(deal.get("checkout", ""))
    return bool(ci and co and ci <= "2027-01-05" and co >= "2026-12-20")


def _has_required_flight_meta(deal: dict[str, Any]) -> bool:
    return bool(deal.get("return_arrival_date")) and isinstance(deal.get("school_safe_arrival"), bool)


def _flight_route_key(deal: dict[str, Any]) -> tuple[str, str, str, str, str]:
    return (
        str(deal.get("trip_type", "")), str(deal.get("outbound_dest", "")),
        str(deal.get("return_origin", "")), str(deal.get("outbound_date", "")), str(deal.get("return_date", "")),
    )


def _is_flight_source_ok(sources_status: Any) -> bool:
    if not isinstance(sources_status, dict):
        return False
    for key in ("google_flights_hk", "kayak_hk"):
        info = sources_status.get(key)
        if isinstance(info, dict) and str(info.get("status") or "") == "OK":
            return True
    return False


def _merge_future_flights(prev_data: dict[str, Any], cur_path: Path, today_s: str) -> int:
    """Replace queried routes with fresh deals while purging schema-incomplete or >14h stale quotes."""
    now_utc = datetime.now(timezone.utc)
    cur_data = load_json(cur_path) if cur_path.exists() else {}
    fresh = [d for d in cur_data.get("deals", []) if _is_target_flight(d, today_s) and _has_required_flight_meta(d)]
    prev_ts = prev_data.get("scrape_timestamp")
    prev_valid = [
        d for d in prev_data.get("deals", [])
        if _is_target_flight(d, today_s) and _has_required_flight_meta(d)
        and _is_within_hours(d.get("scraped_at") or prev_ts, now_utc, MAX_FLIGHT_QUOTE_AGE_HOURS)
    ]
    min_healthy_flts = max(200, int(len(prev_valid) * 0.45))
    if (_is_flight_source_ok(cur_data.get("sources_status")) and len(fresh) >= min_healthy_flts) or not prev_valid:
        merged = fresh if fresh else prev_valid
    else:
        replaced = {_flight_route_key(d) for d in fresh}
        for q_route in cur_data.get("queried_routes", []):
            if isinstance(q_route, list | tuple) and len(q_route) == 5:
                replaced.add(tuple(str(part) for part in q_route))
        kept = [d for d in prev_valid if _flight_route_key(d) not in replaced]
        merged = sorted(
            [*fresh, *kept],
            key=lambda d: (-float(d.get("deep_value_score") or 0.0), int(d.get("true_total_4pax_hkd") or 0)),
        )
    base = cur_data if fresh else prev_data
    ts = cur_data.get("scrape_timestamp") if fresh else (prev_ts if merged else now_utc.isoformat())
    save_json({**base, "scrape_timestamp": ts or now_utc.isoformat(), "deals_count": len(merged), "deals": merged}, cur_path)
    return len(merged)


def _hotel_stay_key(deal: dict[str, Any]) -> tuple[str, str, str, str]:
    return (
        str(deal.get("primary_source") or ""),
        str(deal.get("hotel_name") or "").strip(),
        str(deal.get("checkin") or ""),
        str(deal.get("checkout") or ""),
    )


def _has_blocked_status(sources_status: Any) -> bool:
    if not isinstance(sources_status, dict):
        return False
    for val in sources_status.values():
        s = str(val.get("status") if isinstance(val, dict) else val or "").upper()
        if any(tok in s for tok in ("BLOCKED", "PARTIAL", "ERROR", "FAILED", "DISABLED")):
            return True
    return False


def _preserve_source_file(prev_data: dict[str, Any], cur_path: Path, today_s: str, exit_code: int = 0) -> int:
    """Use fresh OTA deals on healthy scrapes; preserve valid future deals (incl. Xmas) on WAF/error."""
    cur_data = load_json(cur_path) if cur_path.exists() else {}
    fresh = [d for d in cur_data.get("deals", []) if _is_target_hotel(d, today_s)]
    prev = [d for d in prev_data.get("deals", []) if _is_target_hotel(d, today_s)]
    min_deals = MIN_HEALTHY_BY_FILE.get(cur_path.name, 15)
    cur_status = cur_data.get("sources_status") or {}
    blocked_or_err = exit_code != 0 or _has_blocked_status(cur_status)
    healthy_scrape = (not blocked_or_err) and len(fresh) >= min_deals
    if healthy_scrape or not prev:
        merged = fresh
        out_status = cur_status
    else:
        seen_stays = {_hotel_stay_key(d) for d in fresh}
        kept = [d for d in prev if _hotel_stay_key(d) not in seen_stays]
        merged = sorted([*fresh, *kept], key=lambda d: float(d.get("deep_value_score") or 0.0), reverse=True)
        out_status = {
            k: (f"{v}_KEPT_CACHE" if isinstance(v, str) and not v.endswith("_KEPT_CACHE") else v)
            for k, v in (cur_status or prev_data.get("sources_status") or {}).items()
        }
        if exit_code != 0 and not _has_blocked_status(out_status):
            out_status = {k: f"EXIT_{exit_code}_KEPT_CACHE" for k in (out_status or {cur_path.stem: ""})}
    if not merged:
        return 0
    base = cur_data if fresh else prev_data
    ts = cur_data.get("scrape_timestamp") if healthy_scrape else (prev_data.get("scrape_timestamp") or cur_data.get("scrape_timestamp"))
    save_json({**base, "sources_status": out_status, "scrape_timestamp": ts or datetime.now(timezone.utc).isoformat(), "total_deals": len(merged), "deals": merged}, cur_path)
    return len(merged)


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
    _run_module("scrapers.hotel_source_links", (), headless)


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


def _deploy_firebase_hosting(headless: bool = False) -> bool:
    """Deploy public/ (index.html, ski-map.html, kml, sw.js) non-interactively to Firebase Hosting."""
    if not (PROJECT_ROOT / "firebase.json").exists() or not (PROJECT_ROOT / ".firebaserc").exists():
        return False
    fb_bin, npx_bin = shutil.which("firebase"), shutil.which("npx")
    flags = ["deploy", "--only", "hosting:japan-family-deals-hk", "--project", "ai-agent-platform-hk", "--non-interactive"]
    cmd = [fb_bin, *flags] if fb_bin else ([npx_bin, "-y", "firebase-tools@latest", *flags] if npx_bin else [])
    if not cmd:
        logger.warning("Firebase CLI / npx not found; skipping Hosting deploy.")
        return False
    logger.info("Deploying updated public/ bundle to Firebase Hosting (japan-family-deals-hk)...")
    rc = _run_subproc(cmd, headless=headless, log_tag="firebase_deploy")
    logger.info("Firebase Hosting deploy finished (exit=%d)", rc)
    return rc == 0


def run_daily_refresh(
    open_app: bool = False, skip_flights: bool = False, deploy_web: bool = True,
    with_spot_media: bool = False, fast_hourly: bool = False, flights_only: bool = False,
    force_full: bool = False, headless: bool = False,
) -> dict[str, int]:
    """Execute 4x daily flight (Sources 1+2) + 4-OTA hotel refresh, HTML build, and Firebase deploy."""
    active_headless = _is_headless(headless)
    with _refresh_lock() as acquired:
        if not acquired:
            return {"flights": 0, "hotels": 0, "raw_quotes": 0, "packages": 0}
        today_s = date.today().isoformat()
        flt_path = DATA_DIR / "flights_deals.json"
        prev_flt = load_json(flt_path) if flt_path.exists() else {}
        run_hotels = _should_refresh_hotels(fast_hourly=fast_hourly, flights_only=flights_only, force_full=force_full)
        prev_sources = {n: load_json(DATA_DIR / n) if (DATA_DIR / n).exists() else {} for n in HOTEL_FILE_TO_MODULE} if run_hotels else {}

        modules = ([] if skip_flights else ["scrapers.flights_scraper"]) + (list(HOTEL_SCRAPER_MODULES) if run_hotels else [])
        exit_codes: dict[str, int] = {}
        if modules:
            with ThreadPoolExecutor(max_workers=len(modules)) as pool:
                futs = {mod: pool.submit(_run_module, mod, (), active_headless) for mod in modules}
                exit_codes = {mod: fut.result() for mod, fut in futs.items()}

        flt_cnt = _merge_future_flights(prev_flt, flt_path, today_s) if not skip_flights else len(prev_flt.get("deals", []))
        if run_hotels:
            for name, prev_data in prev_sources.items():
                mod_rc = exit_codes.get(HOTEL_FILE_TO_MODULE[name], 1)
                _preserve_source_file(prev_data, DATA_DIR / name, today_s, exit_code=mod_rc)
            _enrich_hotel_links(active_headless)
            _run_module("scrapers.photo_scraper", ("--mode", "incremental"), active_headless)
        if with_spot_media or not (DATA_DIR / "verified_spot_media.json").is_file():
            _run_module("scrapers.spot_media_scraper", (), active_headless)
        htl_cnt = int(merge_hotel_sources(DATA_DIR)["total_deals"])

        matched_path, html_path = write_outputs()
        summary = load_json(matched_path)["summary"]
        uniq_htl_cnt, pkg_cnt = int(summary["hotels_count"]), int(summary["total_packages"])
        logger.info("Refresh complete (hotels=%s): %d flights, %d hotels, %d packages -> %s", run_hotels, flt_cnt, uniq_htl_cnt, pkg_cnt, html_path)
        deployed = _deploy_firebase_hosting(active_headless) if deploy_web else False
        if open_app and not active_headless and sys.platform == "win32":
            os.startfile("https://japan-family-deals-hk.web.app" if deployed else str(PROJECT_ROOT / "Japan_Deals_App.html"))
        return {"flights": flt_cnt, "hotels": uniq_htl_cnt, "raw_quotes": htl_cnt, "packages": pkg_cnt}


def main() -> None:
    """CLI entry point for 4x daily scheduled multi-source flight and hotel refresh."""
    parser = argparse.ArgumentParser(description="Refresh live HKG-Japan family deals and deploy WebApp.")
    parser.add_argument("--no-open", action="store_true", help="Do not launch browser after refresh.")
    parser.add_argument("--skip-flights", action="store_true", help="Keep already-refreshed flights JSON.")
    parser.add_argument("--no-deploy", action="store_true", help="Skip Firebase Hosting deployment.")
    parser.add_argument("--with-spot-media", action="store_true", help="Re-scrape verified_spot_media.json.")
    parser.add_argument("--fast-hourly", action="store_true", help="Schedule-gated refresh at 06/10/14/19 HKT.")
    parser.add_argument("--flights-only", action="store_true", help="Refresh live flights, packages, and standalone HTML only.")
    parser.add_argument("--full", action="store_true", help="Force full 4-OTA hotel + flight refresh immediately.")
    parser.add_argument("--headless", action="store_true", help="Run silently without console windows.")
    args = parser.parse_args()
    active_headless = _is_headless(args.headless)
    if active_headless:
        LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=str(LOG_FILE_PATH), encoding="utf-8", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    else:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    should_open = not (args.no_open or args.fast_hourly or args.flights_only or active_headless)
    run_daily_refresh(
        open_app=should_open, skip_flights=args.skip_flights, deploy_web=not args.no_deploy,
        with_spot_media=args.with_spot_media, fast_hourly=args.fast_hourly,
        flights_only=args.flights_only, force_full=args.full, headless=active_headless,
    )


if __name__ == "__main__":
    main()
