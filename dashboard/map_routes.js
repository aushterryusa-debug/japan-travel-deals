/* Route builder, URL date rewriter, Yuru Camp cards, and baggage comparison chart. */
(function () {
  "use strict";

  function addDays(iso, days) {
    const dt = new Date(`${iso}T00:00:00Z`);
    dt.setUTCDate(dt.getUTCDate() + Number(days || 0));
    return dt.toISOString().slice(0, 10);
  }

  function rewriteBookingUrl(rawUrl, src, ci, co, nights) {
    try {
      const u = new URL(String(rawUrl));
      const [y1, m1, d1] = ci.split("-");
      const [y2, m2, d2] = co.split("-");
      if (src === "Ikyu.com") {
        u.searchParams.set("adc", "1");
        u.searchParams.set("cid", `${y1}${m1}${d1}`);
        u.searchParams.set("cod", `${y2}${m2}${d2}`);
        u.searchParams.set("lc", String(nights));
        u.searchParams.set("si", "1");
        u.searchParams.delete("st");
        u.searchParams.delete("discsort");
      } else if (src === "JTB Japan") {
        u.searchParams.set("godate", `${y1}${m1}${d1}`);
        u.searchParams.set("staynight", String(nights));
      } else if (src === "Booking.com") {
        u.searchParams.set("checkin", ci);
        u.searchParams.set("checkout", co);
      } else if (src === "Jalan.net") {
        u.searchParams.set("stayYear", y1);
        u.searchParams.set("stayMonth", String(Number(m1)));
        u.searchParams.set("stayDay", String(Number(d1)));
        u.searchParams.set("stayCount", String(nights));
      } else {
        u.searchParams.set("f_nen1", y1); u.searchParams.set("f_tuki1", m1); u.searchParams.set("f_hi1", d1);
        u.searchParams.set("f_nen2", y2); u.searchParams.set("f_tuki2", m2); u.searchParams.set("f_hi2", d2);
      }
      return u.toString();
    } catch (_err) {
      return String(rawUrl || "#");
    }
  }

  function computeSplits(totalNights, mode) {
    if (totalNights <= 5) {
      if (mode === "city_more") return [1, 1, Math.max(1, totalNights - 2)];
      if (mode === "onsen_more") return [2, 2, Math.max(1, totalNights - 4)];
      return [2, 1, Math.max(1, totalNights - 3)];
    }
    if (mode === "city_more") return [2, 2, totalNights - 4];
    if (mode === "onsen_more") return [4, 4, Math.max(1, totalNights - 8)];
    return totalNights === 11 ? [3, 3, 5] : [3, 3, Math.max(2, totalNights - 6)];
  }

  function lastMileBadge(type) {
    if (window.LeafletMapUI) return window.LeafletMapUI.lastMileBadge(type);
    return ["🚉 鐵路/巴士接駁", "tag tag-navy"];
  }

  function stopBlock(ctx, idxLabel, h, ci, co, n) {
    const cat = window.OnsenCatalogUI, rq = cat && cat.resolveQuoteForDates ? cat.resolveQuoteForDates(h, ci, co, n) : null;
    const q = (rq && rq.quote) || h, subHkd = rq ? rq.subHkd : Number(h.per_night_hkd) * n;
    const src = q.primary_source || h.primary_source;
    const url = rewriteBookingUrl(q.booking_url || h.booking_url, src, ci, co, n);
    const link = ctx.el("a", { href: url, target: "_blank", rel: "noopener noreferrer", className: "btn-secondary", textContent: `${idxLabel}訂 ${n}晚` });
    const tr = h.transit || {};
    const [lmTxt, lmCls] = lastMileBadge(tr.last_mile_type);
    const SHORT = { "Ikyu.com": "一休", "JTB Japan": "JTB", "Jalan.net": "じゃらん", "Booking.com": "Booking.com" };
    const srcShort = SHORT[src] || "樂天";
    const gmUrl = tr.google_maps_transit_url || tr.google_maps_url;
    const gs = window.GallerySpotsUI;
    const photoNode = gs ? gs.buildStayPhotoNode({ item: h, title: h.hotel_name }) : null;
    const spotsNode = gs ? gs.buildNearbySpotsNode(h) : null;
    const rowChildren = [
      photoNode,
      ctx.el("div", { className: "route-stop-head" }, [
        ctx.el("span", null, `${idxLabel} · ${tr.zone_label_zh || h.city} (${n}晚 · ${ci.slice(5)}-${co.slice(5)})`),
        ctx.el("span", null, ctx.money(subHkd)),
      ]),
      ctx.el("div", { className: "route-stop-name", textContent: `${h.hotel_name} (${srcShort})` }),
      ctx.el("div", { className: "tag-row" }, [ctx.el("span", { className: lmCls, textContent: lmTxt })]),
      ctx.el("div", { className: "card-meta", textContent: tr.step3_last_mile_zh || (tr.from_city_route_zh ? `${tr.from_city_route_zh} · ${tr.last_mile_zh}` : "") }),
      spotsNode,
    ].filter(Boolean);
    if (gmUrl) {
      rowChildren.push(ctx.el("div", { className: "card-actions", style: "margin-top:6px" }, [
        ctx.el("a", { href: gmUrl, target: "_blank", rel: "noopener noreferrer", className: "btn-secondary", textContent: "Google Maps 公共交通" }),
      ]));
    }
    return { row: ctx.el("div", { className: "route-stop" }, rowChildren), link, subHkd };
  }

  function renderMultiRoutes(ctx) {
    const routes = (ctx.state.data && ctx.state.data.multi_onsen_routes) || [];
    const [reg, period, splitMode, maxLeg] = ["route-region", "route-period", "route-split", "route-max-leg"].map((id) => ctx.byId(id).value);
    const fltBud = ctx.byId("route-flt-budget") ? ctx.byId("route-flt-budget").value : "17000";
    const list = routes.filter((r) => {
      const f = ctx.state.flightMap[r.flight_id];
      if (fltBud !== "ALL" && f && ctx.fltTotal(f) > Number(fltBud)) return false;
      if (reg === "NGO_TYO" && !r.is_ngo_tyo) return false;
      if (reg !== "ALL" && reg !== "NGO_TYO" && r.region !== reg) return false;
      if (maxLeg !== "ALL" && Number(r.max_leg_mins) > Number(maxLeg)) return false;
      return ctx.matchFlightPeriod({ outbound_date: r.outbound_date, return_date: r.return_date }, period);
    });
    if (reg === "ALL" && period === "ALL" && maxLeg === "ALL" && ctx.byId("nav-count-routes")) ctx.byId("nav-count-routes").textContent = String(list.length);
    ctx.byId("routes-summary-text").textContent = `找到 ${list.length} 個「雙溫泉 ＋ 市區」免自駕 3 站行程 (點選下方按鈕即自動帶入對應入住日期)`;
    ctx.byId("routes-empty").hidden = list.length > 0;
    const grid = ctx.byId("routes-grid");
    ctx.clear(grid);

    list.slice(0, 18).forEach((r) => {
      const f = ctx.state.flightMap[r.flight_id];
      const h1 = ctx.state.hotelMap[r.hotel1_id], h2 = ctx.state.hotelMap[r.hotel2_id], h3 = ctx.state.hotelMap[r.hotel3_id];
      if (!f || !h1 || !h2 || !h3) return;
      const [n1, n2, n3] = computeSplits(r.total_nights, splitMode);
      const d0 = r.outbound_date, d1 = addDays(d0, n1), d2 = addDays(d1, n2), d3 = r.return_date;
      const b1 = stopBlock(ctx, "第1站 溫泉", h1, d0, d1, n1);
      const b2 = stopBlock(ctx, "第2站 溫泉", h2, d1, d2, n2);
      const b3 = stopBlock(ctx, "第3站 市區", h3, d2, d3, n3);
      const tot = ctx.fltTotal(f) + b1.subHkd + b2.subHkd + b3.subHkd;
      const badges = [ctx.el("span", { className: "tag tag-onsen", textContent: `雙溫泉＋市區 ${n1}+${n2}+${n3}=${r.total_nights}晚` })];
      if (r.is_ngo_tyo) badges.push(ctx.el("span", { className: "tag tag-jtb", textContent: "名古屋入·東京走" }));
      badges.push(ctx.el("span", { className: "tag tag-navy", textContent: `${d0} 至 ${d3}` }));
      grid.appendChild(ctx.el("article", { className: "deal-card" }, [
        ctx.el("div", null, [
          ctx.el("div", { className: "card-head" }, badges),
          ctx.el("h3", { className: "card-title", textContent: r.title_zh }),
          window.FlightRefreshUI
            ? window.FlightRefreshUI.buildFlightDetailBlock(ctx.el, f, { includeBag: ctx.state.includeBag, money: ctx.money })
            : ctx.el("p", { className: "card-meta", textContent: `去程 ${f.outbound_airline} (${f.outbound_dest}) / 回程 ${f.return_airline} (${f.return_origin})` }),
          ctx.el("div", { className: "route-stops" }, [
            b1.row,
            ctx.el("div", { className: "route-leg-transit", textContent: `轉車 1→2：${r.leg12_transit_zh}` }),
            b2.row,
            ctx.el("div", { className: "route-leg-transit", textContent: `轉車 2→3：${r.leg23_transit_zh}` }),
            b3.row,
          ]),
        ]),
        ctx.el("div", { className: "price-panel" }, [
          ctx.el("div", { className: "price-main-row" }, [ctx.el("span", { className: "price-unit", textContent: "4人機票＋3間酒店總計" }), ctx.el("span", { className: "price-big", textContent: ctx.money(tot) })]),
          ctx.el("div", { className: "price-sub-row" }, [ctx.el("span", null, `除開每人 ${ctx.money(tot / 4)}`), ctx.el("span", null, `機票 ${ctx.money(ctx.fltTotal(f))} + 住宿 ${ctx.money(tot - ctx.fltTotal(f))}`)]),
        ]),
        ctx.el("div", { className: "card-actions" }, [...ctx.flightButtons(f, false), b1.link, b2.link, b3.link, ...(window.TripPuzzleUI ? [window.TripPuzzleUI.makeRouteBtn(ctx, r, [n1, n2, n3])] : [])]),
      ]));
    });
  }

  let yuruFilter = "ALL";
  let yuruQuery = "";
  let yuruChipsSynced = false;

  const YURU_CHIP_LABELS = {
    ALL: "全部聖地",
    ONSEN: "♨️ 聖地溫泉",
    YAMANASHI: "🗻 山梨·身延·早川·富士五湖",
    SHIZUOKA_IZU: "🌊 靜岡·伊豆·大井川·濱名湖",
    NAGANO: "🏔️ 長野·信州·碓氷峠",
    CHUBU_TOKYO: "🏯 愛知·犬山·名古屋",
    WINTER_OK: "✅ 冬季免自駕直達",
  };

  function syncYuruChipCounts(ctx, spots) {
    if (yuruChipsSynced || !spots.length) return;
    yuruChipsSynced = true;
    const onsenCnt = spots.filter((s) => Boolean(s.has_onsen)).length;
    const sumEl = ctx.byId("yurucamp-summary");
    if (sumEl) {
      sumEl.textContent = `《搖曳露營△》全系列聖地巡禮大全：山梨・靜岡伊豆・大井川・濱名湖・長野・群馬・犬山 (第1-3季＋へやキャン＋電影版 ${spots.length} 大聖地 · 含 ${onsenCnt} 個登場溫泉)`;
    }
    const wrap = ctx.byId("yurucamp-chips");
    if (!wrap) return;
    wrap.querySelectorAll(".chip-btn[data-yuru]").forEach((btn) => {
      const key = btn.getAttribute("data-yuru") || "ALL";
      const base = YURU_CHIP_LABELS[key];
      if (!base) return;
      const cnt = key === "ALL" ? spots.length : (key === "ONSEN" ? onsenCnt : (key === "WINTER_OK" ? spots.filter((s) => Boolean(s.winter_ok)).length : spots.filter((s) => s.yuru_region === key).length));
      btn.textContent = `${base} (${cnt})`;
    });
  }

  function matchYuruFilter(s) {
    if (yuruFilter === "ONSEN" && !s.has_onsen) return false;
    if (yuruFilter === "WINTER_OK" && !s.winter_ok) return false;
    if (!["ALL", "ONSEN", "WINTER_OK"].includes(yuruFilter) && s.yuru_region !== yuruFilter) return false;
    if (!yuruQuery) return true;
    const hay = s._yq || (s._yq = `${s.title_zh} ${s.episode_zh} ${s.summary_zh} ${s.nearest_station_zh || ""} ${s.kind_zh}`.toLowerCase());
    return hay.includes(yuruQuery);
  }

  function buildYuruTransitBox(ctx, s) {
    const steps = [
      ["1. 幹線鐵路/高巴", s.step1_trunk_zh],
      ["2. 支線轉乘", s.step2_local_zh],
      ["3. 最後一程", s.step3_last_mile_zh || s.transit_zh],
    ].filter((pair) => pair[1]);
    if (!steps.length) return null;
    return ctx.el("div", { className: "transit-steps" }, steps.map(([num, txt]) => (
      ctx.el("div", { className: "transit-step" }, [
        ctx.el("span", { className: "transit-step-num", textContent: num }),
        ctx.el("span", { textContent: txt }),
      ])
    )));
  }

  function renderYuruCampSpots(ctx) {
    const spots = (ctx.state.data && ctx.state.data.yuru_camp_spots) || [];
    const grid = ctx.byId("yurucamp-grid");
    if (!grid || !spots.length) return;
    syncYuruChipCounts(ctx, spots);
    const filtered = spots.filter(matchYuruFilter);
    const onsenFiltered = filtered.filter((s) => Boolean(s.has_onsen)).length;
    const cntEl = ctx.byId("yurucamp-count");
    if (cntEl) cntEl.textContent = `顯示 ${filtered.length} / ${spots.length} 個《搖曳露營△》聖地（當前包含 ${onsenFiltered} 個溫泉聖地）`;
    ctx.clear(grid);
    filtered.forEach((s) => {
      const locateBtn = ctx.el("button", { type: "button", className: "btn-primary", textContent: "喺地圖定位此聖地" });
      locateBtn.addEventListener("click", () => { if (window.LeafletMapUI && window.LeafletMapUI.focusYuruSpot) window.LeafletMapUI.focusYuruSpot(ctx, s); });
      const jumpBtn = ctx.el("button", { type: "button", className: "btn-secondary", textContent: "睇附近過夜溫泉" });
      jumpBtn.addEventListener("click", () => ctx.jumpToHotelZone({ filter_city: s.filter_city, kind: "onsen", filter_query: s.filter_query || "", ikyu_area_id: s.ikyu_area_id || "" }));
      const pickBtn = window.PuzzleSpotsUI ? ctx.el("button", { type: "button", className: "btn-secondary puzzle-add-btn", textContent: "🧩 先揀此聖地搵酒店" }) : null;
      if (pickBtn) pickBtn.addEventListener("click", () => window.PuzzleSpotsUI.pickYuruSpot(ctx, s));
      const gmUrl = s.google_maps_transit_url || s.maps_url;
      const navUrl = s.navitime_url || "https://japantravel.navitime.com/en/area/jp/route/";
      const tags = [
        ctx.el("span", { className: "tag tag-yuru", textContent: s.kind_zh }),
        ctx.el("span", { className: s.winter_ok ? "tag tag-good" : "tag tag-warn", textContent: s.winter_ok ? "✅ 冬季免自駕可達" : "⚠️ 冬季封山 / 親子避雷" }),
      ];
      if (s.has_onsen) tags.push(ctx.el("span", { className: "tag tag-onsen", textContent: "♨️ 附設溫泉" }));
      const gs = window.GallerySpotsUI;
      const media = gs && gs.getSpotMedia ? gs.getSpotMedia(s.title_zh) : null;
      const reviewNode = gs && gs.buildSpotReviewBox && media ? gs.buildSpotReviewBox(media, true) : null;
      grid.appendChild(ctx.el("article", { className: "deal-card" }, [
        ctx.el("div", null, [
          gs ? gs.buildStayPhotoNode({ item: s, title: s.title_zh }) : null,
          ctx.el("div", { className: "card-head" }, tags),
          ctx.el("h4", { className: "card-title", textContent: s.title_zh }),
          ctx.el("p", { className: "card-meta" }, [ctx.el("strong", { textContent: s.episode_zh })]),
          ctx.el("p", { className: "card-meta", textContent: s.summary_zh }),
          s.nearest_station_zh ? ctx.el("p", { className: "card-meta", textContent: `最近車站：${s.nearest_station_zh}` }) : null,
          buildYuruTransitBox(ctx, s),
          s.navitime_hint_zh ? ctx.el("p", { className: "card-meta", textContent: s.navitime_hint_zh }) : null,
          reviewNode,
          gs ? gs.buildNearbySpotsNode(s) : null,
        ]),
        ctx.el("div", { className: "card-actions" }, [
          locateBtn, jumpBtn, pickBtn,
          ctx.el("a", { href: gmUrl, target: "_blank", rel: "noopener noreferrer", className: "btn-secondary", textContent: "Google Maps 公共交通" }),
          ctx.el("a", { href: navUrl, target: "_blank", rel: "noopener noreferrer", className: "btn-secondary", textContent: "NAVITIME 查詢" }),
        ].filter(Boolean)),
      ]));
    });
  }

  function renderRegionMap(ctx) {
    if (window.LeafletMapUI) window.LeafletMapUI.renderRegionMap(ctx);
    if (window.SkiOnsenMapUI) window.SkiOnsenMapUI.renderSkiCatalog(ctx);
  }

  function wireEvents(ctx) {
    ctx.wireChips("map-region-chips", "data-region", (v) => {
      ctx.state.mapRegion = v;
      if (window.LeafletMapUI) window.LeafletMapUI.clearSelection();
      renderRegionMap(ctx);
      ctx.announce("已切換地區實景地圖");
    });
    ctx.wireChips("yurucamp-chips", "data-yuru", (v) => {
      yuruFilter = v || "ALL";
      renderYuruCampSpots(ctx);
      ctx.announce("已更新搖曳露營聖地篩選");
    });
    const yqInput = ctx.byId("yurucamp-search");
    if (yqInput) {
      let yqTimer = 0;
      yqInput.addEventListener("input", () => {
        window.clearTimeout(yqTimer);
        yqTimer = window.setTimeout(() => {
          yuruQuery = yqInput.value.trim().toLowerCase();
          renderYuruCampSpots(ctx);
        }, 100);
      });
    }
    if (window.LeafletMapUI) window.LeafletMapUI.wireMapEvents(ctx);
    if (window.SkiOnsenMapUI) window.SkiOnsenMapUI.wireSkiEvents(ctx);
    ["route-region", "route-period", "route-split", "route-max-leg", "route-flt-budget"].forEach((id) => {
      if (ctx.byId(id)) ctx.byId(id).addEventListener("change", () => renderMultiRoutes(ctx));
    });
    ctx.byId("routes-reset").addEventListener("click", () => {
      ["route-region", "route-period", "route-max-leg"].forEach((id) => { ctx.byId(id).value = "ALL"; });
      if (ctx.byId("route-flt-budget")) ctx.byId("route-flt-budget").value = "17000";
      ctx.byId("route-split").value = "even";
      renderMultiRoutes(ctx);
    });
  }

  function renderFlightsChart(ctx, list) {
    const svg = ctx.byId("flights-chart");
    ctx.clear(svg);
    const top = list.slice(0, 6);
    const narrow = window.innerWidth <= 600;
    const vw = narrow ? 340 : 660;
    if (top.length === 0) {
      svg.setAttribute("viewBox", `0 0 ${vw} 50`);
      svg.appendChild(ctx.el("text", { x: 8, y: 30, fill: "#4B5563", "font-size": 13 }, "沒有符合條件的航班可供對比。"));
      return;
    }
    const rowH = narrow ? 46 : 36;
    svg.setAttribute("viewBox", `0 0 ${vw} ${10 + top.length * rowH}`);
    const maxV = Math.max(...top.map((d) => ctx.fltTotal(d)), 1000);
    const scale = narrow ? 230 : 250;
    top.forEach((d, i) => {
      const y = 8 + i * rowH;
      const base = Number(d.total_4pax_base_hkd), bag = ctx.state.includeBag ? Number(d.est_family_baggage_addon_hkd) : 0;
      const bw = Math.max(8, Math.round((base / maxV) * scale)), gw = bag > 0 ? Math.max(6, Math.round((bag / maxV) * scale)) : 0;
      const dest = d.outbound_dest === d.return_origin ? d.outbound_dest : `${d.outbound_dest}/${d.return_origin}`;
      const air = d.outbound_airline === d.return_airline ? d.outbound_airline : `${d.outbound_airline.split(" ")[0]}+${d.return_airline.split(" ")[0]}`;
      const dates = `${String(d.outbound_date).slice(5)}->${String(d.return_date).slice(5)}`;
      const fill = d.baggage_included ? "#14633A" : "#0F2D52";
      if (narrow) {
        svg.appendChild(ctx.el("text", { x: 2, y: y + 13, fill: "#14181F", "font-size": 12, "font-weight": 700 }, `${dest} ${air} (${dates}): ${ctx.money(base + bag)}`));
        svg.appendChild(ctx.el("rect", { x: 2, y: y + 18, width: bw, height: 15, rx: 3, fill }));
        if (gw > 0) svg.appendChild(ctx.el("rect", { x: 4 + bw, y: y + 18, width: gw, height: 15, rx: 3, fill: "#B83227" }));
      } else {
        svg.appendChild(ctx.el("text", { x: 4, y: y + 18, fill: "#14181F", "font-size": 12.5, "font-weight": 600 }, `${dest} · ${air} (${dates})`));
        svg.appendChild(ctx.el("rect", { x: 235, y: y + 4, width: bw, height: 20, rx: 3, fill }));
        if (gw > 0) svg.appendChild(ctx.el("rect", { x: 237 + bw, y: y + 4, width: gw, height: 20, rx: 3, fill: "#B83227" }));
        svg.appendChild(ctx.el("text", { x: 245 + bw + gw, y: y + 18, fill: "#14181F", "font-size": 12.5, "font-weight": 700 }, ctx.money(base + bag)));
      }
    });
  }

  window.TransitRoutesUI = { wireEvents, renderRegionMap, renderMultiRoutes, renderYuruCampSpots, renderFlightsChart, rewriteBookingUrl };
})();
