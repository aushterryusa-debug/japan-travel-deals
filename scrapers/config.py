"""Shared constants, live JPY/HKD exchange rate, and JSON helpers."""

from __future__ import annotations

from datetime import date
import json
import logging
import os
from pathlib import Path
import re
from typing import Any
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
REPORTS_DIR = PROJECT_ROOT / "reports"
EVIDENCE_DIR = REPORTS_DIR / "evidence"

WINDOW_START = "2026-12-01"
WINDOW_END = "2027-02-21"

PARTY: dict[str, Any] = {
    "adults": 2,
    "children": 2,
    "child_ages": [10, 7],
}

ORIGIN = "HKG"
JAPAN_HUBS: list[str] = ["NRT", "HND", "KIX", "FUK", "CTS", "OKA", "NGO"]
REGIONAL_JP: list[str] = ["TAK", "SDJ", "KOJ", "HIJ", "KMQ", "ISG"]

_WINDOW_START_DATE = date.fromisoformat(WINDOW_START)
_WINDOW_END_DATE = date.fromisoformat(WINDOW_END)
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_SNAPSHOT_JPY_TO_HKD = 0.04937
_SNAPSHOT_FX_TIMESTAMP = "Mon, 23 Nov 2026 00:02:32 +0000"
_SNAPSHOT_FX_SOURCE = "verified_snapshot_fallback:open.er-api.com"


def _fetch_json(url: str, timeout: float) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "japan-travel-deals-config/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object from {url}")
    return payload


def _parse_open_er_api(payload: dict[str, Any]) -> tuple[float, str]:
    rates = payload.get("rates")
    if not isinstance(rates, dict) or "HKD" not in rates:
        raise ValueError("Missing HKD rate in open.er-api response")
    rate = float(rates["HKD"])
    if rate <= 0:
        raise ValueError(f"Invalid HKD rate: {rate}")
    timestamp = str(payload.get("time_last_update_utc") or "")
    return rate, timestamp


def _parse_frankfurter(payload: dict[str, Any]) -> tuple[float, str]:
    rates = payload.get("rates")
    if not isinstance(rates, dict) or "HKD" not in rates:
        raise ValueError("Missing HKD rate in frankfurter response")
    rate = float(rates["HKD"])
    if rate <= 0:
        raise ValueError(f"Invalid HKD rate: {rate}")
    timestamp = str(payload.get("date") or "")
    return rate, timestamp


def fetch_live_fx(timeout: float = 8.0) -> tuple[float, str, str]:
    """Fetch live JPY to HKD exchange rate from public FX endpoints."""
    primary_url = os.environ.get("FX_PRIMARY_URL", "https://open.er-api.com/v6/latest/JPY")
    fallback_url = os.environ.get(
        "FX_FALLBACK_URL", "https://api.frankfurter.app/latest?from=JPY&to=HKD"
    )
    providers = (
        (primary_url, _parse_open_er_api),
        (fallback_url, _parse_frankfurter),
    )
    for url, parser in providers:
        try:
            payload = _fetch_json(url, timeout=timeout)
            rate, timestamp = parser(payload)
            return rate, timestamp, url
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("FX lookup failed for %s: %s", url, exc, exc_info=True)

    return _SNAPSHOT_JPY_TO_HKD, _SNAPSHOT_FX_TIMESTAMP, _SNAPSHOT_FX_SOURCE


JPY_TO_HKD, FX_TIMESTAMP, FX_SOURCE = fetch_live_fx()


_STATIC_BAGGAGE_SPECS: dict[str, dict[str, Any]] = {
    "HK Express": {
        "carrier_type": "LCC",
        "estimate_type": "published_standard_fee_estimate",
        "is_live_scraped": False,
        "base_fare_checked_bag_kg": 0,
        "included_pieces": 0,
        "addon_20kg_one_way_hkd": 310,
        "round_trip_20kg_est_hkd": 620,
        "source_url": "https://www.hkexpress.com/en/plan-your-trip/baggage/checked-baggage",
        "fee_scope": "hk_express_direct",
        "estimate_basis": "Initial-booking HKD 310 per 20kg bag per passenger, per flight segment.",
        "cabin_allowance": "1 cabin bag + 1 personal item (7 kg combined)",
        "notes": (
            "Published initial-booking fee for HK Express-operated direct flights. Essential only includes "
            "20kg when confirmed by the fare, and the fee may change after initial checkout."
        ),
    },
    "Greater Bay Airlines": {
        "carrier_type": "LCC",
        "estimate_type": "published_standard_fee_estimate",
        "is_live_scraped": False,
        "base_fare_checked_bag_kg": 0,
        "included_pieces": 0,
        "addon_20kg_one_way_hkd": 380,
        "round_trip_20kg_est_hkd": 760,
        "source_url": "https://www.greaterbay-airlines.com/hk/en_HK/book/extras/prepaid-baggage.html",
        "fee_scope": "greater_bay_direct",
        "estimate_basis": "Prepaid HKD 380 per 20kg bag per customer, per segment. Not applicable with an immediate other-carrier connection.",
        "cabin_allowance": "1 cabin bag + 1 personal item (7 kg combined)",
        "notes": (
            "Published standard fee estimate (Go Go Promo excludes checked bag; "
            "HKD 380 website prepaid >=4h prior, HKD 780 airport; Go Go tier includes 1x 20kg)."
        ),
    },
    "Peach": {
        "carrier_type": "LCC",
        "estimate_type": "published_standard_fee_estimate",
        "is_live_scraped": False,
        "base_fare_checked_bag_kg": 0,
        "included_pieces": 0,
        "addon_20kg_one_way_jpy": 3600,
        "source_url": "https://www.flypeach.com/en/lm/fares/fees_and_charges#zone-b-detail",
        "fee_scope": "peach_zone_b",
        "estimate_basis": "Zone B Minimum internet price JPY 3,600 per 20kg bag, converted to HKD.",
        "routes": (("HND", "TPE"), ("NRT", "TPE"), ("NGO", "TPE"), ("OKA", "TPE"),
                   ("KIX", "TPE"), ("KIX", "KHH"), ("KIX", "HKG")),
        "cabin_allowance": "2 pieces up to 7 kg combined",
        "notes": (
            "Published standard fee estimate (Minimum fare excludes checked bag; "
            "Zone B published internet prepaid JPY 3,600 per bag one-way, converted at the configured FX rate; "
            "Standard fare includes 1x 20kg)."
        ),
    },
    "Hong Kong Airlines": {
        "carrier_type": "Hybrid_FSC",
        "estimate_type": "published_standard_fee_estimate",
        "is_live_scraped": False,
        "base_fare_checked_bag_kg": 0,
        "included_pieces": 0,
        "addon_20kg_one_way_hkd": 450,
        "round_trip_20kg_est_hkd": 900,
        "cabin_allowance": "1 cabin bag + 1 personal item (7 kg combined)",
        "notes": (
            "Published standard fee estimate (Zero/Light economy excludes checked bag; "
            "prepaid 20kg checked bag HKD 450 one-way = HKD 900 for 2x20kg family bags per direction; "
            "Basic/Main tiers include 20kg-30kg)."
        ),
    },
    "Cathay Pacific": {
        "carrier_type": "FSC",
        "estimate_type": "published_standard_fee_estimate",
        "is_live_scraped": False,
        "base_fare_checked_bag_kg": 23,
        "included_pieces": 1,
        "addon_20kg_one_way_hkd": 0,
        "round_trip_20kg_est_hkd": 0,
        "cabin_allowance": "1 cabin bag + 1 personal item (7 kg combined)",
        "notes": (
            "Published standard policy (Economy Light includes 1x 23kg; "
            "Essential and Flex include 2x 23kg)."
        ),
    },
    "ANA": {
        "carrier_type": "FSC",
        "estimate_type": "published_standard_fee_estimate",
        "is_live_scraped": False,
        "base_fare_checked_bag_kg": 23,
        "included_pieces": 2,
        "addon_20kg_one_way_hkd": 0,
        "round_trip_20kg_est_hkd": 0,
        "cabin_allowance": "1 cabin bag + 1 personal item (10 kg combined)",
        "notes": (
            "Published standard policy (International Economy typically includes 2x 23kg; "
            "verify promotional fare bucket restrictions)."
        ),
    },
    "JAL": {
        "carrier_type": "FSC",
        "estimate_type": "published_standard_fee_estimate",
        "is_live_scraped": False,
        "base_fare_checked_bag_kg": 23,
        "included_pieces": 2,
        "addon_20kg_one_way_hkd": 0,
        "round_trip_20kg_est_hkd": 0,
        "cabin_allowance": "1 cabin bag + 1 personal item (10 kg combined)",
        "notes": (
            "Published standard policy (International Economy includes 2x 23kg checked bags)."
        ),
    },
}


def _build_baggage_estimates(fx_rate: float) -> dict[str, dict[str, Any]]:
    """Build clearly labeled published standard baggage fee estimates."""
    estimates = {carrier: dict(spec) for carrier, spec in _STATIC_BAGGAGE_SPECS.items()}
    peach = estimates["Peach"]
    peach_jpy = int(peach["addon_20kg_one_way_jpy"])
    peach["addon_20kg_one_way_hkd"] = round(peach_jpy * fx_rate)
    peach["round_trip_20kg_est_hkd"] = round(peach_jpy * 2 * fx_rate)
    return estimates


CARRIER_BAGGAGE_ESTIMATES: dict[str, dict[str, Any]] = _build_baggage_estimates(JPY_TO_HKD)


def jpy_to_hkd(amount_jpy: float, rate: float | None = None) -> float:
    """Convert a JPY amount into HKD rounded to 2 decimal places."""
    active_rate = JPY_TO_HKD if rate is None else rate
    return round(float(amount_jpy) * active_rate, 2)


def validate_window_date(date_str: str) -> bool:
    """Return True if date_str is YYYY-MM-DD within [WINDOW_START, WINDOW_END]."""
    if not isinstance(date_str, str) or not _ISO_DATE_RE.fullmatch(date_str):
        return False
    try:
        parsed = date.fromisoformat(date_str)
    except ValueError:
        return False
    return _WINDOW_START_DATE <= parsed <= _WINDOW_END_DATE


def save_json(data: Any, path: str | Path, indent: int = 2) -> Path:
    """Write JSON data to path with UTF-8 encoding, creating parent directories."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_suffix(f"{target.suffix}.tmp")
    serialized = json.dumps(data, indent=indent, ensure_ascii=False)
    tmp_path.write_text(serialized + "\n", encoding="utf-8")
    tmp_path.replace(target)
    return target


def load_json(path: str | Path) -> Any:
    """Load and parse UTF-8 JSON from path."""
    target = Path(path)
    return json.loads(target.read_text(encoding="utf-8"))
