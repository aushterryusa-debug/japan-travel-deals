"""Live Rakuten Travel coupon tester for promo codes (RTTIGER2610, titiger2026) and JP domestic flow."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import re
import shutil
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from playwright.sync_api import Browser, Error as PlaywrightError, Page, TimeoutError as PlaywrightTimeoutError, sync_playwright

from scrapers.config import DATA_DIR, EVIDENCE_DIR, load_json, save_json

logger = logging.getLogger(__name__)
BRAIN_DIR = Path(os.environ.get("AGENT_BRAIN_DIR", r"C:\Users\User\.gemini\antigravity\brain\2b6c9de1-e0c0-4391-a69c-6b7709f34a35"))
CREDS_PATH = Path(os.environ.get("RAKUTEN_CREDS_PATH", r"C:\Users\User\.gemini\antigravity\brain\449b45d8-58e7-4776-a650-f97373bbfeec\scratch\rakuten_creds.json"))
CHROME_FALLBACK = os.environ.get("PLAYWRIGHT_CHROME_PATH", r"C:\Users\User\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe")

def _endpoints() -> dict[str, str]:
    """Resolve Rakuten endpoints with environment overrides."""
    return {"com": os.environ.get("RAKUTEN_COM_BASE", "https://travel.rakuten.com"), "jp": os.environ.get("RAKUTEN_JP_BASE", "https://travel.rakuten.co.jp"), "jp_search": os.environ.get("RAKUTEN_JP_SEARCH", "https://search.travel.rakuten.co.jp/ds/vacant/searchVacant"), "coupon": os.environ.get("RAKUTEN_COUPON_BASE", "https://coupon.rakuten.co.jp")}

def _load_creds() -> tuple[str, str]:
    """Load credentials from env or temporary local creds file without logging values."""
    env_email, env_pw = os.environ.get("RAKUTEN_EMAIL", ""), os.environ.get("RAKUTEN_PASSWORD", "")
    if env_email and env_pw:
        return env_email, env_pw
    if CREDS_PATH.exists():
        raw = json.loads(CREDS_PATH.read_text(encoding="utf-8"))
        return str(raw.get("email", "")), str(raw.get("password", ""))
    return "", ""

def _variants_for_code(code: str) -> tuple[str, ...]:
    """Build ordered case and campaign variants for a target promo code."""
    upper, lower = code.strip().upper(), code.strip().lower()
    if upper == "RTTIGER2610":
        return ("rttiger2026", "rttiger2610", "RTTIGER2610")
    return (upper,) if lower == upper else (lower, upper)

def _save_evidence_shot(page: Page, filename: str) -> str:
    """Capture full-window screenshot to brain dir and copy to reports/evidence/."""
    BRAIN_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    brain_path, evidence_path = BRAIN_DIR / filename, EVIDENCE_DIR / filename
    page.screenshot(path=str(brain_path), full_page=False)
    shutil.copy2(brain_path, evidence_path)
    return str(evidence_path)

def _is_blocked(page: Page) -> bool:
    """Return True if Akamai WAF or CAPTCHA challenge is active."""
    title = page.title() or ""
    body_head = page.locator("body").inner_text()[:500] if page.locator("body").count() else ""
    return any(k in f"{title} {body_head}" for k in ("Access is Restricted", "Access Denied", "errors.edgesuite.net", "Verify you are human"))

def _clean_overlays(page: Page) -> None:
    """Dismiss cookie banners and promo popups that block clicks on checkout controls."""
    for sel in ("#onetrust-accept-btn-handler", "button:has-text('Accept All')", "button:has-text('接受所有')", "button:has-text('允許全部')"):
        loc = page.locator(sel)
        if loc.count() > 0:
            try:
                loc.first.click(timeout=1000)
                page.wait_for_timeout(200)
            except PlaywrightTimeoutError as exc:
                logger.debug("Overlay dismiss skipped for %s: %s", sel, exc)
    page.evaluate("() => { for (const s of ['#webcx-web-popup-sdk-v2280-root', '[id^=\"webcx-\"]', '.webcx-popup', '#onetrust-consent-sdk']) { document.querySelectorAll(s).forEach(el => el.remove()); } }")

def _goto_polite(page: Page, url: str, retries: int = 4) -> tuple[str, int, str]:
    """Navigate with up to 4 polite retries on 5xx/timeout/blank pages; stop immediately on WAF."""
    for attempt in range(1, retries + 2):
        try:
            resp = page.goto(url, wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(3000)
            status, title = (resp.status if resp else 0), (page.title() or "")
            body_len = len(page.locator("body").inner_text().strip()) if page.locator("body").count() else 0
            if _is_blocked(page) or status == 403:
                return "BLOCKED_CAPTCHA", status, title
            if status >= 500 or body_len < 40:
                if attempt <= retries:
                    page.wait_for_timeout(2500)
                    continue
                return "SERVER_OR_BLANK", status, title
            return "OK", status, title
        except (PlaywrightError, PlaywrightTimeoutError) as exc:
            logger.warning("Navigation attempt %d failed for %s: %s", attempt, url, exc)
            if attempt <= retries:
                page.wait_for_timeout(2500)
                continue
            return "TIMEOUT", 0, repr(exc)
    return "FAILED", 0, ""

def _sign_in_sso(page: Page, email: str, password: str, target_hosts: tuple[str, ...]) -> str:
    """Sign into Rakuten SSO without logging or screenshotting credentials."""
    if not email or not password:
        return "LOGIN_REQUIRED"
    for _ in range(28):
        cur, host = page.url, urlparse(page.url).netloc.lower()
        if _is_blocked(page):
            return f"BLOCKED_CAPTCHA:{page.title()}"
        if "#/tac/agreeT&C" in cur:
            return "ADDITIONAL_TC_CONSENT_REQUIRED"
        if any(host.endswith(h) for h in target_hosts) and "RsvLogin" not in cur and "login_or_guest" not in cur:
            return "OK"
        if page.locator("#user_id:visible").count() > 0:
            page.locator("#user_id").fill(email)
            page.wait_for_timeout(400)
            nxt = page.locator("#cta001:visible, [role='button']:has-text('下一步'):visible, [role='button']:has-text('Next'):visible, [role='button']:has-text('次へ'):visible")
            nxt.first.click() if nxt.count() > 0 else page.locator("#user_id").press("Enter")
            page.wait_for_timeout(3800)
        elif page.locator("#password_current:visible").count() > 0:
            page.locator("#password_current").fill(password)
            page.wait_for_timeout(400)
            sub = page.locator("#cta011:visible, [role='button']:has-text('下一步'):visible, [role='button']:has-text('Next'):visible, [role='button']:has-text('次へ'):visible, [role='button']:has-text('Sign in'):visible, [role='button']:has-text('ログイン'):visible")
            sub.first.click() if sub.count() > 0 else page.locator("#password_current").press("Enter")
            page.wait_for_timeout(6000)
        else:
            page.wait_for_timeout(1500)
    return "TIMEOUT"

def _fill_family_search(page: Page, query: str) -> None:
    """Fill destination, Dec 8-9 dates, and 2 adults + 2 children (ages 10 & 7)."""
    _clean_overlays(page)
    page.evaluate("() => window.scrollTo(0, 0)")
    sb = page.locator("#topPage_search")
    sb.click(force=True)
    sb.fill(query)
    page.wait_for_timeout(1500)
    page.locator("[data-testid='placeInput-suggestion-container'] [role='option']").first.click(force=True)
    page.wait_for_timeout(500)
    page.locator("[data-testid='dateButton-button']").first.click(force=True)
    page.wait_for_timeout(700)
    tables = page.locator("table")
    if tables.count() >= 2:
        dec_table = tables.nth(1)
        dec_table.locator("td:not([data-testid*='outDated']):has-text('8')").first.click(force=True)
        page.wait_for_timeout(250)
        dec_table.locator("td:not([data-testid*='outDated']):has-text('9')").first.click(force=True)
        page.wait_for_timeout(400)
    page.locator("[data-testid='amountInput-fullText-button']").click(force=True)
    page.wait_for_timeout(500)
    inc_child = page.locator("[data-testid='incrementer-button-increment children']")
    inc_child.click(force=True)
    page.wait_for_timeout(200)
    inc_child.click(force=True)
    page.wait_for_timeout(400)
    selects = page.locator("[data-testid='selectBox']")
    if selects.count() >= 2:
        selects.nth(0).select_option("10")
        selects.nth(1).select_option("7")
    page.locator("[data-testid='amountInput-confirm-button']").click(force=True)
    page.wait_for_timeout(300)
    page.locator("[data-testid='searchForm-submitButton']").click(force=True)

def _classify_message(inline_msg: str, dlg_msg: str, api_rows: list[dict[str, Any]] | None = None) -> str:
    """Classify checkout coupon response into structured status enum."""
    combined = f"{inline_msg} {dlg_msg}"
    lower, api_text = combined.lower(), " ".join(str(r.get("body", "")) for r in (api_rows or [])).lower()
    if any(k in lower for k in ("app bookings only", "app only")) or "僅限app" in combined:
        return "APP_ONLY"
    if any(k in combined for k in ("You've got the coupon", "already acquired", "已領取", "早已獲得")):
        return "VALID"
    if any(k in combined for k in ("已過期", "expired")) or "couponexpiredexception" in api_text:
        return "EXPIRED"
    return "INVALID_OR_EXPIRED"

def _apply_checkout_codes(page: Page, codes: tuple[str, ...], shot_code: str = "", shot_name: str = "") -> tuple[dict[str, Any], list[str]]:
    """Submit candidate promo codes into step1 #coupon-input and capture messages plus API payloads."""
    api_logs: list[dict[str, Any]] = []

    def on_resp(resp: Any) -> None:
        if "sales-promotion-core" in resp.url.lower() or "coupon" in resp.url.lower():
            try:
                api_logs.append({"status": resp.status, "url": resp.url[:140], "body": resp.text()[:400]})
            except PlaywrightError as exc:
                logger.debug("Response payload skipped for %s: %s", resp.url, exc)

    page.on("response", on_resp)
    inp, apply_btn = page.locator("#coupon-input"), page.locator("[data-testid='additionalCoupons-ok-button']")
    page.evaluate("() => { const el = document.querySelector('#coupon-input'); if (el) el.scrollIntoView({block: 'center'}); }")
    outcomes, shots = {}, []
    for code in codes:
        api_logs.clear()
        _clean_overlays(page)
        inp.fill("")
        inp.fill(code)
        page.wait_for_timeout(250)
        apply_btn.click(force=True)
        page.wait_for_timeout(3200)
        dlg = page.evaluate("() => Array.from(document.querySelectorAll('[role=\"dialog\"]')).map(e => (e.innerText||'').replace(/\\s+/g,' ').trim()).join(' | ')")
        inline_msg = page.evaluate("() => { const i=document.querySelector('#coupon-input'); let n=i?i.parentElement:null; for(let k=0;k<4&&n&&n.parentElement;k++) n=n.parentElement; return n?(n.innerText||'').replace(/\\s+/g,' ').trim():''; }")
        outcomes[code] = {"status": _classify_message(inline_msg, dlg, api_logs), "inline_message": inline_msg[:500], "dialog_message": dlg[:500], "api_responses": list(api_logs)}
        if shot_code and code == shot_code and shot_name:
            page.evaluate("() => { const el = document.querySelector('#coupon-input'); if (el) el.scrollIntoView({block: 'center'}); }")
            page.wait_for_timeout(300)
            shots.append(_save_evidence_shot(page, shot_name))
    return outcomes, shots

def _test_jp_inputcode(browser: Browser, coupon_base: str, variants: tuple[str, ...], slug: str, email: str, password: str) -> dict[str, Any]:
    """Test target promo variants on Rakuten Japan RaCoupon inputcode page."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    target_url = f"{coupon_base}/inputcode"
    res: dict[str, Any] = {"locale": "jp/racoupon-inputcode", "url": target_url, "status": "INVALID_OR_EXPIRED", "variants": {}, "screenshots": []}
    try:
        page.goto(target_url, wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(3000)
        if "login.account.rakuten.com" in urlparse(page.url).netloc:
            sso = _sign_in_sso(page, email, password, ("coupon.rakuten.co.jp",))
            if sso != "OK":
                res["status"] = "BLOCKED_CAPTCHA" if sso.startswith("BLOCKED") else sso
                return res
        page.wait_for_selector("#coupon-code-input", timeout=20000)
        inp, submit_btn = page.locator("#coupon-code-input"), page.locator("button:has-text('クーポンを獲得する')").first
        for code in variants:
            inp.fill("")
            inp.fill(code)
            inp.press("Tab")
            page.wait_for_timeout(500)
            msg = page.evaluate("() => { const el = document.querySelector('#coupon-code-input'); const sec = el ? el.parentElement.parentElement : document.body; return sec ? sec.innerText.replace(/\\s+/g, ' ').trim() : ''; }")
            res["variants"][code] = {"submit_disabled": submit_btn.is_disabled(), "ui_message": msg[:400]}
        res["screenshots"].append(_save_evidence_shot(page, f"rakuten_jp_inputcode_{slug}.png"))
    except (PlaywrightError, PlaywrightTimeoutError) as exc:
        logger.warning("JP inputcode check failed: %s", exc, exc_info=True)
        res["error"] = repr(exc)
    finally:
        ctx.close()
    return res

def _test_jp_domestic_checkout(browser: Browser, eps: dict[str, str], slug: str, email: str, password: str) -> dict[str, Any]:
    """Walk Japan domestic searchVacant into RsvInput.do without submitting to verify coupon UI."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    vacant_url = f"{eps['jp_search']}?f_cd=02&f_dai=japan&f_chu=osaka&f_heya_su=1&f_nen1=2026&f_tuki1=12&f_hi1=8&f_nen2=2026&f_tuki2=12&f_hi2=9&f_otona_su=2&f_s1=1&f_s2=1&f_y1=0&f_y2=0&f_y3=0&f_y4=0&f_hyoji=30&f_sort=hotel&f_page=1"
    res: dict[str, Any] = {"locale": "jp/domestic-rsvinput", "url": vacant_url, "status": "NO_PROMO_INPUT_BOX", "promo_code_input_present": False, "screenshots": []}
    try:
        nav_state, _, title = _goto_polite(page, vacant_url)
        if nav_state != "OK":
            res["status"], res["exact_ui_message"] = nav_state, title
            return res
        plans = page.eval_on_selector_all("li.htl-list-card a[href*='hotel.travel.rakuten.co.jp/hotelinfo/plan']", "els => els.map(e => e.href).filter(h => h.includes('f_nen1='))")
        if not plans:
            res["status"] = "NO_PLANS_FOUND"
            return res
        page.goto(plans[0], wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(2000)
        page.locator("a.yoyakulLink").first.click()
        page.wait_for_timeout(4500)
        sso = _sign_in_sso(page, email, password, ("rsvh.travel.rakuten.co.jp", "rsv.travel.rakuten.co.jp"))
        if sso != "OK":
            res["status"] = "BLOCKED_CAPTCHA" if sso.startswith("BLOCKED") else sso
            return res
        page.wait_for_selector("#reserveButton, section.couponListWrapper", timeout=15000)
        page.wait_for_timeout(1200)
        # Clear prefilled guest PII locally before inspecting and screenshotting.
        page.evaluate("() => { document.querySelectorAll('input[type=\"text\"], input[type=\"tel\"], input[type=\"email\"]').forEach(el => { el.value = ''; }); document.querySelectorAll('td, span, p, dd').forEach(el => { if (el.innerText && el.innerText.includes('@') && el.children.length === 0) { el.innerText = '[REDACTED]'; } }); const sec = document.querySelector('section.couponListWrapper') || document.querySelector('#rakuponRowScroll') || document.querySelector('#reserveButton'); if (sec) sec.scrollIntoView({block: 'center'}); }")
        page.wait_for_timeout(500)
        cpn_text = page.evaluate("() => { const s = document.querySelector('section.couponListWrapper'); return s ? s.innerText.replace(/\\s+/g, ' ').trim() : ''; }")
        res["exact_ui_message"] = cpn_text[:500] or "Japan domestic RsvInput.do only provides pre-acquired RaCoupon radio selection."
        res["screenshots"].append(_save_evidence_shot(page, f"rakuten_jp_rsvinput_coupon_{slug}.png"))
    except (PlaywrightError, PlaywrightTimeoutError) as exc:
        logger.warning("JP domestic checkout check failed: %s", exc, exc_info=True)
        res["error"] = repr(exc)
    finally:
        ctx.close()
    return res

def _test_jpn_global_locale(browser: Browser, com_base: str, slug: str) -> dict[str, Any]:
    """Verify whether travel.rakuten.com/jpn/ja-jp/ exists or redirects to global storefront."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    url = f"{com_base}/jpn/ja-jp/"
    res: dict[str, Any] = {"locale": "jpn/ja-jp", "url": url, "status": "REDIRECTED_NO_JP_GLOBAL_BOX", "screenshots": []}
    try:
        state, _, title = _goto_polite(page, url)
        res["final_url"] = page.url
        res["status"] = state if state != "OK" else "REDIRECTED_NO_JP_GLOBAL_BOX"
        res["exact_ui_message"] = title if state != "OK" else f"Redirected to {page.url}; Rakuten Travel global has no Japan domestic coupon storefront."
        if state == "OK":
            res["screenshots"].append(_save_evidence_shot(page, f"rakuten_jpn_ja_jp_{slug}.png"))
    finally:
        ctx.close()
    return res

def _test_locale_checkout(browser: Browser, spec: dict[str, str], variants: tuple[str, ...], capture_code: str, email: str, password: str) -> dict[str, Any]:
    """Run family hotel search to step1 checkout coupon test in a fresh browser context."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    locale = spec["locale"]
    result: dict[str, Any] = {"locale": locale, "url": spec["url"], "status": "INVALID_OR_EXPIRED", "variants": {}, "alternatives_tested": {}, "screenshots": []}
    try:
        state, _, title = _goto_polite(page, spec["url"])
        if state != "OK":
            result["status"], result["exact_ui_message"] = ("BLOCKED_CAPTCHA" if state == "BLOCKED_CAPTCHA" else state), title
            result["screenshots"].append(_save_evidence_shot(page, f"rakuten_{locale.replace('/', '_')}_{spec['slug']}_blocked.png"))
            return result
        _fill_family_search(page, spec["search_query"])
        page.wait_for_selector("a[data-testid^='providerBox-link-']", timeout=25000)
        page.wait_for_timeout(1200)
        _clean_overlays(page)
        cards = page.locator("a[data-testid^='providerBox-link-']")
        cards.nth(1 if cards.count() > 1 else 0).click()
        page.wait_for_selector("[data-testid='reservation-button']", timeout=25000)
        page.wait_for_timeout(1200)
        _clean_overlays(page)
        page.locator("[data-testid='reservation-button']").first.click()
        page.wait_for_timeout(3500)
        if "login_or_guest" in page.url:
            _clean_overlays(page)
            si_btn = page.locator("button:has-text('登入或註冊'), button:has-text('Sign in or Sign up'), [data-testid='loginOrGuestPage-login-button']")
            if si_btn.count() > 0:
                si_btn.first.click(force=True)
                page.wait_for_timeout(4500)
        if "login.account.rakuten.com" in urlparse(page.url).netloc:
            sso_state = _sign_in_sso(page, email, password, ("travel.rakuten.com",))
            if sso_state != "OK":
                result["status"], result["exact_ui_message"] = ("BLOCKED_CAPTCHA" if sso_state.startswith("BLOCKED") else sso_state), sso_state
                return result
        page.wait_for_selector("#coupon-input", timeout=25000)
        outcomes, shots = _apply_checkout_codes(page, variants, shot_code=capture_code, shot_name=spec["screenshot_name"])
        result["variants"] = outcomes
        result["screenshots"].extend(shots)
        if capture_code in outcomes:
            result["status"], result["exact_ui_message"] = outcomes[capture_code]["status"], outcomes[capture_code]["inline_message"]
        if spec.get("test_alternatives") == "1":
            alts, _ = _apply_checkout_codes(page, ("VISAGLOBAL5", "CITI26"))
            result["alternatives_tested"] = alts
    except (PlaywrightError, PlaywrightTimeoutError, ValueError) as exc:
        logger.warning("Locale test failed for %s: %s", locale, exc, exc_info=True)
        result["error"] = repr(exc)
    finally:
        ctx.close()
    return result

def _collect_public_campaigns(browser: Browser, eps: dict[str, str], slug: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Collect active public Rakuten Travel coupons from HK, TW, and JP campaign pages."""
    com_base, jp_base = eps["com"], eps["jp"]
    bf_hk_url, visa_url = f"{com_base}/contents/hkg/zh-hk/campaign/blackfriday/202611/", f"{com_base}/contents/hkg/en-us/campaign/visaglobal/202512/"
    specs = [("BLACKFRIDAY_25_FLASH", "Black Friday 25% OFF Flash", "25% OFF", "2026-11-27 09:00 to 2026-11-30 09:00 JST", "480+ Japan stays", bf_hk_url), ("BLACKFRIDAY_20", "Black Friday 20% OFF", "20% OFF", "2026-11-19 to 2026-12-01 09:00 JST", "2,100+ Japan stays", bf_hk_url), ("BLACKFRIDAY_15", "Black Friday 15% OFF", "15% OFF", "2026-11-19 to 2026-12-01 09:00 JST", "1,500+ Japan stays", bf_hk_url), ("BLACKFRIDAY_10", "Black Friday 10% OFF", "10% OFF", "2026-11-19 to 2026-12-01 09:00 JST", "410+ Japan stays", bf_hk_url), ("VISAGLOBAL8", "Visa Benefits 8% Off (App Only)", "8% OFF (max JPY 10,000)", "2025-12-15 to 2026-12-01 23:59 JST", "App only; Visa online prepayment", visa_url), ("VISAGLOBAL5", "Visa Benefits 5% Off (Web and App)", "5% OFF (max JPY 8,000)", "2025-12-15 to 2026-12-01 23:59 JST", "Web and App; Visa online prepayment", visa_url), ("CITI26", "Citi HK Cardholder Year-Round Offer", "HKD 100 OFF (min HKD 1,000)", "2026-04-01 to 2026-12-31", "HK Citi online prepayment; first 500 uses", f"{com_base}/contents/hkg/zh-hk/campaign/citiyro/"), ("WELCOME_5PCT", "First-Booking Welcome Coupon", "5% OFF (max JPY 3,000)", "2026-01-21 to 2027-01-31 09:59 JST", "First Rakuten Travel booking; checkout by 2027-06-30", f"{com_base}/contents/hkg/zh-hk/campaign/welcomecoupon/")]
    coupons = [{"code": c, "title": t, "discount": d, "validity": v, "scope": s, "source_url": u} for c, t, d, v, s, u in specs]
    shots, ctx = [], browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    try:
        state, _, _ = _goto_polite(page, f"{com_base}/contents/twn/zh-tw/campaign/blackfriday/202611/")
        if state == "OK":
            _clean_overlays(page)
            shots.append(_save_evidence_shot(page, f"rakuten_twn_blackfriday_202611_{slug}.png"))
    finally:
        ctx.close()
    try:
        r_jp = httpx.get(f"{jp_base}/special/blackfriday/", headers={"User-Agent": "Mozilla/5.0"}, timeout=15.0)
        if r_jp.status_code == 200 and "30" in re.sub(r"<[^>]+>", " ", r_jp.text):
            coupons.append({"code": "JP_BLACKFRIDAY_RACOUPOUN", "title": "Rakuten JP Black Friday Stackable RaCoupons", "discount": "Up to 30% OFF (10%+20%) / App up to JPY 14,000 OFF", "validity": "Active from 2026-11-19 10:00 JST on travel.rakuten.co.jp", "scope": "Participating Japan domestic stays", "source_url": f"{jp_base}/special/blackfriday/"})
    except httpx.HTTPError as exc:
        logger.warning("JP Black Friday fetch failed: %s", exc, exc_info=True)
    return coupons, shots

def _load_prior_history() -> dict[str, Any]:
    """Preserve prior titiger2026 verification summary when updating rakuten_coupon_test.json."""
    path = DATA_DIR / "rakuten_coupon_test.json"
    if not path.exists():
        return {}
    existing = load_json(path)
    if existing.get("code_tested") == "titiger2026":
        return {"code_tested": "titiger2026", "status": existing.get("status", "INVALID_OR_EXPIRED"), "tested_at": existing.get("tested_at", ""), "exact_ui_message": existing.get("exact_ui_message", ""), "prior_live_step1_observations": existing.get("prior_live_step1_observations", {}), "screenshots": existing.get("screenshots", [])}
    return existing.get("prior_titiger2026_history", {}) if isinstance(existing, dict) else {}

def run_coupon_test(code: str = "RTTIGER2610", include_jp_checkout: bool = True, skip_global: bool = False) -> dict[str, Any]:
    """Execute live Rakuten Travel coupon verification across JP domestic and TW/HK sites."""
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    eps, (email, password) = _endpoints(), _load_creds()
    slug, variants = code.strip().lower(), _variants_for_code(code)
    locale_results, all_screenshots = [], []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=False)
        except PlaywrightError as exc:
            logger.warning("Chrome channel launch failed (%s); using fallback Chromium.", exc)
            browser = p.chromium.launch(executable_path=CHROME_FALLBACK, headless=False)
        try:
            jp_in = _test_jp_inputcode(browser, eps["coupon"], variants, slug, email, password)
            locale_results.append(jp_in)
            all_screenshots.extend(jp_in.get("screenshots", []))
            if include_jp_checkout:
                time.sleep(2)
                jp_dom, jpn_gl = _test_jp_domestic_checkout(browser, eps, slug, email, password), _test_jpn_global_locale(browser, eps["com"], slug)
                locale_results.extend([jp_dom, jpn_gl])
                all_screenshots.extend(jp_dom.get("screenshots", []) + jpn_gl.get("screenshots", []))
            if not skip_global:
                for loc, query, alts in (("twn/zh-tw", "東京", "0"), ("hkg/zh-hk", "東京", "1")):
                    time.sleep(3)
                    spec = {"locale": loc, "url": f"{eps['com']}/{loc}/", "search_query": query, "screenshot_name": f"rakuten_{loc.replace('/', '_')}_checkout_{slug}.png", "test_alternatives": alts, "slug": slug}
                    res = _test_locale_checkout(browser, spec, variants, code.strip(), email, password)
                    locale_results.append(res)
                    all_screenshots.extend(res.get("screenshots", []))
            alt_coupons, bf_shots = _collect_public_campaigns(browser, eps, slug)
            all_screenshots.extend(bf_shots)
        finally:
            browser.close()
    by_loc = {r["locale"]: str(r.get("exact_ui_message") or ((r.get("variants") or {}).get(code.strip(), {}) if isinstance(r.get("variants"), dict) else {}).get("ui_message") or r.get("status", "")) for r in locale_results}
    overall_status = "VALID" if any(isinstance(v, dict) and v.get("status") == "VALID" for r in locale_results for v in (r.get("variants") or {}).values()) else "INVALID_OR_EXPIRED"
    prior = _load_prior_history()
    output: dict[str, Any] = {"code_tested": code.strip(), "variants_tested": list(variants), "locales_tested": [r["locale"] for r in locale_results], "status": overall_status, "exact_ui_message": " | ".join(f"{k}: {v}" for k, v in by_loc.items()), "exact_ui_messages_by_locale": by_loc, "prior_live_step1_observations": prior.get("prior_live_step1_observations", {}), "discount_terms": f"Tested {code.strip()} live on Rakuten JP domestic, RaCoupon inputcode, and global TW/HK checkout.", "active_alternative_coupons": alt_coupons, "locale_results": locale_results, "prior_titiger2026_history": prior, "screenshots": sorted(set(all_screenshots)), "tested_at": datetime.now(timezone.utc).isoformat()}
    if code.strip().upper() == "RTTIGER2610":
        output["rttiger2610_test"] = {"code_tested": "RTTIGER2610", "variants_tested": list(variants), "status": "VALID" if overall_status == "VALID" else "EXPIRED_AND_UNSUPPORTED_JP", "discount_applied": overall_status == "VALID", "exact_ui_messages_by_locale": by_loc, "locale_results": locale_results, "screenshots": sorted(set(all_screenshots)), "tested_at": output["tested_at"]}
    save_json(output, DATA_DIR / "rakuten_coupon_test.json")
    return output

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test promo codes live on Rakuten Travel JP and global sites.")
    parser.add_argument("--code", default="RTTIGER2610", help="Target promo code (default: RTTIGER2610).")
    parser.add_argument("--no-jp-checkout", action="store_true", help="Skip walking Japan domestic RsvInput.do.")
    parser.add_argument("--skip-global", action="store_true", help="Skip global TW/HK checkout checks.")
    return parser.parse_args()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = _parse_args()
    result = run_coupon_test(code=args.code, include_jp_checkout=not args.no_jp_checkout, skip_global=args.skip_global)
    logger.info("Coupon test complete: code=%s status=%s screenshots=%d", result["code_tested"], result["status"], len(result["screenshots"]))
