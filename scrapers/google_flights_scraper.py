"""Live Google Flights HK (zh-HK, HKD, 2A+2C) scraper across 11 Japan hubs and all 4 Taiwan carriers."""
from __future__ import annotations
import argparse
import base64
import asyncio
from datetime import date, datetime, timedelta, timezone
import json
import logging
import math
import os
import shutil
from pathlib import Path
import sys
from typing import Any
from urllib.parse import parse_qs, urlparse
from playwright.async_api import Error as PlaywrightError, Page, Response, TimeoutError as PlaywrightTimeout, async_playwright

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from scrapers import config as cfg, flight_meta as fm
from scrapers.flight_quote_rules import HK_TZ
from scrapers.taiwan_split_flights import KHH_HUBS, TW_GWS, TW_MAIN_HUBS, _build_taiwan_splits, _ow_rank, _ticket

logger = logging.getLogger(__name__)

def resolve_chrome_exe() -> str | None:
    candidates = (
        os.environ.get("PLAYWRIGHT_CHROMIUM_PATH", ""), r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Users\User\AppData\Local\ms-playwright\chromium-1255\chrome-win64\chrome.exe",
        r"C:\Users\User\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe",
    )
    return next((c for c in candidates if c and Path(c).exists()), None) or shutil.which("chromium") or shutil.which("google-chrome")

def _fmt_hm(tm: Any) -> str:
    return f"{int(tm[0] or 0):02d}:{int(tm[1] or 0) if len(tm) >= 2 else 0:02d}" if isinstance(tm, list) and tm else "00:00"

def _fmt_ymd(dt_arr: Any, fallback: str = "") -> str:
    return f"{dt_arr[0]:04d}-{dt_arr[1]:02d}-{dt_arr[2]:02d}" if (isinstance(dt_arr, list) and len(dt_arr) >= 3 and all(isinstance(x, int) for x in dt_arr[:3])) else fallback

def _iter_itinerary_nodes(node: Any) -> list[list[Any]]:
    found, stack = [], [node]
    while stack:
        cur = stack.pop()
        if not isinstance(cur, list) or not cur:
            continue
        is_itin = (
            len(cur) >= 2 and isinstance(cur[0], list) and len(cur[0]) >= 10
            and isinstance(cur[0][2], list) and cur[0][2] and isinstance(cur[0][2][0], list)
            and len(cur[0][2][0]) >= 23 and isinstance(cur[1], list) and cur[1]
            and isinstance(cur[1][0], list) and len(cur[1][0]) >= 2 and isinstance(cur[1][0][1], int | float)
        )
        if is_itin:
            found.append(cur)
        else:
            stack.extend(x for x in cur if isinstance(x, list))
    return found

def _extract_trees(html: str, rpc_texts: list[str]) -> list[list[Any]]:
    nodes, decoder, pos = [], json.JSONDecoder(), 0
    while (idx := html.find("AF_initDataCallback(", pos)) >= 0:
        d_idx, pos = html.find("data:", idx), idx + 20
        if 0 < d_idx <= idx + 650:
            try:
                arr, _ = decoder.raw_decode(html, d_idx + 5)
                nodes.extend(_iter_itinerary_nodes(arr))
            except ValueError:
                continue
    for body in rpc_texts:
        for line in body.splitlines():
            s_line = line.strip()
            if not s_line.startswith("[["):
                continue
            try:
                outer = json.loads(s_line)
            except ValueError:
                continue
            if not isinstance(outer, list):
                continue
            for chunk in outer:
                inner = chunk[2] if (isinstance(chunk, list) and len(chunk) > 2) else None
                if isinstance(inner, str) and inner:
                    try:
                        nodes.extend(_iter_itinerary_nodes(json.loads(inner)))
                    except ValueError:
                        continue
    return nodes

def _parse_gf_itinerary(item: list[Any], fallback_date: str) -> tuple[dict[str, Any], int] | None:
    flt, price = item[0], item[1][0][1]
    if isinstance(price, bool) or not isinstance(price, (int, float)) or not math.isfinite(price):
        return None
    price_raw = round(price)
    if price_raw <= 0:
        return None
    segs: list[dict[str, Any]] = []
    for sr in flt[2]:
        if not isinstance(sr, list) or len(sr) < 23 or not isinstance(sr[22], list):
            return None
        c_info, dep_d = sr[22], _fmt_ymd(sr[20])
        if len(c_info) < 2 or not dep_d or not _fmt_ymd(sr[21]) or not sr[8] or not sr[10]:
            return None
        mkt_label = fm.clean_text(c_info[0]) or fm.clean_text(c_info[3] if len(c_info) > 3 else "")
        op_raw = fm.clean_text(sr[2]) if len(sr) > 2 and sr[2] else ""
        segs.append(fm.inspect_segment_fields({"mkt": mkt_label, "flt": fm.clean_text(c_info[1]), "op": op_raw, "origin": fm.clean_text(sr[3]), "dest": fm.clean_text(sr[6]), "dep_date": dep_d, "dep_time": _fmt_hm(sr[8]), "arr_date": _fmt_ymd(sr[21], dep_d), "arr_time": _fmt_hm(sr[10])}))
    try:
        leg_base = fm.assemble_timed_leg(segs, fallback_date)
    except ValueError:
        return None
    if not fm.is_leg_routing_allowed(leg_base):
        return None
    bag_inc, addon, bag_status = fm.quote_leg_baggage(leg_base, "UNKNOWN")
    return fm.finalize_leg(leg_base, bag_inc, addon, "Google Flights", bag_status), price_raw

async def _is_gf_captcha(page: Page) -> bool:
    if "/sorry/" in page.url.lower():
        return True
    try:
        return (await page.locator("#captcha-form").count()) > 0
    except PlaywrightError:
        return False

def _has_family_hkd_search(url: str, expected_empty_for: str = "") -> bool:
    parts = urlparse(url)
    if parts.hostname != "www.google.com" or not parts.path.startswith("/travel/flights"):
        return False
    params = parse_qs(parts.query)
    if params.get("curr") != ["HKD"] or len(params.get("tfs", [])) != 1:
        return False
    data = params["tfs"][0]
    if expected_empty_for and parse_qs(urlparse(expected_empty_for).query).get("tfs") != [data]:
        return False
    try:
        state = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
    except ValueError:
        return False
    return b"@\x01@\x01@\x02@\x02" in state


async def _query_gf_page(page: Page, url: str, expected_date: str, expand_more: bool = False) -> tuple[list[tuple[dict[str, Any], int]], str]:
    rpc_texts: list[str] = []
    rpc_blocked = False

    async def on_resp(resp: Response) -> None:
        nonlocal rpc_blocked
        if "GetShoppingResults" in resp.url and resp.status in (403, 429):
            rpc_blocked = True
        if "GetShoppingResults" in resp.url and resp.status == 200:
            try:
                rpc_texts.append(await resp.text())
            except PlaywrightError as exc:
                logger.debug("Ignored RPC body error: %s", exc)

    page.on("response", on_resp)
    try:
        navigation = await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        if await _is_gf_captcha(page):
            return [], "BLOCKED_CAPTCHA"
        if navigation and navigation.status in (403, 429):
            return [], "BLOCKED_ACCESS"
        nodes: list[list[Any]] = []
        for tick in range(14):
            await page.wait_for_timeout(360)
            if await _is_gf_captcha(page):
                return [], "BLOCKED_CAPTCHA"
            if rpc_blocked:
                return [], "BLOCKED_ACCESS"
            if any(len(t) > 45000 for t in rpc_texts) or (tick >= 6 and rpc_texts):
                await page.wait_for_timeout(320)
                break
            if tick >= 5 and not rpc_texts:
                b_txt = await page.evaluate("() => (document.body && document.body.innerText) ? document.body.innerText.slice(0, 600) : ''")
                if "unusual traffic" in b_txt.lower() or "異常流量" in b_txt:
                    return [], "BLOCKED_CAPTCHA"
                if "找不到任何結果" in b_txt or "沒有符合的航班" in b_txt:
                    return [], "EMPTY" if _has_family_hkd_search(page.url, expected_empty_for=url) else "ERROR"
        html_end = await page.evaluate("() => document.documentElement ? document.documentElement.outerHTML : ''")
        nodes = _extract_trees(html_end, rpc_texts)
        if expand_more:
            for sel in ('button[aria-label*="更多航班"]', "li.zISZ5c"):
                if await page.locator(sel).count() > 0:
                    try:
                        await page.locator(sel).first.click(timeout=1200)
                        await page.wait_for_timeout(750)
                        html_exp = await page.evaluate("() => document.documentElement ? document.documentElement.outerHTML : ''")
                        nodes = _extract_trees(html_exp, rpc_texts)
                        break
                    except PlaywrightError as exc:
                        logger.debug("Expand skipped (%s): %s", sel, exc)
        parsed: dict[tuple[str, str, str], tuple[dict[str, Any], int]] = {}
        for node in nodes:
            try:
                item = _parse_gf_itinerary(node, expected_date)
            except (IndexError, TypeError, ValueError, OverflowError) as exc:
                logger.debug("Ignored malformed GF itinerary: %s", exc)
                continue
            if item is not None:
                sig = (item[0]["flight_numbers"], item[0]["dep_date"], item[0]["arr_date"])
                if sig not in parsed or item[1] < parsed[sig][1]:
                    parsed[sig] = item
        if await _is_gf_captcha(page):
            return [], "BLOCKED_CAPTCHA"
        if rpc_blocked:
            return [], "BLOCKED_ACCESS"
        if not _has_family_hkd_search(page.url):
            return [], "ERROR"
        return list(parsed.values()), ("OK" if parsed else "ERROR" if rpc_texts or nodes else "TIMEOUT")
    except PlaywrightTimeout:
        return [], "TIMEOUT"
    except PlaywrightError as exc:
        logger.warning("GF nav failed (%s): %s", url[:90], exc)
        return [], "ERROR"
    finally:
        page.remove_listener("response", on_resp)

def _to_ow_entry(leg: dict[str, Any], base_hkd: int, travel_date: str) -> dict[str, Any]:
    addon = int(leg["baggage_addon_hkd"])
    dated_search = fm.build_google_flights_url(leg["dest"], "", travel_date, origin=leg["origin"])
    return {"date": travel_date, "leg": leg, "stops": leg["stops"], "total_4pax_base_hkd": base_hkd, "baggage_included": bool(leg["baggage_included"]), "addon_hkd": addon, "true_4pax_hkd": base_hkd + addon, "provider": leg["ota_provider"], "booking_url": dated_search, "source_label": "Google Flights HK"}

def _best_per_carrier(legs: list[dict[str, Any]], per_c: int = 2) -> list[dict[str, Any]]:
    counts, out = {}, []
    for item in sorted(legs, key=_ow_rank):
        c = item["leg"]["primary_code"]
        if counts.get(c, 0) < per_c:
            counts[c] = counts.get(c, 0) + 1
            out.append(item)
    return out

def _build_ow_pairs(ow_out: list[dict[str, Any]], ow_ret: list[dict[str, Any]], ctx_info: dict[str, str]) -> list[dict[str, Any]]:
    hub, dep, ret, period_tag, scraped_at = ctx_info["hub"], ctx_info["dep"], ctx_info["ret"], ctx_info["tag"], ctx_info["ts"]
    nights = fm.validate_trip_dates(dep, ret)
    safe_cut = "2027-01-03" if "2027-01-01" <= ret <= "2027-01-05" else ret
    outbound = [o for o in ow_out if o["leg"]["origin"] == cfg.ORIGIN and o["leg"]["dest"] == hub and o["leg"]["dep_date"] == dep]
    returns = [r for r in ow_ret if r["leg"]["origin"] == hub and r["leg"]["dest"] == cfg.ORIGIN and r["leg"]["dep_date"] == ret and r["leg"]["arr_date"] <= safe_cut]
    deals = []
    for o in _best_per_carrier(outbound):
        same = [r for r in returns if r["leg"]["primary_code"] == o["leg"]["primary_code"]]
        for r in sorted(same or returns, key=lambda r: (*_ow_rank(r), r["stops"]))[:1]:
            o_leg, r_leg = o["leg"], r["leg"]
            bag_inc = bool(o["baggage_included"] and r["baggage_included"])
            addon = o["addon_hkd"] + r["addon_hkd"]
            deals.append(fm.build_deal_record(o_leg, r_leg, {
                "trip_type": "split_mixed_airline", "dep_date": dep, "ret_date": ret, "nights": nights,
                "period_tag": period_tag, "base_4pax": o["total_4pax_base_hkd"] + r["total_4pax_base_hkd"],
                "bag_inc": bag_inc, "addon": addon, "bag_detail": f"Separate one-way fares. Baggage add-on estimate HKD {addon}.",
                "ota_provider": "Google Flights", "source_name": "Google Flights HK (separate one-way quotes)",
                "booking_type": "separate_tickets", "booking_tickets": [_ticket(o), _ticket(r)], "price_verified": "gf_ow_exact_sum",
                "booking_url": o["booking_url"], "out_url": o["booking_url"], "ret_url": r["booking_url"], "scraped_at": scraped_at,
            }))
    return deals


def _enqueue_tw_split_tasks(q: asyncio.Queue[tuple[str, str, str, str, str, Any]], windows: list[tuple[str, str, str]], seen_ow: set[tuple[str, str, str, str]], today_s: str) -> None:
    tw1_dts = sorted({d for dep, _, _ in windows for d in ((date.fromisoformat(dep) - timedelta(days=1)).isoformat(), dep) if d > today_s and cfg.validate_window_date(d)})
    tw2_dts = sorted({d for dep, _, _ in windows for d in (dep, (date.fromisoformat(dep) + timedelta(days=1)).isoformat()) if d > today_s and cfg.validate_window_date(d)})
    r1_dts = sorted({d for _, ret, tag in windows for d in (*(([(date.fromisoformat(ret) - timedelta(days=1)).isoformat()] if tag.startswith("xmas_") else [])), ret) if d > today_s and cfg.validate_window_date(d)})
    r2_dts = sorted({d for _, ret, tag in windows for d in (*(([(date.fromisoformat(ret) - timedelta(days=1)).isoformat()] if tag.startswith("xmas_") else [])), ret, *(([(date.fromisoformat(ret) + timedelta(days=1)).isoformat()] if (not tag.startswith("xmas_") or ret <= "2027-01-02") else []))) if d > today_s and cfg.validate_window_date(d)})
    for gw in TW_GWS:
        hubs = KHH_HUBS if gw == "KHH" else TW_MAIN_HUBS
        for dt in tw1_dts:
            q.put_nowait(("tw1", fm.build_gf_tfs_url(cfg.ORIGIN, gw, dt), dt, cfg.ORIGIN, gw, (gw, dt)))
        for dt in tw2_dts:
            for hub in hubs:
                if ("tw2", gw, hub, dt) not in seen_ow:
                    seen_ow.add(("tw2", gw, hub, dt))
                    q.put_nowait(("tw2", fm.build_gf_tfs_url(gw, hub, dt), dt, gw, hub, (gw, hub, dt)))
        for r_dt in r1_dts:
            for hub in hubs:
                if ("tw_ret1", gw, hub, r_dt) not in seen_ow:
                    seen_ow.add(("tw_ret1", gw, hub, r_dt))
                    q.put_nowait(("tw_ret1", fm.build_gf_tfs_url(hub, gw, r_dt), r_dt, hub, gw, (gw, hub, r_dt)))
        for r_dt in r2_dts:
            q.put_nowait(("tw_ret2", fm.build_gf_tfs_url(gw, cfg.ORIGIN, r_dt), r_dt, gw, cfg.ORIGIN, (gw, r_dt)))

def _enqueue_gf_tasks(windows: list[tuple[str, str, str]], include_tw: bool, today_s: str | None = None) -> asyncio.Queue[tuple[str, str, str, str, str, Any]]:
    q: asyncio.Queue[tuple[str, str, str, str, str, Any]] = asyncio.Queue()
    seen_ow: set[tuple[str, str, str, str]] = set()
    for dep, ret, _ in windows:
        for hub in fm.ALL_HUBS:
            if ("ret", hub, ret, "gen") not in seen_ow:
                seen_ow.add(("ret", hub, ret, "gen"))
                q.put_nowait(("ow_ret", fm.build_gf_tfs_url(hub, cfg.ORIGIN, ret), ret, hub, cfg.ORIGIN, (hub, ret)))
            if ("out", hub, dep, "gen") not in seen_ow:
                seen_ow.add(("out", hub, dep, "gen"))
                q.put_nowait(("ow_out", fm.build_gf_tfs_url(cfg.ORIGIN, hub, dep), dep, cfg.ORIGIN, hub, (hub, dep)))
    if include_tw:
        _enqueue_tw_split_tasks(q, windows, seen_ow, today_s or datetime.now(HK_TZ).date().isoformat())
    return q

def _coverage_row(kind: str, origin: str, destination: str, dt: str, arg: tuple[str, ...], state: str) -> dict[str, Any]:
    return {"kind": kind, "origin": origin, "destination": destination, "date": dt, "key": list(arg), "state": state}


async def _run_gf_worker(wid: int, page: Page, q_queue: asyncio.Queue[tuple[str, str, str, str, str, Any]], store: dict[str, Any]) -> None:
    if wid > 0:
        await asyncio.sleep(wid * 3.2)
    while not q_queue.empty() and not store["blocked"]:
        kind, url, exp_d, exp_o, exp_dst, arg = await q_queue.get()
        for attempt in range(2):
            try:
                items, st = await asyncio.wait_for(_query_gf_page(page, url, exp_d), timeout=26.0)
            except TimeoutError:
                logger.warning("GF query timed out after 26s: %s", url[:90])
                items, st = [], "TIMEOUT"
            if st != "TIMEOUT" or store["blocked"] or attempt:
                break
        items = [(lg, bp) for lg, bp in items if (lg["origin"], lg["dest"], lg["dep_date"]) == (exp_o, exp_dst, exp_d)]
        if st == "OK" and not items:
            st = "ERROR"
        store["coverage"].append(_coverage_row(kind, exp_o, exp_dst, exp_d, arg, st))
        if st in {"BLOCKED_CAPTCHA", "BLOCKED_ACCESS"}:
            store["blocked"] = st
            return
        if st == "OK":
            ents = [_to_ow_entry(lg, bp, exp_d) for lg, bp in items]
            if ents:
                by_sig = {(x["leg"]["flight_numbers"], x["leg"]["dep_date"]): x for x in store[kind].get(arg, [])}
                for e in ents:
                    sg = (e["leg"]["flight_numbers"], e["leg"]["dep_date"])
                    if sg not in by_sig or e["true_4pax_hkd"] < by_sig[sg]["true_4pax_hkd"]:
                        by_sig[sg] = e
                store[kind][arg] = list(by_sig.values())
        await asyncio.sleep(0.45)

async def scrape_google_flights_bundle(
    xmas_dates: tuple[tuple[str, str, str], ...], offpeak_dates: tuple[tuple[str, str, str], ...], scraped_at: str, mode: str = "full",
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], list[dict[str, Any]]], dict[tuple[str, str], list[dict[str, Any]]], dict[str, Any]]:
    windows = [*(xmas_dates if mode != "offpeak" else ()), *(offpeak_dates if mode != "xmas" else ())]
    anchor = datetime.fromisoformat(scraped_at).astimezone(HK_TZ).date().isoformat()
    q_queue = _enqueue_gf_tasks(windows, include_tw=True, today_s=anchor)
    tasks = [q_queue.get_nowait() for _ in range(q_queue.qsize())]
    expected_keys = [[kind, list(arg)] for kind, _, _, _, _, arg in tasks]
    for task in tasks:
        q_queue.put_nowait(task)
    pw, exe = await async_playwright().start(), resolve_chrome_exe()
    browser = await pw.chromium.launch(headless=True, **({"executable_path": exe} if exe else {}))
    ctx = await browser.new_context(locale="zh-HK", timezone_id="Asia/Hong_Kong", viewport={"width": 1366, "height": 900})
    store: dict[str, Any] = {"blocked": False, "coverage": [], "ow_out": {}, "ow_ret": {}, "tw1": {}, "tw2": {}, "tw_ret1": {}, "tw_ret2": {}}
    pages = [await ctx.new_page() for _ in range(2)]
    try:
        await asyncio.gather(*(_run_gf_worker(idx, p, q_queue, store) for idx, p in enumerate(pages)))
    finally:
        await ctx.close()
        await browser.close()
        await pw.stop()
    deals = [d for dep, ret, tag in windows for hub in fm.ALL_HUBS for d in _build_ow_pairs(store["ow_out"].get((hub, dep), []), store["ow_ret"].get((hub, ret), []), {"hub": hub, "dep": dep, "ret": ret, "tag": tag, "ts": scraped_at})]
    deals.extend(_build_taiwan_splits(store, windows, scraped_at))
    while not q_queue.empty():
        kind, _, dt, origin, dest, arg = q_queue.get_nowait()
        store["coverage"].append(_coverage_row(kind, origin, dest, dt, arg, "NOT_ATTEMPTED"))
    coverage = store["coverage"]
    verified = sum(row["state"] in {"OK", "EMPTY"} for row in coverage)
    state = (store["blocked"] if store["blocked"]
             else "OK" if verified == len(expected_keys) else "PARTIAL" if verified else "ERROR")
    st_obj = {"status": state, "coverage": coverage, "verified_queries": verified, "total_queries": len(coverage), "expected_queries": len(expected_keys), "expected_keys": expected_keys,
              "detail": f"Google Flights HK: verified {verified}/{len(coverage)} exact queries ({len(deals)} two-ticket or Taiwan split quotes)."}
    return deals, store["ow_out"], store["ow_ret"], st_obj

def main() -> None:
    ap = argparse.ArgumentParser(description="Live Google Flights HK 2A+2C scraper.")
    ap.add_argument("--mode", choices=("full", "xmas", "offpeak"), default="full")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    now = datetime.now(timezone.utc)
    today_s, ts = now.astimezone(HK_TZ).date().isoformat(), now.replace(microsecond=0).isoformat()
    deals, _, _, st = asyncio.run(scrape_google_flights_bundle(tuple(w for w in fm.RAW_XMAS_DATES if w[0] > today_s), tuple(w for w in fm.RAW_OFFPEAK_DATES if w[0] > today_s), ts, mode=ap.parse_args().mode))
    logger.info("Google Flights HK scraped %d deals (%s)", len(deals), st)

if __name__ == "__main__":
    main()
