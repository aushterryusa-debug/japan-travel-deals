const test = require("node:test");
const assert = require("node:assert/strict");
const math = require("../dashboard/trip_quote_math.js");

const now = Date.parse("2026-12-10T12:00:00Z");
const hotel = {
  deal_id: "H-17", canonical_id: "HOTEL-A", hotel_name: "Fixture Hotel", primary_source: "Fixture OTA", room_type: "Family room",
  checkin: "2026-12-23", checkout: "2026-12-27", scraped_at: "2026-12-10T11:00:00Z",
  booking_url: "https://example.invalid/hotel", hotel_price_basis: "stay_total", hotel_quote_total_hkd: 4500,
  post_coupon_total_hkd: 4500, per_night_hkd: 1125,
};

test("Japan nights use when the traveler actually enters and leaves Japan", () => {
  const flight = { outbound_date: "2026-12-23", outbound_arrival_date: "2026-12-24",
    return_date: "2027-01-03", return_arrival_date: "2027-01-03", return_leg: { dep_date: "2027-01-02" } };
  assert.deepEqual(math.japanDates(flight), { start: "2026-12-24", end: "2027-01-02", valid: true });
  assert.equal(math.japanDates({ outbound_date: "2026-12-23", return_date: "2027-01-03" }).valid, false);
  assert.equal(math.japanDates({ ...flight, outbound_arrival_date: "2026-02-30" }).valid, false);
});

test("dated booking quote is never prorated or reused for different dates", () => {
  assert.deepEqual(math.exactStayPrice({ ci: hotel.checkin, co: hotel.checkout }, hotel, now), { amount: 4500, type: "dated_quote" });
  assert.equal(math.exactStayPrice({ ci: hotel.checkin, co: "2026-12-25" }, hotel, now).type, "unknown");
  assert.deepEqual(math.exactStayPrice({ ci: hotel.checkin, co: "2026-12-25", customTotalHkd: 2000 }, hotel, now), { amount: 2000, type: "manual" });
  assert.equal(math.exactStayPrice({ ci: "2026-02-30", co: hotel.checkout, customTotalHkd: 2000 }, hotel, now).type, "unknown");
});

test("unknown, expired and offset-free timestamps never return a current price", () => {
  const exact14 = new Date(now - 14 * 3600 * 1000).toISOString();
  for (const q of [
    { ...hotel, scraped_at: "" }, { ...hotel, scraped_at: exact14 },
    { ...hotel, scraped_at: "2026-12-10T11:00:00" },
    { ...hotel, scraped_at: "2026-12-10T13:00:00Z" }, { ...hotel, expired: true },
    { ...hotel, expires_at: "2026-12-10T10:00:00Z" }, { ...hotel, booking_url: "" },
    { ...hotel, checkin: "2026-12-09" }, { ...hotel, hotel_quote_total_hkd: null },
    { ...hotel, hotel_price_basis: "nightly_only" }, { ...hotel, hotel_price_basis: undefined },
  ]) assert.ok(Number.isNaN(math.hotelTotal(q, now)), JSON.stringify(q));
});

test("coverage excludes pre-arrival and post-departure nights and counts overlaps once", () => {
  const stops = [
    { ci: "2026-12-23", co: "2026-12-27", amount: 4500 },
    { ci: "2026-12-26", co: "2026-12-28", amount: 2000 },
    { ci: "2026-12-30", co: "2027-01-02", amount: NaN },
    { ci: "2026-12-28", co: "2026-12-30", eligible: false, amount: 1800 },
  ];
  const cov = math.stayCoverage("2026-12-24", "2026-12-31", stops);
  assert.equal(cov.covered, 5);
  assert.deepEqual(cov.missing, ["2026-12-28", "2026-12-29"]);
  assert.deepEqual(cov.overlaps, ["2026-12-26"]);
  assert.equal(cov.outside, 3);
  assert.equal(math.tripSubtotal(15000, stops), 21500);
  assert.equal(math.tripSubtotal(NaN, stops), 6500);
  assert.ok(Number.isNaN(math.tripSubtotal(NaN, [])));
});

test("a sequence ID reused by a different hotel cannot reprice a saved stay", () => {
  const saved = { hotelId: hotel.deal_id, quoteDealId: hotel.deal_id, propertyId: hotel.canonical_id,
    quoteSource: hotel.primary_source, quoteRoom: hotel.room_type, ci: hotel.checkin, co: hotel.checkout };
  const reordered = { ...hotel, deal_id: "H-99" };
  const unrelated = { ...hotel, canonical_id: "HOTEL-B", post_coupon_total_hkd: 2300 };
  assert.equal(math.findHotelQuote(saved, { [hotel.deal_id]: unrelated }), null);
  assert.equal(math.findHotelQuote(saved, { [hotel.deal_id]: unrelated, [reordered.deal_id]: reordered }), reordered);
  assert.equal(math.findHotelQuote({ ...saved, co: "2026-12-29" }, { [hotel.deal_id]: hotel }), null);
});
