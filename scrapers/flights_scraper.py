"""Live Wave 11 family flight scraper: Source 1 (Google Flights HK) + Source 2 (Kayak HK Official/Tier-1)."""
from __future__ import annotations
import argparse
import asyncio
from datetime import date, datetime, timezone
import logging
from pathlib import Path
import re
import sys
from typing import Any
from playwright.async_api import Error as PlaywrightError, Page, Response, async_playwright

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from scrapers import config as cfg, flight_meta as fm, google_flights_scraper as gfs

logger = logging.getLogger(__name__)
WINDOW_START, WINDOW_END, ORIGIN, PARTY = cfg.WINDOW_START, cfg.WINDOW_END, cfg.ORIGIN, dict(cfg.PARTY)
OUTPUT_PATH, _TODAY_ISO = cfg.DATA_DIR / "flights_deals.json", date.today().isoformat()
XMAS_DATES = tuple(w for w in fm.RAW_XMAS_DATES if w[0] > _TODAY_ISO)
OFFPEAK_DATES = tuple(w for w in fm.RAW_OFFPEAK_DATES if w[0] > _TODAY_ISO)
XMAS_PERIOD_TAGS, OFFPEAK_PERIOD_TAGS = {t for _, _, t in XMAS_DATES}, tuple(t for _, _, t in OFFPEAK_DATES)
ALL_PERIOD_TAGS = (*(t for _, _, t in XMAS_DATES), *OFFPEAK_PERIOD_TAGS)
CAPTCHA_KEYWORDS = (
    "verify you are human", "are you a person or a robot", "captcha", "cf-challenge", "perimeterx",
    "security check", "px-captcha", "人機驗證", "安全驗證", "安全檢查", "機器人", "請確認您",
)


def _build_rt_queries() -> list[tuple[str, str, str, str, str]]:
    queries: list[tuple[str, str, str, str, str]] = []
    for dep, ret, tag in XMAS_DATES:
        ns_hubs = fm.DIRECT_HUBS if tag == "xmas_23dec_03jan" else ("HND", "NRT", "NGO", "KIX", "KMQ", "FUK", "OKA")
        queries.extend((hub, dep, ret, tag, "stops=0") for hub in ns_hubs)
        queries.extend((hub, dep, ret, tag, "") for hub in fm.ALL_HUBS)
    queries.extend((hub, dep, ret, tag, "") for dep, ret, tag in OFFPEAK_DATES for hub in fm.ALL_HUBS)
    return queries


RT_QUERIES = _build_rt_queries()
OW_WINDOWS: list[tuple[str, str, str, list[str]]] = [
    *[(dep, ret, tag, list(fm.ALL_HUBS) if tag in ("xmas_23dec_03jan", "xmas_23dec_02jan") else list(fm.CORE_HUBS)) for dep, ret, tag in XMAS_DATES],
    *[(dep, ret, tag, ["HND", "NRT", "NGO", "KIX", "KMQ", "TOY", "FUK", "OKA", "CTS", "TAK"]) for dep, ret, tag in OFFPEAK_DATES],
]


async def _fetch_kayak_poll(page: Page, url: str) -> tuple[dict[str, Any] | None, str]:
    best_poll: dict[str, Any] | None = None

    async def on_response(resp: Response) -> None:
        nonlocal best_poll
        if "/i/api/search/dynamic/flights/poll" not in resp.url or resp.status != 200:
            return
        try:
            data = await resp.json()
        except (ValueError, PlaywrightError):
            return
        if isinstance(data, dict) and data.get("results") and (best_poll is None or len(data["results"]) >= len(best_poll.get("results", []))):
            best_poll = data

    page.on("response", on_response)
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=28000)
        for sec in range(12):
            await page.wait_for_timeout(850)
            low_b = (await page.inner_text("body")).lower()
            if any(kw in low_b for kw in CAPTCHA_KEYWORDS):
                return None, "BLOCKED_CAPTCHA"
            cnt = len(best_poll.get("results", [])) if best_poll else 0
            if best_poll and (best_poll.get("status") == "complete" or (sec >= 4 and cnt >= 25) or (sec >= 7 and cnt >= 8)):
                break
        low_b2 = (await page.inner_text("body")).lower()
        if any(kw in low_b2 for kw in CAPTCHA_KEYWORDS):
            return None, "BLOCKED_CAPTCHA"
        if best_poll:
            return best_poll, "OK"
    except PlaywrightError as exc:
        logger.warning("Kayak poll navigation failed on %s: %s", url, exc)
    finally:
        page.remove_listener("response", on_response)
    return None, "EMPTY_RESPONSE"


async def _new_session_page(browser: Any, clean_ua: str) -> tuple[Any, Page]:
    ctx = await browser.new_context(locale="zh-HK", timezone_id="Asia/Hong_Kong", viewport={"width": 1366, "height": 900}, user_agent=clean_ua)
    return ctx, await ctx.new_page()


async def _fetch_on_slot(path: str, fs_filter: str, slot: dict[str, Any], shared: dict[str, Any]) -> tuple[dict[str, Any] | None, str, str]:
    if path in slot["seen_paths"] or len(slot["seen_paths"]) >= 10:
        await slot["ctx"].close()
        slot["ctx"], slot["page"] = await _new_session_page(shared["browser"], shared["clean_ua"])
        slot["seen_paths"].clear()
    slot["seen_paths"].add(path)
    url = fm.build_kayak_url(path, fs_filter, domain="kayak")
    try:
        poll, status = await asyncio.wait_for(_fetch_kayak_poll(slot["page"], url), timeout=30.0)
    except TimeoutError:
        logger.warning("Kayak poll timed out after 30s on %s", path)
        poll, status = None, "EMPTY_RESPONSE"
    if status == "BLOCKED_CAPTCHA":
        logger.warning("Kayak HK in CAPTCHA cooldown on %s; falling back cleanly to Google Flights HK", path)
        shared.update({"kayak_status": "BLOCKED_CAPTCHA", "hard_blocked": True})
    elif poll is None:
        shared["empty_streak"] = int(shared.get("empty_streak", 0)) + 1
        if shared["empty_streak"] >= 3:
            logger.warning("Kayak HK returned 3 consecutive empty polls; falling back cleanly to Google Flights HK")
            shared.update({"kayak_status": "BLOCKED_CAPTCHA", "hard_blocked": True})
    else:
        shared["empty_streak"] = 0
    return poll, status, url


def _parse_rt_offers(payload: dict[str, Any], ctx_meta: dict[str, Any]) -> list[dict[str, Any]]:
    dep_date, ret_date = str(ctx_meta["dep_date"]), str(ctx_meta["ret_date"])
    nights, providers, best_by_key = fm.validate_trip_dates(dep_date, ret_date), payload.get("providers") or {}, {}
    for res in payload.get("results", []):
        if res.get("type") != "core" or len(res.get("legs", [])) != 2 or not res.get("bookingOptions"):
            continue
        out_base, ret_base = fm.extract_leg_meta(res["legs"][0], payload, dep_date), fm.extract_leg_meta(res["legs"][1], payload, ret_date)
        if out_base["dest"] not in fm.ALL_HUBS or ret_base["origin"] not in fm.ALL_HUBS:
            continue
        if not fm.is_leg_routing_allowed(out_base) or not fm.is_leg_routing_allowed(ret_base):
            continue
        if (trusted := fm.select_trusted_kayak_option(res, providers, "Kayak HK")) is None:
            continue
        bo, prov = trusted
        out_inc, out_add = fm.compute_leg_baggage(out_base, fm.extract_leg_bag_status(res, bo, 0))
        ret_inc, ret_add = fm.compute_leg_baggage(ret_base, fm.extract_leg_bag_status(res, bo, 1))
        out_leg, ret_leg = fm.finalize_leg(out_base, out_inc, out_add, prov), fm.finalize_leg(ret_base, ret_inc, ret_add, prov)
        bag_inc, addon, total_4pax = (out_inc and ret_inc), (out_add + ret_add), round(float(bo["fees"]["totalPrice"]["price"]))
        same_ap = out_leg["dest"] == ret_leg["origin"]
        trip_type = ("round_trip" if out_leg["airline_display"] == ret_leg["airline_display"] else "split_mixed_airline") if same_ap else "split_open_jaw"
        b_url = o_url = fm.build_clean_kayak_url(f"{ORIGIN}-{out_leg['dest']}/{dep_date}/{ret_date}", nonstop=(out_leg["stops"] == 0 and ret_leg["stops"] == 0)) if same_ap else fm.build_clean_kayak_url(f"{ORIGIN}-{out_leg['dest']}/{dep_date}", nonstop=(out_leg["stops"] == 0))
        r_url = b_url if same_ap else fm.build_clean_kayak_url(f"{ret_leg['origin']}-{ORIGIN}/{ret_date}", nonstop=(ret_leg["stops"] == 0))
        bag_det = "Checked baggage included per live fare/carrier policy (estimate add-on: HKD 0)." if bag_inc else f"Carry-on included; checked bag excluded on base fare (published 2x20kg family bag estimate: HKD {addon})."
        deal = fm.build_deal_record(out_leg, ret_leg, {
            "trip_type": trip_type, "dep_date": dep_date, "ret_date": ret_date, "nights": nights, "period_tag": ctx_meta["period_tag"],
            "base_4pax": total_4pax, "bag_inc": bag_inc, "bag_detail": bag_det, "addon": addon, "ota_provider": prov,
            "source_name": f"Kayak HK (live 4-pax quote via {prov})", "booking_url": b_url, "out_url": o_url, "ret_url": r_url, "scraped_at": ctx_meta["scraped_at"],
        })
        key = (trip_type, out_leg["dest"], ret_leg["origin"], out_leg["airline_display"], ret_leg["airline_display"], deal["transit_category"], deal["school_safe_arrival"])
        if key not in best_by_key or deal["true_total_4pax_hkd"] < best_by_key[key]["true_total_4pax_hkd"]:
            best_by_key[key] = deal
    return list(best_by_key.values())


def _parse_ow_offers(payload: dict[str, Any], travel_date: str) -> list[dict[str, Any]]:
    best_by_key, providers = {}, payload.get("providers") or {}
    for res in payload.get("results", []):
        if res.get("type") != "core" or len(res.get("legs", [])) != 1 or not res.get("bookingOptions"):
            continue
        leg_base = fm.extract_leg_meta(res["legs"][0], payload, travel_date)
        if not fm.is_leg_routing_allowed(leg_base) or (trusted := fm.select_trusted_kayak_option(res, providers, "Kayak HK")) is None:
            continue
        bo, prov = trusted
        bag_inc, addon = fm.compute_leg_baggage(leg_base, fm.extract_leg_bag_status(res, bo, 0))
        leg, total_4pax = fm.finalize_leg(leg_base, bag_inc, addon, prov), round(float(bo["fees"]["totalPrice"]["price"]))
        true_4pax = total_4pax + addon
        key = (leg["airline_display"], leg["stops"] == 0, leg["arr_day_offset"] == 0, leg["max_layover_mins"] <= 360, leg["flight_numbers"] if true_4pax <= 11500 else "")
        if (prev := best_by_key.get(key)) is not None and (prev["stops"] > 1, prev["true_4pax_hkd"]) <= (leg["stops"] > 1, true_4pax):
            continue
        best_by_key[key] = {
            "date": travel_date, "leg": leg, "stops": leg["stops"], "total_4pax_base_hkd": total_4pax, "baggage_included": bag_inc,
            "addon_hkd": addon, "true_4pax_hkd": true_4pax, "provider": prov,
            "booking_url": fm.build_clean_kayak_url(f"{leg['origin']}-{leg['dest']}/{travel_date}", nonstop=(leg["stops"] == 0)), "source_label": "Kayak HK",
        }
    return list(best_by_key.values())


def _combine_split_leg(out_ow: dict[str, Any], ret_ow: dict[str, Any], trip_type: str, period_tag: str, scraped_at: str) -> dict[str, Any]:
    out_leg, ret_leg = out_ow["leg"], ret_ow["leg"]
    base_4pax, addon = out_ow["total_4pax_base_hkd"] + ret_ow["total_4pax_base_hkd"], out_ow["addon_hkd"] + ret_ow["addon_hkd"]
    bag_inc = bool(out_ow["baggage_included"] and ret_ow["baggage_included"])
    bag_det = "Checked baggage included on both one-way fares/policies (estimate add-on: HKD 0)." if bag_inc else f"Separate OW tickets: outbound bag={'included' if out_ow['baggage_included'] else 'excluded'}, return bag={'included' if ret_ow['baggage_included'] else 'excluded'} (2x20kg family bag estimate: HKD {addon})."
    prov = out_ow["provider"] if out_ow["provider"] == ret_ow["provider"] else f"{out_ow['provider']} + {ret_ow['provider']}"
    return fm.build_deal_record(out_leg, ret_leg, {
        "trip_type": trip_type, "dep_date": out_ow["date"], "ret_date": ret_ow["date"], "nights": fm.validate_trip_dates(out_ow["date"], ret_ow["date"]),
        "period_tag": period_tag, "base_4pax": base_4pax, "bag_inc": bag_inc, "bag_detail": bag_det, "addon": addon, "ota_provider": prov,
        "source_name": f"{out_ow.get('source_label', 'Google Flights HK')} (live OW split: {out_ow['provider']} + {ret_ow['provider']})",
        "booking_url": out_ow["booking_url"], "out_url": out_ow["booking_url"], "ret_url": ret_ow["booking_url"], "scraped_at": scraped_at,
    })


def _is_safe_ow(ow: dict[str, Any], is_return: bool) -> bool:
    is_tw_ov = any(a in fm.TAIWAN_AIRPORTS for a in ow["leg"].get("layover_airports", [])) and int(ow["leg"].get("arr_day_offset") or 0) > 0 and int(ow["leg"]["max_layover_mins"]) > 360
    if is_tw_ov:
        return not is_return or str(ow["leg"].get("arr_date") or "") <= "2027-01-03" or str(ow.get("date") or "") >= "2027-01-06"
    return int(ow["leg"]["max_layover_mins"]) <= 360 and (not is_return or int(ow["leg"]["arr_day_offset"]) == 0)


def _pair_mixed_for_hub(outs: list[dict[str, Any]], rets: list[dict[str, Any]], period_tag: str, scraped_at: str) -> list[dict[str, Any]]:
    s_o = sorted(outs, key=lambda x: (not _is_safe_ow(x, False), x["stops"] > 1, x["true_4pax_hkd"]))
    s_r = sorted(rets, key=lambda x: (not _is_safe_ow(x, True), x["stops"] > 1, x["true_4pax_hkd"]))
    o_cands = [x for x in s_o if _is_safe_ow(x, False) and x["true_4pax_hkd"] <= 11500] or s_o[:6]
    r_cands = [x for x in s_r if _is_safe_ow(x, True) and x["true_4pax_hkd"] <= 11500] or s_r[:6]
    u17, over = {}, {}
    for o_item in o_cands:
        for r_item in r_cands:
            if o_item["leg"]["airline_display"] == r_item["leg"]["airline_display"]:
                continue
            deal = _combine_split_leg(o_item, r_item, "split_mixed_airline", period_tag, scraped_at)
            is_u17 = deal["true_total_4pax_hkd"] <= 17000 and deal["school_safe_arrival"] and deal["school_safe_jan3"]
            bucket, key = (u17, (deal["outbound_flight_numbers"], deal["return_flight_numbers"])) if is_u17 else (over, (deal["outbound_airline"], deal["return_airline"], deal["school_safe_arrival"]))
            if key not in bucket or deal["true_total_4pax_hkd"] < bucket[key]["true_total_4pax_hkd"]:
                bucket[key] = deal
    return [*sorted(u17.values(), key=lambda x: x["true_total_4pax_hkd"]), *sorted(over.values(), key=lambda x: (not x["school_safe_arrival"], x["true_total_4pax_hkd"]))[:4]]


def _build_split_deals(ow_out: dict[tuple[str, str], list[dict[str, Any]]], ow_ret: dict[tuple[str, str], list[dict[str, Any]]], scraped_at: str, windows: list[tuple[str, str, str, list[str]]] | None = None) -> list[dict[str, Any]]:
    splits: list[dict[str, Any]] = []
    for dep_date, ret_date, period_tag, hubs in (windows or OW_WINDOWS):
        for hub in hubs:
            splits.extend(_pair_mixed_for_hub(ow_out.get((hub, dep_date), []), ow_ret.get((hub, ret_date), []), period_tag, scraped_at))
        for out_hub, ret_hub in fm.OPEN_JAW_PAIRS:
            outs = sorted([x for x in ow_out.get((out_hub, dep_date), []) if _is_safe_ow(x, False)], key=lambda x: (x["stops"] > 1, x["true_4pax_hkd"]))
            rets = sorted([x for x in ow_ret.get((ret_hub, ret_date), []) if _is_safe_ow(x, True)], key=lambda x: (x["stops"] > 1, x["true_4pax_hkd"]))
            if not (outs and rets):
                continue
            u17_oj = [_combine_split_leg(o, r, "split_open_jaw", period_tag, scraped_at) for o in outs if o["true_4pax_hkd"] <= 11500 for r in rets if r["true_4pax_hkd"] <= 11500 and o["true_4pax_hkd"] + r["true_4pax_hkd"] <= 17000]
            if u17_oj:
                splits.extend(u17_oj)
            else:
                splits.append(_combine_split_leg(outs[0], rets[0], "split_open_jaw", period_tag, scraped_at))
                ns_o, ns_r = next((x for x in outs if x["stops"] == 0), None), next((x for x in rets if x["stops"] == 0), None)
                if ns_o and ns_r and (ns_o is not outs[0] or ns_r is not rets[0]):
                    splits.append(_combine_split_leg(ns_o, ns_r, "split_open_jaw", period_tag, scraped_at))
    return splits


def _merge_ow_pools(primary: dict[tuple[str, str], list[dict[str, Any]]], secondary: dict[tuple[str, str], list[dict[str, Any]]]) -> dict[tuple[str, str], list[dict[str, Any]]]:
    merged: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for k in set(primary) | set(secondary):
        by_flt: dict[tuple[str, str], dict[str, Any]] = {}
        for item in (*primary.get(k, []), *secondary.get(k, [])):
            sig = (item["leg"]["airline_display"], item["leg"]["flight_numbers"])
            if sig not in by_flt or item["true_4pax_hkd"] < by_flt[sig]["true_4pax_hkd"]:
                by_flt[sig] = item
        merged[k] = list(by_flt.values())
    return merged


async def _run_kayak_rt_batch(queries: list[tuple[str, str, str, str, str]], slots: list[dict[str, Any]], shared: dict[str, Any], scraped_at: str) -> tuple[list[dict[str, Any]], int]:
    deals, ok_cnt, q_rt = [], 0, asyncio.Queue()
    for q in queries:
        q_rt.put_nowait(q)

    async def worker(sl: dict[str, Any]) -> None:
        nonlocal ok_cnt
        while not q_rt.empty() and not shared["hard_blocked"]:
            dest, dep, ret, p_tag, fs_f = await q_rt.get()
            poll, _, url = await _fetch_on_slot(f"{ORIGIN}-{dest}/{dep}/{ret}", fs_f, sl, shared)
            if poll is not None:
                ok_cnt += 1
                deals.extend(_parse_rt_offers(poll, {"dep_date": dep, "ret_date": ret, "search_url": url, "period_tag": p_tag, "scraped_at": scraped_at}))
            await asyncio.sleep(0.35)

    await asyncio.gather(*(worker(s) for s in slots))
    return deals, ok_cnt


async def _run_kayak_ow_batch(ow_windows: list[tuple[str, str, str, list[str]]], slots: list[dict[str, Any]], shared: dict[str, Any]) -> tuple[dict[tuple[str, str], list[dict[str, Any]]], dict[tuple[str, str], list[dict[str, Any]]], int]:
    ow_out, ow_ret, ok_cnt, seen, q_ow = {}, {}, 0, set(), asyncio.Queue()
    for dep, ret, _, hubs in ow_windows:
        for hub in hubs:
            for d_dir, td in (("out", dep), ("ret", ret)):
                if (d_dir, hub, td) not in seen:
                    seen.add((d_dir, hub, td))
                    q_ow.put_nowait((d_dir, hub, td))

    async def worker(sl: dict[str, Any]) -> None:
        nonlocal ok_cnt
        while not q_ow.empty() and not shared["hard_blocked"]:
            d_dir, hub, td = await q_ow.get()
            path = f"{ORIGIN}-{hub}/{td}" if d_dir == "out" else f"{hub}-{ORIGIN}/{td}"
            poll, _, _ = await _fetch_on_slot(path, "", sl, shared)
            if poll is not None:
                ok_cnt += 1
                if parsed := _parse_ow_offers(poll, td):
                    (ow_out if d_dir == "out" else ow_ret)[(hub, td)] = parsed
            await asyncio.sleep(0.35)

    await asyncio.gather(*(worker(s) for s in slots))
    return ow_out, ow_ret, ok_cnt


async def _collect_kayak_deals(rt_queries: list[tuple[str, str, str, str, str]], ow_windows: list[tuple[str, str, str, list[str]]], scraped_at: str) -> tuple[list[dict[str, Any]], dict[tuple[str, str], list[dict[str, Any]]], dict[tuple[str, str], list[dict[str, Any]]], dict[str, Any]]:
    pw, exe = await async_playwright().start(), gfs.resolve_chrome_exe()
    browser = await pw.chromium.launch(headless=False, args=["--headless=new", "--disable-blink-features=AutomationControlled"], **({"executable_path": exe} if exe else {}))
    probe_p = await browser.new_page()
    clean_ua = (await probe_p.evaluate("navigator.userAgent")).replace("HeadlessChrome/", "Chrome/")
    await probe_p.close()
    c0, p0 = await _new_session_page(browser, clean_ua)
    slot0 = {"ctx": c0, "page": p0, "seen_paths": set()}
    shared: dict[str, Any] = {"kayak_status": "OK", "hard_blocked": False, "browser": browser, "clean_ua": clean_ua}
    raw_deals, ow_out, ow_ret, ok_cnt = [], {}, {}, 0
    try:
        if rt_queries:
            dest0, dep0, ret0, tag0, fs0 = rt_queries[0]
            poll0, st0, url0 = await _fetch_on_slot(f"{ORIGIN}-{dest0}/{dep0}/{ret0}", fs0, slot0, shared)
            if st0 != "BLOCKED_CAPTCHA" and poll0 is not None:
                ok_cnt += 1
                raw_deals.extend(_parse_rt_offers(poll0, {"dep_date": dep0, "ret_date": ret0, "search_url": url0, "period_tag": tag0, "scraped_at": scraped_at}))
        if not shared["hard_blocked"]:
            c1, p1 = await _new_session_page(browser, clean_ua)
            slots = [slot0, {"ctx": c1, "page": p1, "seen_paths": set()}]
            more_rt, rt_ok = await _run_kayak_rt_batch(rt_queries[1:], slots, shared, scraped_at)
            raw_deals.extend(more_rt)
            ok_cnt += rt_ok
            if not shared["hard_blocked"]:
                ow_out, ow_ret, ow_ok = await _run_kayak_ow_batch(ow_windows, slots, shared)
                ok_cnt += ow_ok
            await c1.close()
    finally:
        await slot0["ctx"].close()
        await browser.close()
        await pw.stop()
    det = f"Kayak HK Official/Tier-1 filter active: {ok_cnt} queries before CAPTCHA cooldown; clean fallback to Google Flights HK" if shared["hard_blocked"] else f"Kayak HK Official/Tier-1 only (0 Tier-3 OTAs): {ok_cnt} live queries completed across 11 hubs"
    return raw_deals, ow_out, ow_ret, {"status": "BLOCKED_CAPTCHA" if shared["hard_blocked"] else "OK", "detail": det}


def _build_dataset(deals: list[dict[str, Any]], sources_status: dict[str, dict[str, Any]], route_medians: dict[str, float], scraped_at: str) -> dict[str, Any]:
    bag_note = "CARRIER_BAGGAGE_ESTIMATES are published standard fee estimates for 2x20kg family checked bags on LCC, codeshare, and excluded-bag OTA legs; base ticket fares and FSC/included-bag statuses are live-scraped."
    score_note = "deep_value_score (0-100) = discount_vs_median_pct (55pt cap) + true_total_4pax_hkd efficiency (25pt cap) + nonstop convenience (15pt nonstop / 5pt 1-stop) + checked-bag inclusion (5pt) - next_day_return_penalty (25pt, waived for school-safe Taiwan sleepover) - long_layover_penalty (35pt, waived for Taiwan overnight sleepover)."
    q_routes = sorted({(d["trip_type"], d["outbound_dest"], d["return_origin"], d["outbound_date"], d["return_date"]) for d in deals})
    return {
        "scrape_timestamp": scraped_at, "window_start": WINDOW_START, "window_end": WINDOW_END, "origin": ORIGIN, "party": PARTY,
        "currency": "HKD", "baggage_estimate_note": bag_note, "scoring_methodology": score_note, "sources_status": sources_status,
        "route_medians_4pax_hkd": route_medians, "queried_routes": q_routes, "deals_count": len(deals), "deals": deals,
    }


def _merge_partial_payload(existing_payload: dict[str, Any], cleaned_new: list[dict[str, Any]], replace_tags: set[str], sources_status: dict[str, dict[str, Any]], scraped_at: str) -> dict[str, Any]:
    gf_ok = (sources_status.get("google_flights_hk") or {}).get("status") == "OK"
    fresh_route_cats = {(d.get("period_tag"), d.get("outbound_dest"), d.get("return_origin"), d.get("transit_category")) for d in cleaned_new}
    kept = fm.filter_routing_and_korea_deals([
        dict(d) for d in existing_payload.get("deals", [])
        if "official_airline_url" in d and "transit_category" in d and (
            d.get("period_tag") not in replace_tags
            or (not gf_ok and (d.get("period_tag"), d.get("outbound_dest"), d.get("return_origin"), d.get("transit_category")) not in fresh_route_cats)
        )
    ])
    max_num = max((int(m.group(1)) for d in kept if (m := re.search(r"-(\d+)$", str(d.get("deal_id", ""))))), default=0)
    pre_med = fm.compute_route_medians([*kept, *cleaned_new])
    selected_new = fm.select_diverse_deals([fm.score_deal(d, pre_med) for d in cleaned_new], ALL_PERIOD_TAGS, XMAS_PERIOD_TAGS)
    combined = [*kept, *fm.assign_deal_ids(selected_new, start_idx=max_num + 1)]
    route_medians = fm.compute_route_medians(combined)
    return _build_dataset(sorted([fm.score_deal(d, route_medians) for d in combined], key=lambda d: (-d["deep_value_score"], d["true_total_4pax_hkd"])), sources_status, route_medians, scraped_at)


async def scrape_flights(mode: str = "full") -> dict[str, Any]:
    scraped_at, today_s = datetime.now(timezone.utc).replace(microsecond=0).isoformat(), date.today().isoformat()
    pred = (lambda t: t in XMAS_PERIOD_TAGS) if mode == "xmas" else ((lambda t: t not in XMAS_PERIOD_TAGS) if mode == "offpeak" else (lambda _: True))
    rt_queries = [q for q in RT_QUERIES if pred(q[3]) and q[1] > today_s and cfg.validate_window_date(q[1]) and cfg.validate_window_date(q[2])]
    ow_windows = [w for w in OW_WINDOWS if pred(w[2]) and w[0] > today_s and cfg.validate_window_date(w[0]) and cfg.validate_window_date(w[1])]
    gf_deals, gf_ow_out, gf_ow_ret, gf_status = await gfs.scrape_google_flights_bundle(XMAS_DATES, OFFPEAK_DATES, scraped_at, mode=mode)
    k_deals, k_ow_out, k_ow_ret, k_status = await _collect_kayak_deals(rt_queries, ow_windows, scraped_at)
    split_deals = _build_split_deals(_merge_ow_pools(k_ow_out, gf_ow_out), _merge_ow_pools(k_ow_ret, gf_ow_ret), scraped_at, windows=ow_windows)
    cleaned_deals = fm.filter_routing_and_korea_deals([*k_deals, *gf_deals, *split_deals])
    sources_status = {"google_flights_hk": gf_status, "google_flights": gf_status, "kayak_hk": k_status}
    if mode in ("xmas", "offpeak") and OUTPUT_PATH.exists():
        return _merge_partial_payload(cfg.load_json(OUTPUT_PATH), cleaned_deals, XMAS_PERIOD_TAGS if mode == "xmas" else set(OFFPEAK_PERIOD_TAGS), sources_status, scraped_at)
    route_medians = fm.compute_route_medians(cleaned_deals)
    selected = fm.select_diverse_deals([fm.score_deal(d, route_medians) for d in cleaned_deals], ALL_PERIOD_TAGS, XMAS_PERIOD_TAGS)
    final_medians = fm.compute_route_medians(selected)
    rescored = fm.assign_deal_ids(sorted([fm.score_deal(d, final_medians) for d in selected], key=lambda d: (-d["deep_value_score"], d["true_total_4pax_hkd"])), start_idx=1)
    return _build_dataset(rescored, sources_status, final_medians, scraped_at)


def main() -> None:
    parser = argparse.ArgumentParser(description="Live Wave 11 family Japan flight scraper (Flight 1+2).")
    parser.add_argument("--mode", choices=("full", "xmas", "offpeak"), default="full")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    res = asyncio.run(scrape_flights(mode=parser.parse_args().mode))
    logger.info("Saved %d live flight deals to %s", res["deals_count"], cfg.save_json(res, OUTPUT_PATH))


if __name__ == "__main__":
    main()
