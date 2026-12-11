"""Compile a reference-only release without running a source refresh."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Any

from analysis.dashboard_builder import _bundle_assets
from analysis.ssr_cards import render_ssr_yurucamp

ROOT = Path(__file__).resolve().parents[1]
MARKER = re.compile(r"<!-- (__INLINE_[A-Z_]+__) -->|(__[A-Z][A-Z_0-9]*__)")
STATIC_FILES = ("icon.svg", "manifest.webmanifest", "sw.js")
REFERENCE_DATA_FIELDS = frozenset({
    "zone_transits", "basemaps", "map_regions", "yuru_camp_spots", "spot_media",
    "extra_spots", "ikyu_taxonomy",
})
REFERENCE_COPY = "正等候完整的新報價，暫不顯示機票或酒店價格。你仍可使用地圖規劃行程。"


def reference_payload(payload: dict[str, Any], source_sha256: str) -> dict[str, Any]:
    rows = payload.get("flights")
    generated_at = payload.get("generated_at")
    if not isinstance(rows, list) or not isinstance(generated_at, str) or not generated_at:
        raise ValueError("Expected a legacy snapshot with flight rows and its original generation timestamp.")
    return {
        **{key: value for key, value in payload.items() if key in REFERENCE_DATA_FIELDS},
        "snapshot_mode": "awaiting_complete_refresh",
        "snapshot_source_sha256": source_sha256,
        "flights": [], "hotels": [], "packages": [], "multi_onsen_routes": [], "coupons": [],
        "refresh_meta": {
            "snapshot_mode": "awaiting_complete_refresh",
            "flights_scraped_at_utc": "", "flights_scraped_at_hkt": "",
            "hotels_scraped_at_utc": "", "hotels_scraped_at_hkt": "",
            "flights_count": 0, "hotels_count": 0, "packages_count": 0,
            "schedule_desc_zh": "等候完整報價更新",
        },
    }


def render_reference_page(project_root: Path, payload: dict[str, Any], raw_json: str) -> str:
    css, js, template = _bundle_assets(project_root)
    spots = payload.get("yuru_camp_spots") or []
    media = payload.get("spot_media") or {}
    unavailable = f'<p class="card-meta">{REFERENCE_COPY}</p>'
    inline_data = raw_json.replace("<", "\\u003c")
    replacements = {
        "__INLINE_CSS__": f"<style>\n{css}\n</style>",
        "__INLINE_JS__": f"<script>\n{js}\n</script>",
        "__INLINE_DATA__": f"<script>\nwindow.DEALS_DATA = {inline_data};\n</script>",
        "__COMBOS_COUNT__": "0", "__ROUTES_COUNT__": "0", "__FLIGHTS_COUNT__": "0",
        "__HOTELS_COUNT__": "0", "__COUPONS_COUNT__": "0",
        "__YURU_COUNT__": str(len(spots)),
        "__YURU_ONSEN_COUNT__": str(sum(bool(spot.get("has_onsen")) for spot in spots)),
        "__SSR_FEATURED_COMBO__": "", "__SSR_COMBOS_GRID__": unavailable,
        "__SSR_ROUTES_GRID__": unavailable, "__SSR_FLIGHTS_GRID__": unavailable,
        "__SSR_YURUCAMP_GRID__": render_ssr_yurucamp(spots, media),
        "__SSR_HOTELS_GRID__": unavailable,
        "__SSR_COUPONS_GRID__": "<p>未核實目前可用的優惠碼。</p>", "__SSR_EXPIRED_PROOF__": "",
        "__FX_100JPY__": "未核實",
        "__SCRAPED_HKT__": "等候完整報價更新",
        "__FLT_SCRAPED_HKT__": "未能核實",
        "__HTL_SCRAPED_HKT__": "未能核實",
    }
    return MARKER.sub(lambda match: replacements[match[1] or match[2]], template)


def build_reference_release(source: Path, output: Path, project_root: Path = ROOT) -> None:
    if output.resolve().is_relative_to((project_root / "public").resolve()):
        raise ValueError("The waiting-state preview must not overwrite or enter the deployable public directory.")
    raw = source.read_bytes()
    data = reference_payload(json.loads(raw), hashlib.sha256(raw).hexdigest())
    json_out = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html_out = render_reference_page(project_root, data, json_out)
    output.mkdir(parents=True, exist_ok=True)
    for name in STATIC_FILES:
        path = project_root / "public" / name
        if path.resolve() != (output / name).resolve():
            shutil.copyfile(path, output / name)
    for name, contents in (("index.html", html_out), ("deals_live.json", json_out)):
        path = output / name
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(contents, encoding="utf-8")
        temp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build_reference_release(args.source, args.output)


if __name__ == "__main__":
    main()
