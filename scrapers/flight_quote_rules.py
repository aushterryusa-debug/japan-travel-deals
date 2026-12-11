"""Fare evidence and local segment arithmetic for the flight sources."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from scrapers import config as cfg

TAIWAN_AIRPORTS = frozenset({"TPE", "TSA", "KHH", "RMQ"})
HK_TZ = timezone(timedelta(hours=8))
JAPAN_KOREA_TZ = timezone(timedelta(hours=9))


def baggage_estimate_evidence(leg: dict[str, Any]) -> dict[str, Any] | None:
    spec = cfg.CARRIER_BAGGAGE_ESTIMATES.get(str(leg.get("operating_airline"))) or {}
    fee = int(spec.get("addon_20kg_one_way_hkd") or 0)
    scope, route = spec.get("fee_scope"), frozenset((leg.get("origin"), leg.get("dest")))
    if not (fee and spec.get("source_url") and leg.get("stops") == 0 and len(route) == 2):
        return None
    if scope in {"hk_express_direct", "greater_bay_direct"}:
        valid = cfg.ORIGIN in route
    elif scope == "peach_zone_b":
        valid = route in {frozenset(pair) for pair in spec["routes"]}
    else:
        valid = False
    if not valid:
        return None
    return {"per_bag_hkd": fee, "source_url": spec["source_url"], "basis": spec["estimate_basis"], "scope": scope}


def extract_leg_bag_status(res: dict[str, Any], bo: dict[str, Any], leg_idx: int) -> str:
    amenity_groups = [a.get("fareAmenities") or [] for a in (bo.get("detailedFareAttributes") or []) if leg_idx in (a.get("legIndices") or [])]
    for group in (*amenity_groups, bo.get("fareAmenities") or []):
        for item in group:
            if item.get("type") == "CHECKED_BAG":
                if item.get("restriction") == "INCLUDED":
                    count, weight = item.get("includedCheckedBagCount"), item.get("includedCheckedBagWeight")
                    if count == 0:
                        return "FEE"
                    unit = str(item.get("includedCheckedBagWeightUnit") or "").lower()
                    if isinstance(weight, (int, float)) and unit in {"lb", "lbs"}:
                        weight *= 0.45359237
                    elif unit not in {"kg", "kilogram", "kilograms"}:
                        return "UNKNOWN"
                    return "INCLUDED" if isinstance(count, int) and count >= 2 and isinstance(weight, (int, float)) and weight >= 20 else "UNKNOWN"
                if item.get("restriction") == "FEE":
                    return "FEE"
                return "UNKNOWN"
    fee_cat = res.get("feeCategories")
    if isinstance(fee_cat, dict) and fee_cat.get("CHECKED_BAG") == "FEE":
        return str(fee_cat["CHECKED_BAG"])
    return "UNKNOWN"

def quote_leg_baggage(leg_info: dict[str, Any], checked_status: str) -> tuple[bool, int, str]:
    if checked_status == "INCLUDED":
        return True, 0, "included"
    evidence = baggage_estimate_evidence(leg_info)
    if evidence and (checked_status == "FEE" or leg_info.get("is_lcc_operated")):
        return False, 2 * evidence["per_bag_hkd"], "estimated"
    return False, 0, "unknown"

def compute_leg_baggage(leg_info: dict[str, Any], checked_status: str) -> tuple[bool, int]:
    included, addon, _ = quote_leg_baggage(leg_info, checked_status)
    return included, addon

def taiwan_transfer_preferred(minutes: int) -> bool:
    return minutes < 240 or 1080 < minutes <= 1200


def _segment_time(leg: dict[str, Any], endpoint: str) -> datetime:
    airport = leg["origin" if endpoint == "dep" else "dest"]
    tz = HK_TZ if airport == cfg.ORIGIN or airport in TAIWAN_AIRPORTS else JAPAN_KOREA_TZ
    return datetime.fromisoformat(f"{leg[f'{endpoint}_date']}T{leg[f'{endpoint}_time']}").replace(tzinfo=tz)


def elapsed_minutes(first: dict[str, Any], last: dict[str, Any]) -> int:
    return int((_segment_time(last, "arr") - _segment_time(first, "dep")).total_seconds() // 60)


def transfer_detail(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    return {"airport": left["dest"], "arrival_date": left["arr_date"], "arrival_time": left["arr_time"],
            "departure_date": right["dep_date"], "departure_time": right["dep_time"],
            "minutes": int((_segment_time(right, "dep") - _segment_time(left, "arr")).total_seconds() // 60)}
