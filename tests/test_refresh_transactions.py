import asyncio
import ast
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock, patch

from scrapers import daily_refresh as refresh, flights_scraper as flights


def complete_report(required):
    expected = [[kind, ast.literal_eval(key)] for kind, key in sorted(required)]
    return {"status": "OK", "expected_keys": expected, "expected_queries": len(expected),
            "coverage": [{"kind": k, "key": v, "state": "EMPTY"} for k, v in expected]}


class CoverageTests(unittest.TestCase):
    def test_exact_manifest_not_only_count(self):
        report = complete_report({("ow", "['KIX']"), ("ow", "['FUK']")})
        self.assertTrue(flights._complete_source(report))
        report["coverage"][0]["key"] = ["NRT"]
        self.assertFalse(flights._complete_source(report))
        report["coverage"][0]["key"] = ["KIX"]
        self.assertFalse(flights._complete_source(report))

    def test_timeout_retry_and_no_retry_for_access_block(self):
        for outcomes, expected_calls in (
            ([(None, "TIMEOUT"), (None, "EMPTY")], 2),
            ([(None, "TIMEOUT"), (None, "TIMEOUT")], 2),
            ([(None, "BLOCKED_CAPTCHA")], 1),
            ([(None, "BLOCKED_ACCESS")], 1),
            ([(None, "ERROR")], 1),
        ):
            fetch = AsyncMock(side_effect=outcomes)
            with self.subTest(outcomes=outcomes), patch.object(flights, "_fetch_kayak_poll", fetch):
                self.assertEqual(asyncio.run(flights._fetch_on_slot("HKG-KIX/2026-12-23", "", None))[1], outcomes[-1][1])
                self.assertEqual(fetch.await_count, expected_calls)

    def test_kayak_captcha_redirect_stops_before_polling(self):
        page = Mock(url="https://www.kayak.com.hk/sitecaptcha.html")
        page.goto = AsyncMock(return_value=Mock(status=200))
        page.wait_for_timeout = AsyncMock()
        result = asyncio.run(flights._fetch_kayak_poll(page, "https://www.kayak.com.hk/flights/sample"))
        self.assertEqual(result, (None, "BLOCKED_CAPTCHA"))
        page.wait_for_timeout.assert_not_awaited()
        page.remove_listener.assert_called_once()

    def test_three_failure_modes_cannot_use_old_snapshot(self):
        required = {name: {("ow", "['KIX']")} for name in ("google_flights_hk", "kayak_hk")}
        now = datetime.now(timezone.utc)
        today = now.astimezone(refresh.HK_TZ).date().isoformat()
        data = {"refresh_mode": "full", "deals_count": 0, "deals": [],
                "sources_status": {name: complete_report(keys) for name, keys in required.items()},
                "scrape_timestamp": now.isoformat()}
        with patch.object(refresh, "required_query_keys", return_value=required), \
                patch.object(refresh, "load_json", return_value=data):
            self.assertEqual(refresh._validate_flights(Path("unused"), today), 0)
            with self.assertRaisesRegex(RuntimeError, "not generated"):
                refresh._validate_flights(Path("unused"), today, now + timedelta(minutes=1))
            data["refresh_mode"] = "xmas"
            with self.assertRaisesRegex(RuntimeError, "full flight snapshot"):
                refresh._validate_flights(Path("unused"), today)
            data["refresh_mode"] = "full"
            data["scrape_timestamp"] = (now - timedelta(hours=15)).isoformat()
            with self.assertRaisesRegex(RuntimeError, "not generated"):
                refresh._validate_flights(Path("unused"), today)


class PublicationTests(unittest.TestCase):
    def test_retry_reuses_frozen_bytes_and_stops_after_two(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root / "public").mkdir()
            (root / "public" / "index.html").write_bytes(b"reviewed")
            with patch.object(refresh.shutil, "which", return_value="firebase"), \
                    patch.object(refresh, "_run_subproc", return_value=0) as run, \
                    patch.object(refresh, "_verify_hosting", return_value=False) as verify:
                with self.assertRaises(RuntimeError):
                    refresh._deploy_firebase_hosting(root, {"index.html": b"reviewed"})
                self.assertEqual(run.call_count, 2)
                self.assertEqual(run.call_args_list[0], run.call_args_list[1])
                self.assertEqual(verify.call_args_list[0], verify.call_args_list[1])

    def test_public_rows_must_match_snapshot_not_just_timestamp(self):
        raw = {"scrape_timestamp": "fixture", "deals": [{"deal_id": "published"}]}
        live = {"refresh_meta": {"flights_scraped_at_utc": "fixture"}, "flights": [], "packages": []}
        with patch.object(refresh, "_validate_flights"),                 patch.object(refresh, "load_json", return_value=raw),                 patch.object(refresh, "_candidate_assets", return_value={"deals_live.json": json.dumps(live).encode()}):
            with self.assertRaisesRegex(RuntimeError, "does not match"):
                refresh._validated_public(Path("fixture"))

    def test_failed_candidate_keeps_artifacts_byte_for_byte(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            original = {"data/flights_deals.json": b"before", "public/index.html": b"old page",
                        "data/matched_packages.json": b"old packages"}
            for key, content in original.items():
                p = root / key
                p.parent.mkdir(exist_ok=True)
                p.write_bytes(content)
            (root / ".firebaserc").write_text("{}")
            (root / "firebase.json").write_text("{}")
            def fail_in_stage(_, __, cwd):
                (cwd / "data" / "flights_deals.json").write_bytes(b"partial")
                (cwd / "public" / "index.html").write_bytes(b"partial page")
                return 1
            with patch.object(refresh, "_run_subproc", side_effect=fail_in_stage), \
                    patch.object(refresh, "PROJECT_ROOT", root):
                with self.assertRaisesRegex(RuntimeError, "last good snapshot unchanged"):
                    refresh.run_daily_refresh()
            self.assertEqual({k: (root / k).read_bytes() for k in original}, original)

    def test_local_install_rolls_back_when_second_replace_fails(self):
        with TemporaryDirectory() as d:
            root = Path(d) / "root"
            stage = Path(d) / "stage"
            for folder in (root, stage):
                (folder / "data").mkdir(parents=True)
                (folder / "dashboard").mkdir()
            old = {"Japan_Deals_App.html": b"old", "dashboard/index.html": b"old",
                   "dashboard/data_bundle.js": b"old", "data/flights_deals.json": b"old"}
            for key, value in old.items():
                (root / key).write_bytes(value)
                (stage / key).write_bytes(b"candidate")
            original_replace = Path.replace

            def fail_one_replace(source, target):
                if source == stage / "data" / "flights_deals.json":
                    raise OSError("simulated install failure")
                return original_replace(source, target)

            with patch.object(Path, "replace", fail_one_replace):
                with self.assertRaisesRegex(OSError, "simulated install failure"):
                    refresh._commit_snapshot(root, stage)
            self.assertEqual({k: (root / k).read_bytes() for k in old}, old)
