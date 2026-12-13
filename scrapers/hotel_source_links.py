"""Multi-source hotel link enricher: Official HP (Source 5), Google Hotels (Source 6), Booking.com (Source 7), Jalan."""

from __future__ import annotations

from datetime import date
import logging
from pathlib import Path
import re
from typing import Any
import unicodedata
from urllib.parse import quote_plus

from analysis.hotel_deduper import normalize_hotel_pricing
from scrapers.config import DATA_DIR, JPY_TO_HKD, load_json, save_json

logger = logging.getLogger(__name__)

HOTEL_JSON_FILES: tuple[str, ...] = ("hotels_rakuten.json", "hotels_jtb.json", "hotels_ikyu.json", "hotels_jalan.json")

# (match_keywords_tuple, official_https_url) - specific properties first, then chains.
OFFICIAL_SITE_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("ひだホテルプラザ", "飛驒廣場飯店", "hida hotel plaza"), "https://www.hidahotelplaza.co.jp/"),
    (("東石川旅館",), "https://www.higashiishikawa.co.jp/"), (("ホテルブエナビスタ", "buena vista"), "https://www.buena-vista.co.jp/"),
    (("あわら温泉グランドホテル",), "https://www.awara-grand.co.jp/"), (("高山グリーンホテル", "takayama green"), "https://www.takayama-gh.com/"),
    (("くさかべアルメリア",), "https://www.armeria.co.jp/"), (("奥飛騨ガーデンホテル焼岳",), "https://www.okuhida-gh.com/"),
    (("オテル・ド・マロニエ", "オテルドマロニエ"), "https://www.marronnier.co.jp/"), (("白船グランドホテル",), "https://www.shirafune.net/"),
    (("浜の湯",), "https://www.hamanoyu.co.jp/"), (("和泉荘",), "https://www.izumisou.com/"),
    (("瑠璃光",), "https://rurikoh.jp/"), (("旅亭懐石 のとや", "粟津温泉 のとや"), "https://www.notoya.co.jp/"),
    (("まつや千千",), "https://www.matsuyasenisen.co.jp/"), (("ぐらばあ亭",), "https://www.glover-tei.jp/"),
    (("アルピコプラザホテル",), "https://www.alpico-plaza-hotel.jp/"), (("カヌチャベイ",), "https://www.kanucha.jp/"),
    (("hotel omoto", "onsen hotel omoto"), "https://hotel-omoto.jp/"),
    (("カフー リゾート", "カフーリゾート", "kafuu"), "https://www.kafuu-okinawa.jp/"), (("セトレ キャナル", "hotel setre"), "https://www.hotelsetre.com/nagoya/"),
    (("紋別プリンスホテル",), "https://www.mombetsu-prince.com/"), (("ガトーキングダム",), "https://www.gateauxkingdom.com/"),
    (("naspaニューオータニ", "ニューオータニ", "new otani"), "https://www.newotani.co.jp/"),
    (("エンゼルグランディア",), "https://www.angel-g.co.jp/"), (("わんわんパラダイス",), "https://www.izumigo.co.jp/dog/"),
    (("ドーミーイン", "多美迎", "dormy inn", "御宿 野乃", "御宿野乃", "ラビスタ", "共立リゾート", "高山桜庵", "高山櫻庵", "ビーチタワー沖縄"), "https://dormy-hotels.com/"),
    (("マイステイズ", "mystays", "アートホテル", "art hotel", "フレックステイ", "亀の井ホテル", "龜之井"), "https://www.mystays.com/"),
    (("リッチモンドホテル", "里士滿", "richmond hotel"), "https://richmondhotel.jp/"),
    (("ダイワロイネット", "大和魯內", "daiwa roynet", "del style"), "https://www.daiwaroynet.jp/"),
    (("東急ステイ", "tokyu stay"), "https://www.tokyustay.co.jp/"),
    (("ハイアット", "hyatt"), "https://www.hyatt.com/ja-JP/home"),
    (("マリオット", "marriott", "シェラトン", "sheraton", "ウェスティン", "westin", "フェアフィールド", "fairfield", "コートヤード", "courtyard", "tiad"), "https://www.marriott.com/ja/default.mi"),
    (("ヒルトン", "hilton", "コンラッド", "conrad", "ダブルツリー", "doubletree"), "https://hiltonhotels.jp/"),
    (("anaクラウンプラザ", "インターコンチネンタル", "ホリデイ・イン", "holiday inn", "ihg"), "https://www.ihg.com/japanhotels"),
    (("グランドメルキュール", "メルキュール", "mercure", "イビス", "ibis", "ノボテル", "novotel", "スイスホテル"), "https://all.accor.com/japan/index.ja.shtml"),
    (("星野リゾート", "hoshino resort", "omo1", "omo3", "omo5", "omo7", "omo関西", "リゾナーレ", "星のや", "beb5"), "https://hoshinoresorts.com/ja/"),
    (("大江戸温泉物語", "taoya", "湯快リゾート"), "https://www.ooedoonsen.jp/"), (("グランドベース", "grand base"), "https://grandbase.jp/"),
    (("コンフォートホテル", "コンフォートイン", "コンフォートスイーツ", "comfort hotel", "hotel around takayama"), "https://www.choice-hotels.jp/"),
    (("名鉄イン", "名鐵旅館", "meitetsu inn"), "https://www.meitetsu-inn.co.jp/"),
    (("相鉄フレッサ", "相鐵fresa", "相鉄グランドフレッサ", "サンルート", "sotetsu"), "https://sotetsu-hotels.com/"),
    (("プリンスホテル", "prince hotel"), "https://www.princehotels.co.jp/"),
    (("三井ガーデン", "mitsui garden", "セレスティン"), "https://www.gardenhotels.co.jp/"),
    (("アパホテル", "apa hotel", "apa飯店"), "https://www.apahotel.com/"),
    (("東横inn", "東橫inn", "東横イン", "toyoko inn"), "https://www.toyoko-inn.com/"),
    (("スーパーホテル", "super hotel"), "https://www.superhotel.co.jp/"),
    (("ルートイン", "露櫻", "route inn", "グランヴィリオ"), "https://www.route-inn.co.jp/"),
    (("ベッセル", "維瑟爾", "vessel", "カンパーナ", "レフ "), "https://www.vessel-hotel.jp/"),
    (("カンデオホテル", "光芒", "candeo"), "https://www.candeohotels.com/ja/"),
    (("mimaru",), "https://mimaruhotels.com/jp/"), (("monday",), "https://hotel-monday.com/"),
    (("fav lux", "fav hotel", "fav "), "https://fav-hotels.com/"), (("rakuten stay",), "https://stay.rakuten.co.jp/"),
    (("minn ",), "https://staytuned.asia/ja/brands/minn/"), (("koko hotel",), "https://koko-hotels.com/"),
    (("ワシントンホテル", "華盛頓", "washington hotel", "グレイスリー", "格拉斯麗", "gracery"), "https://washington-hotels.jp/"),
    (("ホテルリソル", "hotel resol"), "https://www.resol-hotel.jp/"), (("フォルツァ", "hotel forza"), "https://www.hotel-forza.jp/"),
    (("変なホテル", "海茵娜", "henn na"), "https://www.hennnahotel.com/"), (("からくさホテル", "唐草", "karaksa"), "https://karaksahotels.com/"),
    (("ロイヤルパーク", "皇家花園", "royal park"), "https://www.royalparkhotels.co.jp/"), (("リーガロイヤル", "麗嘉皇家", "リーガプレイス", "rihga"), "https://www.rihga.co.jp/"),
    (("ホテル日航", "日航尚格", "jalシティ", "オークラ", "hotel nikko"), "https://www.okura-nikko.com/ja/"),
    (("ホテルハーヴェスト", "東急ホテル", "エクセルホテル東急"), "https://www.tokyuhotels.co.jp/"),
    (("ホテル京阪", "hotel keihan"), "https://www.keihanhotels-resorts.co.jp/"),
    (("都ホテル", "都シティ", "miyako hotel"), "https://www.miyakohotels.ne.jp/"),
    (("ロワジール", "チサン", "アンドルームス", "スクエアホテル"), "https://www.solarehotels.com/"),
    (("グリーンリッチホテル", "green rich"), "https://greenrichhotels.jp/"),
    (("リブマックスリゾート",), "https://www.livemax-resort.com/"),
    (("ホテルリブマックス",), "https://www.hotel-livemax.com/"),
    (("伊東園ホテル",), "https://www.itoenhotel.com/"),
    (("たびのホテル", "tabino hotel"), "https://tabino-hotel.jp/"),
    (("ワンファイブ", "onefive"), "https://www.onefivehotels.co.jp/"),
    (("ネストホテル", "the nest"), "https://www.nesthotel.co.jp/"),
    (("アルモントホテル", "法華クラブ"), "https://www.almont.jp/"),
    (("クインテッサホテル", "quintessa"), "https://quintessahotels.com/"),
    (("ホテルウィング", "テンザホテル"), "https://www.hotelwing.co.jp/"),
    (("オリエンタルホテル", "oriental hotel"), "https://www.oriental-hotels.com/"),
)


def _clean_hotel_name(raw_name: Any) -> str:
    txt = unicodedata.normalize("NFKC", str(raw_name or "")).split("|")[0].strip()
    txt = re.sub(r"【[^】]*】|<[^>]*>|＜[^＞]*＞", " ", txt)
    return " ".join(txt.split()).replace("\u2014", "-")


def _norm_key(raw_name: Any) -> str:
    txt = re.sub(r"（[^）]*）|\([^)]*\)", " ", _clean_hotel_name(raw_name).lower())
    return re.sub(r"[\s・･,.\-/~～!！?？&＆'’\"“”]+", "", txt)


_RULE_URLS = frozenset(url for _, url in OFFICIAL_SITE_RULES)


def resolve_official_website(hotel_name: str, existing_url: str = "", existing_direct: bool = False) -> tuple[str, bool]:
    """Resolve direct official hotel/chain website URL or honest Google official-site search."""
    clean = _clean_hotel_name(hotel_name)
    low = clean.lower()
    for keywords, site_url in OFFICIAL_SITE_RULES:
        if any(kw in low for kw in keywords):
            return site_url, True
    if existing_direct and existing_url.startswith("http") and "google.com/search" not in existing_url and existing_url not in _RULE_URLS:
        return existing_url, True
    return f"https://www.google.com/search?hl=ja&q={quote_plus(f'{clean} 公式')}", False


_CITY_JP_TOKENS: dict[str, tuple[str, ...]] = {
    "Tokyo": ("tokyo", "東京", "新宿", "渋谷", "上野", "浅草", "銀座", "品川", "池袋"),
    "Osaka": ("osaka", "大阪", "梅田", "難波", "なんば", "心斎橋", "天王寺", "新大阪"),
    "Kyoto": ("kyoto", "京都", "烏丸", "四条", "祇園", "河原町"),
    "Nagoya": ("nagoya", "名古屋", "栄", "伏見", "金山"),
    "Nagano": ("nagano", "長野", "松本", "matsumoto", "諏訪", "軽井沢"),
    "Fukuoka": ("fukuoka", "福岡", "博多", "天神"),
    "Sapporo": ("sapporo", "札幌", "すすきの", "大通"),
    "Okinawa": ("okinawa", "沖繩", "沖縄", "naha", "那覇", "那霸"),
}


def _link_query_base(hotel_name: str, city: str, stay_type: str = "city", scenic_area: str = "") -> str:
    """Build clean property search query without polluting onsen hotels with flight hub cities."""
    clean = _clean_hotel_name(hotel_name)
    if str(stay_type or "city") == "onsen_scenic":
        if len(clean) <= 5:
            sc_hint = re.sub(r"[・/（）()]+", " ", unicodedata.normalize("NFKC", str(scenic_area or ""))).strip().split(" ")[0]
            if sc_hint and sc_hint != "市區" and sc_hint not in clean:
                return f"{clean} {sc_hint}".strip()
        return clean
    city_clean = str(city or "").replace("(Naha)", "").strip()
    low = clean.lower()
    if city_clean and any(tok in low for tok in _CITY_JP_TOKENS.get(city_clean, (city_clean.lower(),))):
        return clean
    return f"{clean} {city_clean}".strip()


def build_google_hotels_url(
    hotel_name: str, city: str, checkin: str, checkout: str, stay_type: str = "city", scenic_area: str = ""
) -> str:
    """Build clean Google Hotels HKD cross-comparison URL without hub-city pollution."""
    base = _link_query_base(hotel_name, city, stay_type=stay_type, scenic_area=scenic_area)
    q = quote_plus(" ".join(p for p in (base, checkin, checkout) if p))
    return f"https://www.google.com/travel/hotels?hl=zh-HK&curr=HKD&q={q}"


def build_booking_com_url(
    hotel_name: str, city: str, checkin: str, checkout: str, stay_type: str = "city", scenic_area: str = ""
) -> str:
    """Build clean Booking.com 2A+2C (ages 10 & 7, HKD) deep link without hub-city pollution."""
    ss = quote_plus(_link_query_base(hotel_name, city, stay_type=stay_type, scenic_area=scenic_area))
    return (
        f"https://www.booking.com/searchresults.zh-tw.html?ss={ss}"
        f"&checkin={checkin}&checkout={checkout}"
        "&group_adults=2&group_children=2&age=10&age=7&no_rooms=1&selected_currency=HKD"
    )


def build_jalan_plan_url(yad_no: str, checkin: str, checkout: str) -> str:
    """Build clean Source 3 Jalan.net 2A+2C (2 adults + 2 elementary children) plan list URL."""
    if not yad_no or not re.fullmatch(r"\d{6}", str(yad_no)):
        return ""
    d1, d2 = date.fromisoformat(checkin), date.fromisoformat(checkout)
    nights = max(1, (d2 - d1).days)
    return (
        f"https://www.jalan.net/yad{yad_no}/plan/?stayYear={d1.year}&stayMonth={d1.month}"
        f"&stayDay={d1.day}&stayCount={nights}&roomCount=1&adultNum=2&child1Num=2"
        "&childPriceFlg=0,0,0,0,0&roomCrack=220000"
    )


def enrich_hotel_links(deal: dict[str, Any], yad_lookup: dict[str, str] | None = None) -> dict[str, Any]:
    """Attach official_website_url, google_hotels_url, booking_com_url, and jalan_url to a deal."""
    name = str(deal.get("hotel_name") or "")
    city = str(deal.get("city") or "")
    stay_type = str(deal.get("stay_type") or "city")
    scenic_area = str(deal.get("ikyu_area_zh") or deal.get("scenic_area") or "")
    ci = str(deal.get("checkin") or "")
    co = str(deal.get("checkout") or "")
    off_url, off_direct = resolve_official_website(
        name,
        str(deal.get("official_website_url") or ""),
        bool(deal.get("official_website_direct")),
    )
    b_url = str(deal.get("booking_url") or "")
    bcom_url = build_booking_com_url(name, city, ci, co, stay_type=stay_type, scenic_area=scenic_area)

    yad_no = str(deal.get("yad_no") or "")
    if not yad_no:
        m_yad = re.search(r"jalan\.net/yad(\d{6})", b_url)
        yad_no = m_yad.group(1) if m_yad else (yad_lookup or {}).get(_norm_key(name), "")
    j_url = build_jalan_plan_url(yad_no, ci, co) if (yad_no and ci and co) else ""

    if deal.get("primary_source") == "JTB Japan" or int(deal.get("net_jpy") or 0) > int(deal.get("list_total_jpy") or 0):
        base_jpy = int(deal.get("list_total_jpy") or deal.get("net_jpy") or 0)
        deal = {**deal, "list_total_jpy": base_jpy, "net_jpy": base_jpy, "fx_rate": JPY_TO_HKD}
    norm_deal = normalize_hotel_pricing({**deal, "fx_rate": JPY_TO_HKD}, JPY_TO_HKD)
    out = {
        **norm_deal,
        "official_website_url": off_url,
        "official_website_direct": off_direct,
        "google_hotels_url": build_google_hotels_url(name, city, ci, co, stay_type=stay_type, scenic_area=scenic_area),
        "booking_com_url": bcom_url,
        "jalan_url": j_url,
    }
    if yad_no:
        out["yad_no"] = yad_no
    return out


def enrich_all_hotel_files(data_dir: Path = DATA_DIR) -> dict[str, tuple[int, int]]:
    """Enrich all hotel JSON files in data_dir with multi-source links and return (total, direct_hp) stats."""
    yad_lookup: dict[str, str] = {}
    jalan_path = data_dir / "hotels_jalan.json"
    if jalan_path.is_file():
        for d in load_json(jalan_path).get("deals", []):
            yno = str(d.get("yad_no") or "")
            if not yno:
                m = re.search(r"jalan\.net/yad(\d{6})", str(d.get("booking_url") or ""))
                yno = m.group(1) if m else ""
            nk = _norm_key(d.get("hotel_name"))
            if nk and yno:
                yad_lookup.setdefault(nk, yno)

    stats: dict[str, tuple[int, int]] = {}
    for fname in HOTEL_JSON_FILES:
        fpath = data_dir / fname
        if not fpath.is_file():
            continue
        payload = load_json(fpath)
        enriched = [enrich_hotel_links(d, yad_lookup) for d in payload.get("deals", [])]
        direct_cnt = sum(1 for d in enriched if d.get("official_website_direct"))
        payload["deals"] = enriched
        payload["total_deals"] = len(enriched)
        save_json(payload, fpath)
        stats[fname] = (len(enriched), direct_cnt)
        logger.info("Enriched %s: %d deals (%d direct official HP)", fname, len(enriched), direct_cnt)
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    enrich_all_hotel_files()
