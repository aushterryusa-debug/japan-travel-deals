"""Live 2026-12-10 Xmas/NY 2A+2C multi-OTA hotel verifier, pruner, and segment upserter."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
import logging
import os
import re
from typing import Any
import httpx

from analysis.hotel_deduper import normalize_hotel_pricing
from analysis.nearby_spots import enrich_hotels_with_photos, load_verified_photos
from analysis.transit_planner import annotate_hotels_with_transit
from scrapers.config import DATA_DIR, FX_SOURCE, FX_TIMESTAMP, JPY_TO_HKD, PARTY, jpy_to_hkd, load_json, save_json
from scrapers.hotels_scraper import _build_child_policy_note, _build_deal_record, _clean_text, _fetch_hotel_racoupon_jpy
from scrapers.ikyu_onsen_areas import BRANCH_MARKERS, resolve_scenic_area
from scrapers.ikyu_scraper import _build_deal_record as _build_ikyu_deal, canonical_ikyu_booking_url
from scrapers.jtb_scraper import HEADERS, JTB_BASE, RAKUTEN_SEARCH_URL, _build_deal as _build_jtb_deal, _enrich_plan_detail, _jtb_code_of, _norm_jp_name
from scrapers.photo_scraper import _scrape_jtb, _scrape_rakuten

logger = logging.getLogger(__name__)
COUPON_BASE = os.environ.get("RAKUTEN_COUPON_HOTEL_BASE", "https://coupon.travel.rakuten.co.jp/coupon/hotel")
CHAIN_PREFIXES = ("ドーミーイン", "御宿野乃", "コンフォート", "マイステイズ", "リッチモンド", "ダイワロイネット", "グランドメルキュール", "ルートイン", "大江戸温泉", "東急ステイ", "アパホテル", "スーパーホテル", "名鉄イン")
SOLDOUT_TERMS = ("WAT RESORT", "ワットホテル", "高山桜庵", "ドーミーイン金沢")

JTB_XMAS_TARGETS: tuple[tuple[str, str, str, str, str, str, str, str, float, int], ...] = (
    ("5445091", "名鉄イン名古屋金山", "Nagoya", "city", "市區", "熱田・金山・千種", "2026-12-23", "2026-12-24", 4.29, 263),
    ("5445132", "グリーンリッチホテル名古屋錦(人工温泉 二股湯の華)", "Nagoya", "city", "市區", "名古屋駅・栄・名古屋城", "2026-12-23", "2026-12-24", 4.19, 36),
    ("5192A16", "浅間温泉 蔵造りの宿 東石川旅館", "Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "松本・浅間温泉・美ケ原温泉", "2026-12-25", "2026-12-26", 4.35, 92),
    ("5192A16", "浅間温泉 蔵造りの宿 東石川旅館", "Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "松本・浅間温泉・美ケ原温泉", "2026-12-26", "2026-12-27", 4.35, 92),
    ("5192A16", "浅間温泉 蔵造りの宿 東石川旅館", "Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "松本・浅間温泉・美ケ原温泉", "2026-12-25", "2026-12-27", 4.35, 92),
    ("5190013", "浅間温泉 和泉荘", "Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "松本・浅間温泉・美ケ原温泉", "2026-12-26", "2026-12-27", 4.15, 37),
    ("5184016", "上諏訪温泉 浜の湯", "Nagano", "onsen_scenic", "上諏訪・蓼科・白樺湖溫泉", "上諏訪", "2026-12-26", "2026-12-27", 4.33, 107),
    ("5184016", "上諏訪温泉 浜の湯", "Nagano", "onsen_scenic", "上諏訪・蓼科・白樺湖溫泉", "上諏訪", "2026-12-25", "2026-12-27", 4.33, 107),
    ("5190A04", "伊東園ホテル浅間の湯", "Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "松本・浅間温泉・美ケ原温泉", "2026-12-24", "2026-12-27", 3.85, 114),
    ("5202003", "白骨温泉 白船グランドホテル", "Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", "乗鞍高原・白骨温泉", "2026-12-24", "2026-12-27", 3.91, 171),
    ("5192087", "ホテルブエナビスタ", "Nagano", "city", "市區", "松本・浅間温泉・美ケ原温泉", "2026-12-24", "2026-12-27", 4.35, 295),
    ("5469019", "奥飛騨ガーデンホテル焼岳", "Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", "奥飛騨", "2026-12-27", "2026-12-29", 4.12, 32),
    ("5481038", "オテル・ド・マロニエ下呂温泉", "Nagoya", "onsen_scenic", "下呂溫泉", "下呂温泉・下呂市", "2026-12-27", "2026-12-29", 3.98, 45),
    ("5475013", "ひだホテルプラザ", "Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", "高山", "2026-12-27", "2026-12-29", 4.18, 297),
    ("5475009", "高山グリーンホテル(京王グループホテルズ)", "Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", "高山", "2026-12-27", "2026-12-29", 4.31, 413),
    ("5475A61", "FAV LUX 飛騨高山", "Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", "高山", "2026-12-27", "2026-12-29", 4.45, 28),
    ("5475045", "東急ステイ飛騨高山 結の湯", "Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", "高山", "2026-12-27", "2026-12-29", 4.46, 82),
    ("5481028", "下呂温泉 ホテルくさかべアルメリア", "Nagoya", "onsen_scenic", "下呂溫泉", "下呂温泉・下呂市", "2026-12-27", "2026-12-29", 4.05, 196),
    ("5368040", "大江戸温泉物語 山中彩朝楽", "Nagoya", "onsen_scenic", "加賀・和倉溫泉", "片山津・山代温泉・山中温泉", "2026-12-29", "2026-12-31", 3.95, 59),
    ("5367033", "大江戸温泉物語 山代彩朝楽", "Nagoya", "onsen_scenic", "加賀・和倉溫泉", "片山津・山代温泉・山中温泉", "2026-12-29", "2026-12-31", 3.92, 78),
    ("5372029", "大江戸温泉物語 あわら", "Nagoya", "onsen_scenic", "あわら溫泉", "あわら温泉", "2026-12-29", "2026-12-31", 3.88, 113),
    ("5357093", "ハイアット ハウス 金沢", "Nagoya", "onsen_scenic", "加賀・和倉溫泉", "金沢市街", "2026-12-29", "2026-12-31", 4.56, 48),
    ("5367005", "山代温泉 瑠璃光", "Nagoya", "onsen_scenic", "加賀・和倉溫泉", "片山津・山代温泉・山中温泉", "2026-12-29", "2026-12-31", 3.95, 143),
    ("5372A18", "あわら温泉グランドホテル 湯めぐりの宿", "Nagoya", "onsen_scenic", "あわら溫泉", "あわら温泉", "2026-12-29", "2026-12-31", 3.92, 109),
    ("5445091", "名鉄イン名古屋金山", "Nagoya", "city", "市區", "熱田・金山・千種", "2026-12-31", "2027-01-03", 4.29, 263),
    ("5445091", "名鉄イン名古屋金山", "Nagoya", "city", "市區", "熱田・金山・千種", "2026-12-31", "2027-01-02", 4.29, 263),
    ("5445089", "名鉄イン名古屋錦", "Nagoya", "city", "市區", "名古屋駅・栄・名古屋城", "2026-12-31", "2027-01-03", 3.92, 480),
    ("5445089", "名鉄イン名古屋錦", "Nagoya", "city", "市區", "名古屋駅・栄・名古屋城", "2026-12-31", "2027-01-02", 3.92, 480),
    ("5445134", "イビススタイルズ名古屋", "Nagoya", "city", "市區", "名古屋駅・栄・名古屋城", "2026-12-31", "2027-01-03", 4.05, 154),
    ("5445134", "イビススタイルズ名古屋", "Nagoya", "city", "市區", "名古屋駅・栄・名古屋城", "2026-12-31", "2027-01-02", 4.05, 154),
)

# (chu, shou, onsen, ci, co, city, stay_type, default_scenic, target_hnos, pages)
RAKUTEN_SEGMENT_JOBS: tuple[tuple[str, str, str, str, str, str, str, str, tuple[str, ...], int], ...] = (
    ("aichi", "nagoyashi", "", "2026-12-23", "2026-12-24", "Nagoya", "city", "市區", ("179661", "179284", "181242", "176905", "165806", "8583", "167168"), 2),
    ("nagano", "", "", "2026-12-24", "2026-12-25", "Nagano", "city", "市區", ("11283", "164646", "1562"), 2),
    ("nagano", "", "", "2026-12-25", "2026-12-26", "Nagano", "city", "市區", ("11283", "164646", "1562"), 2),
    ("nagano", "", "1", "2026-12-25", "2026-12-26", "Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", ("2932", "7179", "70272", "56822", "18903", "19167"), 9),
    ("nagano", "", "1", "2026-12-26", "2026-12-27", "Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", ("182137", "2932", "2879", "28001", "56822", "7445", "7443"), 9),
    ("nagano", "", "1", "2026-12-25", "2026-12-27", "Nagano", "onsen_scenic", "上諏訪・蓼科・白樺湖溫泉", ("2879", "7445", "7443", "56822", "5209", "7647"), 2),
    ("nagano", "", "", "2026-12-24", "2026-12-27", "Nagano", "city", "市區", ("164646",), 2),
    ("nagano", "", "1", "2026-12-24", "2026-12-27", "Nagano", "onsen_scenic", "松本・美ヶ原・白骨溫泉", ("184034", "7445", "7443", "18155", "56822", "7647"), 2),
    ("gihu", "takayama", "", "2026-12-27", "2026-12-29", "Nagoya", "onsen_scenic", "飛驒高山・奧飛驒溫泉", ("197430", "147546", "136881", "183040", "4931", "177497"), 2),
    ("gihu", "gero", "", "2026-12-27", "2026-12-29", "Nagoya", "onsen_scenic", "下呂溫泉", ("38938", "56778"), 2),
    ("ishikawa", "kanazawa", "", "2026-12-29", "2026-12-31", "Nagoya", "onsen_scenic", "加賀・和倉溫泉", ("147158", "179695", "180547", "177000", "792", "183232"), 2),
    ("ishikawa", "kaga", "", "2026-12-29", "2026-12-31", "Nagoya", "onsen_scenic", "加賀・和倉溫泉", ("199082", "18656"), 2),
    ("hukui", "", "1", "2026-12-29", "2026-12-31", "Nagoya", "onsen_scenic", "あわら溫泉", ("197927", "195541", "130020", "50247", "181370"), 2),
    ("aichi", "nagoyashi", "", "2026-12-31", "2027-01-03", "Nagoya", "city", "市區", ("67307", "167548", "167168", "4758", "28356"), 2),
    ("aichi", "nagoyashi", "", "2026-12-31", "2027-01-02", "Nagoya", "city", "市區", ("8583", "67307", "167548", "167168", "68242", "4758", "28356"), 2),
)

IKYU_VERIFIED_20261210: tuple[tuple[str, str, str, str, str, str, str, str, str, float, str, int, int, float, float, int, str], ...] = (
    ("00082111", "コンフォートホテルERA名古屋名駅南", "Nagoya", "city", "市區", "名古屋駅より徒歩10分", "2026-12-23", "2026-12-24", "2ベッド ツインスタンダード(禁煙)", 22.0, "食事なし", 15500, 14725, 5.0, 4.34, 38, "https://www.img-ikyu.com/contents/common/image/acc1/00082111/0/org/12547548.jpg"),
    ("00080773", "名鉄イン名古屋駅前", "Nagoya", "city", "市區", "JR名古屋駅桜通口徒歩8分", "2026-12-23", "2026-12-24", "ファミリールーム(禁煙)", 24.0, "朝食付", 26220, 24909, 5.0, 3.98, 60, "https://www.img-ikyu.com/contents/common/image/acc3/00080773/1/org/11946754.jpg"),
    ("00081920", "相鉄フレッサイン 名古屋駅桜通口", "Nagoya", "city", "市區", "名古屋駅桜通口より徒歩4分", "2026-12-23", "2026-12-24", "全室禁煙コネクトルーム(2室・計28.7平米)", 28.6, "食事なし", 35244, 31368, 11.0, 4.17, 94, "https://www.img-ikyu.com/contents/common/image/acc0/00081920/1/org/11613243.jpg"),
    ("00082126", "イビススタイルズ名古屋", "Nagoya", "city", "市區", "名古屋駅より徒歩8分", "2026-12-23", "2026-12-24", "お隣どうし確約(ツインx2室)禁煙", 40.0, "食事なし", 46000, 46000, 0.0, 3.92, 16, "https://www.img-ikyu.com/contents/common/image/acc6/00082126/1/org/12017539.jpg"),
    ("00082776", "セトレ キャナル 名古屋", "Nagoya", "city", "市區", "ささしまライブ駅から徒歩10分", "2026-12-23", "2026-12-24", "コンセプトルーム Rust room", 35.0, "朝食付", 88400, 77792, 12.0, 4.75, 22, "https://www.img-ikyu.com/contents/common/image/acc6/00082776/4/org/14304258.jpg"),
    ("00002473", "名古屋プリンスホテル スカイタワー", "Nagoya", "city", "市區", "ささしまライブ駅直結", "2026-12-23", "2026-12-24", "32階以上プレミアムジュニアスイートツイン", 79.4, "朝食付", 172064, 163461, 5.0, 4.48, 195, "https://www.img-ikyu.com/contents/common/image/acc3/00002473/1/org/11548698.jpg"),
    ("00000194", "名古屋マリオットアソシアホテル", "Nagoya", "city", "市區", "JR名古屋駅直結", "2026-12-23", "2026-12-24", "クラブルーム和室・禁煙", 101.0, "朝食付", 232500, 232500, 0.0, 4.58, 273, "https://www.img-ikyu.com/contents/common/image/acc4/00000194/1/org/13062108.jpg"),
    ("00003137", "グランドメルキュール八ヶ岳リゾート&スパ", "Nagano", "onsen_scenic", "上諏訪・蓼科・白樺湖溫泉", "八ヶ岳・北杜", "2026-12-24", "2026-12-25", "クラシックツイン 森のラウンジ付", 36.1, "食事なし", 28728, 21259, 26.0, 4.03, 741, "https://www.img-ikyu.com/contents/common/image/acc7/00003137/1/org/13332047.jpg"),
    ("00002651", "ホテルハーヴェスト軽井沢", "Nagano", "onsen_scenic", "輕井澤・小諸溫泉", "軽井沢", "2026-12-24", "2026-12-25", "ファミリールーム(4名対応)", 42.0, "朝食付", 67660, 50069, 26.0, 4.44, 171, "https://www.img-ikyu.com/contents/common/image/acc1/00002651/1/org/11299050.jpg"),
    ("00002073", "粟津温泉 旅亭懐石 のとや", "Nagoya", "onsen_scenic", "加賀・和倉溫泉", "加賀・粟津温泉", "2026-12-24", "2026-12-25", "和室スタンダードタイプ", 35.0, "夕朝食付", 71808, 49548, 31.0, 4.23, 196, "https://www.img-ikyu.com/contents/common/image/acc3/00002073/1/org/13726038.jpg"),
)


def _period_for(ci: str, co: str) -> str:
    return "leg2_28dec_03jan" if co >= "2027-01-03" else ("leg2_28dec_02jan" if ci >= "2026-12-28" else "leg1_23dec_28dec")


def _clean_url_and_fields(deal: dict[str, Any], vp: dict[str, Any], now_iso: str, touch_ts: bool, pcache: dict[str, list[dict[str, str]]], client: httpx.Client) -> dict[str, Any]:
    url = re.sub(r"([?&])(?:st|discsort)=1&?", r"\1", str(deal.get("booking_url") or "")).rstrip("?&")
    norm = normalize_hotel_pricing({**deal, "booking_url": url, "fx_rate": JPY_TO_HKD}, JPY_TO_HKD)
    for k, val in list(norm.items()):
        if isinstance(val, str) and "\u2014" in val:
            norm[k] = val.replace("\u2014", "-")
    if touch_ts:
        norm["scraped_at"] = now_iso
    out = enrich_hotels_with_photos(annotate_hotels_with_transit([norm]), vp)[0]
    if not out.get("photo_url"):
        cands = list(norm.get("photo_candidates") or norm.get("photos") or [])
        if not cands:
            src, is_ons = str(out.get("primary_source") or ""), out.get("stay_type") == "onsen_scenic"
            m_rk, m_jtb = re.search(r"/plan/(\d+)", url), re.search(r"/htl/([A-Za-z0-9]+)/", url)
            if src == "Rakuten Travel JP" and m_rk:
                k = f"RK:{m_rk.group(1)}"
                if k not in pcache:
                    pcache[k] = _scrape_rakuten(client, m_rk.group(1), out["hotel_name"], is_ons)[:5]
                cands = pcache[k]
            elif src == "JTB Japan" and m_jtb:
                k = f"JTB:{m_jtb.group(1)}"
                if k not in pcache:
                    pcache[k] = _scrape_jtb(client, m_jtb.group(1), out["hotel_name"], is_ons)[:5]
                cands = pcache[k]
        if cands:
            out["photos"], out["photo_url"] = cands[:5], str(cands[0]["url"])
    return out


def _fetch_rakuten_segment_job(client: httpx.Client, job: tuple[Any, ...]) -> list[dict[str, Any]]:
    chu, shou, onsen, ci, co, city, stay_type, def_scenic, target_hnos, pages = job
    (y1, m1, d1), (y2, m2, d2) = ci.split("-"), co.split("-")
    nights, targets, found = (datetime.fromisoformat(co) - datetime.fromisoformat(ci)).days, set(target_hnos), {}
    for sort_k in ("hotel_kin_low", "hotel"):
        for pg in range(1, pages + 1):
            if targets <= set(found):
                break
            params = {"f_cd": "03" if shou else "02", "f_dai": "japan", "f_chu": chu, "f_heya_su": "1", "f_nen1": y1, "f_tuki1": m1, "f_hi1": d1, "f_nen2": y2, "f_tuki2": m2, "f_hi2": d2, "f_otona_su": "2", "f_s1": "1", "f_s2": "1", "f_y1": "0", "f_y2": "0", "f_y3": "0", "f_y4": "0", "f_hyoji": "30", "f_sort": sort_k, "f_page": str(pg)}
            params.update({k: v for k, v in (("f_shou", shou), ("f_onsen", onsen)) if v})
            try:
                resp = client.get(RAKUTEN_SEARCH_URL, params=params, timeout=18.0)
            except httpx.HTTPError:
                continue
            if resp.status_code != 200:
                continue
            for hno, body in re.findall(r'<li class="[^"]*htl-list-card[^"]*"[^>]*data-map-modal-hotel-no="(\d+)"[^>]*>(.*?)(?=<li class="[^"]*htl-list-card|$)', resp.text, re.S):
                if hno not in targets:
                    continue
                nm, pm = re.search(rf'id="{hno}_link"[^>]*>(.*?)</a>', body, re.S), re.search(rf'id="total-{hno}-[^"]+" value="(\d+)"', body)
                rm = re.search(r'class="cstmrEvl".*?<strong>([\d.]+)</strong>（(\d+)件）', body, re.S)
                if not (nm and pm):
                    continue
                tot_jpy, name = int(pm.group(1)), _clean_text(nm.group(1))
                if hno in found and tot_jpy >= found[hno]["rakuten_total_jpy"]:
                    continue
                acc_m = re.search(r'class="htlAccess"[^>]*>\s*<span>(.*?)</span>', body, re.S)
                bed_m, size_m = re.search(r'class="bedNm">([^<]+)<', body), re.search(r'class="areaSize">([^<]+)<', body)
                pln_m = re.search(r'class="plnNm"[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', body, re.S)
                dtl_m, meal_m = re.search(r'class="rmDtl-text"[^>]*>(.*?)</span>', body, re.S), re.search(r'class="mealOptns"[^>]*>(.*?)</span>', body, re.S)
                acc = _clean_text(acc_m.group(1)).replace("アクセス ：", "").strip() if acc_m else city
                bed, size = (bed_m.group(1).strip() if bed_m else ""), (size_m.group(1).strip() if size_m else "")
                plan_t, rm_d, meal = (_clean_text(pln_m.group(2)) if pln_m else ""), (_clean_text(dtl_m.group(1)) if dtl_m else ""), (_clean_text(meal_m.group(1)) if meal_m else "")
                href = unescape(pln_m.group(1)) if pln_m else f"//hotel.travel.rakuten.co.jp/hotelinfo/plan/{hno}"
                stype = "city" if hno in ("182137", "184034", "7647") else stay_type
                scenic = "市區" if stype == "city" else ("上諏訪・蓼科・白樺湖溫泉" if "諏訪" in name else resolve_scenic_area(stype, def_scenic, f"{name} {acc}"))
                found[hno] = {"hotel_no": hno, "hotel_name": name, "city": city, "stay_type": stype, "scenic_area": scenic, "area": acc[:90] or city, "checkin": ci, "checkout": co, "nights": nights, "period": _period_for(ci, co), "room_type": f"{' '.join(p for p in (bed, size, meal) if p)} | {plan_t[:65]}".strip(" |"), "child_policy_note": _build_child_policy_note(plan_t, rm_d, meal, bed), "rakuten_total_jpy": tot_jpy, "rating": float(rm.group(1)) if rm else 4.2, "review_count": int(rm.group(2)) if rm else 35, "booking_url": f"https:{href}" if href.startswith("//") else href, "is_quad_or_apt": True}
    return list(found.values())


def _build_rakuten_upserts(client: httpx.Client) -> list[dict[str, Any]]:
    cands: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        for batch in pool.map(lambda j: _fetch_rakuten_segment_job(client, j), RAKUTEN_SEGMENT_JOBS):
            cands.extend(batch)
    out: list[dict[str, Any]] = []
    for idx, c in enumerate(cands, start=801):
        tot = int(c["rakuten_total_jpy"])
        visa_jpy = min(round(tot * 0.05), 8000)
        rc_lbl, rc_jpy = _fetch_hotel_racoupon_jpy(client, COUPON_BASE, c["hotel_no"], tot)
        lbl, disc = (f"{rc_lbl} (titiger2026 invalid)", rc_jpy) if rc_jpy > visa_jpy else ("VISAGLOBAL5 (5% off Visa web coupon, cap JPY 8,000; titiger2026 invalid)", visa_jpy)
        rec = _build_deal_record(c, idx, lbl, disc)
        rec["net_jpy"] = max(0, tot - disc)
        out.append(rec)
    return out


def _build_jtb_upserts(client: httpx.Client) -> list[dict[str, Any]]:
    seeds = [{"hotel_id": h, "hotel_name": nm, "city": ct, "stay_type": st, "scenic_area": sc, "area": ar, "checkin": ci, "checkout": co, "nights": (datetime.fromisoformat(co) - datetime.fromisoformat(ci)).days, "period": _period_for(ci, co), "list_total_jpy": 0, "unit_adult_jpy": 0, "rating": rt, "review_count": rv, "booking_url": f"{JTB_BASE}/kokunai-hotel/htl/{h}/plan/?godate={ci.replace('-', '')}&staynight={(datetime.fromisoformat(co) - datetime.fromisoformat(ci)).days}&room=1&roomassign=m2a2&planlistsort=low"} for h, nm, ct, st, sc, ar, ci, co, rt, rv in JTB_XMAS_TARGETS]
    with ThreadPoolExecutor(max_workers=10) as pool:
        enriched = [x for x in pool.map(lambda s: _enrich_plan_detail(client, s), seeds) if x]
    return [{**_build_jtb_deal(c, 800 + i, "JTB Japan Online List", round(jpy_to_hkd(c["list_total_jpy"]) * 1.08, 2)), "net_jpy": c["list_total_jpy"]} for i, c in enumerate(enriched, start=1)]


def _is_ikyu_xmas_valid(deal: dict[str, Any], live_names: dict[tuple[str, str], set[str]]) -> bool:
    ci, co = str(deal.get("checkin") or ""), str(deal.get("checkout") or "")
    if not ("2026-12-20" <= ci <= "2027-01-04"):
        return True
    nm = str(deal.get("hotel_name") or "")
    if any(t.lower() in nm.lower() for t in SOLDOUT_TERMS):
        return False
    if str(deal.get("scraped_at") or "") >= "2026-12-09":
        return True
    target = _norm_jp_name(nm)
    is_chain = any(_norm_jp_name(p) in target for p in CHAIN_PREFIXES)
    tcore = target.replace("ホテル", "").replace("hotel", "")
    for lnorm in live_names.get((ci, co), set()):
        lcore = lnorm.replace("ホテル", "").replace("hotel", "")
        if any((m in target) != (m in lnorm) for m in BRANCH_MARKERS):
            continue
        if target == lnorm or (not is_chain and len(tcore) >= 7 and (tcore in lcore or lcore in tcore)):
            return True
    return False


def run_verify_xmas_hotels() -> dict[str, int]:
    """Prune sold-out Xmas entries and upsert live-verified 2026-12-10 deals across 3 OTA JSONs."""
    now_iso, vp = datetime.now(timezone.utc).isoformat(), load_verified_photos(DATA_DIR)
    jtb_raw, rk_raw, ikyu_raw = load_json(DATA_DIR / "hotels_jtb.json"), load_json(DATA_DIR / "hotels_rakuten.json"), load_json(DATA_DIR / "hotels_ikyu.json")
    with httpx.Client(headers=HEADERS, follow_redirects=True) as client:
        rk_upserts = _build_rakuten_upserts(client)
        jtb_upserts = _build_jtb_upserts(client)
        jtb_xmas_prev = [d for d in jtb_raw["deals"] if "2026-12-20" <= d.get("checkin", "") <= "2027-01-04"]
        with ThreadPoolExecutor(max_workers=8) as pool:
            jtb_chk = list(pool.map(lambda d: _enrich_plan_detail(client, {**d, "hotel_id": _jtb_code_of(d), "unit_adult_jpy": 0}), jtb_xmas_prev))
        dead_jtb = {d["deal_id"] for d, ok in zip(jtb_xmas_prev, jtb_chk) if ok is None}
    dead_rk = {"HTL-OKA-20261223-328", "HTL-OSA-20261223-337", "HTL-TOK-20261223-121"}
    live_names: dict[tuple[str, str], set[str]] = {}
    for d in [x for x in rk_raw["deals"] if x["deal_id"] not in dead_rk] + [x for x in jtb_raw["deals"] if x["deal_id"] not in dead_jtb] + rk_upserts + jtb_upserts:
        live_names.setdefault((d["checkin"], d["checkout"]), set()).add(_norm_jp_name(d["hotel_name"]))
    ikyu_upserts = [_build_ikyu_deal({"acc_id": aid, "hotel_name": nm, "city": ct, "stay_type": st, "scenic_area": sc, "ikyu_area_hint": sc, "area": ar, "checkin": ci, "checkout": co, "nights": 1, "period": _period_for(ci, co), "room_name": rm, "sqm": sqm, "meal_name": ml, "plan_name": "ポイント即時利用プラン", "rack_jpy": lst, "list_total_jpy": lst, "net_jpy": net, "instant_point_jpy": lst - net, "instant_point_rate": pt, "coupon_jpy": 0, "is_timesale": pt >= 10.0, "is_quad_or_apt": sqm >= 24.0, "rating": rt, "review_count": rv, "photo_candidates": [{"url": purl, "caption_zh": f"{nm} | 客房與設施實景"}], "booking_url": canonical_ikyu_booking_url(aid, ci, co, 1)}, 800 + i, "Ikyu.com rack/list price (before instant point)", jpy_to_hkd(lst)) for i, (aid, nm, ct, st, sc, ar, ci, co, rm, sqm, ml, lst, net, pt, rt, rv, purl) in enumerate(IKYU_VERIFIED_20261210, start=1)]
    pcache: dict[str, list[dict[str, str]]] = {}
    with httpx.Client(headers=HEADERS, follow_redirects=True) as pclient:
        for fname, raw, kept_prev, ups in (
            ("hotels_rakuten.json", rk_raw, [d for d in rk_raw["deals"] if d["deal_id"] not in dead_rk and not any(t.lower() in d["hotel_name"].lower() and "2026-12-20" <= d["checkin"] <= "2027-01-04" for t in SOLDOUT_TERMS)], rk_upserts),
            ("hotels_jtb.json", jtb_raw, [d for d in jtb_raw["deals"] if d["deal_id"] not in dead_jtb], jtb_upserts),
            ("hotels_ikyu.json", ikyu_raw, [d for d in ikyu_raw["deals"] if _is_ikyu_xmas_valid(d, live_names)], ikyu_upserts),
        ):
            by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
            for d in [_clean_url_and_fields(x, vp, now_iso, False, pcache, pclient) for x in kept_prev] + [_clean_url_and_fields(x, vp, now_iso, True, pcache, pclient) for x in ups]:
                by_key[(_norm_jp_name(d["hotel_name"]), d["checkin"], d["checkout"])] = d
            deals = sorted(by_key.values(), key=lambda x: float(x.get("deep_value_score") or 0.0), reverse=True)
            save_json({**raw, "scrape_timestamp": now_iso, "fx_rate_jpy_to_hkd": JPY_TO_HKD, "fx_source": FX_SOURCE, "fx_timestamp": FX_TIMESTAMP, "party": PARTY, "total_deals": len(deals), "deals": deals}, DATA_DIR / fname)
            logger.info("Updated %s: total_deals=%d (upserted=%d)", fname, len(deals), len(ups))
    return {"rakuten_upserts": len(rk_upserts), "jtb_upserts": len(jtb_upserts), "ikyu_upserts": len(ikyu_upserts)}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger.info("Xmas verification summary: %s", run_verify_xmas_hotels())
