"""Live 1-adult one-way flight watcher for HKG/MFM to MNL/CRK (Dec 19-24, 2026)."""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import re
import sys
from typing import Any

from playwright.async_api import Error as PlaywrightError, Page, Response, async_playwright

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from scrapers import config as cfg

logger = logging.getLogger(__name__)
OUTPUT_PATH = cfg.DATA_DIR / "mnl_helper_dec20_23.json"
KAYAK_BASE = os.environ.get("KAYAK_FLIGHTS_URL", "https://www.kayak.com.hk/flights")
CHEAPFLIGHTS_BASE = os.environ.get("CHEAPFLIGHTS_URL", "https://www.cheapflights.com.hk/flight-search")
GOOGLE_FLIGHTS_BASE = os.environ.get("GOOGLE_FLIGHTS_URL", "https://www.google.com/travel/flights")
KAYAK_ORIGIN, CHEAPFLIGHTS_ORIGIN = KAYAK_BASE.split("/flights")[0], CHEAPFLIGHTS_BASE.split("/flight-search")[0]
CAPTCHA_KEYWORDS = ("verify you are human", "are you a person or a robot", "captcha", "cf-challenge", "perimeterx", "unusual traffic")

AIRLINE_NAMES: dict[str, str] = {
    "5J": "Cebu Pacific", "UO": "HK Express", "HB": "Greater Bay Airlines", "PR": "Philippine Airlines",
    "CX": "Cathay Pacific", "Z2": "Philippines AirAsia", "AK": "AirAsia", "FD": "Thai AirAsia",
    "RW": "Royal Air Philippines", "BR": "EVA Air", "CI": "China Airlines", "JX": "STARLUX Airlines",
    "MF": "XiamenAir", "HO": "Juneyao Airlines", "HX": "Hong Kong Airlines", "CZ": "China Southern",
    "MU": "China Eastern", "CA": "Air China", "FM": "Shanghai Airlines", "ZH": "Shenzhen Airlines",
    "VN": "Vietnam Airlines", "VJ": "Vietjet Air", "KE": "Korean Air", "OZ": "Asiana Airlines",
    "7C": "Jeju Air", "NX": "Air Macau", "9C": "Spring Airlines", "TR": "Scoot", "SQ": "Singapore Airlines", "TG": "Thai Airways",
}
# Standard Economy on these FSC carriers includes >=20kg; PR is fare-tiered since Nov 19, 2024.
GUARANTEED_BAG_FSC_CODES = {"CX", "CI", "BR", "JX", "MF", "HO", "CZ", "MU", "CA", "FM", "ZH", "VN", "KE", "OZ", "SQ", "TG", "NX"}
CARRIER_20KG_SPECS: dict[str, dict[str, Any]] = {
    "5J": {"airline": "Cebu Pacific", "carrier_type": "LCC", "addon_20kg_hkd": 250, "note": "GO Basic is 7kg hand-carry only; short-haul intl prepaid 20kg est HKD 250 (~PHP 2,000); airport walk-up higher."},
    "UO": {"airline": "HK Express", "carrier_type": "LCC", "addon_20kg_hkd": 310, "note": "Ultra Lite/Lite exclude checked bag; published initial-booking 20kg fee HKD 310 (HKD 380 later, HKD 600 airport)."},
    "HB": {"airline": "Greater Bay Airlines", "carrier_type": "LCC", "addon_20kg_hkd": 380, "note": "Go Go Promo excludes checked bag (website prepaid 20kg >=4h prior HKD 380, airport HKD 780); Go Go tier includes 20kg."},
    "PR": {"airline": "Philippine Airlines", "carrier_type": "FSC_FARE_TIERED", "addon_20kg_hkd": 443, "note": "Economy Supersaver (>=Nov 19, 2024) has 0kg FBA (myPAL Baggage Plus 20kg HKG-PH HKD 443); Economy Saver/Cabin includes >=20kg."},
    "Z2": {"airline": "Philippines AirAsia", "carrier_type": "LCC", "addon_20kg_hkd": 340, "note": "Base fare is 7kg cabin only; published HKG/MFM-MNL pre-book 20kg est HKD 340 (~MOP 350 / PHP 2,220+); Value Pack includes 20kg."},
    "AK": {"airline": "AirAsia", "carrier_type": "LCC", "addon_20kg_hkd": 340, "note": "Base fare is 7kg cabin only; published regional pre-book 20kg est HKD 340 per sector."},
    "FD": {"airline": "Thai AirAsia", "carrier_type": "LCC", "addon_20kg_hkd": 340, "note": "Base fare is 7kg cabin only; published regional pre-book 20kg est HKD 340 per sector."},
    "HX": {"airline": "Hong Kong Airlines", "carrier_type": "Hybrid_FSC", "addon_20kg_hkd": 700, "note": "Zero/Light fare excludes checked bag (Zone 1 prepaid 23kg piece HKD 700); Basic/Main includes 20kg-30kg."},
    "7C": {"airline": "Jeju Air", "carrier_type": "LCC", "addon_20kg_hkd": 320, "note": "Fly fare excludes checked bag; regional prepaid 15-20kg est HKD 320 per sector."},
    "VJ": {"airline": "Vietjet Air", "carrier_type": "LCC", "addon_20kg_hkd": 300, "note": "Eco fare excludes checked bag unless Deluxe/SkyBoss; published regional 20kg prepaid est HKD 300."},
    "9C": {"airline": "Spring Airlines", "carrier_type": "LCC", "addon_20kg_hkd": 320, "note": "Basic fare excludes checked bag; regional prepaid 20kg est HKD 320."},
    "RW": {"airline": "Royal Air Philippines", "carrier_type": "SUSPENDED", "addon_20kg_hkd": 0, "note": "All commercial flights suspended since Jan 4, 2026 (liquidation); 0 active Dec 2026 departures."},
}
QUERY_PLAN: list[tuple[str, str, str, str, str]] = [
    *[("HKG", "MNL", d, "primary", fs) for d in ("2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23") for fs in ("stops=0", "", "airlines=MF,Z2")],
    *[("HKG", "MNL", d, "shoulder", fs) for d in ("2026-12-19", "2026-12-24") for fs in ("stops=0", "")],
    *[("HKG", "CRK", d, "alt_crk", fs) for d in ("2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23") for fs in ("stops=0", "")],
    *[("MFM", "MNL", d, "alt_mfm", fs) for d in ("2026-12-21", "2026-12-22") for fs in ("stops=0", "")],
]
BROWSER_CANDIDATES = (
    r"C:\Users\User\AppData\Local\ms-playwright\chromium-1255\chrome-win64\chrome.exe",
    r"C:\Users\User\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
)

def _build_kayak_url(origin: str, dest: str, dep_date: str, fs_filter: str, domain: str = "kayak") -> str:
    base = f"{CHEAPFLIGHTS_BASE if domain == 'cheapflights' else KAYAK_BASE}/{origin}-{dest}/{dep_date}/1adults?sort=price_a"
    return f"{base}&fs={fs_filter}" if fs_filter else base

def _build_gf_url(origin: str, dest: str, dep_date: str) -> str:
    return f"{GOOGLE_FLIGHTS_BASE}?q=One+way+flight+from+{origin}+to+{dest}+on+{dep_date}&curr=HKD&hl=en"

def _resolve_carrier_name(code: str, airlines_meta: dict[str, Any]) -> str:
    if code in AIRLINE_NAMES:
        return AIRLINE_NAMES[code]
    info = airlines_meta.get(code)
    return str(info["name"]) if isinstance(info, dict) and info.get("name") else code

def _summarize_bag_policy(bo: dict[str, Any], seg_codes: list[str]) -> dict[str, str]:
    bpi = bo.get("baggagePolicyInfo") if isinstance(bo.get("baggagePolicyInfo"), dict) else {}
    summary: dict[str, str] = {}
    for code in dict.fromkeys(seg_codes):
        entries = bpi.get(code) or []
        checked = next((e.get("bagRestriction") or {} for e in entries if e.get("bagType") == "CHECKED"), {})
        carry = next((e.get("bagRestriction") or {} for e in entries if e.get("bagType") == "CARRYON"), {})
        parts = ([f"checked:{checked['WEIGHT']}"] if checked.get("WEIGHT") else ([f"checked_dim:{checked['DIMENSIONS']}"] if checked.get("DIMENSIONS") else []))
        if carry.get("DIMENSIONS"):
            parts.append(f"carryon:{carry['DIMENSIONS']}")
        summary[code] = "; ".join(parts) if parts else "no_weight_spec_in_poll"
    return summary

def _compute_baggage_cost(seg_codes: list[str], checked_status: str, included_count: int | None, is_self_transfer: bool, policy_summary: dict[str, str]) -> tuple[bool, int, str]:
    if checked_status == "INCLUDED":
        weight_bits = [v for v in policy_summary.values() if "checked:" in v]
        weight_note = f" ({', '.join(weight_bits)})" if weight_bits else ""
        return True, 0, f"Live fare includes {included_count if included_count is not None else 1} checked bag{weight_note}; 20kg add-on HKD 0."
    if checked_status != "FEE" and not is_self_transfer and all(c in GUARANTEED_BAG_FSC_CODES for c in seg_codes):
        return True, 0, "FSC Economy standard policy includes >=20kg/23kg checked bag; 20kg add-on HKD 0."
    if not is_self_transfer and len(set(seg_codes)) == 1 and seg_codes[0] == "PR":
        addon = int(CARRIER_20KG_SPECS["PR"]["addon_20kg_hkd"])
        return False, addon, f"PAL Economy Supersaver/OTA excludes free bag ({CARRIER_20KG_SPECS['PR']['note']})"
    if not is_self_transfer and len(set(seg_codes)) == 1 and seg_codes[0] in CARRIER_20KG_SPECS and len(seg_codes) > 1:
        addon = round(int(CARRIER_20KG_SPECS[seg_codes[0]]["addon_20kg_hkd"]) * 1.4)
        return False, addon, f"Connecting {seg_codes[0]} fare excludes bag; est 20kg connecting fee HKD {addon}."
    addon, notes = 0, []
    for code in seg_codes:
        if code in GUARANTEED_BAG_FSC_CODES:
            continue
        spec = CARRIER_20KG_SPECS.get(code)
        fee = int(spec["addon_20kg_hkd"]) if spec else 320
        addon += fee
        notes.append(f"{code}:+HKD {fee}")
    if addon == 0:
        return True, 0, "Included by operating FSC segments; 20kg add-on HKD 0."
    mode_tag = "self-transfer per-sector" if is_self_transfer else "base hand-carry fare"
    return False, addon, f"Checked bag excluded ({mode_tag}: {', '.join(notes)}); total est 20kg add-on HKD {addon}."

def _extract_bo_price(bo: dict[str, Any]) -> float | None:
    fees = bo.get("fees")
    total_price = fees.get("totalPrice") if isinstance(fees, dict) else None
    val = total_price.get("price") if isinstance(total_price, dict) else None
    return float(val) if val is not None else None

def _evaluate_booking_option(bo: dict[str, Any], seg_codes: list[str], providers: dict[str, Any], search_url: str, share_url: str) -> dict[str, Any] | None:
    if (raw_price := _extract_bo_price(bo)) is None:
        return None
    amenities = bo.get("fareAmenities") or []
    chk_item = next((i for i in amenities if i.get("type") == "CHECKED_BAG"), {})
    checked_status, inc_cnt = str(chk_item.get("restriction") or "UNKNOWN"), chk_item.get("includedCheckedBagCount")
    leg_farings = bo.get("legFarings") or []
    sf_list = leg_farings[0].get("segmentFarings", []) if leg_farings and isinstance(leg_farings[0], dict) else []
    is_self_xfer = any(bool(s.get("isSelfTransfer")) for s in sf_list)
    fare_attrs = bo.get("detailedFareAttributes") or []
    fare_name = str(fare_attrs[0].get("localizedFareDisplayName") or "Economy") if fare_attrs and isinstance(fare_attrs[0], dict) else "Economy"
    base_price, policy_summary = round(raw_price), _summarize_bag_policy(bo, seg_codes)
    bag_inc, addon, bag_note = _compute_baggage_cost(seg_codes, checked_status, inc_cnt if isinstance(inc_cnt, int) else None, is_self_xfer, policy_summary)
    is_cf = "cheapflights.com.hk" in search_url
    host, label = (CHEAPFLIGHTS_ORIGIN, "Cheapflights HK") if is_cf else (KAYAK_ORIGIN, "Kayak HK")
    prov_code = str(bo.get("providerCode") or "")
    prov_entry = providers.get(prov_code)
    prov = str(prov_entry.get("displayName") or prov_code or label) if isinstance(prov_entry, dict) else (prov_code or label)
    return {
        "base_fare_hkd": base_price, "baggage_included": bag_inc, "baggage_allowance_note": bag_note, "est_20kg_bag_addon_hkd": addon,
        "total_with_20kg_bag_hkd": base_price + addon, "checked_bag_restriction": checked_status, "baggage_policy_raw": policy_summary,
        "is_self_transfer": is_self_xfer, "fare_name": fare_name, "provider": prov, "source_name": f"{label} (live 1-adult quote via {prov})",
        "booking_url": f"{host}{share_url}" if share_url.startswith("/") else search_url,
    }

def _parse_kayak_poll(payload: dict[str, Any], query: tuple[str, str, str, str, str], search_url: str, scraped_at: str) -> list[dict[str, Any]]:
    origin, dest, dep_date, window_role, _ = query
    offers, providers, airlines_meta = [], payload.get("providers") or {}, payload.get("airlines") or {}
    legs_map, segs_map = payload.get("legs") or {}, payload.get("segments") or {}
    for res in payload.get("results", []):
        if res.get("type") != "core" or len(res.get("legs", [])) != 1 or not res.get("bookingOptions"):
            continue
        leg = legs_map[str(res["legs"][0]["id"])]
        segs = [segs_map[s["id"]] for s in leg["segments"]]
        seg_codes = [str(s["airline"]) for s in segs]
        if str(segs[0]["origin"]) != origin or str(segs[-1]["destination"]) != dest:
            continue
        share_url = str(res.get("shareableUrl") or "")
        evaluated = [e for bo in res["bookingOptions"] if (e := _evaluate_booking_option(bo, seg_codes, providers, search_url, share_url)) is not None]
        if not evaluated:
            continue
        best = min(evaluated, key=lambda x: (x["total_with_20kg_bag_hkd"], not x["baggage_included"], x["base_fare_hkd"]))
        bag_alt = next(({"provider": e["provider"], "fare_name": e["fare_name"], "price_hkd": e["base_fare_hkd"], "booking_url": e["booking_url"]} for e in sorted(evaluated, key=lambda x: x["base_fare_hkd"]) if e["checked_bag_restriction"] == "INCLUDED" and e is not best), None)
        hrs, mins = divmod(max(0, int(leg.get("duration", 0))), 60)
        offers.append({
            "route": f"{origin}->{dest}", "origin": origin, "destination": dest, "departure_date": dep_date, "window_role": window_role,
            "airline": " + ".join(_resolve_carrier_name(c, airlines_meta) for c in dict.fromkeys(seg_codes)), "airline_code": "+".join(dict.fromkeys(seg_codes)),
            "flight_numbers": " / ".join(f"{s['airline']} {s.get('flightNumber', '')}".strip() for s in segs), "stops": max(0, len(segs) - 1),
            "layover_airports": [str(s["destination"]) for s in segs[:-1]], "departure_time": str(segs[0].get("departure", "")).replace("T", " ")[:16],
            "arrival_time": str(segs[-1].get("arrival", "")).replace("T", " ")[:16], "duration": f"{hrs}h {mins:02d}m", **best, "bag_included_alt_quote": bag_alt, "scraped_at": scraped_at,
        })
    return offers

async def _new_session_page(browser: Any) -> tuple[Any, Page]:
    ctx = await browser.new_context(locale="en-US", timezone_id="Asia/Hong_Kong", viewport={"width": 1366, "height": 900}, user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
    await ctx.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return ctx, await ctx.new_page()

async def _fetch_kayak_poll(page: Page, url: str) -> tuple[dict[str, Any] | None, str]:
    for attempt in range(2):
        best_poll: dict[str, Any] | None = None
        last_growth_sec = 0
        async def on_response(resp: Response) -> None:
            nonlocal best_poll
            if "/i/api/search/dynamic/flights/poll" not in resp.url or resp.status != 200:
                return
            try:
                data = await resp.json()
            except (ValueError, PlaywrightError) as exc:
                logger.debug("Skipped partial poll on %s: %s", url, exc)
                return
            if isinstance(data, dict) and data.get("results") is not None and (len(data["results"]) >= (len(best_poll.get("results", [])) if best_poll else -1) or data.get("status") == "complete"):
                best_poll = data
        page.on("response", on_response)
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            prev_count = 0
            for sec in range(18):
                await page.wait_for_timeout(1000)
                cur_count = len((best_poll or {}).get("results", []))
                if cur_count > prev_count:
                    prev_count, last_growth_sec = cur_count, sec
                if best_poll and (best_poll.get("status") == "complete" or (sec >= 11 and cur_count > 0 and (sec - last_growth_sec) >= 4)):
                    break
            body_lower = (await page.inner_text("body")).lower()
            if any(kw in body_lower for kw in CAPTCHA_KEYWORDS):
                return None, "BLOCKED_CAPTCHA"
            if best_poll is not None:
                return best_poll, "OK"
        except PlaywrightError as exc:
            logger.warning("Poll navigation failed on %s: %s", url, exc)
        finally:
            page.remove_listener("response", on_response)
        if attempt == 0:
            await page.wait_for_timeout(1200)
    return None, "EMPTY_RESPONSE"

def _parse_gf_card_text(text: str, query: tuple[str, str, str, str, str], gf_url: str, scraped_at: str) -> dict[str, Any] | None:
    origin, dest, dep_date, window_role, _ = query
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    joined = " | ".join(lines)
    if not (price_m := re.search(r"HK\$\s*([\d,]+)", joined)):
        return None
    base_price = int(price_m.group(1).replace(",", ""))
    dur_m = re.search(r"(\d+\s*hr(?:\s*\d+\s*min)?|\d+\s*min)", joined)
    duration = dur_m.group(1).replace(" hr ", "h ").replace(" hr", "h").replace(" min", "m") if dur_m else ""
    stops = 0 if "Nonstop" in joined else (1 if "1 stop" in joined else (2 if "2 stop" in joined else 0))
    gf_aliases = {"Hong Kong Express": "UO", **{name: code for code, name in AIRLINE_NAMES.items()}}
    matched = next(((c, name) for ln in lines if len(ln) < 50 for name, c in gf_aliases.items() if name in ln), None)
    code, airline = (matched[0], AIRLINE_NAMES.get(matched[0], matched[1])) if matched else ("UNKNOWN", "Unknown")
    spec = CARRIER_20KG_SPECS.get(code)
    addon = 0 if code in GUARANTEED_BAG_FSC_CODES else (int(spec["addon_20kg_hkd"]) if spec else 320)
    bag_inc = addon == 0
    note = "Google Flights fallback: FSC standard policy >=20kg." if bag_inc else f"Google Flights fallback: {spec['note'] if spec else 'est 20kg add-on'}"
    times = re.findall(r"\d{1,2}:\d{2}\s*[AP]M(?:\+\d)?", joined)
    return {
        "route": f"{origin}->{dest}", "origin": origin, "destination": dest, "departure_date": dep_date, "window_role": window_role,
        "airline": airline, "airline_code": code, "flight_numbers": "", "stops": stops, "layover_airports": [],
        "departure_time": f"{dep_date} {times[0]}" if len(times) >= 1 else dep_date, "arrival_time": f"{dep_date} {times[1]}" if len(times) >= 2 else "",
        "duration": duration, "base_fare_hkd": base_price, "baggage_included": bag_inc, "baggage_allowance_note": note, "est_20kg_bag_addon_hkd": addon,
        "total_with_20kg_bag_hkd": base_price + addon, "checked_bag_restriction": "INCLUDED" if bag_inc else "UNKNOWN", "baggage_policy_raw": {},
        "is_self_transfer": False, "fare_name": "Google Flights Economy", "provider": "Google Flights", "source_name": "Google Flights fallback",
        "booking_url": gf_url, "bag_included_alt_quote": None, "scraped_at": scraped_at,
    }

async def _fetch_google_flights(page: Page, query: tuple[str, str, str, str, str], scraped_at: str) -> tuple[list[dict[str, Any]], str]:
    origin, dest, dep_date, _, _ = query
    url = _build_gf_url(origin, dest, dep_date)
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=25000)
        await page.wait_for_timeout(4000)
        body_lower = (await page.inner_text("body")).lower()
        if "sorry" in page.url.lower() or any(kw in body_lower for kw in CAPTCHA_KEYWORDS):
            return [], "BLOCKED_CAPTCHA"
        if "oops, something went wrong" in body_lower:
            return [], "UNAVAILABLE_BACKEND_ERROR"
        count, parsed = await page.locator("li.pIav2d").count(), []
        for idx in range(min(count, 25)):
            card_txt = await page.locator("li.pIav2d").nth(idx).inner_text()
            if (o := _parse_gf_card_text(card_txt, query, url, scraped_at)) is not None:
                parsed.append(o)
        return parsed, ("OK" if parsed else "NO_RESULTS")
    except PlaywrightError as exc:
        logger.warning("Google Flights failed on %s->%s %s: %s", origin, dest, dep_date, exc)
        return [], "ERROR"

async def _fetch_query_with_fallback(query: tuple[str, str, str, str, str], state: dict[str, Any], scraped_at: str) -> tuple[list[dict[str, Any]], str]:
    origin, dest, dep_date, _, fs_filter = query
    path = f"{origin}-{dest}/{dep_date}"
    if state["active_source"] != "google_flights":
        if path in state["seen_paths"]:
            await state["ctx"].close()
            state["ctx"], state["page"] = await _new_session_page(state["browser"])
            state["seen_paths"].clear()
        state["seen_paths"].add(path)
        url = _build_kayak_url(origin, dest, dep_date, fs_filter, domain=state["active_source"])
        poll, status = await _fetch_kayak_poll(state["page"], url)
        if status == "BLOCKED_CAPTCHA" and state["active_source"] == "kayak":
            logger.warning("Kayak HK blocked by CAPTCHA on %s; switching to Cheapflights HK", path)
            state["kayak_status"], state["active_source"] = "BLOCKED_CAPTCHA", "cheapflights"
            url = _build_kayak_url(origin, dest, dep_date, fs_filter, domain="cheapflights")
            poll, status = await _fetch_kayak_poll(state["page"], url)
        if status == "BLOCKED_CAPTCHA" and state["active_source"] == "cheapflights":
            logger.warning("Cheapflights HK blocked by CAPTCHA on %s; switching to Google Flights", path)
            state["cheapflights_status"], state["active_source"] = "BLOCKED_CAPTCHA", "google_flights"
        elif poll is not None:
            if state["active_source"] == "cheapflights":
                state["cheapflights_status"] = "OK"
            return _parse_kayak_poll(poll, query, url, scraped_at), "OK"
        elif status != "BLOCKED_CAPTCHA":
            return [], status
    if state["gf_status"] == "BLOCKED_CAPTCHA":
        return [], "BLOCKED_CAPTCHA"
    offers, gf_status = await _fetch_google_flights(state["page"], query, scraped_at)
    if gf_status == "BLOCKED_CAPTCHA":
        state["gf_status"] = "BLOCKED_CAPTCHA"
    return offers, gf_status

def _dedupe_and_assign_ids(raw_offers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    best_by_key: dict[tuple[Any, ...], dict[str, Any]] = {}
    for off in raw_offers:
        key = (off["route"], off["departure_date"], off["airline_code"], off["stops"], off["departure_time"], off["arrival_time"])
        prev = best_by_key.get(key)
        if prev is None or (off["total_with_20kg_bag_hkd"], off["base_fare_hkd"]) < (prev["total_with_20kg_bag_hkd"], prev["base_fare_hkd"]):
            best_by_key[key] = off
    ordered = sorted(best_by_key.values(), key=lambda x: (x["route"], x["departure_date"], x["total_with_20kg_bag_hkd"], x["stops"]))
    for idx, off in enumerate(ordered, start=1):
        off["offer_id"] = f"MNL-{off['route'].replace('->', '')}-{off['departure_date'].replace('-', '')}-{idx:03d}"
    return ordered

def _compact_offer(off: dict[str, Any] | None) -> dict[str, Any] | None:
    if off is None:
        return None
    fields = ("offer_id", "airline", "airline_code", "flight_numbers", "stops", "layover_airports", "departure_time", "arrival_time", "duration", "base_fare_hkd", "baggage_included", "est_20kg_bag_addon_hkd", "total_with_20kg_bag_hkd", "baggage_allowance_note", "provider", "fare_name", "booking_url")
    return {k: off[k] for k in fields}

def _build_summaries(offers: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    by_route_date: dict[str, dict[str, Any]] = {}
    for route in ("HKG->MNL", "HKG->CRK", "MFM->MNL"):
        route_offers = [o for o in offers if o["route"] == route]
        date_map: dict[str, Any] = {}
        for d in sorted({o["departure_date"] for o in route_offers}):
            day = [o for o in route_offers if o["departure_date"] == d]
            ns = sorted([o for o in day if o["stops"] == 0], key=lambda x: x["total_with_20kg_bag_hkd"])
            one_stop = sorted([o for o in day if o["stops"] == 1], key=lambda x: x["total_with_20kg_bag_hkd"]) or sorted([o for o in day if o["stops"] >= 1], key=lambda x: x["total_with_20kg_bag_hkd"])
            fsc_ns = [o for o in ns if o["airline_code"] in GUARANTEED_BAG_FSC_CODES or (o["airline_code"] == "PR" and o["baggage_included"])]
            top_by_carrier: dict[str, dict[str, Any]] = {}
            for o in sorted(day, key=lambda x: (x["stops"], x["total_with_20kg_bag_hkd"])):
                ckey = f"{o['airline_code']}_s{o['stops']}"
                if ckey not in top_by_carrier and (compact := _compact_offer(o)) is not None:
                    top_by_carrier[ckey] = compact
            date_map[d] = {
                "window_role": day[0]["window_role"], "offers_count": len(day),
                "cheapest_nonstop_with_20kg": _compact_offer(ns[0] if ns else None), "cheapest_1stop_with_20kg": _compact_offer(one_stop[0] if one_stop else None),
                "cheapest_fsc_nonstop_with_20kg": _compact_offer(fsc_ns[0] if fsc_ns else None), "cheapest_overall_with_20kg": _compact_offer(min(day, key=lambda x: x["total_with_20kg_bag_hkd"])),
                "top_by_carrier": list(top_by_carrier.values())[:10],
            }
        by_route_date[route] = date_map
    hkg_mnl = by_route_date.get("HKG->MNL", {})
    primary_ns = [hkg_mnl[d]["cheapest_nonstop_with_20kg"]["total_with_20kg_bag_hkd"] for d in ("2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23") if d in hkg_mnl and hkg_mnl[d]["cheapest_nonstop_with_20kg"]]
    min_primary_ns = min(primary_ns) if primary_ns else None
    shoulder_comp = {}
    for sd in ("2026-12-19", "2026-12-24"):
        if (ns_item := (hkg_mnl.get(sd) or {}).get("cheapest_nonstop_with_20kg")) and min_primary_ns is not None:
            shoulder_comp[sd] = {"cheapest_nonstop_with_20kg_hkd": ns_item["total_with_20kg_bag_hkd"], "airline": ns_item["airline"], "savings_vs_cheapest_dec20_23_nonstop_hkd": min_primary_ns - ns_item["total_with_20kg_bag_hkd"]}
    crk_map, mfm_map = by_route_date.get("HKG->CRK", {}), by_route_date.get("MFM->MNL", {})
    return by_route_date, {"shoulder_savings_vs_dec20_23": shoulder_comp, "cheapest_crk_by_date": {d: crk_map[d]["cheapest_nonstop_with_20kg"] for d in sorted(crk_map)}, "cheapest_mfm_by_date": {d: mfm_map[d]["cheapest_nonstop_with_20kg"] for d in sorted(mfm_map)}}

async def _crosscheck_google_flights(page: Page, scraped_at: str) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    crosscheck, last_status = {}, "OK"
    for d in ("2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23"):
        cards, status = await _fetch_google_flights(page, ("HKG", "MNL", d, "primary", ""), scraped_at)
        last_status = status
        if status == "BLOCKED_CAPTCHA":
            break
        deduped = {(c["airline"], c["stops"], c["departure_time"], c["base_fare_hkd"]): c for c in cards if c["arrival_time"] and c["arrival_time"] != c["departure_time"]}
        crosscheck[d] = [{k: c[k] for k in ("airline", "stops", "departure_time", "arrival_time", "base_fare_hkd", "total_with_20kg_bag_hkd")} for c in sorted(deduped.values(), key=lambda x: x["total_with_20kg_bag_hkd"])[:6]]
    return crosscheck, {"status": last_status if not crosscheck else ("PARTIAL_BLOCKED_CAPTCHA" if last_status == "BLOCKED_CAPTCHA" else "OK"), "detail": f"Cross-checked {len(crosscheck)} HKG->MNL Dec 20-23 dates on Google Flights."}

async def scrape_mnl_helper_fares() -> dict[str, Any]:
    """Run live 1-adult one-way scrape for HKG/MFM to MNL/CRK around Dec 19-24, 2026."""
    scraped_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    pw = await async_playwright().start()
    exe = next((c for c in BROWSER_CANDIDATES if Path(c).exists()), None)
    browser = await pw.chromium.launch(headless=True, args=["--disable-blink-features=AutomationControlled"], **({"executable_path": exe} if exe else {}))
    ctx, page = await _new_session_page(browser)
    state: dict[str, Any] = {"browser": browser, "ctx": ctx, "page": page, "seen_paths": set(), "active_source": "kayak", "kayak_status": "OK", "cheapflights_status": "NOT_NEEDED", "gf_status": "OK"}
    raw_offers, ok_queries = [], 0
    try:
        for query in QUERY_PLAN:
            if not cfg.validate_window_date(query[2]):
                raise ValueError(f"Date outside window: {query[2]}")
            offers, status = await _fetch_query_with_fallback(query, state, scraped_at)
            ok_queries += int(status == "OK")
            raw_offers.extend(offers)
            logger.info("%s->%s %s (%s): +%d offers [%s]", query[0], query[1], query[2], query[4] or "all", len(offers), status)
            await asyncio.sleep(0.3)
        gf_crosscheck, gf_status = await _crosscheck_google_flights(state["page"], scraped_at)
        offers = _dedupe_and_assign_ids(raw_offers)
        summary_by_date, key_comparisons = _build_summaries(offers)
        key_comparisons["google_flights_crosscheck_hkg_mnl"] = gf_crosscheck
        return {
            "scrape_timestamp": scraped_at,
            "trip_profile": {"passengers": {"adults": 1, "children": 0}, "trip_type": "one_way", "currency": "HKD", "required_checked_bag_kg": 20, "routes": ["HKG->MNL", "HKG->CRK", "MFM->MNL"], "primary_dates": ["2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23"], "shoulder_dates": ["2026-12-19", "2026-12-24"]},
            "baggage_estimate_methodology": "Live bookingOptions are evaluated for CHECKED_BAG=INCLUDED vs UNKNOWN/FEE and cross-checked with baggagePolicyInfo. Hand-carry/Supersaver fares add explicit published 1x20kg prepaid carrier estimates.",
            "carrier_20kg_baggage_specs": CARRIER_20KG_SPECS,
            "sources_status": {"kayak_hk": {"status": state["kayak_status"], "detail": f"{ok_queries}/{len(QUERY_PLAN)} live queries completed for 1-adult one-way HKD quotes."}, "cheapflights_hk": {"status": state["cheapflights_status"], "detail": "Secondary fallback if Kayak HK encounters CAPTCHA."}, "google_flights": gf_status, "royal_air_rw": {"status": "SUSPENDED_OPERATIONS", "detail": "Royal Air Philippines (RW) suspended all commercial flights and entered liquidation on Jan 4, 2026."}},
            "summary_by_date": summary_by_date, "key_comparisons": key_comparisons, "offers_count": len(offers), "offers": offers,
        }
    finally:
        await state["ctx"].close()
        await browser.close()
        await pw.stop()

def main() -> None:
    parser = argparse.ArgumentParser(description="Live 1-adult HKG/MFM to MNL/CRK helper fare watcher.")
    parser.add_argument("--out", default=str(OUTPUT_PATH), help="Output JSON path.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    result = asyncio.run(scrape_mnl_helper_fares())
    logger.info("Saved %d live MNL/CRK offers to %s", result["offers_count"], cfg.save_json(result, Path(args.out)))

if __name__ == "__main__":
    main()
