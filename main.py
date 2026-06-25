import os
import sys
import psycopg2
import logging
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters

# --- 1. CONFIGURATION ---
TOKEN = "8916637654:AAHndw9p-NYxW-VYFNEUGfFx-PyZp8qmjjQ"  # Your token from @BotFather
ADMIN_CONTACT = "@climbtogether21"   # Your username for details and payouts
REFERRAL_BONUS_ETB = 20              # Reward earned AFTER 5 tasks are completed
ADMIN_ID = 7730078156                # Your personal Telegram User ID for admin commands

BASE_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
IMAGE_PATH = os.path.join(BASE_DIR, "logo.jpg")

# Setting up global logger cleanly at the top
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', 
    level=logging.INFO
)
logger = logging.getLogger(__name__)

REQUIRED_CHANNELS = [
    {"name_am": "የኦንላይን ስራ ቻናል", "name_en": "online work Channel", "url": "https://t.me/climbenergeticsbroadchance", "chat_id": "@climbenergeticsbroadchance"},
    {"name_am": "የዲጅታል ኮርስ ቻናል", "name_en": "Digital course Channel", "url": "https://t.me/synergyacademy21", "chat_id": "@synergyacademy21"},
    {"name_am": "አጋር ቦት", "name_en": "Partner Bot", "url": "https://t.me/argo?start=g_0YPI3QGRE"} # Option 1: Skips bot api tracking check
]

# --- 2. DATABASE ARCHITECTURE ---
DATABASE_URL = "postgresql://postgres.wduxwdksyavdadhvcqsc:Ab1216@gekeme@aws-0-eu-west-1.pooler.supabase.com:6543/postgres?pgbouncer=true"

def get_db_connection():
    # This creates a connection to your cloud database
    return psycopg2.connect(DATABASE_URL)

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    # PostgreSQL uses different syntax for creating tables
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
                        user_id BIGINT PRIMARY KEY,
                        username TEXT,
                        lang TEXT DEFAULT 'am',
                        balance INTEGER DEFAULT 0,
                        pending_balance INTEGER DEFAULT 0,
                        referred_by BIGINT DEFAULT NULL
                    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS user_tasks (
                        user_id BIGINT,
                        task_type TEXT,
                        status TEXT
                    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS referral_rewards (
                        referrer_id BIGINT,
                        referred_id BIGINT,
                        rewarded INTEGER DEFAULT 0,
                        PRIMARY KEY (referrer_id, referred_id)
                    )''')
    conn.commit()
    cursor.close()
    conn.close()

# --- 3. DYNAMIC STRINGS ---
STRINGS = {
    "am": {
        "welcome": (
            "👋 Welcome to SynergyTask Bot\n"
            "Get Paid for Simple Tasks!\n\n"
            "Earn 20 ETB – 30 ETB for each complete task.\n\n"
            "👤 We give Email details.\n"
            "📋 You copy it\n"
            "🏁 Complete the task\n"
            "💵 Get paid\n\n"
            "Fast. Easy. Profitable.\n\n"
            "━━━━━━━━━━━━━━━━━\n"
            "ገንዘብ ማግኘት ለመጀመር በመጀመሪያ ከታች ያሉትን ቻናሎች እና ቦት ይቀላቀሉ። ከዚያ 'ማረጋገጫ ✅' የሚለውን ይጫኑ "
        ),
        "verify_btn": "ማረጋገጫ ✅",
        "balance_btn": "የእኔ ሂሳብ 💰",
        "lang_btn": "Change to English 🇺🇸",
        "not_joined": "❌ እባክዎ መጀመሪያ ሁሉንም ቻናሎች ይቀላቀሉ!",
        "task_body": (
            f"📋 *የስራ መመሪያ:*\n\n"
            f"1️⃣ በመጀመሪያ የስራ መረጃዎችን/ዝርዝሮችን ለመቀበል ለዋናው አድሚን መልዕክት ይላኩ:\n👉 {ADMIN_CONTACT}\n"
            f"2️⃣ በተሰጠዎት መረጃ መሰረት አዲስ የጂሜይል (Gmail) አካውንት ይክፈቱ \n"
            f"3️⃣ አካውንቱን ሲከፍቱ ስልክ ቁጥር ሳይጠይቅዎት (Skip በማድረግ) ያጠናቅቁ \n\n"
            f"💰 *የክፍያ ተመኖች:*\n"
            f"🔹 5 የጂሜይል አካውንት ማጠናቀቅ =  *130 ብር*\n"
            f"🔸 10 የጂሜይል አካውንት ማጠናቀቅ = *300 ብር*\n\n"
            f"📌 *ስራውን አስረክቦ ክፍያ ለመቀበል:*\n"
            f"የተፈጠሩትን አካውንቶች ለዋናው አድሚን ይላኩ::\n\n"
            f"🔥 *ማሳሰቢያ:* የእርስዎን ሪፈራል ሊንክ ተጠቅሞ አዲስ ሰው ቦቱን ሲቀላቀል *{REFERRAL_BONUS_ETB} ብር* በጠባቂ (Pending) ላይ ይቀመጣል። ሪፈራልዎ 5 የጂሜይል ስራዎችን ሲያጠናቅቅ ሙሉ በሙሉ ወደ ዋና ሂሳብዎ ይተላለፋል!"
        ),
        "account_view": (
            "👤 *የአካውንት መረጃ:*\n\n"
            "💰 ሊወጣ የሚችል ቀሪ ሂሳብ: *{bal} Birr*\n"
            "⏳ በጠባቂነት ላይ ያለ (Pending): *{pending} Birr*\n"
            "👥 የጋበዟቸው ሰዎች ብዛት: *{count} ሪፈራሎች*\n\n"
            "📌 *ማስታወሻ:* ክፍያ ለመጠየቅ እና ገንዘብዎን ለመቀበል አድሚኑን በውስጥ መስመር ያነጋግሩ \n\n"
            "🔗 የእርስዎ የሪፈራል ሊንክ:\n{link}"
        )
    },
    "en": {
        "welcome": (
            "👋 Welcome to SynergyTask Bot\n"
            "Get Paid for Simple Tasks!\n\n"
            "Earn 20 ETB – 30 ETB for each complete task.\n\n"
            "👤 We give Email details.\n"
            "📋 You copy it\n"
            "🏁 Complete the task\n"
            "💵 Get paid\n\n"
            "Fast. Easy. Profitable.\n\n"
            "━━━━━━━━━━━━━━━━━\n"
            "To start earning money, please join the channels and bot listed below. Then click 'Verify ✅'."
        ),
        "verify_btn": "Verify ✅",
        "balance_btn": "My Account 💰",
        "lang_btn": "ወደ አማርኛ ይቀይሩ 🇪🇹",
        "not_joined": "❌ Please join all channels first before verifying!",
        "task_body": (
            f"📋 *Task Instructions:*\n\n"
            f"1️⃣ Message admin to receive email setup details:\n👉 {ADMIN_CONTACT}\n"
            f"2️⃣ Create new Gmail accounts based on instructions.\n"
            f"3️⃣ Set it up skipping phone verification.\n\n"
            f"💰 *Milestone Payouts:*\n🔹 5 Gmail Accounts = *130 Birr*\n🔸 10 Gmail Accounts = *300 Birr*\n\n"
            f"🔥 *Bonus:* Get *{REFERRAL_BONUS_ETB} Birr* Pending balance when someone joins. It instantly converts to your main balance when they finish 5 Gmail account tasks!"
        ),
        "account_view": (
            "👤 *Account Status:*\n\n"
            "💰 Available Balance: *{bal} Birr*\n"
            "⏳ Pending Balance: *{pending} Birr*\n"
            "👥 Total Invited: *{count} referrals*\n\n"
            "📌 *Note:* Contact the admin in chat to request your cashout payout manually.\n\n"
            "🔗 Your Referral Link:\n{link}"
        )
    }
}

# --- Helper function for join check ---
async def is_user_subscribed(user_id, context):
    for channel in REQUIRED_CHANNELS:
        if "chat_id" not in channel:
            continue
        try:
            member = await context.bot.get_chat_member(chat_id=channel["chat_id"], user_id=user_id)
            if member.status not in ['member', 'administrator', 'creator']:
                return False
        except Exception as e:
            print(f"❌ Error checking channel {channel['chat_id']}: {e}")
            return False
    return True

# --- REWARD ENGINE CORE ---
async def check_referral_reward(referred_user_id, context):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT referred_by FROM users WHERE user_id = %s", (referred_user_id,))
    row = cursor.fetchone()
    if not row or not row[0]:
        conn.close()
        return

    referrer_id = row[0]
    
    cursor.execute("SELECT COUNT(*) FROM user_tasks WHERE user_id = %s AND task_type = 'gmail' AND status = 'completed'", (referred_user_id,))
    gmail_count = cursor.fetchone()[0]
    
    if gmail_count >= 5:
        cursor.execute("SELECT rewarded FROM referral_rewards WHERE referrer_id = %s AND referred_id = %s", (referrer_id, referred_user_id))
        reward_status = cursor.fetchone()
        
        if not reward_status or reward_status[0] == 0:
            cursor.execute("INSERT INTO referral_rewards (referrer_id, referred_id, rewarded) VALUES (%s, %s, 1)", (referrer_id, referred_user_id))
            cursor.execute("UPDATE users SET balance = balance + %s, pending_balance = pending_balance - %s WHERE user_id = %s", (REFERRAL_BONUS_ETB, REFERRAL_BONUS_ETB, referrer_id))
            conn.commit()
            
            try:
                await context.bot.send_message(
                    chat_id=referrer_id, 
                    text=f"🎉 Success! Your referral ({referred_user_id}) completed 5 tasks. {REFERRAL_BONUS_ETB} Birr has moved from your Pending Balance to your Available Balance!"
                )
            except Exception:
                pass
    conn.close()

# --- 4. ENGINE CORE HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    username = update.effective_user.username or "User"
    
    referrer_id = None
    if context.args and context.args[0].isdigit():
        possible_referrer = int(context.args[0])
        if possible_referrer != uid:
            referrer_id = possible_referrer

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT lang FROM users WHERE user_id = %s", (uid,))
    row = cursor.fetchone()
    
    if not row:
        cursor.execute("INSERT INTO users (user_id, username, referred_by) VALUES (%s, %s, %s)", (uid, username, referrer_id))
        if referrer_id:
            cursor.execute("UPDATE users SET pending_balance = pending_balance + %s WHERE user_id = %s", (REFERRAL_BONUS_ETB, referrer_id))
        conn.commit()
        lang = "am"
    else:
        lang = row[0]
    conn.close()
    
    txt = STRINGS[lang]
    
    keyboard = []
    for channel in REQUIRED_CHANNELS:
        button_name = channel["name_am"] if lang == "am" else channel["name_en"]
        keyboard.append([InlineKeyboardButton(f"🔗 {button_name}", url=channel["url"])])
    
    keyboard.append([InlineKeyboardButton(txt["verify_btn"], callback_data="check_verification")])
    keyboard.append([InlineKeyboardButton(txt["balance_btn"], callback_data="view_balance"),
                      InlineKeyboardButton(txt["lang_btn"], callback_data="toggle_language")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.message:
        if os.path.exists(IMAGE_PATH):
            with open(IMAGE_PATH, 'rb') as photo:
                await update.message.reply_photo(photo=photo, caption=txt["welcome"], reply_markup=reply_markup)
        else:
            await update.message.reply_text(txt["welcome"], reply_markup=reply_markup)
    else:
        await update.callback_query.edit_message_caption(caption=txt["welcome"], reply_markup=reply_markup)

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id
    bot_name = context.bot.username
    await query.answer()

    conn = get_db_connection()
    cursor = conn.cursor()
    
    # --- INTERACTIVE ADMIN CALLBACK HANDLERS ---
    if query.data.startswith("admin_"):
        if uid != ADMIN_ID:
            await query.answer("❌ Access denied.", show_alert=True)
            conn.close()
            return

        if query.data == "admin_close":
            await query.message.delete()
            conn.close()
            return

        if query.data == "admin_metrics":
            cursor.execute("SELECT COUNT(*), SUM(balance), SUM(pending_balance) FROM users")
            total_users, total_bal, total_pending = cursor.fetchone()
            total_bal = total_bal or 0
            total_pending = total_pending or 0
            
            cursor.execute("SELECT COUNT(*) FROM user_tasks WHERE task_type='gmail' AND status='completed'")
            total_tasks = cursor.fetchone()[0]
            conn.close()

            stats_msg = (
                f"📊 **SYSTEM METRICS REPORT**\n"
                f"━━━━━━━━━━━━━━━━━━━━━\n"
                f"👥 Total Members: `{total_users}`\n"
                f"✅ Verified Gmail Tasks: `{total_tasks}`\n"
                f"💰 Total Main Wallet Liability: `{total_bal} Birr`\n"
                f"⏳ Total Escrow/Pending Liability: `{total_pending} Birr`"
            )
            await query.message.reply_text(stats_msg, parse_mode="Markdown")
            return

        if query.data == "admin_alert_prompt":
            await query.message.reply_text("📢 Please type your announcement text below. Every registered user will receive it instantly:")
            
            handler = MessageHandler(filters.TEXT & ~filters.COMMAND, send_broadcast_message)
            context.application.add_handler(handler)
            context.user_data["broadcast_handler"] = handler
            conn.close()
            return

    # Standard User Session Selector
    cursor.execute("SELECT lang, balance, pending_balance FROM users WHERE user_id = %s", (uid,))
    user_data = cursor.fetchone()
    
    if not user_data:
        conn.close()
        return
        
    lang, balance, pending_balance = user_data

    if query.data == "toggle_language":
        new_lang = "en" if lang == "am" else "am"
        cursor.execute("UPDATE users SET lang = %s WHERE user_id = %s", (new_lang, uid))
        conn.commit()
        conn.close()
        await start(update, context)
        return

    # Check Channel verification for core choices
    if query.data in ["view_balance", "check_verification"]:
        subscribed = await is_user_subscribed(uid, context)
        if not subscribed:
            conn.close()
            await query.answer(text=STRINGS[lang]["not_joined"], show_alert=True)
            return

    if query.data == "view_balance":
        cursor.execute("SELECT COUNT(*) FROM users WHERE referred_by = %s", (uid,))
        ref_count = cursor.fetchone()[0]
        
        ref_link = f"https://t.me/{bot_name}?start={uid}"
        txt = STRINGS[lang]["account_view"].format(bal=balance, pending=pending_balance, count=ref_count, link=ref_link)
        back_btn = [[InlineKeyboardButton("⬅️ Back / ተመለስ", callback_data="toggle_language")]]
        conn.close()
        await query.edit_message_caption(caption=txt, reply_markup=InlineKeyboardMarkup(back_btn))
        return

    if query.data == "check_verification":
        txt = STRINGS[lang]
        back_btn = [[InlineKeyboardButton("⬅️ Back / ተመለስ", callback_data="toggle_language")]]
        conn.close()
        await query.edit_message_caption(caption=txt["task_body"], reply_markup=InlineKeyboardMarkup(back_btn))
        return
    
# --- 5. ADMIN CONTROL PANEL HANDLERS ---
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sends an interactive panel allowing the admin to view stats or trigger broadcasts."""
    if update.effective_user.id != ADMIN_ID:
        return

    keyboard = [
        [
            InlineKeyboardButton("📊 System Stats", callback_data="admin_metrics"),
            InlineKeyboardButton("📢 Global Broadcast", callback_data="admin_alert_prompt")
        ],
        [InlineKeyboardButton("❌ Close Menu", callback_data="admin_close")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "⚙️ **SynergyTask Admin Control Center**\n"
        "Select an action below to manage your ecosystem:",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def user_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
        
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("❌ Usage: /userinfo <user_id>")
        return
        
    target_uid = int(context.args[0])
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT username, balance, pending_balance, lang, referred_by FROM users WHERE user_id = %s", (target_uid,))
    user_data = cursor.fetchone()
    
    if not user_data:
        conn.close()
        await update.message.reply_text("❌ User not found in database.")
        return
        
    username, balance, pending, lang, ref_by = user_data
    cursor.execute("SELECT COUNT(*) FROM users WHERE referred_by = %s", (target_uid,))
    total_referrals = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM user_tasks WHERE user_id = %s AND task_type = 'gmail' AND status = 'completed'", (target_uid,))
    completed_tasks = cursor.fetchone()[0]
    
    conn.close()
    
    audit_report = (
        f"🔍 **AUDIT REPORT FOR USER: {target_uid}**\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"👤 Username: @{username}\n"
        f"🌐 Selected Language: {lang.upper()}\n"
        f"💵 Available Balance: **{balance} Birr**\n"
        f"⏳ Pending Balance: **{pending} Birr**\n"
        f"👥 Total Invited: **{total_referrals} users**\n"
        f"✅ Valid Completed Tasks: **{completed_tasks}**\n"
        f"🔗 Referred By User ID: `{ref_by}`"
    )
    await update.message.reply_text(audit_report, parse_mode="Markdown")

async def send_broadcast_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Listens for the next raw text text string entry from the administrator and pushes it globally."""
    if update.effective_user.id != ADMIN_ID:
        return
        
    broadcast_text = update.message.text
    if broadcast_text.startswith('/'):
        await update.message.reply_text("❌ Broadcast cancelled. You sent a command instead.")
        return

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()
    conn.close()

    await update.message.reply_text(f"🚀 Starting broadcast to {len(users)} users. Please wait...")
    
    success_count = 0
    for user in users:
        try:
            await context.bot.send_message(chat_id=user[0], text=broadcast_text)
            success_count += 1
        except Exception:
            continue

    await update.message.reply_text(f"✅ Broadcast finished. Successfully delivered to {success_count} users.")
    context.application.remove_handler(context.user_data.get("broadcast_handler"))

async def approve_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles manual task approval from the admin panel."""
    query = update.callback_query
    
    if query:
        await query.answer()
        user = query.from_user
        message = query.message
    else:
        user = update.effective_user
        message = update.message

    # Strict Admin Security Check
    if user.id != ADMIN_ID:
        await message.reply_text("❌ Unauthorized: This command is restricted to the administrator.")
        return

    # Basic instruction if they just type /approve without context
    await message.reply_text(
        "📝 *Task Approval Engine*\n\n"
        "To approve a pending submission manually, please use the inline buttons "
        "provided in the admin notification menu.",
        parse_mode="Markdown"
    )

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log the error and prevent the bot from crashing on proxy drops."""
    if "503" in str(context.error) or "ProxyError" in str(context.error):
        logger.warning("⚠️ Proxy dropped a request (503 Service Unavailable). Retrying automatically...")
    else:
        logger.error(f"❌ Unhandled Exception: {context.error}", exc_info=context.error)
        
# --- 6. INITIALIZATION RUNTIME ---
if __name__ == '__main__':
    
    init_db()
    print("🔄 Initializing SynergyTask Instant Referral Engine...")
    
    # Precise check for PythonAnywhere environment
    is_pythonanywhere = (
        'pythonanywhere' in os.environ.get('HOME', '') or 
        'dustin21' in sys.path[0] or 
        '/home/' in sys.path[0]
    )
    
    if is_pythonanywhere:
        print("☁️ Running on PythonAnywhere. Routing through cloud proxy...")
        proxy_url = "http://proxy.server:3128"
        
        # Correct, official way to configure the proxy in python-telegram-bot v22+
        app = (
            Application.builder()
            .token(TOKEN)
            .proxy(proxy_url)
            .get_updates_proxy(proxy_url)
            .read_timeout(30)
            .connect_timeout(30)
            .build()
        )
    else:
        print("💻 Running locally on your computer...")
        app = Application.builder().token(TOKEN).read_timeout(30).connect_timeout(30).build()
    
    # --- 6. HANDLER REGISTRATION ---
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CommandHandler("userinfo", user_info))
    app.add_handler(CommandHandler("approve", approve_task))
    app.add_handler(CallbackQueryHandler(handle_callback))
    
    # Register the error handler here:
    app.add_error_handler(error_handler)
    
    print("✅ SUCCESS: SynergyTask Instant Reward Bot is running live.")
    app.run_polling(drop_pending_updates=True)