"""Official Ikyu.com Onsen 2-level macro-region and sub-area taxonomy resolver."""

from __future__ import annotations

from typing import Any
import unicodedata

__all__ = [
    "CITY_SUBAREAS",
    "MACRO_REGIONS",
    "ONSEN_SUBAREAS",
    "annotate_hotels_with_taxonomy",
    "build_ikyu_taxonomy_summary",
    "resolve_ikyu_taxonomy",
]

IKYU_ONSEN_ROOT = "https://www.ikyu.com/onsen/"

MACRO_REGIONS: tuple[dict[str, str], ...] = (
    {"macro_id": "KANTO_IZU", "macro_zh": "關東・箱根・伊豆", "ikyu_url": "https://www.ikyu.com/onsen/000030/"},
    {"macro_id": "KOSHINETSU", "macro_zh": "甲信越 (長野・山梨・新潟)", "ikyu_url": "https://www.ikyu.com/onsen/000040/"},
    {"macro_id": "TOKAI_HOKURIKU", "macro_zh": "東海・北陸", "ikyu_url": "https://www.ikyu.com/onsen/000050/"},
    {"macro_id": "KINKI", "macro_zh": "近畿", "ikyu_url": "https://www.ikyu.com/onsen/000060/"},
    {"macro_id": "KYUSHU", "macro_zh": "九州", "ikyu_url": "https://www.ikyu.com/onsen/000100/"},
    {"macro_id": "HOKKAIDO", "macro_zh": "北海道", "ikyu_url": "https://www.ikyu.com/onsen/000010/"},
    {"macro_id": "OKINAWA_RESORT", "macro_zh": "沖繩海景度假", "ikyu_url": "https://www.ikyu.com/okinawa/"},
    {"macro_id": "CITY_STAY", "macro_zh": "市區樞紐酒店", "ikyu_url": "https://www.ikyu.com/"},
)

MACRO_BY_ID: dict[str, dict[str, str]] = {m["macro_id"]: m for m in MACRO_REGIONS}

# Tuple fields: area_id, area_zh, macro_id, ikyu_url, zone_id, cities, keywords
ONSEN_SUBAREAS: tuple[tuple[str, str, str, str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("hakone_gora", "箱根強羅・宮ノ下・小涌谷", "KANTO_IZU", "https://www.ikyu.com/onsen/140020/", "TYO_HAKONE", ("Tokyo",), ("強羅", "宮ノ下", "小涌谷", "小涌園", "宮城野", "二ノ平", "彫刻の森", "雪月花", "季の湯", "富士屋ホテル", "天悠", "水の音", "インディゴ箱根")),
    ("hakone_sengokuhara", "箱根仙石原・芦ノ湖", "KANTO_IZU", "https://www.ikyu.com/onsen/140030/", "TYO_HAKONE", ("Tokyo",), ("仙石原", "芦ノ湖", "芦之湖", "元箱根", "桃源台", "芦の湯", "箱根園", "姥子", "山のホテル", "プリンス箱根", "はなをり", "リ・カーヴ")),
    ("hakone_yumoto", "箱根湯本・塔ノ沢", "KANTO_IZU", "https://www.ikyu.com/onsen/140040/", "TYO_HAKONE", ("Tokyo",), ("箱根湯本", "塔ノ沢", "塔之沢", "大平台", "畑宿", "湯本富士屋", "おかだ", "天成園", "吉池", "南風荘", "紗ら", "はつはな", "箱根")),
    ("yugawara", "湯河原溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/140050/", "TYO_YUGAWARA", ("Tokyo",), ("湯河原", "奥湯河原")),
    ("atami", "熱海・伊豆山溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/220130/", "TYO_ATAMI", ("Tokyo",), ("熱海", "伊豆山", "網代", "多賀")),
    ("ito_izukogen", "伊東・伊豆高原溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/220010/", "TYO_ITO_IZUKOGEN", ("Tokyo",), ("伊東市", "伊東温泉", "伊東ホテル", "伊東小涌園", "伊東遊季亭", "伊東緑涌", "伊東パウエル", "伊豆高原", "川奈", "宇佐美", "赤沢", "城ヶ崎", "大室山", "一碧湖")),
    ("shuzenji_nakaizu", "修善寺・伊豆長岡溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/220090/", "TYO_SHUZENJI", ("Tokyo",), ("修善寺", "伊豆長岡", "中伊豆", "天城", "大仁", "畑毛", "伊豆の国")),
    ("shimoda_minamiizu", "下田・稻取・南伊豆溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/220060/", "TYO_SHIMODA", ("Tokyo",), ("下田", "白浜海岸", "爪木崎", "伊豆白浜", "レスポ白浜", "伊豆急", "稲取", "河津", "熱川", "北川", "今井浜", "南伊豆", "弓ヶ浜", "東伊豆", "蓮台寺")),
    ("nishiizu_dogashima", "西伊豆・堂ヶ島・土肥溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/220120/", "TYO_NISHIIZU", ("Tokyo",), ("西伊豆", "堂ヶ島", "土肥", "戸田温泉", "沼津市戸田", "雲見", "松崎", "宇久須")),
    ("biwako_ogoto", "琵琶湖・おごと溫泉", "KINKI", "https://www.ikyu.com/onsen/250020/", "KYO_BIWAKO", ("Kyoto",), ("びわ湖", "琵琶湖", "おごと", "雄琴", "大津", "長浜", "近江", "草津駅", "南草津", "草津田上", "瀬田", "比良", "湖西", "滋賀", "栗東")),
    ("kusatsu", "草津溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/100040/", "TYO_KUSATSU", ("Tokyo",), ("草津温泉", "草津町", "湯畑", "草津白根", "万座", "草津")),
    ("ikaho_shima_minakami", "伊香保・四萬・水上溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/100010/", "TYO_IKAHO_MINAKAMI", ("Tokyo",), ("伊香保", "四万", "水上", "みなかみ", "猿ヶ京", "老神", "磯部", "群馬")),
    ("kinugawa_nikko_nasu", "鬼怒川・日光・那須溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/090010/", "TYO_NIKKO_NASU", ("Tokyo",), ("鬼怒川", "日光", "那須", "塩原", "中禅寺", "川治", "湯西川")),
    ("kamogawa_boso", "鴨川・房總海景溫泉", "KANTO_IZU", "https://www.ikyu.com/onsen/120010/", "TYO_BOSO_KAMOGAWA", ("Tokyo",), ("鴨川", "小湊", "勝浦", "館山", "南房総", "木更津", "犬吠埼", "房総")),
    ("kawaguchiko_fuji", "河口湖・山中湖・富士五湖", "KOSHINETSU", "https://www.ikyu.com/onsen/190010/", "TYO_FUJI", ("Tokyo",), ("河口湖", "山中湖", "富士吉田", "忍野", "精進湖", "本栖湖", "富士山", "富士急", "富士五湖", "西湖")),
    ("kinosaki", "城崎・但馬溫泉", "KINKI", "https://www.ikyu.com/onsen/280010/", "OSA_KINOSAKI", ("Osaka", "Kyoto"), ("城崎", "豊岡", "竹野", "香住", "山陰湯村", "新温泉", "浜坂", "但馬", "八鹿氷ノ山")),
    ("isawa_shimobe", "石和・下部・甲府溫泉", "KOSHINETSU", "https://www.ikyu.com/onsen/190030/", "TYO_ISAWA_SHIMOBE", ("Tokyo",), ("石和", "下部", "甲府", "甲府湯村", "信玄の湯", "笛吹", "昇仙峡", "清里", "小淵沢", "八ヶ岳")),
    ("karuizawa_komoro", "輕井澤・小諸溫泉", "KOSHINETSU", "https://www.ikyu.com/onsen/200030/", "NGN_KARUIZAWA", ("Nagano", "Tokyo"), ("軽井沢", "輕井澤", "小諸", "菱野", "北軽井沢", "星野")),
    ("suwa_tateshina", "上諏訪・蓼科・白樺湖溫泉", "KOSHINETSU", "https://www.ikyu.com/onsen/200020/", "NGN_SUWA", ("Nagano",), ("上諏訪", "下諏訪", "諏訪", "蓼科", "白樺湖", "茅野", "霧ヶ峰", "唐沢鉱泉", "明治温泉", "御射鹿")),
    ("hirugami_komagane", "昼神・駒ヶ根・南信州溫泉", "KOSHINETSU", "https://www.ikyu.com/onsen/200080/", "NGN_HIRUGAMI", ("Nagano",), ("昼神", "阿智", "駒ヶ根", "早太郎", "飯田", "伊那", "茶臼山", "木曽")),
    ("hidatakayama_okuhida", "飛驒高山・奧飛驒溫泉", "TOKAI_HOKURIKU", "https://www.ikyu.com/onsen/210050/", "NGO_TAKAYAMA", ("Nagoya",), ("高山", "飛騨", "飛驒", "奥飛騨", "平湯", "新穂高", "牧戸", "白川郷")),
    ("matsumoto_shirahone", "松本・美ヶ原・白骨溫泉", "KOSHINETSU", "https://www.ikyu.com/onsen/000040/", "NGN_MATSUMOTO", ("Nagano",), ("松本", "美ヶ原", "美ケ原", "浅間", "白骨", "乗鞍", "上高地")),
    ("yudanaka_nozawa_bessho", "湯田中渋・野澤・別所溫泉", "KOSHINETSU", "https://www.ikyu.com/onsen/200070/", "NGN_HOKUSHIN", ("Nagano",), ("湯田中", "渋", "別所", "野沢", "志賀", "戸倉", "上田", "松代", "黒姫", "飯綱", "田沢")),
    ("hakuba_azumino", "白馬・大町・安曇野溫泉", "KOSHINETSU", "https://www.ikyu.com/onsen/000040/", "NGN_HAKUBA_AZUMINO", ("Nagano",), ("白馬", "大町", "安曇野", "穂高", "栂池", "八方", "葛温泉")),
    ("echigo_yuzawa", "越後湯澤・新潟溫泉", "KOSHINETSU", "https://www.ikyu.com/onsen/150020/", "TYO_ECHIGO_YUZAWA", ("Tokyo", "Nagano"), ("越後湯沢", "湯沢", "苗場", "月岡", "岩室", "瀬波", "弥彦", "赤倉", "妙高", "松之山", "新潟")),
    ("gero", "下呂溫泉", "TOKAI_HOKURIKU", "https://www.ikyu.com/onsen/210020/", "NGO_GERO", ("Nagoya",), ("下呂", "小川屋", "水明館", "山形屋", "望川館", "くさかべ")),
    ("toba_iseshima", "鳥羽・伊勢志摩・賢島溫泉", "TOKAI_HOKURIKU", "https://www.ikyu.com/onsen/240040/", "NGO_ISESHIMA", ("Nagoya",), ("鳥羽", "伊勢", "志摩", "賢島", "相差", "奥伊勢")),
    ("hamanako_kanzanji", "濱名湖・舘山寺溫泉", "TOKAI_HOKURIKU", "https://www.ikyu.com/onsen/220150/", "NGO_HAMANAKO", ("Nagoya", "Tokyo"), ("浜名湖", "舘山寺", "かんざんじ", "弁天島", "三ヶ日", "浜松", "寸又峡", "川根")),
    ("gamagori_inuyama", "蒲郡・南知多・犬山溫泉", "TOKAI_HOKURIKU", "https://www.ikyu.com/onsen/230050/", "NGO_GAMAGORI", ("Nagoya",), ("蒲郡", "西浦", "三谷", "南知多", "伊良湖", "知多", "犬山")),
    ("kaga_wakura_awara", "加賀・和倉・蘆原溫泉", "TOKAI_HOKURIKU", "https://www.ikyu.com/onsen/170090/", "NGO_KAGA_WAKURA", ("Nagoya", "Kyoto", "Osaka"), ("加賀", "山代", "山中温泉", "片山津", "粟津", "和倉", "七尾", "能登", "金沢", "金澤", "あわら", "芦原", "三国", "福井", "越前", "加賀屋")),
    ("arima", "有馬溫泉", "KINKI", "https://www.ikyu.com/onsen/280050/", "OSA_ARIMA", ("Osaka",), ("有馬", "太閤", "兵衛向陽閣", "兆楽", "竹取亭", "欽山", "中の坊", "銀水荘")),
    ("awaji", "淡路島溫泉", "KINKI", "https://www.ikyu.com/onsen/280070/", "OSA_AWAJI", ("Osaka",), ("淡路", "洲本", "南あわじ", "夢泉景", "ニューアワジ")),
    ("kobe_rokko_minoh", "神戶六甲・箕面・寶塚・赤穗溫泉", "KINKI", "https://www.ikyu.com/kansai/320707/", "OSA_KOBE_ROKKO", ("Osaka",), ("六甲", "神戸", "三宮", "宝塚", "箕面", "ネスタリゾート", "三木", "須磨", "不死王閣", "犬鳴山", "伏尾", "赤穂", "播州赤穂")),
    ("shirahama_katsuura", "南紀白浜・勝浦溫泉", "KINKI", "https://www.ikyu.com/onsen/300020/", "OSA_SHIRAHAMA", ("Osaka",), ("南紀", "白浜", "勝浦", "串本", "龍神", "川湯", "椿", "和歌山", "すさみ")),
    ("arashiyama_kameoka", "嵐山・湯之花 (龜岡) 溫泉", "KINKI", "https://www.ikyu.com/onsen/260050/", "KYO_ARASHIYAMA", ("Kyoto",), ("嵐山", "亀岡", "龜岡", "湯の花", "湯之花", "るり渓", "美山")),
    ("tango_amanohashidate", "天橋立・夕日ヶ浦溫泉", "KINKI", "https://www.ikyu.com/onsen/260030/", "KYO_AMANOHASHIDATE", ("Kyoto",), ("天橋立", "宮津", "京丹後", "夕日ヶ浦", "網野", "伊根", "久美浜", "舞鶴")),
    ("yufuin", "由布院溫泉", "KYUSHU", "https://www.ikyu.com/onsen/440020/", "FUK_YUFUIN", ("Fukuoka",), ("由布院", "湯布院", "由布", "湯平", "塚原")),
    ("beppu", "別府八湯溫泉", "KYUSHU", "https://www.ikyu.com/onsen/440030/", "FUK_BEPPU", ("Fukuoka",), ("別府", "速見", "鉄輪", "観海寺", "明礬", "杉乃井", "日出")),
    ("kurokawa_aso", "黑川・阿蘇溫泉", "KYUSHU", "https://www.ikyu.com/onsen/430020/", "FUK_KUROKAWA_ASO", ("Fukuoka",), ("黒川", "阿蘇", "南阿蘇", "内牧", "杖立", "天草", "山鹿", "菊池", "熊本")),
    ("ureshino_takeo", "嬉野・武雄溫泉", "KYUSHU", "https://www.ikyu.com/onsen/410010/", "FUK_URESHINO_TAKEO", ("Fukuoka",), ("嬉野", "武雄", "唐津", "佐賀", "雲仙", "島原", "平戸", "ハウステンボス", "長崎")),
    ("ibusuki_kirishima", "指宿・霧島溫泉", "KYUSHU", "https://www.ikyu.com/onsen/460020/", "FUK_IBUSUKI_KIRISHIMA", ("Fukuoka",), ("指宿", "霧島", "桜島", "妙見", "日当山", "城山", "鹿児島", "宮崎", "高千穂", "青島")),
    ("harazuru_yanagawa", "原鶴・筑後川・柳川溫泉", "KYUSHU", "https://www.ikyu.com/onsen/400020/", "FUK_YANAGAWA", ("Fukuoka",), ("原鶴", "筑後川", "脇田", "柳川", "宗像", "志賀島", "大牟田", "八女", "羽犬塚", "星野村", "池の山荘")),
    ("noboribetsu_toya", "登別・洞爺湖溫泉", "HOKKAIDO", "https://www.ikyu.com/onsen/010050/", "SAP_NOBORIBETSU", ("Sapporo",), ("登別", "洞爺", "北湯沢", "北湯澤", "ホロホロ", "白老", "虎杖浜", "支笏", "ルスツ")),
    ("jozankei_otaru", "定山溪・小樽・二世古溫泉", "HOKKAIDO", "https://www.ikyu.com/onsen/010010/", "SAP_JOZANKEI", ("Sapporo",), ("定山渓", "小樽", "朝里", "ニセコ", "倶知安", "積丹", "余市")),
    ("hakodate_yunokawa", "函館・湯之川溫泉", "HOKKAIDO", "https://www.ikyu.com/onsen/010100/", "SAP_HAKODATE", ("Sapporo",), ("函館", "湯の川", "湯川", "大沼", "鹿部")),
    ("tokachigawa_sounkyo", "十勝川・層雲峽・道東溫泉", "HOKKAIDO", "https://www.ikyu.com/onsen/010060/", "SAP_TOKACHI_SOUNKYO", ("Sapporo",), ("十勝川", "層雲峡", "大雪", "旭岳", "阿寒", "川湯", "知床", "ウトロ", "網走", "温根湯", "富良野", "帯広", "釧路")),
    ("onna_yomitan", "恩納村・讀谷海景度假村", "OKINAWA_RESORT", "https://www.ikyu.com/okinawa/36201002/", "OKA_ONNA", ("Okinawa (Naha)",), ("恩納", "読谷", "ルネッサンス", "万座", "フチャク", "残波", "カフー", "アリビラ")),
    ("nago_motobu", "名護・本部・古宇利海景度假村", "OKINAWA_RESORT", "https://www.ikyu.com/okinawa/36201003/", "OKA_NAGO", ("Okinawa (Naha)",), ("名護", "本部", "美ら海", "ブセナ", "部瀬名", "カヌチャ", "マハイナ", "今帰仁", "古宇利", "国頭")),
    ("chatan_senaga", "北谷・瀨長島・絲滿海景度假村", "OKINAWA_RESORT", "https://www.ikyu.com/okinawa/36201004/", "OKA_CHATAN", ("Okinawa (Naha)",), ("北谷", "宜野湾", "瀬長島", "糸満", "名城", "ラグナガーデン", "うるま", "浜比嘉", "伊計")),
)

CITY_SUBAREAS: dict[str, tuple[str, str, str, str]] = {
    "Tokyo": ("city_tokyo", "東京市區樞紐", "https://www.ikyu.com/tokyo/140000/", "TYO_CITY"),
    "Osaka": ("city_osaka", "大阪市區樞紐", "https://www.ikyu.com/osaka/310000/", "OSA_CITY"),
    "Kyoto": ("city_kyoto", "京都市區樞紐", "https://www.ikyu.com/kyoto/320711/", "KYO_CITY"),
    "Nagoya": ("city_nagoya", "名古屋市區樞紐", "https://www.ikyu.com/tokai/23060311/", "NGO_CITY"),
    "Nagano": ("city_nagano", "長野・松本市區", "https://www.ikyu.com/koshinetsu/200000/", "NGN_CITY"),
    "Fukuoka": ("city_fukuoka", "福岡博多・天神樞紐", "https://www.ikyu.com/kyushu/350901/", "FUK_CITY"),
    "Sapporo": ("city_sapporo", "札幌市區樞紐", "https://www.ikyu.com/hokkaido/110110/", "SAP_CITY"),
    "Okinawa (Naha)": ("city_naha", "那霸市區單軌樞紐", "https://www.ikyu.com/okinawa/36201001/", "OKA_CITY"),
}

_SUBAREA_BY_ID: dict[str, tuple[str, str, str, str, str, tuple[str, ...], tuple[str, ...]]] = {
    row[0]: row for row in ONSEN_SUBAREAS
}
_ZONE_TO_SUBAREA: dict[str, str] = {
    "TYO_HAKONE": "hakone_yumoto",
    "TYO_YUGAWARA": "yugawara",
    "TYO_ATAMI": "atami",
    "TYO_ITO_IZUKOGEN": "ito_izukogen",
    "TYO_SHUZENJI": "shuzenji_nakaizu",
    "TYO_SHIMODA": "shimoda_minamiizu",
    "TYO_NISHIIZU": "nishiizu_dogashima",
    "TYO_KUSATSU": "kusatsu",
    "TYO_IKAHO_MINAKAMI": "ikaho_shima_minakami",
    "TYO_NIKKO_NASU": "kinugawa_nikko_nasu",
    "TYO_BOSO_KAMOGAWA": "kamogawa_boso",
    "TYO_FUJI": "kawaguchiko_fuji",
    "TYO_ISAWA_SHIMOBE": "isawa_shimobe",
    "TYO_ECHIGO_YUZAWA": "echigo_yuzawa",
    "NGN_KARUIZAWA": "karuizawa_komoro",
    "NGN_SUWA": "suwa_tateshina",
    "NGN_TATESHINA": "suwa_tateshina",
    "NGN_HIRUGAMI": "hirugami_komagane",
    "NGN_KOMAGANE": "hirugami_komagane",
    "NGN_MATSUMOTO": "matsumoto_shirahone",
    "NGN_HOKUSHIN": "yudanaka_nozawa_bessho",
    "NGN_HAKUBA_AZUMINO": "hakuba_azumino",
    "NGO_GERO": "gero",
    "NGO_TAKAYAMA": "hidatakayama_okuhida",
    "NGO_ISESHIMA": "toba_iseshima",
    "NGO_HAMANAKO": "hamanako_kanzanji",
    "NGO_GAMAGORI": "gamagori_inuyama",
    "NGO_INUYAMA": "gamagori_inuyama",
    "NGO_KAGA_WAKURA": "kaga_wakura_awara",
    "OSA_ARIMA": "arima",
    "OSA_KINOSAKI": "kinosaki",
    "OSA_AWAJI": "awaji",
    "OSA_KOBE_ROKKO": "kobe_rokko_minoh",
    "OSA_MINOH": "kobe_rokko_minoh",
    "OSA_SHIRAHAMA": "shirahama_katsuura",
    "KYO_ARASHIYAMA": "arashiyama_kameoka",
    "KYO_KAMEOKA": "arashiyama_kameoka",
    "KYO_AMANOHASHIDATE": "tango_amanohashidate",
    "KYO_BIWAKO": "biwako_ogoto",
    "FUK_YUFUIN": "yufuin",
    "FUK_BEPPU": "beppu",
    "FUK_KUROKAWA_ASO": "kurokawa_aso",
    "FUK_URESHINO_TAKEO": "ureshino_takeo",
    "FUK_IBUSUKI_KIRISHIMA": "ibusuki_kirishima",
    "FUK_YANAGAWA": "harazuru_yanagawa",
    "SAP_NOBORIBETSU": "noboribetsu_toya",
    "SAP_TOYA": "noboribetsu_toya",
    "SAP_JOZANKEI": "jozankei_otaru",
    "SAP_OTARU": "jozankei_otaru",
    "SAP_HAKODATE": "hakodate_yunokawa",
    "SAP_TOKACHI_SOUNKYO": "tokachigawa_sounkyo",
    "OKA_ONNA": "onna_yomitan",
    "OKA_NAGO": "nago_motobu",
    "OKA_CHATAN": "chatan_senaga",
    "OKA_REMOTE": "chatan_senaga",
}
_HINT_ALIASES: dict[str, str] = {
    "hakone_ashinoko": "hakone_sengokuhara", "ito": "ito_izukogen", "izukogen": "ito_izukogen",
    "shuzenji": "shuzenji_nakaizu", "izunagaoka": "shuzenji_nakaizu",
    "shimoda": "shimoda_minamiizu", "inatori": "shimoda_minamiizu",
    "nishiizu": "nishiizu_dogashima", "toi": "nishiizu_dogashima",
    "ikaho": "ikaho_shima_minakami", "shima": "ikaho_shima_minakami", "minakami": "ikaho_shima_minakami",
    "kinugawa": "kinugawa_nikko_nasu", "nikko": "kinugawa_nikko_nasu", "nasu": "kinugawa_nikko_nasu",
    "kamogawa": "kamogawa_boso", "kawaguchiko": "kawaguchiko_fuji", "isawa": "isawa_shimobe",
    "iwamuro": "echigo_yuzawa", "karuizawa": "karuizawa_komoro",
    "kamisuwa": "suwa_tateshina", "tateshina": "suwa_tateshina",
    "yudanaka": "yudanaka_nozawa_bessho", "bessho": "yudanaka_nozawa_bessho", "togura": "yudanaka_nozawa_bessho",
    "takayama": "hidatakayama_okuhida", "okuhida": "hidatakayama_okuhida",
    "toba": "toba_iseshima", "iseshima": "toba_iseshima",
    "hamanako": "hamanako_kanzanji", "gamagori": "gamagori_inuyama", "minamichita": "gamagori_inuyama",
    "kaga": "kaga_wakura_awara", "wakura": "kaga_wakura_awara", "awara": "kaga_wakura_awara",
    "kobe_rokko": "kobe_rokko_minoh", "shirahama": "shirahama_katsuura",
    "arashiyama": "arashiyama_kameoka", "yunohana": "arashiyama_kameoka",
    "amanohashidate": "tango_amanohashidate", "yuhigaura": "tango_amanohashidate",
    "kurokawa": "kurokawa_aso", "ureshino": "ureshino_takeo",
    "ibusuki": "ibusuki_kirishima", "kirishima": "ibusuki_kirishima", "harazuru": "harazuru_yanagawa",
    "noboribetsu": "noboribetsu_toya", "toya": "noboribetsu_toya",
    "jozankei": "jozankei_otaru", "otaru": "jozankei_otaru", "niseko": "jozankei_otaru",
    "hakodate": "hakodate_yunokawa", "tokachigawa": "tokachigawa_sounkyo",
    "onna": "onna_yomitan", "nago": "nago_motobu",
    "yomitan_chatan": "chatan_senaga", "senaga_itoman": "chatan_senaga",
}
_CITY_ONSEN_FALLBACK: dict[str, str] = {
    "Tokyo": "hakone_yumoto",
    "Nagano": "matsumoto_shirahone",
    "Nagoya": "gamagori_inuyama",
    "Osaka": "arima",
    "Kyoto": "biwako_ogoto",
    "Fukuoka": "harazuru_yanagawa",
    "Sapporo": "noboribetsu_toya",
    "Okinawa (Naha)": "onna_yomitan",
}


def _nfkc(raw: Any) -> str:
    return unicodedata.normalize("NFKC", str(raw or "")).strip()


def _format_tax(area_id: str, area_zh: str, macro_id: str, ikyu_url: str) -> dict[str, str]:
    macro = MACRO_BY_ID[macro_id]
    return {
        "ikyu_macro_id": macro_id,
        "ikyu_macro_zh": macro["macro_zh"],
        "ikyu_area_id": area_id,
        "ikyu_area_zh": area_zh,
        "ikyu_onsen_url": ikyu_url,
    }


def resolve_ikyu_taxonomy(hotel: dict[str, Any]) -> dict[str, str]:
    """Map any hotel into the 2-level official Ikyu Onsen or City Stay hierarchy."""
    city = str(hotel.get("city") or "Tokyo")
    if str(hotel.get("stay_type") or "city") != "onsen_scenic":
        aid, azh, url, _ = CITY_SUBAREAS.get(city, CITY_SUBAREAS["Tokyo"])
        return _format_tax(aid, azh, "CITY_STAY", url)

    hname = _nfkc(hotel.get("hotel_name", "")).replace("伊東園ホテルズ", "").replace("伊東園ホテル", "").replace("伊東園", "")
    for row in ONSEN_SUBAREAS:
        if city in row[5] and any(kw in hname for kw in row[6]):
            return _format_tax(row[0], row[1], row[2], row[3])

    hint = str(hotel.get("ikyu_area_hint") or "").strip()
    hint = _HINT_ALIASES.get(hint, hint)
    if hint in _SUBAREA_BY_ID:
        row = _SUBAREA_BY_ID[hint]
        return _format_tax(row[0], row[1], row[2], row[3])

    scenic = _nfkc(f"{hname} {hotel.get('scenic_area', '')}")
    full_text = _nfkc(f"{scenic} {hotel.get('area', '')}").replace("伊東園ホテルズ", "").replace("伊東園ホテル", "").replace("伊東園", "")
    for text in (scenic, full_text):
        for pass_city in (True, False):
            for row in ONSEN_SUBAREAS:
                if pass_city and city not in row[5]:
                    continue
                if any(kw in text for kw in row[6]):
                    return _format_tax(row[0], row[1], row[2], row[3])

    zid = str((hotel.get("transit") or {}).get("zone_id") or "")
    aid = _ZONE_TO_SUBAREA.get(zid) or _CITY_ONSEN_FALLBACK.get(city, "hakone_yumoto")
    row = _SUBAREA_BY_ID[aid]
    return _format_tax(row[0], row[1], row[2], row[3])


def annotate_hotels_with_taxonomy(hotels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach official Ikyu Onsen taxonomy fields to every hotel record."""
    return [{**h, **resolve_ikyu_taxonomy(h)} for h in hotels]


def _min_night(rows: list[dict[str, Any]]) -> int | None:
    vals = [float(h.get("per_night_hkd") or 0.0) for h in rows if float(h.get("per_night_hkd") or 0.0) > 0]
    return round(min(vals)) if vals else None


def build_ikyu_taxonomy_summary(unique_hotels: list[dict[str, Any]]) -> dict[str, Any]:
    """Build live 2-level macro and sub-area counts and lowest nightly HKD rates."""
    by_area: dict[str, list[dict[str, Any]]] = {}
    for h in unique_hotels:
        aid = str(h.get("ikyu_area_id") or "")
        if aid:
            by_area.setdefault(aid, []).append(h)

    subareas_by_macro: dict[str, list[dict[str, Any]]] = {}
    flat_areas: list[dict[str, Any]] = []
    for row in ONSEN_SUBAREAS:
        aid, azh, mid, url, zid, _, _ = row
        rows = by_area.get(aid, [])
        item = {
            "area_id": aid, "area_zh": azh, "macro_id": mid,
            "macro_zh": MACRO_BY_ID[mid]["macro_zh"],
            "ikyu_url": url, "zone_id": zid,
            "hotel_count": len(rows), "min_night_hkd": _min_night(rows),
        }
        subareas_by_macro.setdefault(mid, []).append(item)
        flat_areas.append(item)
    for aid, azh, url, zid in CITY_SUBAREAS.values():
        rows = by_area.get(aid, [])
        item = {
            "area_id": aid, "area_zh": azh, "macro_id": "CITY_STAY",
            "macro_zh": MACRO_BY_ID["CITY_STAY"]["macro_zh"],
            "ikyu_url": url, "zone_id": zid,
            "hotel_count": len(rows), "min_night_hkd": _min_night(rows),
        }
        subareas_by_macro.setdefault("CITY_STAY", []).append(item)
        flat_areas.append(item)

    macros_out: list[dict[str, Any]] = []
    for m in MACRO_REGIONS:
        mid = m["macro_id"]
        m_rows = [h for h in unique_hotels if h.get("ikyu_macro_id") == mid]
        areas = subareas_by_macro.get(mid, [])
        macros_out.append({
            **m,
            "hotel_count": len(m_rows),
            "populated_areas_count": sum(1 for a in areas if a["hotel_count"] > 0),
            "min_night_hkd": _min_night(m_rows),
            "areas": areas,
        })

    onsen_rows = [h for h in unique_hotels if h.get("stay_type") == "onsen_scenic"]
    onsen_areas_pop = sum(m["populated_areas_count"] for m in macros_out if m["macro_id"] != "CITY_STAY")
    return {
        "base_url": IKYU_ONSEN_ROOT,
        "source_url": IKYU_ONSEN_ROOT,
        "total_unique_hotels": len(unique_hotels),
        "total_onsen_hotels": len(onsen_rows),
        "total_city_hotels": len(unique_hotels) - len(onsen_rows),
        "total_onsen_subareas_defined": len(ONSEN_SUBAREAS),
        "populated_onsen_subareas": onsen_areas_pop,
        "macros": macros_out,
        "areas": flat_areas,
    }
