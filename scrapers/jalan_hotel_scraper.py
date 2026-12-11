"""Live Jalan.net (じゃらん) 2A+2C (2 adults + 2 elementary children, 1 room) family & onsen hotel scraper."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from html import unescape
import logging, os, re, time, unicodedata
from statistics import median
from typing import Any
from urllib.parse import parse_qs, urlparse
import httpx

from analysis.hotel_deduper import normalize_hotel_pricing
from analysis.transit_planner import annotate_hotels_with_transit
from scrapers.config import DATA_DIR, FX_SOURCE, FX_TIMESTAMP, JPY_TO_HKD, PARTY, jpy_to_hkd, load_json, save_json, validate_window_date
from scrapers.hotel_coverage import HK_TZ, make_report
from scrapers.hotel_source_links import build_jalan_plan_url, enrich_hotel_links
from scrapers.ikyu_onsen_areas import BAD_TERMS, CITY_AREA_RULES, QUAD_TERMS, resolve_scenic_area

logger = logging.getLogger(__name__)
JALAN_BASE = os.environ.get("JALAN_BASE_URL", "https://www.jalan.net")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ja-JP,ja;q=0.9,en;q=0.7",
    "Referer": "https://www.jalan.net/",
}
CITY_CODE3 = {"Tokyo": "TYO", "Osaka": "OSA", "Kyoto": "KYO", "Nagoya": "NGO", "Nagano": "NGN", "Fukuoka": "FUK", "Sapporo": "SAP", "Okinawa (Naha)": "OKA"}
EXTRA_BAD_TERMS = (*BAD_TERMS, "キャンプ", "グランピング", "トレーラー", "コテージのみ")

# (city, stay_type, default_scenic, ken_cd, lrg_cd, checkin, checkout, period)
JALAN_JOBS: tuple[tuple[str, str, str, str, str, str, str, str], ...] = (
    ("Nagoya", "city", "市區", "230000", "230200", "2026-12-23", "2026-12-24", "leg1_23dec_28dec"),
    ("Nagoya", "city", "市區", "230000", "230200", "2026-12-31", "2027-01-03", "leg2_28dec_03jan"),
    ("Nagoya", "city", "市區", "230000", "230200", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "160000", "162200", "2026-12-24", "2026-12-27", "leg1_23dec_28dec"),
    ("Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "160000", "162300", "2026-12-24", "2026-12-27", "leg1_23dec_28dec"),
    ("Nagano", "onsen_scenic", "上諏訪・蓼科・白樺湖溫泉", "160000", "161900", "2026-12-25", "2026-12-27", "leg1_23dec_28dec"),
    ("Nagano", "onsen_scenic", "輕井澤・小諸溫泉", "160000", "161400", "2026-12-24", "2026-12-27", "leg1_23dec_28dec"),
    ("Nagano", "onsen_scenic", "湯田中渋・別所溫泉", "160000", "160600", "2026-12-25", "2026-12-28", "leg1_23dec_28dec"),
    ("Nagano", "city", "市區", "160000", "160200", "2026-12-24", "2026-12-27", "leg1_23dec_28dec"),
    ("Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", "220000", "220200", "2026-12-27", "2026-12-29", "leg1_23dec_28dec"),
    ("Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", "220000", "220300", "2026-12-27", "2026-12-29", "leg1_23dec_28dec"),
    ("Nagoya", "onsen_scenic", "下呂溫泉", "220000", "220500", "2026-12-27", "2026-12-29", "leg1_23dec_28dec"),
    ("Nagoya", "onsen_scenic", "加賀・和倉溫泉", "190000", "192000", "2026-12-29", "2026-12-31", "leg2_28dec_02jan"),
    ("Nagoya", "onsen_scenic", "加賀・和倉溫泉", "190000", "192600", "2026-12-29", "2026-12-31", "leg2_28dec_02jan"),
    ("Nagoya", "onsen_scenic", "加賀・和倉溫泉", "190000", "192000", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Nagoya", "onsen_scenic", "加賀・和倉溫泉", "190000", "192600", "2026-12-28", "2027-01-02", "leg2_28dec_02jan"),
    ("Nagoya", "onsen_scenic", "加賀・和倉溫泉", "180000", "180500", "2026-12-28", "2027-01-02", "leg2_28dec_02jan"),
    ("Nagoya", "onsen_scenic", "あわら溫泉", "200000", "200200", "2026-12-29", "2026-12-31", "leg2_28dec_02jan"),
    ("Tokyo", "city", "市區", "130000", "137400", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Tokyo", "city", "市區", "130000", "136200", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Tokyo", "onsen_scenic", "箱根溫泉", "140000", "141600", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Tokyo", "onsen_scenic", "熱海溫泉", "210000", "210200", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Tokyo", "onsen_scenic", "伊東溫泉", "210000", "210400", "2026-12-28", "2027-01-02", "leg2_28dec_02jan"),
    ("Tokyo", "onsen_scenic", "河口湖・山中湖溫泉", "150000", "150600", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Tokyo", "onsen_scenic", "草津溫泉", "090000", "090200", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Osaka", "city", "市區", "270000", "272000", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Osaka", "city", "市區", "270000", "272000", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Osaka", "onsen_scenic", "有馬溫泉", "280000", "280200", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Osaka", "onsen_scenic", "城崎溫泉", "280000", "281100", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Osaka", "onsen_scenic", "南紀白濱・勝浦溫泉", "300000", "300800", "2026-12-28", "2027-01-02", "leg2_28dec_02jan"),
    ("Kyoto", "city", "市區", "260000", "260500", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Kyoto", "onsen_scenic", "嵐山・湯之花溫泉", "260000", "262000", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Kyoto", "onsen_scenic", "天橋立・夕日ヶ浦溫泉", "260000", "264200", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Fukuoka", "city", "市區", "400000", "400100", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Fukuoka", "onsen_scenic", "由布院溫泉", "440000", "440600", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Fukuoka", "onsen_scenic", "別府八湯溫泉", "440000", "440500", "2026-12-28", "2027-01-02", "leg2_28dec_02jan"),
    ("Sapporo", "city", "市區", "010000", "010200", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Sapporo", "onsen_scenic", "定山溪溫泉", "010000", "010300", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Sapporo", "onsen_scenic", "登別溫泉", "010000", "011100", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Sapporo", "onsen_scenic", "函館湯の川溫泉", "010000", "011400", "2027-02-15", "2027-02-20", "post_cny_dip"),
    ("Okinawa (Naha)", "city", "市區", "470000", "470200", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Okinawa (Naha)", "onsen_scenic", "恩納村海景度假村", "470000", "470800", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Okinawa (Naha)", "onsen_scenic", "名護・本部海景度假村", "470000", "471400", "2027-02-15", "2027-02-20", "post_cny_dip"),
    ("Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", "220000", "220200", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Nagoya", "onsen_scenic", "加賀・和倉溫泉", "190000", "192600", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "160000", "162200", "2027-01-14", "2027-01-19", "jan_winter_dip"),
)


def _valid_jobs(today_s: str) -> list[tuple[str, ...]]:
    return [j for j in JALAN_JOBS if today_s < j[5] < j[6] and validate_window_date(j[5]) and validate_window_date(j[6])]


def _search_key(job: tuple[str, ...]) -> list[str]:
    city, stay_type, _, ken, region, ci, co, _ = job
    return ["search", city, stay_type, f"{ken}/{region}", ci, co]


def required_search_keys(today_s: str, mode: str = "full") -> list[list[str]]:
    return [_search_key(j) for j in _valid_jobs(today_s)]



def _clean(raw: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", re.sub(r"<[^>]+>", " ", unescape(raw or ""))).split()).replace("\u2014", "-")


def _extract_yad_photos(block: str, yad_no: str, hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    """Extract strictly property-scoped Y<yadNo> photos from Jalan HTML, upgrading pictM -> pictL."""
    default_cap = "溫泉與設施實景" if is_onsen else "客房與設施實景"
    pat = re.compile(rf'<img[^>]+src="(https?://cdn\.jalan\.jp/jalan/(?:images|img)/[^"\'\s>]*?/Y{yad_no}/(Y{yad_no}\d+\.(?:jpg|jpeg)))"[^>]*>', re.I)
    seen_files, out = set(), []
    for tag_match in pat.finditer(block):
        raw_url, fname = tag_match.group(1), tag_match.group(2)
        if fname in seen_files:
            continue
        seen_files.add(fname)
        hi_url = raw_url.replace("/pictM/", "/pictL/").replace("/pictS/", "/pictL/")
        alt_m = re.search(r'alt="([^"]*)"', tag_match.group(0))
        alt_txt = (_clean(alt_m.group(1)) if alt_m else "").replace(hotel_name, "").lstrip("の ").strip()[:38]
        out.append({"url": hi_url, "caption_zh": f"{hotel_name} | {alt_txt or default_cap}"})
        if len(out) >= 5:
            break
    return out


def _pick_best_plan_row(card_html: str) -> tuple[int, int, str, str, bool] | None:
    """Select cheapest valid 2A+2C plan row from a Jalan cassette, preferring non-smoking family rooms."""
    best, best_key = None, None
    for row in re.findall(r'<tr class="js-searchYadoRoomPlanCd[^"]*"[^>]*>(.*?)</tr>', card_html, re.S):
        tot_m = re.search(r'p-searchResultItem__total">.*?<em>([\d,]+)</em>\s*円', row, re.S)
        name_m = re.search(r'p-searchResultItem__planName[^>]*>(.*?)</a>', row, re.S)
        if not (tot_m and name_m):
            continue
        total_jpy, plan_name = int(tot_m.group(1).replace(",", "")), _clean(name_m.group(1))
        room_m = re.search(r'p-searchResultItem__verticalLabel--room">([^<]+)<', row)
        meal_m = re.search(r'p-searchResultItem__verticalLabel--meal">([^<]+)<', row)
        room_lbl, meal_lbl = (_clean(room_m.group(1)) if room_m else "ファミリールーム"), (_clean(meal_m.group(1)) if meal_m else "食事なし")
        joined = f"{room_lbl} {meal_lbl} {plan_name}"
        if total_jpy < 4000 or any(b.lower() in joined.lower() for b in EXTRA_BAD_TERMS):
            continue
        pt_m = re.search(r'p-searchResultItem__point">.*?<em>([\d,]+)</em>', row, re.S)
        pts = int(pt_m.group(1).replace(",", "")) if pt_m else 0
        is_quad = any(k.lower() in joined.lower() for k in (*QUAD_TERMS, "和室", "和洋室", "4ベッド", "ツイン"))
        key = (not ("喫煙" not in joined or "禁煙" in joined), not is_quad, total_jpy)
        if best_key is None or key < best_key:
            best, best_key = (total_jpy, pts, f"{room_lbl} {meal_lbl} | {plan_name[:68]}".strip(" |"), meal_lbl, is_quad), key
    return best


def _parse_jalan_list(html: str, job: tuple[str, str, str, str, str, str, str, str]) -> list[dict[str, Any]]:
    """Parse all valid 2A+2C hotel cassettes from a Jalan LRG search result HTML page."""
    city, stay_type, def_scenic, _, _, ci, co, period = job
    nights = max(1, (date.fromisoformat(co) - date.fromisoformat(ci)).days)
    if "大人2名" not in html or "子供2名" not in html:
        return []
    cands: list[dict[str, Any]] = []
    for part in re.split(r'(?=<li id="yadNo\d{6}")', html)[1:]:
        ym, nm = re.match(r'<li id="yadNo(\d{6})"', part), re.search(r'p-searchResultItem__facilityName">([^<]+)<', part)
        if not (ym and nm):
            continue
        yad_no, name = ym.group(1), _clean(nm.group(1))
        area_m = re.search(r'p-searchResultItem__areaValues">(.*?)</dd>', part, re.S)
        acc_m = re.search(r'p-searchResultItem__accessValue">(.*?)</dd>', part, re.S)
        area_txt = _clean(area_m.group(1)).split(">")[-1].strip() if area_m else city
        acc_txt = _clean(acc_m.group(1)) if acc_m else area_txt
        loc_full = f"{name} {area_txt} {acc_txt}"
        if any(b.lower() in loc_full.lower() for b in EXTRA_BAD_TERMS):
            continue
        if stay_type == "city" and any(b in loc_full for b in CITY_AREA_RULES.get(city, ((), ()))[0]):
            continue
        rat_m = re.search(r'p-searchResultItem__summaryaverage-num">([\d.]+)<', part)
        rev_m = re.search(r'p-searchResultItem__summarykuchikomi__totalNumber">.*?([\d,]+)件', part, re.S)
        rating, reviews = (float(rat_m.group(1)) if rat_m else 0.0), (int(rev_m.group(1).replace(",", "")) if rev_m else 0)
        if 0 < rating < 3.7:
            continue
        picked = _pick_best_plan_row(part)
        photos = _extract_yad_photos(part, yad_no, name, stay_type == "onsen_scenic") if picked else []
        if not picked:
            continue
        total_jpy, pts, room_type, meal_lbl, is_quad = picked
        cands.append({
            "yad_no": yad_no, "hotel_name": name, "city": city, "stay_type": stay_type,
            "scenic_area": resolve_scenic_area(stay_type, def_scenic, loc_full), "area": (acc_txt or area_txt)[:90],
            "checkin": ci, "checkout": co, "nights": nights, "period": period, "list_total_jpy": total_jpy,
            "points_jpy": pts, "room_type": room_type, "meal_lbl": meal_lbl, "is_quad": is_quad or stay_type == "onsen_scenic",
            "rating": round(rating, 2), "review_count": reviews, "photos": photos, "booking_url": build_jalan_plan_url(yad_no, ci, co),
        })
    return cands


def _jalan_outcome(resp: httpx.Response, job: tuple[str, ...], params: dict[str, str]) -> tuple[str, str]:
    html = resp.content.decode("cp932", errors="replace")
    body = _clean(re.sub(r"<(?:script|style)\b[^>]*>.*?</(?:script|style)>", "", html, flags=re.S | re.I))
    parts = urlparse(str(resp.url))
    if re.search(r"captcha|challenge", parts.path, re.I) or any(text in body.lower() for text in (
        "verify you are human", "please complete the security check", "セキュリティチェックを完了",
    )):
        return "BLOCKED_CAPTCHA", html
    if resp.status_code in {403, 429}:
        return "BLOCKED_ACCESS", html
    if resp.status_code != 200 or "エラー画面" in html[:1500]:
        return "ERROR", html
    actual = parse_qs(parts.query)
    names = ("stayYear", "stayMonth", "stayDay", "stayCount", "roomCount", "adultNum", "child1Num", "roomCrack")
    _, _, _, ken, region, *_ = job
    if not parts.path.endswith(f"/{ken}/LRG_{region}/") or any(actual.get(k) != [params[k]] for k in names):
        return "ERROR", html
    if not all(text in body.replace(" ", "") for text in ("大人2名", "子供2名")):
        return "ERROR", html
    if (re.search(r'<li id="yadNo\d{6}"', html) and "p-searchResultItem__facilityName" in html
            and re.search(r'p-searchResultItem__total">.*?<em>[\d,]+</em>\s*円', html, re.S)):
        return "OK", html
    if any(text in body for text in (
        "条件に該当する宿泊施設が見つかりませんでした",
        "該当する宿泊施設が見つかりませんでした",
        "該当する宿泊施設はありません",
    )):
        return "EMPTY", html
    return "ERROR", html


def _fetch_job(client: httpx.Client, job: tuple[str, ...]) -> tuple[list[dict[str, Any]], str]:
    _, stay_type, _, ken_cd, lrg_cd, ci, co, _ = job
    d1, d2 = date.fromisoformat(ci), date.fromisoformat(co)
    params = {
        "stayYear": str(d1.year), "stayMonth": str(d1.month), "stayDay": str(d1.day),
        "stayCount": str((d2 - d1).days), "roomCount": "1", "adultNum": "2", "child1Num": "2",
        "childPriceFlg": "0,0,0,0,0", "roomCrack": "220000", "photo": "1", "rootCd": "041", "distCd": "01",
    }
    if stay_type == "onsen_scenic" and ken_cd != "470000":
        params["careOnsen"] = "1"
    for attempt in range(2):
        try:
            resp = client.get(f"{JALAN_BASE}/{ken_cd}/LRG_{lrg_cd}/", params=params, timeout=22.0)
        except httpx.TimeoutException as exc:
            logger.warning("Jalan timed out for %s/%s (%s): %s", ken_cd, lrg_cd, ci, exc)
            if attempt == 0:
                time.sleep(1.3)
                continue
            return [], "TIMEOUT"
        except httpx.HTTPError as exc:
            logger.warning("Jalan fetch error for %s/%s (%s): %s", ken_cd, lrg_cd, ci, exc)
            return [], "ERROR"
        state, html = _jalan_outcome(resp, job, params)
        stamp = datetime.now(timezone.utc).isoformat()
        rows = [{**c, "quote_observed_at": stamp} for c in _parse_jalan_list(html, job)] if state == "OK" else []
        return rows, state
    return [], "ERROR"



def _verify_image_ok(client: httpx.Client, url: str) -> bool:
    try:
        resp = client.get(url, timeout=10.0)
        return resp.status_code == 200 and str(resp.headers.get("content-type") or "").lower().startswith("image/") and len(resp.content) >= 3000
    except httpx.HTTPError:
        return False


def _load_rakuten_medians() -> dict[tuple[str, str], float]:
    rk_path, buckets = DATA_DIR / "hotels_rakuten.json", {}
    if rk_path.is_file():
        for d in load_json(rk_path).get("deals", []):
            if (pn := float(d.get("per_night_hkd") or 0.0)) > 0:
                buckets.setdefault((str(d.get("city") or ""), str(d.get("stay_type") or "city")), []).append(pn)
    return {k: round(median(v), 2) for k, v in buckets.items() if v}


def _assemble_jalan_deal(cand: dict[str, Any], seq: int, medians: dict[tuple[str, str], float]) -> dict[str, Any]:
    list_jpy, nights = int(cand["list_total_jpy"]), int(cand["nights"])
    list_hkd = jpy_to_hkd(list_jpy)
    per_night = round(list_hkd / nights, 2)
    bench_hkd = round(medians.get((cand["city"], cand["stay_type"]), per_night) * nights, 2)
    savings = round((bench_hkd - list_hkd) / bench_hkd * 100.0, 1) if bench_hkd > 0 else 0.0
    score = round(max(0.0, min(40.0, 20.0 + savings * 0.65)) + max(0.0, min(30.0, 30.0 - max(0.0, per_night - 450.0) / 85.0)) + max(0.0, min(20.0, (cand["rating"] - 3.5) * 14.0)) + (10.0 if cand["is_quad"] else 5.0), 1)
    c3 = CITY_CODE3.get(cand["city"], "JP")
    meal_note = f" ({cand['meal_lbl']})" if cand["meal_lbl"] and cand["meal_lbl"] != "食事なし" else ""
    pts_note = f" (+{cand['points_jpy']:,} pt Jalan Points)" if cand["points_jpy"] > 0 else ""
    base = {
        "deal_id": f"HTL-JLN-{c3}-{cand['checkin'].replace('-', '')}-{seq:03d}", "primary_source": "Jalan.net",
        "yad_no": cand["yad_no"], "stay_type": cand["stay_type"], "scenic_area": cand["scenic_area"],
        "hotel_name": cand["hotel_name"], "city": cand["city"], "area": cand["area"], "checkin": cand["checkin"],
        "checkout": cand["checkout"], "nights": nights, "period": cand["period"], "room_type": cand["room_type"],
        "child_policy_note": f"Explicitly priced for 2A+2C (ages 10 & 7 elementary, adultNum=2, child1Num=2, roomCrack=220000) in 1 room on Jalan.net{meal_note}.",
        "list_total_jpy": list_jpy, "net_jpy": list_jpy, "list_total_hkd": list_hkd, "rakuten_total_jpy": list_jpy,
        "rakuten_total_hkd": list_hkd, "per_night_hkd": per_night, "coupon_applied": f"Jalan.net Online Direct Rate{meal_note}{pts_note}",
        "post_coupon_total_hkd": list_hkd, "benchmark_source": "Rakuten JP city-period 2A+2C median" if (cand["city"], cand["stay_type"]) in medians else "No comparable benchmark",
        "benchmark_total_hkd": bench_hkd, "savings_vs_benchmark_pct": savings, "deep_value_score": score,
        "rating": cand["rating"], "review_count": cand["review_count"], "booking_url": cand["booking_url"],
        "fx_rate": JPY_TO_HKD, "scraped_at": cand["quote_observed_at"], "quote_observed_at": cand["quote_observed_at"],
        "photo_url": cand["photos"][0]["url"] if cand["photos"] else "", "photos": cand["photos"],
    }
    return enrich_hotel_links(normalize_hotel_pricing(base, JPY_TO_HKD))


def _shortlist_candidates(raw_cands: list[dict[str, Any]], max_deals: int) -> list[dict[str, Any]]:
    by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for c in raw_cands:
        k = (c["yad_no"], c["checkin"], c["checkout"])
        if k not in by_key or c["list_total_jpy"] < by_key[k]["list_total_jpy"]:
            by_key[k] = c
    by_bucket: dict[str, list[dict[str, Any]]] = {}
    for c in by_key.values():
        by_bucket.setdefault(f"{c['city']}|{c['scenic_area']}|{c['checkin']}", []).append(c)
    shortlist: list[dict[str, Any]] = []
    for rows in by_bucket.values():
        rows.sort(key=lambda x: (x["rating"] < 4.0, round(x["list_total_jpy"] / x["nights"])))
        shortlist.extend(rows[:5])
    return shortlist[:max_deals]


def run_jalan_scraper(max_deals: int = 180) -> dict[str, Any]:
    """Run live Jalan.net 2A+2C scrape across Chubu/Nagano/Hokuriku & Japan hubs."""
    os.makedirs(DATA_DIR, exist_ok=True)
    today_s = datetime.now(HK_TZ).date().isoformat()
    valid_jobs = _valid_jobs(today_s)
    outcomes: list[tuple[list[str], str]] = []
    raw_cands: list[dict[str, Any]] = []
    with httpx.Client(headers=HEADERS, follow_redirects=True) as client:
        for job in valid_jobs:
            candidates, state = _fetch_job(client, job)
            outcomes.append((_search_key(job), state))
            raw_cands.extend(candidates)
            if state in {"BLOCKED_CAPTCHA", "BLOCKED_ACCESS"}:
                break
            time.sleep(0.85)
    shortlist = _shortlist_candidates(raw_cands, max_deals)
    report = make_report(required_search_keys(today_s), outcomes)
    stopped = any(state in {"BLOCKED_CAPTCHA", "BLOCKED_ACCESS"} for _, state in outcomes)
    unique_urls = [] if stopped else list({p["url"] for c in shortlist for p in c["photos"]})
    with httpx.Client(headers=HEADERS, follow_redirects=True) as cdn_client:
        with ThreadPoolExecutor(max_workers=10) as pool:
            ok_map = dict(zip(unique_urls, pool.map(lambda u: _verify_image_ok(cdn_client, u), unique_urls)))
    medians, now_iso, verified = _load_rakuten_medians(), datetime.now(timezone.utc).isoformat(), []
    for cand in shortlist:
        cand["photos"] = [p for p in cand["photos"] if ok_map.get(p["url"])]
        verified.append(_assemble_jalan_deal(cand, len(verified) + 1, medians))
    verified = annotate_hotels_with_transit(verified)
    verified.sort(key=lambda d: (-float(d["deep_value_score"]), float(d["per_night_hkd"])))
    for idx, deal in enumerate(verified, start=1):
        deal["deal_id"] = f"HTL-JLN-{CITY_CODE3.get(deal['city'], 'JP')}-{deal['checkin'].replace('-', '')}-{idx:03d}"
    payload = {
        "scrape_timestamp": now_iso, "fx_rate_jpy_to_hkd": JPY_TO_HKD, "fx_source": FX_SOURCE, "fx_timestamp": FX_TIMESTAMP,
        "party": PARTY, "pricing_verification": "Verified Jalan.net 2A+2C (adultNum=2, child1Num=2 elementary ages 10 & 7, roomCount=1, roomCrack=220000) tax-included 4-pax totals and property-scoped Y<yadNo> CDN photos.",
        "sources_status": {"jalan_net": report["status"]}, "query_coverage": report,
        "coverage_day_hkt": today_s, "total_deals": len(verified), "deals": verified,
    }
    if report["status"] == "OK" or DATA_DIR.parent.name.startswith(".refresh-"):
        save_json(payload, DATA_DIR / "hotels_jalan.json")
    logger.info("Jalan.net 2A+2C coverage %s, %d quotes", report["status"], len(verified))
    return payload


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Scrape live 2A+2C Jalan.net family & onsen deals.")
    parser.add_argument("--max-deals", type=int, default=180)
    run_jalan_scraper(max_deals=parser.parse_args().max_deals)
