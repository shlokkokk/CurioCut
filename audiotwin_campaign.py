import os
import re
import json
import time
import urllib.request
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent / ".env"
if ENV_FILE.exists():
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

HISTORY_FILE = Path(__file__).resolve().parent / "history.json"

CAMPAIGN_STYLES = [
    "audiotwin-chill",
    "dev-studio",
    "audiotwin-chill",
    "claude-desk",
    "audiotwin-chill",
    "paper-atlas",
]

AUDIOTWIN_ANGLES = [
    ("no_chat_button", "Spotify Wrapped 2026 gave you an Audio Twin across the world and zero way to message them"),
    ("five_clues_math", "How five tiny Spotify Wrapped clues narrow six hundred million listeners down to one person"),
    ("built_matcher", "I got tired of Spotify teasing an Audio Twin with no chat button, so I built a free matcher"),
    ("stop_tiktok_spam", "Stop dropping your Audio Twin clues in random comment sections when a five-clue matcher exists"),
    ("mutual_only_lock", "Why your social handle stays completely locked until both Audio Twins click accept"),
    ("screenshot_ocr", "You can literally upload a screenshot of your Spotify Audio Twin card and auto-fill every clue"),
    ("searching_for_you", "What if your Spotify Audio Twin is typing your exact city and zodiac into the search bar right now"),
    ("age_tolerance", "Why plus or minus one year and twenty-five kilometer radius matter when hunting your Audio Twin"),
    ("late_night_2am", "POV: Someone across the planet has your exact two AM music taste and joined Spotify the same month"),
    ("thousands_in_hour", "Why thousands of Spotify Wrapped users flooded this twin matcher within the first hour"),
    ("joined_month_clue", "The weirdest clue on your Spotify Audio Twin card is actually the exact month and year they joined"),
    ("zodiac_city_combo", "City, age, zodiac, listening time, and join date — the five clues that actually find your twin"),
    ("privacy_first", "No public directory, no random browsing — you only appear if someone searches your exact card"),
    ("loose_vs_strict", "What to do if your Audio Twin card had a birthday or slight city offset — strict vs loose matching"),
    ("real_connection", "Everyone is posting their Spotify Wrapped stats, but nobody talks about the person matched to your ears"),
    ("cross_continent", "Imagine finding out your musical soulmate lives ten thousand miles away and listens at three AM"),
    ("hype_window", "Spotify Wrapped 2026 just dropped — you only have a few days while everyone is actively searching"),
    ("no_spotify_login", "You do not even need to connect your Spotify account — just enter the five clues from your card"),
    ("global_pins", "Watching real Spotify Audio Twins light up pins on a 3D globe and finally connect"),
    ("music_taste_twin", "Out of six hundred million listeners, Spotify paired you with one stranger — here is how to say hi"),
    ("first_message", "You get one short icebreaker message when you spot a ninety-eight percent Audio Twin match"),
]


def is_campaign_active():
    val = os.environ.get("CURIO_CAMPAIGN", "audiotwin").strip().lower()
    return val in ("audiotwin", "unison", "spotify", "1", "true")


def get_campaign_url():
    return os.environ.get("AUDIOTWIN_URL", "https://audiotwin-spotify.vercel.app/").strip()


def _load_history():
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def _save_campaign_history(title, angle_id, style):
    hist = _load_history()
    hist.append({
        "title": title,
        "topic": f"audiotwin:{angle_id}",
        "style": style,
        "campaign": "audiotwin",
    })
    HISTORY_FILE.write_text(json.dumps(hist[-80:], indent=2), encoding="utf-8")


def pick_next_style_and_angle():
    hist = _load_history()
    used_styles = [h.get("style") for h in hist if h.get("style") in CAMPAIGN_STYLES]
    if used_styles:
        last_s = used_styles[-1]
        style = CAMPAIGN_STYLES[(CAMPAIGN_STYLES.index(last_s) + 1) % len(CAMPAIGN_STYLES)]
    else:
        style = CAMPAIGN_STYLES[0]

    used_topics = {str(h.get("topic", "")) for h in hist}
    chosen = None
    for aid, premise in AUDIOTWIN_ANGLES:
        if f"audiotwin:{aid}" not in used_topics:
            chosen = (aid, premise)
            break
    if not chosen:
        idx = len(hist) % len(AUDIOTWIN_ANGLES)
        chosen = AUDIOTWIN_ANGLES[idx]

    return style, chosen[0], chosen[1]


def _call_llm_json(system_prompt, user_prompt):
    gemini_primary = os.environ.get("GEMINI_API_KEY", "").strip()
    gemini_backup = os.environ.get("GEMINI_API_KEY_BACKUP", "").strip()
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()

    models = []
    if gemini_primary:
        models.append(("gemini", gemini_primary, "gemini-flash-latest"))
        models.append(("gemini", gemini_primary, "gemini-2.5-flash"))
    if gemini_backup:
        models.append(("gemini", gemini_backup, "gemini-flash-latest"))
        models.append(("gemini", gemini_backup, "gemini-flash-lite-latest"))

    for kind, key, model in models:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": user_prompt}]}],
                "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                raw = res["candidates"][0]["content"]["parts"][0]["text"].strip()
                raw = re.sub(r"^```json\s*|\s*```$", "", raw, flags=re.MULTILINE).strip()
                data = json.loads(raw)
                if data.get("lines"):
                    return data
        except Exception as e:
            print(f"  [AudioTwin Campaign] {model} notice: {e}")
            time.sleep(1.0)

    if groq_key:
        try:
            url = "https://api.groq.com/openai/v1/chat/completions"
            payload = {
                "model": "llama-3.3-70b-versatile",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.85,
                "response_format": {"type": "json_object"},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                raw = res["choices"][0]["message"]["content"].strip()
                data = json.loads(raw)
                if data.get("lines"):
                    return data
        except Exception as e:
            print(f"  [AudioTwin Campaign] Groq fallback notice: {e}")
    return None


def generate_campaign_script(style=None):
    auto_style, angle_id, premise = pick_next_style_and_angle()
    if not style or style in ("auto", "classic", "town-rule"):
        style = auto_style

    is_dialogue = style in ("claude-desk", "dev-studio")
    is_chill = style == "audiotwin-chill"
    campaign_url = get_campaign_url()

    if is_dialogue:
        sys_prompt = """You write ultra-viral, human-sounding 2-character short-form scripts for Instagram Reels & YouTube Shorts.
Characters:
- 'guide': Sharp, excited builder/insider showing his friend a crazy Spotify Wrapped 2026 discovery.
- 'skeptic': Relatable friend reacting with real curiosity and skepticism (every skeptic question ends with '?').
Context:
Spotify Wrapped 2026 just launched an "Audio Twin" card that pairs you with one stranger worldwide who has your exact music taste — showing only 5 clues (City, Age, Zodiac, Listening Time like Late Night, and Spotify Join Month/Year), with ZERO way to message them.
The solution is AudioTwin: a free site where you enter your card (or upload a screenshot to auto-fill it), search those 5 clues, and send a connect request. Handles stay hidden until BOTH sides accept.
Rules:
- 8 to 10 fast cuts (8 to 14 spoken words per cut). Spell out numbers as words ("two thousand twenty six", "five clues", "six hundred million").
- No "Step 1", no AI cliches.
- Props MUST be chosen strictly from: ["twin_card", "twin_globe", "match_meter", "twin_lock", "comment_ui"].
- Final cut MUST be 'guide' saying: "Comment TWIN below and I will DM you the link right now." with prop "comment_ui".
Output strictly valid JSON:
{
  "title": "Short Punchy Title (under 7 words)",
  "lines": [
    {"speaker": "guide", "text": "...", "header": "2-4 WORD ALL CAPS", "prop": "twin_card"}
  ]
}"""
    elif is_chill:
        sys_prompt = """You write warm, chill, relatable, Pinterest-coded single-narrator short-form scripts for Instagram Reels & YouTube Shorts.
Tone: Calm, genuine, late-night coffee vibes — like a real person talking to a close friend about something surprisingly wholesome and mind-blowing.
Context:
Spotify Wrapped 2026 just launched an "Audio Twin" card pairing you with one stranger across the world who has your exact music taste — showing only City, Age, Zodiac, Listening Time, and Join Month/Year, with NO message button. AudioTwin lets you enter those 5 clues (or screenshot your card), find them, and unlock IG/Discord handles only if both people accept.
Rules:
- 8 to 10 smooth cuts (8 to 14 spoken words per cut). Spell out all numbers as words.
- Cut 3 MUST be the "around the world" moment mentioning your twin across the world with `"prop": "twin_globe"` so the 3D camera flies around the globe to their cozy room!
- Props MUST be chosen strictly from: ["twin_card", "twin_globe", "match_meter", "twin_lock", "comment_ui"].
- Final cut MUST end with: "Comment TWIN and I will send you the link right now." and `"prop": "comment_ui"`.
Output strictly valid JSON:
{
  "title": "Short Catchy Title (under 7 words)",
  "voice": "am_michael",
  "speed": 1.03,
  "lead": 0.3,
  "outro": 1.0,
  "gap": 0.18,
  "music": "ambient",
  "lines": [
    {"text": "Warm relatable hook...", "header": "AUDIO TWIN 2026", "prop": "twin_card"}
  ]
}"""
    else:
        sys_prompt = """You write ultra-viral, human-sounding single-narrator short-form scripts for Instagram Reels & YouTube Shorts.
Tone: Witty, fast-paced 24-year-old friend dropping a wild relatable realization over late-night coffee.
Context:
Spotify Wrapped 2026 just launched an "Audio Twin" card pairing you with one stranger worldwide — showing only City, Age, Zodiac, Listening Time, and Join Month/Year, with NO message button. AudioTwin lets you enter those 5 clues (or screenshot your card), find them, and unlock handles only if both people accept.
Rules:
- 8 to 11 fast camera cuts (8 to 15 spoken words per cut). Spell out all numbers as words.
- No cheesy AI intros ("Did you know", "In this video"). Start cut 1 with an instant relatable hook!
- Final cut MUST end with: "Comment TWIN and I will send you the link right now."
Output strictly valid JSON:
{
  "title": "Short Punchy Title (under 7 words)",
  "voice": "am_michael",
  "speed": 1.06,
  "lead": 0.3,
  "outro": 1.0,
  "gap": 0.16,
  "music": "tension",
  "lines": [
    {"text": "Hook line..."}
  ]
}"""

    user_prompt = (
        f"Visual Style: {style}\n"
        f"Unique Angle to focus on: {premise}\n"
        f"CTA Keyword: TWIN\n"
        f"Write a fresh, completely unique script around this exact angle."
    )

    print(f"[AudioTwin Campaign] Style: '{style}' | Angle: '{angle_id}'")
    data = _call_llm_json(sys_prompt, user_prompt)

    if not data:
        # Offline fallback matched to style
        if is_dialogue:
            data = {
                "title": "Find Your Spotify Audio Twin",
                "lines": [
                    {"speaker": "guide", "text": "Spotify Wrapped just gave everyone an Audio Twin with zero message button.", "header": "NO CHAT BUTTON", "prop": "twin_card"},
                    {"speaker": "skeptic", "text": "Wait, how are you supposed to find one random person out of millions?", "header": "SIX HUNDRED MILLION", "prop": "twin_globe"},
                    {"speaker": "guide", "text": "Your twin card actually leaks five clues like city, age, zodiac, and join date.", "header": "FIVE EXACT CLUES", "prop": "match_meter"},
                    {"speaker": "skeptic", "text": "Hold on, is there actually a site that matches those five clues?", "header": "THE TWIN MATCHER", "prop": "twin_card"},
                    {"speaker": "guide", "text": "Yes, screenshot your card, run the search, and handles stay locked until both accept.", "header": "MUTUAL UNLOCK", "prop": "twin_lock"},
                    {"speaker": "guide", "text": "Comment TWIN below and I will DM you the link right now.", "header": "COMMENT 'TWIN'", "prop": "comment_ui"},
                ],
            }
        else:
            data = {
                "title": "How To Find Your Audio Twin",
                "voice": "am_michael",
                "speed": 1.06,
                "lead": 0.3,
                "outro": 1.0,
                "gap": 0.16,
                "music": "tension",
                "lines": [
                    {"text": "Spotify Wrapped twenty twenty six gave you an Audio Twin across the world.", "header": "AUDIO TWIN 2026", "prop": "twin_card"},
                    {"text": "Same late night music taste, same vibe, and zero button to message them.", "header": "NO CHAT BUTTON", "prop": "twin_card"},
                    {"text": "Somewhere across the planet, your twin is literally vibing to the exact same songs.", "header": "ACROSS THE WORLD", "prop": "twin_globe"},
                    {"text": "Their card quietly gives away five clues like city, age, zodiac, and join date.", "header": "FIVE EXACT CLUES", "prop": "match_meter"},
                    {"text": "AudioTwin lets you upload your card screenshot and match those exact clues.", "header": "98% MATCH", "prop": "match_meter"},
                    {"text": "And your social handle stays completely locked until both of you accept.", "header": "MUTUAL UNLOCK", "prop": "twin_lock"},
                    {"text": "Comment TWIN and I will send you the link right now.", "header": "COMMENT 'TWIN'", "prop": "comment_ui"},
                ],
            }

    data["style"] = style
    data["cta_keyword"] = "TWIN"
    data["tool_name"] = "AudioTwin"
    data["resource_url"] = campaign_url
    data["campaign"] = "audiotwin"
    data["category"] = "audiotwin_campaign"

    if is_dialogue and data.get("lines"):
        data["lines"][-1]["prop"] = "comment_ui"
        data["lines"][-1]["header"] = "COMMENT 'TWIN'"

    _save_campaign_history(data.get("title", "AudioTwin"), angle_id, style)
    return data, style
