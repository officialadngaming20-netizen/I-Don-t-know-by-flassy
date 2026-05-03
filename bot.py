import os
import sqlite3
import logging
from aiogram import Bot, Dispatcher, types, executor
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# --- CONFIGURATION ---
API_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN, parse_mode="HTML")
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# --- DATABASE SETUP ---
db = sqlite3.connect("store.db", check_same_thread=False)
cursor = db.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS users 
    (id INTEGER PRIMARY KEY, balance REAL DEFAULT 0, ref_by INTEGER, total_spent REAL DEFAULT 0)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS products 
    (id INTEGER PRIMARY KEY AUTO_INCREMENT, name TEXT, category TEXT, price REAL, content TEXT, type TEXT)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS deposits 
    (id INTEGER PRIMARY KEY, user_id INTEGER, amount REAL, method TEXT, trxid TEXT, status TEXT)''')
db.commit()

# --- STATES ---
class AdminState(StatesGroup):
    add_product_name = State()
    add_product_price = State()
    add_product_content = State()
    broadcast = State()

class DepositState(StatesGroup):
    amount = State()
    trxid = State()

# --- KEYBOARDS ---
def main_menu(user_id):
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("🛍 Shop", callback_data="shop"),
        InlineKeyboardButton("💰 Wallet", callback_data="wallet"),
        InlineKeyboardButton("📦 My Orders", callback_data="orders"),
        InlineKeyboardButton("👥 Referral", callback_data="ref"),
        InlineKeyboardButton("💬 Support", callback_data="support")
    )
    if user_id == ADMIN_ID:
        kb.add(InlineKeyboardButton("👨‍💼 Admin Panel", callback_data="admin_main"))
    return kb

# --- START COMMAND ---
@dp.message_handler(commands=['start'])
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    ref_id = message.get_args()
    
    cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
    if not cursor.fetchone():
        ref_by = int(ref_id) if ref_id and ref_id.isdigit() else None
        cursor.execute("INSERT INTO users (id, ref_by) VALUES (?, ?)", (user_id, ref_by))
        db.commit()
    
    await message.answer(f"🔥 <b>Welcome to FF Pro Panel Store!</b>\n\nDirect bKash/Nagad/Rocket integration. Fast delivery.", 
                         reply_markup=main_menu(user_id))

# --- WALLET & DEPOSIT SYSTEM ---
@dp.callback_query_handler(text="wallet")
async def wallet_home(call: types.CallbackQuery):
    cursor.execute("SELECT balance FROM users WHERE id = ?", (call.from_user.id,))
    balance = cursor.fetchone()[0]
    kb = InlineKeyboardMarkup().add(InlineKeyboardButton("➕ Add Money (bKash/Nagad/Rocket)", callback_data="dep_start"))
    await call.message.edit_text(f"💰 <b>Your Wallet</b>\n\nCurrent Balance: <b>{balance} BDT</b>", reply_markup=kb)

@dp.callback_query_handler(text="dep_start")
async def dep_amount(call: types.CallbackQuery):
    await call.message.answer("Enter amount to deposit (Min 10 BDT):")
    await DepositState.amount.set()

@dp.message_handler(state=DepositState.amount)
async def dep_trx(message: types.Message, state: FSMContext):
    await state.update_data(amount=message.text)
    await message.answer("<b>Payment Numbers:</b>\n\nBkash: 017xxxxxxxx\nNagad: 018xxxxxxxx\n\nSend money then enter <b>Transaction ID:</b>")
    await DepositState.trxid.set()

@dp.message_handler(state=DepositState.trxid)
async def dep_final(message: types.Message, state: FSMContext):
    data = await state.get_data()
    amount = data['amount']
    trxid = message.text
    
    # Notify Admin for Approval
    kb = InlineKeyboardMarkup().add(
        InlineKeyboardButton("✅ Approve", callback_data=f"app_{message.from_user.id}_{amount}"),
        InlineKeyboardButton("❌ Reject", callback_data=f"rej_{message.from_user.id}")
    )
    await bot.send_message(ADMIN_ID, f"🔔 <b>New Deposit Request!</b>\nUser: {message.from_user.id}\nAmount: {amount}\nTrxID: {trxid}", reply_markup=kb)
    await message.answer("✅ Request sent! Waiting for admin approval.")
    await state.finish()

# --- ADMIN PANEL ---
@dp.callback_query_handler(text="admin_main")
async def admin_main(call: types.CallbackQuery):
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("➕ Add Product", callback_data="add_prod"),
        InlineKeyboardButton("📢 Broadcast", callback_data="bc_start"),
        InlineKeyboardButton("📊 Analytics", callback_data="stats")
    )
    await call.message.edit_text("👨‍💼 <b>Admin Dashboard</b>", reply_markup=kb)

@dp.callback_query_handler(lambda c: c.data.startswith('app_'))
async def approve_dep(call: types.CallbackQuery):
    _, uid, amt = call.data.split("_")
    cursor.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (amt, uid))
    db.commit()
    await bot.send_message(uid, f"✅ <b>Deposit Approved!</b>\n{amt} BDT added to your wallet.")
    await call.message.edit_text(f"Approved {amt} BDT for {uid}")

# --- REFERRAL SYSTEM ---
@dp.callback_query_handler(text="ref")
async def ref_system(call: types.CallbackQuery):
    bot_username = (await bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start={call.from_user.id}"
    await call.message.edit_text(f"👥 <b>Referral Program</b>\n\nInvite friends and get 5% bonus on their purchases!\n\nLink: <code>{ref_link}</code>")

# --- BROADCAST SYSTEM ---
@dp.callback_query_handler(text="bc_start")
async def bc_init(call: types.CallbackQuery):
    await call.message.answer("Enter message to broadcast to all users:")
    await AdminState.broadcast.set()

@dp.message_handler(state=AdminState.broadcast)
async def bc_final(message: types.Message, state: FSMContext):
    cursor.execute("SELECT id FROM users")
    users = cursor.fetchall()
    count = 0
    for user in users:
        try:
            await bot.send_message(user[0], message.text)
            count += 1
        except: continue
    await message.answer(f"✅ Broadcast sent to {count} users.")
    await state.finish()

if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)
