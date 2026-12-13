"""Disabled Booking.com Google Hotels rate-card scraper (2A vs 2A+2C price mismatch).

Google Hotels Booking.com rate cards returned 2-adult rates instead of verified 2A+2C family
rates and injected non-hotel/capsule artifacts. Live family 2A+2C pricing now relies on the
4 verified Japanese OTAs (Rakuten Travel JP, Jalan.net, JTB Japan, Ikyu.com), while clean
Booking.com 2A+2C comparison links are attached to every hotel via hotel_source_links.py.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from scrapers.config import DATA_DIR, FX_SOURCE, FX_TIMESTAMP, JPY_TO_HKD, PARTY, save_json

logger = logging.getLogger(__name__)


def run_booking_scraper(max_deals: int = 0) -> dict[str, Any]:
    """Write an empty Booking.com dataset marking Google Hotels rate scraping disabled."""
    _ = max_deals
    now_iso = datetime.now(timezone.utc).isoformat()
    payload: dict[str, Any] = {
        "scrape_timestamp": now_iso,
        "fx_rate_jpy_to_hkd": JPY_TO_HKD,
        "fx_source": FX_SOURCE,
        "fx_timestamp": FX_TIMESTAMP,
        "party": PARTY,
        "pricing_verification": (
            "Booking.com scraping via Google Hotels is disabled because Google Hotels returned "
            "2-adult prices instead of 2A+2C rates. Clean 2A+2C Booking.com deep links remain "
            "attached to all hotels via scrapers/hotel_source_links.py."
        ),
        "sources_status": {"booking_com": "DISABLED_2A_MISMATCH"},
        "total_deals": 0,
        "deals": [],
    }
    save_json(payload, DATA_DIR / "hotels_booking.json")
    logger.info("Booking.com Google Hotels scraper is disabled; wrote 0 deals to hotels_booking.json")
    return payload


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_booking_scraper()
