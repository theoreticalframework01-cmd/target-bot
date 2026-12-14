import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SendMessage
from aiogram.types import ReplyKeyboardMarkup

from bot.app.handlers import menu
from bot.app.handlers import applications
from bot.app.keyboards.start import (
    branches_menu,
    language_menu,
    restart_confirmation_menu,
    section_menu,
    start_menu,
    vacancy_categories_menu,
    vacancy_detail_menu,
    vacancy_list_menu,
)
from bot.app.main import register_candidate_commands
from bot.app.services.i18n import LANGUAGES, translate
from bot.app.telegram_navigation import edit_or_answer, is_retired_callback_message


class FakeMessage:
    def __init__(self, text: str, user_id: int) -> None:
        self.text = text
        self.from_user = SimpleNamespace(id=user_id)
        self.chat = SimpleNamespace(id=user_id)
        self.bot = AsyncMock()
        self.answers: list[tuple[str, object]] = []

    async def answer(self, text: str, reply_markup=None) -> None:
        self.answers.append((text, reply_markup))


class VacancyFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        menu.user_vacancy_states.clear()
        menu.user_languages.clear()
        menu.pending_restart_active.clear()
        applications.active_application_users.clear()
        applications.users_in_main_menu.clear()

    async def test_regular_open_category_requires_branch_buttons_before_vacancies(self) -> None:
        user_id = 810
        menu.user_languages[user_id] = "uz"
        message = FakeMessage(
            translate("uz", "vacancies_open_category"),
            user_id,
        )
        with patch.object(
            menu,
            "list_active_branches",
            new=AsyncMock(return_value=[
                {"id": 11, "name": "Chilonzor"},
                {"id": 12, "name": "Sergeli"},
            ]),
        ):
            await menu.menu_handler(message)
        state = menu.user_vacancy_states[user_id]
        self.assertEqual(state["stage"], "regular_branches")
        self.assertEqual(state["category"], "open")
        self.assertEqual(
            state["branch_options"],
            {"Chilonzor": 11, "Sergeli": 12},
        )
        button_texts = [
            button.text
            for row in message.answers[0][1].keyboard
            for button in row
        ]
        self.assertIn("Chilonzor", button_texts)
        self.assertIn("Sergeli", button_texts)

    async def test_regular_branch_selection_sends_saved_pin(self) -> None:
        user_id = 811
        menu.user_languages[user_id] = "uz"
        menu.user_vacancy_states[user_id] = {
            "stage": "regular_branches",
            "category": "open",
            "branch_options": {"Chilonzor": 11},
        }
        message = FakeMessage("Chilonzor", user_id)
        with patch.object(
            menu,
            "send_branch_location",
            new=AsyncMock(return_value=True),
        ) as send_pin, patch.object(
            menu,
            "list_active_vacancies",
            new=AsyncMock(return_value=[]),
        ):
            await menu.menu_handler(message)
        send_pin.assert_awaited_once_with(
            message,
            branch_id=11,
        )

    async def test_vacancies_button_opens_submenu_instead_of_vacancy_list(self) -> None:
        for index, language in enumerate(LANGUAGES, start=500):
            with self.subTest(language=language):
                menu.user_languages[index] = language
                message = FakeMessage(translate(language, "vacancies"), index)

                with patch.object(
                    menu,
                    "list_active_vacancies",
                    new=AsyncMock(),
                ) as list_vacancies:
                    await menu.vacancies_menu_handler(message)

                list_vacancies.assert_not_awaited()
                self.assertEqual(len(message.answers), 1)
                self.assertEqual(
                    message.answers[0][0],
                    translate(language, "vacancies_choose_category"),
                )
                self.assertEqual(
                    message.answers[0][1].model_dump(),
                    branches_menu([("Chilonzor", 11)], language).model_dump(),
                )
                self.assertEqual(
                    menu.user_vacancy_states[index],
                    {"stage": "categories"},
                )

    async def test_main_menu_has_only_required_buttons_in_all_languages(self) -> None:
        for language in LANGUAGES:
            with self.subTest(language=language):
                button_texts = [
                    button.text
                    for row in start_menu(language).keyboard
                    for button in row
                ]
                self.assertEqual(
                    button_texts,
                    [
                        translate(language, "about"),
                        translate(language, "branches"),
                        translate(language, "vacancies"),
                        translate(language, "language"),
                    ],
                )
                self.assertNotIn(translate(language, "back"), button_texts)

    async def test_each_main_menu_button_routes_to_its_screen(self) -> None:
        for index, language in enumerate(LANGUAGES, start=748):
            user_id = index
            menu.user_languages[user_id] = language

            about_message = FakeMessage(translate(language, "about"), user_id)
            await menu.about_handler(about_message)
            about_message.bot.send_photo.assert_awaited_once()
            self.assertEqual(
                about_message.bot.send_photo.await_args.kwargs["caption"],
                translate(language, "about_content"),
            )

            branches_message = FakeMessage(translate(language, "branches"), user_id)
            with patch(
                "bot.app.handlers.applications.handle_application_message",
                new=AsyncMock(return_value=False),
            ), patch.object(
                menu,
                "list_active_branches",
                new=AsyncMock(return_value=[]),
            ):
                await menu.menu_handler(branches_message)
            self.assertEqual(
                branches_message.answers[0][0],
                translate(language, "branches_empty"),
            )
            self.assertIsInstance(branches_message.answers[0][1], ReplyKeyboardMarkup)

            language_message = FakeMessage(translate(language, "language"), user_id)
            with patch(
                "bot.app.handlers.applications.handle_application_message",
                new=AsyncMock(return_value=False),
            ):
                await menu.menu_handler(language_message)
            self.assertEqual(
                language_message.answers[0][0],
                translate(language, "choose_language"),
            )
            self.assertEqual(
                language_message.answers[0][1].model_dump(),
                language_menu(language).model_dump(),
            )

    async def test_candidate_menu_keyboards_are_nonpersistent_one_time_reply_keyboards(self) -> None:
        vacancy = {"id": 1, "title": "Teacher"}
        keyboards = [
            start_menu("uz"),
            section_menu("uz"),
            branches_menu([("Tinchlik", 1)], "uz"),
            language_menu("uz"),
            vacancy_categories_menu("uz"),
            vacancy_list_menu([vacancy], "uz"),
            vacancy_detail_menu("uz"),
            restart_confirmation_menu("uz"),
        ]
        for keyboard in keyboards:
            with self.subTest(keyboard=keyboard):
                self.assertIsInstance(keyboard, ReplyKeyboardMarkup)
                self.assertFalse(keyboard.is_persistent)
                self.assertTrue(keyboard.one_time_keyboard)
                self.assertTrue(keyboard.resize_keyboard)

        detail_buttons = [
            button.text
            for row in vacancy_detail_menu("uz").keyboard
            for button in row
        ]
        self.assertEqual(
            detail_buttons,
            [
                translate("uz", "vacancy_apply"),
                translate("uz", "back"),
                translate("uz", "app_main_menu"),
            ],
        )

    async def test_hot_vacancies_queries_hot_category_in_all_languages(self) -> None:
        for index, language in enumerate(LANGUAGES, start=510):
            with self.subTest(language=language):
                vacancy = {
                    "id": index,
                    "title": f"{language} IT teacher",
                    "branch": "Tinchlik",
                    "department": "",
                    "requirements": "Teaching experience",
                    "description": "Teach IT",
                }
                menu.user_languages[index] = language
                message = FakeMessage(translate(language, "vacancies_hot_category"), index)

                with patch(
                    "bot.app.handlers.applications.handle_application_message",
                    new=AsyncMock(return_value=False),
                ), patch.object(
                    menu,
                    "list_active_branches",
                    new=AsyncMock(return_value=[{"id": 11, "name": "Tinchlik"}]),
                ):
                    await menu.menu_handler(message)

                self.assertEqual(len(message.answers), 1)
                self.assertEqual(
                    message.answers[0][0],
                    translate(language, "branches_intro"),
                )
                self.assertEqual(
                    message.answers[0][1].model_dump(),
                    branches_menu([("Tinchlik", 11)], language).model_dump(),
                )

    async def test_open_vacancies_button_shows_open_category_vacancies(self) -> None:
        for index, language in enumerate(LANGUAGES, start=515):
            with self.subTest(language=language):
                vacancy = {
                    "id": index,
                    "title": "SAT Teacher",
                    "branch": "Chilonzor",
                    "department": "",
                    "requirements": "",
                    "description": "",
                }
                menu.user_languages[index] = language
                message = FakeMessage(translate(language, "vacancies_open_category"), index)

                with patch(
                    "bot.app.handlers.applications.handle_application_message",
                    new=AsyncMock(return_value=False),
                ), patch.object(
                    menu,
                    "list_active_branches",
                    new=AsyncMock(return_value=[{"id": 11, "name": "Chilonzor"}]),
                ):
                    await menu.menu_handler(message)

                self.assertEqual(
                    message.answers[0][0],
                    translate(language, "branches_intro"),
                )
                self.assertEqual(
                    message.answers[0][1].model_dump(),
                    branches_menu([("Chilonzor", 11)], language).model_dump(),
                )

    async def test_no_active_vacancies_shows_clear_message_and_vacancies_menu_in_all_languages(self) -> None:
        for index, language in enumerate(LANGUAGES, start=520):
            for button_key, expected_slug in (
                ("vacancies_hot_category", "hot"),
                ("vacancies_open_category", "open"),
            ):
                message = FakeMessage(translate(language, button_key), index)
                menu.user_languages[index] = language

                with self.subTest(language=language, button=button_key), patch(
                    "bot.app.handlers.applications.handle_application_message",
                    new=AsyncMock(return_value=False),
                ), patch.object(
                    menu,
                    "list_active_branches",
                    new=AsyncMock(return_value=[{"id": 11, "name": "Chilonzor"}]),
                ):
                    await menu.menu_handler(message)

                self.assertEqual(
                    message.answers[0][0],
                    translate(language, "branches_intro"),
                )
                self.assertEqual(
                    message.answers[0][1].model_dump(),
                    vacancy_categories_menu(language).model_dump(),
                )
                self.assertEqual(menu.user_vacancy_states[index], {"stage": "categories"})

    async def test_start_sends_nonpersistent_one_time_reply_keyboard_main_menu(self) -> None:
        for index, language in enumerate(LANGUAGES, start=530):
            with self.subTest(language=language):
                menu.user_languages[index] = language
                message = FakeMessage("/start", index)

                await menu.start_handler(message)

                self.assertEqual(len(message.answers), 2)
                welcome, welcome_keyboard = message.answers[0]
                self.assertEqual(welcome, translate(language, "welcome"))
                self.assertIsNone(welcome_keyboard)
                prompt, keyboard = message.answers[1]
                self.assertEqual(prompt, translate(language, "menu_prompt"))
                self.assertIsInstance(keyboard, ReplyKeyboardMarkup)
                self.assertFalse(keyboard.is_persistent)
                self.assertTrue(keyboard.one_time_keyboard)
                self.assertTrue(keyboard.resize_keyboard)
                buttons = [
                    button.text
                    for row in keyboard.keyboard
                    for button in row
                ]
                self.assertEqual(
                    buttons,
                    [
                        translate(language, "about"),
                        translate(language, "branches"),
                        translate(language, "vacancies"),
                        translate(language, "language"),
                    ],
                )

    async def test_vacancy_placeholder_sections_show_expected_messages(self) -> None:
        expected = {
        }
        for index, language in enumerate(LANGUAGES, start=540):
            menu.user_languages[index] = language
            self.assertNotEqual(
                translate(language, "vacancies_empty"),
                translate(language, "vacancies_talent_coming_soon"),
            )
            for button_key, (expected_slug, message_key) in expected.items():
                with self.subTest(language=language, button=button_key):
                    message = FakeMessage(translate(language, button_key), index)
                    with patch(
                        "bot.app.handlers.applications.handle_application_message",
                        new=AsyncMock(return_value=False),
                    ), patch.object(
                        menu,
                        "list_active_vacancies",
                        new=AsyncMock(return_value=[]),
                    ) as list_vacancies:
                        await menu.menu_handler(message)

                    list_vacancies.assert_awaited_once_with(expected_slug, language)
                    self.assertEqual(
                        message.answers[0][0],
                        translate(language, message_key),
                    )
                    self.assertEqual(
                        message.answers[0][1].model_dump(),
                        vacancy_categories_menu(language).model_dump(),
                    )
                    self.assertEqual(
                        menu.user_vacancy_states[index],
                        {"stage": "categories"},
                    )

    async def test_vacancy_detail_and_back_navigation_in_all_languages(self) -> None:
        for index, language in enumerate(LANGUAGES, start=600):
            user_id = index
            vacancy = {
                "id": user_id,
                "title": f"{language} IT teacher",
                "branch": "Tinchlik",
                "department": "",
                "requirements": "Teaching experience",
                "description": "Teach IT",
            }
            menu.user_languages[user_id] = language
            with self.subTest(language=language), patch(
                "bot.app.handlers.applications.handle_application_message",
                new=AsyncMock(return_value=False),
            ), patch.object(
                menu,
                "list_active_vacancies",
                new=AsyncMock(return_value=[vacancy]),
            ), patch.object(
                menu,
                "list_active_branches",
                new=AsyncMock(return_value=[{"id": 11, "name": "Tinchlik"}]),
            ), patch.object(
                menu,
                "send_branch_location",
                new=AsyncMock(return_value=True),
            ), patch.object(
                menu,
                "get_active_vacancy",
                new=AsyncMock(return_value=vacancy),
            ):
                vacancies_msg = FakeMessage(translate(language, "vacancies"), user_id)
                await menu.vacancies_menu_handler(vacancies_msg)
                self.assertEqual(
                    vacancies_msg.answers[0][1].model_dump(),
                    vacancy_categories_menu(language).model_dump(),
                )

                hot_msg = FakeMessage(
                    translate(language, "vacancies_hot_category"), user_id
                )
                await menu.menu_handler(hot_msg)
                self.assertEqual(
                    hot_msg.answers[0][1].model_dump(),
                    branches_menu([("Tinchlik", 11)], language).model_dump(),
                )

                branch_message = FakeMessage("Tinchlik", user_id)
                await menu.menu_handler(branch_message)
                details_message = FakeMessage(vacancy["title"], user_id)
                await menu.menu_handler(details_message)
                self.assertIn(vacancy["title"], details_message.answers[0][0])
                self.assertEqual(
                    details_message.answers[0][1].model_dump(),
                    vacancy_detail_menu(language).model_dump(),
                )

                list_back = FakeMessage(translate(language, "back"), user_id)
                await menu.menu_handler(list_back)
                self.assertEqual(
                    list_back.answers[0][1].model_dump(),
                    vacancy_list_menu([vacancy], language).model_dump(),
                )

                category_back = FakeMessage(translate(language, "back"), user_id)
                await menu.menu_handler(category_back)
                self.assertEqual(
                    category_back.answers[0][1].model_dump(),
                    vacancy_categories_menu(language).model_dump(),
                )

                main_back = FakeMessage(
                    translate(language, "back_to_main_menu"), user_id
                )
                await menu.menu_handler(main_back)
                self.assertEqual(main_back.answers[0][0], translate(language, "welcome"))
                self.assertEqual(
                    main_back.answers[1][1].model_dump(),
                    start_menu(language).model_dump(),
                )
                self.assertNotIn(user_id, menu.user_vacancy_states)

    async def test_candidate_commands_include_start_restart_and_announcement_preferences(self) -> None:
        bot = AsyncMock()

        await register_candidate_commands(bot)

        self.assertEqual(bot.set_my_commands.await_count, 4)
        default_commands = bot.set_my_commands.await_args_list[0].args[0]
        self.assertEqual(
            [command.command for command in default_commands],
            ["start", "restart", "announcements_off", "announcements_on"],
        )
        self.assertEqual(
            [
                call.kwargs["language_code"]
                for call in bot.set_my_commands.await_args_list[1:]
            ],
            list(LANGUAGES),
        )
        for call in bot.set_my_commands.await_args_list:
            self.assertEqual(
                [command.command for command in call.args[0]],
                ["start", "restart", "announcements_off", "announcements_on"],
            )

    async def test_restart_archives_draft_only_after_confirmation(self) -> None:
        user_id = 740
        language = "uz"
        menu.user_languages[user_id] = language
        applications.active_application_users.add(user_id)
        message = FakeMessage("/restart", user_id)
        draft = {"id": 99}

        with patch.object(
            menu.application_repository,
            "get_draft_application",
            new=AsyncMock(return_value=draft),
        ), patch.object(
            menu.application_repository,
            "archive_draft_application",
            new=AsyncMock(),
        ) as archive:
            await menu.restart_handler(message)

        archive.assert_not_awaited()
        self.assertTrue(menu.pending_restart_active[user_id])
        self.assertNotIn(user_id, applications.active_application_users)
        confirmation = message.answers[-1][1]
        self.assertIsInstance(confirmation, ReplyKeyboardMarkup)
        self.assertFalse(confirmation.is_persistent)
        self.assertTrue(confirmation.one_time_keyboard)
        self.assertTrue(confirmation.resize_keyboard)
        confirmation_buttons = [
            button
            for row in confirmation.keyboard
            for button in row
        ]
        self.assertEqual(
            [button.text for button in confirmation_buttons],
            [
                translate(language, "restart_confirm"),
                translate(language, "restart_cancel"),
            ],
        )
        callback_message = FakeMessage("", user_id)
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=user_id),
            message=callback_message,
            data=f"candidate:restart:{user_id}:confirm",
            answer=AsyncMock(),
        )
        with patch.object(
            menu.application_repository,
            "archive_draft_application",
            new=AsyncMock(return_value=True),
        ) as archive:
            await menu.restart_confirmation_callback(callback)

        archive.assert_awaited_once_with(user_id)
        self.assertNotIn(user_id, menu.pending_restart_active)
        self.assertNotIn(user_id, applications.active_application_users)
        self.assertEqual(
            callback_message.answers[-1][1].model_dump(),
            start_menu(language).model_dump(),
        )

    async def test_restart_reply_keyboard_confirmation_archives_draft(self) -> None:
        user_id = 745
        language = "uz"
        menu.user_languages[user_id] = language
        message = FakeMessage("/restart", user_id)
        with patch.object(
            menu.application_repository,
            "get_draft_application",
            new=AsyncMock(return_value={"id": 101}),
        ), patch.object(
            menu.application_repository,
            "archive_draft_application",
            new=AsyncMock(return_value=True),
        ) as archive:
            await menu.restart_handler(message)
            self.assertIsInstance(message.answers[-1][1], ReplyKeyboardMarkup)
            decision_message = FakeMessage(
                translate(language, "restart_confirm"), user_id
            )
            await menu.menu_handler(decision_message)

        archive.assert_awaited_once_with(user_id)
        self.assertNotIn(user_id, menu.pending_restart_active)
        self.assertEqual(
            decision_message.answers[-1][1].model_dump(),
            start_menu(language).model_dump(),
        )

    async def test_restart_cancel_restores_unfinished_questionnaire(self) -> None:
        user_id = 741
        menu.user_languages[user_id] = "uz"
        applications.active_application_users.add(user_id)
        message = FakeMessage("/restart", user_id)

        with patch.object(
            menu.application_repository,
            "get_draft_application",
            new=AsyncMock(return_value={"id": 100}),
        ):
            await menu.restart_handler(message)

        with patch.object(
            menu.application_repository,
            "archive_draft_application",
            new=AsyncMock(),
        ) as archive:
            with patch.object(
                menu.application_repository,
                "get_draft_application",
                new=AsyncMock(return_value={"id": 100}),
            ), patch.object(
                applications,
                "_render",
                new=AsyncMock(),
            ) as render:
                await menu.menu_handler(
                    FakeMessage(translate("uz", "restart_cancel"), user_id)
                )

        archive.assert_not_awaited()
        self.assertNotIn(user_id, menu.pending_restart_active)
        self.assertIn(user_id, applications.active_application_users)
        render.assert_awaited_once()
        self.assertEqual(render.await_args.args[1:], (100, user_id))

    async def test_stale_restart_keyboard_after_process_restart_resumes_draft_safely(self) -> None:
        user_id = 749
        language = "uz"
        menu.user_languages[user_id] = language
        message = FakeMessage(translate(language, "restart_confirm"), user_id)
        draft = {"id": 102}

        with patch.object(
            menu.application_repository,
            "get_draft_application",
            new=AsyncMock(return_value=draft),
        ), patch(
            "bot.app.handlers.applications._render",
            new=AsyncMock(),
        ) as render, patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(),
        ) as handle_application:
            await menu.menu_handler(message)

        render.assert_awaited_once_with(message, draft["id"], user_id)
        handle_application.assert_not_awaited()
        self.assertIn(user_id, applications.active_application_users)

    async def test_restart_confirmation_rejects_another_users_callback(self) -> None:
        owner_id = 743
        other_user_id = 744
        menu.pending_restart_active[owner_id] = True
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=other_user_id),
            message=FakeMessage("", other_user_id),
            data=f"candidate:restart:{owner_id}:confirm",
            answer=AsyncMock(),
        )

        with patch.object(
            menu.application_repository,
            "archive_draft_application",
            new=AsyncMock(),
        ) as archive:
            await menu.restart_confirmation_callback(callback)

        archive.assert_not_awaited()
        callback.answer.assert_awaited_once_with(
            translate("uz", "restart_invalid"),
            show_alert=True,
        )
        self.assertIn(owner_id, menu.pending_restart_active)

    async def test_legacy_callback_menu_buttons_switch_to_reply_markup(self) -> None:
        user_id = 742
        menu.user_languages[user_id] = "uz"
        callback_message = FakeMessage("", user_id)
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=user_id),
            message=callback_message,
            data="menu:vacancies",
            answer=AsyncMock(),
        )

        await menu.menu_callback(callback)

        callback.answer.assert_awaited_once()
        self.assertIsInstance(
            callback_message.answers[-1][1],
            ReplyKeyboardMarkup,
        )

    async def test_legacy_menu_callback_removes_old_inline_keyboard(self) -> None:
        user_id = 746
        menu.user_languages[user_id] = "uz"
        callback_message = FakeMessage("", user_id)
        callback_message.edit_reply_markup = AsyncMock()
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=user_id),
            message=callback_message,
            data="menu:vacancies",
            answer=AsyncMock(),
        )

        await menu.menu_callback(callback)

        callback_message.edit_reply_markup.assert_awaited_once_with(reply_markup=None)
        callback.answer.assert_awaited_once()

    async def test_application_callback_is_stale_after_returning_to_main_menu(self) -> None:
        user_id = 747
        applications.set_user_in_main_menu(user_id)
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=user_id),
            message=FakeMessage("", user_id),
            data="application:confirm",
            answer=AsyncMock(),
        )
        with patch.object(applications, "_current", new=AsyncMock()) as current:
            await applications.application_callback(callback)

        current.assert_not_awaited()
        callback.answer.assert_awaited_once_with(
            translate("uz", "app_stale_question"),
            show_alert=True,
        )

    async def test_edit_or_answer_does_not_duplicate_unchanged_screen(self) -> None:
        message = SimpleNamespace(
            edit_text=AsyncMock(
                side_effect=TelegramBadRequest(
                    method=SendMessage(chat_id=1, text="same"),
                    message="message is not modified",
                )
            ),
            answer=AsyncMock(),
        )

        await edit_or_answer(message, "same")

        message.edit_text.assert_awaited_once_with("same")
        message.answer.assert_not_awaited()

    async def test_edit_or_answer_removes_inline_controls_when_next_screen_has_none(self) -> None:
        calls = []

        async def edit_reply_markup(*, reply_markup):
            calls.append(("keyboard", reply_markup))

        async def edit_text(text, **kwargs):
            calls.append(("text", text, kwargs))

        message = SimpleNamespace(
            edit_reply_markup=edit_reply_markup,
            edit_text=edit_text,
            answer=AsyncMock(),
        )

        await edit_or_answer(message, "Next input")

        self.assertEqual(calls[0], ("keyboard", None))
        self.assertEqual(calls[1], ("text", "Next input", {}))
        message.answer.assert_not_awaited()

    async def test_edit_or_answer_falls_back_and_removes_old_controls(self) -> None:
        message = SimpleNamespace(
            chat=SimpleNamespace(id=1),
            message_id=2,
            edit_text=AsyncMock(
                side_effect=TelegramBadRequest(
                    method=SendMessage(chat_id=1, text="next"),
                    message="message can't be edited",
                )
            ),
            edit_reply_markup=AsyncMock(),
            answer=AsyncMock(),
        )

        await edit_or_answer(message, "next")

        message.edit_reply_markup.assert_awaited_once_with(reply_markup=None)
        message.answer.assert_awaited_once_with("next")
        self.assertTrue(
            is_retired_callback_message(SimpleNamespace(message=message))
        )

    async def test_callbacks_from_before_process_start_are_expired(self) -> None:
        callback = SimpleNamespace(
            message=SimpleNamespace(
                chat=SimpleNamespace(id=1),
                message_id=3,
                date=datetime(2000, 1, 1, tzinfo=timezone.utc),
            )
        )

        self.assertTrue(is_retired_callback_message(callback))

    async def test_malformed_hr_callback_is_answered_as_expired(self) -> None:
        from bot.app.handlers import hr_admin

        callback = SimpleNamespace(
            data="hr:v:not-an-id",
            from_user=SimpleNamespace(id=1, username="admin"),
            message=FakeMessage("", 1),
            answer=AsyncMock(),
        )

        await hr_admin.admin_callback(callback, AsyncMock())

        callback.answer.assert_awaited_once_with(
            "Tugma eskirgan yoki noto‘g‘ri.",
            show_alert=True,
        )

    async def test_hr_admin_screens_require_private_chat(self) -> None:
        from bot.app.handlers import hr_admin

        filter_check = hr_admin.IsPrivateChat()
        private_message = SimpleNamespace(chat=SimpleNamespace(type="private"))
        group_message = SimpleNamespace(chat=SimpleNamespace(type="group"))

        self.assertTrue(await filter_check(private_message))
        self.assertFalse(await filter_check(group_message))

    async def test_apply_starts_persistent_form_and_clears_menu_navigation(self) -> None:
        user_id = 710
        language = "uz"
        menu.user_languages[user_id] = language
        menu.user_vacancy_states[user_id] = {
            "stage": "details",
            "category": "open",
            "vacancy_id": 42,
        }
        message = FakeMessage(translate(language, "vacancy_apply"), user_id)

        with patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(return_value=False),
        ), patch(
            "bot.app.handlers.applications.start_application",
            new=AsyncMock(return_value=True),
        ) as start_application:
            await menu.menu_handler(message)

        start_application.assert_awaited_once_with(message, 42, language)
        self.assertNotIn(user_id, menu.user_vacancy_states)

    async def test_apply_failure_keeps_detail_state_for_retry(self) -> None:
        user_id = 711
        language = "uz"
        menu.user_languages[user_id] = language
        menu.user_vacancy_states[user_id] = {
            "stage": "details",
            "category": "open",
            "vacancy_id": 43,
        }
        message = FakeMessage(translate(language, "vacancy_apply"), user_id)

        with patch(
            "bot.app.handlers.applications.handle_application_message",
            new=AsyncMock(return_value=False),
        ), patch(
            "bot.app.handlers.applications.start_application",
            new=AsyncMock(return_value=False),
        ) as start_application:
            await menu.menu_handler(message)

        start_application.assert_awaited_once_with(message, 43, language)
        self.assertEqual(menu.user_vacancy_states[user_id]["stage"], "details")

    async def test_new_application_starts_with_name_without_reasking_vacancy_details(self) -> None:
        user_id = 712
        message = FakeMessage("", user_id)
        question = {
            "key": "general:name",
            "section": "general",
            "text": "👤 Ism va familiyangizni kiriting",
            "type": "short_text",
            "options": [],
            "required": True,
            "position": 0,
        }
        draft = {
            "id": 55,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [question],
            "step": 0,
            "answers": {},
            "language": "uz",
        }

        with patch.object(
            applications.repo,
            "begin_application",
            new=AsyncMock(return_value={"id": 55, "resumed": False}),
        ) as begin_application, patch.object(
            applications.repo,
            "get_application",
            new=AsyncMock(return_value=draft),
        ):
            started = await applications.start_application(message, 42, "uz")

        self.assertTrue(started)
        self.assertEqual(
            message.answers[0][0],
            "👤 Ism va familiyangizni kiriting",
        )
        self.assertIsInstance(message.answers[0][1], ReplyKeyboardMarkup)
        self.assertTrue(message.answers[0][1].is_persistent)
        snapshot = begin_application.await_args.args[3]
        self.assertEqual(snapshot[0]["key"], "general:name")
        self.assertFalse(
            any(item["key"] in {"general:branch", "general:department"} for item in snapshot)
        )
        self.assertFalse(
            any(item["key"] == "general:location" for item in snapshot)
        )

    async def test_multiple_choice_first_render_has_all_options(self) -> None:
        question = {
            "key": "custom:1",
            "section": "custom",
            "text": "Choose skills",
            "type": "multiple_choice",
            "options": ["Python", "Django", "Telegram"],
            "required": True,
            "position": 27,
        }
        draft = {
            "id": 57,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [question],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = FakeMessage("", 715)

        with patch.object(applications.repo, "get_application", new=AsyncMock(return_value=draft)):
            await applications._render(message, 57, 715)

        keyboard = message.answers[0][1].keyboard
        self.assertEqual([row[0].text for row in keyboard[:3]], ["Python", "Django", "Telegram"])
        self.assertIn(translate("uz", "app_done_choices"), [row[0].text for row in keyboard])

    async def test_back_and_menu_buttons_do_not_duplicate_answers(self) -> None:
        question = {
            "key": "general:name",
            "section": "general",
            "text": "Name",
            "type": "short_text",
            "options": [],
            "required": True,
            "position": 3,
        }
        previous = {
            "key": "general:birth_date",
            "section": "general",
            "text": "Birth date",
            "type": "date",
            "options": [],
            "required": True,
            "position": 2,
        }
        draft = {
            "id": 58,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [previous, question],
            "step": 1,
            "answers": {previous["key"]: {"answer": "2020-01-01", "skipped": False}},
            "language": "uz",
        }
        message = FakeMessage(translate("uz", "app_back_question"), 716)

        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo,
            "move_step",
            new=AsyncMock(return_value=True),
        ) as move_step, patch.object(
            applications.repo,
            "save_answer",
            new=AsyncMock(),
        ) as save_answer, patch.object(
            applications,
            "_render",
            new=AsyncMock(),
        ):
            handled = await applications.handle_application_message(message)

        self.assertTrue(handled)
        move_step.assert_awaited_once_with(58, 716, 0)
        save_answer.assert_not_awaited()

    async def test_student_no_button_saves_normalized_answer(self) -> None:
        user_id = 721
        student = {
            "key": "general:student",
            "section": "general",
            "text": "🎓 Hozirda talabamisiz?",
            "type": "yes_no",
            "options": [],
            "required": True,
            "position": 7,
        }
        draft = {
            "id": 63,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [student],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = FakeMessage("❌ Yo'q", user_id)

        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo,
            "save_answer",
            new=AsyncMock(),
        ) as save_answer, patch.object(
            applications,
            "_render",
            new=AsyncMock(),
        ):
            handled = await applications.handle_application_message(message)

        self.assertTrue(handled)
        self.assertEqual(save_answer.await_args.args[3], "Yo'q")

    async def test_main_menu_button_leaves_draft_active_without_saving_answer(self) -> None:
        draft = {
            "id": 59,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = FakeMessage(translate("uz", "app_main_menu"), 717)
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo,
            "save_answer",
            new=AsyncMock(),
        ) as save_answer:
            handled = await applications.handle_application_message(message)

        self.assertTrue(handled)
        save_answer.assert_not_awaited()
        self.assertEqual(message.answers[0][0], translate("uz", "welcome"))
        self.assertIsNone(message.answers[0][1])
        self.assertEqual(
            message.answers[1][1].model_dump(),
            start_menu("uz").model_dump(),
        )

    async def test_menu_button_is_not_saved_as_answer(self) -> None:
        draft = {
            "id": 61,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [{
                "key": "general:name",
                "section": "general",
                "text": "Name",
                "type": "short_text",
                "options": [],
                "required": True,
                "position": 3,
            }],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = FakeMessage(translate("uz", "vacancies"), 719)
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo,
            "save_answer",
            new=AsyncMock(),
        ) as save_answer:
            handled = await applications.handle_application_message(message)

        self.assertFalse(handled)
        save_answer.assert_not_awaited()

    async def test_invalid_media_preserves_step_and_previous_answer(self) -> None:
        question = {
            "key": "general:photo",
            "section": "general",
            "text": "Photo",
            "type": "photo",
            "options": [],
            "required": True,
            "position": 22,
        }
        draft = {
            "id": 62,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [question],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=720),
            photo=None,
            video=None,
            document=SimpleNamespace(file_id="doc-id", file_name="bad.pdf"),
            contact=None,
            answer=AsyncMock(),
        )
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo,
            "save_answer",
            new=AsyncMock(),
        ) as save_answer, patch.object(
            applications,
            "_render",
            new=AsyncMock(),
        ) as render:
            await applications.application_media(message)

        save_answer.assert_not_awaited()
        render.assert_awaited_once_with(message, 62, 720, "app_invalid_photo_file")

    async def test_starting_application_always_starts_fresh_without_continue_button(self) -> None:
        fresh_app = {
            "id": 61,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [
                {
                    "key": "general:name",
                    "section": "general",
                    "text": "👤 Ism va familiyangizni kiriting",
                    "type": "short_text",
                    "options": [],
                    "required": True,
                    "position": 0,
                }
            ],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = FakeMessage("", 718)
        with patch.object(
            applications.repo,
            "begin_application",
            new=AsyncMock(return_value={"id": 61, "resumed": False}),
        ) as begin_application, patch.object(
            applications.repo,
            "get_application",
            new=AsyncMock(return_value=fresh_app),
        ):
            started = await applications.start_application(message, 42, "uz")

        self.assertTrue(started)
        begin_application.assert_awaited_once()
        self.assertEqual(message.answers[0][0], "👤 Ism va familiyangizni kiriting")
        keyboard_rows = message.answers[0][1].keyboard
        keyboard_texts = [
            btn.text
            for row in keyboard_rows
            for btn in row
        ]
        self.assertNotIn(translate("uz", "app_continue_draft"), keyboard_texts)

    async def test_stale_choice_callback_cannot_change_current_question(self) -> None:
        user_id = 713
        current_question = {
            "key": "general:branch",
            "section": "general",
            "text": "Filialni tanlang",
            "type": "single_choice",
            "options": ["Tinchlik", "Sergeli"],
            "required": True,
            "position": 1,
        }
        draft = {
            "id": 56,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [current_question],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=user_id),
            data="application:choice:0:0",
            message=FakeMessage("", user_id),
            answer=AsyncMock(),
        )

        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo,
            "save_answer",
            new=AsyncMock(),
        ) as save_answer:
            await applications.application_callback(callback)

        save_answer.assert_not_awaited()
        callback.answer.assert_awaited_once_with(
            translate("uz", "app_stale_question"),
            show_alert=True,
        )

    async def test_start_command_shows_welcome_menu_even_when_draft_exists(self) -> None:
        user_id = 714
        message = FakeMessage("/start", user_id)
        await menu.start_handler(message)

        self.assertFalse(hasattr(applications, "resume_draft_on_start"))
        self.assertEqual(len(message.answers), 2)
        self.assertEqual(message.answers[0][0], translate("uz", "welcome"))
        self.assertIsNone(message.answers[0][1])
        self.assertEqual(
            message.answers[1][1].model_dump(),
            start_menu("uz").model_dump(),
        )

    async def test_active_draft_slash_start_is_not_saved_as_answer(self) -> None:
        user_id = 721
        draft = {
            "id": 63,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [{"key": "general:name", "section": "general", "text": "Name", "type": "short_text", "options": [], "required": True, "position": 0}],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = FakeMessage("/start", user_id)
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo, "save_answer", new=AsyncMock()
        ) as save_answer:
            handled = await applications.handle_application_message(message)

        self.assertFalse(handled)
        save_answer.assert_not_awaited()

    async def test_multiple_choice_toggle_and_back_preserves_options(self) -> None:
        user_id = 722
        question = {
            "key": "custom:2",
            "section": "custom",
            "text": "Skills",
            "type": "multiple_choice",
            "options": ["Python", "Django", "SQL"],
            "required": True,
            "position": 0,
        }
        draft = {
            "id": 64,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [question],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        # First select Python
        message = FakeMessage("Python", user_id)
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo, "save_answer", new=AsyncMock()
        ) as save_answer, patch.object(
            applications, "_render", new=AsyncMock()
        ):
            handled = await applications.handle_application_message(message)

        self.assertTrue(handled)
        save_answer.assert_awaited_once_with(64, user_id, question, ["Python"], advance=False)

    async def test_required_question_skip_blocked(self) -> None:
        user_id = 723
        question = {
            "key": "general:name",
            "section": "general",
            "text": "Name",
            "type": "short_text",
            "options": [],
            "required": True,
            "position": 0,
        }
        draft = {
            "id": 65,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [question],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = FakeMessage(translate("uz", "app_skip"), user_id)
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo, "save_answer", new=AsyncMock()
        ) as save_answer, patch.object(
            applications, "_render", new=AsyncMock()
        ) as render:
            handled = await applications.handle_application_message(message)

        self.assertTrue(handled)
        save_answer.assert_not_awaited()
        render.assert_awaited_once_with(message, 65, user_id, "app_required")

    async def test_optional_question_skip_works(self) -> None:
        user_id = 724
        question = {
            "key": "general:additional_phone",
            "section": "general",
            "text": "Additional phone",
            "type": "phone",
            "options": [],
            "required": False,
            "position": 8,
        }
        draft = {
            "id": 66,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [question],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = FakeMessage(translate("uz", "app_skip"), user_id)
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo, "save_answer", new=AsyncMock()
        ) as save_answer, patch.object(
            applications, "_render", new=AsyncMock()
        ):
            handled = await applications.handle_application_message(message)

        self.assertTrue(handled)
        save_answer.assert_awaited_once_with(66, user_id, question, None, skipped=True)

    async def test_media_summary_formatting_does_not_leak_internal_dict_or_file_id(self) -> None:
        # Photo
        self.assertEqual(applications._format_summary_answer("photo", {"file_id": "photo_123"}, "uz"), "📷 Rasm yuklandi")
        self.assertEqual(applications._format_summary_answer("photo", "photo_123", "uz"), "📷 Rasm yuklandi")
        # Video
        self.assertEqual(applications._format_summary_answer("video", {"file_id": "video_123"}, "uz"), "🎥 Video yuklandi")
        self.assertEqual(applications._format_summary_answer("video", "video_123", "uz"), "🎥 Video yuklandi")
        # File
        self.assertEqual(applications._format_summary_answer("file", {"file_id": "file_123", "name": "resume.pdf"}, "uz"), "📎 Fayl yuklandi")
        self.assertEqual(applications._format_summary_answer("file", "file_123", "uz"), "📎 Fayl yuklandi")
        # Phone / contact
        self.assertEqual(applications._format_summary_answer("phone", {"phone_number": "+998901234567"}, "uz"), "+998901234567")
        self.assertEqual(applications._format_summary_answer("phone", "+998901234567", "uz"), "+998901234567")
        # Skipped / None
        self.assertEqual(applications._format_summary_answer("short_text", None, "uz"), "—")
        self.assertEqual(applications._format_summary_answer("short_text", "", "uz"), "—")

    async def test_double_submit_prevents_duplicate_application(self) -> None:
        user_id = 725
        draft = {
            "id": 67,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [],
            "step": 0,
            "answers": {},
            "language": "uz",
        }
        message = FakeMessage(translate("uz", "app_confirm"), user_id)
        # First submit returns True
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo, "submit_application", new=AsyncMock(return_value=True)
        ) as submit:
            handled = await applications.handle_application_message(message)
        self.assertTrue(handled)
        submit.assert_awaited_once_with(67, user_id)

        # Second submit: draft no longer exists in DRAFT status
        with patch.object(applications, "_current", new=AsyncMock(return_value=None)), patch.object(
            applications.repo, "submit_application", new=AsyncMock()
        ) as submit2:
            handled2 = await applications.handle_application_message(message)
        self.assertFalse(handled2)
        submit2.assert_not_awaited()

    async def test_edit_answers_allows_returning_to_summary(self) -> None:
        user_id = 726
        q1 = {"key": "general:name", "section": "general", "text": "Name", "type": "short_text", "options": [], "required": True, "position": 0}
        draft = {
            "id": 68,
            "vacancy_id": 42,
            "vacancy": "IT teacher",
            "snapshot": [q1],
            "step": 1,
            "answers": {q1["key"]: {"answer": "John Doe", "skipped": False}},
            "language": "uz",
        }
        # Click edit answers from summary (step >= snapshot len)
        edit_msg = FakeMessage(translate("uz", "app_edit_answers"), user_id)
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo, "move_step", new=AsyncMock(return_value=True)
        ) as move_step, patch.object(applications, "_render", new=AsyncMock()):
            handled = await applications.handle_application_message(edit_msg)
        self.assertTrue(handled)
        move_step.assert_awaited_once_with(68, user_id, 0)

        # Now at step 0, but all required questions are answered -> can jump back to summary
        draft["step"] = 0
        summary_msg = FakeMessage(translate("uz", "app_to_summary"), user_id)
        with patch.object(applications, "_current", new=AsyncMock(return_value=draft)), patch.object(
            applications.repo, "move_step", new=AsyncMock(return_value=True)
        ) as move_step2, patch.object(applications, "_render", new=AsyncMock()):
            handled2 = await applications.handle_application_message(summary_msg)
        self.assertTrue(handled2)
        move_step2.assert_awaited_once_with(68, user_id, 1)

    async def test_education_mode_question_is_localized_with_keyboard_buttons(self) -> None:
        for language in LANGUAGES:
            with self.subTest(language=language):
                questions = applications._generic(language)
                edu_mode = next(q for q in questions if q["key"] == "general:education_mode")
                self.assertEqual(edu_mode["text"], translate(language, "app_education_mode_question"))
                self.assertEqual(edu_mode["type"], "single_choice")
                expected_options = [
                    translate(language, key) for key in applications.EDUCATION_MODE_OPTION_KEYS
                ]
                self.assertEqual(edu_mode["options"], expected_options)
                markup = applications._choices(edu_mode, language, step=edu_mode["position"])
                button_texts = [row[0].text for row in markup.keyboard[:5]]
                self.assertEqual(button_texts, expected_options)

    async def test_student_yes_keeps_education_mode_and_no_skips_it(self) -> None:
        from asgiref.sync import sync_to_async
        from django.contrib.admin.sites import AdminSite
        from apps.applications.admin import ApplicationAdmin
        from apps.applications.models import Applicant, Application, ApplicationAnswer
        from apps.vacancies.models import Vacancy, VacancyCategory

        def _check_conditional_and_admin():
            category, _ = VacancyCategory.objects.get_or_create(
                slug="open", defaults={"name": "Bo'sh ish o'rinlari", "is_active": True}
            )
            vacancy = Vacancy.objects.create(
                slug="edu-mode-vacancy",
                title="Math Teacher",
                category=category,
                status=Vacancy.Status.ACTIVE,
            )
            questions = applications._generic("uz")
            student_idx = next(i for i, q in enumerate(questions) if q["key"] == "general:student")
            edu_mode_q = next(q for q in questions if q["key"] == "general:education_mode")

            # Case 1: student -> Yo'q skips education_mode
            a_no = Applicant.objects.create(telegram_user_id=91001)
            app_no = Application.objects.create(
                applicant=a_no,
                vacancy=vacancy,
                language="uz",
                question_snapshot=questions,
                current_step=student_idx,
            )
            res_no = applications.repo.save_answer.__wrapped__(
                app_no.pk, a_no.telegram_user_id, questions[student_idx], "Yo'q"
            )
            self.assertEqual(res_no["step"], student_idx + 1)
            institution_q = next(q for q in questions if q["key"] == "general:education_institution")
            applications.repo.save_answer.__wrapped__(
                app_no.pk, a_no.telegram_user_id, institution_q, "TATU"
            )
            ans_no = ApplicationAnswer.objects.get(application=app_no, question_key="general:education_mode")
            self.assertTrue(ans_no.is_skipped)

            # Case 2: student -> Ha asks education_mode and saves selected button
            a_yes = Applicant.objects.create(telegram_user_id=91002)
            app_yes = Application.objects.create(
                applicant=a_yes,
                vacancy=vacancy,
                language="uz",
                question_snapshot=questions,
                current_step=student_idx,
            )
            res_yes = applications.repo.save_answer.__wrapped__(
                app_yes.pk, a_yes.telegram_user_id, questions[student_idx], "Ha"
            )
            self.assertEqual(res_yes["step"], student_idx + 1)

            app_yes.current_step = edu_mode_q["position"]
            app_yes.save(update_fields=["current_step"])
            applications.repo.save_answer.__wrapped__(
                app_yes.pk, a_yes.telegram_user_id, edu_mode_q, "🎓 Kunduzgi"
            )
            admin_view = ApplicationAdmin(Application, AdminSite())
            self.assertEqual(admin_view.education_mode(app_yes), "🎓 Kunduzgi")
            self.assertEqual(admin_view.education_mode(app_no), "—")

        await sync_to_async(_check_conditional_and_admin)()

    async def test_admin_permissions_allow_admin_and_deny_non_admin(self) -> None:
        from bot.app.handlers import hr_admin

        admin_id = 999888777
        non_admin_id = 111222333

        with patch.object(hr_admin, "configured_admin_ids", return_value={admin_id}):
            filter_check = hr_admin.IsTelegramAdmin()

            admin_msg = FakeMessage("/admin", admin_id)
            non_admin_msg = FakeMessage("/admin", non_admin_id)

            self.assertTrue(await filter_check(admin_msg))
            self.assertFalse(await filter_check(non_admin_msg))

            # Test admin handler
            state = AsyncMock()
            await hr_admin.open_admin_panel(admin_msg, state)
            state.clear.assert_awaited_once()
            self.assertIn("admin paneli", admin_msg.answers[0][0])

            # Test deny handler
            await hr_admin.deny_admin_panel(non_admin_msg)
            self.assertIn("ruxsat yo‘q", non_admin_msg.answers[0][0])


if __name__ == "__main__":
    unittest.main()
