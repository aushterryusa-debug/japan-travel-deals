/* Bidirectional Spot <-> Hotel catalog, 2-mode puzzle workbench, and attraction photo/review cards. */
(function () {
  "use strict";

  const REGIONS = [
    ["ALL", "全部景點"],
    ["NAGOYA", "🏯 名古屋・愛知"],
    ["CHUBU", "🏔️ 中部 (高山・白川鄉・下呂・伊勢)"],
    ["HOKURIKU", "🦀 北陸 (金澤・福井恐龍・加賀・富山)"],
    ["NAGANO_YURU", "🏔️ 長野信州・甲信越"],
    ["KANTO", "🗻 關東・箱根・富士・伊豆"],
    ["KINKI", "⛩️ 關西・京阪神・白浜"],
    ["KYUSHU", "♨️ 九州・由布院・別府"],
    ["HOKKAIDO", "❄️ 北海道"],
    ["OKINAWA", "🌺 沖繩"],
    ["YURU_ONLY", "🏕️ 搖曳露營△聖地"],
  ];
  const REGION_ORDER = ["NAGOYA", "CHUBU", "HOKURIKU", "KANTO", "KINKI", "NAGANO_YURU", "KYUSHU", "HOKKAIDO", "OKINAWA"];
  const AREA_REG = {
    kaga_wakura_awara: "HOKURIKU", city_nagoya: "NAGOYA", gamagori_inuyama: "NAGOYA",
    gero: "CHUBU", hidatakayama_okuhida: "CHUBU", toba_iseshima: "CHUBU", hamanako_kanzanji: "CHUBU",
    atami: "KANTO", ito_izukogen: "KANTO", shuzenji_nakaizu: "KANTO", shimoda_minamiizu: "KANTO", nishiizu_dogashima: "KANTO",
  };
  const YURU_REG = { YAMANASHI: "KANTO", NAGANO: "NAGANO_YURU", SHIZUOKA_IZU: "KANTO", CHUBU_TOKYO: "NAGOYA" };
  const MACRO_REG = {
    KANTO_IZU: "KANTO", KOSHINETSU: "NAGANO_YURU", TOKAI_HOKURIKU: "CHUBU",
    KINKI: "KINKI", KYUSHU: "KYUSHU", HOKKAIDO: "HOKKAIDO", OKINAWA_RESORT: "OKINAWA",
  };
  const ui = { region: "ALL", query: "", showAll: false, htlQuery: "", htlArea: "ALL" };

  const normSpot = (s) => String(s || "").normalize("NFKC").replace(/[\s\u3000・·.,()（）/／\-‐‑–!！?？:：]+/g, "").toLowerCase();
  const hKey = (h) => (h && (h.canonical_id || h.deal_id)) || "";
  const mkBtn = (ctx, cls, txt, fn, attrs) => { const b = ctx.el("button", { type: "button", className: cls, textContent: txt, ...attrs }); b.addEventListener("click", fn); return b; };
  const goTab = (id) => { const t = document.getElementById(id); if (t) { t.checked = true; t.dispatchEvent(new Event("change")); window.scrollTo({ top: 0, behavior: "smooth" }); } };

  function removeSpotEverywhere(plan, sid) {
    plan.wishlistSpots = (plan.wishlistSpots || []).filter((x) => x !== sid);
    (plan.stops || []).forEach((st) => {
      if (Array.isArray(st.selectedSpots)) st.selectedSpots = st.selectedSpots.filter((x) => x !== sid);
    });
  }

  function wireImeSearch(inputEl, onQuery) {
    let composing = false;
    inputEl.addEventListener("compositionstart", () => { composing = true; });
    inputEl.addEventListener("compositionend", () => { composing = false; onQuery(inputEl.value.trim().toLowerCase()); });
    inputEl.addEventListener("input", () => { if (!composing) onQuery(inputEl.value.trim().toLowerCase()); });
  }

  function kmDist(lat1, lng1, lat2, lng2) {
    if (!lat1 || !lng1 || !lat2 || !lng2) return 9999;
    const rad = Math.PI / 180, dLat = (lat2 - lat1) * rad, dLng = (lng2 - lng1) * rad;
    return 6371 * Math.hypot(dLat, dLng * Math.cos(((lat1 + lat2) * 0.5) * rad));
  }

  function regionFromHotel(h) {
    if (h.ikyu_area_id && AREA_REG[h.ikyu_area_id]) return AREA_REG[h.ikyu_area_id];
    if (h.ikyu_macro_id && MACRO_REG[h.ikyu_macro_id]) return MACRO_REG[h.ikyu_macro_id];
    const c = String(h.city || "");
    if (c === "Nagano") return "NAGANO_YURU";
    if (c === "Nagoya") return "NAGOYA";
    if (c === "Osaka" || c === "Kyoto") return "KINKI";
    if (c === "Fukuoka") return "KYUSHU";
    if (c === "Sapporo") return "HOKKAIDO";
    return c.startsWith("Okinawa") ? "OKINAWA" : "KANTO";
  }

  function regionFromYuru(s) {
    const title = String(s.title_zh || "");
    if (s.yuru_region === "SHIZUOKA_IZU" && (s.spot_id === "YC-HAMANAKO" || title.includes("濱名湖"))) return "CHUBU";
    if (s.yuru_region === "CHUBU_TOKYO" && !title.includes("犬山") && !title.includes("名古屋")) return "KANTO";
    return YURU_REG[s.yuru_region] || "NAGANO_YURU";
  }

  function linkSpotToHotels(spot, hotels) {
    const fq = String(spot.filter_query || "").toLowerCase();
    hotels.forEach((h) => {
      const tr = h.transit || {}, areaHit = Boolean(spot.ikyu_area_id && h.ikyu_area_id === spot.ikyu_area_id);
      const zoneHit = Boolean(spot.zone_id && tr.zone_id === spot.zone_id);
      const qHit = Boolean(fq && (h._q || "").includes(fq));
      const dHit = kmDist(spot.lat, spot.lng, Number(tr.lat || 0), Number(tr.lng || 0)) <= 45;
      if (areaHit || zoneHit || qHit || dHit) {
        spot.hotelSet.add(hKey(h));
        if (h.ikyu_area_id) spot.areaSet.add(h.ikyu_area_id);
        if (tr.zone_id) spot.zoneSet.add(tr.zone_id);
      }
    });
  }

  function attachSpotMedia(rec, data) {
    const mediaMap = (data && data.spot_media) || {};
    const m = mediaMap[normSpot(rec.name_zh)] || null;
    const gs = window.GallerySpotsUI;
    const mPhotos = gs && m ? gs.normalizePhotos(m, rec.name_zh) : [];
    const rPhotos = gs ? gs.normalizePhotos(rec, rec.name_zh) : [];
    const seen = new Set(), merged = [];
    [...mPhotos, ...rPhotos].forEach((p) => { if (p && p.url && !seen.has(p.url) && merged.length < 5) { seen.add(p.url); merged.push(p); } });
    rec.media = m;
    rec.photos = merged;
    if (m) {
      rec.rating = m.rating || rec.rating || 0;
      rec.review_count = m.review_count || rec.review_count || 0;
      rec.play_zh = m.play_zh || "";
      rec.family_zh = m.family_zh || "";
      rec.why_go_zh = m.why_go_zh || "";
      rec.skip_if_zh = m.skip_if_zh || "";
      rec.summary_zh = m.summary_zh || rec.summary_zh || "";
      rec.reviewer_meta = m.reviewer_meta || "";
      rec.source_url = m.source_url || "";
    }
  }

  function sortBalancedSpots(items) {
    const score = (r) => (r.media && r.media.review_count ? Math.min(8, Math.log10(Number(r.media.review_count) + 1) * 2) : 0)
      + (r.isExtra ? 6 : 0) + Math.min(r.hotelKeys.length, 15) + Number(r.rating || 0);
    const buckets = new Map(REGION_ORDER.map((rg) => [rg, []]));
    buckets.set("OTHER", []);
    items.forEach((r) => (buckets.get(r.region) || buckets.get("OTHER")).push(r));
    buckets.forEach((arr) => arr.sort((a, b) => score(b) - score(a)));
    const out = [], keys = [...REGION_ORDER, "OTHER"];
    for (let i = 0; out.length < items.length; i += 1) {
      let pushed = false;
      keys.forEach((k) => { const arr = buckets.get(k); if (arr && i < arr.length) { out.push(arr[i]); pushed = true; } });
      if (!pushed) break;
    }
    return out;
  }

  function buildCatalog(data) {
    if (data && data._spotCatalog) return data._spotCatalog;
    const byId = {}, byNorm = {}, hotels = (data && data.hotels) || [];
    const upsert = (id, base) => {
      const nk = normSpot(base.name_zh);
      if (byNorm[nk]) return byNorm[nk];
      const rec = { id, ...base, hotelSet: new Set(base.hotels || []), areaSet: new Set(base.areas || []), zoneSet: new Set(base.zones || []) };
      byId[id] = rec; byNorm[nk] = rec;
      return rec;
    };
    ((data && data.yuru_camp_spots) || []).forEach((s) => {
      const rec = upsert(s.spot_id || `yc:${normSpot(s.title_zh)}`, {
        name_zh: s.title_zh, tag_zh: s.kind_zh || "搖曳露營△聖地", access_zh: s.nearest_station_zh || s.transit_zh || "",
        maps_url: s.maps_url || s.google_maps_transit_url || "#", isYuru: true, episode_zh: s.episode_zh || "",
        region: regionFromYuru(s), lat: Number(s.lat || 0), lng: Number(s.lng || 0), filter_query: s.filter_query || "",
        ikyu_area_id: s.ikyu_area_id || "", areas: s.ikyu_area_id ? [s.ikyu_area_id] : [], photos: s.photos || [], photo_url: s.photo_url || "",
      });
      linkSpotToHotels(rec, hotels);
    });
    ((data && data.extra_spots) || []).forEach((s) => {
      if (!s || !s.name_zh) return;
      const mUrl = s.maps_url || `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(s.maps_query || s.name_zh)}`;
      const rec = upsert(s.spot_id || `ex:${normSpot(s.name_zh)}`, {
        name_zh: s.name_zh, tag_zh: s.tag_zh || "精選景點", access_zh: s.access_zh || "", maps_url: mUrl,
        isYuru: false, isExtra: true, region: s.region_bucket || s.region || "CHUBU", lat: Number(s.lat || 0), lng: Number(s.lng || 0),
        filter_query: s.filter_query || "", ikyu_area_id: s.ikyu_area_id || "", zone_id: s.zone_id || "",
        areas: s.ikyu_area_id ? [s.ikyu_area_id] : [], zones: s.zone_id ? [s.zone_id] : [],
      });
      linkSpotToHotels(rec, hotels);
    });
    hotels.forEach((h) => {
      const tr = h.transit || {}, reg = regionFromHotel(h), k = hKey(h);
      (Array.isArray(h.nearby_spots) ? h.nearby_spots : []).forEach((sp) => {
        if (!sp || !sp.name_zh) return;
        const rec = upsert(`sp:${normSpot(sp.name_zh)}`, {
          name_zh: sp.name_zh, tag_zh: sp.tag_zh || "親子景點", access_zh: sp.access_zh || "", maps_url: sp.maps_url || "#",
          isYuru: false, region: reg, lat: Number(tr.lat || 0), lng: Number(tr.lng || 0), filter_query: "", ikyu_area_id: h.ikyu_area_id || "",
        });
        rec.hotelSet.add(k);
        if (h.ikyu_area_id) rec.areaSet.add(h.ikyu_area_id);
        if (tr.zone_id) rec.zoneSet.add(tr.zone_id);
        if (!rec.lat && tr.lat) { rec.lat = Number(tr.lat); rec.lng = Number(tr.lng); }
      });
    });
    const prepared = Object.values(byId).map((r) => {
      attachSpotMedia(r, data);
      r.hotelKeys = Array.from(r.hotelSet);
      r._sq = `${r.name_zh} ${r.tag_zh} ${r.access_zh} ${r.episode_zh || ""} ${r.play_zh || ""} ${r.family_zh || ""} ${r.why_go_zh || ""} ${r.skip_if_zh || ""} ${r.summary_zh || ""}`.toLowerCase();
      return r;
    });
    const out = { byId, byNorm, list: sortBalancedSpots(prepared) };
    if (data) data._spotCatalog = out;
    return out;
  }

  function resolveSpotId(data, sp, sourceItem) {
    const cat = buildCatalog(data), name = (sp && (sp.name_zh || sp.title_zh)) || "";
    const nk = normSpot(name);
    if (cat.byNorm[nk]) return cat.byNorm[nk].id;
    const tr = (sourceItem && sourceItem.transit) || {}, id = (sp && sp.spot_id) || `sp:${nk}`;
    const reg = sourceItem && sourceItem.yuru_region ? regionFromYuru(sourceItem) : (sourceItem ? regionFromHotel(sourceItem) : "KANTO");
    const rec = {
      id, name_zh: name || "精選景點", tag_zh: (sp && (sp.tag_zh || sp.kind_zh)) || "周邊景點",
      access_zh: (sp && (sp.access_zh || sp.nearest_station_zh)) || "", maps_url: (sp && sp.maps_url) || "#",
      isYuru: Boolean(sp && sp.spot_id), region: reg, lat: Number((sp && sp.lat) || tr.lat || 0), lng: Number((sp && sp.lng) || tr.lng || 0),
      hotelSet: new Set(sourceItem && sourceItem.hotel_name ? [hKey(sourceItem)] : []),
      areaSet: new Set(sourceItem && sourceItem.ikyu_area_id ? [sourceItem.ikyu_area_id] : []),
      zoneSet: new Set(tr.zone_id ? [tr.zone_id] : []), hotelKeys: sourceItem && sourceItem.hotel_name ? [hKey(sourceItem)] : [],
      _sq: `${name} ${(sp && sp.tag_zh) || ""} ${(sp && sp.access_zh) || ""}`.toLowerCase(),
    };
    attachSpotMedia(rec, data);
    cat.byId[id] = rec; cat.byNorm[nk] = rec; cat.list.unshift(rec);
    return id;
  }

  function findNearbyHotels(data, spot, limit) {
    const hotels = (data && data.hotels) || [], direct = spot.hotelSet || new Set(), areas = spot.areaSet || new Set(), zones = spot.zoneSet || new Set();
    const fq = String(spot.filter_query || "").toLowerCase(), scored = [];
    hotels.forEach((h) => {
      const k = hKey(h), tr = h.transit || {};
      const dHit = direct.has(k), aHit = Boolean(h.ikyu_area_id && areas.has(h.ikyu_area_id)), zHit = Boolean(tr.zone_id && zones.has(tr.zone_id));
      const qHit = Boolean(fq && (h._q || "").includes(fq)), dist = kmDist(spot.lat, spot.lng, Number(tr.lat || 0), Number(tr.lng || 0));
      if (!dHit && !aHit && !zHit && !qHit && dist > 60) return;
      const tier = dHit ? 0 : (aHit || zHit ? 1 : (qHit ? 2 : 3));
      const score = Number(h.deep_value_score || 0) + (h.stay_type === "onsen_scenic" ? 8 : 0) - dist * 0.2;
      scored.push({ h, tier, dist, score });
    });
    scored.sort((a, b) => a.tier - b.tier || a.dist - b.dist || b.score - a.score);
    return scored.slice(0, limit || 4).map((x) => x.h);
  }

  function spotsForHotel(data, h) {
    const cat = buildCatalog(data), out = [], seen = new Set(), tr = h.transit || {};
    (Array.isArray(h.nearby_spots) ? h.nearby_spots : []).forEach((sp) => {
      if (!sp || !sp.name_zh) return;
      const sid = resolveSpotId(data, sp, h), rec = cat.byId[sid];
      if (rec && !seen.has(sid)) { seen.add(sid); out.push(rec); }
    });
    const yuruNear = cat.list.filter((s) => s.isYuru && !seen.has(s.id)).map((s) => ({
      s, hit: (h.ikyu_area_id && s.ikyu_area_id === h.ikyu_area_id) || (s.filter_query && (h._q || "").includes(s.filter_query.toLowerCase())),
      dist: kmDist(s.lat, s.lng, Number(tr.lat || 0), Number(tr.lng || 0)),
    })).filter((x) => x.hit || x.dist <= 45).sort((a, b) => (a.hit ? 0 : 1) - (b.hit ? 0 : 1) || a.dist - b.dist);
    yuruNear.slice(0, 3).forEach((x) => { seen.add(x.s.id); out.push(x.s); });
    return out;
  }

  function addHotelWithSpot(ctx, plan, h, spotId, meta, onCommit) {
    const k = hKey(h), existing = plan.stops.find((s) => hKey(ctx.state.hotelMap[s.hotelId]) === k);
    if (existing) {
      existing.selectedSpots = Array.from(new Set([...(existing.selectedSpots || []), spotId]));
    } else {
      const n = Math.min(Math.max(1, meta.gapNights > 0 ? Math.min(meta.gapNights, 3) : Number(h.nights || 2)), 21);
      plan.stops.push({ hotelId: h.deal_id || k, quoteDealId: h.deal_id || null, nights: n, status: "planned", customNightHkd: null, selectedSpots: [spotId] });
    }
    plan.wishlistSpots = Array.from(new Set([...(plan.wishlistSpots || []), spotId]));
    onCommit(`已將「${h.hotel_name}」加入拼圖並勾選順路景點`);
  }

  function buildMatcherBox(ctx, meta, plan, catalog, onCommit) {
    const box = ctx.el("div", { id: "pz-wishlist-matcher", className: "pz-wishlist-box" });
    const picks = plan.wishlistSpots || [];
    box.appendChild(ctx.el("div", { className: "pz-sub-head" }, [
      ctx.el("strong", null, `已選心水景點（${picks.length} 個）→ 附近推薦住宿`),
      ctx.el("span", { className: "card-meta", textContent: picks.length ? "系統已按你既出發時段配對最近親子溫泉／市區酒店" : "點選下方「+ 加入必去景點」即配對附近酒店" }),
    ]));
    if (!picks.length) return box;
    const ci = meta.gapNights > 0 ? meta.gapStart : meta.startDate, nEst = meta.gapNights > 0 ? Math.min(meta.gapNights, 3) : 2;
    const catUi = window.OnsenCatalogUI, gs = window.GallerySpotsUI;
    picks.forEach((sid) => {
      const spot = catalog.byId[sid];
      if (!spot) return;
      const covIdx = meta.stops.findIndex((st) => spot.hotelSet.has(hKey(st.hotel)) || (st.stop.selectedSpots || []).includes(sid));
      let thumbBtn = null;
      if (spot.photos && spot.photos.length) {
        thumbBtn = ctx.el("button", { type: "button", className: "spot-thumb-btn", "aria-label": `放大查看 ${spot.name_zh} 實景相片` }, [
          ctx.el("img", { src: spot.photos[0].url, alt: spot.name_zh, width: 56, height: 42, loading: "lazy", className: "spot-thumb-img" }),
        ]);
        thumbBtn.addEventListener("click", () => { if (gs && gs.openLightbox) gs.openLightbox(spot.photos, 0, spot.name_zh, thumbBtn); });
      }
      const rateTxt = spot.rating ? ` · ★ ${Number(spot.rating).toFixed(1)}` : "";
      const row = ctx.el("div", { className: "pz-wish-item" }, [
        ctx.el("div", { className: "pz-wish-head" }, [
          ctx.el("div", { className: "pz-wish-spot-left" }, [
            thumbBtn,
            ctx.el("div", null, [
              ctx.el("strong", null, `${spot.isYuru ? "🏕️ " : "📍 "}${spot.name_zh}${rateTxt}`),
              ctx.el("div", { className: "card-meta", textContent: `${spot.tag_zh}${spot.access_zh ? ` · ${spot.access_zh}` : ""}` }),
              spot.play_zh || spot.summary_zh ? ctx.el("div", { className: "pz-spot-sub", textContent: spot.play_zh ? `🎡 ${spot.play_zh} ｜ ✅ ${spot.why_go_zh || ""} ｜ ⚠️ ${spot.skip_if_zh || ""}` : spot.summary_zh }) : null,
            ].filter(Boolean)),
          ].filter(Boolean)),
          mkBtn(ctx, "pz-step-btn pz-btn-danger", "移除景點", () => { removeSpotEverywhere(plan, sid); onCommit(`已移除景點 ${spot.name_zh}`); }),
        ]),
      ]);
      if (covIdx >= 0) {
        row.appendChild(ctx.el("div", { className: "tag tag-good", textContent: `✅ 已由第 ${covIdx + 1} 站「${meta.stops[covIdx].hotel.hotel_name}」順路覆蓋` }));
      } else {
        const recs = findNearbyHotels(ctx.state.data, spot, 4);
        const recGrid = ctx.el("div", { className: "pz-match-grid" }, recs.map((h) => {
          const rq = catUi && catUi.resolveQuoteForDates ? catUi.resolveQuoteForDates(h, ci, "", nEst) : null;
          const unit = rq ? rq.unitHkd : Number(h.per_night_hkd || 0), fx = Number(ctx.state.data.fx_rate || 0.048736);
          const tr = h.transit || {}, areaTxt = (catUi && catUi.locLabel) ? catUi.locLabel(h.city, h) : (h.ikyu_area_zh || h.city);
          return ctx.el("div", { className: "pz-match-card" }, [
            ctx.el("div", { className: "pz-match-title", textContent: h.hotel_name }),
            ctx.el("div", { className: "card-meta", textContent: `${areaTxt} · ${tr.transit_badge_zh || "免自駕"}` }),
            ctx.el("div", { className: "pz-match-price", textContent: `${ctx.money(unit)}/晚（約 \u00a5${Math.round(unit / fx).toLocaleString("en-US")}/晚 · 2大2小）` }),
            mkBtn(ctx, "btn-primary", "🧩 揀此酒店入拼圖（連埋此景點）", () => addHotelWithSpot(ctx, plan, h, sid, meta, onCommit)),
          ]);
        }));
        row.appendChild(recs.length ? recGrid : ctx.el("p", { className: "card-meta", textContent: "暫未找到同區合作酒店，可於酒店分頁搜尋附近車站。" }));
      }
      box.appendChild(row);
    });
    return box;
  }

  function buildSpotCard(ctx, s, wishSet, onCommit, plan) {
    const on = wishSet.has(s.id), gs = window.GallerySpotsUI;
    let photoBox = null;
    if (s.photos && s.photos.length) {
      const pBtn = ctx.el("button", { type: "button", className: "pz-spot-photo-btn", "aria-label": `放大查看 ${s.name_zh} 實景相片` }, [
        ctx.el("img", { src: s.photos[0].url, alt: s.name_zh, width: 480, height: 300, loading: "lazy", className: "pz-spot-photo-img" }),
      ]);
      pBtn.addEventListener("click", () => { if (gs && gs.openLightbox) gs.openLightbox(s.photos, 0, s.name_zh, pBtn); });
      const badgeTxt = s.rating > 0 ? `★ ${Number(s.rating).toFixed(1)}${s.review_count > 0 ? ` (${Number(s.review_count).toLocaleString("en-US")}則日本評價)` : ""}` : "📷 實景相";
      photoBox = ctx.el("div", { className: "pz-spot-photo-box" }, [pBtn, ctx.el("span", { className: "pz-spot-rating-badge", textContent: badgeTxt })]);
    }
    const reviewBox = gs && gs.buildSpotReviewBox ? gs.buildSpotReviewBox(s.media || s, false) : null;
    const actBtn = mkBtn(ctx, `btn-secondary puzzle-add-btn${on ? " is-in-puzzle" : ""}`, on ? "✓ 已選景點" : "+ 加入必去景點", () => {
      if (on) removeSpotEverywhere(plan, s.id);
      else plan.wishlistSpots = [...(plan.wishlistSpots || []), s.id];
      onCommit(on ? `已取消景點 ${s.name_zh}` : `已加入必去景點 ${s.name_zh}`);
    }, { "aria-pressed": on ? "true" : "false" });
    return ctx.el("article", { className: `pz-spot-card${on ? " is-selected" : ""}` }, [
      photoBox,
      ctx.el("div", { className: "tag-row" }, [ctx.el("span", { className: s.isYuru ? "tag tag-yuru" : "tag tag-navy", textContent: s.isYuru ? "🏕️ 搖曳露營△" : s.tag_zh }), ctx.el("span", { className: "tag", textContent: `附近 ${s.hotelKeys.length} 間酒店` })]),
      ctx.el("h4", { className: "pz-spot-title", textContent: s.name_zh }),
      s.access_zh ? ctx.el("p", { className: "card-meta", textContent: s.access_zh }) : null,
      reviewBox,
      ctx.el("div", { className: "card-actions" }, [actBtn, ctx.el("a", { href: s.maps_url, target: "_blank", rel: "noopener noreferrer", className: "pz-mini-link", textContent: "地圖 ↗" })]),
    ].filter(Boolean));
  }

  function buildSpotFirstBody(ctx, meta, plan, catalog, onCommit) {
    const counts = { ALL: catalog.list.length, YURU_ONLY: 0 };
    catalog.list.forEach((s) => { counts[s.region] = (counts[s.region] || 0) + 1; if (s.isYuru) counts.YURU_ONLY += 1; });
    const chips = ctx.el("div", { className: "chip-row" }, REGIONS.map(([id, lbl]) => mkBtn(ctx, `chip-btn${ui.region === id ? " is-active" : ""}`, `${lbl} (${counts[id] || 0})`, () => { ui.region = id; ui.showAll = false; window.TripPuzzleUI.render(ctx); }, { "aria-pressed": ui.region === id ? "true" : "false", "data-spot-region": id })));
    const lblEl = ctx.el("label", { for: "pz-spot-search" });
    const sIn = ctx.el("input", { type: "search", id: "pz-spot-search", className: "pz-input", value: ui.query, placeholder: "搜尋景點、吉卜力公園、白川鄉、福井恐龍、搖曳露營△聖地、車站..." });
    const resWrap = ctx.el("div", { id: "pz-spot-results-wrap" });
    const renderSpotResults = () => {
      const filtered = catalog.list.filter((s) => (ui.region === "ALL" || (ui.region === "YURU_ONLY" ? s.isYuru : s.region === ui.region)) && (!ui.query || s._sq.includes(ui.query)));
      lblEl.textContent = `搜尋必去景點（找到 ${filtered.length} 個）`;
      ctx.clear(resWrap);
      const shown = ui.showAll ? filtered : filtered.slice(0, 12), wishSet = new Set(plan.wishlistSpots || []);
      resWrap.appendChild(ctx.el("div", { className: "pz-spot-grid" }, shown.map((s) => buildSpotCard(ctx, s, wishSet, onCommit, plan))));
      if (filtered.length > 12) resWrap.appendChild(mkBtn(ctx, "btn-secondary", ui.showAll ? "收起部分景點" : `顯示更多景點（尚餘 ${filtered.length - 12} 個）`, () => { ui.showAll = !ui.showAll; renderSpotResults(); }));
    };
    wireImeSearch(sIn, (val) => { ui.query = val; ui.showAll = false; renderSpotResults(); });
    renderSpotResults();
    return ctx.el("div", { className: "pz-mode-body" }, [buildMatcherBox(ctx, meta, plan, catalog, onCommit), chips, ctx.el("div", { className: "field" }, [lblEl, sIn]), resWrap]);
  }

  function buildHotelFirstBody(ctx, meta, plan, onCommit) {
    const catUi = window.OnsenCatalogUI, hotels = (ctx.state.data && ctx.state.data.hotels) || [];
    const hIn = ctx.el("input", { type: "search", id: "pz-htl-search", className: "pz-input", value: ui.htlQuery, placeholder: "輸入酒店或溫泉區（如：箱根、あわら、由布院、河口湖）..." });
    const areaSel = ctx.el("select", { id: "pz-htl-area", className: "pz-input" }, [ctx.el("option", { value: "ALL", textContent: "全部一休溫泉／市區分區" })]);
    const areaMap = new Map();
    hotels.forEach((h) => { if (h.ikyu_area_id && h.ikyu_area_zh && !areaMap.has(h.ikyu_area_id)) areaMap.set(h.ikyu_area_id, h.ikyu_area_zh); });
    Array.from(areaMap.entries()).forEach(([id, zh]) => areaSel.appendChild(ctx.el("option", { value: id, selected: ui.htlArea === id ? "selected" : null, textContent: zh })));
    const ci = meta.gapNights > 0 ? meta.gapStart : meta.startDate;
    const gridWrap = ctx.el("div", { id: "pz-htl-results-wrap" });
    const renderHotelResults = () => {
      const matches = hotels.filter((h) => (ui.htlArea === "ALL" || h.ikyu_area_id === ui.htlArea) && (!ui.htlQuery || (h._q || "").includes(ui.htlQuery)))
        .sort((a, b) => Number(b.deep_value_score || 0) - Number(a.deep_value_score || 0)).slice(0, 6);
      ctx.clear(gridWrap);
      gridWrap.appendChild(ctx.el("div", { className: "pz-match-grid" }, matches.map((h) => {
        const rq = catUi && catUi.resolveQuoteForDates ? catUi.resolveQuoteForDates(h, ci, "", h.nights) : null;
        const unit = rq ? rq.unitHkd : Number(h.per_night_hkd || 0), on = plan.stops.some((s) => hKey(ctx.state.hotelMap[s.hotelId]) === hKey(h));
        return ctx.el("div", { className: "pz-match-card" }, [
          ctx.el("div", { className: "pz-match-title", textContent: h.hotel_name }),
          ctx.el("div", { className: "card-meta", textContent: `${(catUi && catUi.locLabel) ? catUi.locLabel(h.city, h) : h.city} · ${ctx.money(unit)}/晚` }),
          mkBtn(ctx, `btn-secondary puzzle-add-btn${on ? " is-in-puzzle" : ""}`, on ? "✓ 已在拼圖（下方勾選景點）" : "🧩 加入拼圖並配景點", () => {
            if (!on) {
              const n = Math.min(Math.max(1, meta.gapNights > 0 ? Math.min(meta.gapNights, Number(h.nights || 3)) : Number(h.nights || 2)), 21);
              plan.stops.push({ hotelId: h.deal_id || hKey(h), quoteDealId: h.deal_id || null, nights: n, status: "planned", customNightHkd: null, selectedSpots: [] });
              onCommit(`已加入 ${h.hotel_name}`);
            }
          }),
        ]);
      })));
    };
    wireImeSearch(hIn, (val) => { ui.htlQuery = val; renderHotelResults(); });
    areaSel.addEventListener("change", () => { ui.htlArea = areaSel.value; renderHotelResults(); });
    renderHotelResults();
    return ctx.el("div", { className: "pz-mode-body" }, [
      ctx.el("div", { className: "pz-sub-head" }, [ctx.el("strong", null, "快速加入酒店，再於下方站點卡片逐個勾選附近景點"), ctx.el("div", { className: "puzzle-toolbar-actions" }, [mkBtn(ctx, "btn-secondary", `去「酒店溫泉」揀全部 ${hotels.length} 間`, () => goTab("tab-hotels")), mkBtn(ctx, "btn-secondary", "去「機＋酒」睇組合", () => goTab("tab-combos"))])]),
      ctx.el("div", { className: "pz-date-grid" }, [ctx.el("div", { className: "field" }, [ctx.el("label", { for: "pz-htl-search", textContent: "關鍵字搜尋酒店 / 溫泉" }), hIn]), ctx.el("div", { className: "field" }, [ctx.el("label", { for: "pz-htl-area", textContent: "一休溫泉分區" }), areaSel])]),
      gridWrap,
    ]);
  }

  function buildWorkbench(ctx, meta, plan, onCommit) {
    const catalog = buildCatalog(ctx.state.data), mode = plan.mode === "hotel_first" ? "hotel_first" : "spot_first";
    const switcher = ctx.el("div", { className: "pz-mode-bar", role: "group", "aria-label": "選擇規劃方式" }, [
      mkBtn(ctx, `pz-mode-btn${mode === "spot_first" ? " is-active" : ""}`, "🎯 先揀景點 → 搵附近酒店", () => { if (plan.mode !== "spot_first") { plan.mode = "spot_first"; onCommit("已切換至「先揀景點搵酒店」模式"); } }, { "aria-pressed": mode === "spot_first" ? "true" : "false" }),
      mkBtn(ctx, `pz-mode-btn${mode === "hotel_first" ? " is-active" : ""}`, "🏨 先揀酒店 → 配附近景點", () => { if (plan.mode !== "hotel_first") { plan.mode = "hotel_first"; onCommit("已切換至「先揀酒店配景點」模式"); } }, { "aria-pressed": mode === "hotel_first" ? "true" : "false" }),
    ]);
    const body = mode === "spot_first" ? buildSpotFirstBody(ctx, meta, plan, catalog, onCommit) : buildHotelFirstBody(ctx, meta, plan, onCommit);
    return ctx.el("div", { className: "puzzle-card" }, [switcher, body]);
  }

  function buildStopSpotChecklist(ctx, item, _idx, onCommit) {
    const catalog = buildCatalog(ctx.state.data), spots = spotsForHotel(ctx.state.data, item.hotel);
    const checked = new Set(item.stop.selectedSpots || []);
    checked.forEach((sid) => { if (catalog.byId[sid] && !spots.some((s) => s.id === sid)) spots.push(catalog.byId[sid]); });
    if (!spots.length) return null;
    const pills = spots.map((sp) => {
      const brief = sp.play_zh ? `🎡 ${sp.play_zh}${sp.why_go_zh ? ` ｜ ✅ ${sp.why_go_zh}` : ""}${sp.skip_if_zh ? ` ｜ ⚠️ ${sp.skip_if_zh}` : ""}` : (sp.summary_zh || "");
      const on = checked.has(sp.id), subTxt = [sp.rating > 0 ? `★ ${Number(sp.rating).toFixed(1)}` : "", brief].filter(Boolean).join(" · ");
      const toggle = mkBtn(ctx, `pz-spot-check${on ? " is-checked" : ""}`, `${on ? "✓ 必去 " : "+ "}${sp.name_zh}${sp.access_zh ? ` (${sp.access_zh})` : ""}`, () => {
        const list = item.stop.selectedSpots || [];
        item.stop.selectedSpots = on ? list.filter((x) => x !== sp.id) : [...list, sp.id];
        onCommit(on ? `已取消景點 ${sp.name_zh}` : `已將 ${sp.name_zh} 排入此站行程`);
      }, { role: "checkbox", "aria-checked": on ? "true" : "false", title: subTxt || sp.name_zh });
      return ctx.el("div", { className: "pz-spot-pill-col" }, [
        ctx.el("div", { className: "pz-spot-pill-wrap" }, [toggle, ctx.el("a", { href: sp.maps_url, target: "_blank", rel: "noopener noreferrer", className: "pz-mini-link", "aria-label": `在 Google Maps 查看 ${sp.name_zh}`, textContent: "↗" })]),
        subTxt ? ctx.el("div", { className: "pz-spot-sub", textContent: subTxt }) : null,
      ].filter(Boolean));
    });
    return ctx.el("div", { className: "pz-stop-spots" }, [
      ctx.el("div", { className: "spots-heading", textContent: `📍 此站順路景點（已揀 ${checked.size} 個 · 點擊勾選）` }),
      ctx.el("div", { className: "pz-stop-spot-list" }, pills),
    ]);
  }

  function addWishlistSpotByData(sp, sourceItem) {
    const tp = window.TripPuzzleUI, ctx = tp && tp.getCtx ? tp.getCtx() : null;
    if (!ctx || !ctx.state || !ctx.state.data) return;
    const sid = resolveSpotId(ctx.state.data, sp, sourceItem), plan = tp.getActivePlan();
    plan.mode = "spot_first";
    plan.wishlistSpots = Array.from(new Set([...(plan.wishlistSpots || []), sid]));
    ui.region = "ALL"; ui.query = "";
    tp.commitPlan(`已加入景點「${(sp && (sp.name_zh || sp.title_zh)) || "精選景點"}」並配對附近酒店`);
    goTab("tab-puzzle");
  }

  window.PuzzleSpotsUI = { buildCatalog, buildWorkbench, buildStopSpotChecklist, addWishlistSpotByData, pickYuruSpot: (_ctx, s) => addWishlistSpotByData(s, s) };
})();
