import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import telebot
from telebot import types
from telethon.sync import TelegramClient

# --- إعدادات البوت والحساب (يُفضّل وضعها في متغيرات البيئة) ---
API_TOKEN = os.getenv("BOT_TOKEN", "9038554834:AAHZk_DmNwSpEoAPsJET-n4G4GFPpp4-RXM")
OWNER_ID = int(os.getenv("OWNER_ID", "9136922044"))

API_ID = int(os.getenv("TG_API_ID", "39688640"))
API_HASH = os.getenv("TG_API_HASH", "78e7fa93ba42cadd097c01c5069ee40b")
SESSION_NAME = os.getenv("TG_SESSION", "report_session")

GMAIL_USER = os.getenv("GMAIL_USER", "lokmam1919.vv@gmail.com")
GMAIL_PASSWORD = os.getenv("GMAIL_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "ynrf cdxs bdua lomb")

bot = telebot.TeleBot(API_TOKEN)

# تخزين حالة كل مستخدم: {chat_id: {"step": "...", "target": "..."}}
user_states = {}


def clean_target(raw_text: str) -> str:
    """تنظيف الرابط أو المعرّف لاستخراج اسم المستخدم فقط."""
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


def send_email_notification(target: str, reason: str, username: str) -> None:
    msg = MIMEMultipart()
    msg["From"] = GMAIL_USER
    msg["To"] = GMAIL_USER
    msg["Subject"] = f"بلاغ جديد - الهدف: @{target}"

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    body = (
        f"الوقت: {timestamp}\n"
        f"الهدف: @{target}\n"
        f"المُبلِّغ: @{username}\n"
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
    user_states[call.message.chat.id] = {"step": "waiting_link", "target": None}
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
        and user_states.get(message.chat.id, {}).get("step") == "waiting_link"
    )
)
def get_target_link(message):
    target = clean_target(message.text)
    if not target:
        bot.send_message(message.chat.id, "الرابط غير صالح. أرسل معرّفاً صحيحاً:")
        return

    user_states[message.chat.id] = {
        "step": "waiting_reason",
        "target": target,
    }
    bot.send_message(
        message.chat.id,
        f"تم استلام الهدف: @{target}\nالآن اكتب سبب البلاغ بالتفصيل:",
    )


@bot.message_handler(
    func=lambda message: (
        bool(message.text)
        and user_states.get(message.chat.id, {}).get("step") == "waiting_reason"
    )
)
def get_reason_and_send(message):
    state = user_states.pop(message.chat.id, {})
    target = state.get("target") or "unknown"
    reason = message.text.strip()
    reporter = message.from_user.username or str(message.from_user.id)

    home_markup = types.InlineKeyboardMarkup()
    home_markup.add(types.InlineKeyboardButton("🔄 الرئيسية", callback_data="start"))
    bot.send_message(message.chat.id, "⏳ جاري معالجة البلاغ...", reply_markup=home_markup)

    try:
        # ملاحظة: إرسال رسالة إلى حساب/بوت معين لا يُعد نظام بلاغات رسمياً في تيليجرام
        # وقد يعرّض الحساب للقيود إذا استُخدم بشكل آلي متكرر.
        with TelegramClient(SESSION_NAME, API_ID, API_HASH) as client:
            message_text = (
                f"بلاغ عن: @{target}\n"
                f"السبب: {reason}\n"
                f"من حساب: @{reporter}"
            )
            client.send_message("Spam", message_text)

        send_email_notification(target, reason, reporter)
        bot.send_message(message.chat.id, "✅ تم إرسال التفاصيل والإشعار للمالك بنجاح.")
    except Exception as exc:
        bot.send_message(message.chat.id, f"❌ حدث خطأ أثناء الإرسال: {exc}")


@bot.callback_query_handler(func=lambda call: call.data == "panel")
def owner_panel(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "هذه اللوحة للمالك فقط!", show_alert=True)
        return

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("📊 الحالة", callback_data="status"))
    markup.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="start"))
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text="🛡️ لوحة تحكم المالك:",
        reply_markup=markup,
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "status")
def check_status(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "غير مصرح لك.", show_alert=True)
        return
    bot.answer_callback_query(
        call.id,
        f"البوت يعمل | عدد الجلسات النشطة حالياً: {len(user_states)}",
        show_alert=True,
    )


if __name__ == "__main__":
    print("البوت يعمل...")
    bot.infinity_polling(skip_pending=True)
