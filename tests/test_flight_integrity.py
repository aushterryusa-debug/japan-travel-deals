import asyncio
import base64
import unittest
from unittest.mock import AsyncMock, patch

from io import BytesIO


with patch("urllib.request.urlopen", return_value=BytesIO(b'{"rates":{"HKD":0.048736}}')):
    from scrapers import flight_meta as fm, google_flights_scraper as gf, taiwan_split_flights as tw


def segment(o, d, dep, arr, carrier="UO", number="113"):
    return fm.inspect_segment_fields(dict(mkt=carrier, flt=number, origin=o, dest=d,
        dep_date=dep[0], dep_time=dep[1], arr_date=arr[0], arr_time=arr[1]))


def one_way(o, d, dep, arr, carrier, price):
    seg = segment(o, d, dep, arr, carrier)
    leg = fm.finalize_leg(fm.assemble_timed_leg([seg], dep[0]), False, 0, carrier, "unknown")
    return gf._to_ow_entry(leg, price, dep[0])


class FlightIntegrity(unittest.TestCase):
    def test_baggage_precedence_and_unknown(self):
        fare = {"feeCategories": {"CHECKED_BAG": "FEE"}}
        booking = {"detailedFareAttributes": [{"legIndices": [0],
            "fareAmenities": [{"type": "CHECKED_BAG", "restriction": "INCLUDED", "includedCheckedBagCount": 2,
                              "includedCheckedBagWeight": 20, "includedCheckedBagWeightUnit": "kg"}]}]}
        lcc = {"origin": "HKG", "dest": "NRT", "stops": 0, "operating_airline": "HK Express", "is_lcc_operated": True}
        self.assertEqual(fm.quote_leg_baggage(lcc, fm.extract_leg_bag_status(fare, booking, 0)), (True, 0, "included"))
        self.assertEqual(fm.extract_leg_bag_status({"feeCategories": {"CHECKED_BAG": "INCLUDED"}}, {}, 0), "UNKNOWN")
        self.assertEqual(fm.quote_leg_baggage(lcc, fm.extract_leg_bag_status(fare, booking, 1)), (False, 620, "estimated"))
        self.assertEqual(fm.quote_leg_baggage({**lcc, "dest": "TPE"}, "UNKNOWN"), (False, 620, "estimated"))
        self.assertEqual(fm.quote_leg_baggage({**lcc, "operating_airline": "Cathay Pacific", "is_lcc_operated": False}, "UNKNOWN"),
                         (False, 0, "unknown"))

    def test_published_baggage_purchase_channel_route_scope(self):
        def leg(o, d, carrier):
            return {"origin": o, "dest": d, "operating_airline": carrier, "is_lcc_operated": True, "stops": 0}

        peach = leg("OKA", "TPE", "Peach")
        self.assertEqual(fm.quote_leg_baggage(peach, "UNKNOWN")[2], "estimated")
        self.assertEqual(fm.quote_leg_baggage({**peach, "dest": "KHH"}, "UNKNOWN"), (False, 0, "unknown"))
        self.assertIn("flypeach.com", fm.baggage_estimate_evidence(peach)["source_url"])
        gb = {**leg("TPE", "HKG", "Greater Bay Airlines"), "baggage_status": "estimated",
              "baggage_estimate_evidence": fm.baggage_estimate_evidence(leg("TPE", "HKG", "Greater Bay Airlines"))}
        original = {"leg": gb, "total_4pax_base_hkd": 500, "addon_hkd": 760}
        self.assertEqual(tw._self_transfer_bag(original, {"leg": peach})["leg"]["baggage_status"], "unknown")
        self.assertEqual(original["addon_hkd"], 760)

    def test_gf_raw_price_is_family_total_not_multiplied(self):
        query = fm.build_gf_tfs_url("HKG", "NRT", "2026-12-23")
        code = query.split("tfs=", 1)[1].split("&", 1)[0]
        proto = base64.urlsafe_b64decode(code + "=" * (-len(code) % 4))
        self.assertIn(b"@\x01@\x01@\x02@\x02", proto)
        self.assertTrue(gf._has_family_hkd_search(query))
        self.assertFalse(gf._has_family_hkd_search(query.replace("curr=HKD", "curr=USD")))
        altered = base64.urlsafe_b64encode(proto.replace(b"@\x01@\x01@\x02@\x02", b"@\x01")).decode().rstrip("=")
        self.assertFalse(gf._has_family_hkd_search(query.replace(code, altered)))
        sr = [None] * 23
        sr[3], sr[6], sr[8], sr[10] = "HKG", "NRT", [12, 0], [17, 0]
        sr[20] = sr[21] = [2026, 12, 23]
        sr[22] = ["CX", "500"]
        flt = [None] * 10
        flt[2] = [sr]
        leg, price = gf._parse_gf_itinerary([flt, [[None, 7000]]], "2026-12-23")
        ticket = tw._ticket(gf._to_ow_entry(leg, price, "2026-12-23"))
        self.assertEqual(ticket["base_4pax_hkd"], 7000)
        self.assertEqual(ticket["passengers"], {"adults": 2, "children": 2, "child_ages": [10, 7]})
        self.assertEqual(ticket["price_basis"], "family_total")

    def test_unknown_baggage_does_not_skew_known_medians(self):
        known = {"outbound_dest": "OKA", "true_total_4pax_hkd": 10000, "baggage_cost_known": True}
        unknown = {**known, "true_total_4pax_hkd": 1000, "baggage_cost_known": False}
        self.assertEqual(fm.compute_route_medians([known, unknown]), {"OKA": 10000.0})

    def test_transfer_bounds_elapsed_and_ticket_links(self):
        d, nxt = "2027-01-02", "2027-01-03"
        first = one_way("OKA", "TPE", (d, "15:30"), (d, "16:00"), "MM", 5000)
        for leave, expected, preferred in [((d, "17:40"), None, None), ((d, "19:59"), 239, True),
            ((d, "20:00"), 240, False), ((nxt, "10:00"), 1080, False), ((nxt, "10:01"), 1081, True), ((nxt, "12:00"), 1200, True),
            ((nxt, "12:01"), None, None)]:
            second = one_way("TPE", "HKG", leave, (leave[0], "13:30" if leave[0] == nxt else "22:30"), "UO", 2500)
            rows = tw._build_tw_composite_legs([first], [second], "OKA", "HKG")
            if expected is None:
                self.assertEqual(rows, [])
                continue
            self.assertEqual(rows[0]["lm"], expected)
            self.assertEqual(fm.taiwan_transfer_preferred(expected), preferred)
            self.assertEqual([t["origin"] for t in rows[0]["booking_tickets"]], ["OKA", "TPE"])
            if expected == 1200:
                self.assertEqual(rows[0]["leg"]["duration"], "23h 00m")
                self.assertEqual(rows[0]["leg"]["taiwan_transfers"][0]["departure_date"], nxt)

    def test_feasible_transfer_is_not_pruned_before_stitching(self):
        d = "2027-01-02"
        first = one_way("OKA", "TPE", (d, "15:30"), (d, "16:00"), "MM", 5000)
        cheap = [one_way("TPE", "HKG", (d, tm), (d, "20:00"), "UO", 2500) for tm in ("17:00", "18:00")]
        feasible = one_way("TPE", "HKG", (d, "19:15"), (d, "21:00"), "UO", 2600)
        row, = tw._build_tw_composite_legs([first], [*cheap, feasible], "OKA", "HKG")
        self.assertEqual(row["lm"], 195)

    def test_return_split_preserves_all_ticket_quotes(self):
        d, r, end = "2026-12-23", "2027-01-02", "2027-01-03"
        out = one_way("HKG", "OKA", (d, "12:00"), (d, "15:00"), "UO", 3000)
        ret_first = one_way("OKA", "TPE", (r, "15:30"), (r, "16:00"), "MM", 5000)
        ret_second = one_way("TPE", "HKG", (end, "11:00"), (end, "13:00"), "UO", 2500)
        composite, = tw._build_tw_composite_legs([ret_first], [ret_second], "OKA", "HKG")
        deal, = tw._valid_tw_pairs((([out], [composite], 1),), "split_mixed_airline", "xmas_23dec_03jan", 20000, "test")
        self.assertEqual(deal["return_date"], r)
        self.assertEqual(deal["return_arrival_date"], end)
        self.assertEqual(deal["total_4pax_base_hkd"], 10500)
        self.assertIsNone(deal["all_in_total_4pax_hkd"])
        self.assertEqual([t["base_4pax_hkd"] for t in deal["booking_tickets"]], [3000, 5000, 2500])
        self.assertEqual([t["origin"] for t in deal["booking_tickets"]], ["HKG", "OKA", "TPE"])
        self.assertTrue(deal["taiwan_transfer_preferred"])

    def test_through_ticket_rejects_any_taiwan_wait_over_20h(self):
        d, nxt = "2027-01-02", "2027-01-03"
        segs = [segment("OKA", "KHH", (d, "09:00"), (d, "10:00"), "IT"),
                segment("KHH", "TPE", (d, "12:00"), (d, "13:00"), "CI"),
                segment("TPE", "HKG", (nxt, "09:01"), (nxt, "10:40"), "CI")]
        leg = fm.assemble_timed_leg(segs, d)
        self.assertEqual([x["minutes"] for x in leg["taiwan_transfers"]], [120, 1201])
        self.assertFalse(fm.is_leg_routing_allowed(leg))

    def test_exact_independent_fares(self):
        d, r = "2026-12-23", "2027-01-03"
        left = one_way("HKG", "NRT", (d, "12:00"), (d, "17:00"), "CX", 4000)
        right = one_way("NRT", "HKG", (r, "16:00"), (r, "19:40"), "CX", 7000)
        record, = gf._build_ow_pairs([left], [right], dict(hub="NRT", dep=d, ret=r, tag="xmas", ts=""))
        self.assertEqual(record["total_4pax_base_hkd"], 11000)
        self.assertEqual(record["booking_type"], "separate_tickets")
        self.assertFalse(record["baggage_cost_known"])
        self.assertEqual(len(record["booking_tickets"]), 2)

    def test_coverage_retries_timeout_but_not_block(self):
        async def run(responses):
            pending = asyncio.Queue()
            dt = "2026-12-23"
            pending.put_nowait(("ow_out", "test", dt, "HKG", "NRT", ("NRT", dt)))
            store = dict(coverage=[], blocked=False, ow_out={})
            mocked = AsyncMock(side_effect=responses)
            with patch.object(gf, "_query_gf_page", mocked):
                await gf._run_gf_worker(0, None, pending, store)
            return store, mocked.await_count

        store, calls = asyncio.run(run([TimeoutError(), ([], "EMPTY")]))
        self.assertEqual(calls, 2)
        self.assertEqual(store["coverage"][0]["state"], "EMPTY")
        store, calls = asyncio.run(run([([], "BLOCKED_CAPTCHA")]))
        self.assertEqual(calls, 1)
        self.assertTrue(store["blocked"])
        d = "2026-12-24"
        wrong = one_way("HKG", "NRT", (d, "12:00"), (d, "17:00"), "CX", 4000)["leg"]
        store, calls = asyncio.run(run([([(wrong, 4000)], "OK")]))
        self.assertEqual(calls, 1)
        self.assertEqual(store["coverage"][0]["state"], "ERROR")
        self.assertFalse(store["ow_out"])


if __name__ == "__main__":
    unittest.main()
