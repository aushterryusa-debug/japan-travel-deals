---
trigger: always_on
description: Permanent live booking, routing, OTA tiering, photo deduplication, and 4x daily refresh audit rules for Japan Family Travel Deals (2A+2C).
---

# Live Booking & Anti-Slop Audit Rules (2A+2C Family Deals)

## 1. Flight Data Sources & OTA Whitelist (`Flight 1+2`)
- **Source 1 (`Google Flights HK`)**: Query `https://www.google.com/travel/flights?hl=zh-HK&curr=HKD&q=...` for `2位成人 2位兒童` using Chinese city/airport names (`香港 去 小松`, `香港 去 富山`, `香港 去 名古屋`, etc.) across all 11 Japan airports: `HND, NRT, NGO, KIX, KMQ, TOY, FUK, OKA, CTS, TAK, SDJ`.
- **Source 2 (`Kayak HK` Official & Tier-1 Only)**: Iterate `bookingOptions` and accept **ONLY**:
  - Official Airline direct (`isAirline == True` or official airline `providerCode`), OR
  - Tier-1 OTAs: `Trip.com`, `Expedia`, `Booking.com`, `Agoda`.
- **100% Hard Ban on Tier-3 Junk OTAs**: `0` deals allowed from `Kiwi.com`, `iWofly`, `Gotogate`, `Jetabroad`, `Mytrip`, `HOPEGOO`, `eDreams`, or virtual interline split-booking brokers.
- **Official Direct URL Mandatory**: Every flight deal must populate `official_airline_url` pointing to the verified official airline website (`cathaypacific.com`, `hkexpress.com`, `greaterbay-airlines.com`, `hongkongairlines.com`, `china-airlines.com`, `evaair.com`, `starlux-airlines.com`, `koreanair.com`, `flyasiana.com`, `jal.co.jp`, `ana.co.jp`, `flypeach.com`, `jetstar.com`, `tigerairtw.com`) alongside `google_flights_url` and `booking_url`.
- **Zero CAPTCHA Bypass**: Never solve, click through, wait out, or bypass anti-bot/CAPTCHA gates. When Kayak HK enters CAPTCHA cooldown, cleanly fall back to live Google Flights HK deals without failing or polluting `data/flights_deals.json`.

## 2. Locked Flight Routing, Transit & School-Safe Rules
- **Zero Mainland China & Zero Manila / SE Asia Detours**:
  - Hard-ban carriers (both marketing and operating): `MU, FM, CA, CZ, MF, ZH, 3U, HO, 9C, SC, TV, 5J, PR, TR, SQ, TG, VN, AK, VZ, SL`.
  - Hard-ban layover airports: `PVG, SHA, PEK, PKX, CAN, SZX, XMN, TFU, CTU, HGH, NKG, TAO, MNL, CEB, CRK, BKK, DMK, SIN, HAN, SGN, KUL`.
- **Korea Transit (`ICN`)**:
  - Same-airport `ICN` transit only (`0` `ICN<->GMP` airport swaps).
  - Layover duration strictly `75..300` minutes (`1h15m - 5h00m`), non-overnight, and competitively priced (cheaper than same-window direct or serving regional hubs `KMQ, TOY, SDJ, CTS, TAK`).
- **Taiwan Transit Dual Mode (`TPE, TSA, KHH, RMQ`)**:
  - `<= 360` minutes: `transit_category = "short_transit"`, `taiwan_sleepover = False`.
  - `> 360` minutes (`361..1680` minutes / `6h - 28h` single-ticket overnight in Taiwan or 1-night Taiwan sleepover split): `transit_category = "taiwan_overnight"`, `taiwan_sleepover = True`, `long_layover_trap = False` (zero `-35pt` penalty), and `school_safe_arrival = True` & `school_safe_jan3 = True` whenever final HKG arrival date is `<= "2027-01-03"` (or `<= return_date` for off-peak windows).
- **Carrier Coverage & Codeshare Truth**:
  - Retain best fares per `(hub, carrier, transit_category)` across eligible carriers (`CX, UO, HB, HX, CI, BR, JX, KE, OZ, JL, NH, MM, GK, IT`).
  - `CX5000-5999` flights operated by HK Express must be labeled `國泰聯營 (HK Express 執飛)` with `is_codeshare = True` and `baggage_included = False` unless explicitly verified as included.
  - Any Xmas return landing in HKG on `2027-01-04` (`+1日`) must set `school_safe_jan3 = False` and `school_safe_arrival = False`.

## 3. Hotel 7-Source Parity & Zero-Duplicate Photo Gate
- **All 7 Hotel Sources**: Integrate `Rakuten Travel JP`, `JTB Japan`, `Jalan.net`, `Ikyu.com`, `公式HP (official_website_url)`, `Google Hotels (google_hotels_url)`, and `Booking.com` with `0` sold-out Xmas ghosts and `0` JPY/HKD/package math drift.
- **Zero-Duplicate Photo Invariant**:
  - `0` primary `photo_url` or normalized gallery `photos[]` URL shared between any two distinct canonical hotels.
  - `0` primary `photo_url` or normalized gallery `photos[]` URL shared between any two attraction/Yuru Camp spots, and `0` overlap between hotel photos and spot photos.
  - `100%` of photo URLs must return `HTTP 200` with `Content-Type: image/*` and body size `>= 3000` bytes.

## 4. Schedule, Code Hygiene & Live Chromium Audit
- **4x Daily Scheduled Refresh**: Run silently at `06:00, 10:00, 14:00, 19:00` HKT (`CRON_TZ=Asia/Hong_Kong 0 6,10,14,19 * * *`) with no manual refresh/rescrape buttons or `127.0.0.1:8765` polling in the UI.
- **Static & Accessibility Gate**: `aislop` score must equal `100/100` (`0` errors, `0` warnings), `0` `U+2014` em dashes repo-wide, WCAG contrast `>= 4.5:1`, and real-Chromium (`headless=False`) cross-verification of at least 12 live flights, 10 live hotels, and 20 rendered photos before Firebase Hosting deployment.
