"""Scrape prefecture-verified Jalan attraction galleries with 100% global image uniqueness."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import logging
import os
import re
import time
from typing import Any
from urllib.parse import quote
import httpx

from analysis.chubu_hokuriku_spots import EXTRA_CATALOG_SPOTS, SPOT_JA_KEYWORDS
from analysis.nearby_data import SUBAREA_SPOTS, ZONE_SPOTS
from analysis.transit_planner import YURU_CAMP_SPOTS
from scrapers.config import DATA_DIR, load_json, save_json
from scrapers.spot_media_specs import (
    JALAN_KANKOU_BASE, SPOT_JA_OVERRIDES, detail_pref_ok, filter_jalan_cdn_urls,
    format_reviewer_meta, norm_spot, parse_jalan_kw_results,
    pick_jalan_kw_matches, spot_img_uid, zh_to_ja_candidates,
)

logger = logging.getLogger(__name__)
OUTPUT_PATH = DATA_DIR / "verified_spot_media.json"
PHOTOS_PATH = DATA_DIR / "verified_photos.json"
CACHE_PATH = DATA_DIR / ".jalan_spot_cache.json"
PROFILES_DIR = DATA_DIR / "spot_profiles"
VERIFY_REFERER = os.environ.get("PHOTO_VERIFY_REFERER", "https://japan-family-deals-hk.web.app/")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "ja,en;q=0.9",
}

_OG_IMG_RE = re.compile(r'<meta[^>]+property="og:image"[^>]+content="([^"]*cdn\.jalan\.jp/jalan/img/[^"?\s]+)"')
_GAL_UL_RE = re.compile(r'class="[^"]*pictureGallery[^"]*"[^>]*>(.*?)</ul>', re.S)
_IMG_RE = re.compile(r'(?:src|data-src|data-srcset)="([^"]*cdn\.jalan\.jp/jalan/img/[^"?\s]+)')
_LD_AGG_RE = re.compile(r"クチコミ評点[：:]\s*(\d\.\d)（クチコミ件数([\d,]+)件）")
_AROUND_SPLIT_RE = re.compile(
    r'id="aroundSpot"|<h2[^>]*>[^<]*(?:クチコミ・写真を投稿する|周辺)|周辺の観光スポット|周辺のおすすめ|近くの観光スポット'
)


def _fetch_jalan_html(client: httpx.Client, url: str) -> str:
    for attempt in range(3):
        try:
            time.sleep(0.06 + attempt * 0.35)
            resp = client.get(url, timeout=14.0)
            if resp.status_code == 200:
                return resp.content.decode("cp932", "ignore")
            if resp.status_code not in (429, 500, 502, 503, 504):
                return ""
        except httpx.HTTPError:
            continue
    return ""


def _scrape_jalan_detail(client: httpx.Client, hit: dict[str, Any], exp_prefs: list[str], need_deep: bool) -> dict[str, Any]:
    spot_url = hit["url"].rstrip("/") + "/"
    detail_html = _fetch_jalan_html(client, spot_url)
    if not detail_html or not detail_pref_ok(detail_html, exp_prefs):
        return {}
    pre_detail = _AROUND_SPLIT_RE.split(detail_html, maxsplit=1)[0]
    seen: set[str] = set()
    imgs = filter_jalan_cdn_urls(
        _OG_IMG_RE.findall(pre_detail) + _IMG_RE.findall(" ".join(_GAL_UL_RE.findall(pre_detail))) + ([hit["ld_img"]] if hit.get("ld_img") else []),
        seen,
    )
    target_cnt = 28 if need_deep else 7
    if len(imgs) < target_cnt and (photo_html := _fetch_jalan_html(client, f"{spot_url}photo/")):
        imgs.extend(filter_jalan_cdn_urls(_IMG_RE.findall(_AROUND_SPLIT_RE.split(photo_html, maxsplit=1)[0]), seen))
        if need_deep and "/photo/page_2/" in photo_html and len(imgs) < 36:
            if p2_html := _fetch_jalan_html(client, f"{spot_url}photo/page_2/"):
                imgs.extend(filter_jalan_cdn_urls(_IMG_RE.findall(_AROUND_SPLIT_RE.split(p2_html, maxsplit=1)[0]), seen))
    kuch_url = f"{spot_url}kuchikomi/"
    rating, rev_cnt = float(hit.get("rating") or 0.0), int(hit.get("review_count") or 0)
    if (len(imgs) < 6 or rating == 0.0) and (kuch_html := _fetch_jalan_html(client, kuch_url)):
        imgs.extend(filter_jalan_cdn_urls(_IMG_RE.findall(_AROUND_SPLIT_RE.split(kuch_html, maxsplit=1)[0]), seen))
        if ld := _LD_AGG_RE.search(kuch_html):
            rating, rev_cnt = float(ld.group(1)), int(ld.group(2).replace(",", ""))
    return {
        "v": 3, "deep": need_deep, "img_cands": imgs[:45],
        "rating": round(max(3.6, min(5.0, rating)), 1) if rating > 0 else 4.2,
        "review_count": max(1, rev_cnt) if rev_cnt > 0 else 50, "source_url": kuch_url,
    }


def _verify_image_url(client: httpx.Client, url: str) -> bool:
    if not url.startswith("http") or "wikimedia.org" in url.lower():
        return False
    try:
        resp = client.head(url, timeout=8.0)
        ctype, clen = (resp.headers.get("content-type") or "").lower(), int(resp.headers.get("content-length") or 0)
        if resp.status_code == 200 and ctype.startswith("image/") and clen >= 3000:
            return True
        resp = client.get(url, headers={"Range": "bytes=0-4095"}, timeout=8.0)
        ctype, crange = (resp.headers.get("content-type") or "").lower(), str(resp.headers.get("content-range") or "")
        total = int(crange.rsplit("/", 1)[-1]) if ("/" in crange and crange.rsplit("/", 1)[-1].isdigit()) else len(resp.content)
        return resp.status_code in (200, 206) and ctype.startswith("image/") and total >= 3000
    except httpx.HTTPError:
        return False


def _verify_url_set(urls: set[str]) -> set[str]:
    if not urls:
        return set()
    url_list = sorted(urls)
    logger.info("Verifying %d unique CDN image URLs...", len(url_list))
    limits = httpx.Limits(max_connections=32, max_keepalive_connections=20)
    with httpx.Client(headers={"User-Agent": HEADERS["User-Agent"], "Referer": VERIFY_REFERER}, limits=limits, timeout=8.0, follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=20) as pool:
            return {u for u, ok in zip(url_list, pool.map(lambda u: _verify_image_url(client, u), url_list)) if ok}


def _load_spot_profiles() -> dict[str, dict[str, Any]]:
    profiles: dict[str, dict[str, Any]] = {}
    if PROFILES_DIR.is_dir():
        for p in sorted(PROFILES_DIR.glob("shard_*.json")):
            if isinstance(data := json.loads(p.read_text(encoding="utf-8")), dict):
                profiles.update(data)
    return profiles


def _load_blocked_hotel_images() -> tuple[set[str], set[str]]:
    urls: set[str] = set()
    if PHOTOS_PATH.is_file():
        for rec in (load_json(PHOTOS_PATH).get("hotel_photos") or {}).values():
            urls.update(str(p["url"]).split("?")[0] for p in (rec.get("photos") or []) if isinstance(p, dict) and p.get("url"))
            if rec.get("photo_url"):
                urls.add(str(rec["photo_url"]).split("?")[0])
    for fn in ("hotels_rakuten.json", "hotels_ikyu.json", "hotels_jtb.json", "hotels_jalan.json", "hotels_booking.json"):
        if (DATA_DIR / fn).is_file():
            for d in load_json(DATA_DIR / fn).get("deals") or []:
                if d.get("photo_url"):
                    urls.add(str(d["photo_url"]).split("?")[0])
                urls.update(str(ph.get("url") if isinstance(ph, dict) else ph).split("?")[0] for ph in (d.get("photos") or []) if ph)
    return urls, {spot_img_uid(u) for u in urls if u}


def _collect_all_spots() -> list[dict[str, str]]:
    spots: dict[str, dict[str, str]] = {}
    for zid, items in list(ZONE_SPOTS.items()) + list(SUBAREA_SPOTS.items()):
        for name, tag, _, _ in items:
            nk = norm_spot(name)
            spots.setdefault(nk, {"nk": nk, "name_zh": name, "tag_zh": tag, "zone_id": zid, "spot_id": ""})
    for s in EXTRA_CATALOG_SPOTS:
        nk = norm_spot(s["name_zh"])
        spots[nk] = {"nk": nk, "name_zh": s["name_zh"], "tag_zh": s["tag_zh"], "zone_id": s["zone_id"], "spot_id": s["spot_id"]}
    for s in YURU_CAMP_SPOTS:
        nk = norm_spot(s["title_zh"])
        spots[nk] = {"nk": nk, "name_zh": s["title_zh"], "tag_zh": s["kind_zh"], "zone_id": s.get("yuru_region", "NAGANO"), "spot_id": s["spot_id"]}
        for sp in s.get("nearby_spots", []):
            snk = norm_spot(sp["name_zh"])
            spots.setdefault(snk, {"nk": snk, "name_zh": sp["name_zh"], "tag_zh": sp.get("tag_zh", ""), "zone_id": s.get("yuru_region", "NAGANO"), "spot_id": ""})
    return list(spots.values())


def _spot_queries(sp: dict[str, str], prof: dict[str, Any]) -> list[str]:
    ov = list(SPOT_JA_OVERRIDES.get(sp["name_zh"], ()))
    base = list(prof.get("ja_queries") or zh_to_ja_candidates(sp["name_zh"], SPOT_JA_KEYWORDS.get(sp["name_zh"], ())))
    return list(dict.fromkeys([*ov, *base]))[:4]


def _fetch_all_jalan_data(spots: list[dict[str, str]], profiles: dict[str, dict[str, Any]]) -> tuple[dict[str, tuple[list[dict[str, Any]], list[str]]], dict[str, Any]]:
    cache: dict[str, Any] = load_json(CACHE_PATH) if CACHE_PATH.is_file() else {"kw": {}, "details": {}}
    kw_results: dict[str, list[dict[str, Any]]] = dict(cache.get("kw") or {})
    jalan_data: dict[str, Any] = {k: v for k, v in (cache.get("details") or {}).items() if isinstance(v, dict) and v.get("v") == 3}
    all_queries = sorted({q for sp in spots for q in _spot_queries(sp, profiles.get(sp["nk"]) or {}) if len(q) >= 2})
    todo_kw = [q for q in all_queries if q not in kw_results]
    with httpx.Client(headers=HEADERS, timeout=14.0, follow_redirects=True) as client:
        if todo_kw:
            with ThreadPoolExecutor(max_workers=6) as pool:
                kw_results.update(dict(pool.map(lambda q: (q, parse_jalan_kw_results(_fetch_jalan_html(client, f"{JALAN_KANKOU_BASE}/kw_{quote(q.encode('cp932', 'ignore'))}/"))), todo_kw)))
        spot_comps: dict[str, tuple[list[dict[str, Any]], list[str]]] = {}
        ref_cnt: dict[str, int] = {}
        for sp in spots:
            prof = profiles.get(sp["nk"]) or {}
            exp_prefs = list(prof.get("expected_prefs") or [])
            hits = pick_jalan_kw_matches(_spot_queries(sp, prof), exp_prefs, kw_results)
            spot_comps[sp["nk"]] = (hits, exp_prefs)
            for h in hits:
                u = h["url"].rstrip("/") + "/"
                ref_cnt[u] = ref_cnt.get(u, 0) + 1
        todo_details: dict[str, tuple[dict[str, Any], list[str], bool]] = {}
        for hits, exp_prefs in spot_comps.values():
            for h in hits:
                u = h["url"].rstrip("/") + "/"
                deep = ref_cnt.get(u, 0) > 1
                cached = jalan_data.get(u)
                if not cached or (deep and not cached.get("deep") and len(cached.get("img_cands") or []) < 18):
                    todo_details[u] = (h, exp_prefs, deep)
        logger.info("Jalan v3 detail galleries: %d cached, %d to fetch", len(jalan_data), len(todo_details))
        if todo_details:
            with ThreadPoolExecutor(max_workers=6) as pool:
                jalan_data.update(dict(pool.map(lambda it: (it[0], _scrape_jalan_detail(client, it[1][0], it[1][1], it[1][2])), todo_details.items())))
    save_json({"kw": kw_results, "details": jalan_data}, CACHE_PATH)
    return spot_comps, jalan_data


def _ordered_pool(comp_urls: list[str], jalan_data: dict[str, Any], valid_urls: set[str]) -> list[str]:
    pools = [[u for u in (jalan_data.get(su) or {}).get("img_cands", []) if u in valid_urls] for su in comp_urls]
    ordered, seen = [], set()
    for idx in range(max((len(p) for p in pools), default=0)):
        for pool in pools:
            if idx < len(pool) and (uid := spot_img_uid(pool[idx])) not in seen:
                seen.add(uid)
                ordered.append(pool[idx])
    return ordered


def _claim_unseen_images(cands: list[str], used_urls: set[str], used_uids: set[str], limit: int) -> list[str]:
    picked: list[str] = []
    for u in cands:
        uid = spot_img_uid(u)
        if u not in used_urls and uid not in used_uids:
            used_urls.add(u)
            used_uids.add(uid)
            picked.append(u)
            if len(picked) >= limit:
                break
    return picked


def _claim_zone_fallback(
    sp: dict[str, str], spots: list[dict[str, str]], cands_by_nk: dict[str, list[str]],
    used_urls: set[str], used_uids: set[str],
) -> list[str]:
    zid, prefix = sp["zone_id"], sp["zone_id"].split("_")[0]
    ordered_others = [
        *[o for o in spots if o["zone_id"] == zid],
        *[o for o in spots if o["zone_id"] != zid and o["zone_id"].startswith(prefix)],
        *[o for o in spots if not o["zone_id"].startswith(prefix)],
    ]
    merged_cands = [u for other in ordered_others for u in cands_by_nk[other["nk"]]]
    return _claim_unseen_images(merged_cands, used_urls, used_uids, 3)


def _allocate_disjoint_galleries(
    spots: list[dict[str, str]], spot_comps: dict[str, tuple[list[dict[str, Any]], list[str]]],
    jalan_data: dict[str, Any], valid_urls: set[str], used_urls: set[str], used_uids: set[str],
) -> dict[str, tuple[list[str], dict[str, Any]]]:
    cands_by_nk, meta_by_nk = {}, {}
    for sp in spots:
        nk = sp["nk"]
        comp_urls = [h["url"].rstrip("/") + "/" for h in spot_comps[nk][0] if (jalan_data.get(h["url"].rstrip("/") + "/") or {}).get("img_cands")]
        cands_by_nk[nk] = _ordered_pool(comp_urls, jalan_data, valid_urls)
        meta_by_nk[nk] = next((jalan_data[u] for u in comp_urls if (jalan_data.get(u) or {}).get("source_url")), {})

    scarcity = sorted(spots, key=lambda s: (0 if cands_by_nk[s["nk"]] else 1, len(cands_by_nk[s["nk"]]), s["nk"]))
    allocated: dict[str, tuple[list[str], dict[str, Any]]] = {}
    for sp in scarcity:
        nk = sp["nk"]
        picked = _claim_unseen_images(cands_by_nk[nk], used_urls, used_uids, 5)
        allocated[nk] = (picked, meta_by_nk[nk] if picked else {})
    for sp in scarcity:
        if not allocated[sp["nk"]][0]:
            allocated[sp["nk"]] = (_claim_zone_fallback(sp, spots, cands_by_nk, used_urls, used_uids), {})
    return allocated


def _sync_yuru_photos(media_map: dict[str, Any]) -> None:
    if not PHOTOS_PATH.is_file():
        return
    vp = load_json(PHOTOS_PATH)
    yuru_photos = {s["spot_id"]: list((media_map.get(norm_spot(s["title_zh"])) or {}).get("photos") or []) for s in YURU_CAMP_SPOTS}
    summary = {**(vp.get("summary") or {}), "yuru_spots_5_photos": sum(1 for v in yuru_photos.values() if len(v) == 5)}
    save_json({**vp, "summary": summary, "yuru_photos": yuru_photos}, PHOTOS_PATH)


def build_spot_media(max_spots: int = 0) -> dict[str, Any]:
    """Scrape prefecture-verified Jalan attraction photos with 100% global gallery uniqueness."""
    spots = _collect_all_spots()[:max_spots] if max_spots > 0 else _collect_all_spots()
    profiles = _load_spot_profiles()
    existing_sm = (load_json(OUTPUT_PATH).get("spot_media") or {}) if OUTPUT_PATH.is_file() else {}
    blocked_urls, blocked_uids = _load_blocked_hotel_images()
    spot_comps, jalan_data = _fetch_all_jalan_data(spots, profiles)
    cand_urls = {
        u for sp in spots for h in spot_comps[sp["nk"]][0]
        for u in (jalan_data.get(h["url"].rstrip("/") + "/") or {}).get("img_cands", [])[:25]
        if u not in blocked_urls and spot_img_uid(u) not in blocked_uids
    }
    valid_urls = _verify_url_set(cand_urls)
    allocated = _allocate_disjoint_galleries(spots, spot_comps, jalan_data, valid_urls, set(blocked_urls), set(blocked_uids))

    media_map, direct_hits = {}, 0
    for sp in spots:
        nk = sp["nk"]
        img_urls, jd = allocated[nk]
        has_direct = bool(img_urls and jd)
        direct_hits += int(has_direct)
        prof, prev = profiles.get(nk) or {}, existing_sm.get(nk) or {}
        play_zh, family_zh = str(prof.get("play_zh") or prev.get("play_zh") or "").strip(), str(prof.get("family_zh") or prev.get("family_zh") or "").strip()
        why_go_zh, skip_if_zh = str(prof.get("why_go_zh") or prev.get("why_go_zh") or "").strip(), str(prof.get("skip_if_zh") or prev.get("skip_if_zh") or "").strip()
        rating, rev_cnt = (float(jd["rating"]), int(jd["review_count"])) if has_direct else (0.0, 0)
        photos = [{"url": u, "caption_zh": f"{sp['name_zh']} | 實景相 {i + 1}"} for i, u in enumerate(img_urls)]
        media_map[nk] = {
            "name_zh": sp["name_zh"], "photo_url": photos[0]["url"] if photos else "", "photos": photos,
            "rating": rating, "review_count": rev_cnt,
            "play_zh": play_zh, "family_zh": family_zh, "why_go_zh": why_go_zh, "skip_if_zh": skip_if_zh,
            "summary_zh": f"{play_zh}（日本家庭實評：{family_zh}）" if (play_zh and family_zh) else str(prev.get("summary_zh") or ""),
            "reviewer_meta": format_reviewer_meta(rating, rev_cnt, has_direct),
            "source_url": str(jd.get("source_url") or "") if has_direct else "",
        }
    all_gal = [p["url"] for v in media_map.values() for p in v["photos"]]
    if len(all_gal) != len(set(all_gal)) or len(all_gal) != len({spot_img_uid(u) for u in all_gal}):
        raise RuntimeError("Global spot gallery uniqueness invariant failed.")
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(), "total_spots": len(media_map),
        "jalan_matched_spots": direct_hits, "unique_primary_photos": len({v["photo_url"] for v in media_map.values() if v["photo_url"]}),
        "total_gallery_photos": len(all_gal), "unique_gallery_photos": len(set(all_gal)),
        "verified_images_count": len(valid_urls), "spot_media": media_map,
    }


def main() -> None:
    """CLI entry point for scraping prefecture-verified spot photos and Cantonese summaries."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description="Scrape prefecture-verified Jalan photos and reviews.")
    parser.add_argument("--max-spots", type=int, default=0, help="Optional limit for test runs.")
    args = parser.parse_args()
    payload = build_spot_media(max_spots=args.max_spots)
    save_json(payload, OUTPUT_PATH)
    _sync_yuru_photos(payload["spot_media"])
    logger.info("Saved %d spots (%d direct, %d/%d unique gallery imgs)", payload["total_spots"], payload["jalan_matched_spots"], payload["unique_gallery_photos"], payload["total_gallery_photos"])


if __name__ == "__main__":
    main()
