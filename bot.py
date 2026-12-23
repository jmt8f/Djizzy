import smtplib
import threading
import time
from datetime import datetime, timedelta
from threading import Thread
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import telebot
from telebot import types
from telebot.apihelper import ApiTelegramException
from ratelimit import limits, sleep_and_retry

bot_token = '9038554834:AAHZk_DmNwSpEoAPsJET-n4G4GFPpp4-RXM'
bot = telebot.TeleBot(bot_token)

user_data = {}
pending_actions = {}
admin_id = '9136922044'
allowed_users = ['8499999936', admin_id]
subscription_data = {}

ONE_MINUTE = 60
MAX_MESSAGE_LENGTH = 4096

USAGE_GUIDE_TEXT = (
    "طريقة الاستعمال في Team Reports:\n\n"
    "1. أضف حسابات الإرسال عبر زر (إضافة حسابات الإرسال) بالصيغة: email:pass\n"
    "2. أضف إيميلات المستلمين عبر زر (إضافة إيميل المستلم)\n"
    "3. عيّن الموضوع والنص عبر زر (تعيين الموضوع والنص) بالصيغة: الموضوع:النص\n"
    "4. حدد الفاصل وعدد الرسائل عبر زر (تعيين الفاصل وعدد الرسائل) بالصيغة: الثواني:العدد\n"
    "5. اضغط (بدء الإرسال) للبدء، أو (إيقاف الإرسال) / الأمر /stop للإيقاف"
)

keyboard = telebot.types.InlineKeyboardMarkup(row_width=2)
btn_add_recipient = telebot.types.InlineKeyboardButton('إضافة إيميل المستلم', callback_data='add_recipient')
btn_add_sender = telebot.types.InlineKeyboardButton('إضافة حسابات الإرسال', callback_data='add_sender')
btn_set_subject_message = telebot.types.InlineKeyboardButton('تعيين الموضوع والنص', callback_data='set_subject_message')
btn_set_interval_message_count = telebot.types.InlineKeyboardButton('تعيين الفاصل وعدد الرسائل', callback_data='set_interval_message_count')
btn_start_sending = telebot.types.InlineKeyboardButton('بدء الإرسال', callback_data='start_sending')
btn_show_accounts = telebot.types.InlineKeyboardButton('عرض حساباتي', callback_data='show_accounts')
btn_show_all_info = telebot.types.InlineKeyboardButton('عرض جميع المعلومات', callback_data='show_all_info')
btn_clear_all_info = telebot.types.InlineKeyboardButton('مسح كل المعلومات', callback_data='clear_all_info')
btn_delete_email = telebot.types.InlineKeyboardButton('حذف حساب إرسال', callback_data='delete_email')
btn_stop_sending = telebot.types.InlineKeyboardButton('إيقاف الإرسال', callback_data='stop_sending')
btn_delete_klishes = telebot.types.InlineKeyboardButton('حذف المواضيع والنصوص', callback_data='delete_klishes')
btn_how_to_use = telebot.types.InlineKeyboardButton('طريقة الاستعمال', callback_data='how_to_use')

keyboard.add(btn_start_sending, btn_delete_klishes)
keyboard.add(btn_add_recipient, btn_add_sender)
keyboard.add(btn_set_subject_message, btn_set_interval_message_count)
keyboard.add(btn_show_all_info, btn_clear_all_info)
keyboard.add(btn_delete_email, btn_show_accounts)
keyboard.add(btn_stop_sending, btn_how_to_use)

admin_keyboard = telebot.types.InlineKeyboardMarkup(row_width=2)
btn_add_subscriber = telebot.types.InlineKeyboardButton('إضافة مستخدم', callback_data='add_subscriber')
btn_show_subscribers = telebot.types.InlineKeyboardButton('عرض المستخدمين', callback_data='show_subscribers')
btn_remove_subscriber = telebot.types.InlineKeyboardButton('حذف مستخدم', callback_data='remove_subscriber')
admin_keyboard.add(btn_add_subscriber, btn_show_subscribers, btn_remove_subscriber)

duration_keyboard = telebot.types.InlineKeyboardMarkup(row_width=2)
btn_one_day = telebot.types.InlineKeyboardButton('يوم واحد', callback_data='duration_1_day')
btn_one_week = telebot.types.InlineKeyboardButton('أسبوع واحد', callback_data='duration_1_week')
btn_one_month = telebot.types.InlineKeyboardButton('شهر واحد', callback_data='duration_1_month')
btn_one_year = telebot.types.InlineKeyboardButton('سنة واحدة', callback_data='duration_1_year')
duration_keyboard.add(btn_one_day, btn_one_week, btn_one_month, btn_one_year)


def is_authorized(user_id: str) -> bool:
    return user_id == admin_id or user_id in allowed_users


def add_user_to_data(user_id: str):
    if user_id not in user_data:
        user_data[user_id] = {
            'email_senders': [],
            'email_passwords': [],
            'recipients': [],
            'email_subjects': [],
            'email_messages': [],
            'interval_seconds': 0,
            'message_count': 0,
            'current_subject': '',
            'current_message': ''
        }


@bot.message_handler(commands=['start'])
def start(message):
    user_id = str(message.from_user.id)
    pending_actions.pop(user_id, None)
    if is_authorized(user_id):
        add_user_to_data(user_id)
        bot.reply_to(message, 'أهلاً بك في Team Reports', reply_markup=keyboard)
    else:
        bot.reply_to(message, 'أنت غير مشترك، تواصل مع @re_4_8')


@bot.message_handler(commands=['stop'])
def stop(message):
    user_id = str(message.from_user.id)
    user_info = user_data.get(user_id)
    if user_info:
        user_info['stop_sending'] = True
        bot.reply_to(message, 'تم إيقاف عملية الإرسال بنجاح!')
    else:
        bot.reply_to(message, 'لم تقم ببدء عملية الإرسال بعد.')


@bot.message_handler(commands=['admin'])
def show_admin_commands(message):
    if str(message.from_user.id) == admin_id:
        bot.send_message(message.chat.id, 'اختر الأمر الذي ترغب في تنفيذه:', reply_markup=admin_keyboard)
    else:
        bot.reply_to(message, 'هذا الأمر مخصص للمالك فقط.')


@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    user_id = str(call.from_user.id)
    add_user_to_data(user_id)

    if call.data == 'how_to_use':
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, USAGE_GUIDE_TEXT)
    elif call.data == 'add_recipient':
        pending_actions[user_id] = 'add_recipient'
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text="قم بإرسال إيميلات المستلمين بهذه الطريقة:\nemail@tele.com email2@tele.com"
        )
    elif call.data == 'add_sender':
        pending_actions[user_id] = 'add_sender'
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text="قم بإرسال حسابات الإرسال بهذه الطريقة:\nemail1:pass1\nemail2:pass2"
        )
    elif call.data == 'set_subject_message':
        pending_actions[user_id] = 'set_subject_message'
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text='الرجاء إرسال الموضوع والنص بهذه الطريقة: الموضوع:النص'
        )
    elif call.data == 'set_interval_message_count':
        pending_actions[user_id] = 'set_interval_message_count'
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text='الرجاء إرسال الفاصل الزمني بالثواني وعدد الرسائل بهذه الطريقة: الثواني:عدد الرسائل'
        )
    elif call.data == 'start_sending':
        pending_actions.pop(user_id, None)
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text='جارٍ بدء إرسال الرسائل...'
        )
        start_sending(user_id)
    elif call.data == 'show_accounts':
        show_accounts(call.message, user_id)
    elif call.data == 'show_all_info':
        show_all_info(call.message, user_id)
    elif call.data == 'clear_all_info':
        pending_actions.pop(user_id, None)
        clear_all_info(user_id)
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text='تم مسح جميع المعلومات بنجاح!'
        )
    elif call.data == 'delete_email':
        pending_actions[user_id] = 'delete_email'
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text='الرجاء إرسال رقم الحساب الذي ترغب في حذفه.'
        )
    elif call.data == 'stop_sending':
        stop_sending_callback(call)
    elif call.data == 'add_subscriber' and user_id == admin_id:
        pending_actions[user_id] = 'add_subscriber'
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text='الرجاء إرسال ID الشخص الذي تريد إضافته'
        )
    elif call.data == 'show_subscribers' and user_id == admin_id:
        show_subscribers(call.message)
    elif call.data == 'remove_subscriber' and user_id == admin_id:
        pending_actions[user_id] = 'remove_subscriber'
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text='الرجاء إرسال ID الشخص الذي تريد حذفه'
        )
    elif call.data.startswith('duration_') and user_id == admin_id:
        handle_subscription_duration(call, admin_id, call.data)
    elif call.data == 'add_more_subject_message':
        add_more_subject_message(call)
    elif call.data == 'finish_subject_message':
        finish_subject_message(call)
    elif call.data == 'delete_klishes':
        delete_klishes(call.message, user_id)


@bot.message_handler(func=lambda message: str(message.from_user.id) in pending_actions and message.text and not message.text.startswith('/'))
def handle_pending_input(message):
    user_id = str(message.from_user.id)
    action = pending_actions.pop(user_id, None)
    add_user_to_data(user_id)

    if action == 'add_recipient':
        add_recipient(message, user_id)
    elif action == 'add_sender':
        add_sender(message, user_id)
    elif action == 'set_subject_message':
        set_subject_message(message, user_id)
    elif action == 'set_recipient_email':
        set_recipient_email(message, user_id)
    elif action == 'set_interval_message_count':
        set_interval_message_count(message, user_id)
    elif action == 'delete_email':
        delete_email(message, user_id)
    elif action == 'add_subscriber' and user_id == admin_id:
        add_subscriber(message)
    elif action == 'remove_subscriber' and user_id == admin_id:
        remove_subscriber(message)


def add_recipient(message, user_id):
    recipients = message.text.split()
    if recipients:
        user_data[user_id]['recipients'].clear()
        user_data[user_id]['recipients'].extend(recipients)
        bot.reply_to(message, 'تمت إضافة الحسابات المستلمة بنجاح!')
    else:
        bot.reply_to(message, 'خطأ في إضافة الحسابات المستلمة. الرجاء المحاولة مرة أخرى.')


def add_sender(message, user_id):
    email_password_pairs = message.text.strip().splitlines()
    success_count = 0
    failure_count = 0

    for pair in email_password_pairs:
        pair = pair.strip()
        if not pair:
            continue
        sender_email_password = pair.split(':', 1)
        if len(sender_email_password) == 2:
            sender_email = sender_email_password[0].strip()
            sender_password = sender_email_password[1].strip()
            if sender_email and sender_password:
                user_data[user_id]['email_senders'].append(sender_email)
                user_data[user_id]['email_passwords'].append(sender_password)
                success_count += 1
            else:
                failure_count += 1
        else:
            failure_count += 1

    if success_count > 0:
        bot.reply_to(message, f'تمت إضافة {success_count} حساب مرسل بنجاح!')
    if failure_count > 0:
        bot.reply_to(message, f'حدث خطأ في إضافة {failure_count} حساب مرسل. الرجاء التحقق من الصيغة الصحيحة (Email:pass).')


def set_subject_message(message, user_id):
    try:
        subject, email_message = message.text.split(':', 1)
        user_data[user_id]['current_subject'] = subject.strip()
        user_data[user_id]['current_message'] = email_message.strip()
        pending_actions[user_id] = 'set_recipient_email'

        bot.reply_to(message, 'تم تعيين الموضوع والنص بنجاح! الآن، الرجاء إرسال إيميل المستلم لهذا الإدخال.')
    except ValueError:
        bot.reply_to(message, 'خطأ في الصيغة. الرجاء إرسال الموضوع والنص بهذه الطريقة: الموضوع:النص')


def set_recipient_email(message, user_id):
    if len(user_data[user_id]['email_subjects']) >= 5:
        bot.reply_to(message, 'لا يمكن إضافة أكثر من 5 مواضيع ونصوص.')
        return

    recipient_email = message.text.strip()
    user_data[user_id]['email_subjects'].append(user_data[user_id]['current_subject'])
    user_data[user_id]['email_messages'].append(user_data[user_id]['current_message'])
    user_data[user_id]['recipients'].append(recipient_email)

    yes_no_keyboard = types.InlineKeyboardMarkup(row_width=2)
    yes_button = types.InlineKeyboardButton(text="نعم", callback_data='add_more_subject_message')
    no_button = types.InlineKeyboardButton(text="لا", callback_data='finish_subject_message')
    yes_no_keyboard.add(yes_button, no_button)

    bot.reply_to(message, 'تم تعيين إيميل المستلم بنجاح! هل تريد إضافة موضوع ونص آخر؟', reply_markup=yes_no_keyboard)


def add_more_subject_message(call):
    user_id = str(call.from_user.id)
    add_user_to_data(user_id)
    bot.answer_callback_query(call.id)

    if len(user_data[user_id]['email_subjects']) >= 5:
        bot.send_message(call.message.chat.id, 'لا يمكن إضافة أكثر من 5 مواضيع ونصوص.')
    else:
        pending_actions[user_id] = 'set_subject_message'
        bot.send_message(call.message.chat.id, 'الرجاء إرسال الموضوع والنص بالطريقة التالية: الموضوع:النص')


def finish_subject_message(call):
    user_id = str(call.from_user.id)
    add_user_to_data(user_id)
    bot.answer_callback_query(call.id, "تم إنهاء تعيين المواضيع والنصوص.")
    show_all_info(call.message, user_id)


def set_interval_message_count(message, user_id):
    try:
        interval_seconds, message_count = message.text.split(':', 1)
        user_data[user_id]['interval_seconds'] = int(interval_seconds.strip())
        user_data[user_id]['message_count'] = int(message_count.strip())
        bot.reply_to(message, 'تم تعيين الفاصل الزمني وعدد الرسائل بنجاح!')
        try:
            bot.delete_message(chat_id=message.chat.id, message_id=message.message_id)
        except ApiTelegramException:
            pass
    except ValueError:
        bot.reply_to(message, 'خطأ في الصيغة. الرجاء إرسال الفاصل الزمني وعدد الرسائل بهذه الطريقة: الثواني:عدد الرسائل')


def delete_email(message, user_id):
    try:
        index = int(message.text.strip()) - 1
        if 0 <= index < len(user_data[user_id]['email_senders']):
            del user_data[user_id]['email_senders'][index]
            del user_data[user_id]['email_passwords'][index]
            bot.reply_to(message, 'تم حذف البريد الإلكتروني بنجاح!')
        else:
            bot.reply_to(message, 'خطأ في حذف البريد الإلكتروني. الرجاء المحاولة مرة أخرى.')
    except ValueError:
        bot.reply_to(message, 'خطأ في التحويل إلى رقم. يرجى إدخال رقم صحيح لحذف البريد الإلكتروني.')


@sleep_and_retry
@limits(calls=60, period=ONE_MINUTE)
def send_limited_message(*args, **kwargs):
    return bot.send_message(*args, **kwargs)


@sleep_and_retry
@limits(calls=60, period=ONE_MINUTE)
def edit_limited_message_text(*args, **kwargs):
    return bot.edit_message_text(*args, **kwargs)


def send_email(sender_email, sender_password, recipient, subject, message):
    msg = MIMEMultipart()
    msg['From'] = sender_email
    msg['To'] = recipient
    msg['Subject'] = subject
    msg.attach(MIMEText(message, 'plain'))
    msg.add_header('User-Agent', 'iPhone Mail (14F5089a)')

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Error sending email from {sender_email} to {recipient}: {str(e)}")
        return False


def send_emails(user_id, user_info):
    success_count = 0
    error_count = 0
    blocked_senders = set()
    messages_sent = 0

    total_messages = user_info['message_count']
    klishes_subjects = list(zip(user_info['email_subjects'], user_info['email_messages'], user_info['recipients']))
    if not klishes_subjects:
        send_limited_message(user_id, 'لا توجد بيانات مكتملة للإرسال.')
        return

    klisha_sent_counts = {index: 0 for index in range(len(klishes_subjects))}

    initial_message = (
        "بدأت عملية الإرسال..\n"
        "أرسل /stop للإيقاف"
    )

    status_keyboard = types.InlineKeyboardMarkup(row_width=2)
    stop_button = types.InlineKeyboardButton(text="إيقاف الإرسال", callback_data='stop_sending')
    status_keyboard.add(stop_button)

    sent_message = send_limited_message(user_id, initial_message, reply_markup=status_keyboard)
    prev_message_id = sent_message.message_id

    while messages_sent < total_messages:
        if len(blocked_senders) == len(user_info['email_senders']):
            final_message = (
                f"تم الانتهاء.\n"
                f"تم إرسال: {success_count}\n"
                f"فشل أثناء الإرسال: {error_count}\n"
                "جميع حسابات الإرسال متوقفة أو محظورة."
            )
            edit_limited_message_text(chat_id=user_id, message_id=prev_message_id, text=final_message)
            return

        for sender, password in zip(user_info['email_senders'], user_info['email_passwords']):
            if sender in blocked_senders:
                continue

            try:
                if user_info.get('stop_sending'):
                    del user_info['stop_sending']
                    final_message = (
                        f"تم إيقاف عملية الإرسال.\n"
                        f"تم إرسال: {success_count}\n"
                        f"فشل أثناء الإرسال: {error_count}\n"
                    )
                    send_limited_message(user_id, final_message)
                    return

                subject_index = messages_sent % len(klishes_subjects)
                subject, message, recipient_email = klishes_subjects[subject_index]

                if send_email(sender, password, recipient_email, subject, message):
                    success_count += 1
                    messages_sent += 1
                    klisha_sent_counts[subject_index] += 1
                else:
                    error_count += 1
                    blocked_senders.add(sender)
                    send_limited_message(user_id, f'الحساب {sender} تعذر الإرسال منه، تم التوقف عن استخدامه.')

                if messages_sent >= total_messages:
                    break

            except Exception as e:
                error_count += 1
                blocked_senders.add(sender)
                send_limited_message(user_id, f'الحساب {sender} واجه خطأ: {str(e)}، تم التوقف عن استخدامه.')

            remaining_messages = total_messages - messages_sent

            live_keyboard = types.InlineKeyboardMarkup(row_width=2)
            sent_button = types.InlineKeyboardButton(text=f"تم إرسال: {success_count}", callback_data='noop')
            error_button = types.InlineKeyboardButton(text=f"فشل: {error_count}", callback_data='noop')
            remaining_button = types.InlineKeyboardButton(text=f"المتبقي: {remaining_messages}", callback_data='noop')
            stop_btn = types.InlineKeyboardButton(text="إيقاف الإرسال", callback_data='stop_sending')
            live_keyboard.add(sent_button, error_button, remaining_button, stop_btn)

            for index, count in klisha_sent_counts.items():
                klishe_button = types.InlineKeyboardButton(text=f"إدخال {index + 1}: {count}", callback_data='noop')
                live_keyboard.add(klishe_button)

            status_message = (
                "جاري التنفيذ...\n"
                "أرسل /stop للإيقاف"
            )
            try:
                edit_limited_message_text(chat_id=user_id, message_id=prev_message_id, text=status_message, reply_markup=live_keyboard)
            except ApiTelegramException as e:
                if e.result.status_code == 429:
                    retry_after = int(e.result.json()['parameters']['retry_after'])
                    time.sleep(retry_after)
                    edit_limited_message_text(chat_id=user_id, message_id=prev_message_id, text=status_message, reply_markup=live_keyboard)

        if messages_sent < total_messages:
            time.sleep(user_info['interval_seconds'])

    final_message = (
        f"تم الانتهاء.\n"
        f"تم إرسال: {success_count}\n"
        f"فشل أثناء الإرسال: {error_count}\n"
    )
    edit_limited_message_text(chat_id=user_id, message_id=prev_message_id, text=final_message)


@bot.callback_query_handler(func=lambda call: call.data == 'stop_sending')
def stop_sending_callback(call):
    user_id = str(call.from_user.id)
    add_user_to_data(user_id)
    user_data[user_id]['stop_sending'] = True
    bot.answer_callback_query(call.id, "تم إيقاف الإرسال.")


def start_sending(user_id):
    user_info = user_data[user_id]
    if len(user_info['recipients']) == 0:
        send_limited_message(user_id, 'لا يوجد حسابات مستلمة. الرجاء إضافة حساب مستلم أولاً.')
        return

    if len(user_info['email_senders']) == 0:
        send_limited_message(user_id, 'لا يوجد حسابات مرسلة. الرجاء إضافة حساب مرسل أولاً.')
        return

    if len(user_info['email_subjects']) == 0 or len(user_info['email_messages']) == 0:
        send_limited_message(user_id, 'لم يتم تعيين المواضيع أو النصوص. الرجاء تعيينها أولاً.')
        return

    if user_info['message_count'] == 0:
        send_limited_message(user_id, 'لم يتم تعيين عدد الرسائل. الرجاء تعيين عدد الرسائل أولاً.')
        return

    sending_thread = threading.Thread(target=send_emails, args=(user_id, user_info), daemon=True)
    sending_thread.start()


def show_accounts(message, user_id):
    user_info = user_data[user_id]
    if len(user_info['email_senders']) == 0:
        bot.edit_message_text(chat_id=message.chat.id, message_id=message.message_id, text='لم يتم إضافة أي حسابات مرسلة حتى الآن.')
    else:
        accounts = [f'حساب رقم {i + 1}: {sender}' for i, sender in enumerate(user_info['email_senders'])]
        full_message = '\n'.join(accounts)

        if len(full_message) > MAX_MESSAGE_LENGTH:
            chunks = [full_message[i:i + MAX_MESSAGE_LENGTH] for i in range(0, len(full_message), MAX_MESSAGE_LENGTH)]
            for chunk in chunks:
                bot.send_message(chat_id=message.chat.id, text=chunk)
        else:
            bot.edit_message_text(chat_id=message.chat.id, message_id=message.message_id, text=full_message)


def show_all_info(message, user_id):
    user_info = user_data[user_id]
    info_message = "إيميلات المستلمين:\n"
    for i, recipient in enumerate(user_info['recipients']):
        info_message += f"مستلم {i + 1}: {recipient}\n"
    info_message += "\nالمواضيع والنصوص:\n\n"
    for i, (subject, msg) in enumerate(zip(user_info['email_subjects'], user_info['email_messages'])):
        info_message += f"الموضوع {i + 1}: {subject}\nالنص {i + 1}: {msg}\n\n"
    info_message += f"الفاصل الزمني: {user_info['interval_seconds']} ثانية\n\n"
    info_message += f"عدد الرسائل: {user_info['message_count']}\n"

    if len(info_message) > MAX_MESSAGE_LENGTH:
        parts = [info_message[i:i + MAX_MESSAGE_LENGTH] for i in range(0, len(info_message), MAX_MESSAGE_LENGTH)]
        for part in parts:
            bot.send_message(message.chat.id, part)
    else:
        bot.send_message(message.chat.id, info_message)


def clear_all_info(user_id):
    user_data[user_id] = {
        'email_senders': [],
        'email_passwords': [],
        'recipients': [],
        'email_subjects': [],
        'email_messages': [],
        'interval_seconds': 0,
        'message_count': 0,
        'current_subject': '',
        'current_message': ''
    }


def delete_klishes(message, user_id):
    user_data[user_id]['email_subjects'].clear()
    user_data[user_id]['email_messages'].clear()
    user_data[user_id]['recipients'].clear()
    bot.edit_message_text(
        chat_id=message.chat.id,
        message_id=message.message_id,
        text='تم حذف جميع المواضيع والنصوص وإيميلات المستلمين بنجاح!'
    )


def add_subscriber(message):
    new_user_id = message.text.strip()
    bot.reply_to(message, 'اختر مدة الإضافة', reply_markup=duration_keyboard)
    subscription_data['temp_user_id'] = new_user_id


def handle_subscription_duration(call, target_admin_id, duration):
    temp_user_id = subscription_data.get('temp_user_id')
    if not temp_user_id:
        bot.send_message(target_admin_id, 'لم يتم العثور على المستخدم. الرجاء المحاولة مرة أخرى.')
        return

    duration_map = {
        'duration_1_day': timedelta(days=1),
        'duration_1_week': timedelta(weeks=1),
        'duration_1_month': timedelta(days=30),
        'duration_1_year': timedelta(days=365)
    }
    duration_timedelta = duration_map.get(duration)
    if not duration_timedelta:
        bot.send_message(target_admin_id, 'مدة غير صالحة. الرجاء المحاولة مرة أخرى.')
        return

    expiration_date = datetime.now() + duration_timedelta
    if temp_user_id not in allowed_users:
        allowed_users.append(temp_user_id)
    subscription_data[temp_user_id] = expiration_date
    bot.send_message(target_admin_id, f'تم إضافة المستخدم {temp_user_id} بنجاح لمدة {duration_timedelta.days} يوم.')

    Thread(target=remove_user_after_duration, args=(temp_user_id, duration_timedelta)).start()


def remove_user_after_duration(user_id, duration):
    time.sleep(duration.total_seconds())
    if user_id != admin_id and user_id in allowed_users:
        allowed_users.remove(user_id)
        subscription_data.pop(user_id, None)
        bot.send_message(admin_id, f'تمت إزالة المستخدم {user_id} بعد انتهاء المدة.')


def show_subscribers(message):
    if not subscription_data:
        bot.reply_to(message, 'لا يوجد مستخدمون مضافون حاليًا.')
        return

    subscribers_info = []
    for user_id, expiration_date in subscription_data.items():
        if user_id != 'temp_user_id':
            subscribers_info.append(f'ID: {user_id}, ينتهي في: {expiration_date}')

    if not subscribers_info:
        bot.reply_to(message, 'لا يوجد مستخدمون مضافون حاليًا.')
        return

    bot.reply_to(message, '\n'.join(subscribers_info))


def remove_subscriber(message):
    user_id = message.text.strip()
    if user_id == admin_id:
        bot.reply_to(message, 'لا يمكن حذف حساب المالك.')
        return
    if user_id in allowed_users:
        allowed_users.remove(user_id)
        subscription_data.pop(user_id, None)
        bot.reply_to(message, f'تم حذف المستخدم {user_id} بنجاح.')
    else:
        bot.reply_to(message, 'المستخدم غير موجود في القائمة.')


bot.infinity_polling(skip_pending=True)
