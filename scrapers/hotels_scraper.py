"""Live Rakuten Travel JP 2A+2C (ages 10 & 7) city and onsen/scenic family hotel scraper."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
import logging, os, re, unicodedata
from typing import Any
import httpx
from scrapers.config import DATA_DIR, FX_SOURCE, FX_TIMESTAMP, JPY_TO_HKD, PARTY, jpy_to_hkd, load_json, save_json, validate_window_date
from scrapers.ikyu_onsen_areas import (
    ALL_WINDOWS, CITY_AREA_RULES, ONSEN_POSITIVE_TERMS, RAKUTEN_SEARCH_SPECS, resolve_scenic_area,
)

logger = logging.getLogger(__name__)
FAMILY_BRANDS = ("MIMARU", "MONday", "fav", "Rakuten STAY", "Minn", "COCOSHUKU", "ALPHABED", "RESI STAY", "Vessel", "ベッセル", "Mystays", "マイステイズ", "Dormy", "ドーミー", "Tokyu Stay", "東急ステイ", "Daiwa Roynet", "ダイワロイネット", "Sotetsu", "相鉄", "Richmond", "リッチモンド", "Tosei", "トーセイ", "Comfort", "コンフォート", "Kintetsu", "近鉄", "OneFive", "ワンファイブ", "Keihan", "京阪", "Bande", "バンデ", "Kafuu", "カフー", "Loisir", "ロワジール", "Strata", "ストレータ", "Royal Park", "ロイヤルパーク", "Resol", "リソル", "Gracery", "グレイスリー", "Forza", "フォルツァ", "Henn na", "変なホテル", "Nest", "ネスト", "Randor", "ランドー", "Candeo", "カンデオ", "Premier", "プレミア", "Karaksa", "からくさ", "Onyado", "御宿", "Rihga", "リーガ", "Global View", "グローバルビュー", "Washington", "ワシントン", "Tokyu", "東急", "Sapporo View", "札幌ビュー", "Yadoya", "宿家", "Grand Base", "グランドベース", "Village", "ヴィラージュ", "Meitetsu", "名鉄", "Ibis", "イビス", "Mitsui Garden", "三井ガーデン", "Nagoya JR", "名古屋プリンス", "ヒルトン", "マリオット", "ニッコー", "日航", "ANAクラウン")
APARTMENT_OR_QUAD = ("MIMARU", "MONday", "Minn", "COCOSHUKU", "fav", "Rakuten STAY", "ALPHABED", "RESI STAY", "Randor", "ランドー", "宿家", "からくさ", "2段ベッド", "4ベッド", "４ベッド", "バンクフォース", "バンクベッド", "フォース", "コネクティング", "和洋室", "ファイブ以上", "ファミリールーム", "ファミリー")
BAD_HOTEL_NAMES = ("カプセル", "capsule", "ドミトリー", "dormitory", "キャンプ", "ホステル", "hostel", "guest house", "guesthouse", "民泊", "ゲストハウス", "ファーストキャビン", "安心お宿", "anshin oyado", "旅籠屋", "トレーラー", "民宿", "ペンション", "ロッヂ", "ロッジ")
BAD_PLAN_TERMS = ("ショートステイ", "デイユース", "日帰り", "18時チェックイン", "20時以降", "共用シャワー", "共用トイレ", "共用バス", "バストイレなし", "カプセル", "capsule", "ドミトリー", "dormitory", "女性専用", "レディース専用", "男性専用", "安心お宿", "anshin oyado")
URBAN_BIZ_EXCLUDED = ("アパホテル", "スーパーホテル", "東横INN", "東横イン", "ルートイン", "コンフォートイン", "コンフォートホテル", "ワシントンホテル", "ABホテル", "ビジネスホテル", "Tabist", "グリーンホテル", "相鉄フレッサ", "スマイルホテル", "ホテルリブマックス", "ドーミーイン", "ダイワロイネット", "リッチモンドホテル", "ザ・ワンファイブ", "京阪", "東急ステイ")
ONSEN_EXTRA_TERMS = (*ONSEN_POSITIVE_TERMS, "湯", "露天", "大浴場", "貸切風呂", "和洋室", "和室", "湖", "TAOYA", "メルキュール", "プリンス", "日航", "カフー", "ルネッサンス", "アリビラ", "共立", "大江戸", "亀の井", "伊東園", "ビューホテル", "ハイランド", "ニューアカオ", "銀波荘", "八勝閣", "戸田家", "海の蝶", "海月舘")
NAHA_URBAN_TERMS = ("那覇", "国際通り", "旭橋", "牧志", "美栄橋", "久茂地", "おもろまち", "県庁前", "泊港")


def _clean_text(raw: str) -> str:
    """Strip HTML tags, normalize whitespace, and replace any U+2014 em dash."""
    return " ".join(re.sub(r"<[^>]+>", " ", unescape(raw)).split()).replace("\u2014", "-")


def _norm_jp_name(name: str) -> str:
    """Normalize Japanese hotel title for cross-window unique deduplication."""
    txt = re.sub(r"（[^）]*）|\([^\)]*\)|【[^】]*】|＜[^＞]*＞|｜.*$", " ", unicodedata.normalize("NFKC", name).lower())
    return re.sub(r"[\s・･,.\-/~～!！?？&＆'’\"“”]+", "", txt)


def _build_child_policy_note(plan_title: str, rm_dtl: str, meal: str, bed: str) -> str:
    """Summarize elementary school child (ages 10 & 7) pricing and meal/bed setup."""
    joined = f"{plan_title} {rm_dtl}"
    if any(k in joined for k in ("4ベッド", "４ベッド", "2段ベッド", "バンク", "フォース", "コネクティング")):
        note = "Explicitly priced for 2A+2C (ages 10 & 7) with 4-bed/bunk/connecting setup."
    elif "添い寝" in joined:
        note = "Explicitly priced for 2A+2C (ages 10 & 7); elementary co-sleeping free in existing beds."
    elif bed in ("和洋室", "和室", "トリプル", "ファイブ以上"):
        note = "Explicitly priced for 2A+2C (ages 10 & 7); tatami/triple/multi-bed family room."
    else:
        note = "Explicitly priced for 2A+2C (ages 10 & 7) on Rakuten JP (f_s1=1, f_s2=1)."
    if "朝・夕" in meal or ("朝食" in meal and "夕食" in meal):
        return f"{note} Half-board (breakfast + dinner) included."
    return f"{note} Breakfast included." if ("朝食あり" in meal or "朝食無料" in joined) else note


def _passes_stay_filter(spec: tuple[Any, ...], name: str, acc: str, joined: str, meta: dict[str, Any]) -> bool:
    """Apply city-only area rules or onsen/scenic ryokan/resort qualification rules."""
    city, stay_type, extra_req = spec[0], spec[1], spec[7]
    loc_text, name_norm = unicodedata.normalize("NFKC", f"{name} {acc}"), unicodedata.normalize("NFKC", name)
    if stay_type == "city":
        bad_terms, req_terms = CITY_AREA_RULES.get(city, ((), ()))
        if any(b in loc_text for b in bad_terms) or (req_terms and not any(g in loc_text for g in req_terms)):
            return False
        return bool(meta["is_brand"] or meta["is_quad"] or meta["bed"] in ("トリプル", "フォース", "ファイブ以上", "和洋室"))
    if any(biz in name_norm for biz in URBAN_BIZ_EXCLUDED):
        return False
    if city == "Okinawa (Naha)" and any(u in loc_text for u in NAHA_URBAN_TERMS) and "瀬長島" not in loc_text:
        return False
    if extra_req and not any(k in loc_text for k in extra_req):
        return False
    return any(k in joined or k in loc_text for k in ONSEN_EXTRA_TERMS)


def _parse_rakuten_cards(html: str, spec: tuple[Any, ...], ci: str, co: str, period: str) -> list[dict[str, Any]]:
    """Extract verified 2A+2C (ages 10 & 7) hotel plans from Rakuten Travel JP HTML."""
    city, stay_type, default_tag, area = spec[0], spec[1], spec[2], spec[3]
    nights = (datetime.fromisoformat(co) - datetime.fromisoformat(ci)).days
    results: list[dict[str, Any]] = []
    for hno, body in re.findall(r'<li class="[^"]*htl-list-card[^"]*"[^>]*data-map-modal-hotel-no="(\d+)"[^>]*>(.*?)(?=<li class="[^"]*htl-list-card|$)', html, re.S):
        nm = re.search(rf'id="{hno}_link"[^>]*>(.*?)</a>', body, re.S) or re.search(r'<h2[^>]*>.*?<a[^>]*>(.*?)</a>', body, re.S)
        pm, rm = re.search(rf'id="total-{hno}-[^"]+" value="(\d+)"', body), re.search(r'class="cstmrEvl".*?<strong>([\d.]+)</strong>（(\d+)件）', body, re.S)
        if not (nm and pm and rm):
            continue
        name, rating, reviews = _clean_text(nm.group(1)), float(rm.group(1)), int(rm.group(2))
        name_low = unicodedata.normalize("NFKC", name).lower()
        if rating < 3.9 or reviews < (15 if stay_type == "onsen_scenic" else 25) or any(bad in name_low for bad in BAD_HOTEL_NAMES):
            continue
        acc_m = re.search(r'class="htlAccess"[^>]*>\s*<span>(.*?)</span>', body, re.S)
        acc = _clean_text(acc_m.group(1)).replace("アクセス ：", "").strip() if acc_m else area
        bed_m, size_m = re.search(r'class="bedNm">([^<]+)<', body), re.search(r'class="areaSize">([^<]+)<', body)
        bed, size = (bed_m.group(1).strip() if bed_m else ""), (size_m.group(1).strip() if size_m else "")
        sqm_m = re.match(r"(\d+(?:\.\d+)?)m", size)
        sqm = float(sqm_m.group(1)) if sqm_m else 0.0
        if sqm_m and sqm < 16.0:
            continue
        pln_m = re.search(r'class="plnNm"[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', body, re.S)
        dtl_m, meal_m = re.search(r'class="rmDtl-text"[^>]*>(.*?)</span>', body, re.S), re.search(r'class="mealOptns"[^>]*>(.*?)</span>', body, re.S)
        plan_title, rm_dtl, meal = (_clean_text(pln_m.group(2)) if pln_m else ""), (_clean_text(dtl_m.group(1)) if dtl_m else ""), (_clean_text(meal_m.group(1)) if meal_m else "")
        joined = unicodedata.normalize("NFKC", f"{name} {bed} {rm_dtl} {plan_title}")
        joined_low = joined.lower()
        if any(bad.lower() in joined_low for bad in BAD_PLAN_TERMS):
            continue
        is_brand = any(b.lower() in name_low for b in FAMILY_BRANDS)
        is_quad = any(k.lower() in joined.lower() for k in APARTMENT_OR_QUAD) or sqm >= 26.0
        if not _passes_stay_filter(spec, name, acc, joined, {"is_brand": is_brand, "is_quad": is_quad, "bed": bed}):
            continue
        href = unescape(pln_m.group(1)) if pln_m else f"//hotel.travel.rakuten.co.jp/hotelinfo/plan/{hno}"
        results.append({"hotel_no": hno, "hotel_name": name, "city": city, "stay_type": stay_type, "scenic_area": resolve_scenic_area(stay_type, default_tag, f"{name} {acc}"), "area": acc[:90] or area, "checkin": ci, "checkout": co, "nights": nights, "period": period, "room_type": f"{' '.join(p for p in (bed, size, meal) if p)} | {plan_title[:65]}".strip(" |"), "child_policy_note": _build_child_policy_note(plan_title, rm_dtl, meal, bed), "rakuten_total_jpy": int(pm.group(1)), "rating": rating, "review_count": reviews, "booking_url": f"https:{href}" if href.startswith("//") else href, "is_quad_or_apt": is_quad or (stay_type == "onsen_scenic" and bed in ("和洋室", "和室")), "is_brand": is_brand})
    return results


def _fetch_one_query(client: httpx.Client, search_url: str, task: tuple[Any, ...]) -> list[dict[str, Any]]:
    """Execute one Rakuten Travel JP searchVacant request and parse matching hotel cards."""
    spec, ci, co, period, sort_key, pg = task
    _, stay_type, _, _, chu, shou, sai, _ = spec
    (y1, m1, d1), (y2, m2, d2) = ci.split("-"), co.split("-")
    params: dict[str, str] = {"f_cd": "04" if sai else ("03" if shou else "02"), "f_dai": "japan", "f_chu": chu, "f_heya_su": "1", "f_nen1": y1, "f_tuki1": m1, "f_hi1": d1, "f_nen2": y2, "f_tuki2": m2, "f_hi2": d2, "f_otona_su": "2", "f_s1": "1", "f_s2": "1", "f_y1": "0", "f_y2": "0", "f_y3": "0", "f_y4": "0", "f_hyoji": "30", "f_sort": sort_key, "f_page": pg}
    if shou:
        params["f_shou"] = shou
    if sai:
        params["f_sai"] = sai
    if stay_type == "onsen_scenic" and chu != "okinawa":
        params["f_onsen"] = "1"
    try:
        resp = client.get(search_url, params=params, timeout=18.0)
        return _parse_rakuten_cards(resp.text, spec, ci, co, period) if resp.status_code == 200 else []
    except httpx.HTTPError as exc:
        logger.warning("Rakuten search failed (%s %s %s): %s", spec[0], spec[2], period, exc)
        return []


def _collect_candidates(client: httpx.Client, search_url: str, mode: str) -> list[dict[str, Any]]:
    """Collect live 2A+2C candidates across all destinations x 2 stay_types x selected periods."""
    today_s = datetime.now(timezone.utc).date().isoformat()
    windows = ALL_WINDOWS[:5] if mode == "xmas-only" else (ALL_WINDOWS[0], ALL_WINDOWS[2], ALL_WINDOWS[3], ALL_WINDOWS[5], ALL_WINDOWS[6], ALL_WINDOWS[7], ALL_WINDOWS[8])
    specs = [s for s in RAKUTEN_SEARCH_SPECS if s[0] == "Nagano"] if mode == "nagano-append" else list(RAKUTEN_SEARCH_SPECS)
    tasks: list[tuple[Any, ...]] = []
    for ci, co, period in windows:
        if ci <= today_s or not (validate_window_date(ci) and validate_window_date(co)):
            continue
        for spec in specs:
            for sort_key in (("hotel_kin_low", "hotel") if spec[1] == "city" else ("hotel",)):
                for pg in (("1", "2") if (spec[0] == "Nagano" and spec[1] == "onsen_scenic") else ("1",)):
                    tasks.append((spec, ci, co, period, sort_key, pg))
    candidates: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    with ThreadPoolExecutor(max_workers=10) as pool:
        for batch in pool.map(lambda t: _fetch_one_query(client, search_url, t), tasks):
            for item in batch:
                key = (item["hotel_no"], item["stay_type"], item["checkin"], item["checkout"])
                if key not in seen:
                    seen.add(key)
                    candidates.append(item)
    logger.info("Collected %d raw Rakuten candidates from %d live queries", len(candidates), len(tasks))
    return candidates


def _select_balanced_pool(candidates: list[dict[str, Any]], max_total: int = 340, max_unique: int = 290) -> list[dict[str, Any]]:
    """Prioritize unique normalized hotel names across all sub-areas, then add bonus quotes."""
    best_by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for item in candidates:
        key = (item["hotel_no"], item["stay_type"], item["period"])
        prev = best_by_key.get(key)
        if prev is None or (item["rakuten_total_jpy"] / item["nights"]) < (prev["rakuten_total_jpy"] / prev["nights"]):
            best_by_key[key] = item
    by_area: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for item in best_by_key.values():
        by_area.setdefault((item["city"], item["stay_type"], item["scenic_area"]), []).append(item)
    for rows in by_area.values():
        rows.sort(key=lambda x: (x["review_count"] < 80, not x["is_quad_or_apt"], x["rakuten_total_jpy"] / x["nights"], -x["rating"]))
    selected: list[dict[str, Any]] = []
    used_keys: set[tuple[str, str, str]] = set()
    seen_names: set[str] = set()
    for depth in range(12):
        for akey in sorted(by_area.keys()):
            if len(seen_names) >= max_unique or len(selected) >= max_total:
                break
            for cand in by_area[akey][depth : depth + 2]:
                nk = _norm_jp_name(cand["hotel_name"])
                if nk not in seen_names:
                    seen_names.add(nk)
                    used_keys.add((cand["hotel_no"], cand["stay_type"], cand["period"]))
                    selected.append(cand)
                    break
    bonus_rows = sorted(best_by_key.values(), key=lambda x: (x["review_count"] < 100, not x["is_quad_or_apt"], x["rakuten_total_jpy"] / x["nights"]))
    for cand in bonus_rows:
        if len(selected) >= max_total:
            break
        ck = (cand["hotel_no"], cand["stay_type"], cand["period"])
        if ck not in used_keys:
            used_keys.add(ck)
            selected.append(cand)
    logger.info("Selected %d Rakuten deals (%d unique normalized hotels across %d area buckets)", len(selected), len(seen_names), len(by_area))
    return selected


def _fetch_hotel_racoupon_jpy(client: httpx.Client, base_url: str, hotel_no: str, total_jpy: int) -> tuple[str, int]:
    """Check hotel-specific Rakuten RaCoupon page for active JPY discount."""
    try:
        resp = client.get(f"{base_url}/{hotel_no}/", timeout=8.0)
        if resp.status_code != 200:
            return "", 0
        txt = _clean_text(re.sub(r"<script.*?</script>|<style.*?</style>", " ", resp.text, flags=re.S))
        for match in re.finditer(r"([0-9,]+)円\s*割引", txt):
            amt = int(match.group(1).replace(",", ""))
            min_m = re.search(r"([0-9,]+)円\(税込\)以上", txt[max(0, match.start() - 180):match.end() + 260])
            if total_jpy >= (int(min_m.group(1).replace(",", "")) if min_m else 0) and amt > 0 and "利用条件" in txt:
                return f"Hotel RaCoupon JPY {amt:,} off", amt
    except httpx.HTTPError as exc:
        logger.debug("RaCoupon check failed for %s: %s", hotel_no, exc)
    return "", 0


def _resolve_coupons(client: httpx.Client, coupon_base: str, pool: list[dict[str, Any]], titiger_valid: bool) -> dict[tuple[str, int], tuple[str, int]]:
    """Resolve active Rakuten coupon discounts concurrently for all selected hotels."""
    unique_pairs = sorted({(c["hotel_no"], int(c["rakuten_total_jpy"])) for c in pool})
    if titiger_valid:
        return {pair: ("titiger2026", 0) for pair in unique_pairs}
    results: dict[tuple[str, int], tuple[str, int]] = {}

    def _one(pair: tuple[str, int]) -> tuple[tuple[str, int], tuple[str, int]]:
        hno, total_jpy = pair
        visa_jpy = min(round(total_jpy * 0.05), 8000)
        h_lbl, h_jpy = _fetch_hotel_racoupon_jpy(client, coupon_base, hno, total_jpy)
        if h_jpy > visa_jpy:
            return pair, (f"{h_lbl} (titiger2026 invalid)", h_jpy)
        return pair, ("VISAGLOBAL5 (5% off Visa web coupon, cap JPY 8,000; titiger2026 invalid)", visa_jpy)

    with ThreadPoolExecutor(max_workers=10) as ex:
        for pair, outcome in ex.map(_one, unique_pairs):
            results[pair] = outcome
    return results


def _compute_deep_value(per_night_hkd: float, savings_pct: float, rating: float, is_quad: bool) -> float:
    """Compute transparent 0-100 deep-value score for 4-person family stays."""
    savings_pts = max(0.0, min(40.0, 20.0 + savings_pct * 0.65))
    afford_pts = max(0.0, min(30.0, 30.0 - max(0.0, per_night_hkd - 450.0) / 85.0))
    return round(savings_pts + afford_pts + max(0.0, min(20.0, (rating - 3.5) * 14.0)) + (10.0 if is_quad else 5.0), 1)


def _build_deal_record(cand: dict[str, Any], deal_num: int, coupon_label: str, disc_jpy: int) -> dict[str, Any]:
    """Assemble standardized Rakuten Travel JP deal record."""
    total_jpy = int(cand["rakuten_total_jpy"])
    total_hkd, post_hkd = jpy_to_hkd(total_jpy), jpy_to_hkd(max(0, total_jpy - disc_jpy))
    per_night = round(post_hkd / cand["nights"], 2)
    savings_pct = round((total_hkd - post_hkd) / total_hkd * 100, 1) if total_hkd > 0 else 0.0
    city3 = "NGN" if cand["city"] == "Nagano" else ("OKA" if "Okinawa" in cand["city"] else cand["city"][:3].upper())
    return {"deal_id": f"HTL-{city3}-{cand['checkin'].replace('-', '')}-{deal_num:03d}", "primary_source": "Rakuten Travel JP", "stay_type": cand["stay_type"], "scenic_area": cand["scenic_area"], "hotel_name": cand["hotel_name"], "city": cand["city"], "area": cand["area"], "checkin": cand["checkin"], "checkout": cand["checkout"], "nights": cand["nights"], "period": cand["period"], "room_type": cand["room_type"], "child_policy_note": cand["child_policy_note"], "list_total_jpy": total_jpy, "list_total_hkd": total_hkd, "rakuten_total_jpy": total_jpy, "rakuten_total_hkd": total_hkd, "per_night_hkd": per_night, "coupon_applied": coupon_label, "post_coupon_total_hkd": post_hkd, "benchmark_source": "Rakuten Travel JP pre-coupon list", "benchmark_total_hkd": total_hkd, "savings_vs_benchmark_pct": savings_pct, "deep_value_score": _compute_deep_value(per_night, savings_pct, cand["rating"], cand["is_quad_or_apt"]), "rating": cand["rating"], "review_count": cand["review_count"], "booking_url": cand["booking_url"], "scraped_at": datetime.now(timezone.utc).isoformat()}


def run_hotels_scraper(mode: str = "full") -> dict[str, Any]:
    """Scrape live 2A+2C Rakuten JP city & onsen/scenic family hotels and save hotels_rakuten.json."""
    os.makedirs(DATA_DIR, exist_ok=True)
    base_search = os.environ.get("RAKUTEN_SEARCH_URL", "https://search.travel.rakuten.co.jp/ds/vacant/searchVacant")
    coupon_base = os.environ.get("RAKUTEN_COUPON_HOTEL_BASE", "https://coupon.travel.rakuten.co.jp/coupon/hotel")
    coupon_path, out_path = DATA_DIR / "rakuten_coupon_test.json", DATA_DIR / "hotels_rakuten.json"
    coupon_info = load_json(coupon_path) if coupon_path.exists() else {}
    titiger_valid = coupon_info.get("status") == "VALID"
    with httpx.Client(headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}, follow_redirects=True) as client:
        candidates = _collect_candidates(client, base_search, mode=mode)
        pool = _select_balanced_pool(candidates, max_total=32 if mode == "nagano-append" else 340, max_unique=28 if mode == "nagano-append" else 290)
        coupons = _resolve_coupons(client, coupon_base, pool, titiger_valid)
    deals = [_build_deal_record(cand, idx + 1, *coupons[(cand["hotel_no"], int(cand["rakuten_total_jpy"]))]) for idx, cand in enumerate(pool)]
    if mode == "nagano-append" and out_path.exists():
        deals = [d for d in load_json(out_path).get("deals", []) if d.get("city") != "Nagano"] + deals
    deals.sort(key=lambda d: d["deep_value_score"], reverse=True)
    payload = {"scrape_timestamp": datetime.now(timezone.utc).isoformat(), "fx_rate_jpy_to_hkd": JPY_TO_HKD, "fx_source": FX_SOURCE, "fx_timestamp": FX_TIMESTAMP, "party": PARTY, "coupon_reference": {"code_tested": "titiger2026", "status": coupon_info.get("status", "INVALID_OR_EXPIRED"), "fallback_applied": "VISAGLOBAL5 / Hotel RaCoupon"}, "sources_status": {"rakuten_travel_jp": "OK" if deals else "ERROR", "google_hotels": "SKIPPED_DIRECT_BENCHMARK"}, "total_deals": len(deals), "deals": deals}
    save_json(payload, out_path)
    return payload


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Scrape live 2A+2C Rakuten JP city & onsen family hotels.")
    parser.add_argument("--mode", choices=("full", "xmas-only", "nagano-append"), default="full")
    args = parser.parse_args()
    out = run_hotels_scraper(mode=args.mode)
    logger.info("Rakuten hotels scrape finished (%s): %d verified deals -> data/hotels_rakuten.json", args.mode, out["total_deals"])
