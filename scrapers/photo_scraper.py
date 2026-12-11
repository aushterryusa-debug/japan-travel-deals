"""Scrape and verify 100% property-authentic, globally unique 5-OTA hotel and zone photos."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
import os
import re
import unicodedata
from typing import Any
from urllib.parse import quote
import httpx
from playwright.sync_api import Error as PlaywrightError, sync_playwright

from analysis.hotel_deduper import normalized_display_name
from analysis.nearby_spots import norm_spot
from analysis.transit_data import ZONE_SPECS
from analysis.transit_planner import YURU_CAMP_SPOTS, annotate_hotels_with_transit
from scrapers.config import DATA_DIR, load_json, save_json
from scrapers.photo_yuru_specs import (
    BSTATIC_IMG_RE, HOTEL_SOURCE_FILES, JALAN_HTL_IMG_RE, JTB_IMG_RE,
    ZONE_FALLBACK_RYOKANS, clean_seeded_hotel_photos, dedupe_pick, extract_alts,
    extract_ikyu_html, hotel_name_matches, img_uid, norm_img_url,
    parse_rakuten_html, pick_round_robin, verify_all_image_urls,
)

logger = logging.getLogger(__name__)
CHROME_PATH = os.environ.get("PLAYWRIGHT_CHROME_PATH", r"C:\Users\User\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe")
RAKUTEN_HOTEL_BASE = os.environ.get("RAKUTEN_HOTEL_BASE", "https://travel.rakuten.co.jp/HOTEL")
RAKUTEN_KW_URL = os.environ.get("RAKUTEN_KW_URL", "https://kw.travel.rakuten.co.jp/keyword/Search.do")
JTB_HOTEL_BASE = os.environ.get("JTB_HOTEL_BASE", "https://www.jtb.co.jp/kokunai-hotel/htl")
JALAN_BASE = os.environ.get("JALAN_BASE", "https://www.jalan.net")
VERIFY_REFERER = os.environ.get("PHOTO_VERIFY_REFERER", "https://japan-family-deals-hk.web.app/")
OUTPUT_PATH = DATA_DIR / "verified_photos.json"
SPOT_MEDIA_PATH = DATA_DIR / "verified_spot_media.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "ja,en;q=0.9",
}


def _canon_hotel_group(hotel_name: str, city: str = "") -> str:
    dname = normalized_display_name(hotel_name)
    return dname if len(dname) >= 5 else f"{city}:{dname}"


def _prop_key(h: dict[str, Any]) -> str:
    src = str(h.get("primary_source") or "")
    base = str(h.get("booking_url") or "").split("?")[0]
    if "searchresults" in base:
        return f"{src}|{base}#{_canon_hotel_group(str(h.get('hotel_name') or ''), str(h.get('city') or ''))}"
    return f"{src}|{base}"


def _scrape_rakuten(client: httpx.Client, hno: str, hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    merged, seen_f = [], set()
    for page_url in (f"{RAKUTEN_HOTEL_BASE}/{hno}/gallery.html", f"{RAKUTEN_HOTEL_BASE}/{hno}/{hno}.html"):
        try:
            resp = client.get(page_url, timeout=15.0)
            if resp.status_code != 200:
                continue
            for item in parse_rakuten_html(resp.text, hno, hotel_name, is_onsen):
                if (fname := img_uid(item["url"])) not in seen_f:
                    seen_f.add(fname)
                    merged.append(item)
            if len(merged) >= 12:
                break
        except httpx.HTTPError as exc:
            logger.warning("Rakuten photo fetch failed for %s: %s", page_url, exc)
    return merged


def _scrape_jtb(client: httpx.Client, code: str, hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    marker, cands = f"/{code.lower()}/", []
    for suffix in ("", "photo/"):
        url = f"{JTB_HOTEL_BASE}/{code}/{suffix}"
        try:
            resp = client.get(url, timeout=15.0)
            if resp.status_code != 200:
                continue
            alts = extract_alts(resp.text)
            for raw_u in JTB_IMG_RE.findall(resp.text):
                full_u = f"https:{raw_u}" if raw_u.startswith("//") else raw_u
                if marker in full_u.lower():
                    low = full_u.lower()
                    tier = 0 if "/ll/" in low else (1 if "/xl/" in low else (2 if "/l/" in low else 3))
                    cands.append((tier, full_u, alts.get(img_uid(full_u), "")))
            if len({img_uid(u) for _, u, _ in cands}) >= 12:
                break
        except httpx.HTTPError as exc:
            logger.warning("JTB photo fetch failed for %s: %s", url, exc)
    return dedupe_pick(cands, hotel_name, is_onsen)


def _scrape_jalan_yad(client: httpx.Client, yad_no: str, hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    marker, cands = f"/y{yad_no}/", []
    url = f"{JALAN_BASE}/yad{yad_no}/photo/"
    try:
        resp = client.get(url, timeout=15.0)
        if resp.status_code == 200:
            html = resp.content.decode("cp932", "ignore")
            alts = extract_alts(html)
            for raw_u in JALAN_HTL_IMG_RE.findall(html):
                full_u = f"https:{raw_u}" if raw_u.startswith("//") else raw_u
                low = full_u.lower()
                if marker in low:
                    tier = 0 if "/pict3l/" in low else (1 if "/pict2l/" in low else (2 if "/pictl/" in low else 3))
                    cands.append((tier, full_u, alts.get(img_uid(full_u), "")))
    except httpx.HTTPError as exc:
        logger.warning("Jalan hotel photo fetch failed for %s: %s", url, exc)
    return dedupe_pick(cands, hotel_name, is_onsen)


def _scrape_booking_prop(client: httpx.Client, prop_url: str, seeded: list[dict[str, str]], hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    cands: list[tuple[int, str, str]] = []
    for row in seeded:
        u = str(row.get("url") if isinstance(row, dict) else row or "").strip()
        if "bstatic.com" in u or "googleusercontent.com" in u:
            hi = re.sub(r"/max\d+(?:x\d+)?/|/square\d+/", "/max1024x768/", u.split("?")[0]) if "bstatic.com" in u else u
            cands.append((0, hi if ("bstatic.com" in u and hi == u.split("?")[0]) else u, str(row.get("caption_zh") or "") if isinstance(row, dict) else ""))
    if len(cands) < 4 and "/hotel/jp/" in prop_url:
        try:
            resp = client.get(prop_url.split("?")[0], timeout=15.0)
            if resp.status_code == 200 and "captcha" not in resp.text[:4000].lower():
                alts = extract_alts(resp.text)
                for u in BSTATIC_IMG_RE.findall(resp.text):
                    low = u.lower()
                    tier = 0 if "max1024" in low or "max1280" in low else (1 if "max500" in low else 2)
                    cands.append((tier, u, alts.get(img_uid(u), "")))
        except httpx.HTTPError:
            pass
    return dedupe_pick(cands, hotel_name, is_onsen)


def _scrape_ikyu_one(page: Any, url_base: str, name: str, is_onsen: bool) -> list[dict[str, str]]:
    if not (m := re.search(r"/(\d+)/?$", url_base)):
        return []
    acc_id, merged, seen_f = m.group(1), [], set()
    for target in (f"{url_base.rstrip('/')}/", f"{url_base.rstrip('/')}/photos/"):
        try:
            resp = page.goto(target, wait_until="domcontentloaded", timeout=18000)
            if not resp or resp.status >= 400:
                continue
            page.wait_for_timeout(400)
            new_rows = [r for r in extract_ikyu_html(page.content(), acc_id, name, is_onsen) if img_uid(r["url"]) not in seen_f]
            seen_f.update(img_uid(r["url"]) for r in new_rows)
            merged.extend(new_rows)
            if len(merged) >= 10:
                break
        except PlaywrightError as exc:
            logger.warning("Ikyu photo load failed for %s: %s", target, exc)
    return merged


def _scrape_ikyu_batch(items: list[tuple[str, str, str, bool]]) -> dict[str, list[dict[str, str]]]:
    if not items:
        return {}
    results: dict[str, list[dict[str, str]]] = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False, executable_path=CHROME_PATH)
        page = browser.new_context(locale="ja-JP").new_page()
        for key, url_base, name, is_onsen in items:
            results[key] = _scrape_ikyu_one(page, url_base, name, is_onsen)
        browser.close()
    return results


def _rakuten_name_fallback(client: httpx.Client, hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    clean_q = re.sub(r"[＜<][^＞>]+[＞>]|\([^)]*\)|（[^）]*）", " ", unicodedata.normalize("NFKC", hotel_name)).strip()
    try:
        resp = client.get(f"{RAKUTEN_KW_URL}?charset=utf-8&f_query={quote(clean_q)}", timeout=15.0)
        if resp.status_code != 200:
            return []
        for hno in list(dict.fromkeys(re.findall(r"(?:HOTEL/|plan/|f_no=)(\d{3,7})", resp.text)))[:5]:
            gal = client.get(f"{RAKUTEN_HOTEL_BASE}/{hno}/gallery.html", timeout=15.0)
            if gal.status_code == 200:
                tm = re.search(r"<title>(.*?)</title>", gal.text, re.S)
                if hotel_name_matches(clean_q, tm.group(1).split("写真")[0] if tm else ""):
                    return parse_rakuten_html(gal.text, hno, hotel_name, is_onsen)
    except httpx.HTTPError as exc:
        logger.warning("Rakuten fallback failed for %s: %s", hotel_name, exc)
    return []


def _collect_zone_photos(
    deals: list[dict[str, Any]], hotel_map: dict[str, list[dict[str, str]]],
    extra_photos: dict[str, list[dict[str, str]]], existing_zones: dict[str, list[dict[str, str]]],
) -> dict[str, list[dict[str, str]]]:
    by_zone: dict[str, list[dict[str, Any]]] = {}
    for h in annotate_hotels_with_transit(deals):
        by_zone.setdefault(h["transit"]["zone_id"], []).append(h)
    zone_out: dict[str, list[dict[str, str]]] = {}
    for zid, sp in ZONE_SPECS.items():
        if sp[2] != "onsen":
            continue
        pools, seen_k = [], set()
        for h in sorted(by_zone.get(zid, []), key=lambda x: -float(x.get("deep_value_score") or 0.0)):
            name = str(h.get("hotel_name") or "")
            if (zid == "NGN_MATSUMOTO" and "伊良湖" in name) or (zid == "TYO_ATAMI" and "箱根" in name):
                continue
            key = _prop_key(h)
            if key not in seen_k and hotel_map.get(key):
                seen_k.add(key)
                pools.append(hotel_map[key])
        pools.extend(extra_photos[hno] for hno, _ in ZONE_FALLBACK_RYOKANS.get(zid, ()) if extra_photos.get(hno))
        if existing_zones.get(zid):
            pools.append(existing_zones[zid])
        zone_out[zid] = pick_round_robin(pools, sp[3], 5)
    return zone_out


def _load_all_deals() -> list[dict[str, Any]]:
    src_files = [DATA_DIR / f for f in HOTEL_SOURCE_FILES if (DATA_DIR / f).is_file()]
    if src_files:
        return [d for p in src_files for d in (load_json(p).get("deals") or [])]
    return list(load_json(DATA_DIR / "hotels_deals.json").get("deals") or [])


def _load_spot_image_blocklist() -> tuple[set[str], set[str], dict[str, list[dict[str, str]]]]:
    if not SPOT_MEDIA_PATH.is_file():
        return set(), set(), {}
    sm = load_json(SPOT_MEDIA_PATH).get("spot_media") or {}
    spot_urls = {
        norm_img_url(p.get("url") if isinstance(p, dict) else p)
        for rec in sm.values() if isinstance(rec, dict)
        for p in ([rec.get("photo_url", "")], *(rec.get("photos") or []))
        if (p.get("url") if isinstance(p, dict) else p)
    }
    yuru_photos = {s["spot_id"]: list((sm.get(norm_spot(s["title_zh"])) or {}).get("photos") or []) for s in YURU_CAMP_SPOTS}
    return {u for u in spot_urls if u}, {img_uid(u) for u in spot_urls if u}, yuru_photos


def _scrape_missing_sources(
    deals: list[dict[str, Any]], existing_hotels: dict[str, Any], zone_urls: set[str], incremental: bool,
) -> tuple[dict[str, list[dict[str, str]]], dict[str, list[dict[str, str]]]]:
    uniq_props: dict[str, tuple[str, str, str, str, bool, list[dict[str, str]], str]] = {}
    known_rak = {m.group(1) for h in deals if h.get("primary_source") == "Rakuten Travel JP" and (m := re.search(r"(?:/HOTEL/|/plan/|[?&]f_no=)(\d+)", str(h.get("booking_url") or "")))}
    for h in deals:
        full_u = str(h.get("booking_url") or "")
        base, is_onsen, seeded = full_u.split("?")[0], h.get("stay_type") == "onsen_scenic", clean_seeded_hotel_photos(h, zone_urls)
        key = _prop_key(h)
        yad_no = str(h.get("yad_no") or "") or (m.group(1) if (m := re.search(r"jalan\.net/yad(\d+)", full_u + " " + str(h.get("jalan_url") or ""))) else "")
        prev = uniq_props.get(key)
        if prev is None or (is_onsen and not prev[4]) or len(seeded) > len(prev[5]):
            uniq_props[key] = (str(h["primary_source"]), base, full_u, str(h["hotel_name"]), is_onsen, seeded, yad_no)

    raw_map, need_scrape = {}, {}
    for k, meta in uniq_props.items():
        prev_rows = [p for p in ((existing_hotels.get(k) or {}).get("photos") or []) if norm_img_url(p.get("url")) not in zone_urls] if incremental else []
        if len(prev_rows) >= 3:
            continue
        if meta[0] in ("Ikyu.com", "Booking.com", "Jalan.net") and len(meta[5]) >= 4:
            raw_map[k] = meta[5][:12]
        else:
            need_scrape[k] = meta

    logger.info("Hotel photo targets: total=%d, cached>=3=%d, seeded=%d, scrape=%d", len(uniq_props), len(uniq_props) - len(raw_map) - len(need_scrape), len(raw_map), len(need_scrape))
    with httpx.Client(headers=HEADERS, timeout=15.0, follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=12) as pool:
            rak_t = [(k, f_u, n, o) for k, (s, _, f_u, n, o, _, _) in need_scrape.items() if s == "Rakuten Travel JP"]
            jtb_t = [(k, f_u, n, o) for k, (s, _, f_u, n, o, _, _) in need_scrape.items() if s == "JTB Japan"]
            jal_t = [(k, yno, n, o, sd) for k, (s, _, _, n, o, sd, yno) in need_scrape.items() if s == "Jalan.net"]
            bkg_t = [(k, f_u, n, o, sd) for k, (s, _, f_u, n, o, sd, _) in need_scrape.items() if s == "Booking.com"]
            for key, res in pool.map(lambda t: (t[0], _scrape_rakuten(client, m.group(1), t[2], t[3])) if (m := re.search(r"(?:/HOTEL/|/plan/|[?&]f_no=)(\d+)", t[1])) else (t[0], []), rak_t):
                raw_map[key] = res
            for key, res in pool.map(lambda t: (t[0], _scrape_jtb(client, m.group(1), t[2], t[3])) if (m := re.search(r"/htl/([A-Za-z0-9]+)/", t[1])) else (t[0], []), jtb_t):
                raw_map[key] = res
            for key, res in pool.map(lambda t: (t[0], _scrape_jalan_yad(client, t[1], t[2], t[3]) or t[4]) if t[1] else (t[0], t[4]), jal_t):
                raw_map[key] = res
            for key, res in pool.map(lambda t: (t[0], _scrape_booking_prop(client, t[1], t[4], t[2], t[3])), bkg_t):
                raw_map[key] = res
        ikyu_t = [(k, b, n, o) for k, (s, b, _, n, o, _, _) in need_scrape.items() if s == "Ikyu.com"]
        for k, _, _, _ in ikyu_t:
            if need_scrape[k][5]:
                raw_map[k] = list(need_scrape[k][5])
        for key, rows in _scrape_ikyu_batch([(k, b, n, o) for k, b, n, o in ikyu_t if len(raw_map.get(k, [])) < 3]).items():
            if len(rows) > len(raw_map.get(key, [])):
                raw_map[key] = rows
        need_fb = [(k, need_scrape[k][3], need_scrape[k][4]) for k in need_scrape if len(raw_map.get(k, [])) < 3]
        with ThreadPoolExecutor(max_workers=10) as pool:
            for key, res in pool.map(lambda t: (t[0], _rakuten_name_fallback(client, t[1], t[2])), need_fb):
                seen_u = {img_uid(x["url"]) for x in raw_map.get(key, [])}
                raw_map.setdefault(key, []).extend(x for x in res if img_uid(x["url"]) not in seen_u)
            extra_ids = {hno: lbl for pairs in ZONE_FALLBACK_RYOKANS.values() for hno, lbl in pairs if hno not in known_rak}
            extra_photos = dict(pool.map(lambda kv: (kv[0], _scrape_rakuten(client, kv[0], kv[1], True)), extra_ids.items()))
    return raw_map, extra_photos


def run_yuru_only() -> dict[str, Any]:
    """Sync Yuru Camp spot galleries directly from verified_spot_media.json."""
    existing: dict[str, Any] = load_json(OUTPUT_PATH) if OUTPUT_PATH.is_file() else {}
    _, _, yuru_photos = _load_spot_image_blocklist()
    summary = {**(existing.get("summary") or {}), "yuru_spots_5_photos": sum(1 for v in yuru_photos.values() if len(v) == 5)}
    payload = {**existing, "generated_at": datetime.now(timezone.utc).isoformat(), "summary": summary, "yuru_photos": yuru_photos}
    save_json(payload, OUTPUT_PATH)
    return payload


def run_photo_scraper(incremental: bool = False) -> dict[str, Any]:
    """Scrape, HTTP-200 verify, and save globally unique 5-OTA hotel, zone, and Yuru Camp galleries."""
    existing: dict[str, Any] = load_json(OUTPUT_PATH) if (incremental and OUTPUT_PATH.is_file()) else {}
    existing_hotels = dict(existing.get("hotel_photos") or {})
    old_zone_urls = {norm_img_url(p.get("url")) for lst in (existing.get("zone_photos") or {}).values() for p in (lst or []) if isinstance(p, dict)}
    spot_urls, spot_uids, yuru_photos = _load_spot_image_blocklist()

    deals = _load_all_deals()
    raw_map, extra_photos = _scrape_missing_sources(deals, existing_hotels, old_zone_urls, incremental)
    to_verify = {p["url"] for lst in (*raw_map.values(), *extra_photos.values()) for p in lst[:12]} | {
        p["url"] for v in existing_hotels.values() for p in (v.get("photos") or []) if isinstance(p, dict) and p.get("url")
    }
    valid_urls = verify_all_image_urls(to_verify)
    valid_norm = {norm_img_url(u) for u in valid_urls}

    candidate_hotels: dict[str, list[dict[str, str]]] = {
        k: [p for p in (v.get("photos") or []) if isinstance(p, dict) and (p["url"] in valid_urls or norm_img_url(p["url"]) in valid_norm) and norm_img_url(p["url"]) not in old_zone_urls]
        for k, v in existing_hotels.items()
    }
    for k, lst in raw_map.items():
        fresh_ok = [p for p in lst if p["url"] in valid_urls or norm_img_url(p["url"]) in valid_norm]
        if len(fresh_ok) >= len(candidate_hotels.get(k, [])):
            candidate_hotels[k] = fresh_ok[:12]

    prop_meta: dict[str, dict[str, Any]] = {}
    for h in annotate_hotels_with_transit(deals):
        key = _prop_key(h)
        if key not in prop_meta or float(h.get("deep_value_score") or 0.0) > float(prop_meta[key].get("deep_value_score") or 0.0):
            prop_meta[key] = h

    url_owner, uid_owner, hotel_photos_out, by_hotel_name = {}, {}, {}, {}
    ordered_keys = sorted(
        prop_meta.keys(),
        key=lambda k: (0 if prop_meta[k].get("primary_source") in ("Rakuten Travel JP", "JTB Japan", "Jalan.net") else 1, -len(candidate_hotels.get(k, []))),
    )
    for key in ordered_keys:
        h = prop_meta[key]
        ckey = _canon_hotel_group(str(h.get("hotel_name") or ""), str(h.get("city") or ""))
        selected, seen_local = [], set()
        for p in candidate_hotels.get(key, []):
            nu, uid = norm_img_url(p["url"]), img_uid(p["url"])
            if not nu or nu in seen_local or nu in spot_urls or uid in spot_uids:
                continue
            if (nu in url_owner and url_owner[nu] != ckey) or (uid in uid_owner and uid_owner[uid] != ckey):
                continue
            url_owner[nu], uid_owner[uid] = ckey, ckey
            seen_local.add(nu)
            selected.append(p)
            if len(selected) >= 5:
                break
        entry = {"hotel_name": h["hotel_name"], "primary_source": h["primary_source"], "stay_type": h.get("stay_type", "city"), "photo_url": selected[0]["url"] if selected else "", "photos": selected}
        hotel_photos_out[key] = entry
        hname = str(h["hotel_name"])
        if hname not in by_hotel_name or len(selected) > len(by_hotel_name[hname]["photos"]):
            by_hotel_name[hname] = {"photo_url": entry["photo_url"], "photos": selected}

    verified_extra = {k: [p for p in lst if p["url"] in valid_urls][:8] for k, lst in extra_photos.items()}
    zone_photos = _collect_zone_photos(deals, {k: v["photos"] for k, v in hotel_photos_out.items()}, verified_extra, dict(existing.get("zone_photos") or {}))
    payload: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "unique_hotels": len(hotel_photos_out), "hotels_covered": sum(1 for v in hotel_photos_out.values() if v["photos"]),
            "hotels_3plus_photos": sum(1 for v in hotel_photos_out.values() if len(v["photos"]) >= 3),
            "hotel_deals_total": len(deals), "onsen_zones_5_photos": sum(1 for v in zone_photos.values() if len(v) == 5),
            "yuru_spots_5_photos": sum(1 for v in yuru_photos.values() if len(v) == 5), "unique_verified_urls": len(valid_urls),
        },
        "hotel_photos": hotel_photos_out, "by_hotel_name": by_hotel_name, "zone_photos": zone_photos, "yuru_photos": yuru_photos,
    }
    save_json(payload, OUTPUT_PATH)
    return payload


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for _n in ("httpx", "httpcore"):
        logging.getLogger(_n).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description="Scrape and verify globally unique hotel, zone, and Yuru Camp photos.")
    parser.add_argument("--mode", choices=("full", "incremental", "yuru-only"), default="incremental")
    args = parser.parse_args()
    out = run_yuru_only() if args.mode == "yuru-only" else run_photo_scraper(incremental=(args.mode == "incremental"))
    logger.info("Saved verified photos (%s): %s", args.mode, out["summary"])
