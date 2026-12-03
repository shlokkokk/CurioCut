import os
import re
import sys
import json
import time
import urllib.request
import urllib.error
import urllib.parse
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


def build_cookie_header_and_xsrf(raw_cookie_entry):
    """Normalizes string/dict/Cookie-Editor list into a Cookie header string and unquoted XSRF-TOKEN."""
    pairs = []
    if isinstance(raw_cookie_entry, list):
        for c in raw_cookie_entry:
            name = c.get("name")
            val = c.get("value")
            if name and val is not None:
                pairs.append((str(name).strip(), str(val).strip()))
    elif isinstance(raw_cookie_entry, dict):
        for k, v in raw_cookie_entry.items():
            if k and v is not None:
                pairs.append((str(k).strip(), str(v).strip()))
    elif isinstance(raw_cookie_entry, str):
        for part in raw_cookie_entry.split(";"):
            part = part.strip()
            if "=" in part:
                k, v = part.split("=", 1)
                pairs.append((k.strip(), v.strip()))

    cookie_header = "; ".join(f"{k}={v}" for k, v in pairs)
    xsrf = ""
    for k, v in pairs:
        if k == "XSRF-TOKEN":
            xsrf = urllib.parse.unquote(v)
            break
    return cookie_header, xsrf


def call_kaggle_internal(method, payload, cookie_header, xsrf):
    """Calls Kaggle's internal JSON-RPC endpoint using browser session cookies."""
    req = urllib.request.Request(
        f"https://www.kaggle.com/api/i/{method}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Cookie": cookie_header,
            "X-XSRF-TOKEN": xsrf,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Origin": "https://www.kaggle.com",
            "Referer": "https://www.kaggle.com/",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(body) if body.strip() else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"raw": body[:300]}


def format_age_hours(hours):
    total_mins = max(0, int(round(hours * 60)))
    h, m = divmod(total_mins, 60)
    if h > 0:
        return f"{h}h {m}m"
    return f"{m}m"


def inspect_and_cancel_if_stuck(user, token, raw_cookies):
    cookie_header, xsrf = build_cookie_header_and_xsrf(raw_cookies)
    if not cookie_header or not xsrf:
        print(f"  [{user}] No valid cookies / XSRF-TOKEN found.")
        return "invalid"

    now_utc = datetime.now(timezone.utc)
    now_ist = datetime.now(IST_TZ).strftime("%Y-%m-%d %I:%M %p IST")
    kernel_url = f"https://www.kaggle.com/code/{user}/{KERNEL_SLUG}"

    # 1. Verify session cookie is still authenticated
    st_code, user_data = call_kaggle_internal("users.UsersService/GetCurrentUser", {}, cookie_header, xsrf)
    if st_code != 200 or not user_data.get("userName"):
        print(f"  [{user}] Session cookie expired or not logged in! (GetCurrentUser HTTP {st_code})")
        try:
            from discord_notifier import notify_cookie_alert
            notify_cookie_alert(
                title=f"Session Cookie Expired ({user})",
                details=(
                    f"• **Checked At:** `{now_ist}`\n"
                    f"• **Account:** `{user}`\n"
                    f"• **Status:** `Expired / Signed Out (HTTP {st_code})`\n"
                    f"Please refresh `{user}` cookies in `KAGGLE_COOKIES_JSON`."
                ),
                button_label=f"Open {user} on Kaggle",
                button_url=kernel_url,
            )
        except Exception as ex:
            print(f"  [{user}] Cookie alert notice: {ex}")
        return "expired"

    # 2. List active kernel sessions directly via Kaggle internal API
    sess_code, sess_data = call_kaggle_internal("kernels.KernelsService/ListKernelSessions", {}, cookie_header, xsrf)
    if sess_code != 200:
        print(f"  [{user}] ListKernelSessions failed (HTTP {sess_code}): {sess_data}")
        return "error"

    sessions = sess_data.get("sessions") or []
    matching = [
        s for s in sessions
        if (s.get("type") or "").upper() == "BATCH"
        and "curiocut" in (s.get("title") or "").lower()
    ]
    if not matching:
        print(f"  [{user}] No active BATCH CurioCut session found in ListKernelSessions (total={len(sessions)}).")
        return "none"

    did_cancel_any = False
    for s in matching:
        run_id = s.get("kernelRunId")
        ver_num = s.get("versionNumber")
        version_str = f"v{ver_num}" if ver_num is not None else "unknown version"
        created_raw = s.get("dateCreated") or ""
        try:
            created_dt = datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
        except Exception:
            print(f"  [{user}] Could not parse dateCreated={created_raw!r} for {version_str}; skipping.")
            continue

        age_hours = (now_utc - created_dt).total_seconds() / 3600.0
        age_label = format_age_hours(age_hours)
        print(f"  [{user}] Active BATCH session -> {version_str} (runId={run_id}) | Age: {age_label}")

        if age_hours < MAX_QUEUE_HOURS:
            print(f"  [{user}] {version_str} queued for {age_label} (< {MAX_QUEUE_HOURS:g}h threshold). Leaving active.")
            continue

        # Final race-condition guard: re-verify via Kaggle public API right before cancelling
        live_st = get_kernel_status(user, token)
        if live_st != "queued":
            print(f"  [{user}] Safety abort: status changed to '{live_st}' before cancel!")
            continue

        print(f"  [{user}] Cancelling stuck {version_str} (runId={run_id}, age={age_label} >= {MAX_QUEUE_HOURS:g}h)...")
        c_code, c_resp = call_kaggle_internal(
            "kernels.KernelsService/CancelKernelSession",
            {"kernelSessionId": run_id},
            cookie_header,
            xsrf,
        )
        if c_code != 200:
            print(f"  [{user}] CancelKernelSession failed (HTTP {c_code}): {c_resp}")
            continue

        time.sleep(3)
        new_status = get_kernel_status(user, token)
        print(f"  [{user}] Post-cancel Kaggle API status: {new_status}")
        did_cancel_any = True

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

    return "cancelled" if did_cancel_any else "active_under_threshold"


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

    expired_accounts = []
    for acc in queued_accounts:
        user = acc["user"]
        raw_c = cookies_map.get(user)
        if not raw_c:
            print(f"  [{user}] Queued, but no cookie found in KAGGLE_COOKIES_JSON.")
            continue
        try:
            outcome = inspect_and_cancel_if_stuck(user, acc["token"], raw_c)
            if outcome == "cancelled":
                cancelled_count += 1
            elif outcome == "expired":
                expired_accounts.append(user)
        except Exception as e:
            print(f"  [{user}] Janitor error: {e}")

    if cancelled_count == 0:
        if expired_accounts:
            result_line = f"`0 cancelled` ({len(expired_accounts)} expired cookies: {', '.join(expired_accounts)} — see `#cookie-alerts`)"
            title_line = "Queue Check Complete — Cookie Refresh Needed"
            color_val = 0xF59E0B
        else:
            result_line = f"`0 cancelled` (any queued jobs are `< {MAX_QUEUE_HOURS:g}h`)"
            title_line = "Queue Check Complete — No Stuck Queues"
            color_val = 0x64748B
        try:
            from discord_notifier import notify_queue_cancel
            notify_queue_cancel(
                title=title_line,
                details=(
                    f"• **Checked At:** `{now_ist}`\n"
                    f"• **Result:** {result_line}\n\n"
                    f"**Account Status:**\n" + "\n".join(status_lines)
                ),
                color=color_val,
            )
        except Exception as ex:
            print(f"  Notice: Heartbeat dispatch: {ex}")


if __name__ == "__main__":
    main()
