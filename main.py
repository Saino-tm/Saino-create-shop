# ==============================================================================
# SORA ELITE SHOP BOT v25 - ULTIMATE EDITION
# Features: Full Shop, Referral, Support, Admin Panel, Robust Webhook
# UI: English (User) | Persian (Admin)
# ==============================================================================

import asyncio
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Optional, Union

import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, CommandObject, Command
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    Update, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.mongo import MongoStorage
from aiogram.enums import ParseMode, ContentType
from aiogram.client.default import DefaultBotProperties
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import DuplicateKeyError
from bson import ObjectId
from cachetools import TTLCache

# ==================== 1. CONFIGURATION ====================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("SoraShop")

class Config:
    # ورودی‌ها را تمیز می‌کنیم (.strip) تا فاصله اضافی باعث خرابی نشود
    BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017").strip()
    
    try:
        ADMIN_ID = int(os.getenv("ADMIN_ID", "0").strip())
    except:
        ADMIN_ID = 0

    # Webhook Settings
    WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "").rstrip("/")
    WEBHOOK_PATH = "/webhook/bot"  # مسیر ثابت
    WEBHOOK_SECRET = "SoraSuperSecretTokenV25" # سکرت برای امنیت هدرها
    WEBHOOK_PORT = int(os.getenv("WEBHOOK_PORT", "8080"))

    REFERRAL_PERCENT = 0.05  # 5% پورسانت
    SUPPORT_CHANNEL = os.getenv("SUPPORT_CHANNEL_ID", None)

# ==================== 2. LOCALIZATION (TEXTS) ====================

TEXTS_EN = {
    'start': "👋 **Welcome, {name}!**\n\n🚀 **Sora Elite Shop** provides premium tools and analytics.\n\n👇 Select an option:",
    'menu_buy': "🛒 Buy Subscription",
    'menu_profile': "👤 My Profile",
    'menu_earn': "💸 Affiliate / Earn",
    'menu_support': "📞 Support",
    
    'profile': (
        "👤 **User Profile**\n"
        "➖➖➖➖➖➖➖➖\n"
        "🆔 Account ID: `{user_id}`\n"
        "📅 Joined: {joined_date}\n"
        "💰 Wallet Balance: **${balance:.2f}**\n\n"
        "📦 **Active Subscription:**\n{sub_status}"
    ),
    'no_sub': "❌ No active plan.",
    'sub_active': "✅ **{plan_name}**\n⏳ Expires: {expiry}\n📅 Days Left: {days_left}",
    
    'affiliate': (
        "💸 **Affiliate Program**\n"
        "➖➖➖➖➖➖➖➖\n"
        "Invite your friends using the link below. You will receive **5%** of every purchase they make!\n\n"
        "🔗 **Your Referral Link:**\n`{link}`\n\n"
        "📊 **Your Stats:**\n"
        "👥 Total Invites: {count}\n"
        "💰 Total Earnings: ${balance:.2f}"
    ),
    
    'support_intro': "📞 **Support Center**\n\nPlease describe your issue or question. You can send text or photos.\n(Please use English).",
    'support_sent': "✅ **Message Received!** Our support team will reply shortly.",
    
    'shop_cats': "📂 **Select a Category:**",
    'shop_plans': "💎 **Select a Plan:**\nCategory: {cat}",
    'plan_detail': (
        "📦 **{name}**\n"
        "📝 {desc}\n"
        "⏳ Duration: {duration} Days\n"
        "💵 Price: **${price}**\n\n"
        "👇 Choose payment method:"
    ),
    'invoice': (
        "🧾 **Payment Invoice**\n"
        "➖➖➖➖➖➖➖➖\n"
        "📦 Plan: **{plan_name}**\n"
        "💵 Amount (USD): **${usd_amount}** {disc_text}\n"
        "🪙 Amount ({coin}): `{coin_amount:.6f}`\n\n"
        "📍 **Send to Address:**\n`{address}`\n\n"
        "⚠️ **IMPORTANT:**\n1. Send the EXACT amount.\n2. Wait for transaction confirmation.\n3. Click 'I Have Paid' below."
    ),
    'txid_ask': "📝 **Please enter the Transaction Hash (TXID):**\n(Copy and paste the text)",
    'txid_received': "✅ **Payment Submitted!**\nYour payment is under review. You will be notified once approved.",
    'coupon_ask': "🎟 Enter your coupon code:",
    'coupon_success': "✅ Coupon Applied! **{percent}%** discount.",
    'coupon_fail': "❌ Invalid or expired coupon.",
    'banned': "🚫 Access Denied.",
}

TEXTS_FA = {
    'admin_panel': "👑 **پنل مدیریت پیشرفته**\nبه پنل ادمین خوش آمدید.",
    'btn_pending': "⏳ بررسی پرداخت ({count})",
    'btn_stats': "📊 آمار گزارشات",
    'btn_broadcast': "📣 ارسال همگانی",
    'btn_add_plan': "➕ افزودن پلن (دستی)", # Simplification for chat
    'btn_coupons': "🎟 مدیریت کوپن",
    
    'stats': (
        "📊 **آمار کلی ربات:**\n\n"
        "👥 کل کاربران: `{users}`\n"
        "📅 کاربران جدید (امروز): `{new_users}`\n"
        "💰 کل فروش: `${total_sales:,.2f}`\n"
        "💵 فروش امروز: `${today_sales:,.2f}`"
    ),
    'pay_review': (
        "👤 **کاربر:** {user_link}\n"
        "📦 **پلن:** {plan}\n"
        "💰 **مبلغ:** ${usd} ({coin})\n"
        "🔗 **TXID:** `{txid}`\n\n"
        "عملیات مورد نظر را انتخاب کنید:"
    ),
    'broadcast_ask': "📣 پیام خود را ارسال کنید (متن، عکس، فوروارد...):",
    'broadcast_done': "✅ ارسال به پایان رسید.\nموفق: {ok}\nناموفق: {fail}",
    'reply_ask': "✍️ پاسخ خود را برای کاربر {uid} بنویسید:",
    'reply_sent': "✅ پاسخ ارسال شد.",
    'coupon_create': "🎟 برای ساخت کوپن دستور زیر را بفرستید:\n`/newcoupon CODE PERCENT LIMIT`\nمثال: `/newcoupon SALE 20 50`"
}

# ==================== 3. DATABASE (Motor) ====================

class Database:
    def __init__(self, uri):
        self.client = AsyncIOMotorClient(uri)
        self.db = self.client['sora_shop_v25']
        self.users = self.db.users
        self.plans = self.db.plans
        self.payments = self.db.payments
        self.coupons = self.db.coupons
        self.wallets = self.db.wallets

    async def init(self):
        await self.users.create_index("telegram_id", unique=True)
        await self.payments.create_index("txid", unique=True)
        await self.coupons.create_index("code", unique=True)
        await self._seed_defaults()

    async def _seed_defaults(self):
        # 1. Wallets (اگر خالی بود)
        if await self.wallets.count_documents({}) == 0:
            await self.wallets.insert_many([
                {'coin': 'usdt_trc20', 'address': 'TFNpGkKxEXSt4vCxgKx5y1AA2C8KyZMzYM', 'network': 'TRC20'},
                {'coin': 'btc', 'address': 'bc1qghvlwzjy996j7m5ds4qe8l587zwfh9er3njad8', 'network': 'Bitcoin'},
                {'coin': 'ltc', 'address': 'ltc1qghvlwzjy996j7m5ds4qe8l587zwfh9er3nja', 'network': 'Litecoin'},
            ])
        # 2. Plans (اگر خالی بود)
        if await self.plans.count_documents({}) == 0:
            await self.plans.insert_many([
                {'name': 'Silver Access', 'category': 'General', 'price': 49, 'duration': 30, 'desc': 'Standard access to signals'},
                {'name': 'Gold VIP', 'category': 'VIP', 'price': 99, 'duration': 30, 'desc': 'Full VIP access + Support'},
                {'name': 'Diamond Lifetime', 'category': 'VIP', 'price': 299, 'duration': 365, 'desc': 'One year full access'},
            ])

    # --- Users ---
    async def upsert_user(self, user: Any, referrer_id: int = None):
        now = datetime.now(timezone.utc)
        data = {
            '$setOnInsert': {
                'telegram_id': user.id, 'joined_at': now, 'referrer_id': referrer_id, 'balance': 0.0, 'is_banned': False
            },
            '$set': {'last_active': now, 'first_name': user.first_name, 'username': user.username}
        }
        res = await self.users.update_one({'telegram_id': user.id}, data, upsert=True)
        return res.upserted_id is not None

    async def get_user_stats(self, uid: int):
        user = await self.users.find_one({'telegram_id': uid})
        ref_count = await self.users.count_documents({'referrer_id': uid})
        return {'balance': user.get('balance', 0), 'count': ref_count}

    # --- Payment & Shop ---
    async def create_payment(self, data: dict):
        data['created_at'] = datetime.now(timezone.utc)
        data['status'] = 'pending'
        try:
            res = await self.payments.insert_one(data)
            return str(res.inserted_id)
        except DuplicateKeyError:
            return None

    async def approve_payment(self, pay_id: str, admin_id: int):
        pay = await self.payments.find_one({'_id': ObjectId(pay_id)})
        if not pay or pay['status'] != 'pending': return None
        
        # 1. Update Payment
        await self.payments.update_one({'_id': ObjectId(pay_id)}, {'$set': {'status': 'approved', 'approved_by': admin_id, 'date': datetime.now(timezone.utc)}})
        
        # 2. Add Subscription
        plan = await self.plans.find_one({'_id': pay['plan_id']})
        user = await self.users.find_one({'telegram_id': pay['user_id']})
        
        current_exp = user.get('subscription', {}).get('expires_at')
        now = datetime.now(timezone.utc)
        start_date = max(now, current_exp.replace(tzinfo=timezone.utc)) if current_exp else now
        new_expiry = start_date + timedelta(days=plan['duration'])
        
        await self.users.update_one(
            {'telegram_id': pay['user_id']},
            {'$set': {'subscription': {'plan_id': plan['_id'], 'name': plan['name'], 'expires_at': new_expiry}}}
        )
        
        # 3. Referral Commission
        if user.get('referrer_id'):
            comm = pay['amount_usd'] * Config.REFERRAL_PERCENT
            await self.users.update_one({'telegram_id': user['referrer_id']}, {'$inc': {'balance': comm}})
            
        return {'uid': pay['user_id'], 'plan': plan['name'], 'exp': new_expiry}

    # --- Stats ---
    async def get_admin_stats(self):
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        u_total = await self.users.count_documents({})
        u_new = await self.users.count_documents({'joined_at': {'$gte': today}})
        
        pipeline = [{'$match': {'status': 'approved'}}, {'$group': {'_id': None, 'total': {'$sum': '$amount_usd'}}}]
        sales = await self.payments.aggregate(pipeline).to_list(1)
        total_s = sales[0]['total'] if sales else 0
        
        pipeline_today = [{'$match': {'status': 'approved', 'date': {'$gte': today}}}, {'$group': {'_id': None, 'total': {'$sum': '$amount_usd'}}}]
        sales_today = await self.payments.aggregate(pipeline_today).to_list(1)
        today_s = sales_today[0]['total'] if sales_today else 0
        
        return {'users': u_total, 'new_users': u_new, 'total_sales': total_s, 'today_sales': today_s}

# ==================== 4. UTILS & HELPERS ====================

class CryptoPrice:
    _cache = TTLCache(maxsize=20, ttl=300) # 5 min cache
    
    @staticmethod
    async def get(coin: str):
        if "usdt" in coin.lower(): return 1.0
        
        # Mapping for CoinGecko
        map_id = {'btc': 'bitcoin', 'eth': 'ethereum', 'ltc': 'litecoin', 'trx': 'tron', 'sol': 'solana'}
        cg_id = map_id.get(coin.lower())
        if not cg_id: return None
        
        if coin in CryptoPrice._cache: return CryptoPrice._cache[coin]
        
        try:
            async with aiohttp.ClientSession() as sess:
                async with sess.get(f"https://api.coingecko.com/api/v3/simple/price?ids={cg_id}&vs_currencies=usd") as r:
                    d = await r.json()
                    price = d[cg_id]['usd']
                    CryptoPrice._cache[coin] = price
                    return price
        except:
            return None

# States
class ShopState(StatesGroup):
    cat = State(); plan = State(); coupon = State(); pay_method = State(); txid = State()
class AdminState(StatesGroup):
    broadcast = State(); reply_msg = State()
class SupportState(StatesGroup):
    msg = State()

# Keyboards
def kb_main(is_admin=False):
    kb = [
        [KeyboardButton(text=TEXTS_EN['menu_buy']), KeyboardButton(text=TEXTS_EN['menu_profile'])],
        [KeyboardButton(text=TEXTS_EN['menu_earn']), KeyboardButton(text=TEXTS_EN['menu_support'])]
    ]
    if is_admin: kb.append([KeyboardButton(text="👑 پنل مدیریت")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def kb_cancel():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Cancel", callback_data="cancel")]])

# ==================== 5. USER HANDLERS ====================

async def cmd_start(m: Message, command: CommandObject, db: Database, state: FSMContext):
    await state.clear()
    ref_id = int(command.args) if command.args and command.args.isdigit() else None
    if ref_id == m.from_user.id: ref_id = None
    
    is_new = await db.upsert_user(m.from_user, ref_id)
    if is_new and ref_id:
        try:
            await m.bot.send_message(ref_id, f"🎉 **New Referral!**\n{m.from_user.first_name} just joined.")
        except: pass

    is_admin = m.from_user.id == Config.ADMIN_ID
    await m.answer(TEXTS_EN['start'].format(name=m.from_user.first_name), reply_markup=kb_main(is_admin), parse_mode=ParseMode.MARKDOWN)

async def show_profile(m: Message, db: Database):
    user = await db.users.find_one({'telegram_id': m.from_user.id})
    sub = user.get('subscription')
    sub_txt = TEXTS_EN['no_sub']
    
    if sub and sub.get('expires_at'):
        exp = sub['expires_at'].replace(tzinfo=timezone.utc)
        days = (exp - datetime.now(timezone.utc)).days
        if days >= 0:
            sub_txt = TEXTS_EN['sub_active'].format(plan_name=sub['name'], expiry=exp.strftime('%Y-%m-%d'), days_left=days)
        else:
            sub_txt = "⚠️ Expired"

    await m.answer(TEXTS_EN['profile'].format(
        user_id=m.from_user.id,
        joined_date=user['joined_at'].strftime('%Y-%m-%d'),
        balance=user.get('balance', 0),
        sub_status=sub_txt
    ), parse_mode=ParseMode.MARKDOWN)

async def show_affiliate(m: Message, db: Database, bot: Bot):
    stats = await db.get_user_stats(m.from_user.id)
    bot_info = await bot.get_me()
    link = f"https://t.me/{bot_info.username}?start={m.from_user.id}"
    await m.answer(TEXTS_EN['affiliate'].format(link=link, count=stats['count'], balance=stats['balance']), parse_mode=ParseMode.MARKDOWN)

# --- SHOP LOGIC ---
async def shop_start(m: Message, db: Database):
    cats = await db.plans.distinct("category")
    if not cats: return await m.answer("⚠️ Shop is empty.")
    
    kb = [[InlineKeyboardButton(text=f"📂 {c}", callback_data=f"cat_{c}")] for c in cats]
    await m.answer(TEXTS_EN['shop_cats'], reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

async def shop_cat(c: CallbackQuery, db: Database):
    cat = c.data.split("_")[1]
    plans = await db.plans.find({'category': cat}).to_list(None)
    
    kb = [[InlineKeyboardButton(text=f"{p['name']} (${p['price']})", callback_data=f"plan_{p['_id']}")] for p in plans]
    kb.append([InlineKeyboardButton(text="🔙 Back", callback_data="shop_home")])
    await c.message.edit_text(TEXTS_EN['shop_plans'].format(cat=cat), reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

async def shop_plan(c: CallbackQuery, state: FSMContext, db: Database):
    pid = c.data.split("_")[1]
    plan = await db.plans.find_one({'_id': ObjectId(pid)})
    
    await state.update_data(pid=str(plan['_id']), base=plan['price'], final=plan['price'], disc=0)
    
    # Wallet Buttons
    wallets = await db.wallets.find({}).to_list(None)
    kb = []
    row = []
    for w in wallets:
        row.append(InlineKeyboardButton(text=w['coin'].upper(), callback_data=f"pay_{w['coin']}"))
        if len(row) == 2:
            kb.append(row); row = []
    if row: kb.append(row)
    
    kb.insert(0, [InlineKeyboardButton(text="🎟 Add Coupon", callback_data="coupon")])
    kb.append([InlineKeyboardButton(text="🔙 Back", callback_data=f"cat_{plan['category']}")])
    
    await c.message.edit_text(TEXTS_EN['plan_detail'].format(
        name=plan['name'], desc=plan.get('desc',''), duration=plan['duration'], price=plan['price']
    ), reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode=ParseMode.MARKDOWN)

async def shop_coupon(c: CallbackQuery, state: FSMContext):
    await c.message.answer(TEXTS_EN['coupon_ask'])
    await state.set_state(ShopState.coupon)
    await c.answer()

async def shop_check_coupon(m: Message, state: FSMContext, db: Database):
    code = m.text.strip().upper()
    cp = await db.coupons.find_one({'code': code})
    
    if cp and cp['used_count'] < cp['usage_limit']:
        d = await state.get_data()
        new_price = d['base'] * (1 - cp['percent'] / 100)
        await state.update_data(final=new_price, disc=cp['percent'], cp_code=code)
        await m.answer(TEXTS_EN['coupon_success'].format(percent=cp['percent']))
    else:
        await m.answer(TEXTS_EN['coupon_fail'])
    await m.answer("👇 Select payment currency again from the menu above.")

async def shop_invoice(c: CallbackQuery, state: FSMContext, db: Database):
    coin = c.data.split("_", 1)[1]
    d = await state.get_data()
    
    rate = await CryptoPrice.get(coin)
    if not rate: return await c.answer("⚠️ Price API Error. Try later.", show_alert=True)
    
    w = await db.wallets.find_one({'coin': coin})
    amt_coin = d['final'] / rate
    await state.update_data(coin=coin, amt_coin=amt_coin, addr=w['address'])
    
    plan = await db.plans.find_one({'_id': ObjectId(d['pid'])})
    disc_txt = f"(Coupon: -{d['disc']}%)" if d['disc'] > 0 else ""
    
    text = TEXTS_EN['invoice'].format(
        plan_name=plan['name'], usd_amount=d['final'], disc_text=disc_txt,
        coin_amount=amt_coin, coin=coin.upper(), address=w['address']
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ I Have Paid", callback_data="confirm_pay")],
        [InlineKeyboardButton(text="❌ Cancel", callback_data="cancel")]
    ])
    await c.message.edit_text(text, reply_markup=kb, parse_mode=ParseMode.MARKDOWN)

async def shop_confirm(c: CallbackQuery, state: FSMContext):
    await c.message.answer(TEXTS_EN['txid_ask'])
    await state.set_state(ShopState.txid)

async def shop_txid(m: Message, state: FSMContext, db: Database, bot: Bot):
    txid = m.text.strip()
    d = await state.get_data()
    
    pid = await db.create_payment({
        'user_id': m.from_user.id,
        'plan_id': ObjectId(d['pid']),
        'amount_usd': d['final'],
        'amount_coin': d['amt_coin'],
        'coin': d['coin'],
        'txid': txid,
        'coupon': d.get('cp_code')
    })
    
    if pid:
        await m.answer(TEXTS_EN['txid_received'])
        # Notify Admin
        u_link = f"[{m.from_user.first_name}](tg://user?id={m.from_user.id})"
        txt = TEXTS_FA['pay_review'].format(user_link=u_link, plan=d['pid'], usd=d['final'], coin=d['coin'], txid=txid)
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ تایید", callback_data=f"app_{pid}"), InlineKeyboardButton(text="❌ رد", callback_data=f"rej_{pid}")]
        ])
        await bot.send_message(Config.ADMIN_ID, f"🔔 **پرداخت جدید!**\n{txt}", reply_markup=kb, parse_mode=ParseMode.MARKDOWN)
    else:
        await m.answer("⚠️ Error: TXID already exists.")
    await state.clear()

# --- SUPPORT ---
async def support_entry(m: Message, state: FSMContext):
    await m.answer(TEXTS_EN['support_intro'], reply_markup=kb_cancel())
    await state.set_state(SupportState.msg)

async def support_handler(m: Message, state: FSMContext, bot: Bot):
    await m.answer(TEXTS_EN['support_sent'])
    
    # Forward to Admin
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="↩️ پاسخ", callback_data=f"reply_{m.from_user.id}")]])
    if m.photo:
        await bot.send_photo(Config.ADMIN_ID, m.photo[-1].file_id, caption=f"📩 **Support** from {m.from_user.first_name}\nID: `{m.from_user.id}`\n\n{m.caption or ''}", reply_markup=kb, parse_mode=ParseMode.MARKDOWN)
    else:
        await bot.send_message(Config.ADMIN_ID, f"📩 **Support** from {m.from_user.first_name}\nID: `{m.from_user.id}`\n\n{m.text}", reply_markup=kb, parse_mode=ParseMode.MARKDOWN)
    
    await state.clear()

async def cancel_handler(c: CallbackQuery, state: FSMContext):
    await state.clear()
    await c.message.delete()
    await c.message.answer("🚫 Action Cancelled.")

# ==================== 6. ADMIN HANDLERS (PERSIAN) ====================

async def admin_main(m: Message, db: Database):
    if m.from_user.id != Config.ADMIN_ID: return
    cnt = await db.payments.count_documents({'status': 'pending'})
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=TEXTS_FA['btn_pending'].format(count=cnt), callback_data="adm_pend")],
        [InlineKeyboardButton(text=TEXTS_FA['btn_stats'], callback_data="adm_stat"), InlineKeyboardButton(text=TEXTS_FA['btn_broadcast'], callback_data="adm_bc")],
        [InlineKeyboardButton(text=TEXTS_FA['btn_coupons'], callback_data="adm_coup")]
    ])
    await m.answer(TEXTS_FA['admin_panel'], reply_markup=kb)

async def admin_router(c: CallbackQuery, state: FSMContext, db: Database):
    if c.from_user.id != Config.ADMIN_ID: return
    act = c.data
    
    if act == "adm_stat":
        s = await db.get_admin_stats()
        await c.message.edit_text(TEXTS_FA['stats'].format(**s), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙", callback_data="adm_back")]]), parse_mode=ParseMode.MARKDOWN)
        
    elif act == "adm_pend":
        p = await db.payments.find_one({'status': 'pending'})
        if not p: return await c.answer("لیست خالی است", show_alert=True)
        
        pl = await db.plans.find_one({'_id': p['plan_id']})
        pl_name = pl['name'] if pl else "حذف شده"
        
        txt = TEXTS_FA['pay_review'].format(user_link=p['user_id'], plan=pl_name, usd=p['amount_usd'], coin=p['coin'], txid=p['txid'])
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ تایید", callback_data=f"app_{p['_id']}"), InlineKeyboardButton(text="❌ رد", callback_data=f"rej_{p['_id']}")],
            [InlineKeyboardButton(text="🔙", callback_data="adm_back")]
        ])
        await c.message.edit_text(txt, reply_markup=kb, parse_mode=ParseMode.MARKDOWN)

    elif act == "adm_bc":
        await c.message.answer(TEXTS_FA['broadcast_ask'], reply_markup=kb_cancel())
        await state.set_state(AdminState.broadcast)

    elif act == "adm_coup":
        await c.message.answer(TEXTS_FA['coupon_create'], parse_mode=ParseMode.MARKDOWN)

    elif act == "adm_back":
        await c.message.delete()
        await admin_main(c.message, db)

async def admin_approve_reject(c: CallbackQuery, db: Database, bot: Bot):
    act, pid = c.data.split("_")
    if act == "app":
        res = await db.approve_payment(pid, c.from_user.id)
        if res:
            await bot.send_message(res['uid'], f"🎉 **Subscription Activated!**\nPlan: {res['plan']}\nExpires: {res['exp'].strftime('%Y-%m-%d')}")
            await c.message.edit_text(f"✅ تایید شد. (User: {res['uid']})")
    else:
        await db.payments.update_one({'_id': ObjectId(pid)}, {'$set': {'status': 'rejected'}})
        await c.message.edit_text("❌ رد شد.")

# --- Admin Broadcast ---
async def admin_do_broadcast(m: Message, state: FSMContext, db: Database):
    users = db.users.find({})
    ok, fail = 0, 0
    msg_id = (await m.answer("🚀 ارسال...")).message_id
    
    async for u in users:
        try:
            await m.copy_to(u['telegram_id'])
            ok += 1
            await asyncio.sleep(0.05)
        except: fail += 1
    
    await m.bot.edit_message_text(TEXTS_FA['broadcast_done'].format(ok=ok, fail=fail), chat_id=m.chat.id, message_id=msg_id)
    await state.clear()

# --- Admin Reply ---
async def admin_reply_init(c: CallbackQuery, state: FSMContext):
    uid = c.data.split("_")[1]
    await state.update_data(ruid=uid)
    await c.message.answer(TEXTS_FA['reply_ask'].format(uid=uid), reply_markup=kb_cancel())
    await state.set_state(AdminState.reply_msg)
    await c.answer()

async def admin_reply_send(m: Message, state: FSMContext, bot: Bot):
    d = await state.get_data()
    try:
        await bot.send_message(d['ruid'], f"👨‍💻 **Support Reply:**\n\n{m.text}")
        await m.answer(TEXTS_FA['reply_sent'])
    except:
        await m.answer("❌ خطا در ارسال (کاربر ربات را بلاک کرده است).")
    await state.clear()

# --- Admin Coupon Command ---
async def cmd_new_coupon(m: Message, command: CommandObject, db: Database):
    if m.from_user.id != Config.ADMIN_ID: return
    try:
        # /newcoupon CODE 20 100
        args = command.args.split()
        await db.coupons.insert_one({
            'code': args[0].upper(), 'percent': int(args[1]), 'usage_limit': int(args[2]), 'used_count': 0
        })
        await m.answer("✅ کوپن ساخته شد.")
    except:
        await m.answer("❌ خطا. فرمت: `/newcoupon NAME 20 100`")

# ==================== 7. MAIN & WEBHOOK ====================

async def on_startup(bot: Bot, db: Database):
    await db.init()
    
    # WEBHOOK SETUP (The Critical Fix)
    # Using secret_token prevents unauthorized requests
    await bot.set_webhook(
        url=f"{Config.WEBHOOK_HOST}{Config.WEBHOOK_PATH}",
        secret_token=Config.WEBHOOK_SECRET,
        drop_pending_updates=True
    )
    info = await bot.get_me()
    logger.info(f"✅ BOT STARTED: @{info.username}")

async def main():
    bot = Bot(token=Config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    db = Database(Config.MONGO_URI)
    dp = Dispatcher(storage=MongoStorage(db.client))
    
    # Injection
    dp['db'] = db
    
    # --- REGISTERS ---
    # Commands
    dp.message.register(cmd_start, CommandStart())
    dp.message.register(cmd_new_coupon, Command("newcoupon"))
    
    # Menus
    dp.message.register(show_profile, F.text == TEXTS_EN['menu_profile'])
    dp.message.register(show_affiliate, F.text == TEXTS_EN['menu_earn'])
    dp.message.register(shop_start, F.text == TEXTS_EN['menu_buy'])
    dp.message.register(support_entry, F.text == TEXTS_EN['menu_support'])
    dp.message.register(admin_main, F.text == "👑 پنل مدیریت")
    
    # Shop Flow
    dp.callback_query.register(shop_cat, F.data.startswith("cat_"))
    dp.callback_query.register(shop_plan, F.data.startswith("plan_"))
    dp.callback_query.register(shop_coupon, F.data == "coupon")
    dp.callback_query.register(shop_invoice, F.data.startswith("pay_"))
    dp.callback_query.register(shop_confirm, F.data == "confirm_pay")
    dp.callback_query.register(shop_cat, F.data == "shop_home") # Back button
    
    # Admin Flow
    dp.callback_query.register(admin_router, F.data.startswith("adm_"))
    dp.callback_query.register(admin_approve_reject, F.data.startswith("app_") | F.data.startswith("rej_"))
    dp.callback_query.register(admin_reply_init, F.data.startswith("reply_"))
    
    # Generic
    dp.callback_query.register(cancel_handler, F.data == "cancel")
    
    # States
    dp.message.register(shop_check_coupon, ShopState.coupon)
    dp.message.register(shop_txid, ShopState.txid)
    dp.message.register(support_handler, SupportState.msg)
    dp.message.register(admin_do_broadcast, AdminState.broadcast)
    dp.message.register(admin_reply_send, AdminState.reply_msg)
    
    # --- WEB APPLICATION ---
    app = web.Application()
    
    # IMPORTANT: Using SimpleRequestHandler to fix 403 errors permanently
    webhook_requests_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=Config.WEBHOOK_SECRET,
    )
    webhook_requests_handler.register(app, path=Config.WEBHOOK_PATH)
    
    setup_application(app, dp, bot=bot)
    app.on_startup.append(lambda x: on_startup(bot, db))
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", Config.WEBHOOK_PORT)
    
    logger.info(f"🚀 Server running on port {Config.WEBHOOK_PORT}")
    await site.start()
    
    await asyncio.Event().wait()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
