import json
import os
import shutil
import unittest
from datetime import datetime, timedelta, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from analysis.dashboard_builder import write_standalone_html
from analysis.legacy_snapshot import ROOT, reference_payload, render_reference_page

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:
    sync_playwright = None


CHROMIUM = os.environ.get("CHROMIUM_PATH") or shutil.which("chromium")
FIXTURE_URL = "http://127.0.0.1:38765/"
FIXTURE_NOW = datetime(2026, 12, 11, 16, 0, tzinfo=timezone.utc)


def flight_record(number, minutes, *, arrival="2027-01-03", stale=False, unknown_bag=False):
    departure = datetime(2027, 1, 3, 12, tzinfo=timezone.utc)
    transfer_start = departure - timedelta(minutes=minutes)
    stamp = FIXTURE_NOW - timedelta(hours=14, seconds=1 if stale else -60)
    return {
        "deal_id": number, "flight_integrity_version": 2, "scraped_at": stamp.isoformat(),
        "party": {"adults": 2, "children": 2, "child_ages": [10, 7]},
        "origin": "HKG", "outbound_dest": "KIX", "return_origin": "KIX", "nights": 11,
        "outbound_date": "2026-12-23", "outbound_arrival_date": "2026-12-23",
        "return_date": transfer_start.date().isoformat(), "return_arrival_date": arrival,
        "outbound_dep_time": "13:00", "outbound_arr_time": "17:00", "outbound_duration": "3h",
        "return_dep_time": "08:00", "return_arr_time": "14:00",
        "return_duration": f"{minutes + 180}m",
        "outbound_airline": "China Airlines", "return_airline": "China Airlines",
        "outbound_flight_numbers": number, "return_flight_numbers": "CI310+CI876",
        "outbound_stops": 0, "return_stops": 1, "return_layover_airports": ["TPE"],
        "outbound_layover_airports": [], "trip_type": "split_mixed_airline",
        "transit_category": "taiwan_overnight" if minutes > 1080 else "short_transit",
        "school_safe_arrival": arrival == "2027-01-03", "school_safe_jan3": arrival == "2027-01-03",
        "taiwan_transfers": [{
            "airport": "TPE", "direction": "return", "minutes": minutes,
            "arrival_date": transfer_start.date().isoformat(), "arrival_time": transfer_start.strftime("%H:%M"),
            "departure_date": departure.date().isoformat(), "departure_time": departure.strftime("%H:%M"),
        }],
        "booking_type": "separate_tickets", "booking_tickets": [{
            "origin": "HKG", "destination": "KIX", "departure_date": "2026-12-23",
            "flight_numbers": number, "url": "https://example.com/first", "url_kind": "booking",
        }, {
            "origin": "KIX", "destination": "HKG", "departure_date": transfer_start.date().isoformat(),
            "flight_numbers": "CI310+CI876", "url": "https://example.com/second", "url_kind": "booking",
        }],
        "baggage_status": "unknown" if unknown_bag else "included", "baggage_cost_known": not unknown_bag,
        "est_family_baggage_addon_hkd": 0, "total_4pax_base_hkd": 12000,
        "true_total_4pax_hkd": None if unknown_bag else 12000,
        "all_in_total_4pax_hkd": None if unknown_bag else 12000,
        "source_name": "Local test fixture", "deep_value_score": 80, "benchmark_4pax_hkd": 18000,
    }


def waiting_html(rows):
    data = reference_payload({
        "generated_at": FIXTURE_NOW.isoformat(), "fx_rate": 0.0485, "flights": rows,
        "hotels": [], "map_regions": [], "yuru_camp_spots": [],
    }, "fixture-only")
    return render_reference_page(ROOT, data, json.dumps(data, ensure_ascii=False))


def production_html(rows, hotels=None):
    matched = {"generated_at": FIXTURE_NOW.isoformat(), "fx": {"jpy_to_hkd": 0.0485}, "packages": []}
    bundle = {"flights": {"deals": rows, "scrape_timestamp": FIXTURE_NOW.isoformat()},
              "hotels": {"deals": hotels or []}, "rakuten_coupon_test": {}}
    with TemporaryDirectory() as folder:
        workspace = Path(folder)
        shutil.copytree(ROOT / "dashboard", workspace / "dashboard")
        (workspace / "vendor").mkdir()
        shutil.copytree(ROOT / "vendor" / "leaflet", workspace / "vendor" / "leaflet")
        write_standalone_html(workspace, matched, bundle)
        return (workspace / "public" / "index.html").read_text(encoding="utf-8")


class FixtureHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return None


@unittest.skipUnless(sync_playwright and CHROMIUM, "Requires Python Playwright and Chromium")
class BrowserReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(executable_path=CHROMIUM, headless=not os.environ.get("DISPLAY"))
        cls.addClassCleanup(cls.playwright.stop)
        cls.addClassCleanup(cls.browser.close)

    def open_page(self, html, width, *, javascript=True):
        context = self.browser.new_context(viewport={"width": width, "height": 900}, service_workers="block",
                                           java_script_enabled=javascript, reduced_motion="reduce")
        self.addCleanup(context.close)
        page = context.new_page()
        page.set_default_timeout(4500)
        if javascript:
            page.clock.install(time=FIXTURE_NOW)
        errors = []
        page.on("pageerror", lambda error: errors.append(error.stack or str(error)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        context.route("**/*", lambda route: route.fulfill(status=200, content_type="text/html", body=html)
                      if route.request.url == FIXTURE_URL else route.fulfill(status=204, body=""))
        page.goto(FIXTURE_URL)
        page.locator('label[for="tab-flights"]').click()
        self.addCleanup(self.assertEqual, errors, [])
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        return page

    def test_fixture_date_taiwan_buckets_and_expiry(self):
        rows = [flight_record("CI211", 180), flight_record("CI212", 240), flight_record("CI213", 1140),
                flight_record("CI214", 1201), flight_record("CI215", 180, stale=True),
                flight_record("CI216", 180, arrival="2027-01-04"), flight_record("CI217", 180, unknown_bag=True),
                {**flight_record("CI218", 180), "period_tag": "xmas_23dec_03jan", "outbound_date": "2026-12-22"}]
        html = production_html(rows)
        for width in (390, 768, 1440):
            with self.subTest(width=width):
                page = self.open_page(html, width)
                page.locator("#flt-period").select_option("XMAS_03")
                grid = page.locator("#flights-grid")
                expect(grid).to_contain_text("CI211")
                expect(grid).to_contain_text("CI213")
                for unavailable in ("CI212", "CI214", "CI215", "CI216", "CI217", "CI218"):
                    expect(grid).not_to_contain_text(unavailable)
                disclosure = page.locator('[aria-controls="flights-grid"][aria-expanded="false"]')
                self.assertGreaterEqual(disclosure.bounding_box()["height"], 44)
                disclosure.focus()
                disclosure.press("Enter")
                expect(grid).to_contain_text("CI212")
                expect(grid).not_to_contain_text("CI214")
                expect(page.locator('[aria-controls="flights-grid"][aria-expanded="true"]')).to_be_focused()
                page.locator('[aria-controls="flights-grid"][aria-expanded="true"]').click()
                expect(grid).not_to_contain_text("CI212")
                page.locator('[aria-controls="flights-grid"][aria-expanded="false"]').click()
                page.locator("#flt-stops").select_option("TAIWAN_FAST")
                expect(grid).to_contain_text("CI211")
                expect(grid).not_to_contain_text("CI212")
                expect(grid).not_to_contain_text("CI213")
                page.locator("#flt-stops").select_option("TAIWAN_PLAY")
                expect(grid).to_contain_text("CI213")
                expect(grid).not_to_contain_text("CI211")
                expect(grid).not_to_contain_text("CI214")
                page.locator("#flt-stops").select_option("TAIWAN_ALL")
                expect(grid).to_contain_text("CI212")
                expect(grid).not_to_contain_text("CI214")
                page.locator("#flt-type").select_option("round_trip")
                expect(grid.locator("article")).to_have_count(0)
                page.locator("#flt-type").select_option("split_mixed_airline")
                page.locator("#flt-airline").select_option("CI")
                page.locator("#flt-sort").select_option("value")
                page.locator('#flt-city-chips [data-hub="TYO"]').click()
                expect(grid.locator("article")).to_have_count(0)
                page.locator('#flt-city-chips [data-hub="KIX"]').click()
                expect(grid).to_contain_text("CI211")
                page.locator("#flt-school-safe").uncheck()
                expect(grid).not_to_contain_text("CI216")
                page.locator("#flt-period").select_option("ALL")
                expect(grid).to_contain_text("CI216")
                page.locator("#flt-school-safe").check()
                expect(grid).not_to_contain_text("CI216")
                page.locator("#flt-period").select_option("XMAS_03")
                page.locator("#global-bag-toggle").uncheck()
                expect(grid).not_to_contain_text("CI217")
                page.locator("#global-bag-toggle").check()
                expect(grid).not_to_contain_text("CI217")
                page.get_by_role("button", name="取消預算上限", exact=False).click()
                expect(grid).to_contain_text("CI217")
                unknown = grid.locator("article").filter(has_text="CI217")
                expect(unknown).to_contain_text("未有報價")
                expect(unknown).not_to_contain_text("HK$0")
                expect(grid.locator('a[href="https://example.com/first"]').first).to_contain_text("2026-12-23")
                page.locator('#flt-city-chips [data-hub="TYO"]').click()
                page.locator("#flt-reset").click()
                expect(page.locator("#flt-budget")).to_have_value("17000")
                expect(page.locator("#flt-school-safe")).to_be_checked()
                expect(grid).not_to_contain_text("CI217")
                expect(grid).not_to_contain_text("CI212")
                page.clock.fast_forward(61_000)
                expect(grid).not_to_contain_text("CI211")
                expect(grid.locator("a")).to_have_count(0)

    def test_flight_pagination_on_phone_and_desktop(self):
        html = production_html([flight_record(f"CI{300+i}", 180) for i in range(61)])
        for width in (390, 1440):
            with self.subTest(width=width):
                page = self.open_page(html, width)
                cards = page.locator("#flights-grid article")
                expect(cards).to_have_count(60)
                page.locator("#flt-more-btn").click()
                expect(cards).to_have_count(61)
                page.locator("#flt-type").select_option("split_mixed_airline")
                expect(cards).to_have_count(60)
                page.locator("#flt-all-btn").click()
                expect(cards).to_have_count(61)
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_planner_separate_hotel_dates_manual_quote_and_expiry(self):
        def hotel(deal_id, name, ci, co, amount, nights):
            return {"deal_id": deal_id, "canonical_id": deal_id, "hotel_name": name, "city": "Osaka",
                    "rating": 4.5, "review_count": 10, "room_type": "Family room", "stay_type": "city",
                    "primary_source": "Booking.com", "checkin": ci, "checkout": co, "nights": nights,
                    "post_coupon_total_hkd": amount, "per_night_hkd": amount / nights,
                    "hotel_price_basis": "stay_total", "hotel_quote_total_hkd": amount,
                    "booking_url": f"https://www.booking.com/hotel/jp/{deal_id}.html",
                    "scraped_at": (FIXTURE_NOW - timedelta(hours=14) + timedelta(minutes=1)).isoformat()}

        hotels = [
            hotel("hotel-a", "Fixture hotel A", "2026-12-23", "2026-12-26", 3600, 3),
            hotel("hotel-b", "Fixture hotel B", "2026-12-27", "2027-01-01", 5000, 5),
            {**hotel("hotel-nightly", "Fixture nightly only", "2026-12-26", "2026-12-27", 733, 1),
             "hotel_price_basis": "nightly", "hotel_quote_total_hkd": None},
        ]
        html = production_html([flight_record("CI213", 1140)], hotels)
        for width in (390, 768, 1440):
            with self.subTest(width=width):
                self.assert_planner_workflow(self.open_page(html, width))

    def assert_planner_workflow(self, page):
        page.locator('label[for="tab-puzzle"]').click()
        panel = page.locator("#panel-puzzle")
        subtotal = panel.locator(".pz-cov-head")
        expect(subtotal).not_to_contain_text("HK$0")
        page.locator("#pz-flight-select").select_option("CI213")
        expect(panel).to_contain_text("日本住宿 2026-12-23 至 2027-01-02")
        expect(subtotal).to_contain_text("HK$12,000")
        panel.get_by_role("button", name="到酒店頁揀住宿").click()
        cards = page.locator("#hotels-grid article")
        nightly = cards.filter(has_text="Fixture nightly only")
        expect(nightly).to_contain_text("暫無有效報價")
        expect(nightly).not_to_contain_text("HK$733")
        for name in ("Fixture hotel A", "Fixture hotel B"):
            cards.filter(has_text=name).get_by_role("button", name="加入行程拼圖", exact=False).click()
        page.get_by_role("button", name="打開拼圖").click()
        expect(panel).to_contain_text("已安排 8/10 晚")
        expect(panel).to_contain_text("尚欠 2 晚")
        expect(subtotal).to_contain_text("HK$20,600")
        panel.get_by_role("button", name="加入自訂住宿").click()
        expect(page.locator("#pz-ci-2")).to_have_value("2026-12-26")
        expect(page.locator("#pz-co-2")).to_have_value("2026-12-27")
        page.locator("#pz-co-2").fill("2026-12-28")
        page.locator("#pz-price-2").fill("1000")
        panel.get_by_role("heading", name="自訂住宿").click()
        expect(panel).to_contain_text("有 1 晚重疊")
        expect(panel).to_contain_text("已安排 9/10 晚")
        expect(subtotal).to_contain_text("HK$21,600")
        page.locator("#pz-status-1").select_option("backup")
        expect(panel).not_to_contain_text("重疊：")
        expect(subtotal).to_contain_text("HK$16,600")
        page.locator("#pz-status-1").select_option("planned")
        page.locator("#pz-co-1").fill("2027-01-03")
        expect(panel).to_contain_text("有 1 個住宿晚數不在日本行程內")
        expect(panel.locator(".pz-stop-card").filter(has_text="Fixture hotel B")).to_contain_text("未有適用報價")
        expect(subtotal).to_contain_text("HK$16,600")
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        page.clock.fast_forward(61_000)
        expect(panel).to_contain_text("原選機票報價已失效")
        expect(subtotal).to_contain_text("HK$1,000")
        for value in ("HK$12,000", "HK$3,600", "HK$0"):
            expect(subtotal).not_to_contain_text(value)

    def test_legacy_snapshot_cannot_display_flight_prices(self):
        page = self.open_page(waiting_html([flight_record("CI211", 180)]), 390)
        page.locator("#flt-budget").select_option("ALL")
        expect(page.locator("#flights-grid a")).to_have_count(0)
        expect(page.locator("#flights-grid")).not_to_contain_text("12,000")
        expect(page.locator("#freshness-badge")).to_contain_text("等候完整報價更新")

    def test_static_html_cannot_display_unexpired_looking_prices(self):
        page = self.open_page(production_html([flight_record("CI211", 180)]), 1440, javascript=False)
        expect(page.locator("#flights-grid a")).to_have_count(0)
        expect(page.locator("#flights-grid")).not_to_contain_text("12,000")
        expect(page.locator("#flights-grid")).to_contain_text("請啟用 JavaScript 檢查報價時效")

    def test_worker_drops_old_quote_cache_and_uses_price_free_offline_page(self):
        with TemporaryDirectory() as folder:
            workspace = Path(folder)
            for name in ("sw.js", "manifest.webmanifest", "icon.svg"):
                shutil.copyfile(ROOT / "public" / name, workspace / name)
            (workspace / "index.html").write_text(waiting_html([]), encoding="utf-8")
            (workspace / "seed.html").write_text("<!doctype html><title>Cache test</title>", encoding="utf-8")
            with ThreadingHTTPServer(("127.0.0.1", 0), partial(FixtureHandler, directory=folder)) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    self.assert_worker_offline_behavior(f"http://127.0.0.1:{server.server_port}")
                finally:
                    server.shutdown()
                    thread.join(timeout=5)

    def assert_worker_offline_behavior(self, base_url):
        context = self.browser.new_context()
        self.addCleanup(context.close)
        page = context.new_page()
        page.goto(f"{base_url}/seed.html")
        page.evaluate("""async () => {
            const cache = await caches.open('jp-family-deals-v2');
            await cache.put('/index.html', new Response('expired offer', {headers: {'Content-Type': 'text/html'}}));
        }""")
        page.goto(base_url)
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        self.assertEqual(page.evaluate("caches.keys()"), ["jp-family-deals-static-v3"])
        context.set_offline(True)
        page.reload()
        expect(page.get_by_role("heading", name="目前離線")).to_be_visible()
        expect(page.locator("body")).not_to_contain_text("expired offer")
