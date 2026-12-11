import json
import re
import unittest
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from analysis.legacy_snapshot import build_reference_release, reference_payload
from scrapers import daily_refresh


def legacy_payload():
    return {
        "generated_at": "2026-12-11T04:23:59Z",
        "fx_rate": 0.048541,
        "flights": [{
            "deal_id": "old", "outbound_date": "2026-12-23", "return_date": "2027-01-02",
            "return_arrival_date": "2027-01-03", "return_layover_airports": ["TPE"],
            "scraped_at": "2026-12-11T04:07:28Z", "school_safe_jan3": True,
            "true_total_4pax_hkd": 14810, "booking_url": "https://example.com/obsolete-fare",
            "max_layover_mins": 850, "booking_tickets": [{"url": "https://example.com/irrelevant"}],
            "baggage_included": True, "flight_integrity_version": 2,
        }],
        "hotels": [{"hotel_name": "Old price", "per_night_hkd": 2000}],
        "packages": [{"flight_id": "old", "pricing": {"combined_true_hkd": 23456}}],
        "refresh_meta": {"flights_scraped_at_utc": "2026-12-11T04:07:28Z"},
    }


class LegacyReleaseTests(unittest.TestCase):
    def test_waiting_preview_cannot_write_beneath_deployable_public_directory(self):
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            with self.assertRaisesRegex(ValueError, "deployable public directory"):
                build_reference_release(workspace / "legacy.json", workspace / "public" / "preview", workspace)

    def test_reference_data_has_no_booking_or_eligibility_claims(self):
        content = reference_payload(legacy_payload(), "test-digest")
        self.assertNotIn("generated_at", content)
        self.assertEqual(content["snapshot_mode"], "awaiting_complete_refresh")
        self.assertEqual(content["refresh_meta"]["flights_scraped_at_utc"], "")
        for key in ("flights", "hotels", "packages", "coupons", "multi_onsen_routes"):
            self.assertEqual(content[key], [])

    def test_rendered_candidate_embeds_exact_same_snapshot(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "legacy.json"
            source.write_text(json.dumps(legacy_payload()), encoding="utf-8")
            build_reference_release(source, root / "public")
            artifacts = daily_refresh._candidate_assets(root)
            html = artifacts["index.html"].decode()
            data = json.loads(artifacts["deals_live.json"])
            inline = re.search(r"^window\.DEALS_DATA = (.*);$", html, re.M)
            self.assertIsNotNone(inline)
            self.assertEqual(json.loads(inline[1]), data)
            self.assertNotIn("obsolete-fare", html)
            self.assertNotIn("14810", inline[1])


class ReleaseGateTests(unittest.TestCase):
    def test_partial_coverage_cannot_validate(self):
        payload = {"refresh_mode": "full", "sources_status": {"google_flights_hk": {"partial": True}}}
        with patch.object(daily_refresh, "load_json", return_value=payload):
            with self.assertRaisesRegex(RuntimeError, "cover all required searches"):
                daily_refresh._validate_flights(Path("fixture.json"), "2026-12-11", datetime.now(timezone.utc))

    def test_failed_candidate_does_not_commit_or_deploy(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.multiple(daily_refresh, PROJECT_ROOT=root), \
                    patch.object(daily_refresh, "_copy_snapshot"), \
                    patch.object(daily_refresh, "_run_subproc", return_value=1), \
                    patch.object(daily_refresh, "_commit_snapshot") as commit, \
                    patch.object(daily_refresh, "_deploy_firebase_hosting") as deploy:
                with self.assertRaisesRegex(RuntimeError, "last good snapshot unchanged"):
                    daily_refresh.run_daily_refresh()
                commit.assert_not_called()
                deploy.assert_not_called()

    def test_hosting_verification_requires_exact_response(self):
        class Response(BytesIO):
            status = 200

        for actual, accepted in ((b"candidate", True), (b"candidate!", False), (b"stale", False)):
            with self.subTest(actual=actual), patch.object(daily_refresh, "urlopen", return_value=Response(actual)):
                self.assertEqual(daily_refresh._verify_hosting({"index.html": b"candidate"}), accepted)

    def test_failed_hosting_prevents_local_commit(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.multiple(daily_refresh, PROJECT_ROOT=root), \
                    patch.object(daily_refresh, "_copy_snapshot"), \
                    patch.object(daily_refresh, "_run_subproc", return_value=0), \
                    patch.object(daily_refresh, "_validated_public", return_value={}), \
                    patch.object(daily_refresh, "load_json", side_effect=[{"summary": {}}, {"total_deals": 1}, {"deals_count": 1}]), \
                    patch.object(daily_refresh, "_deploy_firebase_hosting", side_effect=RuntimeError("hash mismatch")), \
                    patch.object(daily_refresh, "_commit_snapshot") as commit:
                with self.assertRaisesRegex(RuntimeError, "hash mismatch"):
                    daily_refresh.run_daily_refresh()
                commit.assert_not_called()

    def test_reviewed_digest_must_match_candidate(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.multiple(daily_refresh, PROJECT_ROOT=root), \
                    patch.object(daily_refresh, "_copy_snapshot"), \
                    patch.object(daily_refresh, "_validated_public", return_value={"index.html": b"changed"}), \
                    patch.object(daily_refresh, "_deploy_firebase_hosting") as deploy:
                with self.assertRaisesRegex(RuntimeError, "differs from the reviewed digest"):
                    daily_refresh._publish_reviewed("old", False)
                deploy.assert_not_called()
