"""Live JTB Japan (www.jtb.co.jp/kokunai-hotel/) 2A+2C family & onsen hotel scraper."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
import json, logging, os, re, unicodedata
from statistics import median
from typing import Any
import httpx
from scrapers.config import DATA_DIR, FX_SOURCE, FX_TIMESTAMP, JPY_TO_HKD, PARTY, jpy_to_hkd, load_json, save_json, validate_window_date
from scrapers.ikyu_onsen_areas import (
    ALL_WINDOWS, BAD_TERMS, BRANCH_MARKERS, CITY_AREA_RULES, JTB_AREA_SPECS,
    QUAD_TERMS, RAKUTEN_AREAS, resolve_scenic_area,
)

from scrapers.hotel_coverage import HK_TZ, http_failure, make_report, run_checked_tasks

logger = logging.getLogger(__name__)
JTB_BASE = os.environ.get("JTB_BASE_URL", "https://www.jtb.co.jp")
RAKUTEN_SEARCH_URL = os.environ.get("RAKUTEN_SEARCH_URL", "https://search.travel.rakuten.co.jp/ds/vacant/searchVacant")
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36", "Accept-Language": "ja,en;q=0.9"}
NEXT_DATA_RE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)


def _norm_text(raw: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", str(raw or "")).split())


def _norm_jp_name(name: str) -> str:
    txt = re.sub(r"（[^）]*）|\([^\)]*\)|【[^】]*】|＜[^＞]*＞|｜.*$", " ", _norm_text(name).lower())
    return re.sub(r"[\s・･,.\-/~～!！?？&＆'’\"“”]+", "", txt)


def _extract_state(html: str) -> dict[str, Any] | None:
    match = NEXT_DATA_RE.search(html)
    if not match:
        return None
    try:
        state = (json.loads(match.group(1)).get("props") or {}).get("initialState")
        return state if isinstance(state, dict) else None
    except ValueError:
        return None


def _check_block(resp: httpx.Response) -> str:
    failure = http_failure(resp.status_code, resp.text, resp.url.path)
    return failure if failure in ("BLOCKED_ACCESS", "BLOCKED_CAPTCHA") else ""



def _parse_rating(review: dict[str, Any]) -> tuple[float, int]:
    jtb_cnt, jtb_pt = int(review.get("jtbQuestionnaireCount") or 0), float(((review.get("jtbTotalRating") or {}).get("point")) or 0.0)
    rrb_cnt, rrb_pt = int(review.get("rrbReviewCount") or 0), float(((review.get("rrbTotalRating") or {}).get("point")) or 0.0)
    parts = [(round(jtb_pt / 20.0, 2), jtb_cnt)] if (jtb_pt > 0 and jtb_cnt > 0) else []
    if rrb_pt > 0 and rrb_cnt > 0:
        parts.append((round(rrb_pt, 2), rrb_cnt))
    if not parts:
        return 0.0, jtb_cnt + rrb_cnt
    return round(sum(p * c for p, c in parts) / sum(c for _, c in parts), 2), jtb_cnt + rrb_cnt


def _price_pair(obj: dict[str, Any]) -> tuple[int, int]:
    tp = obj.get("totalPriceInfo") or {}
    units = tp.get("totalUnitPriceArray") or []
    return int(tp.get("minTotalPrice") or 0), int((units[0] or {}).get("minTotalUnitPrice") or 0) if units else 0


def _passes_filters(hotel: dict[str, Any], spec: tuple[str, str, str, str, str, bool]) -> bool:
    """Filter hotel card by stay_type rules, quality, and strict 4-guest pricing sanity."""
    city, stay_type, _, slug, _, _ = spec
    name = _norm_text(hotel.get("name") or "")
    area = hotel.get("area") or {}
    area_str = _norm_text(f"{area.get('areaName', '')} {hotel.get('address', '')}")
    if not name or any(b.lower() in f"{name} {area_str}".lower() for b in (*BAD_TERMS, "キャンプ", "グランピング", "シェアハウス")):
        return False
    rating, reviews = _parse_rating(hotel.get("review") or {})
    min_total, unit_p = _price_pair(hotel)
    if rating < 3.8 or reviews < (12 if stay_type == "city" else 5) or min_total <= 0 or (unit_p > 0 and min_total < unit_p * 2.2):
        return False
    loc = f"{name} {area_str}"
    if stay_type == "city":
        bad_loc, req_loc = CITY_AREA_RULES.get(city, ((), ()))
        return not any(b in loc for b in bad_loc) and (not req_loc or any(r in loc for r in req_loc))
    has_onsen = bool((hotel.get("hotelFacilityIcon") or {}).get("hasOnsen"))
    if slug == "0101":
        return "定山渓" in loc
    return (has_onsen or "有馬" in loc) if slug == "2801" else True


def _fetch_list_spec(client: httpx.Client, spec: tuple[str, str, str, str, str, bool], window: tuple[str, str, str]) -> tuple[list[dict[str, Any]], str]:
    """Fetch one JTB 2A+2C (roomassign=m2a2) list page and extract valid candidates."""
    city, stay_type, scenic_tag, slug, kodawari, _ = spec
    ci, co, period = window
    nights = (datetime.fromisoformat(co) - datetime.fromisoformat(ci)).days
    params = {"godate": ci.replace("-", ""), "staynight": str(nights), "room": "1", "roomassign": "m2a2", "hotellistsort": "low"}
    if kodawari:
        params["kodawari"] = kodawari
    try:
        resp = client.get(f"{JTB_BASE}/kokunai-hotel/list/{slug}/", params=params, timeout=22.0)
    except httpx.TimeoutException:
        return [], "TIMEOUT"
    except httpx.HTTPError as exc:
        logger.warning("JTB list failed %s %s: %s", slug, ci, exc)
        return [], "ERROR"
    if (blk := _check_block(resp)):
        return [], blk
    state = _extract_state(resp.text) if resp.status_code == 200 else None
    if not state:
        return [], f"HTTP_{resp.status_code}" if resp.status_code != 200 else "NO_NEXT_DATA"
    hl_obj = state.get("hotelList") or {}
    view = hl_obj.get("view") or {}
    if (str(view.get("roomassign") or "") != "m2a2" or str(view.get("staynight") or "") != str(nights)
            or resp.url.params.get("godate") != params["godate"]):
        return [], "PARAM_MISMATCH"
    rows = ((hl_obj.get("result") or {}).get("hotels") or {}).get("hotelList")
    if not isinstance(rows, list):
        return [], "ERROR"
    if not rows:
        return [], "EMPTY"
    cands: list[dict[str, Any]] = []
    for hotel in rows:
        if not _passes_filters(hotel, spec):
            continue
        rating, reviews = _parse_rating(hotel.get("review") or {})
        area = hotel.get("area") or {}
        area_name = _norm_text(area.get("areaName") or area.get("subareaName") or city)
        name, hid = _norm_text(hotel.get("name") or ""), str(hotel.get("hotelId") or "")
        min_total, unit_p = _price_pair(hotel)
        scenic = resolve_scenic_area(stay_type, scenic_tag, f"{area_name} {name}")
        cands.append({
            "hotel_id": hid, "hotel_name": name, "city": city, "stay_type": stay_type, "scenic_area": scenic,
            "area": area_name[:90] or city, "checkin": ci, "checkout": co, "nights": nights, "period": period,
            "list_total_jpy": min_total, "unit_adult_jpy": unit_p, "rating": rating, "review_count": reviews,
            "booking_url": f"{JTB_BASE}/kokunai-hotel/htl/{hid}/plan/?godate={ci.replace('-', '')}&staynight={nights}&room=1&roomassign=m2a2&planlistsort=low",
        })
    return cands, "OK"


def _pick_best_plan(plans: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Pick cheapest valid 2A+2C (childA accepted, capacity>=4) plan preferring non-smoking family rooms."""
    best, best_key = None, None
    for plan in plans:
        icons, pax = plan.get("planFacilityIcon") or {}, plan.get("paxReceiveInfo") or {}
        if icons.get("isLadiesRoomPlan") or plan.get("isLadiesRoomPlan") or (pax and not pax.get("childA", True)) or int(plan.get("capacityMax") or 4) < 4:
            continue
        room_txt = _norm_text(f"{plan.get('roomTypeAlias') or ''} {plan.get('displayPlanName') or ''}")
        total_jpy, unit_p = _price_pair(plan)
        if total_jpy <= 0 or (unit_p > 0 and total_jpy < unit_p * 2.2) or any(b.lower() in room_txt.lower() for b in BAD_TERMS):
            continue
        key = (not (icons.get("isNoSmoking") or "禁煙" in room_txt), not any(k.lower() in room_txt.lower() for k in QUAD_TERMS), total_jpy)
        if best_key is None or key < best_key:
            best, best_key = plan, key
    return best


def _enrich_plan_detail(client: httpx.Client, cand: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
    """Fetch JTB hotel plan page to verify exact 2A+2C room, meal, capacity, and tax-included total."""
    try:
        resp = client.get(cand["booking_url"], timeout=22.0)
    except httpx.TimeoutException:
        return None, "TIMEOUT"
    except httpx.HTTPError as exc:
        logger.warning("JTB quote verification failed: %s", exc)
        return None, "ERROR"
    if blocked := _check_block(resp):
        return None, blocked
    state = _extract_state(resp.text) if resp.status_code == 200 else None
    if not state or resp.url.params.get("roomassign") != "m2a2" or resp.url.params.get("godate") != cand["checkin"].replace("-", ""):
        return None, "ERROR"
    groups = (((state.get("planList") or {}).get("result") or {}).get("plans") or {}).get("planListGroup")
    if not isinstance(groups, list):
        return None, "ERROR"
    picked = _pick_best_plan([p for g in groups for p in (g.get("planList") or []) if isinstance(p, dict)])
    if picked is None:
        return None, "EMPTY" if not groups else "OK"
    total_jpy, unit_p = _price_pair(picked)
    icons = picked.get("planFacilityIcon") or {}
    meal = _norm_text(((icons.get("mealTypeInfo") or {}).get("name")) or "食事なし")
    rstyle = _norm_text(((icons.get("roomStyleInfo") or {}).get("name")) or "")
    ralias = _norm_text(picked.get("roomTypeAlias") or rstyle or "ファミリールーム")
    rdesc, pname = _norm_text(picked.get("roomDescStr") or ""), _norm_text(picked.get("displayPlanName") or picked.get("rateName") or "")
    is_quad = any(k.lower() in f"{ralias} {rstyle} {pname}".lower() for k in QUAD_TERMS)
    return {
        **cand, "list_total_jpy": total_jpy, "unit_adult_jpy": unit_p,
        "room_type": f"{' '.join(x for x in (ralias, rdesc, meal) if x)} | {pname[:65]}".strip(" |"),
        "meal_name": meal, "is_timesale": bool(icons.get("isTimesale") or "タイムセール" in pname),
        "is_quad_or_apt": is_quad or cand["stay_type"] == "onsen_scenic", "capacity_max": int(picked.get("capacityMax") or 4), "scraped_at": datetime.now(timezone.utc).isoformat(),
    }, "OK"


def _select_shortlist(cands: list[dict[str, Any]], target: int = 240) -> list[dict[str, Any]]:
    """Prioritize unique JTB hotel_ids across all sub-areas before adding second-period quotes."""
    dedup: dict[tuple[str, str, str], dict[str, Any]] = {}
    for c in cands:
        key = (c["hotel_id"], c["checkin"], c["checkout"])
        if key not in dedup or c["list_total_jpy"] < dedup[key]["list_total_jpy"]:
            dedup[key] = c
    by_area: dict[str, list[dict[str, Any]]] = {}
    for c in dedup.values():
        by_area.setdefault(f"{c['city']}|{c['stay_type']}|{c['scenic_area']}", []).append(c)
    for rows in by_area.values():
        rows.sort(key=lambda x: (x["rating"] < 4.0, round(x["list_total_jpy"] / x["nights"])))
    picked, seen_codes, seen_hp = [], set(), set()
    for depth in range(10):
        for akey in sorted(by_area.keys()):
            for cand in by_area[akey][depth : depth + 2]:
                if len(picked) >= target:
                    return picked
                if cand["hotel_id"] not in seen_codes:
                    seen_codes.add(cand["hotel_id"])
                    seen_hp.add((cand["hotel_id"], cand["period"]))
                    picked.append(cand)
                    break
    for cand in sorted(dedup.values(), key=lambda x: round(x["list_total_jpy"] / x["nights"])):
        if len(picked) < target and (cand["hotel_id"], cand["period"]) not in seen_hp:
            seen_hp.add((cand["hotel_id"], cand["period"]))
            picked.append(cand)
    return picked


def _rakuten_quotes(client: httpx.Client, city: str, stay_type: str, ci: str, co: str) -> list[tuple[str, int]]:
    """Fetch live Rakuten JP 2A+2C vacant totals (post-VISAGLOBAL5) for cross-benchmarking."""
    (y1, m1, d1), (y2, m2, d2) = ci.split("-"), co.split("-")
    out: list[tuple[str, int]] = []
    for f_cd, chu, shou, sai, onsen in RAKUTEN_AREAS.get((city, stay_type), ())[:2]:
        params = {"f_cd": f_cd, "f_dai": "japan", "f_chu": chu, "f_heya_su": "1", "f_nen1": y1, "f_tuki1": m1, "f_hi1": d1, "f_nen2": y2, "f_tuki2": m2, "f_hi2": d2, "f_otona_su": "2", "f_s1": "1", "f_s2": "1", "f_y1": "0", "f_y2": "0", "f_y3": "0", "f_y4": "0", "f_hyoji": "30", "f_sort": "hotel_kin_low", "f_page": "1"}
        params.update({k: v for k, v in (("f_shou", shou), ("f_sai", sai), ("f_onsen", onsen)) if v})
        try:
            resp = client.get(RAKUTEN_SEARCH_URL, params=params, timeout=18.0)
        except httpx.HTTPError:
            continue
        if resp.status_code != 200:
            continue
        for hno, body in re.findall(r'<li class="[^"]*htl-list-card[^"]*"[^>]*data-map-modal-hotel-no="(\d+)"[^>]*>(.*?)(?=<li class="[^"]*htl-list-card|$)', resp.text, re.S):
            nm, pm = re.search(rf'id="{hno}_link"[^>]*>(.*?)</a>', body, re.S), re.search(rf'id="total-{hno}-[^"]+" value="(\d+)"', body)
            if nm and pm:
                rname = _norm_text(re.sub(r"<[^>]+>", " ", unescape(nm.group(1))))
                if not any(b.lower() in rname.lower() for b in BAD_TERMS):
                    tot = int(pm.group(1))
                    out.append((rname, tot))
    return out


def _match_benchmark(cand: dict[str, Any], quotes: list[tuple[str, int]]) -> tuple[str, float]:
    if not quotes:
        return "JTB Japan Online List", jpy_to_hkd(cand["list_total_jpy"])
    target = _norm_jp_name(cand["hotel_name"])
    tcore = target.replace("ホテル", "").replace("hotel", "")
    for rname, post_jpy in quotes:
        rnorm = _norm_jp_name(rname)
        rcore = rnorm.replace("ホテル", "").replace("hotel", "")
        if not any((m in target) != (m in rnorm) for m in BRANCH_MARKERS) and (target == rnorm or (len(tcore) >= 6 and (tcore in rcore or rcore in tcore))):
            return "Rakuten Travel JP (post-VISAGLOBAL5)", jpy_to_hkd(post_jpy)
    return "Rakuten JP city-period 2A+2C median", jpy_to_hkd(median(q[1] for q in quotes))


def _build_deal(cand: dict[str, Any], seq: int, bench_src: str, bench_hkd: float) -> dict[str, Any]:
    """Assemble standardized JTB deal payload matching Rakuten and Ikyu schema."""
    list_jpy, list_hkd = cand["list_total_jpy"], jpy_to_hkd(cand["list_total_jpy"])
    per_night = round(list_hkd / cand["nights"], 2)
    savings = round((bench_hkd - list_hkd) / bench_hkd * 100.0, 1) if bench_hkd > 0 else 0.0
    score = round(max(0.0, min(40.0, 20.0 + savings * 0.65)) + max(0.0, min(30.0, 30.0 - max(0.0, per_night - 450.0) / 85.0)) + max(0.0, min(20.0, (cand["rating"] - 3.5) * 14.0)) + (10.0 if cand["is_quad_or_apt"] else 5.0), 1)
    city3 = "NGN" if cand["city"] == "Nagano" else ("OKA" if "Okinawa" in cand["city"] else cand["city"][:3].upper())
    rate_tag = "JTB Japan Time Sale Direct Rate" if cand["is_timesale"] else "JTB Japan Online Direct Rate"
    if cand["meal_name"] and cand["meal_name"] != "食事なし":
        rate_tag = f"{rate_tag} ({cand['meal_name']})"
    unit_note = f" (adult JPY {cand['unit_adult_jpy']:,}/pax vs 4-pax total JPY {list_jpy:,})" if cand["unit_adult_jpy"] > 0 else ""
    return {"deal_id": f"HTL-JTB-{city3}-{cand['checkin'].replace('-', '')}-{seq:03d}", "primary_source": "JTB Japan", "stay_type": cand["stay_type"], "scenic_area": cand["scenic_area"], "hotel_name": cand["hotel_name"], "city": cand["city"], "area": cand["area"], "checkin": cand["checkin"], "checkout": cand["checkout"], "nights": cand["nights"], "period": cand["period"], "room_type": cand["room_type"], "child_policy_note": f"Explicitly priced for 2A+2C on JTB Japan (roomassign=m2a2: 2 adults + 2 elementary childA with bed/meal for ages 10 & 7; max {cand['capacity_max']} pax){unit_note}.", "list_total_jpy": list_jpy, "list_total_hkd": list_hkd, "rakuten_total_jpy": list_jpy, "rakuten_total_hkd": list_hkd, "per_night_hkd": per_night, "coupon_applied": rate_tag, "post_coupon_total_hkd": list_hkd, "benchmark_source": bench_src, "benchmark_total_hkd": bench_hkd, "savings_vs_benchmark_pct": savings, "deep_value_score": score, "rating": cand["rating"], "review_count": cand["review_count"], "booking_url": cand["booking_url"], "scraped_at": cand["scraped_at"]}


def _jtb_code_of(deal: dict[str, Any]) -> str:
    m = re.search(r"/htl/([A-Za-z0-9]+)/", str(deal.get("booking_url") or ""))
    return m.group(1) if m else _norm_jp_name(str(deal.get("hotel_name") or ""))


def _balance_final(deals: list[dict[str, Any]], cap: int = 210) -> list[dict[str, Any]]:
    """Deduplicate strictly by JTB code and normalized hotel_name across all sub-areas."""
    ranked = sorted(deals, key=lambda x: float(x["deep_value_score"]), reverse=True)
    chosen, seen_codes, seen_names = [], set(), set()
    for deal in ranked:
        if len(chosen) >= cap:
            break
        code, nname = _jtb_code_of(deal), _norm_jp_name(deal["hotel_name"])
        if code not in seen_codes and nname not in seen_names:
            seen_codes.add(code)
            seen_names.add(nname)
            chosen.append(deal)
    for idx, deal in enumerate(chosen, start=1):
        city3 = "NGN" if deal["city"] == "Nagano" else ("OKA" if "Okinawa" in deal["city"] else deal["city"][:3].upper())
        deal["deal_id"] = f"HTL-JTB-{city3}-{deal['checkin'].replace('-', '')}-{idx:03d}"
    return chosen


def _search_tasks(today_s: str, mode: str = "full") -> list:
    sel_wins = (ALL_WINDOWS[0], ALL_WINDOWS[2], ALL_WINDOWS[3], ALL_WINDOWS[6], ALL_WINDOWS[8])
    valid_windows = [w for w in sel_wins if w[0] > today_s and validate_window_date(w[0]) and validate_window_date(w[1])]
    specs = [s for s in JTB_AREA_SPECS if s[0] == "Nagano"] if mode == "nagano-append" else list(JTB_AREA_SPECS)
    return [(spec, win) for win in valid_windows for spec in specs if not win[2].startswith("full_") or spec[5]]


def _search_key(task: tuple) -> list[str]:
    (city, kind, scenic, slug, selector, _), (ci, co, _) = task
    return ["search", city, kind, scenic, slug, selector, ci, co]


def required_search_keys(today_s: str, mode: str = "full") -> list[list[str]]:
    return [_search_key(task) for task in _search_tasks(today_s, mode)]


def run_jtb_scraper(mode: str = "full") -> dict[str, Any]:
    """Run JTB's bounded family search and check selected room quotes."""
    today_s = datetime.now(HK_TZ).date().isoformat()
    tasks = _search_tasks(today_s, mode)
    expected = [_search_key(task) for task in tasks]
    enriched, rk_cache = [], {}
    with httpx.Client(headers=HEADERS, follow_redirects=True) as client:
        replies = run_checked_tasks(tasks, lambda t: _fetch_list_spec(client, *t), workers=8)
        outcomes = [(key, status) for key, (_, status) in zip(expected, replies)]
        report = make_report(expected, outcomes)
        if report["status"] == "OK":
            all_cands = [candidate for rows, _ in replies for candidate in rows or []]
            shortlist = _select_shortlist(all_cands, target=40 if mode == "nagano-append" else 240)
            detail_keys = [["detail", c["hotel_id"], c["checkin"], c["checkout"]] for c in shortlist]
            details = run_checked_tasks(shortlist, lambda c: _enrich_plan_detail(client, c), workers=8)
            outcomes.extend((key, status) for key, (_, status) in zip(detail_keys, details))
            report = make_report(expected + detail_keys, outcomes)
            if report["status"] == "OK":
                enriched = [item for item, _ in details if item]
                rk_keys = sorted({(c["city"], c["stay_type"], c["checkin"], c["checkout"]) for c in enriched})
                with ThreadPoolExecutor(max_workers=8) as pool:
                    rk_cache = dict(zip(rk_keys, pool.map(lambda k: _rakuten_quotes(client, *k), rk_keys)))
    raw_deals = [_build_deal(c, idx, *_match_benchmark(c, rk_cache.get((c["city"], c["stay_type"], c["checkin"], c["checkout"]), []))) for idx, c in enumerate(enriched, start=1)]
    out_path = DATA_DIR / "hotels_jtb.json"
    if mode == "nagano-append" and out_path.exists():
        prev = [d for d in load_json(out_path).get("deals", []) if d.get("city") != "Nagano"]
        final_deals = sorted(_balance_final(raw_deals, cap=25) + prev, key=lambda d: float(d["deep_value_score"]), reverse=True)
    else:
        final_deals = _balance_final(raw_deals, cap=210)
    payload = {"scrape_timestamp": datetime.now(timezone.utc).isoformat(), "fx_rate_jpy_to_hkd": JPY_TO_HKD, "fx_source": FX_SOURCE, "fx_timestamp": FX_TIMESTAMP, "party": PARTY, "pricing_verification": "Verified roomassign=m2a2 (2 adults + 2 elementary childA with bed/meal) and totalPriceInfo.minTotalPrice >= 2.2x minTotalUnitPrice on list and plan detail pages.", "coverage_day_hkt": today_s, "query_coverage": report, "sources_status": {"jtb_jp": report["status"]}, "total_deals": len(final_deals), "deals": final_deals}
    if report["status"] == "OK" or DATA_DIR.parent.name.startswith(".refresh-"):
        save_json(payload, out_path)
    logger.info("Saved %d verified JTB deals to %s", len(final_deals), out_path)
    return payload


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Scrape live 2A+2C JTB Japan family & onsen deals.")
    parser.add_argument("--mode", choices=("full", "nagano-append"), default="full")
    res = run_jtb_scraper(mode=parser.parse_args().mode)
    logger.info("JTB scrape complete: total_deals=%d, status=%s", res["total_deals"], res["sources_status"]["jtb_jp"])
