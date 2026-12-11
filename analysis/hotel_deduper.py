"""Canonical hotel deduplication, multi-OTA consolidation, and balanced package pooling."""

from __future__ import annotations

import hashlib
import re
from typing import Any
import unicodedata

from scrapers.config import JPY_TO_HKD

__all__ = [
    "assign_canonical_ids",
    "canonical_hotel_key",
    "deduplicate_hotels",
    "deduplicate_packages",
    "extract_ota_property_key",
    "normalize_hotel_pricing",
    "normalized_display_name",
    "period_bucket",
]

CITY_CODES: dict[str, str] = {
    "Tokyo": "TYO", "Osaka": "OSA", "Kyoto": "KYO", "Nagoya": "NGO",
    "Nagano": "NGN", "Fukuoka": "FUK", "Sapporo": "SAP", "Okinawa (Naha)": "OKA",
}
_BRACKET_STRIP_RE = re.compile(r"【[^】]*】|<[^>]*>|\[[^\]]*\]")
_PAREN_END_RE = re.compile(r"\([^)]*\)$")
_MEAL_SUFFIX_RE = re.compile(r"(?:素泊まり|朝食付|2食付|夕朝食付|オールインクルーシブ)$")
_PUNCT_RE = re.compile(r"[\s\u3000\-‐‑–―~〜～・·.,()（）/／&＆'\"!?:;_〈〉《》「」『』]+")
_IKYU_ID_RE = re.compile(r"ikyu\.com/(\d{6,10})/")
_JTB_ID_RE = re.compile(r"/htl/([A-Za-z0-9]+)/")
_RAK_QUERY_RE = re.compile(r"[?&]f_no=(\d+)")
_RAK_PATH_RE = re.compile(r"/HOTEL/(\d+)/")
_JPY_DISC_RE = re.compile(r"-JPY\s*([\d,]+)")


def _nfkc(raw: Any) -> str:
    return unicodedata.normalize("NFKC", str(raw or "")).strip()


def normalized_display_name(raw_name: Any) -> str:
    """Normalize display hotel_name while preserving distinct physical annexes."""
    txt = _nfkc(raw_name).split("|")[0].strip()
    txt = _BRACKET_STRIP_RE.sub("", txt).strip()
    stripped_paren = _PAREN_END_RE.sub("", txt).strip()
    if len(stripped_paren) >= 4:
        txt = stripped_paren
    txt = _MEAL_SUFFIX_RE.sub("", txt).strip()
    return _PUNCT_RE.sub("", txt).lower()


def canonical_hotel_key(hotel: dict[str, Any]) -> str:
    """Compute city-scoped canonical property key preserving physical annexes."""
    city = str(hotel.get("city") or "Tokyo")
    cc = CITY_CODES.get(city, "JP")
    norm = normalized_display_name(hotel.get("hotel_name"))
    return f"{cc}:{norm or 'unknown'}"


def extract_ota_property_key(hotel: dict[str, Any]) -> str:
    """Extract stable OTA property ID key (IKYU/JTB/RAK) from booking_url."""
    url = str(hotel.get("booking_url") or "")
    if m := _IKYU_ID_RE.search(url):
        return f"IKYU:{m.group(1).lstrip('0') or m.group(1)}"
    if m := _JTB_ID_RE.search(url):
        return f"JTB:{m.group(1).upper()}"
    if m := (_RAK_QUERY_RE.search(url) or _RAK_PATH_RE.search(url)):
        return f"RAK:{m.group(1)}"
    return ""


def _make_canonical_id(name_key: str, used_ids: set[str]) -> str:
    cc = name_key.split(":", 1)[0] if ":" in name_key else "JP"
    digest = hashlib.sha1(name_key.encode("utf-8")).hexdigest()[:8].upper()
    cid = f"HTL-{cc}-{digest}"
    seq = 2
    while cid in used_ids:
        cid = f"HTL-{cc}-{digest}-{seq}"
        seq += 1
    used_ids.add(cid)
    return cid


def assign_canonical_ids(raw_quotes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Assign deterministic canonical_id to every raw quote across OTAs and periods."""
    prop_to_cid: dict[str, str] = {}
    name_to_cid: dict[str, str] = {}
    used_ids: set[str] = set()
    out: list[dict[str, Any]] = []
    for raw in raw_quotes:
        nkey = canonical_hotel_key(raw)
        pkey = extract_ota_property_key(raw)
        cid = (prop_to_cid.get(pkey) if pkey else None) or name_to_cid.get(nkey)
        if not cid:
            cid = _make_canonical_id(nkey, used_ids)
        if pkey:
            prop_to_cid.setdefault(pkey, cid)
        name_to_cid.setdefault(nkey, cid)
        out.append({**raw, "canonical_id": cid})
    return out


def _period_bucket(checkin: str) -> str:
    if checkin >= "2026-12-23" and checkin <= "2027-01-03":
        return "XMAS"
    if checkin <= "2026-12-18":
        return "DEC_OFF"
    if checkin <= "2027-01-26":
        return "JAN_DIP"
    return "FEB_CNY" if checkin <= "2027-02-11" else "FEB_POST"


def period_bucket(checkin: str) -> str:
    """Return canonical season bucket for an ISO check-in date."""
    return _period_bucket(str(checkin or ""))


def _resolve_net_jpy(hotel: dict[str, Any], list_jpy: int, fx_rate: float) -> int:
    if hotel.get("net_jpy") and int(hotel["net_jpy"]) > 0:
        return int(hotel["net_jpy"])
    if str(hotel.get("primary_source") or "") == "Ikyu.com" and list_jpy > 0:
        disc = sum(int(m.replace(",", "")) for m in _JPY_DISC_RE.findall(str(hotel.get("coupon_applied") or "")))
        return list_jpy - disc if 0 < disc < list_jpy else list_jpy
    post_hkd = float(hotel.get("post_coupon_total_hkd") or 0.0)
    if post_hkd > 0 and fx_rate > 0:
        return round(post_hkd / fx_rate)
    return list_jpy


def normalize_hotel_pricing(hotel: dict[str, Any], fx_rate: float = JPY_TO_HKD) -> dict[str, Any]:
    """Normalize JPY/HKD fields on a hotel quote using a single FX rate."""
    fx = float(fx_rate or JPY_TO_HKD or 0.04937)
    nights = max(1, int(hotel.get("nights") or 1))
    list_jpy = int(hotel.get("list_total_jpy") or hotel.get("rakuten_total_jpy") or 0)
    net_jpy = _resolve_net_jpy(hotel, list_jpy, fx)
    src = hotel.get("primary_source")
    observed_list = src in {"Rakuten Travel JP", "Ikyu.com", "JTB Japan", "Jalan.net"} and list_jpy > 0
    price_basis = hotel.get("hotel_price_basis")
    quote_hkd = float(hotel.get("hotel_quote_total_hkd") or 0) if price_basis == "stay_total" else 0.0
    if not price_basis and observed_list:
        # These sources return a family stay total. Loyalty benefits and coupons are conditional.
        net_jpy, price_basis, quote_hkd = list_jpy, "stay_total", round(list_jpy * fx, 2)
    if list_jpy <= 0:
        list_jpy = net_jpy
    post_hkd = quote_hkd if quote_hkd > 0 else round(net_jpy * fx, 2)
    per_night = round(post_hkd / nights, 2)
    list_hkd = quote_hkd if hotel.get("primary_source") == "Booking.com" and quote_hkd > 0 else round(list_jpy * fx, 2)
    out = {
        **hotel,
        "list_total_jpy": list_jpy,
        "net_jpy": net_jpy,
        "list_total_hkd": list_hkd,
        "post_coupon_total_hkd": post_hkd,
        "per_night_hkd": per_night,
        "hotel_price_basis": price_basis or ("nightly_only" if src == "Booking.com" else "unknown"),
        "hotel_quote_total_hkd": quote_hkd if quote_hkd > 0 else None,
        "period_bucket": _period_bucket(str(hotel.get("checkin") or "")),
    }
    if observed_list and not hotel.get("hotel_price_basis") and src in {"Rakuten Travel JP", "Ikyu.com"}:
        out["coupon_applied"] = ""
        out["savings_vs_benchmark_pct"] = 0.0
        out["benchmark_total_hkd"] = post_hkd
    if hotel.get("rakuten_total_jpy"):
        out["rakuten_total_hkd"] = round(int(hotel["rakuten_total_jpy"]) * fx, 2)
    return out


def _compact_quote(q: dict[str, Any], fx_rate: float = JPY_TO_HKD) -> dict[str, Any]:
    nq = normalize_hotel_pricing(q, fx_rate)
    return {
        "deal_id": nq.get("deal_id"),
        "primary_source": nq.get("primary_source"),
        "checkin": nq.get("checkin"),
        "checkout": nq.get("checkout"),
        "nights": nq.get("nights"),
        "period": nq.get("period"),
        "period_bucket": nq.get("period_bucket"),
        "room_type": nq.get("room_type"),
        "list_total_jpy": nq.get("list_total_jpy"),
        "net_jpy": nq.get("net_jpy"),
        "coupon_applied": nq.get("coupon_applied"),
        "per_night_hkd": nq.get("per_night_hkd"),
        "post_coupon_total_hkd": nq.get("post_coupon_total_hkd"),
        "rakuten_total_hkd": nq.get("rakuten_total_hkd"),
        "list_total_hkd": nq.get("list_total_hkd"),
        "benchmark_total_hkd": nq.get("benchmark_total_hkd"),
        "benchmark_source": nq.get("benchmark_source"),
        "savings_vs_benchmark_pct": nq.get("savings_vs_benchmark_pct"),
        "deep_value_score": nq.get("deep_value_score"),
        "booking_url": nq.get("booking_url"),
        "scraped_at": nq.get("scraped_at"),
        "expires_at": nq.get("expires_at"),
        "expired": nq.get("expired", False),
        "hotel_price_basis": nq.get("hotel_price_basis"),
        "hotel_quote_total_hkd": nq.get("hotel_quote_total_hkd"),
    }


def _primary_sort_key(q: dict[str, Any]) -> tuple[int, int, float, float]:
    photos = q.get("photos") or []
    is_onsen = str(q.get("stay_type") or "city") == "onsen_scenic"
    photo_tier = 0 if (is_onsen and len(photos) >= 5) else (1 if len(photos) >= 5 else 2)
    has_photo = 0 if (q.get("photo_url") or photos) else 1
    return (photo_tier, has_photo, -float(q.get("deep_value_score") or 0.0), float(q.get("per_night_hkd") or 1e9))


def _merge_group_photos(group: list[dict[str, Any]]) -> list[dict[str, str]]:
    merged: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for q in sorted(group, key=_primary_sort_key):
        for p in q.get("photos") or []:
            url = str(p.get("url") if isinstance(p, dict) else p or "").strip()
            if not url.startswith("http") or url in seen_urls:
                continue
            seen_urls.add(url)
            cap = str(p.get("caption_zh") or q.get("hotel_name") or "").strip() if isinstance(p, dict) else str(q.get("hotel_name") or "")
            merged.append({"url": url, "caption_zh": cap})
            if len(merged) >= 5:
                return merged
    return merged


def _consolidate_group(group: list[dict[str, Any]], fx_rate: float = JPY_TO_HKD) -> dict[str, Any]:
    norm_group = [normalize_hotel_pricing(q, fx_rate) for q in group]
    ordered = sorted(norm_group, key=_primary_sort_key)
    primary = dict(ordered[0])
    primary_pb = str(primary.get("period_bucket") or _period_bucket(str(primary.get("checkin") or "")))
    photos = _merge_group_photos(ordered)
    if photos:
        primary["photos"] = photos
        primary["photo_url"] = primary.get("photo_url") or photos[0]["url"]

    if not primary.get("nearby_spots"):
        for q in ordered[1:]:
            if q.get("nearby_spots"):
                primary["nearby_spots"] = q["nearby_spots"]
                break

    best_by_ota: dict[str, dict[str, Any]] = {}
    best_by_period: dict[str, dict[str, Any]] = {}
    same_period_by_ota: dict[str, dict[str, Any]] = {}
    for q in norm_group:
        src = str(q.get("primary_source") or "Rakuten Travel JP")
        qk = (float(q.get("per_night_hkd") or 1e9), -float(q.get("deep_value_score") or 0.0))
        prev_ota = best_by_ota.get(src)
        if prev_ota is None or qk < (float(prev_ota.get("per_night_hkd") or 1e9), -float(prev_ota.get("deep_value_score") or 0.0)):
            best_by_ota[src] = _compact_quote(q, fx_rate)
        pb = str(q.get("period_bucket") or _period_bucket(str(q.get("checkin") or "")))
        prev_per = best_by_period.get(pb)
        if prev_per is None or qk < (float(prev_per.get("per_night_hkd") or 1e9), -float(prev_per.get("deep_value_score") or 0.0)):
            best_by_period[pb] = _compact_quote(q, fx_rate)
        if pb == primary_pb:
            prev_sp = same_period_by_ota.get(src)
            if prev_sp is None or qk < (float(prev_sp.get("per_night_hkd") or 1e9), -float(prev_sp.get("deep_value_score") or 0.0)):
                same_period_by_ota[src] = _compact_quote(q, fx_rate)

    ota_quotes = sorted(best_by_ota.values(), key=lambda x: (float(x.get("per_night_hkd") or 1e9), -float(x.get("deep_value_score") or 0.0)))
    same_period_quotes = sorted(same_period_by_ota.values(), key=lambda x: (float(x.get("per_night_hkd") or 1e9), -float(x.get("deep_value_score") or 0.0)))
    primary["ota_sources"] = sorted(best_by_ota.keys())
    primary["ota_best_quotes"] = ota_quotes
    primary["same_period_ota_quotes"] = same_period_quotes
    primary["period_quotes"] = best_by_period
    primary["quotes_merged_count"] = len(norm_group)
    return primary


def _disp_key(hotel: dict[str, Any]) -> str:
    dname = normalized_display_name(hotel.get("hotel_name"))
    return dname if len(dname) >= 5 else f"{hotel.get('city', '')}:{dname}"


def deduplicate_hotels(raw_quotes: list[dict[str, Any]], fx_rate: float = JPY_TO_HKD) -> list[dict[str, Any]]:
    """Consolidate raw multi-OTA/multi-period quotes into strictly unique hotel records."""
    tagged = assign_canonical_ids(raw_quotes)
    by_cid: dict[str, list[dict[str, Any]]] = {}
    for q in tagged:
        by_cid.setdefault(str(q["canonical_id"]), []).append(q)

    by_disp: dict[str, list[dict[str, Any]]] = {}
    for group in by_cid.values():
        rep = sorted(group, key=_primary_sort_key)[0]
        by_disp.setdefault(_disp_key(rep), []).extend(group)

    unique: list[dict[str, Any]] = []
    id_remap: dict[str, str] = {}
    for grp in by_disp.values():
        merged = _consolidate_group(grp, fx_rate=fx_rate)
        target_cid = str(merged["canonical_id"])
        for q in grp:
            id_remap[str(q["deal_id"])] = target_cid
        unique.append(merged)

    for src, dst in zip(raw_quotes, tagged):
        src["canonical_id"] = id_remap.get(str(src.get("deal_id") or ""), str(dst["canonical_id"]))

    unique.sort(key=lambda h: (-float(h.get("deep_value_score") or 0.0), float(h.get("per_night_hkd") or 1e9)))
    seen_cids = {str(h["canonical_id"]) for h in unique}
    seen_names = {_disp_key(h) for h in unique}
    if len(seen_cids) != len(unique) or len(seen_names) != len(unique):
        raise ValueError("Deduplication invariant violated: duplicate canonical_id or normalized hotel_name")
    return unique


def _flight_window_bucket(flight: dict[str, Any]) -> str:
    out_d, ret_d = str(flight.get("outbound_date") or ""), str(flight.get("return_date") or "")
    if out_d == "2026-12-23":
        return f"XMAS_{ret_d[-2:]}"
    return _period_bucket(out_d)


def _package_slot_keys(pkg: dict[str, Any]) -> list[str]:
    h, f = pkg["hotel"], pkg["flight"]
    keys = [
        f"city:{pkg['city']}:{h.get('stay_type', 'city')}",
        f"macro:{h.get('ikyu_macro_id', 'KANTO_IZU')}",
        f"ota:{h.get('primary_source', 'Rakuten')}",
        f"win:{_flight_window_bucket(f)}",
    ]
    if f.get("outbound_dest") == "NGO" and f.get("return_origin") in ("NRT", "HND"):
        keys.append("ngo_tyo")
    return keys


def deduplicate_packages(packages: list[dict[str, Any]], max_packages: int = 440) -> list[dict[str, Any]]:
    """Keep 1 best package per (canonical_id, window, open_jaw) and balance pool <= max_packages."""
    sorted_all = sorted(
        packages,
        key=lambda p: (-float(p.get("package_value_score") or 0.0), -int(p["date_alignment"]["overlap_nights"]), float(p["pricing"]["combined_true_hkd"])),
    )
    best_per_key: dict[tuple[str, str, bool], dict[str, Any]] = {}
    for pkg in sorted_all:
        h, f = pkg["hotel"], pkg["flight"]
        cid = str(h.get("canonical_id") or canonical_hotel_key(h))
        win = _flight_window_bucket(f)
        oj = str(f.get("outbound_dest") or "") != str(f.get("return_origin") or "")
        key = (cid, win, oj)
        if key not in best_per_key:
            best_per_key[key] = pkg

    deduped = list(best_per_key.values())
    if len(deduped) <= max_packages:
        for idx, p in enumerate(deduped, start=1):
            p["rank"] = idx
        return deduped

    picked: list[dict[str, Any]] = []
    picked_ids: set[str] = set()
    slot_counts: dict[str, int] = {}
    quotas = {"city:": 14, "macro:": 18, "ota:": 50, "win:": 32, "ngo_tyo": 36}

    for p in deduped:
        pid = str(p["package_id"])
        for sk in _package_slot_keys(p):
            cap = next((v for pref, v in quotas.items() if sk.startswith(pref)), 0)
            if slot_counts.get(sk, 0) < cap:
                picked.append(p)
                picked_ids.add(pid)
                for k in _package_slot_keys(p):
                    slot_counts[k] = slot_counts.get(k, 0) + 1
                break
        if len(picked) >= max_packages:
            break

    for p in deduped:
        if len(picked) >= max_packages:
            break
        pid = str(p["package_id"])
        if pid not in picked_ids:
            picked.append(p)
            picked_ids.add(pid)

    picked.sort(key=lambda p: (-float(p.get("package_value_score") or 0.0), -int(p["date_alignment"]["overlap_nights"]), float(p["pricing"]["combined_true_hkd"])))
    for idx, p in enumerate(picked, start=1):
        p["rank"] = idx
    return picked
