"""Validate spot profile shards, build spot_media, and upgrade Yuru Camp 5-photo galleries."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from typing import Any

from analysis.nearby_spots import norm_spot
from analysis.transit_planner import YURU_CAMP_SPOTS
from scrapers.config import DATA_DIR, load_json, save_json
from scrapers.spot_media_scraper import OUTPUT_PATH, PROFILES_DIR, build_spot_media
from scrapers.spot_media_specs import validate_profile_fields

logger = logging.getLogger(__name__)
VERIFIED_PHOTOS_PATH = DATA_DIR / "verified_photos.json"


def load_and_validate_shards(expected_keys: set[str]) -> dict[str, dict[str, Any]]:
    """Load shard_*.json files and enforce 100% coverage, zero Kana, and zero boilerplate."""
    profiles: dict[str, dict[str, Any]] = {}
    shard_files = sorted(PROFILES_DIR.glob("shard_*.json"))
    if not shard_files:
        raise FileNotFoundError(f"No shard_*.json files found in {PROFILES_DIR}")
    for path in shard_files:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"{path} must be a JSON object")
        for nk, prof in raw.items():
            if not isinstance(prof, dict):
                raise ValueError(f"{path} key '{nk}' is not an object")
            validate_profile_fields(nk, prof)
            profiles[nk] = prof
    missing = sorted(expected_keys - set(profiles))
    if missing:
        raise ValueError(f"Missing {len(missing)} spot profiles: {missing[:10]}")
    return profiles


def _pick_unique_yuru_gallery(
    spot: dict[str, Any], spot_media: dict[str, Any], existing_arr: list[dict[str, str]], used_primaries: set[str]
) -> list[dict[str, str]]:
    title = str(spot.get("title_zh") or "")
    pools: list[list[dict[str, str]]] = []
    main_rec = spot_media.get(norm_spot(title)) or {}
    if main_rec.get("photos"):
        pools.append(list(main_rec["photos"]))
    for nb in spot.get("nearby_spots") or []:
        nb_rec = spot_media.get(norm_spot(nb.get("name_zh"))) or {}
        if nb_rec.get("photos"):
            pools.append(list(nb_rec["photos"]))
    if existing_arr:
        pools.append(list(existing_arr))

    merged: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for r_idx in range(8):
        for pool in pools:
            if r_idx < len(pool):
                item = pool[r_idx]
                u = str(item.get("url") or "").strip()
                if u and u not in seen_urls:
                    seen_urls.add(u)
                    merged.append({"url": u, "caption_zh": f"{title} | 實景相 {len(merged) + 1}"})
                    if len(merged) >= 5 and merged[0]["url"] not in used_primaries:
                        break
        if len(merged) >= 8:
            break

    if len(merged) > 1 and merged[0]["url"] in used_primaries:
        for idx, item in enumerate(merged):
            if item["url"] not in used_primaries:
                merged = [item, *merged[:idx], *merged[idx + 1:]]
                break
    out = [{"url": it["url"], "caption_zh": f"{title} | 實景相 {i + 1}"} for i, it in enumerate(merged[:5])]
    if out:
        used_primaries.add(out[0]["url"])
    return out


def upgrade_yuru_photos(spot_media: dict[str, Any]) -> dict[str, Any]:
    """Upgrade yuru_photos in data/verified_photos.json using verified Jalan spot photos."""
    vp = load_json(VERIFIED_PHOTOS_PATH) if VERIFIED_PHOTOS_PATH.is_file() else {}
    old_yp = dict(vp.get("yuru_photos") or {})
    new_yp: dict[str, list[dict[str, str]]] = {}
    used_primaries: set[str] = set()
    for spot in YURU_CAMP_SPOTS:
        sid = str(spot["spot_id"])
        new_yp[sid] = _pick_unique_yuru_gallery(spot, spot_media, old_yp.get(sid, []), used_primaries)
    summary = dict(vp.get("summary") or {})
    summary["yuru_spots_5_photos"] = sum(1 for v in new_yp.values() if len(v) >= 5)
    summary["yuru_unique_primaries"] = len({v[0]["url"] for v in new_yp.values() if v})
    updated = {**vp, "generated_at": datetime.now(timezone.utc).isoformat(), "summary": summary, "yuru_photos": new_yp}
    save_json(updated, VERIFIED_PHOTOS_PATH)
    return updated


def verify_spot_media_integrity(payload: dict[str, Any], yp_payload: dict[str, Any]) -> dict[str, int]:
    """Assert zero empty photos, zero unrelated duplicates, and zero Kana/boilerplate leakage."""
    sm = payload.get("spot_media") or {}
    if not sm:
        raise ValueError("spot_media is empty")
    missing_photos = [nk for nk, rec in sm.items() if not rec.get("photo_url") or not rec.get("photos")]
    if missing_photos:
        raise ValueError(f"{len(missing_photos)} spots have empty photo_url: {missing_photos[:12]}")
    primaries = [rec["photo_url"] for rec in sm.values()]
    uniq_primaries = len(set(primaries))
    if uniq_primaries < max(370, len(sm) - 30):
        raise ValueError(f"Too few unique spot primary photos: {uniq_primaries} / {len(sm)}")
    for nk, rec in sm.items():
        if "9a22f_0000010171.jpg" in rec["photo_url"]:
            raise ValueError(f"Legacy placeholder leaked in {nk}")
        validate_profile_fields(nk, {**rec, "ja_queries": ["ok"], "expected_prefs": ["ok"]})

    yp = yp_payload.get("yuru_photos") or {}
    y_prim = {arr[0]["url"] for arr in yp.values() if arr}
    if len(yp) < len(YURU_CAMP_SPOTS) or len(y_prim) < len(YURU_CAMP_SPOTS):
        raise ValueError(f"Expected {len(YURU_CAMP_SPOTS)} unique yuru primaries, got {len(y_prim)} / {len(yp)}")
    return {"spots": len(sm), "unique_spot_primaries": uniq_primaries, "yuru_spots": len(yp), "yuru_unique_primaries": len(y_prim)}


def main() -> None:
    """Validate all 5 profile shards, re-scrape verified Jalan photos, and upgrade yuru_photos."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    existing = load_json(OUTPUT_PATH).get("spot_media") or {}
    load_and_validate_shards(set(existing))
    payload = build_spot_media()
    save_json(payload, OUTPUT_PATH)
    yp_payload = upgrade_yuru_photos(payload["spot_media"])
    stats = verify_spot_media_integrity(payload, yp_payload)
    logger.info("Spot media & Yuru photo verification PASS: %s", stats)


if __name__ == "__main__":
    main()
