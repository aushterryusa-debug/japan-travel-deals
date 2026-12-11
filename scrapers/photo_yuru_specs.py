"""Curated fallback ryokan IDs, OTA image regexes, and HTML gallery parsers for hotel photos."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from html import unescape
import logging
import os
import re
from typing import Any
import unicodedata
import httpx

logger = logging.getLogger(__name__)
VERIFY_REFERER = os.environ.get("PHOTO_VERIFY_REFERER", "https://japan-family-deals-hk.web.app/")
VERIFY_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

RAKUTEN_IMG_RE = re.compile(r'https://trvimg\.r10s\.jp/share/[^"\'\s<>\\]+?\.(?:jpg|jpeg|webp)(?:\?[^"\'\s<>\\]*)?', re.I)
JTB_IMG_RE = re.compile(r'(?:https?:)?//dom\.jtb\.co\.jp/yado/photo2/[^"\'\s<>\\]+?\.jpg', re.I)
IKYU_IMG_RE = re.compile(r'https://www\.img-ikyu\.com/contents/[^"\'\s<>\\]+?\.(?:jpg|jpeg|webp)', re.I)
JALAN_HTL_IMG_RE = re.compile(r'(?:https?:)?//cdn\.jalan\.jp/jalan/images/pict(?:3L|2L|L|M)/Y\d/Y\d+/Y\d+\.(?:jpg|jpeg)', re.I)
BSTATIC_IMG_RE = re.compile(r'https://cf\.bstatic\.com/xdata/images/hotel/[^"\'\s<>\\]+?\.(?:jpg|jpeg|webp)(?:\?[^"\'\s<>\\]*)?', re.I)
IMG_TAG_RE = re.compile(r'<img\b[^>]+>', re.I)
ATTR_SRC_RE = re.compile(r'(?:data-src|src)=["\']([^"\']+)["\']', re.I)
ATTR_ALT_RE = re.compile(r'alt=["\']([^"\']*)["\']', re.I)

HOTEL_SOURCE_FILES: tuple[str, ...] = (
    "hotels_rakuten.json",
    "hotels_ikyu.json",
    "hotels_jtb.json",
    "hotels_jalan.json",
    "hotels_booking.json",
)

BAD_URL_PARTS = ("logo", "icon", "banner", "sprite", "spacer", "null.", "noimage", "/common/", "/themes/")
BAD_CAP_PARTS = ("地図", "マップ", "案内", "ロゴ", "logo", "qr", "受賞", "100選", "総選挙", "記念", "キャンペーン", "クーポン", "駐車場", "ペット")
ONSEN_PREF_TERMS = ("露天", "風呂", "温泉", "大浴場", "貸切", "内湯", "展望", "富士", "湖", "海", "外観", "景")
ROOM_PREF_TERMS = ("和洋室", "和室", "客室", "スイート", "ツイン", "ファミリー", "ヴィラ")

ZONE_FALLBACK_RYOKANS: dict[str, tuple[tuple[str, str], ...]] = {
    "NGN_KOMAGANE": (("69254", "早太郎溫泉 駒ヶ根高原リゾートリンクス"), ("13447", "早太郎溫泉 山野草の宿 二人静")),
    "NGN_SUWA": (("2879", "上諏訪溫泉 浜の湯"), ("7071", "上諏訪溫泉 ぬのはん")),
    "TYO_SHUZENJI": (("1645", "修善寺溫泉 桂川"), ("27983", "修善寺溫泉 宙 SORA 渡月荘金龍")),
    "TYO_ITO_IZUKOGEN": (("70720", "伊豆一碧湖 アンダの森"), ("5509", "伊東ホテルジュラク")),
    "TYO_SHIMODA": (("4615", "下田東急ホテル"), ("56802", "下田プリンスホテル")),
    "TYO_NISHIIZU": (("8648", "堂ヶ島ニュー銀水"), ("8784", "堂ヶ島溫泉ホテル")),
    "TYO_ISAWA_SHIMOBE": (("40916", "下部ホテル"), ("19894", "石和溫泉 華やぎの章 慶山")),
    "NGO_HAMANAKO": (("3112", "ウェルシーズン浜名湖"), ("7824", "グランドメルキュール浜名湖")),
}


def clean_photo_text(raw: str) -> str:
    """Normalize caption text and replace em dashes."""
    return " ".join(unicodedata.normalize("NFKC", unescape(raw or "")).split()).replace("\u2014", "-")


def norm_img_url(raw: Any) -> str:
    """Strip query params and fragments from a photo URL."""
    return str(raw or "").split("#")[0].split("?")[0].strip()


def img_uid(raw: Any) -> str:
    """Extract lowercase filename or normalized URL key for global deduplication."""
    clean = norm_img_url(raw)
    return (clean.rsplit("/", 1)[-1] or clean).lower()


def _norm_name(raw: str) -> str:
    txt = re.sub(r"<[^>]+>|【[^】]*】|（[^）]*）|\([^)]*\)", "", unicodedata.normalize("NFKC", raw or "").lower())
    return re.sub(r"[\s\W_]+", "", txt)


def hotel_name_matches(target: str, title: str) -> bool:
    """Verify strict property name + branch-token agreement on fallback lookups."""
    a, b = _norm_name(target), _norm_name(title)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    tokens = [t for t in re.split(r"[\s　・/]+", unicodedata.normalize("NFKC", target)) if len(t) >= 3]
    if not tokens or _norm_name(tokens[-1]) not in b:
        return False
    return sum(1 for t in tokens if _norm_name(t) in b) >= max(2 if len(tokens) >= 2 else 1, (len(tokens) + 1) // 2)


def _photo_priority(caption: str, is_onsen: bool) -> tuple[int, int]:
    cap = clean_photo_text(caption)
    if any(b in cap.lower() for b in BAD_CAP_PARTS) or re.search(r"\.(?:jpg|jpeg|png|webp)$", cap, re.I):
        return (9, 0)
    if is_onsen and any(k in cap for k in ONSEN_PREF_TERMS):
        return (0, -len(cap))
    if any(k in cap for k in ROOM_PREF_TERMS):
        return (1, -len(cap))
    return (2, -len(cap)) if cap else (3, 0)


def extract_alts(html: str) -> dict[str, str]:
    """Map lowercase image filename to cleaned alt attribute text."""
    alts: dict[str, str] = {}
    for tag in IMG_TAG_RE.findall(html):
        sm, am = ATTR_SRC_RE.search(tag), ATTR_ALT_RE.search(tag)
        alt = clean_photo_text(am.group(1)) if (sm and am) else ""
        fname = img_uid(sm.group(1)) if sm else ""
        if alt and fname:
            alts.setdefault(fname, alt)
    return alts


def dedupe_pick(candidates: list[tuple[int, str, str]], hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    """Deduplicate candidate photos by filename and prioritize bath/room views."""
    by_fname: dict[str, tuple[int, str, str]] = {}
    for tier, url, cap in candidates:
        if any(bad in url.lower() for bad in BAD_URL_PARTS) or "wikimedia.org" in url.lower():
            continue
        fname = img_uid(url)
        if not fname:
            continue
        prev = by_fname.get(fname)
        if prev is None or tier < prev[0] or (tier == prev[0] and len(cap) > len(prev[2])):
            by_fname[fname] = (tier, url, cap)
    items = sorted(by_fname.values(), key=lambda it: (_photo_priority(it[2], is_onsen), it[0]))
    default_desc = "溫泉與設施實景" if is_onsen else "客房與設施實景"
    return [
        {
            "url": url,
            "caption_zh": f"{hotel_name} | {('' if re.search(r'\.(?:jpg|jpeg|png|webp)$', cap, re.I) else cap[:42]) or default_desc}",
        }
        for _, url, cap in items
    ]


def parse_rakuten_html(html: str, hno: str, hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    """Extract property-specific /<hno>/ gallery images from Rakuten Travel HTML."""
    alts, marker, cands = extract_alts(html), f"/{hno}/", []
    for url in RAKUTEN_IMG_RE.findall(html):
        if marker in url:
            low = url.lower()
            tier = 4 if ("/small/" in low or "/thumb/" in low) else (0 if "/origin/" in low else (1 if "/large/" in low else 2))
            cands.append((tier, url, alts.get(img_uid(url), "")))
    return dedupe_pick(cands, hotel_name, is_onsen)


def extract_ikyu_html(html: str, acc_id: str, hotel_name: str, is_onsen: bool) -> list[dict[str, str]]:
    """Extract property-specific /<acc_id>/ gallery images from Ikyu HTML."""
    alts, marker, cands = extract_alts(html), f"/{acc_id}/", []
    for url in IKYU_IMG_RE.findall(html):
        if marker in url:
            low = url.lower()
            cands.append((0 if "/org/" in low else (1 if "/img/" in low else 2), url, alts.get(img_uid(url), "")))
    return dedupe_pick(cands, hotel_name, is_onsen)


def pick_round_robin(pools: list[list[dict[str, str]]], area_label: str, limit: int) -> list[dict[str, str]]:
    """Select up to limit distinct images round-robin across zone pools for map pins."""
    picked, used_urls = [], set()
    for _ in range(16):
        progressed = False
        for pool in pools:
            cand = next((it for it in pool if it["url"] not in used_urls), None)
            if cand:
                used_urls.add(cand["url"])
                cap = cand["caption_zh"] if area_label in cand["caption_zh"] else f"{cand['caption_zh']} ({area_label})"
                picked.append({"url": cand["url"], "caption_zh": cap})
                progressed = True
                if len(picked) >= limit:
                    return picked
        if not progressed:
            break
    return picked


def verify_one_image_url(client: httpx.Client, url: str) -> bool:
    """Verify HTTP 200/206 image/* response with >= 3000 bytes and zero Wikimedia domains."""
    if not url.startswith("http") or "wikimedia.org" in url.lower():
        return False
    try:
        resp = client.head(url, timeout=10.0)
        ctype, clen = (resp.headers.get("content-type") or "").lower(), int(resp.headers.get("content-length") or 0)
        if resp.status_code == 200 and ctype.startswith("image/") and clen >= 3000:
            return True
        resp = client.get(url, headers={"Range": "bytes=0-8191"}, timeout=12.0)
        ctype, crange = (resp.headers.get("content-type") or "").lower(), str(resp.headers.get("content-range") or "")
        total = int(crange.rsplit("/", 1)[-1]) if ("/" in crange and crange.rsplit("/", 1)[-1].isdigit()) else len(resp.content)
        return resp.status_code in (200, 206) and ctype.startswith("image/") and total >= 3000
    except httpx.HTTPError:
        return False


def verify_all_image_urls(urls: set[str]) -> set[str]:
    """Verify a set of photo URLs concurrently using pooled HTTP connections."""
    if not urls:
        return set()
    url_list = sorted(urls)
    limits = httpx.Limits(max_connections=32, max_keepalive_connections=20)
    with httpx.Client(headers={"User-Agent": VERIFY_UA, "Referer": VERIFY_REFERER}, limits=limits, timeout=12.0, follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=16) as pool:
            valid = {u for u, ok in zip(url_list, pool.map(lambda u: verify_one_image_url(client, u), url_list)) if ok}
    logger.info("Verified %d / %d unique hotel/zone photo URLs", len(valid), len(url_list))
    return valid


def clean_seeded_hotel_photos(h: dict[str, Any], zone_urls: set[str]) -> list[dict[str, str]]:
    """Filter embedded hotel photos so only property-authentic non-zone URLs remain."""
    src, full_u, hname = str(h.get("primary_source") or ""), str(h.get("booking_url") or ""), str(h.get("hotel_name") or "")
    raw = list(h.get("photo_candidates") or h.get("photos") or [])
    if not raw and h.get("photo_url"):
        raw = [{"url": str(h["photo_url"]), "caption_zh": hname}]
    out: list[dict[str, str]] = []
    rak_m = re.search(r"(?:/HOTEL/|/plan/|[?&]f_no=)(\d+)", full_u)
    yad_m = str(h.get("yad_no") or "") or (m.group(1) if (m := re.search(r"jalan\.net/yad(\d+)", full_u)) else "")
    for p in raw:
        u = str(p.get("url") if isinstance(p, dict) else p or "").strip()
        nu = norm_img_url(u)
        if not nu.startswith("http") or nu in zone_urls:
            continue
        if src == "Rakuten Travel JP" and rak_m and f"/{rak_m.group(1)}/" not in nu:
            continue
        if src == "Ikyu.com" and "trvimg.r10s.jp" in nu:
            continue
        if src == "Jalan.net" and yad_m and f"/y{yad_m}/" not in nu.lower() and "/jalan/img/" in nu:
            continue
        cap = str(p.get("caption_zh") or f"{hname} | 客房與設施實景").strip() if isinstance(p, dict) else f"{hname} | 客房與設施實景"
        out.append({"url": u, "caption_zh": cap})
    return out
