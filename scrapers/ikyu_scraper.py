"""Live Ikyu.com 2A+2C Japan family hotel & onsen scraper with Rakuten JP benchmarks."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from html import unescape
import json, logging, os, re, sys, unicodedata
from statistics import median
from typing import Any
import httpx
from playwright.sync_api import Error as PlaywrightError, Page, sync_playwright
from scrapers.config import DATA_DIR, FX_SOURCE, FX_TIMESTAMP, JPY_TO_HKD, PARTY, jpy_to_hkd, load_json, save_json, validate_window_date
from scrapers.ikyu_onsen_areas import (
    BAD_TERMS, BRANCH_MARKERS, CITY_AREA_RULES, CITY_SPECS, IKYU_ONSEN_TARGETS,
    IKYU_REGIONAL_PAGES, ONSEN_DOWNTOWN_TRAPS, ONSEN_POSITIVE_TERMS, QUAD_TERMS,
    RAKUTEN_AREAS, WINDOWS, resolve_scenic_area,
)

logger = logging.getLogger(__name__)
CHROME_FALLBACK = os.environ.get("PLAYWRIGHT_CHROME_PATH", r"C:\Users\User\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe")
IKYU_BASE = os.environ.get("IKYU_BASE_URL", "https://www.ikyu.com")
DEAD_IKYU_IDS = frozenset({"00080014"})
RAKUTEN_SEARCH_URL = os.environ.get("RAKUTEN_SEARCH_URL", "https://search.travel.rakuten.co.jp/ds/vacant/searchVacant")

def _decode_nuxt(raw: list[Any]) -> dict[str, Any]:
    """Resolve Nuxt 3 devalue flat-array payload into standard nested dicts."""
    memo: dict[int, Any] = {}
    def _res(idx: Any, depth: int = 0) -> Any:
        if not isinstance(idx, int) or idx < 0 or idx >= len(raw) or depth > 35:
            return idx
        if idx in memo:
            return memo[idx]
        val = raw[idx]
        if isinstance(val, list):
            if len(val) == 2 and val[0] in ("ShallowReactive", "Reactive", "Ref", "ShallowRef"):
                memo[idx] = _res(val[1], depth + 1)
                return memo[idx]
            if len(val) == 2 and val[0] == "Set":
                return [_res(x, depth + 1) for x in val[1]]
            out: list[Any] = []
            memo[idx] = out
            out.extend(_res(item, depth + 1) for item in val)
            return out
        if isinstance(val, dict):
            d: dict[str, Any] = {}
            memo[idx] = d
            for k, v in val.items():
                d[k] = _res(v, depth + 1)
            return d
        return val
    decoded = _res(0)
    return decoded if isinstance(decoded, dict) else {}

def _is_blocked(page: Page, status_code: int) -> str:
    """Detect Akamai/WAF 403 or CAPTCHA gates without attempting any bypass."""
    title, url_low = (page.title() or "").lower(), page.url.lower()
    body = page.evaluate("() => (document.body ? document.body.innerText : '').slice(0, 700).toLowerCase()")
    if any(k in title or k in url_low or k in body for k in ("captcha", "verify you are human", "turnstile", "robot")):
        return "BLOCKED_CAPTCHA"
    return "BLOCKED_WAF" if (status_code == 403 or "表示できませんでした" in title or "アクセスが拒否されました" in body) else ""

def _fetch_ikyu_nuxt(page: Page, url: str) -> tuple[dict[str, Any] | None, str]:
    """Load an Ikyu page in Playwright and decode its embedded __NUXT_DATA__ JSON."""
    try:
        resp = page.goto(url, wait_until="commit", timeout=15000)
        sc = resp.status if resp else 0
        if sc == 403 or sc >= 400:
            return None, "BLOCKED_WAF" if sc == 403 else f"HTTP_{sc}"
        page.wait_for_function("() => { const el = document.querySelector('#__NUXT_DATA__'); return !!(el && el.textContent && el.textContent.trim().endsWith(']')); }", timeout=10000)
        if (blocked := _is_blocked(page, sc)):
            return None, blocked
        raw_txt = page.evaluate("() => { const el = document.querySelector('#__NUXT_DATA__'); return el ? el.textContent : ''; }")
        parsed = json.loads(raw_txt) if raw_txt else None
        return (_decode_nuxt(parsed), "OK") if isinstance(parsed, list) else (None, "NO_NUXT_DATA")
    except (PlaywrightError, ValueError, json.JSONDecodeError) as exc:
        logger.warning("Ikyu navigation failed for %s: %s", url, exc)
        return None, "ERROR"

def _passes_location_and_terms(city: str, stay_type: str, name: str, area_text: str, extra_text: str) -> bool:
    """Reject capsule/hostel/gender-only listings; apply CITY_AREA_RULES only to city stay_type."""
    joined = unicodedata.normalize("NFKC", f"{name} {area_text} {extra_text}").lower()
    if any(term.lower() in joined for term in BAD_TERMS):
        return False
    loc_text = unicodedata.normalize("NFKC", f"{name} {area_text}")
    if stay_type == "city":
        bad_terms, req_terms = CITY_AREA_RULES.get(city, ((), ()))
        return not any(b in loc_text for b in bad_terms) and (not req_terms or any(req in loc_text for req in req_terms))
    return not any(trap in loc_text for trap in ONSEN_DOWNTOWN_TRAPS) and any(term.lower() in joined for term in ONSEN_POSITIVE_TERMS)

def _valid_party_and_nights(am: dict[str, Any], nights: int) -> bool:
    return am.get("peopleCount") == 2 and am.get("childACount") == 1 and am.get("childBCount") == 1 and am.get("lodgingCount") == nights and int(am.get("discountAmount") or 0) > 0

def _pick_best_room_amount(rooms_edges: list[Any], nights: int, amt2: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Select best valid 2A+2C room+amount pair prioritizing quad/family rooms."""
    best_pair, best_key = None, None
    for edge in rooms_edges:
        room = (edge or {}).get("node") or {}
        rname, sqm = str(room.get("name") or ""), float(room.get("meterFrom") or 0.0)
        if any(t.lower() in rname.lower() for t in BAD_TERMS) or (0 < sqm < 16.0 and "コネクティング" not in rname and "2室" not in rname):
            continue
        is_q = sqm >= 24.0 or any(k.lower() in rname.lower() for k in QUAD_TERMS)
        for am_edge in ((room.get("amounts") or {}).get("edges") or []):
            am = (am_edge or {}).get("node") or {}
            if not _valid_party_and_nights(am, nights) or any(t.lower() in str(((am.get("plan") or {}).get("name")) or "").lower() for t in BAD_TERMS):
                continue
            ck = (not is_q, int(am["discountAmount"]))
            if best_key is None or ck < best_key:
                best_pair, best_key = (room, am), ck
    return best_pair if best_pair is not None else (({}, amt2) if amt2 and _valid_party_and_nights(amt2, nights) else None)

def _extract_photo_candidates(node: dict[str, Any], hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    """Extract www.img-ikyu.com candidate photos directly from ListPageDataIkyu."""
    seen_f, out = set(), []
    default_desc = "溫泉與設施實景" if is_onsen else "客房與設施實景"
    raw_items = [(str(r["url"]), str(r.get("alt") or "")) for r in (node.get("photoGalleryImages") or []) if isinstance(r, dict) and r.get("url")]
    raw_items.extend((str(u), "") for u in (node.get("imageUrls") or []))
    raw_items.extend((str(r["url"]), str(r.get("alt") or "")) for r in (node.get("guideImages2") or []) if isinstance(r, dict) and r.get("url"))
    for url, alt in raw_items:
        if "www.img-ikyu.com/contents/" not in url or any(b in url.lower() for b in ("logo", "icon", "noimage")):
            continue
        fname = url.split("?")[0].rsplit("/", 1)[-1]
        if fname and fname not in seen_f:
            seen_f.add(fname)
            clean_alt = " ".join(unicodedata.normalize("NFKC", alt).split())[:36]
            out.append({"url": url, "caption_zh": f"{hotel_name} | {clean_alt or default_desc}"})
            if len(out) >= 10:
                break
    return out

def canonical_ikyu_booking_url(acc_id: str, ci: str, co: str, nights: int) -> str:
    """Build canonical Ikyu 2A+2C detail URL without st=1 or discsort=1."""
    return f"{IKYU_BASE}/{acc_id}/?adc=1&cac=1&cbc=1&cid={ci.replace('-', '')}&cod={co.replace('-', '')}&lc={nights}&ppc=2&rc=1&si=1&top=rooms"


def _build_ikyu_candidate(node: dict[str, Any], ctx_meta: dict[str, Any]) -> dict[str, Any] | None:
    """Validate and convert an Ikyu search accommodation node into a candidate dict."""
    acc_id, name = str(node.get("accommodationId") or ""), unicodedata.normalize("NFKC", str(node.get("name") or "")).strip()
    rating_obj = node.get("rating2") or {}
    rating, reviews, area_name, address = float(rating_obj.get("average") or 0.0), int(rating_obj.get("count") or 0), str(node.get("areaName") or ""), str(node.get("address") or "")
    if not acc_id or acc_id in DEAD_IKYU_IDS or not name or rating < 3.9 or reviews < (8 if ctx_meta["stay_type"] == "onsen_scenic" else 18):
        return None
    nights = ctx_meta["nights"]
    picked = _pick_best_room_amount(((node.get("searchRooms2") or {}).get("rooms") or {}).get("edges") or [], nights, node.get("amount2") or {})
    if picked is None:
        return None
    room, am = picked
    rname = str(room.get("name") or "")
    rack_jpy, list_jpy, net_jpy = int(am.get("amount") or 0), int(am.get("baseDiscountAmount") or am.get("amount") or 0), int(am.get("discountAmount") or 0)
    if list_jpy <= 0 or net_jpy <= 0 or net_jpy > list_jpy or not _passes_location_and_terms(ctx_meta["city"], ctx_meta["stay_type"], name, f"{area_name} {address}", rname):
        return None
    plan = am.get("plan") or {}
    plan_sale, sqm, rtype, ci, co = str(plan.get("sale") or "USUALLY"), float(room.get("meterFrom") or 0.0), str(((room.get("type") or {}).get("name")) or ""), ctx_meta["ci"], ctx_meta["co"]
    scenic_area = resolve_scenic_area(ctx_meta["stay_type"], ctx_meta["scenic_tag"], f"{name} {area_name} {address}")
    return {"acc_id": acc_id, "hotel_name": name, "city": ctx_meta["city"], "stay_type": ctx_meta["stay_type"], "scenic_area": scenic_area, "ikyu_area_hint": ctx_meta.get("area_id") or scenic_area, "area": (area_name or address)[:90] or ctx_meta["city"], "checkin": ci, "checkout": co, "nights": nights, "period": ctx_meta["period"], "room_name": rname, "sqm": sqm, "meal_name": str((plan.get("meal") or {}).get("name") or "食事なし"), "plan_name": str(plan.get("name") or ""), "plan_sale": plan_sale, "rack_jpy": rack_jpy, "list_total_jpy": list_jpy, "net_jpy": net_jpy, "instant_point_jpy": int(am.get("instantPoint") or 0), "instant_point_rate": float(am.get("instantPointRate") or 0.0), "coupon_jpy": int(((am.get("coupon") or {}).get("price")) or 0), "is_timesale": ctx_meta["from_timesale"] or plan_sale != "USUALLY" or rack_jpy > list_jpy, "is_quad_or_apt": sqm >= 25.0 or any(k.lower() in f"{name} {rname} {rtype}".lower() for k in QUAD_TERMS), "rating": rating, "review_count": reviews, "photo_candidates": _extract_photo_candidates(node, name, ctx_meta["stay_type"] == "onsen_scenic"), "booking_url": canonical_ikyu_booking_url(acc_id, ci, co, nights)}

def _extract_list_nodes(root: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    """Extract accommodation nodes and totalCount from ListPageDataIkyu payload."""
    for key, val in (root.get("data") or {}).items():
        if "ListPageDataIkyu" in key and isinstance(val, dict) and "listPageIkyu" in val:
            accs = val["listPageIkyu"].get("accommodations") or {}
            return [e["node"] for e in (accs.get("edges") or []) if isinstance(e, dict) and isinstance(e.get("node"), dict)], int(accs.get("totalCount") or 0)
    return [], 0

def _ingest_search_page(page: Page, url: str, pool: dict[tuple[str, str, str, str], dict[str, Any]], ctx_meta: dict[str, Any], max_per_page: int = 8) -> tuple[int, int, str]:
    """Fetch one search URL and upsert up to max_per_page valid unique candidates into pool."""
    root, status = _fetch_ikyu_nuxt(page, url)
    if status in ("BLOCKED_WAF", "BLOCKED_CAPTCHA") or not root:
        return 0, 0, status
    nodes, total_cnt = _extract_list_nodes(root)
    added = 0
    for node in nodes:
        if (cand := _build_ikyu_candidate(node, ctx_meta)) is not None:
            key = (cand["acc_id"], cand["city"], cand["stay_type"], cand["period"])
            prev = pool.get(key)
            if prev is None or cand["net_jpy"] < prev["net_jpy"] or (cand["is_timesale"] and not prev["is_timesale"] and cand["net_jpy"] <= prev["net_jpy"] * 1.05):
                pool[key] = cand
            added += 1
            if added >= max_per_page:
                break
    return added, total_cnt, "OK"

def _scrape_onsen_targets(page: Page, pool: dict[tuple[str, str, str, str], dict[str, Any]], valid_wins: list[tuple[str, str, str]], only_city: str = "") -> str:
    """Scrape all 44+ official Ikyu Onsen sub-area URLs plus regional catch-all pages."""
    onsen_wins = [w for w in valid_wins if w[2] in ("leg1_23dec_28dec", "jan_winter_dip", "post_cny_dip")] or valid_wins[:2]
    err_streak, target_hits = 0, {}
    for w_idx, (ci, co, period) in enumerate(onsen_wins[:3]):
        nights = (datetime.fromisoformat(co) - datetime.fromisoformat(ci)).days
        q = f"adc=1&cac=1&cbc=1&cid={ci.replace('-', '')}&cod={co.replace('-', '')}&discsort=1&lc={nights}&ppc=2&rc=1"
        for city, area_id, _, opath, stag in IKYU_ONSEN_TARGETS:
            if (only_city and city != only_city) or (w_idx == 2 and target_hits.get((city, area_id), 0) >= 3):
                continue
            meta = {"city": city, "stay_type": "onsen_scenic", "area_id": area_id, "scenic_tag": stag, "ci": ci, "co": co, "period": period, "nights": nights, "from_timesale": False}
            added, _, st = _ingest_search_page(page, f"{IKYU_BASE}{opath}si1/?{q}", pool, meta, max_per_page=8)
            err_streak = err_streak + 1 if st != "OK" else 0
            if st in ("BLOCKED_WAF", "BLOCKED_CAPTCHA") or err_streak >= 8:
                return st
            target_hits[(city, area_id)] = target_hits.get((city, area_id), 0) + added
    ci, co, period = onsen_wins[-1]
    nights = (datetime.fromisoformat(co) - datetime.fromisoformat(ci)).days
    q = f"adc=1&cac=1&cbc=1&cid={ci.replace('-', '')}&cod={co.replace('-', '')}&discsort=1&lc={nights}&ppc=2&rc=1"
    for city, opath, stag, pages in IKYU_REGIONAL_PAGES:
        if only_city and city != only_city:
            continue
        meta = {"city": city, "stay_type": "onsen_scenic", "area_id": stag, "scenic_tag": stag, "ci": ci, "co": co, "period": period, "nights": nights, "from_timesale": False}
        for pg in range(1, pages + 1):
            if _ingest_search_page(page, f"{IKYU_BASE}{opath}{'si1/' if pg == 1 else f'si1/p{pg}/'}?{q}", pool, meta, max_per_page=10)[2] in ("BLOCKED_WAF", "BLOCKED_CAPTCHA"):
                return "BLOCKED_WAF"
    return "OK"

def _collect_ikyu_candidates(page: Page, mode: str = "full") -> tuple[dict[tuple[str, str, str, str], dict[str, Any]], str]:
    """Scrape Ikyu 2A+2C city & 44+ official onsen sub-area targets across target date windows."""
    pool: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    today_s, err_streak = datetime.now(timezone.utc).date().isoformat(), 0
    only_city = "Nagano" if mode == "nagano-append" else ""
    valid_wins = [(ci, co, p) for ci, co, p in WINDOWS if ci > today_s and (datetime.fromisoformat(co) - datetime.fromisoformat(ci)).days <= 8 and validate_window_date(ci) and validate_window_date(co)]
    city_wins = [w for w in valid_wins if w[2] in ("leg1_23dec_28dec", "leg2_28dec_02jan", "jan_winter_dip", "post_cny_dip")] or valid_wins[:4]
    specs = [s for s in CITY_SPECS if s[0] == only_city] if only_city else list(CITY_SPECS)
    for ci, co, period in city_wins:
        nights = (datetime.fromisoformat(co) - datetime.fromisoformat(ci)).days
        q = f"adc=1&cac=1&cbc=1&cid={ci.replace('-', '')}&cod={co.replace('-', '')}&discsort=1&lc={nights}&ppc=2&rc=1"
        for city, path, _ in specs:
            meta = {"city": city, "stay_type": "city", "area_id": "city", "scenic_tag": "市區", "ci": ci, "co": co, "period": period, "nights": nights, "from_timesale": False}
            added, total_cnt, st = _ingest_search_page(page, f"{IKYU_BASE}{path}si1/?{q}", pool, meta, max_per_page=8)
            err_streak = err_streak + 1 if st != "OK" else 0
            if st in ("BLOCKED_WAF", "BLOCKED_CAPTCHA") or err_streak >= 6:
                return pool, st
            if added < 4 and total_cnt > 20:
                _ingest_search_page(page, f"{IKYU_BASE}{path}si1/p2/?{q}", pool, meta, max_per_page=8)
    onsen_st = _scrape_onsen_targets(page, pool, valid_wins, only_city=only_city)
    logger.info("Ikyu raw pool size=%d (%d unique acc_ids)", len(pool), len({k[0] for k in pool}))
    return pool, onsen_st

def _enrich_from_detail(page: Page, cand: dict[str, Any]) -> bool:
    """Fetch detail page __NUXT_DATA__ only when ListPageDataIkyu lacks room_name."""
    if cand.get("room_name"):
        return True
    root, status = _fetch_ikyu_nuxt(page, cand["booking_url"])
    if not root or status != "OK":
        return False
    for key, val in (root.get("data") or {}).items():
        if "PlansAndRooms" in key and isinstance(val, dict):
            picked = _pick_best_room_amount((((val.get("accommodation") or {}).get("searchRooms2") or {}).get("rooms") or {}).get("edges") or [], cand["nights"])
            if picked is None:
                return False
            room, am = picked
            plan = am.get("plan") or {}
            rack, lst, pname = int(am.get("amount") or cand["rack_jpy"]), int(am.get("baseDiscountAmount") or cand["list_total_jpy"]), str(plan.get("name") or "")
            cand.update({"room_name": str(room.get("name") or cand["room_name"]), "sqm": float(room.get("meterFrom") or cand["sqm"]), "plan_name": pname, "meal_name": str(((plan.get("meal") or {}).get("name")) or cand["meal_name"]), "rack_jpy": rack, "list_total_jpy": lst, "net_jpy": int(am.get("discountAmount") or cand["net_jpy"]), "instant_point_jpy": int(am.get("instantPoint") or cand["instant_point_jpy"]), "instant_point_rate": float(am.get("instantPointRate") or cand["instant_point_rate"]), "coupon_jpy": int(((am.get("coupon") or {}).get("price")) or 0), "is_timesale": cand["is_timesale"] or "タイムセール" in pname or rack > lst or str(plan.get("sale") or "") != "USUALLY", "capacity_max": int(room.get("capacityMax") or 0)})
            return True
    return False

def _normalize_jp_name(name: str) -> str:
    txt = re.sub(r"（[^）]*）|\([^\)]*\)|【[^】]*】|｜.*$", " ", unicodedata.normalize("NFKC", name).lower())
    return re.sub(r"[\s・･,.\-/~～!！?？&＆'’\"“”]+", "", txt)

def _rakuten_area_quotes(client: httpx.Client, city: str, stay_type: str, ci: str, co: str) -> list[tuple[str, int]]:
    """Query live Rakuten Travel JP 2A+2C vacant properties for (city, stay_type) and apply VISAGLOBAL5."""
    (y1, m1, d1), (y2, m2, d2) = ci.split("-"), co.split("-")
    quotes: dict[str, tuple[str, int]] = {}
    for f_cd, chu, shou, sai, onsen in RAKUTEN_AREAS.get((city, stay_type), ())[:3]:
        params = {"f_cd": f_cd, "f_dai": "japan", "f_chu": chu, "f_heya_su": "1", "f_nen1": y1, "f_tuki1": m1, "f_hi1": d1, "f_nen2": y2, "f_tuki2": m2, "f_hi2": d2, "f_otona_su": "2", "f_s1": "1", "f_s2": "1", "f_y1": "0", "f_y2": "0", "f_y3": "0", "f_y4": "0", "f_hyoji": "30", "f_sort": "hotel_kin_low", "f_page": "1"}
        params.update({k: v for k, v in (("f_shou", shou), ("f_sai", sai), ("f_onsen", onsen)) if v})
        try:
            resp = client.get(RAKUTEN_SEARCH_URL, params=params, timeout=20.0)
        except httpx.HTTPError:
            continue
        if resp.status_code != 200:
            continue
        for hno, body in re.findall(r'<li class="[^"]*htl-list-card[^"]*"[^>]*data-map-modal-hotel-no="(\d+)"[^>]*>(.*?)(?=<li class="[^"]*htl-list-card|$)', resp.text, re.S):
            nm, pm = re.search(rf'id="{hno}_link"[^>]*>(.*?)</a>', body, re.S), re.search(rf'id="total-{hno}-[^"]+" value="(\d+)"', body)
            if not (nm and pm):
                continue
            rname = " ".join(re.sub(r"<[^>]+>", " ", unescape(nm.group(1))).split())
            if stay_type == "city" and not _passes_location_and_terms(city, "city", rname, "", ""):
                continue
            post_jpy = int(pm.group(1)) - min(round(int(pm.group(1)) * 0.05), 8000)
            if hno not in quotes or post_jpy < quotes[hno][1]:
                quotes[hno] = (rname, post_jpy)
    return list(quotes.values())

def _match_rakuten_benchmark(cand: dict[str, Any], quotes: list[tuple[str, int]]) -> tuple[str, float]:
    """Match Ikyu property to live Rakuten post-VISAGLOBAL5 quote, area median, or Ikyu rack/list price."""
    target = _normalize_jp_name(cand["hotel_name"])
    target_core = target.replace("ホテル", "").replace("hotel", "")
    for rname, post_jpy in quotes:
        rnorm = _normalize_jp_name(rname)
        rcore = rnorm.replace("ホテル", "").replace("hotel", "")
        if not any((m in target) != (m in rnorm) for m in BRANCH_MARKERS) and (target == rnorm or (len(target_core) >= 6 and (target_core in rcore or rcore in target_core))):
            return "Rakuten Travel JP (post-VISAGLOBAL5)", jpy_to_hkd(post_jpy)
    if quotes:
        return ("Rakuten JP city-period 2A+2C median" if cand["stay_type"] == "city" else "Rakuten JP onsen-period 2A+2C median"), jpy_to_hkd(median(q[1] for q in quotes))
    return "Ikyu.com rack/list price (before instant point)", jpy_to_hkd(max(int(cand["rack_jpy"]), int(cand["list_total_jpy"])))

def _build_deal_record(cand: dict[str, Any], seq: int, bench_src: str, bench_hkd: float) -> dict[str, Any]:
    """Assemble standardized Ikyu hotel deal payload compatible with value_ranker.py."""
    list_jpy, list_hkd, post_hkd = cand["list_total_jpy"], jpy_to_hkd(cand["list_total_jpy"]), jpy_to_hkd(cand["net_jpy"])
    per_night = round(post_hkd / cand["nights"], 2)
    savings_pct = round((bench_hkd - post_hkd) / bench_hkd * 100.0, 1) if bench_hkd > 0 else 0.0
    score = round(max(0.0, min(40.0, 20.0 + savings_pct * 0.65)) + max(0.0, min(30.0, 30.0 - max(0.0, per_night - 450.0) / 85.0)) + max(0.0, min(20.0, (cand["rating"] - 3.5) * 14.0)) + (10.0 if cand["is_quad_or_apt"] else 5.0), 1)
    city3 = "NGN" if cand["city"] == "Nagano" else ("OKA" if "Okinawa" in cand["city"] else cand["city"][:3].upper())
    sqm_str = f" {cand['sqm']:g}m2" if cand["sqm"] > 0 else ""
    plan_tail = cand["plan_name"][:70] if cand["plan_name"] else ("タイムセール" if cand["is_timesale"] else "ポイント即時利用")
    cap_note = f" Room capacity up to {cand.get('capacity_max', 0)} guests." if (cand.get("capacity_max") or 0) >= 4 else ""
    parts = [f"{'Ikyu Time Sale' if cand['is_timesale'] else 'Ikyu Plan Discount'} (-{round((1.0 - list_jpy / cand['rack_jpy']) * 100.0, 1)}%)" if cand["rack_jpy"] > list_jpy else ("Ikyu Time Sale" if cand["is_timesale"] else "")]
    if cand["instant_point_jpy"] > 0:
        parts.append(f"Instant Point {cand['instant_point_rate']:.1f}% (-JPY {cand['instant_point_jpy']:,})")
    if cand["coupon_jpy"] > 0:
        parts.append(f"Hotel Coupon (-JPY {cand['coupon_jpy']:,})")
    coupon_str = " + ".join(p for p in parts if p) or "Ikyu Instant Point Discount"
    return {"deal_id": f"HTL-IKYU-{city3}-{cand['checkin'].replace('-', '')}-{seq:03d}", "primary_source": "Ikyu.com", "stay_type": cand["stay_type"], "scenic_area": cand["scenic_area"], "ikyu_area_hint": cand["ikyu_area_hint"], "hotel_name": cand["hotel_name"], "city": cand["city"], "area": cand["area"], "checkin": cand["checkin"], "checkout": cand["checkout"], "nights": cand["nights"], "period": cand["period"], "room_type": f"{cand['room_name']}{sqm_str} {cand['meal_name']} | {plan_tail}".strip(" |"), "child_policy_note": f"Explicitly priced for 2A+2C (cac=1, cbc=1: elementary upper age 10 & lower age 7) on Ikyu.com.{cap_note}", "list_total_jpy": list_jpy, "net_jpy": int(cand["net_jpy"]), "list_total_hkd": list_hkd, "rakuten_total_jpy": list_jpy, "rakuten_total_hkd": list_hkd, "per_night_hkd": per_night, "coupon_applied": coupon_str, "post_coupon_total_hkd": post_hkd, "benchmark_source": bench_src, "benchmark_total_hkd": bench_hkd, "savings_vs_benchmark_pct": savings_pct, "deep_value_score": score, "rating": cand["rating"], "review_count": cand["review_count"], "photo_candidates": cand.get("photo_candidates") or [], "booking_url": cand["booking_url"], "scraped_at": datetime.now(timezone.utc).isoformat()}

def _select_shortlist(pool: dict[tuple[str, str, str, str], dict[str, Any]], cap: int = 340) -> list[dict[str, Any]]:
    """Prioritize unique acc_id properties across all sub-areas before adding second-period quotes."""
    ranked = sorted(pool.values(), key=lambda c: (not (c["is_timesale"] or c["instant_point_rate"] >= 10.0), not c["is_quad_or_apt"], round(c["net_jpy"] / c["nights"])))
    by_area: dict[str, list[dict[str, Any]]] = {}
    for c in ranked:
        by_area.setdefault(f"{c['city']}|{c['stay_type']}|{c['scenic_area']}", []).append(c)
    shortlist, seen_acc, seen_ap = [], set(), set()
    for depth in range(10):
        for area_key in sorted(by_area.keys()):
            for c in by_area[area_key][depth : depth + 2]:
                if len(shortlist) >= cap:
                    return shortlist
                if c["acc_id"] not in seen_acc:
                    seen_acc.add(c["acc_id"])
                    seen_ap.add((c["acc_id"], c["period"]))
                    shortlist.append(c)
                    break
    for c in ranked:
        if len(shortlist) < cap and (c["acc_id"], c["period"]) not in seen_ap:
            seen_ap.add((c["acc_id"], c["period"]))
            shortlist.append(c)
    return shortlist

def _pick_balanced_final(deals: list[dict[str, Any]], cap: int = 320) -> list[dict[str, Any]]:
    """Select up to cap deals prioritizing unique normalized hotel names across all areas."""
    ranked = sorted(deals, key=lambda d: float(d["deep_value_score"]), reverse=True)
    chosen, seen_names, used_ids = [], set(), set()
    for pass_unique in (True, False):
        for deal in ranked:
            nk = _normalize_jp_name(deal["hotel_name"])
            if len(chosen) < cap and ((pass_unique and nk not in seen_names) or (not pass_unique and id(deal) not in used_ids)):
                seen_names.add(nk)
                used_ids.add(id(deal))
                chosen.append(deal)
    for idx, deal in enumerate(chosen, start=1):
        city3 = "NGN" if deal["city"] == "Nagano" else ("OKA" if "Okinawa" in deal["city"] else deal["city"][:3].upper())
        deal["deal_id"] = f"HTL-IKYU-{city3}-{deal['checkin'].replace('-', '')}-{idx:03d}"
    return chosen

def run_ikyu_scraper(mode: str = "full") -> dict[str, Any]:
    """Run live Ikyu.com scrape across 44+ official onsen sub-areas + city hubs and save JSON."""
    out_path = DATA_DIR / "hotels_ikyu.json"
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(executable_path=CHROME_FALLBACK, headless=False) if os.path.exists(CHROME_FALLBACK) else p.chromium.launch(channel="chrome", headless=False)
        except PlaywrightError:
            browser = p.chromium.launch(channel="chrome", headless=False)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ja-JP")
        page = ctx.new_page()
        try:
            pool, ikyu_status = _collect_ikyu_candidates(page, mode=mode)
            verified = [c for c in _select_shortlist(pool, cap=40 if mode == "nagano-append" else 340) if _enrich_from_detail(page, c)]
        finally:
            ctx.close()
            browser.close()
    rkeys = sorted({(c["city"], c["stay_type"], c["checkin"], c["checkout"]) for c in verified})
    with httpx.Client(headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}, follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=6) as rpool:
            rakuten_cache = dict(zip(rkeys, rpool.map(lambda k: _rakuten_area_quotes(client, *k), rkeys)))
    deals = [d for cand in verified if (d := _build_deal_record(cand, 1, *_match_rakuten_benchmark(cand, rakuten_cache.get((cand["city"], cand["stay_type"], cand["checkin"], cand["checkout"]), [])))) and (cand["stay_type"] == "onsen_scenic" or d["savings_vs_benchmark_pct"] >= -18.0 or cand["instant_point_rate"] >= 10.0 or cand["is_timesale"])]
    prev_all = load_json(out_path).get("deals", []) if out_path.exists() else []
    today_s = date.today().isoformat()
    prev_future = [d for d in prev_all if str(d.get("checkin") or "") >= today_s and validate_window_date(str(d.get("checkin") or "")) and validate_window_date(str(d.get("checkout") or ""))]
    is_degraded = ikyu_status != "OK" or (mode == "full" and len(deals) < 50)
    if mode == "nagano-append" and prev_future:
        prev = [d for d in prev_future if d.get("city") != "Nagano"]
        final_deals = sorted(_pick_balanced_final(deals, cap=30) + prev, key=lambda d: float(d["deep_value_score"]), reverse=True)
    elif is_degraded and prev_future:
        fresh_stays = {(_normalize_jp_name(str(d.get("hotel_name") or "")), str(d.get("checkin") or ""), str(d.get("checkout") or "")) for d in deals}
        kept_prev = [d for d in prev_future if (_normalize_jp_name(str(d.get("hotel_name") or "")), str(d.get("checkin") or ""), str(d.get("checkout") or "")) not in fresh_stays]
        final_deals = _pick_balanced_final([*deals, *kept_prev], cap=320)
        logger.warning("Ikyu degraded (%s, fresh=%d); preserved %d prior future deals -> total=%d", ikyu_status, len(deals), len(kept_prev), len(final_deals))
    else:
        final_deals = _pick_balanced_final(deals, cap=320)
    err_tag = ikyu_status if ikyu_status != "OK" else "PARTIAL_LOW_YIELD"
    status_val = (f"PARTIAL_{err_tag}" if deals and not err_tag.startswith("PARTIAL_") else err_tag) if is_degraded else ("OK" if final_deals else ikyu_status)
    payload = {
        "scrape_timestamp": datetime.now(timezone.utc).isoformat() if (deals and not is_degraded) else (load_json(out_path).get("scrape_timestamp") if out_path.exists() else datetime.now(timezone.utc).isoformat()),
        "fx_rate_jpy_to_hkd": JPY_TO_HKD, "fx_source": FX_SOURCE, "fx_timestamp": FX_TIMESTAMP, "party": PARTY,
        "sources_status": {"ikyu_jp": status_val}, "fresh_deals_count": len(deals),
        "total_deals": len(final_deals), "deals": final_deals,
    }
    if final_deals or not out_path.exists():
        save_json(payload, out_path)
    return payload

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Scrape live 2A+2C Ikyu JP city & onsen deals.")
    parser.add_argument("--mode", choices=("full", "nagano-append"), default="full")
    result = run_ikyu_scraper(mode=parser.parse_args().mode)
    st = str(result["sources_status"].get("ikyu_jp") or "")
    logger.info("Ikyu scrape complete: fresh=%d, total_deals=%d, ikyu_jp=%s", int(result.get("fresh_deals_count") or 0), result["total_deals"], st)
    if st != "OK":
        sys.exit(2)
