/* Leaflet Web Mercator map controller with dual basemaps, 44px pins, and 3-step transit inspector. */
(function () {
  "use strict";

  const LAST_MILE_META = { shuttle: ["🚌 有酒店免費接駁車", "tag tag-good"], walk: ["🚶 車站步行可達", "tag tag-good"], short_taxi: ["🚕 短途的士可達", "tag tag-navy"], long_taxi_warn: ["⚠️ 冬季封山或需長途接駁", "tag tag-warn"] };
  const OTA_CTA = { "Ikyu.com": "去一休.com 睇房", "JTB Japan": "去 JTB 日本睇房", "Jalan.net": "去じゃらん 睇房", "Booking.com": "去 Booking.com 睇房" };

  const isLocalFile = typeof window !== "undefined" && (window.location.protocol === "file:" || window.location.protocol === "content:");
  const mapState = {
    map: null, basemapKey: isLocalFile ? "gsi" : "gmap", tileLayer: null,
    edgeLayer: null, nodeLayer: null, yuruLayer: null, skiLayer: null, hotelLayer: null,
    showYuru: true, showSki: true, showHotels: false, isFullscreen: false, detailCollapsed: false,
    canvasFsBtn: null, globalFsBound: false, tileErrors: 0, fallbackUsed: false,
    lastBounds: null, lastCtx: null, lastRegion: null, lastRenderArgs: null, selectedId: null,
  };

  const lastMileBadge = (type) => LAST_MILE_META[type] || ["🚉 鐵路/巴士接駁", "tag tag-navy"];

  function pinStyle(kind, tier) {
    if (kind === "airport") return { color: "#B83227", icon: "✈️" };
    if (kind === "city") return { color: "#0F2D52", icon: "🚉" };
    if (kind === "yuru") return { color: "#6B21A8", icon: "🏕️" };
    if (kind === "ski") return { color: "#0284C7", icon: "⛷️" };
    if (kind === "hotel") return { color: "#2D3748", icon: "🏨" };
    if (tier === "easy") return { color: "#14633A", icon: "♨️" };
    return { color: tier === "long" ? "#596270" : "#8A3600", icon: "♨️" };
  }

  function escHtml(str) { return String(str || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  function buildPinIcon(kind, tier, label, selected, showLabel) {
    const st = pinStyle(kind, tier), lblHtml = showLabel && label ? `<span class="map-pin-lbl">${escHtml(label)}</span>` : "";
    return window.L.divIcon({
      className: `map-pin-icon${selected ? " is-selected" : ""}`, iconSize: [44, 44], iconAnchor: [22, 22],
      html: `<div class="map-pin-wrap"><span class="map-pin-dot" style="background:${st.color}">${st.icon}</span>${lblHtml}</div>`,
    });
  }

  function syncBasemapButtons(activeKey) {
    const wrap = document.getElementById("map-basemap-toggle");
    if (!wrap) return;
    wrap.querySelectorAll("[data-basemap]").forEach((btn) => {
      const on = btn.getAttribute("data-basemap") === activeKey;
      btn.classList.toggle("is-active", on); btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function setBasemap(key, ctx) {
    const L = window.L, basemaps = (ctx && ctx.state.data && ctx.state.data.basemaps) || {};
    if (!L || !mapState.map || !basemaps[key]) return;
    mapState.basemapKey = key; mapState.tileErrors = 0;
    if (mapState.tileLayer) mapState.map.removeLayer(mapState.tileLayer);
    const layer = L.tileLayer(basemaps[key].url, basemaps[key].opts);
    layer.on("tileerror", () => {
      if (++mapState.tileErrors >= 4 && !mapState.fallbackUsed) {
        mapState.fallbackUsed = true;
        const alt = key === "street" ? "gsi" : "street";
        syncBasemapButtons(alt); setBasemap(alt, ctx);
        if (ctx) ctx.announce("底圖載入受阻，已自動切換備用日本地圖圖層");
      }
    });
    layer.addTo(mapState.map); mapState.tileLayer = layer;
  }

  function fitRegionBounds() {
    if (mapState.map && mapState.lastBounds && mapState.lastBounds.isValid()) {
      mapState.map.fitBounds(mapState.lastBounds, { padding: [36, 36], maxZoom: 11, animate: false });
    }
  }

  function refreshMapSize() {
    if (!mapState.map) return;
    window.setTimeout(() => {
      const el = mapState.map && mapState.map.getContainer();
      if (!el || el.offsetHeight <= 0) return;
      mapState.map.invalidateSize(false); fitRegionBounds();
      if (!mapState.tileLayer && mapState.lastCtx) setBasemap(mapState.basemapKey, mapState.lastCtx);
      if (mapState.lastRenderArgs) plotAllMarkers(mapState.lastRenderArgs);
    }, 60);
  }

  function invalidateKeepView() {
    if (!mapState.map) return;
    window.setTimeout(() => {
      if (!mapState.map) return;
      mapState.map.invalidateSize(false);
      if (mapState.lastRenderArgs) plotAllMarkers(mapState.lastRenderArgs);
    }, 60);
  }

  function syncFullscreenUI() {
    const card = document.getElementById("map-card"), btn = document.getElementById("map-fullscreen-btn"), dtlBtn = document.getElementById("map-detail-toggle"), on = Boolean(mapState.isFullscreen);
    if (card) { card.classList.toggle("is-fullscreen", on); card.classList.toggle("is-detail-collapsed", on && mapState.detailCollapsed); }
    document.body.classList.toggle("has-map-fullscreen", on);
    [btn, mapState.canvasFsBtn].forEach((b) => {
      if (!b) return;
      b.classList.toggle("is-active", on); b.setAttribute("aria-pressed", on ? "true" : "false");
      b.textContent = on ? "✕ 退出全螢幕" : (b === btn ? "⛶ 全螢幕地圖" : "⛶ 全螢幕");
    });
    if (dtlBtn) {
      dtlBtn.hidden = !on; dtlBtn.classList.toggle("is-active", mapState.detailCollapsed);
      dtlBtn.setAttribute("aria-pressed", mapState.detailCollapsed ? "true" : "false");
      dtlBtn.textContent = mapState.detailCollapsed ? "展開詳情面板" : "收起詳情面板";
    }
  }

  function setFullscreen(nextOn, ctx, tryNative) {
    const on = Boolean(nextOn);
    if (mapState.isFullscreen === on) return;
    mapState.isFullscreen = on;
    if (!on) mapState.detailCollapsed = false;
    syncFullscreenUI();
    if (window.TripPuzzleUI && window.TripPuzzleUI.syncDock) window.TripPuzzleUI.syncDock(mapState.lastCtx || ctx);
    if (on && tryNative && document.fullscreenEnabled && !document.fullscreenElement && document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(() => {});
    } else if (!on && document.fullscreenElement && document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
    invalidateKeepView();
    if (ctx) ctx.announce(on ? "已開啟全螢幕地圖模式，按 Esc 可退出" : "已退出全螢幕地圖模式");
  }

  function ensureMap(ctx) {
    if (mapState.map) return mapState.map;
    const L = window.L;
    const container = ctx.byId("region-leaflet-map");
    if (!container || !L) return null;
    if (L.Icon && L.Icon.Default) L.Icon.Default.imagePath = "";
    const map = L.map(container, { center: [35.68, 139.75], zoom: 6, zoomControl: true, attributionControl: false });
    L.control.attribution({ prefix: false }).addTo(map);
    L.control.scale({ metric: true, imperial: false }).addTo(map);
    const FsCtrl = L.Control.extend({
      options: { position: "topright" },
      onAdd() {
        const b = L.DomUtil.create("button", "leaflet-fs-btn");
        b.type = "button"; b.id = "map-canvas-fs-btn"; b.textContent = "⛶ 全螢幕";
        b.setAttribute("aria-label", "切換全螢幕地圖"); b.setAttribute("aria-pressed", "false");
        L.DomEvent.disableClickPropagation(b);
        L.DomEvent.on(b, "click", () => setFullscreen(!mapState.isFullscreen, mapState.lastCtx || ctx, true));
        mapState.canvasFsBtn = b;
        return b;
      },
    });
    new FsCtrl().addTo(map);
    mapState.map = map;
    ["edgeLayer", "nodeLayer", "yuruLayer", "skiLayer", "hotelLayer"].forEach((k) => { mapState[k] = L.layerGroup().addTo(map); });
    map.on("zoomend", () => { if (mapState.lastRenderArgs) plotAllMarkers(mapState.lastRenderArgs); });
    syncBasemapButtons(mapState.basemapKey);
    if (container.offsetHeight > 0) setBasemap(mapState.basemapKey, ctx);
    return map;
  }

  function appendTransitSteps(ctx, box, steps) {
    const valid = steps.filter((s) => s[1]);
    if (valid.length) box.appendChild(ctx.el("div", { className: "transit-steps" }, valid.map(([num, txt]) => ctx.el("div", { className: "transit-step" }, [ctx.el("span", { className: "transit-step-num", textContent: num }), ctx.el("span", { textContent: txt })]))));
  }

  function renderNavLinks(ctx, box, gmUrl, navUrl, hintTxt, primaryBtn) {
    const pBtns = Array.isArray(primaryBtn) ? primaryBtn.filter(Boolean) : (primaryBtn ? [primaryBtn] : []);
    const actions = [...pBtns, ...(gmUrl ? [ctx.el("a", { href: gmUrl, target: "_blank", rel: "noopener noreferrer", className: "btn-secondary", textContent: "Google Maps 公共交通路線" })] : []), ctx.el("a", { href: navUrl || "https://japantravel.navitime.com/en/area/jp/route/", target: "_blank", rel: "noopener noreferrer", className: "btn-secondary", textContent: "NAVITIME 鐵路/巴士查詢" })];
    box.appendChild(ctx.el("div", { className: "card-actions" }, actions));
    if (hintTxt) box.appendChild(ctx.el("p", { className: "card-meta", textContent: hintTxt }));
  }

  function appendGalleryAndSpots(box, item, title) {
    const gs = window.GallerySpotsUI;
    if (!gs) return;
    const ph = gs.buildStayPhotoNode({ item, title }), sp = gs.buildNearbySpotsNode(item);
    if (ph) box.appendChild(ph);
    if (sp) box.appendChild(sp);
  }

  function renderDetail(ctx, region, item) {
    const box = ctx.byId("map-node-detail");
    ctx.clear(box);
    if (!item) return;
    if (item.kind === "airport") {
      box.appendChild(ctx.el("span", { className: "tag tag-warn", textContent: "✈️ 機場交通樞紐" }));
      box.appendChild(ctx.el("h3", { textContent: item.label_zh }));
      box.appendChild(ctx.el("p", { className: "card-meta", textContent: item.note_zh }));
      return renderNavLinks(ctx, box, "", "", "", null);
    }
    if (item.kind === "ski" && window.SkiOnsenMapUI) {
      return window.SkiOnsenMapUI.renderSkiDetail(ctx, box, item, renderNavLinks, appendTransitSteps);
    }
    if (item.kind === "yuru") {
      const yTags = [
        ctx.el("span", { className: "tag tag-yuru", textContent: "🏕️ 搖曳露營△聖地" }),
        ctx.el("span", { className: item.winter_ok ? "tag tag-good" : "tag tag-warn", textContent: item.winter_ok ? "✅ 冬季免自駕可達" : "⚠️ 冬季封山 / 親子避雷" }),
      ];
      if (item.has_onsen) yTags.push(ctx.el("span", { className: "tag tag-onsen", textContent: "♨️ 附設溫泉" }));
      box.appendChild(ctx.el("div", { className: "tag-row" }, yTags));
      box.appendChild(ctx.el("h3", { textContent: item.title_zh }));
      box.appendChild(ctx.el("p", { className: "card-meta" }, [ctx.el("strong", { textContent: item.episode_zh })]));
      box.appendChild(ctx.el("p", { className: "card-meta", textContent: item.summary_zh }));
      if (item.nearest_station_zh) box.appendChild(ctx.el("p", { className: "card-meta", textContent: `最近車站：${item.nearest_station_zh}` }));
      appendTransitSteps(ctx, box, [["1. 幹線鐵路/高巴", item.step1_trunk_zh], ["2. 支線轉乘", item.step2_local_zh], ["3. 最後一程", item.step3_last_mile_zh || item.transit_zh]]);
      appendGalleryAndSpots(box, item, item.title_zh);
      const jumpBtn = ctx.el("button", { type: "button", className: "btn-primary", textContent: "睇此區過夜溫泉名單" });
      jumpBtn.addEventListener("click", () => ctx.jumpToHotelZone({ filter_city: item.filter_city, kind: "onsen", filter_query: item.filter_query || "", ikyu_area_id: item.ikyu_area_id || "" }));
      return renderNavLinks(ctx, box, item.google_maps_transit_url || item.maps_url, item.navitime_url, item.navitime_hint_zh, [jumpBtn, window.AppEnhancementsUI && window.AppEnhancementsUI.buildMapPuzzleBtn(ctx, item)]);
    }
    if (item.kind === "hotel") {
      const tr = item.transit || {}, [lmTxt, lmCls] = lastMileBadge(tr.last_mile_type);
      const srcName = OTA_CTA[item.primary_source] || "去樂天旅遊睇房";
      box.appendChild(ctx.el("div", { className: "tag-row" }, [ctx.el("span", { className: lmCls, textContent: lmTxt }), ctx.el("span", { className: "tag tag-navy", textContent: tr.zone_label_zh || item.city })]));
      box.appendChild(ctx.el("h3", { textContent: item.hotel_name }));
      box.appendChild(ctx.el("p", { className: "card-meta", textContent: `入住 ${item.checkin} 至 ${item.checkout} (${item.nights}晚) · 評分 ${item.rating}` }));
      if (tr.nearest_station_zh) box.appendChild(ctx.el("p", { className: "card-meta", textContent: `最近車站：${tr.nearest_station_zh}` }));
      appendTransitSteps(ctx, box, [["1. 鐵路/高速巴", tr.step1_trunk_zh || tr.from_city_route_zh], ["2. 支線轉乘", tr.step2_local_zh || tr.from_airport_route_zh], ["3. 最後一程", tr.step3_last_mile_zh || tr.last_mile_zh]]);
      appendGalleryAndSpots(box, item, item.hotel_name);
      box.appendChild(ctx.el("p", { className: "save-text", textContent: `2大2小每晚 ${ctx.money(item.per_night_hkd)} (${item.nights}晚共 ${ctx.money(item.post_coupon_total_hkd)})` }));
      const bookBtn = ctx.el("a", { href: item.booking_url, target: "_blank", rel: "noopener noreferrer", className: "btn-primary", textContent: srcName });
      return renderNavLinks(ctx, box, tr.google_maps_transit_url || tr.google_maps_url, tr.navitime_url, tr.navitime_hint_zh, [bookBtn, window.AppEnhancementsUI && window.AppEnhancementsUI.buildMapPuzzleBtn(ctx, item)]);
    }
    const [lmTxt, lmCls] = lastMileBadge(item.last_mile_type);
    const tierTxt = item.transit_tier === "easy" ? "免自駕首選 (≤60分)" : (item.transit_tier === "long" ? "車程較長 (>2小時)" : "中程鐵路 / 直巴");
    const tierCls = item.transit_tier === "easy" ? "tag tag-good" : (item.transit_tier === "long" ? "tag tag-warn" : "tag tag-navy");
    box.appendChild(ctx.el("div", { className: "tag-row" }, [ctx.el("span", { className: lmCls, textContent: lmTxt }), ctx.el("span", { className: tierCls, textContent: tierTxt }), ctx.el("span", { className: "tag", textContent: `${item.hotel_count} 個實時優惠` })]));
    box.appendChild(ctx.el("h3", { textContent: `${region.name_zh} · ${item.label_zh}` }));
    if (item.nearest_station_zh) box.appendChild(ctx.el("p", { className: "card-meta", textContent: `最近車站：${item.nearest_station_zh}` }));
    appendTransitSteps(ctx, box, [["1. 鐵路/高速巴", item.step1_trunk_zh || item.from_city_route_zh], ["2. 支線轉乘", item.step2_local_zh || item.from_airport_route_zh], ["3. 最後一程", item.step3_last_mile_zh || item.last_mile_zh]]);
    appendGalleryAndSpots(box, item, `${region.name_zh} · ${item.label_zh}`);
    if (item.min_night_hkd > 0) box.appendChild(ctx.el("p", { className: "save-text", textContent: `2大2小每晚最平約 ${ctx.money(item.min_night_hkd)} / 晚起` }));
    const filterBtn = ctx.el("button", { type: "button", className: "btn-primary", textContent: "睇此區過夜溫泉名單" });
    filterBtn.addEventListener("click", () => ctx.jumpToHotelZone(item));
    renderNavLinks(ctx, box, item.google_maps_transit_url || item.google_maps_url, item.navitime_url, item.navitime_hint_zh, filterBtn);
  }

  function addMarker(layer, latLng, icon, ariaLabel, opts) {
    const m = window.L.marker(latLng, {
      icon, keyboard: true, alt: ariaLabel, title: ariaLabel, zIndexOffset: (opts && opts.zIndex) || 0,
    });
    if (!(opts && opts.selected)) m.bindTooltip(ariaLabel, { direction: "top", offset: [0, -14] });
    m.on("add", () => { const el = m.getElement(); if (el) el.setAttribute("aria-label", ariaLabel); });
    if (opts && opts.onClick) m.on("click", opts.onClick);
    m.addTo(layer);
    return m;
  }

  function separatePixelLatLng(lat, lng, occupiedPx, minPx) {
    const map = mapState.map;
    if (!map) return [Number(lat), Number(lng)];
    const base = map.latLngToLayerPoint([Number(lat), Number(lng)]);
    const fits = (px, py) => occupiedPx.every(([ox, oy]) => Math.hypot(px - ox, py - oy) >= minPx);
    if (fits(base.x, base.y)) { occupiedPx.push([base.x, base.y]); return [Number(lat), Number(lng)]; }
    for (let step = 1; step <= 28; step++) {
      const ang = step * 2.39996, rad = minPx + Math.floor(step / 6) * 14;
      const cx = base.x + Math.cos(ang) * rad, cy = base.y + Math.sin(ang) * rad;
      if (fits(cx, cy)) { occupiedPx.push([cx, cy]); const ll = map.layerPointToLatLng([cx, cy]); return [ll.lat, ll.lng]; }
    }
    occupiedPx.push([base.x, base.y]);
    return [Number(lat), Number(lng)];
  }

  function collectUniqueHotels(hotels, regionId) {
    const byProp = new Map();
    hotels.forEach((h) => {
      const tr = h.transit || {};
      if (!tr.lat || !tr.lng || (regionId !== "ALL_JAPAN" && tr.region_id !== regionId)) return;
      const key = `${h.hotel_name}|${tr.zone_id}`;
      const prev = byProp.get(key);
      if (!prev || Number(h.per_night_hkd) < Number(prev.per_night_hkd)) byProp.set(key, h);
    });
    return Array.from(byProp.values()).map((h) => ({ ...h, kind: "hotel", id: `HTL-${h.deal_id}` }));
  }

  function selectPin(id, ctx) {
    mapState.selectedId = id;
    if (mapState.isFullscreen && mapState.detailCollapsed) {
      mapState.detailCollapsed = false;
      syncFullscreenUI();
      invalidateKeepView();
    }
    renderRegionMap(ctx);
  }

  function plotAllMarkers(args) {
    const { ctx, ptMap, isAllJp, isSkiNorth, visibleYuru, visibleSki, visibleHotels } = args;
    [mapState.nodeLayer, mapState.yuruLayer, mapState.skiLayer, mapState.hotelLayer].forEach((lg) => lg.clearLayers());
    const occupiedPx = [];
    Object.values(ptMap).forEach((pt) => {
      if (pt.kind === "yuru" || pt.kind === "ski" || pt.kind === "hotel") return;
      const sel = mapState.selectedId === pt.id;
      const shortLbl = pt.kind === "airport" ? pt.label_zh.split(" ")[0] : `${pt.label_zh.replace("溫泉", "")}${pt.kind === "onsen" && !isAllJp ? ` (${pt.from_city_mins}m)` : ""}`;
      const showLbl = sel || (!isAllJp && !isSkiNorth && (pt.kind === "airport" || pt.kind === "city")) || (isSkiNorth && pt.kind === "airport");
      const icon = buildPinIcon(pt.kind, pt.transit_tier, shortLbl, sel, showLbl);
      const ll = separatePixelLatLng(pt.lat, pt.lng, occupiedPx, 30);
      addMarker(mapState.nodeLayer, ll, icon, pt.label_zh, { selected: sel, zIndex: sel ? 400 : 200, onClick: () => selectPin(pt.id, ctx) });
    });
    visibleYuru.forEach((s) => {
      const sel = mapState.selectedId === s.spot_id;
      const icon = buildPinIcon("yuru", "", s.pin_short_zh || s.title_zh.slice(0, 8), sel, sel);
      const ll = separatePixelLatLng(s.lat, s.lng, occupiedPx, 30);
      addMarker(mapState.yuruLayer, ll, icon, s.title_zh, { selected: sel, zIndex: sel ? 400 : 300, onClick: () => selectPin(s.spot_id, ctx) });
    });
    (visibleSki || []).forEach((r) => {
      const sel = mapState.selectedId === r.resort_id;
      const icon = buildPinIcon("ski", "", r.pin_short_zh || r.name_ja.slice(0, 8), sel, sel || isSkiNorth);
      const ll = separatePixelLatLng(r.lat, r.lng, occupiedPx, 28);
      addMarker(mapState.skiLayer, ll, icon, `${r.name_ja} (${r.title_zh})`, { selected: sel, zIndex: sel ? 420 : 320, onClick: () => selectPin(r.resort_id, ctx) });
    });
    visibleHotels.forEach((h) => {
      const sel = mapState.selectedId === h.id;
      const icon = buildPinIcon("hotel", "", h.hotel_name.slice(0, 10), sel, sel);
      const ll = separatePixelLatLng(h.transit.lat, h.transit.lng, occupiedPx, 26);
      addMarker(mapState.hotelLayer, ll, icon, `${h.hotel_name} (${ctx.money(h.per_night_hkd)}/晚)`, { selected: sel, zIndex: sel ? 400 : 50, onClick: () => selectPin(h.id, ctx) });
    });
  }

  function renderRegionMap(ctx) {
    mapState.lastCtx = ctx;
    const L = window.L;
    const regions = (ctx.state.data && ctx.state.data.map_regions) || [];
    const region = regions.find((r) => r.id === ctx.state.mapRegion) || regions[0];
    const mapObj = ensureMap(ctx);
    if (!region || !mapObj || !L) return;

    mapState.edgeLayer.clearLayers();
    const airports = (region.airport_nodes && region.airport_nodes.length) ? region.airport_nodes : [region.airport_node];
    const ptMap = {};
    const bounds = L.latLngBounds([]);
    const isAllJp = region.id === "ALL_JAPAN";

    airports.filter(Boolean).forEach((a) => { ptMap[a.id] = { ...a, kind: "airport" }; bounds.extend([a.lat, a.lng]); });
    region.nodes.forEach((n) => { ptMap[n.zone_id] = { ...n, id: n.zone_id }; bounds.extend([n.lat, n.lng]); });
    (region.edges || []).forEach((edge) => {
      const a = ptMap[edge.from_id], b = ptMap[edge.to_id];
      if (!a || !b) return;
      const pts = [[a.lat, a.lng], ...(edge.waypoints || []), [b.lat, b.lng]];
      const isBus = edge.mode === "bus";
      L.polyline(pts, { color: isBus ? "#14633A" : "#0F2D52", weight: isBus ? 3 : 3.5, opacity: 0.82, dashArray: isBus ? "8, 6" : null }).bindTooltip(edge.label_zh, { sticky: true }).addTo(mapState.edgeLayer);
    });

    const yuruSpots = (ctx.state.data && ctx.state.data.yuru_camp_spots) || [];
    const visibleYuru = mapState.showYuru
      ? yuruSpots.filter((s) => isAllJp || (Array.isArray(s.map_regions) ? s.map_regions.includes(region.id) : region.id === "NAGANO"))
      : [];
    visibleYuru.forEach((s) => { ptMap[s.spot_id] = { ...s, id: s.spot_id, kind: "yuru" }; if (region.id === "NAGANO") bounds.extend([s.lat, s.lng]); });

    const isSkiNorth = region.id === "SKI_NORTH";
    const visibleSki = window.SkiOnsenMapUI ? window.SkiOnsenMapUI.visibleResorts(ctx, region.id, isAllJp, mapState.showSki) : [];
    visibleSki.forEach((r) => { ptMap[r.resort_id] = { ...r, id: r.resort_id, kind: "ski" }; if (isSkiNorth) bounds.extend([r.lat, r.lng]); });
    const visibleHotels = mapState.showHotels ? collectUniqueHotels(ctx.state.data.hotels || [], region.id) : [];
    visibleHotels.forEach((h) => { ptMap[h.id] = h; });
    if (!mapState.selectedId || !ptMap[mapState.selectedId]) {
      const defSki = isSkiNorth ? (visibleSki.find((r) => r.resort_id === "SKI-10") || visibleSki[0]) : null;
      const def = defSki || region.nodes.find((n) => n.kind === "onsen") || region.nodes[0] || airports[0];
      mapState.selectedId = def ? (def.resort_id || def.zone_id || def.id) : null;
    }
    const isNewRegion = mapState.lastRegion !== region.id;
    mapState.lastRegion = region.id;
    mapState.lastBounds = bounds;
    mapState.lastRenderArgs = { ctx, ptMap, isAllJp, isSkiNorth, visibleYuru, visibleSki, visibleHotels };
    if (isNewRegion || mapObj.getSize().y === 0) {
      if (mapObj.getContainer().offsetHeight > 0) {
        mapObj.invalidateSize(false);
        fitRegionBounds();
        if (!mapState.tileLayer) setBasemap(mapState.basemapKey, ctx);
      } else {
        refreshMapSize();
      }
    }
    plotAllMarkers(mapState.lastRenderArgs);
    renderDetail(ctx, region, ptMap[mapState.selectedId]);
  }

  function wireMapEvents(ctx) {
    const bmWrap = ctx.byId("map-basemap-toggle");
    if (bmWrap) {
      bmWrap.querySelectorAll("[data-basemap]").forEach((btn) => btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-basemap") || "street";
        syncBasemapButtons(key);
        setBasemap(key, ctx);
        ctx.announce("已切換地圖底圖風格");
      }));
    }
    const fsBtn = ctx.byId("map-fullscreen-btn");
    if (fsBtn) fsBtn.addEventListener("click", () => setFullscreen(!mapState.isFullscreen, ctx, true));
    const dtlBtn = ctx.byId("map-detail-toggle");
    if (dtlBtn) dtlBtn.addEventListener("click", () => {
      mapState.detailCollapsed = !mapState.detailCollapsed;
      syncFullscreenUI();
      invalidateKeepView();
    });
    if (!mapState.globalFsBound) {
      mapState.globalFsBound = true;
      document.addEventListener("keydown", (e) => {
        const lb = document.getElementById("photo-lightbox");
        if (e.key === "Escape" && mapState.isFullscreen && !(lb && lb.open)) setFullscreen(false, mapState.lastCtx || ctx, false);
      });
      document.addEventListener("fullscreenchange", () => {
        if (!document.fullscreenElement && mapState.isFullscreen) setFullscreen(false, mapState.lastCtx || ctx, false);
      });
    }
    const resetBtn = ctx.byId("map-reset-view");
    if (resetBtn) resetBtn.addEventListener("click", () => { refreshMapSize(); ctx.announce("已重設地圖視野"); });
    [["map-toggle-ski", "showSki"], ["map-toggle-yuru", "showYuru"], ["map-toggle-hotels", "showHotels"]].forEach(([id, prop]) => {
      const btn = ctx.byId(id);
      if (btn) btn.addEventListener("click", () => {
        mapState[prop] = !mapState[prop];
        btn.classList.toggle("is-active", mapState[prop]); btn.setAttribute("aria-pressed", mapState[prop] ? "true" : "false");
        renderRegionMap(ctx);
      });
    });
    const routesTab = ctx.byId("tab-routes");
    if (routesTab) routesTab.addEventListener("change", () => { if (routesTab.checked) refreshMapSize(); });
    window.addEventListener("resize", () => { if (routesTab && routesTab.checked) (mapState.isFullscreen ? invalidateKeepView : refreshMapSize)(); });
  }

  function focusPinOnRegion(ctx, opts) {
    const { reg, toggleId, prop, id, latLng, msg } = opts;
    ctx.state.mapRegion = reg;
    const chipWrap = ctx.byId("map-region-chips");
    if (chipWrap) chipWrap.querySelectorAll(".chip-btn").forEach((b) => b.classList.toggle("is-active", b.getAttribute("data-region") === reg));
    mapState[prop] = true;
    const btn = ctx.byId(toggleId);
    if (btn) { btn.classList.add("is-active"); btn.setAttribute("aria-pressed", "true"); }
    mapState.selectedId = id;
    renderRegionMap(ctx);
    if (latLng && mapState.map) mapState.map.setView(latLng, Math.max(mapState.map.getZoom(), 10));
    const mapEl = ctx.byId("region-leaflet-map");
    if (mapEl) mapEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
    ctx.announce(msg);
  }

  function focusYuruSpot(ctx, spot) {
    if (!spot) return;
    const reg = (Array.isArray(spot.map_regions) ? spot.map_regions : []).find((r) => r !== "ALL_JAPAN") || "NAGANO";
    focusPinOnRegion(ctx, { reg, toggleId: "map-toggle-yuru", prop: "showYuru", id: spot.spot_id, latLng: [spot.lat, spot.lng], msg: `已在地圖定位：${spot.title_zh}` });
  }

  function openSkiMap(ctx, r) {
    [["map-toggle-yuru", "showYuru"], ["map-toggle-hotels", "showHotels"]].forEach(([id, p]) => { mapState[p] = false; const b = ctx.byId(id); if (b) { b.classList.remove("is-active"); b.setAttribute("aria-pressed", "false"); } });
    if (!isLocalFile) { syncBasemapButtons("gmap"); if (mapState.map) setBasemap("gmap", ctx); else mapState.basemapKey = "gmap"; }
    focusPinOnRegion(ctx, { reg: "SKI_NORTH", toggleId: "map-toggle-ski", prop: "showSki", id: r ? r.resort_id : "SKI-10", latLng: r ? [r.lat, r.lng] : null, msg: r ? `已在 Google Maps 底圖定位：${r.name_ja}` : "已切換至名古屋以北・28 大滑雪溫泉渡假村 Google Maps 視圖" });
  }

  window.LeafletMapUI = { renderRegionMap, wireMapEvents, focusYuruSpot, focusSkiResort: openSkiMap, openSkiMap, lastMileBadge, getMap: () => mapState.map, exitFullscreen: () => setFullscreen(false, mapState.lastCtx, false), clearSelection: () => { mapState.selectedId = null; }, refreshMapSize };
})();
