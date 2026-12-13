# Anti-Slop Delivery Gate Report (japan-travel-deals)

- **Verdict**: **PASS**
- **Active Mode**: `during` (declared in `AGENTS.md`, enforced across Wave 1 and Wave 2, verified before final delivery)
- **Audit Timestamp**: `2026-11-23T06:24:00Z` (`2026-11-23 14:24 +08:00`)
- **Vendored Reference Commits**:
  - `vendor/anti-slop` (`miqdadbadjuber/anti-slop`): `7f6a03df2931c12cb244dc4ab14ee4866b0ac2ba`
  - `vendor/aislop` (`scanaislop/aislop`): `8f39dbab907d0f41c9f0e259c6718bb739e45885`
- **Playwright Chromium Runtime**: `C:\Users\User\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe` against `file:///C:/Users/User/.gemini/antigravity/scratch/japan-travel-deals/dashboard/index.html`

---

## 1. Block 1: Hard Gate (Absolute)

Every Hard Gate check below was audited after the final edit to `dashboard/styles.css` and `dashboard/app.js` and passes with zero exceptions.

| Rule | Status | Verification Evidence |
|---|---|---|
| **R-02** (No em dashes) | **PASS** | Repo-wide Python scan for U+2014 across `AGENTS.md`, `README.md`, `OPEN_DASHBOARD.bat`, `RUN_SCAN.bat`, `scrapers/*.py`, `analysis/*.py`, `dashboard/*`, `data/*.json`, and `reports/ANTI_SLOP_GATE.md` returned `0` hits. |
| **R-03** (Mobile responsiveness) | **PASS** | Playwright verified `documentElement.scrollWidth <= window.innerWidth` at `1440x900` (`1440/1440`), `768x1024` (`768/768`), and `390x844` (`390/390`). Zero clipped elements, zero overlapping mobile tap targets, and all visible interactive controls measure `>= 44px` in width and height. |
| **R-17** (Real data & numbers) | **PASS** | All flight fares (54 deals), hotel rates (22 deals), matched combos (91 packages), FX (`1 JPY = 0.04937 HKD` from `open.er-api.com`), and coupon results come from scraped JSONs. LCC checked baggage add-ons are explicitly labeled as published standard fee estimates from `CARRIER_BAGGAGE_ESTIMATES`. |
| **R-18** (No fake testimonials) | **PASS** | Zero testimonials, avatars, or fabricated customer quotes appear in `dashboard/index.html`, `dashboard/app.js`, or `README.md`. Hotel ratings/counts come directly from Rakuten Travel JP records (`data/hotels_deals.json`). |
| **R-23** (Visual assets & confirmation) | **PASS** | No unrequested logos, avatars, or decorative illustrations were generated. Visual media consists solely of the 5 real Rakuten verification screenshots in `reports/evidence/`. |
| **R-24** (Real navigation destinations) | **PASS** | Every nav link (`#matched-section`, `#flights-section`, `#rakuten-section`, `#hotels-section`) targets an existing `<section id>` in `dashboard/index.html` and scrolls cleanly when clicked. |
| **R-25** (WCAG AA contrast) | **PASS** | Verified 25+ text, UI border, focus ring, hover/active state, and SVG chart color pairs via `python .antislop/skills/antislop-human/contrast-check.py`. Normal text minimum is `5.02:1` (`#B9381F` on `#FCECE8`, `>= 4.5:1`), and non-text UI border minimum is `3.93:1` (`#6E747C` on `#EFEAE0`, `>= 3.0:1`). |
| **R-26** (Functional interactive elements) | **PASS** | Every button, `<select>`, checkbox toggle, nav link, evidence thumbnail, modal close button, and external booking link has working behavior (verified in Playwright click-through below). |
| **R-27** (Empty, Loading, Error states) | **PASS** | `#app-loading` renders initial load status; `#app-error` + `#retry-load-btn` verified in Playwright by aborting `data_bundle.js` (shows cause and next step); `#matched-empty`, `#flights-empty`, and `#hotels-empty` each explain why and provide working reset buttons. |
| **R-28** (No irrelevant FAQ) | **PASS** | No generic template FAQ section exists in the dashboard. |
| **R-32** (Keyboard accessibility) | **PASS** | Verified `Tab` navigation reaches `.skip-link`, buttons, links, and selects with visible `3px solid #B9381F` `:focus-visible` ring (`5.24:1` on canvas); `Escape` closes `#evidence-modal` and restores focus to the triggering `.evidence-thumb` button. |
| **R-33** (No external CSS/HTML patching scripts) | **PASS** | Inspected all Python/JS/BAT files; zero string-replacement patching scripts exist. Features live directly in `dashboard/index.html`, `dashboard/styles.css`, and `dashboard/app.js`. |
| **R-34** (All shipped themes work) | **PASS** | Ships a single editorial-utility light travel-desk theme (`#F7F4EE` / `#FFFFFF` / `#EFEAE0`) suited for daylight family trip comparison; verified across all sections and states. |
| **R-35** (Verified built UI + element click-through) | **PASS** | Ran `python -m analysis.value_ranker` (exit 0) and executed full Playwright Chromium click-through at `1440x900`, `768x1024`, and `390x844` with `0` `console.error` and `0` `pageerror` events (see Element-by-Element Evidence in Section 6). |
| **R-36** (No fabricated claims) | **PASS** | Zero invented SLA, security, savings, or speed claims; `titiger2026` is reported as `INVALID_OR_EXPIRED` and negative hotel benchmark savings (where Google Hotels OTAs beat Rakuten) are displayed honestly. |
| **R-37** (Design direction declared) | **PASS** | Design Read and `ENERGY 2 / RHYTHM 2 / MOTION 1` dials are explicitly declared in `dashboard/styles.css` (lines 2-4) and `README.md` (line 22). |
| **R-38** (Real content or honest placeholder) | **PASS** | Every displayed card, table row, badge, and chart bar renders real scraped data from `dashboard/data_bundle.js` (`data/*.json`), with zero filler names or mock rows. |
| **R-39** (Accessible semantics & affordances) | **PASS** | `<html lang="en">`, unique `<title>`, `<header>`, `<nav>`, `<main>`, `<footer>`, single `<h1>`, no skipped heading levels, unrestricted zoom viewport, `cursor: pointer` base layer + `:disabled { cursor: not-allowed }`, native `<button>`/`<a>`/`<select>`/`<dialog>`, visible `<label for>`, distinct `:hover`/`:active` states on all controls, and `prefers-reduced-motion: reduce` media query. |
| **R-40** (Performance mechanisms) | **PASS** | All `<img>` elements (`#evidence-gallery img` and `#modal-img`) include explicit `width="1440" height="900"` and `aspect-ratio: 16 / 10`; scripts use `defer` with zero third-party blocking scripts in `<head>`. Core Web Vitals field metrics (LCP/INP/CLS) were not measured. |

---

## 2. Block 2: Purpose-Gate (Techniques and Written Reasons)

All Purpose-Gate techniques were checked against `dashboard/styles.css` and rendered DOM output (`R-31` compliant).

| Rule | Status | Written Justification / Audit Note |
|---|---|---|
| **R-01** (Color & gradients) | **PASS** | No generic blue-purple gradients, neon glows, or radial orbs are used. Flat editorial surfaces separate card, recessed ledger, and canvas planes. |
| **R-04** (Icons) | **PASS** | Zero Lucide library icons, zero AI sparkles/orbs, and zero decorative emoji are used; concise text labels carry meaning cleanly. |
| **R-06** (Typography) | **PASS** | Georgia serif headings provide dispatch hierarchy, system sans with `tabular-nums` aligns multi-currency numbers without webfont latency, and `ui-monospace` is restricted to `deal_id`, verbatim UI error quotes, and coupon codes. |
| **R-07** (Background) | **PASS** | Solid warm washi canvas (`#F7F4EE`) and white cards (`#FFFFFF`) avoid blueprint/dot/grid noise. |
| **R-08** (Button arrows) | **PASS** | Zero decorative `->` or diagonal arrow glyphs on buttons; button text names the exact booking/filter action. |
| **R-09** (Badges) | **PASS** | No H1 eyebrow pill or glowing capsule badges. Rectangular `2px` status chips (`.status-chip`, `.tag`, `.score-stamp`) mark real scrape status, date-overlap status, baggage inclusion, or package score. |
| **R-10** (Glassmorphism) | **PASS** | Zero `backdrop-filter` blur surfaces used; hierarchy relies on opaque contrast and hairline borders. |
| **R-12** (Shadow) | **PASS** | Zero stacked soft shadows (`box-shadow` avoided); `#evidence-modal` uses native top-layer `::backdrop` dimming while cards sit grounded with `1px` borders. |
| **R-13** (Glow) | **PASS** | Zero glowing cards, buttons, or badges. |
| **R-14** (Feature cards) | **PASS** | Section cards vary deliberately by function: asymmetric 2-column `.featured-dispatch` focal card, 3-column package/hotel grids, SVG bar chart + 2-column flight cards, and Rakuten proof + screenshot gallery + coupon table. |
| **R-19** (Animations) | **PASS** | Matches `MOTION 1`: hover/focus color transitions (`140ms ease`) only, zero loops/floating/bounce, disabled under `prefers-reduced-motion: reduce`. |
| **R-22** (Illustrations) | **PASS** | Zero Undraw/Storyset/3D blob illustrations; uses real Playwright verification PNGs in `reports/evidence/`. |

---

## 3. Block 3: Liveliness (Dials & Levers)

- **Declared Design Read**: *Reading this as: family Japan trip-planning workbench for Hong Kong family travel planners (2 adults + 2 children ages 10 and 7, departing HKG), in a warm Japanese travel-desk editorial-utility light style, dial `ENERGY 2 / RHYTHM 2 / MOTION 1`.*
- **Dials consistency**: **PASS**. Measured utility presentation (`ENERGY 2`), distinct section compositions across focal dispatch, SVG decision chart, verification proof, and data explorers (`RHYTHM 2`), and hover/focus transitions only (`MOTION 1`).
- **Focal point per screen**: **PASS**. Top-ranked `.featured-dispatch` card anchors above-the-fold view with a `3px` persimmon top rule and recessed pricing ledger; `#flights-decision-svg` anchors the Flights Explorer.
- **Structural whitespace**: **PASS**. `48px` section separation, `24px` container gutters (`14px` mobile), and clear ledger line padding keep dense 4-pax HKD/JPY quotes scannable.
- **One deliberate accent**: **PASS**. Persimmon `#B9381F` is reserved for the featured top border, kicker, `:focus-visible` outline, LCC baggage chart bars, and `BLOCKED_CAPTCHA` / `INVALID_OR_EXPIRED` alerts.
- **Identity motif**: **PASS**. Warm washi paper (`#F7F4EE`), Aizome indigo (`#1E3A5F`) ledger framing, tabular numerals, and sharp `2px` stamp tags create a distinct travel-desk identity.

---

## 4. Block 4: Craftsmanship & Quality Locks

| Lock | Status | Verification Evidence |
|---|---|---|
| **C-1** (Intentionality) | **PASS** | Every palette, font, radius, and chart choice has a written design purpose in `dashboard/styles.css`. |
| **C-2** (Functional completeness) | **PASS** | Zero dead controls; all filters, sorters, currency/baggage toggles, modal previews, reset buttons, and booking links actuate real DOM/navigation changes. |
| **C-3** (Content-driven composition) | **PASS** | Every section answers a concrete family decision; `#flights-decision-svg` poses the explicit question *"Does LCC checked baggage (2x20kg est.) erase the base-fare gap against full-service carriers?"* |
| **C-4** (Resilience) | **PASS** | Verified at `1440x900`, `768x1024`, `390x844`, 200% root font-size (`32px`), empty filter combinations, missing-bundle error state, and keyboard-only navigation. |
| **C-5** (Evidence over claims) | **PASS** | All flight/hotel prices, negative benchmark gaps, `BLOCKED_CAPTCHA` statuses, and `titiger2026` rejections are backed by captured JSON and PNG evidence. |
| **R-05** (Layout structure) | **PASS** | No generic SaaS shell, bento mosaic, fake terminal, 3-column pricing table, or 4-column template footer. |
| **R-11** (Border radius) | **PASS** | Deliberate hierarchy of `2px` stamps/tags, `4px` inputs/buttons, and `6px` section panels (no uniform pill shapes). |
| **R-15** (Specific CTAs) | **PASS** | Action-specific CTAs: `Book round-trip`, `Book outbound leg`, `Book return leg`, `View Rakuten hotel plan`, `Book on Rakuten JP`, `Open offer`, `Reset combo filters`. |
| **R-16** (Zero AI buzzwords) | **PASS** | Regex scan across UI/README/Python source returned `0` hits for buzzwords (`Seamless`, `Revolutionary`, `Unlock`, `Elevate`, `Cutting Edge`, `AI Powered`, `Ultimate`). |
| **R-20** (Visual identity) | **PASS** | Distinct Hong Kong-to-Japan family ledger presentation that remains recognizable without a logo. |
| **R-21** (Theme appropriateness) | **PASS** | Warm daylight paper theme matches multi-table itinerary planning; single-theme choice is explicitly documented in `styles.css`. |
| **R-29** (Color palette discipline) | **PASS** | 2 core colors (`#1E3A5F` indigo, `#1F5E3B` cedar) + 1 deliberate accent (`#B9381F` persimmon) + warm paper/ink neutrals. |
| **R-30** (Not a product clone) | **PASS** | Original editorial travel-desk ledger; does not mimic Linear, Vercel, Stripe, or Notion. |
| **R-31** (Written reasons) | **PASS** | One-line justifications written in `dashboard/styles.css` lines 5-15. |

---

## 5. Data Integrity, Security & Launchers Audit

- **Date window (`2026-11-24`..`2027-02-21`)**: **PASS**. Programmatically verified all 54 flights (`outbound_date`, `return_date`), all 22 hotels (`checkin`, `checkout`), and all 91 matched packages lie strictly inside `2026-11-24..2027-02-21`.
- **2A+2C (ages 10 & 7) & flight trip types**: **PASS**.
  - Flights (`data/flights_deals.json`): 54 live 4-pax HKD deals (`round_trip`: 30, `split_mixed_airline`: 14, `split_open_jaw`: 10) spanning `NRT`, `HND`, `KIX`, `FUK`, `CTS`, `OKA`, `NGO`, `TAK`, `SDJ`. Every deal satisfies `total_4pax_base_hkd + est_family_baggage_addon_hkd == true_total_4pax_hkd` and valid HTTP booking URLs.
  - Hotels (`data/hotels_deals.json`): 22 live Rakuten JP stays across 6 cities (`Sapporo`: 5, `Fukuoka`: 5, `Osaka`: 4, `Kyoto`: 3, `Tokyo`: 3, `Okinawa (Naha)`: 2). All 22 booking URLs carry `f_otona_su=2&f_s1=1&f_s2=1` (2 adults + 2 elementary children) and live Google Hotels 4-pax benchmarks (no fabricated savings; negative diffs such as `-4.0%` or `-80.5%` are reported verbatim).
  - Matched packages (`data/matched_packages.json`): `python -m analysis.value_ranker` exited `0`, producing `91` packages (`11` exact/contained, `58` partial overlap, `22` nearest-window offset) with explicit `date_alignment_note` and `date_gap_days`, and regenerating `dashboard/data_bundle.js`.
- **Rakuten `titiger2026` coupon evidence (`data/rakuten_coupon_test.json`)**: **PASS**. Verified `INVALID_OR_EXPIRED` across HK checkout `step1`, JP RaCoupon `inputcode`, and HK/TW Akamai blocks, with 5 real `1440x900` PNG screenshots in `reports/evidence/` and 9 active alternative coupons.
- **Security & credential hygiene**: **PASS**. Confirmed `C:\Users\User\.gemini\antigravity\brain\449b45d8-58e7-4776-a650-f97373bbfeec\scratch\rakuten_creds.json` is deleted (`exists: False`). Secret scan across project root (`scrapers/`, `analysis/`, `dashboard/`, `data/`, `README.md`) found zero passwords, personal emails, or saved browser storage states.
- **Launchers (`OPEN_DASHBOARD.bat`, `RUN_SCAN.bat`)**: **PASS**. Inspected both files: zero interactive `pause` or `set /p` prompts; `OPEN_DASHBOARD.bat` opens `dashboard\index.html` cleanly, and `RUN_SCAN.bat` chains all three scrapers + `analysis.value_ranker` with `errorlevel` checks before opening `dashboard\index.html`.
- **Git workspace check**: `git status --short` shows expected untracked project folders/files (`AGENTS.md`, `OPEN_DASHBOARD.bat`, `README.md`, `RUN_SCAN.bat`, `.gitignore`, `.antislop/`, `analysis/`, `dashboard/`, `data/`, `reports/`, `scrapers/`, `vendor/`) with zero temporary leak files.

---

## 6. Static Analysis, Contrast & Browser Click-Through Evidence

### 6.1 Deterministic `aislop` Scan (`vendor/aislop`)

- Full repo code scan (`node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports" --json`):
  - **Score**: `100` (`Healthy`)
  - **Files scanned**: `8` (`analysis/value_ranker.py`, `dashboard/index.html`, `dashboard/styles.css`, `dashboard/app.js`, `dashboard/data_bundle.js`, `scrapers/__init__.py`, `scrapers/config.py`, plus `scrapers/*.py`)
  - **Errors**: `0` | **Warnings**: `0` (`code-quality: 0`, `ai-slop: 0`, `security: 0`, `format: 0`, `lint: 0`)
  - Note: `ruff` is not installed on host, so `aislop` Python format/lint sub-checks reported `missingTools: ["ruff"]` while `code-quality`, `ai-slop`, and `security` ran in full.
- `scrapers/` isolated scan (`node vendor/aislop/dist/cli.js scan scrapers --json`): **Score `100`** (`Healthy`, `5` files, `0` errors, `0` warnings).

### 6.2 WCAG Contrast Verification (`.antislop/skills/antislop-human/contrast-check.py`)

| Pair | Hex Values | Ratio | Threshold & Result |
|---|---|---|---|
| Primary ink on washi canvas | `#1A1D21` / `#F7F4EE` | `15.41:1` | Normal (`4.5:1`) **PASS** |
| Primary ink on card surface | `#1A1D21` / `#FFFFFF` | `16.91:1` | Normal (`4.5:1`) **PASS** |
| Primary ink on recessed ledger | `#1A1D21` / `#EFEAE0` | `14.11:1` | Normal (`4.5:1`) **PASS** |
| Muted ink on washi canvas | `#4A5058` / `#F7F4EE` | `7.42:1` | Normal (`4.5:1`) **PASS** |
| Muted ink on card surface | `#4A5058` / `#FFFFFF` | `8.14:1` | Normal (`4.5:1`) **PASS** |
| Muted ink on recessed ledger | `#4A5058` / `#EFEAE0` | `6.79:1` | Normal (`4.5:1`) **PASS** |
| Aizome indigo on surface / indigo-soft | `#1E3A5F` / `#FFFFFF` (`#EBF0F6`) | `11.50:1` (`10.04:1`) | Normal (`4.5:1`) **PASS** |
| White text on indigo button / hover | `#FFFFFF` / `#1E3A5F` (`#152A45`) | `11.50:1` (`14.49:1`) | Normal (`4.5:1`) **PASS** |
| Cedar green on cedar-soft / surface | `#1F5E3B` / `#E8F3EC` (`#FFFFFF`) | `6.78:1` (`7.71:1`) | Normal (`4.5:1`) **PASS** |
| Persimmon accent on accent-soft / surface | `#B9381F` / `#FCECE8` (`#FFFFFF`) | `5.02:1` (`5.76:1`) | Normal (`4.5:1`) **PASS** |
| Focus outline on washi canvas | `#B9381F` / `#F7F4EE` | `5.24:1` | Non-text (`3.0:1`) **PASS** |
| Control border on surface / recessed | `#6E747C` / `#FFFFFF` (`#EFEAE0`) | `4.72:1` (`3.93:1`) | Non-text (`3.0:1`) **PASS** |
| Toggle active on recessed / select active | `#1E3A5F` / `#EFEAE0` (`#1A1D21` / `#EBF0F6`) | `9.59:1` (`14.76:1`) | Normal (`4.5:1`) **PASS** |
| SVG chart bars on white | `#1E3A5F`, `#B9381F`, `#1F5E3B` / `#FFFFFF` | `11.50:1`, `5.76:1`, `7.71:1` | Non-text (`3.0:1`) **PASS** (2px white gap separates stacked segments) |

### 6.3 Playwright Chromium Click-Through Evidence (`R-35`)

- **Console & Runtime Errors**: `0` `console.error`, `0` `pageerror` across `1440x900`, `768x1024`, `390x844`, and `200%` text scaling (`32px` root).
- **Layout & Tap Targets**:
  - `1440x900`: `scrollWidth=1440`, `innerWidth=1440`, `0` bad targets, `0` clipped elements; 200% font-size `scrollWidth=1440`.
  - `768x1024`: `scrollWidth=768`, `innerWidth=768`, `0` bad targets, `0` clipped elements; 200% font-size `scrollWidth=768`.
  - `390x844`: `scrollWidth=390`, `innerWidth=390`, `0` bad targets (`>=44px`), `0` overlapping controls, `0` clipped elements; 200% font-size `scrollWidth=390`.
- **Element-by-Element Interactive Click-Through**:
  1. **Section Nav (`#matched-section`, `#flights-section`, `#rakuten-section`, `#hotels-section`)**: all 4 anchors resolve to existing sections and update URL hash.
  2. **Header Sources Strip**: renders all 9 chips (`Kayak HK: OK`, `Cheapflights HK: OK`, `Google Flights: OK`, `Skyscanner HK: BLOCKED_CAPTCHA`, `Rakuten JP Hotels: OK`, `Google Hotels: OK`, `Agoda Direct: BLOCKED_CAPTCHA`, `Trip.com Direct: BLOCKED_CAPTCHA`, `Coupon titiger2026: INVALID_OR_EXPIRED`).
  3. **Currency Toggle (`#currency-jpy` / `#currency-hkd`)**: switching to JPY updates `aria-pressed="true"` and converts featured package (`HK$12,192` -> `¥246,947`), flight card (`¥172,453`), and hotel card (`HK$4,228.34` -> `¥85,646`), then restores `HK$12,192` on HKD click.
  4. **Matched Combos Filters, Sort, Show More, Empty/Reset**: `#pkg-city-filter=Tokyo` (`19 compatible combos`), `#pkg-align-filter=EXACT_OR_CONTAINED` (`4 compatible combos`), `#pkg-city-filter=Okinawa (Naha)` + `EXACT_OR_CONTAINED` displays `#matched-empty`, `#pkg-reset-btn` restores `91 compatible combos`, `#pkg-trip-filter=split_open_jaw` (`35 compatible combos`), `#pkg-sort=price_asc` brings `Osaka: HK Express + Ｍｉｎｎ十三` to featured slot, `#pkg-show-more-btn` toggles `9 -> 91 -> 9` cards.
  5. **Flights Filters, Baggage Toggle & SVG Chart**: `#flt-dest-filter=OKA` + `#flt-type-filter=round_trip` (`3 of 54 deals`); toggling `#flights-baggage-toggle` updates OKA card `HK$7,144 -> HK$5,904 -> HK$7,144` (and `HK$7,144 -> HK$5,904` on `390x844` mobile), syncs `#pkg-baggage-toggle`, and updates `#flights-decision-svg` text/bars; `SDJ` + `split_open_jaw` displays `#flights-empty` and `#flt-reset-btn` restores `54 of 54 deals`.
  6. **Rakuten Verification Panel, Evidence Images & Modal**: displays `Status: INVALID_OR_EXPIRED`, `Variants: titiger2026, TITIGER2026`, `Locales: 4 tested`, `9` rows in `.coupons-table`, and `5/5` evidence images loaded (`complete=true`, `naturalWidth=1440`). Clicking `.evidence-thumb` opens `#evidence-modal` (`modal_img_naturalWidth=1440`), `Escape` closes modal and restores focus to trigger button, and `#close-modal-btn` closes modal cleanly.
  7. **Hotels Explorer Filters, Sort & Empty/Reset**: `#htl-city-filter=Kyoto` (`3 of 22 hotels`), `#htl-sort=price_asc` ranks `ダイワロイネットホテル京都テラス八条 ＰＲＥＭＩＥＲ` first, `Okinawa (Naha)` + `post_cny_mid_feb` triggers `#hotels-empty`, and `#htl-reset-btn` restores `22 of 22 hotels`.
  8. **Bundle Failure Error State (`#app-error`)**: aborting `dashboard/data_bundle.js` triggers `#app-error` with cause message (`Load failed (Failed to fetch). Run RUN_SCAN.bat or python -m analysis.value_ranker, then retry.`) and visible `#retry-load-btn`.

---

## 7. Re-Verification Addendum: Dec 22 - Jan 2 Christmas & New Year Merge

- **Re-Audit Timestamp**: `2026-11-23T09:51:36Z` (`2026-11-23 17:51 +08:00`)
- **Verdict**: **PASS**
- **UI Controller Update (`dashboard/app.js`)**:
  - Added all 5 Christmas/New Year period labels to `PERIOD_LABELS`: `xmas_ny_22dec_2jan` (`"Dec 22 - Jan 2 (11n)"`), `xmas_ny_22dec_2jan_flex` (`"Dec 21-23 to Jan 1-3 (flex)"`), `xmas_ny_22dec_2jan_full` (`"Dec 22 - Jan 2 (11n full)"`), `xmas_ny_leg1_22dec_28dec` (`"Dec 22 - Dec 28 (Xmas Leg 1)"`), and `xmas_ny_leg2_28dec_02jan` (`"Dec 28 - Jan 2 (NY Leg 2)"`).
  - Confirmed `renderHeaderStatus()` renders `sources_status.google_hotels = "PARTIAL_BLOCKED_CAPTCHA"` as `Google Hotels: PARTIAL_BLOCKED_CAPTCHA` using `.status-chip.status-warn` without clipping or wrapping errors.
- **Data Merge & Value Ranker Regeneration (`python -m analysis.value_ranker`, exit code `0`, `generated_at: 2026-11-23T09:49:57.652820+00:00`)**:
  - **Flights (`data/flights_deals.json`)**: `88` unique deals (`54` baseline + `30` `xmas_ny_22dec_2jan` + `4` `xmas_ny_22dec_2jan_flex`), valid HTTP URLs, zero NaN/null prices, and exact `total_4pax_base_hkd + est_family_baggage_addon_hkd == true_total_4pax_hkd` integrity.
  - **Hotels (`data/hotels_deals.json`)**: `40` unique deals (`21` preserved off-peak + `4` `xmas_ny_22dec_2jan_full` + `8` `xmas_ny_leg1_22dec_28dec` + `7` `xmas_ny_leg2_28dec_02jan`). Verified female-only `HTL-SAP-20270111-18` was removed, zero occurrences of `女性専用`, `レディース専用`, `男性専用`, or capsule rooms remain, all URLs enforce `f_otona_su=2&f_s1=1&f_s2=1`, and zero NaN/null prices exist.
  - **Matched Packages (`data/matched_packages.json` & `dashboard/data_bundle.js`)**: `239` total compatible packages (`148` exact/contained [`31` `exact_overlap` + `117` `contained_stay`], `67` `partial_overlap`, `24` `nearest_window_offset`), including `150` Xmas/NY combos (`27` exact 11-night `xmas_ny_22dec_2jan` + `xmas_ny_22dec_2jan_full` overlaps).
  - **Window & Encoding Hygiene**: All dates across flights, hotels, and matched packages sit strictly within `2026-11-24..2027-02-21`; repo-wide U+2014 em dash scan returned `0` hits.
- **Deterministic Static Scan (`vendor/aislop`)**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports" --json`: **Score `100/100`** (`Healthy`, `8` files scanned, `0` errors, `0` warnings across `code-quality`, `ai-slop`, `security`, `format`, `lint`; `ruff` binary not installed on host).
- **Playwright Chromium Verification (`1440x900` & `390x844`)**:
  - `0` `console.error`, `0` `pageerror`, and `0` horizontal overflow (`scrollWidth=1440 <= 1440` desktop, `scrollWidth=390 <= 390` mobile).
  - Verified live DOM updates for `Dec 22 - Jan 2 (11n)` (`30 of 88 deals`), `Dec 21-23 to Jan 1-3 (flex)` (`4 of 88 deals`), `Dec 22 - Jan 2 (11n full)` (`4 of 40 hotels`), `Dec 22 - Dec 28 (Xmas Leg 1)` (`8 of 40 hotels`), `Dec 28 - Jan 2 (NY Leg 2)` (`7 of 40 hotels`), baggage toggle sync (`OKA 11n`: `HK$13,333` -> `HK$12,693`, `#pkg-baggage-toggle` synced), HKD/JPY toggle (`HK$12,912` -> `¥261,526` -> `HK$12,912`), empty/reset flows, and `.status-warn` rendering of `Google Hotels: PARTIAL_BLOCKED_CAPTCHA`.

---

## 8. Re-Verification Addendum: Ikyu.com Multi-Source Hotel Integration & MNL Helper Fare Watcher

- **Re-Audit Timestamp**: `2026-11-24T09:02:00Z` (`2026-11-24 17:02 +08:00`)
- **Verdict**: **PASS**
- **Value Ranker & Bundle Regeneration (`analysis/value_ranker.py`, exit code `0`, `generated_at: 2026-11-24T09:00:31.920481+00:00`)**:
  - Updated `_pick_fields` hotel allowlist to include `primary_source` (defaulting to `"Rakuten Travel JP"`), `list_total_jpy`, and `list_total_hkd`, and updated `_summarize_packages()` to emit `rakuten_hotels_count`, `ikyu_hotels_count`, and `ikyu_packages_count`.
  - **FX**: `1 JPY = 0.049302 HKD` (`Tue, 24 Nov 2026 00:02:31 +0000`, `https://open.er-api.com/v6/latest/JPY`).
  - **Hotels (`data/hotels_deals.json`)**: `70` live 2A+2C deals (`40` `"Rakuten Travel JP"` + `30` `"Ikyu.com"`), all `30` Ikyu records carrying `list_total_jpy` and `list_total_hkd`, `sources_status.ikyu_jp = "OK"`, `0` excluded terms (`女性専用`, `レディース専用`, `男性専用`, `カプセル`).
  - **Matched Packages (`data/matched_packages.json` & `dashboard/data_bundle.js`)**: `373` total compatible combos (`202` exact/contained, `124` partial overlap, `47` nearest-window offset) across `88` flights and `70` hotels (`134` `Ikyu.com` packages + `239` `Rakuten Travel JP` packages; `0` out-of-window packages outside `2026-11-24..2027-02-21`).
- **Dashboard Multi-Source UI (`dashboard/index.html` & `dashboard/app.js`)**:
  - Added `#pkg-source-filter` and `#htl-source-filter` selects with visible `<label for>` elements, dynamic population (`Rakuten Travel JP`, `Ikyu.com`), live filtering, and reset wiring on `#pkg-reset-btn` and `#htl-reset-btn`.
  - Updated `renderHeaderStatus()` to display `Ikyu.com JP: OK` (`status-chip status-ok`) from `sources_status.hotels.ikyu_jp`.
  - Updated `renderFeaturedPackage()`, `renderMatchedPackages()`, and `renderHotels()` to label hotel sources cleanly (`Ikyu.com` vs `Rakuten Travel JP`), distinguish `Ikyu list (2A+2C)` + `Post-point net` from `Rakuten base (2A+2C)` + `Post-coupon`, and label booking CTAs accurately (`Book on Ikyu.com` vs `Book on Rakuten JP`).
  - Updated Hotels Explorer heading/subtitle for Rakuten Travel JP & Ikyu.com (一休) 2A+2C comparison with zero hardcoded `titiger2026` references in static HTML and zero em dashes (`U+2014`).
- **MNL Helper Dec 20-23 Fare Watcher (`scrapers/mnl_helper_watcher.py` -> `data/mnl_helper_dec20_23.json`)**:
  - `scrape_timestamp: 2026-11-24T08:30:02+00:00`, `416` live 1-adult one-way HKD offers across `HKG->MNL` (Dec 19-24), `HKG->CRK` (Dec 20-23), and `MFM->MNL` (Dec 21-22), with explicit 20kg checked-baggage separation (`CARRIER_20KG_SPECS` standard prepaid fee estimates vs live `INCLUDED` fares).
  - `sources_status`: `kayak_hk: OK` (`28/28` live queries), `cheapflights_hk: NOT_NEEDED`, `google_flights: OK` (Dec 20-23 `HKG->MNL` cross-check), `royal_air_rw: SUSPENDED_OPERATIONS` (liquidated Jan 4, 2026).
  - Verified 20kg-inclusive minimums: `HKG->MNL` Dec 20-23 primary `HK$1,916` (Dec 21 `CI` 1-stop) to `HK$1,969` (Dec 23 `5J` nonstop) vs Dec 24 shoulder `HK$1,664` (`UO 506`); alternate `HKG->CRK` `HK$1,808-1,987` (`UO 522`); alternate `MFM->MNL` `HK$1,411` (`MF` 1-stop) and `HK$1,458-1,473` (`Z2` nonstop incl. bag).
- **Deterministic `aislop` & Encoding Verification (`vendor/aislop`)**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports" --json`: **Score `100/100`** (`Healthy`, `10` files scanned, `0` errors, `0` warnings; `ruff` binary not installed on host).
  - `node vendor/aislop/dist/cli.js scan scrapers --json`: **Score `100/100`** (`Healthy`, `7` files scanned, `0` errors, `0` warnings; `ruff` binary not installed on host).
  - Repo-wide `U+2014` em dash scan across `.py`, `.js`, `.html`, `.css`, `.json`, `.md`, and `.bat` files: **`0` hits**.
- **Playwright Chromium Verification (`1440x900`, `768x1024`, `390x844`, and `200%` root text scaling `32px`)**:
  - `0` `console.error`, `0` `pageerror`, `0` horizontal overflow (`1440<=1440`, `768<=768`, `390<=390` at both `100%` and `200%` text scaling), and `0` mobile tap targets `< 44px` on `390x844`.
  - Verified `Ikyu.com JP: OK` chip, `#pkg-source-filter=Ikyu.com` (`134 compatible combos`, `Book on Ikyu.com`), `#pkg-source-filter=Rakuten Travel JP` (`239 compatible combos`, `Book on Rakuten JP`), `#htl-source-filter=Ikyu.com` (`30 of 70 hotels`, `Ikyu list (2A+2C)`, `Post-point net`, `Book on Ikyu.com`), `#htl-source-filter=Rakuten Travel JP` (`40 of 70 hotels`, `Book on Rakuten JP`), empty/reset states (`#pkg-reset-btn`, `#flt-reset-btn`, `#htl-reset-btn`), currency toggle (`HKD` / `JPY`), baggage toggle sync (`#pkg-baggage-toggle` <-> `#flights-baggage-toggle`), `#pkg-show-more-btn` (`9 -> 373 -> 9`), `11/11` evidence PNGs loaded (`naturalWidth=1440`) with modal `Escape` focus restore, section nav anchors, and `#app-error` fallback state.


## 9. Standalone Mobile-First Consumer UX/UI Redesign (2026-11-29)

- **Root Cause Resolved (`content://` Mobile Sandbox)**:
  - Android's `content://media/external/downloads/...` ContentProvider isolates single downloaded HTML files from sibling `./styles.css`, `./data_bundle.js`, and `./app.js` files, and restricted Android HTML viewers often disable JavaScript on `content://` URIs.
  - `analysis/dashboard_builder.py` (invoked automatically by `analysis/value_ranker.py` and `RUN_SCAN.bat`) now compiles two identical 100% self-contained single-file HTML apps (`Japan_Deals_App.html` and `dashboard/index.html`, ~446 KB total) containing inline CSS, pre-rendered SSR HTML deal cards across all 4 tabs, pure-CSS `<input type="radio" class="tab-radio">` tab switching, deduplicated `window.DEALS_DATA` (`373` packages referencing `88` flights + `70` hotels by ID + `9` verified Rakuten coupons), and inline interactive JavaScript.
- **Consumer UX & Visual Architecture (`AGENTS.md` + `.antislop/antislop.md`)**:
  - Declared Design Read and `ENERGY 2 / RHYTHM 2 / MOTION 1` dials with `R-31` purpose comments in `dashboard/styles.css`.
  - Daylight family travel-card palette verified via `.antislop/scripts/contrast-check.py`:
    - `#14181F` on `#F4F5F7` (`16.31:1`), `#FFFFFF` (`17.79:1`), `#ECEFF3` (`15.43:1`)
    - `#4B5563` on `#F4F5F7` (`6.93:1`), `#FFFFFF` (`7.56:1`), `#ECEFF3` (`6.55:1`)
    - `#0F2D52` on `#FFFFFF` (`13.84:1`), `#E8EEF5` (`11.85:1`); `#FFFFFF` on `#0F2D52` (`13.84:1`) & `#091E38` (`16.74:1`)
    - `#14633A` on `#FFFFFF` (`7.30:1`), `#E6F4EC` (`6.44:1`)
    - `#B83227` on `#FFFFFF` (`5.96:1`), `#FCEBE9` (`5.16:1`)
    - `#596270` UI control border on `#ECEFF3` (`5.35:1`), `#F4F5F7` (`5.65:1`), `#FFFFFF` (`6.17:1`)
  - Removed all internal database IDs (`PKG-...`, `FLT-...`, `HTL-...`) and scraper jargon from consumer cards; introduced sticky 4-tab bar (`機＋酒套票`, `平機票`, `親子酒店`, `優惠碼`), 1-tap city/hub chips (`>= 44px`), compact 2x2 mobile filter grid, `HK$` / `¥ 日圓` switch, `計埋寄艙行李 (2件20kg)` toggle, per-person + 4-person totals, and responsive SVG flight fare chart.
- **Static & Live Verification Gates**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100` (`Healthy`, `10` files, `0` errors, `0` warnings)**.
  - U+2014 em-dash scan across `dashboard/*`, `analysis/*.py`, `scrapers/*.py`, and `Japan_Deals_App.html`: **`0` hits**.
  - Playwright Chromium live verification (`390x844` with `java_script_enabled=False`, plus `390x844`, `768x1024`, and `1440x900` with JS enabled and `200%` `32px` root text scaling): `0` `console.error`, `0` `pageerror`, `0` horizontal overflow (`390/390`, `768/768`, `1440/1440`), `0` mobile tap targets `< 44px`, pure-CSS No-JS tab switching verified, and interactive currency/city/baggage/Ikyu filters verified.


## 10. Criteria Revision: 23 Dec 2026 Depart -> 2 or 3 Jan 2027 Return (2026-11-30)

- **Scope & Strict Date Lock**:
  - Updated `scrapers/config.py` (`WINDOW_START = "2026-12-23"`, `WINDOW_END = "2027-01-03"`), `scrapers/flights_scraper.py`, `scrapers/hotels_scraper.py`, `scrapers/ikyu_scraper.py`, `scrapers/daily_refresh.py`, `analysis/value_ranker.py`, `analysis/dashboard_builder.py`, `dashboard/template.html`, `dashboard/app.js`, and scheduled prompt `sidecars/japan-deals-daily-refresh/sidecar.json` strictly to `2026-12-23` departure and `2027-01-02` (10 nights) or `2027-01-03` (11 nights) return.
  - Enforced strict window containment (`h_in >= f_out and h_out <= f_ret`) in `analysis/value_ranker.py` and strict merge filtering in `scrapers/daily_refresh.py` and `scrapers/ikyu_scraper.py` so zero out-of-window dates leak into `Japan_Deals_App.html` or `dashboard/index.html`.
- **Live Scrape & Verification Gates (`2026-11-30 15:47 HKT`)**:
  - Live refresh (`python -m scrapers.daily_refresh --no-open`): **`82` live flights** (`42` returning `2027-01-02` + `40` returning `2027-01-03`, `0` outside criteria), **`65` live hotels** (`45` `Rakuten Travel JP` including full 10n/11n stays + `20` `Ikyu.com` Instant Point / Time Sale segments `<= 8`n, `0` outside criteria), **`875` strictly contained packages**.
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100` (`Healthy`, `11` files, `0` errors, `0` warnings)**.
  - U+2014 em-dash check across `dashboard/*`, `analysis/*.py`, `scrapers/*.py`, and `Japan_Deals_App.html`: **`0` hits**.
  - Playwright Chromium cross-viewport & interactive verification (`390x844` `java_script_enabled=False`, plus `390x844`, `768x1024`, `1440x900` with JS enabled, `200%` text scaling, `2027-01-02`/`2027-01-03` return filters, `EXACT`/`SPLIT` stay filters, `Ikyu.com` filter, currency switch): `0` `console.error`, `0` `pageerror`, `0` horizontal overflow, `0` mobile tap targets `< 44px`, `ALL PLAYWRIGHT CHECKS PASSED!`.


## 11. Multi-Window Restore, Nagoya, Onsen/Scenic Split & JTB Japan Integration (2026-11-30)

- **Audit Timestamp**: `2026-11-30T11:46:00Z` (`2026-11-30 19:46 +08:00`)
- **Verdict**: **PASS**
- **Data Integrity & Live 2A+2C Pricing Verification**:
  - **Flights (`data/flights_deals.json`)**: `150` unique live 4-pax HKD deals across all 6 windows (`xmas_23dec_02jan`: `42`, `xmas_23dec_03jan`: `40`, `mid_dec_offpeak`: `17`, `jan_winter_dip`: `17`, `cny_peak`: `17`, `post_cny_dip`: `17`), including `29` Nagoya (`NGO`) hub flights (31 total NGO-involving itineraries incl. open-jaw) across every window; `0` past dates, `0` baggage math mismatches.
  - **Hotels (`data/hotels_deals.json`)**: `303` unique live 2A+2C (ages 10 & 7) deals merging all 3 Japan local hotel platforms (`Rakuten Travel JP`: `136`, `Ikyu.com`: `83`, `JTB Japan`: `84`; `sources_status`: `rakuten_travel_jp: OK`, `ikyu_jp: OK`, `jtb_jp: OK`).
    - **7 Cities x Both `stay_type` Categories** (`city`: `154`, `onsen_scenic`: `149`): Tokyo (`22`/`21`), Osaka (`20`/`19`), Kyoto (`22`/`22`), Nagoya (`21`/`23`), Fukuoka (`24`/`19`), Sapporo (`24`/`20`), Okinawa (Naha) (`21`/`25`). Every `onsen_scenic` record carries a non-empty `scenic_area` badge.
    - **Windows**: `152` Xmas/NY (`2026-12-23..2027-01-03` incl. full 10n/11n + split legs) + `151` non-Xmas (`mid_dec_offpeak`: `35`, `jan_winter_dip`: `42`, `cny_peak`: `38`, `post_cny_dip`: `36`).
    - **Pricing & Compliance Sanity**: All `84` JTB Japan URLs enforce `roomassign=m2a2` (2A+2C elementary) with realistic 4-pax nightly totals (`HK$660.61` to `HK$13,039.51/nt`, median `HK$1,505.24/nt`; zero 1-person prices masquerading as 4-pax totals). All `136` Rakuten URLs enforce `f_otona_su=2&f_s1=1&f_s2=1`; all `83` Ikyu URLs enforce `ppc=2&cac=1&cbc=1`. Zero prohibited room types (`女性専用`/`男性専用`/`カプセル`/`ドミトリー`), zero past dates.
  - **Matched Packages (`data/matched_packages.json`)**: `2,324` compatible packages (`100%` exact or strictly contained) across all 7 cities x both `city` (`1,248`) and `onsen_scenic` (`1,076`), all 3 hotel platforms (`Rakuten Travel JP`: `1,110`, `Ikyu.com`: `664`, `JTB Japan`: `550`), and all 6 periods (`xmas_23dec_02jan`: `824`, `xmas_23dec_03jan`: `1,046`, `mid_dec_offpeak`: `99`, `jan_winter_dip`: `117`, `cny_peak`: `117`, `post_cny_dip`: `121`), including `317` Nagoya packages (`145` city / `172` onsen_scenic). Verified `0` Jan 3 checkout hotels paired with Jan 2 return flights and `0` Xmas hotels outside flight bounds.
  - **Compiled Offline Bundles & Sidecar**: `Japan_Deals_App.html` and `dashboard/index.html` are byte-identical (`1,499,392` bytes). `sidecar.json` daily 8:00 AM HKT refresh prompt covers all 7 cities (incl. Nagoya), `city` + `onsen_scenic`, Xmas + off-peak windows, and Rakuten JP + Ikyu JP + JTB Japan.
- **Deterministic Code Quality & Encoding Gates**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100` (`Healthy`, `12` production files, `0` errors, `0` warnings)**.
  - `node vendor/aislop/dist/cli.js scan scrapers --json` (including `scrapers/jtb_scraper.py`): **Score `100/100` (`Healthy`, `9` files, `0` errors, `0` warnings)**.
  - Repo-wide `U+2014` em-dash scan across all `.py`, `.js`, `.css`, and `.html` files (including `Japan_Deals_App.html`): **`0` hits**.
  - New badge WCAG contrast verification: `.tag-onsen` (`#8A3600` on `#FFF1E0` = `7.25:1` AAA), `.tag-city` (`#2D3748` on `#E8EDF2` = `10.18:1` AAA), `.tag-jtb` (`#7D1138` on `#F7E8EE` = `8.83:1` AAA).
- **Playwright Chromium Visual & Interactive Audit (`Japan_Deals_App.html`)**:
  - `0` `console.error`, `0` `pageerror`, `0` horizontal overflow, `0` tap targets `< 44px`, `0` select text overlaps across:
    - `390x844` No-JS (`java_script_enabled=False`): `scrollWidth=390/390`, pure-CSS radio tabs switch cleanly across all 4 tabs (`19` SSR combos, `20` SSR flights, `20` SSR hotels, `9` SSR coupons).
    - `390x844` JS: `scrollWidth=390/390`, verified all 7 period options in `#pkg-period`, `#flt-period`, `#htl-period` (every period renders live cards), Nagoya chips (`317` packages / `31` NGO flights), `♨️ 溫泉旅館 · 郊區靚景` filter chip (`172` Nagoya onsen packages / `40` JTB onsen hotels), all 3 local Japan OTA labels & CTAs (`JTB 日本本土` / `去 JTB 日本睇房`, `一休.com 日本站` / `去一休.com 睇房`, `樂天旅遊日本站` / `去樂天旅遊睇房`), and `HK$` / `¥ 日圓` currency toggle.
    - `768x1024` JS (`768/768`), `1440x900` JS (`1440/1440`), and `200%` root text scaling (`32px` on both `1440x900` and `390x844`, `0` overflow).
  - Visually inspected all rendered PNG screenshots across mobile No-JS, mobile JS, tablet, and desktop viewports with zero visual defects.


## 12. Non-Driving Transit Times, Interactive Regional Map & 2-Onsen + City 3-Stop Planner (2026-12-02)

- **Audit Timestamp**: `2026-12-02T06:44:00Z` (`2026-12-02 14:44 +08:00`)
- **Verdict**: **PASS**
- **New Capabilities Verified**:
  - **Non-Driving Public-Transit Engine (`analysis/transit_planner.py`)**: Annotated all `303` live hotel deals across 6 travel corridors (`TOKYO`, `KANSAI`, `CHUBU`, `KYUSHU`, `HOKKAIDO`, `OKINAWA`) with real train/Shinkansen/express-bus minutes from both city hub and airport, last-mile shuttle/walk/short-taxi guidance, car-dependency score penalties (`penalty_pts`), and direct Google Maps links. Added `#pkg-transit` (`市區 <=60/90/120分`) and `#htl-transit` filters + shortest-transit sorting in Tab 1 & Tab 4.
  - **Interactive Regional Location & Rail/Bus Map (`dashboard/map_routes.js`)**: Zero-dependency SVG map rendering geographic coordinates of airport hubs, city centers, and all active onsen zones with solid rail / dashed bus connectors, keyboard + touch (`>= 44x44px` hit rects) node selection, route breakdown panel, one-click `睇此區酒店名單` filter jump, and Google Maps link.
  - **2-Onsen + City 3-Stop Route Planner (`雙溫泉地圖` tab)**: `72` seasonal 3-stop itineraries pairing live flights with 2 connected onsen zones + city stay across all periods, interactive night-split presets (`均衡分配`, `市區住多啲`, `溫泉住多啲`), live 4-pax total recalculation, and verified per-leg booking URL date rewriting across Rakuten Travel JP (`f_nen1/f_tuki1/f_hi1`), Ikyu.com (`cid`/`lc`), and JTB Japan (`godate`/`staynight` with `roomassign=m2a2`).
- **Static & Runtime Gates**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100` (`Healthy`, `14` production files, `0` errors, `0` warnings)**.
  - Repo-wide `U+2014` em-dash scan across `.py`, `.js`, `.css`, `.html`: **`0` hits**.
  - Playwright Chromium verification across `390x844` No-JS (5 pure-CSS radio tabs), `390x844` JS (`0` overflow, `0` tap targets `< 44px`, map node tap -> hotel jump, URL date rewrite check, `200%` `32px` zoom), and `1440x900` JS (`0` overflow, `0` console/page errors), plus live HTTPS verification on `https://japan-family-deals-hk.web.app`.


## 13. Real Web Mercator Leaflet Map, Nagano & Yuru Camp Geo-Pins, and 3-Step Transit Audit (2026-12-02)

- **Audit Timestamp**: `2026-12-02T14:50:00Z` (`2026-12-02 22:50 +08:00`)
- **Verdict**: **PASS**
- **Cumulative Requirements & Coordinate Verification**:
  - **Party & Period Coverage**: Verified `2A+2C (10 & 7)` across `165` flight deals (`xmas_23dec_02jan`: `46`, `xmas_23dec_03jan`: `44`, `mid_dec_offpeak`: `19`, `jan_winter_dip`: `18`, `cny_peak`: `19`, `post_cny_dip`: `19`), `362` live hotel deals (`Rakuten Travel JP`: `160` with `f_otona_su=2&f_s1=1&f_s2=1`; `Ikyu.com`: `101` with `ppc=2&cac=1&cbc=1`; `JTB Japan`: `101` with `roomassign=m2a2`), and `4,076` matched packages (`0` Jan 3 hotel checkouts paired with Jan 2 return flights).
  - **8 Destinations x Both `city` & `onsen_scenic` Across All 3 OTAs**: Verified complete coverage across `Osaka`, `Tokyo`, `Kyoto`, `Nagoya`, `Nagano` (`59` deals: `Rakuten=24`, `Ikyu=18`, `JTB=17`), `Fukuoka`, `Okinawa (Naha)`, and `Sapporo`.
  - **Nagoya-in / Tokyo-out (`NGO -> NRT/HND`)**: Verified `16` open-jaw flights across all 6 periods (`634` packages, `30` of `108` 3-stop routes) and active filters (`#pkg-align`=`NGO_TYO`, `#flt-city-chips`=`NGO_TYO`, `#route-region`=`NGO_TYO`).
  - **WGS84 Coordinates & 3-Step Car-Free Transit (`analysis/transit_planner.py`, `analysis/transit_data.py`, `analysis/nagano_yurucamp.py`)**: Removed averaged `TYO_AIR`; verified real WGS84 coordinates (`< 0.03 deg` tolerance) for `HND_AIR`, `NRT_AIR`, `KIX_AIR`, `NGO_AIR`, `FUK_AIR`, `CTS_AIR`, `OKA_AIR`, `8` Nagano zones (`NGN_HIRUGAMI`, `NGN_KOMAGANE`, `NGN_SUWA`, `NGN_TATESHINA`, `NGN_MATSUMOTO`, `NGN_KARUIZAWA`, `NGN_HOKUSHIN`, `NGN_CITY`), `8` `map_regions` (`ALL_JAPAN` + `7` regions) with `waypoints` polylines, and all `7` geo-pinned `YURU_CAMP_SPOTS` (`4` `winter_ok=True`, `3` `winter_ok=False` winter-closure warnings). Verified `362/362` hotels carry `step1_trunk_zh`, `step2_local_zh`, `step3_last_mile_zh`, `last_mile_type` (`walk=194`, `shuttle=80`, `short_taxi=42`, `long_taxi_warn=46`), `google_maps_transit_url` (`travelmode=transit`), and `navitime_url`.
- **Static & Contrast Gates**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100` (`Healthy`, `17` production files, `0` errors, `0` warnings)**.
  - Repo-wide `U+2014` em-dash scan across `.py`, `.js`, `.css`, `.html`, `.md`: **`0` hits**.
  - Contrast check (`contrast-check.py`): `#FFFFFF` on `#6B21A8` (`8.72:1` AAA), `#6B21A8` on `#F3E8FF` (`7.39:1` AAA), `#FFFFFF` on `#0F2D52` (`13.84:1` AAA), `#FFFFFF` on `#14633A` (`7.30:1` AAA), `#FFFFFF` on `#9A3412` (`7.31:1` AAA).
  - Byte identity verified across `Japan_Deals_App.html`, `dashboard/index.html`, and `public/index.html` (`3,163,853` bytes, SHA-256 `f0174bcd9a142bf48935d68dd8b4e7e3ace962849cd6e5019a464ad5c8a4b0b1`).
- **Playwright Chromium Local & Live HTTPS Verification**:
  - **Defect Found & Fixed in Audit**: Replaced duplicate `Google Maps 公共交通` labels on No-JS SSR 3-stop route cards (`analysis/dashboard_builder.py`) with `第1站 Google Maps 路線` / `第2站 Google Maps 路線`, and skipped redundant hover tooltips on already-selected map pins (`dashboard/leaflet_map.js`), then rebuilt and re-verified.
  - **Local `public/index.html`**: `390x844` No-JS (`18` SSR combos, `8` SSR 3-stop routes, `7` SSR Yuru Camp cards, `5` pure-CSS tabs, `0` overflow), `390x844` JS (`MAP_BOX_H=340px`), `768x1024` JS (`MAP_BOX_H=420px`), `1440x900` JS (`MAP_BOX_H=420px`), and `390x844` `200%` text scaling (`32px`): `100%` loaded OSM & GSI Pale map tiles (`HTTP 200`), visible `km` scale bar, `NAGANO` `20` pins incl. `🏕️` Yuru Camp & `♨️` Onsen inspector + `睇此區過夜溫泉名單` jump to Nagano hotels, `0` console/page/HTTP errors, `0` overflow, and `0` visible interactive controls `< 44x44px`.
  - **Live Firebase Hosting (`https://japan-family-deals-hk.web.app`)**: Verified `HTTP 200` on `1440x900` (`MAP_H=420`, `50 km` scale bar) and `390x844` (`MAP_H=340`, `100 km` scale bar), OSM/GSI basemap toggle, Nagano Yuru Camp & Onsen pin inspection, `名古屋入·東京走` (`18` routes / `12` combos), `0` console errors, `0` page errors, `0` failed requests, `0` horizontal overflow, and `0` interactive controls `< 44x44px`.


## 14. Verified Stay & Onsen Photo Galleries, Accessible Lightbox, Nearby Spots & 24-Spot Yuru Camp Expansion (2026-12-05)

- **Audit Timestamp**: `2026-12-05T04:34:00Z` (`2026-12-05 12:34 +08:00`)
- **Verdict**: **PASS**
- **Photo Authenticity & Count Verification (`data/hotels_deals.json`, `data/verified_photos.json`, `window.DEALS_DATA`)**:
  - **All 362 Hotel Deals**: `362/362` carry valid HTTPS `photo_url` exclusively from `trvimg.r10s.jp`, `dom.jtb.co.jp`, or `www.img-ikyu.com` (`0` `wikimedia.org` hotlink URLs).
  - **5-Photo Multi-Angle Galleries (`len(photos) == 5` & `len(set(urls)) == 5`)**: Verified `185/185` `onsen_scenic` hotel deals, `34/34` Map Onsen Zones (`kind == "onsen"`), and **ALL `24/24` Yuru Camp spots** (`YAMANASHI=9`, `SHIZUOKA_IZU=7`, `NAGANO=7`, `CHUBU_TOKYO=1`) each carry 5 distinct verified HTTPS photos.
  - **HTTP 200 Header Spot-Checks**: Verified `28/28` sampled curated URLs across all 3 hosts (`trvimg.r10s.jp`, `dom.jtb.co.jp`, `www.img-ikyu.com`), map zones, and Yuru Camp spots returned `HTTP 200` with `image/*` `Content-Type` (`Referer: https://japan-family-deals-hk.web.app/`).
- **Nearby Attractions (`nearby_spots`) & Zero Regressions**:
  - Verified `362/362` hotel deals, `34/34` map onsen zones, and `24/24` Yuru Camp spots each carry `>= 3` verified `nearby_spots` (`name_zh`, `tag_zh`, `access_zh`, `maps_url`) plus 3-step car-free transit (`step1_trunk_zh`, `step2_local_zh`, `step3_last_mile_zh`, `google_maps_transit_url`, `navitime_url`).
  - Verified sub-district differentiation across Tokyo (Asakusa vs Shinjuku vs Odaiba/Ariake Bay), Osaka (Namba vs USJ/Sakishima Bay), and Nagano (`NGN_HIRUGAMI`, `NGN_SUWA`, `NGN_MATSUMOTO`, `NGN_KARUIZAWA`).
  - Zero regressions confirmed: `165` flights (`16` `NGO->TYO`, all 6 periods), `362` hotels (`Rakuten Travel JP=160`, `Ikyu.com=101`, `JTB Japan=101`, all 8 cities), `4,076` matched packages, `108` 3-stop routes, and `8` Leaflet map regions.
- **Deterministic Code Quality, Contrast & Bundle Gates**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100` (`Healthy`, `25` production files, `0` errors, `0` warnings)**.
  - Repo-wide `U+2014` em-dash scan across `.py`, `.js`, `.css`, `.html`, `.md`: **`0` hits**.
  - Contrast check (`contrast-check.py`): `#0F2D52` on `#E8EEF5` (`11.85:1` AAA), `#FFFFFF` on `#0F2D52` (`13.84:1` AAA), `#14181F` on `#FFFFFF` (`17.79:1` AAA), `#6B21A8` on `#F3E8FF` (`7.39:1` AAA).
  - Byte identity verified across `Japan_Deals_App.html`, `dashboard/index.html`, and `public/index.html` (`4,182,276` bytes, SHA-256 `070570bf042791f7ee74c19f51d39fe5d299fc6fb82350db42b1ada89236f68a`).
- **Playwright Chromium Visual & Functional Audit (`headless=False`)**:
  - **Defect Found & Fixed in Audit**: Screenshot inspection of local `file://` `public/index.html` caught `tile.openstreetmap.org` serving HTTP 200 "Access blocked" PNG tiles when `Referer` was omitted. `@gallery-ui` updated `dashboard/leaflet_map.js` to default `basemapKey` to `"gsi"` (`cyberjapandata.gsi.go.jp/xyz/pale`) under `file:`/`content:` protocols while keeping `"street"` (OSM) default on `http:`/`https:`, then rebuilt and re-verified cleanly.
  - **Local `public/index.html`**: `390x844` No-JS (5 pure-CSS radio tabs, SSR photos, `57` SSR `.spot-pill` links, `0` overflow, `120` controls `>=44x44px`), `390x844` JS, `768x1024` JS, `1440x900` JS, and `390x844` `200%` (`32px`) zoom: `0` console/page/HTTP errors, `0` horizontal overflow, `0` interactive controls `< 44x44px`, `#yurucamp-chips` filter counts (`ALL=24`, `YAMANASHI=9`, `SHIZUOKA_IZU=7`, `NAGANO=7`, `ONSEN`, `WINTER_OK`), `喺地圖定位此聖地` switching regions & opening detail gallery, 5-thumb swaps, `<dialog id="photo-lightbox">` navigation (`5 / 5 -> 1 / 5`), and `Escape` focus restoration.
  - **Live Firebase Hosting (`https://japan-family-deals-hk.web.app`)**: Verified `390x844` and `1440x900` across Combos (`78/78` imgs), Map/Yuru Camp (`150/150` imgs, OSM tiles loaded cleanly, `#yurucamp-chips`, `喺地圖定位此聖地`), Lightbox + `Escape` focus restore, and Onsen Hotels (`48/48` checked imgs, 5-thumb swaps), with `0` console/page/HTTP errors, `0` horizontal overflow, and `0` interactive controls `< 44x44px`.




## 15. Hotel Deduplication, Official Ikyu Onsen 49-Subarea Taxonomy & 689-Stay Expansion (2026-12-05)

- **Audit Timestamp**: `2026-12-05T05:57:14Z` (`2026-12-05 13:57 +08:00`)
- **Verdict**: **PASS**
- **1. Zero Duplicate Hotels Audit**:
  - `data/hotels_deals.json`: `689` strictly unique 2A+2C hotels (`0` duplicate `canonical_id`s, `0` duplicate normalized `hotel_name`s, `0` duplicate `deal_id`s).
  - `dashboard/data_bundle.js`: `689` unique hotels (`0` duplicate `canonical_id`s, `0` duplicate normalized `hotel_name`s, `0` duplicate `deal_id`s) and `440` matched packages (`0` missing `primary_deal_id`).
  - Rendered DOM (`Playwright` real Chrome `headless=False`): `0` duplicate normalized hotel names across `#combos-grid` (`12` initial, `250` expanded, `18` No-JS SSR) and `#hotels-grid` (`48` initial -> `96` -> `689` all shown, `20` No-JS SSR) on both local `file://` and live HTTPS.
- **2. Volume & Official Ikyu Onsen 2-Level Taxonomy Audit**:
  - Expanded catalog from `248` baseline deduplicated (`362` raw) to **`689` unique deduplicated 2A+2C hotels**: `537` unique `onsen_scenic` properties and `152` unique `city` properties (`49` secondary `.btn-ota` cross-OTA comparison buttons and `105` `.tag-dedupe` consolidated multi-quote badges).
  - **`49/49` official Ikyu Onsen sub-areas populated** across all **`7` macro-regions** (`KANTO_IZU`: `148`, `KOSHINETSU`: `89`, `TOKAI_HOKURIKU`: `82`, `KINKI`: `77`, `KYUSHU`: `51`, `HOKKAIDO`: `67`, `OKINAWA_RESORT`: `23`) plus `CITY_STAY` (`152`). Verified `0` missing among all `39` target official Ikyu Onsen sub-areas (`草津`, `伊香保/四万/水上`, `鬼怒川/日光`, `箱根湯本`, `強羅`, `仙石原/芦ノ湖`, `熱海/湯河原`, `伊東/伊豆高原`, `修善寺`, `下田/南伊豆`, `西伊豆/堂ヶ島`, `河口湖`, `石和/下部`, `軽井沢`, `上諏訪/蓼科`, `白骨/松本`, `昼神`, `湯田中渋/野沢`, `白馬/安曇野`, `越後湯沢`, `下呂`, `飛騨高山/奥飛騨`, `鳥羽/伊勢志摩`, `浜名湖/蒲郡`, `加賀/和倉`, `有馬`, `城崎`, `淡路島`, `南紀白浜`, `嵐山/天橋立/おごと`, `由布院`, `別府`, `黒川/阿蘇`, `嬉野/武雄`, `指宿/霧島`, `登別/洞爺湖`, `定山渓/小樽`, `函館湯の川`, `恩納村/名護/読谷`).
- **3. 100% Standards Preservation & Live HTTP-200 Spot-Checks**:
  - `689/689` unique hotels carry valid HTTPS `photo_url` (`0` `wikimedia.org`), `>= 3` `nearby_spots`, and 3-step car-free transit (`step1_trunk_zh`, `step2_local_zh`, `step3_last_mile_zh`, `google_maps_transit_url`, `navitime_url`).
  - `537/537` `onsen_scenic` hotels, `53/53` unique Map Onsen nodes, and `24/24` Yuru Camp spots carry 5 distinct HTTPS photos (`len == 5`, `len(set) == 5`).
  - `165` flights (`16` `NGO->TYO` open-jaw, `84` `NGO->TYO` packages), `132` 3-stop routes, and `8` Leaflet `map_regions`.
  - Live HTTP-200 `image/*` header spot-checks (`Referer: https://japan-family-deals-hk.web.app/`): **`30/30` PASS** across new onsen sub-areas, map zones, and multi-OTA stays.
- **4. Static Code, Contrast, Bundle Identity & Real-Chrome Playwright (`headless=False`) Verification**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100`** (`Healthy`, `31` files scanned, `0` errors, `0` warnings).
  - Repo-wide `U+2014` em-dash scan across `.py`, `.js`, `.css`, `.html`, `.md`, `.json`, `.bat`: **`0` hits**.
  - WCAG contrast check (`.antislop/skills/antislop-human/contrast-check.py`): **`11/11` pairs PASS** (`5.16:1` to `17.79:1`).
  - Byte identity verified across `Japan_Deals_App.html`, `dashboard/index.html`, and `public/index.html` (`6,554,665` bytes, SHA-256 `de4907501dc8c3ea649d82a910584ef9f06c50b66ba269f83989e1e492c3a33d`).
  - **Local `public/index.html` (`headless=False`)**: Verified across `390x844` No-JS, `390x844` JS, `390x844` `200%` (`32px`) zoom, `768x1024` JS, and `1440x900` JS (`0` console/page/HTTP errors, `0` horizontal overflow, `0` controls `< 44x44px`, `0` broken images across `69` combos + `285` hotels, `#ikyu-onsen-nav` 9 macro chips & dynamic sub-area chips, `48 -> 96 -> 689` pagination, `GSI` default basemap with `9/9` tiles loaded, `24` Yuru Camp cards, `<dialog id="photo-lightbox">` `1 / 5 -> 2 / 5` + `Escape`).
  - **Live Firebase Hosting (`https://japan-family-deals-hk.web.app`, `HTTP 200`, `headless=False`)**: Verified across `390x844` and `1440x900` (`0` console/page/HTTP errors, `0` horizontal overflow, `0` controls `< 44x44px`, `0` broken images across `78` Kyushu sub-area + `69` combos + `6` multi-OTA + `285` hotels + `144` Yuru Camp, `66` `#pkg-onsen-area` options, `48 -> 96 -> 689` pagination, `49` `.btn-ota` buttons & `105` `.tag-dedupe` badges, `OSM` default basemap with `9/9` `tile.openstreetmap.org` tiles loaded, `#yurucamp-chips` `YAMANASHI=9`/`ALL=24`, and `<dialog id="photo-lightbox">` `1 / 5 -> 2 / 5` + `Escape`).


## 16. Complete 32-Spot / 28-Onsen Yuru Camp Pilgrimage Audit & UI/Engineering Performance Review (2026-12-05)

- **Audit Timestamp**: `2026-12-05T06:58:00Z` (`2026-12-05 14:58 +08:00`)
- **Verdict**: **PASS**
- **1. Complete《搖曳露營△》Onsen Pilgrimage Verification (`analysis/yurucamp_spots_c.py`, `scrapers/photo_yuru_specs.py`)**:
  - Cross-checked all anime/movie/manga chapters (`第1-3季`, `へやキャン△`, `劇場版`) and added **8 previously missing canonical onsen pilgrimage locations** (`24 -> 32` total spots; **`28` onsen pilgrimage spots**, `100%` equipped with `5` HTTP-200 verified real photos, `3` `nearby_spots`, and 3-step car-free transit + winter road safety notes):
    1. `YC-SAWADA-SEIRYU`: 西伊豆 **沢田公園露天風呂** ＆ **海辺のかくれ湯 清流**（第2季第11話 志摩凜清晨「抜け駆け温泉」斷崖海景露天風呂）
    2. `YC-SANOGAWA-NANBU`: 山梨南部町 **佐野川溫泉** ＆ **森のなかの温泉 なんぶの湯**（第2季第4話 千明×葵硫磺源泉湯 ＆《へやキャン△》第7話南部町）
    3. `YC-NARADA-MISATO`: 山梨早川町 **奈良田溫泉 白根館 (女帝の湯)** ＆ **光源の里温泉 ヘルシー美里**（第2季第7-8話 志摩凜×櫻姐早川町秘湯巡禮）
    4. `YC-JUKKOKU-YAMANOYU`: 山梨富士川町 **十谷溫泉「山の湯」(作中：峠の湯)** ＆ 大柳川渓谷（第3季第9話 志摩凜櫻花獨旅陡坡秘湯＋冬山避雷提示）
    5. `YC-ISAWA-ASHIYU`: 山梨笛吹市 **石和溫泉鄉** ＆ **石和源泉足湯ひろば**（《劇場版》＆第3季登場・JR 特急 90 分直達）
    6. `YC-KAWANE-SL`: 靜岡島田市 **川根溫泉 ふれあいの泉**（第3季第2-3話 大井川鐵道篇・浸露天風呂睇 SL 蒸氣火車過鐵橋）
    7. `YC-UMEGASHIMA-KUCHISAKAMOTO`: 靜岡葵區 **口坂本溫泉浴場** ＆ **梅ヶ島溫泉「黄金の湯」**（第3季第4-5話 志摩凜×綾乃オクシズ山道秘湯）
    8. `YC-ARAFUNE-TOGENOYU`: 群馬・輕井澤線 **碓氷峠 天然溫泉「峠の湯」** ＆ **下仁田 荒船の湯**（第3季第10-12話／群馬長野編 廢線步道紅磚溫泉）
  - Also updated `YC-SUMATAKYO` to explicitly highlight **寸又峽溫泉 町營露天風呂「美女づくりの湯」(第3季第6話)**.
- **2. UI, Data Precision & Engineering Speed Improvements**:
  - **Client Payload Slimming (`analysis/dashboard_builder.py`)**: Stripped scraper-only fields (`photo_candidates`, `ikyu_area_hint`, `scraped_at`, `child_policy_note`, `coupon_applied`) from inline client JSON, reducing `Japan_Deals_App.html` / `public/index.html` by **~520 KB** (`6,554,665` -> `6,034,545` bytes) even after adding 8 new 5-photo pilgrimage spots.
  - **Idle-Deferred Tab Rendering & Search Indexing (`dashboard/app.js`, `dashboard/onsen_catalog.js`)**: Active tab renders synchronously on `DOMContentLoaded` while background tabs warm via `requestIdleCallback` (with instant on-demand render on tab switch), cached `collectTaxonomy`, pre-indexed lowercase `h._q` search haystacks, and added `100ms` input debouncing on `#htl-search` and `#yurucamp-search`.
  - **Cross-Filter State & Homonym Fixes (`dashboard/onsen_catalog.js`, `analysis/onsen_taxonomy.py`, `analysis/hotel_deduper.py`)**:
    - Fixed wave-dash (`〜` vs `~`) normalization in `hotel_deduper.py`, merging 2 remaining cross-OTA punctuation variants (`689 -> 687` strictly unique hotels).
    - Fixed Shiga Kusatsu (`ＪＲ草津駅` -> `琵琶湖・おごと溫泉`), Fukuoka Hoshino (`星野村` -> `原鶴・筑後川・柳川溫泉`), and West Izu (`堂ヶ島ニュー銀水` / `ゆるり西伊豆` / `あたら夜 西伊豆` -> `西伊豆・堂ヶ島・土肥溫泉`, `4` properties; `49/49` official Ikyu Onsen sub-areas populated).
    - Upgraded `睇附近過夜溫泉` (`jumpToHotelZone`) to jump directly to the matching official Ikyu Onsen sub-area (`#htl-onsen-area`) and auto-clear stale `#htl-search` / `#htl-city-chips` when switching Ikyu Onsen chips; synced `#nav-count-combos` (`250`) with deduplicated `#pkg-summary-text`, and added live counts + `#yurucamp-search` to `#yurucamp-box`.
- **3. Static & Real-Chrome (`headless=False`) Verification**:
  - `aislop`: **Score `100/100`** (`32` files, `0` errors, `0` warnings); `0` `U+2014` em dashes; byte-identical `Japan_Deals_App.html` == `dashboard/index.html` == `public/index.html` (`6,034,545` bytes, SHA-256 `ad73f6298deef9b3f57e793afad9f0f4e199e5976fc02ac663d27f6ea1854955`).
  - Playwright real Chrome (`headless=False`) verified across `390x844` No-JS, `390x844` JS, and `1440x900` JS on local and live `https://japan-family-deals-hk.web.app` (`0` console/page/HTTP errors, `0` overflow, `0` controls `< 44x44px`, all `32` Yuru Camp spots & `28` onsens verified).


## 17. Full-Screen Interactive Map Mode & Twice-Daily Live Refresh Verification (2026-12-09)

- **Audit Timestamp**: `2026-12-09T07:48:00Z` (`2026-12-09 15:48 +08:00`)
- **Verdict**: **PASS**
- **Full-Screen Map Capabilities (`dashboard/leaflet_map.js`, `dashboard/gallery_spots.css`, `dashboard/template.html`)**:
  - Added dual `>= 44x44px` full-screen toggles: toolbar `#map-fullscreen-btn` (`⛶ 全螢幕地圖` / `✕ 退出全螢幕`) and floating Leaflet top-right control `#map-canvas-fs-btn` (`⛶ 全螢幕` / `✕ 退出全螢幕`).
  - Hybrid viewport full-screen (`position: fixed; inset: 0; width: 100vw; height: 100dvh`) + `document.documentElement.requestFullscreen()` native OS fullscreen (with graceful iOS Safari / webview fallback) so `<dialog id="photo-lightbox">` works natively above the full-screen map.
  - Added `#map-detail-toggle` (`收起詳情面板` / `展開詳情面板`) inside full-screen mode to expand the map canvas to full viewport width/height (`1412x733` on `1440x900`, `370x682` on `390x844`), auto-reopening the drawer when any pin is clicked.
  - Layered `Escape` handling (closes open photo lightbox first, exits full-screen map second) and auto-exit when jumping via `睇此區過夜溫泉名單` (`jumpToHotelZone`), preserving current map center/zoom across resize (`invalidateKeepView`).
- **Gates**: `aislop` = `100/100` (`32` files, `0` errors, `0` warnings), `0` `U+2014` em dashes, and Playwright (`headless=False`) local + live `https://japan-family-deals-hk.web.app` (`390x844` & `1440x900`) `100%` PASS.


## 18. V1 Trip Puzzle Planner (行程拼圖規劃器) Audit (2026-12-09)

- **Audit Timestamp**: `2026-12-09T10:48:20Z` (`2026-12-09 18:48 +08:00`)
- **Verdict**: **PASS**
- **1. Static, Contrast & Bundle Parity Gates**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100`** (`Healthy`, `33` files, `0` errors, `0` warnings).
  - Repo-wide `U+2014` em-dash check across `.py`, `.js`, `.css`, `.html`, `.md`: **`0` hits**.
  - Byte-identical bundle parity: `Japan_Deals_App.html` == `dashboard/index.html` == `public/index.html` (`6,059,719` bytes, SHA-256 `a76c606d0e1f65dbe2e964d325eea2bf204da23609491c04392faba091d92615`).
  - WCAG AA/AAA (`>= 4.5:1`) contrast check across `15` Trip Puzzle & Tab UI pairs (`#puzzle-dock`, `.puzzle-plan-btn`, `.tab-btn`, `.pz-seg-*`, `.pz-warn-box`, `.puzzle-add-btn.is-in-puzzle`, `.pz-step-btn`, `.pz-preset-btn`, `.pz-map-pin-badge`, `#puzzle-swap-dialog`): **`15/15` PASS** (`5.16:1` to `17.79:1`).
- **2. Real-Chrome (`headless=False`) Local Verification (`public/index.html`)**:
  - **Viewports & A11y**: Verified `390x844` No-JS (`6` CSS radio tabs, `#panel-puzzle .no-js-only` visible, `0` overflow, `0` controls `< 44x44px`), `390x844` JS across all `6` tabs, `390x844` `200%` (`32px`) zoom, `768x1024` JS, and `1440x900` JS across all `6` tabs -> `0` console/page/HTTP errors, `0` horizontal overflow, `0` interactive controls `< 44x44px`, and `0` broken images (`checkedImgs`: `6/6` combos, `10/10` routes, `3/3` hotels, `1/1` puzzle).
  - **Interactive Trip Puzzle Flows**:
    - Added 1 flight (`平機票`) + 2 onsen stays (`酒店溫泉`): `#puzzle-dock` rendered (`🧩 已選機票 / 2站 · 已拼 10/5 晚 · 4人約 HK$15,996`) and `#nav-count-puzzle` updated to `2`; clicking `打開行程拼圖` switched to `#tab-puzzle` and hid `#puzzle-dock`.
    - `+1晚` / `-1晚` auto-cascaded sequential check-in/check-out dates across stops (`2027-01-14 -> 2027-01-20`, stop 2 `2027-01-19 -> 2027-01-20`) and rewrote OTA booking URLs (`staynight=5` -> `staynight=6`); `↓下移` reordered stops cleanly.
    - Verified gap warning (`⚠️ 尚欠 1 晚未拼好：02-19 至 02-20`), overflow warning, and return-airport mismatch warning (`最後一站喺「Sapporo」/「Nagano」`, return `FUK`/`NRT`); manual nightly HK$ override (`1234` + `Enter`) updated 4-pax total (`HK$17,243`), and status select updated to `booked` (`✅ 已訂妥`).
    - `#puzzle-swap-dialog` (`🔄 換同區拼圖`) listed `8` same-area alternatives, swapped stop 1 updating total (`HK$13,712`), and closed cleanly on `Escape`.
    - Verified `方案 A` <-> `方案 B` comparison banner, `localStorage` (`jp_family_puzzle_v1`) persistence across `page.reload()`, `#puzzle=` share URL loading in a fresh `1440x900` browser context (`2` stops restored), 3-stop route import from `雙溫泉地圖` (`3` stops), and `🗺️ 喺地圖睇我的拼圖路線` (`11` Leaflet overlay SVG paths + `3` `.pz-map-pin` markers), with `#puzzle-dock` hidden in `has-map-fullscreen` and restored on `Escape`.
  - **Regression Checks**: Verified `685` strictly unique hotels (`uniqIds=685`, `uniqNames=685`), `49/49` official Ikyu Onsen sub-areas, `156` flights, `440` matched packages, `132` 3-stop routes, `32` Yuru Camp spots, and `#photo-lightbox` open/close.
- **3. Live Firebase Hosting Verification (`https://japan-family-deals-hk.web.app`)**:
  - Verified `390x844` and `1440x900` across all `6` tabs, `#puzzle-dock`, `#puzzle-swap-dialog` (`8` candidates), `#puzzle=` share URL restore (`2` stops), and `🗺️ 喺地圖睇我的拼圖路線` (`20` SVG overlay paths, `2` `.pz-map-pin` markers, `9/12` loaded OSM tiles visible): `0` console errors, `0` page errors, `0` HTTP `>= 400` errors, `0` broken images, `0` horizontal overflow, and `0` interactive controls `< 44x44px`.


## 19. Independent Price Parity, Bidirectional Spot<->Hotel Puzzle & Live OTA Audit (2026-12-10)

- **Audit Timestamp**: `2026-12-09T23:31:00Z` (`2026-12-10 07:31 +08:00`)
- **Verdict**: **PASS (with transparent Akamai WAF / stale-cache disclosure on Ikyu `00030869` & `00080014`)**
- **1. Mathematical, Data Invariant & Static Gates**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100`** (`Healthy`, `34` files, `0` errors, `0` warnings).
  - Repo-wide banned-string scan across `.py`, `.js`, `.css`, `.html`, and compiled `public/index.html`: **`0` hits** for `(Rakuten JP`, `median)`, `其他平台最低參考`, and `U+2014` em dashes.
  - Byte-identical bundle parity: `Japan_Deals_App.html` == `dashboard/index.html` == `public/index.html` (`7,070,581` bytes, SHA-256 `87632e7912efa4badc55ce03d3f3cd07342ad8e16fed0effeb1ae0715a74b58`).
  - `100%` Hotel Invariants (`685/685` hotels + all `ota_best_quotes` / `period_quotes` in both `data/hotels_deals.json` and embedded `window.DEALS_DATA`): `net_jpy > 0`, `abs(net_jpy * 0.048736 - post_coupon_total_hkd) <= 0.1`, `abs(post_coupon_total_hkd / nights - per_night_hkd) <= 0.1`, `same_period_ota_quotes` strictly match primary `period_bucket`, and `0` `&st=1` or `discsort=1` parameters in any Ikyu `booking_url`.
  - `100%` Package Invariants (`440/440` packages in both `data/matched_packages.json` and embedded `window.DEALS_DATA`): `abs(pricing["combined_true_hkd"] - (flight["true_total_4pax_hkd"] + hotel["post_coupon_total_hkd"])) < 0.1`.
- **2. Live Japanese OTA Landing-Page Parity (Playwright `headless=False`)**:
  - **Ikyu.com (`adc=1&cac=1&cbc=1&cid=...&cod=...&lc=5&ppc=2&rc=1&si=1&top=rooms`, zero `&st=1`)**:
    - `00030869` (`あわら温泉グランドホテル 湯めぐりの宿`, `2026-12-23` 5N): initial visit returned `HTTP 200` (`大人2名` + `子供2名`), displaying `303,960円` / `243,170円` / `229,570円` (plus lower plan/room options `127,680円`-`158,080円`), vs cached `183,600円` -> `145,045円` (`HK$7,069`) because Ikyu Akamai WAF returned `403` during live scraper refresh (and also returned `403` on subsequent Playwright revisit; stopped immediately without bypassing per policy).
    - `00080219` (`コンフォートホテル豊川`, `2027-02-15` 5N): `HTTP 200` (`大人2名` + `子供2名`), live `52,700円` list / `47,132円`-`50,065円` net matched cached `list=52,700` / `net=47,430`.
    - `00080014` (`リッチモンドホテル松本`, `2027-01-14` 5N): `HTTP 200` returned `システムエラーが発生しました - 一休.com` (live plan/inventory unavailable).
  - **Rakuten Travel JP (`53397`, `147546`)**: Both `HTTP 200` (`大人2` + `子供2`), live `33,700円` vs cached `33,915円` (`53397`) and live `49,975円` vs cached `49,376円` (`147546`).
  - **JTB Japan (`1218003`, `1529103`, `roomassign=m2a2`)**: Both `HTTP 200` (`4名1室`), exact parity `76,560円` == `76,560円` and `128,000円` == `128,000円`.
- **3. Real-Chrome (`headless=False`) Local + Live HTTPS (`https://japan-family-deals-hk.web.app`) E2E Audit**:
  - Caught & verified fix for `locLabel(city, h, cityZh)` in `dashboard/onsen_catalog.js` (added default `CITY_ZH` fallback so Spot<->Hotel matcher shows `東京 · 修善寺・伊豆長岡溫泉` instead of raw English `Tokyo`).
  - Verified on both `public/index.html` and live `https://japan-family-deals-hk.web.app` (`390x844` `100%` & `200%` zoom, `1440x900` all `6` tabs):
    - `溫泉地圖` tab crisp on `1` line (`56.8x51.5px`, `titleLines=1`); `あわら温泉グランドホテル` card shows `東海・北陸 · 加賀・和倉・蘆原溫泉`, `HK$1,414 / 晚`, `5晚實付 HK$7,069 (官網 ¥145,045 · 原價 ¥183,600)`, `已扣官網即時積分／優惠 -¥38,555`, and zero `其他平台最低參考`.
    - Sticky `#puzzle-dock` compact (`58px` height `<= 68px`, `body.has-puzzle-dock`, `0` overlap over page controls).
    - **HK$0** cross-tab parity verified on both primary-quote combo (`ホテルマイステイズ羽田`, `HK$13,470` == `HK$13,470`, `diff=0`) and non-primary `hotel_quote` combo (`コンフォートホテル豊川`, `HK$12,325` == `HK$12,325`, `diff=0`).
    - Mode 1 (`🎯 先揀景點 → 搵附近酒店`), Mode 2 (`🏨 先揀酒店 → 配附近景點`), per-stop attraction checklist, `方案 A vs 方案 B` summary, `📑 複製方案 A → B 對比`, cross-tab `🧩 搵附近酒店` from hotel spot pill, and `🧩 先揀此聖地搵酒店` from Yuru Camp cards all PASS.
    - `0` console errors, `0` page errors, `0` HTTP `>= 400` errors, `0` broken in-viewport images, `0` horizontal overflow (`100%` & `200%` zoom), `0` interactive controls `< 44x44px`, and `10/10` WCAG contrast pairs PASS (`min=7.25:1 >= 4.5:1`).


## 20. Wave 7+8 Nagoya / Chubu / Hokuriku Attractions, Spot Photos, Japanese Reviews & Whole-App Upgrades Audit (2026-12-10)

- **Audit Timestamp**: `2026-12-10T01:00:00Z` (`2026-12-10 09:00 +08:00`)
- **Verdict**: **PASS**
- **1. Gate 1 - Data, HTTP-200 Spot Photo & Price-Parity Invariants**:
  - **Payload Diet & Bundle Parity**: `Japan_Deals_App.html` == `dashboard/index.html` == `public/index.html` (`5,341,875` bytes = `5.09 MB` `<= 5.3 MB`, SHA-256 `9ba589a33204563b6f41edc1b6891805783e9300879e6fd860a2e5d9419f0d30`). `zone_transits` (`59` zones) hydrates `685/685` (`100%`) hotel transit metadata cleanly without missing fields.
  - **Attraction & Hotel Matching Coverage**: `52` curated `extra_spots` (`NAGOYA`: `17`, `CHUBU`: `18`, `HOKURIKU`: `17`) plus hotel `nearby_spots` yield `NAGOYA` (`35` spots), `CHUBU` (`18` spots), and `HOKURIKU` (`20` spots) in `window.DEALS_DATA`, and `100%` of spots match `>= 1` nearby hotel.
  - **100% `spot_media` Schema & Live HTTP-200 Photo Verification**: `402/402` entries cover `100%` of `extra_spots`, hotel `nearby_spots`, and `32` `yuru_camp_spots` with zero `wikimedia.org` URLs, zero empty/SVG `photo_url` values, authentic Japanese `quote_ja` (verified Hiragana/Katakana characters, zero mojibake, zero `U+2014`), valid Cantonese `summary_zh`, `rating >= 3.5`, `review_count > 0`, and `https://` `source_url`. Stratified random sample across all `9` regions + Yuru Camp (`38/38` spots) tested live with `httpx` (`Referer: https://japan-family-deals-hk.web.app/`) returned `100%` `HTTP 200` `image/jpeg` (`>= 3000` bytes).
  - **Dead Ikyu Cleanup & Price-Parity Invariants**: `00080014` (`リッチモンドホテル松本`) pruned from `data/hotels_ikyu.json` and client bundle; `リッチモンドホテル松本` resolves cleanly via live `Rakuten Travel JP` (`HTL-NGN-20270204-017`, `net_jpy=69300`, `post_coupon_total_hkd=3365.97`). All `685/685` hotels + quotes and `440/440` packages show `0` JPY/HKD/package drift (`fx_rate=0.048571`), `0` `&st=1`/`discsort=1` in Ikyu URLs, and `0` occurrences of `(Rakuten JP`, `其他平台最低參考`, `median)`, or `U+2014` repo-wide.
- **2. Gate 2 - `aislop` Static Code & WCAG Contrast Gate**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public/index.html,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100`** (`Healthy`, `39` files, `0` errors, `0` warnings).
  - **Modified / Added File Line Counts**: `analysis/chubu_hokuriku_spots.py` (`103L`), `analysis/dashboard_builder.py` (`256L`), `analysis/nearby_data.py` (`303L`), `analysis/nearby_data_ext.py` (`106L`), `analysis/nearby_spots.py` (`265L`), `analysis/ssr_cards.py` (`385L`), `analysis/value_ranker.py` (`399L`), `scrapers/daily_refresh.py` (`170L`), `scrapers/spot_media_scraper.py` (`344L`), `scrapers/spot_media_specs.py` (`164L`), `dashboard/app_enhancements.js` (`115L`), `dashboard/app.js` (`423L`), `dashboard/gallery_spots.js` (`279L`), `dashboard/gallery_spots.css` (`235L`), `dashboard/leaflet_map.js` (`424L`), `dashboard/map_routes.js` (`315L`), `dashboard/onsen_catalog.js` (`394L`), `dashboard/puzzle_spots.js` (`411L`), `dashboard/trip_puzzle.js` (`408L`), `dashboard/trip_puzzle.css` (`267L`), `dashboard/styles.css` (`421L`), `public/sw.js` (`45L`).
  - **WCAG AA/AAA Contrast**: `18/18` Wave 7+8 UI pairs PASS (`6.44:1` to `17.79:1`, all `>= 4.5:1`).
- **3. Gate 3 & Gate 4 - Real-Chrome (`headless=False`) Local (`public/index.html`) + Live HTTPS (`https://japan-family-deals-hk.web.app`) E2E Audit (`1440x900` & `390x844`)**:
  - **PWA Service Worker**: `/sw.js` served `HTTP 200` on `https://japan-family-deals-hk.web.app/sw.js` with active registration on scope `https://japan-family-deals-hk.web.app/`.
  - **Meal-Plan Filters & Badges**: `#pkg-meal` (`two_meals: 4`, `breakfast: 12`, `room_only: 12`, `ALL: 12`) on `#panel-combos` and `#htl-meal` (`two_meals: 48`, `breakfast: 48`, `room_only: 48`, `ALL: 48`) on `#panel-hotels` filter cleanly and render `🍱 一泊二食` / `🥐 包早餐` / `🛏️ 素泊無餐` badges.
  - **Region Chips, Photos, Reviews & Lightbox (`#tab-puzzle`)**: `🏯 名古屋・愛知 (18)`, `🏔️ 中部 (21)`, `🦀 北陸 (17)` chips verified; clicking each renders loaded `<img>` (`complete && naturalWidth > 100`), `★` rating, Japanese `「...」` quote, and Cantonese `親子重點`. `#photo-lightbox` opened with loaded image (`naturalWidth=640`) and closed cleanly.
  - **Spot-First Matcher, Preset 3, Gap Filler & Map Pins**: Picked `福井縣立恐龍博物館`, `吉卜力公園`, and `白川鄉合掌村` -> verified 2A+2C `HK$`/`¥` and transit recommendations, clicked `🧩 揀此酒店入拼圖`, verified `HK$0` drift (`HK$656/晚`). Verified Preset 3 (`3` stops), Smart Return-Airport Gap Filler (`去找呢段住宿` -> `#htl-city-chips` filtered to `Tokyo`), `3` `.pz-spot-map-pin` markers on Leaflet puzzle overlay, Map Inspector `🧩` buttons (`先揀此聖地搵酒店` & `加入行程拼圖`), `.spot-rich-card` thumbnails (`40` in `#panel-combos`, `149` in `#panel-hotels`), and `32` Yuru Camp Japanese `口コミ` boxes.
  - **Zero Errors & Accessibility**: `0` console errors, `0` page errors, `0` HTTP `>= 400` errors, `0` broken visible images, `0` horizontal overflow (`100%` & `200%` zoom across `1440x900` and `390x844`), and `0` interactive controls `< 44x44px`.



## 21. Wave 9 Spot Photo Own-Gallery Audit & Cantonese Family Review Synthesis (2026-12-10)

- **Audit Timestamp**: `2026-12-10T06:26:00Z` (`2026-12-10 14:26 +08:00`)
- **Verdict**: **PASS**
- **1. Photo Own-Gallery Forensic Fix & HTTP Verification**:
  - **Root Causes Eliminated**:
    1. Updated `scrapers/spot_media_scraper.py` to truncate Jalan HTML before `id="aroundSpot"` / `周辺の観光スポット` so nearby-attraction sidebar thumbnails are never grabbed ahead of each venue's own `og:image`, `pictureGallery`, and pre-aroundSpot `kuchikomi` images.
    2. Added prefecture verification (`spt_<2digits>` + `<th>所在地</th>` named-prefecture check safe for designated cities) and `SPOT_JA_OVERRIDES` exact venue titles (`彫刻の森美術館`, `LEGOLAND`, `チームラボプラネッツ`, `嵯峨野トロッコ列車`, `高山市三町伝統的建造物群保存地区`, `富士山パノラマロープウェイ`, `西の河原露天風呂`).
    3. Removed global `valid_pool` and city-hotel bedroom fallbacks; implemented per-spot primary deduplication and upgraded `data/verified_photos.json` (`yuru_photos`).
  - **Verified Counts**: `402/402` unique spot primary photos (`399/402` direct Jalan matches, `3,769` `HEAD 200 image/*` verified CDN URLs), `32/32` unique `yuru_photos` primary photos, and `685/685` unique hotel primary photos (`0` cross-OTA ID mismatches).
- **2. Zero Raw Japanese Quotes & Bespoke 4-Point Cantonese Summaries**:
  - Authored and validated all `402/402` bespoke profiles across `data/spot_profiles/shard_1..5.json` (`play_zh`, `family_zh`, `why_go_zh`, `skip_if_zh`) with `analysis/spot_summary_builder.py` asserting `0` Japanese Hiragana/Katakana in summary fields, `0` banned boilerplate strings, `0` `U+2014` em dashes, and explicit long-term closure warning for `下仁田 荒船の湯`.
  - Updated `analysis/nearby_spots.py`, `dashboard/gallery_spots.js`, `dashboard/puzzle_spots.js`, `analysis/ssr_cards.py`, `dashboard/gallery_spots.css`, and `dashboard/trip_puzzle.css` to remove `quote_ja` / `口コミ`, render structured `.spot-brief-list` rows, and keep `aislop` at **`100/100`** (`41` files, `0E/0W`) plus WCAG contrast `11.85:1`, `6.44:1`, and `5.16:1` PASS.
- **3. Rebuild, Local & Live HTTPS (`https://japan-family-deals-hk.web.app`) Chromium Audit**:
  - `Japan_Deals_App.html` / `public/index.html`: `5,789,066` bytes (`5.52 MB`), SHA-256 prefix `3888492528eade3f`, `0` `"quote_ja"`, `0` `"口コミ"`, `0` `HOTEL/104683` fallbacks, `0` `U+2014`.
  - Playwright Chromium (`1440x900` & `390x844`, local HTTP + live HTTPS `https://japan-family-deals-hk.web.app`): `HTTP 200`, `0` console/page/HTTP errors, `0` broken visible images, `0` raw quotes, `0` overflow (`390/390` & `1440/1440`), `0` interactive controls `< 44x44px`, and verified live `verify_spot_hotel_mobile_390.png`, `verify_spot_puzzle_1440.png`, `verify_yurucamp_1440.png`.


## 22. Wave 10 Live Airfare & Codeshare Nuance Cross-Audit, Sold-Out Xmas Hotel Purge, Hourly Refresh Infra & In-App Live Sync Audit (2026-12-10)

- **Audit Timestamp**: `2026-12-10T09:11:00Z` (`2026-12-10 17:11 +08:00`)
- **Verdict**: **PASS**
- **1. Gate 1 - Independent Live Airfare Cross-Audit, Sold-Out Xmas Hotel Purge & Hourly Infra Verification**:
  - **Audit Blocks Caught & Resolved Before Deploy**:
    1. Caught broken `google_flights_url` on round-trip flights where `hl=zh-HK` paired with English `returning` failed Google Flights' `zh-HK` NLP parser (`0` `li.pIav2d` cards loaded); fixed across `scrapers/flight_meta.py`, `dashboard/flight_refresh_ui.js`, `analysis/ssr_cards.py`, and all `230/230` deals in `data/flights_deals.json` using verified `zh-HK` queries (`HKG 去 <dest> <d1> 至 <d2> 2位成人 2位兒童` / `HKG 去 <dest> <d1> 單程 2位成人 2位兒童`), loading `4-38` live 2A+2C HKD cards per route.
    2. Caught `0` `NGO <-> HND/NRT` Open-Jaw deals on `12/23-1/3` and `12/23-1/2` due to `--mode ngo-tyo` merge gap; scraped and merged `8` bidirectional `NGO<->HND/NRT` live `2026-12-10` Open-Jaw deals (`12/23-1/3` `NGO->NRT` `UO684/UO857` **HK$17,907** incl. bags, saving **HK$3,443** vs `NGO` RT `HK$21,350`).
  - **12/12 Independent Live Browser Cross-Audit (`2A+2C ages 10 & 7`, `2026-12-10`)**:
    - `12/23 -> 1/3` school-safe (`2027-01-03` HKG arrival): `NRT` `UO646/CX5857(UO857)` base `HK$12,737` (true `HK$14,417`) vs Google Flights HK live `HK$12,384`; `NGO` `UO684/UO681` base `HK$19,670` (true `HK$21,350`) vs GF live `HK$20,024` (and `CX532/CX563` `HK$30,675` vs GF `HK$29,090-31,158`); `KIX` `HB2580+MM23/UO111` base `HK$17,468` (true `HK$17,818`) & `HX612/HX617` `HK$18,526` vs GF `HK$16,600-19,090`; `FUK` `UO668/UO867` base `HK$14,689` (true `HK$16,369`) vs GF `HK$12,692-13,492`; Open-Jaw `NGO->NRT` `UO684/UO857` base `HK$16,227` (true `HK$17,907`) vs GF live OW `HK$6,892 + HK$9,335 == HK$16,227` (`HK$0` drift).
    - `12/23 -> 1/2` early return: `OKA` `UO824/UO821` base `HK$11,604` (true `HK$13,284`) vs GF `HK$11,340`; `HND` `UO622/UO625` base `HK$13,879` (true `HK$15,559`) vs GF `HK$13,108`.
    - Alternative Xmas windows: `12/22 -> 1/2` `NGO` `CI910+CI150/CI155+CI919` (incl. 23kg bags) `HK$13,113` vs GF `HK$13,490` (and `UO` nonstop `HK$12,624` base); `12/20 -> 12/30` `OKA` `BR868+BR186/BR113+BR869` (incl. 23kg bags) `HK$10,746` vs GF `HK$10,780` (`HK$34` diff); `12/24 -> 1/3` `NRT` `UO652/CX5857(UO857)` base `HK$12,231` (true `HK$13,911`) vs GF `HK$11,784-12,384`.
    - Codeshare & `+1日` traps: `CX5628(UO628)/CX5857(UO857)` `12/24-1/3` confirmed operated by HK Express on GF (`HK$4,652` OW, 0 checked bags); `12/23-1/3` `NGO` `UO684/UO685` (`20:40->00:30+1`, `2027-01-04` HKG arrival, `HK$17,442`) verified `school_safe_jan3=False, school_safe_arrival=False`.
  - **Flight, Hotel, Package & Bundle Invariants**:
    - `230/230` fresh `2026-12-10` flights (`0` pre-`2026-12-10` stale flights, `30/30` `CX5000-5999` codeshares marked `is_codeshare=True` & `baggage_included=False`, `0` `+1日` or `>6h` layovers marked `school_safe_jan3=True`, `0` expired Kayak `/f94d82...` hash URLs, `0` math errors).
    - `594/594` deduplicated 3-OTA hotels (`408` Rakuten + `239` JTB + `95` Ikyu = `742` quotes after pruning sold-out Xmas ghosts; `0` FX drift at `0.048571`, `0` `&st=1`/`discsort=1`, `594/594` HTTP-200 property `photo_url`, `8/8` live Chubu/Nagano/Hokuriku Xmas hotel spot-checks `AVAILABLE_OK`), and `464/464` matched packages (`0` HKD math drift).
    - Byte-identical `Japan_Deals_App.html == dashboard/index.html == public/index.html` (`6,118,303` bytes, SHA-256 `85d1a789f75cceba...`), `1:1` `public/deals_live.json` (`4,262,747` bytes) matching `window.DEALS_DATA` + `refresh_meta`, and `0` `U+2014` em dashes repo-wide.
  - **Hourly Automation & Cache-Bypass Infra**:
    - `sidecar.json` set to `CRON_TZ=Asia/Hong_Kong 0 * * * *`; `scrapers/daily_refresh.py` runs hourly `--fast-hourly` flight refresh + 3-hourly (`0,3,6,9,12,15,18,21` HKT) 3-OTA hotel refresh without resurrecting sold-out Xmas quotes.
    - Windows Scheduled Task `JapanDealsHourlyRefresh` verified `State=Ready` (`Hidden=True`, `Interval=PT1H`, `pythonw.exe`), `RUN_HOURLY_REFRESH.bat` verified zero-prompt, `public/sw.js` (`jp-family-deals-v2`) verified `no-store` bypass for `deals_live.json` & `/api/`, and silent daemon `http://127.0.0.1:8765/api/status` verified `HTTP 200` (`Access-Control-Allow-Origin: *`).
- **2. Gate 2 - `aislop` & WCAG AA/AAA Contrast**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public/index.html,public/deals_live.json,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100`** (`Healthy`, `44` files, `0` errors, `0` warnings).
  - Live rendered DOM contrast (`1440x900`): `#freshness-badge` `11.85:1` (`is-stale` `8.44:1`), `#btn-live-refresh` `13.84:1`, `.btn-rescrape` `8.44:1`, `.refresh-toast` `9.13:1`, `.school-safe-switch` `9.13:1` / `16.31:1`, `.school-safe-count` `9.37:1`, `.flt-badge-safe` `9.13:1`, `.flt-badge-danger` (`+1日` warning) `7.73:1`, `.flt-badge-codeshare` `8.44:1`, `.flt-ota-bag-line` `9.45:1`, `Google Flights 對比` `13.84:1` (all PASS `>= 4.5:1`).
- **3. Gate 3 & Gate 4 - Real-Chrome (`headless=False`) Local HTTP & Live HTTPS (`https://japan-family-deals-hk.web.app`) E2E (`1440x900` & `390x844`)**:
  - Live `https://japan-family-deals-hk.web.app/deals_live.json` (`HTTP 200`, `4,262,747` bytes, `230` flights / `594` hotels / `464` packages) and `https://japan-family-deals-hk.web.app/sw.js` (`HTTP 200`, active ServiceWorker cache `jp-family-deals-v2`).
  - Verified full flight timetable transparency (flight numbers, dep/arr times, landing date & school-safe/`+1日`/codeshare badges, OTA provider, baggage truth, Kayak & Google Flights CTAs) across `機＋酒`, `平機票`, `溫泉地圖`, and `行程拼圖`.
  - `#flt-school-safe` (`228 <-> 230` flights) and `#pkg-school-safe` toggles cleanly hide/reveal `+1日` flights (`1月4日 00:30 (+1日) 抵港`); clicking `#btn-live-refresh` (`🔄 刷新最新報價`) fetches `/deals_live.json?t=...` (`HTTP 200`, uncached) and updates toast (`✅ 已同步最新雲端報價 (抓取時間 16:58 HKT · 230張機票)`).
  - `0` `console.error`, `0` `pageerror`, `0` HTTP `>= 400`, `0` horizontal overflow (`1425 <= 1440`, `375 <= 390` at `100%` & `200%` zoom), and `0` interactive controls `< 44x44px`.


## 23. Wave 11 Flight Sources 1+2 (Hokuriku KMQ/TOY & Taiwan Sleepover), All 7 Hotel Sources (incl. Jalan.net & Booking.com), 100% Zero-Duplicate Photo Audit & 4x Daily Schedule Audit (2026-12-10)

- **Audit Timestamp**: `2026-12-10T12:54:00Z` (`2026-12-10 20:54 +08:00`)
- **Verdict**: **PASS**
- **1. Pre-Deploy Audit Blocks Caught & Resolved Before Firebase Release**:
  1. **Gate 2 `aislop` Nesting Warnings (`#235` -> `#236`)**: Caught 2 `complexity/deep-nesting` warnings (`score: 98/100`, `0E/2W`) in `scrapers/photo_scraper.py:129` (`_scrape_ikyu_batch` depth 6) and `scrapers/spot_media_scraper.py:214` (`_allocate_disjoint_galleries` depth 7); refactored to `<=` depth 5 and re-verified **`100/100`** (`48` files, `0` errors, `0` warnings).
  2. **Gate 1 `hotels_booking.json` DOM Scrape Artifacts & Chain Substring False-Positives (`#237` -> `#238`)**: Caught 3 non-hotel UI/amenity strings (`"跳至主內容"`, `"6月15日前可免費取消 · 免費 Wi-Fi · 4 位住客"`, `"12月25日前可免費取消 · 免費 Wi-Fi · 4 位住客"`) in `data/hotels_booking.json` plus 2 Hoshino Resorts substring false-positives (`Hoshinosato` & `onsen hotel OMOTO`) in `scrapers/hotel_source_links.py`; purged all 3 artifacts (`39/39` genuine properties), hardened `EXCLUDED_NAMES` in `scrapers/booking_hotel_scraper.py`, mapped `onsen hotel OMOTO` to `https://hotel-omoto.jp/`, and re-enriched all 5 OTA JSON files.
- **2. Gate 1 - Flight Sources 1+2, All 7 Hotel Sources, 100% Zero-Duplicate Photo Proof & 4x Daily Schedule**:
  - **Flights (`380/380` fresh `2026-12-10` deals across all 11 Japan hubs `HND, NRT, NGO, KIX, KMQ, TOY, FUK, OKA, CTS, TAK, SDJ`)**:
    - `0` Mainland China carriers/airports, `0` Manila/SE Asia detour transits, **`0` Tier-3 junk OTAs** (`Kiwi.com, iWofly, Gotogate, Jetabroad, Mytrip, HOPEGOO, eDreams`), `0` `ICN<->GMP` Korea transit airport swaps (`8` `ICN` good-timing transits within `75..300m`), and `0` `2027-01-04` arrivals marked `school_safe_jan3 == True`.
    - Hokuriku & Taiwan Overnight Coverage: **`77` `KMQ` (小松)** deals + **`17` `TOY` (富山)** deals (`94` Hokuriku cards) + **`78` Hokuriku Open-Jaws** (`KMQ<->NGO/NRT/HND/KIX`, `TOY<->NGO/HND/NRT`), and **`38` `taiwan_overnight` (`🌙 台灣過夜瞓1晚`)** deals (`0` marked `long_layover_trap`, `100%` retained by `#flt-school-safe` when landing `<= 2027-01-03`).
    - `380/380` (`100%`) carry verified `https://` `official_airline_url` (14 official airline domains) and `zh-HK` `google_flights_url`.
    - **15/15 Real-Chrome (`headless=False`) Live Flight Cross-Audit**: Verified 15 flights + 8 official airline websites live against Google Flights HK (`2位成人 2位兒童`, `HKD`) and carrier portals (`hkexpress.com`, `cathaypacific.com`, `ana.co.jp`, `evaair.com`, `starlux-airlines.com`, `koreanair.com`, `flypeach.com`, `jetstar.com`), including exact `HK$0` parity on `KMQ` `UO814/UO815` (`2026-12-22..2027-01-02` `HK$12,504` == GF `HK$12,504`; `2027-01-14..2027-01-19` `HK$9,184` == GF `HK$9,184`), `KMQ` Open-Jaw OW `HK$4,972` / `HK$5,372`, Korean Air `HKG-ICN-KMQ` (`2h50m` ICN layover `HK$14,724` OW), and Taiwan `TPE->KIX` sleepover split leg (`HK$3,385-3,612`).
  - **Hotels (`773` canonical unique properties from `961` raw quotes across All 7 Sources) & Packages (`512` packages, `268` Hokuriku)**:
    - All 7 sources integrated: `Rakuten Travel JP` (`408` raw / `317` primary), `JTB Japan` (`239` raw / `206` primary), `Jalan.net` (`180` raw / `150` primary), `Ikyu.com` (`95` raw / `64` primary), `Booking.com` (`39` raw / `36` primary), plus `100%` (`773/773`) `official_website_url` (`公式HP`), `google_hotels_url` (`Google Hotels`), and `2A+2C` `booking_com_url` (`group_adults=2&group_children=2&age=10&age=7&no_rooms=1&selected_currency=HKD`).
    - `0` JPY/HKD/package math drift (`fx_rate = 0.048571`), `0` `&st=1`/`discsort=1` Ikyu params, and **12/12 Real-Chrome (`headless=False`) Live Hotel Cross-Audit** `HTTP 200` (`0` sold-out Xmas ghosts) across `Jalan.net` (`ルートイングランティア小松エアポート`, `名古屋ガーランドホテル`), `Booking.com` (`海茵娜酒店Premier名古屋伏見站前`, `R&Bホテル 名古屋新幹線口`), `Rakuten Travel JP` (`金沢ニューグランドホテルプレステージ`, `リッチモンドホテル松本`), `JTB Japan` (`名鉄イン名古屋金山` exact `17,480円 == 17,480円`), `Ikyu.com` (`グランドメルキュール八ヶ岳` exact `21,259円 == 21,259円`; `粟津温泉 のとや` exact `49,548円 == 49,548円`), `公式HP` (`route-inn.co.jp`, `hennnahotel.com`), and `Google Hotels`.
  - **100% Mathematical, Live HTTP-200 & Visual Zero-Duplicate Photo Audit (`5,148` unique CDN URLs)**:
    - Removed `zone_photos` fallback from `analysis/nearby_spots.py` (`zone_photos` retained strictly as an anti-duplicate blocklist on hotel galleries): **`0` duplicate primary hotel `photo_url` (`773/773` unique)** and **`0` duplicate hotel gallery `photos[]` URLs (`3,296/3,296` unique)**; Kanazawa, Matsumoto/Asama, Takayama, Kamisuwa, and Karuizawa properties each display their own property-authentic gallery.
    - Across all `379` canonical `spot_media` attractions & `32` `yuru_camp_spots`: **`0` duplicate primary `photo_url` (`379/379` unique)**, **`0` duplicate gallery `photos[]` URLs or Jalan image IDs (`1,852/1,852` unique + `153/153` Yuru unique; `0` Shimobe-style rotated galleries)**, and **`0` overlap between any hotel photo and any spot photo**.
    - **`5,148 / 5,148` (`100.00%`)** unique CDN photo URLs verified live `HTTP 200/206` `Content-Type: image/*` (`>= 3000` bytes), plus **20/20** sampled hotel & spot multi-photo galleries (`70/70` rendered `<img>` elements) visually inspected in Real Chrome (`headless=False`).
  - **4x Daily Schedule & Header Cleanup**:
    - `C:\Users\User\.gemini\config\sidecars\japan-deals-daily-refresh\sidecar.json` set to `CRON_TZ=Asia/Hong_Kong 0 6,10,14,19 * * *`.
    - Windows Scheduled Task `JapanDealsScheduledRefresh` verified `State=Ready`, `Hidden=True`, with 4 daily triggers at `06:00, 10:00, 14:00, 19:00` (`JapanDealsHourlyRefresh` & `JapanDealsLiveDaemon` unregistered; `127.0.0.1:8765` daemon stopped).
    - `#btn-live-refresh`, `#btn-force-rescrape`, `#refresh-status-toast`, and all `127.0.0.1:8765` polling completely removed (`0` occurrences); passive header badge displays `🕒 每日 06:00 / 10:00 / 14:00 / 19:00 自動更新`.
- **3. Gate 2 - `aislop 100/100`, Zero Em-Dash, Audit Rule & WCAG AAA Contrast**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public/index.html,public/deals_live.json,dashboard/data_bundle.js,dashboard/index.html,Japan_Deals_App.html" --json`: **Score `100/100`** (`Healthy`, `48` files, `0` errors, `0` warnings).
  - Repo-wide `U+2014` em-dash scan across `.py, .js, .css, .html, .md, .json`: **`0` hits**; `.agents/rules/live-booking-audit.md` (`4,824` bytes) present.
  - Byte-identical bundle parity: `Japan_Deals_App.html == dashboard/index.html == public/index.html == https://japan-family-deals-hk.web.app/` (`8,190,146` bytes, SHA-256 `84a4b9aeae88faba7fd03bb80ae7935490f21f9b7d0eb1d9d642e65a1e1df72a`).
  - Live Real-Chrome computed WCAG contrast (`>= 4.5:1`): passive schedule badge `11.85:1`, `🦀 北陸` active chip `16.74:1`, `🌙 台灣過夜轉機` badge `14.30:1`, `じゃらん 日本站` badge `8.41:1`, `Booking.com` badge `11.53:1`, `去 <航空> 官網直訂` `11.85:1` / `13.84:1`, `公式HP 酒店官網` / `Booking.com 格價` / `Google Hotels 比價` `13.84:1` (all WCAG AAA PASS).
- **4. Gate 3 & Gate 4 - Real-Chrome (`headless=False`) Local & Live HTTPS (`https://japan-family-deals-hk.web.app`) E2E (`1440x900` & `390x844`, `100%` & `200%` zoom)**:
  - Live `https://japan-family-deals-hk.web.app/` (`HTTP 200`, `8,190,146` bytes) and `https://japan-family-deals-hk.web.app/deals_live.json` (`HTTP 200`, `7,202,652` bytes, `Cache-Control: no-cache, no-store, must-revalidate`, `380` flights / `773` hotels / `512` packages).
  - Verified `🦀 北陸 (小松KMQ/富山TOY)` chip (`94` cards), `🌙 台灣過夜瞓 1 晚` filter (`38` cards retained with `#flt-school-safe` ON), `じゃらん Jalan` (`48` cards) & `Booking.com` (`38` cards) hotel source filters, `去 <航空> 官網直訂` / `Google Flights 核實` / `公式HP 酒店官網` / `Booking.com 格價` / `Google Hotels 比價` buttons, and hotel + spot galleries across all 6 tabs.
  - `0` `console.error`, `0` `pageerror`, `0` HTTP `>= 400`, `0` broken visible images, `0` horizontal overflow (`1425 <= 1440` and `375 <= 390` at both `100%` and `200%` zoom), and `0` interactive controls `< 44x44px`. Full-window live desktop (`w11_live_desktop_1440x900.png`) and mobile (`w11_live_mobile_390x844.png`) screenshots captured and verified.




---

## Section 24: Wave 11.1 Taiwan Airlines Full Expansion & 6-Tab Whole-App Review (`2026-12-10 21:50 HKT`)

- **Trigger**: User reported missing Taiwan-carrier flight options (`"u omit taiwan re;ated airlines?"`), requested a full whole-app review (`"Then run whole app review"`), and requested clean browser termination (`"kill al chrome broswer after u done!!!!"`).
- **Root Cause & Fix**:
  1. Generic Google Flights HK queries prioritized direct LCCs (`HK Express=263`), crowding out 1-stop Taipei/Kaohsiung transits (`CI=1`, `BR=9` `KMQ`-only, `JX=5`, `IT=0` standalone). Added protobuf `tfs=` airline-targeted live queries (`scrapers/google_flights_scraper.py`, `scrapers/flight_meta.py`), per-carrier Taiwan sleepover/smooth-transit selection, and dedicated `CI/BR/JX/IT` diversity slots.
  2. Added 1-click `#flt-airline` selector (`ALL`, `TW_ALL`, `CI`, `BR`, `JX`, `IT`, `HK_FSC`, `HK_LCC`, `JP_ALL`, `KR_ALL`), `#pkg-align = TW_AIRLINE`, bilingual Chinese/English carrier names, and high-contrast `🇹🇼 台灣航空` tags (`dashboard/template.html`, `dashboard/flight_refresh_ui.js`, `dashboard/app.js`, fixed 1-line indentation typo in `analysis/ssr_cards.py:315`).
  3. **Whole-App Review Geography Catch & Fix**: Audited all `773` hotels and top ranked combos; caught `コンフォートホテル豊川` (`名鉄 諏訪町 駅`, Aichi/Chubu) misclassified as `Nagano` due to bare `"諏訪"` substring match in `scrapers/ikyu_onsen_areas.py:282`. Tightened rule to `"上諏訪", "下諏訪", "諏訪湖", "諏訪市", "諏訪IC"`, corrected both records in `data/hotels_ikyu.json` to `"Nagoya"`, rebuilt `value_ranker`, and redeployed live.
- **Final Live HTTPS Verification (`https://japan-family-deals-hk.web.app`, SHA-256 `08b529cb28aa7a08`, `8,704,468` bytes, `all_failures: []`)**:
  - **Byte Parity & Schedule**: `Japan_Deals_App.html == dashboard/index.html == public/index.html == live HTTPS` (`true`); `sidecar.json` == `CRON_TZ=Asia/Hong_Kong 0 6,10,14,19 * * *`; Windows Task `JapanDealsScheduledRefresh` == `Ready`; `0` manual header refresh buttons; `0` `U+2014` em dashes.
  - **Flights (`486` total, `484` school-safe)**: `TW_ALL=267` (`tw_badges_rendered=267`), `CI` 中華航空 `= 82` (`81` safe, `39` short / `43` overnight, `10` hubs, from `HK$13,162`), `BR` 長榮航空 `= 85` (`40` short / `45` overnight, `9` hubs, from `HK$11,142`), `JX` 星宇航空 `= 89` (`20` short / `69` overnight, `8` hubs, from `HK$14,680`), `IT` 台灣虎航 `= 94` (`13` short / `81` overnight, `9` hubs, from `HK$13,706`), Hokuriku `KMQ/TOY = 75`, Korea `ICN = 9`, `0` Mainland China/SE Asia/Tier-3 OTAs, `0` `2027-01-04` marked `school_safe_jan3`.
  - **7-Source Hotels (`773`), Packages (`522`) & Zero-Duplicate Photos**: `Rakuten=317`, `JTB=206`, `Jalan=150`, `Ikyu=64`, `Booking.com=36` + `100%` `公式HP`, `Google Hotels`, `Booking.com` 2A+2C links (`missing_hotel_7src_links=0`), `pkg_math_drift=0`; `773/773` unique hotel primaries (`0` dups), `3,296/3,296` unique hotel gallery (`0` dups), `379/379` unique spot primaries (`0` dups), `1,852/1,852` unique spot gallery (`0` dups), `153/153` unique Yuru Camp gallery (`0` dups), `0` hotel-vs-spot overlap.
  - **6-Tab Live Chrome E2E (`1440x900` Desktop & `390x844` Mobile)**: Combos (`TW_AIRLINE` / `HOKURIKU` PASS), Map & 2-Onsen Routes (`58` markers, `fullscreen_ok=true`, `18` routes, `32` Yuru spots PASS), Flights (`ALL/TW_ALL/CI/BR/JX/IT/HK/JP/KR/DIRECT/TRANSIT_FAST/TAIWAN_SLEEP/HOKURIKU` all PASS), Hotels (`inline_spot_cards=165`, Cantonese `有咩玩`/`日本家庭` briefs + `#photo-lightbox` PASS), Coupons (`9` PASS), Trip Puzzle (`29` flights, `2` bidirectional modes PASS); `0` console/page/HTTP errors, `0` broken visible images, `0` horizontal overflow (`1425<=1440`, `390<=390`), `0` controls `<44x44px`.
  - **Browser Cleanup**: All Chrome processes terminated cleanly after audit (`CHROME_COUNT=0`).


---

## Section 25: Exhaustive `<= HK$17,000` Step-2 Live Verification, Phantom Purge, Uncapped Expansion & `NGO<->KMQ` Filter (`2026-12-10 22:31 HKT`)

- **Trigger**: User requested full verification of all `<= HK$17,000` flight combinations (`"FOR FLIGHT, VERIFY ALL COMBIONATIONS BELOW 17000, SEEMS U DELETE SOME OPTIONS, RVIEW AND AUDIT OR ILCUDE ALL IS BETTER, I NEED CONFIDENCE...."`), hotel per-night budget tiers (`1K / 1.5K / 2K / 2.5K / 3K / 3.5K / >3.5K`), and `名古屋入·小松走 / 小松入·名古屋走` (`NGO<->KMQ`) open-jaw support.
- **What Was Caught & Fixed**:
  1. **Eliminated 4 Artificial Deletion Bottlenecks Below `HK$17,000`**:
     - Updated `scrapers/flight_meta.py` (`_add_if_new` & `_select_for_period`) to include `(outbound_flight_numbers, return_flight_numbers)` in deduplication and **uncap 100% of verified `<= HK$17,000` deals** (e.g., restoring morning `11:05` `FUK` and `19:55`/`23:55` `HND` departures previously deleted by airline-level dedup).
     - Updated `scrapers/flights_scraper.py` (`_parse_ow_offers`, `_pair_mixed_for_hub`, `_build_split_deals`) to remove `[:4]` mixed-airline and `[0]` single-winner Open-Jaw caps below `HK$17,000`, and expanded `OPEN_JAW_PAIRS` to `52` pairs (`FUK<->NGO`, `OKA<->KIX/NRT/HND`, `TAK<->NGO`, `KMQ<->FUK`, plus `NGO<->KMQ`).
     - Updated `scrapers/google_flights_scraper.py` (`_match_rt_deals` & `_build_taiwan_splits`) to prohibit copying Step-1 minimum RT fares onto a different Step-2 return leg, and expanded Taiwan splits across all 9 windows.
  2. **Caught & Purged Phantom Step-1 Fares via Live Google Flights Step-2 Click Verification**:
     - `FLT-NGO-20261223-RT-061` (`China Airlines` `NGO` `12/23..1/3` `CI924+CI154 / CI151+CI919` previously `HK$14,790`) -> Step 2 proved same-day `1/3` return is **`HK$39,850`** (`+1d` `1/4` return `HK$27,170`); **purged from `<= HK$17,000`**.
     - Also caught Step-1 -> Step-2 safe-return increases on `NGO 12/23..1/3 UO684/UO681` (`14,224 -> 19,384`), `NRT 12/23..1/3 UO652/UO857` (`14,384 -> 17,384`), and `KIX 12/23..1/3 UO862/UO689` (`16,000 -> 17,680`) and kept ONLY true Step-2 `<= HK$17,000` fares.
     - Re-labeled `12` Google Flights Step-2 separate-ticket mixed-carrier combinations from `round_trip` to `split_mixed_airline`.
  3. **Added UI Budget Filters & `NGO<->KMQ` 1-Click Filter**:
     - Added `#flt-budget` & `#pkg-flt-budget` (default `<= HK$17,000`, switchable up to `不限`), `#htl-budget` & `#pkg-htl-budget` (`≤1K / ≤1.5K / ≤2K / ≤2.5K / ≤3K / ≤3.5K / >3.5K` per night), `#flt-city-chips [data-hub="NGO_KMQ"]` (`名古屋↔小松 (順路)`), `#pkg-align = NGO_KMQ`, outbound vs return Taiwan overnight badge distinction, and `✓ 4人實時價已核實` badge on verified deals.
- **Final Live HTTPS Verification (`https://japan-family-deals-hk.web.app`, SHA-256 `69dc455b5ff24459`, `10,320,660` bytes)**:
  - **`647 / 647` (`100%`) `<= HK$17,000` deals verified** (`102` `gf_step2_rt_live` + `545` `gf_ow_exact_sum`, `max = HK$16,980`, `verified_tags_rendered = 647`, `0` math drift, `0` Jan-4 arrivals marked school-safe):
    - **Xmas (`12/20-1/3`)**: **`192` verified `<= HK$17,000`** (`xmas_20dec_30dec=57`, `xmas_22dec_02jan=54`, `xmas_23dec_03jan=37`, `xmas_23dec_02jan=24`, `xmas_24dec_03jan=20`), including Step-2 verified `TAK UO HK$11,860`, `OKA UO HK$12,220/13,020`, `NGO UO 12/20..12/30 HK$13,104`, `KMQ UO 12/22..1/2 HK$14,184`, `HND UO 12/22..1/2 HK$14,188` & `12/23..1/3 HK$14,788`, `BR OKA 12/22..1/2 HK$14,180`, `CI TAK 12/22..1/2 HK$14,206`, `CI KIX 12/23..1/2 HK$15,602` (all incl. 23kg bags or 2x20kg bag est.).
    - **Winter / CNY (`12/14`, `1/14`, `2/4`, `2/15`)**: **`455` verified `<= HK$17,000`**, including `BR KIX 1/14..1/19 HK$11,902`, `CI KIX 1/14..1/19 HK$13,162`, and `NGO<->KMQ` (`9` `<= HK$17,000`, `15` total, from `HK$11,334`).
  - `tw_17k = 89` (`tw_all = 276`), `all_safe_flights = 888`, `mobile_overflow = false`, `errors = []`, `0` `U+2014` em dashes, and **`CHROME_COUNT = 0`**.


---

## Section 26: Restoration of `<= HK$17,000` Taiwan Transit (`<=6h`) & Taiwan Overnight / Play-a-Day (`6-36h`) Deals + Cheap-Flight-First Ranking (`2026-12-11 00:04 HKT`)

- **Trigger**: User noted that cheap `HK$13k-16k` Taiwan-transit flights below `HK$17,000` had disappeared due to overly tight screening, confirmed welcoming `12h-20h+` Taiwan 1-night / play-1-extra-day stopovers, and stated that flight price `<= HK$17,000` is the #1 trip go/no-go criterion (`"高過萬七蚊其實我係唔會去"`).
- **Root Causes Uncovered & Fixed**:
  1. **`/search?tfs=...` Protobuf Rejection + Early SSR Break Before `1.17 MB` `GetShoppingResults` RPC**:
     - Google Flights `/search?tfs=...` returned `"找不到任何結果。糟糕，系統發生錯誤。"` (`0` rows), while standard `?hl=zh-HK&curr=HKD&q=...` pages broke out of `_query_gf_page` on the initial 2-4 SSR rows before the `1.17 MB` `GetShoppingResults` RPC finished downloading, and only parsed `outer[0][2]` instead of all `wrb.fr` chunks.
     - Fixed `scrapers/google_flights_scraper.py` (`_extract_trees`, `_query_gf_page`, `_enqueue_tw_split_tasks`) to wait for `GetShoppingResults`, parse all `outer` chunks (`33+` flights per `HKG<->TPE` page), click `button[aria-label*="更多航班"]`, and replace all `/search?tfs=` user links (`tfsLinks = 0`) with clean `?hl=zh-HK&curr=HKD&q=...` links (also guarded client-side in `dashboard/flight_refresh_ui.js`).
  2. **Overly Tight Taiwan Split Screening Removed (`scrapers/flight_meta.py`, `scratch/restore_tw_u17k.py`)**:
     - Removed `dep_time >= "12:00"` cutoff, raised Taiwan layover window to `95 - 2160` mins (`1h35m - 36h`), fixed `tw_sleep` school-safe check on `xmas_20dec_30dec` & off-peak return sleepovers (`ret_arr <= "2027-01-03"` on all Xmas trips), and added return-via-Taiwan (`Direct Out + Taiwan Return`) AND 4-leg round-trip-via-Taiwan (`Taiwan Out + Taiwan Return`) exact 4-pax OW sums (`gf_ow_exact_sum`), while dropping impractical `OKA`/`CTS` ocean-crossing open-jaws.
  3. **Strict `<= HK$17,000` & Lowest-Flight-First Ranking Across All Tabs (`analysis/dashboard_builder.py`, `analysis/transit_planner.py`, `dashboard/template.html`, `dashboard/app.js`, `dashboard/map_routes.js`, `dashboard/trip_puzzle.js`)**:
     - `pool_multiwindow_packages` and `build_multi_onsen_routes` now rank `<= HK$17,000` school-safe flights strictly ahead of `> HK$17,000` flights (`348` unique hotel combos & `121` 3-stop routes paired with `<= HK$17,000` flights).
     - Defaulted `#pkg-sort` to `flt_asc` (`✈️ 機票4人價最低優先`), added `#route-flt-budget` (default `<= HK$17,000`), preserved `17000` budget across `#pkg-reset`/`#flt-reset`/`#routes-reset`, filtered Trip Puzzle quick-pick flights to `<= HK$17,000`, and added progressive `60`-card pagination on `#panel-flights`.
- **Live HTTPS Verification (`https://japan-family-deals-hk.web.app`)**:
  - **`2,808` live-verified `<= HK$17,000` flights** (`2,988` total; `581` `short_transit <=6h`, `657` `tw_sleep 6-12h`, `1,079` `tw_play 12-36h`, `491` `direct`; `CI=551`, `BR=543`, `JX=312`, `IT=606`, `NGO<->KMQ=32`).
  - **Xmas (`12/20-1/3`) `<= HK$17,000`**: **`774` flights** (`600` transit/Taiwan-sleepover, up from `9`!), including `OKA HK$12,717` (`34h55m` Taipei play) / `HK$13,115` (`4h30m` smooth transit), `KIX->TAK BR HK$13,920` (`1h30m` smooth transit), `TYO NRT->NRT HK$14,144` & `NRT->HND HK$14,435` (`22h20m` Taipei play), `NGO UO+CI Step-2 HK$14,330` (`2h10m` transit), `KIX CI Step-2 RT HK$15,602` (`2h15m` transit, 23kg bags incl.), `KIX->KMQ BR+UO HK$15,751`, `FUK BR+UO HK$16,003`.
  - `tfsLinks = 0`, `manualRefreshBtns = 0`, `emDashCount = 0`, `MOBILE_OVERFLOW = -15`, `ERRORS = []`, **`CHROME_COUNT = 0`**.


---

## Section 27: Whole-App Deep Audit Remediation (P0 + P1 + P2), Booking.com 2A-Scrape Removal & Ski Bus Closure Warnings (`2026-12-13 16:31 HKT`)

- **Trigger**: User approved both proposals from the whole-app audit report (`whole_app_audit_report.md`): (1) disable Booking.com Google Hotels 2-adult scraping while keeping clean 2A+2C Booking.com comparison links on all hotels, and (2) remediate all verified P0, P1, and P2 defects plus add the 3 live-verified late-December ski bus closure warnings to `/ski-map`.
- **Key Fixes Implemented & Verified**:
  1. **Booking.com 2A Mismatch Disabled & Room-Type Hygiene (`scrapers/booking_hotel_scraper.py`, `scrapers/hotels_scraper.py`, `scrapers/ikyu_onsen_areas.py`, `scrapers/hotel_source_links.py`, `scrapers/photo_yuru_specs.py`, `analysis/value_ranker.py`, `dashboard/template.html`)**:
     - Disabled `booking_hotel_scraper.py` (`0` scraped Booking.com deals, status `DISABLED_2A_MISMATCH`), purged polluted Booking.com scraped records & Rakuten dormitory room (`HTL-OSA-20270114-052`, `3F-DORMITORY`), expanded bad-term filters (`dormitory`, `capsule`, `安心お宿`, `anshin oyado`, case-insensitive), and removed `Booking.com` from `#pkg-source`/`#htl-source` while preserving clean 2A+2C `booking_com_url` comparison buttons on `827/827` (`100%`) hotels with `0` hub-city pollution on `onsen_scenic` hotels.
  2. **P0 Correctness & Data Integrity (`analysis/ssr_cards.py`, `dashboard/app_enhancements.js`, `analysis/transit_planner.py`, `analysis/hotel_deduper.py`, `analysis/dashboard_builder.py`, `scrapers/ikyu_scraper.py`, `scrapers/daily_refresh.py`, `dashboard/trip_puzzle.js`)**:
     - Fixed Python/JS meal classification parity (`0/827` mismatches; negative lookahead `朝食無(?!料)` preserves `朝食無料` free-breakfast plans while stripping `朝食なし`/`食事なし`/`素泊まり`, and recognizes Jalan `朝・夕` two-meal plans).
     - Fixed `multi_onsen_routes` exact flight-date binding (`0/146` mismatches; `92` Xmas routes) and unified `12/20-1/3` -> `XMAS` / `<=12/19` -> `DEC_OFF` period bucketing across Python and JS.
     - Added Priority Corridor Pass in `pool_multiwindow_packages` so `NGO<->KMQ` open-jaw combos are guaranteed (`43` packages: `24` Xmas, `13` Jan, `6` Feb; `0` Hokkaido/Tokyo/Kyushu contamination on `NGO<->KMQ`).
     - Hardened Ikyu WAF & `daily_refresh.py` cache preservation (recovers all future valid quotes incl. Xmas with honest `BLOCKED_WAF`/`*_KEPT_CACHE` status, lockfile `data/.daily_refresh.lock`, per-module `data/logs/<mod>.log`, flight merge guard `>= max(200, 45%)`, Windows Task `JapanDealsScheduledRefresh` timeout raised `PT1H -> PT2H`). Recovered `297` future Ikyu deals and merged `data/verified_photos.json` (`1,019` hotel photo sets; `627/627` onsen hotels now have `3-5` verified photos, `503/627 = 80.2%` with `5` photos).
     - Fixed Trip Puzzle hotel swap clearing `quoteDealId` and persisting `sanitizePlan()` stale-quote auto-heal on reload; defaulted `applyChubuPreset()` to school-safe Xmas `NGO<->KMQ` (`FLT-NGO-20261222-OJ-195`, `11` nights).
  3. **P1 Geography, Flights, UX & `/ski-map` (`analysis/onsen_taxonomy.py`, `analysis/transit_data_ext.py`, `scrapers/flight_meta.py`, `scrapers/google_flights_scraper.py`, `scrapers/flights_scraper.py`, `dashboard/flight_refresh_ui.js`, `dashboard/puzzle_spots.js`, `dashboard/leaflet_map.js`, `dashboard/app.js`, `analysis/ski_onsen_resorts_a.py`, `analysis/ski_onsen_resorts_b.py`, `analysis/ski_map_builder.py`)**:
     - Fixed all cross-prefecture taxonomy/city collisions (`0` remaining hits across Shiga Kusatsu, Takayama/Hirayu, San'in Yumura, Izu Shimoda/Shirahama, Fukui Awara, Hyogo Ako, Itoen chain, Toba Todaya, Tokachigawa Fuji) and merged Japanese onsen-prefix duplicates (`0` unmerged pairs).
     - Cleaned flight invariants (`1,227 -> 1,034` deals: `0` same-day "台灣瞓1晚", `0` >28h layovers, `0` Japan self-transfers `<210m`, `0` exact duplicate flights, `918` deals with distinct `return_booking_url` rendered in UI & SSR; `TOY` added to Taiwan hub splits).
     - Fixed IME-safe spot/hotel search (`compositionstart`/`compositionend`), wishlist removal syncing `stop.selectedSpots`, hotel-first `gapNights`, dynamic hotel count (`827`, removed hardcoded `685`), Jalan map CTA (`去じゃらん 睇房`), and budget resets (`#pkg-reset`/`#flt-reset` -> `ALL`).
     - Added all 3 live-verified late-December ski bus closure warnings (`SKI-11` Kanazawa/Kaga Travel-Ai closed `12/29-1/4` while Komatsu White Ring runs `12/25-31`; `SKI-21` Nagoya direct bus not running `12/25-29`; `SKI-24` Iiyama bus closed `12/24-25`, runs from `12/26`), fixed `SKI-27` coordinates (`0.181 km` to hotel), added No-JS SSR `#ski-onsen-grid` (`28` cards), and upgraded `/ski-map` accessibility (`<main>`, `<h1>`, `<link rel="icon">`, `44x44px` controls, WCAG AA badge contrast `>= 5.02:1`).
  4. **P2 Mobile 200%-Zoom, Service Worker & Cleanup (`dashboard/styles.css`, `public/sw.js`, `firebase.json`)**:
     - Fixed `.seg-group` wrapping and `.code-box` word-breaking so mobile `390x844` at `200%` zoom (`32px` root font-size) has `0` horizontal overflow across all 6 tabs (previously Tab 2 `454px`, Tab 5 `453px`).
     - Bumped SW cache to `jp-family-deals-v9`, removed `/index.html` precache & redirect caching, added `must-revalidate` header for `**/*.kml`, and removed dead files (`scrapers/live_refresh_server.py`, `dashboard/data_bundle.js`, `public/deals_live.json`).
- **Deterministic & Live HTTPS Verification (`2026-12-13 16:31 HKT`)**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public,dashboard/index.html,Japan_Deals_App.html"`: **Score `100/100` (`Healthy`, `50` files, `0` errors, `0` warnings)** (note: `ruff` not installed on host).
  - `py_compile` (`40/40` `.py` files, `0` errors), `node --check` (`11/11` `.js` files, `0` errors), repo-wide `U+2014` em-dash scan (`0` hits), `console.log` scan (`0` hits).
  - Byte parity: `dashboard/index.html == public/index.html == Japan_Deals_App.html == live https://japan-family-deals-hk.web.app/` (`11,698,998` bytes, SHA-256 `72ddf641dcd40056`).
  - Live HTTPS endpoints (`https://japan-family-deals-hk.web.app`): `/` (`200 OK`, `1440/1440`, `390/390`, `NGO_KMQ` filter active), `/ski-map` (`200 OK`, `h1=1`, `28` resorts, `3/3` bus closure warnings verified on click, `0` controls `<44px`), `/nagoya_north_ski_onsen_resorts.kml` (`200 OK`, `Cache-Control: public, max-age=0, must-revalidate`, `3/3` warnings), `/sw.js` (`200 OK`, `v9`).
  - Local Playwright Chromium: Desktop `1440x900`, Tablet `768x1024`, Mobile `390x844` (`100%` & `200%` `32px` zoom -> `0/6` overflows), No-JS (`18` combos, `8` routes, `28` ski resorts), `0` console/page/HTTP 4xx errors, `OWN_CHROME_COUNT = 0`.

---

## Section 28: Independent Adversarial Audit & Second-Pass Remediation (`2026-12-13 17:00 HKT`)

- **Defects Caught & Fixed Beyond Section 27**:
  1. **Windows `daily_refresh.py` Lethal Lock Crash (`scrapers/daily_refresh.py`)**: Replaced `os.kill(pid, 0)` (which sends `CTRL_C_EVENT` on Windows and killed both active and overlapping processes with `KeyboardInterrupt`) and TOCTOU file checks with an OS-enforced non-blocking file lock (`msvcrt.locking` on Windows / `fcntl.flock` on POSIX). Verified via 4-way simultaneous race test (`1 True / 3 False`, `0` errors) plus hard-kill (`TerminateProcess`) instant lock recovery.
  2. **Ikyu Partial-WAF & Non-WAF Error Cache Loss (`scrapers/ikyu_scraper.py`)**: Changed cache preservation to trigger on any degraded status (`ikyu_status != "OK"` or `fresh < 50` in full mode) and deduplicate `prev_future` by `(hotel, checkin, checkout)` stay key rather than dropping entire periods; always exits `2` on non-`OK`. Verified via isolated simulation (`BLOCKED_WAF` 0 fresh -> `297`, partial WAF 1 fresh in `leg1_23dec_28dec` -> `298` preserving all `192` prior Xmas deals, `HTTP_503` -> `297`).
  3. **Taiwan Split Flight 2nd-Leg URLs (`scrapers/google_flights_scraper.py`, `data/flights_deals.json`, `dashboard/flight_refresh_ui.js`, `analysis/ssr_cards.py`)**: Fixed outbound Taiwan splits where `google_flights_url` pointed to Leg 2 (`TPE/KHH -> JP`) and dropped Leg 1 (`HKG -> TPE/KHH`), backfilled all `194` outbound and `464` return Taiwan split 2nd-leg URLs in `data/flights_deals.json`, and updated both client UI & No-JS SSR to render every leg button (`查去程第1段`, `查去程第2段`, `查回程第1段`, `查回程第2段`).
  4. **Tab 4 Meal Badge Contradiction & Dinner-Only Plans (`dashboard/app.js`, `dashboard/app_enhancements.js`, `analysis/ssr_cards.py`, `dashboard/template.html`)**: Fixed `renderHotels()` rendering `base.room_type` instead of `active.room_type` (`26` multi-quote hotels affected; now `0` contradictions across `XMAS_ALL + two_meals` and `XMAS_ALL + breakfast`), and added `dinner_only` (`🍽️ 包晚餐`) classification parity (`0/819` Py/JS diffs + `7/7` edge cases) so dinner-only ryokans (`本陣平野屋花兆庵`, `草津ナウリゾートホテル`, `やすらぎの宿 広安`) are no longer mislabeled `素泊無餐`.
  5. **Dec 19 Xmas Taiwan-Overnight Bucketing & Tab 2 Reset (`analysis/transit_planner.py`, `analysis/hotel_deduper.py`, `dashboard/flight_refresh_ui.js`, `dashboard/map_routes.js`)**: Checked `period_tag.startswith("xmas_")` across backend & frontend so `2026-12-19..2026-12-30` (`xmas_20dec_30dec`) flights/routes never leak into `DEC_OFF`, passed full flight object in `map_routes.js`, and fixed `#routes-reset` resetting `#route-flt-budget` to `ALL` (instead of `17000`).
  6. **`/ski-map` Mobile Overlap, `<main>` Landmark & Zoom Targets (`analysis/ski_map_builder.py`)**: Dynamically positioned `#list-drawer` below `.top-bar` (`69px` mobile header overlap -> `-9px` gap), auto-closed `#detail-card` when opening `#list-drawer` on mobile so lower resorts (`SKI-24 小丸山`) are clickable, removed `role="region"` override on `<main>`, and sized Leaflet zoom buttons to `44x44px` (`0` controls `<44px`, `0` WCAG AA contrast failures).
  7. **Cross-OTA Dedup & Isewangan Expressway Mismatch (`analysis/hotel_deduper.py`, `scrapers/ikyu_onsen_areas.py`, `scrapers/spot_media_scraper.py`, `public/sw.js`)**: Merged `8` remaining cross-OTA duplicates (`827 -> 819` unique hotels, `0` false merges), stripped `伊勢湾岸` highway text so `茶臼山温泉 森の宿 遊星館` maps to `昼神・早太郎溫泉 / NGN_HIRUGAMI` instead of Ise-Shima, updated footer wording & `spot_media_scraper.py`, and bumped SW cache to `jp-family-deals-v10`.
- **Verification (`2026-12-13 17:00 HKT`)**:
  - `node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports,public/index.html,public/ski-map.html,public/nagoya_north_ski_onsen_resorts.kml,dashboard/index.html,Japan_Deals_App.html"`: **Score `100/100`** (`0` errors, `0` warnings; `40/40` `py_compile`, `11/11` `node --check`, all source files `<= 450` lines, `0` `U+2014` em dashes, `0` `console.log`).
  - Byte parity: `dashboard/index.html == public/index.html == Japan_Deals_App.html` (`11,844,882` bytes, SHA-256 `46dc8e0db02da7f8`).
  - Local Playwright Chromium E2E: Desktop `1440x900` + Mobile `390x844` (`100%` & `200%` `32px` zoom -> `0/6` overflows) + `/ski-map.html` (Desktop & Mobile `0` overlap, `0` contrast fails, `0` `<44px` buttons, `3/3` bus closure warnings clickable) + No-JS SSR (`18` combos, `8` routes, `28` ski resorts), `0` console/page/HTTP 4xx errors.
