/* Official Ikyu Onsen taxonomy filters, multi-OTA quote resolution, and progressive pagination. */
(function () {
  "use strict";

  const MACRO_ORDER = ["ALL", "KANTO_IZU", "KOSHINETSU", "TOKAI_HOKURIKU", "KINKI", "KYUSHU", "HOKKAIDO", "OKINAWA_RESORT", "CITY_STAY"];
  const MACRO_LABELS = { ALL: "全部住宿", KANTO_IZU: "關東・箱根・伊豆", KOSHINETSU: "甲信越 (長野・山梨・新潟)", TOKAI_HOKURIKU: "東海・北陸", KINKI: "近畿", KYUSHU: "九州", HOKKAIDO: "北海道", OKINAWA_RESORT: "沖繩海景度假", CITY_STAY: "市區樞紐酒店" };

  const OTA_SHORT = { "Ikyu.com": "一休", "Rakuten Travel JP": "樂天", "JTB Japan": "JTB", "Jalan.net": "じゃらん", "Booking.com": "Booking.com" };
  const PERIOD_SHORT_ZH = { XMAS: "聖誕跨年", DEC_OFF: "12月淡季", JAN_DIP: "1月雪季", FEB_CNY: "2月農曆年", FEB_POST: "2月年後" };
  const DEFAULT_CITY_ZH = { Osaka: "大阪", Tokyo: "東京", Kyoto: "京都", Nagoya: "名古屋", Nagano: "長野 (信州)", Fukuoka: "福岡", "Okinawa (Naha)": "沖繩 (那霸)", Sapporo: "札幌" };
  const MACRO_CITY = { Tokyo: "KANTO_IZU", Osaka: "KINKI", Kyoto: "KINKI", Nagoya: "TOKAI_HOKURIKU", Nagano: "KOSHINETSU", Fukuoka: "KYUSHU", Sapporo: "HOKKAIDO", "Okinawa (Naha)": "OKINAWA_RESORT" };

  function periodBucket(isoDate) {
    const s = String(isoDate || "");
    if (!s) return "";
    if (s >= "2026-12-23" && s <= "2027-01-03") return "XMAS";
    if (s <= "2026-12-18") return "DEC_OFF";
    if (s <= "2027-01-26") return "JAN_DIP";
    return s <= "2027-02-11" ? "FEB_CNY" : "FEB_POST";
  }

  function locLabel(city, h, cityZh) {
    const sc = String((h && (h.ikyu_area_zh || h.scenic_area)) || "").trim();
    const macroZh = String((h && h.ikyu_macro_zh) || "").trim();
    const macroId = String((h && h.ikyu_macro_id) || "").trim();
    if (h && (h.stay_type || "city") === "onsen_scenic" && macroZh && macroId && MACRO_CITY[city] && MACRO_CITY[city] !== macroId) {
      return sc && sc !== "市區" ? `${macroZh} · ${sc}` : macroZh;
    }
    const base = ((cityZh || DEFAULT_CITY_ZH)[city]) || city;
    return sc && sc !== "市區" ? `${base} · ${sc}` : base;
  }
  function defaultOnsenUrl(data) {
    const ref = document.getElementById("ikyu-onsen-ref-link");
    return (data && data.ikyu_taxonomy && data.ikyu_taxonomy.base_url) || (ref && ref.getAttribute("data-base-url")) || "#";
  }

  function normalizeName(raw) {
    return String(raw || "")
      .normalize("NFKC")
      .replace(/【[^】]*】|＜[^＞]*＞|\[[^\]]*\]/g, "")
      .replace(/[\s\u3000\-‐‑–\u2014\u2015・·.,()（）/／]/g, "")
      .toLowerCase();
  }

  function getMacroId(h) {
    if (h && h.ikyu_macro_id) return String(h.ikyu_macro_id);
    if (h && (h.stay_type || "city") === "city") return "CITY_STAY";
    const city = String((h && h.city) || "");
    if (city === "Nagano") return "KOSHINETSU";
    if (city === "Nagoya") return "TOKAI_HOKURIKU";
    if (city === "Osaka" || city === "Kyoto") return "KINKI";
    if (city === "Fukuoka") return "KYUSHU";
    if (city === "Sapporo") return "HOKKAIDO";
    if (city.startsWith("Okinawa")) return "OKINAWA_RESORT";
    return "KANTO_IZU";
  }

  function getAreaId(h) {
    return String((h && (h.ikyu_area_id || h.scenic_area || h.area || h.city)) || "OTHER");
  }

  function getAreaZh(h) {
    return String((h && (h.ikyu_area_zh || h.scenic_area || h.area || h.city)) || "精選住宿");
  }

  function collectTaxonomy(data) {
    if (data && data._taxCache) return data._taxCache;
    const hotels = (data && data.hotels) || [];
    const tax = (data && data.ikyu_taxonomy) || {};
    const macroCounts = { ALL: hotels.length };
    const areaMap = new Map();

    const fallbackUrl = defaultOnsenUrl(data);
    if (Array.isArray(tax.areas)) {
      tax.areas.forEach((a) => {
        if (!a || !a.area_id) return;
        areaMap.set(String(a.area_id), {
          area_id: String(a.area_id),
          area_zh: String(a.area_zh || a.area_id),
          macro_id: String(a.macro_id || "KANTO_IZU"),
          macro_zh: String(a.macro_zh || MACRO_LABELS[a.macro_id] || ""),
          url: String(a.ikyu_url || a.ikyu_onsen_url || fallbackUrl),
          count: 0,
        });
      });
    }

    hotels.forEach((h) => {
      const mid = getMacroId(h);
      macroCounts[mid] = (macroCounts[mid] || 0) + 1;
      const aid = getAreaId(h);
      const existing = areaMap.get(aid);
      if (existing) {
        existing.count += 1;
      } else {
        areaMap.set(aid, {
          area_id: aid,
          area_zh: getAreaZh(h),
          macro_id: mid,
          macro_zh: String(h.ikyu_macro_zh || MACRO_LABELS[mid] || mid),
          url: String(h.ikyu_onsen_url || fallbackUrl),
          count: 1,
        });
      }
    });

    const areas = Array.from(areaMap.values())
      .filter((a) => a.count > 0)
      .sort((a, b) => b.count - a.count || a.area_zh.localeCompare(b.area_zh, "zh-Hant"));
    const out = { macroCounts, areas };
    if (data) data._taxCache = out;
    return out;
  }

  function clearStaleCityAndSearch(ctx) {
    if (ctx.state.htlCity !== "ALL") {
      ctx.state.htlCity = "ALL";
      const cw = ctx.byId("htl-city-chips");
      if (cw) cw.querySelectorAll(".chip-btn").forEach((b) => b.classList.toggle("is-active", b.getAttribute("data-city") === "ALL"));
    }
    if (ctx.state.htlStay === "city" && ctx.state.htlMacro !== "ALL" && ctx.state.htlMacro !== "CITY_STAY") {
      ctx.state.htlStay = "ALL";
      const sw = ctx.byId("htl-stay-chips");
      if (sw) sw.querySelectorAll(".chip-btn").forEach((b) => b.classList.toggle("is-active", b.getAttribute("data-stay") === "ALL"));
    }
    const qBox = ctx.byId("htl-search");
    if (qBox && qBox.value) qBox.value = "";
  }

  function findAreaMeta(data, areaId, queryHint) {
    const { areas } = collectTaxonomy(data);
    if (areaId) {
      const direct = areas.find((a) => a.area_id === areaId);
      if (direct) return direct;
    }
    const q = String(queryHint || "").trim();
    if (!q) return null;
    return areas.find((a) => a.macro_id !== "CITY_STAY" && a.area_zh.includes(q)) || null;
  }

  function syncAreaSelect(ctx, areas, activeMacro) {
    const sel = ctx.byId("htl-onsen-area");
    if (!sel) return;
    ctx.clear(sel);
    const filtered = activeMacro === "ALL" ? areas : areas.filter((a) => a.macro_id === activeMacro);
    const allLabel = activeMacro === "ALL" ? "全部 40+ 一休溫泉分區" : `全部${MACRO_LABELS[activeMacro] || ""}分區`;
    sel.appendChild(ctx.el("option", { value: "ALL", textContent: `${allLabel} (${filtered.reduce((s, a) => s + a.count, 0)})` }));
    filtered.forEach((a) => {
      const txt = activeMacro === "ALL" ? `${a.macro_zh} › ${a.area_zh} (${a.count})` : `${a.area_zh} (${a.count})`;
      sel.appendChild(ctx.el("option", { value: a.area_id, textContent: txt }));
    });
    const hasActive = filtered.some((a) => a.area_id === ctx.state.htlArea);
    if (!hasActive) ctx.state.htlArea = "ALL";
    sel.value = ctx.state.htlArea;
  }

  function updateRefLink(ctx, areas) {
    const ref = ctx.byId("ikyu-onsen-ref-link");
    if (!ref) return;
    const picked = areas.find((a) => a.area_id === ctx.state.htlArea);
    const url = (picked && picked.url) || defaultOnsenUrl(ctx.state.data);
    ref.setAttribute("href", url);
    ref.textContent = picked ? `${picked.area_zh} · 一休溫泉官方分區 ↗` : "一休溫泉官方分區 ↗";
  }

  function renderAreaChips(ctx, areas, activeMacro) {
    const wrap = ctx.byId("ikyu-area-chips");
    if (!wrap) return;
    ctx.clear(wrap);
    const filtered = activeMacro === "ALL" ? areas : areas.filter((a) => a.macro_id === activeMacro);
    const total = filtered.reduce((s, a) => s + a.count, 0);

    const mkBtn = (areaId, label) => {
      const active = ctx.state.htlArea === areaId;
      const btn = ctx.el("button", {
        type: "button",
        className: `chip-btn chip-sub${active ? " is-active" : ""}`,
        "data-area": areaId,
        "aria-pressed": active ? "true" : "false",
        textContent: label,
      });
      btn.addEventListener("click", () => {
        ctx.state.htlArea = areaId;
        ctx.state.htlVisibleLimit = 48;
        if (areaId !== "ALL") clearStaleCityAndSearch(ctx);
        renderOnsenNav(ctx);
        ctx.renderHotels();
        ctx.announce(`已切換溫泉分區：${label}`);
      });
      return btn;
    };

    wrap.appendChild(mkBtn("ALL", `全部此區分區 (${total})`));
    const limit = activeMacro === "ALL" && !ctx.state.showAllSubAreas ? 14 : filtered.length;
    filtered.slice(0, limit).forEach((a) => wrap.appendChild(mkBtn(a.area_id, `${a.area_zh} (${a.count})`)));

    if (activeMacro === "ALL" && filtered.length > 14) {
      const toggle = ctx.el("button", {
        type: "button",
        className: "chip-btn chip-sub chip-toggle",
        textContent: ctx.state.showAllSubAreas ? "收起部分分區" : `展開全部 ${filtered.length} 個分區`,
      });
      toggle.addEventListener("click", () => {
        ctx.state.showAllSubAreas = !ctx.state.showAllSubAreas;
        renderAreaChips(ctx, areas, activeMacro);
      });
      wrap.appendChild(toggle);
    }
  }

  function renderOnsenNav(ctx) {
    const nav = ctx.byId("ikyu-onsen-nav");
    if (!nav || !ctx.state.data) return;
    const { macroCounts, areas } = collectTaxonomy(ctx.state.data);
    const activeMacro = ctx.state.htlMacro || "ALL";

    const macroWrap = ctx.byId("ikyu-macro-chips");
    if (macroWrap) {
      ctx.clear(macroWrap);
      MACRO_ORDER.forEach((mid) => {
        const cnt = macroCounts[mid] || 0;
        if (mid !== "ALL" && cnt === 0) return;
        const active = activeMacro === mid;
        const btn = ctx.el("button", {
          type: "button",
          className: `chip-btn${active ? " is-active" : ""}`,
          "data-macro": mid,
          "aria-pressed": active ? "true" : "false",
          textContent: `${MACRO_LABELS[mid] || mid} (${cnt})`,
        });
        btn.addEventListener("click", () => {
          ctx.state.htlMacro = mid;
          ctx.state.htlArea = "ALL";
          ctx.state.htlVisibleLimit = 48;
          if (mid !== "ALL") clearStaleCityAndSearch(ctx);
          renderOnsenNav(ctx);
          ctx.renderHotels();
          ctx.announce(`已篩選一休溫泉大區：${MACRO_LABELS[mid] || mid}`);
        });
        macroWrap.appendChild(btn);
      });
    }

    syncAreaSelect(ctx, areas, activeMacro);
    renderAreaChips(ctx, areas, activeMacro);
    updateRefLink(ctx, areas);
  }

  function populatePkgOnsenSelect(ctx) {
    const sel = ctx.byId("pkg-onsen-area");
    if (!sel || !ctx.state.data) return;
    const prev = sel.value || "ALL";
    const { macroCounts, areas } = collectTaxonomy(ctx.state.data);
    ctx.clear(sel);
    sel.appendChild(ctx.el("option", { value: "ALL", textContent: `全部溫泉及市區 (${macroCounts.ALL || 0})` }));
    MACRO_ORDER.filter((m) => m !== "ALL" && (macroCounts[m] || 0) > 0).forEach((mid) => {
      sel.appendChild(ctx.el("option", { value: `macro:${mid}`, textContent: `【大區】${MACRO_LABELS[mid]} (${macroCounts[mid]})` }));
    });
    areas.forEach((a) => {
      sel.appendChild(ctx.el("option", { value: `area:${a.area_id}`, textContent: `${a.macro_zh} › ${a.area_zh} (${a.count})` }));
    });
    sel.value = Array.from(sel.options).some((o) => o.value === prev) ? prev : "ALL";
  }

  function matchesOnsenFilter(h, filterVal) {
    if (!filterVal || filterVal === "ALL") return true;
    if (filterVal.startsWith("macro:")) return getMacroId(h) === filterVal.slice(6);
    if (filterVal.startsWith("area:")) return getAreaId(h) === filterVal.slice(5);
    return getAreaId(h) === filterVal;
  }

  function collectQuotes(h) {
    const list = [h];
    if (Array.isArray(h.ota_best_quotes)) list.push(...h.ota_best_quotes);
    if (Array.isArray(h.period_quotes)) list.push(...h.period_quotes);
    else if (h.period_quotes && typeof h.period_quotes === "object") list.push(...Object.values(h.period_quotes));
    return list.filter((q) => q && typeof q === "object");
  }

  function resolveHotelQuote(h, period, source, matchPeriodFn) {
    if ((!period || period === "ALL") && (!source || source === "ALL")) return h;
    const candidates = collectQuotes(h).filter((q) => {
      if (source && source !== "ALL" && q.primary_source !== source) return false;
      return matchPeriodFn(q, period);
    });
    if (!candidates.length) return null;
    candidates.sort((a, b) => Number(a.per_night_hkd || 1e9) - Number(b.per_night_hkd || 1e9) || Number(b.deep_value_score || 0) - Number(a.deep_value_score || 0));
    const best = candidates[0];
    return best === h ? h : { ...h, ...best, ota_best_quotes: h.ota_best_quotes, period_quotes: h.period_quotes, quotes_merged_count: h.quotes_merged_count };
  }

  function resolveQuoteForDates(hotel, ci, co, nights) {
    const cands = collectQuotes(hotel);
    const diffDays = ci && co ? Math.round((new Date(`${co}T00:00:00Z`) - new Date(`${ci}T00:00:00Z`)) / 86400000) : 0;
    const n = Math.max(1, Math.round(Number(nights) || diffDays || Number(hotel && hotel.nights) || 1));
    const tb = periodBucket(ci);
    const rank = (q) => {
      const qb = q.period_bucket || periodBucket(q.checkin);
      const sameCi = Boolean(ci && q.checkin === ci);
      const sameN = Number(q.nights) === n;
      const sameB = Boolean(tb && qb && qb === tb);
      if (sameCi && sameN) return 0;
      if (sameB && sameN) return 1;
      if (sameCi) return 2;
      return sameB ? 3 : 4;
    };
    const sorted = cands.slice().sort((a, b) => rank(a) - rank(b) || (a === hotel ? 0 : 1) - (b === hotel ? 0 : 1) || Number(a.per_night_hkd || 1e9) - Number(b.per_night_hkd || 1e9));
    const quote = sorted[0] || hotel;
    if (!quote) return { quote: hotel, unitHkd: 0, subHkd: 0, exactMatch: false, isPeriodFallback: false, quotePeriodZh: "" };
    const qb = quote.period_bucket || periodBucket(quote.checkin);
    const exactMatch = Boolean(ci && quote.checkin === ci && Number(quote.nights) === n);
    const isPeriodFallback = Boolean(tb && qb && qb !== tb);
    const quotePeriodZh = PERIOD_SHORT_ZH[qb] || "";
    const sameNightsTotal = !isPeriodFallback && Number(n) === Number(quote.nights) && Number(quote.post_coupon_total_hkd || 0) > 0;
    const subHkd = sameNightsTotal ? Number(quote.post_coupon_total_hkd) : Number(quote.per_night_hkd || (Number(quote.post_coupon_total_hkd || 0) / Math.max(1, Number(quote.nights || 1))) || 0) * n;
    const unitHkd = sameNightsTotal ? subHkd / n : Number(quote.per_night_hkd || subHkd / n || 0);
    return { quote, unitHkd, subHkd, exactMatch, isPeriodFallback, quotePeriodZh };
  }

  function formatHotelPriceRows(ctx, active) {
    const fx = Number((ctx.state.data && ctx.state.data.fx_rate) || 0.048736);
    const totHkd = Number(active.post_coupon_total_hkd || 0);
    const netJpy = Number(active.net_jpy || Math.round(totHkd / fx));
    const listJpy = Number(active.list_total_jpy || active.rakuten_total_jpy || 0);
    const mainRow = ctx.el("div", { className: "price-main-row" }, [
      ctx.el("span", { className: "price-unit", textContent: "折後每晚均價" }),
      ctx.el("span", { className: "price-big", textContent: `${ctx.money(active.per_night_hkd)} / 晚` }),
    ]);
    const totalRow = ctx.el("div", { className: "price-sub-row" }, [
      ctx.el("span", null, `${active.nights}晚實付 ${ctx.money(totHkd)}`),
      ctx.el("span", null, `(官網 \u00a5${netJpy.toLocaleString("en-US")}${listJpy > netJpy ? ` · 原價 \u00a5${listJpy.toLocaleString("en-US")}` : ""})`),
    ]);
    const ab = periodBucket(active.checkin);
    const peer = (Array.isArray(active.ota_best_quotes) ? active.ota_best_quotes : [])
      .filter((q) => q && q.primary_source && q.primary_source !== active.primary_source && periodBucket(q.checkin) === ab && Number(q.post_coupon_total_hkd || 0) > totHkd)
      .sort((a, b) => Number(a.post_coupon_total_hkd) - Number(b.post_coupon_total_hkd))[0];
    let noteNode;
    if (peer && totHkd > 0) {
      const pct = Math.max(1, Math.round(((Number(peer.post_coupon_total_hkd) - totHkd) / Number(peer.post_coupon_total_hkd)) * 100));
      noteNode = ctx.el("span", { className: "save-text", textContent: `比同店${OTA_SHORT[peer.primary_source] || peer.primary_source}平 ${pct}%（同段 ${ctx.money(peer.post_coupon_total_hkd)}）` });
    } else if (listJpy > netJpy) {
      const tip = active.primary_source === "Ikyu.com" ? "（結帳揀「ポイント即時利用」）" : "（已套用官網即時優惠）";
      noteNode = ctx.el("span", { className: "save-text", textContent: `已扣官網即時積分／優惠 -\u00a5${(listJpy - netJpy).toLocaleString("en-US")}${tip}` });
    } else if (Number(active.savings_vs_benchmark_pct || 0) > 0 && Number(active.benchmark_total_hkd || 0) > totHkd) {
      noteNode = ctx.el("span", { className: "save-text", textContent: `比同區同段 2大2小 中位價平 ${active.savings_vs_benchmark_pct}%（中位 ${ctx.money(active.benchmark_total_hkd)}）` });
    } else {
      const srcNote = active.primary_source === "Booking.com" ? "Booking.com 2大2小 實時含稅報價（點下方驗最新房況）" : "日本官網 2大2小 實時直訂含稅價（點下方驗最新房況）";
      noteNode = ctx.el("span", null, srcNote);
    }
    return [mainRow, totalRow, ctx.el("div", { className: "price-sub-row" }, [noteNode])];
  }

  function buildHotelTaxonomyBadges(ctx, h) {
    const badges = [];
    if (h.ikyu_macro_zh && h.ikyu_area_zh) {
      badges.push(ctx.el("span", { className: "tag tag-ikyu", textContent: `一休分區：${h.ikyu_macro_zh} › ${h.ikyu_area_zh}` }));
    }
    const otaLen = Array.isArray(h.ota_best_quotes) ? h.ota_best_quotes.length : 0;
    const qCount = Math.max(Number(h.quotes_merged_count || 1), otaLen);
    if (qCount > 1) {
      badges.push(ctx.el("span", { className: "tag tag-dedupe", textContent: `已整合 ${qCount} 個平台/時段報價（零重複）` }));
    }
    return badges;
  }

  function resolveHotelSourceUrls(h, active) {
    const name = String((h && h.hotel_name) || (active && active.hotel_name) || "").trim();
    const ci = String((active && active.checkin) || (h && h.checkin) || "").trim();
    const co = String((active && active.checkout) || (h && h.checkout) || "").trim();
    let offUrl = String((active && active.official_website_url) || (h && h.official_website_url) || "").trim();
    const directFlag = active && active.official_website_direct !== undefined ? active.official_website_direct : (h && h.official_website_direct);
    const offDirect = Boolean(offUrl) && directFlag !== false;
    if (!offUrl) offUrl = `https://www.google.com/search?hl=ja&q=${encodeURIComponent(`${name} 公式 サイト`)}`;
    const bUrl = String((active && active.booking_com_url) || (h && h.booking_com_url) || "").trim()
      || `https://www.booking.com/searchresults.zh-tw.html?ss=${encodeURIComponent(name)}&checkin=${encodeURIComponent(ci)}&checkout=${encodeURIComponent(co)}&group_adults=2&group_children=2&age=10&age=7&no_rooms=1&selected_currency=HKD`;
    const ghUrl = String((active && active.google_hotels_url) || (h && h.google_hotels_url) || "").trim()
      || `https://www.google.com/travel/hotels?hl=zh-HK&curr=HKD&q=${encodeURIComponent([name, ci, co].filter(Boolean).join(" "))}`;
    return { offUrl, offDirect, bUrl, ghUrl };
  }

  function buildMultiOtaActions(ctx, h, active, sourceMetaFn, gmUrl) {
    const [, , hBtn] = sourceMetaFn(active.primary_source);
    const otaQuotes = (Array.isArray(h.ota_best_quotes) ? h.ota_best_quotes.slice() : []).sort((a, b) => Number(a.per_night_hkd || 1e9) - Number(b.per_night_hkd || 1e9));
    const primaryLabel = otaQuotes.length > 1 ? `${hBtn} (${ctx.money(active.per_night_hkd)}/晚) ↗` : hBtn;
    const mk = (href, cls, txt) => ctx.el("a", { href, target: "_blank", rel: "noopener noreferrer", className: cls, textContent: txt });
    const actions = [mk(active.booking_url, "btn-primary", primaryLabel)];
    const ab = periodBucket(active.checkin);
    let hasBookingOta = active.primary_source === "Booking.com";
    otaQuotes.forEach((q) => {
      if (!q || !q.booking_url || q.primary_source === active.primary_source) return;
      if (q.primary_source === "Booking.com") hasBookingOta = true;
      const short = OTA_SHORT[q.primary_source] || q.primary_source || "OTA", qb = periodBucket(q.checkin);
      const lbl = qb && ab && qb !== ab && PERIOD_SHORT_ZH[qb] ? `${short} (${PERIOD_SHORT_ZH[qb]} ${ctx.money(q.per_night_hkd)}/晚) ↗` : `${short} ${ctx.money(q.per_night_hkd)}/晚 ↗`;
      actions.push(mk(q.booking_url, "btn-ota", lbl));
    });
    const { offUrl, offDirect, bUrl, ghUrl } = resolveHotelSourceUrls(h, active);
    actions.push(mk(offUrl, "btn-secondary", offDirect ? "公式HP 酒店官網" : "搜尋公式HP 酒店官網"));
    if (!hasBookingOta) actions.push(mk(bUrl, "btn-secondary", "Booking.com 格價"));
    actions.push(mk(ghUrl, "btn-secondary", "Google Hotels 比價"));
    if (gmUrl) actions.push(mk(gmUrl, "btn-secondary", "Google Maps 公共交通"));
    return actions;
  }

  function renderHotelPagination(ctx, total, shown) {
    const wrap = ctx.byId("htl-more-wrap"), moreBtn = ctx.byId("htl-more-btn"), allBtn = ctx.byId("htl-all-btn"), colBtn = ctx.byId("htl-collapse-btn");
    if (!wrap || !moreBtn || !allBtn || !colBtn) return;
    const remaining = Math.max(0, total - shown);
    wrap.hidden = total <= 48; moreBtn.hidden = remaining === 0; allBtn.hidden = remaining === 0; colBtn.hidden = !(total > 48 && remaining === 0);
    if (remaining > 0) { moreBtn.textContent = `顯示更多不重複住宿（尚餘 ${remaining} 間）`; allBtn.textContent = `一次過顯示全部 (${total} 間)`; }
  }

  window.OnsenCatalogUI = {
    PERIOD_SHORT_ZH, periodBucket, locLabel, normalizeName, getMacroId, getAreaId, findAreaMeta, clearStaleCityAndSearch,
    renderOnsenNav, populatePkgOnsenSelect, matchesOnsenFilter, resolveHotelQuote, resolveQuoteForDates,
    formatHotelPriceRows, buildHotelTaxonomyBadges, buildMultiOtaActions, renderHotelPagination,
  };
})();
