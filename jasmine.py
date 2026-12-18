import json
import os
import sqlite3
import time
import urllib.parse
import urllib.request

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# 24/7 Cloud deploy အတွက် BOT_TOKEN ကို env var / secret ထဲမှာသာ ထည့်ပါ
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "6532224454"))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.getenv("DATA_DIR", BASE_DIR).strip() or BASE_DIR
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "relay_v3.db")
LOCK_PATH = os.path.join(DATA_DIR, "jasmine_bot.lock")

COOLDOWN_SECONDS = 20
MAX_MSGS_PER_MINUTE = 8

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN မရှိပါ။")

API_BASE = f"https://api.telegram.org/bot{BOT_TOKEN}"

BILINGUAL_LABELS = {
    "sources": {
        "social": ("Social", "ဆိုရှယ်မီဒီယာ"),
        "inv": ("Referral / Inviter", "ဖိတ်ခေါ်သူ"),
        "tt": ("TikTok", "တစ်တော့ (TikTok)"),
        "tg": ("Telegram", "တယ်လီဂရမ် (Telegram)"),
        "fb": ("Facebook", "ဖေ့စ်ဘွတ်ခ် (Facebook)"),
        "ig": ("Instagram", "အင်စတာဂရမ် (Instagram)"),
        "x": ("X (Twitter)", "အိတ်စ် (X / Twitter)"),
    },
    "relations": {
        "ext": ("Extended", "ဝေးကွာသော အသိအကျွမ်း"),
        "acq": ("Acquaintance", "အသိမိတ်ဆွေ"),
        "fam": ("Family", "မိသားစု"),
        "frd": ("Friend", "သူငယ်ချင်း"),
        "help_frd": ("Friend — Need Help", "သူငယ်ချင်း ကူညီတောင်းချင်လို့"),
        "ref": ("Referral", "ညွှန်းဆိုသူ"),
        "work": ("Work", "လုပ်ဖော်ကိုင်ဖက် / အလုပ်"),
        "anon": ("Anonymous", "အမည်မဖော်လိုသူ"),
    },
    "topics": {
        "CHAT": ("Chat", "စကားပြော"),
        "ASK": ("Ask", "မေးမြန်းရန်"),
        "IDEA": ("Idea", "အကြံဉာဏ်"),
        "TECH": ("Tech", "နည်းပညာ"),
        "CONFESS": ("Confess", "ရင်ဖွင့်စာ"),
    },
}

SOURCES = {k: v[0] for k, v in BILINGUAL_LABELS["sources"].items()}
SOCIAL_SOURCES = ["tt", "tg", "fb", "ig", "x"]
RELATIONS = {k: v[1] if k == "help_frd" else v[0] for k, v in BILINGUAL_LABELS["relations"].items()}
TOPICS = list(BILINGUAL_LABELS["topics"].keys())

BLOCKED_KEYWORDS = ["free nitro", "t.me/joinchat", "claim reward"]
URGENT_WORDS = ["help", "urgent", "emergency", "ကူညီ", "အရေးကြီး", "လိုအပ်"]

QUICK_TEMPLATES = {
    "thanks": "Message ပို့ပေးတဲ့အတွက် ကျေးဇူးတင်ပါတယ်။",
    "later": "အခုခဏ မအားသေးလို့ နည်းနည်းကြာမှ ပြန်ဆက်သွယ်ပေးပါမယ်။",
    "help": "ဘယ်အပိုင်းကို ကူညီပေးရမလဲ အသေးစိတ် ထပ်ပြောပေးပါ။",
}

TEXTS = {
    "en": {
        "welcome": "Welcome to Jasmine Private Chat Bot.",
        "where_from": "Where are you coming from?",
        "choose_social": "Choose a social platform:",
        "enter_referrer": "Enter the inviter's name, @username, ID, or invite code:",
        "select_relation": "Select your relation:",
        "select_topic": "Select a topic:",
        "anon_on": "Anonymous mode: ON",
        "anon_off": "Anonymous mode: OFF",
        "rate_limit": "Slow down a bit. Please wait before sending another message.",
        "sent": "Sent.",
        "media_sent": "Media sent.",
        "blocked_kw": "Blocked keyword detected.",
        "duplicate_msg": "Duplicate message skipped.",
        "incomplete_onboarding": "Please finish Source, Relation, and Topic first via /start.",
        "lang_updated": "Language updated to English.",
    },
    "my": {
        "welcome": "Jasmine Private Chat Bot မှ ကြိုဆိုပါတယ်။",
        "where_from": "ဘယ်ကနေ လာတာလဲ?",
        "choose_social": "Social platform တစ်ခုကို ရွေးချယ်ပါ —",
        "enter_referrer": "ဖိတ်ခေါ်သူရဲ့ နာမည်၊ @username၊ ID သို့မဟုတ် invite code ကို ရိုက်ထည့်ပေးပါ —",
        "select_relation": "သင့်ဆက်ဆံရေး (Relation) ကို ရွေးချယ်ပါ —",
        "select_topic": "Topic ရွေးချယ်ပါ —",
        "anon_on": "Anonymous mode: ဖွင့်ထားသည်",
        "anon_off": "Anonymous mode: ပိတ်ထားသည်",
        "rate_limit": "ခဏစောင့်ပြီးမှ message ထပ်ပို့ပါ။",
        "sent": "ပို့ပြီးပါပြီ။",
        "media_sent": "Media ပို့ပြီးပါပြီ။",
        "blocked_kw": "တားမြစ်ထားသော စကားလုံး ပါဝင်နေပါသည်။",
        "duplicate_msg": "တူညီသော message ကို ကျော်လိုက်ပါသည်။",
        "incomplete_onboarding": "Message မပို့ခင် /start မှ Source, Relation နဲ့ Topic အရင်ရွေးပါ။",
        "lang_updated": "ဘာသာစကားကို မြန်မာဘာသာသို့ ပြောင်းလဲပြီးပါပြီ။",
    },
}

USER_MSG_TIMESTAMPS = {}
LAST_USER_TEXT = {}
FAILED_RELAYS = {}
TEMP_MUTED_UNTIL = {}
LAST_USER_FOR_ADMIN = {}
BOT_STATE = {"away": False, "away_msg": "Currently away. Your message is saved."}
ADMIN_IDS = {int(ADMIN_ID)}
WHITELIST_USERS = {int(ADMIN_ID)}
START_TS = time.time()


# ---------------- Network & Telegram API ----------------
def tg_call(method, payload):
    url = f"{API_BASE}/{method}"
    data = urllib.parse.urlencode(
        {
            k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
            for k, v in payload.items()
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=35) as resp:
        return json.loads(resp.read().decode("utf-8"))


def safe_tg_call(method, payload, retries=3):
    for attempt in range(retries):
        try:
            return tg_call(method, payload)
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))


def send_message(chat_id, text, reply_markup=None):
    payload = {"chat_id": chat_id, "text": text}
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    return safe_tg_call("sendMessage", payload)


def edit_message_text(chat_id, message_id, text, reply_markup=None):
    payload = {"chat_id": chat_id, "message_id": message_id, "text": text}
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    return safe_tg_call("editMessageText", payload)


def answer_callback(cb_id, text=None):
    payload = {"callback_query_id": cb_id}
    if text:
        payload["text"] = text
    try:
        return safe_tg_call("answerCallbackQuery", payload)
    except Exception:
        return None


def send_chat_action(chat_id, action="typing"):
    try:
        return tg_call("sendChatAction", {"chat_id": chat_id, "action": action})
    except Exception:
        return None


def poll_updates_once(offset, timeout=45):
    params = urllib.parse.urlencode(
        {
            "offset": offset,
            "timeout": timeout,
            "allowed_updates": json.dumps(["message", "edited_message", "callback_query"]),
        }
    )
    url = f"{API_BASE}/getUpdates?{params}"
    with urllib.request.urlopen(url, timeout=timeout + 15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def delete_webhook_if_set():
    try:
        return safe_tg_call("deleteWebhook", {"drop_pending_updates": False})
    except Exception:
        return None


def sync_bot_commands():
    commands = [
        {"command": "start", "description": "Start / choose source & relation"},
        {"command": "lang", "description": "Choose language (EN / MY / BOTH)"},
        {"command": "reset", "description": "Reset onboarding flow"},
        {"command": "settings", "description": "Open settings menu"},
        {"command": "stats", "description": "View source & topic statistics"},
        {"command": "away", "description": "Enable away mode"},
        {"command": "back", "description": "Disable away mode & flush queue"},
        {"command": "backup", "description": "Backup SQLite database"},
        {"command": "health", "description": "Check DB health report"},
    ]
    return safe_tg_call("setMyCommands", {"commands": commands})


def sync_bot_commands_my():
    commands_my = [
        {"command": "start", "description": "စတင်ရန် / အရင်းအမြစ်နှင့် ဆက်ဆံရေးရွေးရန်"},
        {"command": "lang", "description": "ဘာသာစကား ပြောင်းရန်"},
        {"command": "reset", "description": "အစမှ ပြန်စရန်"},
        {"command": "settings", "description": "ဆက်တင်များ ဖွင့်ရန်"},
        {"command": "stats", "description": "စာရင်းအင်းများ ကြည့်ရန်"},
        {"command": "away", "description": "ခေတ္တမရှိကြောင်း ဖွင့်ရန်"},
        {"command": "back", "description": "ပြန်ရောက်ကြောင်း ဖွင့်ပြီး စာများပို့ရန်"},
        {"command": "backup", "description": "Database backup လုပ်ရန်"},
        {"command": "health", "description": "Database အခြေအနေ စစ်ရန်"},
    ]
    return safe_tg_call("setMyCommands", {"commands": commands_my, "language_code": "my"})


def is_bot_token_valid():
    try:
        res = tg_call("getMe", {})
        return bool(res.get("ok")), res.get("result", {})
    except Exception as e:
        return False, {"error": str(e)}


def format_uptime(start_ts):
    elapsed = max(0, int(time.time() - start_ts))
    hours, rem = divmod(elapsed, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours}h {minutes}m {seconds}s"


def acquire_single_instance_lock():
    if os.path.exists(LOCK_PATH):
        try:
            with open(LOCK_PATH, "r", encoding="utf-8") as f:
                old_pid = int(f.read().strip() or "0")
            if old_pid > 0:
                os.kill(old_pid, 0)
                return False
        except ProcessLookupError:
            try:
                os.remove(LOCK_PATH)
            except OSError:
                pass
        except PermissionError:
            return False
        except Exception:
            try:
                os.remove(LOCK_PATH)
            except OSError:
                pass

    try:
        fd = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode("utf-8"))
        os.close(fd)
        return True
    except FileExistsError:
        return False


def release_single_instance_lock():
    try:
        if os.path.exists(LOCK_PATH):
            os.remove(LOCK_PATH)
    except OSError:
        pass


def alert_on_consecutive_poll_errors(err_count, threshold=10):
    if err_count == threshold:
        notify_all_operators(f"⚠️ Poll errors reached {threshold} consecutive failures.")


# ---------------- Database Init & Migrations ----------------
def get_conn():
    return sqlite3.connect(DB_PATH)


def init_audit_tables():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS relay_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            direction TEXT NOT NULL,
            topic TEXT NOT NULL DEFAULT 'CHAT',
            source TEXT NOT NULL DEFAULT '',
            referrer TEXT NOT NULL DEFAULT '',
            preview TEXT NOT NULL DEFAULT '',
            created_at INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def init_reply_map_table():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS admin_reply_map (
            admin_msg_id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def init_invite_table():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS invite_codes (
            code TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            uses INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1
        )
        """
    )
    conn.commit()
    conn.close()


def init_pending_table():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pending_msgs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def init_msg_links_table():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS user_admin_links (
            user_id INTEGER NOT NULL,
            user_msg_id INTEGER NOT NULL,
            admin_msg_id INTEGER NOT NULL,
            created_at INTEGER NOT NULL,
            PRIMARY KEY (user_id, user_msg_id)
        )
        """
    )
    conn.commit()
    conn.close()


def init_user_tags_table():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS user_tags (
            user_id INTEGER NOT NULL,
            tag TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            PRIMARY KEY (user_id, tag)
        )
        """
    )
    conn.commit()
    conn.close()


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT '',
            referrer TEXT NOT NULL DEFAULT '',
            relation TEXT NOT NULL DEFAULT '',
            intent TEXT NOT NULL DEFAULT '',
            nickname TEXT NOT NULL DEFAULT '',
            topic TEXT NOT NULL DEFAULT 'CHAT',
            note TEXT NOT NULL DEFAULT '',
            lang TEXT NOT NULL DEFAULT 'both',
            anon_mode INTEGER NOT NULL DEFAULT 0,
            blocked INTEGER NOT NULL DEFAULT 0,
            msg_count INTEGER NOT NULL DEFAULT 0,
            state TEXT NOT NULL DEFAULT ''
        )
        """
    )
    for col_sql in [
        "ALTER TABLE users ADD COLUMN username TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE users ADD COLUMN source TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE users ADD COLUMN referrer TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE users ADD COLUMN relation TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE users ADD COLUMN intent TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE users ADD COLUMN nickname TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE users ADD COLUMN topic TEXT NOT NULL DEFAULT 'CHAT'",
        "ALTER TABLE users ADD COLUMN note TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE users ADD COLUMN lang TEXT NOT NULL DEFAULT 'both'",
        "ALTER TABLE users ADD COLUMN anon_mode INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE users ADD COLUMN blocked INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE users ADD COLUMN msg_count INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE users ADD COLUMN state TEXT NOT NULL DEFAULT ''",
    ]:
        try:
            cur.execute(col_sql)
        except sqlite3.OperationalError:
            pass
    conn.commit()
    conn.close()
    init_audit_tables()
    init_reply_map_table()
    init_invite_table()
    init_pending_table()
    init_msg_links_table()
    init_user_tags_table()


# ---------------- Bilingual & Profile Helpers ----------------
def get_bilingual_label(category, key, lang="both"):
    pair = BILINGUAL_LABELS.get(category, {}).get(key)
    if not pair:
        return key
    en_text, my_text = pair
    if lang == "my":
        return my_text
    if lang == "both":
        return en_text if en_text == my_text else f"{en_text} / {my_text}"
    return en_text


def ensure_user_row(user_id, username=""):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
        (user_id, (username or "").lstrip("@")),
    )
    if username:
        cur.execute("UPDATE users SET username = ? WHERE user_id = ?", (username.lstrip("@"), user_id))
    conn.commit()
    conn.close()


def get_user_profile(user_id):
    ensure_user_row(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT user_id, COALESCE(username, ''), COALESCE(source, ''), COALESCE(referrer, ''),
               COALESCE(relation, ''), COALESCE(intent, ''), COALESCE(nickname, ''),
               COALESCE(topic, 'CHAT'), COALESCE(note, ''), COALESCE(lang, 'both'),
               COALESCE(anon_mode, 0), COALESCE(blocked, 0), COALESCE(msg_count, 0),
               COALESCE(state, '')
        FROM users WHERE user_id = ?
        """,
        (user_id,),
    )
    row = cur.fetchone()
    conn.close()
    keys = [
        "user_id", "username", "source", "referrer", "relation", "intent", "nickname",
        "topic", "note", "lang", "anon_mode", "blocked", "msg_count", "state",
    ]
    return dict(zip(keys, row)) if row else None


def format_user_tag(user_id, profile=None):
    p = profile or get_user_profile(user_id) or {}
    uname = (p.get("username") or "").strip().lstrip("@")
    nick = (p.get("nickname") or "").strip()
    base = f"UID:{user_id}" + (f" (@{uname})" if uname else " (no_username)")
    return f"{base} [{nick}]" if nick else base


def t_lang(lang, key):
    if lang == "my":
        return TEXTS["my"].get(key) or TEXTS["en"].get(key, key)
    if lang == "both":
        en_v = TEXTS["en"].get(key, key)
        my_v = TEXTS["my"].get(key, en_v)
        return en_v if en_v == my_v else f"{en_v}\n{my_v}"
    return TEXTS["en"].get(key, key)


def t(user_id, key):
    profile = get_user_profile(user_id) or {}
    return t_lang(profile.get("lang", "both"), key)


def next_language_cycle(current_lang):
    order = ["en", "my", "both"]
    return order[(order.index(current_lang) + 1) % len(order)] if current_lang in order else "both"


def set_user_source(user_id, src_key):
    ensure_user_row(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET source = ? WHERE user_id = ?", (src_key, user_id))
    conn.commit()
    conn.close()


def set_user_state(user_id, state):
    ensure_user_row(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET state = ? WHERE user_id = ?", (state, user_id))
    conn.commit()
    conn.close()


def clear_user_state_on_command(user_id):
    set_user_state(user_id, "")


def set_user_relation(user_id, rel_label):
    ensure_user_row(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET relation = ? WHERE user_id = ?", (rel_label, user_id))
    conn.commit()
    conn.close()


def set_user_intent(user_id, intent_text):
    ensure_user_row(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET intent = ? WHERE user_id = ?", (intent_text, user_id))
    conn.commit()
    conn.close()


def get_user_intent(user_id):
    return (get_user_profile(user_id) or {}).get("intent", "")


def set_user_nickname(user_id, nickname):
    ensure_user_row(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET nickname = ? WHERE user_id = ?", (nickname.strip(), user_id))
    conn.commit()
    conn.close()


def set_user_topic(user_id, topic):
    ensure_user_row(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET topic = ? WHERE user_id = ?", (topic, user_id))
    conn.commit()
    conn.close()


def set_user_note(user_id, note):
    ensure_user_row(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET note = ? WHERE user_id = ?", (note.strip(), user_id))
    conn.commit()
    conn.close()


def set_user_lang(user_id, lang):
    ensure_user_row(user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET lang = ? WHERE user_id = ?", (lang, user_id))
    conn.commit()
    conn.close()


def toggle_anon_mode(user_id):
    profile = get_user_profile(user_id)
    new_val = 0 if profile.get("anon_mode") else 1
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET anon_mode = ? WHERE user_id = ?", (new_val, user_id))
    conn.commit()
    conn.close()
    return new_val


def is_onboarding_complete(user_id):
    p = get_user_profile(user_id) or {}
    return bool(p.get("source") and p.get("relation") and p.get("topic"))


def get_onboarding_status(user_id):
    p = get_user_profile(user_id) or {}
    return {
        "source": p.get("source") or "-",
        "referrer": p.get("referrer") or "-",
        "relation": p.get("relation") or "-",
        "intent": p.get("intent") or "-",
        "topic": p.get("topic") or "CHAT",
        "state": p.get("state") or "IDLE",
    }


def format_relay_receipt(user_id):
    st = get_onboarding_status(user_id)
    src_label = SOURCES.get(st["source"], st["source"])
    return f"✅ Sent.\nSource: {src_label} | Relation: {st['relation']} | Topic: {st['topic']}"


# ---------------- Keyboards ----------------
def language_keyboard():
    return {
        "inline_keyboard": [
            [
                {"text": "🇲🇲 မြန်မာ (Myanmar)", "callback_data": "set_lang:my"},
                {"text": "🇺🇸 English", "callback_data": "set_lang:en"},
            ],
            [
                {"text": "🌐 English + မြန်မာ", "callback_data": "set_lang:both"},
            ],
        ]
    }


def source_keyboard(lang="both"):
    social_txt = "🌐 Social / ဆိုရှယ်" if lang == "both" else ("🌐 ဆိုရှယ်" if lang == "my" else "🌐 Social")
    inv_txt = "📨 Referral / ဖိတ်ခေါ်သူ" if lang == "both" else ("📨 ဖိတ်ခေါ်သူ" if lang == "my" else "📨 Referral")
    return {
        "inline_keyboard": [
            [
                {"text": social_txt, "callback_data": "src_menu:social"},
                {"text": inv_txt, "callback_data": "src:inv"},
            ]
        ]
    }


def social_source_keyboard(lang="both"):
    back_txt = "⬅️ Back / နောက်သို့" if lang == "both" else ("⬅️ နောက်သို့" if lang == "my" else "⬅️ Back")
    return {
        "inline_keyboard": [
            [
                {"text": f"🎵 {get_bilingual_label('sources', 'tt', lang)}", "callback_data": "src:tt"},
                {"text": f"✈️ {get_bilingual_label('sources', 'tg', lang)}", "callback_data": "src:tg"},
            ],
            [
                {"text": f"📘 {get_bilingual_label('sources', 'fb', lang)}", "callback_data": "src:fb"},
                {"text": f"📷 {get_bilingual_label('sources', 'ig', lang)}", "callback_data": "src:ig"},
            ],
            [
                {"text": f"✖ {get_bilingual_label('sources', 'x', lang)}", "callback_data": "src:x"},
                {"text": back_txt, "callback_data": "src_back"},
            ],
        ]
    }


def relation_keyboard(lang="both"):
    help_txt = (
        "သူငယ်ချင်း ကူညီတောင်းချင်လို့"
        if lang in ("my", "both")
        else get_bilingual_label("relations", "help_frd", lang)
    )
    return {
        "inline_keyboard": [
            [
                {"text": get_bilingual_label("relations", "ext", lang), "callback_data": "rel:ext"},
                {"text": get_bilingual_label("relations", "acq", lang), "callback_data": "rel:acq"},
            ],
            [
                {"text": get_bilingual_label("relations", "fam", lang), "callback_data": "rel:fam"},
                {"text": get_bilingual_label("relations", "frd", lang), "callback_data": "rel:frd"},
            ],
            [
                {"text": help_txt, "callback_data": "rel:help_frd"},
            ],
            [
                {"text": get_bilingual_label("relations", "ref", lang), "callback_data": "rel:ref"},
                {"text": get_bilingual_label("relations", "work", lang), "callback_data": "rel:work"},
            ],
            [
                {"text": get_bilingual_label("relations", "anon", lang), "callback_data": "rel:anon"},
            ],
        ]
    }


def topic_keyboard(lang="both"):
    return {
        "inline_keyboard": [
            [
                {"text": f"💬 {get_bilingual_label('topics', 'CHAT', lang)}", "callback_data": "topic:CHAT"},
                {"text": f"❓ {get_bilingual_label('topics', 'ASK', lang)}", "callback_data": "topic:ASK"},
                {"text": f"💡 {get_bilingual_label('topics', 'IDEA', lang)}", "callback_data": "topic:IDEA"},
            ],
            [
                {"text": f"🛠 {get_bilingual_label('topics', 'TECH', lang)}", "callback_data": "topic:TECH"},
                {"text": f"🔒 {get_bilingual_label('topics', 'CONFESS', lang)}", "callback_data": "topic:CONFESS"},
            ],
        ]
    }


def settings_keyboard(profile):
    lang = profile.get("lang", "both")
    anon_label = "🕵️ Anon: ON" if profile.get("anon_mode") else "👤 Anon: OFF"
    lang_map = {"en": "EN", "my": "MY", "both": "EN+MY"}
    return {
        "inline_keyboard": [
            [
                {"text": anon_label, "callback_data": "toggle_anon"},
                {"text": f"🌐 Lang: {lang_map.get(lang, 'EN+MY')}", "callback_data": "toggle_lang"},
            ],
            [
                {"text": "🏷 Source", "callback_data": "src_back"},
                {"text": "📌 Topic", "callback_data": "open_topics"},
            ],
        ]
    }


# ---------------- Guards, Logs & Mapping ----------------
def sanitize_text(text, max_len=3500):
    if not text:
        return ""
    return text.replace("\x00", "").strip()[:max_len]


def validate_callback_data(data):
    return isinstance(data, str) and 0 < len(data) <= 64


def is_whitelisted(user_id):
    return int(user_id) in WHITELIST_USERS


def whitelist_user(user_id):
    WHITELIST_USERS.add(int(user_id))


def mute_user_seconds(user_id, seconds):
    TEMP_MUTED_UNTIL[int(user_id)] = time.time() + max(1, int(seconds))


def is_temp_muted(user_id):
    until = TEMP_MUTED_UNTIL.get(int(user_id), 0)
    if time.time() < until:
        return int(until - time.time())
    TEMP_MUTED_UNTIL.pop(int(user_id), None)
    return 0


def get_cooldown_remaining(user_id):
    now = time.time()
    history = [ts for ts in USER_MSG_TIMESTAMPS.get(user_id, []) if now - ts < 60]
    if not history:
        return 0
    rem = COOLDOWN_SECONDS - (now - history[-1])
    return max(0, int(rem) + (1 if rem % 1 > 0 else 0))


def reset_rate_limit(user_id):
    USER_MSG_TIMESTAMPS.pop(int(user_id), None)


def get_rate_limit_state(user_id):
    now = time.time()
    history = [ts for ts in USER_MSG_TIMESTAMPS.get(user_id, []) if now - ts < 60]
    return {"msgs_last_min": len(history), "cooldown_rem": get_cooldown_remaining(user_id)}


def is_rate_limited(user_id):
    if is_whitelisted(user_id):
        return False
    now = time.time()
    history = [ts for ts in USER_MSG_TIMESTAMPS.get(user_id, []) if now - ts < 60]
    if history and (now - history[-1]) < COOLDOWN_SECONDS:
        USER_MSG_TIMESTAMPS[user_id] = history
        return True
    if len(history) >= MAX_MSGS_PER_MINUTE:
        USER_MSG_TIMESTAMPS[user_id] = history
        return True
    history.append(now)
    USER_MSG_TIMESTAMPS[user_id] = history
    return False


def contains_blocked_keyword(text):
    lower = (text or "").lower()
    return any(kw in lower for kw in BLOCKED_KEYWORDS)


def is_duplicate_message(user_id, text, window_seconds=30):
    norm = " ".join((text or "").lower().split())
    if not norm:
        return False
    now = time.time()
    prev = LAST_USER_TEXT.get(user_id)
    LAST_USER_TEXT[user_id] = (norm, now)
    return bool(prev and prev[0] == norm and (now - prev[1]) <= window_seconds)


def check_message_guard(user_id, text):
    clean = sanitize_text(text)
    if not clean:
        return False, "empty"
    if contains_blocked_keyword(clean):
        return False, "keyword"
    if is_duplicate_message(user_id, clean):
        return False, "duplicate"
    return True, "ok"


def detect_message_priority(text, intent=""):
    lower = (text or "").lower()
    if "ကူညီတောင်းချင်လို့" in (intent or "") or any(w in lower for w in URGENT_WORDS):
        return "HIGH"
    return "NORMAL"


def format_priority_badge(priority):
    return "🚨 HIGH" if priority == "HIGH" else "🔹 NORMAL"


def log_relay_event(user_id, direction, topic="CHAT", source="", referrer="", preview=""):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO relay_logs (user_id, direction, topic, source, referrer, preview, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, direction, topic, source, referrer, preview[:200], int(time.time())),
    )
    conn.commit()
    conn.close()


def save_admin_reply_mapping(admin_msg_id, user_id):
    if not admin_msg_id:
        return
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT OR REPLACE INTO admin_reply_map (admin_msg_id, user_id, created_at) VALUES (?, ?, ?)",
        (int(admin_msg_id), int(user_id), int(time.time())),
    )
    conn.commit()
    conn.close()


def resolve_user_from_admin_reply(reply_to_msg_id):
    if not reply_to_msg_id:
        return None
    conn = get_conn()
    cur = conn.cursor()
    row = cur.execute(
        "SELECT user_id FROM admin_reply_map WHERE admin_msg_id = ?",
        (int(reply_to_msg_id),),
    ).fetchone()
    conn.close()
    return row[0] if row else None


def link_user_and_admin_msg(user_id, user_msg_id, admin_msg_id):
    if not (user_id and user_msg_id and admin_msg_id):
        return
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT OR REPLACE INTO user_admin_links (user_id, user_msg_id, admin_msg_id, created_at) VALUES (?, ?, ?, ?)",
        (int(user_id), int(user_msg_id), int(admin_msg_id), int(time.time())),
    )
    conn.commit()
    conn.close()


def find_admin_msg_id(user_id, user_msg_id):
    conn = get_conn()
    cur = conn.cursor()
    row = cur.execute(
        "SELECT admin_msg_id FROM user_admin_links WHERE user_id = ? AND user_msg_id = ?",
        (int(user_id), int(user_msg_id)),
    ).fetchone()
    conn.close()
    return row[0] if row else None


def edit_admin_relay_header(admin_msg_id, status_tag, original_text=""):
    try:
        edit_message_text(ADMIN_ID, admin_msg_id, f"[{status_tag}]\n{original_text}".strip())
    except Exception:
        pass


def add_user_tag(user_id, tag):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO user_tags (user_id, tag, created_at) VALUES (?, ?, ?)",
        (int(user_id), tag.strip().lower(), int(time.time())),
    )
    conn.commit()
    conn.close()


def get_user_tags(user_id):
    conn = get_conn()
    cur = conn.cursor()
    rows = cur.execute("SELECT tag FROM user_tags WHERE user_id = ?", (int(user_id),)).fetchall()
    conn.close()
    return [r[0] for r in rows]


# ---------------- Invite Codes, Away Mode & Queue ----------------
def create_invite_code(code, label):
    clean = code.strip()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO invite_codes (code, label, uses, active)
        VALUES (?, ?, COALESCE((SELECT uses FROM invite_codes WHERE code = ?), 0), 1)
        """,
        (clean, label.strip(), clean),
    )
    conn.commit()
    conn.close()


def consume_invite_code(user_id, code):
    clean = code.strip()
    conn = get_conn()
    cur = conn.cursor()
    row = cur.execute("SELECT label, active FROM invite_codes WHERE code = ?", (clean,)).fetchone()
    if not row or not row[1]:
        conn.close()
        return None
    label = row[0]
    cur.execute("UPDATE invite_codes SET uses = uses + 1 WHERE code = ?", (clean,))
    cur.execute(
        "UPDATE users SET source = 'inv', referrer = ?, state = '' WHERE user_id = ?",
        (f"{clean} ({label})", user_id),
    )
    conn.commit()
    conn.close()
    return label


def set_away_mode(enabled, away_msg=None):
    BOT_STATE["away"] = bool(enabled)
    if away_msg:
        BOT_STATE["away_msg"] = away_msg.strip()


def queue_pending_message(user_id, text):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO pending_msgs (user_id, text, created_at) VALUES (?, ?, ?)",
        (user_id, text, int(time.time())),
    )
    conn.commit()
    conn.close()


def flush_pending_messages(limit=20):
    conn = get_conn()
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT id, user_id, text FROM pending_msgs ORDER BY id ASC LIMIT ?",
        (limit,),
    ).fetchall()
    if not rows:
        conn.close()
        return 0
    for row_id, uid, text in rows:
        tag = format_user_tag(uid)
        res = send_message(ADMIN_ID, f"📥 Queued from {tag}\n{text}")
        mid = (res.get("result") or {}).get("message_id")
        save_admin_reply_mapping(mid, uid)
        cur.execute("DELETE FROM pending_msgs WHERE id = ?", (row_id,))
    conn.commit()
    conn.close()
    return len(rows)


def save_failed_relay(user_id, payload_text, reason):
    FAILED_RELAYS[user_id] = {"text": payload_text, "reason": str(reason), "ts": int(time.time())}


def retry_last_failed_relay(user_id):
    item = FAILED_RELAYS.get(user_id)
    if not item:
        return False
    tag = format_user_tag(user_id)
    res = send_message(ADMIN_ID, f"🔁 Retried from {tag}\n{item['text']}")
    mid = (res.get("result") or {}).get("message_id")
    save_admin_reply_mapping(mid, user_id)
    FAILED_RELAYS.pop(user_id, None)
    return True


# ---------------- Admin, Moderation & DB Maintenance ----------------
def is_admin(user_id):
    return int(user_id) == int(ADMIN_ID)


def is_operator(user_id):
    return int(user_id) in ADMIN_IDS


def add_operator(uid):
    ADMIN_IDS.add(int(uid))


def remove_operator(uid):
    if int(uid) != int(ADMIN_ID):
        ADMIN_IDS.discard(int(uid))


def notify_all_operators(text):
    for op_id in list(ADMIN_IDS):
        try:
            send_message(op_id, text)
        except Exception:
            continue


def get_last_user_for_admin(admin_id):
    return LAST_USER_FOR_ADMIN.get(int(admin_id))


def block_user(target_user_id, blocked=1):
    ensure_user_row(target_user_id)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET blocked = ? WHERE user_id = ?", (1 if blocked else 0, target_user_id))
    conn.commit()
    conn.close()


def list_recent_users(limit=15):
    conn = get_conn()
    cur = conn.cursor()
    rows = cur.execute(
        """
        SELECT user_id, COALESCE(username, ''), COALESCE(source, ''), COALESCE(referrer, ''),
               COALESCE(topic, 'CHAT'), COALESCE(blocked, 0), COALESCE(msg_count, 0)
        FROM users ORDER BY user_id DESC LIMIT ?
        """,
        (limit,),
    ).fetchall()
    conn.close()
    return rows


def search_users_by_referrer(keyword):
    conn = get_conn()
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT user_id, username, source, referrer, topic FROM users WHERE referrer LIKE ?",
        (f"%{keyword}%",),
    ).fetchall()
    conn.close()
    return rows


def search_users_by_text(keyword):
    q = f"%{keyword.strip()}%"
    conn = get_conn()
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT user_id, username, source, referrer, relation, topic, note FROM users WHERE CAST(user_id AS TEXT) LIKE ? OR username LIKE ? OR referrer LIKE ? OR note LIKE ? LIMIT 25",
        (q, q, q, q),
    ).fetchall()
    conn.close()
    return rows


def broadcast_to_users(text, exclude_blocked=True):
    conn = get_conn()
    cur = conn.cursor()
    sql = "SELECT user_id FROM users WHERE COALESCE(blocked, 0) = 0" if exclude_blocked else "SELECT user_id FROM users"
    rows = cur.execute(sql).fetchall()
    conn.close()
    sent = 0
    for (uid,) in rows:
        try:
            send_message(uid, text)
            sent += 1
            time.sleep(0.05)
        except Exception:
            continue
    return sent


def get_source_breakdown():
    conn = get_conn()
    cur = conn.cursor()
    rows = cur.execute("SELECT COALESCE(source, ''), COUNT(*) FROM users GROUP BY source").fetchall()
    conn.close()
    return {SOURCES.get(s, s or "NONE"): c for s, c in rows}


def get_relation_intent_summary():
    conn = get_conn()
    cur = conn.cursor()
    rows = cur.execute("SELECT COALESCE(relation, ''), COALESCE(intent, ''), COUNT(*) FROM users GROUP BY relation, intent").fetchall()
    conn.close()
    return rows


def export_stats_summary():
    conn = get_conn()
    cur = conn.cursor()
    rows = cur.execute(
        """
        SELECT COALESCE(source, ''), COALESCE(topic, 'CHAT'), COUNT(*), COALESCE(SUM(msg_count), 0)
        FROM users GROUP BY source, topic
        """
    ).fetchall()
    conn.close()
    if not rows:
        return "Data မရှိသေးပါ။"
    lines = [
        f"• {SOURCES.get(src, src or 'NONE')} | {topic}: {users} users ({msgs} msgs)"
        for src, topic, users, msgs in rows
    ]
    return "📊 Stats\n" + "\n".join(lines)


def get_db_size_kb():
    try:
        return round(os.path.getsize(DB_PATH) / 1024, 2)
    except OSError:
        return 0.0


def integrity_check_db():
    conn = get_conn()
    cur = conn.cursor()
    res = cur.execute("PRAGMA integrity_check").fetchone()
    conn.close()
    return res[0] if res else "unknown"


def db_health_report():
    conn = get_conn()
    cur = conn.cursor()
    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    user_cols = [r[1] for r in cur.execute("PRAGMA table_info(users)").fetchall()]
    user_count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    return {
        "db_path": DB_PATH,
        "db_size_kb": get_db_size_kb(),
        "integrity": integrity_check_db(),
        "uptime": format_uptime(START_TS),
        "tables": tables,
        "users_columns": user_cols,
        "users_count": user_count,
    }


def backup_database(backup_dir=None):
    base = backup_dir or os.path.dirname(os.path.abspath(DB_PATH))
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(base, f"relay_backup_{stamp}.db")
    src_conn = sqlite3.connect(DB_PATH)
    dst_conn = sqlite3.connect(dst)
    src_conn.backup(dst_conn)
    dst_conn.close()
    src_conn.close()
    return dst


def should_run_periodic_backup(last_ts, interval_sec=86400):
    return (time.time() - last_ts) >= interval_sec


def optimize_database():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.commit()
    conn.close()
    vac_conn = sqlite3.connect(DB_PATH)
    vac_conn.execute("VACUUM")
    vac_conn.close()


def prune_old_logs(days=30):
    cutoff = int(time.time()) - (days * 86400)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM relay_logs WHERE created_at < ?", (cutoff,))
    deleted = cur.rowcount
    conn.commit()
    conn.close()
    return deleted


def prune_old_backups(keep_latest=5):
    folder = os.path.dirname(os.path.abspath(DB_PATH))
    files = sorted(f for f in os.listdir(folder) if f.startswith("relay_backup_") and f.endswith(".db"))
    removed = []
    for fname in files[:-keep_latest]:
        try:
            os.remove(os.path.join(folder, fname))
            removed.append(fname)
        except OSError:
            pass
    return removed


def export_users_json_snapshot(limit=200):
    rows = list_recent_users(limit=limit)
    payload = [
        {"user_id": u, "username": un, "source": s, "referrer": r, "topic": t, "blocked": b, "msg_count": c}
        for u, un, s, r, t, b, c in rows
    ]
    return json.dumps(payload, ensure_ascii=False, indent=2)


def export_logs_json(user_id=None, limit=50):
    conn = get_conn()
    cur = conn.cursor()
    if user_id:
        rows = cur.execute(
            "SELECT id, user_id, direction, topic, source, referrer, preview, created_at FROM relay_logs WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (int(user_id), limit),
        ).fetchall()
    else:
        rows = cur.execute(
            "SELECT id, user_id, direction, topic, source, referrer, preview, created_at FROM relay_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    conn.close()
    keys = ["id", "user_id", "direction", "topic", "source", "referrer", "preview", "created_at"]
    return json.dumps([dict(zip(keys, r)) for r in rows], ensure_ascii=False, indent=2)


def export_relay_logs_csv(limit=100):
    conn = get_conn()
    cur = conn.cursor()
    rows = cur.execute("SELECT id, user_id, direction, topic, source, referrer, created_at FROM relay_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    lines = ["id,user_id,direction,topic,source,referrer,created_at"]
    for r in rows:
        lines.append(",".join(str(x).replace(",", " ") for x in r))
    return "\n".join(lines)


def daily_digest_text():
    report = db_health_report()
    return f"🗓 Jasmine Daily Digest\nUsers: {report['users_count']} | DB: {report['db_size_kb']} KB | Uptime: {report['uptime']}\n\n{export_stats_summary()}"


def reset_user_flow(user_id, chat_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET state = '', source = '', referrer = '', relation = '', intent = '' WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()
    lang = (get_user_profile(user_id) or {}).get("lang", "both")
    send_message(chat_id, f"🔄 {t(user_id, 'where_from')}", reply_markup=source_keyboard(lang))


def get_quick_template(key):
    return QUICK_TEMPLATES.get((key or "").lower())


def list_quick_templates():
    return list(QUICK_TEMPLATES.keys())


def admin_reply_to_user(target_user_id, reply_text):
    send_message(target_user_id, f"💬 Jasmine:\n{reply_text}")
    log_relay_event(target_user_id, "admin_reply", preview=reply_text)


# ---------------- Relay Functions ----------------
def handle_waiting_referrer(user_id, chat_id, text):
    clean_ref = sanitize_text(text, max_len=200)
    lang = (get_user_profile(user_id) or {}).get("lang", "both")
    if not clean_ref:
        send_message(chat_id, t_lang(lang, "enter_referrer"))
        return

    inv_label = consume_invite_code(user_id, clean_ref)
    final_ref = f"{clean_ref} ({inv_label})" if inv_label else clean_ref

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET referrer = ?, state = '' WHERE user_id = ?", (final_ref, user_id))
    conn.commit()
    conn.close()

    send_message(
        chat_id,
        f"📨 {final_ref}\n{t_lang(lang, 'select_relation')}",
        reply_markup=relation_keyboard(lang),
    )


def relay_to_admin(user_id, message):
    profile = get_user_profile(user_id) or {}
    if profile.get("blocked"):
        return False

    text = sanitize_text(message.get("text") or "")
    ok, reason = check_message_guard(user_id, text)
    if not ok:
        return reason

    if BOT_STATE.get("away"):
        queue_pending_message(user_id, text)
        log_relay_event(user_id, "queued", profile.get("topic", "CHAT"), profile.get("source", ""), profile.get("referrer", ""), text)
        return "queued"

    priority = detect_message_priority(text, profile.get("intent", ""))
    badge = format_priority_badge(priority)

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE users SET msg_count = COALESCE(msg_count, 0) + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

    src_label = SOURCES.get(profile.get("source", ""), profile.get("source", "") or "N/A")
    rel_label = profile.get("relation") or "-"
    sender_label = "Anonymous" if profile.get("anon_mode") else format_user_tag(user_id, profile)
    ref_line = f"\nReferrer: {profile['referrer']}" if profile.get("referrer") else ""
    intent_line = f"\nIntent: {profile['intent']}" if profile.get("intent") else ""
    topic = profile.get("topic", "CHAT")

    header = (
        f"📩 {badge} [{topic}] from {sender_label} ({rel_label})\n"
        f"Source: {src_label}{ref_line}{intent_line}\n"
        f"──────────────\n"
        f"{text}"
    )
    try:
        res = send_message(ADMIN_ID, header)
    except Exception as e:
        save_failed_relay(user_id, text, e)
        return "failed"

    mid = (res.get("result") or {}).get("message_id")
    save_admin_reply_mapping(mid, user_id)
    link_user_and_admin_msg(user_id, message.get("message_id"), mid)
    LAST_USER_FOR_ADMIN[int(ADMIN_ID)] = int(user_id)
    log_relay_event(user_id, "in", topic, profile.get("source", ""), profile.get("referrer", ""), text)
    return "sent"


def relay_media_to_admin(user_id, message):
    profile = get_user_profile(user_id) or {}
    if profile.get("blocked"):
        return False

    src_label = SOURCES.get(profile.get("source", ""), profile.get("source", "") or "N/A")
    sender = "Anonymous" if profile.get("anon_mode") else format_user_tag(user_id, profile)
    topic = profile.get("topic", "CHAT")
    caption = sanitize_text(message.get("caption") or "")
    header = f"📎 [{topic}] from {sender} | Source: {src_label}" + (f"\nCaption: {caption}" if caption else "")

    res = None
    if "photo" in message:
        res = safe_tg_call("sendPhoto", {"chat_id": ADMIN_ID, "photo": message["photo"][-1]["file_id"], "caption": header})
    elif "voice" in message:
        res = safe_tg_call("sendVoice", {"chat_id": ADMIN_ID, "voice": message["voice"]["file_id"], "caption": header})
    elif "document" in message:
        res = safe_tg_call("sendDocument", {"chat_id": ADMIN_ID, "document": message["document"]["file_id"], "caption": header})
    elif "sticker" in message:
        res = send_message(ADMIN_ID, header)
        safe_tg_call("sendSticker", {"chat_id": ADMIN_ID, "sticker": message["sticker"]["file_id"]})
    elif "video" in message:
        res = safe_tg_call("sendVideo", {"chat_id": ADMIN_ID, "video": message["video"]["file_id"], "caption": header})
    elif "audio" in message:
        res = safe_tg_call("sendAudio", {"chat_id": ADMIN_ID, "audio": message["audio"]["file_id"], "caption": header})
    elif "video_note" in message:
        res = safe_tg_call("sendVideoNote", {"chat_id": ADMIN_ID, "video_note": message["video_note"]["file_id"]})
    elif "location" in message:
        loc = message["location"]
        res = safe_tg_call("sendLocation", {"chat_id": ADMIN_ID, "latitude": loc["latitude"], "longitude": loc["longitude"]})
    elif "contact" in message:
        c = message["contact"]
        res = safe_tg_call("sendContact", {"chat_id": ADMIN_ID, "phone_number": c.get("phone_number", ""), "first_name": c.get("first_name", "")})
    else:
        return False

    mid = (res.get("result") or {}).get("message_id")
    save_admin_reply_mapping(mid, user_id)
    link_user_and_admin_msg(user_id, message.get("message_id"), mid)
    LAST_USER_FOR_ADMIN[int(ADMIN_ID)] = int(user_id)
    log_relay_event(user_id, "media", topic, profile.get("source", ""), profile.get("referrer", ""), caption or "[media]")
    return True


def handle_edited_relay(message):
    user_id = message.get("from", {}).get("id")
    uname = message.get("from", {}).get("username") or ""
    ensure_user_row(user_id, uname)
    tag = format_user_tag(user_id)
    new_text = sanitize_text(message.get("text") or message.get("caption") or "[Edited non-text]")
    linked_admin_mid = find_admin_msg_id(user_id, message.get("message_id"))
    prefix = f"✏️ Edited (ref #{linked_admin_mid}) by {tag}" if linked_admin_mid else f"✏️ Edited by {tag}"
    res = send_message(ADMIN_ID, f"{prefix}\n{new_text}")
    mid = (res.get("result") or {}).get("message_id")
    save_admin_reply_mapping(mid, user_id)
    log_relay_event(user_id, "edited", preview=new_text)


# ---------------- Command Routers ----------------
def dispatch_admin_command(chat_id, text):
    parts = text.strip().split(maxsplit=2)
    cmd = parts[0].lower()

    if cmd == "/stats":
        send_message(chat_id, export_stats_summary() + "\n\nSources: " + json.dumps(get_source_breakdown(), ensure_ascii=False))
    elif cmd == "/health":
        send_message(chat_id, json.dumps(db_health_report(), ensure_ascii=False, indent=2))
    elif cmd == "/digest":
        send_message(chat_id, daily_digest_text())
    elif cmd == "/backup":
        send_message(chat_id, f"✅ Backup saved: {backup_database()}")
    elif cmd == "/optimize":
        optimize_database()
        send_message(chat_id, "🧹 Database optimized.")
    elif cmd == "/away":
        set_away_mode(True, parts[1] if len(parts) > 1 else None)
        send_message(chat_id, "🌙 Away mode ON.")
    elif cmd == "/back":
        set_away_mode(False)
        count = flush_pending_messages()
        send_message(chat_id, f"☀️ Back online. Flushed {count} queued messages.")
    elif cmd == "/block" and len(parts) > 1 and parts[1].isdigit():
        block_user(int(parts[1]), 1)
        send_message(chat_id, f"🚫 Blocked {format_user_tag(int(parts[1]))}")
    elif cmd == "/unblock" and len(parts) > 1 and parts[1].isdigit():
        block_user(int(parts[1]), 0)
        send_message(chat_id, f"✅ Unblocked {format_user_tag(int(parts[1]))}")
    elif cmd == "/nick" and len(parts) == 3 and parts[1].isdigit():
        set_user_nickname(int(parts[1]), parts[2])
        send_message(chat_id, f"🏷 Nickname set for {format_user_tag(int(parts[1]))}")
    elif cmd == "/users":
        rows = list_recent_users(15)
        lines = [f"UID:{u} (@{un or 'none'}) | {s or '-'} | ref:{r or '-'} | {t} | blk:{b} | cnt:{c}" for u, un, s, r, t, b, c in rows]
        send_message(chat_id, "\n".join(lines) or "No users.")
    elif cmd == "/find" and len(parts) > 1:
        rows = search_users_by_text(parts[1])
        lines = [f"UID:{u} (@{un or 'none'}) | {s} | ref:{r} | {rel} | {t}" for u, un, s, r, rel, t, _ in rows]
        send_message(chat_id, "\n".join(lines) or "No matches.")
    elif cmd == "/findref" and len(parts) > 1:
        rows = search_users_by_referrer(parts[1])
        lines = [f"UID:{u} (@{un or 'none'}) | {s} | ref:{r} | {t}" for u, un, s, r, t in rows]
        send_message(chat_id, "\n".join(lines) or "No matches.")
    elif cmd == "/broadcast" and len(parts) > 1:
        sent = broadcast_to_users(parts[1])
        send_message(chat_id, f"📣 Broadcast sent to {sent} users.")
    elif cmd == "/r" and len(parts) > 1:
        last_uid = get_last_user_for_admin(chat_id)
        if last_uid:
            reply_txt = " ".join(parts[1:])
            admin_reply_to_user(last_uid, reply_txt)
            send_message(chat_id, f"✉️ Quick-replied to {format_user_tag(last_uid)}")
        else:
            send_message(chat_id, "No recent user.")
    elif cmd == "/reply" and len(parts) == 3 and parts[1].isdigit():
        admin_reply_to_user(int(parts[1]), parts[2])
        send_message(chat_id, f"✉️ Replied to {format_user_tag(int(parts[1]))}")
    elif cmd == "/invite" and len(parts) == 3:
        create_invite_code(parts[1], parts[2])
        send_message(chat_id, f"🎟 Invite created: {parts[1]} -> {parts[2]}")
    elif cmd == "/addop" and len(parts) > 1 and parts[1].isdigit():
        add_operator(int(parts[1]))
        send_message(chat_id, f"🛡 Added operator UID:{parts[1]}")
    elif cmd == "/delop" and len(parts) > 1 and parts[1].isdigit():
        remove_operator(int(parts[1]))
        send_message(chat_id, f"🗑 Removed operator UID:{parts[1]}")
    elif cmd == "/snapshot":
        send_message(chat_id, export_users_json_snapshot(30))
    elif cmd == "/logs":
        send_message(chat_id, export_logs_json(limit=20))
    elif cmd == "/csv":
        send_message(chat_id, export_relay_logs_csv(30))
    elif cmd == "/dbsize":
        send_message(chat_id, f"💾 DB Size: {get_db_size_kb()} KB")
    elif cmd == "/ping":
        ok, info = is_bot_token_valid()
        send_message(chat_id, f"🏓 OK={ok} | @{info.get('username', 'unknown')}")
    elif cmd == "/tag" and len(parts) == 3 and parts[1].isdigit():
        add_user_tag(int(parts[1]), parts[2])
        send_message(chat_id, f"🏷 Tagged {format_user_tag(int(parts[1]))} -> {parts[2]}")
    elif cmd == "/tags" and len(parts) > 1 and parts[1].isdigit():
        send_message(chat_id, ", ".join(get_user_tags(int(parts[1]))) or "No tags.")
    elif cmd == "/mute" and len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
        mute_user_seconds(int(parts[1]), int(parts[2]))
        send_message(chat_id, f"🔇 Muted {format_user_tag(int(parts[1]))} for {parts[2]}s")
    elif cmd == "/unlimit" and len(parts) > 1 and parts[1].isdigit():
        reset_rate_limit(int(parts[1]))
        send_message(chat_id, f"🔓 Rate limit reset for {format_user_tag(int(parts[1]))}")
    elif cmd == "/tpl" and len(parts) == 3 and parts[1].isdigit():
        tpl = get_quick_template(parts[2])
        if tpl:
            admin_reply_to_user(int(parts[1]), tpl)
            send_message(chat_id, f"📨 Template '{parts[2]}' sent to {format_user_tag(int(parts[1]))}")
        else:
            send_message(chat_id, "Templates: " + ", ".join(list_quick_templates()))
    elif cmd == "/retry" and len(parts) > 1 and parts[1].isdigit():
        send_message(chat_id, "🔁 Retried." if retry_last_failed_relay(int(parts[1])) else "No failed relay.")
    elif cmd == "/prune":
        deleted = prune_old_logs(30)
        removed = prune_old_backups(5)
        send_message(chat_id, f"🧹 Logs deleted: {deleted} | Backups removed: {len(removed)}")
    else:
        return False
    return True


def handle_callback(cb):
    cb_id = cb["id"]
    data = cb.get("data", "")
    if not validate_callback_data(data):
        answer_callback(cb_id, "Invalid callback")
        return

    msg = cb.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")
    from_user = cb.get("from", {})
    user_id = from_user.get("id")
    uname = from_user.get("username") or ""
    ensure_user_row(user_id, uname)
    profile = get_user_profile(user_id)
    lang = profile.get("lang", "both")

    if data.startswith("set_lang:"):
        new_lang = data.split(":", 1)[1]
        if new_lang in ("en", "my", "both"):
            set_user_lang(user_id, new_lang)
            label_map = {"en": "English", "my": "မြန်မာ (Myanmar)", "both": "English + မြန်မာ"}
            edit_message_text(
                chat_id,
                message_id,
                f"🌐 {label_map[new_lang]}\n{t_lang(new_lang, 'where_from')}",
                reply_markup=source_keyboard(new_lang),
            )
            answer_callback(cb_id)
        return

    if data == "src_menu:social":
        edit_message_text(chat_id, message_id, t_lang(lang, "choose_social"), reply_markup=social_source_keyboard(lang))
        answer_callback(cb_id)
        return

    if data == "src_back":
        edit_message_text(chat_id, message_id, t_lang(lang, "where_from"), reply_markup=source_keyboard(lang))
        answer_callback(cb_id)
        return

    if data.startswith("src:"):
        src_key = data.split(":", 1)[1]
        if src_key not in SOURCES:
            answer_callback(cb_id, "Invalid source")
            return
        set_user_source(user_id, src_key)
        if src_key == "inv":
            set_user_state(user_id, "WAITING_REFERRER")
            edit_message_text(chat_id, message_id, t_lang(lang, "enter_referrer"))
            answer_callback(cb_id)
            return
        edit_message_text(
            chat_id,
            message_id,
            f"🏷 {get_bilingual_label('sources', src_key, lang)}\n{t_lang(lang, 'select_relation')}",
            reply_markup=relation_keyboard(lang),
        )
        answer_callback(cb_id)
        return

    if data.startswith("rel:"):
        rel_key = data.split(":", 1)[1]
        if rel_key not in RELATIONS:
            answer_callback(cb_id, "Invalid relation")
            return
        rel_label = RELATIONS[rel_key]
        set_user_relation(user_id, rel_label)
        if rel_key == "help_frd":
            set_user_intent(user_id, "သူငယ်ချင်း ကူညီတောင်းချင်လို့")
        edit_message_text(
            chat_id,
            message_id,
            f"🤝 {rel_label}\n{t_lang(lang, 'select_topic')}",
            reply_markup=topic_keyboard(lang),
        )
        answer_callback(cb_id)
        return

    if data.startswith("topic:"):
        topic_key = data.split(":", 1)[1]
        if topic_key in TOPICS:
            set_user_topic(user_id, topic_key)
            edit_message_text(chat_id, message_id, f"📌 {get_bilingual_label('topics', topic_key, lang)}")
        answer_callback(cb_id)
        return

    if data == "open_topics":
        edit_message_text(chat_id, message_id, t_lang(lang, "select_topic"), reply_markup=topic_keyboard(lang))
        answer_callback(cb_id)
        return

    if data == "toggle_anon":
        new_val = toggle_anon_mode(user_id)
        profile = get_user_profile(user_id)
        edit_message_text(chat_id, message_id, t(user_id, "anon_on" if new_val else "anon_off"), reply_markup=settings_keyboard(profile))
        answer_callback(cb_id)
        return

    if data == "toggle_lang":
        next_lang = next_language_cycle(lang)
        set_user_lang(user_id, next_lang)
        profile = get_user_profile(user_id)
        label_map = {"en": "English", "my": "Myanmar (မြန်မာ)", "both": "English + Myanmar"}
        edit_message_text(chat_id, message_id, f"🌐 Language: {label_map[next_lang]}", reply_markup=settings_keyboard(profile))
        answer_callback(cb_id)
        return

    answer_callback(cb_id)


def handle_message(msg):
    chat_id = msg.get("chat", {}).get("id")
    from_user = msg.get("from", {})
    user_id = from_user.get("id")
    if not user_id:
        return

    uname = from_user.get("username") or ""
    ensure_user_row(user_id, uname)
    text = msg.get("text") or ""

    if is_operator(user_id) and msg.get("reply_to_message"):
        target_uid = resolve_user_from_admin_reply(msg["reply_to_message"].get("message_id"))
        if target_uid and text:
            admin_reply_to_user(target_uid, text)
            LAST_USER_FOR_ADMIN[int(user_id)] = int(target_uid)
            send_message(chat_id, f"✉️ Replied to {format_user_tag(target_uid)}")
            return

    if is_operator(user_id) and text.startswith("/"):
        if dispatch_admin_command(chat_id, text):
            return

    if text.startswith("/lang"):
        clear_user_state_on_command(user_id)
        send_message(chat_id, "🌐 ဘာသာစကား ရွေးချယ်ပါ / Choose language:", reply_markup=language_keyboard())
        return

    if text.startswith("/start"):
        clear_user_state_on_command(user_id)
        lang = (get_user_profile(user_id) or {}).get("lang", "both")
        send_message(chat_id, f"{t_lang(lang, 'welcome')}\n{t_lang(lang, 'where_from')}", reply_markup=source_keyboard(lang))
        return

    if text.startswith("/reset"):
        reset_user_flow(user_id, chat_id)
        return

    if text.startswith("/settings"):
        profile = get_user_profile(user_id)
        send_message(chat_id, "⚙️ Settings", reply_markup=settings_keyboard(profile))
        return

    profile = get_user_profile(user_id)
    if profile.get("blocked"):
        return

    muted_rem = is_temp_muted(user_id)
    if muted_rem:
        send_message(chat_id, f"🔇 Muted. {muted_rem}s remaining.")
        return

    if profile.get("state") == "WAITING_REFERRER" and text:
        handle_waiting_referrer(user_id, chat_id, text)
        return

    if is_rate_limited(user_id):
        rem = get_cooldown_remaining(user_id)
        send_message(chat_id, f"{t(user_id, 'rate_limit')}\n⏳ {rem}s")
        return

    send_chat_action(chat_id, "typing")

    media_keys = ("photo", "voice", "document", "sticker", "video", "audio", "video_note", "location", "contact")
    if any(k in msg for k in media_keys):
        if relay_media_to_admin(user_id, msg):
            send_message(chat_id, t(user_id, "media_sent"))
        return

    status = relay_to_admin(user_id, msg)
    if status == "sent":
        send_message(chat_id, format_relay_receipt(user_id))
    elif status == "queued":
        send_message(chat_id, f"🌙 {BOT_STATE['away_msg']}")
    elif status == "keyword":
        send_message(chat_id, t(user_id, "blocked_kw"))
    elif status == "duplicate":
        send_message(chat_id, t(user_id, "duplicate_msg"))
    elif status == "failed":
        send_message(chat_id, "⚠️ Network error. Use /retry or try again.")


# ---------------- Main Polling Loop ----------------
def main():
    if not acquire_single_instance_lock():
        print("Another Jasmine bot instance is already running.")
        return

    init_db()
    delete_webhook_if_set()
    try:
        sync_bot_commands()
        sync_bot_commands_my()
    except Exception:
        pass

    offset = 0
    err_streak = 0
    last_auto_backup = time.time()
    print("Jasmine Relay Bot (Full + Bilingual + Extended) running...")

    try:
        while True:
            try:
                data = poll_updates_once(offset=offset, timeout=45)
                if not data.get("ok"):
                    time.sleep(2)
                    continue

                err_streak = 0
                for upd in data.get("result", []):
                    offset = upd["update_id"] + 1
                    if "message" in upd:
                        handle_message(upd["message"])
                    elif "edited_message" in upd:
                        handle_edited_relay(upd["edited_message"])
                    elif "callback_query" in upd:
                        handle_callback(upd["callback_query"])

                if should_run_periodic_backup(last_auto_backup):
                    backup_database()
                    prune_old_backups(5)
                    last_auto_backup = time.time()
            except KeyboardInterrupt:
                print("Stopped.")
                break
            except Exception as e:
                err_streak += 1
                alert_on_consecutive_poll_errors(err_streak)
                print(f"Poll error: {e}")
                time.sleep(3)
    finally:
        release_single_instance_lock()


if __name__ == "__main__":
    main()
