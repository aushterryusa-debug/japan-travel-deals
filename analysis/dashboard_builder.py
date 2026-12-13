"""Compile standalone single-file HTML app with pre-rendered SSR fallback and inline bundle."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from typing import Any

from analysis.ski_onsen_resorts_b import render_ssr_ski_resorts
from analysis.ssr_cards import (
    nfkc,
    render_ssr_combos,
    render_ssr_coupons,
    render_ssr_flights,
    render_ssr_hero,
    render_ssr_hotels,
    render_ssr_routes,
    render_ssr_yurucamp,
)

HK_TZ = timezone(timedelta(hours=8))


def is_school_safe_flight(flight: dict[str, Any]) -> bool:
    """Return True when flight lands school-safe (keeping Taiwan overnight sleepovers landing <= Jan 3)."""
    is_tw_sleep = flight.get("transit_category") == "taiwan_overnight" or bool(flight.get("taiwan_sleepover"))
    is_xmas = str(flight.get("period_tag") or "").startswith("xmas_") or "2026-12-20" <= str(flight.get("outbound_date") or "") <= "2026-12-31"
    if is_xmas and flight.get("school_safe_jan3") is False:
        return False
    ret_d = str(flight.get("return_date") or "")
    arr_d = str(flight.get("return_arrival_date") or ret_d)
    if is_tw_sleep:
        if is_xmas:
            return flight.get("school_safe_arrival") is not False and (not arr_d or arr_d <= "2027-01-03")
        return flight.get("school_safe_arrival") is not False
    if flight.get("school_safe_arrival") is False:
        return False
    next_day = bool(flight.get("return_next_day_arrival")) or bool(arr_d and ret_d and arr_d > ret_d)
    lay_trap = bool(flight.get("long_layover_trap")) or int(flight.get("max_layover_mins") or 0) > 360
    return not next_day and not lay_trap


_XMAS_TAG_BUCKETS = {
    "xmas_23dec_03jan": "XMAS_03", "xmas_23dec_02jan": "XMAS_02",
    "xmas_22dec_02jan": "XMAS_22_02", "xmas_20dec_30dec": "XMAS_20_30", "xmas_24dec_03jan": "XMAS_24_03",
}
_XMAS_DATE_BUCKETS = {
    ("2026-12-23", "2027-01-03"): "XMAS_03", ("2026-12-23", "2027-01-02"): "XMAS_02",
    ("2026-12-22", "2027-01-02"): "XMAS_22_02", ("2026-12-20", "2026-12-30"): "XMAS_20_30",
    ("2026-12-24", "2027-01-03"): "XMAS_24_03",
}


def ui_flight_window(flight: dict[str, Any]) -> str:
    """Map a flight deal to its exact UI period selector key."""
    tag = str(flight.get("period_tag") or "")
    if tag in _XMAS_TAG_BUCKETS:
        return _XMAS_TAG_BUCKETS[tag]
    od, rd = str(flight.get("outbound_date") or ""), str(flight.get("return_date") or "")
    if (od, rd) in _XMAS_DATE_BUCKETS:
        return _XMAS_DATE_BUCKETS[(od, rd)]
    if od <= "2026-12-19":
        return "DEC_OFF"
    if od <= "2027-01-26":
        return "JAN_DIP"
    return "FEB_CNY" if od <= "2027-02-11" else "FEB_POST"


_TW_CARRIER_PATTERNS = (
    ("CI", ("china airlines", "mandarin", "中華航空", "華航", "ci", "ae")),
    ("BR", ("eva air", "uni air", "長榮", "br", "b7")),
    ("JX", ("starlux", "星宇", "jx")),
    ("IT", ("tigerair", "台灣虎航", "虎航", "it")),
)


def _tw_carrier_slots(f: dict[str, Any]) -> list[str]:
    names = f"{f.get('outbound_airline', '')} {f.get('return_airline', '')} {f.get('outbound_operating_airline', '')} {f.get('return_operating_airline', '')}".lower()
    fnums = f" {f.get('outbound_flight_numbers', '')} {f.get('return_flight_numbers', '')} ".lower()
    out: list[str] = []
    for code, kws in _TW_CARRIER_PATTERNS:
        if any(k in names for k in kws[:4]) or any(f" {p}" in fnums or f"+{p}" in fnums or f"/{p}" in fnums for p in kws[4:]):
            out.append(f"tw_air:{code}")
    return out


def _oj_corridor_key(f: dict[str, Any]) -> str:
    od, ro = str(f.get("outbound_dest") or ""), str(f.get("return_origin") or "")
    if od == ro:
        return "RT"
    if (od == "NGO" and ro == "KMQ") or (od == "KMQ" and ro == "NGO"):
        return "NGO_KMQ"
    if (od == "NGO" and ro in ("NRT", "HND")) or (od in ("NRT", "HND") and ro == "NGO"):
        return "NGO_TYO"
    return "HOKURIKU_OJ" if (od in ("KMQ", "TOY") or ro in ("KMQ", "TOY")) else "OTHER_OJ"


def _pkg_slots(pkg: dict[str, Any]) -> list[str]:
    h, f = pkg["hotel"], pkg["flight"]
    slots = [
        f"win:{ui_flight_window(f)}", f"city:{pkg['city']}:{h.get('stay_type', 'city')}",
        f"macro:{h.get('ikyu_macro_id', 'KANTO_IZU')}", f"ota:{h.get('primary_source', 'Rakuten')}",
        *_tw_carrier_slots(f),
    ]
    od, ro = f.get("outbound_dest"), f.get("return_origin")
    if (od == "NGO" and ro in ("NRT", "HND")) or (od in ("NRT", "HND") and ro == "NGO"):
        slots.append("ngo_tyo")
    if (od == "NGO" and ro == "KMQ") or (od == "KMQ" and ro == "NGO"):
        slots.append("ngo_kmq")
    if od in ("KMQ", "TOY") or ro in ("KMQ", "TOY"):
        slots.append("hokuriku")
    if f.get("transit_category") == "taiwan_overnight" or f.get("taiwan_sleepover"):
        slots.append("tw_sleep")
    return slots


def pool_multiwindow_packages(
    packages: list[dict[str, Any]], max_safe: int = 540, max_traps: int = 56
) -> list[dict[str, Any]]:
    """Keep top packages across all 9 flight windows, reserving signature open-jaw corridors first."""
    ordered = sorted(
        packages,
        key=lambda p: (
            0 if is_school_safe_flight(p["flight"]) else 1,
            0 if int(p["flight"].get("true_total_4pax_hkd") or 999999) <= 17000 else 1,
            int(p["flight"].get("true_total_4pax_hkd") or 999999),
            -float(p["package_value_score"]),
            -int(p["date_alignment"]["overlap_nights"]),
            float(p["pricing"]["combined_true_hkd"]),
        ),
    )
    best: dict[tuple[str, str, str, bool], dict[str, Any]] = {}
    for pkg in ordered:
        h, f = pkg["hotel"], pkg["flight"]
        cid = str(h.get("canonical_id") or h.get("deal_id") or "")
        best.setdefault((cid, ui_flight_window(f), _oj_corridor_key(f), is_school_safe_flight(f)), pkg)

    safe_pool = [p for k, p in best.items() if k[3]]
    trap_pool = sorted([p for k, p in best.items() if not k[3]], key=lambda p: (float(p["pricing"]["combined_true_hkd"]), -float(p["package_value_score"])))
    picked: list[dict[str, Any]] = []
    picked_ids: set[str] = set()
    counts: dict[str, int] = {}

    def _take(p: dict[str, Any]) -> None:
        picked.append(p)
        picked_ids.add(str(p["package_id"]))
        for s in _pkg_slots(p):
            counts[s] = counts.get(s, 0) + 1

    # Pass 1: Guarantee signature corridors across all windows (prevents cheap RT deals from starving NGO<->KMQ)
    prio_quotas = {"ngo_kmq": 42, "ngo_tyo": 36, "hokuriku": 36, "tw_sleep": 24, "tw_air:": 18}
    win_corridor_cnt: dict[tuple[str, str], int] = {}
    for p in safe_pool:
        if len(picked) >= max_safe:
            break
        slots = _pkg_slots(p)
        w = ui_flight_window(p["flight"])
        c = _oj_corridor_key(p["flight"])
        if win_corridor_cnt.get((w, c), 0) >= 12:
            continue
        if any(counts.get(s, 0) < next((v for k, v in prio_quotas.items() if s.startswith(k)), 0) for s in slots):
            _take(p)
            win_corridor_cnt[(w, c)] = win_corridor_cnt.get((w, c), 0) + 1

    # Pass 2: Fill general window / city / macro / OTA diversity quotas
    gen_quotas = {"win:": 30, "city:": 14, "macro:": 18, "ota:": 45}
    for p in safe_pool:
        if len(picked) >= max_safe:
            break
        if str(p["package_id"]) in picked_ids:
            continue
        if any(counts.get(s, 0) < next((v for k, v in gen_quotas.items() if s.startswith(k)), 0) for s in _pkg_slots(p)):
            _take(p)

    for p in safe_pool:
        if len(picked) >= max_safe:
            break
        if str(p["package_id"]) not in picked_ids:
            _take(p)

    safe_cids = {str(p["hotel"].get("canonical_id") or p["hotel"].get("deal_id") or "") for p in picked}
    trap_ordered = sorted(
        trap_pool,
        key=lambda p: (
            0 if str(p["hotel"].get("canonical_id") or p["hotel"].get("deal_id") or "") not in safe_cids else 1,
            float(p["pricing"]["combined_true_hkd"]),
            -float(p["package_value_score"]),
        ),
    )
    trap_win_counts: dict[str, int] = {}
    picked_traps: list[dict[str, Any]] = []
    for p in trap_ordered:
        w = ui_flight_window(p["flight"])
        if trap_win_counts.get(w, 0) < 12 and len(picked_traps) < max_traps:
            picked_traps.append(p)
            trap_win_counts[w] = trap_win_counts.get(w, 0) + 1

    picked.sort(key=lambda p: (-float(p["package_value_score"]), -int(p["date_alignment"]["overlap_nights"]), float(p["pricing"]["combined_true_hkd"])))
    final = picked + picked_traps
    for idx, p in enumerate(final, start=1):
        p["rank"] = idx
    return final


def _fmt_hkt(iso_str: Any) -> str:
    raw = str(iso_str or "").strip()
    if not raw:
        return "未知"
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(HK_TZ).strftime("%Y-%m-%d %H:%M HKT")
    except ValueError:
        return raw[:16]


_CLIENT_DROP_KEYS = frozenset({"photo_candidates", "ikyu_area_hint", "scraped_at", "child_policy_note", "same_period_ota_quotes"})
_ZONE_TRANSIT_KEYS = (
    "zone_label_zh", "lat", "lng", "from_city_route_zh", "from_airport_route_zh",
    "nearest_station_zh", "step1_trunk_zh", "step2_local_zh", "navitime_url", "navitime_hint_zh", "region_id",
    "from_city_mins", "from_airport_mins", "penalty_pts", "car_free_friendly", "transit_tier", "transit_badge_zh",
)


def _build_zone_transits(hotels: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    counts: dict[str, dict[str, dict[str, int]]] = {}
    val_map: dict[str, dict[str, dict[str, Any]]] = {}
    for h in hotels:
        tr = h.get("transit") or {}
        zid = str(tr.get("zone_id") or "")
        if not zid:
            continue
        zc = counts.setdefault(zid, {})
        zv = val_map.setdefault(zid, {})
        for k in _ZONE_TRANSIT_KEYS:
            if k in tr:
                sig = json.dumps(tr[k], ensure_ascii=False, sort_keys=True)
                kcounts = zc.setdefault(k, {})
                kcounts[sig] = kcounts.get(sig, 0) + 1
                zv.setdefault(k, {})[sig] = tr[k]
    return {
        zid: {k: val_map[zid][k][max(sigs, key=sigs.get)] for k, sigs in kmap.items() if sigs}
        for zid, kmap in counts.items()
    }


def _slim_transit(tr: dict[str, Any], zone_transits: dict[str, dict[str, Any]]) -> dict[str, Any]:
    zid = str(tr.get("zone_id") or "")
    base = zone_transits.get(zid) or {}
    return {k: v for k, v in tr.items() if k not in base or base[k] != v}


def _normalize_hotel_client(hotel: dict[str, Any], zone_transits: dict[str, dict[str, Any]]) -> dict[str, Any]:
    photos = list(hotel.get("photos") or [])
    photo_url = str(hotel.get("photo_url") or "").strip()
    if not photo_url and photos:
        first = photos[0]
        photo_url = str(first.get("url") if isinstance(first, dict) else first or "").strip()
    slim = {k: v for k, v in hotel.items() if k not in _CLIENT_DROP_KEYS}
    did = hotel.get("deal_id")
    for qk in ("ota_best_quotes", "period_quotes"):
        ql = slim.get(qk)
        items = ql if isinstance(ql, list) else (list(ql.values()) if isinstance(ql, dict) else [])
        if len(items) == 1 and isinstance(items[0], dict) and items[0].get("deal_id") == did:
            slim.pop(qk, None)
    if isinstance(slim.get("transit"), dict):
        slim["transit"] = _slim_transit(slim["transit"], zone_transits)
    return {
        **slim,
        "hotel_name": nfkc(hotel.get("hotel_name")),
        "room_type": nfkc(hotel.get("room_type")),
        "stay_type": str(hotel.get("stay_type") or "city"),
        "scenic_area": nfkc(hotel.get("scenic_area")),
        "photo_url": photo_url,
        "photos": photos,
        "nearby_spots": list(hotel.get("nearby_spots") or []),
    }


def _pkg_hotel_quote(h: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "deal_id", "primary_source", "checkin", "checkout", "nights", "period", "period_bucket", "room_type",
        "list_total_jpy", "net_jpy", "list_total_hkd", "coupon_applied", "per_night_hkd", "post_coupon_total_hkd",
        "benchmark_total_hkd", "benchmark_source", "savings_vs_benchmark_pct", "booking_url", "official_website_url",
        "official_website_direct", "google_hotels_url", "booking_com_url", "jalan_url",
    )
    return {k: h.get(k) for k in keys}


def build_compact_client_data(
    packages: list[dict[str, Any]], flights: list[dict[str, Any]], hotels: list[dict[str, Any]],
    fx_rate: float, generated_at: str, extras: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build deduplicated client payload for fast single-file inline loading."""
    compact_pkgs = [
        {
            "rank": p["rank"], "city": p["city"], "package_value_score": p["package_value_score"],
            "date_alignment": {k: p["date_alignment"][k] for k in ("status", "overlap_nights", "checkin_offset_days")},
            "pricing": {k: p["pricing"][k] for k in ("combined_true_hkd", "combined_base_no_bag_hkd", "combined_benchmark_hkd")},
            "flight_id": p["flight"]["deal_id"], "hotel_id": p["hotel"].get("primary_deal_id") or p["hotel"]["deal_id"],
            "hotel_canon_id": p["hotel"].get("canonical_id", ""),
            **({"hotel_quote": _pkg_hotel_quote(p["hotel"])} if p["hotel"].get("primary_deal_id") and p["hotel"]["primary_deal_id"] != p["hotel"]["deal_id"] else {}),
        }
        for p in packages
    ]
    zone_transits = _build_zone_transits(hotels)
    basemaps = {
        "gmap": {"url": os.environ.get("MAP_TILE_GMAP_URL", "https://mt1.google.com/vt/lyrs=m&hl=zh-TW&x={x}&y={y}&z={z}"), "opts": {"maxZoom": 20, "attribution": "Map data © Google"}},
        "gmap_terrain": {"url": os.environ.get("MAP_TILE_GMAP_TERRAIN_URL", "https://mt1.google.com/vt/lyrs=p&hl=ja&x={x}&y={y}&z={z}"), "opts": {"maxZoom": 20, "attribution": "Map data © Google (日本語地形図)"}},
        "street": {"url": os.environ.get("MAP_TILE_STREET_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png"), "opts": {"maxZoom": 19, "attribution": "© OpenStreetMap contributors"}},
        "gsi": {"url": os.environ.get("MAP_TILE_GSI_URL", "https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{x}/{y}.png"), "opts": {"minZoom": 5, "maxZoom": 18, "attribution": "国土地理院 (GSI Pale)"}},
    }
    return {
        "generated_at": generated_at, "fx_rate": fx_rate, "flights": flights,
        "hotels": [_normalize_hotel_client(h, zone_transits) for h in hotels],
        "packages": compact_pkgs, "zone_transits": zone_transits, "basemaps": basemaps, **(extras or {}),
    }


def _read_joined(paths: tuple[Path, ...]) -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in paths if p.is_file()).strip()


def _bundle_assets(project_root: Path) -> tuple[str, str, str]:
    dash_dir, leaflet_dir = project_root / "dashboard", project_root / "vendor" / "leaflet"
    css_text = _read_joined((
        leaflet_dir / "leaflet.css", dash_dir / "styles.css", dash_dir / "gallery_spots.css",
        dash_dir / "trip_puzzle.css", dash_dir / "flight_refresh.css",
    ))
    js_text = _read_joined((
        leaflet_dir / "leaflet.js", dash_dir / "gallery_spots.js", dash_dir / "onsen_catalog.js",
        dash_dir / "ski_onsen_map.js", dash_dir / "leaflet_map.js", dash_dir / "map_routes.js",
        dash_dir / "puzzle_spots.js", dash_dir / "app_enhancements.js", dash_dir / "flight_refresh_ui.js",
        dash_dir / "trip_puzzle.js", dash_dir / "app.js",
    ))
    return css_text, js_text, (dash_dir / "template.html").read_text(encoding="utf-8")


def _build_refresh_meta(
    generated_at: str, flt_ts: str, htl_ts: str, flights: list[Any], hotels: list[Any], packages: list[Any]
) -> dict[str, Any]:
    return {
        "generated_at_utc": generated_at, "generated_at_hkt": _fmt_hkt(generated_at),
        "flights_scraped_at_utc": flt_ts, "flights_scraped_at_hkt": _fmt_hkt(flt_ts),
        "hotels_scraped_at_utc": htl_ts, "hotels_scraped_at_hkt": _fmt_hkt(htl_ts),
        "flights_count": len(flights), "hotels_count": len(hotels), "packages_count": len(packages),
        "schedule_desc_zh": "每日 06:00 / 10:00 / 14:00 / 19:00 自動更新",
    }


def write_standalone_html(
    project_root: Path, matched_payload: dict[str, Any], bundle_payload: dict[str, Any]
) -> tuple[Path, Path]:
    """Compile dashboard/index.html, Japan_Deals_App.html, and public/index.html."""
    packages, flights, hotels = matched_payload["packages"], bundle_payload["flights"].get("deals", []), bundle_payload["hotels"].get("deals", [])
    routes, regions, yuru_spots = bundle_payload.get("multi_onsen_routes", []), bundle_payload.get("map_regions", []), bundle_payload.get("yuru_camp_spots", [])
    spot_media, extra_spots, rakuten_data = bundle_payload.get("spot_media", {}), bundle_payload.get("extra_spots", []), bundle_payload["rakuten_coupon_test"]
    fx_rate, generated_at = float(matched_payload["fx"]["jpy_to_hkd"]), str(matched_payload["generated_at"])
    css_text, js_text, tpl = _bundle_assets(project_root)

    flt_ts, htl_ts = str(bundle_payload["flights"].get("scrape_timestamp") or ""), str(bundle_payload["hotels"].get("scrape_timestamp") or "")
    latest_ts = max(flt_ts, htl_ts) or generated_at
    refresh_meta = _build_refresh_meta(generated_at, flt_ts, htl_ts, flights, hotels, packages)
    compact_data = build_compact_client_data(
        packages, flights, hotels, fx_rate, generated_at,
        {
            "refresh_meta": refresh_meta, "coupons": rakuten_data.get("active_alternative_coupons", []),
            "map_regions": regions, "multi_onsen_routes": routes, "yuru_camp_spots": yuru_spots,
            "ski_onsen_resorts": bundle_payload.get("ski_onsen_resorts", []),
            "spot_media": spot_media, "extra_spots": extra_spots,
            "ikyu_taxonomy": bundle_payload.get("ikyu_taxonomy", {}), "raw_quotes_count": bundle_payload.get("raw_quotes_count", len(hotels)),
        },
    )
    raw_json_str = json.dumps(compact_data, ensure_ascii=False, separators=(",", ":"))
    coupons_html, proof_html = render_ssr_coupons(rakuten_data)
    ssr_pkgs_u17 = sorted(
        [p for p in packages if is_school_safe_flight(p["flight"]) and int(p["flight"].get("true_total_4pax_hkd") or 999999) <= 17000],
        key=lambda p: (int(p["flight"].get("true_total_4pax_hkd") or 999999), float(p["pricing"]["combined_true_hkd"])),
    )
    ssr_pkgs = ssr_pkgs_u17 or [p for p in packages if is_school_safe_flight(p["flight"])] or packages
    ssr_flights = sorted(
        [f for f in flights if is_school_safe_flight(f) and int(f.get("true_total_4pax_hkd") or 999999) <= 17000],
        key=lambda f: int(f.get("true_total_4pax_hkd") or 999999),
    ) or flights
    ssr_routes = [
        r for r in routes
        if any(f["deal_id"] == r.get("flight_id") and int(f.get("true_total_4pax_hkd") or 999999) <= 17000 for f in flights)
    ] or routes
    uniq_combo_hotels = len({p["hotel"].get("canonical_id") or p["hotel"].get("deal_id") for p in ssr_pkgs})
    replacements = {
        "<!-- __INLINE_CSS__ -->": f"<style>\n{css_text}\n</style>",
        "<!-- __INLINE_DATA__ -->": f"<script>\nwindow.DEALS_DATA = {raw_json_str.replace('</', '<\\/')};\n</script>",
        "<!-- __INLINE_JS__ -->": f"<script>\n{js_text}\n</script>",
        "__COMBOS_COUNT__": str(uniq_combo_hotels), "__ROUTES_COUNT__": str(len(ssr_routes)),
        "__FLIGHTS_COUNT__": str(len(ssr_flights)), "__HOTELS_COUNT__": str(len(hotels)),
        "__COUPONS_COUNT__": str(len(rakuten_data.get("active_alternative_coupons", []))),
        "__YURU_COUNT__": str(len(yuru_spots)), "__YURU_ONSEN_COUNT__": str(sum(1 for s in yuru_spots if s.get("has_onsen"))),
        "__SKI_COUNT__": str(len(bundle_payload.get("ski_onsen_resorts", []))),
        "__SSR_FEATURED_COMBO__": render_ssr_hero(ssr_pkgs[0] if ssr_pkgs else None, spot_media),
        "__SSR_COMBOS_GRID__": render_ssr_combos(ssr_pkgs, spot_media),
        "__SSR_ROUTES_GRID__": render_ssr_routes(ssr_routes, flights, hotels, spot_media),
        "__SSR_SKI_GRID__": render_ssr_ski_resorts(bundle_payload.get("ski_onsen_resorts", [])),
        "__SSR_YURUCAMP_GRID__": render_ssr_yurucamp(yuru_spots, spot_media),
        "__SSR_FLIGHTS_GRID__": render_ssr_flights(ssr_flights), "__SSR_HOTELS_GRID__": render_ssr_hotels(hotels, spot_media),
        "__SSR_COUPONS_GRID__": coupons_html, "__SSR_EXPIRED_PROOF__": proof_html,
        "__FX_100JPY__": f"{fx_rate * 100:.2f}", "__SCRAPED_HKT__": _fmt_hkt(latest_ts),
        "__FLT_SCRAPED_HKT__": _fmt_hkt(flt_ts), "__HTL_SCRAPED_HKT__": _fmt_hkt(htl_ts),
    }
    html_out = tpl
    for marker, val in replacements.items():
        html_out = html_out.replace(marker, val)

    index_path, app_copy_path = project_root / "dashboard" / "index.html", project_root / "Japan_Deals_App.html"
    public_index_path = project_root / "public" / "index.html"
    public_index_path.parent.mkdir(parents=True, exist_ok=True)
    for target in (index_path, app_copy_path, public_index_path):
        tmp = target.with_suffix(".html.tmp")
        tmp.write_text(html_out, encoding="utf-8")
        tmp.replace(target)
    return index_path, app_copy_path
