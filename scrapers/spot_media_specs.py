"""Prefecture maps, Jalan matching specs, and Cantonese summary helpers for spot media."""

from __future__ import annotations

from html import unescape
import os
import re
from typing import Any
import unicodedata

JALAN_KANKOU_BASE = os.environ.get("JALAN_KANKOU_BASE", "https://www.jalan.net/kankou")

JALAN_PREF_CODES: tuple[str, ...] = (
    "230000", "220000", "240000", "210000", "190000", "200000", "180000",
    "160000", "150000", "170000", "130000", "140000", "090000", "080000",
    "100000", "120000", "260000", "270000", "280000", "300000", "250000",
    "400000", "440000", "430000", "410000", "460000", "010000", "470000",
)

JALAN_CAT_PATHS: tuple[str, ...] = (
    "", "page_2/", "page_3/", "g1_A5/", "g1_A9/", "g1_22/", "g1_13/", "g1_06/",
    "g1_20/", "g1_12/", "g1_18/", "g1_02/", "g1_B1/",
)

PREF_NAME_TO_NUM: dict[str, str] = {
    "北海道": "01", "青森県": "02", "岩手県": "03", "宮城県": "04", "秋田県": "05",
    "山形県": "06", "福島県": "07", "茨城県": "08", "栃木県": "09", "群馬県": "10",
    "埼玉県": "11", "千葉県": "12", "東京都": "13", "神奈川県": "14", "新潟県": "15",
    "富山県": "16", "石川県": "17", "福井県": "18", "山梨県": "19", "長野県": "20",
    "岐阜県": "21", "静岡県": "22", "愛知県": "23", "三重県": "24", "滋賀県": "25",
    "京都府": "26", "大阪府": "27", "兵庫県": "28", "奈良県": "29", "和歌山県": "30",
    "福岡県": "40", "佐賀県": "41", "長崎県": "42", "熊本県": "43", "大分県": "44",
    "宮崎県": "45", "鹿児島県": "46", "沖縄県": "47",
}

ZONE_PREFS: dict[str, tuple[str, ...]] = {
    "NGO": ("230000", "220000", "240000", "210000", "190000", "200000", "180000"),
    "NGN": ("160000", "200000", "150000", "180000"),
    "TYO": ("130000", "140000", "220000", "190000", "150000", "090000", "080000", "100000", "120000"),
    "OSA": ("270000", "280000", "300000"),
    "KYO": ("260000", "250000"),
    "KOBE": ("280000",),
    "FUK": ("400000", "440000", "430000", "410000", "460000"),
    "SAP": ("010000",),
    "OKA": ("470000",),
}

ZH_TO_JA_MAP: tuple[tuple[str, str], ...] = (
    ("觀光", "観光"), ("樂園", "ランド"), ("遊樂園", "遊園地"), ("纜車", "ロープウェイ"),
    ("吊橋", "吊り橋"), ("水族館", "水族館"), ("動物園", "動物園"), ("動植物園", "動植物園"),
    ("美術館", "美術館"), ("博物館", "博物館"), ("溫泉", "温泉"), ("展望台", "展望台"),
    ("瀑布", "滝"), ("峽谷", "峡谷"), ("溪谷", "渓谷"), ("鐵道", "鉄道"), ("飛驒", "飛騨"),
    ("濱", "浜"), ("澤", "沢"), ("國寶", "国宝"), ("廣", "広"), ("淺草", "浅草"),
    ("晴空塔", "スカイツリー"), ("江之島", "江の島"), ("嵐山", "嵐山"), ("清水寺", "清水寺"),
    ("道頓堀", "道頓堀"), ("海遊館", "海遊館"), ("環球影城", "ユニバーサル"),
    ("白浜", "白浜"), ("由布院", "由布院"), ("別府", "別府"), ("小樽", "小樽"),
    ("登別", "登別"), ("函館", "函館"), ("美麗海", "美ら海"), ("首里城", "首里城"),
    ("萬座毛", "万座毛"), ("蘆原", "あわら"), ("輕井澤", "軽井沢"), ("箱根", "箱根"),
    ("河口湖", "河口湖"), ("富士山", "富士山"), ("鬼怒川", "鬼怒川"), ("草津", "草津"),
    ("伊香保", "伊香保"), ("越後湯澤", "越後湯沢"), ("黑川", "黒川"), ("嬉野", "嬉野"),
    ("指宿", "指宿"), ("霧島", "霧島"), ("伏見稻荷", "伏見稲荷"), ("天橋立", "天橋立"),
    ("琵琶湖", "琵琶湖"), ("神戶動物王國", "神戸どうぶつ王国"), ("淡路", "淡路"),
    ("大涌谷", "大涌谷"), ("忍野八海", "忍野八海"), ("富士急", "富士急"),
    ("雕刻之森", "彫刻の森"), ("鴨川海洋世界", "鴨川シーワールド"), ("仙人掌", "シャボテン"),
    ("大室山", "大室山"), ("修善寺", "修善寺"), ("堂ヶ島", "堂ヶ島"), ("龍宮窟", "竜宮窟"),
    ("昇仙峽", "昇仙峡"), ("清津峽", "清津峡"), ("善光寺", "善光寺"), ("松本城", "松本城"),
    ("地獄谷野猿", "地獄谷野猿"), ("白馬", "白馬"), ("大王山葵", "大王わさび"),
    ("太宰府", "太宰府"), ("福岡塔", "福岡タワー"), ("美國村", "アメリカンビレッジ"),
)

SPOT_JA_OVERRIDES: dict[str, tuple[str, ...]] = {
    "淺草寺 · 雷門仲見世通": ("浅草寺",),
    "東京晴空塔 (東京ソラマチ)": ("東京スカイツリー",),
    "淺草花屋敷遊樂園": ("浅草花やしき",),
    "上野恩賜公園 · 上野動物園": ("上野動物園", "上野恩賜公園"),
    "teamLab Planets TOKYO": ("チームラボプラネッツ",),
    "Maxell Aqua Park 品川水族館": ("アクアパーク品川",),
    "SHIBUYA SKY 展望台": ("SHIBUYA SKY",),
    "東京都廳免費展望室": ("東京都庁舎展望室",),
    "阿美橫丁商店街": ("アメ横",),
    "箱根雕刻之森美術館": ("彫刻の森美術館",),
    "名古屋樂高樂園 (LEGOLAND Japan)": ("LEGOLAND",),
    "高山老街 (三町傳統建造物群)": ("高山市三町伝統的建造物群保存地区",),
    "犬山城下町 · 三光稻荷神社": ("城とまちミュージアム",),
    "日本環球影城 (USJ)": ("ユニバーサル・スタジオ・ジャパン",),
    "大阪海遊館 · 天保山摩天輪": ("海遊館",),
    "嵐山竹林小徑 · 天龍寺": ("天龍寺", "竹林の小径"),
    "嵐山猴子公園岩田山": ("嵐山モンキーパークいわたやま",),
    "嵯峨野龜岡小火車": ("嵯峨野トロッコ列車",),
    "保津川遊船乘船場": ("保津川の紅葉", "保津川下り"),
    "神戶港塔 · 美利堅公園": ("神戸ポートタワー",),
    "六甲有馬空中纜車": ("六甲有馬ロープウェー",),
    "淡路島二次元之森": ("ニジゲンノモリ",),
    "伊根舟屋群": ("伊根の舟屋",),
    "Adventure World 冒險大世界": ("アドベンチャーワールド",),
    "沖繩美麗海水族館": ("沖縄美ら海水族館",),
    "古宇利大橋 · 心形岩": ("古宇利ビーチ",),
    "新都心公園 · DFS T廣場": ("沖縄アウトレットモールあしびなー", "サンエーパルコシティ"),
    "ぽんしゅ館 (清酒試飲與爆彈飯糰)": ("ぽんしゅ館",),
    "六花亭本店 · 帶廣豚丼老街": ("六花亭",),
    "山中湖花之都公園": ("花の都公園",),
    "增富の湯 (冬季僅限接駁)": ("増富ラジウム温泉峡",),
    "三四郎島 (退潮沙洲路)": ("三四郎島", "堂ケ島"),
    "碓氷峠の森公園交流館 峠の湯": ("天然温泉 峠の湯",),
    "碓氷峠 天然溫泉「峠の湯」＆ 下仁田 荒船の湯 (輕井澤・群馬線)": ("アプトの道", "下仁田荒船の湯", "荒船風穴"),
    "下仁田 荒船の湯": ("下仁田荒船の湯", "荒船風穴"),
    "舊下部中學校 (本栖高校原型) ＆ 甲斐常葉站": ("門西家住宅", "下部リバーサイドパーク"),
    "下部溫泉 黃金之足湯": ("甲斐黄金村・湯之奥金山博物館",),
    "下部溫泉鄉 ＆ 下部ホテル (武田信玄隱藏名湯)": ("下部温泉郷",),
    "佐野川溫泉 ＆ 森のなかの温泉 なんぶの湯 (撫子老家南部町)": ("奥山温泉", "福士川渓谷", "なんぶの湯"),
    "森のなかの温泉 なんぶの湯": ("なんぶの湯",),
    "本栖湖展望公園 (逆富士)": ("本栖湖展望公園", "本栖湖"),
    "道の駅 なんぶ (南部茶聖地)": ("うつぶな公園のあじさい", "福士川渓谷"),
    "身延山久遠寺 · 奧之院纜車": ("身延山ロープウェイ", "身延山久遠寺"),
    "榮昇堂 (身延饅頭本舖)": ("身延山ロープウェイ", "身延温泉"),
    "セルバみのぶ店 (聖地超市)": ("身延温泉", "富士川クラフトパーク"),
    "光源の里温泉 ヘルシー美里": ("ヘルシー美里", "白根館"),
    "富士山全景纜車 (天上山公園)": ("富士山パノラマロープウェイ",),
    "富士急樂園 (湯瑪士樂園)": ("富士急ハイランド",),
    "西之河原公園露天風呂": ("西の河原露天風呂",),
    "伊東溫泉 東海館": ("東海館",),
    "伊豆熱帶鱷魚園 (熱川)": ("熱川バナナワニ園",),
    "函館山夜景纜車 · 元町教會群": ("函館山ロープウェイ",),
    "五稜郭公園 · 五稜郭塔": ("五稜郭タワー", "五稜郭公園"),
    "札幌國際滑雪場": ("札幌国際スキー場",),
    "登別熊牧場": ("のぼりべつクマ牧場",),
    "博多運河城 (teamLab Forest)": ("キャナルシティ博多",),
    "UPOPOY 民族共生象徵空間": ("ウポポイ",),
    "豐洲千客萬來": ("豊洲千客万来", "豊洲市場", "豊洲ぐるり公園"),
    "Island Eye 商場 · 歌劇劇場": ("歌劇ザ・レビューシアター", "アイランドシティ中央公園", "キッズランドUS 福岡アイランドアイ店"),
}

BAD_COMMERCIAL_TITLES: tuple[str, ...] = (
    "着物レンタル", "浴衣レンタル", "タクシー", "レンタカー", "陶ギャラリー", "観光案内所", "体験予約",
)

BANNED_BOILERPLATE: tuple[str, ...] = (
    "親子友善，設施齊全",
    "適合帶小朋友輕鬆放電",
    "交通順路、氣氛極佳，親子必訪",
    "展示豐富互動精彩，日本遊客評價小朋友睇到唔捨得走",
    "泉質舒適、露天風景治癒，浸完身心放鬆",
    "好評如潮，園區動線好行",
)

_NORM_RE = re.compile(r"[\s\u3000・·.,()（）/／\-‐‑–!！?？:：]+")
_KANA_RE = re.compile(r"[\u3040-\u30ff]")
_BAD_QUOTE_SUBS = ("※", "投稿は削除", "不適切なクチコミ", "最新のプラン", "ポイントだけでは", "じゃらん限定ポイント")


def norm_spot(raw: Any) -> str:
    """Normalize spot name identically to frontend JS normSpot()."""
    return _NORM_RE.sub("", unicodedata.normalize("NFKC", str(raw or ""))).lower()


def has_kana(text: str) -> bool:
    """Return True if text contains Japanese Hiragana or Katakana characters."""
    return bool(_KANA_RE.search(str(text or "")))


def zh_to_ja_candidates(name: str, extra_kws: tuple[str, ...] = ()) -> list[str]:
    """Generate prioritized exact Japanese search terms without generic single-noun fragments."""
    cands: list[str] = list(extra_kws) + list(SPOT_JA_OVERRIDES.get(name, ()))
    stripped = re.sub(r"[（(][^）)]*[）)]", " ", name)
    parts = [p.strip() for p in re.split(r"[·・/／＆&]+", stripped) if p.strip()]
    for raw in [name, *parts]:
        conv = raw
        for zh, ja in ZH_TO_JA_MAP:
            conv = conv.replace(zh, ja)
        conv = re.sub(r"[（）()「」『』・·\s]+", " ", conv).strip()
        if len(conv) >= 3 and conv not in cands:
            cands.append(conv)
    return cands[:6]


def format_reviewer_meta(rating: float, review_count: int, has_direct_source: bool) -> str:
    """Format attribution metadata in clean Traditional Chinese with zero Japanese terms."""
    if has_direct_source and rating > 0 and review_count > 0:
        return f"日本旅遊網實評 · {rating:.1f}★ ({review_count:,}則)"
    return "日本家庭口碑綜合"


def clean_jp_quote(raw: str) -> str:
    """Clean a scraped Japanese review snippet for backend synthesis (not exposed in UI)."""
    txt = re.sub(r"\s+", " ", raw or "").replace("\u2014", "-").replace("\ufffd", "").replace("\x00", "").strip()
    if len(txt) < 35 or not has_kana(txt):
        return ""
    if any(bad in txt for bad in _BAD_QUOTE_SUBS):
        return ""
    if len(txt) <= 95:
        return txt
    cut = txt[:95]
    for sep in ("。", "！", "!", "？", "?"):
        if (pos := cut.rfind(sep)) >= 35:
            return cut[:pos + 1]
    return cut[:92].rstrip("、, ・") + "..."


def validate_profile_fields(nk: str, prof: dict[str, Any]) -> None:
    """Validate required Cantonese fields, zero Japanese Kana, zero em dashes, and zero boilerplate."""
    for field in ("play_zh", "family_zh", "why_go_zh", "skip_if_zh"):
        val = str(prof.get(field) or "").strip()
        if len(val) < 10:
            raise ValueError(f"{nk}: missing or short {field}")
        if "\u2014" in val:
            raise ValueError(f"{nk}: U+2014 em dash in {field}")
        if has_kana(val):
            raise ValueError(f"{nk}: Japanese Kana leaked into {field}: {val}")
        for bad in BANNED_BOILERPLATE:
            if bad in val:
                raise ValueError(f"{nk}: banned boilerplate '{bad}' in {field}")
    if not prof.get("ja_queries") or not prof.get("expected_prefs"):
        raise ValueError(f"{nk}: missing ja_queries or expected_prefs")


_LIST_LINK_RE = re.compile(r'<p class="item-name"[^>]*>\s*<a[^>]+href="([^"]*/kankou/spt_[^"/]+/)"[^>]*>(.*?)</a>', re.S)
_FALLBACK_LINK_RE = re.compile(r'<a[^>]*href="((?:https?:)?(?://www\.jalan\.net)?/kankou/spt_[^"/]+/)"[^>]*>(.*?)</a>', re.S)
_LD_BLOCK_RE = re.compile(r'"@type"\s*:\s*"LocalBusiness"(.*?)\}\s*(?:,|\]|\})', re.S)
_ADDR_RE = re.compile(r"<th>所在地</th>\s*<td>(.*?)</td>", re.S)


def clean_jalan_html(raw: str) -> str:
    """Strip HTML tags and collapse whitespace in Jalan text."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", unescape(raw or ""))).strip()


def to_abs_jalan(path: str) -> str:
    """Normalize a Jalan relative or protocol-relative URL to HTTPS."""
    clean = path.split("#")[0].split("?")[0]
    if clean.startswith("http"):
        return clean
    return f"https:{clean}" if clean.startswith("//") else f"{JALAN_KANKOU_BASE.removesuffix('/kankou')}{clean}"


def norm_cdn_img(raw: str) -> str:
    """Normalize Jalan Kankou CDN URLs to /KL/ resolution without query strings."""
    u = raw.replace("\\/", "/").split("#")[0].split("?")[0]
    u = f"https:{u}" if u.startswith("//") else u
    u = u.replace("https://www.jalan.net/jalan/img/", "https://cdn.jalan.jp/jalan/img/")
    return re.sub(r"/K(?:XL|XS|[SM])/", "/KL/", u)


def spot_img_uid(url: str) -> str:
    """Return lowercase filename UID for global cross-spot image deduplication."""
    clean = str(url or "").split("#")[0].split("?")[0].strip()
    return (clean.rsplit("/", 1)[-1] or clean).lower()


def parse_jalan_kw_results(html: str) -> list[dict[str, Any]]:
    """Extract spot title, URL, rating, review count, and JSON-LD image from Jalan search HTML."""
    ld_meta: dict[str, dict[str, Any]] = {}
    for blk in _LD_BLOCK_RE.findall(html):
        if not (u_m := re.search(r'"url"\s*:\s*"([^"]+/kankou/spt_[^"/]+/)', blk)):
            continue
        surl = to_abs_jalan(u_m.group(1).replace("\\/", "/"))
        im_m = re.search(r'"image"\s*:\s*"([^"]+)"', blk)
        rv_m = re.search(r'"ratingValue"\s*:\s*"([\d.]+)"', blk)
        rc_m = re.search(r'"ratingCount"\s*:\s*"([\d,]+)"', blk)
        ld_meta[surl] = {
            "ld_img": norm_cdn_img(im_m.group(1)) if im_m else "",
            "rating": float(rv_m.group(1)) if rv_m else 0.0,
            "review_count": int(rc_m.group(1).replace(",", "")) if rc_m else 0,
        }
    hits, seen = [], set()
    for raw_url, raw_txt in (_LIST_LINK_RE.findall(html) or _FALLBACK_LINK_RE.findall(html)):
        title, surl = clean_jalan_html(raw_txt), to_abs_jalan(raw_url)
        if title and surl not in seen and not any(w in title for w in ("クチコミ", "写真", "予約")):
            seen.add(surl)
            hits.append({"title": title, "url": surl, **(ld_meta.get(surl) or {})})
    return hits


def detail_pref_ok(detail_html: str, expected_prefs: list[str]) -> bool:
    """Verify Jalan detail page address matches expected prefectures when a prefecture is named."""
    if not expected_prefs or not detail_html or not (m := _ADDR_RE.search(detail_html)):
        return True
    addr = clean_jalan_html(m.group(1))
    named_prefs = [p for p in PREF_NAME_TO_NUM if p in addr]
    return not named_prefs or any(p in expected_prefs for p in named_prefs)


def _url_pref_ok(spot_url: str, expected_prefs: list[str]) -> bool:
    if not expected_prefs or not (m := re.search(r"/kankou/spt_(\d{2})", spot_url)):
        return True
    nums = {PREF_NAME_TO_NUM[p] for p in expected_prefs if p in PREF_NAME_TO_NUM}
    return not nums or m.group(1) in nums


def _score_title(title: str, query: str) -> int:
    nt, nq = norm_spot(title), norm_spot(query)
    if not nt or not nq or any(b in title for b in BAD_COMMERCIAL_TITLES if b not in query):
        return -1
    if nt == nq:
        return 100
    if nq in nt:
        return 80 - max(0, len(nt) - len(nq))
    if len(nt) >= 3 and nt in nq:
        return 60
    return 15 if (len(nt) >= 3 and len(set(nt) & set(nq)) >= min(4, len(nq))) else 0


def pick_jalan_kw_matches(queries: list[str], exp_prefs: list[str], kw_results: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Select up to 5 prefecture-verified Jalan spot hits across prioritized Japanese queries."""
    chosen, seen_u = [], set()
    for q in queries[:4]:
        rows = kw_results.get(q) or []
        scored = [
            (sc, row) for row in rows if _url_pref_ok(row["url"], exp_prefs)
            and ((sc := _score_title(row["title"], q)) >= 25 or (len(rows) == 1 and not any(b in row["title"] for b in BAD_COMMERCIAL_TITLES)))
        ]
        for _, best in sorted(scored, key=lambda it: -it[0])[:2]:
            if best["url"] not in seen_u:
                seen_u.add(best["url"])
                chosen.append(best)
    return chosen[:5]


def filter_jalan_cdn_urls(raw_list: list[str], seen_uid: set[str]) -> list[str]:
    """Normalize and deduplicate Jalan attraction image URLs while rejecting dummy/event icons."""
    out: list[str] = []
    bad_parts = ("dummy", "nophoto", "icon", "wikimedia.org", "/common/", "/event/")
    for raw in raw_list:
        low = raw.lower()
        if low.endswith(".webp") or any(b in low for b in bad_parts):
            continue
        url = norm_cdn_img(raw)
        uid = spot_img_uid(url) if "/jalan/img/" in url else ""
        if uid and uid not in seen_uid:
            seen_uid.add(uid)
            out.append(url)
    return out
