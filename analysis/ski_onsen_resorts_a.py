"""Local-Japanese Ski & Onsen Resorts north of Nagoya - Part A (Gifu/Hida & Hokuriku, SKI-01..SKI-14) + KML export."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus
from xml.sax.saxutils import escape as xml_escape

MAPS_SEARCH_BASE = os.environ.get("GOOGLE_MAPS_SEARCH_URL", "https://www.google.com/maps/search/")
MAPS_DIR_BASE = os.environ.get("GOOGLE_MAPS_DIR_URL", "https://www.google.com/maps/dir/")


def mk_ski_resort(raw: dict[str, Any]) -> dict[str, Any]:
    """Build normalized ski-onsen resort record with dual coords, Maps & Jalan 2A+2C URLs."""
    maps_q = str(raw["maps_query_ja"])
    ski_ja = str(raw["ski_ja"])
    gmap_dest = str(raw["gmap_dest"])
    yad = str(raw.get("jalan_yad") or "").strip()
    kw = str(raw.get("jalan_kw_ja") or raw["name_ja"])
    if yad:
        jalan_url = (
            f"https://www.jalan.net/yad{yad}/plan/"
            "?stayYear=2026&stayMonth=12&stayDay=25&stayCount=2&roomCount=1"
            "&adultNum=2&child1Num=2&childPriceFlg=0,0,0,0,0&roomCrack=220000"
        )
    else:
        jalan_url = (
            f"https://www.jalan.net/uw/uwp2011/uww2011init.do?keyword={quote_plus(kw.encode('cp932', 'ignore'))}"
            "&stayYear=2026&stayMonth=12&stayDay=25&stayCount=2&roomCount=1"
            "&adultNum=2&child1Num=2&childPriceFlg=0,0,0,0,0&roomCrack=220000"
        )
    ski_lat, ski_lng = float(raw["ski_lat"]), float(raw["ski_lng"])
    hotel_lat, hotel_lng = float(raw["hotel_lat"]), float(raw["hotel_lng"])
    return {
        **raw,
        "lat": ski_lat, "lng": ski_lng,
        "ski_lat": ski_lat, "ski_lng": ski_lng,
        "hotel_lat": hotel_lat, "hotel_lng": hotel_lng,
        "hotel_ja": str(raw["hotel_ja"]), "link_zh": str(raw["link_zh"]),
        "beginner_tier": str(raw["beginner_tier"]),
        "beginner_slope_ja": str(raw["beginner_slope_ja"]),
        "bus_booking_status": str(raw["bus_booking_status"]),
        "bus_booking_zh": str(raw["bus_booking_zh"]),
        "bus_official_url": str(raw["bus_official_url"]),
        "bus_official_label_zh": str(raw["bus_official_label_zh"]),
        "kind": "ski",
        "map_regions": ["ALL_JAPAN", "SKI_NORTH", str(raw["base_region"])],
        "maps_url": f"{MAPS_SEARCH_BASE}?api=1&query={quote_plus(maps_q)}",
        "ski_maps_url": f"{MAPS_SEARCH_BASE}?api=1&query={quote_plus(ski_ja)}",
        "hotel_maps_url": f"{MAPS_SEARCH_BASE}?api=1&query={quote_plus(maps_q)}",
        "gmap_from_nagoya_url": (
            f"{MAPS_DIR_BASE}?api=1&origin=Nagoya+Station"
            f"&destination={quote_plus(gmap_dest)}&travelmode=transit"
        ),
        "gmap_to_komatsu_url": (
            f"{MAPS_DIR_BASE}?api=1&origin={quote_plus(gmap_dest)}"
            "&destination=Komatsu+Airport&travelmode=transit"
        ),
        "jalan_2a2c_url": jalan_url,
    }


def write_ski_onsen_kml(
    resorts: tuple[dict[str, Any], ...] | list[dict[str, Any]], out_path: Path
) -> None:
    """Export ski resort and onsen hotel pins to a 2-folder UTF-8 Google My Maps KML file."""
    n = len(resorts)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<kml xmlns="http://www.opengis.net/kml/2.2">',
        "<Document>",
        f"<name>名古屋以北・滑雪溫泉渡假村 {n} 選 (滑雪場＋溫泉酒店雙座標)</name>",
        "<description>Nagoya North Ski &amp; Onsen Resorts (Gifu, Hokuriku, Nagano, Myoko) for Car-Free Family Trips</description>",
        "<Folder>",
        f"<name>⛷️ 滑雪場 スキー場 ({n})</name>",
    ]
    for r in resorts:
        access_lbl = "ゲレンデ直結・徒歩0-3分" if r.get("access_type") == "direct" else "温泉宿・駅無料送迎／至近"
        fit_lbl = " | 名古屋入→小松走順路" if r.get("ngo_kmq_fit") else ""
        ski_desc = (
            f"{r['title_zh']} ({access_lbl}{fit_lbl})\n"
            f"スキー場: {r['ski_ja']}\n"
            f"初學評級: {r['beginner_tier']}級 | {r['beginner_slope_ja']}\n"
            f"免自駕巴士預約: {r['bus_booking_zh']}\n"
            f"溫泉酒店: {r['hotel_ja']} ({r['link_zh']})\n"
            f"親子玩雪: {r['kids_zh']}\n"
            f"12月下旬雪況: {r['dec_snow_zh']}\n"
            f"名古屋出發: {r['from_nagoya_zh']}\n"
            f"往小松機場: {r['to_komatsu_zh']}"
        )
        lines.extend([
            "<Placemark>",
            f"<name>{xml_escape(str(r['ski_ja']))}</name>",
            f"<description>{xml_escape(ski_desc)}</description>",
            f"<Point><coordinates>{r['ski_lng']},{r['ski_lat']},0</coordinates></Point>",
            "</Placemark>",
        ])
    lines.extend(["</Folder>", "<Folder>", f"<name>♨️ 溫泉渡假酒店 ({n})</name>"])
    for r in resorts:
        access_lbl = "ゲレンデ直結・徒歩0-3分" if r.get("access_type") == "direct" else "温泉宿・駅無料送迎／至近"
        fit_lbl = " | 名古屋入→小松走順路" if r.get("ngo_kmq_fit") else ""
        hotel_desc = (
            f"{r['title_zh']} ({access_lbl}{fit_lbl})\n"
            f"溫泉渡假酒店: {r['hotel_ja']}\n"
            f"温泉・源泉: {r['onsen_ja']}\n"
            f"雪場⇄酒店: {r['ski_ja']} ({r['link_zh']})\n"
            f"官方巴士預約: {r['bus_official_label_zh']} {r['bus_official_url']}\n"
            f"簡介: {r['summary_zh']}"
        )
        lines.extend([
            "<Placemark>",
            f"<name>{xml_escape(str(r['hotel_ja']))}</name>",
            f"<description>{xml_escape(hotel_desc)}</description>",
            f"<Point><coordinates>{r['hotel_lng']},{r['hotel_lat']},0</coordinates></Point>",
            "</Placemark>",
        ])
    lines.extend(["</Folder>", "</Document>", "</kml>", ""])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".kml.tmp")
    tmp.write_text("\n".join(lines), encoding="utf-8")
    tmp.replace(out_path)


SKI_ONSEN_RESORTS_A: tuple[dict[str, Any], ...] = (
    mk_ski_resort({
        "resort_id": "SKI-01", "corridor": "GIFU_HIDA", "base_region": "CHUBU",
        "ngo_kmq_fit": True, "access_type": "direct",
        "ski_lat": 35.97320, "ski_lng": 136.80920, "hotel_lat": 35.97703, "hotel_lng": 136.80886,
        "beginner_tier": "A", "bus_booking_status": "tour_taxi", "pin_short_zh": "白鳥リゾート(初級8°)",
        "name_ja": "ウイングヒルズ白鳥リゾート × 満天の宿 ／ ホテルヴィラ・ウイング",
        "title_zh": "白鳥 Winghills 滑雪渡假村 × 滿天之宿／Villa Wing",
        "ski_ja": "ウイングヒルズ白鳥リゾート",
        "hotel_ja": "満天の宿／ホテルヴィラ・ウイング", "link_zh": "徒歩3-5分直達雪場",
        "onsen_ja": "満天の湯（炭酸水素塩温泉・個室露天風呂）",
        "beginner_slope_ja": "センター下部(平均8-10°)＋魔毯；中上部偏中級，初學大人小童留山麓練習最穩陣",
        "bus_booking_zh": "名古屋搭岐阜バス高速白川郷線至白鳥(要予約)再轉的士25分，或訂名古屋直行スキーバスツアー",
        "bus_official_url": "https://www.highwaybus.com/gp/index", "bus_official_label_zh": "🚌 岐阜高速バス預約",
        "kids_zh": "キッズパーク（雪盆專區＋電動步道）",
        "dec_snow_zh": "12月中下旬人工造雪＋天然雪穩定開滑",
        "from_nagoya_zh": "名古屋搭JR/岐阜巴士至美濃白鳥站轉送迎/的士約25分（或名鐵直通滑雪巴約2h15m）",
        "to_komatsu_zh": "白鳥落山經九頭竜/福井站轉北陸新幹線往小松站約2.5-3小時",
        "summary_zh": "奧美濃罕見同時擁有「全室天然溫泉露天風呂和風旅館（満天の宿）」及雪道步行3分直結酒店（ヴィラ・ウイング），Gondola直達山頂，毗鄰天然溫泉満天の湯。",
        "maps_query_ja": "ウイングヒルズ白鳥リゾート 満天の宿 岐阜県郡上市",
        "gmap_dest": "Winghills Shirotori Resort", "jalan_yad": "376313", "jalan_kw_ja": "ウイングヒルズ白鳥 満天の宿",
    }),
    mk_ski_resort({
        "resort_id": "SKI-02", "corridor": "GIFU_HIDA", "base_region": "CHUBU",
        "ngo_kmq_fit": False, "access_type": "direct",
        "ski_lat": 35.94373, "ski_lng": 136.92693, "hotel_lat": 35.94520, "hotel_lng": 136.92830,
        "beginner_tier": "B", "bus_booking_status": "rsv_req", "pin_short_zh": "鷲ヶ岳(初級13°偏急)",
        "name_ja": "鷲ヶ岳スキー場 × 鷲ヶ岳高原ホテル・レインボー",
        "title_zh": "鷲岳滑雪場 × 鷲岳高原彩虹酒店",
        "ski_ja": "鷲ヶ岳スキー場",
        "hotel_ja": "鷲ヶ岳高原ホテル・レインボー", "link_zh": "徒歩0分直結",
        "onsen_ja": "鷲ヶ岳温泉 WASSPA（ワスパ／旧鷲の湯・露天＆サウナ）",
        "beginner_slope_ja": "イーグル/パノラマ(平均13-15°・最大20°+)⚠️零經驗大人偏快，只宜熊貓雪樂園或有剎車基礎",
        "bus_booking_zh": "名鐵巴士中心搭冬季直通滑雪巴士(要事前預約，12月下旬運行)",
        "bus_official_url": "https://ski.washigatake.jp/access/", "bus_official_label_zh": "🚌 鷲ヶ岳直行バス案内",
        "kids_zh": "パンダルマンキッズパーク",
        "dec_snow_zh": "造雪能力強，12月中旬已開滑",
        "from_nagoya_zh": "名鐵巴士中心搭冬季直通高速滑雪巴士約1小時50分直達酒店門口",
        "to_komatsu_zh": "搭巴士返郡上八幡/岐阜轉JR北上往金澤・小松約3.5小時",
        "summary_zh": "真正徒歩0分 Ski-in/Ski-out 官方直結酒店，連通大型溫浴設施 WASSPA，小朋友雪具租借與熊貓兒童滑雪學校配套極齊。",
        "maps_query_ja": "鷲ヶ岳高原ホテルレインボー 岐阜県郡上市",
        "gmap_dest": "Washigatake Kogen Hotel Rainbow", "jalan_yad": "331171", "jalan_kw_ja": "鷲ヶ岳高原ホテル レインボー",
    }),
    mk_ski_resort({
        "resort_id": "SKI-03", "corridor": "GIFU_HIDA", "base_region": "CHUBU",
        "ngo_kmq_fit": False, "access_type": "direct",
        "ski_lat": 35.99071, "ski_lng": 136.86974, "hotel_lat": 35.98460, "hotel_lng": 136.88191,
        "beginner_tier": "A", "bus_booking_status": "rsv_req", "pin_short_zh": "高鷲ダイナ(初級7°)",
        "name_ja": "高鷲スノーパーク＆ダイナランド × ホテル ヴィラ・モンサン",
        "title_zh": "高鷲 Snow Park ＆ Dynaland × Villa Mont Saint",
        "ski_ja": "高鷲スノーパーク・ダイナランド",
        "hotel_ja": "ホテル ヴィラ・モンサン", "link_zh": "徒歩3分至ダイナランド",
        "onsen_ja": "館内大浴場＋近隣「湯の平温泉」「牧歌の里温泉 牧華」（車10分）",
        "beginner_slope_ja": "ダイナランド「パラダイスA」(平均7-9°闊緩坡)＋魔毯，初學請認準ダイナランド山麓",
        "bus_booking_zh": "名古屋搭高速巴至ひるがの高原(要予約)+接駁，或名古屋直行スキーバス",
        "bus_official_url": "https://www.gifubus.co.jp/highway/shirakawago.html", "bus_official_label_zh": "🚌 岐阜バス名古屋高速線",
        "kids_zh": "ユキノス（室內外親子雪遊場）",
        "dec_snow_zh": "西日本最大級31雪道，12月下旬雪量充足",
        "from_nagoya_zh": "名古屋搭冬季直通滑雪巴士約2小時直達高鷲/ダイナランド",
        "to_komatsu_zh": "返岐阜/美濃太田轉JR北上或經白川鄉巴士往金澤・小松",
        "summary_zh": "西日本最大雙聯雪場（15人大纜車直上山頂4,900m長滑道），ホテルヴィラ・モンサン距Dynaland雪道步行3分鐘。",
        "maps_query_ja": "高鷲スノーパーク ホテルヴィラモンサン",
        "gmap_dest": "Takasu Snow Park", "jalan_yad": "312932", "jalan_kw_ja": "ホテル ヴィラ・モンサン 高鷲",
    }),
    mk_ski_resort({
        "resort_id": "SKI-04", "corridor": "GIFU_HIDA", "base_region": "CHUBU",
        "ngo_kmq_fit": False, "access_type": "direct",
        "ski_lat": 35.95151, "ski_lng": 136.94049, "hotel_lat": 35.95187, "hotel_lng": 136.93539,
        "beginner_tier": "A", "bus_booking_status": "tour_taxi", "pin_short_zh": "ホワイトピア(初級9°)",
        "name_ja": "ホワイトピアたかす × センターハウス宿泊棟",
        "title_zh": "White Pia 高鷲滑雪場直結住宿",
        "ski_ja": "ホワイトピアたかす",
        "hotel_ja": "ホワイトピア宿泊棟", "link_zh": "徒歩0秒(樓上即房)",
        "onsen_ja": "展望大浴場（近隣：鷲の湯・湯の平温泉）",
        "beginner_slope_ja": "エコーペア初級(平均9-10°)＋圍欄雪盆區，設全套雪具雪衣租借",
        "bus_booking_zh": "無鐵路直達，需搭名古屋出發直行スキーバス(要予約)或郡上白鳥轉的士25分",
        "bus_official_url": "https://whitepia.jp/", "bus_official_label_zh": "🚌 ホワイトピア公式交通",
        "kids_zh": "キッズゲレンデ（圍欄雪盆區）",
        "dec_snow_zh": "11月下旬率先人工造雪開季，12月穩滑",
        "from_nagoya_zh": "名古屋搭直通巴士或長良川鐵道美濃白鳥站轉的士約25分",
        "to_komatsu_zh": "返郡上/岐阜轉乘JR往北陸小松",
        "summary_zh": "Center House樓上即客房與展望大浴場，落樓0秒即踏上雪道，與鷲ヶ岳共通雪票，適合高CP早鳥玩雪。",
        "maps_query_ja": "ホワイトピアたかす 岐阜県郡上市",
        "gmap_dest": "White Pia Takasu", "jalan_yad": "", "jalan_kw_ja": "ホワイトピアたかす",
    }),
    mk_ski_resort({
        "resort_id": "SKI-05", "corridor": "GIFU_HIDA", "base_region": "CHUBU",
        "ngo_kmq_fit": False, "access_type": "direct",
        "ski_lat": 35.96750, "ski_lng": 136.92950, "hotel_lat": 35.96880, "hotel_lng": 136.93076,
        "beginner_tier": "S", "bus_booking_status": "tour_taxi", "pin_short_zh": "郡上高原(初級9°)",
        "name_ja": "郡上高原スキー場 × 郡上ヴァカンス村ホテル",
        "title_zh": "郡上高原滑雪場 × 郡上 Vacance 村酒店",
        "ski_ja": "郡上高原スキー場",
        "hotel_ja": "郡上ヴァカンス村ホテル", "link_zh": "徒歩0秒直結",
        "onsen_ja": "ホテル大浴場＋近隣「牧歌の里温泉 牧華」（季節運行シャトル）",
        "beginner_slope_ja": "ホテル前緩斜面(平均9-11°)＋雪上輪胎樂園，全場無高手衝撞，大人小童零壓力初學",
        "bus_booking_zh": "搭岐阜バス高速白川郷線至ひるがの高原SA(要予約)轉酒店事前預約迎車",
        "bus_official_url": "https://www.gifubus.co.jp/highway/shirakawago.html", "bus_official_label_zh": "🚌 岐阜バス高速預約",
        "kids_zh": "郡上高原スノーランド（雪上輪胎＋雪盆）",
        "dec_snow_zh": "12月下旬家庭雪盆區開放",
        "from_nagoya_zh": "名古屋搭岐阜巴士高速郡上線至郡上八幡轉接駁/的士",
        "to_komatsu_zh": "經白鳥/福井或高山巴士北上往小松",
        "summary_zh": "酒店正門0分鐘直對家庭專屬緩坡雪場與雪上輪胎樂園，無高速滑客橫衝直撞，幼童首次玩雪極安心。",
        "maps_query_ja": "郡上ヴァカンス村ホテル 岐阜県郡上市",
        "gmap_dest": "Gujo Vacance Mura Hotel", "jalan_yad": "309580", "jalan_kw_ja": "郡上ヴァカンス村ホテル",
    }),
    mk_ski_resort({
        "resort_id": "SKI-06", "corridor": "GIFU_HIDA", "base_region": "CHUBU",
        "ngo_kmq_fit": False, "access_type": "shuttle",
        "ski_lat": 35.95109, "ski_lng": 137.02905, "hotel_lat": 35.91490, "hotel_lng": 137.04808,
        "beginner_tier": "S", "bus_booking_status": "rsv_req", "pin_short_zh": "めいほう(初級7°)",
        "name_ja": "めいほうスキー場 × 明宝温泉 湯星館",
        "title_zh": "明寶滑雪場（笑笑羊雪樂園）× 明寶溫泉 湯星館",
        "ski_ja": "めいほうスキー場",
        "hotel_ja": "明宝温泉 湯星館＆周辺宿", "link_zh": "接駁巴／車程5分(約4.3km)",
        "onsen_ja": "明宝温泉 湯星館（星見露天風呂）",
        "beginner_slope_ja": "α5000最長5,000m初級道(平均7-9°)＋西日本最大笑笑羊魔毯雪樂園",
        "bus_booking_zh": "名古屋直行スキーバス(要予約)或岐阜バス至郡上八幡轉明宝線路線巴",
        "bus_official_url": "https://www.meihoski.co.jp/winter/access/", "bus_official_label_zh": "🚌 めいほう直行バス案内",
        "kids_zh": "ひつじのショーン ファームガーデン（西日本最大級兒童雪樂園）",
        "dec_snow_zh": "山頂海拔1,600m＋造雪機，12月下旬穩開",
        "from_nagoya_zh": "名古屋搭冬季直通巴士約2小時10分，或郡上八幡轉明寶路線巴士",
        "to_komatsu_zh": "經高山轉濃飛巴士往白川鄉・金澤・小松",
        "summary_zh": "擁有西日本最大級「笑笑羊 Shaun the Sheep」主題兒童雪樂園及5,000m超長初級道，山麓5分鐘即達天然露天溫泉湯星館及溫泉民宿街。",
        "maps_query_ja": "めいほうスキー場 明宝温泉 湯星館",
        "gmap_dest": "Meiho Ski Resort", "jalan_yad": "", "jalan_kw_ja": "明宝温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-07", "corridor": "GIFU_HIDA", "base_region": "CHUBU",
        "ngo_kmq_fit": True, "access_type": "shuttle",
        "ski_lat": 36.18480, "ski_lng": 137.55915, "hotel_lat": 36.18916, "hotel_lng": 137.55133,
        "beginner_tier": "B", "bus_booking_status": "no_rsv", "pin_short_zh": "平湯スキー場(13°偏急)",
        "name_ja": "平湯温泉スキー場 × 奥飛騨・平湯温泉郷（ひらゆの森・平田館）",
        "title_zh": "平湯溫泉滑雪場 × 奧飛驒平湯溫泉旅館群",
        "ski_ja": "平湯温泉スキー場",
        "hotel_ja": "平湯温泉旅館群(ひらゆの森・平田館)", "link_zh": "免費送迎／徒歩5分(0.85km)",
        "onsen_ja": "奥飛騨温泉郷 平湯温泉（源泉かけ流し濁り湯・ひらゆの森16露天風呂）",
        "beginner_slope_ja": "ファミリーゲレンデ(平均13°最大20°)⚠️斜度偏急偏快！零經驗建議住平湯、搭15分巴去#8ほおのき平(10°)學滑",
        "bus_booking_zh": "高山站⇔平湯濃飛路線巴【免預約】每小時1班！平湯→高山→白川郷→金澤高速巴則【要予約】(12月底現正發售)",
        "bus_official_url": "https://secure.j-bus.co.jp/hon", "bus_official_label_zh": "🚌 白川郷・金澤高速巴預約",
        "kids_zh": "ファミリーゲレンデ（緩坡雪盆區）",
        "dec_snow_zh": "100%天然粉雪，12月下旬積雪充沛",
        "from_nagoya_zh": "名古屋搭JR特急ひだ2h25m到高山站，轉濃飛巴士60分直達平湯溫泉",
        "to_komatsu_zh": "平湯搭濃飛巴士返高山經白川鄉直上金澤・小松機場（超順路！）",
        "summary_zh": "名古屋➔高山➔白川鄉➔小松大環線最順路！平湯溫泉街各一泊二食源泉旅館步行或免費送迎3-5分鐘即到雪場，吊車券更包「ひらゆの森」入浴折扣。",
        "maps_query_ja": "平湯温泉スキー場 ひらゆの森 岐阜県高山市",
        "gmap_dest": "Hirayu Onsen Ski Area", "jalan_yad": "316525", "jalan_kw_ja": "平湯温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-08", "corridor": "GIFU_HIDA", "base_region": "CHUBU",
        "ngo_kmq_fit": True, "access_type": "direct",
        "ski_lat": 36.17420, "ski_lng": 137.50380, "hotel_lat": 36.17557, "hotel_lng": 137.50220,
        "beginner_tier": "A", "bus_booking_status": "no_rsv", "pin_short_zh": "ほおのき平(初級10°)",
        "name_ja": "飛騨ほおのき平スキー場 × ジョイフル朴の木（宿儺の湯）",
        "title_zh": "飛驒朴木平滑雪場 × Joyful 朴木（宿儺之湯）",
        "ski_ja": "飛騨ほおのき平スキー場",
        "hotel_ja": "ジョイフル朴の木(宿儺の湯)", "link_zh": "徒歩0分直結正門",
        "onsen_ja": "宿儺の湯（天然炭酸水素塩泉）＆ 平湯温泉圏",
        "beginner_slope_ja": "下部ファミリー＆エアターン(平均10°闊坡)＋小次郎ランド魔毯，比平湯平緩好滑",
        "bus_booking_zh": "JR高山站搭濃飛バス平湯線42分直停「ほおのき平」【免預約・毎日運行】！去白川郷金澤段需予約",
        "bus_official_url": "https://www.nouhibus.co.jp/route_bus/shirakawago/", "bus_official_label_zh": "🚌 濃飛バス時刻・白川郷預約",
        "kids_zh": "小次郎ランド（電動步道雪盆＆雪上香蕉船）",
        "dec_snow_zh": "海拔1,200-1,550m，12月下旬天然粉雪極佳",
        "from_nagoya_zh": "JR高山站搭濃飛巴士（平湯・新穗高線）42分鐘直達「ほおのき平」站門口",
        "to_komatsu_zh": "返高山站搭濃飛巴士經白川鄉直達金澤轉JR 17分到小松",
        "summary_zh": "高山站與平湯溫泉正中間、濃飛巴士直停門口！雪場直結溫泉酒店ジョイフル朴の木（宿儺の湯），小次郎兒童雪樂園有雪上橡皮艇體驗。",
        "maps_query_ja": "飛騨ほおのき平スキー場 ジョイフル朴の木",
        "gmap_dest": "Hida Hoonokidaira Ski Field", "jalan_yad": "337616", "jalan_kw_ja": "ほおのき平 平湯温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-09", "corridor": "GIFU_HIDA", "base_region": "CHUBU",
        "ngo_kmq_fit": True, "access_type": "direct",
        "ski_lat": 36.31599, "ski_lng": 137.23306, "hotel_lat": 36.31627, "hotel_lng": 137.23542,
        "beginner_tier": "B", "bus_booking_status": "no_rsv", "pin_short_zh": "ひだ流葉(初級12°)",
        "name_ja": "ひだ流葉スキー場 × 流葉温泉 ニュートリノ",
        "title_zh": "飛驒流葉滑雪場 × 流葉溫泉 Neutrino",
        "ski_ja": "ひだ流葉スキー場",
        "hotel_ja": "流葉温泉ニュートリノ＆向かい宿", "link_zh": "徒歩0-2分直結",
        "onsen_ja": "流葉温泉 ニュートリノ（Mプラザ3階・北アルプス展望露天風呂）",
        "beginner_slope_ja": "山麓初級道(平均11-13°)，中上部偏中上級粉雪",
        "bus_booking_zh": "JR高山站／飛驒古川站搭濃飛路線巴神岡線至「流葉スキー場前」【免預約・毎日運行】",
        "bus_official_url": "https://www.nouhibus.co.jp/", "bus_official_label_zh": "🚌 濃飛バス公式時刻表",
        "kids_zh": "キッズ広場（雪盆玩雪區）",
        "dec_snow_zh": "12月下旬開滑，山頂樹冰全景",
        "from_nagoya_zh": "JR高山站或飛驒古川站搭濃飛巴士神岡線直達「流葉スキー場前」",
        "to_komatsu_zh": "經富山站轉北陸新幹線約40分直達金澤・小松",
        "summary_zh": "雪場主樓 Mプラザ 內直接設有大型天然露天溫泉「流葉温泉ニュートリノ」，滑完免出戶外即浸雪見湯，對面即溫泉民宿街。",
        "maps_query_ja": "ひだ流葉スキー場 流葉温泉ニュートリノ",
        "gmap_dest": "Hida Nagareha Ski Resort", "jalan_yad": "", "jalan_kw_ja": "ひだ流葉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-10", "corridor": "HOKURIKU", "base_region": "CHUBU",
        "ngo_kmq_fit": True, "access_type": "direct",
        "ski_lat": 36.07019, "ski_lng": 136.55592, "hotel_lat": 36.07333, "hotel_lng": 136.55555,
        "beginner_tier": "S", "bus_booking_status": "rsv_req", "pin_short_zh": "スキージャム勝山(初級4°)",
        "name_ja": "スキージャム勝山 × JAM福井勝山東急ホテル＆リゾーツ（旧ハーヴェスト勝山）",
        "title_zh": "Ski Jam 勝山 × JAM 福井勝山東急滑雪溫泉渡假村",
        "ski_ja": "スキージャム勝山（西日本最大級5,800m滑走）",
        "hotel_ja": "JAM福井勝山東急ホテル＆リゾーツ", "link_zh": "徒歩0秒(酒店出門即4°初級道＆魔毯！)",
        "onsen_ja": "法恩寺温泉 ささゆり（露天風呂・サウナ・屋内温水プール）",
        "beginner_slope_ja": "ドリーミィコース(平均僅4°最大10°！)＋林道3,000m(平均4°)＋ビキッズパーク魔毯＋手ぶら全套租借＆大人小童學校",
        "bus_booking_zh": "①勝山站＆JR福井站住客免費送迎巴【要WEB予約・當日05:00截止，12/18-4/4毎日運行・現正開放預約！】②京福バス福井站直行巴(12/28-1/3毎日・要予約)",
        "bus_official_url": "https://inquiry.talkappi.com/?f=jamresort-hp&id=1493a029839eacc3", "bus_official_label_zh": "🚌 JAM勝山官方免費接駁巴預約",
        "kids_zh": "ビキッズパーク（西日本最大級兒童雪遊＆初學專區）",
        "dec_snow_zh": "海拔1,320m＋人工造雪，12月下旬穩定開放",
        "from_nagoya_zh": "名古屋搭JR特急しらさぎ+北陸新幹線至福井站，轉えちぜん鉄道至勝山站搭酒店免費接駁巴（或福井站直通巴）",
        "to_komatsu_zh": "勝山返福井站搭北陸新幹線僅24分鐘即到小松站（或直接預約的士約55分到小松機場KMQ！）",
        "summary_zh": "【名古屋入・小松走頭號親子All-in-One王牌！】2026年4月全新升級東急渡假村，酒店出門0秒直上雪場＋天然法恩寺溫泉ささゆり＋室內溫水泳池＋距福井恐龍博物館僅10分鐘！",
        "maps_query_ja": "スキージャム勝山 ホテルハーヴェストスキージャム勝山 福井県勝山市",
        "gmap_dest": "Ski Jam Katsuyama", "jalan_yad": "333080", "jalan_kw_ja": "スキージャム勝山",
    }),
    mk_ski_resort({
        "resort_id": "SKI-11", "corridor": "HOKURIKU", "base_region": "CHUBU",
        "ngo_kmq_fit": True, "access_type": "direct",
        "ski_lat": 36.26244, "ski_lng": 136.71308, "hotel_lat": 36.26490, "hotel_lng": 136.71180,
        "beginner_tier": "S", "bus_booking_status": "rsv_req", "pin_short_zh": "白山一里野(初級8°)",
        "name_ja": "白山一里野温泉スキー場 × 一里野高原ホテル ろあん",
        "title_zh": "白山一里野溫泉滑雪場 × 一里野高原酒店 爐庵",
        "ski_ja": "白山一里野温泉スキー場",
        "hotel_ja": "一里野高原ホテル ろあん", "link_zh": "徒歩3分(280m)直達初級道",
        "onsen_ja": "白山一里野温泉（岩間温泉源泉かけ流し・総ひのき貸切風呂）",
        "beginner_slope_ja": "らくらく3,000m(平均8°)＋ふれあいゲレンデ(平均10°最大11°)＋魔毯＋手ぶら租借",
        "bus_booking_zh": "⚠️ 12月尾停開提示：金澤／加賀直行巴 (トラベル・アイ) 【12/29-1/4 年末年始休業】（12/25-28 照開，要予約）！12/29-31 請改搭①小松空港／小松站 White Ring 巴（12/25-31 照開，要予約）或②ろあん住客鶴来駅免費送迎(要予約)",
        "bus_official_url": "https://www.sam-hakusan.com/ichirino/bus/", "bus_official_label_zh": "🚌 一里野直行バス(金澤/小松/加賀)",
        "kids_zh": "キッズパーク（電動步道＋雪盆專區）",
        "dec_snow_zh": "白山豪雪帶，12月下旬開滑",
        "from_nagoya_zh": "經金澤站或小松站轉白山一里野冬季巴士／短途接駁",
        "to_komatsu_zh": "距離小松機場KMQ最近（車程約50分鐘）嘅正宗滑雪溫泉鄉！",
        "summary_zh": "石川縣最大滑雪場＋溫泉街一體化！步行3分鐘入住古民家圍爐裏炭火料理名宿「ろあん」，有檜木私人貸切風呂，離小松機場僅約50分鐘。",
        "maps_query_ja": "白山一里野温泉スキー場 一里野高原ホテルろあん",
        "gmap_dest": "Hakusan Ichirino Onsen Ski Resort", "jalan_yad": "319632", "jalan_kw_ja": "一里野高原ホテル ろあん",
    }),
    mk_ski_resort({
        "resort_id": "SKI-12", "corridor": "HOKURIKU", "base_region": "CHUBU",
        "ngo_kmq_fit": True, "access_type": "shuttle",
        "ski_lat": 36.56814, "ski_lng": 137.43032, "hotel_lat": 36.57472, "hotel_lng": 137.41694,
        "beginner_tier": "A", "bus_booking_status": "no_rsv", "pin_short_zh": "立山山麓(初級8°)",
        "name_ja": "立山山麓スキー場（極楽坂・らいちょうバレー）× ホテルテトラリゾート立山国際",
        "title_zh": "立山山麓溫泉滑雪場 × 立山國際溫泉渡假酒店",
        "ski_ja": "立山山麓スキー場",
        "hotel_ja": "ホテルテトラリゾート立山国際", "link_zh": "免費送迎巴士5分(1.4km)",
        "onsen_ja": "立山山麓温泉（重曹泉・とろとろ美人の湯）",
        "beginner_slope_ja": "極楽坂・らいちょう下部ファミリー(平均8-10°闊坡)＋滑雪學校",
        "bus_booking_zh": "富山站搭富山地鉄立山線60分至立山站【鐵路免預約】＋酒店免費接駁5分(入住前電話/備註聯絡即可)",
        "bus_official_url": "https://www.chitetsu.co.jp/", "bus_official_label_zh": "🚆 富山地鉄公式時刻表",
        "kids_zh": "キッズパーク（雪盆廣場）",
        "dec_snow_zh": "北阿爾卑斯立山豪雪，12月中旬起開滑",
        "from_nagoya_zh": "名古屋經高山或金澤至富山站，轉富山地鐵60分到立山站＋酒店免費送迎5分",
        "to_komatsu_zh": "返富山站搭北陸新幹線38分鐘直達小松站／機場巴士12分到KMQ",
        "summary_zh": "立山黑部山麓天然重曹泉「美人湯」配闊落家庭雪場，酒店提供立山站與雪場免費接駁，順遊富山市玻璃美術館及金澤。",
        "maps_query_ja": "立山山麓スキー場 立山国際ホテル 富山県",
        "gmap_dest": "Tateyama Sanroku Ski Area", "jalan_yad": "330771", "jalan_kw_ja": "立山山麓温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-13", "corridor": "HOKURIKU", "base_region": "CHUBU",
        "ngo_kmq_fit": True, "access_type": "shuttle",
        "ski_lat": 36.81320, "ski_lng": 137.58150, "hotel_lat": 36.81726, "hotel_lng": 137.58439,
        "beginner_tier": "A", "bus_booking_status": "no_rsv", "pin_short_zh": "宇奈月温泉(初級9°)",
        "name_ja": "宇奈月温泉スノーパーク × 黒部・宇奈月温泉 やまのは",
        "title_zh": "宇奈月溫泉 Snow Park × 黑部宇奈月溫泉旅館街",
        "ski_ja": "宇奈月温泉スノーパーク",
        "hotel_ja": "黒部・宇奈月温泉 やまのは", "link_zh": "溫泉街徒歩5分上免費接駁吊椅",
        "onsen_ja": "宇奈月温泉（黒部峡谷・弱アルカリ性美肌の湯）",
        "beginner_slope_ja": "第1ペア初級道(平均9-10°)＋免費雪盆廣場",
        "bus_booking_zh": "100%純鐵路【完全免預約巴士】！北陸新幹線黒部宇奈月温泉駅轉富山地鉄25分到宇奈月温泉駅步行即達",
        "bus_official_url": "https://www.unazuki-snowpark.com/", "bus_official_label_zh": "🚆 宇奈月スノーパーク公式",
        "kids_zh": "ちびっこ広場（免費雪盆玩雪區）",
        "dec_snow_zh": "12月下旬開季，可俯瞰富山灣海景",
        "from_nagoya_zh": "北陸新幹線至黑部宇奈月溫泉站，轉富山地鐵25分到宇奈月溫泉站步行即上接駁吊椅",
        "to_komatsu_zh": "黑部宇奈月溫泉站搭北陸新幹線約52分鐘直達小松站！",
        "summary_zh": "全日本罕見由千年溫泉街車站直接搭吊椅上山嘅家庭玩雪場，滑完住大型名宿「やまのは」嘆黑部峽谷展望露天風呂與松葉蟹海鮮自助餐。",
        "maps_query_ja": "宇奈月温泉スキー場 黒部・宇奈月温泉 やまのは",
        "gmap_dest": "Unazuki Snow Park", "jalan_yad": "332990", "jalan_kw_ja": "宇奈月温泉 やまのは",
    }),
    mk_ski_resort({
        "resort_id": "SKI-14", "corridor": "HOKURIKU", "base_region": "CHUBU",
        "ngo_kmq_fit": True, "access_type": "shuttle",
        "ski_lat": 36.51500, "ski_lng": 136.82083, "hotel_lat": 36.57847, "hotel_lng": 136.85281,
        "beginner_tier": "B", "bus_booking_status": "tour_taxi", "pin_short_zh": "IOX-AROSA(初級11°)",
        "name_ja": "イオックス・アローザ（IOX-AROSA）× ふくみつ華山温泉",
        "title_zh": "IOX-AROSA 滑雪場 × 福光華山溫泉",
        "ski_ja": "イオックス・アローザ（IOX-AROSA）",
        "hotel_ja": "ふくみつ華山温泉", "link_zh": "送迎／的士約12分(7.5km)",
        "onsen_ja": "ふくみつ華山温泉（自家源泉かけ流し・砂風呂）",
        "beginner_slope_ja": "山麓初級コース(平均11-13°略窄)",
        "bus_booking_zh": "JR城端線福光站【鐵路免預約】轉旅館送迎(要予約)＋由旅館去雪場需搭的士約12分",
        "bus_official_url": "https://iox-arosa.jp/", "bus_official_label_zh": "🎿 IOX-AROSA公式案内",
        "kids_zh": "キッズパーク（圍欄雪盆區）",
        "dec_snow_zh": "瑞士Arosa姊妹雪場，Gondola直上山頂",
        "from_nagoya_zh": "經金澤站轉JR城端線至福光站，搭的士/送迎約10-15分",
        "to_komatsu_zh": "離金澤僅40分、離小松機場KMQ約55分鐘車程",
        "summary_zh": "距離金澤市區最近嘅大型Gondola滑雪場，配搭山麓10分鐘車程嘅一休高分源泉掛流旅館「ふくみつ華山温泉」，適合想住金澤／加賀順道玩雪嘅家庭。",
        "maps_query_ja": "イオックスアローザ ふくみつ華山温泉 富山県南砺市",
        "gmap_dest": "IOX-AROSA", "jalan_yad": "381128", "jalan_kw_ja": "ふくみつ華山温泉",
    }),
)
