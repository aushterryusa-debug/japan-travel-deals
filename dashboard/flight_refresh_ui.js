/* Flight timetable/codeshare/Taiwan-airline transparency helpers, official airline CTAs, and 4x-daily schedule badge. */
(function () {
  "use strict";

  const SCHEDULE_TEXT_ZH = "每日 06:00 / 10:00 / 14:00 / 19:00 自動更新";
  const PERIOD_RANGES = { DEC_OFF: ["2026-12-01", "2026-12-19"], JAN_DIP: ["2027-01-06", "2027-01-26"], FEB_CNY: ["2027-01-27", "2027-02-11"], FEB_POST: ["2027-02-12", "2027-02-28"] };
  const XMAS_EXACT = {
    XMAS_03: ["xmas_23dec_03jan", "2026-12-23", "2027-01-03"], XMAS_02: ["xmas_23dec_02jan", "2026-12-23", "2027-01-02"],
    XMAS_22_02: ["xmas_22dec_02jan", "2026-12-22", "2027-01-02"], XMAS_20_30: ["xmas_20dec_30dec", "2026-12-20", "2026-12-30"],
    XMAS_24_03: ["xmas_24dec_03jan", "2026-12-24", "2027-01-03"],
  };
  const HUB_QUERY_ZH = { HND: "東京羽田", NRT: "東京成田", NGO: "名古屋", KIX: "大阪", KMQ: "小松", TOY: "富山", FUK: "福岡", OKA: "沖繩", CTS: "札幌", TAK: "高松", SDJ: "仙台" };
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
    return Boolean(f && (f.transit_category === "taiwan_overnight" || f.taiwan_sleepover === true));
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
    if (isTaiwanOvernight(f)) return isXmasTrip(f) ? f.school_safe_jan3 === false : f.school_safe_arrival === false;
    if (f.return_next_day_arrival) return true;
    const ret = String(f.return_date || ""), arr = String(f.return_arrival_date || (f.return_leg && f.return_leg.arr_date) || ret);
    return Boolean(arr && ret && arr > ret);
  }

  function hasLayoverTrap(f) {
    if (!f || isTaiwanOvernight(f)) return false;
    return Boolean(f.long_layover_trap || Number(f.max_layover_mins || 0) > 360);
  }

  function isSchoolSafeFlight(f) {
    if (!f) return false;
    if (isXmasTrip(f) && f.school_safe_jan3 === false) return false;
    if (isTaiwanOvernight(f)) {
      const arr = String(f.return_arrival_date || (f.return_leg && f.return_leg.arr_date) || f.return_date || "");
      return f.school_safe_arrival !== false && (!isXmasTrip(f) || !arr || arr <= "2027-01-03");
    }
    if (typeof f.school_safe_arrival === "boolean" && !f.school_safe_arrival) return false;
    return !hasNextDayReturn(f) && !hasLayoverTrap(f);
  }

  function matchesStopsFilter(f, mode) {
    if (!mode || mode === "ALL") return true;
    const twSleep = isTaiwanOvernight(f);
    const nonstop = Number(f.outbound_stops || 0) === 0 && Number(f.return_stops || 0) === 0 && !twSleep;
    if (mode === "DIRECT") return f.transit_category === "direct" || nonstop;
    if (mode === "TAIWAN_SLEEP") return twSleep;
    if (mode === "TAIWAN_PLAY") return twSleep && Number(f.max_layover_mins || 0) >= 720;
    if (mode === "TRANSIT_FAST") return !twSleep && !nonstop && (f.transit_category === "short_transit" || Number(f.max_layover_mins || 0) <= 360);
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
      if (period === "XMAS_ALL") return String(periodTag || "").startsWith("xmas_") || (start >= "2026-12-20" && start <= "2026-12-26" && end <= "2027-01-05");
      const spec = XMAS_EXACT[period];
      if (!spec) return true;
      const arr = String(retArr || end || "");
      return periodTag === spec[0] || (start === spec[1] && (end === spec[2] || arr === spec[2]));
    }
    if (period === "DEC_OFF" && String(periodTag || "").startsWith("xmas_")) return false;
    const rng = PERIOD_RANGES[period];
    return rng ? (start >= rng[0] && start <= rng[1]) : true;
  }

  function googleFlightsUrl(f) {
    const direct = String((f && f.google_flights_url) || "").trim();
    if (/^https?:\/\//.test(direct) && !/Flights(%20|\+)from/i.test(direct) && !/\/travel\/flights\/search\?tfs=/i.test(direct)) return direct;
    const outD = (f && f.outbound_dest) || "TYO", retO = (f && f.return_origin) || outD, destZh = HUB_QUERY_ZH[outD] || outD;
    const d1 = (f && f.outbound_date) || "2026-12-23", d2 = (f && f.return_date) || "2027-01-03";
    const q = outD === retO ? `香港 去 ${destZh} ${d1} 至 ${d2} 2位成人 2位兒童` : `香港 去 ${destZh} ${d1} 單程 2位成人 2位兒童`;
    return `https://www.google.com/travel/flights?hl=zh-HK&curr=HKD&q=${encodeURIComponent(q)}`;
  }

  function resolveAirlineBrand(carrier, explicitUrl, fallbackHref) {
    const uLow = String(explicitUrl || "").toLowerCase();
    if (uLow) {
      for (const [, shortLabel, , fallbackUrl] of AIRLINE_META) {
        const host = fallbackUrl.split("/")[2].replace(/^www\./, "");
        if (host && uLow.includes(host)) return { label: shortLabel, href: explicitUrl };
      }
    }
    const raw = String(carrier || "").trim(), low = raw.toLowerCase();
    for (const [kw, shortLabel, , fallbackUrl] of AIRLINE_META) {
      if (low.includes(kw)) return { label: shortLabel, href: explicitUrl || fallbackUrl };
    }
    return { label: raw || "航空", href: explicitUrl || fallbackHref };
  }

  function buildVerifyButtons(el, f, primary) {
    const cls1 = primary ? "btn-primary" : "btn-ota";
    const mk = (href, txt, cls) => el("a", { href: href || "#", target: "_blank", rel: "noopener noreferrer", className: cls, textContent: txt });
    const gfHref = googleFlightsUrl(f);
    const btns = [], usedKeys = new Set();
    const outParts = String(f.outbound_airline || "").split(/\s*\+\s*/).filter(Boolean);
    const outGw = (Array.isArray(f.outbound_layover_airports) && f.outbound_layover_airports[0]) || "";
    outParts.forEach((part, idx) => {
      const pInfo = resolveAirlineBrand(part, outParts.length === 1 ? String(f.official_airline_url || "").trim() : "", idx === 0 ? gfHref : "");
      if (!pInfo.href) return;
      const legSeg = outParts.length >= 2 && outGw ? (idx === 0 ? ` HKG→${outGw}` : ` ${outGw}→${f.outbound_dest}`) : (outParts.length === 1 && String(f.return_airline || "") !== String(f.outbound_airline || "") ? ` 去程(HKG→${f.outbound_dest})` : "");
      const lbl = legSeg ? `去 ${pInfo.label} 訂${legSeg}` : `去 ${pInfo.label} 官網直訂`;
      const k = `${pInfo.href}|${lbl}`;
      if (!usedKeys.has(k)) { usedKeys.add(k); btns.push(mk(pInfo.href, lbl, btns.length === 0 ? cls1 : "btn-secondary")); }
    });
    const retParts = String(f.return_airline || "").split(/\s*\+\s*/).filter(Boolean);
    const retGw = (Array.isArray(f.return_layover_airports) && f.return_layover_airports[0]) || "";
    const sameRound = retParts.length === 1 && outParts.length === 1 && retParts[0] === outParts[0] && f.outbound_dest === f.return_origin;
    if (!sameRound) {
      retParts.forEach((part, idx) => {
        const pInfo = resolveAirlineBrand(part, retParts.length === 1 ? String(f.return_official_airline_url || "").trim() : "", "");
        if (!pInfo.href) return;
        const legSeg = retParts.length >= 2 && retGw ? (idx === 0 ? ` ${f.return_origin}→${retGw}` : ` ${retGw}→HKG`) : ` 回程(${f.return_origin}→HKG)`;
        const lbl = `去 ${pInfo.label} 訂${legSeg}`;
        const k = `${pInfo.href}|${lbl}`;
        if (!usedKeys.has(k)) { usedKeys.add(k); btns.push(mk(pInfo.href, lbl, "btn-secondary")); }
      });
    }
    const retBk = String(f.return_booking_url || "").trim();
    const out1 = String(f.outbound_booking_url || "").trim();
    const outBk = String(f.booking_url || out1 || "").trim();
    const out2 = String(f.outbound_second_url || "").trim() || (/^https?:\/\//.test(out1) && out1 !== gfHref && gfHref.includes("google.com/travel/flights") ? gfHref : "");
    const goHref = (/^https?:\/\//.test(out1) && out1.includes("google.com/travel/flights") && out1 !== gfHref) ? out1 : gfHref;
    const ret2 = String(f.return_second_url || "").trim();
    const hasSplitRet = /^https?:\/\//.test(retBk) && retBk !== goHref && retBk !== outBk;
    const hasOut2 = /^https?:\/\//.test(out2) && out2 !== goHref && out2 !== retBk;
    const hasRet2 = /^https?:\/\//.test(ret2) && ret2 !== goHref && ret2 !== retBk && ret2 !== out2;
    btns.push(mk(goHref, hasOut2 ? "Google Flights 查去程第1段" : (hasSplitRet ? "Google Flights 查去程" : "Google Flights 核實"), "btn-secondary"));
    if (hasOut2) btns.push(mk(out2, "Google Flights 查去程第2段", "btn-secondary"));
    if (hasSplitRet) btns.push(mk(retBk, retBk.includes("google.com/travel/flights") ? (hasRet2 ? "Google Flights 查回程第1段" : "Google Flights 查回程") : "Kayak 查回程", "btn-secondary"));
    if (hasRet2) btns.push(mk(ret2, "Google Flights 查回程第2段", "btn-secondary"));
    if (/^https?:\/\//.test(outBk) && !outBk.includes("google.com/travel/flights") && outBk !== goHref) btns.push(mk(outBk, "Kayak 一線比價", "btn-secondary"));
    return btns;
  }

  function extractOtaProvider(f) {
    const direct = String((f && f.ota_provider) || "").trim();
    if (direct) return direct;
    const m = /via\s+([^)]+)\)/i.exec(String((f && f.source_name) || ""));
    return m ? m[1].trim() : "Google Flights / Kayak 實時報價";
  }

  function extractBaggageTruth(f, includeBag, moneyFn) {
    const rawNote = String((f && f.baggage_note_zh) || "").trim();
    if (f && f.baggage_included) return rawNote || "已包每人1件23kg寄艙";
    if (!includeBag) return "0件寄艙基本票價 · 未加計寄艙行李費";
    if (rawNote) return rawNote;
    const addon = moneyFn ? moneyFn(f.est_family_baggage_addon_hkd) : `HK$${Math.round(Number((f && f.est_family_baggage_addon_hkd) || 0))}`;
    return `0件寄艙票價 · 已加計家庭2件20kg估算 +${addon}`;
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
    const off = Number(leg.arr_day_offset !== undefined ? leg.arr_day_offset : (isOut ? f.outbound_arr_day_offset : f.return_arr_day_offset) || 0);
    const stops = Number(leg.stops !== undefined ? leg.stops : (isOut ? f.outbound_stops : f.return_stops) || 0);
    const dur = String(leg.duration || (isOut ? f.outbound_duration : f.return_duration) || "").trim();
    const layZh = String(leg.layover_zh || (isOut ? f.outbound_layover_zh : f.return_layover_zh) || (stops === 0 ? "直航" : `轉機${stops}站`)).trim();
    const isCs = Boolean(leg.is_codeshare !== undefined ? leg.is_codeshare : (isOut ? f.outbound_is_codeshare : f.return_is_codeshare));
    const opAir = String(leg.operating_airline || (isOut ? f.outbound_operating_airline : f.return_operating_airline) || "").trim();
    const mktAir = formatCarrierDisplay(leg.airline_display || (isOut ? f.outbound_airline : f.return_airline) || leg.marketing_airline || "");

    const cs = isCs ? formatCodeshareDetail(rawFnum, opAir, mktAir) : { code: rawFnum, note: "" };
    const codePart = cs.code || mktAir || "航班";
    const timePart = depT && arrT ? `${depT}→${arrT}${off > 0 ? `+${off}` : ""}` : (dur ? `航程 ${dur}` : "");
    const bracketParts = cs.note ? [cs.note, layZh] : [layZh, cs.code && mktAir ? mktAir : ""].filter(Boolean);
    return `${prefix} ${dt} · ${codePart}${timePart ? ` · ${timePart}` : ""} (${bracketParts.join(" · ")})`;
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
    const twSleep = isTaiwanOvernight(f), nextDay = hasNextDayReturn(f), layTrap = hasLayoverTrap(f);

    const retOv = Boolean(twSleep && arrDate && retDate && arrDate > retDate);
    const layHrs = Number(f.max_layover_mins || 0) >= 720 ? ` ${fmtMins(f.max_layover_mins)}·順玩台灣` : (Number(f.max_layover_mins || 0) > 360 ? ` ${fmtMins(f.max_layover_mins)}` : "");
    if (isTaiwanCarrierFlight(f)) badges.push(el("span", { className: "tag flt-badge-tw-carrier", textContent: "🇹🇼 台灣航空" }));
    if (twSleep) badges.push(el("span", { className: "tag flt-badge-tw-sleep", textContent: retOv ? `🌙 回程台灣過夜${layHrs} (${arrMd}抵港)` : `🌙 台灣過夜${layHrs} (入境瞓1晚)` }));
    if (f.is_codeshare || f.outbound_is_codeshare || f.return_is_codeshare) {
      badges.push(el("span", { className: "tag flt-badge-codeshare", textContent: `⚠️ 聯營航班 (${pickCodeshareOperator(f)} 執飛)` }));
    }
    if (nextDay) badges.push(el("span", { className: "tag flt-badge-danger", textContent: `⚠️ ${arrMd}${arrTime ? ` ${arrTime}` : ""} (+1日) 抵港 · 跨夜到港注意返學` }));
    if (layTrap) {
      const lzh = f.layover_zh || f.return_layover_zh || f.outbound_layover_zh || "長轉機";
      badges.push(el("span", { className: "tag flt-badge-danger", textContent: `🚨 長轉機等候 ${fmtMins(f.max_layover_mins)} (${lzh})` }));
    }
    if (!nextDay && !layTrap) {
      const txt = isXmasTrip(f) ? `✅ ${arrMd}${arrTime ? ` ${arrTime}` : ""} 抵港 (趕及返學)` : `✅ 回程抵港 ${arrMd}${arrTime ? ` ${arrTime}` : ""}`;
      badges.push(el("span", { className: "tag flt-badge-safe", textContent: txt }));
    }
    return badges;
  }

  function buildFlightDetailBlock(el, f, opts) {
    const o = opts || {}, ota = extractOtaProvider(f), bagTxt = extractBaggageTruth(f, o.includeBag !== false, o.money);
    const vTag = f && f.price_verified ? " · ✓ 4人實時價已核實" : "";
    return el("div", { className: "flt-sched-box" }, [
      el("div", { className: "flt-badge-row" }, buildSafetyBadges(el, f)),
      el("p", { className: "flt-leg-line", textContent: formatLegLine(f, "out") }),
      el("p", { className: "flt-leg-line", textContent: formatLegLine(f, "ret") }),
      el("p", { className: "flt-ota-bag-line", textContent: `報價來源：${ota}${vTag} · 行李：${bagTxt}` }),
    ]);
  }

  function updateSchoolSafeCount(byId, switchId, countId, hiddenTraps, isChecked) {
    const sw = byId(switchId), cnt = byId(countId);
    if (sw) sw.classList.toggle("is-checked", Boolean(isChecked));
    if (!cnt) return;
    cnt.textContent = isChecked ? (hiddenTraps > 0 ? `已過濾 ${hiddenTraps} 班跨夜(+1日)/長轉機` : "全部安全抵港") : (hiddenTraps > 0 ? `已顯示 ${hiddenTraps} 班跨夜/長轉機` : "未過濾跨夜班次");
  }

  function formatOptionLabel(f, moneyFn, fltTotalFn) {
    const route = f.outbound_dest === f.return_origin ? `HKG⇄${f.outbound_dest}` : `HKG→${f.outbound_dest}/${f.return_origin}→HKG`;
    const fn = [f.outbound_flight_numbers, f.return_flight_numbers].filter(Boolean).join("/") || formatCarrierDisplay(f.outbound_airline);
    const safety = isTaiwanOvernight(f) ? "🌙台灣瞓1晚" : (isSchoolSafeFlight(f) ? "✅安全抵港" : "⚠️跨夜/長轉機");
    return `${f.outbound_date}→${f.return_date} · ${route} · ${fn} · ${safety} · ${moneyFn(fltTotalFn(f))}`;
  }

  function pickTopPuzzleFlights(flights, fltTotalFn, currentId) {
    const u17 = flights.filter((f) => fltTotalFn(f) <= 17000);
    const pool = u17.length ? u17 : flights;
    const xmasSafe = pool.filter((f) => isXmasTrip(f) && isSchoolSafeFlight(f)).sort((a, b) => fltTotalFn(a) - fltTotalFn(b));
    const otherSafe = pool.filter((f) => !isXmasTrip(f) && isSchoolSafeFlight(f)).sort((a, b) => fltTotalFn(a) - fltTotalFn(b));
    const traps = pool.filter((f) => !isSchoolSafeFlight(f)).sort((a, b) => fltTotalFn(a) - fltTotalFn(b));
    const out = [], seen = new Set();
    const push = (f) => { if (f && !seen.has(f.deal_id) && out.length < 30) { seen.add(f.deal_id); out.push(f); } };
    if (currentId) push(flights.find((x) => x.deal_id === currentId));
    xmasSafe.slice(0, 18).forEach(push);
    otherSafe.slice(0, 8).forEach(push);
    traps.slice(0, 4).forEach(push);
    return out;
  }

  function buildPuzzleFlightBox(ctx, meta, hooks) {
    const el = ctx.el, flights = (ctx.state.data && ctx.state.data.flights) || [], curF = meta.flight;
    const optsList = pickTopPuzzleFlights(flights, ctx.fltTotal, curF ? curF.deal_id : "");
    const sel = el("select", { id: "pz-flight-select", className: "pz-input" }, [
      el("option", { value: "", textContent: "-- 自訂出發日期 (不綁定特定航班) --" }),
      ...optsList.map((f) => el("option", { value: f.deal_id, selected: curF && curF.deal_id === f.deal_id ? "selected" : null, textContent: formatOptionLabel(f, ctx.money, ctx.fltTotal) })),
    ]);
    sel.addEventListener("change", () => hooks.onPickFlight(sel.value || null));
    const pickerField = el("div", { className: "field" }, [
      el("label", { for: "pz-flight-select", textContent: "✈️ 快速選擇實時航班（含台灣四大航空・北陸 KMQ/TOY・🌙台灣過夜・官網直訂）" }),
      sel,
    ]);

    if (curF) {
      return el("div", { className: "pz-flight-picker-box" }, [
        pickerField,
        el("div", { className: "pz-flight-preview" }, [
          el("div", { className: "puzzle-plan-bar" }, [
            el("strong", { textContent: `✈️ 已選機票：${curF.outbound_dest} 入 · ${curF.return_origin} 走 (${curF.outbound_date} 至 ${curF.return_date} · ${curF.nights}晚 · 4人 ${ctx.money(meta.flightTotalHkd)})` }),
            el("div", { className: "puzzle-toolbar-actions" }, [
              hooks.mkBtn("btn-secondary", "去平機票分頁篩選", hooks.onGoFlights),
              hooks.mkBtn("btn-secondary pz-btn-danger", "移除機票", () => hooks.onPickFlight(null)),
            ]),
          ]),
          buildFlightDetailBlock(el, curF, { includeBag: ctx.state.includeBag, money: ctx.money }),
          el("div", { className: "card-actions" }, buildVerifyButtons(el, curF, true)),
        ]),
      ]);
    }

    const rec = optsList[0] || null;
    const recBox = rec ? el("div", { className: "pz-flight-preview" }, [
      el("div", { className: "puzzle-plan-bar" }, [
        el("strong", { textContent: `💡 推薦聖誕安全返學航班參考：${rec.outbound_dest} 入 · ${rec.return_origin} 走 (${rec.outbound_date} 至 ${rec.return_date} · 4人 ${ctx.money(ctx.fltTotal(rec))})` }),
        hooks.mkBtn("btn-primary", "套用此航班至拼圖", () => hooks.onPickFlight(rec.deal_id)),
      ]),
      buildFlightDetailBlock(el, rec, { includeBag: ctx.state.includeBag, money: ctx.money }),
      el("div", { className: "card-actions" }, buildVerifyButtons(el, rec, false)),
    ]) : null;
    return el("div", { className: "pz-flight-picker-box" }, [pickerField, hooks.buildCustomDates(), recBox].filter(Boolean));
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
    const fltUtc = rm.flights_scraped_at_utc || (data.flights && data.flights[0] && data.flights[0].scraped_at) || data.generated_at || "";
    const htlUtc = rm.hotels_scraped_at_utc || "";
    const latestUtc = htlUtc > fltUtc ? htlUtc : fltUtc;
    const latestHkt = (htlUtc > fltUtc ? rm.hotels_scraped_at_hkt : rm.flights_scraped_at_hkt) || fmtHktFallback(latestUtc);
    const sched = rm.schedule_desc_zh || SCHEDULE_TEXT_ZH;
    badge.textContent = `🕒 ${sched} · 最近更新：${latestHkt}`;
    const brandTs = byId("brand-updated-at");
    if (brandTs && latestHkt && latestHkt !== "未知") brandTs.textContent = latestHkt;
  }

  function initRefreshController(hooks) {
    renderFreshnessBadge(hooks.byId, hooks.getData());
  }

  window.FlightRefreshUI = {
    isTaiwanOvernight, isTaiwanCarrierFlight, matchesAirlineFilter, formatCarrierDisplay,
    isSchoolSafeFlight, matchesStopsFilter, matchPeriod, googleFlightsUrl,
    buildVerifyButtons, buildFlightDetailBlock, updateSchoolSafeCount,
    buildPuzzleFlightBox, renderFreshnessBadge, initRefreshController,
  };
})();
