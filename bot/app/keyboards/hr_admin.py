"""Inline keyboards for the Telegram HR admin panel."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def _markup(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _chunk_two(buttons: list[InlineKeyboardButton]) -> list[list[InlineKeyboardButton]]:
    return [buttons[i : i + 2] for i in range(0, len(buttons), 2)]


def admin_home(new_count: int = 0) -> InlineKeyboardMarkup:
    new_text = f"🔔 Yangi ({new_count})" if new_count > 0 else "🔔 Yangi arizalar"
    return _markup(
        [
            [
                InlineKeyboardButton(text="💼 Vakansiyalar", callback_data="hr:vlist"),
                InlineKeyboardButton(text="📥 Arizalar", callback_data="hr:applications"),
            ],
            [
                InlineKeyboardButton(text=new_text, callback_data="hr:new_applications"),
                InlineKeyboardButton(text="📢 E'lon berish", callback_data="hr:announcement_new"),
            ],
            [
                InlineKeyboardButton(text="📚 E'lonlar tarixi", callback_data="hr:announcements"),
            ],
        ]
    )


def announcement_history(
    rows: list[dict[str, object]],
    page: int = 1,
    total_pages: int = 1,
) -> InlineKeyboardMarkup:
    status_labels = {
        "draft": "Qoralama",
        "queued": "Navbatda",
        "sending": "Yuborilmoqda",
        "completed": "Yakunlandi",
        "completed_with_errors": "Xatolar bilan yakunlandi",
        "cancelled": "Bekor qilindi",
    }
    buttons = []
    for row in rows:
        preview = " ".join(str(row["text"]).split())
        if len(preview) > 42:
            preview = preview[:39] + "..."
        label = f"{status_labels.get(str(row['status']), str(row['status']))}: {preview}"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=label[:64],
                    callback_data=f"hr:announcement:{row['id']}",
                )
            ]
        )
    if total_pages > 1:
        navigation = []
        if page > 1:
            navigation.append(
                InlineKeyboardButton(
                    text="⬅️ Oldingi",
                    callback_data=f"hr:announcements:{page - 1}",
                )
            )
        navigation.append(
            InlineKeyboardButton(
                text=f"{page}/{total_pages}",
                callback_data="hr:noop",
            )
        )
        if page < total_pages:
            navigation.append(
                InlineKeyboardButton(
                    text="Keyingi ➡️",
                    callback_data=f"hr:announcements:{page + 1}",
                )
            )
        buttons.append(navigation)
    buttons.extend(
        [
            [
                InlineKeyboardButton(
                    text="➕ Yangi e'lon",
                    callback_data="hr:announcement_new",
                )
            ],
            [InlineKeyboardButton(text="⬅️ Asosiy menyu", callback_data="hr:home")],
        ]
    )
    return _markup(buttons)


def announcement_review(announcement_id: int) -> InlineKeyboardMarkup:
    return _markup(
        [
            [
                InlineKeyboardButton(
                    text="✏️ Tahrirlash",
                    callback_data=f"hr:announcement_edit:{announcement_id}",
                ),
                InlineKeyboardButton(
                    text="🌐 Tarjimalar",
                    callback_data=f"hr:announcement_translate:{announcement_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="❌ Bekor qilish",
                    callback_data=f"hr:announcement_cancel:{announcement_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="✅ Tasdiqlash va yuborish",
                    callback_data=f"hr:announcement_confirm:{announcement_id}",
                )
            ],
        ]
    )


def announcement_translation_picker(announcement_id: int) -> InlineKeyboardMarkup:
    return _markup(
        [
            [
                InlineKeyboardButton(
                    text="🇺🇿 O‘zbekcha",
                    callback_data=f"hr:announcement_translation:{announcement_id}:uz",
                ),
                InlineKeyboardButton(
                    text="🇷🇺 Русский",
                    callback_data=f"hr:announcement_translation:{announcement_id}:ru",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🇬🇧 English",
                    callback_data=f"hr:announcement_translation:{announcement_id}:en",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Ko‘rib chiqish",
                    callback_data=f"hr:announcement:{announcement_id}",
                )
            ],
        ]
    )


def announcement_detail() -> InlineKeyboardMarkup:
    return _markup(
        [
            [InlineKeyboardButton(text="⬅️ E'lonlar tarixi", callback_data="hr:announcements")],
            [InlineKeyboardButton(text="🏠 Asosiy menyu", callback_data="hr:home")],
        ]
    )


def vacancy_create_confirm() -> InlineKeyboardMarkup:
    return _markup(
        [
            [
                InlineKeyboardButton(text="💾 Saqlash", callback_data="hr:create_save"),
                InlineKeyboardButton(text="❌ Bekor qilish", callback_data="hr:create_cancel"),
            ]
        ]
    )


def applications_list(
    rows: list[dict[str, object]],
    page: int = 1,
    per_page: int = 8,
    is_new_only: bool = False,
    total_count: int | None = None,
) -> InlineKeyboardMarkup:
    if per_page < 1:
        raise ValueError("per_page must be positive")
    total = len(rows) if total_count is None else max(0, total_count)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    end = start + per_page
    page_rows = rows[start:end] if total_count is None else rows

    action_prefix = "new_apps" if is_new_only else "apps"
    buttons = []
    status_icons = {
        "new": "🆕",
        "reviewing": "🟡",
        "shortlisted": "⭐",
        "interview": "🎙",
        "accepted": "✅",
        "rejected": "❌",
    }
    for r in page_rows:
        name = " ".join(filter(None, [str(r.get("applicant__first_name") or ""), str(r.get("applicant__last_name") or "")])).strip()
        if not name:
            name = f"@{r['applicant__username']}" if r.get("applicant__username") else f"ID:{r['applicant__telegram_user_id']}"
        icon = status_icons.get(str(r.get("hr_status")), "")
        vac_title = str(r.get("vacancy__title") or "")
        btn_text = f"#{r['id']} {name[:16]} | {vac_title[:16]} {icon}".strip()
        if len(btn_text) > 64:
            btn_text = f"{btn_text[:61]}..."
        buttons.append([InlineKeyboardButton(text=btn_text, callback_data=f"hr:application:{r['id']}")])

    if total_pages > 1:
        nav_row = []
        if page > 1:
            nav_row.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"hr:{action_prefix}:{page - 1}"))
        nav_row.append(InlineKeyboardButton(text=f"{page}/{total_pages}", callback_data="hr:noop"))
        if page < total_pages:
            nav_row.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"hr:{action_prefix}:{page + 1}"))
        buttons.append(nav_row)

    buttons.append([InlineKeyboardButton(text="⬅️ Asosiy menyu", callback_data="hr:home")])
    return _markup(buttons)


def application_detail(application_id: int) -> InlineKeyboardMarkup:
    return _markup([[InlineKeyboardButton(text="⬅️ Arizalar", callback_data="hr:applications")]])


def application_detail_actions(application_id: int, media_count: int = 0) -> InlineKeyboardMarkup:
    rows = []
    if media_count > 0:
        rows.append([
            InlineKeyboardButton(
                text=f"📁 Biriktirilgan fayllarni ko‘rish ({media_count} ta)",
                callback_data=f"hr:app_media:{application_id}",
            )
        ])
    rows.append([
        InlineKeyboardButton(
            text="🔄 Holatni o‘zgartirish",
            callback_data=f"hr:app_status:{application_id}",
        )
    ])
    rows.append([
        InlineKeyboardButton(text="⬅️ Arizalar", callback_data="hr:applications"),
        InlineKeyboardButton(text="🏠 Asosiy menyu", callback_data="hr:home"),
    ])
    return _markup(rows)


def application_status_picker(application_id: int) -> InlineKeyboardMarkup:
    return _markup([
        [
            InlineKeyboardButton(text="🆕 Yangi", callback_data=f"hr:set_status:{application_id}:new"),
            InlineKeyboardButton(text="🟡 Ko‘rib chiqilmoqda", callback_data=f"hr:set_status:{application_id}:reviewing"),
        ],
        [
            InlineKeyboardButton(text="⭐ Saralangan", callback_data=f"hr:set_status:{application_id}:shortlisted"),
            InlineKeyboardButton(text="🎙 Suhbat", callback_data=f"hr:set_status:{application_id}:interview"),
        ],
        [
            InlineKeyboardButton(text="✅ Qabul qilindi", callback_data=f"hr:set_status:{application_id}:accepted"),
            InlineKeyboardButton(text="❌ Rad etildi", callback_data=f"hr:set_status:{application_id}:rejected"),
        ],
        [
            InlineKeyboardButton(text="⬅️ Arizaga qaytish", callback_data=f"hr:application:{application_id}")
        ]
    ])


def vacancy_list(vacancies: list[dict[str, object]]) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(
            text=f"{'✅' if row['is_active'] else '⏸'} {row['title']}",
            callback_data=f"hr:v:{row['id']}",
        )
        for row in vacancies
    ]
    rows = _chunk_two(buttons)
    rows.extend(
        [
            [
                InlineKeyboardButton(text="➕ Vakansiya qo‘shish", callback_data="hr:vadd"),
                InlineKeyboardButton(text="🗂 Kategoriyalar", callback_data="hr:clist"),
            ],
            [InlineKeyboardButton(text="⬅️ Asosiy menyu", callback_data="hr:home")],
        ]
    )
    return _markup(rows)


def vacancy_actions(vacancy: dict[str, object], is_super: bool = False) -> InlineKeyboardMarkup:
    vacancy_id = int(vacancy["id"])
    status_label = "⏸ Faolsizlantirish" if vacancy["is_active"] else "✅ Faollashtirish"
    expected_active = 1 if vacancy["is_active"] else 0
    buttons = [
        [
            InlineKeyboardButton(text="✏️ Tahrirlash", callback_data=f"hr:vedit:{vacancy_id}"),
            InlineKeyboardButton(text="❓ Savollar", callback_data=f"hr:qv:{vacancy_id}"),
        ],
        [
            InlineKeyboardButton(
                text=status_label,
                callback_data=f"hr:vtoggle:{vacancy_id}:{expected_active}",
            ),
            InlineKeyboardButton(text="🗄 Arxivlash", callback_data=f"hr:vdelete:{vacancy_id}"),
        ],
    ]
    if is_super:
        buttons.append([
            InlineKeyboardButton(text="🗑 Butunlay o‘chirish", callback_data=f"hr:vhard_delete:{vacancy_id}")
        ])
    buttons.append([
        InlineKeyboardButton(text="⬅️ Vakansiyalar", callback_data="hr:vlist"),
        InlineKeyboardButton(text="🏠 Asosiy menyu", callback_data="hr:home"),
    ])
    return _markup(buttons)


def vacancy_archive_confirmation(vacancy_id: int) -> InlineKeyboardMarkup:
    return _markup(
        [
            [
                InlineKeyboardButton(
                    text="🗄 Ha, arxivlash",
                    callback_data=f"hr:vdelete_confirm:{vacancy_id}",
                ),
                InlineKeyboardButton(
                    text="❌ Bekor qilish",
                    callback_data=f"hr:v:{vacancy_id}",
                ),
            ]
        ]
    )


def vacancy_hard_delete_confirmation(vacancy_id: int) -> InlineKeyboardMarkup:
    return _markup(
        [
            [
                InlineKeyboardButton(
                    text="🔥 Ha, butunlay o‘chirish",
                    callback_data=f"hr:vhard_delete_confirm:{vacancy_id}",
                ),
                InlineKeyboardButton(
                    text="❌ Bekor qilish",
                    callback_data=f"hr:v:{vacancy_id}",
                ),
            ]
        ]
    )


def vacancy_fields(vacancy_id: int) -> InlineKeyboardMarkup:
    return _markup(
        [
            [
                InlineKeyboardButton(text="📝 Nomi", callback_data=f"hr:edit:{vacancy_id}:title"),
                InlineKeyboardButton(text="🗂 Kategoriya", callback_data=f"hr:edit:{vacancy_id}:category"),
            ],
            [
                InlineKeyboardButton(text="📍 Filial", callback_data=f"hr:edit:{vacancy_id}:branch"),
                InlineKeyboardButton(text="🏬 Bo‘lim", callback_data=f"hr:edit:{vacancy_id}:department"),
            ],
            [
                InlineKeyboardButton(text="📋 Talablar", callback_data=f"hr:edit:{vacancy_id}:requirements"),
                InlineKeyboardButton(text="📄 Tavsif", callback_data=f"hr:edit:{vacancy_id}:description"),
            ],
            [InlineKeyboardButton(text="⬅️ Vakansiya", callback_data=f"hr:v:{vacancy_id}")],
        ]
    )


def category_list(categories: list[dict[str, object]]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{'✅' if row['is_active'] else '⏸'} {row['name']}",
                callback_data=f"hr:c:{row['id']}",
            )
        ]
        for row in categories
    ]
    rows.extend(
        [
            [InlineKeyboardButton(text="➕ Kategoriya", callback_data="hr:cadd")],
            [InlineKeyboardButton(text="⬅️ Panel", callback_data="hr:home")],
        ]
    )
    return _markup(rows)


def category_actions(category_id: int, is_active: bool) -> InlineKeyboardMarkup:
    toggle = "⏸ Faolsizlantirish" if is_active else "✅ Faollashtirish"
    return _markup(
        [
            [InlineKeyboardButton(text="✏️ Nomini o‘zgartirish", callback_data=f"hr:cedit:{category_id}")],
            [
                InlineKeyboardButton(
                    text=toggle,
                    callback_data=f"hr:ctoggle:{category_id}:{1 if is_active else 0}",
                )
            ],
            [InlineKeyboardButton(text="🗑 O‘chirish", callback_data=f"hr:cdelete:{category_id}")],
            [InlineKeyboardButton(text="⬅️ Kategoriyalar", callback_data="hr:clist")],
        ]
    )


def question_list(vacancy_id: int, questions: list[dict[str, object]]) -> InlineKeyboardMarkup:
    rows = []
    for row in questions:
        label = f"{row['position']}. {row['text']}"
        if len(label) > 64:
            label = label[:61] + "..."
        rows.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=(
                        "hr:noop"
                        if row.get("is_general")
                        else f"hr:q:{row['id']}"
                    ),
                )
            ]
        )
    rows.extend(
        [
            [InlineKeyboardButton(text="➕ Savol", callback_data=f"hr:qadd:{vacancy_id}")],
            [InlineKeyboardButton(text="⬅️ Vakansiya", callback_data=f"hr:v:{vacancy_id}")],
        ]
    )
    return _markup(rows)


def question_actions(question_id: int, vacancy_id: int) -> InlineKeyboardMarkup:
    return _markup(
        [
            [
                InlineKeyboardButton(text="✏️ Matn", callback_data=f"hr:qedit:{question_id}:text"),
                InlineKeyboardButton(text="🔢 Tartib", callback_data=f"hr:qedit:{question_id}:position"),
            ],
            [
                InlineKeyboardButton(text="☑️ Majburiyligi", callback_data=f"hr:qrequired:{question_id}"),
                InlineKeyboardButton(text="🧩 Turi", callback_data=f"hr:qtypeedit:{question_id}"),
            ],
            [
                InlineKeyboardButton(text="📝 Variantlar", callback_data=f"hr:qoptions:{question_id}"),
                InlineKeyboardButton(text="🗑 O‘chirish", callback_data=f"hr:qdelete:{question_id}"),
            ],
            [InlineKeyboardButton(text="⬅️ Savollar", callback_data=f"hr:qv:{vacancy_id}")],
        ]
    )


def category_picker(
    categories: list[dict[str, object]],
    action: str,
    cancel_callback: str = "hr:cancel",
) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(
            text=str(row["name"]),
            callback_data=f"hr:{action}:{row['id']}",
        )
        for row in categories
        if row["is_active"]
    ]
    rows = _chunk_two(buttons)
    if not rows:
        rows.append([InlineKeyboardButton(text="⬅️ Panel", callback_data="hr:home")])
    rows.append([InlineKeyboardButton(text="❌ Bekor qilish", callback_data=cancel_callback)])
    return _markup(rows)


def branch_picker(
    branches: list[dict[str, object]],
    action: str,
    cancel_callback: str = "hr:cancel",
) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(
            text=str(row["name"]),
            callback_data=f"hr:{action}:{row['id']}",
        )
        for row in branches
    ]
    rows = _chunk_two(buttons)
    if not rows:
        rows.append([InlineKeyboardButton(text="⬅️ Panel", callback_data="hr:home")])
    rows.append([InlineKeyboardButton(text="❌ Bekor qilish", callback_data=cancel_callback)])
    return _markup(rows)


def department_picker(
    departments: list[dict[str, object]],
    action: str,
    cancel_callback: str = "hr:cancel",
) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(
            text=str(row["name"]),
            callback_data=f"hr:{action}:{row['id']}",
        )
        for row in departments
    ]
    rows = _chunk_two(buttons)
    rows.append(
        [
            InlineKeyboardButton(text="Bo‘limsiz", callback_data=f"hr:{action}:0"),
            InlineKeyboardButton(text="❌ Bekor qilish", callback_data=cancel_callback),
        ]
    )
    return _markup(rows)


def question_type_picker(
    types: list[tuple[str, str]],
    prefix: str,
    cancel_callback: str = "hr:cancel",
) -> InlineKeyboardMarkup:
    labels = {
        "short_text": "📝 Qisqa matn",
        "long_text": "📄 Uzun matn",
        "number": "🔢 Raqam",
        "yes_no": "⚖️ Ha / Yo‘q",
        "single_choice": "🔘 Bitta variant",
        "multiple_choice": "☑️ Bir nechta",
        "date": "📅 Sana",
        "phone": "📞 Telefon",
        "file": "📎 Fayl",
        "photo": "📷 Rasm",
        "video": "🎥 Video",
        "url": "🔗 Havola",
    }
    buttons = [
        InlineKeyboardButton(
            text=labels.get(key, label),
            callback_data=f"hr:{prefix}:{key}",
        )
        for key, label in types
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton(text="❌ Bekor qilish", callback_data=cancel_callback)])
    return _markup(rows)


def required_picker(
    prefix: str,
    cancel_callback: str = "hr:cancel",
) -> InlineKeyboardMarkup:
    return _markup(
        [
            [
                InlineKeyboardButton(text="✅ Ha", callback_data=f"hr:{prefix}:1"),
                InlineKeyboardButton(text="➖ Yo‘q", callback_data=f"hr:{prefix}:0"),
            ],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data=cancel_callback)],
        ]
    )


def input_cancel(cancel_callback: str = "hr:cancel") -> InlineKeyboardMarkup:
    return _markup(
        [[InlineKeyboardButton(text="❌ Bekor qilish", callback_data=cancel_callback)]]
    )
