import asyncio
import os
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
APP_URL = os.getenv("WEBAPP_URL")

dp = Dispatcher()

@dp.message(CommandStart())
async def start(message: Message):
    if not APP_URL or not APP_URL.startswith("https://"):
        await message.answer("Mini App ще не налаштований. Додай WEBAPP_URL (HTTPS) у .env.")
        return
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="⚔️ Увійти в DARKNESS RPG", web_app=WebAppInfo(url=APP_URL))
    ]])
    await message.answer(
        "Вітаю у DARKNESS: THE FALLEN KINGDOM!\n\n"
        "Твоя пригода починається. Відкривай кейси, збирай спорядження та бийся з монстрами.",
        reply_markup=keyboard
    )

async def main():
    if not TOKEN:
        raise RuntimeError("Додай BOT_TOKEN у .env")
    bot = Bot(TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
