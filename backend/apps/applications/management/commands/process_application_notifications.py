import asyncio
import os

from aiogram import Bot
from django.core.management.base import BaseCommand, CommandError

from bot.app.services.application_notifications import (
    process_due_application_notifications,
)
from bot.app.services.broadcast_announcements import process_due_broadcast_deliveries


class Command(BaseCommand):
    help = "Deliver queued application notifications and announcements."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            help="Process one due batch of each notification type, then exit.",
        )
        parser.add_argument(
            "--poll-interval",
            type=float,
            default=5.0,
            help="Seconds between database polls in continuous mode (default: 5).",
        )

    def handle(self, *args, **options):
        token = os.environ.get("BOT_TOKEN", "").strip()
        if not token:
            raise CommandError("Set BOT_TOKEN before starting the notification worker.")
        if options["poll_interval"] <= 0:
            raise CommandError("--poll-interval must be positive.")

        asyncio.run(self._run(token, options["once"], options["poll_interval"]))

    async def _run(self, token: str, once: bool, poll_interval: float) -> None:
        bot = Bot(token=token)
        try:
            while True:
                await process_due_application_notifications(
                    bot,
                    max_deliveries=20,
                )
                await process_due_broadcast_deliveries(bot)
                if once:
                    return
                await asyncio.sleep(poll_interval)
        finally:
            await bot.session.close()
