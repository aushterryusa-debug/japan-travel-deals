const test = require("node:test");
const assert = require("node:assert/strict");

global.window = globalThis;
require("../dashboard/flight_refresh_ui.js");
require("../dashboard/app_enhancements.js");

const ui = window.FlightRefreshUI;
const enh = window.AppEnhancementsUI;
const now = Date.now();
const expiresAfter = 14 * 60 * 60 * 1000;
const hhmm = (t) => t.toISOString().slice(11, 16);
const ymd = (t) => t.toISOString().slice(0, 10);
function transfer(minutes, airport = "TPE") {
  const arrival = new Date("2026-12-23T09:30:00Z");
  const departure = new Date(arrival.getTime() + minutes * 60000);
  return { airport, minutes, arrival_date: ymd(arrival), arrival_time: hhmm(arrival), departure_date: ymd(departure), departure_time: hhmm(departure) };
}
function flight(minutes = [], at = now) {
  return {
    flight_integrity_version: 2, scraped_at: new Date(at).toISOString(), deal_id: "test-flight",
    taiwan_transfers: minutes.map((m) => transfer(m)),
    outbound_layover_airports: minutes.map(() => "TPE"), return_layover_airports: [],
    outbound_date: "2026-12-23", return_date: "2027-01-02", return_arrival_date: "2027-01-03",
    total_4pax_base_hkd: 14800, all_in_total_4pax_hkd: 16000, baggage_status: "estimated", baggage_cost_known: true,
  };
}

test("exact Christmas periods use actual Hong Kong departure and arrival", () => {
  assert.equal(ui.matchPeriod("2026-12-22", "2027-01-03", "XMAS_03", false, "xmas_23dec_03jan", "2027-01-03"), false);
  assert.equal(ui.matchPeriod("2026-12-23", "2027-01-02", "XMAS_03", false, "xmas_23dec_02jan", "2027-01-03"), true);
  assert.equal(ui.matchPeriod("2026-12-23", "2027-01-02", "XMAS_02", false, "xmas_23dec_02jan", "2027-01-03"), false);
});

test("every Taiwan transfer independently respects threshold and local timestamps", () => {
  assert.equal(ui.taiwanVisibility(flight([239, 1081])), "main");
  for (const minutes of [240, 1080]) assert.equal(ui.taiwanVisibility(flight([239, minutes])), "collapsed");
  assert.equal(ui.taiwanVisibility(flight([1200])), "main");
  assert.equal(ui.taiwanVisibility(flight([1201])), "excluded");
  assert.equal(ui.taiwanVisibility({ ...flight([239]), taiwan_transfers: [transfer(241)] }), "collapsed");
  const incomplete = flight([239]);
  incomplete.taiwan_transfers[0].departure_time = "99:00";
  assert.equal(ui.taiwanVisibility(incomplete), "excluded");
});

test("unknown baggage never qualifies for a finite family budget", () => {
  const f = { ...flight(), baggage_status: "unknown", baggage_cost_known: false };
  assert.equal(ui.flightTotal(f, false, now), 14800);
  assert.equal(enh.matchesFlightBudget(ui.flightTotal(f, true, now), "17000"), false);
  assert.equal(enh.matchesFlightBudget(ui.flightTotal(f, true, now), "ALL"), true);
});

test("expired or legacy rows never enter package, route, or planner lookup", () => {
  const stale = { ...flight([], now - expiresAfter - 60000), deal_id: "stale" };
  const legacy = { ...flight(), flight_integrity_version: 1, deal_id: "legacy" };
  const fresh = { ...flight(), scraped_at: new Date(now - 1000).toISOString() };
  const raw = {
    flights: [stale, legacy, fresh], hotels: [], packages: [{ flight_id: stale.deal_id }, { flight_id: fresh.deal_id }],
    multi_onsen_routes: [{ flight_id: legacy.deal_id }, { flight_id: fresh.deal_id }],
  };
  const state = { lastFlights: [fresh] };
  enh.indexDealsPayload(raw, state);
  assert.deepEqual(Object.keys(state.flightMap), [fresh.deal_id]);
  assert.equal(state.data.packages.length, 1);
  assert.equal(state.data.multi_onsen_routes.length, 1);
  assert.equal(enh.discardUnavailableFlights(state, now + expiresAfter + 1), true);
  assert.deepEqual(Object.keys(state.flightMap), []);
  assert.deepEqual([state.data.flights.length, state.data.packages.length, state.data.multi_onsen_routes.length, state.lastFlights.length], [0, 0, 0, 0]);
});

test("each separately purchased ticket receives a dated fallback or recorded booking action", () => {
  const row = flight();
  row.booking_type = "separate_tickets";
  row.booking_tickets = [
    { origin: "HKG", destination: "OKA", departure_date: "2026-12-23", flight_numbers: "UO824" },
    { origin: "OKA", destination: "TPE", departure_date: "2027-01-02", flight_numbers: "MM921", url: "https://www.flypeach.com/hk" },
    { origin: "TPE", destination: "HKG", departure_date: "2027-01-03", flight_numbers: "JX233", url: "https://example.com/book/flight", url_kind: "booking" },
  ];
  const nodes = ui.buildVerifyButtons((tag, attrs) => ({ tag, ...attrs }), row, true);
  assert.equal(nodes.length, 3);
  assert.match(nodes[1].textContent, /按日期搜尋.*2027-01-02.*MM921/);
  assert.match(new URL(nodes[1].href).searchParams.get("q"), /OKA 去 TPE 2027-01-02.*MM921/);
  assert.match(nodes[2].textContent, /查看訂票.*JX233/);
  assert.equal(nodes[2].href, "https://example.com/book/flight");
});

test("same-day Taiwan stopovers keep their arrival-based school eligibility", () => {
  const f = { ...flight([480]), school_safe_arrival: true, school_safe_jan3: true, max_layover_mins: 480, long_layover_trap: false };
  assert.equal(ui.isSchoolSafeFlight(f), true);
  assert.equal(ui.isTaiwanOvernight(f), false);
  assert.equal(ui.isSchoolSafeFlight({ ...f, return_arrival_date: "2027-01-04" }), false);
});

test("one through-ticket search covers both directions and an open-jaw return", () => {
  const row = {
    ...flight(), booking_type: "through_ticket",
    booking_tickets: [
      { origin: "HKG", destination: "NRT", departure_date: "2026-12-23", flight_numbers: "CX500" },
      { origin: "NGO", destination: "HKG", departure_date: "2027-01-03", flight_numbers: "CX531" },
    ],
  };
  const nodes = ui.buildVerifyButtons((_tag, attrs) => attrs, row, false);
  assert.equal(nodes.length, 1);
  assert.match(nodes[0].textContent, /2026-12-23 \/ 2027-01-03.*CX500 \/ CX531/);
  assert.match(new URL(nodes[0].href).searchParams.get("q"), /HKG 去 NRT 2026-12-23 NGO 去 HKG 2027-01-03/);
});
