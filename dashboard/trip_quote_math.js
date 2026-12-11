(function (root) {
  "use strict";

  const DAY_MS = 86400000;
  const QUOTE_TTL_MS = 14 * 3600000;

  function dayNumber(iso) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(iso || "")) return NaN;
    const ms = Date.parse(`${iso}T00:00:00Z`);
    return Number.isFinite(ms) && new Date(ms).toISOString().slice(0, 10) === iso ? ms / DAY_MS : NaN;
  }

  const isoDay = (n) => new Date(n * DAY_MS).toISOString().slice(0, 10);
  const nightCount = (start, end) => dayNumber(end) - dayNumber(start);
  const isStay = (start, end) => nightCount(start, end) > 0;
  const addDays = (start, days) => isoDay(dayNumber(start) + days);
  const positive = (value) => Number(value) > 0 && Number.isFinite(Number(value));

  function japanDates(flight) {
    const first = flight.outbound_leg || {}, last = flight.return_leg || {};
    const start = flight.outbound_arrival_date || first.arr_date || "";
    const end = last.dep_date || flight.return_date || "";
    return { start, end, valid: nightCount(start, end) >= 0 };
  }

  function hotelExpiry(quote) {
    if (!quote || quote.expired === true) return NaN;
    const utc = (stamp) => /(?:Z|[+-]\d{2}:\d{2})$/i.test(stamp || "") ? Date.parse(stamp) : NaN;
    return Math.min(utc(quote.scraped_at) + QUOTE_TTL_MS, quote.expires_at ? utc(quote.expires_at) : Infinity);
  }

  function quoteFresh(quote, now = Date.now()) {
    return now >= Date.parse(quote && quote.scraped_at || "") && now < hotelExpiry(quote);
  }

  function hotelTotal(quote, now = Date.now()) {
    if (!quote || !isStay(quote.checkin, quote.checkout) || !quoteFresh(quote, now)) return NaN;
    if (quote.checkin < isoDay(Math.floor((now + 9 * 3600000) / DAY_MS))) return NaN;
    if (quote.hotel_price_basis !== "stay_total" || !positive(quote.hotel_quote_total_hkd)) return NaN;
    return /^https?:\/\//i.test(quote.booking_url || "") ? Number(quote.hotel_quote_total_hkd) : NaN;
  }

  function exactStayPrice(stop, quote, now = Date.now()) {
    if (!isStay(stop.ci, stop.co)) return { amount: NaN, type: "unknown" };
    if (positive(stop.customTotalHkd)) return { amount: Number(stop.customTotalHkd), type: "manual" };
    if (!quote || stop.ci !== quote.checkin || stop.co !== quote.checkout) return { amount: NaN, type: "unknown" };
    const amount = hotelTotal(quote, now);
    return { amount, type: Number.isFinite(amount) ? "dated_quote" : "unknown" };
  }

  function findHotelQuote(stop, index) {
    if (!stop.hotelId || !stop.quoteSource || (!stop.propertyId && !stop.manualName)) return null;
    const match = (q) => q && (stop.propertyId ? q.canonical_id === stop.propertyId : q.hotel_name === stop.manualName)
      && q.primary_source === stop.quoteSource && (q.room_type || "") === stop.quoteRoom
      && q.checkin === stop.ci && q.checkout === stop.co;
    const byId = index[stop.quoteDealId || stop.hotelId];
    return match(byId) ? byId : Object.values(index).find(match) || null;
  }

  function stayCoverage(start, end, stops) {
    const lo = dayNumber(start), hi = dayNumber(end);
    if (!(hi >= lo)) return { known: false, dates: [], covered: 0, missing: [], overlaps: [], outside: 0 };
    const dates = Array.from({ length: hi - lo }, (_, i) => ({ date: isoDay(lo + i), count: 0 }));
    let outside = 0;
    for (const stop of stops) {
      const from = dayNumber(stop.ci), to = dayNumber(stop.co);
      if (stop.eligible === false || !(to > from)) continue;
      const a = Math.max(from, lo), b = Math.min(to, hi);
      outside += to - from - Math.max(0, b - a);
      for (let d = a; d < b; d += 1) dates[d - lo].count += 1;
    }
    return { known: true, dates, covered: dates.filter((d) => d.count > 0).length,
      missing: dates.filter((d) => !d.count).map((d) => d.date),
      overlaps: dates.filter((d) => d.count > 1).map((d) => d.date), outside };
  }

  function tripSubtotal(flightTotal, stops) {
    const amounts = [flightTotal, ...stops.filter((s) => s.eligible !== false).map((s) => s.amount)].filter(positive);
    return amounts.length ? Math.round(amounts.reduce((sum, x) => sum + Number(x), 0) * 100) / 100 : NaN;
  }

  const api = { addDays, dayNumber, nightCount, japanDates, quoteFresh, hotelExpiry, hotelTotal, exactStayPrice, findHotelQuote, stayCoverage, tripSubtotal };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.TripQuoteMath = api;
})(globalThis);
