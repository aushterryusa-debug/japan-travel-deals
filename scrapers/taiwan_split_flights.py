"""Price and validate separately ticketed connections through Taiwan."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterator
from scrapers import config as cfg, flight_meta as fm
from scrapers.flight_quote_rules import HK_TZ

TW_MAIN_HUBS: tuple[str, ...] = ("NRT", "HND", "KIX", "NGO", "FUK", "OKA", "KMQ", "CTS")
KHH_HUBS: tuple[str, ...] = ("NRT", "KIX", "NGO", "FUK", "OKA")
TW_GWS: tuple[str, ...] = ("TPE", "KHH")
TW_OJ_PAIRS: tuple[tuple[str, str], ...] = (
    ("NGO", "KMQ"), ("KMQ", "NGO"), ("NGO", "NRT"), ("NGO", "HND"), ("NRT", "NGO"), ("HND", "NGO"),
    ("KIX", "NGO"), ("NGO", "KIX"), ("KIX", "KMQ"), ("KMQ", "KIX"), ("KIX", "TAK"), ("TAK", "KIX"),
    ("KIX", "FUK"), ("FUK", "KIX"), ("NRT", "HND"), ("HND", "NRT"), ("KMQ", "NRT"), ("KMQ", "HND"), ("NRT", "KMQ"), ("HND", "KMQ"),
)

def _ow_rank(entry: dict[str, Any]) -> tuple[bool, int]:
    return entry["leg"].get("baggage_status", "unknown") == "unknown", entry["true_4pax_hkd"]


def _ticket(entry: dict[str, Any]) -> dict[str, Any]:
    leg = entry["leg"]
    return {**fm.booking_ticket(leg, entry["booking_url"]), "base_4pax_hkd": entry["total_4pax_base_hkd"],
            "baggage_status": leg.get("baggage_status", "unknown"), "baggage_addon_hkd": entry["addon_hkd"],
            "quote_source": "Google Flights HK", "currency": "HKD", "passengers": dict(cfg.PARTY),
            "price_basis": "family_total"}


def _make_tw_composite_leg(l1: dict[str, Any], l2: dict[str, Any], orig: str, dest: str, lay_mins: int) -> dict[str, Any]:
    left, right = l1["leg"], l2["leg"]
    hrs, rem = divmod(fm.elapsed_minutes(left, right), 60)
    transfer = fm.transfer_detail(left, right)
    same_c = l1["leg"]["airline_display"] == l2["leg"]["airline_display"]
    disp = l1["leg"]["airline_display"] if same_c else f"{l1['leg']['airline_display']} + {l2['leg']['airline_display']}"
    jp_leg = l2["leg"] if dest != cfg.ORIGIN else l1["leg"]
    gw = str(l1["leg"]["dest"] or "TPE")
    gw_zh = fm.LAYOVER_CITY_ZH.get(gw, gw)
    inc, add = bool(l1["baggage_included"] and l2["baggage_included"]), int(l1["addon_hkd"]) + int(l2["addon_hkd"])
    return {"origin": orig, "dest": dest, "airline": disp, "airline_display": disp, "primary_code": jp_leg["primary_code"], "marketing_airline": jp_leg["marketing_airline"], "operating_airline": jp_leg["operating_airline"], "is_codeshare": bool(l1["leg"]["is_codeshare"] or l2["leg"]["is_codeshare"]), "is_lcc_operated": bool(l1["leg"]["is_lcc_operated"] or l2["leg"]["is_lcc_operated"]), "all_fsc_operated": bool(l1["leg"]["all_fsc_operated"] and l2["leg"]["all_fsc_operated"]), "flight_numbers": f"{l1['leg']['flight_numbers']}+{l2['leg']['flight_numbers']}", "dep_date": l1["leg"]["dep_date"], "dep_time": l1["leg"]["dep_time"], "arr_date": l2["leg"]["arr_date"], "arr_time": l2["leg"]["arr_time"], "arr_day_offset": max(0, (date.fromisoformat(l2["leg"]["arr_date"]) - date.fromisoformat(l1["leg"]["dep_date"])).days), "duration": f"{hrs}h {rem:02d}m", "stops": 1, "taiwan_transfer_minutes": [lay_mins], "taiwan_transfers": [transfer], "taiwan_crosses_midnight": transfer["arrival_date"] != transfer["departure_date"], "layover_airports": [gw], "max_layover_mins": lay_mins, "layover_zh": f"經{gw_zh} {gw} 轉機 {fm.fmt_mins_compact(lay_mins)}{' (台灣瞓1晚)' if transfer['arrival_date'] != transfer['departure_date'] else ''}", "baggage_included": inc, "baggage_status": "unknown" if "unknown" in (left.get("baggage_status", "unknown"), right.get("baggage_status", "unknown")) else ("included" if inc else "estimated"), "baggage_addon_hkd": add, "ota_provider": l1["provider"] if same_c else f"{l1['provider']} + {l2['provider']}"}

def _self_transfer_bag(entry: dict[str, Any], other: dict[str, Any]) -> dict[str, Any]:
    leg = entry["leg"]
    evidence = leg.get("baggage_estimate_evidence") or {}
    if evidence.get("scope") != "greater_bay_direct" or leg["operating_airline"] == other["leg"]["operating_airline"]:
        return entry
    return {**entry, "addon_hkd": 0, "true_4pax_hkd": entry["total_4pax_base_hkd"],
            "leg": {**leg, "baggage_status": "unknown", "baggage_addon_hkd": 0, "baggage_estimate_evidence": None}}


def _build_tw_composite_legs(l1_raw: list[dict[str, Any]], l2_raw: list[dict[str, Any]], orig: str, dest: str, max_hkd: int = 13800) -> list[dict[str, Any]]:
    allowed = ("UO", "HB", "HX", "CX", "CI", "BR", "JX", "IT", "MM", "GK", "JL", "NH")
    l1_pool = [x for x in l1_raw if x["stops"] == 0 and x["leg"]["primary_code"] in allowed]
    l2_pool = [x for x in l2_raw if x["stops"] == 0 and x["leg"]["primary_code"] in allowed]
    cands: list[dict[str, Any]] = []
    for first in l1_pool:
        for second in l2_pool:
            left, right = first["leg"], second["leg"]
            if left["origin"] != orig or right["dest"] != dest or left["dest"] != right["origin"] or left["dest"] not in TW_GWS:
                continue
            lm = fm.transfer_detail(left, right)["minutes"]
            # Self-transfers need time to reclaim bags and check in again.
            if not (180 <= lm <= 1200):
                continue
            l1, l2 = _self_transfer_bag(first, second), _self_transfer_bag(second, first)
            cl = _make_tw_composite_leg(l1, l2, orig, dest, lm)
            base_s = int(l1["total_4pax_base_hkd"]) + int(l2["total_4pax_base_hkd"])
            tot = base_s + int(cl["baggage_addon_hkd"])
            if tot <= max_hkd:
                cands.append({"date": l1["leg"]["dep_date"], "leg": cl, "stops": 1, "lm": lm, "is_sleep": cl["taiwan_crosses_midnight"], "total_4pax_base_hkd": base_s, "baggage_included": bool(cl["baggage_included"]), "addon_hkd": int(cl["baggage_addon_hkd"]), "true_4pax_hkd": tot, "provider": cl["ota_provider"], "booking_url": l2["booking_url"] if dest != cfg.ORIGIN else l1["booking_url"], "first_url": l1["booking_url"], "booking_tickets": [_ticket(l1), _ticket(l2)]})
    cands.sort(key=_ow_rank)
    kept, cnts = [], {}
    for it in cands:
        band = _tw_wait_band(it["lm"])
        k = (it["leg"]["airline_display"], it["leg"]["layover_airports"][0], band)
        if cnts.get(k, 0) < 2:
            cnts[k] = cnts.get(k, 0) + 1
            kept.append(it)
    return kept

def _is_safe_ow_leg(entry: dict[str, Any], is_ret: bool, safe_cut: str) -> bool:
    lg = entry["leg"]
    has_tw_transfer = bool(lg.get("taiwan_transfer_minutes"))
    if not has_tw_transfer and int(lg.get("max_layover_mins") or 0) > 360:
        return False
    if is_ret and lg["arr_date"] > safe_cut:
        return False
    return not (is_ret and not has_tw_transfer and lg["arr_date"] > entry["date"])

def _tw_wait_band(minutes: int) -> str:
    return "fast" if minutes < 240 else ("long" if minutes <= 1080 else "overnight")


def _rank_tw_pool(rows: list[dict[str, Any]], limit_per_band: int) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    selected = []
    for row in sorted(rows, key=_ow_rank):
        band = _tw_wait_band(row["lm"])
        if counts.get(band, 0) < limit_per_band:
            selected.append(row)
            counts[band] = counts.get(band, 0) + 1
    return selected


def _build_tw_window(store: dict[str, Any], dep: str, ret: str, cut: str, today: str) -> tuple[dict, dict]:
    before_dep = (date.fromisoformat(dep) - timedelta(days=1)).isoformat()
    after_dep = (date.fromisoformat(dep) + timedelta(days=1)).isoformat()
    before_ret = (date.fromisoformat(ret) - timedelta(days=1)).isoformat()
    after_ret = (date.fromisoformat(ret) + timedelta(days=1)).isoformat()
    outs, rets = {}, {}
    for hub in TW_MAIN_HUBS:
        ho, hr = [], []
        for gw in TW_GWS:
            if gw == "KHH" and hub not in KHH_HUBS:
                continue
            for d1, d2 in ((before_dep, dep), (dep, dep), (dep, after_dep)):
                if d1 > today and cfg.validate_window_date(d1) and cfg.validate_window_date(d2):
                    ho.extend(_build_tw_composite_legs(store["tw1"].get((gw, d1), []),
                        store["tw2"].get((gw, hub, d2), []), cfg.ORIGIN, hub))
            for r1, r2 in ((ret, ret), (before_ret, ret), (ret, after_ret)):
                if r1 > dep and cfg.validate_window_date(r1) and cfg.validate_window_date(r2) and r2 <= cut:
                    hr.extend(_build_tw_composite_legs(store["tw_ret1"].get((gw, hub, r1), []),
                        store["tw_ret2"].get((gw, r2), []), hub, cfg.ORIGIN))
        outs[hub] = _rank_tw_pool(ho, 8)
        rets[hub] = _rank_tw_pool([c for c in hr if c["leg"]["arr_date"] <= cut], 8)
    return outs, rets


def _tw_record(o: dict[str, Any], r: dict[str, Any], trip_type: str, tag: str, scraped_at: str) -> dict[str, Any]:
    o_leg, r_leg = o["leg"], r["leg"]
    dep, ret = o_leg["dep_date"], r_leg["dep_date"]
    o_tickets, r_tickets = o.get("booking_tickets") or [_ticket(o)], r.get("booking_tickets") or [_ticket(r)]
    bag_inc = bool(o["baggage_included"] and r["baggage_included"])
    addon, base = o["addon_hkd"] + r["addon_hkd"], o["total_4pax_base_hkd"] + r["total_4pax_base_hkd"]
    return fm.build_deal_record(o_leg, r_leg, {
        "trip_type": trip_type, "dep_date": dep, "ret_date": ret, "nights": fm.validate_trip_dates(dep, ret),
        "period_tag": tag, "base_4pax": base, "bag_inc": bag_inc, "addon": addon,
        "ota_provider": "Google Flights", "price_verified": "gf_ow_exact_sum",
        "booking_type": "separate_tickets", "booking_tickets": [*o_tickets, *r_tickets],
        "bag_detail": "Checked baggage included in the quoted fares." if bag_inc else f"Separate one-way tickets. Published baggage fee estimate HKD {addon}.",
        "source_name": "Google Flights HK (independently priced Taiwan split)",
        "booking_url": o_tickets[0]["url"], "out_url": o_tickets[0]["url"], "ret_url": r_tickets[0]["url"],
        "scraped_at": scraped_at,
    })


def _build_taiwan_splits(store: dict[str, Any], windows: list[tuple[str, str, str]], scraped_at: str) -> list[dict[str, Any]]:
    today = datetime.now(HK_TZ).date().isoformat()
    splits = []
    hub_pairs = [*((h, h, "split_mixed_airline") for h in TW_MAIN_HUBS),
                 *((o, r, "split_open_jaw") for o, r in TW_OJ_PAIRS)]
    for dep, ret, tag in windows:
        if dep <= today:
            continue
        xmas = tag.startswith("xmas_")
        cut = "2027-01-03" if (xmas or "2027-01-01" <= ret <= "2027-01-05") else (date.fromisoformat(ret) + timedelta(days=1)).isoformat()
        t_outs, t_rets = _build_tw_window(store, dep, ret, cut, today)
        cap = 22500 if xmas else 18500
        for o_hub, r_hub, trip_type in hub_pairs:
            d_outs = _direct_ow_pool(store["ow_out"].get((o_hub, dep), []), False, cut)
            d_rets = _direct_ow_pool(store["ow_ret"].get((r_hub, ret), []), True, min(ret, cut))
            o_tw, r_tw = t_outs.get(o_hub, []), t_rets.get(r_hub, [])
            directions = ((o_tw, d_rets, 1), (d_outs, r_tw, 1), (_rank_tw_pool(o_tw, 4), _rank_tw_pool(r_tw, 4), 3))
            splits.extend(_valid_tw_pairs(directions, trip_type, tag, cap, scraped_at))
    return splits


def _direct_ow_pool(pool: list[dict[str, Any]], is_return: bool, cut: str) -> list[dict[str, Any]]:
    return sorted((x for x in pool if x["stops"] == 0 and x["true_4pax_hkd"] <= 13500
                   and _is_safe_ow_leg(x, is_return, cut)), key=_ow_rank)[:6]


def _valid_tw_pairs(directions: tuple, trip_type: str, tag: str, cap: int, scraped_at: str) -> Iterator[dict[str, Any]]:
    for o_pool, r_pool, min_nights in directions:
        for o in o_pool:
            for r in r_pool:
                if o["true_4pax_hkd"] + r["true_4pax_hkd"] > cap:
                    continue
                if (date.fromisoformat(r["date"]) - date.fromisoformat(o["date"])).days < min_nights:
                    continue
                if fm.elapsed_minutes(r["leg"], o["leg"]) >= 0:
                    continue
                record = _tw_record(o, r, trip_type, tag, scraped_at)
                if record["school_safe_arrival"] and record["school_safe_jan3"]:
                    yield record
