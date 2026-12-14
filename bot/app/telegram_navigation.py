"""Telegram message transition helpers."""

from collections import OrderedDict
from datetime import datetime, timezone
from functools import wraps
from typing import Awaitable, Callable, TypeVar

from aiogram.exceptions import TelegramBadRequest


Handler = TypeVar("Handler", bound=Callable[..., Awaitable])

_NON_EDITABLE_MESSAGES = (
    "message can't be edited",
    "message to edit not found",
    "there is no text in the message to edit",
)
_MAX_RETIRED_CALLBACK_MESSAGES = 4096
_retired_callback_messages: OrderedDict[tuple[int, int], None] = OrderedDict()
_PROCESS_STARTED_AT = datetime.now(timezone.utc)


def _retire_message(message) -> None:
    key = _message_key(message)
    if key is None:
        return
    _retired_callback_messages[key] = None
    _retired_callback_messages.move_to_end(key)
    while len(_retired_callback_messages) > _MAX_RETIRED_CALLBACK_MESSAGES:
        _retired_callback_messages.popitem(last=False)


def _message_key(message) -> tuple[int, int] | None:
    chat_id = getattr(getattr(message, "chat", None), "id", None)
    message_id = getattr(message, "message_id", None)
    if isinstance(chat_id, int) and isinstance(message_id, int):
        return chat_id, message_id
    return None


def is_retired_callback_message(callback) -> bool:
    message = getattr(callback, "message", None)
    key = _message_key(message)
    if key is not None and key in _retired_callback_messages:
        return True
    created_at = getattr(message, "date", None)
    return isinstance(created_at, datetime) and created_at < _PROCESS_STARTED_AT


class _CallbackAcknowledgement:
    def __init__(self, callback) -> None:
        self.callback = callback
        self.answered = False

    def __getattr__(self, name):
        return getattr(self.callback, name)

    async def answer(self, *args, **kwargs):
        if self.answered:
            return None
        self.answered = True
        return await self.callback.answer(*args, **kwargs)


def ensure_callback_answer(handler: Handler) -> Handler:
    """Acknowledge every callback at most once, including on early exits."""
    @wraps(handler)
    async def wrapped(callback, *args, **kwargs):
        tracked = _CallbackAcknowledgement(callback)
        try:
            return await handler(tracked, *args, **kwargs)
        finally:
            if not tracked.answered:
                await tracked.answer()

    return wrapped


async def clear_inline_keyboard(message) -> bool:
    """Remove an old inline keyboard when Telegram still allows editing it."""
    edit_reply_markup = getattr(message, "edit_reply_markup", None)
    if edit_reply_markup is None:
        return False
    try:
        await edit_reply_markup(reply_markup=None)
    except TelegramBadRequest as error:
        error_text = str(error).casefold()
        if "message is not modified" in error_text or "there is no reply markup" in error_text:
            return False
        if any(reason in error_text for reason in _NON_EDITABLE_MESSAGES):
            _retire_message(message)
            return False
        raise
    return True


async def edit_or_answer(message, text: str, **kwargs):
    """Edit a callback's current screen, falling back only when it is not editable."""
    cleared_keyboard = False
    if kwargs.get("reply_markup") is None:
        cleared_keyboard = await clear_inline_keyboard(message)

    edit_text = getattr(message, "edit_text", None)
    if edit_text is None:
        return await message.answer(text, **kwargs)

    try:
        return await edit_text(text, **kwargs)
    except TelegramBadRequest as error:
        error_text = str(error).casefold()
        if "message is not modified" in error_text:
            return message
        if not any(reason in error_text for reason in _NON_EDITABLE_MESSAGES):
            raise

    _retire_message(message)
    if not cleared_keyboard:
        await clear_inline_keyboard(message)
    return await message.answer(text, **kwargs)
