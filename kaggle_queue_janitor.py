import os
import re
import sys
import json
import urllib.request
from datetime import datetime, timezone, timedelta

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

KERNEL_SLUG = "curiocut-gpu-engine"
MAX_QUEUE_HOURS = float(os.environ.get("MAX_QUEUE_HOURS", "2.0"))
IST_TZ = timezone(timedelta(hours=5, minutes=30))


def load_kaggle_pool():
    pool = []
    u1 = os.environ.get("KAGGLE_USERNAME", "").strip() or "shlokkshahh"
    t1 = os.environ.get("KAGGLE_API_TOKEN", "").strip()
    if t1:
        pool.append({"user": u1, "token": t1})
    for idx in range(2, 25):
        u = os.environ.get(f"KAGGLE_USERNAME_{idx}", "").strip()
        t = os.environ.get(f"KAGGLE_API_TOKEN_{idx}", "").strip()
        if u and t and not any(a["user"] == u for a in pool):
            pool.append({"user": u, "token": t})
    return pool


def get_kernel_status(user, token):
    url = f"https://www.kaggle.com/api/v1/kernels/status?userName={user}&kernelSlug={KERNEL_SLUG}"
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}", "User-Agent": "kaggle-api/v1.6.14"}
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return (data.get("status") or "unknown").lower()


def parse_cookies_for_playwright(raw_cookie_entry):
    """Accepts a raw Cookie header string, a key-value dict, or a Cookie-Editor JSON list."""
    pw_cookies = []
    if isinstance(raw_cookie_entry, list):
        for c in raw_cookie_entry:
            name = c.get("name")
            val = c.get("value")
            if not name or val is None:
                continue
            item = {
                "name": name,
                "value": str(val),
                "path": c.get("path", "/"),
                "secure": bool(c.get("secure", True)),
                "httpOnly": bool(c.get("httpOnly", False)),
            }
            if name.startswith("__Host-"):
                item["url"] = "https://www.kaggle.com/"
                item["secure"] = True
            else:
                item["domain"] = c.get("domain", ".kaggle.com")
            pw_cookies.append(item)
        return pw_cookies

    if isinstance(raw_cookie_entry, dict):
        pairs = raw_cookie_entry.items()
    elif isinstance(raw_cookie_entry, str):
        pairs = []
        for part in raw_cookie_entry.split(";"):
            part = part.strip()
            if "=" in part:
                k, v = part.split("=", 1)
                pairs.append((k.strip(), v.strip()))
    else:
        return pw_cookies

    for name, val in pairs:
        if not name:
            continue
        if name.startswith("__Host-"):
            pw_cookies.append({
                "name": name,
                "value": val,
                "url": "https://www.kaggle.com/",
                "secure": True,
                "httpOnly": True,
            })
        else:
            pw_cookies.append({
                "name": name,
                "value": val,
                "domain": ".kaggle.com",
                "path": "/",
                "secure": True,
            })
    return pw_cookies


def parse_age_hours(text):
    """Parses Kaggle Active Events age tokens like '21h', '1h 30m', '45m', '2d', '<1m' into hours."""
    if not text:
        return None, None
    low = text.lower()
    if "just now" in low or "<1m" in low or "< 1m" in low:
        return 0.01, "<1m"

    matches = re.findall(r"(?:^|\s)(\d+)(d|h|m|s)(?=\s|$)", low)
    if not matches:
        return None, None

    total_hours = 0.0
    labels = []
    for num_str, unit in matches:
        val = int(num_str)
        if unit == "d":
            total_hours += val * 24.0
            labels.append(f"{val}d")
        elif unit == "h":
            total_hours += float(val)
            labels.append(f"{val}h")
        elif unit == "m":
            total_hours += val / 60.0
            labels.append(f"{val}m")
        elif unit == "s":
            total_hours += val / 3600.0
            labels.append(f"{val}s")
    return total_hours, " ".join(labels)


def is_loc_visible(loc, timeout_ms=2000):
    """Safe visibility check compatible across all Playwright Python versions."""
    try:
        loc.wait_for(state="visible", timeout=timeout_ms)
        return True
    except Exception:
        return False


def find_queued_event_card(page):
    """Finds the smallest DOM container representing the Queued CurioCut GPU Engine Active Event card."""
    candidates = page.locator("div:has-text('CurioCut GPU Engine'):has-text('Queued')")
    count = candidates.count()
    best_loc = None
    best_len = 999999
    for i in range(count):
        cand = candidates.nth(i)
        try:
            txt = cand.inner_text(timeout=1500)
        except Exception:
            continue
        low = txt.lower()
        if "curiocut gpu engine" in low and "queued" in low and len(txt) < 600:
            if len(txt) < best_len:
                best_len = len(txt)
                best_loc = cand
    return best_loc


def inspect_and_cancel_if_stuck(user, token, raw_cookies):
    from playwright.sync_api import sync_playwright

    pw_cookies = parse_cookies_for_playwright(raw_cookies)
    if not pw_cookies:
        print(f"  [{user}] No valid cookies found.")
        return

    now_ist = datetime.now(IST_TZ).strftime("%Y-%m-%d %I:%M %p IST")
    kernel_url = f"https://www.kaggle.com/code/{user}/{KERNEL_SLUG}"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        context.add_cookies(pw_cookies)
        page = context.new_page()

        try:
            home_url = "https://www.kaggle.com/"
            print(f"  [{user}] Opening {home_url} ...")
            page.goto(home_url, wait_until="domcontentloaded", timeout=45000)
            # Wait for React SPA & Active Events bar to hydrate
            is_loc_visible(page.locator("text=/Active Event|CurioCut GPU Engine/i").first, 12000)
            page.wait_for_timeout(2000)

            # Check if cookie expired (redirected to login or Sign In button shown)
            if "/account/login" in page.url or is_loc_visible(page.locator("button:has-text('Sign In'), a:has-text('Sign In')").first, 2000):
                print(f"  [{user}] Session cookie expired or not logged in!")
                try:
                    from discord_notifier import notify_cookie_alert
                    notify_cookie_alert(
                        title=f"Session Cookie Expired ({user})",
                        details=(
                            f"• **Checked At:** `{now_ist}`\n"
                            f"• **Account:** `{user}`\n"
                            f"• **Status:** `Expired / Signed Out`\n"
                            f"Please refresh `KAGGLE_COOKIES_JSON` in GitHub Secrets."
                        ),
                        button_label=f"Open {user} on Kaggle",
                        button_url=kernel_url,
                    )
                except Exception:
                    pass
                return

            # Ensure Active Events drawer is visible / expanded
            active_event_toggle = page.locator("text=/Active Event/i").first
            if is_loc_visible(active_event_toggle, 5000):
                if not find_queued_event_card(page):
                    try:
                        active_event_toggle.click(timeout=3000)
                        page.wait_for_timeout(1500)
                    except Exception:
                        pass

            card_loc = find_queued_event_card(page)
            if not card_loc:
                # Fallback: also try the kernel page directly
                page.goto(kernel_url, wait_until="domcontentloaded", timeout=45000)
                is_loc_visible(page.locator("text=/Active Event|Queued/i").first, 8000)
                page.wait_for_timeout(1500)
                ae2 = page.locator("text=/Active Event/i").first
                if is_loc_visible(ae2, 3000) and not find_queued_event_card(page):
                    try:
                        ae2.click(timeout=2000)
                        page.wait_for_timeout(1500)
                    except Exception:
                        pass
                card_loc = find_queued_event_card(page)

            if not card_loc:
                ae_dbg = ""
                try:
                    ae_dbg = page.locator("text=/Active Event/i").first.inner_text(timeout=1000)
                except Exception:
                    pass
                print(f"  [{user}] No 'Queued' Active Event card found (url={page.url}, active_bar={ae_dbg!r}).")
                return

            card_text = card_loc.inner_text(timeout=3000)
            low_card = card_text.lower()
            if "running" in low_card or "queued" not in low_card:
                print(f"  [{user}] Safety abort: card is no longer purely Queued ({card_text!r}).")
                return

            ver_match = re.search(r"Version\s*#?(\d+)", card_text, re.IGNORECASE)
            version_str = f"v{ver_match.group(1)}" if ver_match else "unknown version"
            age_hours, age_label = parse_age_hours(card_text)

            print(f"  [{user}] Active Event -> {version_str} | Queued age: {age_label or 'unknown'}")

            if age_hours is None:
                print(f"  [{user}] Could not determine exact queue age from DOM; skipping cancel to stay safe.")
                return

            if age_hours < MAX_QUEUE_HOURS:
                print(f"  [{user}] Queued for {age_label} (< {MAX_QUEUE_HOURS:g}h threshold). Leaving active.")
                return

            # Final race-condition guard: re-verify via Kaggle API right before clicking Cancel
            live_st = get_kernel_status(user, token)
            if live_st != "queued":
                print(f"  [{user}] Safety abort: status changed to '{live_st}' before cancel!")
                return

            print(f"  [{user}] Queued for {age_label} (>= {MAX_QUEUE_HOURS:g}h). Clicking Cancel...")

            # Click the three-dots menu button strictly inside this exact card
            btns = card_loc.locator("button")
            if btns.count() == 0:
                print(f"  [{user}] Could not find '...' menu button inside Active Event card.")
                return

            btns.last.click(timeout=3000)
            page.wait_for_timeout(1000)

            # Click Cancel / Stop menu item
            cancel_clicked = False
            for cancel_text in ["Cancel Run", "Cancel", "Stop Session", "Stop"]:
                item = page.locator(
                    f"[role='menuitem']:has-text('{cancel_text}'), "
                    f"[role='menu'] button:has-text('{cancel_text}'), "
                    f"[role='menu'] li:has-text('{cancel_text}'), "
                    f"ul li:has-text('{cancel_text}')"
                ).first
                if is_loc_visible(item, 2000):
                    item.click(timeout=3000)
                    cancel_clicked = True
                    page.wait_for_timeout(1500)
                    break

            if not cancel_clicked:
                print(f"  [{user}] Menu opened, but no Cancel/Stop option was found.")
                return

            # Handle optional confirmation modal
            for confirm_text in ["Cancel Run", "Confirm", "Yes", "Stop"]:
                cbtn = page.locator(f"[role='dialog'] button:has-text('{confirm_text}')").first
                if is_loc_visible(cbtn, 1500):
                    cbtn.click(timeout=2000)
                    page.wait_for_timeout(2000)
                    break

            # Verify via API status
            page.wait_for_timeout(3000)
            new_status = get_kernel_status(user, token)
            print(f"  [{user}] Post-cancel Kaggle API status: {new_status}")

            try:
                from discord_notifier import notify_queue_cancel
                notify_queue_cancel(
                    title=f"Cancelled Stuck Queue ({user})",
                    details=(
                        f"• **Checked At:** `{now_ist}`\n"
                        f"• **Account:** `{user}`\n"
                        f"• **Version:** `{version_str}`\n"
                        f"• **Time in Queue:** `{age_label}` (threshold: `{MAX_QUEUE_HOURS:g}h`)\n"
                        f"• **Action:** `Cancelled` (API status now: `{new_status.upper()}`)"
                    ),
                    color=0x10B981 if new_status != "queued" else 0xF59E0B,
                    button_label=f"Open {user} on Kaggle",
                    button_url=kernel_url,
                )
            except Exception as ex:
                print(f"  [{user}] Discord notification notice: {ex}")
            return True

        finally:
            browser.close()
    return False


def main():
    pool = load_kaggle_pool()
    if not pool:
        print("No Kaggle accounts configured.")
        return

    raw_cookies_env = os.environ.get("KAGGLE_COOKIES_JSON", "").strip()
    cookies_map = {}
    if raw_cookies_env:
        try:
            cookies_map = json.loads(raw_cookies_env)
        except Exception as e:
            print(f"Error parsing KAGGLE_COOKIES_JSON: {e}")

    now_ist = datetime.now(IST_TZ).strftime("%Y-%m-%d %I:%M %p IST")
    print(f"[QUEUE JANITOR] Running check at {now_ist} (threshold: {MAX_QUEUE_HOURS:g}h)")

    queued_accounts = []
    status_lines = []
    cancelled_count = 0
    for acc in pool:
        user = acc["user"]
        try:
            st = get_kernel_status(user, acc["token"])
            print(f"  - {user}: {st.upper()}")
            st_labels = {
                "complete": "IDLE (Complete)",
                "cancelacknowledged": "IDLE (Cancelled)",
                "error": "IDLE (Last Failed)",
                "running": "RUNNING",
                "queued": "QUEUED",
            }
            status_lines.append(f"  • `{user}` — `{st_labels.get(st, st.upper())}`")
            if st == "queued":
                queued_accounts.append(acc)
        except Exception as e:
            print(f"  - {user}: status check error ({e})")
            status_lines.append(f"  • `{user}` — `ERROR`")

    if not queued_accounts:
        print("[QUEUE JANITOR] No accounts are queued. Exiting cleanly.")
        try:
            from discord_notifier import notify_queue_cancel
            notify_queue_cancel(
                title="Queue Check Complete — All Clear",
                details=(
                    f"• **Checked At:** `{now_ist}`\n"
                    f"• **Result:** `0 queued` (nothing to cancel)\n\n"
                    f"**Account Status:**\n" + "\n".join(status_lines)
                ),
                color=0x64748B,
            )
        except Exception as ex:
            print(f"  Notice: Heartbeat dispatch: {ex}")
        return

    for acc in queued_accounts:
        user = acc["user"]
        raw_c = cookies_map.get(user)
        if not raw_c:
            print(f"  [{user}] Queued, but no cookie found in KAGGLE_COOKIES_JSON.")
            continue
        try:
            did_cancel = inspect_and_cancel_if_stuck(user, acc["token"], raw_c)
            if did_cancel:
                cancelled_count += 1
        except Exception as e:
            print(f"  [{user}] Browser janitor error: {e}")

    if cancelled_count == 0:
        try:
            from discord_notifier import notify_queue_cancel
            notify_queue_cancel(
                title="Queue Check Complete — No Stuck Queues",
                details=(
                    f"• **Checked At:** `{now_ist}`\n"
                    f"• **Result:** `0 cancelled` (any queued jobs are `< {MAX_QUEUE_HOURS:g}h`)\n\n"
                    f"**Account Status:**\n" + "\n".join(status_lines)
                ),
                color=0x64748B,
            )
        except Exception as ex:
            print(f"  Notice: Heartbeat dispatch: {ex}")


if __name__ == "__main__":
    main()
