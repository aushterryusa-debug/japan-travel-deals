"""Flight codeshare, routing rules, Taiwan dual-mode transit, official URLs, and scoring helpers."""
from __future__ import annotations
import base64
import hashlib
from datetime import date, timedelta
import re
from statistics import median
from typing import Any
from urllib.parse import quote
from scrapers import config as cfg
from scrapers.flight_quote_rules import (
    TAIWAN_AIRPORTS as TAIWAN_AIRPORTS, baggage_estimate_evidence, compute_leg_baggage as compute_leg_baggage, elapsed_minutes,
    extract_leg_bag_status as extract_leg_bag_status, quote_leg_baggage as quote_leg_baggage,
    taiwan_transfer_preferred, transfer_detail,
)

RAW_XMAS_DATES: tuple[tuple[str, str, str], ...] = (("2026-12-23", "2027-01-03", "xmas_23dec_03jan"), ("2026-12-23", "2027-01-02", "xmas_23dec_02jan"), ("2026-12-22", "2027-01-02", "xmas_22dec_02jan"), ("2026-12-20", "2026-12-30", "xmas_20dec_30dec"), ("2026-12-24", "2027-01-03", "xmas_24dec_03jan"))
RAW_OFFPEAK_DATES: tuple[tuple[str, str, str], ...] = (("2026-12-14", "2026-12-19", "mid_dec_offpeak"), ("2027-01-14", "2027-01-19", "jan_winter_dip"), ("2027-02-04", "2027-02-09", "cny_peak"), ("2027-02-15", "2027-02-20", "post_cny_dip"))
ALL_HUBS: tuple[str, ...] = ("HND", "NRT", "NGO", "KIX", "KMQ", "TOY", "FUK", "OKA", "CTS", "TAK", "SDJ")
DIRECT_HUBS: tuple[str, ...] = ("HND", "NRT", "NGO", "KIX", "KMQ", "FUK", "OKA", "CTS", "TAK")
CORE_HUBS: tuple[str, ...] = ("HND", "NRT", "NGO", "KIX", "KMQ", "TOY", "FUK")
REGIONAL_HUBS: frozenset[str] = frozenset({"KMQ", "TOY", "SDJ", "CTS", "TAK"})
TW_CARRIERS: frozenset[str] = frozenset({"CI", "BR", "JX", "IT"})
OPEN_JAW_PAIRS: tuple[tuple[str, str], ...] = (("KMQ", "NGO"), ("NGO", "KMQ"), ("KMQ", "NRT"), ("KMQ", "HND"), ("NRT", "KMQ"), ("HND", "KMQ"), ("TOY", "NGO"), ("NGO", "TOY"), ("TOY", "HND"), ("HND", "TOY"), ("TOY", "NRT"), ("NRT", "TOY"), ("KMQ", "KIX"), ("KIX", "KMQ"), ("NGO", "HND"), ("NGO", "NRT"), ("HND", "NGO"), ("NRT", "NGO"), ("NGO", "KIX"), ("KIX", "NGO"), ("KIX", "HND"), ("HND", "KIX"), ("KIX", "NRT"), ("NRT", "KIX"), ("HND", "NRT"), ("NRT", "HND"), ("FUK", "KIX"), ("KIX", "FUK"), ("FUK", "HND"), ("FUK", "NRT"), ("FUK", "NGO"), ("NGO", "FUK"), ("TAK", "KIX"), ("KIX", "TAK"), ("TAK", "FUK"), ("TAK", "NGO"), ("NGO", "TAK"), ("KMQ", "FUK"), ("FUK", "KMQ"), ("SDJ", "HND"), ("SDJ", "NRT"), ("HND", "SDJ"), ("NRT", "SDJ"))
CITY_QUERY_ZH: dict[str, str] = {"HKG": "香港", "TPE": "台北 TPE", "TSA": "台北松山 TSA", "KHH": "高雄 KHH", "RMQ": "台中 RMQ", "HND": "東京羽田 HND", "NRT": "東京成田 NRT", "NGO": "名古屋 NGO", "KIX": "大阪關西 KIX", "KMQ": "小松 KMQ", "TOY": "富山 TOY", "FUK": "福岡 FUK", "OKA": "沖繩 OKA", "CTS": "札幌 CTS", "TAK": "高松 TAK", "SDJ": "仙台 SDJ"}
ELIGIBLE_CARRIERS: frozenset[str] = frozenset({"CX", "UO", "HB", "HX", "CI", "BR", "JX", "KE", "OZ", "JL", "NH", "MM", "GK", "IT"})
SUBSIDIARY_TO_PARENT: dict[str, str] = {"NU": "JL", "JC": "JL", "XM": "JL", "EH": "NH", "NQ": "NH", "FW": "NH", "HD": "NH", "6J": "NH", "7G": "NH", "AE": "CI", "B7": "BR"}
BANNED_CARRIERS: frozenset[str] = frozenset({"MU", "FM", "CA", "CZ", "MF", "ZH", "3U", "HO", "9C", "SC", "TV", "5J", "PR", "TR", "SQ", "TG", "VN", "AK", "VZ", "SL"})
BANNED_LAYOVER_AIRPORTS: frozenset[str] = frozenset({"PVG", "SHA", "PEK", "PKX", "CAN", "SZX", "XMN", "TFU", "CTU", "HGH", "NKG", "TAO", "MNL", "CEB", "CRK", "BKK", "DMK", "SIN", "HAN", "SGN", "KUL", "GMP", "PUS"})
JAPAN_LAYOVER_AIRPORTS: frozenset[str] = frozenset({"HND", "NRT", "KIX", "ITM", "NGO", "FUK", "OKA", "CTS"})
AIRLINE_NAMES: dict[str, str] = {"UO": "HK Express", "HB": "Greater Bay Airlines", "MM": "Peach", "GK": "Jetstar Japan", "HX": "Hong Kong Airlines", "CX": "Cathay Pacific", "NH": "ANA", "JL": "JAL", "CI": "China Airlines", "BR": "EVA Air", "JX": "STARLUX Airlines", "OZ": "Asiana Airlines", "KE": "Korean Air", "IT": "Tigerair Taiwan"}
OFFICIAL_AIRLINE_URLS: dict[str, str] = {"CX": "https://www.cathaypacific.com/cx/zh_HK.html", "UO": "https://www.hkexpress.com/zh-hk/", "HB": "https://www.greaterbay-airlines.com/hk/zh_HK.html", "HX": "https://www.hongkongairlines.com/zh_HK/hx/homepage", "CI": "https://www.china-airlines.com/hk/zh", "BR": "https://www.evaair.com/zh-hk/index.html", "JX": "https://www.starlux-airlines.com/zh-TW", "KE": "https://www.koreanair.com/?hl=zh-HK", "OZ": "https://flyasiana.com/C/HK/ZH/index", "JL": "https://www.jal.co.jp/hk/zhhk/", "NH": "https://www.ana.co.jp/zh/hk/", "MM": "https://www.flypeach.com/hk", "GK": "https://www.jetstar.com/hk/zh/home", "IT": "https://www.tigerairtw.com/zh-hk"}
DISPLAY_TO_CODE: dict[str, str] = {**{name.lower(): code for code, name in AIRLINE_NAMES.items()}, "hong kong express": "UO", "hong kong express airways": "UO", "香港快運航空": "UO", "香港快運": "UO", "大灣區航空": "HB", "樂桃航空": "MM", "peach aviation": "MM", "捷星日本航空": "GK", "jetstar": "GK", "香港航空": "HX", "國泰航空": "CX", "cathay dragon": "CX", "國泰聯營 (hk express 執飛)": "CX", "全日空航空": "NH", "全日空": "NH", "all nippon airways": "NH", "ana wings": "NH", "air japan": "NH", "日本航空": "JL", "japan airlines": "JL", "j-air": "JL", "jta": "JL", "日本越洋航空": "JL", "中華航空": "CI", "華信航空": "CI", "長榮航空": "BR", "立榮航空": "BR", "星宇航空": "JX", "starlux": "JX", "大韓航空": "KE", "韓亞航空": "OZ", "台灣虎航": "IT", "tigerair": "IT"}
LCC_CODES: frozenset[str] = frozenset({"UO", "HB", "MM", "GK", "IT"})
FSC_CARRIERS: frozenset[str] = frozenset({"Cathay Pacific", "ANA", "JAL", "STARLUX Airlines", "China Airlines", "EVA Air", "Korean Air", "Asiana Airlines"})
TIER1_OTAS: tuple[str, ...] = ("trip.com", "ctrip", "tripcom", "expedia", "booking.com", "bookingflights", "agoda")
BANNED_TIER3_OTAS: tuple[str, ...] = ("kiwi", "iwofly", "gotogate", "jetabroad", "mytrip", "hopegoo", "edreams", "split bookings", "multiple airlines", "分拆出票")
PROVIDER_FALLBACKS: dict[str, str] = {"BOOKINGFLIGHTS": "Booking.com", "CTRIP": "Trip.com", "TRIPCOM": "Trip.com", "EXPEDIA": "Expedia", "AGODA": "Agoda", **AIRLINE_NAMES}
LAYOVER_CITY_ZH: dict[str, str] = {"TPE": "台北", "TSA": "台北松山", "KHH": "高雄", "RMQ": "台中", "ICN": "首爾仁川", "HND": "東京羽田", "NRT": "東京成田", "KIX": "大阪關西", "ITM": "大阪伊丹", "NGO": "名古屋", "KMQ": "小松", "TOY": "富山", "FUK": "福岡", "OKA": "沖繩", "CTS": "札幌"}
HUB_GROUP_MAP: dict[str, str] = {"NRT": "TYO", "HND": "TYO", "TYO": "TYO"}

def clean_text(val: Any) -> str:
    return str(val or "").replace("\u2014", "-").strip()

def canonical_carrier_code(raw: Any) -> str:
    txt = clean_text(raw)
    up, low = txt.upper(), txt.lower()
    if not txt:
        return ""
    if up in BANNED_CARRIERS or up in ELIGIBLE_CARRIERS:
        return up
    if up in SUBSIDIARY_TO_PARENT:
        return SUBSIDIARY_TO_PARENT[up]
    hit = DISPLAY_TO_CODE.get(low) or next((code for k, code in DISPLAY_TO_CODE.items() if len(k) >= 3 and k in low), "")
    return hit or (up if len(up) == 2 and up.isalnum() else "")

def resolve_official_airline_url(airline_or_code: Any, operating_airline: Any = "") -> str:
    for cand in (operating_airline, airline_or_code):
        if (code := canonical_carrier_code(cand)) in TW_CARRIERS:
            return OFFICIAL_AIRLINE_URLS[code]
    return next((OFFICIAL_AIRLINE_URLS[c] for cand in (airline_or_code, operating_airline) if (c := canonical_carrier_code(cand)) in OFFICIAL_AIRLINE_URLS), OFFICIAL_AIRLINE_URLS["CX"])

def validate_trip_dates(dep_date: str, ret_date: str | None = None) -> int:
    if not cfg.validate_window_date(dep_date) or (ret_date and not cfg.validate_window_date(ret_date)):
        raise ValueError(f"Date outside [{cfg.WINDOW_START}, {cfg.WINDOW_END}]: {dep_date}..{ret_date}")
    if ret_date is None:
        return 0
    if (nights := (date.fromisoformat(ret_date) - date.fromisoformat(dep_date)).days) <= 0:
        raise ValueError(f"Return date {ret_date} must follow {dep_date}")
    return nights

def build_kayak_url(path: str, fs_filter: str = "", domain: str = "kayak") -> str:
    host = "www.cheapflights.com.hk/flight-search" if domain == "cheapflights" else "www.kayak.com.hk/flights"
    return f"https://{host}/{path}/2adults/children-10-7?sort=price_a" + (f"&fs={fs_filter}" if fs_filter else "")

def build_clean_kayak_url(path: str, nonstop: bool = False) -> str:
    return build_kayak_url(path, "stops=0" if nonstop else "", domain="kayak")

def build_google_flights_url(out_dest: str, ret_orig: str, dep_date: str, ret_date: str = "", origin: str = cfg.ORIGIN) -> str:
    orig_zh, dest_zh = CITY_QUERY_ZH.get(origin, origin), CITY_QUERY_ZH.get(out_dest, out_dest)
    q_raw = f"{orig_zh} 去 {dest_zh} {dep_date} 至 {ret_date} 2位成人 2位兒童" if (ret_date and out_dest == ret_orig) else f"{orig_zh} 去 {dest_zh} {dep_date} 單程 2位成人 2位兒童"
    return f"https://www.google.com/travel/flights?hl=zh-HK&curr=HKD&q={quote(q_raw)}"

def _pb_bytes(field: int, data: bytes) -> bytes:
    def vi(n: int) -> bytes:
        out = bytearray()
        while n > 0x7F:
            out.append((n & 0x7F) | 0x80)
            n >>= 7
        return bytes([*out, n])
    return vi((field << 3) | 2) + vi(len(data)) + data

def build_gf_tfs_url(orig: str, dest: str, dep_date: str, ret_date: str = "", airlines: tuple[str, ...] = ()) -> str:
    def leg(o: str, d: str, dt: str) -> bytes:
        b = _pb_bytes(2, dt.encode()) + b"".join(_pb_bytes(6, a.encode()) for a in airlines)
        return b + _pb_bytes(13, b"\x08\x01" + _pb_bytes(2, o.encode())) + _pb_bytes(14, b"\x08\x01" + _pb_bytes(2, d.encode()))
    msg = b"\x08\x1c\x10\x02" + _pb_bytes(3, leg(orig, dest, dep_date)) + (_pb_bytes(3, leg(dest, orig, ret_date)) if ret_date else b"")
    msg += b"@\x01@\x01@\x02@\x02H\x01p\x01\x82\x01\x0b\x08\xff\xff\xff\xff\xff\xff\xff\xff\xff\x01\x98\x01" + (b"\x01" if ret_date else b"\x02")
    return f"https://www.google.com/travel/flights/search?tfs={base64.urlsafe_b64encode(msg).decode('ascii').rstrip('=')}&tfu=EgYIABAAGAA&hl=zh-HK&curr=HKD"

def resolve_provider(bo: dict[str, Any], providers: dict[str, Any], fallback: str = "Kayak HK") -> str:
    code = clean_text(bo.get("providerCode"))
    disp = clean_text((providers.get(code) or {}).get("displayName")) or PROVIDER_FALLBACKS.get(code.upper(), code or fallback)
    return "Kayak 分拆出票" if disp.lower() in ("split bookings", "multiple airlines", "mult") else disp

def select_trusted_kayak_option(res: dict[str, Any], providers: dict[str, Any], fallback: str = "Kayak HK") -> tuple[dict[str, Any], str] | None:
    for bo in sorted(res.get("bookingOptions") or [], key=lambda x: float(((x.get("fees") or {}).get("totalPrice") or {}).get("price") or 9e9)):
        if not ((bo.get("fees") or {}).get("totalPrice") or {}).get("price"):
            continue
        code, disp = clean_text(bo.get("providerCode")), resolve_provider(bo, providers, fallback)
        low_c, low_d = code.lower(), disp.lower()
        if any(bad in low_c or bad in low_d for bad in BANNED_TIER3_OTAS):
            continue
        ac = canonical_carrier_code(code) or canonical_carrier_code(disp)
        if ac not in BANNED_CARRIERS and (ac in ELIGIBLE_CARRIERS or any(t1 in low_c or t1 in low_d for t1 in TIER1_OTAS)):
            return bo, disp
    return None

def fmt_mins_compact(mins: int) -> str:
    hrs, rem = divmod(max(0, int(mins)), 60)
    return f"{hrs}h{rem:02d}m" if (hrs and rem) else (f"{hrs}h" if hrs else f"{rem}m")

def _split_iso_dt(iso_val: str, fallback_date: str = "") -> tuple[str, str]:
    raw = clean_text(iso_val)
    return (raw.split("T", 1)[0][:10], raw.split("T", 1)[1][:5]) if "T" in raw else (fallback_date, "")

def inspect_segment_fields(spec: dict[str, str]) -> dict[str, Any]:
    mkt_raw, flt_str, op_raw = spec["mkt"], spec["flt"], spec.get("op", "")
    mkt_code = canonical_carrier_code(mkt_raw) or clean_text(mkt_raw).upper()
    flt_int = int(flt_str) if flt_str.isdigit() else -1
    mkt_name = AIRLINE_NAMES.get(mkt_code, clean_text(mkt_raw) or mkt_code)
    if mkt_code == "CX" and 5000 <= flt_int <= 5999:
        op_code, op_name, op_flt, is_cs = "UO", "HK Express", f"UO{flt_int - 5000}", True
    elif op_raw:
        op_code = canonical_carrier_code(op_raw)
        op_name = AIRLINE_NAMES.get(op_code, clean_text(op_raw))
        is_cs, op_flt = ((op_code != mkt_code) if op_code else (op_name.lower() != mkt_name.lower())), ""
    else:
        op_code, op_name, op_flt, is_cs = mkt_code, mkt_name, "", False
    is_lcc = (op_code in LCC_CODES) or (not op_code and mkt_code in LCC_CODES)
    label = f"CX{flt_str} ({op_flt or 'UO'}執飛)" if (mkt_code == "CX" and op_code == "UO") else (f"{mkt_code}{flt_str} ({op_name if is_lcc else (op_code or op_name)}執飛)" if is_cs else f"{mkt_code}{flt_str}")
    return {"flight_no": f"{mkt_code}{flt_str}", "operating_flight_no": op_flt, "label": label, "marketing_code": mkt_code, "marketing_airline": mkt_name, "operating_code": op_code or mkt_code, "operating_airline": op_name, "is_codeshare": is_cs, "is_lcc": is_lcc, "origin": spec["origin"], "dest": spec["dest"], "dep_date": spec["dep_date"], "dep_time": spec["dep_time"], "arr_date": spec["arr_date"] or spec["dep_date"], "arr_time": spec["arr_time"]}

def assemble_timed_leg(segs: list[dict[str, Any]], fallback_date: str) -> dict[str, Any]:
    if not segs or any(elapsed_minutes(s, s) <= 0 for s in segs):
        raise ValueError("Missing or invalid segment times")
    transfers = [transfer_detail(left, right) for left, right in zip(segs, segs[1:])]
    layovers = [(left["dest"], right["origin"], t["minutes"], t["arrival_date"] != t["departure_date"])
                for left, right, t in zip(segs, segs[1:], transfers)]
    if any(a != b or minutes < 0 for a, b, minutes, _ in layovers):
        raise ValueError("Disconnected segment times or airports")
    leg = assemble_leg_from_segments(segs, elapsed_minutes(segs[0], segs[-1]), layovers, fallback_date)
    return {**leg, "taiwan_transfers": [t for t in transfers if t["airport"] in TAIWAN_AIRPORTS]}


def booking_ticket(leg: dict[str, Any], url: str) -> dict[str, Any]:
    return {"origin": leg["origin"], "destination": leg["dest"], "departure_date": leg["dep_date"],
            "departure_time": leg["dep_time"], "arrival_date": leg["arr_date"], "arrival_time": leg["arr_time"],
            "flight_numbers": leg["flight_numbers"], "url": url,
            "baggage_status": leg.get("baggage_status", "unknown"),
            "baggage_estimate_evidence": leg.get("baggage_estimate_evidence")}


def assemble_leg_from_segments(segs: list[dict[str, Any]], total_mins: int, layovers: list[tuple[str, str, int, bool]], fallback_date: str = "") -> dict[str, Any]:
    lay_airports, lay_details, lay_descs = [], [], []
    for ap1, ap2, mins, is_ov in layovers:
        ap_tag, city_zh, dur_s = (ap1 if ap1 == ap2 else f"{ap1}/{ap2}"), LAYOVER_CITY_ZH.get(ap1, ap1), fmt_mins_compact(mins)
        lay_airports.append(ap_tag)
        lay_details.append((ap_tag, mins, is_ov))
        suf = " (台灣過夜)" if (ap1 == ap2 and ap1 in TAIWAN_AIRPORTS and is_ov) else ""
        lay_descs.append(f"經{city_zh} {ap1} 轉機 {dur_s}{suf}" if ap1 == ap2 else f"經{city_zh} {ap1}轉{ap2} 換機場 {dur_s}")
    is_cs, is_lcc = any(s["is_codeshare"] for s in segs), any(s["is_lcc"] for s in segs)
    all_fsc = all((s["operating_airline"] in FSC_CARRIERS) and not s["is_lcc"] for s in segs)
    if any(s["marketing_code"] == "CX" and s["operating_code"] == "UO" for s in segs):
        disp, op_air, p_code = "國泰聯營 (HK Express 執飛)", "HK Express", "CX"
    elif is_cs and is_lcc:
        ls = next(s for s in segs if s["is_lcc"])
        disp, op_air, p_code = f"{ls['marketing_airline']}聯營 ({ls['operating_airline']} 執飛)", ls["operating_airline"], ls["marketing_code"]
    else:
        disp, p_code = segs[0]["marketing_airline"], segs[0]["marketing_code"]
        op_air = next((s["operating_airline"] for s in segs if s["is_lcc"]), segs[0]["operating_airline"])
    dep_d, arr_d = segs[0]["dep_date"] or fallback_date, segs[-1]["arr_date"] or segs[0]["dep_date"] or fallback_date
    offset = max(0, (date.fromisoformat(arr_d) - date.fromisoformat(dep_d)).days) if (dep_d and arr_d) else 0
    hrs, rem = divmod(max(0, int(total_mins)), 60)
    return {"origin": segs[0]["origin"], "dest": segs[-1]["dest"], "airline": disp, "airline_display": disp, "primary_code": p_code, "carrier_codes": [c for s in segs for c in (s["marketing_code"], s["operating_code"]) if c], "marketing_airline": segs[0]["marketing_airline"], "operating_airline": op_air, "is_codeshare": is_cs, "is_lcc_operated": is_lcc, "all_fsc_operated": all_fsc, "flight_numbers": "+".join(s["label"] for s in segs), "dep_date": dep_d, "dep_time": segs[0]["dep_time"], "arr_date": arr_d, "arr_time": segs[-1]["arr_time"], "arr_day_offset": offset, "duration": f"{hrs}h {rem:02d}m", "stops": max(0, len(segs) - 1), "layover_airports": lay_airports, "layover_details": lay_details, "max_layover_mins": max((m for _, m, _ in lay_details), default=0), "layover_zh": "直航" if len(segs) == 1 else " + ".join(lay_descs)}

def extract_leg_meta(leg_ref: dict[str, Any], payload: dict[str, Any], fallback_date: str = "") -> dict[str, Any]:
    leg = payload["legs"][str(leg_ref["id"])]
    seg_refs, airlines_map = leg.get("segments") or [], payload.get("airlines") or {}
    segs, raw_segs = [], [payload["segments"][sr["id"]] for sr in seg_refs]
    for rs in raw_segs:
        mc, info = clean_text(rs.get("airline")).upper(), airlines_map.get(clean_text(rs.get("airline")).upper())
        m_raw = mc if mc in AIRLINE_NAMES else (clean_text(info.get("name")) if isinstance(info, dict) and info.get("name") else mc)
        dd, dt = _split_iso_dt(str(rs.get("departure") or ""), fallback_date)
        ad, at = _split_iso_dt(str(rs.get("arrival") or ""), dd)
        op = clean_text(rs.get("operationalAirline") or rs.get("operatingAirline") or rs.get("operationalDisplay"))
        segs.append(inspect_segment_fields({"mkt": m_raw, "flt": clean_text(rs.get("flightNumber")), "op": op, "origin": clean_text(rs.get("origin")), "dest": clean_text(rs.get("destination")), "dep_date": dd, "dep_time": dt, "arr_date": ad, "arr_time": at}))
    try:
        return assemble_timed_leg(segs, fallback_date)
    except ValueError:
        return {"stops": 99}

def is_leg_routing_allowed(leg: dict[str, Any]) -> bool:
    codes = {canonical_carrier_code(c) for c in leg.get("carrier_codes", []) if c}
    codes.update(filter(None, (canonical_carrier_code(leg.get("marketing_airline")), canonical_carrier_code(leg.get("operating_airline")))))
    if not codes or (codes & BANNED_CARRIERS) or not codes.issubset(ELIGIBLE_CARRIERS) or leg["stops"] > 2:
        return False
    for ap, mins, is_ov in leg.get("layover_details", []):
        if "/" in ap or ap in BANNED_LAYOVER_AIRPORTS or ap == cfg.ORIGIN:
            return False
        if ap == "ICN" and (not (75 <= mins <= 300) or is_ov):
            return False
        if ap in TAIWAN_AIRPORTS and not (50 <= mins <= 1200):
            return False
        if ap in JAPAN_LAYOVER_AIRPORTS and not (50 <= mins <= 360):
            return False
        if ap != "ICN" and ap not in TAIWAN_AIRPORTS and ap not in JAPAN_LAYOVER_AIRPORTS:
            return False
    return True

def finalize_leg(leg_base: dict[str, Any], bag_inc: bool, addon_hkd: int, provider: str, bag_status: str | None = None) -> dict[str, Any]:
    clean_leg = {k: v for k, v in leg_base.items() if k not in ("carrier_codes", "layover_details")}
    status = bag_status or ("included" if bag_inc else ("estimated" if addon_hkd else "unknown"))
    return {**clean_leg, "baggage_included": bag_inc, "baggage_addon_hkd": addon_hkd, "ota_provider": provider,
            "baggage_status": status, "baggage_estimate_evidence": baggage_estimate_evidence(leg_base) if status == "estimated" else None,
            "taiwan_transfer_minutes": [m for ap, m, _ in leg_base.get("layover_details", []) if ap in TAIWAN_AIRPORTS],
            "taiwan_crosses_midnight": any(overnight for ap, _, overnight in leg_base.get("layover_details", []) if ap in TAIWAN_AIRPORTS)}

def build_deal_record(out_leg: dict[str, Any], ret_leg: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    base_4pax, addon, bag_inc = int(meta["base_4pax"]), int(meta["addon"]), bool(meta["bag_inc"])
    dep_date, ret_date, p_tag = str(meta["dep_date"]), str(meta["ret_date"]), str(meta["period_tag"])
    out_arr, ret_arr = str(out_leg.get("arr_date") or dep_date), str(ret_leg.get("arr_date") or ret_date)
    max_lay = max(int(out_leg.get("max_layover_mins") or 0), int(ret_leg.get("max_layover_mins") or 0))
    all_aps = [*out_leg.get("layover_airports", []), *ret_leg.get("layover_airports", [])]
    tw_minutes = [*out_leg.get("taiwan_transfer_minutes", []), *ret_leg.get("taiwan_transfer_minutes", [])]
    bag_statuses = [leg.get("baggage_status", "unknown") for leg in (out_leg, ret_leg)]
    bag_status = "unknown" if "unknown" in bag_statuses else ("included" if bag_inc else "estimated")
    tw_ov = bool(meta.get("taiwan_sleepover")) or any(leg.get("taiwan_crosses_midnight") for leg in (out_leg, ret_leg))
    if not tw_minutes:
        tw_ov |= any(a in TAIWAN_AIRPORTS for a in all_aps) and max_lay > 360
    transit_cat, tw_sleep = ("direct", False) if (out_leg["stops"] == 0 and ret_leg["stops"] == 0 and not tw_ov) else (("taiwan_overnight", True) if tw_ov else ("short_transit", False))
    ret_next_day, long_trap = bool(ret_arr > ret_date), (False if (tw_sleep or tw_minutes) else bool(max_lay > 360))
    if tw_sleep or tw_minutes:
        tw_cut = "2027-01-03" if (p_tag.startswith("xmas_") or "2027-01-01" <= ret_date <= "2027-01-05") else (date.fromisoformat(ret_date) + timedelta(days=1)).isoformat()
        safe_arr = safe_jan3 = bool(ret_arr <= tw_cut)
    else:
        safe_arr = bool(not ret_next_day and not long_trap)
        safe_jan3 = bool(ret_arr <= "2027-01-03" and not long_trap) if "2027-01-01" <= ret_date <= "2027-01-05" else (bool(ret_arr <= "2027-01-03" and safe_arr) if p_tag.startswith("xmas_") else safe_arr)
    lay_zh = "來回直航" if (out_leg["stops"] == 0 and ret_leg["stops"] == 0) else (f"去程直航 · 回程{ret_leg['layover_zh']}" if out_leg["stops"] == 0 else (f"去程{out_leg['layover_zh']} · 回程直航" if ret_leg["stops"] == 0 else f"去程{out_leg['layover_zh']} · 回程{ret_leg['layover_zh']}"))
    bag_zh = "已確認票價包括家庭2件20kg寄艙" if bag_inc else f"{'未包寄艙·單程需加購' if bool(out_leg.get('baggage_included')) != bool(ret_leg.get('baggage_included')) else '未包寄艙'} (計埋家庭2件20kg估算 +HK${addon:,})"
    if bag_status == "unknown":
        bag_zh = "寄艙費未能確認"
    return {
        "flight_integrity_version": 2,
        "taiwan_transfers": [*out_leg.get("taiwan_transfers", []), *ret_leg.get("taiwan_transfers", [])],
        "booking_tickets": meta.get("booking_tickets") or [
            booking_ticket(out_leg, meta["out_url"]), booking_ticket(ret_leg, meta["ret_url"]),
        ],
        "booking_type": meta.get("booking_type", "through_ticket" if meta["trip_type"] == "round_trip" else "separate_tickets"),
        "taiwan_transfer_minutes": tw_minutes,
        "taiwan_transfer_preferred": not any(a in TAIWAN_AIRPORTS for a in all_aps) or bool(tw_minutes and all(map(taiwan_transfer_preferred, tw_minutes))),
        "baggage_status": bag_status, "baggage_cost_known": bag_status != "unknown",
        "trip_type": meta["trip_type"], "origin": cfg.ORIGIN, "outbound_dest": out_leg["dest"], "return_origin": ret_leg["origin"],
        "outbound_date": dep_date, "return_date": ret_date, "outbound_arrival_date": out_arr, "return_arrival_date": ret_arr,
        "nights": meta["nights"], "period_tag": p_tag, "outbound_airline": out_leg["airline_display"], "return_airline": ret_leg["airline_display"],
        "outbound_operating_airline": out_leg["operating_airline"], "return_operating_airline": ret_leg["operating_airline"],
        "is_codeshare": bool(out_leg["is_codeshare"] or ret_leg["is_codeshare"]), "outbound_is_codeshare": bool(out_leg["is_codeshare"]), "return_is_codeshare": bool(ret_leg["is_codeshare"]),
        "outbound_flight_numbers": out_leg["flight_numbers"], "return_flight_numbers": ret_leg["flight_numbers"],
        "outbound_dep_time": out_leg["dep_time"], "outbound_arr_time": out_leg["arr_time"], "outbound_arr_day_offset": out_leg["arr_day_offset"],
        "return_dep_time": ret_leg["dep_time"], "return_arr_time": ret_leg["arr_time"], "return_arr_day_offset": ret_leg["arr_day_offset"],
        "outbound_stops": out_leg["stops"], "return_stops": ret_leg["stops"], "outbound_duration": out_leg["duration"], "return_duration": ret_leg["duration"],
        "outbound_layover_airports": out_leg["layover_airports"], "return_layover_airports": ret_leg["layover_airports"],
        "outbound_layover_zh": out_leg["layover_zh"], "return_layover_zh": ret_leg["layover_zh"],
        "max_layover_mins": max_lay, "layover_zh": lay_zh, "transit_category": transit_cat, "taiwan_sleepover": tw_sleep,
        "return_next_day_arrival": ret_next_day, "long_layover_trap": long_trap, "school_safe_arrival": safe_arr, "school_safe_jan3": safe_jan3,
        "ota_provider": meta["ota_provider"], "per_person_hkd": round(base_4pax / 4, 2), "total_4pax_base_hkd": base_4pax,
        "baggage_included": bag_inc, "baggage_note_zh": bag_zh, "baggage_detail": "Checked baggage cost unconfirmed." if bag_status == "unknown" else meta["bag_detail"], "est_family_baggage_addon_hkd": addon,
        "all_in_total_4pax_hkd": None if bag_status == "unknown" else base_4pax + addon,
        "true_total_4pax_hkd": base_4pax + addon, "source_name": meta["source_name"], "booking_url": meta["booking_url"],
        "outbound_booking_url": meta["out_url"], "return_booking_url": meta["ret_url"],
        "official_airline_url": resolve_official_airline_url(out_leg.get("primary_code") or out_leg["airline_display"], out_leg["operating_airline"]),
        "return_official_airline_url": resolve_official_airline_url(ret_leg.get("primary_code") or ret_leg["airline_display"], ret_leg["operating_airline"]),
        "google_flights_url": meta.get("google_flights_url") or build_google_flights_url(out_leg["dest"], ret_leg["origin"], dep_date, ret_date),
        "price_verified": str(meta.get("price_verified") or ""), "outbound_leg": out_leg, "return_leg": ret_leg, "scraped_at": meta["scraped_at"],
    }

def quote_price_known(deal: dict[str, Any]) -> bool:
    return deal.get("baggage_cost_known") is not False and deal.get("true_total_4pax_hkd") is not None


def filter_routing_and_korea_deals(deals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    direct_min: dict[tuple[str, str, str], int] = {}
    for d in deals:
        if d.get("transit_category") == "direct" and quote_price_known(d):
            k = (d["period_tag"], d["outbound_dest"], d["return_origin"])
            direct_min[k] = min(direct_min.get(k, 999999), int(d["true_total_4pax_hkd"]))
    kept: list[dict[str, Any]] = []
    for d in deals:
        if int(d.get("true_total_4pax_hkd") or 0) > 65000:
            continue
        aps = set(d.get("outbound_layover_airports", [])) | set(d.get("return_layover_airports", []))
        if any("/" in a or a in BANNED_LAYOVER_AIRPORTS for a in aps):
            continue
        if any(minutes > 1200 for minutes in d.get("taiwan_transfer_minutes", [])):
            continue
        if not (aps & TAIWAN_AIRPORTS) and int(d.get("max_layover_mins") or 0) > 360:
            continue
        if quote_price_known(d) and "ICN" in aps and d["outbound_dest"] not in REGIONAL_HUBS and d["return_origin"] not in REGIONAL_HUBS:
            if (dm := direct_min.get((d["period_tag"], d["outbound_dest"], d["return_origin"]))) is not None and int(d["true_total_4pax_hkd"]) >= dm:
                continue
        kept.append(d)
    return kept

def compute_route_medians(all_deals: list[dict[str, Any]]) -> dict[str, float]:
    buckets: dict[str, list[float]] = {}
    for deal in all_deals:
        if not quote_price_known(deal):
            continue
        buckets.setdefault(HUB_GROUP_MAP.get(deal["outbound_dest"], deal["outbound_dest"]), []).append(float(deal["true_total_4pax_hkd"]))
    return {group: round(float(median(vals)), 2) for group, vals in buckets.items() if vals}

def score_deal(deal: dict[str, Any], route_medians: dict[str, float]) -> dict[str, Any]:
    if not quote_price_known(deal):
        return {**deal, "route_median_4pax_hkd": None, "discount_vs_median_pct": None, "deep_value_score": 0.0}
    route_med = route_medians.get(HUB_GROUP_MAP.get(deal["outbound_dest"], deal["outbound_dest"]), float(deal["true_total_4pax_hkd"]))
    true_total = float(deal["true_total_4pax_hkd"])
    discount_pct = round((route_med - true_total) / route_med * 100.0, 1) if route_med > 0 else 0.0
    max_stops = max(int(deal["outbound_stops"]), int(deal["return_stops"]))
    nd_pen = 0.0 if (deal.get("taiwan_sleepover") and deal.get("school_safe_arrival")) else (25.0 if deal.get("return_next_day_arrival") else 0.0)
    lay_pen = 0.0 if deal.get("taiwan_sleepover") else (35.0 if deal.get("long_layover_trap") else 0.0)
    score = max(0.0, min(55.0, (discount_pct + 10.0) * 1.1)) + max(0.0, min(25.0, (26000.0 - true_total) / 600.0)) + (15.0 if max_stops == 0 else (5.0 if max_stops == 1 else 0.0)) + (5.0 if deal["baggage_included"] else 0.0) - nd_pen - lay_pen
    deal.update({"route_median_4pax_hkd": route_med, "discount_vs_median_pct": discount_pct, "deep_value_score": round(max(0.0, min(100.0, score)), 1)})
    return deal

def assign_deal_ids(deals: list[dict[str, Any]], start_idx: int = 1) -> list[dict[str, Any]]:
    code_map = {"round_trip": "RT", "split_mixed_airline": "MIX", "split_open_jaw": "OJ"}
    for deal in deals:
        identity = [deal.get(key) for key in ("outbound_dest", "return_origin", "outbound_date", "return_date",
                    "outbound_flight_numbers", "return_flight_numbers", "booking_type", "ota_provider")]
        suffix = hashlib.sha256(repr(identity).encode()).hexdigest()[:16]
        deal["deal_id"] = f"FLT-{deal['outbound_dest']}-{deal['outbound_date'].replace('-', '')}-{code_map[deal['trip_type']]}-{suffix}"
    return deals

def _deal_tw_codes(deal: dict[str, Any]) -> list[str]:
    flts = f"{deal.get('outbound_flight_numbers', '')}+{deal.get('return_flight_numbers', '')}"
    codes = {canonical_carrier_code(m) for m in re.findall(r"\b([A-Z0-9]{2})\d{1,4}\b", flts)}
    codes.update(canonical_carrier_code(deal.get(f)) for f in ("outbound_operating_airline", "return_operating_airline", "outbound_airline", "return_airline"))
    return sorted(codes & TW_CARRIERS)

def _add_if_new(selected: list[dict[str, Any]], seen_sig: set[tuple[Any, ...]], deal: dict[str, Any]) -> bool:
    u17 = quote_price_known(deal) and int(deal.get("true_total_4pax_hkd") or 999999) <= 17000
    base = (deal["trip_type"], deal["outbound_dest"], deal["return_origin"], deal["outbound_date"], deal["return_date"], deal["outbound_airline"], deal["return_airline"], deal["transit_category"], deal["school_safe_arrival"], deal.get("taiwan_transfer_preferred"), quote_price_known(deal))
    sig = (*base, deal["outbound_flight_numbers"], deal["return_flight_numbers"]) if u17 else base
    if sig not in seen_sig:
        seen_sig.add(sig)
        selected.append(deal)
        return True
    return False

def _select_for_period(scored_deals: list[dict[str, Any]], seen_sig: set[tuple[Any, ...]], cap: int) -> list[dict[str, Any]]:
    ordered = sorted(scored_deals, key=lambda d: (not d["school_safe_arrival"], d["true_total_4pax_hkd"], -d["deep_value_score"]))
    unknown = [d for d in ordered if not quote_price_known(d)]
    ordered = [d for d in ordered if quote_price_known(d)]
    selected, over_selected, seen_slots, over_cap = [], [], set(), max(48, cap)
    u17_grp: dict[tuple[Any, ...], int] = {}
    for d in ordered:
        if d["school_safe_arrival"] and d["school_safe_jan3"] and int(d["true_total_4pax_hkd"]) <= 17000:
            is_xmas = str(d.get("period_tag") or "").startswith("xmas_")
            band = "dir" if d["transit_category"] == "direct" else ("play" if (d.get("taiwan_sleepover") and int(d.get("max_layover_mins") or 0) >= 720) else d["transit_category"])
            tws = tuple(_deal_tw_codes(d))
            csig = ("TW", *tws) if tws else ("O", d["outbound_airline"], d["return_airline"])
            gk = (d["trip_type"], d["outbound_dest"], d["return_origin"], band, csig, d.get("taiwan_transfer_preferred"))
            lim = 3 if is_xmas else 2
            if d.get("price_verified") == "gf_step2_rt_live" or u17_grp.get(gk, 0) < lim:
                if _add_if_new(selected, seen_sig, d):
                    u17_grp[gk] = u17_grp.get(gk, 0) + 1
    over_pool = [d for d in ordered if int(d["true_total_4pax_hkd"]) > 17000]
    for d in over_pool:
        for tc in (_deal_tw_codes(d) if d["school_safe_arrival"] else ()):
            tk = ("tw_hub_cat", tc, d["outbound_dest"], d["return_origin"], d["transit_category"])
            if tk not in seen_slots and len(over_selected) < over_cap and _add_if_new(over_selected, seen_sig, d):
                seen_slots.add(tk)
                break
    for d in over_pool:
        cc = canonical_carrier_code(d["outbound_leg"].get("primary_code") or d["outbound_airline"])
        p_keys = (
            (d["outbound_dest"] in ("KMQ", "TOY") or d["return_origin"] in ("KMQ", "TOY"), ("hk", d["trip_type"], d["outbound_dest"], d["return_origin"], cc, d["transit_category"])),
            (d["transit_category"] == "taiwan_overnight" and d["school_safe_arrival"], ("tw", d["outbound_dest"], d["return_origin"], cc)),
            ("ICN" in (*d["outbound_layover_airports"], *d["return_layover_airports"]), ("icn", d["outbound_dest"], d["return_origin"], cc)),
            (d["trip_type"] == "round_trip", ("hcc", d["outbound_dest"], cc, d["transit_category"])), (d["trip_type"] == "split_open_jaw" and d["school_safe_arrival"], ("oj", d["outbound_dest"], d["return_origin"])),
        )
        for cond, key in p_keys:
            if cond and key not in seen_slots and len(over_selected) < over_cap and _add_if_new(over_selected, seen_sig, d):
                seen_slots.add(key)
                break
    for d in over_pool:
        if len(over_selected) >= over_cap:
            break
        _add_if_new(over_selected, seen_sig, d)
    unknown_selected: list[dict[str, Any]] = []
    for d in unknown:
        if len(unknown_selected) >= cap:
            break
        _add_if_new(unknown_selected, seen_sig, d)
    return [*selected, *over_selected[:over_cap], *unknown_selected]

def select_diverse_deals(scored_deals: list[dict[str, Any]], all_tags: tuple[str, ...], xmas_tags: set[str]) -> list[dict[str, Any]]:
    seen_sig, combined, cap_map = set(), [], {"xmas_23dec_03jan": 112, "xmas_23dec_02jan": 74}
    for tag in all_tags:
        if bucket := [d for d in scored_deals if d.get("period_tag") == tag]:
            combined.extend(_select_for_period(bucket, seen_sig, cap_map.get(tag, 52 if tag in xmas_tags else 36)))
    combined.sort(key=lambda d: (-d["deep_value_score"], d["true_total_4pax_hkd"]))
    return assign_deal_ids(combined, start_idx=1)
