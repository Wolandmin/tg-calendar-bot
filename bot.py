import asyncio
import logging
import os
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import aiosqlite
from dateutil import parser
from dotenv import load_dotenv

# Логирование
logging.basicConfig(level=logging.INFO)

# Загружаем токен из .env (локально)
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler()


async def init_db():
    """Создаем таблицу событий, если её ещё нет."""
    async with aiosqlite.connect("calendar.db") as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER,
                event_time TEXT,
                text TEXT
            )
            """
        )
        await db.commit()


@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Привет! Я твой личный календарь.\n"
        "Напиши, например:  \"завтра 10:00 тренировка\"."
    )


@dp.message()
async def add_event(message: Message):
    text = message.text

    try:
        # Пытаемся вытащить дату/время из текста
        dt = parser.parse(text, dayfirst=True)  # 15.12 10:00 понимает как 15 декабря
    except Exception:
        await message.answer(
            "Не понял дату/время.\n"
            "Пример:  \"15.12 14:00 встреча\" или \"завтра 10:00 учеба\"."
        )
        return

    # Сохраняем в БД
    async with aiosqlite.connect("calendar.db") as db:
        await db.execute(
            "INSERT INTO events (chat_id, event_time, text) VALUES (?, ?, ?)",
            (message.chat.id, dt.isoformat(), text),
        )
        await db.commit()

    # Время напоминания (за 10 минут до события, если успеваем)
    remind_time = dt - timedelta(minutes=10)
    if remind_time < datetime.now():
        remind_time = datetime.now() + timedelta(seconds=5)

    scheduler.add_job(
        send_reminder,
        "date",
        run_date=remind_time,
        args=[message.chat.id, text],
    )

    await message.answer(f"Ок, записал событие на {dt}.\nНапомню заранее 😉")


async def send_reminder(chat_id: int, text: str):
    await bot.send_message(chat_id, f"Напоминание: {text}")


async def main():
    await init_db()
    scheduler.start()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
