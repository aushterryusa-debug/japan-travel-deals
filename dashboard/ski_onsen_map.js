/* Nagoya-North Ski & Onsen Resorts (28 local Japanese resorts): map detail, catalog & #ski-map hash. */
(function () {
  "use strict";

  let skiFilter = "ALL";
  let skiQuery = "";
  let skiChipsSynced = false;
  let hashBound = false;

  const SKI_CHIP_LABELS = {
    ALL: "全部渡假村",
    TIER_S: "🟢 大人＋小童初學S級",
    NO_RSV: "🚆 巴士免預約／鐵路直達",
    NGO_KMQ_BEST: "⚡ 名古屋→小松順路",
    GIFU_HIDA: "🏔️ 岐阜・奧美濃・飛驒",
    HOKURIKU: "🦀 北陸・福井勝山・白山・富山",
    NAGANO_WEST_EAST: "🎿 長野・白馬・乘鞍・白樺・輕井澤",
    NAGANO_NORTH: "🐒 北信州・志賀・北志賀・野澤・斑尾",
    MYOKO: "❄️ 妙高・赤倉・Lotte Arai",
    DIRECT_ONLY: "⛷️ ゲレンデ直結・徒歩0-3分",
  };
  const TIER_META = {
    S: ["tag tag-good", "🟢 S級大人小童零經驗首選"],
    A: ["tag tag-navy", "🔵 A級初學友善"],
    B: ["tag tag-warn", "⚠️ B級斜度偏急12°+"],
  };
  const BUS_META = {
    no_rsv: ["tag tag-good", "🟢 巴士免預約/純鐵路"],
    rsv_req: ["tag tag-warn", "🟠 須事前預約巴士"],
    tour_taxi: ["tag tag-warn", "⚠️ 需直通巴/轉的士"],
  };

  function visibleResorts(ctx, regionId, isAllJp, showSki) {
    if (!showSki) return [];
    const list = (ctx.state.data && ctx.state.data.ski_onsen_resorts) || [];
    return list.filter((r) => isAllJp || regionId === "SKI_NORTH" || r.base_region === regionId);
  }

  function mkExtLink(ctx, href, cls, txt) {
    return ctx.el("a", { href: href || "#", target: "_blank", rel: "noopener noreferrer", className: cls, textContent: txt });
  }

  function fmtBusLabel(r) {
    const raw = r.bus_official_label_zh || "官方巴士預約";
    return /^[🚌🚆🎿]/u.test(raw) ? raw : `🚌 ${raw}`;
  }

  function buildBadges(ctx, item) {
    const isDirect = item.access_type === "direct";
    const [tCls, tTxt] = TIER_META[item.beginner_tier] || TIER_META.A;
    const [bCls, bTxt] = BUS_META[item.bus_booking_status] || BUS_META.rsv_req;
    const tags = [
      ctx.el("span", { className: tCls, textContent: tTxt }),
      ctx.el("span", { className: bCls, textContent: bTxt }),
      ctx.el("span", {
        className: isDirect ? "tag tag-good" : "tag tag-navy",
        textContent: isDirect ? "⛷️ ゲレンデ直結・徒歩0-3分" : "🚌 溫泉宿送迎／至近",
      }),
      ctx.el("span", { className: "tag tag-onsen", textContent: "♨️ 天然溫泉" }),
    ];
    if (item.ngo_kmq_fit) tags.push(ctx.el("span", { className: "tag tag-good", textContent: "✅ 名古屋→小松順路" }));
    return tags;
  }

  function buildInfoNodes(ctx, r) {
    const hotelTxt = r.hotel_ja ? `${r.hotel_ja}（${r.onsen_ja}）` : r.onsen_ja;
    const nodes = [
      ctx.el("p", { className: "card-meta" }, [ctx.el("strong", { textContent: r.title_zh })]),
      ctx.el("p", { className: "card-meta", textContent: `⛷️ 滑雪場：${r.ski_ja}` }),
      ctx.el("p", { className: "card-meta", textContent: `♨️ 溫泉酒店：${hotelTxt}` }),
    ];
    if (r.link_zh) nodes.push(ctx.el("p", { className: "card-meta", textContent: `🔗 雪場⇄酒店：${r.link_zh}` }));
    if (r.beginner_slope_ja) {
      nodes.push(ctx.el("p", { className: "card-meta" }, [
        ctx.el("strong", { textContent: "🔰 初學雪道：" }),
        r.beginner_slope_ja,
      ]));
    }
    if (r.bus_booking_zh) {
      nodes.push(ctx.el("p", { className: "card-meta" }, [
        ctx.el("strong", { textContent: "🚌 巴士預約：" }),
        r.bus_booking_zh,
      ]));
    }
    nodes.push(ctx.el("p", { className: "card-meta", textContent: `⛄ ${r.kids_zh} ｜ ❄️ ${r.dec_snow_zh}` }));
    nodes.push(ctx.el("p", { className: "card-meta", textContent: r.summary_zh }));
    return nodes;
  }

  function buildActionNodes(ctx, r, extraFirst, jalanPrimary) {
    const acts = [];
    if (extraFirst) acts.push(extraFirst);
    acts.push(mkExtLink(ctx, r.jalan_2a2c_url, jalanPrimary ? "btn-primary" : "btn-secondary", "🏨 Jalan 2大2小 查房"));
    if (r.bus_official_url) acts.push(mkExtLink(ctx, r.bus_official_url, "btn-secondary", fmtBusLabel(r)));
    acts.push(mkExtLink(ctx, r.ski_maps_url || r.maps_url, "btn-secondary", "⛷️ 雪場 Google Maps"));
    acts.push(mkExtLink(ctx, r.hotel_maps_url || r.maps_url, "btn-secondary", "♨️ 酒店 Google Maps"));
    acts.push(mkExtLink(ctx, r.gmap_from_nagoya_url, "btn-secondary", "🚆 名古屋出發路線"));
    acts.push(mkExtLink(ctx, r.gmap_to_komatsu_url, "btn-secondary", "✈️ 往小松機場路線"));
    return acts;
  }

  function renderSkiDetail(ctx, box, item, _renderNavLinks, appendTransitSteps) {
    box.appendChild(ctx.el("div", { className: "tag-row" }, buildBadges(ctx, item)));
    box.appendChild(ctx.el("h3", { textContent: item.name_ja }));
    buildInfoNodes(ctx, item).forEach((n) => box.appendChild(n));
    appendTransitSteps(ctx, box, [
      ["1. 名古屋出發", item.from_nagoya_zh],
      ["2. 往小松機場 KMQ", item.to_komatsu_zh],
    ]);
    box.appendChild(ctx.el("div", { className: "card-actions" }, buildActionNodes(ctx, item, null, true)));
  }

  function matchSkiFilter(r) {
    if (skiFilter === "TIER_S" && r.beginner_tier !== "S") return false;
    if (skiFilter === "NO_RSV" && r.bus_booking_status !== "no_rsv") return false;
    if (skiFilter === "NGO_KMQ_BEST" && !r.ngo_kmq_fit) return false;
    if (skiFilter === "DIRECT_ONLY" && r.access_type !== "direct") return false;
    if (!["ALL", "TIER_S", "NO_RSV", "NGO_KMQ_BEST", "DIRECT_ONLY"].includes(skiFilter) && r.corridor !== skiFilter) return false;
    if (!skiQuery) return true;
    const hay = r._sq || (r._sq = `${r.name_ja} ${r.title_zh} ${r.ski_ja} ${r.hotel_ja || ""} ${r.onsen_ja} ${r.link_zh || ""} ${r.beginner_slope_ja || ""} ${r.bus_booking_zh || ""} ${r.kids_zh} ${r.summary_zh} ${r.from_nagoya_zh} ${r.to_komatsu_zh}`.toLowerCase());
    return hay.includes(skiQuery);
  }

  function countForChip(list, k) {
    if (k === "ALL") return list.length;
    if (k === "TIER_S") return list.filter((x) => x.beginner_tier === "S").length;
    if (k === "NO_RSV") return list.filter((x) => x.bus_booking_status === "no_rsv").length;
    if (k === "NGO_KMQ_BEST") return list.filter((x) => Boolean(x.ngo_kmq_fit)).length;
    if (k === "DIRECT_ONLY") return list.filter((x) => x.access_type === "direct").length;
    return list.filter((x) => x.corridor === k).length;
  }

  function syncSkiChipCounts(ctx, list) {
    if (skiChipsSynced || !list.length) return;
    skiChipsSynced = true;
    const wrap = ctx.byId("ski-onsen-chips");
    if (!wrap) return;
    wrap.querySelectorAll(".chip-btn[data-ski]").forEach((btn) => {
      const k = btn.getAttribute("data-ski") || "ALL";
      const base = SKI_CHIP_LABELS[k];
      if (!base) return;
      btn.textContent = `${base} (${countForChip(list, k)})`;
    });
  }

  function renderSkiCatalog(ctx) {
    const list = (ctx.state.data && ctx.state.data.ski_onsen_resorts) || [];
    const grid = ctx.byId("ski-onsen-grid");
    if (!grid || !list.length) return;
    syncSkiChipCounts(ctx, list);
    const filtered = list.filter(matchSkiFilter);
    const sCnt = filtered.filter((r) => r.beginner_tier === "S").length;
    const noRsvCnt = filtered.filter((r) => r.bus_booking_status === "no_rsv").length;
    const directCnt = filtered.filter((r) => r.access_type === "direct").length;
    const cntEl = ctx.byId("ski-onsen-count");
    if (cntEl) cntEl.textContent = `顯示 ${filtered.length} / ${list.length} 間名古屋以北滑雪溫泉渡假村（其中 ${sCnt} 間初學S級・${noRsvCnt} 間巴士免預約・${directCnt} 間直結）`;
    ctx.clear(grid);
    filtered.forEach((r) => {
      const locBtn = ctx.el("button", { type: "button", className: "btn-primary", textContent: "🗺️ 喺 Google Maps 底圖定位" });
      locBtn.addEventListener("click", () => {
        if (window.LeafletMapUI && window.LeafletMapUI.focusSkiResort) window.LeafletMapUI.focusSkiResort(ctx, r);
      });
      const steps = ctx.el("div", { className: "transit-steps" }, [
        ctx.el("div", { className: "transit-step" }, [ctx.el("span", { className: "transit-step-num", textContent: "名古屋出發" }), ctx.el("span", { textContent: r.from_nagoya_zh })]),
        ctx.el("div", { className: "transit-step" }, [ctx.el("span", { className: "transit-step-num", textContent: "往小松機場" }), ctx.el("span", { textContent: r.to_komatsu_zh })]),
      ]);
      grid.appendChild(ctx.el("article", { className: "deal-card" }, [
        ctx.el("div", null, [
          ctx.el("div", { className: "card-head" }, buildBadges(ctx, r)),
          ctx.el("h4", { className: "card-title", textContent: r.name_ja }),
          ...buildInfoNodes(ctx, r),
          steps,
        ]),
        ctx.el("div", { className: "card-actions" }, buildActionNodes(ctx, r, locBtn, false)),
      ]));
    });
  }

  function checkSkiHash(ctx) {
    if (String(window.location.hash || "").toLowerCase() !== "#ski-map") return;
    const rb = ctx.byId("tab-routes");
    if (rb) { rb.checked = true; rb.dispatchEvent(new Event("change")); }
    if (window.LeafletMapUI && window.LeafletMapUI.openSkiMap) window.LeafletMapUI.openSkiMap(ctx);
    renderSkiCatalog(ctx);
  }

  function wireSkiEvents(ctx) {
    if (ctx.byId("ski-onsen-chips")) {
      ctx.wireChips("ski-onsen-chips", "data-ski", (v) => { skiFilter = v || "ALL"; renderSkiCatalog(ctx); });
    }
    const qIn = ctx.byId("ski-onsen-search");
    if (qIn) qIn.addEventListener("input", () => { skiQuery = String(qIn.value || "").trim().toLowerCase(); renderSkiCatalog(ctx); });
    if (!hashBound) {
      hashBound = true;
      window.addEventListener("hashchange", () => checkSkiHash(ctx));
      window.setTimeout(() => checkSkiHash(ctx), 30);
    }
  }

  window.SkiOnsenMapUI = { visibleResorts, renderSkiDetail, renderSkiCatalog, wireSkiEvents, checkSkiHash };
})();
