"""Verified nearby attractions lookup tables for 34 onsen zones and city sub-districts."""

from __future__ import annotations

from analysis.chubu_hokuriku_spots import zone_tuple
from analysis.nearby_data_ext import EXT_ZONE_SPOTS

# Each spot tuple: (name_zh, tag_zh, access_zh, maps_query)
ZONE_SPOTS: dict[str, tuple[tuple[str, str, str, str], ...]] = {
    "TYO_ATAMI": (
        ("來宮神社 (大楠神木)", "能量神社", "JR 來宮站步行約 5 分鐘", "Kinomiya Shrine Atami"),
        ("熱海城 · 錦浦絕景", "展望名城", "熱海站搭湯遊巴約 15 分鐘", "Atami Castle Shizuoka"),
        ("MOA 美術館", "海景藝術", "熱海站搭巴士約 7 分鐘", "MOA Museum of Art Atami"),),
    "TYO_HAKONE": (
        ("大涌谷 (黑玉子)", "火山奇觀", "箱根空中纜車直達", "Owakudani Hakone"),
        ("箱根神社 · 平和鳥居", "湖畔神社", "元箱根港步行約 10 分鐘", "Hakone Shrine"),
        ("箱根雕刻之森美術館", "親子藝術", "登山鐵道雕刻之森站步行 2 分", "Hakone Open-Air Museum"),),
    "TYO_FUJI": (
        ("富士山全景纜車 (天上山公園)", "富士山絕景", "河口湖站步行約 15 分鐘", "Mt. Fuji Panoramic Ropeway Kawaguchiko"),
        ("富士急樂園 (湯瑪士樂園)", "親子樂園", "富士急行線富士急樂園站直達", "Fuji-Q Highland"),
        ("忍野八海", "湧泉古村", "河口湖站搭巴士約 25 分鐘", "Oshino Hakkai Yamanashi"),),
    "KYO_ARASHIYAMA": (
        ("嵐山渡月橋", "地標名勝", "嵐電/阪急嵐山站步行約 5 分鐘", "Togetsukyo Bridge Arashiyama"),
        ("嵐山竹林小徑 · 天龍寺", "世界遺產", "渡月橋步行約 8 分鐘", "Arashiyama Bamboo Grove Tenryu-ji"),
        ("嵐山猴子公園岩田山", "親子自然", "渡月橋南側入口步行約 20 分", "Arashiyama Monkey Park Iwatayama"),),
    "KYO_BIWAKO": (
        ("比叡山延曆寺 (坂本纜車)", "世界遺產", "おごと温泉搭 JR 轉纜車約 30 分", "Enryaku-ji Temple Mount Hiei"),
        ("琵琶湖密西根遊覽船", "湖上遊船", "JR 大津站步行約 15 分至大津港", "Otsu Port Biwako Michigan Cruise"),
        ("浮御堂 (滿月寺)", "近江八景", "JR 堅田站搭巴士約 7 分鐘", "Ukimido Mangetsu-ji Otsu"),),
    "KYO_KAMEOKA": (
        ("嵯峨野龜岡小火車", "觀光列車", "接駁往馬堀站步行約 10 分鐘", "Torokko Kameoka Station"),
        ("保津川遊船乘船場", "峽谷泛舟", "JR 龜岡站北口步行約 8 分鐘", "Hozugawa River Boat Ride Kameoka"),
        ("出雲大神宮", "千年神社", "JR 龜岡站搭巴士約 15 分鐘", "Izumo Daijingu Kameoka"),),
    "OSA_KOBE_ROKKO": (
        ("六甲山牧場 · 花園露台", "親子牧場", "六甲纜車轉山上巴士約 15 分", "Rokkosan Pasture Kobe"),
        ("神戶港塔 · 美利堅公園", "港灣地標", "JR/阪神元町站步行約 15 分鐘", "Kobe Port Tower Meriken Park"),
        ("神戶動物王國", "親子動物", "Port Liner 計算科學中心站直達", "Kobe Animal Kingdom"),),
    "OSA_MINOH": (
        ("箕面大瀑布", "自然瀑布", "阪急箕面站沿溪步道約 40 分", "Minoh Falls Osaka"),
        ("勝尾寺 (滿山達摩)", "開運古寺", "箕面萱野站搭巴士約 20 分鐘", "Katsuoji Temple Minoh"),
        ("箕面昆蟲館", "親子科普", "阪急箕面站步行約 15 分鐘", "Minoh Park Insectarium"),),
    "OSA_ARIMA": (
        ("有馬溫泉本街道 · 金之湯", "溫泉老街", "有馬溫泉站步行約 5 分鐘", "Kin no Yu Arima Onsen"),
        ("六甲有馬空中纜車", "山岳纜車", "溫泉街步行約 15 分或接駁", "Rokko Arima Ropeway"),
        ("瑞寶寺公園", "紅葉庭園", "有馬溫泉站步行約 15 分鐘", "Zuihoji Park Arima"),),
    "OSA_AWAJI": (
        ("淡路島二次元之森", "親子動漫園", "大磯港轉接駁或的士約 10 分", "Nijigen no Mori Awaji"),
        ("淡路夢舞台 · 明石海峽公園", "建築花園", "高速巴士直達夢舞台前站", "Awaji Yumebutai"),
        ("伊弉諾神宮", "日本最古宮", "淡路島中部巴士站旁", "Izanagi Jingu Awaji"),),
    "KYO_AMANOHASHIDATE": (
        ("天橋立傘松公園 · 飛龍觀", "日本三景", "丹鐵天橋立站步行約 5 分鐘", "Amanohashidate View Land"),
        ("伊根舟屋群", "海灣漁村", "天橋立站搭丹海巴士約 55 分", "Ine Funaya Boathouses"),
        ("智恩寺 · 迴旋橋", "千年名剎", "丹鐵天橋立站步行約 3 分鐘", "Chion-ji Temple Amanohashidate"),),
    "NGO_INUYAMA": zone_tuple("CHB-INUYAMACASTLE", "CHB-INUYAMATOWN", "CHB-MEIJIMURA", "CHB-GHIBLI"),
    "NGO_GAMAGORI": zone_tuple("CHB-TAKESHIMA", "CHB-LAGUNASIA", "CHB-MINAMICHITA", "CHB-IRAGO"),
    "NGO_GERO": zone_tuple("CHB-GEROGASSHO", "CHB-GEROONSEN", "CHB-GUJOHACHIMAN", "CHB-MAGOME"),
    "NGO_ISESHIMA": zone_tuple("CHB-ISEJINGU", "CHB-TOBAAQUA", "CHB-SHIMASPAIN", "CHB-NAGASHIMA"),
    "NGO_TAKAYAMA": zone_tuple("CHB-SHIRAKAWAGO", "CHB-SANMACHI", "CHB-MIYAGAWA", "CHB-HIDANOSATO"),
    "FUK_YANAGAWA": (
        ("柳川遊船 (川下り)", "水鄉遊船", "西鐵柳川站步行約 5-10 分鐘", "Yanagawa River Punting"),
        ("柳川藩主立花邸 御花", "歷史庭園", "遊船終點步行約 3 分鐘", "Yanagawa Ohana"),
        ("北原白秋生家 · 並倉街道", "水鄉古街", "御花步行約 5 分鐘", "Hakushu Kitahara Birthplace Yanagawa"),),
    "FUK_BEPPU": (
        ("別府地獄巡禮 (海地獄)", "自然奇觀", "別府站搭龜之井巴士約 20 分", "Umi Jigoku Beppu"),
        ("別府纜車 (鶴見岳展望)", "山岳纜車", "別府站搭巴士約 25 分鐘", "Beppu Ropeway"),
        ("海之卵水族館 · 高崎山", "親子動物", "別府站搭巴士約 15 分鐘", "Umitamago Aquarium Beppu"),),
    "FUK_YUFUIN": (
        ("金鱗湖", "晨霧湖景", "JR 由布院站步行約 20 分鐘", "Lake Kinrin Yufuin"),
        ("湯之坪街道 · Floral Village", "童話老街", "JR 由布院站步行約 10 分鐘", "Yunotsubo Kaido Yufuin"),
        ("九重夢大吊橋", "峽谷絕景", "由布院站搭巴士/的士約 35 分", "Kokonoe Yume Otsurihashi"),),
    "SAP_OTARU": (
        ("小樽運河 · 北一硝子館", "歷史運河", "JR 小樽站步行約 10 分鐘", "Otaru Canal"),
        ("小樽音樂盒堂 · 堺町通", "工藝老街", "JR 南小樽站步行約 7 分鐘", "Otaru Music Box Museum"),
        ("天狗山纜車展望台", "三大夜景", "JR 小樽站搭巴士約 17 分鐘", "Otaru Tenguyama Ropeway"),),
    "SAP_JOZANKEI": (
        ("二見吊橋 · 定山溪散步道", "溪谷散步", "定山溪溫泉街步行約 8 分鐘", "Futami Suspension Bridge Jozankei"),
        ("定山源泉公園 · 足湯", "免費足湯", "溫泉街中心步行約 3 分鐘", "Jozan Gensen Park"),
        ("札幌國際滑雪場", "冬季雪場", "定山溪溫泉搭接駁巴約 25 分", "Sapporo Kokusai Ski Resort"),),
    "SAP_NOBORIBETSU": (
        ("登別地獄谷 · 大湯沼", "火山地熱", "登別溫泉巴士站步行約 10 分", "Noboribetsu Jigokudani"),
        ("登別熊牧場", "親子動物", "地獄谷旁搭纜車約 7 分上山", "Noboribetsu Bear Park"),
        ("登別伊達時代村", "忍者主題", "JR 登別站搭巴士約 8 分鐘", "Noboribetsu Date Jidaimura"),),
    "SAP_TOYA": (
        ("洞爺湖汽船 (中島遊覽船)", "湖上遊船", "溫泉街棧橋步行約 5 分鐘", "Toya Kisen Toyako"),
        ("有珠山纜車 · 昭和新山熊牧場", "火山纜車", "洞爺湖溫泉搭巴士約 15 分", "Usuzan Ropeway Toyako"),
        ("西山山麓火口散策路", "地質步道", "洞爺湖溫泉步行約 15 分鐘", "Nishiyama Crater Walking Trail Toyako"),),
    "OKA_CHATAN": (
        ("美國村 (Depot Island)", "海濱商場", "北谷區步行或巴士約 5 分鐘", "Mihama American Village Chatan"),
        ("日落海灘 (Sunset Beach)", "海景沙灘", "美國村步行約 3 分鐘", "Sunset Beach Chatan"),
        ("宜野灣熱帶海灘 · 海濱公園", "親子海灘", "宜野灣區步行約 8 分鐘", "Tropical Beach Ginowan"),),
    "OKA_ONNA": (
        ("萬座毛 (象鼻岩斷崖)", "海岸奇觀", "恩納村巴士役場前步行 15 分", "Cape Manzamo Onna"),
        ("殘波岬燈塔", "壯闊海角", "讀谷村巴士或短程的士約 10 分", "Cape Zanpa Lighthouse Yomitan"),
        ("琉球村", "文化體驗", "國道58號沿線巴士直達", "Ryukyu Mura Onna"),),
    "OKA_NAGO": (
        ("沖繩美麗海水族館", "親子必去", "本部町急行巴士直達海洋博", "Okinawa Churaumi Aquarium"),
        ("古宇利大橋 · 心形岩", "海景大橋", "名護/本部短程的士約 20 分", "Kouri Bridge Okinawa"),
        ("名護鳳梨園", "親子樂園", "名護市區巴士或的士約 10 分", "Nago Pineapple Park"),),
    "OKA_REMOTE": (
        ("海中道路 · 濱比嘉大橋", "跨海公路", "宇流麻區路線巴士或短程的士", "Kaichu Doro Uruma"),
        ("勝連城跡 (世界遺產)", "琉球古城", "宇流麻區巴士約 15 分鐘", "Katsuren Castle Uruma"),
        ("大石林山 (山原國立公園)", "奇岩步道", "國頭村短程的士約 15 分鐘", "Daisekirinzan Kunigami"),),
    "NGN_HIRUGAMI": (
        ("昼神溫泉朝市", "早市體驗", "昼神溫泉鄉步行約 5 分鐘", "Hirugami Onsen Morning Market"),
        ("阿智村星空纜車 (富士見台)", "日本一星空", "昼神溫泉接駁或的士約 15 分", "Heaven's Sonohara Achi"),
        ("飯田元善光寺 · 天龍峽", "古寺峽谷", "飯田IC/JR 飯田線約 15 分", "Tenryukyo Gorge Iida"),),
    "NGN_KOMAGANE": (
        ("靈犬早太郎 光前寺", "搖曳露營聖地", "駒ヶ根IC 步行約 15 分鐘", "Kozenji Temple Komagane"),
        ("駒岳空中纜車 (千疊敷冰斗)", "雪山絕景", "菅の台轉專車加纜車直達", "Komagatake Ropeway Senjojiki"),
        ("こまくさの湯", "聖地日歸湯", "駒ヶ根IC 巴士站步行約 3 分", "Komakusa no Yu Komagane"),),
    "NGN_SUWA": (
        ("片倉館 (千人風呂)", "搖曳露營聖地", "JR 上諏訪站步行約 8 分鐘", "Katakurakan Suwa"),
        ("諏訪湖間歇泉 · 湖畔公園", "湖畔散策", "JR 上諏訪站步行約 10 分鐘", "Lake Suwa Geyser Center"),
        ("諏訪大社下社秋宮", "古社名剎", "JR 下諏訪站步行約 10 分鐘", "Suwa Taisha Shimosha Akimiya"),),
    "NGN_TATESHINA": (
        ("白樺湖 · 池之平家庭樂園", "親子雪樂園", "JR 茅野站巴士直達白樺湖區", "Lake Shirakaba Chino"),
        ("御射鹿池", "鏡面名池", "奧蓼科溫泉步行或旅館接駁", "Mishaka Pond Chino"),
        ("北八岳空中纜車 (坪庭)", "雪原纜車", "茅野站搭巴士約 60 分鐘", "Kita-Yatsugatake Ropeway"),),
    "NGN_MATSUMOTO": (
        ("國寶松本城", "國寶名城", "JR 松本站步行約 15 分鐘", "Matsumoto Castle"),
        ("繩手通 · 四柱神社", "老街散策", "JR 松本站步行約 10 分鐘", "Nawate Street Matsumoto"),
        ("美ヶ原高原美術館", "高原展望", "美ヶ原溫泉接駁或巴士直達", "Utsukushigahara Open-Air Museum"),),
    "NGN_KARUIZAWA": (
        ("輕井澤王子購物廣場", "親子購物", "JR 輕井澤站南口步行約 3 分", "Karuizawa Prince Shopping Plaza"),
        ("舊輕井澤銀座 · 雲場池", "森林老街", "輕井澤站搭巴士約 5 分鐘", "Kumoba Pond Karuizawa"),
        ("星野榆樹街小鎮 · 高原教會", "森系小鎮", "中輕井澤站接駁或巴士約 6 分", "Harunire Terrace Karuizawa"),),
    "NGN_HOKUSHIN": (
        ("地獄谷野猿公苑 (雪猴浸湯)", "冬季奇景", "湯田中站搭巴士轉林道步行", "Jigokudani Monkey Park"),
        ("上田城跡公園 · 北向觀音", "歷史名城", "JR 上田站步行約 12 分鐘", "Ueda Castle Ruins Park"),
        ("善光寺 · 仲見世通", "千年國寶寺", "JR 長野站搭巴士約 15 分鐘", "Zenko-ji Temple Nagano"),),
    **EXT_ZONE_SPOTS,
}

SUBAREA_SPOTS: dict[str, tuple[tuple[str, str, str, str], ...]] = {
    "TYO_ASAKUSA": (
        ("淺草寺 · 雷門仲見世通", "歷史古剎", "步行約 5-10 分鐘", "Senso-ji Temple Asakusa"),
        ("東京晴空塔 (東京ソラマチ)", "親子地標", "步行或東武線 1 站約 6 分", "Tokyo Skytree"),
        ("淺草花屋敷遊樂園", "復古樂園", "淺草站步行約 5 分鐘", "Asakusa Hanayashiki"),),
    "TYO_UENO": (
        ("上野恩賜公園 · 上野動物園", "親子必去", "步行或山手線 1 站約 5 分", "Ueno Zoo Tokyo"),
        ("阿美橫丁商店街", "平價美食", "御徒町/上野站步行約 3 分", "Ameyoko Shopping District Ueno"),
        ("谷中銀座商店街", "下町老街", "日暮里站步行約 5 分鐘", "Yanaka Ginza Tokyo"),),
    "TYO_KINSHICHO": (
        ("東京晴空塔 · 墨田水族館", "水族館", "JR/半藏門線 1 站約 5 分鐘", "Sumida Aquarium Tokyo Skytree"),
        ("錦糸公園 · Olinas 商場", "親子公園", "錦糸町/龜戶步行約 5 分鐘", "Kinshi Park Tokyo"),
        ("富岡八幡宮 · 清澄庭園", "名園古社", "門前仲町/東陽町步行或巴士", "Kiyosumi Garden Tokyo"),),
    "TYO_ODAIBA": (
        ("台場海濱公園 · 獨角獸高達", "海濱購物", "百合海鷗號約 5 分鐘", "DiverCity Tokyo Plaza Unicorn Gundam"),
        ("teamLab Planets TOKYO", "沉浸藝術", "有明/豐洲步行或新豐洲站", "teamLab Planets TOKYO Toyosu"),
        ("豐洲千客萬來", "美食溫泉", "ゆりかもめ市場前站直達", "Toyosu Senkyaku Banrai"),),
    "TYO_SHINJUKU": (
        ("新宿御苑", "都市名園", "新宿/丸之內線步行約 8 分", "Shinjuku Gyoen National Garden"),
        ("東京都廳免費展望室", "高空夜景", "新宿站西口步行約 10 分鐘", "Tokyo Metropolitan Government Building"),
        ("東京巨蛋城 LaQua 樂園", "親子樂園", "飯田橋站步行約 6 分鐘", "Tokyo Dome City Attractions"),),
    "TYO_SHINAGAWA": (
        ("Maxell Aqua Park 品川水族館", "親子水族館", "JR 大崎轉品川 1 站約 5 分", "Maxell Aqua Park Shinagawa"),
        ("SHIBUYA SKY 展望台", "東京地標", "JR 山手線大崎往澀谷約 9 分", "SHIBUYA SKY"),
        ("戶越銀座商店街", "庶民美食", "大崎步行或池上線約 8 分鐘", "Togoshi Ginza Shopping Street"),),
    "OSA_NAMBA": (
        ("道頓堀 · 心齋橋筋商店街", "必逛地標", "難波/日本橋步行約 5-8 分", "Dotonbori Osaka"),
        ("通天閣 · 新世界", "下町地標", "惠美須町站步行約 3 分鐘", "Tsutenkaku Osaka"),
        ("天王寺動物園 · 阿倍野展望台", "親子樂園", "地鐵 1-2 站或步行約 10 分", "Tennoji Zoo Osaka"),),
    "OSA_BAY": (
        ("日本環球影城 (USJ)", "親子必去", "安治川口 1 站或接駁約 5 分", "Universal Studios Japan"),
        ("大阪海遊館 · 天保山摩天輪", "親子水族館", "中央線大阪港站步行約 5 分", "Osaka Aquarium Kaiyukan"),
        ("咲洲宇宙塔展望台", "海灣夜景", "貿易中心前站步行約 3 分鐘", "Sakishima Cosmo Tower Observatory"),),
    "OSA_UMEDA": (
        ("梅田藍天大廈 · 空中庭園", "大阪夜景", "JR 大阪/十三轉乘約 8 分鐘", "Umeda Sky Building"),
        ("大阪城公園 · 天守閣", "歷史名城", "谷町四丁目站步行約 10 分鐘", "Osaka Castle"),
        ("HEP FIVE 摩天輪 · Grand Front", "購物地標", "阪急/地鐵梅田站直達", "HEP FIVE Ferris Wheel"),),
    "KYO_STATION": (
        ("京都水族館 · 梅小路公園", "親子水族館", "梅小路京都西站步行約 3 分", "Kyoto Aquarium"),
        ("京都鐵道博物館", "親子鐵道", "梅小路京都西站步行約 2 分", "Kyoto Railway Museum"),
        ("伏見稻荷大社 (千本鳥居)", "世界名景", "JR 奈良線京都站 2 站約 5 分", "Fushimi Inari Taisha"),),
    "KYO_GION": (
        ("清水寺 · 二年坂三年坂", "世界遺產", "清水五條步行或巴士約 15 分", "Kiyomizu-dera Kyoto"),
        ("錦市場 · 河原町商店街", "京都廚房", "烏丸/大宮/河原町步行約 6 分", "Nishiki Market Kyoto"),
        ("八坂神社 · 花見小路", "祇園古街", "京阪祇園四條步行約 5 分鐘", "Yasaka Shrine Gion"),),
    "NGO_MEIEKI": zone_tuple("CHB-LEGOLAND", "CHB-SCMAGLEV", "CHB-NORITAKE", "CHB-GHIBLI"),
    "NGO_SAKAE": zone_tuple("CHB-NAGOYACASTLE", "CHB-MIRAI", "CHB-OSU", "CHB-ATSUTA"),
    "NGO_PORT_HIGASHIYAMA": zone_tuple("CHB-PORTAQUA", "CHB-HIGASHIYAMA", "CHB-GHIBLI", "CHB-ATSUTA"),
    "NGO_KANAZAWA": zone_tuple("CHB-KENROKUEN", "CHB-OMICHO", "CHB-HIGASHICHAYA", "CHB-KANAZAWA21"),
    "NGO_FUKUI": zone_tuple("CHB-FUKUIDINO", "CHB-TOJINBO", "CHB-EIHEIJI", "CHB-MARUOKA"),
    "NGO_TOYAMA": zone_tuple("CHB-KUROBE", "CHB-KANSUI", "CHB-AMAHARASHI", "CHB-GOKAYAMA"),
    "NGO_OKUHIDA": zone_tuple("CHB-SHINHOTAKA", "CHB-HIRAYU", "CHB-SHIRAKAWAGO", "CHB-SANMACHI"),
    "NGO_NAGASHIMA_MIE": zone_tuple("CHB-NAGASHIMA", "CHB-NABANA", "CHB-SUZUKA", "CHB-ISEJINGU"),
    "NGN_NAGANO": (
        ("善光寺 · 仲見世通", "千年國寶寺", "長野站搭巴士約 15 分鐘", "Zenko-ji Temple Nagano"),
        ("松代城跡 · 真田寶物館", "歷史名城", "長野站搭巴士約 30 分鐘", "Matsushiro Castle Park"),
        ("長野市城山動物園", "免費親子園", "善光寺東側步行約 5 分鐘", "Joyama Zoo Nagano"),),
    "NGN_MATSUMOTO_CITY": (
        ("國寶松本城", "國寶名城", "JR 松本站步行約 15 分鐘", "Matsumoto Castle"),
        ("繩手通 · 四柱神社", "老街散策", "JR 松本站步行約 10 分鐘", "Nawate Street Matsumoto"),
        ("中町通 · 松本市美術館", "藏造藝術街", "JR 松本站步行約 12 分鐘", "Nakamachi Street Matsumoto"),),
    "FUK_HAKATA": (
        ("博多運河城 (teamLab Forest)", "親子購物", "博多/祇園站步行約 8 分鐘", "Canal City Hakata"),
        ("櫛田神社 · 川端通商店街", "博多總鎮守", "祇園站步行約 5 分鐘", "Kushida Shrine Fukuoka"),
        ("太宰府天滿宮", "學問聖社", "博多/南福岡搭鐵路約 25 分", "Dazaifu Tenmangu"),),
    "FUK_TENJIN": (
        ("福岡塔 · 百道海濱公園", "海濱地標", "百道區步行或天神搭巴約 15 分", "Fukuoka Tower"),
        ("大濠公園 · 福岡城跡", "都市綠洲", "地鐵大濠公園站步行約 5 分", "Ohori Park Fukuoka"),
        ("天神地下街 · 警固公園", "市心購物", "天神/天神南站步行約 3 分鐘", "Tenjin Underground Shopping Center"),),
    "FUK_UMINO": (
        ("海之中道海濱公園", "親子花海", "JR 海之中道站步行約 5 分鐘", "Uminonakamichi Seaside Park"),
        ("海洋世界海之中道水族館", "親子水族館", "海之中道站步行約 5 分鐘", "Marine World Uminonakamichi"),
        ("Island Eye 商場 · 歌劇劇場", "親子購物", "千早站免費接駁或步行 2 分", "Island Eye Fukuoka"),),
    "SAP_STATION": (
        ("札幌大通公園 · 札幌電視塔", "城市地標", "大通站直達 / 札幌站步行 10 分", "Odori Park Sapporo TV Tower"),
        ("札幌時計台 · 紅磚舊本廳舍", "歷史建築", "札幌站/大通站步行約 5 分鐘", "Sapporo Clock Tower"),
        ("北海道大學銀杏並木", "校園名景", "札幌站北口步行約 7 分鐘", "Hokkaido University Sapporo"),),
    "SAP_SUSUKINO": (
        ("狸小路商店街", "購物美食", "薄野/大通站步行約 4 分鐘", "Tanukikoji Shopping Street"),
        ("中島公園 · 豐平館", "雪景公園", "中島公園站步行約 3 分鐘", "Nakajima Park Sapporo"),
        ("藻岩山纜車夜景", "新三大夜景", "東本願寺前搭市電轉纜車 20 分", "Mt. Moiwa Ropeway Sapporo"),),
    "SAP_SHINSAP": (
        ("北海道開拓村 (野幌森林公園)", "歷史村落", "新札幌站搭巴士約 15 分鐘", "Historical Village of Hokkaido"),
        ("Sunpiazza 水族館", "親子水族館", "JR/地鐵新札幌站步行約 2 分", "Sunpiazza Aquarium Sapporo"),
        ("札幌兒童之國 / 茨戶川公園", "雪上玩樂", "北區/新札幌圈步行或接駁", "Chateraise Gateaux Kingdom Sapporo"),),
    "OKA_NAHA": (
        ("國際通 · 第一牧志公設市場", "購物美食", "牧志/縣廳前站步行約 3-6 分", "Kokusai Dori Naha"),
        ("波上宮 · 波之上海濱", "懸崖神社", "旭橋站步行 15 分或波之上旁", "Naminoue Shrine Naha"),
        ("奧武山公園 · 福州園", "親子公園", "奧武山公園/旭橋站步行約 8 分", "Onoyama Park Naha"),),
    "OKA_SHURI": (
        ("首里城公園", "世界遺產", "單軌首里站步行或おもろまち 2 站", "Shuri Castle Park"),
        ("新都心公園 · DFS T廣場", "親子購物", "おもろまち站步行約 5 分鐘", "Okinawa Prefectural Museum"),
        ("沖繩縣立博物館 · 美術館", "親子文化", "おもろまち站步行約 10 分鐘", "Okinawa Prefectural Museum and Art Museum"),),
    "KOBE_WATERFRONT": (
        ("神戶港塔 · 美利堅公園", "港灣地標", "神戶/元町/三宮步行約 10 分", "Kobe Port Tower"),
        ("神戶臨海樂園 MOSAIC", "海濱商場", "JR 神戶站步行約 5 分鐘", "Kobe Harborland umie MOSAIC"),
        ("北野異人館街 / 須磨海洋世界", "歐風/水族館", "三宮或 JR 須磨海浜公園站", "Kobe Suma Sea World"),),
    "OSA_NESTA": (
        ("NESTA RESORT KOBE 自然樂園", "冒險度假", "度假村園區內步行直達", "NESTA RESORT KOBE"),
        ("神戶三田 Premium Outlets", "大型購物", "三木/三田圈短程車程約 20 分", "Kobe-Sanda Premium Outlets"),
        ("有馬溫泉本街道 · 金之湯", "名湯巡禮", "神鐵轉乘或巴士可達", "Arima Onsen Kin no Yu"),),
    "KYO_MAIZURU": (
        ("舞鶴紅磚公園 (赤れんが)", "港灣歷史", "JR 東舞鶴站步行約 15 分鐘", "Maizuru Red Brick Park"),
        ("五老岳公園 Sky Tower", "海灣絕景", "舞鶴市區短程的士約 15 分", "Goro Sky Tower Maizuru"),
        ("天橋立傘松公園 · 飛龍觀", "日本三景", "丹鐵經宮津站可達", "Amanohashidate View Land"),),
    "KYO_KYOTANGO": (
        ("夕日浦海岸 (海邊木鞦韆)", "夕陽海灘", "丹鐵夕日浦木津溫泉站步 15 分", "Yuhigaura Beach Kyotango"),
        ("琴引濱鳴沙海灘", "自然奇觀", "網野站搭丹海巴士約 10 分鐘", "Kotohikihama Beach"),
        ("丹後王國「食之都」", "親子牧場", "網野/彌榮區短程的士約 15 分", "Tango Kingdom Shoku no Miyako"),),
    "NGO_MINAMICHITA": zone_tuple("CHB-MINAMICHITA", "CHB-PORTAQUA", "CHB-LEGOLAND", "CHB-TAKESHIMA"),
    "NGO_IRAGO": zone_tuple("CHB-IRAGO", "CHB-TAKESHIMA", "CHB-LAGUNASIA", "CHB-TOBAAQUA"),
    "NGO_OKUISE": (
        ("奧伊勢宮川峽谷 (大杉谷)", "清流秘境", "飯店周邊森系散步道", "Miyagawa Valley Odai Mie"),
        ("大台町清流遊步道", "自然森林", "奧伊勢山莊步行即達", "Okuise Forestpia"),
        ("伊勢神宮 (內宮) · 托福橫丁 (おかげ横丁)", "日本聖宮", "奧伊勢車程約 50 分順遊", "Ise Grand Shrine Naiku"),),
    "NGO_SHOKAWA": zone_tuple("CHB-SHIRAKAWAGO", "CHB-SANMACHI", "CHB-HIDANOSATO", "CHB-GOKAYAMA"),
    "FUK_HARMONY": (
        ("三麗鷗和諧樂園 (Harmonyland)", "親子樂園", "日出/別府灣區巴士約 10 分", "Sanrio Harmonyland Oita"),
        ("別府地獄巡禮 (海地獄)", "自然奇觀", "別府灣接駁或巴士約 15 分", "Umi Jigoku Beppu"),
        ("城島高原遊樂園", "木製雲霄飛車", "別府市郊巴士約 25 分鐘", "Kijima Kogen Park"),),
    "FUK_OMUTA": (
        ("大牟田市動物園", "親子動物", "JR/西鐵大牟田站巴士約 8 分", "Omuta City Zoo"),
        ("三池煤礦萬田坑", "世界遺產", "大牟田站搭巴士約 15 分鐘", "Manda Pit Miike Coal Mine"),
        ("格林蘭遊樂園 (Greenland)", "大型樂園", "大牟田站搭巴士約 20 分鐘", "Greenland Kumamoto"),),
    "SAP_SHIRAOI": (
        ("UPOPOY 民族共生象徵空間", "國家博物館", "JR 白老站步行約 10 分鐘", "Upopoy National Ainu Museum"),
        ("登別伊達時代村", "忍者主題", "JR 白老搭普通車 2 站到登別", "Noboribetsu Date Jidaimura"),
        ("俱多樂湖展望台", "火口湖景", "白老/虎杖濱區短程車程", "Lake Kuttara Shiraoi"),),
    "NGN_KISO": (
        ("奈良井宿 (江戶驛站老街)", "江戶古街", "JR 木曾福島搭中央線 20 分", "Narai-juku Nagano"),
        ("寢覺之床 (木曾川峽谷)", "自然奇觀", "JR 上松站步行約 20 分鐘", "Nezame no Toko Gorge"),
        ("木曾福島山村代官屋敷", "歷史建築", "JR 木曾福島站步行約 12 分", "Yamamura Daikan Yashiki"),),
    "NGN_AZUMINO": (
        ("大王山葵農場", "清流風景", "JR 穂高站短程的士約 10 分", "Daio Wasabi Farm Azumino"),
        ("國營阿爾卑斯安曇野公園", "親子公園", "穂高/大町站巴士或的士 15 分", "Alps Azumino National Government Park"),
        ("安曇野知弘美術館", "親子繪本", "JR 信濃松川站步行約 15 分", "Chihiro Art Museum Azumino"),),
    "NGN_OMACHI": (
        ("立山黑部阿爾卑斯路線 (扇澤)", "雪壁奇觀", "大町溫泉鄉搭路線巴約 20 分", "Ogizawa Station Tateyama Kurobe"),
        ("國營阿爾卑斯安曇野公園 (大町)", "親子森林", "信濃大町站短程的士約 15 分", "Alps Azumino Park Omachi"),
        ("青木湖 · 仁科三湖", "鏡面雪湖", "大町溫泉鄉沿線巴士", "Lake Aoki Omachi"),),
    "NGN_HAKUBA": (
        ("白馬八方尾根雪場 · 纜車", "雪山絕景", "白馬八方巴士站步行約 10 分", "Hakuba Happo-One Snow Resort"),
        ("白馬 Mountain Harbor", "絕景露台", "岩岳雪場纜車直達山頂", "Hakuba Mountain Harbor"),
        ("大出公園吊橋", "北阿爾卑斯", "JR 白馬站步行約 12 分鐘", "Oide Park Hakuba"),),
    "NGN_KUROHIME": (
        ("戶隱神社 (奧社杉並木)", "千年古社", "飯綱/長野搭 Alpico 巴士可達", "Togakushi Shrine Okusha"),
        ("野尻湖 · 黑姬童話館", "高原湖泊", "黑姬站短程的士約 10 分鐘", "Lake Nojiri Nagano"),
        ("飯綱高原滑雪雪公園", "親子雪樂園", "飯綱高原接駁區", "Iizuna Resort Nagano"),),
    "NGN_AWARA": zone_tuple("CHB-AWARA", "CHB-FUKUIDINO", "CHB-TOJINBO", "CHB-ECHIZENAQUA"),
    "NGN_CHAUSUYAMA": (
        ("茶臼山高原 (冬雪/展望纜車)", "高原展望", "茶臼山區短程接駁約 10 分", "Chausuyama Kogen"),
        ("昼神溫泉朝市", "早市體驗", "南信州阿智村巴士圈", "Hirugami Onsen Morning Market"),
        ("飯田元善光寺 · 天龍峽", "峽谷名勝", "飯田IC 轉 JR 飯田線可達", "Tenryukyo Gorge Iida"),),
    "NGN_KITAKARU": (
        ("淺間牧場 · 鬼押出園", "火山奇岩", "北輕井澤草輕巴士沿線", "Onioshidashi Park"),
        ("輕井澤玩具王國", "親子樂園", "北輕井澤區接駁或的士 15 分", "Karuizawa Toy Kingdom"),
        ("星野榆樹街小鎮 · 高原教會", "森系小鎮", "草輕巴士南下中輕井澤", "Harunire Terrace Karuizawa"),),
    "NGN_UEDA": (
        ("上田城跡公園 · 北向觀音", "戰國名城", "北陸新幹線 JR 上田站步行 12 分", "Ueda Castle Ruins Park"),
        ("別所溫泉 · 北向觀音", "信州鎌倉", "上田電鐵別所溫泉站步行 10 分", "Bessho Onsen Kitamuki Kannon"),
        ("姨捨梯田展望公園", "日本三大車窗", "JR 篠ノ井線姨捨站步行 10 分", "Obasute Rice Terraces"),),
    "TYO_YAMANAKAKO": (
        ("山中湖遊覽船 (白鳥之湖)", "富士山遊船", "山中湖旭日丘棧橋步行 5 分", "Lake Yamanaka Swan Boat"),
        ("忍野八海", "湧泉古村", "山中湖搭富士急巴士約 15 分", "Oshino Hakkai Yamanashi"),
        ("山中湖花之都公園", "富士山花海", "山中湖路線巴士直達", "Yamanakako Hananomiyako Park"),),
    "OKA_KUNIGAMI": (
        ("沖繩美麗海水族館", "親子必去", "國頭/本部急行巴士順遊", "Okinawa Churaumi Aquarium"),
        ("備瀨福木林道", "海邊林蔭", "美麗海水族館旁步行約 10 分", "Bise Fukugi Tree Road"),
        ("大石林山 · 邊戶岬", "山原奇岩", "國頭村短程車程約 20 分", "Daisekirinzan Kunigami"),),
}
