"""Live Booking.com 2A+2C (ages 10 & 7, 1 room, HKD) hotel scraper with zero-CAPTCHA Google Hotels live Booking.com rate-card fallback."""

from __future__ import annotations

import argparse, base64, logging, os, re, shutil, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from statistics import median
from typing import Any
from urllib.parse import parse_qs, quote_plus, urlparse

import httpx
from playwright.sync_api import Error as PlaywrightError, Page, TimeoutError as PlaywrightTimeout, sync_playwright

from analysis.hotel_deduper import canonical_hotel_key, normalize_hotel_pricing
from analysis.transit_planner import annotate_hotels_with_transit
from scrapers.config import DATA_DIR, FX_SOURCE, FX_TIMESTAMP, JPY_TO_HKD, PARTY, load_json, save_json, validate_window_date
from scrapers.hotel_coverage import HK_TZ, make_report
from scrapers.hotel_source_links import build_booking_com_url, enrich_hotel_links
from scrapers.ikyu_onsen_areas import BAD_TERMS, resolve_scenic_area

logger = logging.getLogger(__name__)
CHROME_PATH = os.environ.get("PLAYWRIGHT_CHROME_PATH", r"C:\Users\User\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe")
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36", "Accept-Language": "zh-HK,zh-TW;q=0.9,ja;q=0.8"}
CITY_CODE3 = {"Tokyo": "TYO", "Osaka": "OSA", "Kyoto": "KYO", "Nagoya": "NGO", "Nagano": "NGN", "Fukuoka": "FUK", "Sapporo": "SAP", "Okinawa (Naha)": "OKA"}
PAX_2A_HEX = bytes.fromhex("120a0a0208030a0208031001")
PAX_2A2C_HEX = bytes.fromhex("12160a0208030a0208030a040802100a0a04080210071001")
EXCLUDED_NAMES = (*BAD_TERMS, "hostel", "青旅", "青年旅舍", "膠囊", "カプセル", "ゲストハウス", "wat resort", "wat 飯店", "ワットホテル", "高山桜庵", "高山櫻庵", "ドーミーイン金沢", "跳至主內容", "免費取消", "免費 wi-fi", "免費wi-fi", "位住客", "位成人", "skip to main", "所有篩選器", "查看房價", "查看詳情")

# (city, stay_type, default_scenic, query_dest_zh, checkin, checkout, period)
BOOKING_JOBS: tuple[tuple[str, str, str, str, str, str, str], ...] = (
    ("Nagoya", "city", "市區", "名古屋市", "2026-12-23", "2026-12-24", "leg1_23dec_28dec"),
    ("Nagoya", "city", "市區", "名古屋站 榮", "2026-12-31", "2027-01-03", "leg2_28dec_03jan"),
    ("Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "松本市 淺間溫泉", "2026-12-24", "2026-12-27", "leg1_23dec_28dec"),
    ("Nagano", "onsen_scenic", "上諏訪・蓼科・白樺湖溫泉", "上諏訪溫泉", "2026-12-25", "2026-12-27", "leg1_23dec_28dec"),
    ("Nagano", "onsen_scenic", "輕井澤・小諸溫泉", "輕井澤町", "2026-12-24", "2026-12-27", "leg1_23dec_28dec"),
    ("Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", "高山市", "2026-12-27", "2026-12-29", "leg1_23dec_28dec"),
    ("Nagoya", "onsen_scenic", "下呂溫泉", "下呂溫泉", "2026-12-27", "2026-12-29", "leg1_23dec_28dec"),
    ("Nagoya", "onsen_scenic", "加賀・和倉溫泉", "金澤市", "2026-12-29", "2026-12-31", "leg2_28dec_02jan"),
    ("Nagoya", "onsen_scenic", "加賀・和倉溫泉", "加賀市 山代溫泉", "2026-12-29", "2026-12-31", "leg2_28dec_02jan"),
    ("Nagoya", "onsen_scenic", "あわら溫泉", "蘆原溫泉", "2026-12-29", "2026-12-31", "leg2_28dec_02jan"),
    ("Tokyo", "city", "市區", "東京 上野 新宿", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Tokyo", "onsen_scenic", "箱根溫泉", "箱根町 溫泉", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Tokyo", "onsen_scenic", "河口湖・山中湖溫泉", "富士河口湖町", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Osaka", "city", "市區", "大阪市 梅田 難波", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Osaka", "onsen_scenic", "有馬溫泉", "有馬溫泉 神戶", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Kyoto", "city", "市區", "京都市 京都站", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Fukuoka", "city", "市區", "福岡市 博多", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Fukuoka", "onsen_scenic", "由布院溫泉", "由布院溫泉", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Sapporo", "city", "市區", "札幌市", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Sapporo", "onsen_scenic", "登別溫泉", "登別溫泉", "2027-01-14", "2027-01-19", "jan_winter_dip"),
    ("Okinawa (Naha)", "city", "市區", "那霸市", "2026-12-23", "2026-12-28", "leg1_23dec_28dec"),
    ("Okinawa (Naha)", "onsen_scenic", "恩納村海景度假村", "恩納村 沖繩", "2027-01-14", "2027-01-19", "jan_winter_dip"),
)

def _valid_jobs(today_s: str) -> list[tuple[str, ...]]:
    return [j for j in BOOKING_JOBS if today_s < j[4] < j[5] and validate_window_date(j[4]) and validate_window_date(j[5])]


def _search_key(job: tuple[str, ...]) -> list[str]:
    city, stay_type, _, region, ci, co, _ = job
    return ["search", city, stay_type, region, ci, co]


def required_search_keys(today_s: str, mode: str = "full") -> list[list[str]]:
    return [_search_key(j) for j in _valid_jobs(today_s)]



_HARVEST_ORG_JS = """() => {
  const m = {};
  for (const h2 of document.querySelectorAll('h2')) {
    const nm = (h2.innerText || '').trim();
    if (!nm || nm.length > 80) continue;
    let box = h2.parentElement;
    while (box && box.parentElement && box.parentElement.querySelectorAll('h2').length === 1) box = box.parentElement;
    const imgs = box ? Array.from(box.querySelectorAll('img')).map(i => i.src || i.dataset.src || '').filter(u => u.includes('googleusercontent.com/grass-') || u.includes('googleusercontent.com/p/')) : [];
    if (imgs.length) m[nm] = imgs.slice(0, 5);
  }
  return m;
}"""
_HARVEST_BCOM_JS = """() => {
  const out = [];
  for (const a of document.querySelectorAll('a')) {
    if (!(a.innerText || '').includes('Booking.com') && !(a.getAttribute('aria-label') || '').includes('Booking.com')) continue;
    let c = a;
    for (let i = 0; i < 6 && c.parentElement && ((c.parentElement.innerText || '').match(/HK\\$/g) || []).length <= 2; i++) c = c.parentElement;
    out.push((c.innerText || '').replace(/\\n+/g, ' | '));
  }
  return out;
}"""


def _varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b, n = n & 0x7F, n >> 7
        out.append(b | 0x80 if n else b)
        if not n:
            return bytes(out)


def _field(num: int, wire: int, payload: bytes | int) -> bytes:
    tag = _varint((num << 3) | wire)
    if wire == 0:
        return tag + _varint(int(payload))
    assert isinstance(payload, bytes)
    return tag + _varint(len(payload)) + payload


def _build_2a2c_ts(dest_name: str, ci: str, co: str) -> str:
    """Encode Google Hotels protobuf state for 2 adults + 2 children (ages 10 & 7), 1 room, HKD."""
    d1, d2 = date.fromisoformat(ci), date.fromisoformat(co)
    nights = max(1, (d2 - d1).days)
    loc_box = _field(2, 2, _field(7, 2, dest_name.encode("utf-8"))) + _field(3, 2, b"")
    dt1 = _field(1, 0, d1.year) + _field(2, 0, d1.month) + _field(3, 0, d1.day)
    dt2 = _field(1, 0, d2.year) + _field(2, 0, d2.month) + _field(3, 0, d2.day)
    dates_box = _field(2, 2, _field(1, 2, dt1) + _field(2, 2, dt2) + _field(3, 0, nights)) + _field(6, 2, _field(1, 0, 1))
    curr_box = _field(1, 2, _field(7, 2, b"HKD")) + _field(3, 2, b"")
    root = _field(1, 0, 1) + PAX_2A2C_HEX + _field(3, 2, _field(1, 2, loc_box) + _field(2, 2, dates_box)) + _field(5, 2, curr_box)
    return base64.urlsafe_b64encode(root).decode("ascii").rstrip("=")


def _clean(raw: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", str(raw or "")).split()).replace("\u2014", "-")

def _photo_base(url: str) -> str:
    return url.split("?")[0].split("=")[0].strip()


def _parse_bcom_card_text(raw_txt: str, requested_nights: int) -> dict[str, Any] | None:
    """Accept an explicit tax-inclusive stay total for the requested dates."""
    amount = r"HK\$\s*([\d,]+(?:\.\d{1,2})?)(?![\d,.])"
    label = r"(?:\b(?:stay total|total(?:\s+for\s+\d+\s+nights?)?)\b|住宿總價|合共|總共|總價|共\s*\d+\s*晚)"
    patterns = (
        rf"{label}\s*[：:]?\s*{amount}(?!\s*/?\s*(?:per night|每晚))",
        rf"{amount}\s*{label}",
    )
    totals = {float(v.replace(",", "")) for pattern in patterns for v in re.findall(pattern, raw_txt, re.I)}
    counts = re.findall(r"total\s+for\s+(\d+)\s+nights?|共\s*(\d+)\s*晚", raw_txt, re.I)
    tax_labels = ("已含稅費", "包括稅項和費用", "包含稅項及費用", "taxes and fees included", "includes taxes and fees")
    if len(totals) != 1 or "Booking.com" not in raw_txt or not any(t in raw_txt.lower() for t in tax_labels):
        return None
    if any(int(a or b) != requested_nights for a, b in counts):
        return None
    total_hkd = next(iter(totals))
    if requested_nights <= 0 or not (180 <= total_hkd / requested_nights <= 25000):
        return None
    skip_p = ("贊助", "Booking.com", "前往Booking", "免費", "酒店", "星級", "HK$", "US$", "泊車", "水療", "健身")
    name = next(
        (ln for ln in (_clean(x) for x in raw_txt.split("|")) if ln and not any(ln.startswith(p) for p in skip_p)
         and not re.fullmatch(r"[\d.,/()K+\s·]+", ln) and 2 <= len(ln) <= 75 and "Booking.com" not in ln and "HK$" not in ln),
        "",
    )
    if not name or any(b in name.lower() for b in EXCLUDED_NAMES):
        return None
    rat_m, rev_m = re.search(r"\b([345]\.\d)(?:/5)?\b", raw_txt), re.search(r"\(([\d.,]+)\s*(K)?\)", raw_txt)
    rating = float(rat_m.group(1)) if rat_m else 0.0
    if 0 < rating < 3.7:
        return None
    rev_cnt = int(float(rev_m.group(1).replace(",", "")) * (1000 if rev_m.group(2) else 1)) if rev_m else 0
    perks = [p for p in ("免費取消", "免費早餐", "温泉", "公共浴室", "免費 Wi-Fi") if p in raw_txt]
    return {"hotel_name": name, "raw_stay_total_hkd": total_hkd, "rating": rating, "review_count": rev_cnt, "room_type": f"家庭客房 (2大2小·1室) | {' · '.join(perks) if perks else 'Booking.com 全段住宿報價'}"}


def _family_search_state(url: str, dest: str, ci: str, co: str) -> bool:
    parts = urlparse(url)
    if parts.hostname != "www.google.com" or parts.path.rstrip("/") != "/travel/search":
        return False
    params = parse_qs(parts.query)
    try:
        actual = base64.urlsafe_b64decode(params["ts"][0] + "===")
        expected = base64.urlsafe_b64decode(_build_2a2c_ts(dest, ci, co) + "===")
    except (KeyError, IndexError, ValueError):
        return False
    d1, d2 = date.fromisoformat(ci), date.fromisoformat(co)
    def date_bytes(d: date) -> bytes:
        return _field(1, 0, d.year) + _field(2, 0, d.month) + _field(3, 0, d.day)
    dates = _field(1, 2, date_bytes(d1)) + _field(2, 2, date_bytes(d2))
    return (params.get("q") == [f"{dest} hotels"] and params.get("curr") == ["HKD"]
            and (actual == expected or (PAX_2A2C_HEX in actual and dates in actual)))


def _hotel_page_state(page: Page, response: Any, job: tuple[str, ...]) -> tuple[str, str]:
    path = urlparse(page.url).path.lower()
    if "/sorry/" in path or "captcha" in path:
        return "BLOCKED_CAPTCHA", ""
    if response and response.status in {403, 429}:
        return "BLOCKED_ACCESS", ""
    body = page.locator("body").inner_text(timeout=5500)
    title = page.title().lower()
    if "captcha" in title or page.locator("#captcha-form").count() or any(
        m in body.lower() for m in ("verify that you are human", "unusual traffic from your computer", "異常流量")
    ):
        return "BLOCKED_CAPTCHA", body
    if not response or response.status >= 400 or not _family_search_state(page.url, job[3], job[4], job[5]):
        return "ERROR", body
    return "OK", body


def _extract_job_quotes(page: Page, job: tuple[str, ...]) -> tuple[list[dict[str, Any]], dict[str, list[str]], str]:
    city, stay_type, scenic, dest, ci, co, period = job
    nights = (date.fromisoformat(co) - date.fromisoformat(ci)).days
    q = quote_plus(f"{dest} hotels")
    base = f"https://www.google.com/travel/search?q={q}&hl=zh-HK&gl=hk&curr=HKD"
    candidates: list[dict[str, Any]] = []
    organic: dict[str, list[str]] = {}
    try:
        resp = page.goto(f"{base}&ts={_build_2a2c_ts(dest, ci, co)}", wait_until="domcontentloaded", timeout=24000)
        page.wait_for_timeout(2800)
        state, body = _hotel_page_state(page, resp, job)
        if state != "OK":
            return [], {}, state
        organic = page.evaluate(_HARVEST_ORG_JS)
        hrefs = page.locator("a[href*='qs=']").evaluate_all("els => els.slice(0, 3).map(e => e.getAttribute('href') || '')")
        if not hrefs and any(x in body.lower() for x in ("no properties available for your dates", "所選日期沒有可供預訂的住宿", "你選擇的日期沒有可訂房間")):
            return [], organic, "EMPTY"
        for href in hrefs[:2]:
            state, rows = _read_property_rates(page, job, base, href)
            if state in {"BLOCKED_CAPTCHA", "BLOCKED_ACCESS", "TIMEOUT", "ERROR"}:
                return candidates, organic, state
            for rate, stamp in rows:
                candidates.append({**rate, "city": city, "stay_type": stay_type, "area": dest,
                    "scenic_area": resolve_scenic_area(stay_type, scenic, f"{rate['hotel_name']} {dest}"),
                    "checkin": ci, "checkout": co, "nights": nights, "period": period, "quote_observed_at": stamp})
    except PlaywrightTimeout as exc:
        logger.warning("Google Hotels Booking.com timed out for %s: %s", dest, exc)
        return candidates, organic, "TIMEOUT"
    except (PlaywrightError, ValueError) as exc:
        logger.warning("Google Hotels Booking.com scrape failed for %s: %s", dest, exc)
        return candidates, organic, "ERROR"
    return candidates, organic, "OK" if candidates else "ERROR"


def _read_property_rates(page: Page, job: tuple[str, ...], base: str, href: str) -> tuple[str, list]:
    params = parse_qs(urlparse(href).query)
    if not params.get("ts") or not params.get("qs"):
        return "ERROR", []
    raw_state = base64.urlsafe_b64decode(params["ts"][0] + "===")
    family = base64.urlsafe_b64encode(raw_state.replace(PAX_2A_HEX, PAX_2A2C_HEX)).decode("ascii").rstrip("=")
    url = f"{base}&ts={family}&qs={quote_plus(params['qs'][0])}&ap=MAG6AQZwcmljZXM"
    if not _family_search_state(url, job[3], job[4], job[5]):
        return "ERROR", []
    resp = page.goto(url, wait_until="domcontentloaded", timeout=24000)
    page.wait_for_timeout(2600)
    state, _ = _hotel_page_state(page, resp, job)
    if state != "OK":
        return state, []
    stamp = datetime.now(timezone.utc).isoformat()
    nights = (date.fromisoformat(job[5]) - date.fromisoformat(job[4])).days
    rows = [(q, stamp) for raw in page.evaluate(_HARVEST_BCOM_JS) if (q := _parse_bcom_card_text(raw, nights))]
    return "OK", rows



def _upgrade_and_claim_photos(raw_urls: list[str], hotel_name: str, is_onsen: bool, used_bases: set[str]) -> list[dict[str, str]]:
    desc, claimed = ("溫泉與設施實景" if is_onsen else "客房與設施實景"), []
    for u in raw_urls:
        base = _photo_base(u)
        if base and base not in used_bases and "encrypted-tbn" not in base:
            used_bases.add(base)
            claimed.append({"url": f"{base}=s880", "caption_zh": f"{hotel_name} | {desc}"})
            if len(claimed) >= 4:
                break
    return claimed


def _verify_img(client: httpx.Client, url: str) -> bool:
    try:
        r = client.get(url, timeout=10.0)
        return r.status_code == 200 and str(r.headers.get("content-type") or "").lower().startswith("image/") and len(r.content) >= 3000
    except httpx.HTTPError:
        return False

def _load_existing_photo_bases() -> tuple[set[str], dict[tuple[str, str], float]]:
    bases, buckets = set(), {}
    for fn in ("hotels_rakuten.json", "hotels_jtb.json", "hotels_ikyu.json", "hotels_jalan.json"):
        p = DATA_DIR / fn
        if not p.is_file():
            continue
        for d in load_json(p).get("deals", []):
            if d.get("photo_url"):
                bases.add(_photo_base(str(d["photo_url"])))
            for ph in d.get("photos") or []:
                if isinstance(ph, dict) and ph.get("url"):
                    bases.add(_photo_base(str(ph["url"])))
            if fn == "hotels_rakuten.json" and (pn := float(d.get("per_night_hkd") or 0.0)) > 0:
                buckets.setdefault((str(d.get("city") or ""), str(d.get("stay_type") or "city")), []).append(pn)
    return bases, {k: round(median(v), 2) for k, v in buckets.items() if v}


def _build_booking_deal(cand: dict[str, Any], seq: int, medians: dict[tuple[str, str], float]) -> dict[str, Any]:
    nights = int(cand["nights"])
    stay_total_hkd = float(cand["raw_stay_total_hkd"])
    list_jpy = round(stay_total_hkd / float(JPY_TO_HKD or 0.048571))
    b_url = build_booking_com_url(cand["hotel_name"], cand["city"], cand["checkin"], cand["checkout"])
    norm = normalize_hotel_pricing({
        "deal_id": f"HTL-BKG-{CITY_CODE3.get(cand['city'], 'JP')}-{cand['checkin'].replace('-', '')}-{seq:03d}",
        "primary_source": "Booking.com", "stay_type": cand["stay_type"], "scenic_area": cand["scenic_area"],
        "hotel_name": cand["hotel_name"], "city": cand["city"], "area": cand["area"], "checkin": cand["checkin"],
        "checkout": cand["checkout"], "nights": nights, "period": cand["period"], "room_type": cand["room_type"],
        "child_policy_note": "Explicit tax-inclusive HKD stay total from the Booking.com partner card for 2 adults and 2 children (ages 10 and 7), one room.",
        "hotel_price_basis": "stay_total", "hotel_quote_total_hkd": stay_total_hkd,
        "list_total_jpy": list_jpy, "net_jpy": list_jpy, "rakuten_total_jpy": list_jpy,
        "coupon_applied": "Booking.com Live 2A+2C Tax-Inclusive Rate", "rating": round(float(cand["rating"]), 2),
        "review_count": int(cand["review_count"]), "booking_url": b_url, "fx_rate": JPY_TO_HKD,
        "scraped_at": cand["quote_observed_at"], "quote_observed_at": cand["quote_observed_at"],
        "photo_url": cand["photos"][0]["url"] if cand["photos"] else "", "photos": cand["photos"],
    }, JPY_TO_HKD)
    per_night = float(norm["per_night_hkd"])
    bench_hkd = round(medians.get((cand["city"], cand["stay_type"]), per_night) * nights, 2)
    savings = round((bench_hkd - float(norm["post_coupon_total_hkd"])) / bench_hkd * 100.0, 1) if bench_hkd > 0 else 0.0
    score = round(max(0.0, min(40.0, 20.0 + savings * 0.65)) + max(0.0, min(30.0, 30.0 - max(0.0, per_night - 450.0) / 85.0)) + max(0.0, min(20.0, (norm["rating"] - 3.5) * 14.0)) + 8.0, 1)
    norm.update({"benchmark_source": "Rakuten JP city-period 2A+2C median" if (cand["city"], cand["stay_type"]) in medians else "No comparable benchmark", "benchmark_total_hkd": bench_hkd, "savings_vs_benchmark_pct": savings, "deep_value_score": score})
    return enrich_hotel_links(norm)


def _collect_playwright_shortlist(valid_jobs: list[tuple[str, ...]], used_bases: set[str], max_deals: int) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, str]]], list[tuple[list[str], str]]]:
    all_cands, gallery_cache, organic_pool, outcomes = [], {}, {}, []
    exe = CHROME_PATH if os.path.exists(CHROME_PATH) else shutil.which("chromium")
    launch_kw: dict[str, Any] = {"headless": True, **({"executable_path": exe} if exe else {})}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**launch_kw)
        page = browser.new_context(locale="zh-HK", viewport={"width": 1440, "height": 900}).new_page()
        for job in valid_jobs:
            cands, org_map, state = _extract_job_quotes(page, job)
            outcomes.append((_search_key(job), state))
            organic_pool.update(org_map)
            all_cands.extend(cands)
            if state in {"BLOCKED_CAPTCHA", "BLOCKED_ACCESS"}:
                break
        dedup: dict[tuple[str, str, str], dict[str, Any]] = {}
        for c in all_cands:
            ck = canonical_hotel_key(c)
            dk = (ck, c["checkin"], c["checkout"])
            if dk not in dedup or c["raw_stay_total_hkd"] < dedup[dk]["raw_stay_total_hkd"]:
                dedup[dk] = {**c, "_ck": ck}
        shortlist = list(dedup.values())[:max_deals]
        for c in shortlist:
            if (ck := c["_ck"]) not in gallery_cache:
                raw_imgs = organic_pool.get(c["hotel_name"]) or []
                gallery_cache[ck] = _upgrade_and_claim_photos(raw_imgs, c["hotel_name"], c["stay_type"] == "onsen_scenic", used_bases)
        browser.close()
    return shortlist, gallery_cache, outcomes


def run_booking_scraper(max_deals: int = 110) -> dict[str, Any]:
    """Scrape live 2A+2C Booking.com HKD hotel deals cleanly without solving or bypassing any challenge."""
    os.makedirs(DATA_DIR, exist_ok=True)
    today_s = datetime.now(HK_TZ).date().isoformat()
    valid_jobs = _valid_jobs(today_s)
    used_bases, medians = _load_existing_photo_bases()
    shortlist, gallery_cache, outcomes = _collect_playwright_shortlist(valid_jobs, used_bases, max_deals)
    report = make_report(required_search_keys(today_s), outcomes)
    if any(s in {"BLOCKED_CAPTCHA", "BLOCKED_ACCESS"} for _, s in outcomes):
        gallery_cache = {}
    img_urls = list({p["url"] for phs in gallery_cache.values() for p in phs})
    with httpx.Client(headers=HEADERS, follow_redirects=True) as img_client:
        with ThreadPoolExecutor(max_workers=10) as pool:
            ok_map = dict(zip(img_urls, pool.map(lambda u: _verify_img(img_client, u), img_urls)))
    now_iso, verified = datetime.now(timezone.utc).isoformat(), []
    for c in shortlist:
        c["photos"] = [p for p in gallery_cache.get(c["_ck"], []) if ok_map.get(p["url"])]
        verified.append(_build_booking_deal(c, len(verified) + 1, medians))
    verified = annotate_hotels_with_transit(verified)
    verified.sort(key=lambda d: (-float(d["deep_value_score"]), float(d["per_night_hkd"])))
    for idx, d in enumerate(verified, start=1):
        d["deal_id"] = f"HTL-BKG-{CITY_CODE3.get(d['city'], 'JP')}-{d['checkin'].replace('-', '')}-{idx:03d}"
    payload = {
        "scrape_timestamp": now_iso, "fx_rate_jpy_to_hkd": JPY_TO_HKD, "fx_source": FX_SOURCE, "fx_timestamp": FX_TIMESTAMP,
        "party": PARTY, "pricing_verification": "Verified live 2A+2C (ages 10 & 7, 1 room, HKD tax-inclusive) Booking.com rate cards with globally unique property photos and zero CAPTCHA/WAF bypass.",
        "sources_status": {"booking_com": report["status"]}, "query_coverage": report,
        "coverage_day_hkt": today_s, "total_deals": len(verified), "deals": verified,
    }
    if report["status"] == "OK" or DATA_DIR.parent.name.startswith(".refresh-"):
        save_json(payload, DATA_DIR / "hotels_booking.json")
    logger.info("Booking.com rate-card coverage %s, %d quotes", report["status"], len(verified))
    return payload


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Scrape live 2A+2C Booking.com hotel deals.")
    parser.add_argument("--max-deals", type=int, default=110)
    run_booking_scraper(max_deals=parser.parse_args().max_deals)
