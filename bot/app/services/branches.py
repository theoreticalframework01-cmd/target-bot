"""Read active branches from the existing Django database."""

import logging

from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramUnauthorizedError,
)
from asgiref.sync import sync_to_async

import bot.app.services.django_setup  # noqa: F401

from apps.organization.models import Branch


def _list_active_branches() -> list[dict[str, object]]:
    return list(
        Branch.objects.filter(is_active=True)
        .order_by("name")
        .values("id", "name", "address", "latitude", "longitude")
    )


def _get_active_branch(branch_id: int) -> dict[str, object] | None:
    return (
        Branch.objects.filter(is_active=True, pk=branch_id)
        .values("id", "name", "address", "latitude", "longitude")
        .first()
    )


async def list_active_branches() -> list[dict[str, object]]:
    return await sync_to_async(_list_active_branches)()


async def get_active_branch(branch_id: int) -> dict[str, object] | None:
    return await sync_to_async(_get_active_branch)(branch_id)


def _get_branch_location(branch_id: int | None = None, branch_name: str | None = None):
    from apps.organization.models import Branch

    queryset = Branch.objects.filter(is_active=True)
    if branch_id is not None:
        branch = queryset.filter(pk=branch_id).first()
    elif branch_name:
        branch = queryset.filter(name=branch_name).first()
    else:
        branch = None
    if branch is None:
        return None
    if branch.latitude is None or branch.longitude is None:
        return None
    return float(branch.latitude), float(branch.longitude)


async def send_branch_location(
    message,
    *,
    branch_id: int | None = None,
    branch_name: str | None = None,
) -> bool:
    """Send the exact saved Telegram map pin for a branch, if configured."""
    location = await sync_to_async(_get_branch_location)(branch_id, branch_name)
    if location is None:
        return False
    send_location = getattr(getattr(message, "bot", None), "send_location", None)
    chat = getattr(message, "chat", None)
    chat_id = getattr(chat, "id", None)
    if send_location is None or chat_id is None:
        return False
    try:
        await send_location(
            chat_id=chat_id,
            latitude=location[0],
            longitude=location[1],
        )
    except (
        TelegramBadRequest,
        TelegramForbiddenError,
        TelegramNetworkError,
        TelegramRetryAfter,
        TelegramUnauthorizedError,
    ):
        logging.getLogger(__name__).warning(
            "Could not send saved branch location (branch_id=%s, branch_name=%s).",
            branch_id,
            branch_name,
        )
        return False
    return True
