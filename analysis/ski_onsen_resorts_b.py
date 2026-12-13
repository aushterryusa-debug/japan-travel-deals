"""Local-Japanese Ski & Onsen Resorts north of Nagoya - Part B (Nagano & Myoko, SKI-15..SKI-28)."""

from __future__ import annotations

from html import escape
from typing import Any

from analysis.ski_onsen_resorts_a import SKI_ONSEN_RESORTS_A, mk_ski_resort, write_ski_onsen_kml

__all__ = ["SKI_ONSEN_RESORTS", "SKI_ONSEN_RESORTS_B", "render_ssr_ski_resorts", "write_ski_onsen_kml"]

_LOTTE_ARAI_BASE = "https://www.lottehotel.com/arai-resort/ja"
LOTTE_ARAI_SHUTTLE_URL = f"{_LOTTE_ARAI_BASE}/facilities/shuttle-bus-service"

SKI_ONSEN_RESORTS_B: tuple[dict[str, Any], ...] = (
    mk_ski_resort({
        "resort_id": "SKI-15", "corridor": "NAGANO_WEST_EAST", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "A", "bus_booking_status": "no_rsv",
        "ski_lat": 36.11280, "ski_lng": 137.60520, "hotel_lat": 36.11405, "hotel_lng": 137.60796,
        "pin_short_zh": "Mt.乗鞍(初級8°)", "hotel_ja": "休暇村乗鞍高原", "link_zh": "徒歩1-2分直結山麓初級道",
        "name_ja": "Mt.乗鞍スノーリゾート × 休暇村乗鞍高原",
        "title_zh": "Mt.乘鞍滑雪渡假村 × 休暇村乘鞍高原（乳白色硫磺泉）",
        "ski_ja": "Mt.乗鞍スノーリゾート",
        "onsen_ja": "乗鞍高原温泉（乳白色の源泉かけ流し硫黄泉）",
        "kids_zh": "キッズパーク（免費雪盆玩雪區）",
        "beginner_slope_ja": "やまぼうし/夢の平(平均8-10°闊緩坡)＋キッズ雪盆區，粉雪軟唔痛",
        "dec_snow_zh": "北阿爾卑斯高海拔極上粉雪，12月中旬開滑",
        "bus_booking_zh": "松本站搭上高地線電車至新島々駅，轉アルピコ路線バス至「休暇村」門口【全程免預約・毎日運行】！",
        "bus_official_url": "https://www.alpico.co.jp/traffic/local/kamikochi/norikurakogen/",
        "bus_official_label_zh": "🚌 アルピコ乗鞍路線巴時刻表",
        "from_nagoya_zh": "名古屋搭JR特急しなの2h05m到松本，轉上高地線電車+巴士約85分直達休暇村門口",
        "to_komatsu_zh": "可經平湯・高山往北陸，或返松本/長野搭北陸新幹線直達小松",
        "summary_zh": "門口直結粉雪雪場＋極罕見乳白色源泉掛流硫磺溫泉，休暇村乗鞍高原一泊二食自助餐親子口碑極佳。",
        "maps_query_ja": "Mt.乗鞍スノーリゾート 休暇村乗鞍高原",
        "gmap_dest": "Kyukamura Norikura-Kogen", "jalan_yad": "355884", "jalan_kw_ja": "休暇村乗鞍高原",
    }),
    mk_ski_resort({
        "resort_id": "SKI-16", "corridor": "NAGANO_WEST_EAST", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "S", "bus_booking_status": "no_rsv",
        "ski_lat": 36.77450, "ski_lng": 137.88190, "hotel_lat": 36.77330, "hotel_lng": 137.88347,
        "pin_short_zh": "白馬コルチナ(初級10°)", "hotel_ja": "ホテルグリーンプラザ白馬", "link_zh": "徒歩10秒(正門即池の田初級道！)",
        "name_ja": "白馬コルチナスキー場 × ホテルグリーンプラザ白馬",
        "title_zh": "白馬 Cortina 滑雪場 × 白馬綠色廣場酒店",
        "ski_ja": "白馬コルチナスキー場",
        "onsen_ja": "奥白馬温泉（白馬コルチナ 美人の湯・自家源泉11種湯めぐり）",
        "kids_zh": "コルチナ キッズパーク＆雪遊びパーク（酒店正門徒歩10秒！）",
        "beginner_slope_ja": "池の田ゲレンデ(幅200m・平均10°・全線匯合酒店門口零迷路)＋キッズパーク＋英語滑雪學校＆全套租借",
        "dec_snow_zh": "白馬最北豪雪區，12月中旬起深厚粉雪",
        "bus_booking_zh": "①JR大糸線「南小谷駅」⇔ホテル免費送迎巴(20分)【★免預約！配合JR班次待機】②長野駅東口特急バス直達(予約制便於 highwaybus.com 12月底有售；栂池接駁需前日20:00於 bus-hakuba.net 預約)",
        "bus_official_url": "https://www.hgp.co.jp/hakuba/access/",
        "bus_official_label_zh": "🚌 グリーンプラザ白馬送迎時刻表",
        "from_nagoya_zh": "名古屋搭JR特急しなの到松本轉大糸線至南小谷站＋酒店免費送迎巴20分（或長野站直通巴）",
        "to_komatsu_zh": "南小谷站搭JR大糸線出糸魚川站轉北陸新幹線直達金澤・小松（或經長野站新幹線65分）！",
        "summary_zh": "紅三角屋頂歐陸童話城堡！出門10秒即係大型兒童玩雪樂園與初級緩坡，館內擁地下1,200m自家源泉重曹泉美人湯大浴場與親子自助大餐。",
        "maps_query_ja": "ホテルグリーンプラザ白馬 白馬コルチナスキー場",
        "gmap_dest": "Hotel Green Plaza Hakuba", "jalan_yad": "321447", "jalan_kw_ja": "ホテルグリーンプラザ白馬",
    }),
    mk_ski_resort({
        "resort_id": "SKI-17", "corridor": "NAGANO_WEST_EAST", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "S", "bus_booking_status": "rsv_req",
        "ski_lat": 36.76210, "ski_lng": 137.87490, "hotel_lat": 36.76343, "hotel_lng": 137.87659,
        "pin_short_zh": "白馬乗鞍(初級5°)", "hotel_ja": "THE ALPS HOTEL HAKUBA(白馬アルプスH)", "link_zh": "徒歩0秒(出門即5°超緩坡！)",
        "name_ja": "白馬乗鞍温泉スキー場 × THE ALPS HOTEL HAKUBA（白馬アルプスホテル）",
        "title_zh": "白馬乘鞍溫泉滑雪場 × 白馬阿爾卑斯渡假酒店",
        "ski_ja": "白馬乗鞍温泉スキー場",
        "onsen_ja": "白馬乗鞍温泉（ナトリウム炭酸水素塩泉・雪見露天＆クアハウス温水プール）",
        "kids_zh": "ちびっこ広場（酒店正門直結）",
        "beginner_slope_ja": "はくのりファミリーコース(平均僅5°最大10°超平緩！)＋ちびっこ広場＋大人小童學校，零經驗最安心",
        "dec_snow_zh": "與Cortina相連豪雪帶，12月中旬開滑",
        "bus_booking_zh": "①JR南小谷駅⇔ホテル免費送迎巴【要事前預約・前日截止】②長野駅東口搭アルピコ特急バス直達「白馬乗鞍」(highwaybus.com 12月底現正發售)",
        "bus_official_url": "https://www.highwaybus.com/gp/index",
        "bus_official_label_zh": "🚌 長野〜白馬乗鞍特急巴預約",
        "from_nagoya_zh": "JR南小谷站或長野站／白馬八方搭酒店免費預約送迎巴士直達",
        "to_komatsu_zh": "經南小谷/糸魚川或長野站搭北陸新幹線直達金澤・小松",
        "summary_zh": "徒歩0分 Ski-in/Ski-out 直結渡假村，新近翻新客房＋自家源泉露天風呂＋室內溫水泳池Spa，比八方尾根更寧靜好滑。",
        "maps_query_ja": "白馬アルプスホテル 白馬乗鞍温泉スキー場",
        "gmap_dest": "Hakuba Alps Hotel", "jalan_yad": "", "jalan_kw_ja": "白馬乗鞍温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-18", "corridor": "NAGANO_WEST_EAST", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "shuttle", "beginner_tier": "A", "bus_booking_status": "rsv_req",
        "ski_lat": 36.70842, "ski_lng": 137.83420, "hotel_lat": 36.70552, "hotel_lng": 137.83852,
        "pin_short_zh": "白馬八方・咲花(初級7°)", "hotel_ja": "白馬東急ホテル", "link_zh": "酒店免費穿梭巴3-5分至咲花初級區",
        "name_ja": "白馬八方尾根スキー場 × 白馬東急ホテル ／ 白馬ハイランドホテル",
        "title_zh": "白馬八方尾根滑雪場 × 白馬東急酒店（pH11 強鹼美人湯）",
        "ski_ja": "白馬八方尾根スキー場",
        "onsen_ja": "白馬八方温泉（日本屈指pH11強アルカリ美肌の湯）",
        "kids_zh": "なきやまスノーランド（圍欄電動步道兒童雪場）",
        "beginner_slope_ja": "必須指定山麓「咲花(さっか)ゲレンデ」(平均7-9°超緩＋なきやま魔毯＋國際英語學校)；切勿一早上山頂兔平",
        "dec_snow_zh": "冬奧級高海拔雪場，12月上旬已開季",
        "bus_booking_zh": "①JR白馬駅／八方BT⇔白馬東急免費迎車 ②長野駅東口⇔八方BT特急バス(予約制便於 highwaybus.com 12月底有售＋部分免預約便)",
        "bus_official_url": "https://www.alpico.co.jp/traffic/express/nagano_hakuba/",
        "bus_official_label_zh": "🚌 アルピコ長野〜白馬特急巴",
        "from_nagoya_zh": "名古屋搭特急しなの到松本轉JR至白馬站（或到長野站轉特急巴士75分直達八方）＋酒店免費接駁",
        "to_komatsu_zh": "八方搭特急巴士75分出長野站，轉北陸新幹線65分一車直達金澤・小松",
        "summary_zh": "白馬最高級森林渡假酒店代表，浸日本罕見pH 11超強鹼性滑肌八方溫泉，免費シャトル直往八方尾根雪場與JR白馬站。",
        "maps_query_ja": "白馬東急ホテル 白馬八方尾根スキー場",
        "gmap_dest": "Hakuba Tokyu Hotel", "jalan_yad": "311360", "jalan_kw_ja": "白馬東急ホテル",
    }),
    mk_ski_resort({
        "resort_id": "SKI-19", "corridor": "NAGANO_WEST_EAST", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "S", "bus_booking_status": "rsv_req",
        "ski_lat": 36.75056, "ski_lng": 137.86444, "hotel_lat": 36.75524, "hotel_lng": 137.85344,
        "pin_short_zh": "栂池高原(1200m闊初級8°)", "hotel_ja": "ホテルサンプラザ栂池／マリオンシナノ", "link_zh": "徒歩0-3分直達鐘の鳴る丘",
        "name_ja": "栂池高原スキー場 × ホテルサンプラザ栂池 ／ マリオンシナノ",
        "title_zh": "栂池高原滑雪場（1,200m 超闊初級坡）× 栂池溫泉酒店群",
        "ski_ja": "栂池高原スキー場",
        "onsen_ja": "栂池温泉（栂の湯・天然温泉露天風呂）",
        "kids_zh": "鐘の鳴る丘キッズパーク（全白馬最闊1,200m超緩初學者天堂）",
        "beginner_slope_ja": "鐘の鳴る丘ゲレンデ(幅1,200m全日本最闊緩坡！平均8°)＋魔毯＋初學平價「かねなる限定券」＋外語學校，大人小童初學公認No.1！",
        "dec_snow_zh": "Gondola直上栂の森，12月上旬穩定開滑",
        "bus_booking_zh": "①長野駅東口搭アルピコ特急バス90分直達「栂池高原」(予約制便於 highwaybus.com 12月底發售中) ②或JR白馬站／南小谷站轉路線巴【免預約】",
        "bus_official_url": "https://www.highwaybus.com/gp/index",
        "bus_official_label_zh": "🚌 長野〜栂池特急バス預約",
        "from_nagoya_zh": "長野站東口搭アルピコ特急巴士約90分一車直達「栂池高原」站",
        "to_komatsu_zh": "巴士返長野站轉北陸新幹線約65-85分直達金澤・小松",
        "summary_zh": "全白馬最適合小朋友學滑雪嘅1,200米闊超緩坡「鐘の鳴る丘」，雪道旁直結多間天然栂池溫泉酒店，出門即上雪道。",
        "maps_query_ja": "栂池高原スキー場 ホテルサンプラザ栂池",
        "gmap_dest": "Tsugaike Kogen Ski Resort", "jalan_yad": "383456", "jalan_kw_ja": "栂池高原 温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-20", "corridor": "NAGANO_WEST_EAST", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "A", "bus_booking_status": "no_rsv",
        "ski_lat": 36.66410, "ski_lng": 137.81950, "hotel_lat": 36.66581, "hotel_lng": 137.82101,
        "pin_short_zh": "白馬五竜(初級9°)", "hotel_ja": "エスカルプラザ竜神の湯・白馬姫川温泉宿", "link_zh": "徒歩0-5分直達とおみ初級區",
        "name_ja": "エイブル白馬五竜＆Hakuba47 × 白馬姫川温泉（ホテルステラベラ 等）",
        "title_zh": "白馬五龍＆Hakuba47 × 白馬姬川溫泉",
        "ski_ja": "エイブル白馬五竜・Hakuba47",
        "onsen_ja": "白馬姫川温泉（エスカルプラザ竜神の湯＆周辺源泉宿）",
        "kids_zh": "とおみゲレンデ キッズエリア（Base Center正門免費玩雪區）",
        "beginner_slope_ja": "とおみゲレンデ(幅300m・平均9°)＋中英文學校＋24hエスカルプラザ全套租借",
        "dec_snow_zh": "11月底最早開季，12月雪況極穩",
        "bus_booking_zh": "①名古屋搭特急しなの經松本轉JR大糸線至「神城駅」＋免費接駁巴5分【全程免預約！】②或長野駅特急巴至白馬五竜",
        "bus_official_url": "https://www.hakubagoryu.jp/getting-here/",
        "bus_official_label_zh": "🚌 白馬五竜公式シャトル案内",
        "from_nagoya_zh": "名古屋搭特急しなの經松本轉JR大糸線直達神城站＋免費接駁巴5分",
        "to_komatsu_zh": "五竜搭特急巴士70分出長野站，轉北陸新幹線直達金澤・小松",
        "summary_zh": "JR神城站5分鐘免費接駁即到！24小時開放級Base Center エスカルプラザ內置「白馬姫川温泉 竜神の湯」，周邊多間溫泉旅館步行直達雪道。",
        "maps_query_ja": "エイブル白馬五竜 白馬姫川温泉",
        "gmap_dest": "Able Hakuba Goryu", "jalan_yad": "342062", "jalan_kw_ja": "白馬五竜 姫川温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-21", "corridor": "NAGANO_WEST_EAST", "base_region": "NAGANO",
        "ngo_kmq_fit": False, "access_type": "direct", "beginner_tier": "S", "bus_booking_status": "rsv_req",
        "ski_lat": 36.13380, "ski_lng": 138.27980, "hotel_lat": 36.13233, "hotel_lng": 138.27830,
        "pin_short_zh": "白樺湖池の平(初級7°)", "hotel_ja": "白樺リゾート 池の平ホテル", "link_zh": "徒歩0-1分直結",
        "name_ja": "白樺リゾート 池の平スノーパーク × 白樺リゾート 池の平ホテル",
        "title_zh": "白樺渡假村 池之平滑雪樂園 × 池之平溫泉酒店",
        "ski_ja": "白樺リゾート 池の平スノーパーク",
        "onsen_ja": "白樺湖温泉（湖畔混浴露天スパ・天然温泉大浴場・室内温水プール）",
        "kids_zh": "ポタスノーランド（雪盆＋旋轉雪輪＋迷你動物互動，幼兒神級配套）",
        "beginner_slope_ja": "全場初學＆親子專用(平均7-9°・零高手快車衝撞)＋ポタスノーランド魔毯＋手ぶら租借",
        "dec_snow_zh": "晴天率80%＋造雪機，12月下旬親子雪樂園全開",
        "bus_booking_zh": "⚠️ 12月尾停開提示：名古屋直行巴【12/25-29 完全無開】（12月只開 12/1、12/3）！聖誕檔期請改搭①JR茅野駅／北陸新幹線佐久平駅酒店免費送迎巴(3日前WEB予約)或②茅野駅路線巴(免預約)",
        "bus_official_url": "https://www.shirakabaresort.jp/access/train.html",
        "bus_official_label_zh": "🚌 池の平茅野/佐久平送迎預約",
        "from_nagoya_zh": "名古屋搭特急しなの到鹽尻轉JR中央線至茅野站（順遊《搖曳露營△》上諏訪！），轉巴士40分直達酒店門口",
        "to_komatsu_zh": "搭酒店直通巴/路線巴至佐久平站或長野站，轉北陸新幹線直達金澤・小松",
        "summary_zh": "ミキハウス「Welcome Baby」認證日本頂級親子溫泉渡假村！翻新湖畔混浴露天溫泉＋室內泳池＋門口直結ポタスノーランド，最啱配搭《搖曳露營△》諏訪湖巡禮。",
        "maps_query_ja": "白樺リゾート 池の平ホテル 長野県立科町",
        "gmap_dest": "Shirakaba Resort Ikenotaira Hotel", "jalan_yad": "319198", "jalan_kw_ja": "白樺リゾート 池の平ホテル",
    }),
    mk_ski_resort({
        "resort_id": "SKI-22", "corridor": "NAGANO_WEST_EAST", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "S", "bus_booking_status": "no_rsv",
        "ski_lat": 36.33611, "ski_lng": 138.64611, "hotel_lat": 36.33706, "hotel_lng": 138.63329,
        "pin_short_zh": "軽井沢プリンス(初級6°)", "hotel_ja": "軽井沢プリンスホテル イースト＆ウエスト", "link_zh": "徒歩0秒(East館及木屋正門即雪道！)",
        "name_ja": "軽井沢プリンスホテルスキー場 × 軽井沢プリンスホテル イースト＆ウエスト",
        "title_zh": "輕井澤王子大飯店滑雪場 × 輕井澤王子森林溫泉渡假村",
        "ski_ja": "軽井沢プリンスホテルスキー場",
        "onsen_ja": "MOMIJI HOT-SPRING ＆ フォレスト ホット スプリング（天然温泉）",
        "kids_zh": "スノーマンパーク（雪人樂園＋電動步道・小學生以下吊車免費！）",
        "beginner_slope_ja": "プリンス/うさぎ山/くりの木初級道(平均6-8°最大10°)＋スノーマン魔毯＋大人小童外語學校＋小學生吊車免費！",
        "dec_snow_zh": "日本最強造雪機11月開滑，晴天率90%唔凍唔暴雪",
        "bus_booking_zh": "100%新幹線直達【完全唔使預約巴士】！北陸新幹線「軽井沢駅」南口徒歩10分或免費循環シャトル(每20-30分・免預約)；回程新幹線1h50m一車直達金澤/小松！",
        "bus_official_url": "https://www.princehotels.co.jp/ski/karuizawa/winter/",
        "bus_official_label_zh": "🚆 軽井沢プリンス公式シャトル",
        "from_nagoya_zh": "名古屋搭特急しなの至長野站轉北陸新幹線30分直達輕井澤站南口（步行10分／免費接駁巴）",
        "to_komatsu_zh": "JR輕井澤站搭北陸新幹線はくたか1小時50分一車直達金澤／轉1站到小松！",
        "summary_zh": "新幹線出站即達、零山路巴士焦慮！酒店木屋直結雪道＋小學生免費吊車＋王子Outlet買嘢＋天然森林溫泉＋順遊《搖曳露營△》碓氷峠。",
        "maps_query_ja": "軽井沢プリンスホテルスキー場 長野県軽井沢町",
        "gmap_dest": "Karuizawa Prince Hotel Ski Resort", "jalan_yad": "304427", "jalan_kw_ja": "軽井沢プリンスホテル",
    }),
    mk_ski_resort({
        "resort_id": "SKI-23", "corridor": "NAGANO_NORTH", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "A", "bus_booking_status": "no_rsv",
        "ski_lat": 36.75072, "ski_lng": 138.51840, "hotel_lat": 36.74880, "hotel_lng": 138.51590,
        "pin_short_zh": "志賀高原(丸池/焼額初級8°)", "hotel_ja": "志賀高原プリンスH／ホテル志賀サンバレー", "link_zh": "徒歩0秒直結雪道",
        "name_ja": "志賀高原スキー場（焼額山・熊の湯・サンバレー）× 志賀高原プリンス ／ 熊の湯ホテル ／ 志賀サンバレー",
        "title_zh": "志賀高原滑雪渡假村 × 志賀王子／熊之湯翡翠硫磺泉／Sun Valley",
        "ski_ja": "志賀高原マウンテンリゾート（全18スキー場）",
        "onsen_ja": "熊の湯温泉（翡翠色硫黄泉）・幕岩温泉・石の湯ほたる温泉",
        "kids_zh": "焼額山ファミリースノーパーク（王子酒店小學生以下吊車免費！）",
        "beginner_slope_ja": "指定「丸池(平均8-10°)」「一の瀬下部」或「焼額山サウス初級」＋王子小學生吊車免費",
        "dec_snow_zh": "全日本最高海拔級雪場，12月下旬100%極上天然粉雪",
        "bus_booking_zh": "JR長野駅東口23番搭「長電バス 急行志賀高原線」直達酒店門口【★免預約！2026/12/5～2027/4/5毎日多班運行，排隊買飛/IC卡即上】！",
        "bus_official_url": "https://www.nagadenbus.co.jp/express/winter/shigakogen/",
        "bus_official_label_zh": "🚌 長電急行志賀高原時刻表(免預約)",
        "from_nagoya_zh": "名古屋搭JR特急しなの2h58m直達長野站，東口轉長電急行巴士約70-85分直達各酒店門口（途經雪猴口！）",
        "to_komatsu_zh": "急行巴士返長野站轉北陸新幹線かがやき65分鐘直達金澤／85分到小松！",
        "summary_zh": "12月尾雪況最穩保證！出酒店0秒即滑全18雪場，可揀「志賀高原王子酒店」或罕見翡翠綠色源泉掛流「熊の湯ホテル」／「ホテル志賀サンバレー（幕岩温泉）」，落山順睇地獄谷雪猴浸溫泉！",
        "maps_query_ja": "志賀高原プリンスホテル 焼額山スキー場",
        "gmap_dest": "Shiga Kogen Prince Hotel", "jalan_yad": "331637", "jalan_kw_ja": "志賀高原 温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-24", "corridor": "NAGANO_NORTH", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "S", "bus_booking_status": "rsv_req",
        "ski_lat": 36.78720, "ski_lng": 138.44920, "hotel_lat": 36.78875, "hotel_lng": 138.44756,
        "pin_short_zh": "北志賀小丸山・竜王(初級7°)", "hotel_ja": "北志賀グランドホテル／竜王マウンテンH", "link_zh": "徒歩0秒(正門即小丸山7°大緩坡！)",
        "name_ja": "竜王スキーパーク（SORA terrace）＆ 北志賀小丸山 × 竜王マウンテンホテル ／ 北志賀グランドホテル",
        "title_zh": "北志賀龍王（SORA 雲海纜車）＆小丸山 × 龍王山岳／北志賀大酒店",
        "ski_ja": "竜王スキーパーク・北志賀小丸山スキー場",
        "onsen_ja": "北志賀温泉・夜間瀬温泉（三ヶ月の湯）",
        "kids_zh": "竜王アドベンチャーパーク（雪盆＋雪上橡皮艇＋雪上車體驗）",
        "beginner_slope_ja": "小丸山「第1ゲレンデ」(幅200m超闊・平均僅7°！日本修學旅行初學指定場)＋竜王魔毯區",
        "dec_snow_zh": "山頂海拔1,930m，12月下旬粉雪＋樹冰雲海",
        "bus_booking_zh": "⚠️ 12月尾停開提示：北陸新幹線「JR飯山駅」⇔北志賀小丸山直通巴【12/24-25 停開】（12/26 起運行，skibus.jp/komaruyama 要予約）！12/24-25 入住請改經長野電鉄「湯田中駅」免費シャトル【免預約】轉小丸山迎車",
        "bus_official_url": "https://skibus.jp/komaruyama/",
        "bus_official_label_zh": "🚌 飯山駅〜北志賀巴(12/26起)",
        "from_nagoya_zh": "名古屋搭特急しなの到長野站轉長野電鐵45分至湯田中站，搭免費シャトル巴士直達",
        "to_komatsu_zh": "返長野站或北陸新幹線飯山站，搭新幹線55-65分鐘直達金澤・小松！",
        "summary_zh": "高CP親子首選！搭166人世界最大級纜車上1,770m SORA terrace睇雪山雲海，距地獄谷雪猴僅15分鐘車程；北志賀グランドホテル一泊二食包滯在中吊車券極抵！",
        "maps_query_ja": "竜王スキーパーク 竜王マウンテンホテル 長野県山ノ内町",
        "gmap_dest": "Ryuoo Ski Park", "jalan_yad": "389984", "jalan_kw_ja": "北志賀 竜王 温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-25", "corridor": "NAGANO_NORTH", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "A", "bus_booking_status": "no_rsv",
        "ski_lat": 36.91850, "ski_lng": 138.45520, "hotel_lat": 36.92158, "hotel_lng": 138.44550,
        "pin_short_zh": "野沢温泉(上ノ平初級7°)", "hotel_ja": "野沢グランドホテル・常盤屋(13外湯)", "link_zh": "溫泉街免費室內扶梯「遊ロード」直達",
        "name_ja": "野沢温泉スキー場 × 野沢グランドホテル ／ 常盤屋旅館（外湯13湯めぐり）",
        "title_zh": "野澤溫泉滑雪場 × 野澤千年源泉旅館街（免費 13 外湯巡禮）",
        "ski_ja": "野沢温泉スキー場",
        "onsen_ja": "野沢温泉（100%源泉かけ流し名湯＋13箇所の無料共同浴場「外湯」）",
        "kids_zh": "日影ゲレンデ キッズパーク（免費電動扶梯「遊ロード」由溫泉街直達＋託兒所）",
        "beginner_slope_ja": "日影キッズ魔毯(8°)＋Gondola直上山頂「上ノ平」(幅200m平均7°超長緩坡，可搭Gondola落山)＋英語學校",
        "dec_snow_zh": "日本屈指豪雪粉雪聖地，12月中旬全面開滑",
        "bus_booking_zh": "北陸新幹線「飯山駅」直通巴士「野沢温泉ライナー」(25分)【★免預約！2026/12/1～2027/3/31毎日10班配合新幹線即場買飛】！",
        "bus_official_url": "https://nozawaonsen.info/nozawa-onsen-liner/",
        "bus_official_label_zh": "🚌 野沢温泉ライナー時刻表(免預約)",
        "from_nagoya_zh": "名古屋搭特急しなの至長野站轉北陸新幹線11分到飯山站，轉直通巴士「野沢温泉ライナー」25分即達",
        "to_komatsu_zh": "巴士25分出北陸新幹線飯山站，搭はくたか約78分鐘一車直達金澤／轉1站到小松！",
        "summary_zh": "日本最具傳統溫泉街風情嘅世界級滑雪渡假村！搭室內電動扶梯「遊ロード」直上大型日影兒童雪樂園，夜晚著浴衣行溫泉街浸勻13個免費源泉外湯、烚溫泉蛋。",
        "maps_query_ja": "野沢温泉スキー場 野沢グランドホテル",
        "gmap_dest": "Nozawa Onsen Snow Resort", "jalan_yad": "332775", "jalan_kw_ja": "野沢温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-26", "corridor": "NAGANO_NORTH", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "S", "bus_booking_status": "no_rsv",
        "ski_lat": 36.84833, "ski_lng": 138.27992, "hotel_lat": 36.85120, "hotel_lng": 138.28350,
        "pin_short_zh": "タングラム斑尾(初級8°)", "hotel_ja": "ホテルタングラム斑尾東急／斑尾高原H", "link_zh": "徒歩0秒(東急玻璃門出門即初級道！)",
        "name_ja": "斑尾高原スキー場＆タングラム × 斑尾高原ホテル ／ ホテルタングラム斑尾東急リゾート",
        "title_zh": "斑尾高原＆Tangram 滑雪場 × 斑尾高原酒店／斑尾東急渡假村",
        "ski_ja": "斑尾高原スキー場・タングラムスキーサーカス",
        "onsen_ja": "斑尾高原温泉・タングラム斑尾温泉（自家源泉露天風呂＆室内プール）",
        "kids_zh": "タングラム キッズパーク＆雪遊び広場（酒店玻璃門出門0秒即達！）",
        "beginner_slope_ja": "タングラム「ファミリーコース」(平均8°)＋「プライマリーライン」(平均9-10°)＋魔毯＋手ぶら全套租借",
        "dec_snow_zh": "著名的「Madapow」斑尾粉雪豪雪帶，12月中旬起雪量極厚",
        "bus_booking_zh": "①北陸新幹線「飯山駅」千曲川口1番／黒姫駅搭長電急行バス直達タングラム正門【★免預約！12/19開季起毎日運行】②長野駅住客專車則需WEB予約",
        "bus_official_url": "https://www.tangram.jp/ski/access/",
        "bus_official_label_zh": "🚌 タングラム飯山駅バス時刻(免預約)",
        "from_nagoya_zh": "長野站轉北陸新幹線11分到飯山站（或しなの鉄道黒姫駅），搭直通接駁巴士30-45分直達酒店正門",
        "to_komatsu_zh": "接駁巴出飯山站或上越妙高站，搭北陸新幹線約70分鐘直達金澤・小松！",
        "summary_zh": "兩大徒歩0分大型親子All-in-One滑雪溫泉渡假村相連！東急タングラム及斑尾高原ホテル均集齊門口兒童雪盆場、自家天然露天溫泉、室內泳池與自助餐。",
        "maps_query_ja": "ホテルタングラム 斑尾東急リゾート 斑尾高原ホテル",
        "gmap_dest": "Hotel Tangram Madarao Tokyu Resort", "jalan_yad": "328260", "jalan_kw_ja": "斑尾高原 タングラム",
    }),
    mk_ski_resort({
        "resort_id": "SKI-27", "corridor": "MYOKO", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "B", "bus_booking_status": "rsv_req",
        "ski_lat": 36.88720, "ski_lng": 138.15520, "hotel_lat": 36.88631, "hotel_lng": 138.15349,
        "pin_short_zh": "妙高赤倉(温泉側8°/観光13°)", "hotel_ja": "赤倉観光ホテル／赤倉ホテル", "link_zh": "赤倉観光ホテル直結雪道(徒歩0分)／赤倉温泉街徒歩3分至くまどー初級道",
        "name_ja": "赤倉観光リゾート＆赤倉温泉スキー場 × 赤倉観光ホテル ／ 赤倉ホテル",
        "title_zh": "妙高赤倉觀光＆赤倉溫泉滑雪場 × 赤倉觀光酒店（雲海源泉露天風呂）",
        "ski_ja": "赤倉観光リゾートスキー場・赤倉温泉スキー場",
        "onsen_ja": "赤倉温泉（妙高山100%源泉かけ流し・硫酸塩＆炭酸水素塩ダブル美肌泉）",
        "kids_zh": "赤倉温泉キッズスノーパーク",
        "beginner_slope_ja": "⚠️赤倉観光ホテル半山門口偏中級(13°+)；零經驗請去山麓「赤倉温泉スキー場 くまどーゲレンデ」(平均8-9°闊坡)練習",
        "dec_snow_zh": "日本屈指妙高豪雪地帶，12月中旬已達米級積雪",
        "bus_booking_zh": "しなの鉄道/えちごトキめき鉄道「妙高高原駅」【鐵路免預約】＋赤倉観光ホテル/赤倉ホテル住客免費送迎10分(入住前預約)或妙高市營路線巴(免預約)",
        "bus_official_url": "https://www.akr-hotel.com/access/",
        "bus_official_label_zh": "🚌 赤倉観光ホテル送迎案内",
        "from_nagoya_zh": "名古屋搭特急しなの至長野站，轉しなの鉄道北しなの線43分到妙高高原站＋酒店免費送迎10分",
        "to_komatsu_zh": "妙高高原出北陸新幹線上越妙高站（約25分），搭新幹線はくたか僅68分鐘直達金澤／85分到小松！",
        "summary_zh": "日本高原リゾート殿堂級名宿「赤倉観光ホテル」屹立雪道半山腰，滑完浸雲海雪景100%源泉掛流露天風呂；山下赤倉溫泉街亦有多間高CP源泉旅館，去小松新幹線超近！",
        "maps_query_ja": "赤倉観光ホテル 赤倉観光リゾートスキー場 新潟県妙高市",
        "gmap_dest": "Akakura Kanko Hotel", "jalan_yad": "312850", "jalan_kw_ja": "赤倉観光ホテル 赤倉温泉",
    }),
    mk_ski_resort({
        "resort_id": "SKI-28", "corridor": "MYOKO", "base_region": "NAGANO",
        "ngo_kmq_fit": True, "access_type": "direct", "beginner_tier": "S", "bus_booking_status": "rsv_req",
        "ski_lat": 36.98820, "ski_lng": 138.17850, "hotel_lat": 36.98990, "hotel_lng": 138.18214,
        "pin_short_zh": "ロッテアライ(山麓初級4°)", "hotel_ja": "ロッテアライリゾート(星空温泉)", "link_zh": "徒歩0秒(酒店廣場出門即4°初學專區！)",
        "name_ja": "ロッテアライリゾート（LOTTE ARAI RESORT）",
        "title_zh": "樂天新井滑雪溫泉渡假村（LOTTE ARAI RESORT・星空溫泉）",
        "ski_ja": "ロッテアライリゾート（全14コース極上豪雪パウダー）",
        "onsen_ja": "星空温泉（地下1,750m湧出・弱アルカリ性美肌露天風呂＆温水プール）",
        "kids_zh": "キッズ雪遊び広場・チュービング・室内プレイグラウンド（抱石／彈床雨雪都玩得！）",
        "beginner_slope_ja": "山麓初學專區「ポニー」(平均僅4°！)＋「ヴィレッジロード」(平均5°)＋「妙高ロング2,300m」(8°)＋英語學校(切勿上山頂非壓雪黑線)",
        "dec_snow_zh": "日本海豪雪首衝帶，12月中旬積雪量冠絕本州",
        "bus_booking_zh": "北陸新幹線「上越妙高駅」西口⇔リゾート免費シャトルバス(30分)【★完全予約制・乘車當日07:00前於官網預約，毎日多班運行】；回程新幹線68分直達金澤/小松！",
        "bus_official_url": LOTTE_ARAI_SHUTTLE_URL,
        "bus_official_label_zh": "🚌 ロッテアライ無料シャトル公式預約",
        "from_nagoya_zh": "名古屋搭特急しなの至長野站轉北陸新幹線22分到「上越妙高駅」，西口搭酒店免費預約穿梭巴30分直達！",
        "to_komatsu_zh": "免費穿梭巴30分返北陸新幹線「上越妙高駅」，搭はくたか僅68分鐘直達金澤／轉1站即到小松機場圈（零回頭路！）",
        "summary_zh": "北信越最新超大型歐陸風All-in-One豪華滑雪溫泉渡假村！出門0秒直上雪道與雪上輪胎樂園＋大型室內兒童攀石彈床場＋地下1,750m星空露天溫泉，新幹線去小松超順路！",
        "maps_query_ja": "ロッテアライリゾート 新潟県妙高市",
        "gmap_dest": "Lotte Arai Resort", "jalan_yad": "308602", "jalan_kw_ja": "ロッテアライリゾート",
    }),
)

SKI_ONSEN_RESORTS: tuple[dict[str, Any], ...] = (*SKI_ONSEN_RESORTS_A, *SKI_ONSEN_RESORTS_B)

_SSR_TIER_META = {
    "S": ("tag tag-good", "🟢 S級大人小童零經驗首選"),
    "A": ("tag tag-navy", "🔵 A級初學友善"),
    "B": ("tag tag-warn", "⚠️ B級斜度偏急12°+"),
}
_SSR_BUS_META = {
    "no_rsv": ("tag tag-good", "🟢 巴士免預約/純鐵路"),
    "rsv_req": ("tag tag-warn", "🟠 須事前預約巴士"),
    "tour_taxi": ("tag tag-warn", "⚠️ 需直通巴/轉的士"),
}


def render_ssr_ski_resorts(resorts: list[dict[str, Any]] | tuple[dict[str, Any], ...]) -> str:
    """Render static No-JS fallback cards for #ski-onsen-grid."""
    cards: list[str] = []
    for r in resorts:
        t_cls, t_txt = _SSR_TIER_META.get(str(r.get("beginner_tier") or "A"), _SSR_TIER_META["A"])
        b_cls, b_txt = _SSR_BUS_META.get(str(r.get("bus_booking_status") or "rsv_req"), _SSR_BUS_META["rsv_req"])
        d_cls, d_txt = ("tag tag-good", "⛷️ ゲレンデ直結・徒歩0-3分") if r.get("access_type") == "direct" else ("tag tag-navy", "🚌 溫泉宿送迎／至近")
        fit = '<span class="tag tag-good">✅ 名古屋→小松順路</span>' if r.get("ngo_kmq_fit") else ""
        bus_btn = (
            f'<a href="{escape(str(r["bus_official_url"]), quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">'
            f'{escape(str(r.get("bus_official_label_zh") or "官方巴士預約"))}</a>'
        ) if r.get("bus_official_url") else ""
        cards.append(
            f'<article class="deal-card"><div>'
            f'<div class="card-head"><span class="{t_cls}">{t_txt}</span><span class="{b_cls}">{b_txt}</span>'
            f'<span class="{d_cls}">{d_txt}</span><span class="tag tag-onsen">♨️ 天然溫泉</span>{fit}</div>'
            f'<h4 class="card-title">{escape(str(r["name_ja"]))}</h4>'
            f'<p class="card-meta"><strong>{escape(str(r["title_zh"]))}</strong></p>'
            f'<p class="card-meta">⛷️ 滑雪場：{escape(str(r["ski_ja"]))} ｜ 🔗 {escape(str(r.get("link_zh") or ""))}</p>'
            f'<p class="card-meta"><strong>🔰 初學雪道：</strong>{escape(str(r.get("beginner_slope_ja") or ""))}</p>'
            f'<p class="card-meta"><strong>🚌 巴士預約：</strong>{escape(str(r.get("bus_booking_zh") or ""))}</p>'
            f'<div class="transit-steps">'
            f'<div class="transit-step"><span class="transit-step-num">名古屋出發</span><span>{escape(str(r["from_nagoya_zh"]))}</span></div>'
            f'<div class="transit-step"><span class="transit-step-num">往小松機場</span><span>{escape(str(r["to_komatsu_zh"]))}</span></div>'
            f'</div></div><div class="card-actions">'
            f'<a href="{escape(str(r["jalan_2a2c_url"]), quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-primary">🏨 Jalan 2大2小 查房</a>'
            f'{bus_btn}'
            f'<a href="{escape(str(r.get("ski_maps_url") or r["maps_url"]), quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">⛷️ 雪場 Google Maps</a>'
            f'<a href="{escape(str(r.get("hotel_maps_url") or r["maps_url"]), quote=True)}" target="_blank" rel="noopener noreferrer" class="btn-secondary">♨️ 酒店 Google Maps</a>'
            f'</div></article>'
        )
    return "".join(cards)
