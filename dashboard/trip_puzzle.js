/* Interactive V1 Trip Puzzle Planner: Plan A/B, cascading nights, area swap, transit & map route. */
(function () {
  "use strict";

  const STORAGE_KEY = "jp_family_puzzle_v1", DEFAULT_START = "2026-12-23", DEFAULT_NIGHTS = 10;
  const CIRCLED = ["①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨", "⑩", "⑪", "⑫"];
  const STATUS_OPTS = [["planned", "計劃中"], ["booked", "✅ 已訂妥"], ["backup", "⭐ 候補"]];
  const OTA_SHORT = { "Ikyu.com": "一休", "Rakuten Travel JP": "樂天", "JTB Japan": "JTB", "Jalan.net": "じゃらん", "Booking.com": "Booking.com" };
  const HUB_CITIES = { NRT: ["Tokyo", "Nagano"], HND: ["Tokyo", "Nagano"], KIX: ["Osaka", "Kyoto"], NGO: ["Nagoya", "Nagano"], KMQ: ["Nagoya", "Kyoto", "Nagano"], TOY: ["Nagoya", "Nagano"], FUK: ["Fukuoka"], CTS: ["Sapporo"], OKA: ["Okinawa (Naha)"], TAK: ["Osaka", "Kyoto"], SDJ: ["Tokyo", "Nagano"] };
  const AIRPORTS = { HND: [35.5494, 139.7798], NRT: [35.772, 140.3929], KIX: [34.4347, 135.244], NGO: [34.8584, 136.8054], KMQ: [36.3946, 136.4065], TOY: [36.6483, 137.1875], FUK: [33.5859, 130.4507], CTS: [42.7752, 141.6923], OKA: [26.2048, 127.6458], TAK: [34.2142, 134.0156], SDJ: [38.1397, 140.917] };

  const blankPlan = () => ({ mode: "spot_first", flightId: null, customStart: DEFAULT_START, customNights: DEFAULT_NIGHTS, wishlistSpots: [], stops: [] });
  const pState = { activePlan: "A", plans: { A: blankPlan(), B: blankPlan() } };
  const ui = { ctx: null, routeLayer: null, routeActive: false, swapIdx: -1, swapTrg: null, swapBound: false };

  const clampN = (n) => Math.max(1, Math.min(21, Math.round(Number(n) || 1)));
  const mergeCtx = (c) => (ui.ctx ? { ...ui.ctx, ...c } : c);
  const activePlan = () => pState.plans[pState.activePlan] || pState.plans.A;
  const hotelKey = (h) => (h && (h.canonical_id || h.deal_id)) || "";
  const uniqStrs = (arr) => Array.from(new Set((Array.isArray(arr) ? arr : []).map((x) => String(x || "").trim()).filter(Boolean)));
  const rewriteUrl = (u, src, ci, co, n) => (window.TransitRoutesUI && window.TransitRoutesUI.rewriteBookingUrl ? window.TransitRoutesUI.rewriteBookingUrl(u, src, ci, co, n) : String(u || "#"));
  const mkLink = (ctx, href, cls, txt) => ctx.el("a", { href, target: "_blank", rel: "noopener noreferrer", className: cls, textContent: txt });

  const addDays = (iso, d) => { const dt = new Date(`${/^\d{4}-\d{2}-\d{2}$/.test(String(iso || "")) ? iso : DEFAULT_START}T00:00:00Z`); dt.setUTCDate(dt.getUTCDate() + Number(d || 0)); return dt.toISOString().slice(0, 10); };
  const mkBtn = (ctx, cls, txt, fn, attrs) => { const b = ctx.el("button", { type: "button", className: cls, textContent: txt, ...attrs }); b.addEventListener("click", fn); return b; };
  const goTab = (id) => { const t = document.getElementById(id); if (t) { t.checked = true; t.dispatchEvent(new Event("change")); window.scrollTo({ top: 0, behavior: "smooth" }); } };
  const b64Encode = (str) => { let bin = ""; new TextEncoder().encode(str).forEach((b) => { bin += String.fromCharCode(b); }); return window.btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
  const b64Decode = (b64u) => { const b64 = String(b64u).replace(/-/g, "+").replace(/_/g, "/") + "===".slice((String(b64u).length + 3) % 4); return new TextDecoder().decode(Uint8Array.from(window.atob(b64), (c) => c.charCodeAt(0))); };

  function sanitizePlan(raw, st) {
    const out = blankPlan(), valid = new Set(["planned", "booked", "backup"]);
    if (!raw || typeof raw !== "object") return out;
    out.mode = raw.mode === "hotel_first" ? "hotel_first" : "spot_first";
    out.wishlistSpots = uniqStrs(raw.wishlistSpots);
    if (raw.flightId && st.flightMap[raw.flightId]) out.flightId = String(raw.flightId);
    if (/^\d{4}-\d{2}-\d{2}$/.test(String(raw.customStart || ""))) out.customStart = raw.customStart;
    if (raw.customNights) out.customNights = clampN(raw.customNights);
    (Array.isArray(raw.stops) ? raw.stops : []).forEach((s) => {
      if (!s || !s.hotelId || !st.hotelMap[s.hotelId]) return;
      const custom = s.customNightHkd !== null && s.customNightHkd !== undefined && Number(s.customNightHkd) > 0 ? Number(s.customNightHkd) : null;
      const baseH = st.hotelMap[s.hotelId];
      const qObj = s.quoteDealId && st.hotelMap[s.quoteDealId];
      const qid = qObj && hotelKey(qObj) === hotelKey(baseH) ? String(s.quoteDealId) : null;
      out.stops.push({ hotelId: String(s.hotelId), quoteDealId: qid, nights: clampN(s.nights), status: valid.has(s.status) ? s.status : "planned", customNightHkd: custom, selectedSpots: uniqStrs(s.selectedSpots) });
    });
    return out;
  }

  function loadState(ctx) {
    let parsed = null;
    const hash = String(window.location.hash || "");
    if (hash.startsWith("#puzzle=")) { try { parsed = JSON.parse(b64Decode(hash.slice(8))); } catch (_e) { parsed = null; } }
    if (!parsed) { try { const raw = window.localStorage.getItem(STORAGE_KEY); if (raw) parsed = JSON.parse(raw); } catch (_e) { parsed = null; } }
    if (parsed && typeof parsed === "object" && parsed.plans) {
      pState.activePlan = parsed.activePlan === "B" ? "B" : "A";
      pState.plans.A = sanitizePlan(parsed.plans.A, ctx.state);
      pState.plans.B = sanitizePlan(parsed.plans.B, ctx.state);
      saveState();
    }
  }
  const saveState = () => { try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(pState)); return true; } catch (_e) { return false; } };
  const commit = (ctx, msg) => { const f = mergeCtx(ctx); saveState(); render(f); syncDock(f); if (f.refreshAllCards) f.refreshAllCards(); if (msg && f.announce) f.announce(msg); };

  function planMeta(ctx, key) {
    const plan = pState.plans[key] || blankPlan(), st = ctx.state, f = plan.flightId ? st.flightMap[plan.flightId] || null : null;
    const startDate = f ? String(f.outbound_date) : plan.customStart, totalNights = f ? Number(f.nights || clampN(plan.customNights)) : clampN(plan.customNights);
    let cursor = startDate, coveredNights = 0, hotelTotalHkd = 0;
    const stops = [], cat = window.OnsenCatalogUI, spotSet = new Set(plan.wishlistSpots || []);
    plan.stops.forEach((s) => {
      const h = st.hotelMap[s.hotelId];
      if (!h) return;
      const n = clampN(s.nights), ci = cursor, co = addDays(ci, n), qSrc = (s.quoteDealId && st.hotelMap[s.quoteDealId]) || h;
      const rq = cat && cat.resolveQuoteForDates ? cat.resolveQuoteForDates(qSrc, ci, co, n) : null;
      const quote = (rq && rq.quote) || qSrc, hasCust = s.customNightHkd !== null && s.customNightHkd > 0;
      const unitHkd = hasCust ? Number(s.customNightHkd) : (rq ? rq.unitHkd : Number(qSrc.per_night_hkd || 0));
      const subHkd = hasCust ? unitHkd * n : (rq ? rq.subHkd : unitHkd * n);
      (s.selectedSpots || []).forEach((sp) => spotSet.add(sp));
      cursor = co; coveredNights += n; hotelTotalHkd += subHkd;
      stops.push({ stop: s, hotel: h, quote, ci, co, nights: n, unitHkd, subHkd, isPeriodFallback: Boolean(!hasCust && rq && rq.isPeriodFallback), quotePeriodZh: (rq && rq.quotePeriodZh) || "" });
    });
    const flightTotalHkd = f ? Number(ctx.fltTotal ? ctx.fltTotal(f) : f.true_total_4pax_hkd) : 0;
    const lastCity = stops.length ? stops[stops.length - 1].hotel.city : "", retHub = f ? f.return_origin : "", allowed = HUB_CITIES[retHub];
    const airportWarn = f && stops.length && allowed && !allowed.includes(lastCity)
      ? `⚠️ 回程機場提示：最後一站喺「${lastCity}」，但回程機票從 ${retHub} 起飛，請預留跨區新幹線／國內線接駁或調整最後一站。` : "";
    return {
      plan, flight: f, startDate, totalNights, stops, coveredNights, hotelTotalHkd, flightTotalHkd, selectedSpotsCount: spotSet.size,
      total4PaxHkd: flightTotalHkd + hotelTotalHkd, gapNights: Math.max(0, totalNights - coveredNights),
      overflowNights: Math.max(0, coveredNights - totalNights), gapStart: addDays(startDate, coveredNights), gapEnd: addDays(startDate, totalNights), airportWarn,
    };
  }

  function gmDirUrl(ctx, baseUrl, orig, dest) {
    const sample = (ctx.state.data.hotels || []).find((x) => x.transit && x.transit.google_maps_transit_url);
    const tpl = baseUrl || (sample && sample.transit.google_maps_transit_url) || "";
    if (!tpl) return "";
    try { const u = new URL(String(tpl)); u.searchParams.set("origin", orig); u.searchParams.set("destination", dest); u.searchParams.set("travelmode", "transit"); return u.toString(); } catch (_e) { return String(tpl); }
  }
  function buildTransitLeg(ctx, label, text, gmUrl, navUrl) {
    const links = [...(gmUrl ? [mkLink(ctx, gmUrl, "pz-mini-link", "Google Maps 路線 ↗")] : []), mkLink(ctx, navUrl || "https://japantravel.navitime.com/en/area/jp/route/", "pz-mini-link", "NAVITIME ↗")];
    return ctx.el("div", { className: "pz-transit-leg" }, [ctx.el("span", null, `${label}：${text}`), ctx.el("div", { className: "pz-transit-links" }, links)]);
  }
  function interStopText(prevH, nextH) {
    const t1 = prevH.transit || {}, t2 = nextH.transit || {};
    if (t1.zone_id && t1.zone_id === t2.zone_id) return `同區短途移動（${t2.last_mile_zh || "步行或酒店接駁車"}）`;
    if (prevH.city === nextH.city) return `${t1.nearest_station_zh || prevH.city} 轉乘免自駕鐵路／巴士 → ${t2.from_city_route_zh || t2.nearest_station_zh}`;
    return `${t1.nearest_station_zh || prevH.city} 搭幹線鐵路／新幹線 → ${t2.step1_trunk_zh || t2.from_city_route_zh || nextH.city}`;
  }
  function copyShareLink(ctx, btn) {
    const hash = `#puzzle=${b64Encode(JSON.stringify(pState))}`, url = `${window.location.href.split("#")[0]}${hash}`;
    try { window.history.replaceState(null, "", hash); } catch (_e) { btn.dataset.shared = "1"; }
    const done = () => { btn.textContent = "✓ 已複製分享連結"; window.setTimeout(() => { btn.textContent = "📋 複製行程分享連結"; }, 2200); if (ctx.announce) ctx.announce("已複製行程拼圖分享連結"); };
    if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(url).then(done, done); return; }
    const ta = ctx.el("textarea", { style: "position:fixed;opacity:0" });
    ta.value = url; document.body.appendChild(ta); ta.select();
    try { document.execCommand("copy"); } catch (_e) { ta.value = ""; }
    document.body.removeChild(ta); done();
  }

  function buildPlanHeader(ctx, metaA, metaB) {
    const tabs = [["A", metaA], ["B", metaB]].map(([k, m]) => {
      const on = pState.activePlan === k;
      const b = mkBtn(ctx, `puzzle-plan-btn${on ? " is-active" : ""}`, "", () => { if (pState.activePlan !== k) { pState.activePlan = k; commit(ctx, `已切換至方案 ${k}`); } }, { "aria-pressed": on ? "true" : "false" });
      b.appendChild(ctx.el("span", { className: "puzzle-plan-btn-title", textContent: `方案 ${k}${on ? "（編輯中）" : ""}` }));
      b.appendChild(ctx.el("span", { className: "puzzle-plan-btn-sub", textContent: `${m.stops.length}站 · ${m.coveredNights}/${m.totalNights}晚 · 已排景點 ${m.selectedSpotsCount} 個 · 4人約 ${ctx.money(m.total4PaxHkd)}` }));
      return b;
    });
    const shareBtn = mkBtn(ctx, "btn-secondary", "📋 複製行程分享連結", () => copyShareLink(ctx, shareBtn));
    const cloneBtn = mkBtn(ctx, "btn-secondary", "📑 複製方案 A → B 對比", () => { pState.plans.B = sanitizePlan(JSON.parse(JSON.stringify(pState.plans.A)), ctx.state); pState.activePlan = "B"; commit(ctx, "已將方案 A 複製到方案 B 作對比"); });
    const mapBtn = mkBtn(ctx, "btn-primary", "🗺️ 喺地圖睇我的拼圖路線", () => showOnMap(ctx, pState.activePlan === "A" ? metaA : metaB));
    const clearBtn = mkBtn(ctx, "btn-secondary pz-btn-danger", "清空此方案", () => { pState.plans[pState.activePlan] = blankPlan(); clearMapRoute(); commit(ctx, `已清空方案 ${pState.activePlan}`); });
    const actions = [shareBtn, cloneBtn, mapBtn, ...(ui.routeActive ? [mkBtn(ctx, "btn-secondary pz-map-clear-btn", "清除拼圖路線", () => { clearMapRoute(); render(ctx); })] : []), clearBtn];
    const diff = metaA.total4PaxHkd - metaB.total4PaxHkd;
    const cmp = diff === 0 ? "方案 A 與方案 B 4人總預算相同" : (diff < 0 ? `方案 A 比方案 B 慳 ${ctx.money(Math.abs(diff))}` : `方案 B 比方案 A 慳 ${ctx.money(diff)}`);
    return ctx.el("div", { className: "puzzle-card" }, [
      ctx.el("div", { className: "puzzle-plan-bar" }, [ctx.el("div", { className: "puzzle-plan-tabs" }, tabs), ctx.el("div", { className: "puzzle-toolbar-actions" }, actions)]),
      ctx.el("div", { className: "puzzle-compare-banner" }, [
        ctx.el("span", null, `方案 A：${metaA.stops.length}站 · ${metaA.coveredNights}/${metaA.totalNights}晚 · ${metaA.selectedSpotsCount}景點 · ${ctx.money(metaA.total4PaxHkd)}`),
        ctx.el("span", null, `方案 B：${metaB.stops.length}站 · ${metaB.coveredNights}/${metaB.totalNights}晚 · ${metaB.selectedSpotsCount}景點 · ${ctx.money(metaB.total4PaxHkd)}`),
        ctx.el("strong", null, cmp),
      ]),
    ]);
  }

  function buildCustomDateRow(ctx, meta) {
    const startIn = ctx.el("input", { type: "date", id: "pz-custom-start", className: "pz-input", value: meta.startDate });
    startIn.addEventListener("change", () => { if (/^\d{4}-\d{2}-\d{2}$/.test(startIn.value)) { activePlan().customStart = startIn.value; commit(ctx, "已更新出發日期"); } });
    const nightsIn = ctx.el("input", { type: "number", id: "pz-custom-nights", className: "pz-input", min: 1, max: 21, value: meta.totalNights });
    nightsIn.addEventListener("change", () => { activePlan().customNights = clampN(nightsIn.value); commit(ctx, "已更新行程總晚數"); });
    return ctx.el("div", { className: "pz-date-grid" }, [
      ctx.el("div", { className: "field" }, [ctx.el("label", { for: "pz-custom-start", textContent: "出發日期 (未選機票自訂)" }), startIn]),
      ctx.el("div", { className: "field" }, [ctx.el("label", { for: "pz-custom-nights", textContent: "行程總晚數 (1-21晚)" }), nightsIn]),
      mkBtn(ctx, "btn-secondary", "去平機票分頁揀機票", () => goTab("tab-flights")),
    ]);
  }

  function buildFlightAndCoverage(ctx, meta) {
    const f = meta.flight, top = [];
    if (window.FlightRefreshUI && window.FlightRefreshUI.buildPuzzleFlightBox) {
      top.push(window.FlightRefreshUI.buildPuzzleFlightBox(ctx, meta, {
        mkBtn: (cls, txt, fn) => mkBtn(ctx, cls, txt, fn),
        onGoFlights: () => goTab("tab-flights"),
        onPickFlight: (fid) => { activePlan().flightId = fid; commit(ctx, fid ? "已套用拼圖航班" : "已移除拼圖機票，改為自訂日期"); },
        buildCustomDates: () => buildCustomDateRow(ctx, meta),
      }));
    } else if (f) {
      top.push(ctx.el("div", { className: "puzzle-plan-bar" }, [
        ctx.el("strong", null, `✈️ 已選機票：${f.outbound_dest} 入 · ${f.return_origin} 走 (${f.outbound_date} 至 ${f.return_date})`),
        mkBtn(ctx, "btn-secondary pz-btn-danger", "移除機票", () => { activePlan().flightId = null; commit(ctx, "已移除拼圖機票"); }),
      ]));
    } else {
      top.push(buildCustomDateRow(ctx, meta));
    }
    const segs = meta.stops.map((s, i) => ctx.el("div", { className: (s.hotel.stay_type || "city") === "onsen_scenic" ? "pz-seg pz-seg-onsen" : "pz-seg pz-seg-city", style: `flex:${s.nights} 1 0`, title: `第${i + 1}站 ${s.hotel.hotel_name} (${s.nights}晚)` }, `第${i + 1}站 ${s.nights}晚`));
    if (meta.gapNights > 0) segs.push(ctx.el("div", { className: "pz-seg pz-seg-empty", style: `flex:${meta.gapNights} 1 0` }, `空缺 ${meta.gapNights}晚`));
    top.push(ctx.el("div", { className: "pz-cov-head" }, [ctx.el("span", null, `已拼 ${meta.coveredNights} / ${meta.totalNights} 晚（總計 4人約 ${ctx.money(meta.total4PaxHkd)}）`), ctx.el("span", null, `機票 ${ctx.money(meta.flightTotalHkd)} ＋ 住宿 ${ctx.money(meta.hotelTotalHkd)}`)]));
    top.push(ctx.el("div", { className: "pz-cov-bar", role: "img", "aria-label": `已拼 ${meta.coveredNights} / ${meta.totalNights} 晚` }, segs));
    if (meta.gapNights > 0) top.push(ctx.el("div", { className: "pz-warn-box" }, [ctx.el("span", null, `⚠️ 尚欠 ${meta.gapNights} 晚未拼好：${meta.gapStart.slice(5)} 至 ${meta.gapEnd.slice(5)}`), mkBtn(ctx, "btn-secondary", "去找呢段住宿", () => {
      const hubCity = meta.flight && meta.flight.return_origin && HUB_CITIES[meta.flight.return_origin] ? HUB_CITIES[meta.flight.return_origin][0] : "ALL";
      if (ctx.jumpToHotelZone) ctx.jumpToHotelZone({ filter_city: hubCity, kind: hubCity === "ALL" ? "onsen" : "city", filter_query: "" });
      else goTab("tab-hotels");
    })]));
    else if (meta.overflowNights > 0) top.push(ctx.el("div", { className: "pz-warn-box" }, `⚠️ 已拼住宿多出 ${meta.overflowNights} 晚（共 ${meta.coveredNights} / ${meta.totalNights} 晚），請減少部分站點晚數。`));
    if (meta.airportWarn) top.push(ctx.el("div", { className: "pz-warn-box" }, meta.airportWarn));
    return ctx.el("div", { className: "puzzle-card" }, top);
  }

  function buildStopCard(ctx, item, idx, total) {
    const h = item.hotel, q = item.quote || h, s = item.stop, isOnsen = (h.stay_type || "city") === "onsen_scenic";
    const thumb = window.GallerySpotsUI ? window.GallerySpotsUI.buildStayPhotoNode({ item: h, title: h.hotel_name, showStrip: false }) : null;
    const src = q.primary_source || h.primary_source, srcLbl = OTA_SHORT[src] || "樂天旅遊";
    const swapBtn = mkBtn(ctx, "pz-step-btn", "🔄 換同區拼圖", () => openSwapDialog(ctx, idx, swapBtn));
    const stepper = [
      mkBtn(ctx, "pz-step-btn", "-1晚", () => { s.nights = clampN(s.nights - 1); commit(ctx, `第${idx + 1}站減至 ${s.nights} 晚`); }, { disabled: item.nights <= 1 ? "disabled" : null }),
      mkBtn(ctx, "pz-step-btn", "+1晚", () => { s.nights = clampN(s.nights + 1); commit(ctx, `第${idx + 1}站增至 ${s.nights} 晚`); }, { disabled: item.nights >= 21 ? "disabled" : null }),
      mkBtn(ctx, "pz-step-btn", "↑上移", () => { const a = activePlan().stops; [a[idx - 1], a[idx]] = [a[idx], a[idx - 1]]; commit(ctx, "已上移站點順序"); }, { disabled: idx === 0 ? "disabled" : null }),
      mkBtn(ctx, "pz-step-btn", "↓下移", () => { const a = activePlan().stops; [a[idx], a[idx + 1]] = [a[idx + 1], a[idx]]; commit(ctx, "已下移站點順序"); }, { disabled: idx >= total - 1 ? "disabled" : null }),
      swapBtn, mkBtn(ctx, "pz-step-btn pz-btn-danger", "移除", () => { activePlan().stops.splice(idx, 1); commit(ctx, `已移除 ${h.hotel_name}`); }),
    ];
    const selId = `pz-status-${idx}`, stSel = ctx.el("select", { id: selId, className: "pz-input" }, STATUS_OPTS.map(([v, t]) => ctx.el("option", { value: v, selected: s.status === v ? "selected" : null, textContent: t })));
    stSel.addEventListener("change", () => { s.status = stSel.value; commit(ctx, "已更新預訂狀態"); });
    const pId = `pz-price-${idx}`, pIn = ctx.el("input", { type: "number", id: pId, className: "pz-input", min: 0, step: 10, placeholder: `預設 HK$${Math.round(Number(q.per_night_hkd || item.unitHkd || 0))}`, value: s.customNightHkd !== null ? String(s.customNightHkd) : "" });
    pIn.addEventListener("change", () => { const v = Number(pIn.value); s.customNightHkd = pIn.value !== "" && v > 0 ? v : null; commit(ctx, "已更新每晚實價"); });
    const actions = [mkLink(ctx, rewriteUrl(q.booking_url || h.booking_url, src, item.ci, item.co, item.nights), "btn-primary", `驗房況及實價 (${item.nights}晚) ↗`)];
    (Array.isArray(h.ota_best_quotes) && h.ota_best_quotes.length > 1 ? h.ota_best_quotes : []).forEach((oq) => {
      if (oq && oq.booking_url && oq.primary_source !== src) actions.push(mkLink(ctx, rewriteUrl(oq.booking_url, oq.primary_source, item.ci, item.co, item.nights), "btn-ota", `${OTA_SHORT[oq.primary_source] || "OTA"} ${ctx.money(oq.per_night_hkd)}/晚 ↗`));
    });
    const tags = [ctx.el("span", { className: "tag tag-navy", textContent: `第${idx + 1}站` }), ctx.el("span", { className: isOnsen ? "tag tag-onsen" : "tag tag-city", textContent: h.ikyu_area_zh || h.scenic_area || h.city }), ctx.el("span", { className: "tag", textContent: srcLbl })];
    if (window.AppEnhancementsUI) tags.push(window.AppEnhancementsUI.mealBadge(ctx.el, q.room_type || h.room_type));
    if (item.isPeriodFallback) tags.push(ctx.el("span", { className: "tag tag-warn", textContent: `⚠️ 暫以${item.quotePeriodZh || "其他時段"}價估算` }));
    const spotsChk = window.PuzzleSpotsUI && window.PuzzleSpotsUI.buildStopSpotChecklist ? window.PuzzleSpotsUI.buildStopSpotChecklist(ctx, item, idx, (m) => commit(ctx, m)) : null;
    return ctx.el("article", { className: `pz-stop-card${isOnsen ? " is-onsen" : ""}` }, [
      ctx.el("div", { className: "pz-stop-top" }, [
        thumb ? ctx.el("div", { className: "pz-stop-thumb" }, [thumb]) : null,
        ctx.el("div", { className: "pz-stop-main" }, [
          ctx.el("div", { className: "tag-row" }, tags),
          ctx.el("h3", { className: "card-title", textContent: h.hotel_name }),
          ctx.el("div", { className: "pz-stop-dates", textContent: `${item.ci} → ${item.co} (${item.nights}晚) · ${ctx.money(item.unitHkd)}/晚 · 小計 ${ctx.money(item.subHkd)}` }),
          ctx.el("div", { className: "pz-stepper" }, stepper),
        ]),
      ].filter(Boolean)),
      spotsChk,
      ctx.el("div", { className: "pz-controls-grid" }, [ctx.el("div", { className: "field" }, [ctx.el("label", { for: selId, textContent: "預訂狀態" }), stSel]), ctx.el("div", { className: "field" }, [ctx.el("label", { for: pId, textContent: "每晚實價 (HK$, 留空用系統價)" }), pIn])]),
      ctx.el("div", { className: "card-actions" }, actions),
    ].filter(Boolean));
  }

  function applyPreset(ctx, mode) {
    const st = ctx.state, flights = st.data.flights || [], hotels = st.data.hotels || [], routes = st.data.multi_onsen_routes || [], plan = activePlan();
    if (mode === "chubu_hokuriku" && window.AppEnhancementsUI && window.AppEnhancementsUI.applyChubuPreset) {
      return window.AppEnhancementsUI.applyChubuPreset(ctx, plan, (m) => commit(ctx, m));
    }
    if (mode === "ngo_tyo") {
      const r = routes.filter((x) => x.is_ngo_tyo && st.flightMap[x.flight_id] && Number(st.flightMap[x.flight_id].true_total_4pax_hkd) <= 17000 && st.hotelMap[x.hotel1_id] && st.hotelMap[x.hotel2_id] && st.hotelMap[x.hotel3_id]).sort((a, b) => Number(st.flightMap[a.flight_id].true_total_4pax_hkd) - Number(st.flightMap[b.flight_id].true_total_4pax_hkd))[0]
        || routes.find((x) => x.is_ngo_tyo && st.flightMap[x.flight_id] && st.hotelMap[x.hotel1_id] && st.hotelMap[x.hotel2_id] && st.hotelMap[x.hotel3_id]);
      if (r) {
        const sp = Array.isArray(r.default_splits) ? r.default_splits : [2, 2, 1];
        plan.flightId = r.flight_id;
        plan.stops = [[r.hotel1_id, sp[0]], [r.hotel2_id, sp[1]], [r.hotel3_id, sp[2]]].map(([id, n]) => ({ hotelId: id, nights: clampN(n), status: "planned", customNightHkd: null }));
        return commit(ctx, "已載入「名古屋入·東京走 長野雙溫泉＋東京」拼圖");
      }
    }
    const flt = flights.filter((f) => ["NRT", "HND"].includes(f.outbound_dest) && ["NRT", "HND"].includes(f.return_origin) && Number(f.true_total_4pax_hkd) <= 17000).sort((a, b) => Number(a.true_total_4pax_hkd) - Number(b.true_total_4pax_hkd))[0]
      || flights.find((f) => ["NRT", "HND"].includes(f.outbound_dest) && ["NRT", "HND"].includes(f.return_origin)) || flights[0];
    const hak = hotels.find((h) => String(h.ikyu_area_id || "").startsWith("hakone_")) || hotels.find((h) => h.city === "Tokyo" && h.stay_type === "onsen_scenic");
    const izu = hotels.find((h) => ["atami", "ito_izukogen", "shuzenji_nakaizu", "shimoda_minamiizu"].includes(h.ikyu_area_id) && hotelKey(h) !== hotelKey(hak)) || hotels.find((h) => h.city === "Tokyo" && h.stay_type === "onsen_scenic" && hotelKey(h) !== hotelKey(hak));
    const cty = hotels.find((h) => h.city === "Tokyo" && (h.stay_type || "city") === "city") || hotels[0];
    const tot = flt ? Number(flt.nights || 10) : 10, n1 = Math.max(1, Math.floor(tot / 3)), n2 = Math.max(1, Math.floor(tot / 3)), n3 = Math.max(1, tot - n1 - n2);
    plan.flightId = flt ? flt.deal_id : null;
    plan.stops = [hak, izu, cty].filter(Boolean).map((h, i) => ({ hotelId: hotelKey(h), nights: [n1, n2, n3][i], status: "planned", customNightHkd: null }));
    commit(ctx, "已載入「東京箱根＋伊豆＋東京」拼圖");
  }

  function buildEmptyBox(ctx) {
    const mkPre = (t, s, m) => { const b = mkBtn(ctx, "pz-preset-btn", "", () => applyPreset(ctx, m)); b.appendChild(ctx.el("strong", null, t)); b.appendChild(ctx.el("span", { className: "card-meta", textContent: s })); return b; };
    return ctx.el("div", { className: "empty-state" }, [
      ctx.el("h3", null, "尚未加入任何行程拼圖"),
      ctx.el("p", null, "可於各分頁點擊「加入行程拼圖」，或一鍵載入下方親子推薦範本再自由加減晚數："),
      ctx.el("div", { className: "pz-presets-grid" }, [
        mkPre("🧩 預設 1：名古屋入·東京走 長野雙溫泉＋東京", "免走回頭路 · 一鍵載入機票＋3站住宿", "ngo_tyo"),
        mkPre("🧩 預設 2：東京箱根＋伊豆＋東京", "關東雙溫泉歎景＋市區購物 · 一鍵載入", "hakone_izu"),
        mkPre("🧩 預設 3：名古屋・飛驒高山白川鄉・北陸蘆原金澤", "中部北陸名勝＋雙溫泉 · 附白川鄉/恐龍博物館/名古屋城", "chubu_hokuriku"),
      ]),
    ]);
  }
  function findSwapCandidates(ctx, cur) {
    const curKey = hotelKey(cur), hotels = (ctx.state.data && ctx.state.data.hotels) || [], out = [], seen = new Set([curKey]);
    const pushSorted = (list) => list.sort((a, b) => Number(a.per_night_hkd) - Number(b.per_night_hkd)).forEach((h) => { if (out.length < 8) { seen.add(hotelKey(h)); out.push(h); } });
    pushSorted(hotels.filter((h) => !seen.has(hotelKey(h)) && h.ikyu_area_id && h.ikyu_area_id === cur.ikyu_area_id));
    if (out.length < 8) pushSorted(hotels.filter((h) => !seen.has(hotelKey(h)) && h.city === cur.city && (h.stay_type || "city") === (cur.stay_type || "city")));
    return out;
  }

  const closeSwapDialog = () => { const d = document.getElementById("puzzle-swap-dialog"); if (d && d.open) d.close(); };
  function openSwapDialog(ctx, idx, triggerEl) {
    const dlg = document.getElementById("puzzle-swap-dialog"), stop = activePlan().stops[idx], cur = stop && ctx.state.hotelMap[stop.hotelId];
    if (!dlg || !cur) return;
    ui.swapIdx = idx; ui.swapTrg = triggerEl || document.activeElement;
    if (!ui.swapBound) {
      ui.swapBound = true;
      dlg.addEventListener("click", (e) => { if (e.target === dlg) closeSwapDialog(); });
      dlg.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); closeSwapDialog(); } });
      dlg.addEventListener("close", () => { const t = ui.swapTrg; ui.swapTrg = null; if (t && t.focus && document.contains(t)) t.focus(); });
    }
    ctx.clear(dlg);
    const cands = findSwapCandidates(ctx, cur);
    const listEl = cands.length ? ctx.el("div", { className: "pz-swap-list" }, cands.map((h) => ctx.el("div", { className: "pz-swap-item" }, [
      h.photo_url ? ctx.el("img", { src: h.photo_url, alt: h.hotel_name, className: "pz-swap-img", width: 88, height: 56 }) : null,
      ctx.el("div", { className: "pz-swap-info" }, [ctx.el("div", { className: "pz-swap-name", textContent: h.hotel_name }), ctx.el("div", { className: "pz-swap-meta", textContent: `${h.ikyu_area_zh || h.city} · 評分 ${h.rating} · ${ctx.money(h.per_night_hkd)}/晚` })]),
      mkBtn(ctx, "btn-primary", "換入此拼圖", () => { const stp = activePlan().stops[ui.swapIdx]; stp.hotelId = hotelKey(h); stp.quoteDealId = null; stp.customNightHkd = null; closeSwapDialog(); commit(ctx, `已換入 ${h.hotel_name}`); }, { style: "flex:0 0 auto" }),
    ].filter(Boolean)))) : ctx.el("p", { className: "card-meta", textContent: "此分區暫無其他可替換住宿。" });
    dlg.appendChild(ctx.el("div", { className: "lightbox-shell" }, [ctx.el("div", { className: "lightbox-head" }, [ctx.el("h2", { id: "puzzle-swap-title", className: "lightbox-title", textContent: `換同區拼圖：${cur.ikyu_area_zh || cur.city}` }), mkBtn(ctx, "lightbox-btn", "關閉", closeSwapDialog)]), listEl]));
    if (!dlg.open) dlg.showModal();
  }
  function clearMapRoute() {
    if (ui.routeLayer) ui.routeLayer.clearLayers();
    ui.routeActive = false;
    const btn = document.getElementById("pz-map-toolbar-clear");
    if (btn && btn.parentNode) btn.parentNode.removeChild(btn);
  }

  function drawOverlayOnMap(ctx, meta) {
    const lm = window.LeafletMapUI, L = window.L, map = lm && lm.getMap ? lm.getMap() : null;
    if (!map || !L) return;
    if (!ui.routeLayer) ui.routeLayer = L.layerGroup().addTo(map);
    ui.routeLayer.clearLayers();
    const pts = [], bounds = L.latLngBounds([]);
    if (meta.flight && AIRPORTS[meta.flight.outbound_dest]) { const p = AIRPORTS[meta.flight.outbound_dest]; pts.push(p); bounds.extend(p); }
    meta.stops.forEach((s, idx) => {
      const tr = s.hotel.transit || {};
      if (!tr.lat || !tr.lng) return;
      const ll = [Number(tr.lat), Number(tr.lng)];
      pts.push(ll); bounds.extend(ll);
      const icon = L.divIcon({ className: "pz-map-pin", iconSize: [44, 44], iconAnchor: [22, 22], html: `<span class="pz-map-pin-badge">${CIRCLED[idx] || idx + 1}</span>` });
      L.marker(ll, { icon, title: `第${idx + 1}站 ${s.hotel.hotel_name}`, zIndexOffset: 600 }).bindTooltip(`第${idx + 1}站：${s.hotel.hotel_name} (${s.ci.slice(5)}-${s.co.slice(5)})`, { direction: "top" }).addTo(ui.routeLayer);
    });
    if (meta.flight && AIRPORTS[meta.flight.return_origin]) { const p = AIRPORTS[meta.flight.return_origin]; pts.push(p); bounds.extend(p); }
    if (window.AppEnhancementsUI && window.AppEnhancementsUI.plotPuzzleSpotsOnLayer) window.AppEnhancementsUI.plotPuzzleSpotsOnLayer(L, ui.routeLayer, bounds, ctx.state.data, activePlan());
    if (pts.length >= 2) L.polyline(pts, { color: "#B83227", weight: 4, opacity: 0.95, dashArray: "10, 8" }).addTo(ui.routeLayer);
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [44, 44], maxZoom: 10, animate: false });
    ui.routeActive = true;
    const tb = document.querySelector("#map-card .map-toolbar");
    if (tb && !document.getElementById("pz-map-toolbar-clear")) tb.appendChild(mkBtn(ctx, "chip-btn pz-map-clear-btn", "清除拼圖路線", () => { clearMapRoute(); render(ctx); }, { id: "pz-map-toolbar-clear" }));
  }

  function showOnMap(ctx, meta) {
    if (!meta.stops.length && !meta.flight) { if (ctx.announce) ctx.announce("請先加入至少一站住宿再在地圖查看"); return; }
    const regs = Array.from(new Set(meta.stops.map((s) => (s.hotel.transit && s.hotel.transit.region_id) || "").filter(Boolean)));
    ctx.state.mapRegion = regs.length === 1 ? regs[0] : "ALL_JAPAN";
    const cw = ctx.byId("map-region-chips");
    if (cw) cw.querySelectorAll(".chip-btn").forEach((b) => b.classList.toggle("is-active", b.getAttribute("data-region") === ctx.state.mapRegion));
    goTab("tab-routes");
    if (window.LeafletMapUI) window.LeafletMapUI.renderRegionMap(ctx);
    window.setTimeout(() => { drawOverlayOnMap(ctx, meta); const m = ctx.byId("map-card"); if (m) m.scrollIntoView({ behavior: "smooth", block: "start" }); }, 100);
    if (ctx.announce) ctx.announce("已在地圖繪製你的行程拼圖路線");
  }

  function render(rawCtx) {
    const ctx = mergeCtx(rawCtx), root = ctx.byId("puzzle-root") || ctx.byId("panel-puzzle");
    if (!root || !ctx.state || !ctx.state.data) return;
    ctx.clear(root);
    const metaA = planMeta(ctx, "A"), metaB = planMeta(ctx, "B"), cur = pState.activePlan === "A" ? metaA : metaB;
    const nodes = [buildPlanHeader(ctx, metaA, metaB), buildFlightAndCoverage(ctx, cur)];
    if (window.PuzzleSpotsUI && window.PuzzleSpotsUI.buildWorkbench) nodes.push(window.PuzzleSpotsUI.buildWorkbench(ctx, cur, activePlan(), (m) => commit(ctx, m)));
    if (!cur.stops.length) nodes.push(buildEmptyBox(ctx));
    else {
      const list = ctx.el("div", { className: "pz-stops-list" });
      if (cur.flight) {
        const h1 = cur.stops[0].hotel, tr1 = h1.transit || {}, air = AIRPORTS[cur.flight.outbound_dest];
        list.appendChild(buildTransitLeg(ctx, `✈️ ${cur.flight.outbound_dest} 抵埗 → 第1站`, tr1.from_airport_route_zh || tr1.step1_trunk_zh || "機場鐵路／巴士前往", gmDirUrl(ctx, tr1.google_maps_transit_url, air ? `${air[0]},${air[1]}` : cur.flight.outbound_dest, tr1.lat && tr1.lng ? `${tr1.lat},${tr1.lng}` : h1.hotel_name), tr1.navitime_url));
      }
      cur.stops.forEach((item, idx) => {
        list.appendChild(buildStopCard(ctx, item, idx, cur.stops.length));
        if (idx < cur.stops.length - 1) {
          const nxt = cur.stops[idx + 1].hotel, t1 = item.hotel.transit || {}, t2 = nxt.transit || {};
          list.appendChild(buildTransitLeg(ctx, `🚄 第${idx + 1}站 → 第${idx + 2}站`, interStopText(item.hotel, nxt), gmDirUrl(ctx, t2.google_maps_transit_url || t1.google_maps_transit_url, t1.lat && t1.lng ? `${t1.lat},${t1.lng}` : item.hotel.hotel_name, t2.lat && t2.lng ? `${t2.lat},${t2.lng}` : nxt.hotel_name), t2.navitime_url));
        }
      });
      if (cur.flight) {
        const lastH = cur.stops[cur.stops.length - 1].hotel, trL = lastH.transit || {}, air = AIRPORTS[cur.flight.return_origin];
        list.appendChild(buildTransitLeg(ctx, `✈️ 最後一站 → ${cur.flight.return_origin} 回程`, trL.from_airport_route_zh || "鐵路／利木津巴士前往機場", gmDirUrl(ctx, trL.google_maps_transit_url, trL.lat && trL.lng ? `${trL.lat},${trL.lng}` : lastH.hotel_name, air ? `${air[0]},${air[1]}` : cur.flight.return_origin), trL.navitime_url));
      }
      nodes.push(list);
    }
    root.appendChild(ctx.el("div", { className: "puzzle-shell" }, nodes));
  }

  function syncDock(rawCtx) {
    const ctx = mergeCtx(rawCtx), meta = ctx && ctx.state && ctx.state.data ? planMeta(ctx, pState.activePlan) : { flight: null, stops: [], coveredNights: 0, totalNights: 10, total4PaxHkd: 0 };
    const badge = document.getElementById("nav-count-puzzle");
    if (badge) badge.textContent = String(meta.stops.length);
    const dock = document.getElementById("puzzle-dock");
    if (!dock) return;
    const pTab = document.getElementById("tab-puzzle"), visible = Boolean((meta.flight || meta.stops.length > 0) && !(pTab && pTab.checked) && !document.body.classList.contains("has-map-fullscreen"));
    dock.hidden = !visible;
    document.body.classList.toggle("has-puzzle-dock", visible);
    if (!visible || !ctx.clear || !ctx.el) return;
    ctx.clear(dock);
    dock.appendChild(ctx.el("div", { className: "puzzle-dock-inner" }, [
      ctx.el("span", { className: "puzzle-dock-text", textContent: `🧩 ${meta.flight ? "已選機票" : "自訂"} · ${meta.stops.length}站 ${meta.coveredNights}/${meta.totalNights}晚 · ${ctx.money(meta.total4PaxHkd)}` }),
      mkBtn(ctx, "puzzle-dock-btn", "打開拼圖", () => { if (window.LeafletMapUI && window.LeafletMapUI.exitFullscreen) window.LeafletMapUI.exitFullscreen(); goTab("tab-puzzle"); }),
    ]));
  }

  function makeFlightBtn(rawCtx, f) {
    const ctx = mergeCtx(rawCtx), on = activePlan().flightId === f.deal_id;
    return mkBtn(ctx, `btn-secondary puzzle-add-btn${on ? " is-in-puzzle" : ""}`, on ? `✓ 已選為方案${pState.activePlan}機票` : `🧩 設為方案${pState.activePlan}機票`, () => {
      const plan = activePlan();
      plan.flightId = plan.flightId === f.deal_id ? null : f.deal_id;
      commit(ctx, plan.flightId ? `已設定方案${pState.activePlan}機票` : "已取消拼圖機票");
    }, { "aria-pressed": on ? "true" : "false" });
  }
  function makeHotelBtn(rawCtx, h) {
    const ctx = mergeCtx(rawCtx), k = hotelKey(h), idx = activePlan().stops.findIndex((s) => hotelKey(ctx.state.hotelMap[s.hotelId]) === k);
    return mkBtn(ctx, `btn-secondary puzzle-add-btn${idx >= 0 ? " is-in-puzzle" : ""}`, idx >= 0 ? `✓ 已入拼圖（第${idx + 1}站）` : "🧩 加入行程拼圖", () => {
      const plan = activePlan(), cur = plan.stops.findIndex((s) => hotelKey(ctx.state.hotelMap[s.hotelId]) === k);
      if (cur >= 0) { plan.stops.splice(cur, 1); commit(ctx, `已從拼圖移除 ${h.hotel_name}`); }
      else { plan.stops.push({ hotelId: h.deal_id || k, quoteDealId: h.deal_id || null, nights: clampN(h.nights || 2), status: "planned", customNightHkd: null, selectedSpots: [] }); commit(ctx, `已將 ${h.hotel_name} 加入方案${pState.activePlan}拼圖`); }
    }, { "aria-pressed": idx >= 0 ? "true" : "false" });
  }
  function makeComboBtn(rawCtx, p) {
    const ctx = mergeCtx(rawCtx), plan = activePlan(), hKey = hotelKey(p.hotel);
    const on = plan.flightId === p.flight.deal_id && plan.stops.some((s) => hotelKey(ctx.state.hotelMap[s.hotelId]) === hKey);
    return mkBtn(ctx, `btn-secondary puzzle-add-btn${on ? " is-in-puzzle" : ""}`, on ? `✓ 已在方案${pState.activePlan}拼圖` : "🧩 用此機＋酒開始拼圖", () => {
      const cur = activePlan();
      cur.flightId = p.flight.deal_id;
      cur.stops = [{ hotelId: p.hotel.deal_id || hKey, quoteDealId: p.hotel.deal_id || null, nights: clampN(p.hotel.nights || 2), status: "planned", customNightHkd: null, selectedSpots: [] }];
      commit(ctx, `已將此機＋酒套票加入方案${pState.activePlan}拼圖`);
    }, { "aria-pressed": on ? "true" : "false" });
  }
  function makeRouteBtn(rawCtx, r, splits) {
    const ctx = mergeCtx(rawCtx);
    return mkBtn(ctx, "btn-secondary puzzle-add-btn", "🧩 載入此 3 站路線到拼圖", () => {
      const plan = activePlan(), sp = Array.isArray(splits) && splits.length === 3 ? splits : (r.default_splits || [2, 2, 1]);
      plan.flightId = r.flight_id || null;
      plan.stops = [[r.hotel1_id, sp[0]], [r.hotel2_id, sp[1]], [r.hotel3_id, sp[2]]].filter(([id]) => Boolean(id && ctx.state.hotelMap[id]))
        .map(([id, n]) => ({ hotelId: id, quoteDealId: id, nights: clampN(n), status: "planned", customNightHkd: null, selectedSpots: [] }));
      commit(ctx, `已載入「${r.title_zh}」至方案${pState.activePlan}`);
      goTab("tab-puzzle");
    });
  }

  function openIfHash(ctx) {
    if (String(window.location.hash || "").startsWith("#puzzle=")) {
      loadState(ctx); render(ctx); syncDock(ctx); saveState(); goTab("tab-puzzle");
    }
  }
  function init(ctx) {
    ui.ctx = ctx; loadState(ctx); render(ctx); syncDock(ctx);
    if (String(window.location.hash || "").startsWith("#puzzle=")) { saveState(); goTab("tab-puzzle"); }
    window.addEventListener("hashchange", () => openIfHash(ctx));
  }
  window.TripPuzzleUI = { init, render, syncDock, makeFlightBtn, makeHotelBtn, makeComboBtn, makeRouteBtn, getCtx: () => ui.ctx, getActivePlan: activePlan, commitPlan: (msg) => commit(ui.ctx, msg) };
})();
