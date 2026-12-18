"""Persistent runtime platform settings stored safely in PostgreSQL (zero migrations)."""

from __future__ import annotations

import json
import logging
from typing import Any

from apps.audit.models import AuditLog

logger = logging.getLogger(__name__)

DEFAULT_RUNTIME_SETTINGS: dict[str, Any] = {
    "company_name": "Target International School",
    "hr_phone": "+998 71 200 00 00",
    "hr_telegram": "@target_hr",
    "auto_status_telegram": True,
    "interview_rsvp_enabled": True,
    "bot_ai_enabled": True,
    "draft_reminder_enabled": True,
    "resume_card_enabled": True,
}

BOOL_KEYS = (
    "auto_status_telegram",
    "interview_rsvp_enabled",
    "bot_ai_enabled",
    "draft_reminder_enabled",
    "resume_card_enabled",
)
STR_KEYS = ("company_name", "hr_phone", "hr_telegram")


def get_runtime_settings() -> dict[str, Any]:
    result = dict(DEFAULT_RUNTIME_SETTINGS)
    try:
        latest = (
            AuditLog.objects.filter(
                action="platform_settings_state",
                object_type="Settings",
                object_id="global",
            )
            .order_by("-id")
            .first()
        )
        if latest and latest.description:
            parsed = json.loads(latest.description)
            if isinstance(parsed, dict):
                for key in BOOL_KEYS:
                    if key in parsed:
                        result[key] = bool(parsed[key])
                for key in STR_KEYS:
                    if key in parsed and isinstance(parsed[key], str):
                        result[key] = parsed[key].strip()[:180]
    except Exception as exc:
        logger.warning("Could not load runtime settings: %s", exc)
    return result


def save_runtime_settings(patch: dict[str, Any], actor=None) -> dict[str, Any]:
    current = get_runtime_settings()
    for key in BOOL_KEYS:
        if key in patch:
            current[key] = bool(patch[key])
    for key in STR_KEYS:
        if key in patch:
            current[key] = str(patch[key] or "").strip()[:180]

    AuditLog.objects.create(
        actor=actor,
        action="platform_settings_state",
        object_type="Settings",
        object_id="global",
        description=json.dumps(current, ensure_ascii=False),
    )
    return current
