import os
import logging
from aiogram import Bot, Dispatcher, types, executor
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext

# Configuration
API_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID") # Your Numeric Telegram ID

# Logging
logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# Temporary Database (In production, use PostgreSQL on Render)
users_db = {} # {user_id: {"balance": 0}}
products = {
    "v1": {"name": "VIP Panel V1", "price": 500, "file": "panel_v1.txt"},
    "pro": {"name": "Pro Panel Max", "price": 1200, "file": "panel_pro.txt"}
}

# --- KEYBOARDS ---
def main_menu():
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("🛒 Catalog", callback_data="catalog"),
        InlineKeyboardButton("💰 My Wallet", callback_data="wallet"),
        InlineKeyboardButton("📦 Orders", callback_data="orders"),
        InlineKeyboardButton("📞 Support", callback_data="support")
    )
    return kb

def payment_methods():
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("bKash", callback_data="pay_bkash"))
    kb.add(InlineKeyboardButton("Nagad", callback_data="pay_nagad"))
    kb.add(InlineKeyboardButton("Rocket", callback_data="pay_rocket"))
    return kb

# --- HANDLERS ---
@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    user_id = message.from_user.id
    if user_id not in users_db:
        users_db[user_id] = {"balance": 0}
    
    await message.answer(
        f"👋 Welcome to **FF Pro Store**\n\nYour Balance: {users_db[user_id]['balance']} BDT",
        reply_markup=main_menu(),
        parse_mode="Markdown"
    )

@dp.callback_query_handler(text="catalog")
async def show_catalog(call: types.CallbackQuery):
    kb = InlineKeyboardMarkup()
    for pid, info in products.items():
        kb.add(InlineKeyboardButton(f"{info['name']} - {info['price']} BDT", callback_data=f"buy_{pid}"))
    await call.message.edit_text("🔥 Select your Panel:", reply_markup=kb)

@dp.callback_query_handler(text="wallet")
async def my_wallet(call: types.CallbackQuery):
    balance = users_db[call.from_user.id]["balance"]
    kb = InlineKeyboardMarkup().add(InlineKeyboardButton("➕ Add Money", callback_data="add_money"))
    await call.message.edit_text(f"💰 **Your Wallet**\n\nBalance: {balance} BDT", reply_markup=kb, parse_mode="Markdown")

@dp.callback_query_handler(text="add_money")
async def add_money_start(call: types.CallbackQuery):
    await call.message.edit_text("Select Payment Method:", reply_markup=payment_methods())

@dp.callback_query_handler(lambda c: c.data.startswith('pay_'))
async def payment_instructions(call: types.CallbackQuery):
    method = call.data.split("_")[1].capitalize()
    instructions = (
        f"🏧 **{method} Payment**\n\n"
        "1. Send Money to: `017XXXXXXXX` (Personal)\n"
        "2. Send the Transaction ID (TrxID) to @Admin_Username\n"
        "3. Once verified, your balance will be updated automatically."
    )
    await call.message.edit_text(instructions, parse_mode="Markdown")

@dp.callback_query_handler(lambda c: c.data.startswith('buy_'))
async def buy_panel(call: types.CallbackQuery):
    pid = call.data.split("_")[1]
    user_id = call.from_user.id
    product = products[pid]
    
    if users_db[user_id]["balance"] >= product["price"]:
        users_db[user_id]["balance"] -= product["price"]
        await call.message.answer(f"✅ Purchase Success!\n\nHere is your {product['name']} Key: `VIP-AUTO-GEN-{user_id}`")
    else:
        await call.answer("❌ Insufficient Balance! Please add money first.", show_alert=True)

# Admin Broadcast (Pro Function)
@dp.message_handler(commands=['broadcast'], user_id=ADMIN_ID)
async def broadcast(message: types.Message):
    text = message.get_args()
    for user in users_db:
        try:
            await bot.send_message(user, f"📢 **Announcement**\n\n{text}", parse_mode="Markdown")
        except: continue

if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)
