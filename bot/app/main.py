"""Telegram bot entry point."""

import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

import bot.app.services.django_setup  # noqa: F401  Ensures backend apps are importable and Django is set up.

from bot.app.handlers.hr_admin import router as hr_admin_router
from bot.app.handlers.applications import router as applications_router
from bot.app.handlers.menu import router


async def register_candidate_commands(bot: Bot) -> None:
    descriptions = {
        "uz": (
            "Bosh menyuni ochish",
            "🤖 AI Maslahatchi — savol berish",
            "Tugallanmagan anketani qayta boshlash",
            "Umumiy e’lonlardan voz kechish",
            "Umumiy e’lonlarga obuna bo‘lish",
        ),
        "ru": (
            "Открыть главное меню",
            "🤖 AI Консультант — задать вопрос",
            "Перезапустить незавершённую анкету",
            "Отказаться от общих объявлений",
            "Подписаться на общие объявления",
        ),
        "en": (
            "Open the main menu",
            "🤖 AI Assistant — ask a question",
            "Restart the unfinished application",
            "Opt out of general announcements",
            "Opt in to general announcements",
        ),
    }
    default_commands = [
        BotCommand(command="start", description=descriptions["en"][0]),
        BotCommand(command="help", description=descriptions["en"][1]),
        BotCommand(command="restart", description=descriptions["en"][2]),
        BotCommand(command="announcements_off", description=descriptions["en"][3]),
        BotCommand(command="announcements_on", description=descriptions["en"][4]),
    ]
    await bot.set_my_commands(default_commands)
    for language, command_descriptions in descriptions.items():
        await bot.set_my_commands(
            [
                BotCommand(command="start", description=command_descriptions[0]),
                BotCommand(command="help", description=command_descriptions[1]),
                BotCommand(command="restart", description=command_descriptions[2]),
                BotCommand(command="announcements_off", description=command_descriptions[3]),
                BotCommand(command="announcements_on", description=command_descriptions[4]),
            ],
            language_code=language,
        )


async def main() -> None:
    token = os.getenv("BOT_TOKEN")
    if not token or not token.strip():
        raise RuntimeError(
            "BOT_TOKEN is not set. Add it to the project-root .env file "
            "or the process environment."
        )

    bot = Bot(token=token)
    await register_candidate_commands(bot)
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.include_router(hr_admin_router)
    dispatcher.include_router(router)
    dispatcher.include_router(applications_router)
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
