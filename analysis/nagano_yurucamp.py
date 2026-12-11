"""Nagano Prefecture (Shinshu) transit specs, NGO->TYO corridors, and 32-spot Yuru Camp export."""

from __future__ import annotations

from typing import Any

from analysis.yurucamp_spots_a import NAVITIME_ROUTE_URL, YURU_CAMP_SPOTS_A
from analysis.yurucamp_spots_b import YURU_CAMP_SPOTS_B
from analysis.yurucamp_spots_c import YURU_CAMP_SPOTS_C

NAGANO_AIRPORT_NODES: tuple[dict[str, Any], ...] = (
    {
        "id": "NGO_AIR",
        "label_zh": "中部國際機場 NGO (名古屋入)",
        "lat": 34.8584,
        "lng": 136.8054,
        "note_zh": "NGO 搭名鐵 μ-SKY 28 分到名鐵名古屋，轉乘高速巴 100-155 分直達昼神/駒ヶ根，或 JR 特急しなの 125 分直達松本。",
    },
    {
        "id": "HND_AIR",
        "label_zh": "羽田機場 HND (東京走)",
        "lat": 35.5494,
        "lng": 139.7798,
        "note_zh": "從上諏訪搭特急あずさ約 130 分到新宿，或輕井澤搭北陸新幹線 65 分到東京站，轉單軌/京急約 25-35 分去羽田。",
    },
    {
        "id": "NRT_AIR",
        "label_zh": "成田機場 NRT (東京走)",
        "lat": 35.7720,
        "lng": 140.3929,
        "note_zh": "從輕井澤搭北陸新幹線約 65 分到東京/上野，轉 N'EX 或 Skyliner 約 50-55 分直達成田機場。",
    },
)

NAGANO_REGION_META: dict[str, Any] = {
    "id": "NAGANO",
    "name_zh": "長野 · 搖曳露營聖地",
    "airport_node": NAGANO_AIRPORT_NODES[0],
    "airport_nodes": list(NAGANO_AIRPORT_NODES),
}

# Same tuple layout as ZONE_SPECS in analysis/transit_data.py:
# region, city, kind, label_zh, lat, lng, city_m, air_m, city_rt, air_rt, last_mile, tier, penalty, filter_q
NAGANO_ZONES: dict[str, tuple[Any, ...]] = {
    "NGN_CITY": (
        "NAGANO", "Nagano", "city", "松本/長野站市區", 36.2309, 137.9642, 125, 160,
        "名古屋搭 JR 特急しなの 125 分 / 新宿搭あずさ 158 分直達松本",
        "NGO 經名古屋搭特急しなの約 160 分 · HND/NRT 經東京轉乘",
        "松本站或長野站步行 3-8 分鐘", "moderate", 1.5, "松本",
    ),
    "NGN_HIRUGAMI": (
        "NAGANO", "Nagano", "onsen", "阿智村·昼神溫泉", 35.4479, 137.7161, 100, 135,
        "名鐵巴士中心搭高速巴 100 分直達昼神溫泉 (日3班予約制)",
        "NGO 搭名鐵 28 分到名鐵名古屋轉高速巴約 135 分直達",
        "昼神溫泉巴士站步行或旅館免費送迎 3-8 分鐘", "moderate", 2.0, "昼神",
    ),
    "NGN_KOMAGANE": (
        "NAGANO", "Nagano", "onsen", "駒ヶ根·早太郎溫泉", 35.7364, 137.9022, 150, 185,
        "名鐵巴士中心高速巴約 150 分直達駒ヶ根IC / 菅の台",
        "NGO 經名鐵名古屋轉高速巴約 185 分直達 (目前多數過夜盤集中昼神)",
        "駒ヶ根IC步行 3 分到こまくさの湯，或轉巴士/的士 8 分", "moderate", 2.5, "駒ヶ根",
    ),
    "NGN_SUWA": (
        "NAGANO", "Nagano", "onsen", "上諏訪/諏訪湖溫泉", 36.0460, 138.1162, 130, 175,
        "新宿搭 JR 特急あずさ 130 分直達上諏訪 · 名古屋經塩尻約 135 分",
        "NGO 轉 JR 特急しなの或 TYO 轉特急あずさ直達",
        "JR 上諏訪站步行 5-10 分鐘 (片倉館步行 8 分)", "moderate", 1.5, "諏訪",
    ),
    "NGN_TATESHINA": (
        "NAGANO", "Nagano", "onsen", "蓼科/白樺湖溫泉", 36.0825, 138.2610, 145, 190,
        "新宿搭 JR 特急あずさ 122 分到茅野站轉旅館送迎巴 25-35 分",
        "TYO 轉あずさ到茅野站或 NGO 經塩尻到茅野轉送迎巴",
        "JR 茅野站預約免費接駁巴士 25-35 分直達溫泉旅館", "moderate", 2.0, "蓼科",
    ),
    "NGN_MATSUMOTO": (
        "NAGANO", "Nagano", "onsen", "松本淺間/美ヶ原溫泉", 36.2462, 138.0015, 125, 160,
        "名古屋搭 JR 特急しなの 125 分直達松本 (新宿搭あずさ 158 分)",
        "NGO 搭名鐵轉 JR 特急しなの直達松本站",
        "松本站搭巴士或旅館免費送迎 15-20 分鐘", "moderate", 1.5, "美ヶ原",
    ),
    "NGN_KARUIZAWA": (
        "NAGANO", "Nagano", "onsen", "輕井澤/小諸溫泉", 36.3428, 138.6350, 65, 120,
        "東京/上野搭北陸新幹線 65 分一程直達輕井澤",
        "HND/NRT 經東京站轉北陸新幹線約 110-125 分",
        "輕井澤站免費接駁巴士或短程的士 5-10 分鐘", "easy", 0.5, "軽井沢",
    ),
    "NGN_HOKUSHIN": (
        "NAGANO", "Nagano", "onsen", "湯田中渋/別所/北信州溫泉", 36.7360, 138.4150, 115, 170,
        "東京搭北陸新幹線 85 分到長野站轉長野電鐵特急 45 分",
        "TYO 搭北陸新幹線到長野 / NGO 搭しなの到長野",
        "溫泉站旅館免費接駁或短程的士 5-10 分鐘", "moderate", 2.5, "長野",
    ),
}

NAGANO_ONSEN_RULES: tuple[Any, ...] = (
    (("木曽福島", "きそふくしま", "木曽駒", "安曇野", "穂高", "白馬", "大町"), "NGN_MATSUMOTO", (("大町", "白馬"), {"city_m": 185, "air_m": 220, "tier": "long", "penalty": 5.0})),
    (("昼神", "阿智", "飯田", "殿岡", "伊賀良", "伊那華", "茶臼山"), "NGN_HIRUGAMI", (("茶臼山",), {"city_m": 160, "air_m": 195, "tier": "long", "penalty": 7.5, "last_mile": "山區無鐵路直達，須由飯田山本IC轉長途接駁或自駕"})),
    (("駒ヶ根", "早太郎", "伊那市", "伊那北"), "NGN_KOMAGANE", None),
    (("蓼科", "白樺湖", "茅野", "八ヶ岳", "霧ヶ峰", "唐沢鉱泉", "明治温泉", "御射鹿"), "NGN_TATESHINA", (("唐沢鉱泉", "明治温泉", "御射鹿"), {"city_m": 175, "air_m": 215, "tier": "long", "penalty": 5.5, "last_mile": "奧蓼科山路較深，冬季須預約茅野站旅館接駁車並注意積雪"})),
    (("上諏訪", "下諏訪", "諏訪"), "NGN_SUWA", None),
    (("軽井沢", "輕井澤", "小諸", "菱野", "北軽井沢"), "NGN_KARUIZAWA", (("北軽井沢",), {"city_m": 105, "air_m": 160, "tier": "long", "penalty": 5.0, "last_mile": "輕井澤站轉乘草輕巴士約 40 分上山，冬季積雪"})),
    (("湯田中", "渋", "別所", "野沢", "志賀", "松代", "戸倉", "上田", "田沢温泉", "黒姫", "飯綱"), "NGN_HOKUSHIN", None),
    (("松本", "美ヶ原", "美ケ原", "浅間"), "NGN_MATSUMOTO", None),
)

NAGANO_MAP_EDGES: tuple[tuple[Any, ...], ...] = (
    ("NGO_AIR", "NGO_CITY", "rail", "名鐵 μ-SKY 28分", [[34.9000, 136.8350], [35.0150, 136.8900]]),
    ("NGO_CITY", "NGN_HIRUGAMI", "bus", "高速巴 100分", [[35.3328, 137.1300], [35.4875, 137.5000]]),
    ("NGO_CITY", "NGN_MATSUMOTO", "rail", "特急しなの 125分", [[35.4875, 137.5000], [35.8439, 137.6947], [36.1144, 137.9481]]),
    ("NGN_HIRUGAMI", "NGN_KOMAGANE", "bus", "伊那谷約 50分", [[35.5147, 137.8219]]),
    ("NGN_HIRUGAMI", "NGN_SUWA", "bus", "直通巴90分 / 飯田線130分", [[35.6100, 137.9100], [35.9800, 138.0500]]),
    ("NGN_KOMAGANE", "NGN_SUWA", "rail", "JR飯田線約 65-75分", [[35.8400, 137.9600], [36.0572, 138.0442]]),
    ("NGN_SUWA", "NGN_TATESHINA", "bus", "茅野轉送迎巴 25分", [[35.9942, 138.1522]]),
    ("NGN_MATSUMOTO", "NGN_SUWA", "rail", "JR中央線 25分", [[36.1144, 137.9481]]),
    ("NGN_MATSUMOTO", "NGN_KARUIZAWA", "rail", "經長野轉新幹線 95-105分", [[36.6431, 138.1887], [36.4047, 138.2869]]),
    ("NGN_SUWA", "NGN_KARUIZAWA", "rail", "經長野或小海線 115-130分", [[35.9942, 138.1522], [35.8644, 138.3175], [36.2775, 138.4631]]),
    ("NGN_HOKUSHIN", "NGN_KARUIZAWA", "rail", "長野新幹線 30分", [[36.6431, 138.1887]]),
    ("NGN_SUWA", "TYO_CITY", "rail", "特急あずさ 130分", [[35.8644, 138.3175], [35.6672, 138.5692], [35.6134, 138.9430], [35.6556, 139.3389]]),
    ("NGN_TATESHINA", "TYO_CITY", "rail", "茅野あずさ 122分", [[35.9942, 138.1522], [35.6672, 138.5692], [35.6134, 138.9430]]),
    ("NGN_KARUIZAWA", "TYO_CITY", "rail", "北陸新幹線 65分", [[36.3225, 139.0128], [35.9064, 139.6240], [35.7138, 139.7773]]),
    ("TYO_CITY", "HND_AIR", "rail", "單軌/京急 30分", [[35.6284, 139.7387]]),
    ("TYO_CITY", "NRT_AIR", "rail", "N'EX/Skyliner 55分", [[35.6812, 139.7671], [35.6960, 139.9850], [35.7160, 140.1300]]),
)

NAGANO_CORRIDORS: tuple[dict[str, Any], ...] = (
    {
        "id": "NGO_HIRUGAMI_SUWA_TYO",
        "region": "NAGANO",
        "title": "【名古屋入·東京走】阿智昼神溫泉 (搖曳露營南信) -> 上諏訪/片倉館 -> 東京市區",
        "out_hubs": ("NGO",),
        "ret_hubs": ("NRT", "HND"),
        "is_ngo_tyo": True,
        "z1": "NGN_HIRUGAMI",
        "z2": "NGN_SUWA",
        "z3": "TYO_CITY",
        "leg12": "昼神搭予約直通巴約 90 分 (或飯田線轉中央線約 130 分) 北上到上諏訪",
        "leg23": "上諏訪搭 JR 特急あずさ 130 分一程直達新宿 (可順路山梨市浸ほったらかし溫泉)",
    },
    {
        "id": "NGO_HIRUGAMI_TATESHINA_TYO",
        "region": "NAGANO",
        "title": "【名古屋入·東京走】阿智昼神溫泉 -> 蓼科/白樺湖溫泉 -> 東京市區",
        "out_hubs": ("NGO",),
        "ret_hubs": ("NRT", "HND"),
        "is_ngo_tyo": True,
        "z1": "NGN_HIRUGAMI",
        "z2": "NGN_TATESHINA",
        "z3": "TYO_CITY",
        "leg12": "昼神搭直通巴經諏訪/茅野或 JR 飯田線約 115-135 分到茅野站轉旅館送迎巴",
        "leg23": "茅野站搭 JR 特急あずさ 122 分鐘一程直達東京新宿",
    },
    {
        "id": "NGO_MATSUMOTO_SUWA_TYO",
        "region": "NAGANO",
        "title": "【名古屋入·東京走】松本美ヶ原/淺間溫泉 -> 上諏訪/片倉館聖地 -> 東京市區",
        "out_hubs": ("NGO",),
        "ret_hubs": ("NRT", "HND"),
        "is_ngo_tyo": True,
        "z1": "NGN_MATSUMOTO",
        "z2": "NGN_SUWA",
        "z3": "TYO_CITY",
        "leg12": "松本站搭 JR 中央本線僅 25 分鐘直達上諏訪湖畔",
        "leg23": "上諏訪站搭 JR 特急あずさ 130 分鐘一程直達東京新宿",
    },
    {
        "id": "NGO_MATSUMOTO_KARUIZAWA_TYO",
        "region": "NAGANO",
        "title": "【名古屋入·東京走】松本美ヶ原溫泉 -> 輕井澤高原溫泉 (Outlet) -> 東京市區",
        "out_hubs": ("NGO",),
        "ret_hubs": ("NRT", "HND"),
        "is_ngo_tyo": True,
        "z1": "NGN_MATSUMOTO",
        "z2": "NGN_KARUIZAWA",
        "z3": "TYO_CITY",
        "leg12": "松本搭 JR 特急しなの 52 分到長野站，轉北陸新幹線 30 分到輕井澤 (全程約 95-105 分)",
        "leg23": "輕井澤搭北陸新幹線 65 分鐘一程直達東京站 / 上野",
    },
    {
        "id": "NGO_SUWA_KARUIZAWA_TYO",
        "region": "NAGANO",
        "title": "【名古屋入·東京走】上諏訪/片倉館溫泉 -> 輕井澤高原溫泉 -> 東京市區",
        "out_hubs": ("NGO",),
        "ret_hubs": ("NRT", "HND"),
        "is_ngo_tyo": True,
        "z1": "NGN_SUWA",
        "z2": "NGN_KARUIZAWA",
        "z3": "TYO_CITY",
        "leg12": "上諏訪/茅野經長野轉新幹線或經小淵澤轉小海線＋新幹線約 115-130 分到輕井澤",
        "leg23": "輕井澤搭北陸新幹線 65 分鐘直達東京站搭車去成田/羽田",
    },
    {
        "id": "TYO_SUWA_KARUIZAWA_RT",
        "region": "NAGANO",
        "title": "上諏訪/片倉館溫泉 (搖曳露營) -> 輕井澤溫泉 -> 東京市區 (東京來回)",
        "hubs": ("NRT", "HND"),
        "z1": "NGN_SUWA",
        "z2": "NGN_KARUIZAWA",
        "z3": "TYO_CITY",
        "leg12": "新宿搭あずさ去諏訪，再經長野或小海線轉新幹線約 115-130 分到輕井澤",
        "leg23": "輕井澤搭北陸新幹線 65 分鐘直返東京站",
    },
)

YURU_CAMP_SPOTS: tuple[dict[str, Any], ...] = (*YURU_CAMP_SPOTS_A, *YURU_CAMP_SPOTS_B, *YURU_CAMP_SPOTS_C)

__all__ = [
    "NAGANO_AIRPORT_NODES",
    "NAGANO_CORRIDORS",
    "NAGANO_MAP_EDGES",
    "NAGANO_ONSEN_RULES",
    "NAGANO_REGION_META",
    "NAGANO_ZONES",
    "NAVITIME_ROUTE_URL",
    "YURU_CAMP_SPOTS",
]
