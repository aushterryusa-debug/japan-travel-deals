from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from urllib.parse import quote_plus

import httpx

with patch("urllib.request.urlopen", return_value=BytesIO(b'{"rates":{"HKD":0.048736}}')):
    from scrapers import booking_hotel_scraper as booking, jalan_hotel_scraper as jalan
    from scrapers.hotel_coverage import make_report, verify_report


class HotelAdapterCoverage(unittest.TestCase):
    def test_jalan_response_must_match_scope_and_prove_empty(self):
        job = ("Nagoya", "city", "市區", "230000", "230200", "2026-12-23", "2026-12-24", "leg1")
        path = "https://www.jalan.net/230000/LRG_230200/"
        params = dict(stayYear="2026", stayMonth="12", stayDay="23", stayCount="1",
                      roomCount="1", adultNum="2", child1Num="2", roomCrack="220000")

        def response(text, change=None, status=200):
            req = httpx.Request("GET", path, params={**params, **(change or {})})
            return httpx.Response(status, content=text.encode("cp932"), request=req)

        party = "<p>大人2名 子供2名</p>"
        empty = party + "<p>条件に該当する宿泊施設が見つかりませんでした</p>"
        self.assertEqual(jalan._jalan_outcome(response(empty), job, params)[0], "EMPTY")
        self.assertEqual(jalan._jalan_outcome(response(empty, {"stayDay": "24"}), job, params)[0], "ERROR")
        self.assertEqual(jalan._jalan_outcome(response(party + "<script>条件に該当する宿泊施設が見つかりませんでした</script>"), job, params)[0],
                         "ERROR")
        result = party + '<li id="yadNo123456"><span class="p-searchResultItem__facilityName">Fixture</span><p class="p-searchResultItem__total"><em>5,000</em>円</p></li>'
        self.assertEqual(jalan._jalan_outcome(response(result), job, params)[0], "OK")
        self.assertEqual(jalan._jalan_outcome(response("blocked", status=429), job, params)[0], "BLOCKED_ACCESS")

    def test_jalan_block_preserves_old_file_and_marks_unattempted(self):
        with TemporaryDirectory() as target:
            fn = Path(target) / "hotels_jalan.json"
            fn.write_text('{"existing":true}')
            fixed_date = datetime(2026, 12, 11, 7, tzinfo=timezone.utc)
            with (patch.object(jalan, "DATA_DIR", Path(target)), patch.object(jalan, "datetime", wraps=datetime) as clock,
                  patch.object(jalan, "_fetch_job", return_value=([], "BLOCKED_CAPTCHA")) as fetch):
                clock.now.side_effect = fixed_date.astimezone
                payload = jalan.run_jalan_scraper()
            self.assertEqual(fn.read_text(), '{"existing":true}')
        self.assertEqual(fetch.call_count, 1)
        report = payload["query_coverage"]
        self.assertEqual(report["coverage"][0]["state"], "BLOCKED_CAPTCHA")
        self.assertTrue(all(row["state"] == "NOT_ATTEMPTED" for row in report["coverage"][1:]))
        self.assertFalse(verify_report(report, jalan.required_search_keys(payload["coverage_day_hkt"])))

    def test_booking_requires_exact_dates_and_evidence_of_empty(self):
        job = ("Nagoya", "city", "市區", "名古屋市", "2026-12-23", "2026-12-24", "leg1")
        dest, ci, co = job[3:6]

        def page_for(d1, d2, body):
            page = Mock()
            q = quote_plus(f"{dest} hotels")
            page.url = f"https://www.google.com/travel/search?q={q}&curr=HKD&ts={booking._build_2a2c_ts(dest, d1, d2)}"
            page.goto.return_value = Mock(status=200)
            page.title.return_value = "Hotels"
            page.locator.return_value.count.return_value = 0
            page.locator.return_value.inner_text.return_value = body
            page.locator.return_value.evaluate_all.return_value = []
            page.evaluate.return_value = {}
            return page

        self.assertEqual(booking._extract_job_quotes(page_for(ci, co, "所選日期沒有可供預訂的住宿"), job)[2], "EMPTY")
        self.assertEqual(booking._extract_job_quotes(page_for(ci, co, "Hotels"), job)[2], "ERROR")
        self.assertEqual(booking._extract_job_quotes(page_for("2026-12-24", "2026-12-25", "所選日期沒有可供預訂的住宿"), job)[2], "ERROR")
        challenged = page_for(ci, co, "")
        challenged.url = "https://www.google.com/sorry/index"
        self.assertEqual(booking._extract_job_quotes(challenged, job)[2], "BLOCKED_CAPTCHA")

    def test_each_region_date_job_is_independently_required(self):
        for adapter in (booking, jalan):
            today = "2026-12-11"
            jobs = adapter.required_search_keys(today)
            self.assertGreaterEqual(len(jobs), 20)
            report = make_report(jobs, [(j, "EMPTY") for j in jobs[:-1]])
            self.assertFalse(verify_report(report, jobs))
            complete = make_report(jobs, [(j, "EMPTY") for j in jobs])
            self.assertTrue(verify_report(complete, jobs))


if __name__ == "__main__":
    unittest.main()
