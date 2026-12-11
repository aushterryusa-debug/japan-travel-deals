"""Curated attractions across Nagoya, Chubu, and Hokuriku buckets with Jalan keywords."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote_plus

MAPS_SEARCH_BASE = os.environ.get("GOOGLE_MAPS_SEARCH_URL", "https://www.google.com/maps/search/")

# Row fields: spot_id, name_zh, tag_zh, access_zh, maps_query, region_bucket, ikyu_area_id, zone_id, lat, lng, city, ja_kws
_SpotRow = tuple[str, str, str, str, str, str, str, str, float, float, str, tuple[str, ...]]

_RAW_SPOTS: tuple[_SpotRow, ...] = (
    ("CHB-GHIBLI", "吉卜力公園 (ジブリパーク)", "親子必去", "名古屋站搭地鐵至藤丘轉リニモ愛・地球博紀念公園站", "Ghibli Park Nagakute", "NAGOYA", "city_nagoya", "NGO_CITY", 35.1764, 137.0886, "長久手", ("ジブリパーク", "愛・地球博記念公園")),
    ("CHB-LEGOLAND", "名古屋樂高樂園 (LEGOLAND Japan)", "親子樂園", "名古屋站搭青波線 24 分直達金城ふ頭站", "LEGOLAND Japan Nagoya", "NAGOYA", "city_nagoya", "NGO_CITY", 35.0505, 136.8434, "名古屋", ("レゴランド", "LEGOLAND")),
    ("CHB-SCMAGLEV", "JR 磁浮・鐵道館 (リニア・鉄道館)", "親子鐵道", "名古屋站搭青波線 24 分至金城ふ頭站步 2 分", "SCMAGLEV and Railway Park", "NAGOYA", "city_nagoya", "NGO_CITY", 35.0487, 136.8511, "名古屋", ("リニア・鉄道館", "リニア鉄道館")),
    ("CHB-NAGOYACASTLE", "名古屋城 · 本丸御殿 & 金鯱橫丁", "歷史名城", "地鐵名城線名古屋城站步行約 5 分鐘", "Nagoya Castle", "NAGOYA", "city_nagoya", "NGO_CITY", 35.1856, 136.8990, "名古屋", ("名古屋城", "本丸御殿", "金シャチ横丁")),
    ("CHB-PORTAQUA", "名古屋港水族館", "親子水族館", "地鐵名港線名古屋港站步行約 5 分鐘", "Port of Nagoya Public Aquarium", "NAGOYA", "city_nagoya", "NGO_CITY", 35.0910, 136.8780, "名古屋", ("名古屋港水族館",)),
    ("CHB-ATSUTA", "熱田神宮", "千年名社", "名鐵神宮前站步行約 3 分 / JR 熱田站步 8 分", "Atsuta Jingu Nagoya", "NAGOYA", "city_nagoya", "NGO_CITY", 35.1277, 136.9087, "名古屋", ("熱田神宮",)),
    ("CHB-HIGASHIYAMA", "東山動植物園", "親子動物", "地鐵東山線東山公園站步行約 3 分鐘", "Higashiyama Zoo and Botanical Gardens", "NAGOYA", "city_nagoya", "NGO_CITY", 35.1544, 136.9765, "名古屋", ("東山動植物園", "東山動物園")),
    ("CHB-OSU", "大須觀音 · 大須商店街", "古剎美食街", "地鐵鶴舞線大須觀音站步行約 3 分鐘", "Osu Kannon Nagoya", "NAGOYA", "city_nagoya", "NGO_CITY", 35.1597, 136.8998, "名古屋", ("大須観音", "大須商店街")),
    ("CHB-MIRAI", "中部電力 MIRAI TOWER · 綠洲21", "城市地標", "地鐵榮/久屋大通站步行約 3 分鐘", "Chubu Electric Power MIRAI TOWER", "NAGOYA", "city_nagoya", "NGO_CITY", 35.1723, 136.9083, "名古屋", ("MIRAI TOWER", "名古屋テレビ塔", "オアシス21")),
    ("CHB-NORITAKE", "則武之森 · 豐田產業技術紀念館", "親子見學", "名古屋站步行約 12 分 / 榮生站步 3 分", "Toyota Commemorative Museum of Industry and Technology", "NAGOYA", "city_nagoya", "NGO_CITY", 35.1822, 136.8763, "名古屋", ("トヨタ産業技術記念館", "ノリタケの森")),
    ("CHB-INUYAMACASTLE", "國寶犬山城", "現存天守", "名鐵犬山遊園站步行約 15 分鐘", "Inuyama Castle", "NAGOYA", "gamagori_inuyama", "NGO_INUYAMA", 35.3883, 136.9392, "犬山", ("犬山城", "国宝犬山城")),
    ("CHB-INUYAMATOWN", "犬山城下町 · 三光稻荷神社", "老街鳥居", "名鐵犬山站步行約 12 分鐘", "Sanko Inari Shrine Inuyama", "NAGOYA", "gamagori_inuyama", "NGO_INUYAMA", 35.3863, 136.9403, "犬山", ("三光稲荷神社", "犬山城下町")),
    ("CHB-MEIJIMURA", "博物館明治村 / 日本猴園", "親子樂園", "名鐵犬山站搭名鐵巴士約 10-20 分鐘", "Museum Meiji-Mura Inuyama", "NAGOYA", "gamagori_inuyama", "NGO_INUYAMA", 35.3413, 136.9882, "犬山", ("博物館明治村", "明治村", "日本モンキーパーク")),
    ("CHB-LAGUNASIA", "拉格娜登堡 (Lagunasia 蒲郡)", "親子樂園", "JR 蒲郡站免費接駁巴士約 15 分鐘", "Laguna Ten Bosch Gamagori", "NAGOYA", "gamagori_inuyama", "NGO_GAMAGORI", 34.8087, 137.2747, "蒲郡", ("ラグナシア", "ラグーナテンボス")),
    ("CHB-TAKESHIMA", "竹島水族館 · 八百富神社", "海島水族館", "JR 蒲郡站步行約 15 分鐘", "Takeshima Aquarium Gamagori", "NAGOYA", "gamagori_inuyama", "NGO_GAMAGORI", 34.8152, 137.2356, "蒲郡", ("竹島水族館", "八百富神社", "竹島")),
    ("CHB-MINAMICHITA", "南知多海灘樂園 · 玩具王國", "親子樂園", "名鐵知多奧田站步行約 15 分鐘", "Minami Chita Beach Land", "NAGOYA", "gamagori_inuyama", "NGO_MINAMICHITA", 34.7772, 136.8650, "南知多", ("南知多ビーチランド", "おもちゃ王国")),
    ("CHB-IRAGO", "伊良湖岬燈塔 · 戀路之濱", "海角絕景", "豐橋站搭豐鐵巴士至伊良湖岬直達", "Cape Irago Lighthouse", "NAGOYA", "gamagori_inuyama", "NGO_IRAGO", 34.5800, 137.0156, "田原", ("伊良湖岬", "恋路ヶ浜")),
    ("CHB-SHIRAKAWAGO", "白川鄉合掌村 (世界遺產)", "世界遺產", "高山站/金澤站搭濃飛・北鐵高速巴約 50-75 分", "Shirakawa-go Historic Village", "CHUBU", "hidatakayama_okuhida", "NGO_TAKAYAMA", 36.2576, 136.9062, "白川鄉", ("白川郷", "合掌造り")),
    ("CHB-SANMACHI", "高山老街 (三町傳統建造物群)", "江戶古街", "JR 高山站步行約 12 分鐘", "Sanmachi Suji Takayama", "CHUBU", "hidatakayama_okuhida", "NGO_TAKAYAMA", 36.1422, 137.2602, "高山", ("古い町並", "さんまち通り", "高山上三之町")),
    ("CHB-MIYAGAWA", "宮川朝市 · 高山陣屋", "傳統市集", "JR 高山站步行約 10 分鐘", "Miyagawa Morning Market Takayama", "CHUBU", "hidatakayama_okuhida", "NGO_TAKAYAMA", 36.1438, 137.2588, "高山", ("宮川朝市", "高山陣屋")),
    ("CHB-HIDANOSATO", "飛驒之里 (合掌民俗村)", "民俗公園", "JR 高山站搭濃飛巴士約 10 分鐘", "Hida Folk Village Hida no Sato", "CHUBU", "hidatakayama_okuhida", "NGO_TAKAYAMA", 36.1325, 137.2348, "高山", ("飛騨の里",)),
    ("CHB-SHINHOTAKA", "新穗高高空雙層纜車", "雪山絕景", "高山濃飛巴士中心搭巴士約 105 分直達", "Shinhotaka Ropeway", "CHUBU", "hidatakayama_okuhida", "NGO_TAKAYAMA", 36.2804, 137.5739, "奧飛驒", ("新穂高ロープウェイ",)),
    ("CHB-HIRAYU", "奧飛驒 平湯大瀑布 · ひらゆの森", "秘湯名瀑", "高山搭濃飛巴士約 60 分至平湯溫泉", "Hirayu no Mori Okuhida", "CHUBU", "hidatakayama_okuhida", "NGO_TAKAYAMA", 36.1856, 137.5542, "奧飛驒", ("ひらゆの森", "平湯大滝", "平湯温泉")),
    ("CHB-GEROGASSHO", "下呂溫泉合掌村", "合掌民居", "JR 下呂站搭濃飛巴士約 6 分鐘", "Gero Onsen Gassho Village", "CHUBU", "gero", "NGO_GERO", 35.8126, 137.2512, "下呂", ("下呂温泉合掌村",)),
    ("CHB-GEROONSEN", "下呂溫泉街 · 白鷺之湯 & 噴泉池", "三大名泉", "JR 下呂站步行約 8 分鐘", "Gero Onsen Funsenchi", "CHUBU", "gero", "NGO_GERO", 35.8058, 137.2439, "下呂", ("下呂温泉", "白鷺の湯", "噴泉池")),
    ("CHB-GUJOHACHIMAN", "郡上八幡城 · 宗祇水古街", "水鄉名城", "岐阜搭岐阜巴士高巴約 70 分至郡上八幡", "Gujo Hachiman Castle", "CHUBU", "gero", "NGO_GERO", 35.7532, 136.9615, "郡上八幡", ("郡上八幡城", "郡上八幡", "宗祇水")),
    ("CHB-MAGOME", "馬籠宿 · 妻籠宿 (中山道木曾路)", "宿場古街", "JR 中津川站搭北惠那巴士約 25 分至馬籠", "Magome-juku Nakatsugawa", "CHUBU", "gero", "NGO_GERO", 35.5273, 137.5675, "木曾路", ("馬籠宿", "妻籠宿")),
    ("CHB-NAGASHIMA", "長島溫泉樂園 · 名古屋麵包超人兒童博物館 & 爵士之夢 Outlet", "親子樂園", "名古屋名鐵巴士中心搭直巴約 50 分直達", "Nagashima Spa Land", "CHUBU", "toba_iseshima", "NGO_ISESHIMA", 35.0308, 136.7302, "桑名", ("ナガシマスパーランド", "アンパンマンこどもミュージアム", "ジャズドリーム長島")),
    ("CHB-NABANA", "名花之里 (なばなの里 燈海花海)", "冬日燈海", "近鐵長島站搭直通巴士約 10 分鐘", "Nabana no Sato Kuwana", "CHUBU", "toba_iseshima", "NGO_ISESHIMA", 35.0846, 136.7069, "桑名", ("なばなの里",)),
    ("CHB-SUZUKA", "鈴鹿賽車場樂園 (鈴鹿サーキット)", "親子賽車", "近鐵白子站搭三重交通巴士約 20 分鐘", "Suzuka Circuit Park", "CHUBU", "toba_iseshima", "NGO_ISESHIMA", 34.8431, 136.5407, "鈴鹿", ("鈴鹿サーキット",)),
    ("CHB-ISEJINGU", "伊勢神宮 (內宮) · 托福橫丁 (おかげ横丁)", "日本聖宮", "近鐵五十鈴川站搭巴士約 6 分鐘", "Ise Grand Shrine Naiku", "CHUBU", "toba_iseshima", "NGO_ISESHIMA", 34.4550, 136.7258, "伊勢", ("伊勢神宮", "おかげ横丁")),
    ("CHB-TOBAAQUA", "鳥羽水族館 (日本飼養種類第一)", "親子水族館", "JR/近鐵鳥羽站步行約 10 分鐘", "Toba Aquarium", "CHUBU", "toba_iseshima", "NGO_ISESHIMA", 34.4817, 136.8456, "鳥羽", ("鳥羽水族館",)),
    ("CHB-SHIMASPAIN", "志摩西班牙村 & 橫山展望台", "親子樂園", "近鐵鵜方站搭直通巴士約 13 分鐘", "Shima Spain Village", "CHUBU", "toba_iseshima", "NGO_ISESHIMA", 34.3618, 136.8453, "志摩", ("志摩スペイン村", "横山展望台")),
    ("CHB-KANZANJI", "濱名湖 舘山寺纜車 · Pal Pal 遊樂園", "湖景樂園", "JR 濱松站搭遠鐵巴士約 45 分至舘山寺", "Hamanako Palpal", "CHUBU", "hamanako_kanzanji", "NGO_HAMANAKO", 34.7654, 137.6149, "濱松", ("かんざんじロープウェイ", "浜名湖パルパル")),
    ("CHB-FLOWERPARK", "濱松花卉公園 · 濱名湖花園", "季節花海", "JR 濱松站搭遠鐵巴士約 40 分直達", "Hamamatsu Flower Park", "CHUBU", "hamanako_kanzanji", "NGO_HAMANAKO", 34.7662, 137.6305, "濱松", ("はままつフラワーパーク", "浜名湖ガーデンパーク")),
    ("CHB-FUKUIDINO", "福井縣立恐龍博物館", "親子恐龍", "越前鐵道勝山站搭社區巴士約 15 分鐘", "Fukui Prefectural Dinosaur Museum", "HOKURIKU", "kaga_wakura_awara", "NGN_AWARA", 36.0827, 136.5067, "勝山", ("福井県立恐竜博物館",)),
    ("CHB-TOJINBO", "東尋坊懸崖奇岩 · 東尋坊觀光遊覽船", "海岸奇觀", "蘆原溫泉站搭京福巴士約 40 分直達", "Tojinbo Cliffs Fukui", "HOKURIKU", "kaga_wakura_awara", "NGN_AWARA", 36.2377, 136.1253, "坂井", ("東尋坊",)),
    ("CHB-ECHIZENAQUA", "越前松島水族館", "親子水族館", "蘆原溫泉站搭京福巴士約 30 分直達", "Echizen Matsushima Aquarium", "HOKURIKU", "kaga_wakura_awara", "NGN_AWARA", 36.2464, 136.1436, "坂井", ("越前松島水族館",)),
    ("CHB-AWARA", "蘆原溫泉街 · 芦湯足湯", "溫泉足湯", "越前鐵道あわら湯のまち站步行約 1 分", "Awara Onsen Ashiyu", "HOKURIKU", "kaga_wakura_awara", "NGN_AWARA", 36.2153, 136.1913, "蘆原", ("あわら温泉", "芦湯")),
    ("CHB-EIHEIJI", "曹洞宗大本山 永平寺", "千年禪寺", "JR 福井站搭特急永平寺 Liner 約 30 分直達", "Eiheiji Temple Fukui", "HOKURIKU", "kaga_wakura_awara", "NGN_AWARA", 36.0558, 136.3556, "永平寺", ("永平寺", "曹洞宗大本山永平寺")),
    ("CHB-MARUOKA", "丸岡城 (現存十二天守)", "現存天守", "蘆原溫泉/福井站搭京福巴士至丸岡城步 5 分", "Maruoka Castle Fukui", "HOKURIKU", "kaga_wakura_awara", "NGN_AWARA", 36.1522, 136.2720, "坂井", ("丸岡城",)),
    ("CHB-KENROKUEN", "兼六園 · 金澤城公園 (日本三大名園)", "三大名園", "JR 金澤站搭城下町周遊巴士約 15 分鐘", "Kenrokuen Garden Kanazawa", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.5621, 136.6626, "金澤", ("兼六園", "金沢城公園")),
    ("CHB-OMICHO", "金澤 近江町海鮮市場", "海鮮市場", "JR 金澤站步行約 15 分或搭巴士 5 分", "Omicho Market Kanazawa", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.5718, 136.6563, "金澤", ("近江町市場",)),
    ("CHB-HIGASHICHAYA", "金澤 ひがし茶屋街 (東茶屋街)", "江戶茶屋街", "JR 金澤站搭城下町周遊巴士約 12 分鐘", "Higashi Chaya District Kanazawa", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.5726, 136.6666, "金澤", ("ひがし茶屋街", "東茶屋街")),
    ("CHB-KANAZAWA21", "金澤21世紀美術館", "當代藝術", "兼六園對面步行約 3 分鐘", "21st Century Museum of Contemporary Art Kanazawa", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.5608, 136.6582, "金澤", ("金沢21世紀美術館",)),
    ("CHB-KAKUSENKEI", "山中溫泉 鶴仙溪遊步道 · あやとり橋", "溪谷步道", "JR 加賀溫泉站搭加賀周遊巴士約 30 分", "Kakusenkei Gorge Yamanaka", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.2455, 136.3746, "加賀", ("鶴仙渓", "あやとりはし", "山中温泉")),
    ("CHB-YUNOKUNI", "加賀 傳統工藝村 ゆのくにの森", "親子手作", "JR 加賀溫泉站搭加賀周遊巴士約 20 分", "Yunokuni no Mori Kaga", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.3101, 136.4184, "加賀", ("ゆのくにの森",)),
    ("CHB-WAKURANOTO", "和倉溫泉海景足湯 · 能登島水族館", "海景親子", "和倉溫泉站搭路線巴士或旅館接駁約 15 分", "Notojima Aquarium Wakura", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 37.1277, 136.9936, "七尾", ("のとじま水族館", "和倉温泉", "湯っ足りパーク")),
    ("CHB-KUROBE", "富山 黑部峽谷鐵道小火車 (宇奈月溫泉)", "峽谷小火車", "北陸新幹線黑部宇奈月溫泉站轉地鐵約 25 分", "Kurobe Gorge Railway Unazuki", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.8152, 137.5844, "黑部", ("黒部峡谷鉄道", "宇奈月温泉")),
    ("CHB-KANSUI", "富岩運河環水公園 · 富山市玻璃美術館", "都市水景", "JR 富山站北口步行約 9 分鐘", "Fugan Canal Kansui Park Toyama", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.7069, 137.2136, "富山", ("富岩運河環水公園", "富山市ガラス美術館")),
    ("CHB-AMAHARASHI", "雨晴海岸 (女岩與立山連峰絕景)", "雪山海景", "JR 冰見線雨晴站步行約 5 分鐘", "Amaharashi Coast Toyama", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.8159, 137.0394, "高岡", ("雨晴海岸",)),
    ("CHB-GOKAYAMA", "世界遺產 五箇山合掌村 (相倉・菅沼)", "世界遺產", "JR 新高岡站搭世界遺產巴士約 65 分直達", "Gokayama Ainokura Village", "HOKURIKU", "kaga_wakura_awara", "NGO_KAGA_WAKURA", 36.4258, 136.9355, "南礪", ("五箇山", "相倉合掌造り集落", "菅沼合掌造り集落")),
)


def _maps_url(query: str) -> str:
    return f"{MAPS_SEARCH_BASE}?api=1&query={quote_plus(query)}"


def to_catalog_dicts() -> list[dict[str, Any]]:
    """Build EXTRA_CATALOG_SPOTS list for client-side attraction catalog and matching."""
    return [
        {
            "spot_id": sid,
            "name_zh": name,
            "tag_zh": tag,
            "access_zh": acc,
            "maps_url": _maps_url(mq),
            "region_bucket": bucket,
            "ikyu_area_id": ikyu_id,
            "zone_id": zid,
            "lat": lat,
            "lng": lng,
            "city": city,
        }
        for sid, name, tag, acc, mq, bucket, ikyu_id, zid, lat, lng, city, _ in _RAW_SPOTS
    ]


EXTRA_CATALOG_SPOTS: list[dict[str, Any]] = to_catalog_dicts()

SPOT_JA_KEYWORDS: dict[str, tuple[str, ...]] = {row[1]: row[11] for row in _RAW_SPOTS}

_BY_ID: dict[str, _SpotRow] = {row[0]: row for row in _RAW_SPOTS}


def zone_tuple(*spot_ids: str) -> tuple[tuple[str, str, str, str], ...]:
    """Return (name_zh, tag_zh, access_zh, maps_query) tuples for ZONE_SPOTS / SUBAREA_SPOTS."""
    return tuple((_BY_ID[sid][1], _BY_ID[sid][2], _BY_ID[sid][3], _BY_ID[sid][4]) for sid in spot_ids)
