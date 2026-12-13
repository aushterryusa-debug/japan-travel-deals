"""Build dedicated full-screen single Google Map page (public/ski-map.html) for 28 Nagoya-north ski & onsen resorts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:100%;height:100dvh;overflow:hidden;font-family:-apple-system,BlinkMacSystemFont,"Noto Sans TC","Hiragino Sans","Yu Gothic",sans-serif;background:#e5e7eb;color:#111827}
#map{position:fixed;inset:0;width:100%;height:100dvh;z-index:1}
.top-bar{position:fixed;top:10px;left:10px;right:10px;z-index:500;display:flex;flex-direction:column;gap:6px;pointer-events:none}
.bar-row{display:flex;align-items:center;gap:6px;flex-wrap:wrap;pointer-events:auto}
.pill-card{background:rgba(255,255,255,.95);backdrop-filter:blur(8px);border:1px solid rgba(15,23,42,.12);border-radius:12px;padding:6px 10px;box-shadow:0 4px 16px rgba(15,23,42,.14);display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.brand{font-weight:800;font-size:13.5px;color:#0F2D52;white-space:nowrap}
.top-link{font-size:12px;font-weight:700;color:#0F2D52;text-decoration:none;background:#EFF6FF;border:1px solid #BFDBFE;border-radius:8px;padding:4px 8px;white-space:nowrap}
.top-link:hover{background:#DBEAFE}
.bm-group{display:flex;gap:4px;flex-wrap:wrap}
.bm-btn,.flt-btn{border:1px solid #CBD5E1;background:rgba(255,255,255,.95);color:#1E293B;font-size:12px;font-weight:700;padding:5px 9px;border-radius:999px;cursor:pointer;white-space:nowrap;box-shadow:0 2px 6px rgba(15,23,42,.08)}
.bm-btn.on,.flt-btn.on{background:#0F2D52;color:#fff;border-color:#0F2D52}
.chip-strip{display:flex;gap:6px;overflow-x:auto;padding-bottom:2px;scrollbar-width:none;-webkit-overflow-scrolling:touch;max-width:100%;pointer-events:auto}
.chip-strip::-webkit-scrollbar{display:none}
.pin-wrap{display:flex;align-items:center;gap:4px;transform:translate(-13px,-13px)}
.pin-num{width:26px;height:26px;border-radius:999px;color:#fff;font-weight:800;font-size:12px;display:flex;align-items:center;justify-content:center;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.35);flex:0 0 26px}
.pin-num.star{box-shadow:0 0 0 2.5px #FACC15,0 2px 8px rgba(0,0,0,.4)}
.pin-num.sel{transform:scale(1.22);box-shadow:0 0 0 3px #111827,0 4px 12px rgba(0,0,0,.45)}
.pin-lbl{background:rgba(255,255,255,.94);color:#0F172A;font-size:11px;font-weight:700;padding:2px 6px;border-radius:6px;border:1px solid rgba(15,23,42,.22);white-space:nowrap;box-shadow:0 1px 4px rgba(0,0,0,.18)}
.anchor-wrap{display:flex;align-items:center;gap:4px;transform:translate(-14px,-14px)}
.anchor-dot{width:28px;height:28px;border-radius:8px;color:#fff;font-size:14px;display:flex;align-items:center;justify-content:center;border:2px solid #fff;box-shadow:0 2px 8px rgba(0,0,0,.4)}
.anchor-lbl{background:#0F172A;color:#fff;font-size:11.5px;font-weight:800;padding:3px 7px;border-radius:6px;white-space:nowrap;box-shadow:0 2px 6px rgba(0,0,0,.28)}
.detail-card{position:fixed;left:12px;bottom:12px;z-index:520;width:min(430px,calc(100vw - 24px));max-height:54dvh;overflow-y:auto;background:rgba(255,255,255,.97);backdrop-filter:blur(10px);border:1px solid #CBD5E1;border-radius:14px;padding:12px 14px;box-shadow:0 12px 32px rgba(15,23,42,.25)}
.detail-card[hidden]{display:none}
.dc-head{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.dc-close{border:none;background:#F1F5F9;color:#334155;width:28px;height:28px;border-radius:999px;font-size:15px;font-weight:700;cursor:pointer;flex:0 0 28px}
.dc-badges{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:6px}
.tag{font-size:11px;font-weight:700;padding:2px 7px;border-radius:999px;background:#EFF6FF;color:#1D4ED8}
.tag-g{background:#DCFCE7;color:#166534}.tag-o{background:#FEF3C7;color:#92400E}
.dc-ja{font-size:15px;font-weight:800;color:#0F172A;line-height:1.35}
.dc-zh{font-size:12.5px;font-weight:700;color:#334155;margin:2px 0 6px}
.dc-meta{font-size:12px;color:#334155;line-height:1.45;margin-bottom:4px}
.dc-transit{background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:7px 9px;margin:7px 0;font-size:12px;line-height:1.45}
.dc-actions{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:8px}
.act-btn{text-align:center;text-decoration:none;font-size:12px;font-weight:700;padding:7px 8px;border-radius:8px;border:1px solid #CBD5E1;background:#fff;color:#0F2D52}
.act-btn.pri{background:#0F2D52;color:#fff;border-color:#0F2D52}
.list-drawer{position:fixed;right:12px;top:116px;bottom:12px;z-index:510;width:min(340px,calc(100vw - 24px));background:rgba(255,255,255,.97);backdrop-filter:blur(10px);border:1px solid #CBD5E1;border-radius:14px;box-shadow:0 12px 32px rgba(15,23,42,.22);display:flex;flex-direction:column;overflow:hidden}
.list-drawer[hidden]{display:none}
.ld-head{padding:9px 12px;border-bottom:1px solid #E2E8F0;display:flex;justify-content:space-between;align-items:center;font-weight:800;font-size:13px;color:#0F2D52}
.ld-body{overflow-y:auto;padding:6px}
.ld-row{width:100%;text-align:left;border:none;background:transparent;padding:7px 8px;border-radius:8px;display:flex;align-items:flex-start;gap:8px;cursor:pointer;border-bottom:1px solid #F1F5F9}
.ld-row:hover,.ld-row.sel{background:#EFF6FF}
.ld-num{width:22px;height:22px;border-radius:999px;color:#fff;font-size:11px;font-weight:800;display:flex;align-items:center;justify-content:center;flex:0 0 22px;margin-top:2px}
.ld-txt{min-width:0}.ld-ja{font-size:12px;font-weight:700;color:#0F172A;line-height:1.3}.ld-sub{font-size:11px;color:#475569;margin-top:2px}
.leaflet-top.leaflet-left{top:auto;bottom:14px;left:auto;right:12px}
@media (max-width:640px){
  .top-bar{top:6px;left:6px;right:6px;gap:5px}
  .pill-card{padding:5px 8px;gap:5px}
  .brand{font-size:12.5px}
  .bm-btn,.flt-btn{font-size:11.5px;padding:4px 8px}
  .detail-card{left:8px;right:8px;bottom:8px;width:auto;max-height:48dvh}
  .list-drawer{top:124px;right:8px;left:8px;width:auto;bottom:8px}
}
"""

_JS = r"""
(function () {
  "use strict";
  const RESORTS = Array.isArray(window.SKI_RESORTS) ? window.SKI_RESORTS : [];
  const CORRIDOR_COLORS = {
    GIFU_HIDA: "#D97706",
    HOKURIKU: "#DC2626",
    NAGANO_WEST_EAST: "#0284C7",
    NAGANO_NORTH: "#7C3AED",
    MYOKO: "#059669",
  };
  const BASEMAPS = {
    gmap_zh: { url: "https://mt1.google.com/vt/lyrs=m&hl=zh-TW&x={x}&y={y}&z={z}", maxZoom: 20, attr: "Map data &copy; Google" },
    gmap_ja: { url: "https://mt1.google.com/vt/lyrs=m&hl=ja&x={x}&y={y}&z={z}", maxZoom: 20, attr: "Map data &copy; Google (日本語)" },
    gmap_ter: { url: "https://mt1.google.com/vt/lyrs=p&hl=ja&x={x}&y={y}&z={z}", maxZoom: 20, attr: "Map data &copy; Google 地形図" },
    gmap_sat: { url: "https://mt1.google.com/vt/lyrs=y&hl=ja&x={x}&y={y}&z={z}", maxZoom: 20, attr: "Map data &copy; Google 衛星実景" },
    osm: { url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png", maxZoom: 19, attr: "&copy; OpenStreetMap" },
  };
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

  const st = { filter: "ALL", basemap: "gmap_zh", showLabels: true, showList: false, selectedId: null, tileErr: 0, fallback: false };
  const byId = (id) => document.getElementById(id);
  const esc = (s) => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  const map = L.map("map", { center: [36.22, 137.45], zoom: 8, zoomControl: true, attributionControl: true });
  let tileLayer = null;
  const lineLayer = L.layerGroup().addTo(map);
  const anchorLayer = L.layerGroup().addTo(map);
  const skiLayer = L.layerGroup().addTo(map);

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
      L.polyline(c.pts, { color: c.color, weight: 2.5, opacity: 0.55, dashArray: "7, 6" }).bindTooltip(c.name, { sticky: true }).addTo(lineLayer);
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
      if (st.filter === "NGO_KMQ") return Boolean(r.ngo_kmq_fit);
      if (st.filter === "DIRECT") return r.access_type === "direct";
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
    const isDirect = r.access_type === "direct";
    const star = r.ngo_kmq_fit ? '<span class="tag tag-o">⭐ 名古屋→小松順路</span>' : "";
    card.innerHTML = `
      <div class="dc-head">
        <div class="dc-badges">
          <span class="tag" style="background:${CORRIDOR_COLORS[r.corridor] || "#0284C7"};color:#fff">#${r.idx}</span>
          <span class="tag ${isDirect ? "tag-g" : ""}">${isDirect ? "⛷️ ゲレンデ直結・徒歩0-3分" : "🚌 溫泉宿送迎／至近"}</span>
          ${star}
        </div>
        <button type="button" class="dc-close" id="dc-close-btn" aria-label="關閉">✕</button>
      </div>
      <div class="dc-ja">${esc(r.name_ja)}</div>
      <div class="dc-zh">${esc(r.title_zh)}</div>
      <div class="dc-meta">🎿 <b>スキー場：</b>${esc(r.ski_ja)}</div>
      <div class="dc-meta">♨️ <b>温泉・源泉：</b>${esc(r.onsen_ja)}</div>
      <div class="dc-meta">⛄ <b>親子玩雪：</b>${esc(r.kids_zh)}</div>
      <div class="dc-meta">❄️ <b>12月下旬雪況：</b>${esc(r.dec_snow_zh)}</div>
      <div class="dc-meta">${esc(r.summary_zh)}</div>
      <div class="dc-transit">
        <div>🚆 <b>名古屋出發：</b>${esc(r.from_nagoya_zh)}</div>
        <div style="margin-top:3px">✈️ <b>往小松機場 KMQ：</b>${esc(r.to_komatsu_zh)}</div>
      </div>
      <div class="dc-actions">
        <a class="act-btn pri" target="_blank" rel="noopener noreferrer" href="${esc(r.jalan_2a2c_url)}">🏨 Jalan 2大2小 查房</a>
        <a class="act-btn" target="_blank" rel="noopener noreferrer" href="${esc(r.maps_url)}">📍 Google Maps 開啟</a>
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
    const list = filteredResorts();
    const bounds = L.latLngBounds([[35.1709, 136.8815], [36.3946, 136.4065]]);
    const occ = [];
    const showTxt = st.showLabels;
    list.forEach((r) => {
      bounds.extend([r.lat, r.lng]);
      const col = CORRIDOR_COLORS[r.corridor] || "#0284C7";
      const sel = st.selectedId === r.resort_id;
      const ll = separatePx(r.lat, r.lng, occ, 26);
      const lbl = (showTxt || sel) ? `<span class="pin-lbl">${esc(r.pin_short_zh)}${r.ngo_kmq_fit ? " ⭐" : ""}</span>` : "";
      const icon = L.divIcon({
        className: "", iconSize: [26, 26], iconAnchor: [0, 0],
        html: `<div class="pin-wrap"><span class="pin-num${r.ngo_kmq_fit ? " star" : ""}${sel ? " sel" : ""}" style="background:${col}">${r.idx}</span>${lbl}</div>`,
      });
      const m = L.marker(ll, { icon, zIndexOffset: sel ? 600 : 350 });
      m.on("click", () => showDetail(r));
      m.addTo(skiLayer);
    });
    if (shouldFit && bounds.isValid()) map.fitBounds(bounds, { paddingTopLeft: [24, 118], paddingBottomRight: [24, 34], maxZoom: 10 });
  }

  function renderList() {
    const body = byId("ld-body");
    const list = filteredResorts();
    byId("ld-title").textContent = `⛷️ 名古屋以北滑雪溫泉渡假村 (${list.length} 間)`;
    body.innerHTML = "";
    list.forEach((r) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ld-row" + (st.selectedId === r.resort_id ? " sel" : "");
      btn.innerHTML = `<span class="ld-num" style="background:${CORRIDOR_COLORS[r.corridor] || "#0284C7"}">${r.idx}</span><div class="ld-txt"><div class="ld-ja">${esc(r.name_ja)}</div><div class="ld-sub">${r.ngo_kmq_fit ? "⭐ 順路小松 · " : ""}${esc(r.onsen_ja.slice(0, 28))}</div></div>`;
      btn.addEventListener("click", () => {
        map.setView([r.lat, r.lng], Math.max(map.getZoom(), 10), { animate: true });
        showDetail(r);
        if (window.innerWidth <= 640) { st.showList = false; syncListDrawer(); }
      });
      body.appendChild(btn);
    });
  }

  function syncListDrawer() {
    byId("list-drawer").hidden = !st.showList;
    byId("btn-list").classList.toggle("on", st.showList);
  }

  document.querySelectorAll(".bm-btn[data-bm]").forEach((b) => b.addEventListener("click", () => setBasemap(b.dataset.bm)));
  document.querySelectorAll(".flt-btn[data-flt]").forEach((b) => b.addEventListener("click", () => {
    st.filter = b.dataset.flt;
    document.querySelectorAll(".flt-btn[data-flt]").forEach((x) => x.classList.toggle("on", x === b));
    plotPins(true); renderList();
  }));
  byId("btn-labels").addEventListener("click", () => {
    st.showLabels = !st.showLabels;
    byId("btn-labels").classList.toggle("on", st.showLabels);
    plotPins(false);
  });
  byId("btn-list").addEventListener("click", () => { st.showList = !st.showList; syncListDrawer(); });
  byId("ld-close").addEventListener("click", () => { st.showList = false; syncListDrawer(); });
  map.on("zoomend", () => plotPins(false));

  setBasemap("gmap_zh");
  drawStatic();
  plotPins(true);
  renderList();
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
    fit_cnt = sum(1 for r in resorts if r.get("ngo_kmq_fit"))
    dir_cnt = sum(1 for r in resorts if r.get("access_type") == "direct")
    c_cnt = lambda c: sum(1 for r in resorts if r.get("corridor") == c)

    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>名古屋以北 28 大滑雪溫泉渡假村 · 單一 Google Map 總覽</title>
<style>{leaflet_css}\n{_CSS}</style>
</head>
<body>
<div id="map" role="region" aria-label="名古屋以北 28 大滑雪溫泉渡假村 Google Map"></div>
<div class="top-bar">
  <div class="bar-row">
    <div class="pill-card">
      <span class="brand">⛷️♨️ 名古屋以北 {total} 大滑雪溫泉渡假村 · 單一 Google Map</span>
      <a class="top-link" href="/">← 返回主頁</a>
      <a class="top-link" href="/nagoya_north_ski_onsen_resorts.kml" download="nagoya_north_ski_onsen_resorts.kml">📥 KML</a>
    </div>
    <div class="bm-group" role="group" aria-label="切換 Google Maps 底圖">
      <button type="button" class="bm-btn on" data-bm="gmap_zh">🗺️ Google Maps (中文)</button>
      <button type="button" class="bm-btn" data-bm="gmap_ja">🇯🇵 Google Maps (日本語)</button>
      <button type="button" class="bm-btn" data-bm="gmap_ter">🏔️ 雪山地形圖</button>
      <button type="button" class="bm-btn" data-bm="gmap_sat">🛰️ 衛星雪場實景</button>
    </div>
  </div>
  <div class="chip-strip" role="group" aria-label="走廊篩選">
    <button type="button" class="flt-btn on" data-flt="ALL">全部 ({total})</button>
    <button type="button" class="flt-btn" data-flt="NGO_KMQ">⭐ 名古屋→小松順路 ({fit_cnt})</button>
    <button type="button" class="flt-btn" data-flt="GIFU_HIDA">🟠 岐阜・飛驒 ({c_cnt("GIFU_HIDA")})</button>
    <button type="button" class="flt-btn" data-flt="HOKURIKU">🔴 北陸・勝山・白山 ({c_cnt("HOKURIKU")})</button>
    <button type="button" class="flt-btn" data-flt="NAGANO_WEST_EAST">🔵 長野・白馬・輕井澤 ({c_cnt("NAGANO_WEST_EAST")})</button>
    <button type="button" class="flt-btn" data-flt="NAGANO_NORTH">🟣 北信州・志賀・野澤 ({c_cnt("NAGANO_NORTH")})</button>
    <button type="button" class="flt-btn" data-flt="MYOKO">🟢 妙高・Lotte Arai ({c_cnt("MYOKO")})</button>
    <button type="button" class="flt-btn" data-flt="DIRECT">⛷️ 徒歩0分直結 ({dir_cnt})</button>
    <button type="button" class="flt-btn on" id="btn-labels">🏷️ 名稱標籤</button>
    <button type="button" class="flt-btn" id="btn-list">📋 {total}間清單</button>
  </div>
</div>
<aside id="detail-card" class="detail-card" hidden aria-live="polite"></aside>
<aside id="list-drawer" class="list-drawer" hidden>
  <div class="ld-head"><span id="ld-title">⛷️ 渡假村清單</span><button type="button" class="dc-close" id="ld-close" aria-label="關閉清單">✕</button></div>
  <div id="ld-body" class="ld-body"></div>
</aside>
<script>{leaflet_js}</script>
<script>window.SKI_RESORTS={data_json};</script>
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
