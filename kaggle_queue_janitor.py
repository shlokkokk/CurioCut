import os
import re
import sys
import json
import time
import base64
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


def parse_cookie_dict(raw_cookie_entry):
    """Normalizes string/dict/Cookie-Editor list into an ordered dict of name -> value."""
    cookies = {}
    if isinstance(raw_cookie_entry, list):
        for c in raw_cookie_entry:
            name = c.get("name")
            val = c.get("value")
            if name and val is not None:
                cookies[str(name).strip()] = str(val).strip()
    elif isinstance(raw_cookie_entry, dict):
        for k, v in raw_cookie_entry.items():
            if k and v is not None:
                cookies[str(k).strip()] = str(v).strip()
    elif isinstance(raw_cookie_entry, str):
        for part in raw_cookie_entry.split(";"):
            part = part.strip()
            if "=" in part:
                k, v = part.split("=", 1)
                cookies[k.strip()] = v.strip()
    return cookies


def format_cookie_header_and_xsrf(cookie_dict):
    cookie_header = "; ".join(f"{k}={v}" for k, v in cookie_dict.items())
    xsrf = urllib.parse.unquote(cookie_dict.get("XSRF-TOKEN", ""))
    return cookie_header, xsrf


def merge_set_cookies(cookie_dict, set_cookie_headers):
    """Merges Set-Cookie response headers into cookie_dict and returns list of changed cookie names."""
    changed = []
    for hdr in set_cookie_headers or []:
        first_part = hdr.split(";", 1)[0].strip()
        if "=" not in first_part:
            continue
        k, v = first_part.split("=", 1)
        k, v = k.strip(), v.strip()
        if not k or not v:
            continue
        if cookie_dict.get(k) != v:
            cookie_dict[k] = v
            changed.append(k)
    return changed


def refresh_kaggle_session_cookies(user, raw_cookies):
    """Hits kaggle.com to slide/refresh cookies, verifies auth, and returns (is_ok, updated_str, changed_keys, err_code)."""
    cookie_dict = parse_cookie_dict(raw_cookies)
    cookie_header, xsrf = format_cookie_header_and_xsrf(cookie_dict)
    if not cookie_header or not xsrf:
        return False, None, [], "missing_cookie"

    changed = []
    try:
        req = urllib.request.Request(
            "https://www.kaggle.com/",
            headers={
                "Cookie": cookie_header,
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            changed.extend(merge_set_cookies(cookie_dict, resp.headers.get_all("Set-Cookie")))
    except Exception as e:
        print(f"  [{user}] Keep-alive GET / notice: {e}")

    cookie_header, xsrf = format_cookie_header_and_xsrf(cookie_dict)
    st_code, user_data = call_kaggle_internal("users.UsersService/GetCurrentUser", {}, cookie_header, xsrf)
    if st_code != 200 or not user_data.get("userName"):
        print(f"  [{user}] Session cookie expired or not logged in! (GetCurrentUser HTTP {st_code})")
        return False, None, [], f"Expired / Signed Out (HTTP {st_code})"

    return True, "; ".join(f"{k}={v}" for k, v in cookie_dict.items()), changed, None


def sync_cookies_secret_to_github(cookies_map):
    """Encrypts and updates KAGGLE_COOKIES_JSON in GitHub Actions Secrets when GH_SECRETS_PAT is set."""
    pat = os.environ.get("GH_SECRETS_PAT", "").strip()
    if not pat:
        return False
    repo = os.environ.get("GITHUB_REPOSITORY", "shlokkokk/CurioCut").strip()
    try:
        from nacl import encoding, public
    except ImportError:
        print("  [SECRET SYNC] pynacl not installed; skipping KAGGLE_COOKIES_JSON sync.")
        return False

    headers = {
        "Authorization": f"Bearer {pat}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "CurioCut-Janitor/1.0",
        "Content-Type": "application/json",
    }
    try:
        pk_req = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/actions/secrets/public-key",
            headers=headers,
        )
        with urllib.request.urlopen(pk_req, timeout=15) as r:
            pk_data = json.loads(r.read().decode("utf-8"))

        pub_key = public.PublicKey(pk_data["key"].encode("utf-8"), encoding.Base64Encoder())
        encrypted = base64.b64encode(
            public.SealedBox(pub_key).encrypt(json.dumps(cookies_map).encode("utf-8"))
        ).decode("utf-8")

        put_req = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/actions/secrets/KAGGLE_COOKIES_JSON",
            data=json.dumps({"encrypted_value": encrypted, "key_id": pk_data["key_id"]}).encode("utf-8"),
            headers=headers,
            method="PUT",
        )
        with urllib.request.urlopen(put_req, timeout=15) as r:
            print(f"  [SECRET SYNC] Updated KAGGLE_COOKIES_JSON in GitHub Secrets (HTTP {r.status}).")
            return True
    except Exception as e:
        print(f"  [SECRET SYNC] Failed to update KAGGLE_COOKIES_JSON: {e}")
        return False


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
    cookie_dict = parse_cookie_dict(raw_cookies)
    cookie_header, xsrf = format_cookie_header_and_xsrf(cookie_dict)
    if not cookie_header or not xsrf:
        print(f"  [{user}] No valid cookies / XSRF-TOKEN found.")
        return "invalid", [], None

    now_utc = datetime.now(timezone.utc)
    kernel_url = f"https://www.kaggle.com/code/{user}/{KERNEL_SLUG}"

    # List active kernel sessions directly via Kaggle internal API
    sess_code, sess_data = call_kaggle_internal("kernels.KernelsService/ListKernelSessions", {}, cookie_header, xsrf)
    if sess_code != 200:
        print(f"  [{user}] ListKernelSessions failed (HTTP {sess_code}): {sess_data}")
        return "error", [], None

    sessions = sess_data.get("sessions") or []
    matching = [
        s for s in sessions
        if (s.get("type") or "").upper() == "BATCH"
        and "curiocut" in (s.get("title") or "").lower()
    ]
    if not matching:
        print(f"  [{user}] No active BATCH CurioCut session found in ListKernelSessions (total={len(sessions)}).")
        return "none", [], None

    cancelled_runs = []
    latest_status = None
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
            latest_status = live_st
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
        latest_status = new_status
        cancelled_runs.append({
            "user": user,
            "version": version_str,
            "age": age_label,
            "new_status": new_status,
            "url": kernel_url,
        })

    return ("cancelled" if cancelled_runs else "active_under_threshold"), cancelled_runs, latest_status


def format_status_badge(st):
    mapping = {
        "running": "`RUNNING`",
        "queued": "`QUEUED`",
        "complete": "`IDLE · Complete`",
        "cancelacknowledged": "`IDLE · Cancelled`",
        "error": "`IDLE · Last Failed`",
    }
    return mapping.get((st or "").lower(), f"`{(st or 'UNKNOWN').upper()}`")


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

    account_states = {}
    queued_accounts = []
    for acc in pool:
        user = acc["user"]
        try:
            st = get_kernel_status(user, acc["token"])
            print(f"  - {user}: {st.upper()}")
            account_states[user] = st
            if st == "queued":
                queued_accounts.append(acc)
        except Exception as e:
            print(f"  - {user}: status check error ({e})")
            account_states[user] = "error"

    # Keep-alive & sliding cookie refresh for all configured accounts
    expired_accounts = []
    any_cookie_changed = False
    valid_cookie_count = 0
    for acc in pool:
        user = acc["user"]
        raw_c = cookies_map.get(user)
        if not raw_c:
            expired_accounts.append((user, "missing"))
            continue
        is_ok, updated_str, changed_keys, err_code = refresh_kaggle_session_cookies(user, raw_c)
        if not is_ok:
            expired_accounts.append((user, err_code or "expired"))
        else:
            valid_cookie_count += 1
            if updated_str and changed_keys:
                cookies_map[user] = updated_str
                any_cookie_changed = True
                print(f"  [{user}] Refreshed cookies: {', '.join(changed_keys)}")

    synced_secret = False
    if any_cookie_changed:
        synced_secret = sync_cookies_secret_to_github(cookies_map)

    if expired_accounts:
        try:
            from discord_notifier import notify_cookie_alert
            exp_lines = [
                f"• [**`{u}`**](https://www.kaggle.com/code/{u}/{KERNEL_SLUG}) — `{reason}`"
                for u, reason in expired_accounts
            ]
            notify_cookie_alert(
                title=f"Kaggle Cookie Refresh Needed ({len(expired_accounts)}/{len(pool)})",
                details=(
                    f"> **Checked:** `{now_ist}`\n"
                    f"> **Valid Sessions:** `{valid_cookie_count}/{len(pool)}`\n\n"
                    f"### Expired / Missing Cookies\n"
                    + "\n".join(exp_lines)
                    + "\n\n-# Refresh affected accounts in `KAGGLE_COOKIES_JSON` to restore auto-cancel."
                ),
            )
        except Exception as ex:
            print(f"  Notice: Consolidated cookie alert error: {ex}")

    expired_names = {u for u, _ in expired_accounts}
    all_cancelled_runs = []
    for acc in queued_accounts:
        user = acc["user"]
        if user in expired_names:
            continue
        raw_c = cookies_map.get(user)
        if not raw_c:
            continue
        try:
            outcome, runs, post_st = inspect_and_cancel_if_stuck(user, acc["token"], raw_c)
            if runs:
                all_cancelled_runs.extend(runs)
            if post_st:
                account_states[user] = post_st
        except Exception as e:
            print(f"  [{user}] Janitor error: {e}")

    cookie_summary = f"`{valid_cookie_count}/{len(pool)} valid`"
    if synced_secret:
        cookie_summary += " • `synced`"

    pool_lines = [
        f"• [**`{acc['user']}`**](https://www.kaggle.com/code/{acc['user']}/{KERNEL_SLUG})  —  {format_status_badge(account_states.get(acc['user']))}"
        for acc in pool
    ]

    if all_cancelled_runs:
        title_line = f"Queue Janitor — Cancelled {len(all_cancelled_runs)} Stuck Run{'s' if len(all_cancelled_runs) != 1 else ''}"
        color_val = 0x10B981
        shown_runs = all_cancelled_runs[:20]
        cancel_lines = [
            f"• [**`{r['user']}`**]({r['url']})  `{r['version']}`  •  queued `{r['age']}`  →  `{r['new_status'].upper()}`"
            for r in shown_runs
        ]
        if len(all_cancelled_runs) > 20:
            cancel_lines.append(f"• *...and {len(all_cancelled_runs) - 20} more cancelled*")
        body = (
            f"> **Checked:** `{now_ist}`\n"
            f"> **Threshold:** `{MAX_QUEUE_HOURS:g}h`  •  **Cookies:** {cookie_summary}\n\n"
            f"### Cancelled Runs\n"
            + "\n".join(cancel_lines)
            + "\n\n### Pool Overview\n"
            + "\n".join(pool_lines)
        )
    elif expired_accounts:
        title_line = "Queue Janitor — Cookie Refresh Needed"
        color_val = 0xF59E0B
        exp_list = ", ".join(f"`{u}`" for u, _ in expired_accounts)
        body = (
            f"> **Checked:** `{now_ist}`\n"
            f"> **Threshold:** `{MAX_QUEUE_HOURS:g}h`  •  **Cookies:** {cookie_summary}\n"
            f"> **Action:** `0 cancelled` ({exp_list} expired — see `#cookie-alerts`)\n\n"
            f"### Pool Overview\n"
            + "\n".join(pool_lines)
        )
    elif not queued_accounts:
        title_line = "Queue Janitor — All Clear"
        color_val = 0x64748B
        body = (
            f"> **Checked:** `{now_ist}`\n"
            f"> **Threshold:** `{MAX_QUEUE_HOURS:g}h`  •  **Cookies:** {cookie_summary}\n"
            f"> **Result:** `0 queued` — nothing to cancel\n\n"
            f"### Pool Overview\n"
            + "\n".join(pool_lines)
        )
    else:
        title_line = "Queue Janitor — No Stuck Queues"
        color_val = 0x64748B
        body = (
            f"> **Checked:** `{now_ist}`\n"
            f"> **Threshold:** `{MAX_QUEUE_HOURS:g}h`  •  **Cookies:** {cookie_summary}\n"
            f"> **Result:** `0 cancelled` (active queues are `< {MAX_QUEUE_HOURS:g}h`)\n\n"
            f"### Pool Overview\n"
            + "\n".join(pool_lines)
        )

    try:
        from discord_notifier import notify_queue_cancel
        notify_queue_cancel(title=title_line, details=body, color=color_val)
    except Exception as ex:
        print(f"  Notice: Heartbeat dispatch: {ex}")


if __name__ == "__main__":
    main()
