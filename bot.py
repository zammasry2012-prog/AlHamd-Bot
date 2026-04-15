import os
import csv
import re
import uuid
import logging
import urllib.parse
import requests
import random
import asyncio
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler, 
    filters, ContextTypes, PicklePersistence
)

# ==========================================
# 1. إعدادات النظام والمراقبة (System & Logs)
# ==========================================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler("alhamd_system_logs.txt", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# الإعدادات الأساسية
TOKEN = '8329671250:AAF1Tdfm3VMAklsAK2He-L0D3ZOz8N5P3P0'
ADMIN_IDS = ['1631538871', '6176876270']
ADMIN_PHONE = "201064088478"
CALLMEBOT_API_KEY = "" # ضعه هنا عند توفره لتفعيل إشعارات الواتساب
ITEMS_PER_PAGE = 10
BRAND = "Magic Clean"
COMPANY = "الحمد للتوريدات العمومية"

# إنشاء مجلد البيانات إذا لم يكن موجوداً
if not os.path.exists("AlHamd_Data"):
    os.makedirs("AlHamd_Data")

FILE_ORDERS = "AlHamd_Data/orders.csv"
FILE_ATTENDANCE = "AlHamd_Data/attendance.csv"

# ==========================================
# 2. قاموس الردود المصرية المطوّر (NLP)
# ==========================================
EGYPTIAN_CHAT = {
    "greetings": {
        "patterns": [r"سلام", r"أهلا", r"اهلا", r"صباح", r"مساء", r"منور", r"يا باشا", r"ازيك"],
        "responses": [f"أهلاً بيك في {COMPANY}! جربت منتجات {BRAND} النهاردة؟", f"نورتنا يا غالي.. {BRAND} بيلمع حياتك! تؤمر بآيه؟"]
    },
    "thanks": {
        "patterns": [r"شكرا", r"تسلم", r"حبيبي", r"ماشي", r"تمام"],
        "responses": [f"العفو يا فندم، {BRAND} دايماً في خدمتك!", f"إحنا والحمد لله في خدمة عملائنا 🌹"]
    }
}

# ==========================================
# 3. قاعدة بيانات المنتجات (35 صنف بالكامل)
# ==========================================
PRODUCTS = {
    '1': {'name': 'ليفة ألوان', 'price': 18.9},
    '2': {'name': 'ليفة هارد', 'price': 19.9},
    '3': {'name': 'ذكية كبير', 'price': 18.9},
    '4': {'name': 'ليفة بلاك', 'price': 19.9},
    '5': {'name': 'كريستال', 'price': 21.9},
    '6': {'name': 'خرابيش', 'price': 21.9},
    '7': {'name': 'سليفر', 'price': 18.9},
    '8': {'name': 'سلك ناعم', 'price': 14.75},
    '9': {'name': 'ستانلس 3*1', 'price': 22.75},
    '10': {'name': 'ليفة لوف', 'price': 9.75},
    '11': {'name': 'ليفة سوفت', 'price': 14.75},
    '12': {'name': 'بخاخ', 'price': 33.75},
    '13': {'name': 'ليفة جامبو', 'price': 30.75},
    '14': {'name': 'لوف طويل', 'price': 38.5},
    '15': {'name': 'برايم', 'price': 14.75},
    '16': {'name': 'ليفة كف', 'price': 24.5},
    '17': {'name': 'فرشاة سمك', 'price': 20.75},
    '18': {'name': 'فرشاة بذراع جديد', 'price': 20.75},
    '19': {'name': 'ليفة 3D', 'price': 28.75},
    '20': {'name': 'ذكية جامبو', 'price': 38.75},
    '21': {'name': 'لوف يد', 'price': 38.75},
    '22': {'name': 'ليفة اروبة', 'price': 14.75},
    '23': {'name': 'مايكروفايبر دولية', 'price': 18.5},
    '24': {'name': 'ليفة فايبر', 'price': 18.9},
    '25': {'name': 'تكس ليفة', 'price': 23.75},
    '26': {'name': 'مساحة ماجيك', 'price': 30.75},
    '27': {'name': 'لوف شاور', 'price': 28.5},
    '28': {'name': 'ليفة القنفذ', 'price': 9.75},
    '29': {'name': 'لاصق فار كتاب', 'price': 22.5},
    '30': {'name': 'مقص ماجيك', 'price': 30.75},
    '31': {'name': 'فرش شعر ماجيك', 'price': 37.75},
    '32': {'name': 'فوطة الحمد', 'price': 33.75},
    '33': {'name': 'لوف مغربي', 'price': 29.75},
    '34': {'name': 'لوف أطفال', 'price': 39.75},
    '35': {'name': 'ليفة سمكة', 'price': 44.5},
}

# ==========================================
# 4. دوال شؤون الموظفين والإشعارات
# ==========================================
def record_attendance(user_name: str, action_type: str) -> str:
    now = datetime.now()
    current_time = now.time()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%I:%M %p")
    
    status = "منتظم"
    note = ""
    
    if action_type == "حضور":
        if current_time > datetime.strptime("09:00", "%H:%M").time():
            status = "تأخير"
            note = "حضر بعد الموعد الرسمي (9:00 صباحاً)"
    elif action_type == "انصراف":
        if current_time > datetime.strptime("17:00", "%H:%M").time():
            status = "إضافي"
            overtime = now.hour - 17
            note = f"عمل إضافي لمدة {max(0, overtime)} ساعة"

    file_exists = os.path.isfile(FILE_ATTENDANCE)
    with open(FILE_ATTENDANCE, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(['التاريخ', 'الموظف', 'العملية', 'الوقت', 'الحالة', 'ملاحظات'])
        writer.writerow([date_str, user_name, action_type, time_str, status, note])
    
    return f"تم تسجيل {action_type} بنجاح.\nالحالة: {status}\n{note}"

async def notify_admin(context, message):
    for aid in ADMIN_IDS:
        try: await context.bot.send_message(chat_id=aid, text=message, parse_mode='Markdown')
        except: pass
    if CALLMEBOT_API_KEY:
        try:
            url = f"https://api.callmebot.com/whatsapp.php?phone={ADMIN_PHONE}&text={urllib.parse.quote(message)}&apikey={CALLMEBOT_API_KEY}"
            requests.get(url, timeout=5)
        except: pass

# ==========================================
# 5. دوال مساعدة وواجهات (Helpers & UI)
# ==========================================
def generate_order_id() -> str:
    return f"ORD-{uuid.uuid4().hex[:6].upper()}"

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🛒 متجر {BRAND} (طلب أوردر)", callback_data="open_store")],
        [InlineKeyboardButton("👷 بوابة موظفين شركة الحمد", callback_data="open_hr")],
        [InlineKeyboardButton("👑 لوحة الإدارة", callback_data="open_admin"), InlineKeyboardButton("🔍 بحث", callback_data="search_mode")]
    ])

def get_pagination_menu(page: int = 0):
    keys = list(PRODUCTS.keys())
    total_pages = (len(keys) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE
    start_idx = page * ITEMS_PER_PAGE
    end_idx = min(start_idx + ITEMS_PER_PAGE, len(keys))
    
    kb = []
    current_keys = keys[start_idx:end_idx]
    for i in range(0, len(current_keys), 2):
        row = [InlineKeyboardButton(PRODUCTS[current_keys[i]]['name'], callback_data=f"prod_{current_keys[i]}")]
        if i + 1 < len(current_keys):
            row.append(InlineKeyboardButton(PRODUCTS[current_keys[i+1]]['name'], callback_data=f"prod_{current_keys[i+1]}"))
        kb.append(row)
    
    nav_row = []
    if page > 0: nav_row.append(InlineKeyboardButton("◀️ السابق", callback_data=f"page_{page-1}"))
    nav_row.append(InlineKeyboardButton(f"📄 {page+1}/{total_pages}", callback_data="ignore"))
    if page < total_pages - 1: nav_row.append(InlineKeyboardButton("التالي ▶️", callback_data=f"page_{page+1}"))
    kb.append(nav_row)
    
    kb.append([InlineKeyboardButton("🛒 عرض السلة وتأكيد الطلب", callback_data="view_cart")])
    kb.append([InlineKeyboardButton("🔙 العودة للرئيسية", callback_data="start_over")])
    return InlineKeyboardMarkup(kb)

# ==========================================
# 6. معالجات الأوامر والأزرار
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if 'users' not in context.bot_data: context.bot_data['users'] = set()
    context.bot_data['users'].add(user_id)
    context.user_data['cart'] = context.user_data.get('cart', {})
    
    welcome_msg = (
        f"✨ أهلاً بك في النظام الرقمي لشركة الحمد يا {update.effective_user.first_name} ✨\n\n"
        f"وكلاء براند {BRAND} الفاخر. الرجاء اختيار البوابة المناسبة لك:"
    )
    if update.message:
        await update.message.reply_text(welcome_msg, reply_markup=main_menu())
    else:
        await update.callback_query.message.edit_text(welcome_msg, reply_markup=main_menu())

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    data = q.data
    user = q.from_user.first_name
    uid = str(q.from_user.id)
    
    try: await q.answer()
    except: pass

    if 'cart' not in context.user_data: context.user_data['cart'] = {}

    if data == "start_over":
        await start(update, context)
        
    elif data == "open_store":
        await q.message.edit_text(f"🛒 تفضل باختيار منتجات {BRAND} (يوجد خصم للكميات):", reply_markup=get_pagination_menu(0))
        
    elif data == "open_hr":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ تسجيل حضور", callback_data="hr_in")],
            [InlineKeyboardButton("🚪 تسجيل انصراف", callback_data="hr_out")],
            [InlineKeyboardButton("🔙 العودة", callback_data="start_over")]
        ])
        await q.message.edit_text("🕒 نظام البصمة الإلكترونية لموظفي شركة الحمد:", reply_markup=kb)

    elif data == "open_admin":
        if uid in ADMIN_IDS:
            users_count = len(context.bot_data.get('users', []))
            await q.message.edit_text(f"👑 أهلاً بك في الإدارة.\n👥 إجمالي العملاء المتفاعلين: {users_count}\nراجع ملفات الـ CSV لتقارير المبيعات والحضور.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 العودة", callback_data="start_over")]]))
        else:
            await q.message.edit_text("🚫 هذه البوابة مخصصة للإدارة العليا فقط.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 العودة", callback_data="start_over")]]))

    elif data == "hr_in":
        res = record_attendance(user, "حضور")
        await q.message.edit_text(f"🔔 {res}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 العودة", callback_data="start_over")]]))
        
    elif data == "hr_out":
        res = record_attendance(user, "انصراف")
        await q.message.edit_text(f"🔔 {res}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 العودة", callback_data="start_over")]]))

    elif data.startswith('page_'):
        page = int(data.split('_')[1])
        await q.message.edit_reply_markup(reply_markup=get_pagination_menu(page))

    elif data.startswith('prod_'):
        pid = data.split('_')[1]
        item = PRODUCTS[pid]
        kb = [[InlineKeyboardButton(f"➕ {j} قطع", callback_data=f"add_{pid}_{j}") for j in range(r, r+3)] for r in range(1, 10, 3)]
        kb.append([InlineKeyboardButton("⬅️ العودة للقائمة", callback_data="open_store")])
        await q.message.edit_text(
            f"📦 *{item['name']}*\n💰 السعر: {item['price']} جنيه\n\n👇 اختر الكمية المطلوبة من {BRAND}:",
            reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown'
        )

    elif data.startswith('add_'):
        _, pid, qty = data.split('_')
        qty = int(qty)
        context.user_data['cart'][pid] = context.user_data['cart'].get(pid, 0) + qty
        await q.message.edit_text(
            f"✅ تم إضافة {qty} قطعة من ({PRODUCTS[pid]['name']}) لسلتك بنجاح.",
            reply_markup=get_pagination_menu(0)
        )

    elif data == "view_cart":
        cart = context.user_data.get('cart', {})
        if not cart:
            await q.message.edit_text("🛒 سلتك فارغة حالياً.", reply_markup=get_pagination_menu(0))
            return
        
        txt = f"🧾 *تفاصيل فاتورة {BRAND} المبدئية:*\n\n"
        total = 0
        total_items = 0
        for pid, qty in cart.items():
            sub = PRODUCTS[pid]['price'] * qty
            total += sub
            total_items += qty
            txt += f"🔸 {PRODUCTS[pid]['name']} (×{qty}) = {round(sub, 2)} ج\n"
        
        if total_items >= 20:
            discount = total * 0.05
            total -= discount
            txt += f"\n🎁 *خصم كميات {BRAND} (5%): -{round(discount, 2)} ج*"
            
        txt += f"\n\n💳 *الإجمالي المطلوب: {round(total, 2)} جنيه*"
        kb = [
            [InlineKeyboardButton("✅ تأكيد الطلب", callback_data="checkout")],
            [InlineKeyboardButton("🗑️ إفراغ السلة", callback_data="clear_cart"), InlineKeyboardButton("⬅️ استكمال التسوق", callback_data="open_store")]
        ]
        await q.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')

    elif data == "clear_cart":
        context.user_data['cart'] = {}
        await q.message.edit_text("🗑️ تم تفريغ السلة.", reply_markup=get_pagination_menu(0))

    elif data == "checkout":
        context.user_data['state'] = 'waiting_for_data'
        await q.message.delete()
        kb = ReplyKeyboardMarkup([
            [KeyboardButton("📱 إرسال رقم الموبايل تلقائياً", request_contact=True)],
            [KeyboardButton("📍 إرسال الموقع الحالي تلقائياً", request_location=True)],
            [KeyboardButton("❌ إلغاء الطلب")]
        ], resize_keyboard=True, one_time_keyboard=True)
        await context.bot.send_message(chat_id=q.message.chat_id, text=f"لتسريع شحن {BRAND}، برجاء الضغط على الأزرار لإرسال رقمك وموقعك:", reply_markup=kb)

# ==========================================
# 7. معالج النصوص والمواقع (Data & NLP)
# ==========================================
async def handle_user_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg_text = update.message.text.lower() if update.message.text else ""
    user_state = context.user_data.get('state')
    
    if msg_text == "❌ إلغاء الطلب":
        context.user_data.clear()
        await update.message.reply_text("تم إلغاء الطلب.", reply_markup=ReplyKeyboardRemove())
        await start(update, context)
        return

    if user_state == 'waiting_for_data':
        info = context.user_data.setdefault('info', {})
        if update.message.contact:
            info['phone'] = update.message.contact.phone_number
        elif update.message.location:
            loc = update.message.location
            info['maps'] = f"https://www.google.com/maps?q={loc.latitude},{loc.longitude}"
        elif msg_text:
            clean_phone = re.sub(r'\D', '', msg_text)
            if len(clean_phone) >= 10: info['phone'] = msg_text
            else: info['maps'] = msg_text
        
        if 'phone' in info and 'maps' in info:
            await process_final_order(update, context, info)
        else:
            missing = []
            if 'phone' not in info: missing.append("رقم الموبايل")
            if 'maps' not in info: missing.append("العنوان")
            await update.message.reply_text(f"⏳ يرجى إرسال: {' و '.join(missing)} لإتمام طلب {BRAND}.")
        return

    # الردود الذكية المصرية المدمجة
    for category, data in EGYPTIAN_CHAT.items():
        for pattern in data["patterns"]:
            if re.search(pattern, msg_text):
                await update.message.reply_text(random.choice(data["responses"]))
                return

    if any(w in msg_text for w in ["عنوان", "فين", "مكان", "مقر"]):
        reply = f"📍 مقر شركة الحمد: ترسا البلد - بجوار المعهد الديني. وكلاء {BRAND}."
    elif any(w in msg_text for w in ["رقم", "تليفون", "تواصل", "اكلمكم"]):
        reply = "📞 للتواصل المباشر:\n01064088478\n01125200166\n01222271885"
    elif any(w in msg_text for w in ["سعر", "بكام", "اسعار"]):
        reply = f"أسعار {BRAND} موضحة بالكامل داخل المتجر، اضغط على /start وتصفح المنتجات."
    elif any(w in msg_text for w in ["شحن", "توصيل", "محافظات"]):
        reply = f"بنوصّل منتجات {BRAND} لكل محافظات مصر بأمان وسرعة! 🚚"
    else:
        reply = f"أهلاً بك في شركة الحمد! لمعرفة منتجات {BRAND} أو تسجيل الدخول، اضغط /start"
        
    await update.message.reply_text(reply)

# ==========================================
# 8. معالجة وإنهاء الأوردر (Order Processing)
# ==========================================
async def process_final_order(update: Update, context: ContextTypes.DEFAULT_TYPE, info: dict):
    cart = context.user_data.get('cart', {})
    if not cart: return
    
    order_id = generate_order_id()
    items_summary = " | ".join([f"{PRODUCTS[p]['name']} ({q})" for p, q in cart.items()])
    total_price = sum(PRODUCTS[p]['price'] * q for p, q in cart.items())
    if sum(cart.values()) >= 20: total_price *= 0.95
    
    file_exists = os.path.isfile(FILE_ORDERS)
    try:
        with open(FILE_ORDERS, 'a', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(['كود الطلب', 'التاريخ', 'اسم العميل', 'الموبايل', 'الطلب', 'الإجمالي', 'العنوان'])
            writer.writerow([order_id, datetime.now().strftime("%Y-%m-%d %H:%M"), update.effective_user.first_name, info['phone'], items_summary, round(total_price, 2), info['maps']])
    except Exception as e:
        logger.error(f"Failed to save order: {e}")

    admin_text = (
        f"🚨 *طلب شراء جديد من {BRAND}: {order_id}* 🚨\n"
        f"👤 العميل: {update.effective_user.first_name}\n"
        f"📞 الموبايل: `{info['phone']}`\n"
        f"📍 العنوان: {info['maps']}\n\n"
        f"📦 الأصناف: {items_summary}\n"
        f"💰 الإجمالي المطلوب: {round(total_price, 2)} جنيه"
    )
    
    await notify_admin(context, admin_text)

    context.user_data.clear()
    await update.message.reply_text(f"✅ تم استلام طلبك بنجاح!\nكود المتابعة الخاص بك: `{order_id}`\nسيتم التواصل معك قريباً للتسليم.", reply_markup=ReplyKeyboardRemove(), parse_mode='Markdown')
    await start(update, context)

# ==========================================
# 9. صائد الأخطاء (Error Handler)
# ==========================================
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Exception handled implicitly to prevent bot crash.", exc_info=context.error)

# ==========================================
# 10. التشغيل الأساسي (Main Execution)
# ==========================================
if __name__ == '__main__':
    persistence = PicklePersistence(filepath="AlHamd_Data/bot_memory")
    app = Application.builder().token(TOKEN).persistence(persistence).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, handle_user_input))
    app.add_error_handler(error_handler)
    
    logger.info(f"تم تفعيل نظام شركة الحمد وبراند {BRAND} بنجاح. البوت يعمل الآن...")
    app.run_polling(drop_pending_updates=True)