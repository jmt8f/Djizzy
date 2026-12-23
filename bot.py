import os
import logging
from datetime import datetime, timedelta
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("RahimBot")

BOT_NAME = "رحيم بوت"

# إعدادات البيئة الآمنة
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "ضع_توكن_بوت_تيليجرام_هنا")
CLIENT_ID = os.getenv("CLIENT_ID", "")
CLIENT_SECRET = os.getenv("CLIENT_SECRET", "")
BASE_URL = os.getenv("BASE_URL", "https://apim.djezzy.dz/mobile-api")

HEADERS = {
    "User-Agent": "MobileApp/3.0.0",
    "Accept": "application/json",
    "Content-Type": "application/json",
    "accept-language": "fr",
}

# ============================================
# جدول العروض والخدمات (ضع هنا الأكواد/الروابط الفعلية لكل خدمة)
# ============================================
OFFERS = {
    "offer_70_4gb": {"title": "70 Da - 4GB - 24H", "label": "4 جيغا أنترنت", "duration": "24 ساعة", "price": "70 دج", "code": "1103"},
    "offer_70_fb": {"title": "70 Da - FB - 3GB - 72H", "label": "3 جيغا فيسبوك", "duration": "72 ساعة", "price": "70 دج", "code": os.getenv("OFFER_CODE_70_FB", "")},
    "offer_90_5gb": {"title": "90 Da - 5GB - 24H", "label": "5 جيغا أنترنت", "duration": "24 ساعة", "price": "90 دج", "code": os.getenv("OFFER_CODE_90_5GB", "")},
    "offer_190_10gb": {"title": "190 Da - 10GB - 72H", "label": "10 جيغا أنترنت", "duration": "72 ساعة", "price": "190 دج", "code": os.getenv("OFFER_CODE_190_10GB", "")},
    "offer_100_2gb": {"title": "100 Da - 2GB - 24H", "label": "2 جيغا أنترنت", "duration": "24 ساعة", "price": "100 دج", "code": os.getenv("OFFER_CODE_100_2GB", "")},
}

SERVICE_ENDPOINTS = {
    "balance": os.getenv("ENDPOINT_BALANCE", ""),        # مثال: /v1/mylife/balance
    "transfer": os.getenv("ENDPOINT_TRANSFER", ""),      # مثال: /v1/mylife/transfer
    "referral_check": os.getenv("ENDPOINT_REF_CHECK", ""),
    "referral_send": os.getenv("ENDPOINT_REF_SEND", ""),
    "free_sms": os.getenv("ENDPOINT_FREE_SMS", ""),
}

user_sessions = {}
user_last_use = {}


# ============================================
# دوال الاتصال بالخادم (API)
# ============================================

def get_access_token(phone: str):
    if not CLIENT_ID or not CLIENT_SECRET:
        return None
    url = f"{BASE_URL}/v1/oauth/token"
    payload = {
        "grant_type": "password",
        "username": f"213{phone[1:]}",
        "password": "0000",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
    }
    try:
        r = requests.post(url, headers=HEADERS, json=payload, timeout=15)
        if r.status_code == 200:
            return r.json().get("access_token")
    except Exception as e:
        logger.error(f"Token error: {e}")
    return None


def request_otp(access_token: str) -> bool:
    url = f"{BASE_URL}/v1/mylife/requestOtp"
    headers = {**HEADERS, "Authorization": f"Bearer {access_token}"}
    try:
        r = requests.post(url, headers=headers, json={"otpType": "SMS"}, timeout=15)
        return r.status_code == 200
    except Exception as e:
        logger.error(f"Request OTP error: {e}")
        return False


def verify_otp(access_token: str, otp: str) -> bool:
    url = f"{BASE_URL}/v1/mylife/validateOtp"
    headers = {**HEADERS, "Authorization": f"Bearer {access_token}"}
    try:
        r = requests.post(url, headers=headers, json={"otpCode": otp}, timeout=15)
        return r.status_code == 200
    except Exception as e:
        logger.error(f"Verify OTP error: {e}")
        return False


def activate_offer_api(access_token: str, offer_code: str) -> bool:
    if not offer_code:
        return False
    url = f"{BASE_URL}/v1/mylife/offers/{offer_code}/confirm"
    headers = {**HEADERS, "Authorization": f"Bearer {access_token}"}
    try:
        r = requests.post(url, headers=headers, timeout=15)
        return r.status_code == 200
    except Exception as e:
        logger.error(f"Activate offer error: {e}")
        return False


def call_service_api(access_token: str, service_key: str, method: str = "GET", payload: dict = None):
    endpoint = SERVICE_ENDPOINTS.get(service_key)
    if not endpoint or not access_token:
        return None
    url = f"{BASE_URL}{endpoint}"
    headers = {**HEADERS, "Authorization": f"Bearer {access_token}"}
    try:
        if method.upper() == "POST":
            r = requests.post(url, headers=headers, json=payload or {}, timeout=15)
        else:
            r = requests.get(url, headers=headers, timeout=15)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        logger.error(f"Service {service_key} error: {e}")
    return None


# ============================================
# القوائم والأزرار
# ============================================

def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎉 تفعيل 2 جيغا", callback_data="select_offer_100_2gb")],
        [InlineKeyboardButton("💰 كم هو رصيدي", callback_data="srv_balance")],
        [InlineKeyboardButton("⚙️ ترحيل - تحويل", callback_data="srv_transfer")],
        [InlineKeyboardButton("🌐 عروض الإنترنت", callback_data="offers_menu")],
        [InlineKeyboardButton("🎁 فحص مكافأة دعوة", callback_data="srv_referral_check")],
        [InlineKeyboardButton("✉️ إرسال دعوة", callback_data="srv_referral_send")],
        [InlineKeyboardButton("💬 رسائل مجانية", callback_data="srv_free_sms")],
        [InlineKeyboardButton("🛒 70 Da - 4GB - 24H", callback_data="select_offer_70_4gb")],
        [InlineKeyboardButton("🛒 70 Da - FB - 3GB - 72H", callback_data="select_offer_70_fb")],
        [InlineKeyboardButton("🛒 90 Da - 5GB - 24H", callback_data="select_offer_90_5gb")],
        [InlineKeyboardButton("🛒 190 Da - 10GB - 72H", callback_data="select_offer_190_10gb")],
        [InlineKeyboardButton("🛒 100 Da - 2GB - 24H", callback_data="select_offer_100_2gb")],
        [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="main_menu")],
    ])


def offers_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🛒 70 Da - 4GB - 24H", callback_data="select_offer_70_4gb")],
        [InlineKeyboardButton("🛒 70 Da - FB - 3GB - 72H", callback_data="select_offer_70_fb")],
        [InlineKeyboardButton("🛒 90 Da - 5GB - 24H", callback_data="select_offer_90_5gb")],
        [InlineKeyboardButton("🛒 190 Da - 10GB - 72H", callback_data="select_offer_190_10gb")],
        [InlineKeyboardButton("🛒 100 Da - 2GB - 24H", callback_data="select_offer_100_2gb")],
        [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="main_menu")],
    ])


def confirm_offer_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ تأكيد", callback_data="confirm_action"),
            InlineKeyboardButton("↩️ رجوع", callback_data="offers_menu"),
        ],
        [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="main_menu")],
    ])


def welcome_text() -> str:
    return (
        f"مرحبا بك في {BOT_NAME} 👋\n\n"
        f"{BOT_NAME} يقدم تفعيل عروض انترنت في مختلف الشبكات الجزائرية 🇩🇿\n\n"
        "1️⃣ • أدخل الرقم أو أرسل صورة 📱\n"
        "2️⃣ • أكمل الخطوات ✅\n"
        "3️⃣ • إختر عرض مناسب 🛒\n"
        "4️⃣ • انتظار الرد ... 🔎"
    )


def mask_phone(phone: str) -> str:
    return f"{phone[:2]}xxxxxx{phone[-2:]}" if len(phone) >= 9 else phone


# ============================================
# المعالجات
# ============================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_sessions[user_id] = {"step": "waiting_phone"}
    await update.message.reply_text(welcome_text())
    await update.message.reply_text("للبدء أرسل رقم هاتفك 📱")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = (update.message.text or "").strip()

    if text.lower() in ["/start", "ابدأ", "start", "القائمة الرئيسية"]:
        await start_command(update, context)
        return

    session = user_sessions.setdefault(user_id, {})
    step = session.get("step")

    if step == "waiting_phone":
        if not (len(text) == 10 and text.isdigit() and text.startswith(("05", "06", "07"))):
            await update.message.reply_text("❌ رقم غير صحيح! أرسل رقم هاتف مكون من 10 أرقام (مثال: 0794067018).")
            return
        session["phone"] = text
        session["step"] = "choosing_offer"
        await update.message.reply_text("⚙️ جاري محاولة تنفيذ العملية...")
        await update.message.reply_text(
            f"📱 الرقم : {mask_phone(text)} ✔️\n📦 العرض : Zid New\n\nاختر العرض أو الخدمة من الأزرار أدناه 🔻",
            reply_markup=main_menu_keyboard(),
        )
        return

    if step == "waiting_otp":
        if not (len(text) == 6 and text.isdigit()):
            await update.message.reply_text("❌ يرجى إدخال رمز التحقق المكون من 6 أرقام فقط.")
            return

        await update.message.reply_text("⏳ جاري التحقق من الرمز وتنفيذ الطلب...")
        access_token = session.get("access_token")
        if not access_token or not verify_otp(access_token, text):
            await update.message.reply_text("❌ رمز خاطئ أو منتهي الصلاحية. أعد المحاولة.")
            return

        action_type = session.get("pending_action_type")
        if action_type == "offer":
            offer = session.get("selected_offer", OFFERS["offer_70_4gb"])
            if not offer.get("code"):
                await update.message.reply_text(
                    "⚠️ هذا العرض غير مفعّل بعد على الخادم (ينقصه رقم العرض `offer_code`).",
                    reply_markup=offers_keyboard(),
                )
            elif activate_offer_api(access_token, offer["code"]):
                user_last_use[user_id] = datetime.now()
                await update.message.reply_text(
                    f"🎉 تم التفعيل بنجاح!\n📱 الرقم: {mask_phone(session.get('phone', ''))}\n📦 العرض: {offer['title']}",
                    reply_markup=main_menu_keyboard(),
                )
            else:
                await update.message.reply_text("❌ تعذر تفعيل العرض حالياً. حاول لاحقاً.", reply_markup=offers_keyboard())
        elif action_type == "service":
            service_key = session.get("pending_service")
            result = call_service_api(access_token, service_key, method="GET")
            if result is not None:
                await update.message.reply_text(f"✅ النتيجة:\n`{result}`", parse_mode="Markdown", reply_markup=main_menu_keyboard())
            else:
                await update.message.reply_text(
                    "⚠️ هذه الخدمة جاهزة في البوت ولكنها تحتاج إلى ربط رابط الـ Endpoint الخاص بها في الإعدادات.",
                    reply_markup=main_menu_keyboard(),
                )

        session["step"] = "choosing_offer"
        return

    await update.message.reply_text(welcome_text(), reply_markup=main_menu_keyboard())


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_sessions[update.effective_user.id] = {"step": "waiting_phone"}
    await update.message.reply_text("📷 تم استلام الصورة.\nأرسل رقم هاتفك كتابةً (مثال: 0794067018) لإكمال الخطوات 📱")


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    data = query.data
    session = user_sessions.setdefault(user_id, {})

    if data == "main_menu":
        session["step"] = "waiting_phone"
        await query.message.reply_text(welcome_text())
        await query.message.reply_text("للبدء أرسل رقم هاتفك 📱")
        return

    if data == "offers_menu":
        session["step"] = "choosing_offer"
        await query.message.reply_text("🌐 اختر العرض المناسب من القائمة أدناه:", reply_markup=offers_keyboard())
        return

    if data.startswith("select_offer_"):
        key = data.replace("select_offer_", "offer_")
        offer = OFFERS.get(key, OFFERS["offer_70_4gb"])
        session["selected_offer"] = offer
        session["pending_action_type"] = "offer"
        session["step"] = "confirming_action"
        await query.message.reply_text(
            f"• عرض : {offer['label']} 🌐\n• مدة : {offer['duration']} 🗓\n• سعر : {offer['price']} 🏷\n\nهل تؤكد على تفعيل العرض؟",
            reply_markup=confirm_offer_keyboard(),
        )
        return

    if data.startswith("srv_"):
        service_key = data.replace("srv_", "")
        session["pending_action_type"] = "service"
        session["pending_service"] = service_key
        session["step"] = "confirming_action"
        await query.message.reply_text(
            "⚙️ لتنفيذ هذه الخدمة عبر البوت، اضغط تأكيد لإرسال رمز التحقق.",
            reply_markup=confirm_offer_keyboard(),
        )
        return

    if data == "confirm_action":
        phone = session.get("phone")
        if not phone:
            session["step"] = "waiting_phone"
            await query.message.reply_text("للبدء أرسل رقم هاتفك 📱")
            return

        if session.get("pending_action_type") == "offer" and user_id in user_last_use:
            elapsed = datetime.now() - user_last_use[user_id]
            if elapsed < timedelta(hours=24):
                remaining = timedelta(hours=24) - elapsed
                hours = remaining.seconds // 3600
                minutes = (remaining.seconds % 3600) // 60
                await query.message.reply_text(
                    f"❌ عليك الانتظار {hours} ساعة و {minutes} دقيقة قبل المحاولة مرة أخرى.",
                    reply_markup=main_menu_keyboard(),
                )
                return

        await query.message.reply_text("⏳ جاري إرسال رمز التحقق...")
        access_token = get_access_token(phone)
        if access_token and request_otp(access_token):
            session["access_token"] = access_token
            session["step"] = "waiting_otp"
            await query.message.reply_text(
                "تم إرسال الرمز بنجاح ✅\nيرجى نسخ أو كتابة الرمز المكون من 6 أرقام الذي تلقيته في رسالة 💬 على هاتفك 📱"
            )
        else:
            await query.message.reply_text(
                "❌ تعذر إرسال رمز التحقق حالياً. تأكد من الرقم أو إعدادات الخادم.",
                reply_markup=main_menu_keyboard(),
            )


def main():
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CallbackQueryHandler(handle_callback))
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info(f"✅ تم تشغيل {BOT_NAME} بنجاح...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
