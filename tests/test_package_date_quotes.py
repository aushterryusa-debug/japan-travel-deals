from datetime import datetime, timezone
import unittest

from analysis.dashboard_builder import is_fresh_quote, is_school_safe_flight, pool_multiwindow_packages
from analysis.value_ranker import _build_package


class PackageDateQuotesTests(unittest.TestCase):
    def test_package_uses_actual_japan_dates_with_both_taiwan_stays(self):
        flight = {
            "deal_id": "F1", "outbound_dest": "NRT", "return_origin": "NRT",
            "period_tag": "xmas_23dec_03jan", "outbound_date": "2026-12-23", "return_date": "2027-01-03",
            "outbound_arrival_date": "2026-12-24", "return_arrival_date": "2027-01-03",
            "return_leg": {"dep_date": "2027-01-02"}, "airport_transits": [], "deep_value_score": 65,
            "total_4pax_base_hkd": 14200, "est_family_baggage_addon_hkd": 800,
            "all_in_total_4pax_hkd": 15000, "route_median_4pax_hkd": 17000,
        }
        hotel = {
            "deal_id": "H1", "hotel_name": "Fixture Hotel", "city": "Tokyo", "deep_value_score": 80,
            "checkin": "2026-12-23", "checkout": "2027-01-03", "nights": 11, "net_jpy": 60000,
            "post_coupon_total_hkd": 3000, "benchmark_total_hkd": 3400,
            "hotel_price_basis": "stay_total", "hotel_quote_total_hkd": 3000,
        }
        p = _build_package(flight, hotel, 0.05)
        a = p["date_alignment"]
        self.assertEqual((a["trip_start"], a["trip_end"]), ("2026-12-24", "2027-01-02"))
        self.assertEqual((a["status"], a["covered_nights"], a["missing_nights"], a["outside_nights"]), ("partial_overlap", 9, 0, 2))
        self.assertEqual(p["pricing"]["combined_true_hkd"], 18000)
        shorter = {**hotel, "checkin": "2026-12-25", "checkout": "2026-12-28", "nights": 3}
        m = _build_package(flight, shorter, 0.05)["date_alignment"]
        self.assertEqual((m["status"], m["covered_nights"], m["missing_nights"]), ("contained_stay", 3, 6))

    def test_pool_preserves_exact_filter_results_despite_cheaper_partial_flight(self):
        def package(id_, fare, score, total, status):
            return {
                "package_id": id_, "city": "Tokyo", "hotel": {"canonical_id": "H1"},
                "flight": {"outbound_dest": "NRT", "return_origin": "NRT", "all_in_total_4pax_hkd": fare},
                "package_value_score": score, "date_alignment": {"overlap_nights": 3, "status": status},
                "pricing": {"combined_true_hkd": total},
            }
        partial = package("P1", 10000, 20, 20000, "contained_stay")
        exact = package("P2", 10500, 80, 18000, "exact_overlap")
        self.assertEqual([p["package_id"] for p in pool_multiwindow_packages([partial, exact])], ["P2", "P1"])

    def test_school_cutoff_uses_final_hkg_arrival_and_retains_validated_taiwan_layover(self):
        base = {"outbound_date": "2026-12-23", "return_date": "2027-01-02", "max_layover_mins": 600,
                "taiwan_transfers": [{"minutes": 600}], "school_safe_arrival": True}
        self.assertTrue(is_school_safe_flight({**base, "return_arrival_date": "2027-01-03"}))
        self.assertFalse(is_school_safe_flight({**base, "return_arrival_date": "2027-01-04"}))

    def test_quote_freshness_requires_explicit_offset_and_less_than_fourteen_hours(self):
        now = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
        self.assertTrue(is_fresh_quote({"scraped_at": "2026-12-10T11:00:00+00:00"}, now))
        for stamp in ["2026-12-09T22:00:00Z", "2026-12-10T11:00:00", "2026-12-10T13:00:00Z", ""]:
            self.assertFalse(is_fresh_quote({"scraped_at": stamp}, now))


if __name__ == "__main__":
    unittest.main()
