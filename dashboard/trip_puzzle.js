/* Plan A/B, dated hotel stays, and transit routes. */
(function () {
  "use strict";

  const STORAGE_KEY = "jp_family_puzzle_v1", DEFAULT_START = "2026-12-23", DEFAULT_NIGHTS = 10;
  const CIRCLED = ["①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨", "⑩", "⑪", "⑫"];
  const STATUS_OPTS = [["planned", "計劃中"], ["booked", "✅ 已訂妥"], ["backup", "⭐ 候補"]];
  const OTA_SHORT = { "Ikyu.com": "一休", "Rakuten Travel JP": "樂天", "JTB Japan": "JTB", "Jalan.net": "じゃらん", "Booking.com": "Booking.com" };
  const HUB_CITIES = { NRT: ["Tokyo", "Nagano"], HND: ["Tokyo", "Nagano"], KIX: ["Osaka", "Kyoto"], NGO: ["Nagoya", "Nagano"], KMQ: ["Nagoya", "Kyoto", "Nagano"], TOY: ["Nagoya", "Nagano"], FUK: ["Fukuoka"], CTS: ["Sapporo"], OKA: ["Okinawa (Naha)"], TAK: ["Osaka", "Kyoto"], SDJ: ["Tokyo", "Nagano"] };
  const AIRPORTS = { HND: [35.5494, 139.7798], NRT: [35.772, 140.3929], KIX: [34.4347, 135.244], NGO: [34.8584, 136.8054], KMQ: [36.3946, 136.4065], TOY: [36.6483, 137.1875], FUK: [33.5859, 130.4507], CTS: [42.7752, 141.6923], OKA: [26.2048, 127.6458], TAK: [34.2142, 134.0156], SDJ: [38.1397, 140.917] };

  const math = window.TripQuoteMath;
  const blankPlan = () => ({ mode: "spot_first", flightId: null, flightDates: null, customStart: DEFAULT_START, customNights: DEFAULT_NIGHTS, manualFlightHkd: null, wishlistSpots: [], stops: [] });
  const pState = { activePlan: "A", plans: { A: blankPlan(), B: blankPlan() } };
  const ui = { ctx: null, routeLayer: null, routeActive: false, swapIdx: -1, swapTrg: null, swapBound: false };

  const clampN = (n) => Math.max(1, Math.min(21, Math.round(Number(n) || 1)));
  const mergeCtx = (c) => (ui.ctx ? { ...ui.ctx, ...c } : c);
  const activePlan = () => pState.plans[pState.activePlan] || pState.plans.A;
  const hotelKey = (h) => (h && (h.canonical_id || h.deal_id)) || "";
  const uniqStrs = (arr) => Array.from(new Set((Array.isArray(arr) ? arr : []).map((x) => String(x || "").trim()).filter(Boolean)));
  const rewriteUrl = (u, src, ci, co, n) => (window.TransitRoutesUI && window.TransitRoutesUI.rewriteBookingUrl ? window.TransitRoutesUI.rewriteBookingUrl(u, src, ci, co, n) : String(u || "#"));
  const mkLink = (ctx, href, cls, txt) => ctx.el("a", { href, target: "_blank", rel: "noopener noreferrer", className: cls, textContent: txt });
  const cleanAmount = (raw) => Number(raw) > 0 && Number.isFinite(Number(raw)) ? Number(raw) : null;
  const safeDate = (raw) => Number.isFinite(math.dayNumber(raw)) ? raw : "";
  const clearFlight = (plan) => { plan.flightId = null; plan.flightDates = null; };
  const setFlight = (plan, flight) => { plan.flightId = flight.deal_id; plan.flightDates = math.japanDates(flight); };

  const addDays = (iso, d) => math.addDays(safeDate(iso) || DEFAULT_START, d);
  const mkBtn = (ctx, cls, txt, fn, attrs) => { const b = ctx.el("button", { type: "button", className: cls, textContent: txt, ...attrs }); b.addEventListener("click", fn); return b; };
  const goTab = (id) => { const t = document.getElementById(id); if (t) { t.checked = true; t.dispatchEvent(new Event("change")); window.scrollTo({ top: 0, behavior: "smooth" }); } };
  const b64Encode = (str) => { let bin = ""; new TextEncoder().encode(str).forEach((b) => { bin += String.fromCharCode(b); }); return window.btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
  const b64Decode = (b64u) => { const b64 = String(b64u).replace(/-/g, "+").replace(/_/g, "/") + "===".slice((String(b64u).length + 3) % 4); return new TextDecoder().decode(Uint8Array.from(window.atob(b64), (c) => c.charCodeAt(0))); };

  function sanitizePlan(raw, st) {
    const out = blankPlan(), valid = new Set(["planned", "booked", "backup"]);
    if (!raw || typeof raw !== "object") return out;
    out.mode = raw.mode === "hotel_first" ? "hotel_first" : "spot_first";
    out.wishlistSpots = uniqStrs(raw.wishlistSpots);
    if (raw.flightId) out.flightId = String(raw.flightId);
    if (raw.flightDates && math.nightCount(raw.flightDates.start, raw.flightDates.end) <= 31
        && math.nightCount(raw.flightDates.start, raw.flightDates.end) >= 0) {
      out.flightDates = { start: raw.flightDates.start, end: raw.flightDates.end, valid: true };
    }
    out.customStart = safeDate(raw.customStart) || out.customStart;
    out.manualFlightHkd = cleanAmount(raw.manualFlightHkd);
    if (raw.customNights) out.customNights = clampN(raw.customNights);
    (Array.isArray(raw.stops) ? raw.stops : []).forEach((s) => {
      if (!s || (!s.hotelId && !s.manualName)) return;
      const q = math.findHotelQuote(s, st.hotelMap);
      out.stops.push({ hotelId: String(s.hotelId || ""), quoteDealId: s.quoteDealId ? String(s.quoteDealId) : null,
        manualName: String(s.manualName || "").slice(0, 120),
        propertyId: s.propertyId || "", quoteSource: s.quoteSource || "", quoteRoom: s.quoteRoom || "",
        ci: safeDate(s.ci) || safeDate(q?.checkin), co: safeDate(s.co) || safeDate(q?.checkout),
        status: valid.has(s.status) ? s.status : "planned",
        customTotalHkd: cleanAmount(s.customTotalHkd), selectedSpots: uniqStrs(s.selectedSpots) });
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
    }
  }
  const saveState = () => { try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(pState)); return true; } catch (_e) { return false; } };
  const commit = (ctx, msg) => { const f = mergeCtx(ctx); saveState(); render(f); syncDock(f); if (f.refreshAllCards) f.refreshAllCards(); if (msg && f.announce) f.announce(msg); };

  const allIn = (f) => window.FlightRefreshUI?.flightTotal?.(f, true) ?? NaN;
  const subtotalText = (ctx, n) => Number.isFinite(n) ? ctx.money(n) : "未有可計金額";
  const blankStay = (h, selectedSpots = []) => ({ hotelId: h.deal_id || hotelKey(h), quoteDealId: h.deal_id || null,
    propertyId: h.canonical_id || "", quoteSource: h.primary_source || "", quoteRoom: h.room_type || "",
    ci: safeDate(h.checkin), co: safeDate(h.checkout), manualName: h.hotel_name, status: "planned", customTotalHkd: null, selectedSpots });

  function planMeta(ctx, key) {
    const plan = pState.plans[key] || blankPlan(), st = ctx.state, f = st.flightMap[plan.flightId] || null;
    const dates = f ? math.japanDates(f) : (plan.flightId ? plan.flightDates : null);
    const startDate = dates?.valid ? dates.start : plan.customStart;
    const endDate = dates?.valid ? dates.end : addDays(startDate, plan.customNights);
    const hasDates = Boolean(dates?.valid || !plan.flightId);
    const stopSpots = new Set(plan.wishlistSpots);
    const now = Date.now();
    const stops = plan.stops.map((s) => {
      const q = math.findHotelQuote(s, st.hotelMap);
      const h = q || (s.propertyId && st.hotelMap[s.propertyId]) || { hotel_name: s.manualName || "住宿資料已下架", city: "" };
      const ci = safeDate(s.ci) || safeDate(q?.checkin), co = safeDate(s.co) || safeDate(q?.checkout);
      const { amount, type } = math.exactStayPrice({ ...s, ci, co }, q, now);
      const nights = math.nightCount(ci, co);
      (s.selectedSpots || []).forEach((sp) => stopSpots.add(sp));
      return { stop: s, hotel: h, quote: q, ci, co, nights, amount, priceType: type, eligible: s.status !== "backup" };
    });
    const coverage = math.stayCoverage(hasDates ? startDate : "", endDate, stops);
    const flightTotalHkd = f ? allIn(f) : (!plan.flightId ? plan.manualFlightHkd ?? NaN : NaN);
    const hotelTotalHkd = math.tripSubtotal(NaN, stops);
    const lastCity = stops.filter((s) => s.eligible).sort((a, b) => b.co.localeCompare(a.co))[0]?.hotel.city;
    const retHub = f?.return_origin, allowed = HUB_CITIES[retHub];
    const airportWarn = f && lastCity && allowed && !allowed.includes(lastCity)
      ? `⚠️ 回程機場提示：最後一站喺「${lastCity}」，但回程機票從 ${retHub} 起飛，請預留跨區新幹線／國內線接駁或調整最後一站。` : "";
    return {
      plan, flight: f, startDate, endDate, totalNights: coverage.dates.length, coverage, stops,
      coveredNights: coverage.covered, hotelTotalHkd, flightTotalHkd, selectedSpotsCount: stopSpots.size,
      total4PaxHkd: math.tripSubtotal(flightTotalHkd, stops), gapNights: coverage.missing.length,
      gapStart: coverage.missing[0] || startDate, airportWarn,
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
      b.appendChild(ctx.el("span", { className: "puzzle-plan-btn-sub", textContent: `${m.stops.length}站 · ${m.coveredNights}/${m.totalNights}晚 · 已知小計 ${subtotalText(ctx, m.total4PaxHkd)}` }));
      return b;
    });
    const shareBtn = mkBtn(ctx, "btn-secondary", "複製行程分享連結", () => copyShareLink(ctx, shareBtn));
    const cloneBtn = mkBtn(ctx, "btn-secondary", "複製方案 A 到 B", () => { pState.plans.B = sanitizePlan(JSON.parse(JSON.stringify(pState.plans.A)), ctx.state); pState.activePlan = "B"; commit(ctx, "已將方案 A 複製到方案 B 作對比"); });
    const mapBtn = mkBtn(ctx, "btn-primary", "在地圖查看行程", () => showOnMap(ctx, pState.activePlan === "A" ? metaA : metaB));
    const clearBtn = mkBtn(ctx, "btn-secondary pz-btn-danger", "清空此方案", () => { pState.plans[pState.activePlan] = blankPlan(); clearMapRoute(); commit(ctx, `已清空方案 ${pState.activePlan}`); });
    const actions = [shareBtn, cloneBtn, mapBtn, ...(ui.routeActive ? [mkBtn(ctx, "btn-secondary pz-map-clear-btn", "清除拼圖路線", () => { clearMapRoute(); render(ctx); })] : []), clearBtn];
    return ctx.el("div", { className: "puzzle-card" }, [
      ctx.el("div", { className: "puzzle-plan-bar" }, [ctx.el("div", { className: "puzzle-plan-tabs" }, tabs), ctx.el("div", { className: "puzzle-toolbar-actions" }, actions)]),
    ]);
  }

  function buildCustomDateRow(ctx, meta) {
    const startIn = ctx.el("input", { type: "date", id: "pz-custom-start", className: "pz-input", value: meta.startDate });
    startIn.addEventListener("change", () => { if (safeDate(startIn.value)) { activePlan().customStart = startIn.value; commit(ctx, "已更新抵達日本日期"); } });
    const nightsIn = ctx.el("input", { type: "number", id: "pz-custom-nights", className: "pz-input", min: 1, max: 21, value: meta.totalNights });
    nightsIn.addEventListener("change", () => { activePlan().customNights = clampN(nightsIn.value); commit(ctx, "已更新行程總晚數"); });
    const airIn = ctx.el("input", { type: "number", id: "pz-manual-airfare", className: "pz-input", min: 0, step: "0.01", value: meta.plan.manualFlightHkd ?? "" });
    airIn.addEventListener("change", () => { activePlan().manualFlightHkd = cleanAmount(airIn.value); commit(ctx, "已更新自填機票金額"); });
    return ctx.el("div", { className: "pz-date-grid" }, [
      ctx.el("div", { className: "field" }, [ctx.el("label", { for: "pz-custom-start", textContent: "抵達日本日期" }), startIn]),
      ctx.el("div", { className: "field" }, [ctx.el("label", { for: "pz-custom-nights", textContent: "日本住宿晚數（1–21）" }), nightsIn]),
      ctx.el("div", { className: "field" }, [ctx.el("label", { for: "pz-manual-airfare", textContent: "自填 4 人機票連行李（HK$，選填）" }), airIn]),
    ]);
  }

  function buildFlightAndCoverage(ctx, meta) {
    const f = meta.flight, fu = window.FlightRefreshUI, plan = meta.plan, cov = meta.coverage;
    const flights = Object.values(ctx.state.flightMap).filter((row) => row.deal_id === plan.flightId
      || (fu?.taiwanVisibility?.(row) === "main" && Number.isFinite(allIn(row))));
    const sel = ctx.el("select", { className: "pz-input", id: "pz-flight-select" }, [
      ctx.el("option", { value: "", textContent: "自行輸入日本住宿日期" }),
      ...(plan.flightId && !f ? [ctx.el("option", { value: plan.flightId, selected: "selected", textContent: "原選機票報價已失效" })] : []),
      ...flights.map((r) => ctx.el("option", { value: r.deal_id, selected: r.deal_id === plan.flightId ? "selected" : null,
        textContent: `${r.outbound_date}→${r.return_arrival_date} · ${r.outbound_dest}入／${r.return_origin}走 · ${r.outbound_flight_numbers}／${r.return_flight_numbers} · ${subtotalText(ctx, allIn(r))}` })),
    ]);
    sel.addEventListener("change", () => {
      const row = ctx.state.flightMap[sel.value];
      if (row) setFlight(plan, row); else clearFlight(plan);
      commit(ctx, row ? "已選機票" : "已移除機票");
    });
    const airLabel = f?.baggage_status === "estimated" ? "機票連行李估算" : f ? "機票連行李" : Number.isFinite(meta.flightTotalHkd) ? "自填機票連行李" : "機票";
    const summary = [ctx.el("strong", null, `4 人已知小計 ${subtotalText(ctx, meta.total4PaxHkd)}`),
      ctx.el("span", null, `${airLabel} ${subtotalText(ctx, meta.flightTotalHkd)} · 住宿 ${subtotalText(ctx, meta.hotelTotalHkd)}`),
      ctx.el("span", null, "只計已知票價連行李及所選住宿金額，未計交通、未報價項目或尚欠住宿。")];
    const notices = [
      ...(cov.missing.length ? [`尚欠 ${cov.missing.length} 晚：${cov.missing.join("、")}`] : []),
      ...(cov.overlaps.length ? [`有 ${cov.overlaps.length} 晚重疊：${cov.overlaps.join("、")}。重疊晚數只計一次，兩筆住宿仍各計全數。`] : []),
      ...(cov.outside ? [`有 ${cov.outside} 個住宿晚數不在日本行程內，不計覆蓋晚數。住宿仍按整筆報價計算，沒有按晚攤分。`] : []),
      ...(meta.stops.some((s) => s.eligible && !Number.isFinite(s.amount)) ? ["有住宿未有適用報價，暫不計入小計。"] : []),
      ...(meta.airportWarn ? [meta.airportWarn] : []),
    ];
    return ctx.el("div", { className: "puzzle-card" }, [
      ctx.el("div", { className: "field" }, [ctx.el("label", { for: sel.id || "pz-flight-select" }, "選擇 4 人機票"), sel]),
      mkBtn(ctx, "btn-secondary", "到機票頁篩選航班", () => goTab("tab-flights")),
      !plan.flightId ? buildCustomDateRow(ctx, meta) : null,
      plan.flightId && !Number.isFinite(meta.flightTotalHkd) ? ctx.el("p", { className: "pz-warn-box" }, "未有有效連行李機票報價。可在機票頁重新選擇。") : null,
      f && fu?.buildVerifyButtons ? ctx.el("div", { className: "card-actions" }, fu.buildVerifyButtons(ctx.el, f, false)) : null,
      ctx.el("div", { className: "pz-cov-head", role: "status" }, summary),
      cov.known ? ctx.el("p", null, `日本住宿 ${meta.startDate} 至 ${meta.endDate}，已安排 ${cov.covered}/${meta.totalNights} 晚。`) : ctx.el("p", null, "未有日本抵達及離境日期，暫不能核對住宿晚數。"),
      cov.dates.length ? ctx.el("ul", { className: "pz-night-grid", "aria-label": "日本行程每日住宿安排" },
        cov.dates.map(({ date, count }) => ctx.el("li", { className: count === 1 ? "is-covered" : "" }, [
          ctx.el("time", { datetime: date }, date.slice(5).replace("-", "/")),
          ctx.el("span", null, count > 1 ? "重疊" : count === 1 ? "已安排" : "未安排"),
        ]))) : null,
      notices.length ? ctx.el("ul", { className: "pz-warn-box pz-quote-notices" }, notices.map((n) => ctx.el("li", null, n))) : null,
      mkBtn(ctx, "btn-secondary", "到酒店頁揀住宿", () => goTab("tab-hotels")),
      mkBtn(ctx, "btn-secondary", "加入自訂住宿", () => {
        const ci = cov.missing[0] || meta.startDate;
        plan.stops.push({ hotelId: "", manualName: "自訂住宿", ci, co: addDays(ci, 1), status: "planned", customTotalHkd: null, selectedSpots: [] });
        commit(ctx, "已加入自訂住宿，請填住宿日期及金額");
      }),
    ].filter(Boolean));
  }

  function buildStopCard(ctx, item, idx, total) {
    const h = item.hotel, q = item.quote, s = item.stop, isOnsen = (h.stay_type || "city") === "onsen_scenic";
    const thumb = window.GallerySpotsUI ? window.GallerySpotsUI.buildStayPhotoNode({ item: h, title: h.hotel_name, showStrip: false }) : null;
    const src = q?.primary_source || h.primary_source, srcLbl = OTA_SHORT[src] || src || "自訂住宿";
    const swapBtn = s.hotelId && ctx.state.hotelMap[s.hotelId] ? mkBtn(ctx, "pz-step-btn", "換同區住宿", () => openSwapDialog(ctx, idx, swapBtn)) : null;
    const stepper = [
      mkBtn(ctx, "pz-step-btn", "↑上移", () => { const a = activePlan().stops; [a[idx - 1], a[idx]] = [a[idx], a[idx - 1]]; commit(ctx, "已上移站點順序"); }, { disabled: idx === 0 ? "disabled" : null }),
      mkBtn(ctx, "pz-step-btn", "↓下移", () => { const a = activePlan().stops; [a[idx], a[idx + 1]] = [a[idx + 1], a[idx]]; commit(ctx, "已下移站點順序"); }, { disabled: idx >= total - 1 ? "disabled" : null }),
      swapBtn, mkBtn(ctx, "pz-step-btn pz-btn-danger", "移除", () => { activePlan().stops.splice(idx, 1); commit(ctx, `已移除 ${h.hotel_name}`); }),
    ].filter(Boolean);
    const selId = `pz-status-${idx}`, stSel = ctx.el("select", { id: selId, className: "pz-input" }, STATUS_OPTS.map(([v, t]) => ctx.el("option", { value: v, selected: s.status === v ? "selected" : null, textContent: t })));
    stSel.addEventListener("change", () => { s.status = stSel.value; commit(ctx, "已更新預訂狀態"); });
    const fields = [ctx.el("div", { className: "field" }, [ctx.el("label", { for: selId }, "住宿狀態"), stSel])];
    const field = (id, label, attrs, update) => {
      const input = ctx.el("input", { id, className: "pz-input", ...attrs });
      input.addEventListener("change", () => { update(input.value); commit(ctx, "已更新住宿資料"); });
      return ctx.el("div", { className: "field" }, [ctx.el("label", { for: id }, label), input]);
    };
    if (!s.hotelId) fields.push(field(`pz-name-${idx}`, "住宿名稱", { type: "text", value: s.manualName, maxlength: 120 }, (v) => { s.manualName = v.trim() || "自訂住宿"; }));
    for (const [k, label, value] of [["ci", "入住", item.ci], ["co", "退房", item.co]]) {
      fields.push(field(`pz-${k}-${idx}`, label, { type: "date", value }, (v) => {
        if (safeDate(v) && v !== value) { s[k] = v; s.customTotalHkd = null; }
      }));
    }
    fields.push(field(`pz-price-${idx}`, "自填全住宿金額（HK$，選填）",
      { type: "number", min: 0, step: "0.01", value: s.customTotalHkd ?? "" },
      (v) => { s.customTotalHkd = cleanAmount(v); }));
    const booking = q?.booking_url || h.booking_url;
    const bookingHref = /^https?:\/\//i.test(booking || "") && item.nights > 0 ? rewriteUrl(booking, src, item.ci, item.co, item.nights) : "";
    const actions = bookingHref ? [mkLink(ctx, bookingHref, "btn-primary", "查實房況及報價")] : [];
    const tags = [ctx.el("span", { className: "tag tag-navy", textContent: `第${idx + 1}站` }), ctx.el("span", { className: isOnsen ? "tag tag-onsen" : "tag tag-city", textContent: h.ikyu_area_zh || h.scenic_area || h.city }), ctx.el("span", { className: "tag", textContent: srcLbl })];
    if (window.AppEnhancementsUI && (q?.room_type || h.room_type)) tags.push(window.AppEnhancementsUI.mealBadge(ctx.el, q?.room_type || h.room_type));
    const price = item.priceType === "manual" ? `自填金額 ${ctx.money(item.amount)}` : item.priceType === "dated_quote"
      ? `這段住宿報價 ${ctx.money(item.amount)}` : "未有適用報價";
    const spotsChk = window.PuzzleSpotsUI && window.PuzzleSpotsUI.buildStopSpotChecklist ? window.PuzzleSpotsUI.buildStopSpotChecklist(ctx, item, idx, (m) => commit(ctx, m)) : null;
    return ctx.el("article", { className: `pz-stop-card${isOnsen ? " is-onsen" : ""}` }, [
      ctx.el("div", { className: "pz-stop-top" }, [
        thumb ? ctx.el("div", { className: "pz-stop-thumb" }, [thumb]) : null,
        ctx.el("div", { className: "pz-stop-main" }, [
          ctx.el("div", { className: "tag-row" }, tags),
          ctx.el("h3", { className: "card-title", textContent: h.hotel_name }),
          ctx.el("div", { className: "pz-stop-dates", textContent: `${item.nights > 0 ? `${item.ci} 至 ${item.co}（${item.nights}晚）` : "請輸入有效入住及退房日期"} · ${price}${item.eligible ? "" : "（候補，不計入行程）"}` }),
          ctx.el("div", { className: "pz-stepper" }, stepper),
        ]),
      ].filter(Boolean)),
      spotsChk,
      ctx.el("div", { className: "pz-controls-grid" }, fields),
      ctx.el("div", { className: "card-actions" }, actions),
    ].filter(Boolean));
  }

  function buildEmptyBox(ctx) {
    return ctx.el("div", { className: "empty-state" }, [
      ctx.el("h3", null, "尚未加入住宿"),
      ctx.el("p", null, "可在酒店頁加入所選報價，或在上方新增住宿，自行填寫日期及金額。"),
    ]);
  }
  function findSwapCandidates(ctx, cur) {
    const curKey = hotelKey(cur), hotels = (ctx.state.data && ctx.state.data.hotels) || [], out = [], seen = new Set([curKey]);
    const pushSorted = (list) => list.sort((a, b) => a.hotel_name.localeCompare(b.hotel_name)).forEach((h) => { if (out.length < 8) { seen.add(hotelKey(h)); out.push(h); } });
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
      ctx.el("div", { className: "pz-swap-info" }, [ctx.el("div", { className: "pz-swap-name", textContent: h.hotel_name }), ctx.el("div", { className: "pz-swap-meta", textContent: `${h.ikyu_area_zh || h.city} · ${h.checkin} 至 ${h.checkout}` })]),
      mkBtn(ctx, "btn-primary", "換入此住宿", () => { activePlan().stops[ui.swapIdx] = blankStay(h); closeSwapDialog(); commit(ctx, `已換入 ${h.hotel_name}`); }, { style: "flex:0 0 auto" }),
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
      const label = ctx.el("span", null, `第${idx + 1}站：${s.hotel.hotel_name} (${s.ci.slice(5)}-${s.co.slice(5)})`);
      L.marker(ll, { icon, title: `第${idx + 1}站 ${s.hotel.hotel_name}`, zIndexOffset: 600 }).bindTooltip(label, { direction: "top" }).addTo(ui.routeLayer);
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
      ctx.el("span", { className: "puzzle-dock-text", textContent: `${meta.flight ? "已選機票" : "自訂"} · ${meta.stops.length}站 ${meta.coveredNights}/${meta.totalNights}晚 · 已知小計 ${subtotalText(ctx, meta.total4PaxHkd)}` }),
      mkBtn(ctx, "puzzle-dock-btn", "打開拼圖", () => { if (window.LeafletMapUI && window.LeafletMapUI.exitFullscreen) window.LeafletMapUI.exitFullscreen(); goTab("tab-puzzle"); }),
    ]));
  }

  function makeFlightBtn(rawCtx, f) {
    const ctx = mergeCtx(rawCtx), on = activePlan().flightId === f.deal_id;
    return mkBtn(ctx, `btn-secondary puzzle-add-btn${on ? " is-in-puzzle" : ""}`, on ? `✓ 已選為方案${pState.activePlan}機票` : `🧩 設為方案${pState.activePlan}機票`, () => {
      const plan = activePlan();
      if (plan.flightId === f.deal_id) clearFlight(plan); else setFlight(plan, f);
      commit(ctx, plan.flightId ? `已設定方案${pState.activePlan}機票` : "已取消拼圖機票");
    }, { "aria-pressed": on ? "true" : "false" });
  }
  function makeHotelBtn(rawCtx, h) {
    const ctx = mergeCtx(rawCtx), id = h.deal_id || hotelKey(h), idx = activePlan().stops.findIndex((s) => (s.quoteDealId || s.hotelId) === id);
    return mkBtn(ctx, `btn-secondary puzzle-add-btn${idx >= 0 ? " is-in-puzzle" : ""}`, idx >= 0 ? `✓ 已入拼圖（第${idx + 1}站）` : "🧩 加入行程拼圖", () => {
      const plan = activePlan(), cur = plan.stops.findIndex((s) => (s.quoteDealId || s.hotelId) === id);
      if (cur >= 0) { plan.stops.splice(cur, 1); commit(ctx, `已從拼圖移除 ${h.hotel_name}`); }
      else { plan.stops.push(blankStay(h)); commit(ctx, `已將 ${h.hotel_name} 加入方案${pState.activePlan}拼圖`); }
    }, { "aria-pressed": idx >= 0 ? "true" : "false" });
  }
  function makeComboBtn(rawCtx, p) {
    const ctx = mergeCtx(rawCtx), plan = activePlan(), hKey = hotelKey(p.hotel);
    const on = plan.flightId === p.flight.deal_id && plan.stops.some((s) => hotelKey(ctx.state.hotelMap[s.hotelId]) === hKey);
    return mkBtn(ctx, `btn-secondary puzzle-add-btn${on ? " is-in-puzzle" : ""}`, on ? `✓ 已在方案${pState.activePlan}拼圖` : "🧩 用此機＋酒開始拼圖", () => {
      const cur = activePlan();
      setFlight(cur, p.flight);
      if (!cur.stops.some((s) => s.quoteDealId === p.hotel.deal_id)) cur.stops.push(blankStay(p.hotel));
      commit(ctx, `已將此機＋酒套票加入方案${pState.activePlan}拼圖`);
    }, { "aria-pressed": on ? "true" : "false" });
  }
  function makeRouteBtn(rawCtx, r) {
    const ctx = mergeCtx(rawCtx);
    return mkBtn(ctx, "btn-secondary puzzle-add-btn", "載入此 3 站路線到拼圖", () => {
      const plan = activePlan(), f = ctx.state.flightMap[r.flight_id];
      if (f) setFlight(plan, f); else clearFlight(plan);
      plan.stops = [r.hotel1_id, r.hotel2_id, r.hotel3_id].map((id) => ctx.state.hotelMap[id]).filter(Boolean).map((h) => blankStay(h));
      commit(ctx, `已載入「${r.title_zh}」至方案${pState.activePlan}`);
      goTab("tab-puzzle");
    });
  }

  function init(ctx) { ui.ctx = ctx; loadState(ctx); render(ctx); syncDock(ctx); }
  window.TripPuzzleUI = { init, render, syncDock, makeFlightBtn, makeHotelBtn, makeComboBtn, makeRouteBtn, blankStay, getCtx: () => ui.ctx, getActivePlan: activePlan, commitPlan: (msg) => commit(ui.ctx, msg) };
})();
