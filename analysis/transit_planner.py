"""Non-driving transit annotations, regional map geometry, and 2-onsen + city route planner."""

from __future__ import annotations

import os
import re
import unicodedata
from typing import Any
from urllib.parse import quote_plus

from analysis.nagano_yurucamp import NAVITIME_ROUTE_URL, YURU_CAMP_SPOTS
from analysis.transit_data import (
    AIRPORT_NODES,
    CITY_DEFAULT_ZONE,
    CITY_ONSEN_RULES,
    CITY_TO_REGION,
    CORRIDORS,
    MAP_EDGES,
    REGION_META,
    ZONE_EXTRA_META,
    ZONE_SPECS,
)

__all__ = [
    "CITY_TO_REGION",
    "CORRIDORS",
    "MAP_EDGES",
    "REGION_META",
    "YURU_CAMP_SPOTS",
    "ZONE_SPECS",
    "annotate_hotels_with_transit",
    "build_map_regions",
    "build_multi_onsen_routes",
    "resolve_hotel_transit",
]

MAPS_SEARCH_BASE = os.environ.get("GOOGLE_MAPS_SEARCH_URL", "https://www.google.com/maps/search/")
MAPS_DIR_BASE = os.environ.get("GOOGLE_MAPS_DIR_URL", "https://www.google.com/maps/dir/")

_STATION_CAR_RE = re.compile(
    r"(?:駅|IC|インター|バス停|港)[^。\n]{0,24}?(?:車で|お車で|車にて|車約|タクシーで|タクシー約|タクシー)\s*(?:約)?\s*(\d+)\s*分"
)
_TAXI_ONLY_RE = re.compile(r"タクシー(?:で|約)?\s*(\d+)\s*分")
_STATION_BUS_RE = re.compile(r"(?:駅|IC|インター)[^。\n]{0,20}?バス(?:で|にて|約)?\s*(\d+)\s*分")
_WALK_RE = re.compile(r"徒歩(?:にて|約)?\s*(\d+)\s*分")


def _nfkc(raw: Any) -> str:
    return unicodedata.normalize("NFKC", str(raw or "")).strip()


def _period_bucket(dep_date: str) -> str:
    if "2026-12-20" <= dep_date <= "2027-01-03":
        return "XMAS"
    if dep_date <= "2026-12-19":
        return "DEC_OFF"
    if dep_date <= "2027-01-26":
        return "JAN_DIP"
    return "FEB_CNY" if dep_date <= "2027-02-11" else "FEB_POST"


def _gmap_transit_url(origin: str, destination: str) -> str:
    return f"{MAPS_DIR_BASE}?api=1&origin={quote_plus(origin)}&destination={quote_plus(destination)}&travelmode=transit"


def _navitime_hint(zone_id: str) -> str:
    meta = ZONE_EXTRA_META.get(zone_id)
    if not meta:
        return "NAVITIME 搜出發站至目的地站名"
    return f"NAVITIME 輸入起點「{meta[3]}」-> 終點「{meta[4]}」查最新 JR / 巴士時刻表"


def _classify_last_mile(
    joined_txt: str, area_txt: str, default_hint: str, default_type: str, zone_tier: str
) -> tuple[str, str, str]:
    """Classify last-mile access into shuttle, walk, short_taxi, or long_taxi_warn."""
    neg_shuttle = any(k in joined_txt for k in ("送迎サービスはございません", "送迎無", "送迎なし"))
    has_shuttle = (not neg_shuttle) and any(
        k in joined_txt for k in ("無料送迎", "シャトル", "送迎あり", "送迎有", "送迎可", "送迎")
    )
    walk_nums = [int(m) for m in _WALK_RE.findall(area_txt)]
    car_nums = [int(m) for m in _STATION_CAR_RE.findall(area_txt)] + [int(m) for m in _TAXI_ONLY_RE.findall(area_txt)]
    bus_nums = [int(m) for m in _STATION_BUS_RE.findall(area_txt)]
    min_walk = min(walk_nums) if walk_nums else None
    min_car = min(car_nums) if car_nums else None
    max_bus = max(bus_nums) if bus_nums else None

    if zone_tier == "long" and not has_shuttle and (min_walk is None or min_walk > 20):
        return "long_taxi_warn", "long", default_hint
    if not has_shuttle and ((min_car is not None and min_car > 20) or (max_bus is not None and max_bus >= 45)):
        mins_txt = f"{min_car} 分車程" if (min_car is not None and min_car > 20) else f"{max_bus} 分路線巴"
        return "long_taxi_warn", "long", f"距最近車站約 {mins_txt}，不自駕較不便"
    if has_shuttle:
        if any(k in default_hint for k in ("送迎", "接駁")):
            return "shuttle", zone_tier, default_hint
        prefix = "提供旅館免費接駁車" if any(k in joined_txt for k in ("無料", "シャトル")) else "提供旅館送迎接駁"
        return "shuttle", zone_tier, f"{prefix} ({default_hint})"
    if min_walk is not None and min_walk <= 20:
        return "walk", zone_tier, f"車站步行約 {min_walk} 分鐘"
    if "徒歩" in area_txt and not (min_car is not None and min_car <= 20 and min_walk is not None and min_walk > 20):
        return "walk", zone_tier, f"車站步行可達 ({default_hint})"
    if min_car is not None and min_car <= 20:
        return "short_taxi", zone_tier, f"站前短程的士約 {min_car} 分鐘"
    if default_type == "long_taxi_warn":
        return "long_taxi_warn", "long", default_hint
    return default_type, zone_tier, default_hint


def _resolve_zone_and_overrides(hotel: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    city, stay = str(hotel.get("city") or ""), str(hotel.get("stay_type") or "city")
    scenic, name, area = _nfkc(hotel.get("scenic_area")), _nfkc(hotel.get("hotel_name")), _nfkc(hotel.get("area"))
    joined = f"{scenic} {name} {area}"
    if stay != "onsen_scenic":
        base = CITY_DEFAULT_ZONE.get(city, "TYO_CITY")
        if base == "FUK_CITY" and any(k in joined for k in ("海ノ中道", "ルイガンズ")):
            return base, {"city_m": 30, "city_rt": "博多站免費穿梭巴/JR海之中道線 30 分"}
        if base == "NGN_CITY":
            if "たびのホテル" in name:
                return base, {"city_rt": "名古屋搭 JR 特急しなの 125 分直達松本站", "last_mile": "JR 松本站お城口步行約 4 分鐘"}
            if "北軽井沢" in joined:
                return "NGN_KARUIZAWA", {"city_m": 105, "air_m": 160, "tier": "long", "penalty": 5.0, "last_mile": "輕井澤站轉乘草輕巴士約 40 分上山，冬季積雪"}
            if any(k in joined for k in ("黒姫", "飯綱")):
                return "NGN_HOKUSHIN", {}
            if any(k in joined for k in ("浅間温泉", "浅間の湯", "美ヶ原", "美ケ原", "松本十帖", "安曇野")):
                return "NGN_MATSUMOTO", {}
        return base, {}

    if city == "Nagano" and any(k in joined for k in ("あわら", "伊良湖", "伊勢志摩")):
        return "NGN_MATSUMOTO", {
            "city_m": 180,
            "air_m": 210,
            "tier": "long",
            "penalty": 9.0,
            "last_mile": "此酒店位於鄰縣沿海，非長野信州交通圈 (須長途轉乘)",
        }

    rules, fallback_zone = CITY_ONSEN_RULES.get(city, ((), "TYO_HAKONE"))
    for kws, zid, extra in rules:
        if zid == "OSA_KOBE_ROKKO" and "有馬" in joined:
            continue
        if any(k in joined for k in kws):
            ov = extra[1] if (extra and any(ek in joined for ek in extra[0])) else {}
            return zid, ov
    if fallback_zone == "TYO_HAKONE" and any(k in joined for k in ("仙石原", "桃源台", "芦の湯")):
        return fallback_zone, {"city_m": 110}
    if fallback_zone == "OSA_ARIMA" and any(k in joined for k in ("ネスタリゾート", "三木")):
        return fallback_zone, {"tier": "moderate", "penalty": 1.5}
    return fallback_zone, {}


def resolve_hotel_transit(hotel: dict[str, Any]) -> dict[str, Any]:
    """Build verified non-driving transit metadata, 3-step chain, and routing links."""
    zone_id, ov = _resolve_zone_and_overrides(hotel)
    sp = ZONE_SPECS[zone_id]
    extra = ZONE_EXTRA_META[zone_id]
    city_m, air_m = int(ov.get("city_m", sp[6])), int(ov.get("air_m", sp[7]))
    base_tier = str(ov.get("tier", sp[11]))

    area_txt = _nfkc(hotel.get("area"))
    name_txt = _nfkc(hotel.get("hotel_name"))
    room_txt = _nfkc(hotel.get("room_type"))
    joined = f"{area_txt} {name_txt} {room_txt}"
    default_lm = str(ov.get("last_mile", sp[10]))
    lm_type, tier, lm_text = _classify_last_mile(joined, area_txt, default_lm, extra[2], base_tier)
    penalty = float(ov.get("penalty", sp[12]))
    if lm_type == "long_taxi_warn" and penalty < 4.5:
        penalty = 5.5

    badge = (
        f"免自駕 · 市區約{city_m}分"
        if tier == "easy"
        else (f"火車/直通巴 · 市區約{city_m}分" if tier == "moderate" else f"路程較遠 · 市區約{city_m}分")
    )
    city_rt = str(ov.get("city_rt", sp[8]))
    stay_t = str(hotel.get("stay_type") or "city")
    if stay_t == "onsen_scenic":
        zone_hint = re.split(r"[・/（）()]+", str(sp[3]))[0].strip()
        dest_q = f"{name_txt} {zone_hint}".strip() if (len(name_txt) <= 5 and zone_hint and zone_hint not in name_txt) else name_txt
    else:
        city_clean = str(hotel.get("city") or "").replace("(Naha)", "").strip()
        dest_q = name_txt if (city_clean and city_clean.lower() in name_txt.lower()) else f"{name_txt} {city_clean}".strip()
    return {
        "region_id": sp[0],
        "zone_id": zone_id,
        "zone_label_zh": sp[3],
        "lat": sp[4],
        "lng": sp[5],
        "from_city_mins": city_m,
        "from_airport_mins": air_m,
        "from_city_route_zh": city_rt,
        "from_airport_route_zh": sp[9],
        "last_mile_zh": lm_text,
        "transit_tier": tier,
        "penalty_pts": penalty,
        "transit_badge_zh": badge,
        "car_free_friendly": tier != "long",
        "google_maps_url": f"{MAPS_SEARCH_BASE}?api=1&query={quote_plus(dest_q)}",
        "nearest_station_zh": extra[0],
        "step1_trunk_zh": city_rt,
        "step2_local_zh": extra[1],
        "step3_last_mile_zh": lm_text,
        "last_mile_type": lm_type,
        "google_maps_transit_url": _gmap_transit_url(extra[5], dest_q),
        "navitime_url": NAVITIME_ROUTE_URL,
        "navitime_hint_zh": _navitime_hint(zone_id),
    }


def annotate_hotels_with_transit(hotels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach non-driving transit objects to every normalized hotel record."""
    return [{**h, "transit": resolve_hotel_transit(h)} for h in hotels]


def _build_zone_node(
    zid: str, sp: tuple[Any, ...], rows: list[dict[str, Any]], label_override: str | None = None
) -> dict[str, Any]:
    extra = ZONE_EXTRA_META[zid]
    min_nt = round(min(float(x["per_night_hkd"]) for x in rows)) if rows else 0
    label = label_override or sp[3]
    dest_q = sp[3].strip() if sp[2] == "onsen" else f"{sp[3]} {sp[1]}".strip()
    return {
        "zone_id": zid,
        "kind": sp[2],
        "label_zh": label,
        "lat": sp[4],
        "lng": sp[5],
        "from_city_mins": sp[6],
        "from_airport_mins": sp[7],
        "from_city_route_zh": sp[8],
        "from_airport_route_zh": sp[9],
        "last_mile_zh": sp[10],
        "transit_tier": sp[11],
        "hotel_count": len(rows),
        "min_night_hkd": min_nt,
        "filter_city": sp[1],
        "filter_query": sp[13],
        "google_maps_url": f"{MAPS_SEARCH_BASE}?api=1&query={quote_plus(dest_q)}",
        "nearest_station_zh": extra[0],
        "step1_trunk_zh": sp[8],
        "step2_local_zh": extra[1],
        "step3_last_mile_zh": sp[10],
        "last_mile_type": extra[2],
        "google_maps_transit_url": _gmap_transit_url(extra[5], dest_q),
        "navitime_url": NAVITIME_ROUTE_URL,
        "navitime_hint_zh": _navitime_hint(zid),
    }


def _export_edges(region_id: str, valid_ids: set[str]) -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    for edge in MAP_EDGES.get(region_id, ()):
        a, b, mode, lbl = edge[0], edge[1], edge[2], edge[3]
        wps = [list(pt) for pt in edge[4]] if len(edge) > 4 else []
        if a in valid_ids and b in valid_ids:
            edges.append({"from_id": a, "to_id": b, "mode": mode, "label_zh": lbl, "waypoints": wps})
    return edges


def build_map_regions(hotels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate live hotel counts and lowest nightly rates onto regional map coordinates."""
    by_zone: dict[str, list[dict[str, Any]]] = {}
    for h in hotels:
        zid = str((h.get("transit") or {}).get("zone_id") or "")
        if zid:
            by_zone.setdefault(zid, []).append(h)

    regions: list[dict[str, Any]] = []
    for meta in REGION_META:
        rid = meta["id"]
        nodes: list[dict[str, Any]] = []
        for zid, sp in ZONE_SPECS.items():
            include_nagano_ext = rid == "NAGANO" and zid in ("NGO_CITY", "TYO_CITY", "NGN_KOMAGANE")
            if sp[0] != rid and not include_nagano_ext:
                continue
            rows = by_zone.get(zid, [])
            if not rows and sp[2] != "city" and not include_nagano_ext:
                continue
            lbl_ov = "東京走 (NRT/HND)" if (rid == "NAGANO" and zid == "TYO_CITY") else (
                "名古屋入 (名鐵直轉)" if (rid == "NAGANO" and zid == "NGO_CITY") else None
            )
            nodes.append(_build_zone_node(zid, sp, rows, lbl_ov))
        air_ids = {a["id"] for a in meta["airport_nodes"]}
        valid_ids = air_ids | {n["zone_id"] for n in nodes}
        regions.append({**meta, "nodes": nodes, "edges": _export_edges(rid, valid_ids)})

    all_nodes = [
        _build_zone_node(zid, sp, by_zone.get(zid, []))
        for zid, sp in ZONE_SPECS.items()
        if by_zone.get(zid) or sp[2] == "city" or zid == "NGN_KOMAGANE"
    ]
    all_airports = list(AIRPORT_NODES.values())
    all_valid = {a["id"] for a in all_airports} | {n["zone_id"] for n in all_nodes}
    regions.insert(0, {
        "id": "ALL_JAPAN",
        "name_zh": "全國總覽 · 8大地區",
        "airport_node": all_airports[0],
        "airport_nodes": all_airports,
        "nodes": all_nodes,
        "edges": _export_edges("ALL_JAPAN", all_valid),
    })
    ski_nodes = [
        _build_zone_node(zid, sp, by_zone.get(zid, []))
        for zid, sp in ZONE_SPECS.items()
        if zid in ("NGO_CITY", "NGO_TAKAYAMA", "NGN_CITY") or (sp[1] in ("Nagoya", "Nagano") and sp[4] >= 35.15 and sp[2] == "city")
    ]
    ski_airports = [AIRPORT_NODES[k] for k in ("NGO_AIR", "KMQ_AIR", "TOY_AIR") if k in AIRPORT_NODES]
    ski_valid = {a["id"] for a in ski_airports} | {n["zone_id"] for n in ski_nodes}
    regions.append({
        "id": "SKI_NORTH",
        "name_zh": "名古屋以北 · 滑雪溫泉走廊 (岐阜・北陸・長野・妙高)",
        "airport_node": ski_airports[0],
        "airport_nodes": ski_airports,
        "nodes": ski_nodes,
        "edges": _export_edges("ALL_JAPAN", ski_valid),
    })
    return regions


def _pick_zone_hotel(hotels: list[dict[str, Any]], zid: str, bucket: str, exclude: set[str]) -> dict[str, Any] | None:
    pool = [h for h in hotels if (h.get("transit") or {}).get("zone_id") == zid and _nfkc(h.get("hotel_name")) not in exclude]
    if not pool:
        return None
    same = [h for h in pool if _period_bucket(str(h.get("checkin") or "")) == bucket or bucket in (h.get("period_quotes") or {})]
    cands = same or pool
    cands.sort(key=lambda h: (0 if same else 1, -float(h.get("deep_value_score") or 0.0), float(h.get("per_night_hkd") or 0.0)))
    return cands[0]


def _pick_corridor_triple(
    cor: dict[str, Any], hotels: list[dict[str, Any]], bucket: str
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]] | None:
    seen_names: set[str] = set()
    h1 = _pick_zone_hotel(hotels, cor["z1"], bucket, seen_names)
    if not h1:
        return None
    seen_names.add(_nfkc(h1.get("hotel_name")))
    h2 = _pick_zone_hotel(hotels, cor["z2"], bucket, seen_names)
    if not h2:
        return None
    seen_names.add(_nfkc(h2.get("hotel_name")))
    h3 = _pick_zone_hotel(hotels, cor["z3"], bucket, seen_names)
    return (h1, h2, h3) if h3 else None


def _route_flt_rank(f: dict[str, Any]) -> tuple[int, int, int, float]:
    safe = 1 if (f.get("school_safe_arrival") is not False and f.get("school_safe_jan3") is not False) else 0
    price = int(f.get("true_total_4pax_hkd") or 999999)
    return (safe, 1 if price <= 17000 else 0, -price, float(f.get("deep_value_score") or 0.0))


def build_multi_onsen_routes(flights: list[dict[str, Any]], hotels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build seasonal 2-onsen + city 3-stop public-transit itineraries (RT & NGO->TYO open-jaw)."""
    best_flt_by_pair: dict[tuple[str, str, str], dict[str, Any]] = {}
    for f in flights:
        dest, ret_org = str(f.get("outbound_dest") or ""), str(f.get("return_origin") or "")
        dep_d, ret_d = str(f.get("outbound_date") or ""), str(f.get("return_date") or "")
        bucket = "XMAS" if str(f.get("period_tag") or "").startswith("xmas_") else _period_bucket(dep_d)
        ret_key = f"{bucket}:{dep_d}:{ret_d}"
        prev = best_flt_by_pair.get((dest, ret_org, ret_key))
        if prev is None or _route_flt_rank(f) > _route_flt_rank(prev):
            best_flt_by_pair[(dest, ret_org, ret_key)] = f

    routes: list[dict[str, Any]] = []
    ret_periods = sorted({(k[2], f["outbound_date"], f["return_date"], int(f["nights"])) for k, f in best_flt_by_pair.items()}, key=lambda x: (x[1], x[2]))
    for cor in CORRIDORS:
        out_hubs = cor.get("out_hubs") or cor.get("hubs") or ()
        ret_hubs = cor.get("ret_hubs") or cor.get("hubs") or ()
        for p_key, dep_d, ret_d, n_tot in ret_periods:
            bucket = p_key.split(":", 1)[0]
            flt_opts = [
                best_flt_by_pair[(oh, rh, p_key)]
                for oh in out_hubs for rh in ret_hubs
                if (oh, rh, p_key) in best_flt_by_pair
                and (bool(cor.get("is_ngo_tyo")) or oh == rh)
                and best_flt_by_pair[(oh, rh, p_key)]["outbound_date"] == dep_d
                and best_flt_by_pair[(oh, rh, p_key)]["return_date"] == ret_d
            ]
            if not flt_opts:
                continue
            triple = _pick_corridor_triple(cor, hotels, bucket)
            if not triple:
                continue
            flt = max(flt_opts, key=_route_flt_rank)
            h1, h2, h3 = triple
            z1, z2, z3 = ZONE_SPECS[cor["z1"]], ZONE_SPECS[cor["z2"]], ZONE_SPECS[cor["z3"]]
            splits = [3, 3, 4] if n_tot == 10 else ([3, 3, 5] if n_tot == 11 else [2, 2, max(1, n_tot - 4)])
            score = round(0.45 * float(flt["deep_value_score"]) + 0.55 * (float(h1["deep_value_score"]) + float(h2["deep_value_score"]) + float(h3["deep_value_score"])) / 3.0 - (float(z1[12]) + float(z2[12])) * 0.6, 1)
            routes.append({
                "route_id": f"RT3-{cor['id']}-{dep_d.replace('-', '')}-{ret_d.replace('-', '')}",
                "region": cor["region"], "city": z3[1], "title_zh": cor["title"],
                "is_ngo_tyo": bool(cor.get("is_ngo_tyo")),
                "period_key": p_key, "outbound_date": dep_d, "return_date": ret_d, "total_nights": n_tot,
                "default_splits": splits, "flight_id": flt["deal_id"],
                "hotel1_id": h1["deal_id"], "hotel2_id": h2["deal_id"], "hotel3_id": h3["deal_id"],
                "zone1_label": z1[3], "zone2_label": z2[3], "zone3_label": z3[3],
                "leg12_transit_zh": cor["leg12"], "leg23_transit_zh": cor["leg23"],
                "airport_in_zh": z1[9], "airport_out_zh": z3[9], "max_leg_mins": max(int(z1[6]), int(z2[6])),
                "route_score": score,
            })
    routes.sort(key=lambda r: (-r["route_score"], r["total_nights"]))
    return routes
