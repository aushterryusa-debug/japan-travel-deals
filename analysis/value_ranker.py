"""Cross-match live family flight and 4-OTA Japanese hotel deals into ranked Japan trip packages."""

from __future__ import annotations

from datetime import date, datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any

from analysis.chubu_hokuriku_spots import EXTRA_CATALOG_SPOTS
from analysis.dashboard_builder import is_school_safe_flight, pool_multiwindow_packages, write_standalone_html
from analysis.hirayu_audit_builder import write_hirayu_audit_html
from analysis.hotel_deduper import assign_canonical_ids, deduplicate_hotels, normalize_hotel_pricing
from analysis.nearby_spots import (
    annotate_hotels_with_nearby, compact_spot_media, enrich_hotels_with_photos,
    enrich_map_regions, enrich_yuru_spots, load_verified_photos, load_verified_spot_media,
)
from analysis.onsen_taxonomy import annotate_hotels_with_taxonomy, build_ikyu_taxonomy_summary
from analysis.ski_map_builder import write_standalone_ski_map
from analysis.ski_onsen_resorts_b import SKI_ONSEN_RESORTS, write_ski_onsen_kml
from analysis.transit_planner import YURU_CAMP_SPOTS, annotate_hotels_with_transit, build_map_regions, build_multi_onsen_routes
from scrapers.config import (
    CARRIER_BAGGAGE_ESTIMATES, DATA_DIR, EVIDENCE_DIR, FX_SOURCE, FX_TIMESTAMP,
    JPY_TO_HKD, ORIGIN, PARTY, PROJECT_ROOT, WINDOW_END, WINDOW_START, load_json, save_json, validate_window_date,
)
from scrapers.ikyu_onsen_areas import resolve_scenic_area

logger = logging.getLogger(__name__)
HUB_TO_CITIES: dict[str, tuple[str, ...]] = {
    "NRT": ("Tokyo", "Nagano"), "HND": ("Tokyo", "Nagano"), "KIX": ("Osaka", "Kyoto"), "NGO": ("Nagoya", "Nagano"),
    "KMQ": ("Nagoya", "Kyoto", "Nagano"), "TOY": ("Nagoya", "Nagano"), "FUK": ("Fukuoka",), "CTS": ("Sapporo",),
    "OKA": ("Okinawa (Naha)",), "TAK": ("Osaka", "Kyoto"), "SDJ": ("Tokyo", "Nagano"),
}
CITY_CODES: dict[str, str] = {"Tokyo": "TYO", "Osaka": "OSA", "Kyoto": "KYO", "Nagoya": "NGO", "Nagano": "NGN", "Fukuoka": "FUK", "Sapporo": "SAP", "Okinawa (Naha)": "OKA"}
HOTEL_SOURCE_FILES: tuple[str, ...] = ("hotels_rakuten.json", "hotels_ikyu.json", "hotels_jtb.json", "hotels_jalan.json")
_BAD_HOTEL_MARKERS: tuple[str, ...] = ("dormitory", "ドミトリー", "capsule", "カプセル", "女性専用", "男性専用", "前往網站", "rakuten travel", "anshin oyado", "安心お宿")
_SHIMODA_IZU_KWS: tuple[str, ...] = ("下田", "白浜海岸", "爪木崎", "伊豆急", "伊豆白浜", "レスポ白浜", "蓮台寺", "稲取", "河津", "熱川")
_FUKUI_AWARA_KWS: tuple[str, ...] = ("あわら", "芦原", "三国", "東尋坊", "福井", "越前", "丸岡")
_HOKURIKU_AREAS = frozenset({"kaga_wakura_awara", "hidatakayama_okuhida", "gero", "hakuba_azumino", "yudanaka_nozawa_bessho", "matsumoto_shirahone"})
_HOKURIKU_ZONES = frozenset({"NGO_KAGA_WAKURA", "NGO_TAKAYAMA", "NGO_GERO", "NGN_HAKUBA_AZUMINO"})
_HOKURIKU_KWS = ("金沢", "金澤", "加賀", "山代", "山中温泉", "片山津", "粟津", "小松", "あわら", "芦原", "福井", "越前", "和倉", "能登", "富山", "宇奈月", "氷見", "砺波", "高岡", "黒部", "高山", "飛騨", "飛驒", "白川")
_NON_HOKURIKU_CITIES = frozenset({"Sapporo", "Tokyo", "Fukuoka", "Okinawa (Naha)"})
_NON_HOKURIKU_MACROS = frozenset({"HOKKAIDO", "KYUSHU", "OKINAWA_RESORT", "KANTO_IZU"})
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
MATCHED_JSON_PATH = DATA_DIR / "matched_packages.json"
SCREENSHOT_CAPTIONS: dict[str, str] = {
    "rakuten_jp_inputcode_titiger2026.png": "Rakuten JP RaCoupon rejecting TITIGER2026 (14 or 16 chars required).",
    "rakuten_blackfriday_202611.png": "Rakuten Travel HK Black Friday 10% to 25% off campaign page.",
    "rakuten_hkg_en-us_blocked.png": "Rakuten Travel HK EN automated rerun Akamai restriction page.",
    "rakuten_hkg_zh-hk_blocked.png": "Rakuten Travel HK ZH automated rerun Akamai restriction page.",
    "rakuten_twn_zh-tw_blocked.png": "Rakuten Travel TW ZH automated rerun Akamai restriction page.",
    "rakuten_jp_inputcode_rttiger2610.png": "Rakuten JP RaCoupon rejecting RTTIGER2610 (14 or 16 chars required).",
    "rakuten_jp_rsvinput_coupon_rttiger2610.png": "Rakuten JP checkout showing pre-acquired RaCoupon radio selection only.",
    "rakuten_jp_coupon_portal_rttiger2610.png": "Rakuten Travel JP RaCoupon portal active offers (no RTTIGER2610).",
    "rakuten_jpn_ja_jp_rttiger2610.png": "Rakuten global jpn/ja-jp locale redirecting to usa/en-us.",
    "rakuten_hkg_zh-hk_checkout_rttiger2610.png": "Rakuten Travel HK checkout rejecting RTTIGER2610 as expired (HTTP 410).",
    "rakuten_twn_blackfriday_202611_rttiger2610.png": "Rakuten Travel TW Black Friday 10% to 25% off campaign page.",
}
_PKG_FLIGHT_KEYS = (
    "deal_id", "trip_type", "origin", "outbound_dest", "return_origin", "outbound_date", "return_date",
    "outbound_arrival_date", "return_arrival_date", "nights", "period_tag", "outbound_airline", "return_airline",
    "outbound_operating_airline", "return_operating_airline", "is_codeshare", "outbound_is_codeshare", "return_is_codeshare",
    "outbound_flight_numbers", "return_flight_numbers", "outbound_dep_time", "outbound_arr_time", "outbound_arr_day_offset",
    "return_dep_time", "return_arr_time", "return_arr_day_offset", "outbound_stops", "return_stops", "outbound_duration",
    "return_duration", "outbound_layover_airports", "return_layover_airports", "outbound_layover_zh", "return_layover_zh",
    "max_layover_mins", "layover_zh", "transit_category", "taiwan_sleepover", "return_next_day_arrival",
    "long_layover_trap", "school_safe_arrival", "school_safe_jan3", "ota_provider", "baggage_included", "baggage_note_zh",
    "baggage_detail", "est_family_baggage_addon_hkd", "total_4pax_base_hkd", "true_total_4pax_hkd",
    "route_median_4pax_hkd", "discount_vs_median_pct", "deep_value_score", "source_name", "booking_url",
    "outbound_booking_url", "return_booking_url", "outbound_second_url", "return_second_url", "official_airline_url", "return_official_airline_url",
    "google_flights_url", "price_verified", "outbound_leg", "return_leg", "scraped_at",
)
_PKG_HOTEL_KEYS = (
    "deal_id", "canonical_id", "primary_source", "stay_type", "scenic_area", "hotel_name", "city", "area",
    "ikyu_macro_id", "ikyu_macro_zh", "ikyu_area_id", "ikyu_area_zh", "ikyu_onsen_url", "checkin", "checkout", "nights",
    "period", "period_bucket", "room_type", "child_policy_note", "list_total_jpy", "net_jpy", "list_total_hkd",
    "rakuten_total_jpy", "rakuten_total_hkd", "per_night_hkd", "coupon_applied", "post_coupon_total_hkd",
    "benchmark_source", "benchmark_total_hkd", "savings_vs_benchmark_pct", "deep_value_score", "rating", "review_count",
    "booking_url", "official_website_url", "official_website_direct", "google_hotels_url", "booking_com_url", "jalan_url",
    "transit", "photo_url", "photos", "nearby_spots",
)


def _parse_iso(date_str: str) -> date:
    if not validate_window_date(date_str):
        raise ValueError(f"Date {date_str!r} is outside {WINDOW_START}..{WINDOW_END}")
    return date.fromisoformat(date_str)


def _normalize_hotel(hotel: dict[str, Any], fx_rate: float = JPY_TO_HKD) -> dict[str, Any]:
    """Ensure required multi-source, stay-type, and FX-parity fields exist on a hotel record."""
    norm = normalize_hotel_pricing(hotel, fx_rate)
    norm["primary_source"] = str(norm.get("primary_source") or "Rakuten Travel JP")
    stay = str(norm.get("stay_type") or "city").strip()
    norm["stay_type"] = stay if stay in ("city", "onsen_scenic") else "city"
    norm["scenic_area"] = str(norm.get("scenic_area") or "").strip()
    return norm


def merge_hotel_sources(data_dir: Path = DATA_DIR) -> dict[str, Any]:
    """Merge per-OTA hotel JSON files (Rakuten, Ikyu, JTB, Jalan, Booking.com) into hotels_deals.json."""
    hotels_path = data_dir / "hotels_deals.json"
    active_fx = float(JPY_TO_HKD or 0.04937)
    existing = [data_dir / name for name in HOTEL_SOURCE_FILES if (data_dir / name).is_file()]
    if not existing:
        raw = load_json(hotels_path)
        deals = [_normalize_hotel(h, active_fx) for h in raw.get("deals", [])]
        return {**raw, "fx_rate_jpy_to_hkd": active_fx, "total_deals": len(deals), "deals": deals}

    merged_status, timestamps, best_by_key = {}, [], {}
    for src_path in existing:
        payload = load_json(src_path)
        if ts := str(payload.get("scrape_timestamp") or ""):
            timestamps.append(ts)
        merged_status.update(payload.get("sources_status") or {})
        for raw_deal in payload.get("deals", []):
            deal = _normalize_hotel(raw_deal, active_fx)
            key = (deal["primary_source"], str(deal.get("hotel_name") or "").strip(), str(deal.get("checkin") or ""), str(deal.get("checkout") or ""))
            prev = best_by_key.get(key)
            if prev is None or float(deal.get("deep_value_score") or 0.0) > float(prev.get("deep_value_score") or 0.0):
                best_by_key[key] = deal
    merged_deals = sorted(best_by_key.values(), key=lambda d: (-float(d.get("deep_value_score") or 0.0), float(d.get("post_coupon_total_hkd") or 0.0)))
    used_ids: set[str] = set()
    for idx, deal in enumerate(merged_deals, start=1):
        did = str(deal.get("deal_id") or f"HTL-M-{idx:03d}")
        if did in used_ids:
            did = f"{did}-{idx:02d}"
            deal["deal_id"] = did
        used_ids.add(did)
    return {
        "scrape_timestamp": max(timestamps) if timestamps else datetime.now(timezone.utc).isoformat(),
        "window_start": WINDOW_START, "window_end": WINDOW_END, "party": PARTY,
        "fx_rate_jpy_to_hkd": active_fx, "sources_status": merged_status,
        "total_deals": len(merged_deals), "deals": merged_deals,
    }


def _compute_date_alignment(
    flight_out: str, flight_ret: str, hotel_in: str, hotel_out: str, hotel_nights: int
) -> dict[str, Any] | None:
    """Match hotels overlapping all Xmas comparison windows and off-peak dates cleanly."""
    f_out, f_ret = _parse_iso(flight_out), _parse_iso(flight_ret)
    h_in, h_out = _parse_iso(hotel_in), _parse_iso(hotel_out)
    is_xmas = date(2026, 12, 20) <= f_out <= date(2026, 12, 26)
    overlap_nights = max(0, (min(f_ret, h_out) - max(f_out, h_in)).days)
    if overlap_nights < 1:
        return None
    checkin_off, checkout_off = abs((h_in - f_out).days), abs((h_out - f_ret).days)
    flight_nights = (f_ret - f_out).days
    base = {"overlap_nights": overlap_nights, "checkin_offset_days": checkin_off, "checkout_offset_days": checkout_off, "window_gap_days": 0}
    if h_in == f_out and h_out == f_ret:
        note = f"Exact full stay: flight {flight_out}..{flight_ret} matches hotel {hotel_in}..{hotel_out} ({hotel_nights} nights)."
        return {**base, "status": "exact_overlap", "label": f"Exact {hotel_nights}-night full stay", "date_gap_days": 0, "date_alignment_note": note}
    if h_in >= f_out and h_out <= f_ret and (overlap_nights >= 2 or is_xmas):
        unmatched = max(0, flight_nights - hotel_nights)
        note = f"Contained stay ({hotel_in}..{hotel_out}, {hotel_nights} nights) inside {flight_out}..{flight_ret} ({flight_nights} nights); {unmatched} night(s) for second hotel."
        return {**base, "status": "contained_stay", "label": f"{hotel_nights} of {flight_nights} flight nights covered", "date_gap_days": unmatched, "date_alignment_note": note}
    xmas_near = is_xmas and h_in >= date(2026, 12, 20) and h_out <= date(2027, 1, 4) and overlap_nights >= 4 and (f_out - h_in).days <= 2 and (h_out - f_ret).days <= 2
    if xmas_near or (not is_xmas and overlap_nights >= 2 and checkin_off <= 3 and checkout_off <= 3):
        gap = max(checkin_off, checkout_off)
        note = f"Partial overlap ({overlap_nights} shared nights, offset <= {gap}d) between flight {flight_out}..{flight_ret} and hotel {hotel_in}..{hotel_out}."
        return {**base, "status": "partial_overlap", "label": f"{overlap_nights} nights overlap", "date_gap_days": gap, "date_alignment_note": note}
    return None


def _is_hokuriku_hotel(hotel: dict[str, Any]) -> bool:
    if str(hotel.get("city") or "") in _NON_HOKURIKU_CITIES or str(hotel.get("ikyu_macro_id") or "") in _NON_HOKURIKU_MACROS:
        return False
    if str(hotel.get("ikyu_area_id") or "") in _HOKURIKU_AREAS:
        return True
    if str((hotel.get("transit") or {}).get("zone_id") or "") in _HOKURIKU_ZONES:
        return True
    hay = f"{hotel.get('hotel_name', '')} {hotel.get('area', '')} {hotel.get('scenic_area', '')}"
    return any(kw in hay for kw in _HOKURIKU_KWS)


def _hub_match_info(flight: dict[str, Any], hotel: dict[str, Any]) -> tuple[str, str] | None:
    """Return (matched_hub_leg, hub_note) supporting KMQ/TOY Hokuriku and NGO<->TYO open-jaw corridors."""
    out_dest, ret_orig = str(flight.get("outbound_dest") or ""), str(flight.get("return_origin") or "")
    hotel_city = str(hotel.get("city") or "")
    if ((out_dest == "NGO" and ret_orig in ("NRT", "HND")) or (out_dest in ("NRT", "HND") and ret_orig == "NGO")) and hotel_city in ("Nagano", "Nagoya", "Tokyo"):
        return "ngo_tyo_open_jaw", f"{out_dest} 入 · {ret_orig} 走 順路跨區線，串連 {hotel_city} 免走回頭路。"
    out_hok, ret_hok = out_dest in ("KMQ", "TOY"), ret_orig in ("KMQ", "TOY")
    if out_hok or ret_hok:
        is_hok_stay = _is_hokuriku_hotel(hotel)
        if out_hok and ret_hok:
            return ("roundtrip_hub", f"{out_dest} 北陸直達金澤/加賀/富山/高山溫泉圈。") if is_hok_stay else None
        other = ret_orig if out_hok else out_dest
        if is_hok_stay or hotel_city in HUB_TO_CITIES.get(other, ()):
            return "hokuriku_open_jaw", f"{out_dest} 入 · {ret_orig} 走 北陸跨區順路線，免走回頭路。"
        return None
    out_match, ret_match = hotel_city in HUB_TO_CITIES.get(out_dest, ()), hotel_city in HUB_TO_CITIES.get(ret_orig, ())
    if not out_match and not ret_match:
        return None
    if out_match and ret_match:
        return "roundtrip_hub", f"Both arrival ({out_dest}) and departure ({ret_orig}) serve {hotel_city}."
    leg = "outbound_hub" if out_match else "return_hub"
    return leg, f"Open-jaw {out_dest}/{ret_orig} serves {hotel_city}."


def _compute_package_score(
    flight_score: float, hotel_score: float, alignment: dict[str, Any], matched_hub_leg: str, transit_penalty: float = 0.0, school_safe: bool = True
) -> float:
    """Calculate 0-100 composite score prioritizing school-safe arrivals, date alignment, and transit convenience."""
    ov, st = int(alignment["overlap_nights"]), str(alignment["status"])
    align_pts = 15.0 if st == "exact_overlap" else (round(9.5 + 3.5 * (ov / max(1, ov + int(alignment["date_gap_days"]))), 1) if st == "contained_stay" else (9.0 if ov >= 3 else 6.5))
    hub_penalty = -1.5 if matched_hub_leg in ("ngo_tyo_open_jaw", "hokuriku_open_jaw") else (0.0 if matched_hub_leg == "roundtrip_hub" else 3.5)
    safe_adj = 2.0 if school_safe else -18.0
    return round(max(0.0, min(100.0, (0.45 * flight_score) + (0.40 * hotel_score) + align_pts + safe_adj - hub_penalty - transit_penalty)), 1)


def _build_pricing(flight: dict[str, Any], hotel: dict[str, Any], fx_rate: float) -> dict[str, Any]:
    """Compute base, baggage-adjusted, post-coupon, and benchmark savings totals."""
    f_base, f_bag = float(flight["total_4pax_base_hkd"]), float(flight["est_family_baggage_addon_hkd"])
    f_true, f_med = float(flight["true_total_4pax_hkd"]), float(flight["route_median_4pax_hkd"])
    h_norm = normalize_hotel_pricing(hotel, fx_rate)
    h_base = float(h_norm.get("list_total_hkd") or h_norm.get("rakuten_total_hkd") or h_norm["post_coupon_total_hkd"])
    h_base_jpy = int(h_norm.get("list_total_jpy") or h_norm.get("rakuten_total_jpy") or h_norm["net_jpy"])
    h_net_jpy, h_post, h_bench = int(h_norm["net_jpy"]), float(h_norm["post_coupon_total_hkd"]), float(h_norm.get("benchmark_total_hkd") or h_norm["post_coupon_total_hkd"])
    comb_base, comb_true, comb_bench = round(f_base + h_post, 2), round(f_true + h_post, 2), round(f_med + h_bench, 2)
    comb_save = round(comb_bench - comb_true, 2)
    return {
        "flight_base_hkd": round(f_base, 2), "flight_baggage_est_hkd": round(f_bag, 2), "flight_true_hkd": round(f_true, 2),
        "hotel_rakuten_base_hkd": round(h_base, 2), "hotel_rakuten_base_jpy": h_base_jpy, "hotel_net_jpy": h_net_jpy,
        "hotel_post_coupon_hkd": round(h_post, 2), "hotel_coupon_savings_hkd": round(h_base - h_post, 2),
        "combined_base_no_bag_hkd": comb_base, "combined_true_hkd": comb_true,
        "combined_base_no_bag_jpy": round(comb_base / fx_rate), "combined_true_jpy": round(comb_true / fx_rate),
        "flight_vs_median_savings_hkd": round(f_med - f_true, 2), "hotel_vs_benchmark_savings_hkd": round(h_bench - h_post, 2),
        "combined_benchmark_hkd": comb_bench, "combined_benchmark_savings_hkd": comb_save,
        "combined_benchmark_savings_pct": round((comb_save / comb_bench) * 100.0, 1) if comb_bench > 0 else 0.0,
    }


def _pick_fields(src: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {k: src[k] for k in keys if k in src}


def _build_package(flight: dict[str, Any], hotel: dict[str, Any], fx_rate: float) -> dict[str, Any] | None:
    """Combine one compatible flight and hotel pair into a ranked package record."""
    city = str(hotel.get("city") or "")
    if (hub_info := _hub_match_info(flight, hotel)) is None:
        return None
    try:
        alignment = _compute_date_alignment(str(flight["outbound_date"]), str(flight["return_date"]), str(hotel["checkin"]), str(hotel["checkout"]), int(hotel["nights"]))
    except ValueError as exc:
        logger.warning("Skipping out-of-window pair (%s, %s): %s", flight.get("deal_id"), hotel.get("deal_id"), exc)
        return None
    if alignment is None:
        return None
    matched_hub_leg, hub_note = hub_info
    t_penalty, safe_flt = float((hotel.get("transit") or {}).get("penalty_pts") or 0.0), is_school_safe_flight(flight)
    return {
        "package_id": f"PKG-{CITY_CODES.get(city, 'JP')}-{flight['deal_id']}-{hotel['deal_id']}",
        "city": city, "matched_hub_leg": matched_hub_leg, "hub_match_note": hub_note,
        "package_value_score": _compute_package_score(float(flight["deep_value_score"]), float(hotel["deep_value_score"]), alignment, matched_hub_leg, t_penalty, safe_flt),
        "date_alignment": alignment, "pricing": _build_pricing(flight, hotel, fx_rate),
        "flight": _pick_fields(flight, _PKG_FLIGHT_KEYS), "hotel": _normalize_hotel(_pick_fields(hotel, _PKG_HOTEL_KEYS), fx_rate),
    }


def _normalize_rakuten_screenshots(rakuten_data: dict[str, Any]) -> dict[str, Any]:
    """Attach relative dashboard image paths while preserving original metadata."""
    normalized, items, seen = dict(rakuten_data), [], set()
    for raw_path in rakuten_data.get("screenshots", []):
        filename = Path(str(raw_path).replace("\\", "/")).name
        if not filename or filename in seen:
            continue
        seen.add(filename)
        items.append({
            "filename": filename, "relative_src": f"../reports/evidence/{filename}",
            "available": "true" if (EVIDENCE_DIR / filename).is_file() else "false",
            "caption": SCREENSHOT_CAPTIONS.get(filename, f"Rakuten verification screenshot: {filename}"),
        })
    normalized["evidence_items"] = items
    return normalized


def _summarize_packages(packages: list[dict[str, Any]], flights_count: int, hotels: list[dict[str, Any]]) -> dict[str, Any]:
    """Build aggregate counts by OTA source, stay type, and city for matched_packages.json."""
    best_per_city: dict[str, str] = {}
    for pkg in packages:
        best_per_city.setdefault(pkg["city"], pkg["package_id"])
    cheapest = min(packages, key=lambda p: p["pricing"]["combined_true_hkd"]) if packages else None
    highest_sav = max(packages, key=lambda p: p["pricing"]["combined_benchmark_savings_hkd"]) if packages else None
    onsen_cnt = sum(1 for h in hotels if h.get("stay_type") == "onsen_scenic")
    h_cnt = lambda src: sum(1 for h in hotels if h.get("primary_source") == src)  # noqa: E731
    p_cnt = lambda src: sum(1 for p in packages if p["hotel"]["primary_source"] == src)  # noqa: E731
    return {
        "total_packages": len(packages), "flights_count": flights_count, "hotels_count": len(hotels), "nearest_window_count": 0,
        "exact_or_contained_count": sum(1 for p in packages if p["date_alignment"]["status"] in ("exact_overlap", "contained_stay")),
        "partial_overlap_count": sum(1 for p in packages if p["date_alignment"]["status"] == "partial_overlap"),
        "rakuten_hotels_count": h_cnt("Rakuten Travel JP"), "ikyu_hotels_count": h_cnt("Ikyu.com"),
        "jtb_hotels_count": h_cnt("JTB Japan"), "jalan_hotels_count": h_cnt("Jalan.net"), "booking_hotels_count": h_cnt("Booking.com"),
        "onsen_hotels_count": onsen_cnt, "city_hotels_count": len(hotels) - onsen_cnt,
        "multi_ota_hotels_count": sum(1 for h in hotels if len(h.get("ota_sources") or []) > 1),
        "ikyu_packages_count": p_cnt("Ikyu.com"), "jtb_packages_count": p_cnt("JTB Japan"),
        "jalan_packages_count": p_cnt("Jalan.net"), "booking_packages_count": p_cnt("Booking.com"),
        "onsen_packages_count": sum(1 for p in packages if p["hotel"]["stay_type"] == "onsen_scenic"),
        "cities_covered": sorted({p["city"] for p in packages}), "best_per_city": best_per_city,
        "top_package_id": packages[0]["package_id"] if packages else None,
        "lowest_combined_true_hkd": cheapest["pricing"]["combined_true_hkd"] if cheapest else None,
        "highest_benchmark_savings_hkd": highest_sav["pricing"]["combined_benchmark_savings_hkd"] if highest_sav else None,
    }


def _sanitize_raw_hotel(h: dict[str, Any], fx_rate: float) -> dict[str, Any] | None:
    if str(h.get("primary_source") or "") == "Booking.com":
        return None
    hay_low = f"{h.get('hotel_name', '')} {h.get('room_type', '')}".lower()
    if any(bad in hay_low for bad in _BAD_HOTEL_MARKERS):
        return None
    norm = _normalize_hotel(h, fx_rate)
    if norm["stay_type"] == "onsen_scenic":
        loc_txt = f"{norm.get('hotel_name', '')} {norm.get('area', '')}"
        if norm.get("city") == "Nagoya" and any(k in loc_txt for k in _SHIMODA_IZU_KWS):
            norm["city"] = "Tokyo"
        elif norm.get("city") == "Kyoto" and any(k in loc_txt for k in _FUKUI_AWARA_KWS):
            norm["city"] = "Nagoya"
        norm["scenic_area"] = resolve_scenic_area("onsen_scenic", norm["scenic_area"], loc_txt)
    return norm


def _prepare_raw_hotels(
    hotels_data: dict[str, Any], today_s: str, verified_photos: dict[str, Any], fx_rate: float = JPY_TO_HKD
) -> list[dict[str, Any]]:
    filtered = [
        clean for h in hotels_data.get("deals", [])
        if str(h.get("checkin", "")) >= today_s and validate_window_date(str(h.get("checkin", ""))) and validate_window_date(str(h.get("checkout", "")))
        and (clean := _sanitize_raw_hotel(h, fx_rate)) is not None
    ]
    base = enrich_hotels_with_photos(annotate_hotels_with_nearby(annotate_hotels_with_transit(filtered)), verified_photos)
    return assign_canonical_ids(annotate_hotels_with_taxonomy(base))


def _assemble_payloads(
    flights_data: dict[str, Any], hotels_data: dict[str, Any],
    rakuten_data: dict[str, Any], ctx: dict[str, Any], fx_rate: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    generated_at = datetime.now(timezone.utc).isoformat()
    flights_deals, hotels_deals = flights_data["deals"], hotels_data["deals"]
    packages, ikyu_taxonomy = ctx["packages"], ctx["ikyu_taxonomy"]
    map_regions, multi_onsen_routes, yuru_spots = ctx["map_regions"], ctx["multi_onsen_routes"], ctx["yuru_spots"]
    raw_quotes_count = ctx["raw_quotes_count"]
    matched_payload: dict[str, Any] = {
        "generated_at": generated_at, "window_start": WINDOW_START, "window_end": WINDOW_END, "origin": ORIGIN, "party": PARTY,
        "fx": {"jpy_to_hkd": fx_rate, "fx_timestamp": FX_TIMESTAMP, "fx_source": FX_SOURCE},
        "baggage_estimate_note": "LCC checked baggage add-ons (2x20kg family estimate) use CARRIER_BAGGAGE_ESTIMATES published standard fees; base fares and FSC baggage inclusion reflect live quotes.",
        "scoring_formula": "package_value_score (0-100) = 0.45 * flight_deep_value_score + 0.40 * hotel_deep_value_score + date_alignment_pts - open_jaw_penalty",
        "sources_status": {
            "flights": flights_data.get("sources_status", {}), "hotels": hotels_data.get("sources_status", {}),
            "rakuten_coupon": {"code_tested": rakuten_data.get("code_tested"), "status": rakuten_data.get("status"), "tested_at": rakuten_data.get("tested_at")},
        },
        "summary": {**_summarize_packages(packages, len(flights_deals), hotels_deals), "raw_quotes_count": raw_quotes_count, "populated_onsen_subareas": ikyu_taxonomy["populated_onsen_subareas"], "multi_onsen_routes_count": len(multi_onsen_routes)},
        "ikyu_taxonomy": ikyu_taxonomy, "map_regions": map_regions, "multi_onsen_routes": multi_onsen_routes, "yuru_camp_spots": yuru_spots, "ski_onsen_resorts": list(SKI_ONSEN_RESORTS), "packages": packages,
    }
    bundle_payload: dict[str, Any] = {
        "generated_at": generated_at,
        "config": {"window_start": WINDOW_START, "window_end": WINDOW_END, "origin": ORIGIN, "party": PARTY, "jpy_to_hkd": fx_rate, "fx_timestamp": FX_TIMESTAMP, "fx_source": FX_SOURCE, "carrier_baggage_estimates": CARRIER_BAGGAGE_ESTIMATES},
        "matched_packages": matched_payload, "flights": flights_data, "hotels": hotels_data,
        "ikyu_taxonomy": ikyu_taxonomy, "raw_quotes_count": raw_quotes_count,
        "map_regions": map_regions, "multi_onsen_routes": multi_onsen_routes, "yuru_camp_spots": yuru_spots, "ski_onsen_resorts": list(SKI_ONSEN_RESORTS),
        "spot_media": ctx["spot_media"], "extra_spots": EXTRA_CATALOG_SPOTS,
        "rakuten_coupon_test": _normalize_rakuten_screenshots(rakuten_data),
    }
    return matched_payload, bundle_payload


def build_matched_packages() -> tuple[dict[str, Any], dict[str, Any]]:
    """Merge all 5 hotel OTA files + Flight Sources 1+2, build ranked packages, and deduplicate unique stays."""
    flights_data = load_json(DATA_DIR / "flights_deals.json")
    hotels_data = merge_hotel_sources(DATA_DIR)
    rakuten_data = load_json(DATA_DIR / "rakuten_coupon_test.json")
    verified_photos = load_verified_photos(DATA_DIR)
    spot_media = compact_spot_media(load_verified_spot_media(DATA_DIR))

    today_s = date.today().isoformat()
    fx_rate = float(JPY_TO_HKD or hotels_data.get("fx_rate_jpy_to_hkd") or 0.04937)
    flights_deals = [
        f for f in flights_data.get("deals", [])
        if str(f.get("outbound_date", "")) >= today_s and validate_window_date(str(f.get("outbound_date", ""))) and validate_window_date(str(f.get("return_date", "")))
    ]
    raw_quotes = _prepare_raw_hotels(hotels_data, today_s, verified_photos, fx_rate)
    hotels_deals = deduplicate_hotels(raw_quotes, fx_rate=fx_rate)
    ikyu_taxonomy = build_ikyu_taxonomy_summary(hotels_deals)
    map_regions = enrich_map_regions(build_map_regions(hotels_deals), verified_photos)
    yuru_spots = enrich_yuru_spots(YURU_CAMP_SPOTS, verified_photos)
    multi_onsen_routes = build_multi_onsen_routes(flights_deals, hotels_deals)
    flights_data = {**flights_data, "deals_count": len(flights_deals), "deals": flights_deals}
    hotels_data = {**hotels_data, "raw_quotes_count": len(raw_quotes), "total_deals": len(hotels_deals), "ikyu_taxonomy": ikyu_taxonomy, "deals": hotels_deals}
    save_json(hotels_data, DATA_DIR / "hotels_deals.json")

    cid_to_primary = {str(h["canonical_id"]): str(h["deal_id"]) for h in hotels_deals}
    raw_packages = [pkg for flight in flights_deals for hotel in raw_quotes if (pkg := _build_package(flight, hotel, fx_rate)) is not None]
    for pkg in raw_packages:
        cid = str(pkg["hotel"].get("canonical_id") or "")
        pkg["hotel"]["primary_deal_id"] = cid_to_primary.get(cid, pkg["hotel"]["deal_id"])
    ctx = {
        "packages": pool_multiwindow_packages(raw_packages, max_safe=540, max_traps=56),
        "map_regions": map_regions, "multi_onsen_routes": multi_onsen_routes,
        "yuru_spots": yuru_spots, "ikyu_taxonomy": ikyu_taxonomy,
        "raw_quotes_count": len(raw_quotes), "spot_media": spot_media,
    }
    return _assemble_payloads(flights_data, hotels_data, rakuten_data, ctx, fx_rate)


def write_outputs() -> tuple[Path, Path]:
    """Write matched_packages.json, standalone single-file HTML apps, KML, and /ski-map."""
    matched_payload, bundle_payload = build_matched_packages()
    save_json(matched_payload, MATCHED_JSON_PATH)
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    index_path, _ = write_standalone_html(PROJECT_ROOT, matched_payload, bundle_payload)
    write_ski_onsen_kml(SKI_ONSEN_RESORTS, PROJECT_ROOT / "public" / "nagoya_north_ski_onsen_resorts.kml")
    write_standalone_ski_map(PROJECT_ROOT, SKI_ONSEN_RESORTS)
    write_hirayu_audit_html(PROJECT_ROOT)
    return MATCHED_JSON_PATH, index_path


def main() -> None:
    """Run value ranker and log package summary."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    json_path, js_path = write_outputs()
    s = load_json(json_path)["summary"]
    logger.info(
        "Generated %d packages from %d flights & %d hotels (Rakuten=%d, Ikyu=%d, JTB=%d, Jalan=%d, Booking=%d) -> %s & %s",
        s["total_packages"], s["flights_count"], s["hotels_count"], s["rakuten_hotels_count"],
        s["ikyu_hotels_count"], s["jtb_hotels_count"], s["jalan_hotels_count"], s["booking_hotels_count"], json_path, js_path,
    )


if __name__ == "__main__":
    main()
