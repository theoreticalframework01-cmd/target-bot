import asyncio
import os
from dotenv import load_dotenv
from aiogram import Bot

load_dotenv(".env")

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = 6941252714

MESSAGE = """📢 TARGET INTERNATIONAL SCHOOL — USTOZLAR ISHGA TAKLIF ETILADI!

Target International School jamoasiga o‘z fanini chuqur biladigan, darslarni samarali tashkil eta oladigan va o‘quvchilarning rivojlanishiga hissa qo‘shishni istaydigan ustozlarni taklif qilamiz.

Biz mas’uliyatli, o‘z ustida ishlaydigan va zamonaviy ta’lim usullariga qiziqadigan mutaxassislarni izlayapmiz.

Agar siz ham bilim va tajribangiz bilan jamoamizga qo‘shilishni istasangiz, ariza topshirish uchun bot orqali ro‘yxatdan o‘ting.

📩 Ariza topshirish: @TargetHRBot

Target International School
"""

async def main():
    if not BOT_TOKEN:
        print("XATO: BOT_TOKEN topilmadi.")
        return

    bot = Bot(token=BOT_TOKEN)
    try:
        await bot.send_message(CHAT_ID, MESSAGE)
        print("E'lon muvaffaqiyatli yuborildi!")
    except Exception as error:
        print(f"Xabar yuborilmadi: {error}")
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
