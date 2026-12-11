"""Extended verified nearby attractions for 21 newly expanded Ikyu Onsen zones."""

from __future__ import annotations

from analysis.chubu_hokuriku_spots import zone_tuple

# Each spot tuple: (name_zh, tag_zh, access_zh, maps_query)
EXT_ZONE_SPOTS: dict[str, tuple[tuple[str, str, str, str], ...]] = {
    "TYO_KUSATSU": (
        ("草津湯畑 · 湯揉み表演 (熱乃湯)", "天下名湯", "草津溫泉巴士總站步行約 4 分", "Yubatake Kusatsu Onsen"),
        ("西之河原公園露天風呂", "森林足湯", "湯畑步行沿商店街約 12 分", "Sainokawara Park Kusatsu"),
        ("白根山湯釜 · 草津國際雪場", "高原絕景", "草津溫泉巴士總站搭巴士約 20 分", "Kusatsu Onsen Ski Resort"),
    ),
    "TYO_IKAHO_MINAKAMI": (
        ("伊香保石段街 (365級階梯)", "百年老街", "伊香保巴士停步行即達", "Ikaho Stone Steps Gunma"),
        ("河鹿橋 · 伊香保露天風呂", "紅葉名所", "石段街頂端步行約 10 分鐘", "Kajika Bridge Ikaho"),
        ("谷川岳纜車 · 水上溫泉峽谷", "雪山纜車", "JR 水上站搭關越巴士約 25 分", "Tanigawadake Ropeway Minakami"),
    ),
    "TYO_NIKKO_NASU": (
        ("日光東照宮 · 神橋 (世界遺產)", "世界遺產", "東武日光站搭巴士約 10 分鐘", "Nikko Toshogu Shrine"),
        ("鬼怒楯岩大吊橋 · 江戶村", "親子樂園", "鬼怒川溫泉站步行或巴士 12 分", "Edo Wonderland Nikko Edomura"),
        ("那須動物王國 · 殺生石", "親子動物", "那須塩原站接駁巴或園區巴士", "Nasu Animal Kingdom"),
    ),
    "TYO_BOSO_KAMOGAWA": (
        ("鴨川海洋世界 (Kamogawa Sea World)", "親子水族館", "安房鴨川站免費接駁巴約 10 分", "Kamogawa Sea World"),
        ("仁右衛門島 · 太海海岸", "海島古蹟", "JR 太海站步行約 10 分渡船", "Niemonjima Kamogawa"),
        ("母親牧場 · 鋸山日本寺", "親子牧場", "房總半島路線巴士或鐵路順遊", "Mother Farm Chiba"),
    ),
    "TYO_YUGAWARA": (
        ("萬葉公園 (湯河原惣湯)", "溪谷足湯", "JR 湯河原站搭巴士約 12 分鐘", "Manyo Park Yugawara"),
        ("不動瀑布 (落差15米名瀑)", "自然瀑布", "湯河原站搭奥湯河原巴約 15 分", "Fudo Falls Yugawara"),
        ("幕山公園 (梅林步道)", "季節花海", "JR 湯河原站搭巴士約 15 分鐘", "Makuyama Park Yugawara"),
    ),
    "TYO_ITO_IZUKOGEN": (
        ("大室山登山吊椅 (抹茶山)", "搖曳露營聖地", "伊豆高原站搭東海巴士約 20 分", "Mount Omuro Ito"),
        ("伊豆仙人掌動物公園 (水豚浸溫泉)", "親子動物", "大室山登山纜車對面步行 2 分", "Izu Shaboten Zoo"),
        ("城崎海岸 · 門脇吊橋", "火山斷崖", "城ヶ崎海岸站步行約 25 分鐘", "Jogasaki Coast Kadowaki Suspension Bridge"),
    ),
    "TYO_SHUZENJI": (
        ("修善寺竹林小徑 · 獨鈷之湯", "伊豆小京都", "修善寺站搭東海巴士約 8 分鐘", "Bamboo Forest Path Shuzenji"),
        ("修禪寺 · 日枝神社", "千年古剎", "竹林小徑步行約 3 分鐘", "Shuzen-ji Temple Izu"),
        ("伊豆全景公園 (葛城山空中纜車)", "富士山絕景", "伊豆長岡站搭巴士約 15 分鐘", "Izu Panorama Park"),
    ),
    "TYO_SHIMODA": (
        ("龍宮窟 (愛心海蝕洞)", "搖曳露營聖地", "伊豆急下田站搭巴士約 20 分鐘", "Ryugu Sea Cave Shimoda"),
        ("寢姿山纜車 · ペリーロード石板街", "港灣展望", "伊豆急下田站旁乘纜車 3 分鐘", "Shimoda Ropeway Nesugatayama"),
        ("伊豆熱帶鱷魚園 (熱川)", "親子動物", "伊豆熱川站步行約 2 分鐘", "Atagawa Tropical & Alligator Garden"),
    ),
    "TYO_NISHIIZU": (
        ("堂ヶ島洞窟巡遊船 (青之洞窟)", "海上奇景", "堂ヶ島巴士站旁乘船處步行 2 分", "Dogashima Cave Cruise"),
        ("黃金崎クリスタルパーク · 馬ロック", "夕陽斷崖", "堂ヶ島搭東海巴士約 10 分鐘", "Koganezaki Park Nishiizu"),
        ("戀人岬展望台 (土肥)", "富士山海景", "土肥溫泉搭東海巴士約 15 分鐘", "Lovers Cape Toi Izu"),
    ),
    "TYO_ISAWA_SHIMOBE": (
        ("笛吹川水果公園", "搖曳露營聖地", "山梨市站短程的士約 7 分鐘", "Fuefukigawa Fruit Park"),
        ("昇仙峽溪谷 · 仙娥瀑布", "日本一溪谷", "JR 甲府站搭山梨交通巴約 35 分", "Shosenkyo Gorge Kofu"),
        ("桔梗信玄餅工場主題公園", "親子手信", "JR 石和温泉站短程的士約 10 分", "Kikyo Shingenmochi Factory Theme Park"),
    ),
    "TYO_ECHIGO_YUZAWA": (
        ("GALA 湯澤滑雪場 · 湯澤高原纜車", "親子玩雪", "新幹線 GALA 湯澤站直達 / 湯澤步行", "GALA Yuzawa Snow Resort"),
        ("ぽんしゅ館 (清酒試飲與爆彈飯糰)", "美食手信", "JR 越後湯澤站構內直達", "Ponshukan Echigo Yuzawa"),
        ("清津峽溪谷隧道 (光之隧道)", "絕景打卡", "越後湯澤站搭急行巴約 25 分", "Kiyotsukyo Gorge Tunnel"),
    ),
    "NGN_HAKUBA_AZUMINO": (
        ("白馬 Mountain Harbor", "北阿爾卑斯", "白馬站搭接駁巴約 10 分轉纜車", "Hakuba Mountain Harbor"),
        ("大王山葵農場", "清流風景", "JR 穂高站短程的士約 10 分鐘", "Daio Wasabi Farm Azumino"),
        ("立山黑部阿爾卑斯路線 (扇澤)", "雪壁鏡湖", "信濃大町站搭路線巴約 35 分", "Ogizawa Station Omachi"),
    ),
    "NGO_HAMANAKO": zone_tuple("CHB-KANZANJI", "CHB-FLOWERPARK", "CHB-LAGUNASIA", "CHB-IRAGO"),
    "NGO_KAGA_WAKURA": zone_tuple("CHB-KENROKUEN", "CHB-KAKUSENKEI", "CHB-YUNOKUNI", "CHB-WAKURANOTO"),
    "OSA_KINOSAKI": (
        ("城崎七大外湯巡禮 · 大谿川柳並木", "百年溫泉街", "JR 城崎温泉站步行 3-12 分鐘", "Kinosaki Onsen Sotoyu"),
        ("城崎溫泉纜車 (大師山展望台)", "米芝蓮一星景", "溫泉街盡頭步行 5 分搭纜車", "Kinosaki Ropeway"),
        ("城崎海洋世界 (海豚海獅秀)", "親子水族館", "城崎温泉站搭全但巴士約 10 分", "Kinosaki Marine World"),
    ),
    "OSA_SHIRAHAMA": (
        ("Adventure World 冒險大世界", "親子動物", "JR 白浜站搭明光巴士約 10 分", "Adventure World Shirahama"),
        ("白良濱沙灘 · 圓月島", "白色沙灘", "白浜站搭明光巴士約 15 分鐘", "Shirarahama Beach Wakayama"),
        ("千疊敷 · 三段壁洞窟", "海蝕斷崖", "白良濱搭巴士約 8 分鐘即達", "Sandanbeki Cliffs Shirahama"),
    ),
    "FUK_KUROKAWA_ASO": (
        ("黑川溫泉 湯巡り入湯手形 · 穴湯", "秘境溫泉街", "黑川溫泉巴士站步行約 5 分鐘", "Kurokawa Onsen Kumamoto"),
        ("阿蘇中岳火山口 · 草千里之濱", "火山絕景", "阿蘇站搭產交巴士約 35 分鐘", "Kusasenrigahama Aso"),
        ("大觀峰展望台 · 九重夢大吊橋", "草原大景", "阿蘇/黑川路線巴士或短的 25 分", "Daikanbo Lookout Aso"),
    ),
    "FUK_URESHINO_TAKEO": (
        ("嬉野溫泉公眾浴場 シーボルトの湯", "日本三大美肌湯", "嬉野溫泉巴士中心步行約 5 分", "Siebold no Yu Ureshino"),
        ("武雄溫泉樓門 · 武雄市圖書館", "國重要文化財", "JR 武雄温泉站步行約 10-15 分", "Takeo Onsen Romon"),
        ("御船山樂園 (四季花海與光影)", "名勝庭園", "武雄温泉站搭巴士約 8 分鐘", "Mifuneyama Rakuen"),
    ),
    "FUK_IBUSUKI_KIRISHIMA": (
        ("指宿砂蒸し會館 砂樂 (天然砂浴)", "世界珍稀砂浴", "JR 指宿站步行約 15 分或的士 4 分", "Saraku Sand Bath Hall Ibusuki"),
        ("霧島神宮 (國寶朱紅社殿)", "南九州聖宮", "JR 霧島神宮站搭巴士約 13 分", "Kirishima Jingu Shrine"),
        ("長崎鼻燈塔 · 池田湖展望", "薩摩富士絶景", "JR 指宿站搭鹿兒島交通巴約 35 分", "Cape Nagasakibana Ibusuki"),
    ),
    "SAP_HAKODATE": (
        ("函館山夜景纜車 · 元町教會群", "世界三大夜景", "函館市電「十字街」站步行 10 分", "Mount Hakodate Ropeway"),
        ("五稜郭公園 · 五稜郭塔", "星形要塞", "函館市電「五稜郭公園前」步行 15 分", "Goryokaku Tower Hakodate"),
        ("函館市熱帶植物園 (猴子浸溫泉)", "親子動物", "湯之川溫泉步行約 12 分鐘", "Hakodate Tropical Botanical Garden"),
    ),
    "SAP_TOKACHI_SOUNKYO": (
        ("十勝牧場 · 音更花鐘花園 (植物性泥炭湯)", "十勝名勝", "十勝川溫泉街步行或接駁 10 分", "Tokachi Hills Obihiro"),
        ("六花亭本店 · 帶廣豚丼老街", "北海道美食", "JR 帶廣站步行約 5 分鐘", "Rokkatei Obihiro Main Store"),
        ("層雲峽黑岳纜車 · 銀河流星瀑布", "大雪山峽谷", "層雲峽溫泉街步行 5 分搭纜車", "Kurodake Ropeway Sounkyo"),
    ),
}
