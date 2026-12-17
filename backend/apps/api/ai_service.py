"""Plug-and-play Gemini AI HR Audit & Assistant service.

Uses pure Python stdlib (urllib.request) so no extra pip packages are required.
Activates automatically as soon as GEMINI_API_KEY is configured in environment variables.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"

LANG_INSTRUCTIONS = {
    "uz": "Javobni faqat toza, professional O'zbek tilida (lotin alifbosida) yoz.",
    "ru": "Отвечай только на чистом, профессиональном русском языке.",
    "en": "Respond only in clear, professional English.",
}


def get_ai_config() -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("AI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    return {
        "configured": bool(api_key),
        "provider": "Google Gemini AI",
        "model": model,
        "api_key": api_key,
    }


def call_gemini(system_prompt: str, user_prompt: str, language: str = "uz") -> str:
    cfg = get_ai_config()
    api_key = cfg["api_key"]
    model = cfg["model"]
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY_MISSING")

    lang_rule = LANG_INSTRUCTIONS.get(language, LANG_INSTRUCTIONS["uz"])
    full_system = f"{system_prompt}\n\n{lang_rule}"

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "system_instruction": {"parts": [{"text": full_system}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 2048,
        },
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Gemini API HTTP {exc.code}: {err_body[:300]}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Gemini API ulanish xatosi: {exc}") from exc

    candidates = body.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini AI javob qaytarmadi.")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "\n".join(str(part.get("text", "")) for part in parts if part.get("text")).strip()
    if not text:
        raise RuntimeError("Gemini AI bo'sh javob qaytardi.")
    return text
