(function () {
  "use strict";

  const TRIP_ZH = { round_trip: "同航空來回", split_mixed_airline: "去回拆買不同航空", split_open_jaw: "不同機場進出" };

  function flightCard(f, ctx) {
    const {
      state, el, money, fltTotal, isNgoTyoOj, isNgoKmqOj, isHokurikuFlt, flightCarrierLine,
      flightDetailNode, flightButtons, hubNames: HUB_ZH, makePuzzleButton,
    } = ctx;
    const flightPriceLabel = !state.includeBag ? "4人基本票價" :
      f.baggage_status === "included" ? "4人連寄艙票價" :
      f.baggage_status === "estimated" && f.baggage_cost_known ? "4人含寄艙費估算" : "4人連寄艙總價未明";
    const tot = fltTotal(f);
    const route = f.outbound_dest === f.return_origin ? `香港 HKG ⇄ ${HUB_ZH[f.outbound_dest] || f.outbound_dest}` : `香港 → ${HUB_ZH[f.outbound_dest] || f.outbound_dest} / ${HUB_ZH[f.return_origin] || f.return_origin} → 香港`;
    const carrier = flightCarrierLine(f, true);
    const stopTxt = f.outbound_stops === 0 && f.return_stops === 0 ? "直航" : `轉機 (${f.outbound_stops}站/${f.return_stops}站)`;
    return el("article", { className: "deal-card" }, [
      el("div", null, [
        el("div", { className: "card-head" }, [
          el("span", { className: "tag tag-navy", textContent: TRIP_ZH[f.trip_type] || f.trip_type }),
          ...(isNgoTyoOj(f) ? [el("span", { className: "tag tag-jtb", textContent: "名古屋入·東京走" })] : []),
          ...(isNgoKmqOj(f) ? [el("span", { className: "tag tag-jtb", textContent: "名古屋↔小松順路" })] : []),
          ...(isHokurikuFlt(f) ? [el("span", { className: "tag tag-jalan", textContent: "🦀 北陸小松/富山" })] : []),
          el("span", { className: f.baggage_included ? "tag tag-good" : "tag tag-warn", textContent: f.baggage_status === "included" ? "已包寄艙行李" : (f.baggage_cost_known ? "寄艙費為估算" : "寄艙費未明") }),
        ]),
        el("h3", { className: "card-title", textContent: route }),
        el("p", { className: "card-meta", textContent: `${carrier} · ${stopTxt} · ${f.nights}晚 (${f.outbound_duration} / ${f.return_duration})` }),
        flightDetailNode(f),
      ]),
      el("div", { className: "price-panel" }, [
        el("div", { className: "price-main-row" }, [el("span", { className: "price-unit", textContent: flightPriceLabel }), el("span", { className: "price-big", textContent: money(tot) })]),
        el("div", { className: "price-sub-row" }, [Number.isFinite(tot) ? el("span", null, `平均每人 ${money(tot / 4)}`) : null, Number.isFinite(tot) && f.discount_vs_median_pct > 0 ? el("span", { className: "save-text", textContent: `比同線中位價平 ${f.discount_vs_median_pct}%` }) : el("span", null, `淨票價 ${money(f.total_4pax_base_hkd)}`)]),
      ]),
      el("div", { className: "card-actions" }, [...flightButtons(f, true), makePuzzleButton(f)]),
    ]);
  }


  function create(ctx) {
    const {
      state, byId, el, clear, announce, money, fltTotal, familyBudgetPrice, isMainFlight, isSafeFlight,
      matchFlightPeriod, isNgoTyoOj, isNgoKmqOj, isHokurikuFlt, renderChart,
    } = ctx;
    const quotedFlight = (f) => Number.isFinite(fltTotal(f)) ? fltTotal(f) : Infinity;
    function renderFlights() {
      const [period, type, stops, sortBy] = ["flt-period", "flt-type", "flt-stops", "flt-sort"].map((id) => byId(id).value);
      const airline = byId("flt-airline") ? byId("flt-airline").value : "ALL";
      const fltBudget = byId("flt-budget") ? byId("flt-budget").value : "ALL";
      const safeOnly = Boolean(byId("flt-school-safe") && byId("flt-school-safe").checked);
      const enh = window.AppEnhancementsUI;
      const noBudgetMatches = state.data.flights.filter((f) => {
        if (!window.FlightRefreshUI.isAvailableFlight(f)) return false;
        if (state.fltHub === "TYO" && !["NRT", "HND"].includes(f.outbound_dest) && !["NRT", "HND"].includes(f.return_origin)) return false;
        if (state.fltHub === "NGO_TYO" && !isNgoTyoOj(f)) return false;
        if (state.fltHub === "NGO_KMQ" && !isNgoKmqOj(f)) return false;
        if (state.fltHub === "HOKURIKU" && !isHokurikuFlt(f)) return false;
        if (state.fltHub === "OTHER" && !["TAK", "SDJ"].includes(f.outbound_dest) && !["TAK", "SDJ"].includes(f.return_origin)) return false;
        if (!["ALL", "TYO", "NGO_TYO", "NGO_KMQ", "HOKURIKU", "OTHER"].includes(state.fltHub) && f.outbound_dest !== state.fltHub && f.return_origin !== state.fltHub) return false;
        if (type !== "ALL" && f.trip_type !== type) return false;
        if (window.FlightRefreshUI && !window.FlightRefreshUI.matchesAirlineFilter(f, airline)) return false;
        if (window.FlightRefreshUI ? !window.FlightRefreshUI.matchesStopsFilter(f, stops) : (stops === "DIRECT" && (f.outbound_stops > 0 || f.return_stops > 0))) return false;
        return matchFlightPeriod(f, period);
      });
      const comparable = (f) => !safeOnly || isSafeFlight(f);
      const baseMatches = noBudgetMatches.filter((f) => !enh || enh.matchesFlightBudget(familyBudgetPrice(f), fltBudget));
      const unknownBudgetCount = fltBudget === "ALL" ? 0 : noBudgetMatches.filter((f) => comparable(f) && !Number.isFinite(familyBudgetPrice(f))).length;
      const overBudgetCount = fltBudget === "ALL" ? 0 : noBudgetMatches.filter((f) => comparable(f) && familyBudgetPrice(f) > Number(fltBudget)).length;
      const trapCount = baseMatches.filter((f) => !isSafeFlight(f)).length;
      window.FlightRefreshUI.updateSchoolSafeCount(byId, "flt-school-safe-wrap", "flt-trap-count", trapCount, safeOnly);
      const allMatches = baseMatches.filter(comparable);
      const collapsedCount = allMatches.filter((f) => !isMainFlight(f)).length;
      const list = allMatches.filter((f) => state.showMiddleTaiwan || isMainFlight(f));
      list.sort((a, b) => Number(isMainFlight(b)) - Number(isMainFlight(a)) ||
        Number(Number.isFinite(fltTotal(b))) - Number(Number.isFinite(fltTotal(a))) ||
        (sortBy === "value" ? b.deep_value_score - a.deep_value_score || quotedFlight(a) - quotedFlight(b) :
          sortBy === "disc_desc" ? b.discount_vs_median_pct - a.discount_vs_median_pct : quotedFlight(a) - quotedFlight(b)));
      state.lastFlights = list;
      renderChart(list);
      if (state.fltHub === "ALL" && period === "ALL" && type === "ALL" && airline === "ALL" && stops === "ALL" && byId("nav-count-flights")) byId("nav-count-flights").textContent = String(list.length);
      const shown = list.slice(0, state.fltVisibleLimit || 60);
      const budTxt = fltBudget !== "ALL" ? `（連寄艙預算上限 ≤ ${money(Number(fltBudget))}）` : " · 2大2小 (4人)";
      const sumNode = byId("flt-summary-text");
      clear(sumNode);
      sumNode.appendChild(document.createTextNode(`找到 ${list.length} 個航班組合，顯示 ${shown.length} 個${budTxt}`));
      if (overBudgetCount || unknownBudgetCount) {
        const counts = [overBudgetCount ? `${overBudgetCount} 個超出預算` : "", unknownBudgetCount ? `${unknownBudgetCount} 個總價未明` : ""].filter(Boolean).join("、");
        const unlockBtn = el("button", { type: "button", className: "chip-btn flt-results-btn", textContent: `取消預算上限（另有 ${counts}）` });
        unlockBtn.addEventListener("click", () => { byId("flt-budget").value = "ALL"; state.fltVisibleLimit = 60; renderFlights(); announce("已取消機票預算上限"); });
        sumNode.appendChild(unlockBtn);
      }
      if (collapsedCount) {
        const otherBtn = el("button", {
          type: "button", className: "chip-btn flt-results-btn", "aria-expanded": state.showMiddleTaiwan ? "true" : "false", "aria-controls": "flights-grid",
          textContent: `${state.showMiddleTaiwan ? "收起" : "顯示"} ${collapsedCount} 個台灣轉機 4–18 小時的組合`,
        });
        otherBtn.addEventListener("click", () => {
          state.showMiddleTaiwan = !state.showMiddleTaiwan;
          state.fltVisibleLimit = state.showMiddleTaiwan ? allMatches.length : 60;
          renderFlights();
          sumNode.querySelector('[aria-controls="flights-grid"]')?.focus();
        });
        sumNode.appendChild(otherBtn);
      }
      byId("flt-empty").hidden = list.length > 0 || collapsedCount > 0;
      const grid = byId("flights-grid");
      clear(grid);
      shown.forEach((f) => grid.appendChild(flightCard(f, ctx)));
      if (byId("flt-more-wrap")) {
        byId("flt-more-wrap").hidden = shown.length >= list.length;
        if (byId("flt-more-btn")) byId("flt-more-btn").textContent = `顯示更多平機票 (+60班 · 餘 ${Math.max(0, list.length - shown.length)} 班)`;
        if (byId("flt-all-btn")) byId("flt-all-btn").textContent = `一次過顯示全部 ${list.length} 班`;
      }
    }


    return { renderFlights };
  }

  window.FlightResultsUI = { create };
})();
