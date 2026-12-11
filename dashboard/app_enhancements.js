/* Shared client hydration, meal-plan badges, map puzzle actions, Chubu preset & offline SW. */
(function () {
  "use strict";

  const MEAL_META = {
    two_meals: ["🍱 一泊二食", "tag tag-onsen"],
    breakfast: ["🥐 包早餐", "tag tag-good"],
    room_only: ["🛏️ 素泊無餐", "tag tag-city"],
  };

  function hydrateClientData(raw) {
    const zt = raw && raw.zone_transits;
    if (!zt || !Array.isArray(raw.hotels)) return;
    raw.hotels.forEach((h) => {
      const tr = h && h.transit;
      if (tr && tr.zone_id && zt[tr.zone_id]) {
        h.transit = { ...zt[tr.zone_id], ...tr };
      }
    });
  }

  function indexDealsPayload(raw, state, byId) {
    hydrateClientData(raw);
    const eligible = window.FlightRefreshUI?.isAvailableFlight || (() => false);
    raw.flights = raw.flights.filter((f) => eligible(f));
    state.flightMap = {};
    state.hotelMap = {};
    raw.flights.forEach((f) => { state.flightMap[f.deal_id] = f; });
    raw.hotels.forEach((h) => {
      h._q = `${h.hotel_name} ${h.area} ${h.scenic_area || ""} ${h.ikyu_macro_zh || ""} ${h.ikyu_area_zh || ""} ${h.city} ${h.room_type}`.toLowerCase();
      state.hotelMap[h.deal_id] = h;
      if (h.canonical_id && !state.hotelMap[h.canonical_id]) state.hotelMap[h.canonical_id] = h;
      const pqs = Array.isArray(h.period_quotes) ? h.period_quotes : Object.values(h.period_quotes || {});
      [...(Array.isArray(h.ota_best_quotes) ? h.ota_best_quotes : []), ...pqs].forEach((q) => {
        if (q && q.deal_id && !state.hotelMap[q.deal_id]) state.hotelMap[q.deal_id] = { ...h, ...q };
      });
    });
    raw.packages = raw.packages.filter((p) => state.flightMap[p.flight_id]);
    raw.multi_onsen_routes = (raw.multi_onsen_routes || []).filter((r) => state.flightMap[r.flight_id]);
    raw.packages.forEach((p) => {
      const bh = state.hotelMap[p.hotel_id] || (p.hotel_canon_id ? state.hotelMap[p.hotel_canon_id] : null);
      p.flight = state.flightMap[p.flight_id];
      p.hotel = bh && p.hotel_quote ? { ...bh, ...p.hotel_quote } : bh;
      if (p.hotel && p.hotel_quote && p.hotel_quote.deal_id) state.hotelMap[p.hotel_quote.deal_id] = p.hotel;
    });
    window.DEALS_DATA = raw;
    state.data = raw;
    if (!byId) return;
    [["nav-count-flights", raw.flights.length], ["nav-count-hotels", raw.hotels.length], ["nav-count-routes", (raw.multi_onsen_routes || []).length]].forEach(([id, n]) => {
      const node = byId(id);
      if (node) node.textContent = String(n);
    });
    const rm = raw.refresh_meta || {};
    if (raw.snapshot_mode !== "awaiting_complete_refresh" && byId("brand-updated-at") && rm.flights_scraped_at_hkt) {
      byId("brand-updated-at").textContent = rm.flights_scraped_at_hkt;
    }
  }

  function discardUnavailableFlights(state, now = Date.now()) {
    const raw = state.data, flightUI = window.FlightRefreshUI;
    const current = raw.flights.filter((f) => flightUI.isAvailableFlight(f, now));
    if (current.length === raw.flights.length) return false;
    raw.flights = current;
    state.flightMap = Object.fromEntries(current.map((f) => [f.deal_id, f]));
    raw.packages = raw.packages.filter((p) => state.flightMap[p.flight_id]);
    raw.multi_onsen_routes = raw.multi_onsen_routes.filter((r) => state.flightMap[r.flight_id]);
    state.lastFlights = state.lastFlights.filter((f) => state.flightMap[f.deal_id]);
    return true;
  }

  function watchQuoteExpiry(state, onChange) {
    let timer;
    let deadline;
    function expireQuotes() {
      window.clearTimeout(timer);
      const now = Date.now();
      const changed = discardUnavailableFlights(state, now);
      if (changed || now >= deadline) onChange();
      const hotelQuotes = state.data.hotels.flatMap((h) => [h, ...(h.ota_best_quotes || []), ...Object.values(h.period_quotes || {})]);
      deadline = [
        ...state.data.flights.map((f) => window.FlightRefreshUI.flightExpiry(f) + 1),
        ...hotelQuotes.map((h) => window.TripQuoteMath?.hotelExpiry(h)),
        ...state.data.packages.map((p) => window.TripQuoteMath?.hotelExpiry(p.hotel)),
      ].reduce((next, stamp) => stamp > now ? Math.min(next, stamp) : next, Infinity);
      if (Number.isFinite(deadline)) timer = window.setTimeout(expireQuotes, Math.max(1, deadline - now));
    }
    expireQuotes();
    window.addEventListener("pageshow", expireQuotes);
    window.addEventListener("focus", expireQuotes);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) expireQuotes(); });
    document.addEventListener("click", (event) => {
      if (!(Date.now() >= deadline) || !event.target.closest("#panel-combos, #panel-routes, #panel-flights, #panel-hotels, #panel-puzzle")) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      expireQuotes();
    }, true);
  }

  function classifyMeal(roomType) {
    const rt = String(roomType || "").normalize("NFKC");
    if (/夕朝食|2食|二食|会席|懐石|ディナー|朝夕食/.test(rt)) return "two_meals";
    if (/朝食|モーニング/.test(rt)) return "breakfast";
    return "room_only";
  }

  function mealBadge(el, roomType) {
    const [txt, cls] = MEAL_META[classifyMeal(roomType)] || MEAL_META.room_only;
    return el("span", { className: cls, textContent: txt });
  }

  function buildMapPuzzleBtn(ctx, item) {
    if (!item) return null;
    if (item.kind === "yuru" && window.PuzzleSpotsUI && window.PuzzleSpotsUI.pickYuruSpot) {
      const btn = ctx.el("button", { type: "button", className: "btn-secondary puzzle-add-btn", textContent: "🧩 先揀此聖地搵酒店" });
      btn.addEventListener("click", () => {
        if (window.LeafletMapUI && window.LeafletMapUI.exitFullscreen) window.LeafletMapUI.exitFullscreen();
        window.PuzzleSpotsUI.pickYuruSpot(ctx, item);
      });
      return btn;
    }
    if (item.kind === "hotel" && window.TripPuzzleUI && window.TripPuzzleUI.makeHotelBtn) {
      return window.TripPuzzleUI.makeHotelBtn(ctx, item);
    }
    return null;
  }

  function plotPuzzleSpotsOnLayer(L, layer, bounds, data, plan) {
    if (!L || !layer || !data || !plan) return;
    const cat = data._spotCatalog || (window.PuzzleSpotsUI && window.PuzzleSpotsUI.buildCatalog ? window.PuzzleSpotsUI.buildCatalog(data) : null);
    if (!cat || !cat.byId) return;
    const ids = new Set(plan.wishlistSpots || []);
    (plan.stops || []).forEach((st) => (st.selectedSpots || []).forEach((id) => ids.add(id)));
    ids.forEach((sid) => {
      const sp = cat.byId[sid];
      if (!sp || !sp.lat || !sp.lng) return;
      const ll = [Number(sp.lat), Number(sp.lng)];
      const badge = sp.isYuru ? "🏕️" : "🎯";
      const icon = L.divIcon({
        className: "pz-spot-map-pin",
        iconSize: [44, 44],
        iconAnchor: [22, 22],
        html: `<span class="pz-spot-pin-badge">${badge}</span>`,
      });
      L.marker(ll, { icon, title: sp.name_zh, zIndexOffset: 550 })
        .bindTooltip(`${badge} ${sp.name_zh}`, { direction: "top" })
        .addTo(layer);
      if (bounds) bounds.extend(ll);
    });
  }

  function pickSpotId(cat, terms) {
    const hit = (cat && cat.list ? cat.list : []).find((s) => terms.some((t) => (s.name_zh || "").includes(t)));
    return hit ? hit.id : "";
  }

  function applyChubuPreset(ctx, plan, commitFn) {
    const data = (ctx && ctx.state && ctx.state.data) || {};
    const flights = data.flights || [], hotels = data.hotels || [];
    const hKey = (h) => (h && (h.canonical_id || h.deal_id)) || "";
    const flt = flights.find((f) => ["KMQ", "TOY", "NGO"].includes(f.outbound_dest)) || flights[0];
    const hTakayama = hotels.find((h) => h.ikyu_area_id === "hidatakayama_okuhida") || hotels.find((h) => h.ikyu_area_id === "gero");
    const hHokuriku = hotels.find((h) => h.ikyu_area_id === "kaga_wakura_awara" && hKey(h) !== hKey(hTakayama));
    const hNagoya = hotels.find((h) => h.city === "Nagoya" && (h.stay_type || "city") === "city")
      || hotels.find((h) => h.city === "Nagoya" && hKey(h) !== hKey(hTakayama) && hKey(h) !== hKey(hHokuriku));
    const tot = flt ? Number(flt.nights || 9) : 9;
    const n1 = Math.max(2, Math.floor(tot / 3)), n2 = Math.max(2, Math.floor(tot / 3)), n3 = Math.max(1, tot - n1 - n2);
    const cat = data._spotCatalog || (window.PuzzleSpotsUI && window.PuzzleSpotsUI.buildCatalog ? window.PuzzleSpotsUI.buildCatalog(data) : null);
    const sShirakawa = pickSpotId(cat, ["白川鄉", "白川郷"]);
    const sDino = pickSpotId(cat, ["福井縣立恐龍博物館", "恐龍博物館"]);
    const sNagoya = pickSpotId(cat, ["名古屋城", "吉卜力公園"]);
    const stopSpots = [[sShirakawa], [sDino], [sNagoya]];
    plan.flightId = flt ? flt.deal_id : null;
    plan.wishlistSpots = [sShirakawa, sDino, sNagoya].filter(Boolean);
    plan.stops = [hTakayama, hHokuriku, hNagoya].filter(Boolean).map((h, i) => ({
      hotelId: h.deal_id || hKey(h), quoteDealId: h.deal_id || null,
      nights: [n1, n2, n3][i] || 2, status: "planned", customNightHkd: null,
      selectedSpots: (stopSpots[i] || []).filter(Boolean),
    }));
    commitFn("已載入「名古屋・飛驒高山白川鄉・北陸蘆原金澤」拼圖");
  }

  function matchesFlightBudget(totHkd, rule) {
    if (!rule || rule === "ALL") return true;
    const cap = Number(rule);
    return Number.isFinite(cap) && Number.isFinite(totHkd) && totHkd > 0 && totHkd <= cap;
  }

  function matchesHotelNightBudget(perNightHkd, rule) {
    if (!rule || rule === "ALL") return true;
    const val = Number(perNightHkd || 0);
    if (rule === "GT_3500") return val > 3500;
    if (rule.startsWith("LE_")) {
      const cap = Number(rule.slice(3));
      return Number.isFinite(cap) ? val <= cap : true;
    }
    return true;
  }

  function registerOfflineSw() {
    if (/^https?:$/.test(window.location.protocol) && "serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }

  window.AppEnhancementsUI = {
    hydrateClientData, indexDealsPayload, discardUnavailableFlights, watchQuoteExpiry, classifyMeal, mealBadge, matchesFlightBudget, matchesHotelNightBudget,
    buildMapPuzzleBtn, plotPuzzleSpotsOnLayer, applyChubuPreset, registerOfflineSw,
  };
})();
