"""Build dedicated full-screen single Google Map page (public/ski-map.html) for 28 Nagoya-north ski & onsen resorts."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;height:100dvh;overflow:hidden;font-family:-apple-system,BlinkMacSystemFont,"Noto Sans TC","Hiragino Sans","Yu Gothic",sans-serif;background:#e5e7eb;color:#111827}
#map{position:fixed;inset:0;width:100%;height:100dvh;z-index:1}
button,a{cursor:pointer}
button:focus-visible,a:focus-visible{outline:3px solid #B83227;outline-offset:2px}
.top-bar{position:fixed;top:8px;left:8px;right:8px;z-index:500;display:flex;flex-direction:column;gap:6px;pointer-events:none}
.bar-row{display:flex;align-items:center;gap:6px;flex-wrap:wrap;pointer-events:auto}
.pill-card{background:rgba(255,255,255,.97);border:1px solid rgba(15,23,42,.18);border-radius:12px;padding:4px 8px;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.brand{font-weight:800;font-size:13.5px;color:#0F2D52;white-space:nowrap;margin:0;line-height:1.2}
.top-link{font-size:12px;font-weight:700;color:#0F2D52;text-decoration:none;background:#EFF6FF;border:1px solid #93C5FD;border-radius:8px;padding:0 10px;min-height:44px;min-width:44px;display:inline-flex;align-items:center;justify-content:center;white-space:nowrap}
.top-link:hover{background:#DBEAFE}
.bm-group{display:flex;gap:5px;flex-wrap:wrap}
.bm-btn,.flt-btn{border:1px solid #64748B;background:rgba(255,255,255,.97);color:#0F172A;font-size:12px;font-weight:700;padding:0 11px;min-height:44px;min-width:44px;display:inline-flex;align-items:center;justify-content:center;border-radius:999px;cursor:pointer;white-space:nowrap}
.bm-btn.on,.flt-btn.on{background:#0F2D52;color:#fff;border-color:#0F2D52}
.chip-strip{display:flex;gap:6px;overflow-x:auto;padding-bottom:2px;scrollbar-width:none;-webkit-overflow-scrolling:touch;max-width:100%;pointer-events:auto}
.chip-strip::-webkit-scrollbar{display:none}
.pin-wrap{display:flex;align-items:center;gap:4px;transform:translate(-22px,-12px)}
.pin-num{height:24px;padding:0 6px;border-radius:999px;color:#fff;font-weight:800;font-size:11px;display:inline-flex;align-items:center;justify-content:center;gap:2px;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.35);white-space:nowrap}
.pin-num.star{box-shadow:0 0 0 2.5px #FACC15,0 2px 8px rgba(0,0,0,.4)}
.pin-num.sel{transform:scale(1.18);box-shadow:0 0 0 3px #111827,0 4px 12px rgba(0,0,0,.45)}
.pin-lbl{background:rgba(255,255,255,.96);color:#0F172A;font-size:11px;font-weight:700;padding:2px 6px;border-radius:6px;border:1px solid rgba(15,23,42,.25);white-space:nowrap}
.htl-wrap{display:flex;align-items:center;gap:3px;transform:translate(-11px,-11px)}
.htl-dot{width:22px;height:22px;border-radius:999px;background:#C2410C;color:#fff;font-size:12px;display:flex;align-items:center;justify-content:center;border:2px solid #fff;flex:0 0 22px}
.htl-dot.sel{transform:scale(1.22);box-shadow:0 0 0 2.5px #111827}
.htl-lbl{background:#FFF7ED;color:#9A3412;font-size:10.5px;font-weight:700;padding:1.5px 5px;border-radius:6px;border:1px solid #C2410C;white-space:nowrap}
.anchor-wrap{display:flex;align-items:center;gap:4px;transform:translate(-14px,-14px)}
.anchor-dot{width:28px;height:28px;border-radius:8px;color:#fff;font-size:14px;display:flex;align-items:center;justify-content:center;border:2px solid #fff}
.anchor-lbl{background:#0F172A;color:#fff;font-size:11.5px;font-weight:800;padding:3px 7px;border-radius:6px;white-space:nowrap}
.detail-card{position:fixed;left:12px;bottom:12px;z-index:520;width:min(450px,calc(100vw - 24px));max-height:60dvh;overflow-y:auto;background:#fff;border:1px solid #94A3B8;border-radius:14px;padding:12px 14px;box-shadow:0 12px 32px rgba(15,23,42,.22)}
.detail-card[hidden]{display:none}
.dc-head{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.dc-close{border:1px solid #64748B;background:#F1F5F9;color:#0F172A;width:44px;height:44px;border-radius:999px;font-size:16px;font-weight:700;cursor:pointer;flex:0 0 44px;display:inline-flex;align-items:center;justify-content:center}
.dc-badges{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:6px}
.tag{font-size:11px;font-weight:700;padding:2px 7px;border-radius:999px;background:#EFF6FF;color:#1D4ED8}
.tag-g{background:#DCFCE7;color:#166534}.tag-b{background:#E0F2FE;color:#0369A1}.tag-o{background:#FEF3C7;color:#92400E}.tag-r{background:#FEE2E2;color:#B91C1C}
.dc-ja{font-size:15px;font-weight:800;color:#0F172A;line-height:1.35}
.dc-zh{font-size:12.5px;font-weight:700;color:#334155;margin:2px 0 6px}
.dc-meta{font-size:12px;color:#334155;line-height:1.45;margin-bottom:4px}
.dc-hi{border-radius:8px;padding:7px 9px;margin:6px 0;font-size:12px;line-height:1.45;border:1px solid #94A3B8}
.dc-hi-slope{background:#F0FDF4;border-color:#15803D;color:#14532D}
.dc-hi-slope.warn{background:#FFFBEB;border-color:#B45309;color:#78350F}
.dc-hi-bus{background:#EFF6FF;border-color:#1D4ED8;color:#1E3A8A}
.dc-hi-bus.warn{background:#FFF7ED;border-color:#C2410C;color:#9A3412}
.dc-transit{background:#F8FAFC;border:1px solid #CBD5E1;border-radius:8px;padding:7px 9px;margin:7px 0;font-size:12px;line-height:1.45;color:#1E293B}
.dc-actions{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:8px}
.act-btn{text-align:center;text-decoration:none;font-size:12px;font-weight:700;padding:6px 8px;min-height:44px;display:inline-flex;align-items:center;justify-content:center;border-radius:8px;border:1px solid #64748B;background:#fff;color:#0F2D52}
.act-btn.pri{background:#0F2D52;color:#fff;border-color:#0F2D52}
.act-btn.bus{background:#0369A1;color:#fff;border-color:#0369A1}
.list-drawer{position:fixed;right:12px;top:148px;bottom:64px;z-index:510;width:min(340px,calc(100vw - 24px));background:#fff;border:1px solid #94A3B8;border-radius:14px;box-shadow:0 12px 32px rgba(15,23,42,.22);display:flex;flex-direction:column;overflow:hidden}
.list-drawer[hidden]{display:none}
.ld-head{padding:6px 10px;border-bottom:1px solid #CBD5E1;display:flex;justify-content:space-between;align-items:center;font-weight:800;font-size:13px;color:#0F2D52}
.ld-body{overflow-y:auto;padding:6px}
.ld-row{width:100%;text-align:left;border:none;background:transparent;padding:8px;min-height:48px;border-radius:8px;display:flex;align-items:flex-start;gap:8px;cursor:pointer;border-bottom:1px solid #E2E8F0}
.ld-row:hover,.ld-row.sel{background:#EFF6FF}
.ld-num{width:24px;height:24px;border-radius:999px;color:#fff;font-size:11px;font-weight:800;display:flex;align-items:center;justify-content:center;flex:0 0 24px;margin-top:2px}
.ld-txt{min-width:0}.ld-ja{font-size:12px;font-weight:700;color:#0F172A;line-height:1.3}.ld-sub{font-size:11px;color:#334155;margin-top:2px}
.legend-pill{position:fixed;right:12px;bottom:24px;z-index:480;max-width:calc(100vw - 24px);background:rgba(15,23,42,.95);color:#F8FAFC;font-size:11px;font-weight:700;line-height:1.4;padding:6px 11px;border-radius:999px}
.leaflet-top.leaflet-left{top:auto;bottom:68px;left:auto;right:12px}
.leaflet-control-zoom a{width:44px!important;height:44px!important;line-height:44px!important;font-size:20px!important}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
@media (max-width:640px){
  .top-bar{top:6px;left:6px;right:6px;gap:5px}
  .pill-card{padding:4px 6px;gap:5px}
  .brand{font-size:12px}
  .bm-btn,.flt-btn{font-size:11.5px;padding:0 9px}
  .detail-card{left:8px;right:8px;bottom:8px;width:auto;max-height:54dvh}
  .list-drawer{top:160px;right:8px;left:8px;width:auto;bottom:8px}
  .legend-pill{left:8px;right:8px;bottom:22px;border-radius:10px;font-size:10.5px;padding:5px 8px}
  .leaflet-top.leaflet-left{bottom:88px;right:8px}
}
"""

_JS = r"""
(function () {
  "use strict";
  const RESORTS = Array.isArray(window.SKI_RESORTS) ? window.SKI_RESORTS : [];
  const TIER_COLORS = { S: "#15803D", A: "#0369A1", B: "#B45309" };
  const TIER_BADGES = {
    S: ["tag-g", "🟢 S級大人小童零經驗首選"],
    A: ["tag-b", "🔵 A級初學友善"],
    B: ["tag-o", "⚠️ B級斜度偏急"],
  };
  const BUS_BADGES = {
    no_rsv: ["tag-g", "🟢 巴士免預約/純鐵路"],
    rsv_req: ["tag-o", "🟠 須事前預約巴士"],
    tour_taxi: ["tag-r", "⚠️ 需直通巴或轉的士"],
  };
  const HASH_FILTERS = { "#beginner": "TIER_S", "#best": "BEST_FIT", "#no-rsv": "NO_RSV" };
  const BASEMAPS = window.SKI_BASEMAPS || {};
  const ANCHORS = [
    { id: "NGO_AIR", icon: "✈️", color: "#991B1B", label: "名古屋中部機場 NGO (12/22抵)", lat: 34.8584, lng: 136.8054 },
    { id: "NGO_STA", icon: "🚉", color: "#0F172A", label: "JR 名古屋駅 (頭3晚 12/22-25)", lat: 35.1709, lng: 136.8815 },
    { id: "KMQ_AIR", icon: "✈️", color: "#991B1B", label: "小松機場 KMQ (尾3-4晚・1/2飛)", lat: 36.3946, lng: 136.4065 },
  ];
  const CORRIDOR_LINES = [
    { color: "#DC2626", name: "北陸西線：名古屋 ➔ 福井勝山・白山 ➔ 小松機場 KMQ", pts: [[34.8584,136.8054],[35.1709,136.8815],[35.647,136.077],[36.07113,136.57469],[36.21623,136.72958],[36.3946,136.4065]] },
    { color: "#D97706", name: "岐阜飛驒中線：名古屋 ➔ 郡上・高山・平湯 ➔ 白川鄉 ➔ 小松機場 KMQ", pts: [[35.1709,136.8815],[35.9659,136.87837],[36.1408,137.2514],[36.1739,137.56226],[36.257,136.906],[36.578,136.648],[36.3946,136.4065]] },
    { color: "#0284C7", name: "長野＋北陸新幹線東線：名古屋 ➔ 松本 ➔ 長野・上越妙高 ➔ 北陸新幹線直達小松 KMQ", pts: [[35.1709,136.8815],[36.2308,137.9645],[36.6431,138.1887],[36.88631,138.15349],[36.9899,138.18214],[36.7017,137.2133],[36.578,136.648],[36.3946,136.4065]] },
  ];

  const st = { filter: "ALL", basemap: "gmap_zh", showHotels: true, showLabels: true, showList: false, selectedId: null, tileErr: 0, fallback: false };
  const byId = (id) => document.getElementById(id);
  const esc = (s) => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const fmtBusLbl = (r) => { const raw = r.bus_official_label_zh || "官方巴士預約"; return /^[🚌🚆🎿]/u.test(raw) ? raw : `🚌 ${raw}`; };

  const map = L.map("map", { center: [36.22, 137.45], zoom: 8, zoomControl: true, attributionControl: true });
  let tileLayer = null;
  const lineLayer = L.layerGroup().addTo(map);
  const anchorLayer = L.layerGroup().addTo(map);
  const skiLayer = L.layerGroup().addTo(map);
  const hotelLayer = L.layerGroup().addTo(map);

  function setBasemap(key) {
    const bm = BASEMAPS[key] || BASEMAPS.gmap_zh;
    st.basemap = key; st.tileErr = 0;
    if (tileLayer) map.removeLayer(tileLayer);
    tileLayer = L.tileLayer(bm.url, { maxZoom: bm.maxZoom, attribution: bm.attr });
    tileLayer.on("tileerror", () => {
      if (++st.tileErr >= 4 && !st.fallback && key !== "osm") { st.fallback = true; setBasemap("osm"); }
    });
    tileLayer.addTo(map);
    document.querySelectorAll(".bm-btn[data-bm]").forEach((b) => b.classList.toggle("on", b.dataset.bm === key));
  }

  function drawStatic() {
    lineLayer.clearLayers(); anchorLayer.clearLayers();
    CORRIDOR_LINES.forEach((c) => {
      L.polyline(c.pts, { color: c.color, weight: 2.5, opacity: 0.5, dashArray: "7, 6" }).bindTooltip(c.name, { sticky: true }).addTo(lineLayer);
    });
    ANCHORS.forEach((a) => {
      const icon = L.divIcon({
        className: "", iconSize: [28, 28], iconAnchor: [0, 0],
        html: `<div class="anchor-wrap"><span class="anchor-dot" style="background:${a.color}">${a.icon}</span><span class="anchor-lbl">${esc(a.label)}</span></div>`,
      });
      L.marker([a.lat, a.lng], { icon, zIndexOffset: 250 }).addTo(anchorLayer);
    });
  }

  function filteredResorts() {
    return RESORTS.map((r, i) => ({ ...r, idx: i + 1 })).filter((r) => {
      if (st.filter === "ALL") return true;
      if (st.filter === "TIER_S") return r.beginner_tier === "S";
      if (st.filter === "BEST_FIT") return r.beginner_tier === "S" && Boolean(r.ngo_kmq_fit) && r.bus_booking_status !== "tour_taxi";
      if (st.filter === "NO_RSV") return r.bus_booking_status === "no_rsv";
      if (st.filter === "RSV_REQ") return r.bus_booking_status === "rsv_req";
      if (st.filter === "TIER_A") return r.beginner_tier === "A";
      if (st.filter === "TIER_B") return r.beginner_tier === "B";
      return r.corridor === st.filter;
    });
  }

  function separatePx(lat, lng, occ, minPx) {
    const base = map.latLngToLayerPoint([Number(lat), Number(lng)]);
    const ok = (x, y) => occ.every(([ox, oy]) => Math.hypot(x - ox, y - oy) >= minPx);
    if (ok(base.x, base.y)) { occ.push([base.x, base.y]); return [Number(lat), Number(lng)]; }
    for (let s = 1; s <= 28; s++) {
      const ang = s * 2.39996, rad = minPx + Math.floor(s / 6) * 12;
      const cx = base.x + Math.cos(ang) * rad, cy = base.y + Math.sin(ang) * rad;
      if (ok(cx, cy)) { occ.push([cx, cy]); const ll = map.layerPointToLatLng([cx, cy]); return [ll.lat, ll.lng]; }
    }
    occ.push([base.x, base.y]);
    return [Number(lat), Number(lng)];
  }

  function showDetail(r) {
    st.selectedId = r.resort_id;
    const card = byId("detail-card");
    const tierCol = TIER_COLORS[r.beginner_tier] || "#0369A1";
    const [tCls, tTxt] = TIER_BADGES[r.beginner_tier] || TIER_BADGES.A;
    const [bCls, bTxt] = BUS_BADGES[r.bus_booking_status] || BUS_BADGES.rsv_req;
    const star = r.ngo_kmq_fit ? '<span class="tag tag-o">⭐ 順路小松</span>' : "";
    const hotelJa = r.hotel_ja || r.name_ja;
    const linkZh = r.link_zh || (r.access_type === "direct" ? "徒歩0-3分直結" : "接駁車／至近");
    card.innerHTML = `
      <div class="dc-head">
        <div class="dc-badges">
          <span class="tag" style="background:${tierCol};color:#fff">#${r.idx}</span>
          <span class="tag ${tCls}">${tTxt}</span>
          <span class="tag ${bCls}">${bTxt}</span>
          ${star}
        </div>
        <button type="button" class="dc-close" id="dc-close-btn" aria-label="關閉">✕</button>
      </div>
      <div class="dc-ja">${esc(r.name_ja)}</div>
      <div class="dc-zh">${esc(r.title_zh)}</div>
      <div class="dc-meta">⛷️ <b>滑雪場：</b>${esc(r.ski_ja)}</div>
      <div class="dc-meta">♨️ <b>溫泉酒店：</b>${esc(hotelJa)}（${esc(r.onsen_ja)}）</div>
      <div class="dc-meta">🔗 <b>雪場⇄酒店距離：</b>${esc(linkZh)}</div>
      <div class="dc-hi dc-hi-slope${r.beginner_tier === "B" ? " warn" : ""}">🔰 <b>大人＋小童初學斜度：</b>${esc(r.beginner_slope_ja || r.kids_zh)}</div>
      <div class="dc-hi dc-hi-bus${r.bus_booking_status === "no_rsv" ? "" : " warn"}">🚌 <b>免自駕巴士預約＆班次：</b>${esc(r.bus_booking_zh || r.from_nagoya_zh)}</div>
      <div class="dc-meta">⛄ ${esc(r.kids_zh)} ｜ ❄️ ${esc(r.dec_snow_zh)}</div>
      <div class="dc-transit">
        <div>🚆 <b>名古屋出發：</b>${esc(r.from_nagoya_zh)}</div>
        <div style="margin-top:3px">✈️ <b>往小松機場 KMQ：</b>${esc(r.to_komatsu_zh)}</div>
      </div>
      <div class="dc-actions">
        <a class="act-btn pri" target="_blank" rel="noopener noreferrer" href="${esc(r.jalan_2a2c_url)}">🏨 Jalan 2大2小 查房</a>
        <a class="act-btn bus" target="_blank" rel="noopener noreferrer" href="${esc(r.bus_official_url || r.maps_url)}">${esc(fmtBusLbl(r))}</a>
        <a class="act-btn" target="_blank" rel="noopener noreferrer" href="${esc(r.ski_maps_url || r.maps_url)}">⛷️ Google Maps 睇滑雪場</a>
        <a class="act-btn" target="_blank" rel="noopener noreferrer" href="${esc(r.hotel_maps_url || r.maps_url)}">♨️ Google Maps 睇溫泉酒店</a>
        <a class="act-btn" target="_blank" rel="noopener noreferrer" href="${esc(r.gmap_from_nagoya_url)}">🚆 名古屋出發路線</a>
        <a class="act-btn" target="_blank" rel="noopener noreferrer" href="${esc(r.gmap_to_komatsu_url)}">✈️ 往小松機場路線</a>
      </div>`;
    card.hidden = false;
    byId("dc-close-btn").addEventListener("click", () => { card.hidden = true; st.selectedId = null; plotPins(false); renderList(); });
    plotPins(false);
    renderList();
  }

  function plotPins(shouldFit) {
    skiLayer.clearLayers();
    hotelLayer.clearLayers();
    const list = filteredResorts();
    const bounds = L.latLngBounds([[35.1709, 136.8815], [36.3946, 136.4065]]);
    const occ = [];
    const zoom = map.getZoom();
    list.forEach((r) => {
      const sLat = Number(r.ski_lat ?? r.lat), sLng = Number(r.ski_lng ?? r.lng);
      const hLat = Number(r.hotel_lat ?? r.lat), hLng = Number(r.hotel_lng ?? r.lng);
      const tierCol = TIER_COLORS[r.beginner_tier] || "#0369A1";
      const sel = st.selectedId === r.resort_id;
      bounds.extend([sLat, sLng]);
      if (st.showHotels) bounds.extend([hLat, hLng]);

      L.circle([sLat, sLng], {
        radius: 600, color: tierCol, weight: sel ? 3 : 2, fillColor: "#38BDF8", fillOpacity: sel ? 0.3 : 0.22,
      }).on("click", () => showDetail(r)).addTo(skiLayer);

      const sLL = separatePx(sLat, sLng, occ, 26);
      const sLbl = (st.showLabels || sel) ? `<span class="pin-lbl">⛷️ ${esc(r.pin_short_zh)}${r.ngo_kmq_fit ? " ⭐" : ""}</span>` : "";
      const sIcon = L.divIcon({
        className: "", iconSize: [44, 24], iconAnchor: [0, 0],
        html: `<div class="pin-wrap"><span class="pin-num${r.ngo_kmq_fit ? " star" : ""}${sel ? " sel" : ""}" style="background:${tierCol}">⛷️ #${r.idx}</span>${sLbl}</div>`,
      });
      L.marker(sLL, { icon: sIcon, zIndexOffset: sel ? 650 : 380 })
        .bindTooltip(`⛷️ ${r.ski_ja}（${r.beginner_tier || "A"}級）`, { direction: "top", offset: [0, -14] })
        .on("click", () => showDetail(r))
        .addTo(skiLayer);

      if (st.showHotels) {
        const hotelJa = r.hotel_ja || r.name_ja;
        const linkZh = r.link_zh || (r.access_type === "direct" ? "徒歩0-3分直結" : "接駁車／至近");
        const isDirect = r.access_type === "direct";
        const connOpts = isDirect
          ? { color: "#15803D", weight: sel ? 4 : 2.5, opacity: 0.9 }
          : { color: "#C2410C", weight: sel ? 4 : 2.5, opacity: 0.9, dashArray: "6,5" };
        L.polyline([[sLat, sLng], [hLat, hLng]], connOpts)
          .bindTooltip(`${r.ski_ja} ⇄ ${hotelJa}：${linkZh}`, { sticky: true })
          .addTo(hotelLayer);

        const hLL = separatePx(hLat, hLng, occ, 20);
        const hLbl = (zoom >= 11 || sel) ? `<span class="htl-lbl">♨️ ${esc(hotelJa)}</span>` : "";
        const hIcon = L.divIcon({
          className: "", iconSize: [22, 22], iconAnchor: [0, 0],
          html: `<div class="htl-wrap"><span class="htl-dot${sel ? " sel" : ""}">♨️</span>${hLbl}</div>`,
        });
        L.marker(hLL, { icon: hIcon, zIndexOffset: sel ? 620 : 320 })
          .bindTooltip(`♨️ ${hotelJa}（${linkZh}）`, { direction: "top", offset: [0, -10] })
          .on("click", () => showDetail(r))
          .addTo(hotelLayer);
      }
    });
    if (shouldFit && bounds.isValid()) map.fitBounds(bounds, { paddingTopLeft: [24, 124], paddingBottomRight: [24, 64], maxZoom: 10 });
  }

  function renderList() {
    const body = byId("ld-body");
    const list = filteredResorts();
    byId("ld-title").textContent = `⛷️♨️ 名古屋以北滑雪溫泉 (${list.length} 間)`;
    body.innerHTML = "";
    list.forEach((r) => {
      const tierCol = TIER_COLORS[r.beginner_tier] || "#0369A1";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ld-row" + (st.selectedId === r.resort_id ? " sel" : "");
      btn.innerHTML = `<span class="ld-num" style="background:${tierCol}">${r.idx}</span><div class="ld-txt"><div class="ld-ja">${esc(r.name_ja)}</div><div class="ld-sub">${esc(r.beginner_tier || "A")}級${r.ngo_kmq_fit ? " · ⭐順路小松" : ""} · ${esc((r.link_zh || r.onsen_ja || "").slice(0, 26))}</div></div>`;
      btn.addEventListener("click", () => {
        const sLat = Number(r.ski_lat ?? r.lat), sLng = Number(r.ski_lng ?? r.lng);
        map.setView([sLat, sLng], Math.max(map.getZoom(), 12), { animate: true });
        showDetail(r);
        if (window.innerWidth <= 640) { st.showList = false; syncListDrawer(); }
      });
      body.appendChild(btn);
    });
  }

  function setFilter(flt, shouldFit) {
    st.filter = flt || "ALL";
    document.querySelectorAll(".flt-btn[data-flt]").forEach((x) => x.classList.toggle("on", x.dataset.flt === st.filter));
    plotPins(shouldFit);
    renderList();
  }

  function syncListDrawer() {
    const ld = byId("list-drawer"), tb = document.querySelector(".top-bar");
    if (st.showList && tb) ld.style.top = `${Math.ceil(tb.getBoundingClientRect().bottom) + 8}px`;
    if (st.showList && window.innerWidth <= 640) byId("detail-card").hidden = true;
    ld.hidden = !st.showList;
    byId("btn-list").classList.toggle("on", st.showList);
  }
  window.addEventListener("resize", () => { if (st.showList) syncListDrawer(); });

  document.querySelectorAll(".bm-btn[data-bm]").forEach((b) => b.addEventListener("click", () => setBasemap(b.dataset.bm)));
  document.querySelectorAll(".flt-btn[data-flt]").forEach((b) => b.addEventListener("click", () => setFilter(b.dataset.flt, true)));
  byId("btn-hotels").addEventListener("click", () => {
    st.showHotels = !st.showHotels;
    byId("btn-hotels").classList.toggle("on", st.showHotels);
    plotPins(false);
  });
  byId("btn-labels").addEventListener("click", () => {
    st.showLabels = !st.showLabels;
    byId("btn-labels").classList.toggle("on", st.showLabels);
    plotPins(false);
  });
  byId("btn-list").addEventListener("click", () => { st.showList = !st.showList; syncListDrawer(); });
  byId("ld-close").addEventListener("click", () => { st.showList = false; syncListDrawer(); });
  map.on("zoomend", () => plotPins(false));
  window.addEventListener("hashchange", () => {
    const h = HASH_FILTERS[String(window.location.hash || "").toLowerCase()];
    if (h) setFilter(h, true);
  });

  setBasemap("gmap_zh");
  drawStatic();
  const initHash = HASH_FILTERS[String(window.location.hash || "").toLowerCase()];
  setFilter(initHash || "ALL", true);
})();
"""


def write_standalone_ski_map(
    project_root: Path, resorts: list[dict[str, Any]] | tuple[dict[str, Any], ...]
) -> Path:
    """Compile self-contained full-screen Google Map page at public/ski-map.html."""
    leaflet_dir = project_root / "vendor" / "leaflet"
    leaflet_css = (leaflet_dir / "leaflet.css").read_text(encoding="utf-8")
    leaflet_js = (leaflet_dir / "leaflet.js").read_text(encoding="utf-8")
    data_json = json.dumps(list(resorts), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    total = len(resorts)
    s_cnt = sum(1 for r in resorts if r.get("beginner_tier") == "S")
    best_cnt = sum(
        1 for r in resorts
        if r.get("beginner_tier") == "S"
        and r.get("ngo_kmq_fit")
        and r.get("bus_booking_status") != "tour_taxi"
    )
    no_rsv_cnt = sum(1 for r in resorts if r.get("bus_booking_status") == "no_rsv")
    rsv_req_cnt = sum(1 for r in resorts if r.get("bus_booking_status") == "rsv_req")
    a_cnt = sum(1 for r in resorts if r.get("beginner_tier") == "A")
    b_cnt = sum(1 for r in resorts if r.get("beginner_tier") == "B")
    basemaps_json = json.dumps({
        "gmap_zh": {"url": os.environ.get("MAP_TILE_GMAP_URL", "https://mt1.google.com/vt/lyrs=m&hl=zh-TW&x={x}&y={y}&z={z}"), "maxZoom": 20, "attr": "Map data &copy; Google"},
        "gmap_ja": {"url": os.environ.get("MAP_TILE_GMAP_JA_URL", "https://mt1.google.com/vt/lyrs=m&hl=ja&x={x}&y={y}&z={z}"), "maxZoom": 20, "attr": "Map data &copy; Google (日本語)"},
        "gmap_ter": {"url": os.environ.get("MAP_TILE_GMAP_TERRAIN_URL", "https://mt1.google.com/vt/lyrs=p&hl=ja&x={x}&y={y}&z={z}"), "maxZoom": 20, "attr": "Map data &copy; Google 地形図"},
        "gmap_sat": {"url": os.environ.get("MAP_TILE_GMAP_SAT_URL", "https://mt1.google.com/vt/lyrs=y&hl=ja&x={x}&y={y}&z={z}"), "maxZoom": 20, "attr": "Map data &copy; Google 衛星実景"},
        "osm": {"url": os.environ.get("MAP_TILE_STREET_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png"), "maxZoom": 19, "attr": "&copy; OpenStreetMap"},
    }, ensure_ascii=False, separators=(",", ":"))
    c_cnt = lambda c: sum(1 for r in resorts if r.get("corridor") == c)

    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="icon" type="image/svg+xml" href="/icon.svg">
<title>名古屋以北 28 大滑雪場＋溫泉酒店 · 單一 Google Map 總覽</title>
<style>{leaflet_css}\n{_CSS}</style>
</head>
<body>
<main id="map" aria-label="名古屋以北 28 大滑雪場與溫泉酒店 Google Map"></main>
<header class="top-bar">
  <div class="bar-row">
    <div class="pill-card">
      <h1 class="brand">⛷️♨️ 名古屋以北 {total} 大滑雪場＋溫泉酒店 · 單一 Google Map</h1>
      <a class="top-link" href="/">← 返回主頁</a>
      <a class="top-link" href="/hirayu">♨️ 平湯27間</a>
      <a class="top-link" href="/nagoya_north_ski_onsen_resorts.kml" download="nagoya_north_ski_onsen_resorts.kml">📥 KML</a>
    </div>
    <div class="bm-group" role="group" aria-label="切換 Google Maps 底圖">
      <button type="button" class="bm-btn on" data-bm="gmap_zh">🗺️ Google Maps (中文)</button>
      <button type="button" class="bm-btn" data-bm="gmap_ja">🇯🇵 Google Maps (日本語)</button>
      <button type="button" class="bm-btn" data-bm="gmap_ter">🏔️ 雪山地形圖</button>
      <button type="button" class="bm-btn" data-bm="gmap_sat">🛰️ 衛星雪場實景</button>
    </div>
  </div>
  <nav class="chip-strip" role="group" aria-label="初學等級・巴士預約與走廊篩選">
    <button type="button" class="flt-btn on" data-flt="ALL">全部 ⛷️+♨️ ({total})</button>
    <button type="button" class="flt-btn" data-flt="TIER_S">🟢 大人＋小童初學S級 ({s_cnt})</button>
    <button type="button" class="flt-btn" data-flt="BEST_FIT">⭐ 初學S級＋順路小松＋免自駕 ({best_cnt})</button>
    <button type="button" class="flt-btn" data-flt="NO_RSV">🚆 巴士免預約／純鐵路 ({no_rsv_cnt})</button>
    <button type="button" class="flt-btn" data-flt="RSV_REQ">🚌 須事前預約接駁巴 ({rsv_req_cnt})</button>
    <button type="button" class="flt-btn" data-flt="TIER_A">🔵 初學友善A級 ({a_cnt})</button>
    <button type="button" class="flt-btn" data-flt="TIER_B">⚠️ 偏急12°+ B級 ({b_cnt})</button>
    <button type="button" class="flt-btn" data-flt="GIFU_HIDA">岐阜 ({c_cnt("GIFU_HIDA")})</button>
    <button type="button" class="flt-btn" data-flt="HOKURIKU">北陸 ({c_cnt("HOKURIKU")})</button>
    <button type="button" class="flt-btn" data-flt="NAGANO_WEST_EAST">長野白馬/輕井澤 ({c_cnt("NAGANO_WEST_EAST")})</button>
    <button type="button" class="flt-btn" data-flt="NAGANO_NORTH">北信州 ({c_cnt("NAGANO_NORTH")})</button>
    <button type="button" class="flt-btn" data-flt="MYOKO">妙高 ({c_cnt("MYOKO")})</button>
    <button type="button" class="flt-btn on" id="btn-hotels">♨️ 溫泉酒店位置</button>
    <button type="button" class="flt-btn on" id="btn-labels">🏷️ 雪場名稱</button>
    <button type="button" class="flt-btn" id="btn-list">📋 清單</button>
  </nav>
</header>
<div class="legend-pill" role="note" aria-label="地圖圖例">⛷️藍圈＝滑雪場雪道 · ♨️＝溫泉酒店 · 🟢S級(4-10°零經驗首選) · 🔵A級 · 🟠B級(12°+偏急) · ⭐順路小松</div>
<aside id="detail-card" class="detail-card" hidden aria-live="polite"></aside>
<aside id="list-drawer" class="list-drawer" hidden>
  <div class="ld-head"><span id="ld-title">⛷️♨️ 渡假村清單</span><button type="button" class="dc-close" id="ld-close" aria-label="關閉清單">✕</button></div>
  <div id="ld-body" class="ld-body"></div>
</aside>
<script>{leaflet_js}</script>
<script>window.SKI_BASEMAPS={basemaps_json};window.SKI_RESORTS={data_json};</script>
<script>{_JS}</script>
</body>
</html>
"""
    out_path = project_root / "public" / "ski-map.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".html.tmp")
    tmp.write_text(html, encoding="utf-8")
    tmp.replace(out_path)
    return out_path
