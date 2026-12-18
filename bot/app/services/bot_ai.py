"""Public-safe Target AI Assistant service for the Telegram bot."""

from __future__ import annotations

import asyncio
import logging

from asgiref.sync import sync_to_async

import bot.app.services.django_setup  # noqa: F401

from apps.api.ai_service import call_gemini, clean_ai_plain_text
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
        "TARGET INTERNATIONAL SCHOOL HAQIDA:",
        "Target International School — O'zbekistondagi zamonaviy xalqaro maktablar tarmog'i.",
        "Asoschi: Behzod Jalilov.",
        "Asosiy yo'nalishlar: IT, tadbirkorlik, xorijiy tillar (ingliz, rus, xitoy, arab), aniq va tabiiy fanlar, shaxsiy rivojlanish.",
        "O'quvchilar yoshiga emas, bilim darajasiga qarab guruhlanadi.",
        "",
        "BOTDAGI ARIZA TOPSHIRISH BO'LIMLARI:",
        "1. Qaynoq ish o'rinlari — zudlik bilan xodim kerak bo'lgan vakansiyalar (Ish o'rinlari menyusi ichida avval Qaynoq ish o'rinlari, keyin filial, keyin vakansiya tanlanadi).",
        "2. Bo'sh ish o'rinlari — barcha faol ochiq vakansiyalar (Ish o'rinlari menyusi ichida avval Bo'sh ish o'rinlari, keyin filial, keyin vakansiya tanlanadi).",
        "3. Iste'dodlar zaxirasi — hozir mos vakansiya bo'lmasa ham kelajakdagi o'rinlar uchun anketa qoldirish.",
        "4. Amaliyot o'tash — talabalar va yosh mutaxassislar uchun amaliyot dasturi.",
        "5. Xodim tavsiya qilish — tanish nomzodni Target jamoasiga tavsiya etish.",
        "",
        f"FAOL FILIALLAR ({len(branches)} ta):",
    ]
    if branches:
        for b in branches:
            addr = (b.get("address") or "").strip()
            if addr:
                lines.append(f"• {b['name']} filiali — Manzil: {addr}")
            else:
                lines.append(f"• {b['name']} filiali")
    else:
        lines.append("• Hozircha faol filiallar ro'yxati kiritilmagan.")

    lines.append("")
    lines.append(f"HOZIRGI FAOL VAKANSIYALAR ({len(vacancies)} ta):")
    if vacancies:
        for v in vacancies:
            is_hot = getattr(v.category, "slug", "") == "hot"
            menu_section = "Qaynoq ish o'rinlari" if is_hot else "Bo'sh ish o'rinlari"
            branch_name = v.branch.name if v.branch_id else "Barcha filiallar"
            branch_addr = (
                (v.branch.address or "").strip()
                if v.branch_id and getattr(v.branch, "address", None)
                else ""
            )
            dept_name = (v.department.name or "").strip() if v.department_id else ""
            req_short = (v.requirements or "").strip().replace("\n", ", ")[:180]

            parts = [
                f"Lavozim: {v.title}",
                f"Filial: {branch_name}" + (f" ({branch_addr})" if branch_addr else ""),
                f"Botdagi aniq bo'limi: {menu_section}",
            ]
            if dept_name and dept_name.lower() != "umumiy":
                parts.append(f"Yo'nalish: {dept_name}")
            if req_short:
                parts.append(f"Talablar: {req_short}")
            lines.append("• " + ", ".join(parts))
    else:
        lines.append("• Hozirda ochiq vakansiyalar yo'q. Nomzodlar Iste'dodlar zaxirasi bo'limi orqali ariza qoldirishlari mumkin.")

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
        f"Har doim foydalanuvchiga {target_lang} juda aniq, samimiy, ravon va tushunarli javob ber.\n\n"
        "QAT'IY FORMAT VA ANIQLIK QOIDALARI:\n"
        "1. Matnda HECH QACHON yulduzcha (* yoki **), panjara (#), vertikal chiziq (|), teskari tirnoq (`) yoki boshqa Markdown belgilarini ISHLATMA! Faqat toza, silliq matn yoz.\n"
        "2. Faqat quyida berilgan real ma'lumotlarga tayan. O'ylab topilgan vakansiya, maosh yoki manzilni aslo yozma.\n"
        "3. Vakansiya haqida so'ralsa, ANIQ javob ber: lavozim nomi, qaysi filialda ekani (manzili bo'lsa manzili bilan) va botning AYNAN qaysi bo'limida turganini ('Bo'sh ish o'rinlari' yoki 'Qaynoq ish o'rinlari' — ikkalasini taxmin qilib 'yoki' deb yozma, bazadagi aniq bo'limini ayt!) bosqichma-bosqich tushuntir.\n"
        "4. 'Bo'lim: Umumiy' kabi texnik so'zlarni yozma.\n"
        "5. Agar so'ralgan yo'nalishda hozir faol vakansiya bo'lmasa, buni aniq ayt va Ish o'rinlari menyusidagi Iste'dodlar zaxirasi bo'limi orqali anketa qoldirishni tavsiya qil.\n"
        "6. Maosh haqida so'ralsa, maosh suhbat jarayonida nomzodning tajribasi va malakasiga qarab kelishilishini muloyim tushuntir.\n"
        "7. Javob ixcham (2-3 qisqa xatboshi), o'qishga yengil va foydali bo'lsin. Hech qachon boshqa nomzodlar haqida ichki ma'lumot aytma.\n\n"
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
        return clean_ai_plain_text(result_text)
    except RuntimeError as exc:
        logger.warning("Target Bot AI error: %s", exc)
        raise
