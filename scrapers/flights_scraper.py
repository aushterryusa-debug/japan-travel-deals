"""Live Wave 11 family flight scraper: Source 1 (Google Flights HK) + Source 2 (Kayak HK Official/Tier-1)."""
from __future__ import annotations
import argparse
import asyncio
from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
import sys
from typing import Any
from urllib.parse import urlsplit
from playwright.async_api import Error as PlaywrightError, Page, Response, TimeoutError as PlaywrightTimeoutError, async_playwright

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from scrapers import config as cfg, flight_meta as fm, google_flights_scraper as gfs

logger = logging.getLogger(__name__)
WINDOW_START, WINDOW_END, ORIGIN, PARTY = cfg.WINDOW_START, cfg.WINDOW_END, cfg.ORIGIN, dict(cfg.PARTY)
HK_TZ = timezone(timedelta(hours=8))
OUTPUT_PATH = cfg.DATA_DIR / "flights_deals.json"
XMAS_DATES = fm.RAW_XMAS_DATES
OFFPEAK_DATES = fm.RAW_OFFPEAK_DATES
XMAS_PERIOD_TAGS, OFFPEAK_PERIOD_TAGS = {t for _, _, t in XMAS_DATES}, tuple(t for _, _, t in OFFPEAK_DATES)
ALL_PERIOD_TAGS = (*(t for _, _, t in XMAS_DATES), *OFFPEAK_PERIOD_TAGS)
CAPTCHA_KEYWORDS = (
    "verify you are human", "are you a person or a robot", "please complete the security check",
    "please confirm that you are a real user", "please verify that you are a real user",
    "請確認您不是機器人", "請完成人機驗證",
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
    blocked = False

    async def on_response(resp: Response) -> None:
        nonlocal best_poll, blocked
        if "/i/api/search/dynamic/flights/poll" not in resp.url:
            return
        if resp.status in (403, 429):
            blocked = True
        if resp.status != 200:
            return
        try:
            data = await resp.json()
        except (ValueError, PlaywrightError):
            return
        if isinstance(data, dict) and isinstance(data.get("results"), list):
            if data.get("status") == "complete" or best_poll is None or (
                best_poll.get("status") != "complete" and len(data["results"]) >= len(best_poll["results"])
            ):
                best_poll = data

    page.on("response", on_response)
    try:
        response = await page.goto(url, wait_until="domcontentloaded", timeout=28000)
        if urlsplit(page.url).path == "/sitecaptcha.html":
            return None, "BLOCKED_CAPTCHA"
        if response and response.status in (403, 429):
            return None, "BLOCKED_ACCESS"
        for _ in range(12):
            await page.wait_for_timeout(850)
            if urlsplit(page.url).path == "/sitecaptcha.html":
                return None, "BLOCKED_CAPTCHA"
            if blocked:
                return None, "BLOCKED_ACCESS"
            low_b = (await page.inner_text("body")).lower()
            if any(kw in low_b for kw in CAPTCHA_KEYWORDS):
                return None, "BLOCKED_CAPTCHA"
            if best_poll is not None and best_poll.get("status") == "complete":
                break
        low_b2 = (await page.inner_text("body")).lower()
        if any(kw in low_b2 for kw in CAPTCHA_KEYWORDS):
            return None, "BLOCKED_CAPTCHA"
        if blocked:
            return None, "BLOCKED_ACCESS"
        if best_poll is not None and best_poll.get("status") == "complete":
            return (best_poll, "OK") if best_poll["results"] else (None, "EMPTY")
    except PlaywrightTimeoutError as exc:
        logger.warning("Kayak timed out on %s: %s", url, exc)
        return None, "TIMEOUT"
    except PlaywrightError as exc:
        logger.warning("Kayak poll navigation failed on %s: %s", url, exc)
        return None, "ERROR"
    finally:
        page.remove_listener("response", on_response)
    return None, "TIMEOUT" if best_poll is not None else "ERROR"


async def _fetch_on_slot(path: str, fs_filter: str, page: Page) -> tuple[dict[str, Any] | None, str, str]:
    url = fm.build_kayak_url(path, fs_filter, domain="kayak")
    for attempt in range(2):
        try:
            poll, status = await asyncio.wait_for(_fetch_kayak_poll(page, url), timeout=30.0)
        except TimeoutError:
            logger.warning("Kayak poll timed out on %s (attempt %d)", path, attempt + 1)
            poll, status = None, "TIMEOUT"
        if status != "TIMEOUT":
            break
    return poll, status, url


def _parse_rt_offers(payload: dict[str, Any], ctx_meta: dict[str, Any]) -> list[dict[str, Any]]:
    dep_date, ret_date = str(ctx_meta["dep_date"]), str(ctx_meta["ret_date"])
    nights, providers, best_by_key = fm.validate_trip_dates(dep_date, ret_date), payload.get("providers") or {}, {}
    for res in payload.get("results", []):
        if res.get("type") != "core" or len(res.get("legs", [])) != 2 or not res.get("bookingOptions"):
            continue
        out_base, ret_base = fm.extract_leg_meta(res["legs"][0], payload, dep_date), fm.extract_leg_meta(res["legs"][1], payload, ret_date)
        hub = str(ctx_meta["hub"])
        if not (_matches_search(out_base, ORIGIN, hub, dep_date) and _matches_search(ret_base, hub, ORIGIN, ret_date)):
            continue
        if not fm.is_leg_routing_allowed(out_base) or not fm.is_leg_routing_allowed(ret_base):
            continue
        if (trusted := fm.select_trusted_kayak_option(res, providers, "Kayak HK")) is None:
            continue
        bo, prov = trusted
        out_inc, out_add, out_bag = fm.quote_leg_baggage(out_base, fm.extract_leg_bag_status(res, bo, 0))
        ret_inc, ret_add, ret_bag = fm.quote_leg_baggage(ret_base, fm.extract_leg_bag_status(res, bo, 1))
        out_leg = fm.finalize_leg(out_base, out_inc, out_add, prov, out_bag)
        ret_leg = fm.finalize_leg(ret_base, ret_inc, ret_add, prov, ret_bag)
        bag_inc, addon, total_4pax = (out_inc and ret_inc), (out_add + ret_add), round(float(bo["fees"]["totalPrice"]["price"]))
        same_ap = out_leg["dest"] == ret_leg["origin"]
        trip_type = ("round_trip" if out_leg["airline_display"] == ret_leg["airline_display"] else "split_mixed_airline") if same_ap else "split_open_jaw"
        b_url = o_url = fm.build_clean_kayak_url(f"{ORIGIN}-{out_leg['dest']}/{dep_date}/{ret_date}", nonstop=(out_leg["stops"] == 0 and ret_leg["stops"] == 0)) if same_ap else fm.build_clean_kayak_url(f"{ORIGIN}-{out_leg['dest']}/{dep_date}", nonstop=(out_leg["stops"] == 0))
        r_url = b_url if same_ap else fm.build_clean_kayak_url(f"{ret_leg['origin']}-{ORIGIN}/{ret_date}", nonstop=(ret_leg["stops"] == 0))
        if "unknown" in (out_bag, ret_bag):
            bag_det = "Checked baggage cost could not be confirmed for every ticket."
        elif bag_inc:
            bag_det = "Checked baggage included in the quoted fare."
        else:
            bag_det = f"Published estimate for family checked bags: HKD {addon}."
        deal = fm.build_deal_record(out_leg, ret_leg, {
            "trip_type": trip_type, "booking_type": "through_ticket", "dep_date": dep_date, "ret_date": ret_date, "nights": nights, "period_tag": ctx_meta["period_tag"],
            "base_4pax": total_4pax, "bag_inc": bag_inc, "bag_detail": bag_det, "addon": addon, "ota_provider": prov,
            "source_name": f"Kayak HK (live 4-pax quote via {prov})", "booking_url": b_url, "out_url": o_url, "ret_url": r_url, "scraped_at": ctx_meta["scraped_at"],
        })
        key = (trip_type, out_leg["dest"], ret_leg["origin"], out_leg["airline_display"], ret_leg["airline_display"], deal["transit_category"], deal["school_safe_arrival"])
        if key not in best_by_key or _deal_price_order(deal) < _deal_price_order(best_by_key[key]):
            best_by_key[key] = deal
    return list(best_by_key.values())


def _matches_search(leg: dict[str, Any], origin: str, dest: str, travel_date: str) -> bool:
    return (leg.get("origin"), leg.get("dest"), leg.get("dep_date")) == (origin, dest, travel_date)


def _poll_matches_search(poll: dict[str, Any], origin: str, dest: str, dep: str, ret: str | None) -> bool:
    for row in poll["results"]:
        legs = row.get("legs", [])
        if row.get("type") != "core" or len(legs) != (1 if ret is None else 2):
            continue
        try:
            if not _matches_search(fm.extract_leg_meta(legs[0], poll), origin, dest, dep):
                continue
            if ret is None or _matches_search(fm.extract_leg_meta(legs[1], poll), dest, origin, ret):
                return True
        except (KeyError, TypeError, ValueError):
            continue
    return False


def _parse_ow_offers(payload: dict[str, Any], travel_date: str, origin: str, dest: str) -> list[dict[str, Any]]:
    best_by_key, providers = {}, payload.get("providers") or {}
    for res in payload.get("results", []):
        if res.get("type") != "core" or len(res.get("legs", [])) != 1 or not res.get("bookingOptions"):
            continue
        leg_base = fm.extract_leg_meta(res["legs"][0], payload, travel_date)
        if not _matches_search(leg_base, origin, dest, travel_date) or not fm.is_leg_routing_allowed(leg_base) or (trusted := fm.select_trusted_kayak_option(res, providers, "Kayak HK")) is None:
            continue
        bo, prov = trusted
        bag_inc, addon, bag_status = fm.quote_leg_baggage(leg_base, fm.extract_leg_bag_status(res, bo, 0))
        leg, total_4pax = fm.finalize_leg(leg_base, bag_inc, addon, prov, bag_status), round(float(bo["fees"]["totalPrice"]["price"]))
        true_4pax = total_4pax + addon
        key = (leg["airline_display"], leg["stops"] == 0, leg["arr_day_offset"] == 0, leg["max_layover_mins"] <= 360, leg["flight_numbers"] if true_4pax <= 11500 else "")
        if (prev := best_by_key.get(key)) is not None and (not _known_ow(prev), prev["stops"] > 1, prev["true_4pax_hkd"]) <= (
            bag_status not in ("included", "estimated"), leg["stops"] > 1, true_4pax
        ):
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
    if "unknown" in (out_leg.get("baggage_status"), ret_leg.get("baggage_status")):
        bag_det = "Checked baggage cost could not be confirmed for both tickets."
    elif bag_inc:
        bag_det = "Checked baggage included on both one-way fares."
    else:
        bag_det = f"Published estimate for family checked bags on the two one-way tickets: HKD {addon}."
    prov = out_ow["provider"] if out_ow["provider"] == ret_ow["provider"] else f"{out_ow['provider']} + {ret_ow['provider']}"
    return fm.build_deal_record(out_leg, ret_leg, {
        "trip_type": trip_type, "booking_type": "separate_tickets", "dep_date": out_ow["date"], "ret_date": ret_ow["date"], "nights": fm.validate_trip_dates(out_ow["date"], ret_ow["date"]),
        "period_tag": period_tag, "base_4pax": base_4pax, "bag_inc": bag_inc, "bag_detail": bag_det, "addon": addon, "ota_provider": prov,
        "source_name": f"{out_ow.get('source_label', 'Google Flights HK')} (live OW split: {out_ow['provider']} + {ret_ow['provider']})",
        "booking_url": out_ow["booking_url"], "out_url": out_ow["booking_url"], "ret_url": ret_ow["booking_url"], "scraped_at": scraped_at,
    })


def _is_safe_ow(ow: dict[str, Any], is_return: bool) -> bool:
    is_tw_ov = any(a in fm.TAIWAN_AIRPORTS for a in ow["leg"].get("layover_airports", [])) and int(ow["leg"]["max_layover_mins"]) > 360
    if is_tw_ov:
        return not is_return or str(ow["leg"].get("arr_date") or "") <= "2027-01-03" or str(ow.get("date") or "") >= "2027-01-06"
    return int(ow["leg"]["max_layover_mins"]) <= 360 and (not is_return or int(ow["leg"]["arr_day_offset"]) == 0)


def _known_ow(quote: dict[str, Any]) -> bool:
    return quote["leg"].get("baggage_status") in ("included", "estimated")


def _deal_price_order(deal: dict[str, Any]) -> tuple[bool, int]:
    return not fm.quote_price_known(deal), deal["true_total_4pax_hkd"]


def _pair_mixed_for_hub(outs: list[dict[str, Any]], rets: list[dict[str, Any]], period_tag: str, scraped_at: str) -> list[dict[str, Any]]:
    s_o = sorted(outs, key=lambda x: (not _is_safe_ow(x, False), not _known_ow(x), x["stops"] > 1, x["true_4pax_hkd"]))
    s_r = sorted(rets, key=lambda x: (not _is_safe_ow(x, True), not _known_ow(x), x["stops"] > 1, x["true_4pax_hkd"]))
    o_cands = [x for x in s_o if _is_safe_ow(x, False) and _known_ow(x) and x["true_4pax_hkd"] <= 11500] or s_o[:6]
    r_cands = [x for x in s_r if _is_safe_ow(x, True) and _known_ow(x) and x["true_4pax_hkd"] <= 11500] or s_r[:6]
    u17, over = {}, {}
    for o_item in o_cands:
        for r_item in r_cands:
            if o_item["leg"]["airline_display"] == r_item["leg"]["airline_display"]:
                continue
            deal = _combine_split_leg(o_item, r_item, "split_mixed_airline", period_tag, scraped_at)
            is_u17 = fm.quote_price_known(deal) and deal["true_total_4pax_hkd"] <= 17000 and deal["school_safe_arrival"] and deal["school_safe_jan3"]
            bucket, key = (u17, (deal["outbound_flight_numbers"], deal["return_flight_numbers"])) if is_u17 else (over, (deal["outbound_airline"], deal["return_airline"], deal["school_safe_arrival"]))
            if key not in bucket or _deal_price_order(deal) < _deal_price_order(bucket[key]):
                bucket[key] = deal
    return [*sorted(u17.values(), key=lambda x: x["true_total_4pax_hkd"]), *sorted(over.values(), key=lambda x: (not x["school_safe_arrival"], _deal_price_order(x)))[:4]]


def _build_split_deals(ow_out: dict[tuple[str, str], list[dict[str, Any]]], ow_ret: dict[tuple[str, str], list[dict[str, Any]]], scraped_at: str, windows: list[tuple[str, str, str, list[str]]] | None = None) -> list[dict[str, Any]]:
    splits: list[dict[str, Any]] = []
    for dep_date, ret_date, period_tag, hubs in (windows or OW_WINDOWS):
        for hub in hubs:
            splits.extend(_pair_mixed_for_hub(ow_out.get((hub, dep_date), []), ow_ret.get((hub, ret_date), []), period_tag, scraped_at))
        for out_hub, ret_hub in fm.OPEN_JAW_PAIRS:
            outs = sorted([x for x in ow_out.get((out_hub, dep_date), []) if _is_safe_ow(x, False)], key=lambda x: (not _known_ow(x), x["stops"] > 1, x["true_4pax_hkd"]))
            rets = sorted([x for x in ow_ret.get((ret_hub, ret_date), []) if _is_safe_ow(x, True)], key=lambda x: (not _known_ow(x), x["stops"] > 1, x["true_4pax_hkd"]))
            if not (outs and rets):
                continue
            u17_oj = [_combine_split_leg(o, r, "split_open_jaw", period_tag, scraped_at) for o in outs if _known_ow(o) and o["true_4pax_hkd"] <= 11500 for r in rets if _known_ow(r) and r["true_4pax_hkd"] <= 11500 and o["true_4pax_hkd"] + r["true_4pax_hkd"] <= 17000]
            u17_oj = [deal for deal in u17_oj if fm.quote_price_known(deal)]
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
            if sig not in by_flt or (not _known_ow(item), item["true_4pax_hkd"]) < (
                not _known_ow(by_flt[sig]), by_flt[sig]["true_4pax_hkd"]
            ):
                by_flt[sig] = item
        merged[k] = list(by_flt.values())
    return merged


def _kayak_queries(rt_queries: list, ow_windows: list) -> dict[tuple, dict[str, Any]]:
    coverage: dict[tuple, dict[str, Any]] = {}
    for hub, dep, ret, tag, filter_s in rt_queries:
        key = ("rt", hub, dep, ret, tag, filter_s)
        coverage[key] = {"kind": "rt", "origin": ORIGIN, "destination": hub, "date": dep,
                         "key": list(key[1:]), "state": "NOT_ATTEMPTED"}
    for dep, ret, _, hubs in ow_windows:
        for hub in hubs:
            for kind, origin, dest, travel_date in (("ow_out", ORIGIN, hub, dep), ("ow_ret", hub, ORIGIN, ret)):
                key = (kind, hub, travel_date)
                coverage[key] = {"kind": kind, "origin": origin, "destination": dest, "date": travel_date,
                                 "key": list(key[1:]), "state": "NOT_ATTEMPTED"}
    return coverage


async def _collect_kayak_deals(rt_queries: list, ow_windows: list, scraped_at: str) -> tuple:
    deals, ow_out, ow_ret = [], {}, {}
    coverage = _kayak_queries(rt_queries, ow_windows)
    expected = [[kind, list(parts)] for kind, *parts in coverage]
    exe = gfs.resolve_chrome_exe()
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(**({"executable_path": exe} if exe else {}))
        try:
            page = await browser.new_page(locale="zh-HK", timezone_id="Asia/Hong_Kong")
            for key, record in coverage.items():
                kind, hub, dep, *rest = key
                path = f"{record['origin']}-{record['destination']}/{dep}"
                if kind == "rt":
                    ret, tag, filter_s = rest
                    path = f"{path}/{ret}"
                else:
                    filter_s = ""
                poll, status, url = await _fetch_on_slot(path, filter_s, page)
                if poll is not None and not _poll_matches_search(
                    poll, record["origin"], record["destination"], dep, ret if kind == "rt" else None
                ):
                    poll, status = None, "ERROR"
                record["state"] = status
                if status in ("BLOCKED_CAPTCHA", "BLOCKED_ACCESS"):
                    break
                if poll is not None and kind == "rt":
                    deals.extend(_parse_rt_offers(poll, {"hub": hub, "dep_date": dep, "ret_date": ret, "search_url": url,
                                                       "period_tag": tag, "scraped_at": scraped_at}))
                elif poll is not None:
                    (ow_out if kind == "ow_out" else ow_ret)[(hub, dep)] = _parse_ow_offers(
                        poll, dep, record["origin"], record["destination"]
                    )
                await asyncio.sleep(0.35)
        finally:
            await browser.close()
    states = {x["state"] for x in coverage.values()}
    status = ("OK" if states <= {"OK", "EMPTY"} else "BLOCKED_CAPTCHA" if "BLOCKED_CAPTCHA" in states
              else "BLOCKED_ACCESS" if "BLOCKED_ACCESS" in states else "PARTIAL")
    return deals, ow_out, ow_ret, {"status": status, "expected_queries": len(expected), "expected_keys": expected, "coverage": list(coverage.values())}


def _build_dataset(deals: list[dict[str, Any]], sources_status: dict[str, dict[str, Any]], route_medians: dict[str, float], scraped_at: str) -> dict[str, Any]:
    bag_note = "Base fares come from source quotes. Only explicit allowance sufficient for both 20kg bags counts as included. Documented route-specific estimates are labelled. Unknown checked baggage costs are excluded from verified budgets."
    score_note = "deep_value_score (0-100) = discount_vs_median_pct (55pt cap) + true_total_4pax_hkd efficiency (25pt cap) + nonstop convenience (15pt nonstop / 5pt 1-stop) + checked-bag inclusion (5pt) - next_day_return_penalty (25pt, waived for school-safe Taiwan sleepover) - long_layover_penalty (35pt, waived for Taiwan overnight sleepover)."
    q_routes = sorted({(d["trip_type"], d["outbound_dest"], d["return_origin"], d["outbound_date"], d["return_date"]) for d in deals})
    return {
        "scrape_timestamp": scraped_at, "window_start": WINDOW_START, "window_end": WINDOW_END, "origin": ORIGIN, "party": PARTY,
        "currency": "HKD", "baggage_estimate_note": bag_note, "scoring_methodology": score_note, "sources_status": sources_status,
        "route_medians_4pax_hkd": route_medians, "queried_routes": q_routes, "deals_count": len(deals), "deals": deals,
    }


def _complete_source(report: dict[str, Any]) -> bool:
    coverage = report.get("coverage")
    if report.get("status") != "OK" or not isinstance(coverage, list) or not coverage:
        return False
    seen = set()
    for row in coverage:
        if not isinstance(row, dict) or row.get("state") not in ("OK", "EMPTY"):
            return False
        if not row.get("kind") or not isinstance(row.get("key"), list):
            return False
        seen.add((row["kind"], repr(row["key"])))
    expected = report.get("expected_keys")
    if not isinstance(expected, list) or any(not isinstance(k, list) or len(k) != 2 for k in expected):
        return False
    manifest = {(kind, repr(key)) for kind, key in expected}
    return manifest == seen and len(manifest) == len(expected) == len(coverage) == report.get("expected_queries")


def _query_plan(today_s: str, mode: str) -> tuple[list, list, tuple, tuple]:
    xmas = tuple(w for w in fm.RAW_XMAS_DATES if w[0] > today_s and cfg.validate_window_date(w[0]) and cfg.validate_window_date(w[1]))
    offpeak = tuple(w for w in fm.RAW_OFFPEAK_DATES if w[0] > today_s and cfg.validate_window_date(w[0]) and cfg.validate_window_date(w[1]))
    tags = {tag for _, _, tag in (xmas if mode == "xmas" else offpeak if mode == "offpeak" else xmas + offpeak)}
    return [q for q in RT_QUERIES if q[3] in tags], [w for w in OW_WINDOWS if w[2] in tags], xmas, offpeak


def required_query_keys(today_s: str, mode: str = "full") -> dict[str, set[tuple[str, str]]]:
    rt, ow, xmas, offpeak = _query_plan(today_s, mode)
    windows = [*(xmas if mode != "offpeak" else ()), *(offpeak if mode != "xmas" else ())]
    queue = gfs._enqueue_gf_tasks(windows, include_tw=True)
    google_expected: set[tuple[str, str]] = set()
    while not queue.empty():
        kind, _, _, _, _, arg = queue.get_nowait()
        google_expected.add((kind, repr(list(arg))))
    return {"google_flights_hk": google_expected,
            "kayak_hk": {(kind, repr(list(parts))) for kind, *parts in _kayak_queries(rt, ow)}}


async def scrape_flights(mode: str = "full") -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    scraped_at, today_s = now.replace(microsecond=0).isoformat(), now.astimezone(HK_TZ).date().isoformat()
    rt_queries, ow_windows, xmas, offpeak = _query_plan(today_s, mode)
    gf_deals, gf_ow_out, gf_ow_ret, gf_status = await gfs.scrape_google_flights_bundle(xmas, offpeak, scraped_at, mode=mode)
    if not _complete_source(gf_status):
        raise RuntimeError(f"Google Flights coverage incomplete ({gf_status.get('status')}); snapshot unchanged")
    k_deals, k_ow_out, k_ow_ret, k_status = await _collect_kayak_deals(rt_queries, ow_windows, scraped_at)
    if not _complete_source(k_status):
        raise RuntimeError(f"Kayak coverage incomplete ({k_status.get('status')}); snapshot unchanged")
    split_deals = _build_split_deals(_merge_ow_pools(k_ow_out, gf_ow_out), _merge_ow_pools(k_ow_ret, gf_ow_ret), scraped_at, windows=ow_windows)
    cleaned_deals = fm.filter_routing_and_korea_deals([*k_deals, *gf_deals, *split_deals])
    sources_status = {"google_flights_hk": gf_status, "google_flights": gf_status, "kayak_hk": k_status}
    route_medians = fm.compute_route_medians(cleaned_deals)
    selected = fm.select_diverse_deals([fm.score_deal(d, route_medians) for d in cleaned_deals], ALL_PERIOD_TAGS, XMAS_PERIOD_TAGS)
    final_medians = fm.compute_route_medians(selected)
    rescored = fm.assign_deal_ids(sorted([fm.score_deal(d, final_medians) for d in selected], key=lambda d: (-d["deep_value_score"], d["true_total_4pax_hkd"])), start_idx=1)
    return {**_build_dataset(rescored, sources_status, final_medians, scraped_at), "refresh_mode": mode}


def main() -> None:
    parser = argparse.ArgumentParser(description="Live Wave 11 family Japan flight scraper (Flight 1+2).")
    parser.add_argument("--mode", choices=("full", "xmas", "offpeak"), default="full")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser.add_argument("--output", type=Path, help="Save a diagnostic snapshot to a separate path.")
    args = parser.parse_args()
    target = args.output or OUTPUT_PATH
    in_stage = PROJECT_ROOT.name.startswith(".refresh-")
    if target.resolve() == OUTPUT_PATH.resolve() and (args.mode != "full" or not in_stage):
        parser.error("Use --output for a standalone sample, or run scrapers.daily_refresh for a full refresh.")
    res = asyncio.run(scrape_flights(mode=args.mode))
    logger.info("Saved %d live flight deals to %s", res["deals_count"], cfg.save_json(res, target))


if __name__ == "__main__":
    main()
