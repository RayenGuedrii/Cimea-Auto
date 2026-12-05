#!/usr/bin/env python3
"""
CIMEA DiploMe — auto-refresh & auto-advance to Payment
========================================================
 
What this does
---------------
1. Opens a real Chrome window using a PERSISTENT profile stored on your disk
   (./cimea_browser_profile). The first time you run this script, you must
   log in by hand in that window. Your session cookies are then saved to
   that profile folder, so future runs stay logged in automatically.
   -> This script never reads, stores, or types your password anywhere.
 
2. Starts immediately as soon as you run it (no flags needed) and loops:
     - reloads https://mywallet.cimea-diplome.it/#/service/new
     - if the page shows a wizard step that ISN'T "Payment", clicks the
       first button matching BUTTON_TEXT_PATTERNS to advance
     - if the Payment step shows the "maximum limit of requests" banner,
       waits (randomized delay) and reloads again
     - if the Payment step shows WITHOUT that banner (i.e. real payment
       UI, e.g. card fields / a price / a "Pay"/"Finalize" button), it
       STOPS IMMEDIATELY, beeps, prints a big alert, and leaves the
       browser open on that page for YOU to complete the payment.
       The script never clicks anything on that final payment form.
     - if it detects the login page (session expired), it stops and
       tells you to log back in.
 
The first time you run this, watch it closely so you can confirm the button
text patterns actually match what's on your account. The exact labels on
steps 1-3 were not visible when writing this, only the paid step (step 4),
so BUTTON_TEXT_PATTERNS is a best guess you may need to adjust.
 
Setup
-----
    python3 -m venv venv
    source venv/bin/activate          # Windows: venv\\Scripts\\activate
    pip install playwright
    playwright install chromium
 
Run
---
    python3 cimea_auto.py                    # starts immediately
    python3 cimea_auto.py --wait-until 13:00  # optional: wait for a specific time
                                               # (Europe/Rome) before starting
"""
 
import random
import sys
import time
from datetime import datetime, timedelta
 
try:
    from zoneinfo import ZoneInfo
except ImportError:
    print("This script needs Python 3.9+ (for zoneinfo). Please upgrade Python.")
    sys.exit(1)
 
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
 
# ---------------------------------------------------------------------------
# Configuration — adjust as needed
# ---------------------------------------------------------------------------
 
TARGET_URL = "https://mywallet.cimea-diplome.it/#/service/new"
LOGIN_URL_MARKER = "/#/auth/login"          # how we detect "you got logged out"
PROFILE_DIR = "./cimea_browser_profile"     # persistent login storage
 
START_TZ = ZoneInfo("Europe/Rome")          # used only if --wait-until is passed
 
MIN_POLL_SECONDS = 20                       # don't go below this — be a good citizen
MAX_POLL_SECONDS = 40
 
# Text the "still blocked" banner contains. Update if the wording changes.
LIMIT_BANNER_TEXT = "maximum limit of requests"
 
# Buttons that advance a wizard step. Update after your first test run
# once you see the real labels on steps 1-3.
BUTTON_TEXT_PATTERNS = [
    r"save\s*and\s*next",
    r"^next$",
    r"continue",
    r"proceed",
]
 
# Words that suggest the REAL payment form is showing (not the "blocked" banner).
# ("billing address" / "processing time" confirmed present on your actual
# payment step when it opened briefly on 2026-08-15.)
PAYMENT_READY_HINTS = [
    "card number",
    "credit card",
    "total",
    "pay now",
    "finalize",
    "complete payment",
    "billing address",
    "processing time",
]
 
# ---------------------------------------------------------------------------
 
 
def alert(message):
    """Loud, hard-to-miss terminal alert."""
    bell = "\a" * 3
    banner = "!" * 70
    print(f"\n{bell}{banner}\n{message}\n{banner}\n")
 
 
def find_advance_button(page):
    import re
    for pattern in BUTTON_TEXT_PATTERNS:
        try:
            btn = page.get_by_role("button", name=re.compile(pattern, re.I)).first
            if btn.is_visible(timeout=1000):
                return btn
        except PlaywrightTimeoutError:
            continue
        except Exception:
            continue
    return None
 
 
def page_shows_login(page):
    return LOGIN_URL_MARKER in page.url
 
 
def page_text_lower(page):
    try:
        return page.inner_text("body").lower()
    except Exception:
        return ""
 
 
def wait_for_real_content(page, timeout_s=12, min_chars=60, interval_s=0.4):
    """
    This is a single-page app: right after navigation the page can be briefly
    near-empty while its JS renders the real content. Poll until there's
    actually enough text to make a decision from, instead of trusting
    networkidle alone (which can fire before the SPA finishes rendering).
    Returns True if real content appeared in time, False if it timed out.
    """
    start = time.time()
    while time.time() - start < timeout_s:
        text = page_text_lower(page)
        if len(text.strip()) >= min_chars:
            return True
        time.sleep(interval_s)
    return False
 
 
def parse_wait_until_arg():
    """--wait-until HH:MM  ->  seconds to sleep before starting (Europe/Rome), or None."""
    if "--wait-until" not in sys.argv:
        return None
    idx = sys.argv.index("--wait-until")
    if idx + 1 >= len(sys.argv):
        print("--wait-until needs a value like --wait-until 13:00")
        sys.exit(1)
    hh, mm = sys.argv[idx + 1].split(":")
    now = datetime.now(START_TZ)
    target = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds(), target
 
 
def main():
    # Default: runs immediately the moment you start it — no flags needed.
    # Pass --wait-until HH:MM (Europe/Rome) only if you specifically want it
    # to sit and wait for a particular time of day before starting.
    wait_arg = parse_wait_until_arg()
    if wait_arg:
        wait_s, target = wait_arg
        print(f"Waiting until {target.isoformat()} (Europe/Rome) — "
              f"about {wait_s/60:.1f} minutes from now.")
        print("Leave this terminal running. Press Ctrl+C to cancel.")
        time.sleep(wait_s)
    else:
        print("Starting immediately.")
 
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            PROFILE_DIR,
            headless=False,   # keep visible so you can log in / watch / take over
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(TARGET_URL)
 
        if page_shows_login(page):
            alert(
                "You're not logged in yet (or your session expired).\n"
                "Please log in by hand in the browser window that just opened.\n"
                "Once you're logged in and back on the service page, press Enter here to continue."
            )
            input("Press Enter once you're logged in... ")
            page.goto(TARGET_URL)
 
        attempt = 0
        while True:
            attempt += 1
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except PlaywrightTimeoutError:
                pass  # SPA may keep a background connection open; fall through to content check
 
            if not wait_for_real_content(page):
                print(f"[Attempt {attempt}] Page didn't render real content in time — reloading to retry.")
                time.sleep(random.uniform(MIN_POLL_SECONDS, MAX_POLL_SECONDS))
                page.goto(TARGET_URL)
                continue
 
            if page_shows_login(page):
                alert(
                    f"[Attempt {attempt}] Your session expired. Please log in again "
                    "in the open browser window, then press Enter here to resume."
                )
                input("Press Enter once you're logged in again... ")
                page.goto(TARGET_URL)
                continue
 
            text = page_text_lower(page)
 
            on_payment_step_blocked = LIMIT_BANNER_TEXT in text
            looks_payment_ready = any(hint in text for hint in PAYMENT_READY_HINTS) and not on_payment_step_blocked
 
            if looks_payment_ready:
                alert(
                    f"[Attempt {attempt}] Payment step looks OPEN — the limit banner is gone "
                    "and payment-related content is showing.\n"
                    "STOPPING HERE. Go complete the payment yourself in the open browser window.\n"
                    "Nothing was clicked on the payment form."
                )
                print("Script finished. Browser window left open — go finish the payment.")
                return
 
            if on_payment_step_blocked:
                delay = random.uniform(MIN_POLL_SECONDS, MAX_POLL_SECONDS)
                print(f"[Attempt {attempt}] Still blocked (limit banner present). "
                      f"Reloading in {delay:.0f}s...")
                time.sleep(delay)
                page.goto(TARGET_URL)
                continue
 
            # Not on payment step yet — try to advance the wizard.
            btn = find_advance_button(page)
            if btn:
                print(f"[Attempt {attempt}] Not on Payment step yet — clicking advance button.")
                try:
                    btn.click(timeout=5000)
                    page.wait_for_timeout(1500)
                except Exception as e:
                    print(f"  Click failed ({e}); reloading instead.")
                    time.sleep(random.uniform(MIN_POLL_SECONDS, MAX_POLL_SECONDS))
                    page.goto(TARGET_URL)
            else:
                print(f"[Attempt {attempt}] No known advance button found and no limit banner. "
                      "Check BUTTON_TEXT_PATTERNS / take a look at the browser window.")
                delay = random.uniform(MIN_POLL_SECONDS, MAX_POLL_SECONDS)
                time.sleep(delay)
                page.goto(TARGET_URL)
 
 
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelled by user.")