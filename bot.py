import json
import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

import telebot
from telebot import types
from telethon.sessions import StringSession
from telethon.sync import TelegramClient

# --- إعدادات البوت والحسابات والبريد ---
API_TOKEN = os.getenv("BOT_TOKEN", "9038554834:AAHZk_DmNwSpEoAPsJET-n4G4GFPpp4-RXM")
OWNER_ID = int(os.getenv("OWNER_ID", "9136922044"))

API_ID = int(os.getenv("TG_API_ID", "39688640"))
API_HASH = os.getenv("TG_API_HASH", "78e7fa93ba42cadd097c01c5069ee40b")
SESSION_NAME = os.getenv("TG_SESSION", "report_session")

GMAIL_USER = os.getenv("GMAIL_USER", "lokmam1919.vv@gmail.com")
GMAIL_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "ynrf cdxs bdua lomb")

ACCOUNTS_FILE = Path("accounts.json")

bot = telebot.TeleBot(API_TOKEN)

# حالة كل مستخدم:
# {chat_id: {"step": "...", "data": {...}}}
user_states = {}


def load_accounts() -> list[dict]:
    if not ACCOUNTS_FILE.exists():
        return []
    try:
        content = json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
        return content if isinstance(content, list) else []
    except Exception as exc:
        print(f"[Accounts Load Error] {exc}")
        return []


def save_accounts(accounts: list[dict]) -> None:
    ACCOUNTS_FILE.write_text(
        json.dumps(accounts, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def ensure_default_account_if_configured() -> None:
    """إضافة الحساب الافتراضي مرة واحدة إذا لم تكن هناك حسابات محفوظة."""
    if ACCOUNTS_FILE.exists():
        return
    if API_ID and API_HASH and "ضع" not in API_HASH:
        save_accounts(
            [
                {
                    "label": "الحساب الافتراضي",
                    "api_id": API_ID,
                    "api_hash": API_HASH,
                    "session": SESSION_NAME,
                }
            ]
        )


def clean_target(raw_text: str) -> str:
    target = raw_text.strip()
    if "t.me/" in target:
        target = target.split("t.me/")[-1].split("?")[0].strip("/")
    elif target.startswith("http"):
        target = target.rstrip("/").split("/")[-1].split("?")[0]
    return target.lstrip("@").strip()


def build_main_menu(user_id: int) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("🚩 تقديم بلاغ", callback_data="report_fake")
    )
    if user_id == OWNER_ID:
        markup.add(
            types.InlineKeyboardButton("🔧 لوحة المالك", callback_data="panel")
        )
    return markup


def send_email_notification(target: str, reason: str, reporter: str) -> None:
    if not GMAIL_USER or not GMAIL_PASSWORD or "@" not in GMAIL_USER:
        return

    msg = MIMEMultipart()
    msg["From"] = GMAIL_USER
    msg["To"] = GMAIL_USER
    msg["Subject"] = f"بلاغ جديد - الهدف: @{target}"

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    body = (
        f"الوقت: {timestamp}\n"
        f"الهدف: @{target}\n"
        f"المُبلِّغ: {reporter}\n"
        f"نص البلاغ:\n{reason}\n"
    )
    msg.attach(MIMEText(body, "plain", "utf-8"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
            server.starttls()
            server.login(GMAIL_USER, GMAIL_PASSWORD)
            server.send_message(msg)
    except Exception as exc:
        print(f"[Email Error] {exc}")


def create_telethon_client(acc: dict) -> TelegramClient:
    api_id = int(acc["api_id"])
    api_hash = str(acc["api_hash"]).strip()
    session_val = str(acc.get("session", "")).strip()

    if (
        len(session_val) > 80
        and " " not in session_val
        and "/" not in session_val
        and "\\" not in session_val
    ):
        return TelegramClient(StringSession(session_val), api_id, api_hash)
    return TelegramClient(session_val or SESSION_NAME, api_id, api_hash)


def send_via_accounts(target: str, reason: str, reporter: str) -> list[str]:
    accounts = load_accounts()
    if not accounts:
        return ["⚠️ لا توجد حسابات مضافة حالياً."]

    results = []
    message_text = (
        f"بلاغ عن: @{target}\n"
        f"السبب: {reason}\n"
        f"بواسطة: {reporter}"
    )

    for idx, acc in enumerate(accounts, start=1):
        label = acc.get("label") or f"حساب #{idx}"
        try:
            with create_telethon_client(acc) as client:
                if not client.is_user_authorized():
                    results.append(
                        f"❌ {label}: الجلسة غير مسجّلة الدخول (يلزم إنشاء الجلسة مسبقاً)."
                    )
                    continue
                client.send_message("Spam", message_text)
                results.append(f"✅ {label}: تم الإرسال.")
        except Exception as exc:
            results.append(f"❌ {label}: خطأ ({exc})")

    return results


@bot.message_handler(commands=["start"])
def start(message):
    user_states.pop(message.chat.id, None)
    bot.send_message(
        message.chat.id,
        "مرحباً! اختر إجراءً من القائمة:",
        reply_markup=build_main_menu(message.from_user.id),
    )


@bot.callback_query_handler(func=lambda call: call.data == "start")
def back_to_start(call):
    user_states.pop(call.message.chat.id, None)
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text="مرحباً! اختر إجراءً من القائمة:",
        reply_markup=build_main_menu(call.from_user.id),
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "report_fake")
def handle_report_fake(call):
    user_states[call.message.chat.id] = {"step": "waiting_link", "data": {}}
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="start"))
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text="أرسل رابط أو معرّف القناة/المجموعة/الحساب المراد الإبلاغ عنه:",
        reply_markup=markup,
    )
    bot.answer_callback_query(call.id)


@bot.message_handler(
    func=lambda message: (
        bool(message.text)
        and not message.text.startswith("/")
        and user_states.get(message.chat.id, {}).get("step") == "waiting_link"
    )
)
def get_target_link(message):
    target = clean_target(message.text)
    if not target:
        bot.send_message(
            message.chat.id,
            "المعرّف غير صالح. أرسل رابطاً أو يوزراً صحيحاً:",
        )
        return

    user_states[message.chat.id] = {
        "step": "waiting_reason",
        "data": {"target": target},
    }
    bot.send_message(
        message.chat.id,
        f"تم تحديد الهدف: @{target}\nالآن اكتب سبب البلاغ:",
    )


@bot.message_handler(
    func=lambda message: (
        bool(message.text)
        and not message.text.startswith("/")
        and user_states.get(message.chat.id, {}).get("step") == "waiting_reason"
    )
)
def get_reason_and_send(message):
    state = user_states.pop(message.chat.id, {})
    target = state.get("data", {}).get("target") or "unknown"
    reason = message.text.strip()
    reporter = (
        f"@{message.from_user.username}"
        if message.from_user.username
        else f"ID:{message.from_user.id}"
    )

    home_markup = types.InlineKeyboardMarkup()
    home_markup.add(types.InlineKeyboardButton("🔄 الرئيسية", callback_data="start"))
    bot.send_message(
        message.chat.id,
        "⏳ جاري إرسال البلاغ عبر البوت والحسابات المتاحة...",
        reply_markup=home_markup,
    )

    owner_summary = (
        f"🚩 بلاغ جديد\n"
        f"• الهدف: @{target}\n"
        f"• المُبلِّغ: {reporter}\n"
        f"• السبب: {reason}"
    )
    try:
        bot.send_message(OWNER_ID, owner_summary)
    except Exception as exc:
        print(f"[Owner Notify Error] {exc}")

    send_email_notification(target, reason, reporter)
    account_logs = send_via_accounts(target, reason, reporter)

    final_text = (
        "✅ تم تسجيل البلاغ وإرساله للمالك.\n\n"
        "نتيجة الحسابات:\n" + "\n".join(account_logs)
    )
    bot.send_message(message.chat.id, final_text)


@bot.callback_query_handler(func=lambda call: call.data == "panel")
def owner_panel(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "هذه اللوحة للمالك فقط!", show_alert=True)
        return

    accounts_count = len(load_accounts())
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("➕ إضافة حساب", callback_data="add_account")
    )
    markup.add(
        types.InlineKeyboardButton("📋 عرض الحسابات", callback_data="list_accounts")
    )
    markup.add(
        types.InlineKeyboardButton("🔙 رجوع", callback_data="start")
    )

    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=f"🛡️ لوحة تحكم المالك\nعدد الحسابات المضافة: {accounts_count}",
        reply_markup=markup,
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "list_accounts")
def list_accounts_callback(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "غير مصرح لك.", show_alert=True)
        return

    accounts = load_accounts()
    if not accounts:
        text = "لا توجد حسابات مضافة بعد."
    else:
        lines = [
            f"{i}. {acc.get('label') or 'حساب'} | session: {str(acc.get('session', ''))[:16]}..."
            for i, acc in enumerate(accounts, start=1)
        ]
        text = (
            "📋 الحسابات المضافة:\n"
            + "\n".join(lines)
            + "\n\nلحذف حساب أرسل: /delacc الرقم"
        )

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("➕ إضافة حساب", callback_data="add_account"))
    markup.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="panel"))

    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=text,
        reply_markup=markup,
    )
    bot.answer_callback_query(call.id)


@bot.message_handler(commands=["delacc"])
def delete_account_cmd(message):
    if message.from_user.id != OWNER_ID:
        return
    parts = message.text.strip().split()
    if len(parts) != 2 or not parts[1].isdigit():
        bot.send_message(message.chat.id, "الاستخدام الصحيح: /delacc 1")
        return

    idx = int(parts[1]) - 1
    accounts = load_accounts()
    if idx < 0 or idx >= len(accounts):
        bot.send_message(message.chat.id, "رقم الحساب غير موجود.")
        return

    removed = accounts.pop(idx)
    save_accounts(accounts)
    bot.send_message(
        message.chat.id,
        f"تم حذف الحساب: {removed.get('label') or f'#{idx + 1}'}",
    )


@bot.callback_query_handler(func=lambda call: call.data == "add_account")
def add_account_start(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "هذه الميزة للمالك فقط!", show_alert=True)
        return

    user_states[call.message.chat.id] = {
        "step": "add_acc_api_id",
        "data": {},
    }
    bot.send_message(
        call.message.chat.id,
        "➕ إضافة حساب جديد (1/4):\nأرسل قيمة API_ID (رقم صحيح من my.telegram.org):",
    )
    bot.answer_callback_query(call.id)


@bot.message_handler(
    func=lambda message: (
        message.from_user.id == OWNER_ID
        and bool(message.text)
        and not message.text.startswith("/")
        and user_states.get(message.chat.id, {}).get("step") == "add_acc_api_id"
    )
)
def add_acc_step_api_id(message):
    raw_id = message.text.strip()
    if not raw_id.isdigit():
        bot.send_message(
            message.chat.id,
            "API_ID يجب أن يكون رقماً صحيحاً. أعد المحاولة:",
        )
        return

    state = user_states[message.chat.id]
    state["data"]["api_id"] = int(raw_id)
    state["step"] = "add_acc_api_hash"
    bot.send_message(message.chat.id, "إضافة حساب جديد (2/4):\nأرسل قيمة API_HASH:")


@bot.message_handler(
    func=lambda message: (
        message.from_user.id == OWNER_ID
        and bool(message.text)
        and not message.text.startswith("/")
        and user_states.get(message.chat.id, {}).get("step") == "add_acc_api_hash"
    )
)
def add_acc_step_api_hash(message):
    api_hash = message.text.strip()
    if len(api_hash) < 10:
        bot.send_message(message.chat.id, "API_HASH غير صالح. أعد المحاولة:")
        return

    state = user_states[message.chat.id]
    state["data"]["api_hash"] = api_hash
    state["step"] = "add_acc_session"
    bot.send_message(
        message.chat.id,
        "إضافة حساب جديد (3/4):\nأرسل اسم ملف الجلسة (مثلاً acc1) أو نص StringSession الجاهز:",
    )


@bot.message_handler(
    func=lambda message: (
        message.from_user.id == OWNER_ID
        and bool(message.text)
        and not message.text.startswith("/")
        and user_states.get(message.chat.id, {}).get("step") == "add_acc_session"
    )
)
def add_acc_step_session(message):
    session_val = message.text.strip()
    if not session_val:
        bot.send_message(message.chat.id, "قيمة الجلسة فارغة. أعد المحاولة:")
        return

    state = user_states[message.chat.id]
    state["data"]["session"] = session_val
    state["step"] = "add_acc_label"
    bot.send_message(
        message.chat.id,
        "إضافة حساب جديد (4/4):\nأرسل اسماً تعريفياً للحساب (أو أرسل - لتعيين اسم تلقائي):",
    )


@bot.message_handler(
    func=lambda message: (
        message.from_user.id == OWNER_ID
        and bool(message.text)
        and not message.text.startswith("/")
        and user_states.get(message.chat.id, {}).get("step") == "add_acc_label"
    )
)
def add_acc_step_label(message):
    state = user_states.pop(message.chat.id, {})
    acc_data = state.get("data", {})
    label_raw = message.text.strip()

    accounts = load_accounts()
    label = (
        f"حساب #{len(accounts) + 1}"
        if label_raw == "-" or not label_raw
        else label_raw
    )

    new_account = {
        "label": label,
        "api_id": acc_data["api_id"],
        "api_hash": acc_data["api_hash"],
        "session": acc_data["session"],
    }
    accounts.append(new_account)
    save_accounts(accounts)

    bot.send_message(
        message.chat.id,
        f"✅ تم حفظ الحساب ({label}). إجمالي الحسابات: {len(accounts)}",
        reply_markup=build_main_menu(message.from_user.id),
    )


if __name__ == "__main__":
    ensure_default_account_if_configured()
    print("البوت يعمل...")
    bot.infinity_polling(skip_pending=True)
