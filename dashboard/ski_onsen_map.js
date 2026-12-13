/* Nagoya-North Ski & Onsen Resorts (28 local Japanese resorts): map detail, catalog & #ski-map hash. */
(function () {
  "use strict";

  let skiFilter = "ALL";
  let skiQuery = "";
  let skiChipsSynced = false;
  let hashBound = false;

  const SKI_CHIP_LABELS = {
    ALL: "全部渡假村",
    NGO_KMQ_BEST: "⚡ 名古屋→小松順路",
    GIFU_HIDA: "🏔️ 岐阜・奧美濃・飛驒",
    HOKURIKU: "🦀 北陸・福井勝山・白山・富山",
    NAGANO_WEST_EAST: "🎿 長野・白馬・乘鞍・白樺・輕井澤",
    NAGANO_NORTH: "🐒 北信州・志賀・北志賀・野澤・斑尾",
    MYOKO: "❄️ 妙高・赤倉・Lotte Arai",
    DIRECT_ONLY: "⛷️ ゲレンデ直結・徒歩0-3分",
  };

  function visibleResorts(ctx, regionId, isAllJp, showSki) {
    if (!showSki) return [];
    const list = (ctx.state.data && ctx.state.data.ski_onsen_resorts) || [];
    return list.filter((r) => isAllJp || regionId === "SKI_NORTH" || r.base_region === regionId);
  }

  function mkExtLink(ctx, href, cls, txt) {
    return ctx.el("a", { href: href || "#", target: "_blank", rel: "noopener noreferrer", className: cls, textContent: txt });
  }

  function buildBadges(ctx, item) {
    const isDirect = item.access_type === "direct";
    const tags = [
      ctx.el("span", {
        className: isDirect ? "tag tag-good" : "tag tag-navy",
        textContent: isDirect ? "⛷️ ゲレンデ直結・徒歩0-3分" : "🚌 溫泉宿送迎／至近",
      }),
      ctx.el("span", { className: "tag tag-onsen", textContent: "♨️ 天然溫泉" }),
    ];
    if (item.ngo_kmq_fit) tags.push(ctx.el("span", { className: "tag tag-good", textContent: "✅ 名古屋→小松順路" }));
    return tags;
  }

  function renderSkiDetail(ctx, box, item, _renderNavLinks, appendTransitSteps) {
    box.appendChild(ctx.el("div", { className: "tag-row" }, buildBadges(ctx, item)));
    box.appendChild(ctx.el("h3", { textContent: item.name_ja }));
    box.appendChild(ctx.el("p", { className: "card-meta" }, [ctx.el("strong", { textContent: item.title_zh })]));
    box.appendChild(ctx.el("p", { className: "card-meta", textContent: `🎿 スキー場：${item.ski_ja}` }));
    box.appendChild(ctx.el("p", { className: "card-meta", textContent: `♨️ 温泉・源泉：${item.onsen_ja}` }));
    box.appendChild(ctx.el("p", { className: "card-meta", textContent: `⛄ 親子玩雪：${item.kids_zh}` }));
    box.appendChild(ctx.el("p", { className: "card-meta", textContent: `❄️ 12月下旬雪況：${item.dec_snow_zh}` }));
    box.appendChild(ctx.el("p", { className: "card-meta", textContent: item.summary_zh }));
    appendTransitSteps(ctx, box, [
      ["1. 名古屋出發", item.from_nagoya_zh],
      ["2. 往小松機場 KMQ", item.to_komatsu_zh],
    ]);
    box.appendChild(ctx.el("div", { className: "card-actions" }, [
      mkExtLink(ctx, item.jalan_2a2c_url, "btn-primary", "🏨 Jalan 2大2小 查房"),
      mkExtLink(ctx, item.maps_url, "btn-secondary", "📍 Google Maps 地標 (日本語)"),
      mkExtLink(ctx, item.gmap_from_nagoya_url, "btn-secondary", "🚆 名古屋出發 Google Maps 路線"),
      mkExtLink(ctx, item.gmap_to_komatsu_url, "btn-secondary", "✈️ 往小松機場 Google Maps 路線"),
    ]));
  }

  function matchSkiFilter(r) {
    if (skiFilter === "NGO_KMQ_BEST" && !r.ngo_kmq_fit) return false;
    if (skiFilter === "DIRECT_ONLY" && r.access_type !== "direct") return false;
    if (!["ALL", "NGO_KMQ_BEST", "DIRECT_ONLY"].includes(skiFilter) && r.corridor !== skiFilter) return false;
    if (!skiQuery) return true;
    const hay = r._sq || (r._sq = `${r.name_ja} ${r.title_zh} ${r.ski_ja} ${r.onsen_ja} ${r.kids_zh} ${r.summary_zh} ${r.from_nagoya_zh} ${r.to_komatsu_zh}`.toLowerCase());
    return hay.includes(skiQuery);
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
      const cnt = k === "ALL" ? list.length
        : (k === "NGO_KMQ_BEST" ? list.filter((x) => Boolean(x.ngo_kmq_fit)).length
          : (k === "DIRECT_ONLY" ? list.filter((x) => x.access_type === "direct").length
            : list.filter((x) => x.corridor === k).length));
      btn.textContent = `${base} (${cnt})`;
    });
  }

  function renderSkiCatalog(ctx) {
    const list = (ctx.state.data && ctx.state.data.ski_onsen_resorts) || [];
    const grid = ctx.byId("ski-onsen-grid");
    if (!grid || !list.length) return;
    syncSkiChipCounts(ctx, list);
    const filtered = list.filter(matchSkiFilter);
    const directCnt = filtered.filter((r) => r.access_type === "direct").length;
    const cntEl = ctx.byId("ski-onsen-count");
    if (cntEl) cntEl.textContent = `顯示 ${filtered.length} / ${list.length} 間名古屋以北滑雪溫泉渡假村（其中 ${directCnt} 間ゲレンデ直結・徒歩0-3分）`;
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
          ctx.el("p", { className: "card-meta" }, [ctx.el("strong", { textContent: r.title_zh })]),
          ctx.el("p", { className: "card-meta", textContent: `🎿 ${r.ski_ja}` }),
          ctx.el("p", { className: "card-meta", textContent: `♨️ ${r.onsen_ja}` }),
          ctx.el("p", { className: "card-meta", textContent: `⛄ ${r.kids_zh} ｜ ❄️ ${r.dec_snow_zh}` }),
          ctx.el("p", { className: "card-meta", textContent: r.summary_zh }),
          steps,
        ]),
        ctx.el("div", { className: "card-actions" }, [
          locBtn,
          mkExtLink(ctx, r.jalan_2a2c_url, "btn-secondary", "🏨 Jalan 2大2小 查房"),
          mkExtLink(ctx, r.maps_url, "btn-secondary", "📍 Google Maps (日本語)"),
          mkExtLink(ctx, r.gmap_from_nagoya_url, "btn-secondary", "🚆 名古屋出發路線"),
          mkExtLink(ctx, r.gmap_to_komatsu_url, "btn-secondary", "✈️ 往小松機場路線"),
        ]),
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
