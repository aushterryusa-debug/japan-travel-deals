import unittest

from analysis.hotel_deduper import normalize_hotel_pricing
from scrapers.booking_hotel_scraper import _build_booking_deal, _parse_bcom_card_text
from scrapers.hotels_scraper import _build_deal_record


class HotelQuoteProvenanceTests(unittest.TestCase):
    def test_booking_nightly_and_subtotal_card_amounts_are_not_stay_totals(self):
        for rate in ["每晚 HK$1,240", "HK$1,240 per night", "HK$1,240", "Subtotal HK$4,995",
                     "total: HK$1,240 per night", "total for 3 nights HK$3,720"]:
            with self.subTest(rate=rate):
                card = f"Fixture Hotel | 4.4 (287) | Booking.com | {rate} | 包括稅項和費用"
                self.assertIsNone(_parse_bcom_card_text(card, 4))

    def test_booking_keeps_exact_hkd_stay_total_instead_of_multiplying_or_round_tripping(self):
        card = "Fixture Hotel | 4.4 (287) | Booking.com | Total for 4 nights: HK$4,987.61 | taxes and fees included"
        rate = _parse_bcom_card_text(card, 4)
        self.assertIsNotNone(rate)
        args = {
            **rate, "city": "Tokyo", "stay_type": "city", "scenic_area": "", "area": "Tokyo",
            "checkin": "2026-12-23", "checkout": "2026-12-27", "nights": 4, "period": "XMAS",
            "quote_observed_at": "2026-12-10T08:00:00Z", "photos": [],
        }
        deal = _build_booking_deal(args, 1, {})
        self.assertEqual(deal["hotel_quote_total_hkd"], 4987.61)
        self.assertEqual(deal["post_coupon_total_hkd"], 4987.61)
        self.assertEqual(deal["hotel_price_basis"], "stay_total")
        self.assertEqual(deal["scraped_at"], args["quote_observed_at"])
        self.assertIsNone(_parse_bcom_card_text(card.replace("taxes and fees included", "fees not included"), 4))
        self.assertIsNone(_parse_bcom_card_text(card + " | Total: HK$5,041", 4))

    def test_legacy_booking_estimate_cannot_become_a_budget_price(self):
        legacy = normalize_hotel_pricing({
            "primary_source": "Booking.com", "list_total_jpy": 98000, "net_jpy": 98000, "nights": 4,
        }, 0.05)
        self.assertEqual(legacy["hotel_price_basis"], "nightly_only")
        self.assertIsNone(legacy["hotel_quote_total_hkd"])

    def test_rakuten_legacy_quote_uses_unconditional_list_price_and_new_quote_preserves_timestamp(self):
        legacy = normalize_hotel_pricing({
            "primary_source": "Rakuten Travel JP", "rakuten_total_jpy": 100000, "net_jpy": 95000,
            "coupon_applied": "VISAGLOBAL5", "savings_vs_benchmark_pct": 5, "nights": 5,
        }, 0.05)
        self.assertEqual(legacy["hotel_quote_total_hkd"], 5000)
        self.assertEqual(legacy["coupon_applied"], "")
        self.assertEqual(legacy["savings_vs_benchmark_pct"], 0)
        cand = {
            "rakuten_total_jpy": 100000, "nights": 5, "city": "Tokyo", "stay_type": "city", "scenic_area": "",
            "hotel_name": "Fixture Hotel", "area": "Tokyo", "checkin": "2026-12-23", "checkout": "2026-12-28",
            "period": "XMAS", "room_type": "Family", "child_policy_note": "", "rating": 4.2,
            "is_quad_or_apt": True, "review_count": 1, "booking_url": "https://example.invalid",
            "scraped_at": "2026-12-10T06:00:00Z",
        }
        quote = _build_deal_record(cand, 1)
        self.assertEqual(quote["hotel_quote_total_hkd"], quote["list_total_hkd"])
        self.assertEqual(quote["scraped_at"], cand["scraped_at"])
        self.assertFalse(quote["coupon_applied"])
