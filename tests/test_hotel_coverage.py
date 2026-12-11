import importlib
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import httpx

from scrapers import hotel_coverage as coverage, hotels_scraper as rakuten, ikyu_scraper as ikyu, jtb_scraper as jtb
from scrapers import daily_refresh as refresh
from scrapers.daily_refresh import HOTEL_FILE_TO_MODULE


class HotelCoverageTests(unittest.TestCase):
    def test_each_complete_plan_accepts_proved_empty_and_rejects_missing_search(self):
        for provider in HOTEL_FILE_TO_MODULE.values():
            module = importlib.import_module(provider)
            keys = module.required_search_keys("2026-12-11")
            with self.subTest(provider=provider):
                self.assertGreater(len(keys), 0)
                rows = [(key, "EMPTY") for key in keys]
                self.assertTrue(coverage.verify_report(coverage.make_report(keys, rows), keys))
                self.assertFalse(coverage.verify_report(coverage.make_report(keys[1:], rows[1:]), keys))
                self.assertFalse(coverage.verify_report(coverage.make_report(keys, rows[1:]), keys))

    def test_timeout_retries_once_and_block_stops_new_provider_work(self):
        fetch = Mock(side_effect=[(None, "TIMEOUT"), (["results"], "OK"), (None, "BLOCKED_CAPTCHA")])
        outcomes = coverage.run_checked_tasks(["retry", "stop", "never"], fetch)
        self.assertEqual([s for _, s in outcomes], ["OK", "BLOCKED_CAPTCHA", "NOT_ATTEMPTED"])
        self.assertEqual([call.args[0] for call in fetch.call_args_list], ["retry", "retry", "stop"])

    def test_rakuten_proves_empty_separately_from_blank_markup_and_challenge(self):
        task = rakuten._search_tasks("2026-12-11")[0]
        for text, state in (("条件に一致する宿泊施設はありません", "EMPTY"), ("unknown page", "ERROR"),
                            ("Verify you are human", "BLOCKED_CAPTCHA")):
            with self.subTest(text=text):
                transport = httpx.MockTransport(lambda _: httpx.Response(200, text=text))
                with httpx.Client(transport=transport) as client:
                    self.assertEqual(rakuten._fetch_one_query(client, "https://fixture.invalid/search", task),
                                     ([], state))

    def test_ikyu_distinguishes_explicit_zero_from_missing_schema(self):
        explicit_empty = {"data": {"ListPageDataIkyu": {"listPageIkyu": {"accommodations": {"totalCount": 0, "edges": []}}}}}
        for payload, state in ((explicit_empty, "EMPTY"), ({"data": {"other": {}}}, "ERROR")):
            with self.subTest(state=state), patch.object(ikyu, "_fetch_ikyu_nuxt", return_value=(payload, "OK")):
                self.assertEqual(ikyu._ingest_search_page(None, "", {}, {})[2], state)

    def test_jtb_exact_family_empty_and_invalid_schema_separate(self):
        spec, window = jtb._search_tasks("2026-12-11")[0]
        from datetime import date
        nights = (date.fromisoformat(window[1]) - date.fromisoformat(window[0])).days
        for hotel_rows, state in (([], "EMPTY"), (None, "ERROR")):
            hotels = {"hotelList": hotel_rows}
            state_obj = {"hotelList": {"view": {"roomassign": "m2a2", "staynight": nights},
                                       "result": {"hotels": hotels}}}
            html = '<script id="__NEXT_DATA__">' + json.dumps({"props": {"initialState": state_obj}}) + "</script>"
            transport = httpx.MockTransport(lambda _: httpx.Response(200, text=html))
            with self.subTest(state=state), httpx.Client(transport=transport) as client:
                self.assertEqual(jtb._fetch_list_spec(client, spec, window), ([], state))

    def test_stage_rejects_one_provider_partial_despite_other_healthy_sources(self):
        for partial in (False, True):
            with self.subTest(partial=partial), TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "verified_spot_media.json").write_text("{}")

                def run(mod, args=(), headless=False):
                    provider = next((name for name, value in HOTEL_FILE_TO_MODULE.items() if value == mod), None)
                    if provider is not None:
                        now = datetime.now(timezone.utc)
                        day = now.astimezone(coverage.HK_TZ).date().isoformat()
                        keys = importlib.import_module(mod).required_search_keys(day)
                        replies = [(key, "EMPTY") for key in keys]
                        if partial and provider == "hotels_jtb.json":
                            replies[-1] = (keys[-1], "TIMEOUT")
                        payload = {"scrape_timestamp": now.isoformat(), "coverage_day_hkt": day,
                                   "query_coverage": coverage.make_report(keys, replies)}
                        (root / provider).write_text(json.dumps(payload))
                    return 0

                with patch.object(refresh, "DATA_DIR", root), patch.object(refresh, "_run_module", side_effect=run),                         patch.object(refresh, "_validate_flights"), patch.object(refresh, "_enrich_hotel_links"),                         patch.object(refresh, "write_outputs") as build, patch.object(refresh, "_candidate_assets"):
                    if partial:
                        with self.assertRaisesRegex(RuntimeError, "hotels_jtb.json"):
                            refresh._stage_build(False, False, True, False, False)
                        build.assert_not_called()
                    else:
                        refresh._stage_build(False, False, True, False, False)
                        build.assert_called_once()
