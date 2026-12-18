from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from bot.app.services.i18n import LANGUAGE_BUTTONS, LANGUAGES, translate


def _markup(rows: list[list[KeyboardButton]]) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        one_time_keyboard=True,
        is_persistent=False,
    )


def _button(text: str) -> KeyboardButton:
    return KeyboardButton(text=text)


def _navigation(language: str) -> list[list[KeyboardButton]]:
    return [
        [_button(translate(language, "back"))],
        [_button(translate(language, "app_main_menu"))],
    ]


def start_menu(language: str) -> ReplyKeyboardMarkup:
    return _markup(
        [
            [
                _button(translate(language, "about")),
                _button(translate(language, "branches")),
            ],
            [
                _button(translate(language, "vacancies")),
                _button(translate(language, "language")),
            ],
            [
                _button(translate(language, "ai_assistant")),
                _button(translate(language, "my_status")),
            ],
        ]
    )


def section_menu(language: str) -> ReplyKeyboardMarkup:
    return _markup(_navigation(language))


def branches_menu(
    branch_options: list[tuple[str, int]],
    language: str,
) -> ReplyKeyboardMarkup:
    rows = [
        [_button(name)] for name, _ in branch_options
    ]
    rows.extend(_navigation(language))
    return _markup(rows)


def vacancy_categories_menu(language: str) -> ReplyKeyboardMarkup:
    return _markup(
        [
            [
                _button(translate(language, "vacancies_hot_category")),
                _button(translate(language, "vacancies_open_category")),
            ],
            [
                _button(translate(language, "vacancies_talent_category")),
                _button(translate(language, "vacancies_internship_category")),
            ],
            [
                _button(translate(language, "vacancies_referral_category"))
            ],
            [_button(translate(language, "back"))],
            [_button(translate(language, "app_main_menu"))],
        ]
    )


def vacancy_list_menu(
    vacancies: list[dict[str, str | int]],
    language: str,
) -> ReplyKeyboardMarkup:
    buttons = [
        _button(str(vacancy.get("button", vacancy["title"])))
        for vacancy in vacancies
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.extend(_navigation(language))
    return _markup(rows)


def vacancy_detail_menu(language: str) -> ReplyKeyboardMarkup:
    return _markup(
        [
            [_button(translate(language, "vacancy_apply"))],
            *_navigation(language),
        ]
    )


def language_menu(language: str) -> ReplyKeyboardMarkup:
    rows = [
        [_button(LANGUAGE_BUTTONS[locale])]
        for locale in LANGUAGES
    ]
    rows.extend(_navigation(language))
    return _markup(rows)


def restart_confirmation_menu(language: str) -> ReplyKeyboardMarkup:
    return _markup(
        [
            [_button(translate(language, "restart_confirm"))],
            [_button(translate(language, "restart_cancel"))],
        ]
    )
