# Japan Family Travel Deals (HKG Origin, 2A+2C)

Live travel deal scanner, Rakuten coupon verification proof, and offline decision dashboard for a family of 2 adults and 2 children (ages 10 and 7) departing HKG between `2026-11-24` and `2027-02-21`.

## Quick Start (Zero Terminal Input)

- **Live WebApp (Firebase Hosting)**: https://japan-family-deals-hk.web.app (or double-click [OPEN_WEBAPP.bat](OPEN_WEBAPP.bat))
- Double-click [OPEN_DASHBOARD.bat](OPEN_DASHBOARD.bat) to open [dashboard/index.html](dashboard/index.html) offline via `file:///` with zero CORS errors.
- Double-click [RUN_SCAN.bat](RUN_SCAN.bat) to refresh flights and hotels, build the dashboard, then publish the complete candidate to Firebase. The launcher needs Python, Playwright Chromium, and an authenticated Firebase CLI or npx.
- Use [RUN_HOURLY_REFRESH.bat](RUN_HOURLY_REFRESH.bat) for hourly flight refreshes. Hotel refreshes are eligible at 06:00, 10:00, 14:00 and 19:00 HKT. These launchers do not register Windows scheduled tasks.
- To review before publishing, run `python -m scrapers.daily_refresh --fast-hourly --no-deploy` and inspect `public/`. Run `python -m scrapers.daily_refresh --bundle-digest` after review, then `python -m scrapers.daily_refresh --publish-validated SHA256` with that digest and an authenticated Firebase CLI. The command publishes the exact reviewed bytes without re-scraping, and refuses stale or incomplete flight snapshots. Check CLI access with `firebase projects:list --non-interactive`.

## Data Coverage & Methodology

- **Party and origin**: 2 adults + 2 children (ages 10 and 7), departing HKG, targeting `2026-11-24` to `2027-02-21`.
- **Live FX rate**: `1 JPY = 0.04937 HKD` fetched via `scrapers/config.py` (`https://open.er-api.com/v6/latest/JPY`, timestamp `Mon, 23 Nov 2026 00:02:32 +0000`).
- **Flights (`data/flights_deals.json`)**: 54 live 4-pax HKD deals across `round_trip` (30), `split_mixed_airline` (14), and `split_open_jaw` (10) from Kayak HK, Cheapflights HK, and Google Flights (Skyscanner HK marked `BLOCKED_CAPTCHA` without bypass).
- **Checked-baggage policy**: Base fares and FSC baggage inclusion reflect live-scraped quotes. LCC and excluded-bag 2x20kg family add-on fees are clearly labeled published standard estimates from `CARRIER_BAGGAGE_ESTIMATES` in `scrapers/config.py`.
- **Rakuten coupon proof (`data/rakuten_coupon_test.json`)**: Tested `titiger2026` and `TITIGER2026` across HK, TW, and JP locales. Status is `INVALID_OR_EXPIRED` (rejected at HK checkout step1 and JP RaCoupon inputcode, which requires 14 or 16 characters; positive controls `VISAGLOBAL8`, `VISAGLOBAL5`, and `CITI26` passed on the same checkout form). Evidence screenshots live in `reports/evidence/`, alongside 9 verified active alternative coupons.
- **Hotels (`data/hotels_deals.json`)**: 22 live 2A+2C family stays across Tokyo, Osaka, Kyoto, Fukuoka, Sapporo, and Okinawa (Naha) from Rakuten Travel JP with Google Hotels OTA benchmarks (Agoda and Trip.com direct marked `BLOCKED_CAPTCHA`).
- **Package cross-matching (`analysis/value_ranker.py`)**: Matches flight hubs (`NRT`/`HND` for Tokyo, `KIX` for Osaka/Kyoto, `FUK` for Fukuoka, `CTS` for Sapporo, `OKA` for Okinawa) and compatible date windows into 91 ranked packages in `data/matched_packages.json`, explicitly recording `exact_overlap`, `contained_stay`, `partial_overlap`, or `nearest_window_offset` with exact `date_gap_days` and `date_alignment_note`.

## Dashboard Design & Quality Verification

- **Design Read**: Family Japan trip-planning workbench (2 adults + 2 children ages 10 and 7, departing HKG) for Hong Kong family travel planners, in a warm Japanese travel-desk editorial-utility light style, dial `ENERGY 2 / RHYTHM 2 / MOTION 1`.
- **Anti-slop checks**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,scrapers" --json`
  - `python .antislop/skills/antislop-human/contrast-check.py "<fg>" "<bg>"`
- **Project files**:
  - `analysis/value_ranker.py`: Cross-matcher and offline JS bundle generator
  - `data/matched_packages.json`: Ranked flight + hotel family package data
  - `dashboard/index.html`, `dashboard/styles.css`, `dashboard/app.js`, `dashboard/data_bundle.js`: Offline-ready HTML/CSS/JS travel desk
  - `OPEN_DASHBOARD.bat`, `RUN_SCAN.bat`: Windows one-click launchers
