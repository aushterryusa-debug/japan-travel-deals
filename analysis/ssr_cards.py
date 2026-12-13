"""Server-side pre-rendered HTML cards for zero-JS fallback and instant initial paint."""

from __future__ import annotations

from html import escape
import re
from typing import Any
import unicodedata
from urllib.parse import quote

from analysis.hotel_deduper import period_bucket
from analysis.nearby_spots import norm_spot
from scrapers.config import JPY_TO_HKD

OTA_SHORT = {"Ikyu.com": "一休", "Rakuten Travel JP": "樂天", "JTB Japan": "JTB", "Jalan.net": "じゃらん", "Booking.com": "Booking.com"}
PERIOD_SHORT_ZH = {"XMAS": "聖誕跨年", "DEC_OFF": "12月淡季", "JAN_DIP": "1月淡季", "FEB_CNY": "農曆新年", "FEB_POST": "2月淡季"}
CITY_MACRO_ID = {"Tokyo": "KANTO_IZU", "Nagano": "KOSHINETSU", "Nagoya": "TOKAI_HOKURIKU", "Osaka": "KINKI", "Kyoto": "KINKI", "Fukuoka": "KYUSHU", "Sapporo": "HOKKAIDO", "Okinawa (Naha)": "OKINAWA_RESORT"}
CITY_MACRO_ZH = {"Tokyo": "關東・箱根・伊豆", "Nagano": "甲信越 (長野・山梨・新潟)", "Nagoya": "東海・北陸", "Osaka": "近畿", "Kyoto": "近畿", "Fukuoka": "九州", "Sapporo": "北海道", "Okinawa (Naha)": "沖繩海景度假"}
SOURCE_META = {
    "Ikyu.com": ("一休.com 日本站", "tag tag-good", "去一休.com 睇房"), "JTB Japan": ("JTB 日本本土", "tag tag-jtb", "去 JTB 日本睇房"),
    "Jalan.net": ("じゃらん 日本站", "tag tag-jalan", "去じゃらん 睇房"), "Booking.com": ("Booking.com", "tag tag-booking", "去 Booking.com 睇房"),
}
CITY_ZH = {"Osaka": "大阪", "Tokyo": "東京", "Kyoto": "京都", "Nagoya": "名古屋", "Nagano": "長野 (信州)", "Fukuoka": "福岡", "Okinawa (Naha)": "沖繩 (那霸)", "Sapporo": "札幌"}
HUB_ZH = {"NRT": "東京成田 NRT", "HND": "東京羽田 HND", "KIX": "大阪關西 KIX", "NGO": "名古屋 NGO", "KMQ": "北陸小松 KMQ", "TOY": "北陸富山 TOY", "FUK": "福岡 FUK", "OKA": "沖繩那霸 OKA", "CTS": "札幌新千歲 CTS", "TAK": "高松 TAK", "SDJ": "仙台 SDJ"}
TRIP_ZH = {"round_trip": "同航空來回", "split_mixed_airline": "去回拆買不同航空", "split_open_jaw": "不同機場進出"}
LAST_MILE_BADGES = {"shuttle": ("🚌 有酒店免費接駁車", "tag tag-good"), "walk": ("🚶 車站步行可達", "tag tag-good"), "short_taxi": ("🚕 短途的士可達", "tag tag-navy"), "long_taxi_warn": ("⚠️ 冬季封山或需長途接駁", "tag tag-warn")}
AIRLINE_META: tuple[tuple[str, str, str], ...] = (
    ("HK Express", "HK Express", "https://www.hkexpress.com/zh-hk/"), ("Cathay", "國泰航空", "https://www.cathaypacific.com/cx/zh_HK.html"),
    ("國泰", "國泰航空", "https://www.cathaypacific.com/cx/zh_HK.html"), ("Greater Bay", "大灣區航空", "https://www.greaterbay-airlines.com/hk/zh_HK.html"),
    ("Hong Kong Airlines", "香港航空", "https://www.hongkongairlines.com/zh_HK/hx/homepage"), ("EVA", "長榮航空", "https://www.evaair.com/zh-hk/index.html"),
    ("China Airlines", "中華航空", "https://www.china-airlines.com/hk/zh"), ("STARLUX", "星宇航空", "https://www.starlux-airlines.com/zh-TW"),
    ("Starlux", "星宇航空", "https://www.starlux-airlines.com/zh-TW"), ("Korean Air", "大韓航空", "https://www.koreanair.com/"),
    ("Asiana", "韓亞航空", "https://flyasiana.com/"), ("ANA", "全日空 ANA", "https://www.ana.co.jp/zh/hk/"),
    ("JAL", "日本航空 JAL", "https://www.jal.co.jp/hk/zhhk/"), ("Japan Airlines", "日本航空 JAL", "https://www.jal.co.jp/hk/zhhk/"),
    ("Peach", "樂桃 Peach", "https://www.flypeach.com/hk"), ("Jetstar", "Jetstar", "https://www.jetstar.com/hk/zh/home"),
    ("Tigerair", "台灣虎航", "https://www.tigerairtw.com/zh-tw/"),
)


def nfkc(raw: Any) -> str:
    return unicodedata.normalize("NFKC", str(raw or "")).strip()

def _hkd(val: float | int) -> str:
    return f"HK${round(float(val)):,}"

def _room_short(raw: Any) -> str:
    txt = nfkc(raw).split("|")[0].strip()
    return f"{txt[:42]}..." if len(txt) > 42 else (txt or "2大2小親子房")

def _source_meta(src: Any) -> tuple[str, str, str]:
    return SOURCE_META.get(str(src or ""), ("樂天旅遊日本站", "tag tag-navy", "去樂天旅遊睇房"))


_NEG_MEAL_RE = re.compile(r"(?:朝食なし|夕食なし|食事なし|お食事なし|朝食無(?!料)|食事無(?!料)|朝食はつきません|朝食別|素泊まり|素泊り|素泊)")
_TWO_MEAL_RE = re.compile(r"(?:夕朝食|朝夕食|朝・夕|夕・朝|朝夕付|朝夕あり|2食|二食|懐石|会席|ディナー|オールインクルーシブ)")
_BF_POS_RE = re.compile(r"(?:朝のみ|朝食無料|朝食付|朝食あり|朝食込|朝食バイキング|朝食ビュッフェ|モーニング|朝食)")


def _meal_badge_html(room_type: Any) -> str:
    rt = nfkc(room_type)
    head = rt.split("|", 1)[0]
    for txt in (head, rt):
        clean = _NEG_MEAL_RE.sub("", txt)
        if _TWO_MEAL_RE.search(clean):
            return '<span class="tag tag-onsen">🍱 一泊二食</span>'
        if _BF_POS_RE.search(clean):
            return '<span class="tag tag-good">🥐 包早餐</span>'
        if txt is head and any(k in head for k in ("食事なし", "お食事なし", "朝食なし", "素泊")):
            return '<span class="tag tag-city">🛏️ 素泊無餐</span>'
    return '<span class="tag tag-city">🛏️ 素泊無餐</span>'


def _hotel_tags_html(hotel: dict[str, Any], include_src: bool = True) -> str:
    stay_lbl, stay_cls = ("♨️ 溫泉旅館 · 郊區靚景", "tag tag-onsen") if str(hotel.get("stay_type") or "city") == "onsen_scenic" else ("市區酒店", "tag tag-city")
    tr = hotel.get("transit") or {}
    tier = str(tr.get("transit_tier") or "easy")
    tr_cls = "tag tag-good" if tier == "easy" else ("tag tag-warn" if tier == "long" else "tag tag-navy")
    lm_lbl, lm_cls = LAST_MILE_BADGES.get(str(tr.get("last_mile_type") or ""), ("🚉 鐵路/巴士接駁", "tag tag-navy"))
    parts = [f'<span class="{stay_cls}">{escape(stay_lbl)}</span>', _meal_badge_html(hotel.get("room_type")), f'<span class="{lm_cls}">{escape(lm_lbl)}</span>', f'<span class="{tr_cls}">{escape(str(tr.get("transit_badge_zh") or "免自駕交通"))}</span>']
    if include_src:
        src_lbl, src_cls, _ = _source_meta(hotel.get("primary_source"))
        parts.append(f'<span class="{src_cls}">{escape(src_lbl)}</span>')
    macro_zh, area_zh = nfkc(hotel.get("ikyu_macro_zh")), nfkc(hotel.get("ikyu_area_zh"))
    if macro_zh and area_zh:
        parts.append(f'<span class="tag tag-ikyu">一休分區：{escape(macro_zh)} › {escape(area_zh)}</span>')
    if (q_count := max(int(hotel.get("quotes_merged_count") or 1), len(hotel.get("ota_best_quotes") or []))) > 1:
        parts.append(f'<span class="tag tag-dedupe">已整合 {q_count} 個平台/時段報價（零重複）</span>')
    return "".join(parts)


def _hotel_fallback_urls(hotel: dict[str, Any]) -> tuple[str, bool, str, str]:
    name, ci, co = nfkc(hotel.get("hotel_name")), str(hotel.get("checkin") or ""), str(hotel.get("checkout") or "")
    off_url = str(hotel.get("official_website_url") or "").strip()
    off_direct = hotel.get("official_website_direct") is not False and bool(off_url)
    if not off_url:
        off_url = f"https://www.google.com/search?hl=ja&q={quote(f'{name} 公式 サイト')}"
    b_url = str(hotel.get("booking_com_url") or "").strip() or f"https://www.booking.com/searchresults.zh-tw.html?ss={quote(name)}&checkin={ci}&checkout={co}&group_adults=2&group_children=2&age=10&age=7&no_rooms=1&selected_currency=HKD"
    gh_url = str(hotel.get("google_hotels_url") or "").strip() or f"https://www.google.com/travel/hotels?hl=zh-HK&curr=HKD&q={quote(f'{name} {ci} {co}'.strip())}"
    return off_url, off_direct, b_url, gh_url


def _gm_transit_btn(hotel: dict[str, Any], label: str = "Google Maps 公共交通") -> str:
    tr = hotel.get("transit") or {}
    url = str(tr.get("google_maps_transit_url") or tr.get("google_maps_url") or "")
    return f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">{escape(label)}</a>' if url else ""


def _hotel_actions_html(hotel: dict[str, Any]) -> str:
    prim_src = str(hotel.get("primary_source") or "")
    _, _, h_btn = _source_meta(prim_src)
    ota_quotes = sorted((q for q in (hotel.get("ota_best_quotes") or []) if isinstance(q, dict) and q.get("booking_url")), key=lambda q: float(q.get("per_night_hkd") or 1e9))
    prim_lbl = f"{h_btn} ({_hkd(hotel['per_night_hkd'])}/晚) ↗" if len(ota_quotes) > 1 else h_btn
    prim_pb = str(hotel.get("period_bucket") or period_bucket(str(hotel.get("checkin") or "")))
    btns = [f'<a href="{escape(str(hotel["booking_url"]), quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-primary">{escape(prim_lbl)}</a>']
    has_booking_ota = prim_src == "Booking.com"
    for q in ota_quotes:
        q_src = str(q.get("primary_source") or "")
        if q_src and q_src != prim_src:
            has_booking_ota = has_booking_ota or (q_src == "Booking.com")
            short, q_pb = OTA_SHORT.get(q_src, q_src), str(q.get("period_bucket") or period_bucket(str(q.get("checkin") or "")))
            q_txt = f"{short} ({PERIOD_SHORT_ZH.get(q_pb, q_pb)} {_hkd(q.get('per_night_hkd') or 0)}/晚) ↗" if q_pb != prim_pb else f"{short} {_hkd(q.get('per_night_hkd') or 0)}/晚 ↗"
            btns.append(f'<a href="{escape(str(q["booking_url"]), quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-ota">{escape(q_txt)}</a>')
    off_url, off_direct, b_url, gh_url = _hotel_fallback_urls(hotel)
    btns.append(f'<a href="{escape(off_url, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">{"公式HP 酒店官網" if off_direct else "搜尋公式HP 酒店官網"}</a>')
    if not has_booking_ota:
        btns.append(f'<a href="{escape(b_url, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">Booking.com 格價</a>')
    btns.append(f'<a href="{escape(gh_url, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">Google Hotels 比價</a>')
    return "".join(btns) + _gm_transit_btn(hotel)


def _canon_key(hotel: dict[str, Any]) -> str:
    if cid := str(hotel.get("canonical_id") or "").strip():
        return cid
    return f"{hotel.get('city', '')}|{re.sub(r'【[^】]*】|＜[^＞]*＞|\[[^\]]*\]|[\s\u3000・·.,()（）/／-]', '', nfkc(hotel.get('hotel_name'))).lower()}"


def _transit_line(hotel: dict[str, Any]) -> str:
    tr = hotel.get("transit") or {}
    return f"免自駕交通：{tr.get('from_city_route_zh', '')} · {tr.get('last_mile_zh', '')}" if tr else ""


def _loc_label(city: str, hotel: dict[str, Any]) -> str:
    scenic = nfkc(hotel.get("ikyu_area_zh") or hotel.get("scenic_area"))
    macro_zh, macro_id = nfkc(hotel.get("ikyu_macro_zh")), str(hotel.get("ikyu_macro_id") or "").strip()
    if str(hotel.get("stay_type") or "") == "onsen_scenic" and macro_zh:
        if (macro_id != CITY_MACRO_ID.get(city)) if macro_id else (macro_zh != CITY_MACRO_ZH.get(city)):
            return f"{macro_zh} · {scenic}" if scenic and scenic != "市區" else macro_zh
    base = CITY_ZH.get(city, city)
    return f"{base} · {scenic}" if scenic and scenic != "市區" else base


def _gf_url(flight: dict[str, Any]) -> str:
    direct = str(flight.get("google_flights_url") or "").strip()
    if direct.startswith("http") and "Flights%20from" not in direct and "Flights+from" not in direct and "/travel/flights/search?tfs=" not in direct:
        return direct
    od, ro = str(flight.get("outbound_dest") or "TYO"), str(flight.get("return_origin") or "TYO")
    d1, d2 = str(flight.get("outbound_date") or "2026-12-23"), str(flight.get("return_date") or "2027-01-03")
    q = f"香港 去 {od} {d1} 至 {d2} 2位成人 2位兒童" if od == ro else f"香港 去 {od} {d1} 單程 2位成人 2位兒童"
    return f"https://www.google.com/travel/flights?hl=zh-HK&curr=HKD&q={quote(q)}"


def _airline_brand_and_url(carrier: str, explicit_url: str = "") -> tuple[str, str]:
    u_low = explicit_url.lower()
    if u_low:
        for _, label, url in AIRLINE_META:
            host = url.split("/")[2].removeprefix("www.")
            if host and host in u_low:
                return label, explicit_url
    clean = str(carrier or "").strip()
    for kw, label, url in AIRLINE_META:
        if kw.lower() in clean.lower():
            return label, (explicit_url or url)
    return (clean or "航空"), (explicit_url or "https://www.google.com/travel/flights?hl=zh-HK&curr=HKD")


def _flight_btns_html(flight: dict[str, Any], primary: bool) -> str:
    cls1 = "btn-primary" if primary else "btn-ota"
    gf_href = _gf_url(flight)
    btns, used = [], set()
    out_parts = [p.strip() for p in re.split(r"\s*\+\s*", str(flight.get("outbound_airline") or "")) if p.strip()]
    out_gw = (flight.get("outbound_layover_airports") or [""])[0]
    for idx, part in enumerate(out_parts):
        brand, href = _airline_brand_and_url(part, str(flight.get("official_airline_url") or "").strip() if len(out_parts) == 1 else "")
        seg = (f" HKG→{out_gw}" if idx == 0 else f" {out_gw}→{flight.get('outbound_dest')}") if (len(out_parts) >= 2 and out_gw) else (f" 去程(HKG→{flight.get('outbound_dest')})" if (len(out_parts) == 1 and flight.get("return_airline") != flight.get("outbound_airline")) else "")
        lbl = f"去 {brand} 訂{seg}" if seg else f"去 {brand} 官網直訂"
        if (href, lbl) not in used:
            used.add((href, lbl))
            btns.append(f'<a href="{escape(href, quote=True)}" target="_blank" rel="noopener noreferrer" class="{cls1 if not btns else "btn-secondary"}">{escape(lbl)}</a>')
    ret_parts = [p.strip() for p in re.split(r"\s*\+\s*", str(flight.get("return_airline") or "")) if p.strip()]
    ret_gw = (flight.get("return_layover_airports") or [""])[0]
    same_rt = len(ret_parts) == 1 and len(out_parts) == 1 and ret_parts[0] == out_parts[0] and flight.get("outbound_dest") == flight.get("return_origin")
    if not same_rt:
        for idx, part in enumerate(ret_parts):
            brand, href = _airline_brand_and_url(part, str(flight.get("return_official_airline_url") or "").strip() if len(ret_parts) == 1 else "")
            seg = (f" {flight.get('return_origin')}→{ret_gw}" if idx == 0 else f" {ret_gw}→HKG") if (len(ret_parts) >= 2 and ret_gw) else f" 回程({flight.get('return_origin')}→HKG)"
            lbl = f"去 {brand} 訂{seg}"
            if (href, lbl) not in used:
                used.add((href, lbl))
                btns.append(f'<a href="{escape(href, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">{escape(lbl)}</a>')
    ret_bk = str(flight.get("return_booking_url") or "").strip()
    has_split_ret = ret_bk.startswith("http") and ret_bk != gf_href and ret_bk != str(flight.get("booking_url") or "").strip()
    btns.append(f'<a href="{escape(gf_href, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">{"Google Flights 查去程" if has_split_ret else "Google Flights 核實"}</a>')
    if has_split_ret:
        r_lbl = "Google Flights 查回程" if "google.com/travel/flights" in ret_bk else "Kayak 查回程"
        btns.append(f'<a href="{escape(ret_bk, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">{r_lbl}</a>')
    bk = str(flight.get("booking_url") or flight.get("outbound_booking_url") or "").strip()
    if bk.startswith("http") and "google.com/travel/flights" not in bk and bk != gf_href:
        btns.append(f'<a href="{escape(bk, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">Kayak 一線比價</a>')
    return "".join(btns)


def _ssr_leg_line(flight: dict[str, Any], is_out: bool) -> str:
    leg = (flight.get("outbound_leg") if is_out else flight.get("return_leg")) or {}
    pref, key = ("去程", "outbound") if is_out else ("回程", "return")
    dt = str(leg.get("dep_date") or flight.get(f"{key}_date") or "")[5:10].replace("-", "/")
    raw_fn = str(leg.get("flight_numbers") or flight.get(f"{key}_flight_numbers") or "").strip()
    dep_t, arr_t = str(leg.get("dep_time") or flight.get(f"{key}_dep_time") or ""), str(leg.get("arr_time") or flight.get(f"{key}_arr_time") or "")
    off = int(leg.get("arr_day_offset") if leg.get("arr_day_offset") is not None else (flight.get(f"{key}_arr_day_offset") or 0))
    stops = int(leg.get("stops") if leg.get("stops") is not None else (flight.get(f"{key}_stops") or 0))
    dur = str(leg.get("duration") or flight.get(f"{key}_duration") or "")
    lay = str(leg.get("layover_zh") or flight.get(f"{key}_layover_zh") or ("直航" if stops == 0 else f"轉機{stops}站"))
    is_cs = bool(leg.get("is_codeshare") if leg.get("is_codeshare") is not None else flight.get(f"{key}_is_codeshare"))
    op_air = str(leg.get("operating_airline") or flight.get(f"{key}_operating_airline") or "").strip()
    mkt_air = _fmt_carrier_zh(leg.get("airline_display") or flight.get(f"{key}_airline") or leg.get("marketing_airline") or "")
    clean_fn = re.sub(r"\s*\([^)]*執飛\)", "", raw_fn).strip() or mkt_air or "航班"
    t_part = f" · {dep_t}→{arr_t}{f'+{off}' if off > 0 else ''}" if dep_t and arr_t else (f" · 航程 {dur}" if dur else "")
    note = f"⚠️ {op_air or mkt_air} 執飛聯營 · {lay}" if is_cs else (f"{lay} · {mkt_air}" if mkt_air else lay)
    return f"{pref} {dt} · {clean_fn}{t_part} ({note})"


def _fmt_single_carrier_zh(raw: Any) -> str:
    txt = str(raw or "").strip()
    if not txt or "執飛" in txt:
        return txt
    low = txt.lower()
    for kw, lbl in (("china airlines", "中華航空 China Airlines"), ("mandarin", "中華航空 China Airlines"), ("中華航空", "中華航空 China Airlines"), ("eva", "長榮航空 EVA Air"), ("uni air", "長榮航空 EVA Air"), ("長榮", "長榮航空 EVA Air"), ("starlux", "星宇航空 STARLUX"), ("星宇", "星宇航空 STARLUX"), ("tigerair", "台灣虎航 Tigerair Taiwan"), ("虎航", "台灣虎航 Tigerair Taiwan")):
        if kw in low:
            return lbl
    return txt


def _fmt_carrier_zh(raw: Any) -> str:
    txt = str(raw or "").strip()
    if not txt or "執飛" in txt:
        return txt
    parts = [_fmt_single_carrier_zh(p) for p in re.split(r"\s*\+\s*|\s*/\s*", txt) if p.strip()]
    return " + ".join(dict.fromkeys(parts))


def _is_tw_carrier(flight: dict[str, Any]) -> bool:
    hay = f"{flight.get('outbound_airline', '')} {flight.get('return_airline', '')} {flight.get('outbound_operating_airline', '')} {flight.get('return_operating_airline', '')}".lower()
    if any(k in hay for k in ("china airlines", "mandarin", "中華航空", "eva air", "uni air", "長榮", "starlux", "星宇", "tigerair", "虎航")):
        return True
    fnums = f"{flight.get('outbound_flight_numbers', '')} {flight.get('return_flight_numbers', '')}"
    return bool(re.search(r"\b(?:CI|AE|BR|B7|JX|IT)\s*\d+", fnums, re.IGNORECASE))


def _flight_sched_html(flight: dict[str, Any]) -> str:
    ret_d = str(flight.get("return_date") or "")
    arr_d = str(flight.get("return_arrival_date") or (flight.get("return_leg") or {}).get("arr_date") or ret_d)
    arr_t = str(flight.get("return_arr_time") or (flight.get("return_leg") or {}).get("arr_time") or "").strip()
    is_tw_sleep = flight.get("transit_category") == "taiwan_overnight" or bool(flight.get("taiwan_sleepover"))
    is_xmas = str(flight.get("period_tag") or "").startswith("xmas_") or "2026-12-20" <= str(flight.get("outbound_date") or "") <= "2026-12-31"
    next_day = (is_xmas and flight.get("school_safe_jan3") is False) if is_tw_sleep else (bool(flight.get("return_next_day_arrival")) or bool(arr_d and ret_d and arr_d > ret_d))
    max_lay = int(flight.get("max_layover_mins") or 0)
    lay_trap = False if is_tw_sleep else (bool(flight.get("long_layover_trap")) or max_lay > 360)
    badges: list[str] = []
    if _is_tw_carrier(flight):
        badges.append('<span class="tag flt-badge-tw-carrier">🇹🇼 台灣航空</span>')
    if is_tw_sleep:
        badges.append('<span class="tag flt-badge-tw-sleep">🌙 台灣過夜轉機 (可入境瞓1晚)</span>')
    if flight.get("is_codeshare") or flight.get("outbound_is_codeshare") or flight.get("return_is_codeshare"):
        op = str(flight.get("outbound_operating_airline") or flight.get("return_operating_airline") or "廉航聯營")
        badges.append(f'<span class="tag flt-badge-codeshare">⚠️ 聯營航班 ({escape(op)} 執飛)</span>')
    pts = arr_d.split("-")
    arr_md = f"{int(pts[1])}月{int(pts[2])}日" if len(pts) == 3 and pts[1].isdigit() and pts[2].isdigit() else arr_d
    md_str = f"{arr_md}{f' {arr_t}' if arr_t else ''}"
    if next_day:
        badges.append(f'<span class="tag flt-badge-danger">⚠️ {escape(md_str)} (+1日) 抵港 · 跨夜到港注意返學</span>')
    if lay_trap:
        h, m = divmod(max_lay, 60)
        badges.append(f'<span class="tag flt-badge-danger">🚨 長轉機等候 {h}h{f"{m}m" if m else ""} ({escape(str(flight.get("layover_zh") or "長轉機"))})</span>')
    if not next_day and not lay_trap:
        badges.append(f'<span class="tag flt-badge-safe">{escape(f"✅ {md_str} 抵港 (趕及返學)" if is_xmas else f"✅ 回程抵港 {md_str}")}</span>')
    m_via = re.search(r"via\s+([^)]+)\)", str(flight.get("source_name") or ""))
    ota = str(flight.get("ota_provider") or (m_via.group(1).strip() if m_via else "Google Flights / Kayak 實時報價"))
    bag = str(flight.get("baggage_note_zh") or ("已包每人1件23kg寄艙" if flight.get("baggage_included") else f"0件寄艙票價 · 已加計家庭2件20kg估算 +{_hkd(flight.get('est_family_baggage_addon_hkd') or 0)}"))
    return f'<div class="flt-sched-box"><div class="flt-badge-row">{"".join(badges)}</div><p class="flt-leg-line">{escape(_ssr_leg_line(flight, True))}</p><p class="flt-leg-line">{escape(_ssr_leg_line(flight, False))}</p><p class="flt-ota-bag-line">{escape(f"報價來源：{ota} · 行李：{bag}")}</p></div>'


def _align_badge(align: dict[str, Any], hotel: dict[str, Any]) -> tuple[str, str]:
    st, nights = str(align.get("status") or ""), int(hotel.get("nights") or align.get("overlap_nights") or 0)
    if st == "exact_overlap":
        return f"全程包晒 {nights}晚酒店", "tag tag-good"
    ci, co = str(hotel.get("checkin") or "")[5:], str(hotel.get("checkout") or "")[5:]
    return (f"重疊 {int(align.get('overlap_nights') or nights)}晚 ({ci}至{co})", "tag tag-warn") if st == "partial_overlap" else (f"包其中 {nights}晚 ({ci}至{co})", "tag tag-navy")


def _render_ssr_photo(item: dict[str, Any], title: str, eager: bool = False) -> str:
    photos = [
        (str(raw.get("url") if isinstance(raw, dict) else raw or "").strip(), str(raw.get("caption_zh") or title).strip() if isinstance(raw, dict) else title)
        for raw in (item.get("photos") or [])
    ]
    photos = [(u, c or title) for u, c in photos if u.startswith("http")]
    if not photos and str(item.get("photo_url") or "").strip().startswith("http"):
        photos.append((str(item["photo_url"]).strip(), title))
    if not photos:
        return ""
    url, cap = photos[0]
    badge = "📷 5張溫泉實景" if len(photos) >= 5 and item.get("stay_type") != "city" and item.get("kind") != "city" else "📷 實景相"
    return f'<figure class="stay-photo-box"><div class="stay-photo-wrap"><img src="{escape(url, quote=True)}" alt="{escape(cap)}" width="640" height="400" loading="{"eager" if eager else "lazy"}" class="stay-photo-img"><span class="photo-badge">{badge}</span></div></figure>'


def _render_ssr_spots(item: dict[str, Any], spot_media: dict[str, Any] | None = None) -> str:
    pills, media_map = [], spot_media or {}
    for sp in (item.get("nearby_spots") or [])[:4]:
        if not (url := str(sp.get("maps_url") or "").strip()):
            continue
        m = media_map.get(norm_spot(sp.get("name_zh"))) or {}
        ph = str(m.get("photo_url") or "").strip()
        thumb = f'<img src="{escape(ph, quote=True)}" alt="" width="48" height="36" loading="lazy" class="spot-ssr-thumb">' if ph else ""
        rate = f" ★{float(m['rating']):.1f}" if float(m.get("rating") or 0) > 0 else ""
        play_s, go_s, skip_s = (f" · 🎡 {m['play_zh']}" if m.get("play_zh") else ""), (f" ✅ {m['why_go_zh']}" if m.get("why_go_zh") else ""), (f" ⚠️ {m['skip_if_zh']}" if m.get("skip_if_zh") else "")
        txt = f"{sp.get('name_zh', '')}{rate} · {sp.get('tag_zh', '')}{play_s}{go_s}{skip_s} ↗"
        pills.append(f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer" class="spot-pill">{thumb}<span>{escape(txt)}</span></a>')
    return f'<div class="spots-block"><div class="spots-heading">📍 附近必去景點（玩法特色・日本家庭實評）</div><div class="spots-list">{"".join(pills)}</div></div>' if pills else ""


def render_ssr_hero(pkg: dict[str, Any] | None, spot_media: dict[str, Any] | None = None) -> str:
    """Render featured combo card for SSR fallback."""
    if not pkg:
        return ""
    f, h, pr = pkg["flight"], pkg["hotel"], pkg["pricing"]
    tot, sav = float(pr["combined_true_hkd"]), float(pr["combined_benchmark_hkd"]) - float(pr["combined_true_hkd"])
    a_txt, a_cls = _align_badge(pkg["date_alignment"], h)
    route = f"香港 ⇄ {HUB_ZH.get(f['outbound_dest'], f['outbound_dest'])}" if f["outbound_dest"] == f["return_origin"] else f"香港 → {HUB_ZH.get(f['outbound_dest'], f['outbound_dest'])} / {HUB_ZH.get(f['return_origin'], f['return_origin'])} → 香港"
    oa, ra = _fmt_carrier_zh(f["outbound_airline"]), _fmt_carrier_zh(f["return_airline"])
    carrier = oa if oa == ra else f"{oa} + {ra}"
    bag_cls, bag_txt = ("tag tag-good", "機票已包寄艙行李") if f.get("baggage_included") else ("tag tag-warn", "已計2件20kg行李估算")
    sav_html = f'<span class="save-text">比市面平 {_hkd(sav)}</span>' if sav > 0 else "<span>實時格價</span>"
    return f'<article class="hero-card"><div>{_render_ssr_photo(h, nfkc(h["hotel_name"]), eager=True)}<span class="hero-kicker">精選最抵首選</span><h3 class="hero-title">{escape(_loc_label(pkg["city"], h))} · {escape(nfkc(h["hotel_name"]))}</h3><div class="tag-row"><span class="{a_cls}">{escape(a_txt)}</span>{_hotel_tags_html(h)}<span class="{bag_cls}">{bag_txt}</span></div><p class="card-meta">航班：{escape(route)} ({escape(carrier)} · {escape(f["outbound_date"])} 至 {escape(f["return_date"])})</p>{_flight_sched_html(f)}<p class="card-meta">住宿：{escape(h["checkin"])} 至 {escape(h["checkout"])} ({h["nights"]}晚) · {escape(_room_short(h.get("room_type")))} · 評分 {h["rating"]}</p><p class="card-meta">{escape(_transit_line(h))}</p>{_render_ssr_spots(h, spot_media)}</div><div class="hero-price-box"><div><div class="price-main-row"><span class="price-unit">4人機＋酒合共</span><span class="price-big">{_hkd(tot)}</span></div><div class="price-sub-row"><span>除開每人 {_hkd(tot / 4)}</span>{sav_html}</div><div class="price-sub-row"><span>4人機票 {_hkd(f["true_total_4pax_hkd"])} + {h["nights"]}晚酒店 {_hkd(h["post_coupon_total_hkd"])}</span></div></div><div class="card-actions">{_flight_btns_html(f, False)}{_hotel_actions_html(h)}</div></div></article>'


def render_ssr_combos(packages: list[dict[str, Any]], spot_media: dict[str, Any] | None = None) -> str:
    """Render top deduplicated combo cards for SSR fallback."""
    cards, seen = [], {_canon_key(packages[0]["hotel"])} if packages else set()
    for pkg in packages[1:]:
        h = pkg["hotel"]
        if (ck := _canon_key(h)) in seen:
            continue
        seen.add(ck)
        f, pr = pkg["flight"], pkg["pricing"]
        tot, sav = float(pr["combined_true_hkd"]), float(pr["combined_benchmark_hkd"]) - float(pr["combined_true_hkd"])
        a_txt, a_cls = _align_badge(pkg["date_alignment"], h)
        src_lbl, _, _ = _source_meta(h.get("primary_source"))
        oa, ra = _fmt_carrier_zh(f["outbound_airline"]), _fmt_carrier_zh(f["return_airline"])
        carrier = oa if oa == ra else f"{oa} + {ra}"
        sub_r = f'<span class="save-text">慳 {_hkd(sav)}</span>' if sav > 0 else f'<span>機 {_hkd(f["true_total_4pax_hkd"])} + 酒 {_hkd(h["post_coupon_total_hkd"])}</span>'
        cards.append(f'<article class="deal-card"><div>{_render_ssr_photo(h, nfkc(h["hotel_name"]))}<div class="card-head"><span class="tag tag-navy">{escape(_loc_label(pkg["city"], h))}</span><span class="{a_cls}">{escape(a_txt)}</span></div><div class="tag-row">{_hotel_tags_html(h)}</div><h3 class="card-title">{escape(nfkc(h["hotel_name"]))}</h3><p class="card-meta">機票：{escape(carrier)} ({escape(f["outbound_date"])} 至 {escape(f["return_date"])})</p>{_flight_sched_html(f)}<p class="card-meta">酒店：{escape(h["checkin"])} 至 {escape(h["checkout"])} ({h["nights"]}晚 · {escape(src_lbl)})</p><p class="card-meta">{escape(_transit_line(h))}</p>{_render_ssr_spots(h, spot_media)}</div><div class="price-panel"><div class="price-main-row"><span class="price-unit">4人全包價</span><span class="price-big">{_hkd(tot)}</span></div><div class="price-sub-row"><span>人均 {_hkd(tot / 4)}</span>{sub_r}</div></div><div class="card-actions">{_flight_btns_html(f, False)}{_hotel_actions_html(h)}</div></article>')
        if len(cards) >= 18:
            break
    return "".join(cards)


def render_ssr_flights(flights: list[dict[str, Any]]) -> str:
    """Render cheapest flight cards for SSR fallback."""
    cards = []
    for f in sorted(flights, key=lambda x: (0 if x.get("school_safe_arrival", True) else 1, float(x["true_total_4pax_hkd"])))[:20]:
        tot, bag = float(f["true_total_4pax_hkd"]), float(f["est_family_baggage_addon_hkd"])
        route = f"香港 HKG ⇄ {HUB_ZH.get(f['outbound_dest'], f['outbound_dest'])}" if f["outbound_dest"] == f["return_origin"] else f"香港 → {HUB_ZH.get(f['outbound_dest'], f['outbound_dest'])} / {HUB_ZH.get(f['return_origin'], f['return_origin'])} → 香港"
        oa, ra = _fmt_carrier_zh(f["outbound_airline"]), _fmt_carrier_zh(f["return_airline"])
        carrier = oa if oa == ra else f"去程 {oa} + 回程 {ra}"
        bag_cls, bag_txt = ("tag tag-good", "已包寄艙行李") if f.get("baggage_included") else ("tag tag-warn", f"連行李估算 +{_hkd(bag)}")
        cards.append(f'<article class="deal-card"><div><div class="card-head"><span class="tag tag-navy">{escape(TRIP_ZH.get(f["trip_type"], f["trip_type"]))}</span><span class="{bag_cls}">{bag_txt}</span></div><h3 class="card-title">{escape(route)}</h3><p class="card-meta">{escape(carrier)} · {escape(f["outbound_date"])} 至 {escape(f["return_date"])} ({f["nights"]}晚)</p>{_flight_sched_html(f)}</div><div class="price-panel"><div class="price-main-row"><span class="price-unit">4人連行李總價</span><span class="price-big">{_hkd(tot)}</span></div><div class="price-sub-row"><span>除開每人 {_hkd(tot / 4)}</span><span>淨票價 {_hkd(f["total_4pax_base_hkd"])}</span></div></div><div class="card-actions">{_flight_btns_html(f, True)}</div></article>')
    return "".join(cards)


def render_ssr_hotels(hotels: list[dict[str, Any]], spot_media: dict[str, Any] | None = None) -> str:
    """Render top deduplicated hotel cards for SSR fallback."""
    cards, seen = [], set()
    for h in sorted(hotels, key=lambda x: float(x["deep_value_score"]), reverse=True):
        if (ck := _canon_key(h)) in seen:
            continue
        seen.add(ck)
        src_lbl, src_cls, _ = _source_meta(h.get("primary_source"))
        sav, net_jpy = float(h.get("savings_vs_benchmark_pct") or 0), int(h.get("net_jpy") or round(float(h["post_coupon_total_hkd"]) / JPY_TO_HKD))
        list_jpy = int(h.get("list_total_jpy") or h.get("rakuten_total_jpy") or 0)
        sav_html = f'<span class="save-text">比對照平台平 {sav}% (對照價 {_hkd(h["benchmark_total_hkd"])})</span>' if sav > 0 else (f'<span class="save-text">已扣官網即時積分／優惠 -¥{list_jpy - net_jpy:,} (原價 ¥{list_jpy:,})</span>' if list_jpy > net_jpy else "<span>日本官網 2大2小 實時直訂價</span>")
        cards.append(f'<article class="deal-card"><div>{_render_ssr_photo(h, nfkc(h["hotel_name"]))}<div class="card-head"><span class="{src_cls}">{escape(src_lbl)}</span><span class="tag">評分 {h["rating"]} ({h["review_count"]}則)</span></div><div class="tag-row">{_hotel_tags_html(h, include_src=False)}</div><h3 class="card-title">{escape(nfkc(h["hotel_name"]))}</h3><p class="card-meta">{escape(_loc_label(h["city"], h))} · 入住 {escape(h["checkin"])} 至 {escape(h["checkout"])} ({h["nights"]}晚)</p><p class="card-meta">{escape(_room_short(h.get("room_type")))}</p><p class="card-meta">{escape(_transit_line(h))}</p>{_render_ssr_spots(h, spot_media)}</div><div class="price-panel"><div class="price-main-row"><span class="price-unit">折後每晚均價</span><span class="price-big">{_hkd(h["per_night_hkd"])} / 晚</span></div><div class="price-sub-row"><span>{h["nights"]}晚合共 {_hkd(h["post_coupon_total_hkd"])} (官網實付 ¥{net_jpy:,})</span></div><div class="price-sub-row">{sav_html}</div></div><div class="card-actions">{_hotel_actions_html(h)}</div></article>')
        if len(cards) >= 20:
            break
    return "".join(cards)


def _render_ssr_stop(idx_lbl: str, zone_lbl: str, nights: int, hotel: dict[str, Any], spot_media: dict[str, Any] | None = None) -> str:
    return f'<div class="route-stop">{_render_ssr_photo(hotel, nfkc(hotel["hotel_name"]))}<div class="route-stop-head"><span>{escape(idx_lbl)} · {escape(zone_lbl)} ({nights}晚)</span><span>{_hkd(float(hotel["per_night_hkd"]) * nights)}</span></div><div class="route-stop-name">{escape(nfkc(hotel["hotel_name"]))}</div><div class="card-meta">{escape(_transit_line(hotel))}</div>{_render_ssr_spots(hotel, spot_media)}</div>'


def render_ssr_routes(routes: list[dict[str, Any]], flights: list[dict[str, Any]], hotels: list[dict[str, Any]], spot_media: dict[str, Any] | None = None) -> str:
    """Render 3-stop multi-onsen route cards for SSR fallback."""
    fmap, hmap, cards = {f["deal_id"]: f for f in flights}, {h["deal_id"]: h for f_h in [hotels] for h in f_h}, []
    for r in routes[:8]:
        f, h1, h2, h3 = fmap.get(r["flight_id"]), hmap.get(r["hotel1_id"]), hmap.get(r["hotel2_id"]), hmap.get(r["hotel3_id"])
        if not (f and h1 and h2 and h3):
            continue
        n1, n2, n3 = r["default_splits"]
        tot = float(f["true_total_4pax_hkd"]) + float(h1["per_night_hkd"]) * n1 + float(h2["per_night_hkd"]) * n2 + float(h3["per_night_hkd"]) * n3
        oj_tag = '<span class="tag tag-jtb">名古屋入·東京走</span>' if r.get("is_ngo_tyo") else ""
        lm_lbl, lm_cls = LAST_MILE_BADGES.get(str((h1.get("transit") or {}).get("last_mile_type") or ""), ("🚉 鐵路/巴士接駁", "tag tag-navy"))
        stops_html = f'<div class="route-stops">{_render_ssr_stop("第1站 溫泉", r["zone1_label"], n1, h1, spot_media)}<div class="route-leg-transit">轉車 1→2：{escape(r["leg12_transit_zh"])}</div>{_render_ssr_stop("第2站 溫泉", r["zone2_label"], n2, h2, spot_media)}<div class="route-leg-transit">轉車 2→3：{escape(r["leg23_transit_zh"])}</div>{_render_ssr_stop("第3站 市區", r["zone3_label"], n3, h3, spot_media)}</div>'
        cards.append(f'<article class="deal-card"><div><div class="card-head"><span class="tag tag-onsen">雙溫泉＋市區 {r["total_nights"]}晚</span>{oj_tag}<span class="{lm_cls}">{escape(lm_lbl)}</span><span class="tag tag-navy">{escape(r["outbound_date"])} 至 {escape(r["return_date"])}</span></div><h3 class="card-title">{escape(r["title_zh"])}</h3>{_flight_sched_html(f)}{stops_html}</div><div class="price-panel"><div class="price-main-row"><span class="price-unit">4人機票＋3間酒店估算總價</span><span class="price-big">{_hkd(tot)}</span></div><div class="price-sub-row"><span>除開每人 {_hkd(tot / 4)}</span><span>{escape(f["outbound_airline"])} / {escape(f["return_airline"])}</span></div></div><div class="card-actions">{_flight_btns_html(f, False)}{_gm_transit_btn(h1, "第1站 Google Maps 路線")}{_gm_transit_btn(h2, "第2站 Google Maps 路線")}</div></article>')
    return "".join(cards)


def render_ssr_yurucamp(spots: list[dict[str, Any]], spot_media: dict[str, Any] | None = None) -> str:
    """Render Yuru Camp spot cards for SSR fallback."""
    cards = []
    for s in spots:
        w_cls, w_txt = ("tag tag-good", "✅ 冬季免自駕可達") if s.get("winter_ok") else ("tag tag-warn", "⚠️ 冬季封山 / 親子避雷")
        onsen_tag = '<span class="tag tag-onsen">♨️ 附設溫泉</span>' if s.get("has_onsen") else ""
        gm, nav = str(s.get("google_maps_transit_url") or s.get("maps_url") or "#"), str(s.get("navitime_url") or "https://japantravel.navitime.com/en/area/jp/route/")
        rows = [f'<div class="transit-step"><span class="transit-step-num">{lbl}</span><span>{escape(str(txt))}</span></div>' for lbl, txt in (("1. 幹線鐵路/高巴", s.get("step1_trunk_zh")), ("2. 支線轉乘", s.get("step2_local_zh")), ("3. 最後一程", s.get("step3_last_mile_zh") or s.get("transit_zh"))) if txt]
        steps_html = f'<div class="transit-steps">{"".join(rows)}</div>' if rows else ""
        stn = f'<p class="card-meta">最近車站：{escape(str(s["nearest_station_zh"]))}</p>' if s.get("nearest_station_zh") else ""
        hint = f'<p class="card-meta">{escape(str(s["navitime_hint_zh"]))}</p>' if s.get("navitime_hint_zh") else ""
        cards.append(f'<article class="deal-card"><div>{_render_ssr_photo(s, str(s.get("title_zh") or ""))}<div class="card-head"><span class="tag tag-yuru">{escape(s["kind_zh"])}</span><span class="{w_cls}">{w_txt}</span>{onsen_tag}</div><h4 class="card-title">{escape(s["title_zh"])}</h4><p class="card-meta"><strong>{escape(s["episode_zh"])}</strong></p><p class="card-meta">{escape(s["summary_zh"])}</p>{stn}{steps_html}{hint}{_render_ssr_spots(s, spot_media)}</div><div class="card-actions"><a href="{escape(gm, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">Google Maps 公共交通</a><a href="{escape(nav, quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">NAVITIME 查詢</a></div></article>')
    return "".join(cards)


def render_ssr_coupons(rakuten_data: dict[str, Any]) -> tuple[str, str]:
    """Render coupons and expired proof block for SSR fallback."""
    cards = [
        f'<article class="coupon-card"><div><div class="card-head"><span class="code-box">{escape(str(c.get("code", "")))}</span>'
        f'<span class="tag tag-good">{escape(str(c.get("discount", "")))}</span></div><h3 class="card-title">{escape(str(c.get("title", "")))}</h3>'
        f'<p class="card-meta">有效期：{escape(str(c.get("validity", "")))}</p><p class="card-meta">適用範圍：{escape(str(c.get("scope", "")))}</p></div>'
        f'<div class="card-actions"><a href="{escape(str(c.get("source_url", "#")), quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">前往領取優惠</a></div></article>'
        for c in rakuten_data.get("active_alternative_coupons", [])
    ]
    proof = "<p><strong>RTTIGER2610 (網上流傳減 NT$1,200 優惠碼)</strong>：已登入樂天旅遊實測，全球港台站回傳 <code>此優惠券序號已過期 (HTTP 410 CouponExpiredException)</code>；日本國內站結帳頁無文字輸入欄，領券頁亦只接受 14 或 16 位元代碼，確認已拉閘失效。</p><p><strong>titiger2026</strong>：實測國際站與日本站均回傳無效代碼 (<code>HTTP 404</code>)，目前請直接改用上方有效優惠券、一休.com 即時扣分或各官網直訂價。</p>"
    return "".join(cards), proof
