"""Live Google Flights HK (zh-HK, HKD, 2A+2C) scraper across 11 Japan hubs and all 4 Taiwan carriers."""
from __future__ import annotations
import argparse
import asyncio
from datetime import date, datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import sys
from typing import Any
from playwright.async_api import Error as PlaywrightError, Page, Response, async_playwright

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from scrapers import config as cfg, flight_meta as fm

logger = logging.getLogger(__name__)
CAPTCHA_MARKERS = ("captcha-form", "g-recaptcha", "verify you are human", "unusual traffic from your computer")
TW_SLEEP_HUBS: tuple[str, ...] = ("KMQ", "TOY", "NGO", "NRT", "HND", "KIX", "FUK", "CTS", "OKA", "SDJ")
TW_MAIN_HUBS: tuple[str, ...] = ("NRT", "HND", "KIX", "NGO", "FUK", "OKA", "KMQ", "CTS")
KHH_HUBS: tuple[str, ...] = ("NRT", "KIX", "NGO", "FUK", "OKA")
TW_GWS: tuple[str, ...] = ("TPE", "KHH")
TW_OJ_PAIRS: tuple[tuple[str, str], ...] = (
    ("NGO", "KMQ"), ("KMQ", "NGO"), ("NGO", "NRT"), ("NGO", "HND"), ("NRT", "NGO"), ("HND", "NGO"),
    ("KIX", "NGO"), ("NGO", "KIX"), ("KIX", "KMQ"), ("KMQ", "KIX"), ("KIX", "TAK"), ("TAK", "KIX"),
    ("KIX", "FUK"), ("FUK", "KIX"), ("NRT", "HND"), ("HND", "NRT"), ("KMQ", "NRT"), ("KMQ", "HND"), ("NRT", "KMQ"), ("HND", "KMQ"),
)
IT_HUBS: tuple[str, ...] = ("NRT", "HND", "NGO", "KIX", "KMQ", "FUK", "OKA", "CTS", "SDJ")
OFFPEAK_OJ_HUBS: tuple[str, ...] = ("HND", "NRT", "NGO", "KIX", "KMQ", "TOY", "FUK", "TAK")
TW_FSC: tuple[str, ...] = ("CI", "BR", "JX")
TW_ALL4: tuple[str, ...] = ("CI", "BR", "JX", "IT")

def resolve_chrome_exe() -> str | None:
    candidates = (
        os.environ.get("PLAYWRIGHT_CHROMIUM_PATH", ""), r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Users\User\AppData\Local\ms-playwright\chromium-1255\chrome-win64\chrome.exe",
        r"C:\Users\User\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe",
    )
    return next((c for c in candidates if c and Path(c).exists()), None)

def _fmt_hm(tm: Any) -> str:
    return f"{int(tm[0] or 0):02d}:{int(tm[1] or 0) if len(tm) >= 2 else 0:02d}" if isinstance(tm, list) and tm else "00:00"

def _fmt_ymd(dt_arr: Any, fallback: str = "") -> str:
    return f"{dt_arr[0]:04d}-{dt_arr[1]:02d}-{dt_arr[2]:02d}" if (isinstance(dt_arr, list) and len(dt_arr) >= 3 and all(isinstance(x, int) for x in dt_arr[:3])) else fallback

def _iter_itinerary_nodes(node: Any) -> list[list[Any]]:
    found, stack = [], [node]
    while stack:
        cur = stack.pop()
        if not isinstance(cur, list) or not cur:
            continue
        is_itin = (
            len(cur) >= 2 and isinstance(cur[0], list) and len(cur[0]) >= 10
            and isinstance(cur[0][2], list) and cur[0][2] and isinstance(cur[0][2][0], list)
            and len(cur[0][2][0]) >= 23 and isinstance(cur[1], list) and cur[1]
            and isinstance(cur[1][0], list) and len(cur[1][0]) >= 2 and isinstance(cur[1][0][1], int | float)
        )
        if is_itin:
            found.append(cur)
        else:
            stack.extend(x for x in cur if isinstance(x, list))
    return found

def _extract_trees(html: str, rpc_texts: list[str]) -> list[list[Any]]:
    nodes, decoder, pos = [], json.JSONDecoder(), 0
    while (idx := html.find("AF_initDataCallback(", pos)) >= 0:
        d_idx, pos = html.find("data:", idx), idx + 20
        if 0 < d_idx <= idx + 650:
            try:
                arr, _ = decoder.raw_decode(html, d_idx + 5)
                nodes.extend(_iter_itinerary_nodes(arr))
            except ValueError:
                continue
    for body in rpc_texts:
        for line in body.splitlines():
            s_line = line.strip()
            if not s_line.startswith("[["):
                continue
            try:
                outer = json.loads(s_line)
            except ValueError:
                continue
            if not isinstance(outer, list):
                continue
            for chunk in outer:
                inner = chunk[2] if (isinstance(chunk, list) and len(chunk) > 2) else None
                if isinstance(inner, str) and inner:
                    try:
                        nodes.extend(_iter_itinerary_nodes(json.loads(inner)))
                    except ValueError:
                        continue
    return nodes

def _parse_gf_itinerary(item: list[Any], fallback_date: str) -> tuple[dict[str, Any], int] | None:
    flt, price_raw = item[0], round(float(item[1][0][1]))
    if price_raw <= 0:
        return None
    segs: list[dict[str, Any]] = []
    for sr in flt[2]:
        if not isinstance(sr, list) or len(sr) < 23 or not isinstance(sr[22], list):
            return None
        c_info, dep_d = sr[22], _fmt_ymd(sr[20], fallback_date)
        mkt_label = fm.clean_text(c_info[0]) or fm.clean_text(c_info[3] if len(c_info) > 3 else "")
        op_raw = fm.clean_text(sr[2]) if len(sr) > 2 and sr[2] else ""
        segs.append(fm.inspect_segment_fields({"mkt": mkt_label, "flt": fm.clean_text(c_info[1]), "op": op_raw, "origin": fm.clean_text(sr[3]), "dest": fm.clean_text(sr[6]), "dep_date": dep_d, "dep_time": _fmt_hm(sr[8]), "arr_date": _fmt_ymd(sr[21], dep_d), "arr_time": _fmt_hm(sr[10])}))
    raw_lays = flt[13] if (len(flt) > 13 and isinstance(flt[13], list)) else []
    layovers: list[tuple[str, str, int, bool]] = []
    for idx in range(len(segs) - 1):
        rl = raw_lays[idx] if idx < len(raw_lays) and isinstance(raw_lays[idx], list) else []
        mins = int(rl[0]) if (rl and isinstance(rl[0], int | float)) else 0
        if mins <= 0:
            mins = max(0, int((datetime.fromisoformat(f"{segs[idx + 1]['dep_date']}T{segs[idx + 1]['dep_time']}:00") - datetime.fromisoformat(f"{segs[idx]['arr_date']}T{segs[idx]['arr_time']}:00")).total_seconds() // 60))
        flags = rl[3] if (len(rl) > 3 and isinstance(rl[3], list)) else []
        layovers.append((segs[idx]["dest"], segs[idx + 1]["origin"], mins, bool(segs[idx]["arr_date"] != segs[idx + 1]["dep_date"] or (3 in flags))))
    total_mins = int(flt[9] or 0) if len(flt) > 9 and isinstance(flt[9], int | float) else 0
    leg_base = fm.assemble_leg_from_segments(segs, total_mins, layovers, fallback_date)
    if not fm.is_leg_routing_allowed(leg_base):
        return None
    bag_inc, addon = fm.compute_leg_baggage(leg_base, "INCLUDED" if leg_base["all_fsc_operated"] else "FEE")
    return fm.finalize_leg(leg_base, bag_inc, addon, fm.AIRLINE_NAMES.get(leg_base["primary_code"], leg_base["marketing_airline"])), price_raw

async def _is_gf_captcha(page: Page) -> bool:
    if "/sorry/" in page.url.lower():
        return True
    try:
        return (await page.locator("#captcha-form").count()) > 0
    except PlaywrightError:
        return False

async def _query_gf_page(page: Page, url: str, expected_date: str, expand_more: bool = False) -> tuple[list[tuple[dict[str, Any], int]], str]:
    rpc_texts: list[str] = []

    async def on_resp(resp: Response) -> None:
        if "GetShoppingResults" in resp.url and resp.status == 200:
            try:
                rpc_texts.append(await resp.text())
            except PlaywrightError as exc:
                logger.debug("Ignored RPC body error: %s", exc)

    page.on("response", on_resp)
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        if await _is_gf_captcha(page):
            return [], "BLOCKED_CAPTCHA"
        nodes: list[list[Any]] = []
        for tick in range(14):
            await page.wait_for_timeout(360)
            if await _is_gf_captcha(page):
                return [], "BLOCKED_CAPTCHA"
            if any(len(t) > 45000 for t in rpc_texts) or (tick >= 6 and rpc_texts):
                await page.wait_for_timeout(320)
                break
            if tick >= 5 and not rpc_texts:
                b_txt = await page.evaluate("() => (document.body && document.body.innerText) ? document.body.innerText.slice(0, 600) : ''")
                if "unusual traffic" in b_txt.lower() or "異常流量" in b_txt:
                    return [], "BLOCKED_CAPTCHA"
                if "找不到任何結果" in b_txt or "沒有符合" in b_txt:
                    return [], "EMPTY"
        html_end = await page.evaluate("() => document.documentElement ? document.documentElement.outerHTML : ''")
        nodes = _extract_trees(html_end, rpc_texts)
        if expand_more:
            for sel in ('button[aria-label*="更多航班"]', "li.zISZ5c"):
                if await page.locator(sel).count() > 0:
                    try:
                        await page.locator(sel).first.click(timeout=1200)
                        await page.wait_for_timeout(750)
                        html_exp = await page.evaluate("() => document.documentElement ? document.documentElement.outerHTML : ''")
                        nodes = _extract_trees(html_exp, rpc_texts)
                        break
                    except PlaywrightError as exc:
                        logger.debug("Expand skipped (%s): %s", sel, exc)
        parsed: dict[tuple[str, str, str], tuple[dict[str, Any], int]] = {}
        for node in nodes:
            if (item := _parse_gf_itinerary(node, expected_date)) is not None:
                sig = (item[0]["flight_numbers"], item[0]["dep_date"], item[0]["arr_date"])
                if sig not in parsed or item[1] < parsed[sig][1]:
                    parsed[sig] = item
        return list(parsed.values()), "OK"
    except PlaywrightError as exc:
        logger.warning("GF nav failed (%s): %s", url[:90], exc)
        return [], "ERROR"
    finally:
        page.remove_listener("response", on_resp)

def _to_ow_entry(leg: dict[str, Any], base_hkd: int, travel_date: str, gf_url: str) -> dict[str, Any]:
    addon = int(leg["baggage_addon_hkd"])
    return {"date": travel_date, "leg": leg, "stops": leg["stops"], "total_4pax_base_hkd": base_hkd, "baggage_included": bool(leg["baggage_included"]), "addon_hkd": addon, "true_4pax_hkd": base_hkd + addon, "provider": leg["ota_provider"], "booking_url": gf_url, "source_label": "Google Flights HK"}

def _best_per_carrier(legs: list[dict[str, Any]], per_c: int = 2) -> list[dict[str, Any]]:
    counts, out = {}, []
    for item in sorted(legs, key=lambda x: x["true_4pax_hkd"]):
        c = item["leg"]["primary_code"]
        if counts.get(c, 0) < per_c:
            counts[c] = counts.get(c, 0) + 1
            out.append(item)
    return out

def _match_rt_deals(rt_items: list[tuple[dict[str, Any], int, str]], ow_out: list[dict[str, Any]], ow_ret: list[dict[str, Any]], ctx_info: dict[str, str]) -> list[dict[str, Any]]:
    if not ow_ret:
        return []
    hub, dep, ret, period_tag, scraped_at = ctx_info["hub"], ctx_info["dep"], ctx_info["ret"], ctx_info["tag"], ctx_info["ts"]
    nights, def_gf = fm.validate_trip_dates(dep, ret), fm.build_google_flights_url(hub, hub, dep, ret)
    out_by_flt, deals = {x["leg"]["flight_numbers"]: x for x in ow_out}, []
    safe_cut = "2027-01-03" if "2027-01-01" <= ret <= "2027-01-05" else ret
    all_safe_rets = sorted([r for r in ow_ret if r["leg"]["origin"] == hub and r["leg"]["dest"] == cfg.ORIGIN and r["leg"]["arr_date"] <= safe_cut], key=lambda r: r["true_4pax_hkd"])
    for out_leg, rt_base, s_url in rt_items:
        if out_leg["origin"] != cfg.ORIGIN or out_leg["dest"] != hub:
            continue
        p_code, ow_hit = out_leg["primary_code"], out_by_flt.get(out_leg["flight_numbers"])
        gf_url = s_url if (s_url and "/search?tfs=" not in s_url) else def_gf
        out_codes = {fm.canonical_carrier_code(tok.split("(")[0][:2]) for tok in out_leg["flight_numbers"].split("+")} | {p_code}
        same_rets = sorted([r for r in ow_ret if r["leg"]["origin"] == hub and r["leg"]["dest"] == cfg.ORIGIN and r["leg"]["primary_code"] == p_code], key=lambda r: (r["true_4pax_hkd"], r["stops"]))
        if not same_rets and out_leg["stops"] >= 1:
            same_rets = sorted([r for r in ow_ret if r["leg"]["origin"] == hub and r["leg"]["dest"] == cfg.ORIGIN and r["leg"]["primary_code"] in out_codes], key=lambda r: (r["true_4pax_hkd"], r["stops"]))
        if not same_rets:
            if ow_hit and all_safe_rets:
                r_mix, rl = all_safe_rets[0], all_safe_rets[0]["leg"]
                b_inc, add = bool(out_leg["baggage_included"] and rl["baggage_included"]), int(out_leg["baggage_addon_hkd"]) + int(rl["baggage_addon_hkd"])
                prov = f"{out_leg['ota_provider']} + {r_mix['provider']}"
                deals.append(fm.build_deal_record(out_leg, rl, {"trip_type": "split_mixed_airline", "dep_date": dep, "ret_date": ret, "nights": nights, "period_tag": period_tag, "base_4pax": ow_hit["total_4pax_base_hkd"] + r_mix["total_4pax_base_hkd"], "bag_inc": b_inc, "addon": add, "bag_detail": "Checked baggage included (HKD 0)." if b_inc else f"Separate OW tickets (2x20kg estimate: HKD {add}).", "ota_provider": prov, "source_name": f"Google Flights HK (live OW split · {prov})", "booking_url": ow_hit["booking_url"], "out_url": ow_hit["booking_url"], "ret_url": r_mix["booking_url"], "google_flights_url": ow_hit["booking_url"], "scraped_at": scraped_at}))
            continue
        c_ret, safe_same = same_rets[0], [r for r in same_rets if r["leg"]["arr_date"] <= safe_cut]
        for r_item in [c_ret, *([safe_same[0]] if safe_same and safe_same[0] is not c_ret else [])]:
            ret_leg = r_item["leg"]
            if r_item is not c_ret and not ow_hit:
                continue
            ow_sum = (ow_hit["total_4pax_base_hkd"] + r_item["total_4pax_base_hkd"]) if ow_hit else rt_base
            base_4pax = ow_sum if (r_item is not c_ret) else (min(rt_base, ow_sum) if p_code in fm.LCC_CODES else rt_base)
            bag_inc, addon = bool(out_leg["baggage_included"] and ret_leg["baggage_included"]), int(out_leg["baggage_addon_hkd"]) + int(ret_leg["baggage_addon_hkd"])
            bag_det = "Checked baggage included per live carrier fare policy (HKD 0)." if bag_inc else f"Carry-on included; checked bag excluded on base LCC/light fare (2x20kg estimate: HKD {addon})."
            src_lbl = f"Google Flights HK (live OW+OW exact 4-pax · {out_leg['ota_provider']})" if r_item is not c_ret else f"Google Flights HK (live 4-pax quote · {out_leg['ota_provider']})"
            deals.append(fm.build_deal_record(out_leg, ret_leg, {"trip_type": "round_trip", "dep_date": dep, "ret_date": ret, "nights": nights, "period_tag": period_tag, "base_4pax": base_4pax, "bag_inc": bag_inc, "bag_detail": bag_det, "addon": addon, "ota_provider": out_leg["ota_provider"], "source_name": src_lbl, "booking_url": gf_url, "out_url": gf_url, "ret_url": gf_url, "google_flights_url": gf_url, "scraped_at": scraped_at}))
    return deals

def _tz_hours(ap: str) -> int:
    return 8 if ap in ("HKG", *fm.TAIWAN_AIRPORTS) else 9

def _make_tw_composite_leg(l1: dict[str, Any], l2: dict[str, Any], orig: str, dest: str, lay_mins: int) -> dict[str, Any]:
    t1 = datetime.fromisoformat(f"{l1['leg']['dep_date']}T{l1['leg']['dep_time']}:00") - timedelta(hours=_tz_hours(orig))
    t2 = datetime.fromisoformat(f"{l2['leg']['arr_date']}T{l2['leg']['arr_time']}:00") - timedelta(hours=_tz_hours(dest))
    elap_m = max(lay_mins + 180, int((t2 - t1).total_seconds() // 60))
    hrs, rem = divmod(elap_m, 60)
    same_c = l1["leg"]["airline_display"] == l2["leg"]["airline_display"]
    disp = l1["leg"]["airline_display"] if same_c else f"{l1['leg']['airline_display']} + {l2['leg']['airline_display']}"
    jp_leg = l2["leg"] if dest != cfg.ORIGIN else l1["leg"]
    gw = str(l1["leg"]["dest"] or "TPE")
    gw_zh = fm.LAYOVER_CITY_ZH.get(gw, gw)
    c1, c2 = l1["leg"]["primary_code"], l2["leg"]["primary_code"]
    suf = " · 台灣瞓1晚" if lay_mins > 360 else " · 需取行李再寄艙"
    lay_txt = f"經{gw_zh} {gw} 拆買2程轉機 {fm.fmt_mins_compact(lay_mins)} ({c1} {orig}→{gw} + {c2} {gw}→{dest}{suf})"
    inc, add = bool(l1["baggage_included"] and l2["baggage_included"]), int(l1["addon_hkd"]) + int(l2["addon_hkd"])
    return {"origin": orig, "dest": dest, "airline": disp, "airline_display": disp, "primary_code": jp_leg["primary_code"], "marketing_airline": disp, "operating_airline": jp_leg["operating_airline"], "is_codeshare": bool(l1["leg"]["is_codeshare"] or l2["leg"]["is_codeshare"]), "is_lcc_operated": bool(l1["leg"]["is_lcc_operated"] or l2["leg"]["is_lcc_operated"]), "all_fsc_operated": bool(l1["leg"]["all_fsc_operated"] and l2["leg"]["all_fsc_operated"]), "is_self_transfer": True, "flight_numbers": f"{l1['leg']['flight_numbers']}+{l2['leg']['flight_numbers']}", "dep_date": l1["leg"]["dep_date"], "dep_time": l1["leg"]["dep_time"], "arr_date": l2["leg"]["arr_date"], "arr_time": l2["leg"]["arr_time"], "arr_day_offset": max(0, (date.fromisoformat(l2["leg"]["arr_date"]) - date.fromisoformat(l1["leg"]["dep_date"])).days), "duration": f"{hrs}h {rem:02d}m", "stops": 1, "layover_airports": [gw], "max_layover_mins": lay_mins, "layover_zh": lay_txt, "baggage_included": inc, "baggage_addon_hkd": add, "ota_provider": l1["provider"] if same_c else f"{l1['provider']} + {l2['provider']}"}

def _build_tw_composite_legs(l1_raw: list[dict[str, Any]], l2_raw: list[dict[str, Any]], orig: str, dest: str, max_hkd: int = 13800) -> list[dict[str, Any]]:
    allowed = ("UO", "HB", "HX", "CX", "CI", "BR", "JX", "IT", "MM", "GK", "JL", "NH")
    l1_pool = _best_per_carrier([x for x in l1_raw if x["stops"] == 0 and x["leg"]["primary_code"] in allowed], 2)
    l2_pool = _best_per_carrier([x for x in l2_raw if x["stops"] == 0 and x["leg"]["primary_code"] in allowed], 2)
    cands: list[dict[str, Any]] = []
    for l1 in l1_pool:
        for l2 in l2_pool:
            lm = int((datetime.fromisoformat(f"{l2['leg']['dep_date']}T{l2['leg']['dep_time']}:00") - datetime.fromisoformat(f"{l1['leg']['arr_date']}T{l1['leg']['arr_time']}:00")).total_seconds() // 60)
            if not (210 <= lm <= 2160):
                continue
            cl = _make_tw_composite_leg(l1, l2, orig, dest, lm)
            base_s = int(l1["total_4pax_base_hkd"]) + int(l2["total_4pax_base_hkd"])
            tot = base_s + int(cl["baggage_addon_hkd"])
            if tot <= max_hkd:
                cands.append({"date": l1["leg"]["dep_date"], "leg": cl, "stops": 1, "lm": lm, "is_sleep": lm > 360, "total_4pax_base_hkd": base_s, "baggage_included": bool(cl["baggage_included"]), "addon_hkd": int(cl["baggage_addon_hkd"]), "true_4pax_hkd": tot, "provider": cl["ota_provider"], "booking_url": l2["booking_url"] if dest != cfg.ORIGIN else l1["booking_url"], "first_url": l1["booking_url"], "second_url": l2["booking_url"]})
    cands.sort(key=lambda x: x["true_4pax_hkd"])
    kept, cnts = [], {}
    for it in cands:
        band = "fast" if it["lm"] <= 360 else ("slp" if it["lm"] < 720 else "play")
        k = (it["leg"]["airline_display"], it["leg"]["layover_airports"][0], band)
        if cnts.get(k, 0) < 2:
            cnts[k] = cnts.get(k, 0) + 1
            kept.append(it)
    return kept

def _is_safe_ow_leg(entry: dict[str, Any], is_ret: bool, safe_cut: str) -> bool:
    lg = entry["leg"]
    is_tw_ov = any(a in fm.TAIWAN_AIRPORTS for a in (lg.get("layover_airports") or [])) and int(lg.get("max_layover_mins") or 0) > 360
    if not is_tw_ov and int(lg.get("max_layover_mins") or 0) > 360:
        return False
    if is_ret and lg["arr_date"] > safe_cut:
        return False
    return not (is_ret and not is_tw_ov and lg["arr_date"] > entry["date"])

def _build_taiwan_splits(store: dict[str, Any], windows: list[tuple[str, str, str]], scraped_at: str) -> list[dict[str, Any]]:
    tw1, tw2, tw_r1, tw_r2 = store["tw1"], store["tw2"], store["tw_ret1"], store["tw_ret2"]
    ow_out, ow_ret, today_s = store["ow_out"], store["ow_ret"], date.today().isoformat()
    splits: list[dict[str, Any]] = []
    for dep, ret, tag in windows:
        if dep <= today_s:
            continue
        is_xmas = tag.startswith("xmas_")
        cut_dir = "2027-01-03" if (is_xmas or "2027-01-01" <= ret <= "2027-01-05") else ret
        cut_tw = "2027-01-03" if (is_xmas or "2027-01-01" <= ret <= "2027-01-05") else (date.fromisoformat(ret) + timedelta(days=1)).isoformat()
        d_prev, d_next = (date.fromisoformat(dep) - timedelta(days=1)).isoformat(), (date.fromisoformat(dep) + timedelta(days=1)).isoformat()
        r_prev, r_next = (date.fromisoformat(ret) - timedelta(days=1)).isoformat(), (date.fromisoformat(ret) + timedelta(days=1)).isoformat()
        tw_outs_hub: dict[str, list[dict[str, Any]]] = {}
        tw_rets_hub: dict[str, list[dict[str, Any]]] = {}
        for hub in TW_MAIN_HUBS:
            ho, hr = [], []
            for gw in TW_GWS:
                if gw == "KHH" and hub not in KHH_HUBS:
                    continue
                for d1, d2 in ((d_prev, dep), (dep, dep), (dep, d_next)):
                    if d1 > today_s and cfg.validate_window_date(d1) and cfg.validate_window_date(d2):
                        ho.extend(_build_tw_composite_legs(tw1.get((gw, d1), []), tw2.get((gw, hub, d2), []), cfg.ORIGIN, hub))
                for r1_d, r2_d in ((ret, ret), (r_prev, ret), (ret, r_next)):
                    if r1_d > dep and cfg.validate_window_date(r1_d) and cfg.validate_window_date(r2_d) and r2_d <= cut_tw:
                        hr.extend(c for c in _build_tw_composite_legs(tw_r1.get((gw, hub, r1_d), []), tw_r2.get((gw, r2_d), []), hub, cfg.ORIGIN) if c["leg"]["arr_date"] <= cut_tw)
            tw_outs_hub[hub] = sorted(ho, key=lambda x: x["true_4pax_hkd"])[:22]
            tw_rets_hub[hub] = sorted(hr, key=lambda x: x["true_4pax_hkd"])[:22]

        max_tot = 22500 if is_xmas else 18500
        hub_pairs = [*[(h, h, "split_mixed_airline") for h in TW_MAIN_HUBS], *[(oh, rh, "split_open_jaw") for oh, rh in TW_OJ_PAIRS]]
        for o_hub, r_hub, def_tt in hub_pairs:
            t_outs, t_rets = tw_outs_hub.get(o_hub, []), tw_rets_hub.get(r_hub, [])
            d_outs = sorted([x for x in ow_out.get((o_hub, dep), []) if _is_safe_ow_leg(x, False, cut_tw) and x["true_4pax_hkd"] <= 13500], key=lambda x: x["true_4pax_hkd"])[:6]
            d_rets = sorted([x for x in ow_ret.get((r_hub, ret), []) if _is_safe_ow_leg(x, True, cut_dir) and x["true_4pax_hkd"] <= 13500], key=lambda x: x["true_4pax_hkd"])[:6]
            for co in t_outs:
                for dr in d_rets:
                    if co["true_4pax_hkd"] + dr["true_4pax_hkd"] <= max_tot and co["date"] < ret:
                        b4, add, binc = co["total_4pax_base_hkd"] + dr["total_4pax_base_hkd"], co["addon_hkd"] + dr["addon_hkd"], bool(co["baggage_included"] and dr["baggage_included"])
                        prov = f"{co['provider']} + {dr['provider']}"
                        rec = fm.build_deal_record(co["leg"], dr["leg"], {"trip_type": def_tt, "dep_date": co["date"], "ret_date": ret, "nights": fm.validate_trip_dates(co["date"], ret), "period_tag": tag, "base_4pax": b4, "bag_inc": binc, "addon": add, "ota_provider": prov, "taiwan_sleepover": bool(co["is_sleep"]), "price_verified": "gf_ow_exact_sum", "bag_detail": "Checked baggage included (HKD 0)." if binc else f"Taiwan transit split tickets (2x20kg estimate: HKD {add}).", "source_name": f"Google Flights HK ({'台灣過夜玩多日分段' if co['is_sleep'] else '台灣順暢轉機分段'} · {prov})", "booking_url": co["booking_url"], "out_url": co["first_url"], "ret_url": dr["booking_url"], "google_flights_url": co["booking_url"], "scraped_at": scraped_at})
                        if rec["school_safe_arrival"] and rec["school_safe_jan3"]:
                            splits.append(rec)
            for do in d_outs:
                for cr in t_rets:
                    if do["true_4pax_hkd"] + cr["true_4pax_hkd"] <= max_tot and cr["date"] > dep:
                        b4, add, binc = do["total_4pax_base_hkd"] + cr["total_4pax_base_hkd"], do["addon_hkd"] + cr["addon_hkd"], bool(do["baggage_included"] and cr["baggage_included"])
                        prov = f"{do['provider']} + {cr['provider']}"
                        rec = fm.build_deal_record(do["leg"], cr["leg"], {"trip_type": def_tt, "dep_date": dep, "ret_date": cr["date"], "nights": fm.validate_trip_dates(dep, cr["date"]), "period_tag": tag, "base_4pax": b4, "bag_inc": binc, "addon": add, "ota_provider": prov, "taiwan_sleepover": bool(cr["is_sleep"]), "price_verified": "gf_ow_exact_sum", "bag_detail": "Checked baggage included (HKD 0)." if binc else f"Taiwan transit split tickets (2x20kg estimate: HKD {add}).", "source_name": f"Google Flights HK ({'回程台灣過夜玩多日分段' if cr['is_sleep'] else '回程台灣順暢轉機分段'} · {prov})", "booking_url": do["booking_url"], "out_url": do["booking_url"], "ret_url": cr["first_url"], "google_flights_url": do["booking_url"], "scraped_at": scraped_at})
                        if rec["school_safe_arrival"] and rec["school_safe_jan3"]:
                            splits.append(rec)
            for co in t_outs[:12]:
                for cr in t_rets[:12]:
                    if co["true_4pax_hkd"] + cr["true_4pax_hkd"] <= max_tot and (date.fromisoformat(cr["date"]) - date.fromisoformat(co["date"])).days >= 3:
                        b4, add, binc = co["total_4pax_base_hkd"] + cr["total_4pax_base_hkd"], co["addon_hkd"] + cr["addon_hkd"], bool(co["baggage_included"] and cr["baggage_included"])
                        prov = co["provider"] if co["provider"] == cr["provider"] else f"{co['provider']} + {cr['provider']}"
                        is_slp = bool(co["is_sleep"] or cr["is_sleep"])
                        tt = "round_trip" if (o_hub == r_hub and co["leg"]["airline_display"] == cr["leg"]["airline_display"] and "+" not in co["leg"]["airline_display"]) else def_tt
                        rec = fm.build_deal_record(co["leg"], cr["leg"], {"trip_type": tt, "dep_date": co["date"], "ret_date": cr["date"], "nights": fm.validate_trip_dates(co["date"], cr["date"]), "period_tag": tag, "base_4pax": b4, "bag_inc": binc, "addon": add, "ota_provider": prov, "taiwan_sleepover": is_slp, "price_verified": "gf_ow_exact_sum", "bag_detail": "Checked baggage included (HKD 0)." if binc else f"Taiwan round-trip split tickets (2x20kg estimate: HKD {add}).", "source_name": f"Google Flights HK ({'雙程台灣轉機/過夜玩多日' if is_slp else '雙程台灣順暢轉機'} · {prov})", "booking_url": co["booking_url"], "out_url": co["first_url"], "ret_url": cr["first_url"], "google_flights_url": co["booking_url"], "scraped_at": scraped_at})
                        if rec["school_safe_arrival"] and rec["school_safe_jan3"]:
                            splits.append(rec)
    return splits

def _enqueue_tw_split_tasks(q: asyncio.Queue[tuple[str, str, str, str, str, Any]], windows: list[tuple[str, str, str]], seen_ow: set[tuple[str, str, str, str]]) -> None:
    today_s = date.today().isoformat()
    tw1_dts = sorted({d for dep, _, _ in windows for d in ((date.fromisoformat(dep) - timedelta(days=1)).isoformat(), dep) if d > today_s and cfg.validate_window_date(d)})
    tw2_dts = sorted({d for dep, _, _ in windows for d in (dep, (date.fromisoformat(dep) + timedelta(days=1)).isoformat()) if d > today_s and cfg.validate_window_date(d)})
    r1_dts = sorted({d for _, ret, tag in windows for d in (*(([(date.fromisoformat(ret) - timedelta(days=1)).isoformat()] if tag.startswith("xmas_") else [])), ret) if d > today_s and cfg.validate_window_date(d)})
    r2_dts = sorted({d for _, ret, tag in windows for d in (*(([(date.fromisoformat(ret) - timedelta(days=1)).isoformat()] if tag.startswith("xmas_") else [])), ret, *(([(date.fromisoformat(ret) + timedelta(days=1)).isoformat()] if (not tag.startswith("xmas_") or ret <= "2027-01-02") else []))) if d > today_s and cfg.validate_window_date(d)})
    for gw in TW_GWS:
        hubs = KHH_HUBS if gw == "KHH" else TW_MAIN_HUBS
        for dt in tw1_dts:
            q.put_nowait(("tw1", fm.build_google_flights_url(gw, "", dt), dt, cfg.ORIGIN, gw, (gw, dt)))
        for dt in tw2_dts:
            for hub in hubs:
                if ("tw2", gw, hub, dt) not in seen_ow:
                    seen_ow.add(("tw2", gw, hub, dt))
                    q.put_nowait(("tw2", fm.build_google_flights_url(hub, "", dt, origin=gw), dt, gw, hub, (gw, hub, dt)))
        for r_dt in r1_dts:
            for hub in hubs:
                if ("tw_ret1", gw, hub, r_dt) not in seen_ow:
                    seen_ow.add(("tw_ret1", gw, hub, r_dt))
                    q.put_nowait(("tw_ret1", fm.build_google_flights_url(gw, "", r_dt, origin=hub), r_dt, hub, gw, (gw, hub, r_dt)))
        for r_dt in r2_dts:
            q.put_nowait(("tw_ret2", fm.build_google_flights_url(cfg.ORIGIN, "", r_dt, origin=gw), r_dt, gw, cfg.ORIGIN, (gw, r_dt)))

def _enqueue_gf_tasks(windows: list[tuple[str, str, str]], include_tw: bool) -> asyncio.Queue[tuple[str, str, str, str, str, Any]]:
    q: asyncio.Queue[tuple[str, str, str, str, str, Any]] = asyncio.Queue()
    seen_ow: set[tuple[str, str, str, str]] = set()
    for dep, ret, p_tag in windows:
        for hub in fm.ALL_HUBS:
            q.put_nowait(("rt", fm.build_google_flights_url(hub, hub, dep, ret), dep, cfg.ORIGIN, hub, (hub, dep, ret, p_tag)))
            if ("ret", hub, ret, "gen") not in seen_ow:
                seen_ow.add(("ret", hub, ret, "gen"))
                q.put_nowait(("ow_ret", fm.build_google_flights_url(cfg.ORIGIN, "", ret, origin=hub), ret, hub, cfg.ORIGIN, (hub, ret)))
            if ("out", hub, dep, "gen") not in seen_ow:
                seen_ow.add(("out", hub, dep, "gen"))
                q.put_nowait(("ow_out", fm.build_google_flights_url(hub, "", dep), dep, cfg.ORIGIN, hub, (hub, dep)))
    if include_tw:
        _enqueue_tw_split_tasks(q, windows, seen_ow)
    return q

async def _run_gf_worker(wid: int, page: Page, q_queue: asyncio.Queue[tuple[str, str, str, str, str, Any]], store: dict[str, Any]) -> None:
    if wid > 0:
        await asyncio.sleep(wid * 3.2)
    while not q_queue.empty() and not store["blocked"]:
        kind, url, exp_d, exp_o, exp_dst, arg = await q_queue.get()
        try:
            items, st = await asyncio.wait_for(_query_gf_page(page, url, exp_d, expand_more=(kind == "rt")), timeout=26.0)
        except TimeoutError:
            logger.warning("GF query timed out after 26s: %s", url[:90])
            items, st = [], "TIMEOUT"
        if st == "BLOCKED_CAPTCHA":
            store["blocked"] = True
            return
        store["ok"] += int(st == "OK")
        if kind == "rt":
            store["rt"].setdefault(arg, []).extend((lg, bp, url) for lg, bp in items)
        else:
            ents = [_to_ow_entry(lg, bp, exp_d, url) for lg, bp in items if lg["origin"] == exp_o and lg["dest"] == exp_dst]
            if ents:
                by_sig = {(x["leg"]["flight_numbers"], x["leg"]["dep_date"]): x for x in store[kind].get(arg, [])}
                for e in ents:
                    sg = (e["leg"]["flight_numbers"], e["leg"]["dep_date"])
                    if sg not in by_sig or e["true_4pax_hkd"] < by_sig[sg]["true_4pax_hkd"]:
                        by_sig[sg] = e
                store[kind][arg] = list(by_sig.values())
        await asyncio.sleep(0.45)

async def scrape_google_flights_bundle(
    xmas_dates: tuple[tuple[str, str, str], ...], offpeak_dates: tuple[tuple[str, str, str], ...], scraped_at: str, mode: str = "full",
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], list[dict[str, Any]]], dict[tuple[str, str], list[dict[str, Any]]], dict[str, Any]]:
    windows = [*(xmas_dates if mode != "offpeak" else ()), *(offpeak_dates if mode != "xmas" else ())]
    q_queue = _enqueue_gf_tasks(windows, include_tw=True)
    pw, exe = await async_playwright().start(), resolve_chrome_exe()
    browser = await pw.chromium.launch(headless=False, args=["--headless=new", "--disable-blink-features=AutomationControlled"], **({"executable_path": exe} if exe else {}))
    probe_p = await browser.new_page()
    clean_ua = (await probe_p.evaluate("navigator.userAgent")).replace("HeadlessChrome/", "Chrome/")
    await probe_p.close()
    ctx = await browser.new_context(locale="zh-HK", timezone_id="Asia/Hong_Kong", viewport={"width": 1366, "height": 900}, user_agent=clean_ua)
    store: dict[str, Any] = {"blocked": False, "ok": 0, "rt": {}, "ow_out": {}, "ow_ret": {}, "tw1": {}, "tw2": {}, "tw_ret1": {}, "tw_ret2": {}}
    pages = [await ctx.new_page() for _ in range(2)]
    try:
        await asyncio.gather(*(_run_gf_worker(idx, p, q_queue, store) for idx, p in enumerate(pages)))
    finally:
        await ctx.close()
        await browser.close()
        await pw.stop()
    deals = [d for (hub, dep, ret, tag), items in store["rt"].items() for d in _match_rt_deals(items, store["ow_out"].get((hub, dep), []), store["ow_ret"].get((hub, ret), []), {"hub": hub, "dep": dep, "ret": ret, "tag": tag, "ts": scraped_at})]
    deals.extend(_build_taiwan_splits(store, windows, scraped_at))
    st_obj = {"status": "BLOCKED_CAPTCHA" if (store["blocked"] and not deals) else "OK", "detail": f"Google Flights HK (zh-HK, HKD, 2A+2C): {store['ok']} live queries across 11 hubs & TPE+KHH Taiwan gateways CI/BR/JX/IT ({len(deals)} RT/TW deals)"}
    return deals, store["ow_out"], store["ow_ret"], st_obj

def main() -> None:
    ap = argparse.ArgumentParser(description="Live Google Flights HK 2A+2C scraper.")
    ap.add_argument("--mode", choices=("full", "xmas", "offpeak"), default="full")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    today_s, ts = date.today().isoformat(), datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    deals, _, _, st = asyncio.run(scrape_google_flights_bundle(tuple(w for w in fm.RAW_XMAS_DATES if w[0] > today_s), tuple(w for w in fm.RAW_OFFPEAK_DATES if w[0] > today_s), ts, mode=ap.parse_args().mode))
    logger.info("Google Flights HK scraped %d deals (%s)", len(deals), st)

if __name__ == "__main__":
    main()
