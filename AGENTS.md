# Project Engineering & Design Rules (japan-travel-deals)

This project explicitly adopts both **miqdadbadjuber/anti-slop** (UI, copy, accessibility, mobile layout, code comments, and the mandatory Delivery Gate) and **scanaislop/aislop** (deterministic code quality, AI-slop, and security scanning) across every deliverable.

Active antislop project mode: `during` (apply rules while authoring code, UI, and copy; verify with the mandatory PASS/FAIL Delivery Gate before final delivery).

---

## 1. Anti-Slop Rulebook & Modular Skills (`.antislop/`)

For all UI, dashboard, copywriting, accessibility, mobile responsiveness, and code comment work, read `.antislop/antislop.md` (core rulebook) plus the task-specific modular skill before starting:

- Core filter & Delivery Gate: `.antislop/antislop.md` and `.antislop/skills/antislop/SKILL.md`
- UI / visual design: `.antislop/skills/antislop-ui/SKILL.md`
- Copy & prose: `.antislop/skills/antislop-copywriting/SKILL.md`
- Accessibility & human usability: `.antislop/skills/antislop-human/SKILL.md` (plus `.antislop/skills/antislop-human/contrast-check.py`)
- Mobile & responsive layout: `.antislop/skills/antislop-layoutmobile/SKILL.md`
- Code comments: `.antislop/skills/antislop-code/SKILL.md`

### Non-Negotiable Anti-Slop Rules

1. **Zero em dashes (`R-02`)**: Never use the em dash character (U+2014) in UI copy, headings, labels, reports, docstrings, or code comments. Use commas, colons, periods, or parentheses instead.
2. **Real data only (`R-17`, `R-18`, `R-36`, `R-38`, `C-5`)**: Never invent prices, savings percentages, review counts, testimonials, or unverified coupon savings. Clearly distinguish live-scraped fares/rates from published standard fee estimates (such as `CARRIER_BAGGAGE_ESTIMATES`).
3. **Design direction & Liveliness Toolkit (`R-37`, Part 3)**: Before building `dashboard/`, define a clear Design Read and explicit dials (`ENERGY`, `RHYTHM`, `MOTION`), establish one focal point per screen, structural whitespace, one deliberate accent, and an identity motif tailored to a family Japan trip-planning workbench (not a generic SaaS/AI dashboard shell).
4. **Palette, Purpose-Gate & Restraint (`R-01`, `R-04`..`R-14`, `R-19`, `R-20`, `R-29`, `R-30`, `R-31`)**:
   - Limit active palette to 2-3 core colors plus 1 deliberate accent (neutrals excluded).
   - No generic blue-purple/cyan gradients, no stacked glassmorphism/glow, no pill eyebrow badges above `<h1>`, no decorative status dots, no colored left-edge stripes without status meaning, no decorative emoji in headings or buttons, and no cloning Linear/Vercel/Stripe templates.
   - Write a one-line purpose justification (`R-31`) for major visual choices (palette, typography, layout, charts, badges, icons, shadows, animations).
   - Every chart must answer an explicit decision question in its title; every table/card must serve the family's booking decision (`C-3`).
5. **Copy & CTAs (`R-15`, `R-16`, `antislop-copywriting`)**:
   - No AI buzzwords (`Seamless`, `Revolutionary`, `Unlock`, `Elevate`, `Cutting-edge`, `AI Powered`, `Ultimate`) or generic CTAs (`Explore`, `Discover`, `Get Started`, `Learn More`).
   - Use specific, action-oriented CTAs (e.g., `Compare split flight legs`, `Filter off-peak stays`, `Inspect Rakuten coupon proof`) and sentence-case list items.
6. **WCAG AA Contrast & Accessibility (`R-25`, `R-26`, `R-27`, `R-32`, `R-34`, `R-39`)**:
   - Verify every foreground/background pair with:
     `python .antislop/skills/antislop-human/contrast-check.py "<fg>" "<bg>"`
     (>= 4.5:1 normal text, >= 3.0:1 large text >= 18px and non-text UI boundaries/chart segments).
   - Full keyboard navigation (`Tab`/`Shift+Tab`, `Enter`/`Space`, `Escape` to close modals/drawers), visible `:focus-visible` indicator (never `outline: none` without replacement), native `<button>` and `<a href>`, `cursor: pointer` in base CSS, accessible names on icon-only controls, visible `<label for>` on inputs, `prefers-reduced-motion: reduce` support, `<html lang>`, unique `<title>`, landmarks (`header`, `nav`, `main`, `footer`), single `<h1>`, and zoom-friendly viewport (`user-scalable` unrestricted).
   - Provide explicit Empty, Loading, and Error states (`R-27`) naming cause and next action.
   - If a light/dark theme toggle is shipped, verify both modes completely (`R-34`).
   - Never patch HTML/CSS via external string-replacement scripts (`R-33`).
7. **Mobile & Multi-Breakpoint Layout (`R-03`, `antislop-layoutmobile`)**:
   - Design real layouts for mobile (~375-390px), tablet (~768px), and desktop (~1280-1440px).
   - Zero horizontal overflow (`document.documentElement.scrollWidth <= window.innerWidth`), no clipped text or colliding cards, minimum 44x44px tap targets with gap spacing, and no hover-only critical interactions.
8. **Performance & Browser Click-Through (`R-35`, `R-40`)**:
   - Size all `<img>`/`<video>`/`<iframe>` elements (`width`/`height` or `aspect-ratio`); never report unmeasured Lighthouse/Web Vitals numbers.
   - Serve and inspect the built UI in Playwright Chromium, verify zero console/page errors, click through every interactive control across desktop and mobile breakpoints, and record element-by-element evidence.

---

## 2. Deterministic Code Quality Gate (`scanaislop/aislop`)

`vendor/aislop` is built locally inside `vendor/aislop/` without polluting project root dependencies. Run deterministic static analysis from project root:

```powershell
# Scan specific files or directories (JSON output)
node vendor/aislop/dist/cli.js scan . --exclude "vendor,.antislop,data,reports" --json

# Human-readable scan for a specific folder (e.g., scrapers or analysis or dashboard)
node vendor/aislop/dist/cli.js scan scrapers

# Check active engines
node vendor/aislop/dist/cli.js doctor
```

All Python and JS/HTML/CSS deliverables must avoid `aislop` findings:
- **Zero swallowed exceptions**: never use bare `except:`, `except Exception: pass`, or print-only `except` blocks. Catch specific exceptions and either re-raise, return typed error state, or log with `exc_info=True`.
- **No debug leftovers or dead code**: no `print()` debug statements in library modules (use `logging`), no `console.log` leftovers in production JS, no unused imports, no unreachable code, no mutable default arguments (`[]`, `{}`).
- **Clean code comments (`antislop-code` + `aislop`)**: no decorative `===` / `---` banners, no step-by-step narration (`# Step 1: ...`), no restating obvious lines. Keep comments short, sentence-case, and focused on why/constraints.
- **Keep functions and files focused**: keep functions <= 80 lines and source files <= 400 lines where practical.
- **No hardcoded secrets or environment-specific URLs**: keep config/endpoints in `scrapers/config.py` or `os.environ.get(...)`.

---

## 3. Mandatory PASS/FAIL Delivery Gate

Before marking UI/dashboard/final verification deliverables complete, run and record the full **Delivery Gate** from `.antislop/antislop.md` in `reports/ANTI_SLOP_GATE.md`:

- **Block 1 (Hard Gate)**: Every check `R-02`, `R-03`, `R-17`, `R-18`, `R-23`..`R-28`, `R-32`..`R-40` must be `PASS` with concrete file/tool/browser evidence.
- **Block 2 (Purpose-Gate)**: Every used technique (`R-01`, `R-04`, `R-06`..`R-10`, `R-12`..`R-14`, `R-19`, `R-22`) must include its written one-line justification (`R-31`).
- **Block 3 (Liveliness)**: Declared Design Read, `ENERGY` / `RHYTHM` / `MOTION` dials, focal point, structural whitespace, one deliberate accent, and identity motif verified against rendered output.
- **Block 4 (Craftsmanship & Quality Locks)**: `C-1`..`C-5` plus `R-05`, `R-11`, `R-15`, `R-16`, `R-20`, `R-21`, `R-29`, `R-30`, `R-31`.
- **Static & Runtime Checks**: Recorded `aislop` scan score/diagnostics, `contrast-check.py` outputs, and Playwright Chromium desktop/mobile click-through evidence.

---

## 4. Scraping & Data Integrity Rules

- Shared config lives in `scrapers/config.py` (`WINDOW_START = "2026-11-24"`, `WINDOW_END = "2027-02-21"`, `PARTY = {"adults": 2, "children": 2, "child_ages": [10, 7]}`, `ORIGIN = "HKG"`, `JAPAN_HUBS`, `REGIONAL_JP`, live `JPY_TO_HKD`, `CARRIER_BAGGAGE_ESTIMATES`, `save_json`, `load_json`, `validate_window_date`).
- Never bypass, solve, or wait out CAPTCHAs, Turnstile, or anti-bot challenges; mark `BLOCKED_CAPTCHA` in `sources_status` and use clean alternatives.
- Never submit real bookings or payments.

<!-- antislop:start -->
## antislop
For UI, copy, people, mobile layout, or code comments work, read `.antislop/antislop.md` (core) and then the skill for the task:
- UI / visual: `.antislop/skills/antislop-ui/SKILL.md`
- Copy & text: `.antislop/skills/antislop-copywriting/SKILL.md`
- People: `.antislop/skills/antislop-human/SKILL.md`
- Mobile / responsive: `.antislop/skills/antislop-layoutmobile/SKILL.md`
- Code comments: `.antislop/skills/antislop-code/SKILL.md`
Active mode for this project is `during` (session/project default): apply rules while building and run the Delivery Gate before delivering.
<!-- antislop:end -->
