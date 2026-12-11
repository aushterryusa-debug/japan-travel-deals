"""Resolve sub-district and onsen-zone nearby attractions for hotels and map nodes."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import unicodedata
from typing import Any
from urllib.parse import quote_plus

from analysis.hotel_deduper import normalized_display_name
from analysis.nearby_data import SUBAREA_SPOTS, ZONE_SPOTS
from analysis.transit_planner import YURU_CAMP_SPOTS, resolve_hotel_transit

__all__ = [
    "annotate_hotels_with_nearby",
    "compact_spot_media",
    "enrich_hotels_with_photos",
    "enrich_map_regions",
    "enrich_yuru_spots",
    "load_verified_photos",
    "load_verified_spot_media",
    "norm_spot",
    "resolve_nearby_spots",
    "zone_nearby_spots",
]

_NORM_SPOT_RE = re.compile(r"[\s\u3000・·.,()（）/／\-‐‑–!！?？:：]+")

MAPS_SEARCH_BASE = os.environ.get("GOOGLE_MAPS_SEARCH_URL", "https://www.google.com/maps/search/")

HOTEL_SUBAREA_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("桃源台", "箱根"), "TYO_HAKONE"),
    (("山中湖",), "TYO_YAMANAKAKO"),
    (("須磨シーワールド",), "KOBE_WATERFRONT"),
    (("神戸みなと", "ハーバーランド", "神戸三宮", "ベイシェラトン"), "KOBE_WATERFRONT"),
    (("ネスタリゾート", "三木"), "OSA_NESTA"),
    (("舞鶴",), "KYO_MAIZURU"),
    (("夕日ヶ浦", "網野", "琴引"), "KYO_KYOTANGO"),
    (("南知多",), "NGO_MINAMICHITA"),
    (("伊良湖",), "NGO_IRAGO"),
    (("奥伊勢",), "NGO_OKUISE"),
    (("牧戸", "荘水館"), "NGO_SHOKAWA"),
    (("別府湾", "速見", "日出"), "FUK_HARMONY"),
    (("大牟田",), "FUK_OMUTA"),
    (("ウポポイ", "白老"), "SAP_SHIRAOI"),
    (("豊浦",), "SAP_TOYA"),
    (("奥飛騨", "平湯", "新穂高", "福地", "焼岳"), "NGO_OKUHIDA"),
    (("金沢", "金澤"), "NGO_KANAZAWA"),
    (("和倉", "能登", "加賀", "山中", "山代", "片山津", "粟津"), "NGO_KAGA_WAKURA"),
    (("福井", "丸岡", "東尋坊", "三国", "永平寺", "越前", "恐竜"), "NGO_FUKUI"),
    (("富山", "宇奈月", "黒部", "雨晴", "高岡", "五箇山"), "NGO_TOYAMA"),
    (("長島", "なばな", "鈴鹿", "桑名"), "NGO_NAGASHIMA_MIE"),
    (("レゴランド", "金城ふ頭"), "NGO_MEIEKI"),
    (("名古屋港", "熱田", "金山", "東山"), "NGO_PORT_HIGASHIYAMA"),
    (("あわら", "芦原"), "NGN_AWARA"),
    (("伊勢志摩",), "NGO_ISESHIMA"),
    (("茶臼山",), "NGN_CHAUSUYAMA"),
    (("木曽", "きそ"), "NGN_KISO"),
    (("穂高", "安曇野"), "NGN_AZUMINO"),
    (("大町", "立山プリンス"), "NGN_OMACHI"),
    (("白馬",), "NGN_HAKUBA"),
    (("黒姫", "飯綱"), "NGN_KUROHIME"),
    (("戸倉", "田沢", "上田"), "NGN_UEDA"),
    (("北軽井沢",), "NGN_KITAKARU"),
    (("浜比嘉", "伊計", "うるま"), "OKA_REMOTE"),
    (("国頭", "Villa Speciale", "ユミハ"), "OKA_KUNIGAMI"),
    (("リバーサイド嵐山",), "KYO_ARASHIYAMA"),
    (("海ノ中道", "ルイガンズ", "358", "アイランドアイ"), "FUK_UMINO"),
)

CITY_SUBAREA_RULES: dict[str, tuple[tuple[tuple[str, ...], str], ...]] = {
    "Tokyo": (
        (("浅草", "田原町", "南千住", "三ノ輪", "ほていや"), "TYO_ASAKUSA"),
        (("上野", "御徒町", "日暮里"), "TYO_UENO"),
        (("錦糸町", "亀戸", "東陽町", "新小岩", "門前仲町", "桜スカイ", "イースト21"), "TYO_KINSHICHO"),
        (("有明", "お台場", "豊洲", "晴海"), "TYO_ODAIBA"),
        (("新宿", "飯田橋"), "TYO_SHINJUKU"),
        (("大崎", "品川"), "TYO_SHINAGAWA"),
    ),
    "Osaka": (
        (("ユニバーサル", "安治川口", "大阪ベイ", "弁天町", "南港", "さきしま"), "OSA_BAY"),
        (("なんば", "難波", "恵美須町", "新世界", "堺筋", "本町", "桃谷", "四天王寺", "真法院"), "OSA_NAMBA"),
        (("新大阪", "十三", "梅田", "肥後橋", "大阪空港", "谷町"), "OSA_UMEDA"),
    ),
    "Kyoto": (
        (("清水五条", "烏丸", "河原町", "丸太町", "大宮"), "KYO_GION"),
        (("京都駅", "九条", "十条", "八条", "梅小路", "七条", "京都南"), "KYO_STATION"),
    ),
    "Nagoya": (
        (("名古屋駅", "太閤通", "ささしま", "名駅", "レゴランド"), "NGO_MEIEKI"),
        (("名古屋港", "熱田", "金山", "東別院", "東山"), "NGO_PORT_HIGASHIYAMA"),
        (("久屋大通", "栄", "伏見", "納屋橋", "鶴舞", "錦"), "NGO_SAKAE"),
    ),
    "Nagano": (
        (("長野駅", "松代", "善光寺"), "NGN_NAGANO"),
        (("松本",), "NGN_MATSUMOTO_CITY"),
    ),
    "Fukuoka": (
        (("天神", "レジデンシャルスイート"), "FUK_TENJIN"),
        (("博多", "祇園", "福岡空港", "南福岡", "大野城", "太宰府"), "FUK_HAKATA"),
    ),
    "Sapporo": (
        (("新札幌", "新さっぽろ", "ガトーキングダム", "北区"), "SAP_SHINSAP"),
        (("すすきの", "中島公園", "東本願寺", "ランドーホテル札幌"), "SAP_SUSUKINO"),
        (("大通", "札幌駅"), "SAP_STATION"),
    ),
    "Okinawa (Naha)": (
        (("おもろまち", "新都心"), "OKA_SHURI"),
        (("国際通り", "牧志", "旭橋", "県庁前", "美栄橋", "那覇", "波の上", "奥武山"), "OKA_NAHA"),
    ),
}

CITY_DEFAULT_SUBAREA: dict[str, str] = {
    "Tokyo": "TYO_ASAKUSA",
    "Osaka": "OSA_NAMBA",
    "Kyoto": "KYO_STATION",
    "Nagoya": "NGO_MEIEKI",
    "Nagano": "NGN_MATSUMOTO_CITY",
    "Fukuoka": "FUK_HAKATA",
    "Sapporo": "SAP_STATION",
    "Okinawa (Naha)": "OKA_NAHA",
}

CITY_ZONE_FALLBACK: dict[str, str] = {
    "TYO_CITY": "TYO_ASAKUSA",
    "OSA_CITY": "OSA_NAMBA",
    "KYO_CITY": "KYO_STATION",
    "NGO_CITY": "NGO_MEIEKI",
    "NGN_CITY": "NGN_MATSUMOTO_CITY",
    "FUK_CITY": "FUK_HAKATA",
    "SAP_CITY": "SAP_STATION",
    "OKA_CITY": "OKA_NAHA",
}


def _nfkc(raw: Any) -> str:
    return unicodedata.normalize("NFKC", str(raw or "")).strip()


def norm_spot(raw: Any) -> str:
    """Normalize spot name matching frontend JS normSpot()."""
    return _NORM_SPOT_RE.sub("", unicodedata.normalize("NFKC", str(raw or ""))).lower()


def _format_spots(raw_spots: tuple[tuple[str, str, str, str], ...]) -> list[dict[str, str]]:
    return [
        {
            "name_zh": name,
            "tag_zh": tag,
            "access_zh": access,
            "maps_url": f"{MAPS_SEARCH_BASE}?api=1&query={quote_plus(query)}",
        }
        for name, tag, access, query in raw_spots
    ]


def zone_nearby_spots(zone_id: str) -> list[dict[str, str]]:
    """Return 3 verified nearby attractions for an onsen or city zone ID."""
    if zone_id in ZONE_SPOTS:
        return _format_spots(ZONE_SPOTS[zone_id])
    mapped = CITY_ZONE_FALLBACK.get(zone_id, "TYO_ASAKUSA")
    return _format_spots(SUBAREA_SPOTS.get(mapped) or ZONE_SPOTS.get(mapped) or ZONE_SPOTS["TYO_HAKONE"])


def resolve_nearby_spots(hotel: dict[str, Any]) -> list[dict[str, str]]:
    """Return 3 sub-district-specific nearby attractions for any hotel record."""
    city = str(hotel.get("city") or "")
    stay_type = str(hotel.get("stay_type") or "city")
    joined = f"{_nfkc(hotel.get('scenic_area'))} {_nfkc(hotel.get('hotel_name'))} {_nfkc(hotel.get('area'))}"

    for kws, key in HOTEL_SUBAREA_RULES:
        if any(k in joined for k in kws):
            raw = ZONE_SPOTS.get(key) or SUBAREA_SPOTS.get(key)
            if raw:
                return _format_spots(raw)

    if stay_type != "onsen_scenic":
        for kws, key in CITY_SUBAREA_RULES.get(city, ()):
            if any(k in joined for k in kws):
                return _format_spots(SUBAREA_SPOTS[key])
        default_key = CITY_DEFAULT_SUBAREA.get(city, "TYO_ASAKUSA")
        return _format_spots(SUBAREA_SPOTS[default_key])

    transit = hotel.get("transit") or resolve_hotel_transit(hotel)
    zone_id = str(transit.get("zone_id") or "")
    if zone_id:
        return zone_nearby_spots(zone_id)
    default_key = CITY_DEFAULT_SUBAREA.get(city, "TYO_ASAKUSA")
    return _format_spots(SUBAREA_SPOTS[default_key])


def annotate_hotels_with_nearby(hotels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach 3 verified nearby_spots entries to every hotel record."""
    return [{**h, "nearby_spots": resolve_nearby_spots(h)} for h in hotels]


_RAK_ID_RE = re.compile(r"(?:/HOTEL/|/plan/|[?&]f_no=)(\d+)")
_JTB_ID_RE = re.compile(r"/htl/([A-Za-z0-9]+)/")
_IKYU_ID_RE = re.compile(r"ikyu\.com/0*(\d+)/")
_JALAN_ID_RE = re.compile(r"jalan\.net/yad(\d+)")


def _norm_img_url(url: Any) -> str:
    return str(url or "").split("#")[0].split("?")[0].strip()


def _img_uid(url: Any) -> str:
    clean = _norm_img_url(url)
    return (clean.rsplit("/", 1)[-1] or clean).lower()


def _canon_hotel_group(hotel: dict[str, Any]) -> str:
    dname = normalized_display_name(hotel.get("hotel_name"))
    return dname if len(dname) >= 5 else f"{hotel.get('city', '')}:{dname}"


def _ota_prop_id(src: str, url: str, yad_no: str = "", ckey: str = "") -> str:
    if yad_no:
        return f"JALAN:{yad_no}"
    if m := _JALAN_ID_RE.search(url):
        return f"JALAN:{m.group(1)}"
    if m := _RAK_ID_RE.search(url):
        return f"RAK:{m.group(1)}"
    if m := _JTB_ID_RE.search(url):
        return f"JTB:{m.group(1).upper()}"
    if m := _IKYU_ID_RE.search(url):
        return f"IKYU:{m.group(1)}"
    if "searchresults" in url:
        return f"{src}:{ckey}" if ckey else ""
    return f"{src}:{url.split('?')[0]}" if url else ""


def _hotel_lookup_key(src: str, full_u: str, ckey: str) -> str:
    base_u = full_u.split("?")[0]
    return f"{src}|{base_u}#{ckey}" if "searchresults" in base_u else f"{src}|{base_u}"


def _own_url_matches_prop(url: str, prop_id: str, zone_urls: set[str]) -> bool:
    clean = _norm_img_url(url)
    if not clean.startswith("http") or clean in zone_urls:
        return False
    if prop_id.startswith("RAK:") and "trvimg.r10s.jp" in clean:
        return f"/{prop_id.split(':', 1)[1]}/" in clean
    if prop_id.startswith("IKYU:") and "trvimg.r10s.jp" in clean:
        return False
    return True


def load_verified_photos(data_dir: Path) -> dict[str, Any]:
    """Load data/verified_photos.json and sync Yuru/spot image registries when present."""
    path = data_dir / "verified_photos.json"
    vp: dict[str, Any] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    sm_raw = load_verified_spot_media(data_dir)
    sm = sm_raw.get("spot_media") if isinstance(sm_raw.get("spot_media"), dict) else sm_raw
    if isinstance(sm, dict) and sm:
        spot_urls = {
            _norm_img_url(p.get("url") if isinstance(p, dict) else p)
            for rec in sm.values() if isinstance(rec, dict)
            for p in ([rec.get("photo_url", "")], *(rec.get("photos") or []))
            if (p.get("url") if isinstance(p, dict) else p)
        }
        vp["_spot_urls"] = {u for u in spot_urls if u}
        vp["_spot_uids"] = {_img_uid(u) for u in spot_urls if u}
        vp["yuru_photos"] = {
            s["spot_id"]: list((sm.get(norm_spot(s["title_zh"])) or {}).get("photos") or [])
            for s in YURU_CAMP_SPOTS
            if (sm.get(norm_spot(s["title_zh"])) or {}).get("photos")
        }
    return vp


def load_verified_spot_media(data_dir: Path) -> dict[str, Any]:
    """Load data/verified_spot_media.json if available, returning empty dict otherwise."""
    path = data_dir / "verified_spot_media.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def compact_spot_media(raw: dict[str, Any]) -> dict[str, Any]:
    """Build slim client spot_media map keyed by normalized spot name without raw Japanese text."""
    src = raw.get("spot_media") if isinstance(raw.get("spot_media"), dict) else raw
    keys = (
        "photo_url", "photos", "rating", "review_count",
        "play_zh", "family_zh", "why_go_zh", "skip_if_zh",
        "summary_zh", "reviewer_meta", "source_url",
    )
    return {
        nk: {k: rec[k] for k in keys if k in rec}
        for nk, rec in (src or {}).items()
        if isinstance(rec, dict) and rec.get("photo_url")
    }


def _index_verified_hotels(vp: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    by_key = vp.get("hotel_photos") or {}
    by_name = vp.get("by_hotel_name") or {}
    by_prop: dict[str, Any] = {}
    by_norm: dict[str, Any] = {}
    for raw_k, rec in by_key.items():
        if not isinstance(rec, dict) or not rec.get("photos"):
            continue
        src, _, base_u = str(raw_k).partition("|")
        nk = _canon_hotel_group(rec)
        pid = _ota_prop_id(src, base_u, ckey=nk)
        if pid and (pid not in by_prop or len(rec["photos"]) > len(by_prop[pid]["photos"])):
            by_prop[pid] = rec
        if nk and (nk not in by_norm or len(rec["photos"]) > len(by_norm[nk]["photos"])):
            by_norm[nk] = rec
    return by_key, by_prop, by_name, by_norm


def enrich_hotels_with_photos(hotels: list[dict[str, Any]], vp: dict[str, Any]) -> list[dict[str, Any]]:
    """Attach strictly property-authentic, globally unique photo galleries to each hotel (zero zone fallback)."""
    by_key, by_prop, by_name, by_norm = _index_verified_hotels(vp)
    zone_urls = {
        _norm_img_url(p.get("url") if isinstance(p, dict) else p)
        for lst in (vp.get("zone_photos") or {}).values() for p in (lst or [])
    }
    spot_urls: set[str] = set(vp.get("_spot_urls") or ())
    spot_uids: set[str] = set(vp.get("_spot_uids") or ())
    url_owner: dict[str, str] = {}
    uid_owner: dict[str, str] = {}
    enriched: list[dict[str, Any]] = []

    for hotel in hotels:
        src = str(hotel.get("primary_source") or "")
        full_u = str(hotel.get("booking_url") or "")
        hname = str(hotel.get("hotel_name") or "")
        ckey = _canon_hotel_group(hotel)
        lkey = _hotel_lookup_key(src, full_u, ckey)
        pid = _ota_prop_id(src, full_u, str(hotel.get("yad_no") or ""), ckey)
        rec = by_key.get(lkey) or by_prop.get(pid) or by_name.get(hname) or by_norm.get(ckey)
        raw_list = list(rec.get("photos") or []) if rec else list(hotel.get("photos") or [])
        if not raw_list and not rec and hotel.get("photo_url"):
            raw_list = [{"url": str(hotel["photo_url"]), "caption_zh": hname}]

        clean_photos: list[dict[str, str]] = []
        seen_local: set[str] = set()
        for entry in raw_list:
            u = str(entry.get("url") if isinstance(entry, dict) else entry or "").strip()
            nu, uid = _norm_img_url(u), _img_uid(u)
            if not nu.startswith("http") or nu in seen_local or nu in spot_urls or uid in spot_uids:
                continue
            if not rec and not _own_url_matches_prop(u, pid, zone_urls):
                continue
            if (nu in url_owner and url_owner[nu] != ckey) or (uid in uid_owner and uid_owner[uid] != ckey):
                continue
            url_owner[nu] = ckey
            uid_owner[uid] = ckey
            seen_local.add(nu)
            cap = str(entry.get("caption_zh") or hname).strip() if isinstance(entry, dict) else hname
            clean_photos.append({"url": u, "caption_zh": cap or hname})
            if len(clean_photos) >= 5:
                break
        photo_url = clean_photos[0]["url"] if clean_photos else ""
        enriched.append({**hotel, "photo_url": photo_url, "photos": clean_photos})
    return enriched


def enrich_map_regions(map_regions: list[dict[str, Any]], vp: dict[str, Any]) -> list[dict[str, Any]]:
    """Attach 5 verified photos to onsen nodes and nearby_spots to all region nodes."""
    zone_photos = vp.get("zone_photos") or {}
    updated: list[dict[str, Any]] = []
    for region in map_regions:
        nodes: list[dict[str, Any]] = []
        for node in region.get("nodes", []):
            zid = str(node.get("zone_id") or "")
            next_node = {**node, "nearby_spots": zone_nearby_spots(zid)}
            if node.get("kind") == "onsen":
                next_node["photos"] = list(zone_photos.get(zid) or [])
            nodes.append(next_node)
        updated.append({**region, "nodes": nodes})
    return updated


def enrich_yuru_spots(spots: tuple[dict[str, Any], ...] | list[dict[str, Any]], vp: dict[str, Any]) -> list[dict[str, Any]]:
    """Attach 5 verified photos to each Yuru Camp spot."""
    yuru_photos = vp.get("yuru_photos") or {}
    return [{**spot, "photos": list(yuru_photos.get(str(spot.get("spot_id") or "")) or [])} for spot in spots]
