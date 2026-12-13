"""Extended transit specs, Hokuriku airports, WGS84 coordinates, and corridors."""

from __future__ import annotations

from typing import Any

EXT_AIRPORT_NODES: dict[str, dict[str, Any]] = {
    "KMQ_AIR": {
        "id": "KMQ_AIR",
        "label_zh": "小松機場 KMQ",
        "lat": 36.3946,
        "lng": 136.4065,
        "note_zh": "小松機場搭北鐵機場巴士 40 分直達 JR 金澤站 / 25 分到加賀溫泉站",
    },
    "TOY_AIR": {
        "id": "TOY_AIR",
        "label_zh": "富山機場 TOY",
        "lat": 36.6483,
        "lng": 137.1875,
        "note_zh": "富山機場搭地鐵巴士 25 分直達 JR 富山站，轉新幹線 20 分到金澤或特急 Hida 90 分直入高山",
    },
}

# Tuple fields: region, city, kind, label_zh, lat, lng, city_m, air_m, city_rt, air_rt, last_mile, tier, penalty, filter_q
EXT_ZONE_SPECS: dict[str, tuple[Any, ...]] = {
    "TYO_KUSATSU": ("TOKYO", "Tokyo", "onsen", "草津溫泉", 36.6207, 138.5961, 175, 220, "上野搭 JR 特急草津・四萬 140 分到長野原草津口 + JR 巴士 25 分", "HND/NRT 經東京/上野轉 JR 特急 + JR 巴士約 3.5 小時", "草津溫泉巴士總站步行 5 分或旅館免費接駁", "long", 4.5, "草津"),
    "TYO_IKAHO_MINAKAMI": ("TOKYO", "Tokyo", "onsen", "伊香保・四萬・水上溫泉", 36.4979, 138.9182, 115, 165, "上野搭 JR 特急/上越新幹線到高崎・渋川轉巴士 25 分 (或新宿高速巴 150 分)", "HND/NRT 經東京/上野轉上越新幹線或特急約 165 分", "渋川/水上/中之条站搭路線巴 20-40 分或旅館預約送迎", "moderate", 2.5, "伊香保"),
    "TYO_NIKKO_NASU": ("TOKYO", "Tokyo", "onsen", "鬼怒川・日光・那須溫泉", 36.8266, 139.7185, 120, 170, "淺草搭東武特急スペーシア X 約 120 分直達鬼怒川 / 東京新幹線 70 分到那須塩原", "HND/NRT 經淺草/東京轉東武特急或東北新幹線約 170 分", "鬼怒川溫泉站步行或旅館循環巴 5-10 分 / 那須塩原轉接駁 30 分", "moderate", 2.0, "鬼怒川"),
    "TYO_BOSO_KAMOGAWA": ("TOKYO", "Tokyo", "onsen", "鴨川・房總海景溫泉", 35.1145, 140.1045, 115, 115, "東京站搭 JR 特急わかしお 115 分直達安房鴨川站 (或東京灣高速巴 120 分)", "HND 經アクアライン高速巴約 95 分 / 東京站轉特急約 115 分", "安房鴨川站旅館免費送迎巴士 5-10 分鐘", "moderate", 2.0, "鴨川"),
    "TYO_YUGAWARA": ("TOKYO", "Tokyo", "onsen", "湯河原溫泉", 35.1453, 139.0757, 75, 120, "東京/品川搭 JR 特急踊り子約 75 分直達湯河原站", "HND 經品川轉 JR 特急踊り子約 100 分 / NRT 約 135 分", "湯河原站搭溫泉場方向巴士 10 分或旅館送迎", "easy", 0.5, "湯河原"),
    "TYO_ITO_IZUKOGEN": ("TOKYO", "Tokyo", "onsen", "伊東・伊豆高原溫泉", 34.9012, 139.1048, 100, 145, "東京/品川搭 JR 特急サフィール踊り子約 100-120 分一程直達", "HND 經品川轉特急踊り子約 130 分 / NRT 經東京約 160 分", "伊東/伊豆高原站旅館免費送迎 5-10 分鐘", "moderate", 1.5, "伊東"),
    "TYO_SHUZENJI": ("TOKYO", "Tokyo", "onsen", "修善寺・伊豆長岡溫泉", 34.9708, 138.9289, 115, 155, "東京搭特急踊り子約 120 分直達修善寺 (或新幹線到三島轉伊豆箱根鐵道 32 分)", "HND 經品川搭新幹線到三島轉駿豆線約 140 分", "修善寺/伊豆長岡站搭東海巴士 8 分或旅館送迎", "moderate", 2.0, "修善寺"),
    "TYO_SHIMODA": ("TOKYO", "Tokyo", "onsen", "下田・稻取・南伊豆溫泉", 34.6778, 138.9453, 160, 195, "東京/品川搭 JR 特急踊り子約 160 分一程直達伊豆急下田 / 伊豆稲取", "HND 經品川轉特急踊り子約 185 分 (免轉車)", "下田/稲取站旅館免費預約接駁巴士 5-12 分鐘", "long", 4.0, "下田"),
    "TYO_NISHIIZU": ("TOKYO", "Tokyo", "onsen", "西伊豆・堂ヶ島・土肥溫泉", 34.7793, 138.7654, 175, 210, "東京搭新幹線 45 分到三島站 + 東海巴士約 95-115 分直達堂ヶ島/土肥", "HND 經品川轉新幹線到三島再搭東海巴士約 3.5 小時", "三島/修善寺轉東海巴士或旅館送迎 (山海彎路巴士約 50-95 分)", "long", 6.5, "堂ヶ島"),
    "TYO_ISAWA_SHIMOBE": ("TOKYO", "Tokyo", "onsen", "石和・下部・甲府溫泉", 35.6502, 138.6368, 95, 145, "新宿搭 JR 特急あずさ / かいじ約 92 分直達石和温泉・甲府", "HND/NRT 經新宿轉 JR 特急あずさ約 145 分", "JR 石和温泉站步行或免費接駁 5-8 分 (下部溫泉由甲府轉身延線)", "moderate", 1.5, "石和"),
    "TYO_ECHIGO_YUZAWA": ("TOKYO", "Tokyo", "onsen", "越後湯澤・新潟溫泉", 36.9355, 138.8098, 78, 130, "東京/上野搭上越新幹線とき・たにがわ 75 分直達越後湯澤", "HND/NRT 經東京站轉上越新幹線約 125 分", "越後湯澤站步行 3-8 分或旅館免費接駁車", "easy", 0.5, "越後湯沢"),
    "NGN_HAKUBA_AZUMINO": ("NAGANO", "Nagano", "onsen", "白馬・大町・安曇野溫泉", 36.6982, 137.8619, 170, 210, "新宿搭特急あずさ 160 分到白馬 / 長野新幹線轉特急高速巴 60 分到白馬", "TYO 經長野站搭アルピコ高速巴 60 分 / NGO 經松本轉大糸線", "JR 白馬/信濃大町/穂高站旅館免費送迎 10-15 分鐘", "long", 4.5, "白馬"),
    "NGO_HAMANAKO": ("CHUBU", "Nagoya", "onsen", "濱名湖・舘山寺溫泉", 34.7658, 137.6147, 75, 115, "名古屋搭東海道新幹線 30 分到濱松站 + 遠鐵巴士 40 分到舘山寺溫泉", "NGO 經名古屋站轉新幹線到濱松站再轉巴士約 115 分", "JR 濱松站旅館免費接駁巴士 (約 40 分) 或遠鐵巴士直達", "moderate", 1.5, "浜名湖"),
    "NGO_KAGA_WAKURA": ("CHUBU", "Nagoya", "onsen", "金澤・加賀・蘆原・富山溫泉", 36.2886, 136.3647, 135, 40, "小松機場巴 25-40 分直達加賀/金澤；富山機場巴+新幹線 45 分；名古屋/大阪經敦賀轉北陸新幹線約 135 分", "小松 KMQ 機場巴 25-40 分直達 · 富山 TOY 約 45 分 · NGO/KIX 經敦賀轉新幹線", "JR 金澤/加賀温泉/芦原温泉/富山站步行或旅館免費送迎 5-15 分鐘", "easy", 1.0, "加賀"),
    "OSA_KINOSAKI": ("KANSAI", "Osaka", "onsen", "城崎溫泉", 35.6247, 134.8128, 165, 215, "大阪站搭 JR 特急こうのとり / 京都搭きのさき約 160 分一程直達城崎温泉", "KIX 經新大阪/京都轉 JR 特急こうのとり約 3.5 小時", "JR 城崎温泉站出站即溫泉街 (旅館組合免費接駁巴士巡迴)", "long", 4.5, "城崎"),
    "OSA_SHIRAHAMA": ("KANSAI", "Osaka", "onsen", "南紀白浜・勝浦溫泉", 33.6819, 135.3442, 145, 115, "新大阪/天王寺搭 JR 特急くろしお約 140 分直達白浜站", "KIX 經日根野站搭 JR 特急くろしお僅 110 分直達白浜站", "JR 白浜站搭明光巴士 15 分或免費溫泉巡迴接駁巴", "moderate", 2.5, "白浜"),
    "FUK_KUROKAWA_ASO": ("KYUSHU", "Fukuoka", "onsen", "黑川・阿蘇溫泉", 33.0772, 131.1408, 155, 150, "博多站/福岡機場搭產交直通高速巴士約 150-165 分直達黑川溫泉", "FUK 國際線搭直通高速巴士約 150 分直達黑川溫泉/阿蘇", "黑川溫泉巴士站旅館免費送迎 3-8 分鐘 (山區巴士班次需預約)", "long", 5.0, "黒川"),
    "FUK_URESHINO_TAKEO": ("KYUSHU", "Fukuoka", "onsen", "嬉野・武雄溫泉", 33.0992, 129.9925, 65, 80, "博多站搭 JR 特急リレーかもめ + 西九州新幹線約 60 分直達武雄/嬉野温泉", "FUK 經博多搭特急 + 西九州新幹線約 75-80 分", "西九州新幹線嬉野温泉站 / 武雄温泉站旅館免費接駁 5 分鐘", "easy", 0.5, "嬉野"),
    "FUK_IBUSUKI_KIRISHIMA": ("KYUSHU", "Fukuoka", "onsen", "指宿・霧島溫泉", 31.8947, 130.8244, 150, 165, "博多站搭九州新幹線 78 分到鹿兒島中央轉 JR 指宿之玉手箱 50 分 / 霧島神宮特急 50 分", "FUK 經博多搭九州新幹線 + 在來線特急約 165 分", "指宿站步行/短程的士 5 分 / 霧島神宮站轉路線巴或旅館送迎 20 分", "long", 5.0, "指宿"),
    "SAP_HAKODATE": ("HOKKAIDO", "Sapporo", "onsen", "函館・湯之川溫泉", 41.7789, 140.7867, 220, 195, "札幌搭 JR 特急北斗約 215 分直達函館站 + 函館市電 25 分到湯之川溫泉", "CTS 經南千歲搭 JR 特急北斗約 3 小時 15 分到函館", "函館市電「湯の川温泉」站步行 3-8 分鐘", "long", 6.5, "函館"),
    "SAP_TOKACHI_SOUNKYO": ("HOKKAIDO", "Sapporo", "onsen", "十勝川・層雲峽溫泉", 42.9278, 143.2981, 175, 155, "札幌搭 JR 特急おおぞら 150 分到帶廣轉巴士 20 分 (或北海道道東直通巴)", "CTS 經南千歲搭 JR 特急おおぞら約 135 分到帶廣 + 巴士 20 分", "JR 帶廣站巴士 20 分 / 層雲峽為上川站巴士 30 分或旅館預約送迎", "long", 6.0, "十勝川"),
}

# zone_id -> (nearest_station_zh, step2_local_zh, default_last_mile_type, navitime_from_en, navitime_to_en, gmap_origin_en)
EXT_ZONE_EXTRA_META: dict[str, tuple[str, str, str, str, str, str]] = {
    "TYO_KUSATSU": ("JR 長野原草津口站 / 草津溫泉巴士總站", "JR 特急到長野原草津口轉 JR 關東巴士 25 分", "shuttle", "Ueno", "Kusatsu Onsen", "Ueno Station"),
    "TYO_IKAHO_MINAKAMI": ("JR 渋川站 / JR 上毛高原站 / 水上站", "上越新幹線到高崎/上毛高原或特急到渋川轉巴士", "shuttle", "Ueno", "Ikaho Onsen", "Tokyo Station"),
    "TYO_NIKKO_NASU": ("東武 鬼怒川溫泉站 / JR 那須塩原站", "東武特急スペーシア直達鬼怒川 / 新幹線直達那須塩原", "shuttle", "Asakusa", "Kinugawa-Onsen", "Asakusa Station"),
    "TYO_BOSO_KAMOGAWA": ("JR 安房鴨川站", "無需支線轉乘 (JR 特急わかしお直達安房鴨川)", "shuttle", "Tokyo", "Awa-Kamogawa", "Tokyo Station"),
    "TYO_YUGAWARA": ("JR 湯河原站", "無需支線轉乘 (JR 特急踊り子直達湯河原)", "shuttle", "Tokyo", "Yugawara", "Tokyo Station"),
    "TYO_ITO_IZUKOGEN": ("JR 伊東站 / 伊豆急 伊豆高原站", "無需支線轉乘 (特急踊り子直通伊豆急行線)", "shuttle", "Tokyo", "Izu-Kogen", "Tokyo Station"),
    "TYO_SHUZENJI": ("伊豆箱根鐵道 修善寺站 / 伊豆長岡站", "特急踊り子直達或新幹線到三島轉駿豆線 32 分", "shuttle", "Tokyo", "Shuzenji", "Tokyo Station"),
    "TYO_SHIMODA": ("伊豆急下田站 / 伊豆稲取站", "無需支線轉乘 (特急踊り子直通伊豆急下田)", "shuttle", "Tokyo", "Izukyu-Shimoda", "Tokyo Station"),
    "TYO_NISHIIZU": ("堂ヶ島・土肥東海巴士停 (最近車站: 修善寺/三島)", "無鐵路入西伊豆，須從三島/修善寺搭東海巴士 50-95 分", "long_taxi_warn", "Mishima", "Dogashima", "Mishima Station"),
    "TYO_ISAWA_SHIMOBE": ("JR 石和温泉站 / 甲府站 / 下部温泉站", "新宿搭 JR 特急あずさ/かいじ直達石和/甲府", "shuttle", "Shinjuku", "Isawaonsen", "Shinjuku Station"),
    "TYO_ECHIGO_YUZAWA": ("JR 越後湯澤站", "無需支線轉乘 (上越新幹線 75 分直達)", "shuttle", "Tokyo", "Echigo-Yuzawa", "Tokyo Station"),
    "NGN_HAKUBA_AZUMINO": ("JR 白馬站 / 信濃大町站 / 穂高站", "長野站轉白馬高速巴 60 分或松本轉 JR 大糸線", "shuttle", "Nagano", "Hakuba", "Nagano Station"),
    "NGO_HAMANAKO": ("JR 濱松站 / 舘山寺溫泉巴士停", "新幹線到濱松站轉遠鐵巴士 40 分或旅館免費接駁", "shuttle", "Nagoya", "Hamamatsu", "Nagoya Station"),
    "NGO_KAGA_WAKURA": ("JR 金澤站 / 加賀温泉站 / 芦原温泉站 / 富山站", "小松機場巴直達金澤・加賀，或北陸新幹線串連富山・金澤・芦原", "shuttle", "Komatsu Airport", "Kanazawa", "Kanazawa Station"),
    "OSA_KINOSAKI": ("JR 城崎温泉站", "無需支線轉乘 (JR 特急こうのとり/きのさき直達)", "walk", "Osaka", "Kinosakionsen", "Osaka Station"),
    "OSA_SHIRAHAMA": ("JR 白浜站 / 紀伊勝浦站", "無需支線轉乘 (JR 特急くろしお直達白浜)", "shuttle", "Shin-Osaka", "Shirahama", "Shin-Osaka Station"),
    "FUK_KUROKAWA_ASO": ("黑川溫泉巴士站 / JR 阿蘇站", "無鐵路直達黑川，博多/FUK 搭直通高速巴士 150 分", "shuttle", "Hakata", "Kurokawa Onsen", "Hakata Station"),
    "FUK_URESHINO_TAKEO": ("JR 嬉野温泉站 / 武雄温泉站", "博多搭特急リレーかもめ接西九州新幹線 60 分直達", "shuttle", "Hakata", "Ureshino-Onsen", "Hakata Station"),
    "FUK_IBUSUKI_KIRISHIMA": ("JR 指宿站 / JR 霧島神宮站", "九州新幹線到鹿兒島中央轉指宿枕崎線/日豐本線", "short_taxi", "Hakata", "Ibusuki", "Hakata Station"),
    "SAP_HAKODATE": ("函館市電 湯の川温泉站 / JR 函館站", "JR 特急北斗直達函館站轉路面電車 25 分", "walk", "Sapporo", "Yunokawaonsen", "Hakodate Station"),
    "SAP_TOKACHI_SOUNKYO": ("JR 帶廣站 / 十勝川溫泉巴士總站", "JR 特急おおぞら直達帶廣站轉十勝巴士 20 分", "shuttle", "Sapporo", "Obihiro", "Sapporo Station"),
}

EXT_MAP_EDGES: dict[str, tuple[tuple[Any, ...], ...]] = {
    "TOKYO": (
        ("TYO_CITY", "TYO_YUGAWARA", "rail", "踊り子 75分", [[35.2562, 139.1554]]),
        ("TYO_ATAMI", "TYO_ITO_IZUKOGEN", "rail", "伊東線 40分", [[34.9746, 139.0928]]),
        ("TYO_ITO_IZUKOGEN", "TYO_SHIMODA", "rail", "伊豆急 55分", [[34.8150, 139.0550]]),
        ("TYO_ATAMI", "TYO_SHUZENJI", "rail", "經三島轉駿豆線", [[35.1269, 138.9107]]),
        ("TYO_SHUZENJI", "TYO_NISHIIZU", "bus", "東海巴 50分", [[34.9100, 138.8000]]),
        ("TYO_FUJI", "TYO_ISAWA_SHIMOBE", "bus", "御坂巴士 45分", [[35.5650, 138.6850]]),
        ("TYO_CITY", "TYO_ISAWA_SHIMOBE", "rail", "特急あずさ 92分", [[35.6556, 139.3389], [35.6134, 138.9430]]),
        ("TYO_CITY", "TYO_BOSO_KAMOGAWA", "rail", "わかしお 115分", [[35.6130, 140.1130], [35.3300, 140.4000]]),
        ("TYO_CITY", "TYO_NIKKO_NASU", "rail", "スペーシア 120分", [[36.0000, 139.7200], [36.5500, 139.7300]]),
        ("TYO_CITY", "TYO_IKAHO_MINAKAMI", "rail", "新幹線+巴 115分", [[36.3225, 139.0128]]),
        ("TYO_IKAHO_MINAKAMI", "TYO_KUSATSU", "bus", "JR吾妻線+巴 95分", [[36.5650, 138.7500]]),
        ("TYO_CITY", "TYO_ECHIGO_YUZAWA", "rail", "上越新幹線 75分", [[36.3225, 139.0128]]),
    ),
    "NAGANO": (
        ("NGN_MATSUMOTO", "NGN_HAKUBA_AZUMINO", "rail", "JR大糸線 65分", [[36.3747, 137.8819], [36.5019, 137.8617]]),
        ("NGN_HOKUSHIN", "NGN_HAKUBA_AZUMINO", "bus", "長野直通巴 60分", [[36.6431, 138.1887]]),
    ),
    "CHUBU": (
        ("NGO_CITY", "NGO_HAMANAKO", "rail", "新幹線+巴 75分", [[34.7634, 137.3820], [34.7038, 137.7347]]),
        ("NGO_CITY", "NGO_KAGA_WAKURA", "rail", "しらさぎ+新幹線", [[35.6458, 136.0764], [36.0641, 136.2219]]),
        ("KMQ_AIR", "NGO_KAGA_WAKURA", "bus", "北鐵巴 25-40分", []),
        ("TOY_AIR", "NGO_KAGA_WAKURA", "rail", "巴+新幹線 45分", [[36.7016, 137.2131]]),
        ("TOY_AIR", "NGO_TAKAYAMA", "rail", "巴+特急Hida 115分", [[36.7016, 137.2131]]),
    ),
    "KANSAI": (
        ("OSA_CITY", "OSA_KINOSAKI", "rail", "特急こうのとり 160分", [[35.1283, 135.0714], [35.4686, 134.8194]]),
        ("OSA_CITY", "OSA_SHIRAHAMA", "rail", "特急くろしお 145分", [[34.2300, 135.1900], [33.7278, 135.3772]]),
        ("KIX_AIR", "OSA_SHIRAHAMA", "rail", "日根野轉くろしお 110分", [[34.4090, 135.3300]]),
    ),
    "KYUSHU": (
        ("FUK_CITY", "FUK_URESHINO_TAKEO", "rail", "西九州新幹線 60分", [[33.2640, 130.3000], [33.1945, 130.0235]]),
        ("FUK_YUFUIN", "FUK_KUROKAWA_ASO", "bus", "九州橫斷巴 80分", [[33.1600, 131.2300]]),
        ("FUK_CITY", "FUK_IBUSUKI_KIRISHIMA", "rail", "九州新幹線 140分", [[32.8031, 130.7079], [31.5838, 130.5413]]),
    ),
    "HOKKAIDO": (
        ("SAP_TOYA", "SAP_HAKODATE", "rail", "特急北斗 110分", [[42.3400, 140.4200], [41.9736, 140.6542]]),
        ("SAP_CITY", "SAP_TOKACHI_SOUNKYO", "rail", "特急おおぞら 150分", [[42.9900, 142.8500]]),
    ),
    "ALL_JAPAN": (
        ("TYO_CITY", "TYO_KUSATSU", "rail", "草津四萬+巴 175分", [[36.4979, 138.9182]]),
        ("TYO_CITY", "TYO_ECHIGO_YUZAWA", "rail", "上越新幹線 75分", []),
        ("NGO_CITY", "NGO_KAGA_WAKURA", "rail", "北陸新幹線 135分", [[35.6458, 136.0764]]),
        ("KMQ_AIR", "NGO_KAGA_WAKURA", "bus", "機場巴 25-40分", []),
        ("TOY_AIR", "NGO_TAKAYAMA", "rail", "特急Hida 115分", [[36.7016, 137.2131]]),
        ("OSA_CITY", "OSA_KINOSAKI", "rail", "特急 160分", []),
        ("KIX_AIR", "OSA_SHIRAHAMA", "rail", "くろしお 110分", []),
        ("FUK_CITY", "FUK_URESHINO_TAKEO", "rail", "新幹線 60分", []),
        ("FUK_CITY", "FUK_IBUSUKI_KIRISHIMA", "rail", "九州新幹線 140分", []),
        ("SAP_TOYA", "SAP_HAKODATE", "rail", "特急北斗 110分", []),
    ),
}

EXT_CITY_ONSEN_RULES: dict[str, tuple[tuple[Any, ...], ...]] = {
    "Tokyo": (
        (("草津温泉", "草津町", "湯畑", "万座", "草津"), "TYO_KUSATSU", None),
        (("伊香保", "四万", "水上", "みなかみ", "猿ヶ京", "老神", "磯部", "群馬"), "TYO_IKAHO_MINAKAMI", None),
        (("鬼怒川", "日光", "那須", "塩原", "中禅寺", "川治", "湯西川"), "TYO_NIKKO_NASU", None),
        (("下田", "白浜海岸", "爪木崎", "伊豆白浜", "レスポ白浜", "伊豆急", "稲取", "河津", "熱川", "北川", "今井浜", "南伊豆", "弓ヶ浜", "東伊豆", "蓮台寺"), "TYO_SHIMODA", None),
        (("鴨川", "小湊", "勝浦", "館山", "南房総", "木更津", "犬吠埼", "房総"), "TYO_BOSO_KAMOGAWA", None),
        (("湯河原",), "TYO_YUGAWARA", None),
        (("修善寺", "伊豆長岡", "中伊豆", "天城", "大仁", "畑毛", "伊豆の国"), "TYO_SHUZENJI", None),
        (("西伊豆", "堂ヶ島", "土肥", "戸田温泉", "沼津市戸田", "雲見", "松崎", "宇久須"), "TYO_NISHIIZU", None),
        (("伊東市", "伊東温泉", "伊東ホテル", "伊東小涌園", "伊東遊季亭", "伊東緑涌", "伊東パウエル", "伊豆高原", "川奈", "宇佐美", "赤沢", "城ヶ崎", "大室山", "一碧湖"), "TYO_ITO_IZUKOGEN", None),
        (("石和", "下部", "甲府", "甲府湯村", "信玄の湯", "笛吹", "昇仙峡", "清里", "小淵沢", "八ヶ岳"), "TYO_ISAWA_SHIMOBE", None),
        (("越後湯沢", "湯沢", "苗場", "月岡", "瀬波", "弥彦", "赤倉", "妙高", "松之山", "新潟"), "TYO_ECHIGO_YUZAWA", None),
    ),
    "Nagano": (
        (("白馬", "大町", "安曇野", "穂高", "栂池", "八方", "葛温泉"), "NGN_HAKUBA_AZUMINO", None),
    ),
    "Nagoya": (
        (("浜名湖", "舘山寺", "弁天島", "三ヶ日", "浜松", "寸又峡", "川根"), "NGO_HAMANAKO", None),
        (("加賀", "山代", "山中温泉", "片山津", "粟津", "和倉", "能登", "金沢", "金澤", "小松", "あわら", "芦原", "三国", "福井", "越前", "加賀屋", "富山", "宇奈月", "氷見", "砺波", "高岡", "黒部"), "NGO_KAGA_WAKURA", None),
    ),
    "Osaka": (
        (("城崎", "豊岡", "竹野", "香住", "山陰湯村", "新温泉", "浜坂", "但馬"), "OSA_KINOSAKI", None),
        (("赤穂", "播州赤穂"), "OSA_KOBE_ROKKO", None),
        (("白浜", "南紀", "勝浦", "串本", "龍神", "川湯", "椿", "和歌山", "すさみ"), "OSA_SHIRAHAMA", None),
    ),
    "Kyoto": (
        (("あわら", "芦原", "加賀", "和倉", "福井", "越前", "金沢", "金澤"), "NGO_KAGA_WAKURA", None),
        (("城崎",), "OSA_KINOSAKI", None),
    ),
    "Fukuoka": (
        (("黒川", "阿蘇", "南阿蘇", "内牧", "杖立", "天草", "山鹿", "菊池", "熊本"), "FUK_KUROKAWA_ASO", None),
        (("嬉野", "武雄", "唐津", "佐賀", "雲仙", "島原", "平戸", "ハウステンボス", "長崎"), "FUK_URESHINO_TAKEO", None),
        (("指宿", "霧島", "桜島", "妙見", "日当山", "城山", "鹿児島", "宮崎", "高千穂", "青島"), "FUK_IBUSUKI_KIRISHIMA", None),
    ),
    "Sapporo": (
        (("函館", "湯の川", "湯川", "大沼", "鹿部"), "SAP_HAKODATE", None),
        (("十勝川", "層雲峡", "大雪", "旭岳", "阿寒", "川湯", "知床", "ウトロ", "網走", "温根湯", "富良野", "帯広", "釧路"), "SAP_TOKACHI_SOUNKYO", None),
    ),
}

EXT_CORRIDORS: tuple[dict[str, Any], ...] = (
    {"id": "KMQ_KAGA_TAKAYAMA", "region": "CHUBU", "title": "金澤・加賀溫泉 -> 飛驒高山溫泉 -> 名古屋/北陸樞紐", "hubs": ("KMQ", "TOY", "NGO"), "z1": "NGO_KAGA_WAKURA", "z2": "NGO_TAKAYAMA", "z3": "NGO_CITY", "leg12": "金澤/富山搭北陸新幹線+JR 特急ひだ或濃飛高速巴約 95-125 分直入高山", "leg23": "高山站搭 JR 特急ひだ 145 分返名古屋 (或 90 分返富山搭機)"},
    {"id": "TYO_KUSATSU_IKAHO", "region": "TOKYO", "title": "草津溫泉 (湯畑) -> 伊香保/水上溫泉 -> 東京市區", "hubs": ("NRT", "HND"), "z1": "TYO_KUSATSU", "z2": "TYO_IKAHO_MINAKAMI", "z3": "TYO_CITY", "leg12": "草津溫泉巴士總站搭 JR 巴士+JR 吾妻線約 95 分到渋川/伊香保", "leg23": "渋川搭 JR 特急或高崎轉上越新幹線約 85-110 分直返上野/東京"},
    {"id": "TYO_ITO_SHIMODA", "region": "TOKYO", "title": "伊東・伊豆高原 -> 下田/南伊豆溫泉 -> 東京市區", "hubs": ("NRT", "HND"), "z1": "TYO_ITO_IZUKOGEN", "z2": "TYO_SHIMODA", "z3": "TYO_CITY", "leg12": "伊東/伊豆高原搭伊豆急行線海景電車約 55 分直達伊豆急下田", "leg23": "伊豆急下田搭 JR 特急踊り子約 160 分一程直返東京站"},
    {"id": "KIX_SHIRAHAMA_ARIMA", "region": "KANSAI", "title": "南紀白浜海景溫泉 -> 有馬溫泉 -> 大阪市區", "hubs": ("KIX",), "z1": "OSA_SHIRAHAMA", "z2": "OSA_ARIMA", "z3": "OSA_CITY", "leg12": "白浜搭 JR 特急くろしお返新大阪轉阪急高速巴到有馬", "leg23": "有馬溫泉搭阪急高速巴士 55 分一程直返大阪梅田"},
    {"id": "FUK_URESHINO_YUFUIN", "region": "KYUSHU", "title": "嬉野/武雄美肌溫泉 -> 由布院溫泉 -> 福岡博多市區", "hubs": ("FUK",), "z1": "FUK_URESHINO_TAKEO", "z2": "FUK_YUFUIN", "z3": "FUK_CITY", "leg12": "武雄/嬉野搭西九州新幹線+特急約 60 分返博多轉由布院之森", "leg23": "由布院搭高速巴 115 分或由布院之森直返博多站"},
    {"id": "CTS_HAKODATE_TOYA", "region": "HOKKAIDO", "title": "函館・湯之川溫泉 -> 洞爺湖溫泉 -> 札幌市區", "hubs": ("CTS",), "z1": "SAP_HAKODATE", "z2": "SAP_TOYA", "z3": "SAP_CITY", "leg12": "函館站搭 JR 特急北斗約 110 分北上直達洞爺站轉接駁巴", "leg23": "洞爺湖搭旅館送迎巴士或 JR 特急北斗直返札幌站"},
)
