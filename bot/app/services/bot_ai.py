"""Public-safe Target AI Assistant service for the Telegram bot."""

from __future__ import annotations

import asyncio
import logging

from asgiref.sync import sync_to_async

import bot.app.services.django_setup  # noqa: F401

from apps.api.ai_service import call_gemini
from apps.organization.models import Branch
from apps.vacancies.models import Vacancy

logger = logging.getLogger(__name__)


def _build_public_school_context() -> str:
    branches = list(
        Branch.objects.filter(is_active=True)
        .order_by("name")
        .values("name", "address")
    )
    vacancies = list(
        Vacancy.objects.select_related("branch", "department", "category")
        .filter(
            is_active=True,
            deleted_at__isnull=True,
            category__slug__in=("open", "hot"),
        )
        .order_by("-created_at")[:60]
    )

    lines: list[str] = [
        "=== TARGET INTERNATIONAL SCHOOL HAQIDA ===",
        "Target International School — O'zbekistondagi zamonaviy xalqaro maktablar tarmog'i.",
        "Asoschi: Behzod Jalilov.",
        "Asosiy yo'nalishlar: IT, tadbirkorlik, tillar (ingliz, rus, xitoy, arab), aniq va tabiiy fanlar, shaxsiy rivojlanish.",
        "O'quvchilar yoshiga emas, bilim darajasiga qarab guruhlanadi.",
        "",
        "=== BOT ORQALI ARIZA TOPSHIRISH BO'LIMLARI ===",
        "1. 🔥 Qaynoq ish o'rinlari — zudlik bilan kerak bo'lgan faol vakansiyalar (avval filial, so'ng vakansiya tanlanadi).",
        "2. 📋 Bo'sh ish o'rinlari — barcha filiallardagi faol vakansiyalar (avval filial, so'ng vakansiya tanlanadi).",
        "3. 🌟 Iste'dodlar zaxirasi — hozir mos vakansiya bo'lmasa ham, kelajakdagi ish o'rinlari uchun anketangizni qoldirish.",
        "4. 🎓 Amaliyot o'tash — talabalar va yosh mutaxassislar uchun stajirovka dasturi.",
        "5. 🤝 Xodim tavsiya qilish — tanishingizni Target jamoasiga tavsiya qilish.",
        "",
        f"=== FAOL FILIALLAR ({len(branches)} ta) ===",
    ]
    if branches:
        for b in branches:
            addr = (b.get("address") or "").strip() or "Manzil ko'rsatilmagan"
            lines.append(f"- {b['name']} | Manzil: {addr}")
    else:
        lines.append("- Hozircha faol filiallar ro'yxati kiritilmagan.")

    lines.append("")
    lines.append(f"=== HOZIRGI FAOL VAKANSIYALAR ({len(vacancies)} ta) ===")
    if vacancies:
        for v in vacancies:
            cat_label = "Qaynoq" if getattr(v.category, "slug", "") == "hot" else "Bo'sh"
            branch_name = v.branch.name if v.branch_id else "Barcha filiallar"
            dept_name = v.department.name if v.department_id else "Umumiy"
            req_short = (v.requirements or "").strip().replace("\n", " ")[:180]
            line = f"- [{cat_label}] {v.title} | Filial: {branch_name} | Bo'lim: {dept_name}"
            if req_short:
                line += f" | Talablar: {req_short}"
            lines.append(line)
    else:
        lines.append("- Hozirda ochiq vakansiyalar yo'q. Nomzodlar '🌟 Iste'dodlar zaxirasi' orqali ariza qoldirishlari mumkin.")

    return "\n".join(lines)


async def ask_target_bot_ai(
    question: str,
    language: str = "uz",
    history: list[dict[str, str]] | None = None,
) -> str:
    from apps.api.runtime_settings import get_runtime_settings

    cfg = await sync_to_async(get_runtime_settings)()
    if not cfg.get("bot_ai_enabled", True):
        return ""

    lang_map = {
        "uz": "O'zbek tilida (lotin alifbosida)",
        "ru": "На русском языке",
        "en": "In English",
    }
    target_lang = lang_map.get(language, lang_map["uz"])
    public_context = await sync_to_async(_build_public_school_context)()

    system_prompt = (
        "Sen Target International School Telegram botining rasmiy AI HR Maslahatchisisan.\n"
        f"Har doim foydalanuvchiga {target_lang} samimiy, aniq, qisqa va foydali javob ber.\n"
        "QOIDALAR:\n"
        "1. Faqat quyida berilgan real Target International School ma'lumotlariga tayan. O'ylab topilgan vakansiya, maosh yoki manzil aytma.\n"
        "2. Agar foydalanuvchi o'z kasbi yoki mutaxassisligini aytsa, faol vakansiyalar ichidan moslarini filial nomi bilan tavsiya qil.\n"
        "3. Agar aynan uning yo'nalishida hozir ochiq vakansiya bo'lmasa, '💼 Ish o'rinlari → 🌟 Iste'dodlar zaxirasi' orqali anketasini qoldirishni taklif qil.\n"
        "4. Maosh haqida so'ralsa, maosh suhbat jarayonida tajriba va malakaga qarab kelishilishini tushuntir.\n"
        "5. Telegram chat uchun qulay, ixcham formatda yoz (ko'pi bilan 2-3 qisqa xatboshi yoki punktlar). Murakkab Markdown jadvallardan foydalanma.\n"
        "6. Hech qachon boshqa nomzodlarning shaxsiy ma'lumotlari yoki ichki HR sirlari haqida gapirma.\n\n"
        f"{public_context}"
    )

    try:
        result_text = await asyncio.to_thread(
            call_gemini,
            system_prompt=system_prompt,
            user_prompt=question.strip(),
            language=language,
            history=history or [],
        )
        return (result_text or "").strip()
    except RuntimeError as exc:
        logger.warning("Target Bot AI error: %s", exc)
        raise
