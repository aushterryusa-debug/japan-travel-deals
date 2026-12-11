/* Flight timetable/codeshare/Taiwan-airline transparency helpers, official airline CTAs, and 4x-daily schedule badge. */
(function () {
  "use strict";

  const SCHEDULE_TEXT_ZH = "每日 06:00 / 10:00 / 14:00 / 19:00 自動更新";
  const QUOTE_MAX_AGE_MS = 14 * 60 * 60 * 1000;
  const TAIWAN_AIRPORTS = new Set(["TPE", "TSA", "KHH", "RMQ"]);
  const PERIOD_RANGES = { DEC_OFF: ["2026-12-01", "2026-12-19"], JAN_DIP: ["2027-01-06", "2027-01-26"], FEB_CNY: ["2027-01-27", "2027-02-11"], FEB_POST: ["2027-02-12", "2027-02-28"] };
  const XMAS_EXACT = {
    XMAS_03: ["xmas_23dec_03jan", "2026-12-23", "2027-01-03"], XMAS_02: ["xmas_23dec_02jan", "2026-12-23", "2027-01-02"],
    XMAS_22_02: ["xmas_22dec_02jan", "2026-12-22", "2027-01-02"], XMAS_20_30: ["xmas_20dec_30dec", "2026-12-20", "2026-12-30"],
    XMAS_24_03: ["xmas_24dec_03jan", "2026-12-24", "2027-01-03"],
  };
  const AIRLINE_META = [
    ["hk express", "HK Express", "HK Express", "https://www.hkexpress.com/zh-hk/"],
    ["香港快運", "HK Express", "HK Express", "https://www.hkexpress.com/zh-hk/"],
    ["cathay", "國泰航空", "國泰航空 Cathay Pacific", "https://www.cathaypacific.com/cx/zh_HK.html"],
    ["國泰", "國泰航空", "國泰航空 Cathay Pacific", "https://www.cathaypacific.com/cx/zh_HK.html"],
    ["greater bay", "大灣區航空", "大灣區航空 Greater Bay", "https://www.greaterbay-airlines.com/hk/zh_HK.html"],
    ["大灣區", "大灣區航空", "大灣區航空 Greater Bay", "https://www.greaterbay-airlines.com/hk/zh_HK.html"],
    ["hong kong airlines", "香港航空", "香港航空 Hong Kong Airlines", "https://www.hongkongairlines.com/zh_HK/hx/homepage"],
    ["香港航空", "香港航空", "香港航空 Hong Kong Airlines", "https://www.hongkongairlines.com/zh_HK/hx/homepage"],
    ["eva", "長榮航空", "長榮航空 EVA Air", "https://www.evaair.com/zh-hk/index.html"],
    ["uni air", "長榮航空", "長榮航空 EVA Air", "https://www.evaair.com/zh-hk/index.html"],
    ["長榮", "長榮航空", "長榮航空 EVA Air", "https://www.evaair.com/zh-hk/index.html"],
    ["china airlines", "中華航空", "中華航空 China Airlines", "https://www.china-airlines.com/hk/zh"],
    ["mandarin", "中華航空", "中華航空 China Airlines", "https://www.china-airlines.com/hk/zh"],
    ["中華航空", "中華航空", "中華航空 China Airlines", "https://www.china-airlines.com/hk/zh"],
    ["華航", "中華航空", "中華航空 China Airlines", "https://www.china-airlines.com/hk/zh"],
    ["starlux", "星宇航空", "星宇航空 STARLUX", "https://www.starlux-airlines.com/zh-TW"],
    ["星宇", "星宇航空", "星宇航空 STARLUX", "https://www.starlux-airlines.com/zh-TW"],
    ["tigerair", "台灣虎航", "台灣虎航 Tigerair Taiwan", "https://www.tigerairtw.com/zh-tw/"],
    ["虎航", "台灣虎航", "台灣虎航 Tigerair Taiwan", "https://www.tigerairtw.com/zh-tw/"],
    ["korean air", "大韓航空", "大韓航空 Korean Air", "https://www.koreanair.com/"],
    ["asiana", "韓亞航空", "韓亞航空 Asiana", "https://flyasiana.com/"],
    ["all nippon", "全日空 ANA", "全日空 ANA", "https://www.ana.co.jp/zh/hk/"],
    ["ana", "全日空 ANA", "全日空 ANA", "https://www.ana.co.jp/zh/hk/"],
    ["japan airlines", "日本航空 JAL", "日本航空 JAL", "https://www.jal.co.jp/hk/zhhk/"],
    ["jal", "日本航空 JAL", "日本航空 JAL", "https://www.jal.co.jp/hk/zhhk/"],
    ["peach", "樂桃 Peach", "樂桃航空 Peach", "https://www.flypeach.com/hk"],
    ["jetstar", "Jetstar", "Jetstar Japan", "https://www.jetstar.com/hk/zh/home"],
  ];
  const CARRIER_RULES = {
    CI: [/china airlines|mandarin airlines|中華航空|華航|華信/i, /\b(?:CI|AE)\s*\d+/i],
    BR: [/eva air|uni air|長榮|立榮/i, /\b(?:BR|B7)\s*\d+/i],
    JX: [/starlux|星宇/i, /\bJX\s*\d+/i],
    IT: [/tigerair|台灣虎航|虎航/i, /\bIT\s*\d+/i],
    HK_FSC: [/cathay pacific|hong kong airlines|國泰航空|香港航空/i, /\b(?:HX\s*\d+|CX\s*[0-46-9]\d{1,3})\b/i],
    HK_LCC: [/hk express|香港快運|greater bay|大灣區/i, /\b(?:UO\s*\d+|HB\s*\d+|CX\s*5\d{3})\b/i],
    JP_ALL: [/\bana\b|all nippon|全日空|\bjal\b|japan airlines|日本航空|peach|樂桃|jetstar|捷星/i, /\b(?:NH|JL|MM|GK)\s*\d+/i],
    KR_ALL: [/korean air|大韓|asiana|韓亞/i, /\b(?:KE|OZ)\s*\d+/i],
  };

  function fmtMonthDay(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || "").trim());
    return m ? `${Number(m[2])}月${Number(m[3])}日` : String(iso || "");
  }
  const fmtShortSlash = (iso) => { const s = String(iso || "").trim(); return s.length >= 10 ? s.slice(5, 10).replace("-", "/") : s; };
  function fmtMins(mins) {
    const n = Math.max(0, Math.round(Number(mins || 0))), h = Math.floor(n / 60), rem = n % 60;
    return h > 0 ? `${h}h${rem > 0 ? `${rem}m` : ""}` : `${rem}m`;
  }

  function isXmasTrip(f) {
    const tag = String((f && f.period_tag) || ""), out = String((f && f.outbound_date) || "");
    return tag.startsWith("xmas_") || (out >= "2026-12-20" && out <= "2026-12-31");
  }

  function isTaiwanOvernight(f) {
    return (f?.taiwan_transfers || []).some((t) => t.arrival_date !== t.departure_date);
  }

  function taiwanVisibility(f) {
    if (!f || f.flight_integrity_version !== 2 || !Array.isArray(f.taiwan_transfers)) return "excluded";
    const airports = [...(f.outbound_layover_airports || []), ...(f.return_layover_airports || [])].filter((a) => TAIWAN_AIRPORTS.has(a));
    const transfers = f.taiwan_transfers;
    if (airports.length !== transfers.length || !transfers.every((t, i) =>
      t && t.airport === airports[i] &&
      Number.isInteger(t.minutes) && t.minutes > 0 && t.minutes <= 1200 &&
      /^\d{4}-\d{2}-\d{2}$/.test(t.arrival_date) && /^\d{4}-\d{2}-\d{2}$/.test(t.departure_date) &&
      /^\d{2}:\d{2}$/.test(t.arrival_time) && /^\d{2}:\d{2}$/.test(t.departure_time) &&
      Date.parse(`${t.departure_date}T${t.departure_time}:00+08:00`) - Date.parse(`${t.arrival_date}T${t.arrival_time}:00+08:00`) === t.minutes * 60000
    )) return "excluded";
    return transfers.some(({ minutes }) => minutes >= 240 && minutes <= 1080) ? "collapsed" : "main";
  }

  function flightExpiry(f) {
    if (taiwanVisibility(f) === "excluded") return NaN;
    const stamp = String(f.scraped_at || "");
    return /(?:Z|[+-]\d{2}:\d{2})$/i.test(stamp) ? Date.parse(stamp) + QUOTE_MAX_AGE_MS : NaN;
  }

  function isAvailableFlight(f, now = Date.now()) {
    const expiry = flightExpiry(f);
    return Number.isFinite(expiry) && now <= expiry && now >= expiry - QUOTE_MAX_AGE_MS;
  }

  function flightTotal(f, includeBag, now = Date.now()) {
    if (!isAvailableFlight(f, now) || (includeBag && (f.baggage_cost_known !== true || !["included", "estimated"].includes(f.baggage_status)))) return NaN;
    const price = Number(includeBag ? f.all_in_total_4pax_hkd : f.total_4pax_base_hkd);
    return Number.isFinite(price) && price > 0 ? price : NaN;
  }

  function flightCarrierHaystack(f) {
    if (!f) return ["", ""];
    const ol = f.outbound_leg || {}, rl = f.return_leg || {};
    const names = [f.outbound_airline, f.return_airline, f.outbound_operating_airline, f.return_operating_airline, ol.marketing_airline, ol.operating_airline, rl.marketing_airline, rl.operating_airline].filter(Boolean).join(" | ");
    const nums = [f.outbound_flight_numbers, f.return_flight_numbers, ol.flight_numbers, rl.flight_numbers].filter(Boolean).join(" | ");
    return [names, nums];
  }

  function matchesSingleCarrier(f, key) {
    const rule = CARRIER_RULES[key];
    if (!rule || !f) return false;
    const [names, nums] = flightCarrierHaystack(f);
    if (key === "HK_FSC" && !/hong kong airlines|香港航空|\bHX\s*\d+/i.test(`${names} ${nums}`)) {
      const hasRealCx = /\bCX\s*[0-46-9]\d{1,3}\b/i.test(nums) || (!nums && /cathay|國泰航空/i.test(names) && !/hk express/i.test(names));
      if (!hasRealCx) return false;
    }
    return rule[0].test(names) || rule[1].test(nums);
  }

  function matchesAirlineFilter(f, code) {
    if (!code || code === "ALL") return true;
    if (code === "TW_ALL") return ["CI", "BR", "JX", "IT"].some((k) => matchesSingleCarrier(f, k));
    return matchesSingleCarrier(f, code);
  }

  const isTaiwanCarrierFlight = (f) => matchesAirlineFilter(f, "TW_ALL");

  function formatSingleCarrier(rawName) {
    const s = String(rawName || "").trim();
    if (!s || s.includes("執飛")) return s;
    const low = s.toLowerCase();
    for (const [kw, , display] of AIRLINE_META) {
      if (low.includes(kw)) return display;
    }
    return s;
  }

  function formatCarrierDisplay(name) {
    const raw = String(name || "").trim();
    if (!raw) return "";
    return Array.from(new Set(raw.split(/\s*\+\s*|\s*\/\s*/).map(formatSingleCarrier).filter(Boolean))).join(" + ");
  }

  function hasNextDayReturn(f) {
    if (!f) return false;
    if (f.return_next_day_arrival) return true;
    const ret = String(f.return_date || ""), arr = String(f.return_arrival_date || (f.return_leg && f.return_leg.arr_date) || ret);
    return Boolean(arr && ret && arr > ret);
  }

  function hasLayoverTrap(f) {
    return f?.long_layover_trap === true;
  }

  function isSchoolSafeFlight(f) {
    if (!f || f.school_safe_arrival === false || hasLayoverTrap(f)) return false;
    if (isXmasTrip(f) && (!f.return_arrival_date || f.return_arrival_date > "2027-01-03" || f.school_safe_jan3 === false)) return false;
    const hasTaiwanTransfer = (f.taiwan_transfers || []).length > 0;
    return hasTaiwanTransfer ? f.school_safe_arrival === true : !hasNextDayReturn(f);
  }

  function matchesStopsFilter(f, mode) {
    if (!mode || mode === "ALL") return true;
    const transfers = f.taiwan_transfers || [];
    if (mode === "TAIWAN_ALL") return transfers.length > 0;
    if (mode === "TAIWAN_FAST") return transfers.length > 0 && transfers.every((t) => t.minutes < 240);
    if (mode === "TAIWAN_PLAY") return taiwanVisibility(f) === "main" && transfers.some((t) => t.minutes > 1080);
    const twSleep = isTaiwanOvernight(f);
    const nonstop = Number(f.outbound_stops || 0) === 0 && Number(f.return_stops || 0) === 0 && !twSleep;
    if (mode === "DIRECT") return f.transit_category === "direct" || nonstop;
    if (mode === "TAIWAN_SLEEP") return twSleep;
    if (mode === "TRANSIT_FAST") return !nonstop && Number.isFinite(f.max_layover_mins) && f.max_layover_mins <= 360;
    return true;
  }

  function matchHotelXmas(start, end, period) {
    if (period === "XMAS_ALL") return start >= "2026-12-20" && end <= "2027-01-04";
    if (period === "XMAS_02") return start >= "2026-12-23" && end <= "2027-01-02";
    if (period === "XMAS_03") return start >= "2026-12-23" && end <= "2027-01-03" && !(start === "2026-12-23" && end === "2027-01-02");
    if (period === "XMAS_22_02") return start >= "2026-12-22" && end <= "2027-01-02";
    if (period === "XMAS_20_30") return start >= "2026-12-20" && end <= "2026-12-31";
    if (period === "XMAS_24_03") return start >= "2026-12-23" && end <= "2027-01-03";
    return false;
  }

  function matchPeriod(start, end, period, isHotel, periodTag, retArr) {
    if (!period || period === "ALL") return true;
    if (period.startsWith("XMAS_")) {
      if (isHotel) return matchHotelXmas(start, end, period);
      if (period === "XMAS_ALL") return start >= "2026-12-20" && start <= "2026-12-26" && retArr >= start && retArr <= "2027-01-03";
      const spec = XMAS_EXACT[period];
      if (!spec) return true;
      return start === spec[1] && retArr === spec[2];
    }
    const rng = PERIOD_RANGES[period];
    return rng ? (start >= rng[0] && start <= rng[1]) : true;
  }

  function ticketSearchUrl(ticket, singleTicket) {
    const out = `${ticket.origin} 去 ${ticket.destination} ${ticket.departure_date}`;
    const back = singleTicket ? ` ${ticket.return_origin} 去 ${ticket.origin} ${ticket.return_departure_date}` : " 單程";
    const query = `${out}${back} ${ticket.flight_numbers || ""} 2位成人 2位兒童`;
    return `https://www.google.com/travel/flights?hl=zh-HK&curr=HKD&q=${encodeURIComponent(query)}`;
  }

  function datedTicketUrl(ticket) {
    if (ticket.url_kind !== "booking") return null;
    try {
      const url = new URL(ticket.url);
      return url.protocol === "https:" ? url.href : null;
    } catch (error) {
      if (error instanceof TypeError) return null;
      throw error;
    }
  }

  function buildVerifyButtons(el, f, primary) {
    if (!isAvailableFlight(f)) return [];
    const raw = Array.isArray(f.booking_tickets) ? f.booking_tickets : [];
    const [out, back] = raw;
    const tickets = f.booking_type === "through_ticket" && out && back ? [{
      ...out, return_origin: back.origin, return_departure_date: back.departure_date,
      flight_numbers: [out.flight_numbers, back.flight_numbers].filter(Boolean).join(" / "),
    }] : raw;
    return tickets.map((t, i) => {
      const actualUrl = datedTicketUrl(t);
      const label = tickets.length === 1 ? "機票" : `機票 ${i + 1}`;
      const dates = t.return_departure_date ? `${t.departure_date} / ${t.return_departure_date}` : t.departure_date;
      const airports = !t.return_departure_date ? `${t.origin} → ${t.destination}` : t.return_origin === t.destination ?
        `${t.origin} ⇄ ${t.destination}` : `${t.origin} → ${t.destination} / ${t.return_origin} → ${t.origin}`;
      const route = `${airports} · ${dates} · ${t.flight_numbers}`;
      return el("a", {
        href: actualUrl || ticketSearchUrl(t, tickets.length === 1 && Boolean(t.return_departure_date)),
        target: "_blank", rel: "noopener noreferrer",
        className: primary && i === 0 ? "btn-primary" : "btn-secondary",
        textContent: `${actualUrl ? "查看訂票" : "按日期搜尋"}：${label} ${route}`,
      });
    });
  }

  function extractOtaProvider(f) {
    const direct = String((f && f.ota_provider) || "").trim();
    if (direct) return direct;
    const m = /via\s+([^)]+)\)/i.exec(String((f && f.source_name) || ""));
    return m ? m[1].trim() : "Google Flights / Kayak 實時報價";
  }

  function extractBaggageTruth(f, includeBag, moneyFn) {
    if (f.baggage_status === "included") return "票價已包寄艙行李";
    if (f.baggage_status === "unknown" || !f.baggage_cost_known) return "2件20kg寄艙費未有報價 · 暫不能計算連行李總價";
    if (!includeBag) return "僅基本票價 · 未計寄艙行李";
    const addon = moneyFn ? moneyFn(f.est_family_baggage_addon_hkd) : `HK$${Number(f.est_family_baggage_addon_hkd).toLocaleString("en-US")}`;
    return `家庭2件20kg寄艙費估算 +${addon} · 非航空公司即時報價`;
  }

  function formatCodeshareDetail(rawFnum, opAir, mktAir) {
    const opMatch = /\(([^)]*?)\s*執飛\)/.exec(rawFnum), opCode = opMatch ? opMatch[1].trim() : "";
    const cleanCode = rawFnum.replace(/\s*\([^)]*執飛\)/g, "").trim(), carrier = opAir || mktAir || "聯營航空";
    const note = opCode && !carrier.includes(opCode) ? `⚠️ ${carrier} ${opCode} 執飛聯營` : `⚠️ ${carrier} 執飛聯營`;
    return { code: cleanCode, note };
  }

  function formatLegLine(f, dir) {
    const isOut = dir === "out", leg = (isOut ? f.outbound_leg : f.return_leg) || {}, prefix = isOut ? "去程" : "回程";
    const dt = fmtShortSlash(leg.dep_date || (isOut ? f.outbound_date : f.return_date));
    const rawFnum = String(leg.flight_numbers || (isOut ? f.outbound_flight_numbers : f.return_flight_numbers) || "").trim();
    const depT = String(leg.dep_time || (isOut ? f.outbound_dep_time : f.return_dep_time) || "").trim();
    const arrT = String(leg.arr_time || (isOut ? f.outbound_arr_time : f.return_arr_time) || "").trim();
    const stops = Number(leg.stops !== undefined ? leg.stops : (isOut ? f.outbound_stops : f.return_stops) || 0);
    const dur = String(leg.duration || (isOut ? f.outbound_duration : f.return_duration) || "").trim();
    const layZh = String(leg.layover_zh || (isOut ? f.outbound_layover_zh : f.return_layover_zh) || (stops === 0 ? "直航" : `轉機${stops}站`)).trim();
    const isCs = Boolean(leg.is_codeshare !== undefined ? leg.is_codeshare : (isOut ? f.outbound_is_codeshare : f.return_is_codeshare));
    const opAir = String(leg.operating_airline || (isOut ? f.outbound_operating_airline : f.return_operating_airline) || "").trim();
    const mktAir = formatSingleCarrier(leg.marketing_airline || (isOut ? f.outbound_airline : f.return_airline) || "");

    const cs = isCs ? formatCodeshareDetail(rawFnum, opAir, mktAir) : { code: rawFnum, note: "" };
    const codePart = cs.code || mktAir || "航班";
    const arrDate = fmtShortSlash(leg.arr_date || (isOut ? f.outbound_arrival_date : f.return_arrival_date));
    const timePart = depT && arrT ? `${depT} → ${arrDate} ${arrT}` : "";
    const bracketParts = cs.note ? [cs.note, layZh] : [layZh, cs.code && mktAir ? mktAir : ""].filter(Boolean);
    const elapsed = dur ? ` · 全程 ${dur}` : "";
    return `${prefix} ${dt} ${timePart} · ${codePart}${elapsed} (${bracketParts.join(" · ")})`;
  }

  function pickCodeshareOperator(f) {
    const ops = [];
    if ((f.outbound_is_codeshare || (f.outbound_leg && f.outbound_leg.is_codeshare)) && (f.outbound_operating_airline || (f.outbound_leg && f.outbound_leg.operating_airline))) {
      ops.push(f.outbound_operating_airline || f.outbound_leg.operating_airline);
    }
    if ((f.return_is_codeshare || (f.return_leg && f.return_leg.is_codeshare)) && (f.return_operating_airline || (f.return_leg && f.return_leg.operating_airline))) {
      ops.push(f.return_operating_airline || f.return_leg.operating_airline);
    }
    return Array.from(new Set(ops)).join(" / ") || f.operating_airline || "廉航聯營";
  }

  function buildSafetyBadges(el, f) {
    const badges = [];
    const retDate = String(f.return_date || ""), arrDate = String(f.return_arrival_date || (f.return_leg && f.return_leg.arr_date) || retDate);
    const arrTime = String(f.return_arr_time || (f.return_leg && f.return_leg.arr_time) || "").trim(), arrMd = fmtMonthDay(arrDate);
    const twSleep = isTaiwanOvernight(f), nextDay = hasNextDayReturn(f), layTrap = hasLayoverTrap(f), safe = isSchoolSafeFlight(f);

    const retOv = Boolean(twSleep && arrDate && retDate && arrDate > retDate);
    if (isTaiwanCarrierFlight(f)) badges.push(el("span", { className: "tag flt-badge-tw-carrier", textContent: "台灣航空" }));
    if (twSleep) badges.push(el("span", { className: "tag flt-badge-tw-sleep", textContent: retOv ? `回程台灣轉機跨日（${arrMd}抵港）` : "台灣轉機跨日" }));
    if (f.is_codeshare || f.outbound_is_codeshare || f.return_is_codeshare) {
      badges.push(el("span", { className: "tag flt-badge-codeshare", textContent: `⚠️ 聯營航班 (${pickCodeshareOperator(f)} 執飛)` }));
    }
    if (!safe && nextDay) badges.push(el("span", { className: "tag flt-badge-danger", textContent: `${arrMd}${arrTime ? ` ${arrTime}` : ""} 抵港 · 跨日返港` }));
    if (layTrap) {
      const lzh = f.layover_zh || f.return_layover_zh || f.outbound_layover_zh || "長轉機";
      badges.push(el("span", { className: "tag flt-badge-danger", textContent: `🚨 長轉機等候 ${fmtMins(f.max_layover_mins)} (${lzh})` }));
    }
    if (safe) {
      const txt = isXmasTrip(f) ? `${arrMd}${arrTime ? ` ${arrTime}` : ""} 抵港 · 符合返學日期` : `回程抵港 ${arrMd}${arrTime ? ` ${arrTime}` : ""}`;
      badges.push(el("span", { className: "tag flt-badge-safe", textContent: txt }));
    }
    return badges;
  }

  function buildFlightDetailBlock(el, f, opts) {
    const o = opts || {}, ota = extractOtaProvider(f), bagTxt = extractBaggageTruth(f, o.includeBag !== false, o.money);
    const separate = f.booking_type === "separate_tickets";
    const transferLines = (f.taiwan_transfers || []).map((t) => el("p", {
      className: "flt-leg-line",
      textContent: `${t.airport} 轉機 ${fmtMins(t.minutes)} · 當地 ${t.arrival_date} ${t.arrival_time} 抵達 → ${t.departure_date} ${t.departure_time} 起飛`,
    }));
    return el("div", { className: "flt-sched-box" }, [
      el("div", { className: "flt-badge-row" }, buildSafetyBadges(el, f)),
      el("p", { className: "flt-leg-line", textContent: formatLegLine(f, "out") }),
      el("p", { className: "flt-leg-line", textContent: formatLegLine(f, "ret") }),
      ...transferLines,
      separate ? el("p", { className: "flt-ota-bag-line", textContent: `分開購買 ${f.booking_tickets.length} 張機票。如以不同機票轉機，可能要入境、領取及重新寄艙，前段延誤未必獲後段航空公司保障。` }) : null,
      el("p", { className: "flt-ota-bag-line", textContent: `四人票價來自 ${ota} 的抓取結果 · ${bagTxt}` }),
    ].filter(Boolean));
  }

  function updateSchoolSafeCount(byId, switchId, countId, hiddenTraps, isChecked) {
    const sw = byId(switchId), cnt = byId(countId);
    if (sw) sw.classList.toggle("is-checked", Boolean(isChecked));
    if (!cnt) return;
    cnt.textContent = isChecked ? (hiddenTraps > 0 ? `已過濾 ${hiddenTraps} 班跨夜(+1日)/長轉機` : "全部安全抵港") : (hiddenTraps > 0 ? `已顯示 ${hiddenTraps} 班跨夜/長轉機` : "未過濾跨夜班次");
  }

  function fmtHktFallback(iso) {
    if (!iso) return "未知";
    const ms = Date.parse(iso);
    if (Number.isNaN(ms)) return String(iso).slice(0, 16);
    const hkt = new Date(ms + 8 * 3600 * 1000).toISOString();
    return `${hkt.slice(0, 10)} ${hkt.slice(11, 16)} HKT`;
  }

  function renderFreshnessBadge(byId, data) {
    const badge = byId("freshness-badge");
    if (!badge || !data) return;
    const rm = data.refresh_meta || {};
    if (data.snapshot_mode === "awaiting_complete_refresh" || rm.snapshot_mode === "awaiting_complete_refresh") {
      badge.textContent = "等候完整報價更新";
      const brandTs = byId("brand-updated-at");
      if (brandTs) brandTs.textContent = "暫無新報價";
      return;
    }
    const fltUtc = rm.flights_scraped_at_utc || (data.flights && data.flights[0] && data.flights[0].scraped_at) || data.generated_at || "";
    const htlUtc = rm.hotels_scraped_at_utc || "";
    const latestUtc = htlUtc > fltUtc ? htlUtc : fltUtc;
    const latestHkt = (htlUtc > fltUtc ? rm.hotels_scraped_at_hkt : rm.flights_scraped_at_hkt) || fmtHktFallback(latestUtc);
    const sched = rm.schedule_desc_zh || SCHEDULE_TEXT_ZH;
    badge.textContent = `${sched} · 上次資料抓取：${latestHkt}`;
    const brandTs = byId("brand-updated-at");
    if (brandTs && latestHkt && latestHkt !== "未知") brandTs.textContent = latestHkt;
  }

  function initRefreshController(hooks) {
    renderFreshnessBadge(hooks.byId, hooks.getData());
  }

  window.FlightRefreshUI = {
    isTaiwanOvernight, isTaiwanCarrierFlight, matchesAirlineFilter, formatCarrierDisplay,
    isSchoolSafeFlight, matchesStopsFilter, matchPeriod,
    flightExpiry, isAvailableFlight, flightTotal, taiwanVisibility,
    buildVerifyButtons, buildFlightDetailBlock, updateSchoolSafeCount,
    renderFreshnessBadge, initRefreshController,
  };
})();
