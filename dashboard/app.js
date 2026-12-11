/* Consumer travel-app controller: instant filters, 0-duplicate 7-source cards, Hokuriku/Taiwan routing, and pagination. */
(function () {
  "use strict";
  document.documentElement.classList.remove("no-js");

  const CITY_ZH = { Osaka: "大阪", Tokyo: "東京", Kyoto: "京都", Nagoya: "名古屋", Nagano: "長野 (信州)", Fukuoka: "福岡", "Okinawa (Naha)": "沖繩 (那霸)", Sapporo: "札幌" };
  const HUB_ZH = { NRT: "東京成田 NRT", HND: "東京羽田 HND", KIX: "大阪關西 KIX", NGO: "名古屋 NGO", KMQ: "北陸小松 KMQ", TOY: "北陸富山 TOY", FUK: "福岡 FUK", OKA: "沖繩那霸 OKA", CTS: "札幌新千歲 CTS", TAK: "高松 TAK", SDJ: "仙台 SDJ" };
  const TRIP_ZH = { round_trip: "同航空來回", split_mixed_airline: "去回拆買不同航空", split_open_jaw: "不同機場進出" };
  const PERIOD_RANGES = { DEC_OFF: ["2026-12-01", "2026-12-20"], JAN_DIP: ["2027-01-06", "2027-01-26"], FEB_CNY: ["2027-01-27", "2027-02-11"], FEB_POST: ["2027-02-12", "2027-02-28"] };

  const state = {
    data: null, flightMap: {}, hotelMap: {}, lastFlights: [], currency: "HKD", includeBag: true,
    pkgCity: "ALL", pkgStay: "ALL", pkgShowAll: false, fltHub: "ALL",
    htlCity: "ALL", htlStay: "ALL", htlMacro: "ALL", htlArea: "ALL", htlVisibleLimit: 48, showAllSubAreas: false, mapRegion: "TOKYO",
  };
  const byId = (id) => document.getElementById(id);
  const SVG_TAGS = new Set(["svg", "g", "rect", "circle", "line", "path", "text"]);

  function el(tag, attrs, children) {
    const node = SVG_TAGS.has(tag) ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined) continue;
        if (k === "className") node.setAttribute("class", String(v));
        else if (k === "textContent") node.textContent = String(v);
        else node.setAttribute(k, String(v));
      }
    }
    if (children !== undefined && children !== null) {
      for (const c of (Array.isArray(children) ? children : [children])) {
        if (c !== null && c !== undefined) node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
      }
    }
    return node;
  }

  function clear(node) { while (node && node.firstChild) node.removeChild(node.firstChild); }
  function announce(msg) { const live = byId("live-status"); if (!live) return; live.textContent = ""; window.requestAnimationFrame(() => { live.textContent = msg; }); }

  const fx = () => Number((state.data && state.data.fx_rate) || 0.048736);
  const money = (hkd) => state.currency === "JPY" ? `\u00a5${Math.round(Number(hkd || 0) / fx()).toLocaleString("en-US")}` : `HK$${Math.round(Number(hkd || 0)).toLocaleString("en-US")}`;
  const fltTotal = (f) => Number(state.includeBag ? f.true_total_4pax_hkd : f.total_4pax_base_hkd);
  const pkgTotal = (p) => Number(state.includeBag ? p.pricing.combined_true_hkd : p.pricing.combined_base_no_bag_hkd);
  const pkgSavings = (p) => Number(p.pricing.combined_benchmark_hkd) - pkgTotal(p);
  const extBtn = (href, label, cls) => el("a", { href, target: "_blank", rel: "noopener noreferrer", className: cls || "btn-primary", textContent: label });
  const stayPhotoNode = (item, title, eager) => window.GallerySpotsUI ? window.GallerySpotsUI.buildStayPhotoNode({ item, title, eager: Boolean(eager) }) : null;
  const nearbySpotsNode = (item) => window.GallerySpotsUI ? window.GallerySpotsUI.buildNearbySpotsNode(item) : null;

  function sourceMeta(src) {
    if (src === "Ikyu.com") return ["一休.com 日本站", "tag tag-good", "去一休.com 睇房"];
    if (src === "JTB Japan") return ["JTB 日本本土", "tag tag-jtb", "去 JTB 日本睇房"];
    if (src === "Jalan.net") return ["じゃらん 日本站", "tag tag-jalan", "去じゃらん 睇房"];
    if (src === "Booking.com") return ["Booking.com", "tag tag-booking", "去 Booking.com 睇房"];
    return ["樂天旅遊日本站", "tag tag-navy", "去樂天旅遊睇房"];
  }

  function hotelTags(h, includeSrc) {
    const tr = h.transit || {}, trCls = tr.transit_tier === "easy" ? "tag tag-good" : (tr.transit_tier === "long" ? "tag tag-warn" : "tag tag-navy");
    const [lmLbl, lmCls] = window.LeafletMapUI ? window.LeafletMapUI.lastMileBadge(tr.last_mile_type) : ["🚉 鐵路/巴士接駁", "tag tag-navy"];
    const [stayLbl, stayCls] = (h.stay_type || "city") === "onsen_scenic" ? ["♨️ 溫泉旅館 · 郊區靚景", "tag tag-onsen"] : ["市區酒店", "tag tag-city"];
    const tags = [el("span", { className: stayCls, textContent: stayLbl }), el("span", { className: lmCls, textContent: lmLbl }), el("span", { className: trCls, textContent: tr.transit_badge_zh || "免自駕交通" })];
    if (includeSrc) { const [srcLbl, srcCls] = sourceMeta(h.primary_source); tags.push(el("span", { className: srcCls, textContent: srcLbl })); }
    if (window.AppEnhancementsUI) tags.push(window.AppEnhancementsUI.mealBadge(el, h.room_type));
    if (window.OnsenCatalogUI) tags.push(...window.OnsenCatalogUI.buildHotelTaxonomyBadges({ el }, h));
    return tags;
  }

  const transitMins = (h) => Number((h.transit && h.transit.from_city_mins) || 999);
  const transitLine = (h) => h.transit ? `免自駕交通：${h.transit.from_city_route_zh} · ${h.transit.last_mile_zh}` : "";
  const gmTransitUrl = (h) => (h.transit && (h.transit.google_maps_transit_url || h.transit.google_maps_url)) || "";
  const locLabel = (city, h) => window.OnsenCatalogUI && window.OnsenCatalogUI.locLabel ? window.OnsenCatalogUI.locLabel(city, h, CITY_ZH) : (() => { const base = CITY_ZH[city] || city, sc = String(h.ikyu_area_zh || h.scenic_area || "").trim(); return sc && sc !== "市區" ? `${base} · ${sc}` : base; })();
  const cleanRoomShort = (raw) => { const t = String(raw || "").split("|")[0].trim(); return t.length > 42 ? `${t.slice(0, 42)}...` : (t || "2大2小親子房"); };

  const matchPeriod = (start, end, period, isHotel, tag, retArr) => window.FlightRefreshUI ? window.FlightRefreshUI.matchPeriod(start, end, period, isHotel, tag, retArr) : (!period || period === "ALL" || Boolean(PERIOD_RANGES[period] && start >= PERIOD_RANGES[period][0] && start <= PERIOD_RANGES[period][1]));
  const matchFlightPeriod = (f, period) => matchPeriod(String(f.outbound_date || ""), String(f.return_date || ""), period, false, f.period_tag, String(f.return_arrival_date || ""));
  const matchHotelPeriod = (h, period) => matchPeriod(String(h.checkin || ""), String(h.checkout || ""), period, true, h.period);
  const isNgoTyoOj = (f) => (f.outbound_dest === "NGO" && ["NRT", "HND"].includes(f.return_origin)) || (["NRT", "HND"].includes(f.outbound_dest) && f.return_origin === "NGO");
  const isNgoKmqOj = (f) => (f.outbound_dest === "NGO" && f.return_origin === "KMQ") || (f.outbound_dest === "KMQ" && f.return_origin === "NGO");
  const isHokurikuFlt = (f) => ["KMQ", "TOY"].includes(f.outbound_dest) || ["KMQ", "TOY"].includes(f.return_origin);
  const isSafeFlight = (f) => !window.FlightRefreshUI || window.FlightRefreshUI.isSchoolSafeFlight(f);
  const fmtCarrier = (s) => (window.FlightRefreshUI && window.FlightRefreshUI.formatCarrierDisplay ? window.FlightRefreshUI.formatCarrierDisplay(s) : String(s || ""));
  const flightCarrierLine = (f, split) => { const o = fmtCarrier(f.outbound_airline), r = fmtCarrier(f.return_airline); return o === r ? o : (split ? `去程 ${o} + 回程 ${r}` : `${o} + ${r}`); };
  const flightDetailNode = (f) => window.FlightRefreshUI ? window.FlightRefreshUI.buildFlightDetailBlock(el, f, { includeBag: state.includeBag, money }) : null;
  const flightButtons = (f, primary) => window.FlightRefreshUI ? window.FlightRefreshUI.buildVerifyButtons(el, f, primary) : [extBtn(f.official_airline_url || f.booking_url, "去官網直訂", primary ? "btn-primary" : "btn-ota")];

  function alignBadge(a, h) {
    if (a.status === "exact_overlap") return [`全程包晒 ${h.nights}晚酒店`, "tag tag-good"];
    if (a.status === "partial_overlap") return [`重疊 ${a.overlap_nights}晚 (${String(h.checkin).slice(5)}至${String(h.checkout).slice(5)})`, "tag tag-warn"];
    return [`包其中 ${h.nights}晚 (${String(h.checkin).slice(5)}至${String(h.checkout).slice(5)})`, "tag tag-navy"];
  }

  function comboActions(p, f, h, hBtn, gmUrl) {
    const hBtns = window.OnsenCatalogUI ? window.OnsenCatalogUI.buildMultiOtaActions(hotelsCtx(), h, h, sourceMeta, gmUrl) : [extBtn(h.booking_url, hBtn, "btn-primary"), ...(gmUrl ? [extBtn(gmUrl, "Google Maps 公共交通", "btn-secondary")] : [])];
    return [...flightButtons(f, false), ...hBtns, ...(window.TripPuzzleUI ? [window.TripPuzzleUI.makeComboBtn(puzzleCtx(), p)] : [])];
  }

  function renderHeroCombo(p) {
    const wrap = byId("featured-combo");
    clear(wrap);
    if (!p) return;
    const f = p.flight, h = p.hotel, tot = pkgTotal(p), sav = pkgSavings(p);
    const [aTxt, aCls] = alignBadge(p.date_alignment, h), [, , hBtn] = sourceMeta(h.primary_source), gmUrl = gmTransitUrl(h);
    const route = f.outbound_dest === f.return_origin ? `香港 ⇄ ${HUB_ZH[f.outbound_dest] || f.outbound_dest}` : `香港 → ${HUB_ZH[f.outbound_dest] || f.outbound_dest} / ${HUB_ZH[f.return_origin] || f.return_origin} → 香港`;
    const carrier = flightCarrierLine(f, false);
    wrap.appendChild(el("article", { className: "hero-card" }, [
      el("div", null, [
        stayPhotoNode(h, h.hotel_name, true),
        el("span", { className: "hero-kicker", textContent: "當前篩選最抵首選" }),
        el("h3", { className: "hero-title", textContent: `${locLabel(p.city, h)} · ${h.hotel_name}` }),
        el("div", { className: "tag-row" }, [
          el("span", { className: aCls, textContent: aTxt }), ...hotelTags(h, true),
          el("span", { className: f.baggage_included ? "tag tag-good" : "tag tag-warn", textContent: f.baggage_included ? "機票已包寄艙行李" : (state.includeBag ? "已計2件20kg行李估算" : "未計廉航寄艙行李") }),
        ]),
        el("p", { className: "card-meta", textContent: `航班：${route} (${carrier} · ${f.outbound_date} 至 ${f.return_date})` }),
        flightDetailNode(f),
        el("p", { className: "card-meta", textContent: `住宿：${h.checkin} 至 ${h.checkout} (${h.nights}晚) · ${cleanRoomShort(h.room_type)} · 評分 ${h.rating}` }),
        el("p", { className: "card-meta", textContent: transitLine(h) }),
        nearbySpotsNode(h),
      ]),
      el("div", { className: "hero-price-box" }, [
        el("div", null, [
          el("div", { className: "price-main-row" }, [el("span", { className: "price-unit", textContent: "4人機＋酒合共" }), el("span", { className: "price-big", textContent: money(tot) })]),
          el("div", { className: "price-sub-row" }, [el("span", null, `除開每人 ${money(tot / 4)}`), sav > 0 ? el("span", { className: "save-text", textContent: `比市面平 ${money(sav)}` }) : el("span", null, "實時格價")]),
          el("div", { className: "price-sub-row" }, [el("span", null, `4人機票 ${money(fltTotal(f))} + ${h.nights}晚酒店 ${money(h.post_coupon_total_hkd)}`)]),
        ]),
        el("div", { className: "card-actions" }, comboActions(p, f, h, hBtn, gmUrl)),
      ]),
    ]));
  }

  function dedupeCombos(sortedList) {
    const out = [], seen = new Set();
    const normFn = window.OnsenCatalogUI ? window.OnsenCatalogUI.normalizeName : (s) => String(s || "").trim().toLowerCase();
    sortedList.forEach((p) => {
      const h = p.hotel || {}, key = h.canonical_id || `${p.city}|${normFn(h.hotel_name)}`;
      if (!seen.has(key)) { seen.add(key); out.push(p); }
    });
    return out;
  }

  function renderCombos() {
    const [period, source, align, maxMin, onsenArea, meal, sortBy] = ["pkg-period", "pkg-source", "pkg-align", "pkg-transit", "pkg-onsen-area", "pkg-meal", "pkg-sort"].map((id) => byId(id).value);
    const fltBudget = byId("pkg-flt-budget") ? byId("pkg-flt-budget").value : "ALL";
    const htlBudget = byId("pkg-htl-budget") ? byId("pkg-htl-budget").value : "ALL";
    const safeOnly = Boolean(byId("pkg-school-safe") && byId("pkg-school-safe").checked);
    const enh = window.AppEnhancementsUI;
    const baseMatches = state.data.packages.filter((p) => {
      if (!p.flight || !p.hotel) return false;
      if (state.pkgCity !== "ALL" && p.city !== state.pkgCity) return false;
      if (state.pkgStay !== "ALL" && (p.hotel.stay_type || "city") !== state.pkgStay) return false;
      if (source !== "ALL" && p.hotel.primary_source !== source) return false;
      if (meal !== "ALL" && enh && enh.classifyMeal(p.hotel.room_type) !== meal) return false;
      if (enh && !enh.matchesFlightBudget(fltTotal(p.flight), fltBudget)) return false;
      if (enh && !enh.matchesHotelNightBudget(p.hotel.per_night_hkd, htlBudget)) return false;
      if (window.OnsenCatalogUI && !window.OnsenCatalogUI.matchesOnsenFilter(p.hotel, onsenArea)) return false;
      if (align === "EXACT" && p.date_alignment.status !== "exact_overlap") return false;
      if (align === "SPLIT" && p.date_alignment.status === "exact_overlap") return false;
      if (align === "NGO_TYO" && !isNgoTyoOj(p.flight)) return false;
      if (align === "NGO_KMQ" && !isNgoKmqOj(p.flight)) return false;
      if (align === "HOKURIKU" && !isHokurikuFlt(p.flight)) return false;
      if (align === "TW_AIRLINE" && window.FlightRefreshUI && !window.FlightRefreshUI.matchesAirlineFilter(p.flight, "TW_ALL")) return false;
      if (maxMin !== "ALL" && transitMins(p.hotel) > Number(maxMin)) return false;
      return matchFlightPeriod(p.flight, period);
    });
    const trapCount = baseMatches.filter((p) => !isSafeFlight(p.flight)).length;
    if (window.FlightRefreshUI) window.FlightRefreshUI.updateSchoolSafeCount(byId, "pkg-school-safe-wrap", "pkg-trap-count", trapCount, safeOnly);
    const filtered = safeOnly ? baseMatches.filter((p) => isSafeFlight(p.flight)) : baseMatches.slice();
    filtered.sort((a, b) => sortBy === "flt_asc" ? fltTotal(a.flight) - fltTotal(b.flight) || pkgTotal(a) - pkgTotal(b) : (sortBy === "price_asc" ? pkgTotal(a) - pkgTotal(b) : (sortBy === "save_desc" ? pkgSavings(b) - pkgSavings(a) : (sortBy === "transit_asc" ? transitMins(a.hotel) - transitMins(b.hotel) || b.package_value_score - a.package_value_score : b.package_value_score - a.package_value_score || pkgTotal(a) - pkgTotal(b)))));
    const list = dedupeCombos(filtered);
    if (period === "ALL" && source === "ALL" && align === "ALL" && maxMin === "ALL" && onsenArea === "ALL" && meal === "ALL" && htlBudget === "ALL" && state.pkgCity === "ALL" && state.pkgStay === "ALL") {
      const navC = byId("nav-count-combos");
      if (navC) navC.textContent = String(list.length);
    }
    const budNote = fltBudget !== "ALL" ? ` · 機票 ≤ ${money(Number(fltBudget))}` : "";
    byId("pkg-summary-text").textContent = `找到 ${list.length} 間不重複住宿的 2大2小 機＋酒最佳組合${budNote}`;
    byId("pkg-empty").hidden = list.length > 0;
    renderHeroCombo(list[0] || null);
    const grid = byId("combos-grid");
    clear(grid);
    const rest = list.slice(1);
    (state.pkgShowAll ? rest : rest.slice(0, 12)).forEach((p) => {
      const f = p.flight, h = p.hotel, tot = pkgTotal(p), sav = pkgSavings(p);
      const [aTxt, aCls] = alignBadge(p.date_alignment, h), [srcLbl, , hBtn] = sourceMeta(h.primary_source), gmUrl = gmTransitUrl(h);
      const carrier = flightCarrierLine(f, false);
      grid.appendChild(el("article", { className: "deal-card" }, [
        el("div", null, [
          stayPhotoNode(h, h.hotel_name, false),
          el("div", { className: "card-head" }, [el("span", { className: "tag tag-navy", textContent: locLabel(p.city, h) }), el("span", { className: aCls, textContent: aTxt })]),
          el("div", { className: "tag-row" }, hotelTags(h, true)),
          el("h3", { className: "card-title", textContent: h.hotel_name }),
          el("p", { className: "card-meta", textContent: `機票：${carrier} (${f.outbound_date} 至 ${f.return_date})` }),
          flightDetailNode(f),
          el("p", { className: "card-meta", textContent: `酒店：${h.checkin} 至 ${h.checkout} (${h.nights}晚 · ${srcLbl})` }),
          el("p", { className: "card-meta", textContent: transitLine(h) }),
          nearbySpotsNode(h),
        ]),
        el("div", { className: "price-panel" }, [
          el("div", { className: "price-main-row" }, [el("span", { className: "price-unit", textContent: "4人全包價" }), el("span", { className: "price-big", textContent: money(tot) })]),
          el("div", { className: "price-sub-row" }, [el("span", null, `人均 ${money(tot / 4)}`), sav > 0 ? el("span", { className: "save-text", textContent: `慳 ${money(sav)}` }) : el("span", null, `機 ${money(fltTotal(f))} + 酒 ${money(h.post_coupon_total_hkd)}`)]),
        ]),
        el("div", { className: "card-actions" }, comboActions(p, f, h, hBtn, gmUrl)),
      ]));
    });
    byId("pkg-more-wrap").hidden = rest.length <= 12;
    byId("pkg-more-btn").textContent = state.pkgShowAll ? "收起部分組合" : `顯示其餘 ${rest.length - 12} 個組合`;
  }

  function renderFlights() {
    const [period, type, stops, sortBy] = ["flt-period", "flt-type", "flt-stops", "flt-sort"].map((id) => byId(id).value);
    const airline = byId("flt-airline") ? byId("flt-airline").value : "ALL";
    const fltBudget = byId("flt-budget") ? byId("flt-budget").value : "ALL";
    const safeOnly = Boolean(byId("flt-school-safe") && byId("flt-school-safe").checked);
    const enh = window.AppEnhancementsUI;
    const noBudgetMatches = state.data.flights.filter((f) => {
      if (state.fltHub === "TYO" && !["NRT", "HND"].includes(f.outbound_dest) && !["NRT", "HND"].includes(f.return_origin)) return false;
      if (state.fltHub === "NGO_TYO" && !isNgoTyoOj(f)) return false;
      if (state.fltHub === "NGO_KMQ" && !isNgoKmqOj(f)) return false;
      if (state.fltHub === "HOKURIKU" && !isHokurikuFlt(f)) return false;
      if (state.fltHub === "OTHER" && !["TAK", "SDJ"].includes(f.outbound_dest) && !["TAK", "SDJ"].includes(f.return_origin)) return false;
      if (!["ALL", "TYO", "NGO_TYO", "NGO_KMQ", "HOKURIKU", "OTHER"].includes(state.fltHub) && f.outbound_dest !== state.fltHub && f.return_origin !== state.fltHub) return false;
      if (type !== "ALL" && f.trip_type !== type) return false;
      if (window.FlightRefreshUI && !window.FlightRefreshUI.matchesAirlineFilter(f, airline)) return false;
      if (window.FlightRefreshUI ? !window.FlightRefreshUI.matchesStopsFilter(f, stops) : (stops === "DIRECT" && (f.outbound_stops > 0 || f.return_stops > 0))) return false;
      return matchFlightPeriod(f, period);
    });
    const baseMatches = noBudgetMatches.filter((f) => !enh || enh.matchesFlightBudget(fltTotal(f), fltBudget));
    const overBudgetSafeCount = fltBudget !== "ALL" ? (safeOnly ? noBudgetMatches.filter(isSafeFlight) : noBudgetMatches).length - (safeOnly ? baseMatches.filter(isSafeFlight) : baseMatches).length : 0;
    const trapCount = baseMatches.filter((f) => !isSafeFlight(f)).length;
    if (window.FlightRefreshUI) window.FlightRefreshUI.updateSchoolSafeCount(byId, "flt-school-safe-wrap", "flt-trap-count", trapCount, safeOnly);
    const list = safeOnly ? baseMatches.filter(isSafeFlight) : baseMatches.slice();
    list.sort((a, b) => sortBy === "value" ? b.deep_value_score - a.deep_value_score || fltTotal(a) - fltTotal(b) : (sortBy === "disc_desc" ? b.discount_vs_median_pct - a.discount_vs_median_pct : fltTotal(a) - fltTotal(b)));
    state.lastFlights = list;
    if (window.TransitRoutesUI) window.TransitRoutesUI.renderFlightsChart(routesCtx(), list);
    if (state.fltHub === "ALL" && period === "ALL" && type === "ALL" && airline === "ALL" && stops === "ALL" && byId("nav-count-flights")) byId("nav-count-flights").textContent = String(list.length);
    const shown = list.slice(0, state.fltVisibleLimit || 60);
    const budTxt = fltBudget !== "ALL" ? `（預算上限 ≤ ${money(Number(fltBudget))}）` : " · 全部為 2大2小 (4人) 總價";
    const sumNode = byId("flt-summary-text");
    clear(sumNode);
    sumNode.appendChild(document.createTextNode(`找到 ${list.length} 個航班組合（現正顯示最平/最優頭 ${shown.length} 班）${budTxt}`));
    if (overBudgetSafeCount > 0 && byId("flt-budget")) {
      const unlockBtn = el("button", { type: "button", className: "chip-btn", style: "margin-left:8px", textContent: `🔓 另有 ${overBudgetSafeCount} 班 > ${money(Number(fltBudget))} 符合此日期/航空（一鍵顯示）` });
      unlockBtn.addEventListener("click", () => { byId("flt-budget").value = "ALL"; state.fltVisibleLimit = 60; renderFlights(); announce("已顯示全部預算航班"); });
      sumNode.appendChild(unlockBtn);
    }
    byId("flt-empty").hidden = list.length > 0;
    const grid = byId("flights-grid");
    clear(grid);
    shown.forEach((f) => {
      const tot = fltTotal(f), bag = Number(f.est_family_baggage_addon_hkd);
      const route = f.outbound_dest === f.return_origin ? `香港 HKG ⇄ ${HUB_ZH[f.outbound_dest] || f.outbound_dest}` : `香港 → ${HUB_ZH[f.outbound_dest] || f.outbound_dest} / ${HUB_ZH[f.return_origin] || f.return_origin} → 香港`;
      const carrier = flightCarrierLine(f, true);
      const stopTxt = f.outbound_stops === 0 && f.return_stops === 0 ? "直航" : `轉機 (${f.outbound_stops}站/${f.return_stops}站)`;
      grid.appendChild(el("article", { className: "deal-card" }, [
        el("div", null, [
          el("div", { className: "card-head" }, [
            el("span", { className: "tag tag-navy", textContent: TRIP_ZH[f.trip_type] || f.trip_type }),
            ...(isNgoTyoOj(f) ? [el("span", { className: "tag tag-jtb", textContent: "名古屋入·東京走" })] : []),
            ...(isNgoKmqOj(f) ? [el("span", { className: "tag tag-jtb", textContent: "名古屋↔小松順路" })] : []),
            ...(isHokurikuFlt(f) ? [el("span", { className: "tag tag-jalan", textContent: "🦀 北陸小松/富山" })] : []),
            el("span", { className: f.baggage_included ? "tag tag-good" : "tag tag-warn", textContent: f.baggage_included ? "已包寄艙行李" : (bag > 0 && state.includeBag ? `連行李估算 +${money(bag)}` : "廉航未包寄艙") }),
          ]),
          el("h3", { className: "card-title", textContent: route }),
          el("p", { className: "card-meta", textContent: `${carrier} · ${stopTxt} · ${f.nights}晚 (${f.outbound_duration} / ${f.return_duration})` }),
          flightDetailNode(f),
        ]),
        el("div", { className: "price-panel" }, [
          el("div", { className: "price-main-row" }, [el("span", { className: "price-unit", textContent: state.includeBag ? "4人連行李總價" : "4人淨機票價" }), el("span", { className: "price-big", textContent: money(tot) })]),
          el("div", { className: "price-sub-row" }, [el("span", null, `除開每人 ${money(tot / 4)}`), f.discount_vs_median_pct > 0 ? el("span", { className: "save-text", textContent: `比同線中位價平 ${f.discount_vs_median_pct}%` }) : el("span", null, `淨票價 ${money(f.total_4pax_base_hkd)}`)]),
        ]),
        el("div", { className: "card-actions" }, [...flightButtons(f, true), ...(window.TripPuzzleUI ? [window.TripPuzzleUI.makeFlightBtn(puzzleCtx(), f)] : [])]),
      ]));
    });
    if (byId("flt-more-wrap")) {
      byId("flt-more-wrap").hidden = shown.length >= list.length;
      if (byId("flt-more-btn")) byId("flt-more-btn").textContent = `顯示更多平機票 (+60班 · 餘 ${Math.max(0, list.length - shown.length)} 班)`;
      if (byId("flt-all-btn")) byId("flt-all-btn").textContent = `一次過顯示全部 ${list.length} 班`;
    }
  }

  function renderHotels() {
    const [source, period, maxMin, meal, sortBy] = ["htl-source", "htl-period", "htl-transit", "htl-meal", "htl-sort"].map((id) => byId(id).value);
    const htlBudget = byId("htl-budget") ? byId("htl-budget").value : "ALL";
    const q = byId("htl-search").value.trim().toLowerCase(), cat = window.OnsenCatalogUI, enh = window.AppEnhancementsUI, rows = [];
    state.data.hotels.forEach((h) => {
      if (state.htlCity !== "ALL" && h.city !== state.htlCity) return;
      if (state.htlStay !== "ALL" && (h.stay_type || "city") !== state.htlStay) return;
      if (cat && state.htlMacro !== "ALL" && cat.getMacroId(h) !== state.htlMacro) return;
      if (cat && state.htlArea !== "ALL" && cat.getAreaId(h) !== state.htlArea) return;
      if (maxMin !== "ALL" && transitMins(h) > Number(maxMin)) return;
      if (q && !(h._q || "").includes(q)) return;
      const active = cat ? cat.resolveHotelQuote(h, period, source, matchHotelPeriod) : ((source === "ALL" || h.primary_source === source) && matchHotelPeriod(h, period) ? h : null);
      if (active && (meal === "ALL" || !enh || enh.classifyMeal(active.room_type) === meal) && (!enh || enh.matchesHotelNightBudget(active.per_night_hkd, htlBudget))) rows.push({ base: h, active });
    });
    rows.sort((x, y) => sortBy === "night_asc" ? Number(x.active.per_night_hkd) - Number(y.active.per_night_hkd) : (sortBy === "save_desc" ? Number(y.active.savings_vs_benchmark_pct) - Number(x.active.savings_vs_benchmark_pct) : (sortBy === "rating_desc" ? Number(y.active.rating) - Number(x.active.rating) : (sortBy === "transit_asc" ? transitMins(x.active) - transitMins(y.active) || Number(y.active.deep_value_score) - Number(x.active.deep_value_score) : Number(y.active.deep_value_score) - Number(x.active.deep_value_score)))));
    const shown = rows.slice(0, state.htlVisibleLimit || 48);
    byId("htl-summary-text").textContent = `找到 ${rows.length} 間不重複親子住宿（現正顯示 ${shown.length} 間 · 零重複 · 全包 2大2小 費用）`;
    byId("htl-empty").hidden = rows.length > 0;
    const grid = byId("hotels-grid");
    clear(grid);
    shown.forEach(({ base, active }) => {
      const [srcLbl, srcCls, hBtn] = sourceMeta(active.primary_source), gmUrl = gmTransitUrl(base);
      const actions = cat ? cat.buildMultiOtaActions(hotelsCtx(), base, active, sourceMeta, gmUrl) : [extBtn(active.booking_url, hBtn, "btn-primary"), ...(gmUrl ? [extBtn(gmUrl, "Google Maps 公共交通", "btn-secondary")] : [])];
      if (window.TripPuzzleUI) actions.push(window.TripPuzzleUI.makeHotelBtn(puzzleCtx(), { ...base, ...active }));
      grid.appendChild(el("article", { className: "deal-card" }, [
        el("div", null, [
          stayPhotoNode(base, base.hotel_name, false),
          el("div", { className: "card-head" }, [el("span", { className: srcCls, textContent: srcLbl }), el("span", { className: "tag", textContent: `評分 ${base.rating} (${base.review_count}則)` })]),
          el("div", { className: "tag-row" }, hotelTags(base, false)),
          el("h3", { className: "card-title", textContent: base.hotel_name }),
          el("p", { className: "card-meta", textContent: `${locLabel(base.city, base)} · 入住 ${active.checkin} 至 ${active.checkout} (${active.nights}晚)` }),
          el("p", { className: "card-meta", textContent: cleanRoomShort(active.room_type) }),
          el("p", { className: "card-meta", textContent: transitLine(base) }),
          nearbySpotsNode(base),
        ]),
        el("div", { className: "price-panel" }, cat && cat.formatHotelPriceRows ? cat.formatHotelPriceRows(hotelsCtx(), active) : [
          el("div", { className: "price-main-row" }, [el("span", { className: "price-unit", textContent: "折後每晚均價" }), el("span", { className: "price-big", textContent: `${money(active.per_night_hkd)} / 晚` })]),
          el("div", { className: "price-sub-row" }, [el("span", null, `${active.nights}晚實付 ${money(active.post_coupon_total_hkd)}`)]),
        ]),
        el("div", { className: "card-actions" }, actions),
      ]));
    });
    if (cat) cat.renderHotelPagination(hotelsCtx(), rows.length, shown.length);
  }

  function renderCoupons() {
    const coupons = state.data.coupons || [], grid = byId("coupons-grid");
    if (!coupons.length || !grid) return;
    clear(grid);
    coupons.forEach((c) => grid.appendChild(el("article", { className: "coupon-card" }, [
      el("div", null, [
        el("div", { className: "card-head" }, [el("span", { className: "code-box", textContent: c.code }), el("span", { className: "tag tag-good", textContent: c.discount })]),
        el("h3", { className: "card-title", textContent: c.title }),
        el("p", { className: "card-meta", textContent: `有效期：${c.validity}` }),
        el("p", { className: "card-meta", textContent: `適用範圍：${c.scope}` }),
      ]),
      el("div", { className: "card-actions" }, [extBtn(c.source_url, "前往領取優惠", "btn-secondary")]),
    ])));
  }

  function wireChips(containerId, attr, onSelect) {
    const wrap = byId(containerId);
    if (!wrap) return;
    wrap.querySelectorAll(".chip-btn").forEach((btn) => btn.addEventListener("click", () => {
      wrap.querySelectorAll(".chip-btn").forEach((b) => b.classList.remove("is-active"));
      btn.classList.add("is-active");
      onSelect(btn.getAttribute(attr) || "ALL");
    }));
  }

  const resetChipGroup = (id) => { const w = byId(id); if (w) w.querySelectorAll(".chip-btn").forEach((b, i) => b.classList.toggle("is-active", i === 0)); };

  function jumpToHotelZone(pt) {
    if (window.LeafletMapUI && window.LeafletMapUI.exitFullscreen) window.LeafletMapUI.exitFullscreen();
    const cat = window.OnsenCatalogUI;
    const areaMeta = (pt.kind !== "city" && cat && cat.findAreaMeta) ? cat.findAreaMeta(state.data, pt.ikyu_area_id, pt.filter_query) : null;
    state.htlCity = areaMeta ? "ALL" : (pt.filter_city || "ALL");
    state.htlStay = pt.kind === "city" ? "city" : "onsen_scenic";
    state.htlMacro = areaMeta ? areaMeta.macro_id : "ALL";
    state.htlArea = areaMeta ? areaMeta.area_id : "ALL";
    state.htlVisibleLimit = 48;
    const cWrap = byId("htl-city-chips"); if (cWrap) cWrap.querySelectorAll(".chip-btn").forEach((b) => b.classList.toggle("is-active", b.getAttribute("data-city") === state.htlCity));
    const sWrap = byId("htl-stay-chips"); if (sWrap) sWrap.querySelectorAll(".chip-btn").forEach((b) => b.classList.toggle("is-active", b.getAttribute("data-stay") === state.htlStay));
    byId("htl-search").value = areaMeta ? "" : (pt.filter_query || "");
    if (cat) cat.renderOnsenNav(hotelsCtx());
    byId("tab-hotels").checked = true; renderTab("hotels"); window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const routesCtx = () => ({ state, byId, el, clear, money, fltTotal, flightButtons, matchFlightPeriod, wireChips, announce, jumpToHotelZone });
  const hotelsCtx = () => ({ state, byId, el, clear, money, announce, renderHotels });
  const puzzleCtx = () => ({ state, byId, el, clear, money, fltTotal, jumpToHotelZone, announce, refreshAllCards });
  const dirtyTabs = new Set(["combos", "routes", "flights", "hotels", "coupons", "puzzle"]);
  const activeTabId = () => (document.querySelector('input[name="main-tab"]:checked') || { id: "tab-combos" }).id.replace("tab-", "");

  function refreshAllCards() {
    ["combos", "routes", "flights", "hotels"].forEach((k) => dirtyTabs.add(k));
    const cur = activeTabId();
    if (cur === "routes" && window.TransitRoutesUI) window.TransitRoutesUI.renderMultiRoutes(routesCtx()); else if (cur !== "puzzle") renderTab(cur);
  }

  function renderTab(tabKey) {
    dirtyTabs.delete(tabKey);
    if (tabKey === "combos") renderCombos();
    else if (tabKey === "flights") renderFlights();
    else if (tabKey === "hotels") renderHotels();
    else if (tabKey === "coupons") renderCoupons();
    else if (tabKey === "puzzle" && window.TripPuzzleUI) window.TripPuzzleUI.render(puzzleCtx());
    else if (tabKey === "routes" && window.TransitRoutesUI) { window.TransitRoutesUI.renderRegionMap(routesCtx()); window.TransitRoutesUI.renderMultiRoutes(routesCtx()); window.TransitRoutesUI.renderYuruCampSpots(routesCtx()); }
  }

  function renderAll() {
    ["combos", "routes", "flights", "hotels", "coupons", "puzzle"].forEach((k) => dirtyTabs.add(k));
    renderTab(activeTabId());
    if (window.TripPuzzleUI) window.TripPuzzleUI.syncDock(puzzleCtx());
    const sched = window.requestIdleCallback || ((cb) => window.setTimeout(cb, 32));
    sched(() => { Array.from(dirtyTabs).forEach(renderTab); });
  }

  function setCurrency(curr) { state.currency = curr; [["curr-hkd", "HKD"], ["curr-jpy", "JPY"]].forEach(([id, code]) => { const on = curr === code; byId(id).classList.toggle("is-active", on); byId(id).setAttribute("aria-pressed", on ? "true" : "false"); }); renderAll(); }
  function resetSection(chipIds, selIds, sortId, sortVal, doneFn) { chipIds.forEach(resetChipGroup); selIds.forEach((id) => { byId(id).value = "ALL"; }); byId(sortId).value = sortVal; doneFn(); }

  function bindControls() {
    [
      ["pkg-city-chips", "data-city", (v) => { state.pkgCity = v; state.pkgShowAll = false; renderCombos(); announce("已更新套票城市篩選"); }],
      ["pkg-stay-chips", "data-stay", (v) => { state.pkgStay = v; state.pkgShowAll = false; renderCombos(); announce("已更新套票住宿類型篩選"); }],
      ["flt-city-chips", "data-hub", (v) => { state.fltHub = v; state.fltVisibleLimit = 60; renderFlights(); announce("已更新機票航點篩選"); }],
      ["htl-city-chips", "data-city", (v) => { state.htlCity = v; state.htlVisibleLimit = 48; renderHotels(); announce("已更新酒店城市篩選"); }],
      ["htl-stay-chips", "data-stay", (v) => { state.htlStay = v; state.htlVisibleLimit = 48; renderHotels(); announce("已更新酒店住宿類型篩選"); }],
    ].forEach(([id, attr, fn]) => wireChips(id, attr, fn));
    ["pkg-period", "pkg-source", "pkg-align", "pkg-transit", "pkg-onsen-area", "pkg-meal", "pkg-flt-budget", "pkg-htl-budget", "pkg-sort"].forEach((id) => { if (byId(id)) byId(id).addEventListener("change", () => { state.pkgShowAll = false; renderCombos(); }); });
    ["flt-period", "flt-type", "flt-airline", "flt-stops", "flt-budget", "flt-sort"].forEach((id) => { if (byId(id)) byId(id).addEventListener("change", () => { state.fltVisibleLimit = 60; renderFlights(); }); });
    if (byId("pkg-school-safe")) byId("pkg-school-safe").addEventListener("change", () => { state.pkgShowAll = false; renderCombos(); announce("已更新套票返學安全抵港篩選"); });
    if (byId("flt-school-safe")) byId("flt-school-safe").addEventListener("change", () => { state.fltVisibleLimit = 60; renderFlights(); announce("已更新機票返學安全抵港篩選"); });
    ["htl-source", "htl-period", "htl-transit", "htl-meal", "htl-budget", "htl-sort"].forEach((id) => { if (byId(id)) byId(id).addEventListener("change", () => { state.htlVisibleLimit = 48; renderHotels(); }); });
    byId("htl-onsen-area").addEventListener("change", (e) => { state.htlArea = e.target.value; state.htlVisibleLimit = 48; if (window.OnsenCatalogUI) { if (state.htlArea !== "ALL") window.OnsenCatalogUI.clearStaleCityAndSearch(hotelsCtx()); window.OnsenCatalogUI.renderOnsenNav(hotelsCtx()); } renderHotels(); });
    let htlSearchTimer = 0;
    byId("htl-search").addEventListener("input", () => { window.clearTimeout(htlSearchTimer); htlSearchTimer = window.setTimeout(() => { state.htlVisibleLimit = 48; renderHotels(); }, 100); });
    document.querySelectorAll('input[name="main-tab"]').forEach((rb) => rb.addEventListener("change", () => { const k = rb.id.replace("tab-", ""); if (dirtyTabs.has(k)) renderTab(k); if (window.TripPuzzleUI) window.TripPuzzleUI.syncDock(puzzleCtx()); }));
    byId("pkg-more-btn").addEventListener("click", () => { state.pkgShowAll = !state.pkgShowAll; renderCombos(); });
    if (byId("flt-more-btn")) byId("flt-more-btn").addEventListener("click", () => { state.fltVisibleLimit = (state.fltVisibleLimit || 60) + 60; renderFlights(); });
    if (byId("flt-all-btn")) byId("flt-all-btn").addEventListener("click", () => { state.fltVisibleLimit = Infinity; renderFlights(); });
    byId("htl-more-btn").addEventListener("click", () => { state.htlVisibleLimit += 48; renderHotels(); });
    byId("htl-all-btn").addEventListener("click", () => { state.htlVisibleLimit = Infinity; renderHotels(); });
    byId("htl-collapse-btn").addEventListener("click", () => { state.htlVisibleLimit = 48; renderHotels(); byId("hotels-grid").scrollIntoView({ behavior: "smooth", block: "start" }); });
    byId("pkg-reset").addEventListener("click", () => { state.pkgCity = "ALL"; state.pkgStay = "ALL"; state.pkgShowAll = false; if (byId("pkg-school-safe")) byId("pkg-school-safe").checked = true; resetSection(["pkg-city-chips", "pkg-stay-chips"], ["pkg-period", "pkg-source", "pkg-align", "pkg-transit", "pkg-onsen-area", "pkg-meal", "pkg-htl-budget"].filter((id) => Boolean(byId(id))), "pkg-sort", "flt_asc", () => { if (byId("pkg-flt-budget")) byId("pkg-flt-budget").value = "17000"; renderCombos(); }); });
    byId("flt-reset").addEventListener("click", () => { state.fltHub = "ALL"; state.fltVisibleLimit = 60; if (byId("flt-school-safe")) byId("flt-school-safe").checked = true; resetSection(["flt-city-chips"], ["flt-period", "flt-type", "flt-airline", "flt-stops"].filter((id) => Boolean(byId(id))), "flt-sort", "price_asc", () => { if (byId("flt-budget")) byId("flt-budget").value = "17000"; renderFlights(); }); });
    byId("htl-reset").addEventListener("click", () => { state.htlCity = "ALL"; state.htlStay = "ALL"; state.htlMacro = "ALL"; state.htlArea = "ALL"; state.htlVisibleLimit = 48; byId("htl-search").value = ""; if (window.OnsenCatalogUI) window.OnsenCatalogUI.renderOnsenNav(hotelsCtx()); resetSection(["htl-city-chips", "htl-stay-chips"], ["htl-source", "htl-period", "htl-transit", "htl-meal", "htl-budget", "htl-onsen-area"].filter((id) => Boolean(byId(id))), "htl-sort", "value", renderHotels); });
    if (window.TransitRoutesUI) window.TransitRoutesUI.wireEvents(routesCtx());
    byId("global-bag-toggle").addEventListener("change", (e) => { state.includeBag = Boolean(e.target.checked); renderAll(); });
    byId("curr-hkd").addEventListener("click", () => setCurrency("HKD"));
    byId("curr-jpy").addEventListener("click", () => setCurrency("JPY"));
    byId("retry-btn").addEventListener("click", () => window.location.reload());
    window.addEventListener("resize", () => { if (window.TransitRoutesUI) window.TransitRoutesUI.renderFlightsChart(routesCtx(), state.lastFlights.length ? state.lastFlights : state.data.flights.slice(0, 6)); });
  }

  function init() {
    const raw = window.DEALS_DATA;
    if (!raw || !raw.flights || !raw.hotels || !raw.packages) { byId("app-error").hidden = false; return; }
    if (window.AppEnhancementsUI) { window.AppEnhancementsUI.registerOfflineSw(); window.AppEnhancementsUI.indexDealsPayload(raw, state, byId); }
    if (window.OnsenCatalogUI) { window.OnsenCatalogUI.renderOnsenNav(hotelsCtx()); window.OnsenCatalogUI.populatePkgOnsenSelect(hotelsCtx()); }
    bindControls(); if (window.TripPuzzleUI) window.TripPuzzleUI.init(puzzleCtx());
    if (window.FlightRefreshUI) window.FlightRefreshUI.initRefreshController({ byId, getData: () => state.data, announce });
    if (/^https?:$/.test(window.location.protocol)) document.head.appendChild(el("link", { rel: "manifest", href: "/manifest.webmanifest" }));
    renderAll();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
