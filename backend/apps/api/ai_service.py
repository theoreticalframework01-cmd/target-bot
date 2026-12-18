"""Plug-and-play Gemini AI HR Audit & Assistant service.

Uses pure Python stdlib (urllib.request) so no extra pip packages are required.
Activates automatically as soon as GEMINI_API_KEY is configured in environment variables.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
FALLBACK_GEMINI_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-2.5-flash-lite",
)

LANG_INSTRUCTIONS = {
    "uz": (
        "Javobni faqat toza, aniq va ravon O'zbek tilida (lotin alifbosida) yoz. "
        "MUHIM: Matnda hech qachon yulduzcha (* yoki **), panjara (#), teskari tirnoq (`), "
        "vertikal chiziq (|) yoki boshqa Markdown belgilarini ISHLATMA! Faqat toza matn yoz."
    ),
    "ru": (
        "Отвечай только на чистом, точном и профессиональном русском языке. "
        "ВАЖНО: Никогда не используй звёздочки (* или **), решётки (#), обратные кавычки (`), "
        "вертикальные черты (|) или другие символы Markdown! Пиши только чистым текстом."
    ),
    "en": (
        "Respond only in clear, accurate, professional English. "
        "IMPORTANT: Never use asterisks (* or **), hashes (#), backticks (`), "
        "pipe bars (|), or any Markdown formatting symbols! Write clean plain text only."
    ),
}


def clean_ai_plain_text(text: str) -> str:
    """Strip Markdown symbols (*, **, #, `, |, __) while keeping clean readable structure."""
    if not text:
        return ""
    cleaned = text.replace("\r\n", "\n")
    # Unwrap fenced code blocks if any
    cleaned = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", cleaned)
    # Convert markdown headings (### Title) into clean lines
    cleaned = re.sub(r"(?m)^\s*#{1,6}\s*", "", cleaned)
    # Convert markdown bullet lines (* item / - item) into clean bullet "• item"
    cleaned = re.sub(r"(?m)^(\s*)[*-]\s+", r"\1• ", cleaned)
    # Remove bold/italic/code wrappers
    cleaned = re.sub(r"\*{1,3}([^*\n]+)\*{1,3}", r"\1", cleaned)
    cleaned = re.sub(r"_{2,3}([^_\n]+)_{2,3}", r"\1", cleaned)
    cleaned = re.sub(r"`+([^`\n]+)`+", r"\1", cleaned)
    # Remove any remaining stray asterisks, backticks, or markdown horizontal rules
    cleaned = cleaned.replace("*", "").replace("`", "").replace("~", "")
    cleaned = re.sub(r"(?m)^\s*[-_]{3,}\s*$", "", cleaned)
    # Replace pipe separators (" | ") with clean comma/dash spacing
    cleaned = re.sub(r"\s*\|\s*", " — ", cleaned)
    # Remove stray standalone # (keep #123 application IDs intact!)
    cleaned = re.sub(r"#(?!\d)", "", cleaned)
    # Collapse 3+ newlines into 2
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    # Trim trailing spaces per line
    cleaned = "\n".join(line.rstrip() for line in cleaned.split("\n")).strip()
    return cleaned


def get_ai_config() -> dict[str, Any]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = (
        os.environ.get("GEMINI_MODEL", "").strip()
        or os.environ.get("AI_MODEL", "").strip()
        or DEFAULT_GEMINI_MODEL
    )
    return {
        "configured": bool(api_key),
        "provider": "Google Gemini AI",
        "model": model,
        "api_key": api_key,
    }


def _request_gemini(api_key: str, model: str, payload_bytes: bytes) -> dict[str, Any]:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    req = urllib.request.Request(
        url,
        data=payload_bytes,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=35) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_gemini(
    system_prompt: str,
    user_prompt: str,
    language: str = "uz",
    history: list[dict[str, str]] | None = None,
) -> str:
    cfg = get_ai_config()
    api_key = cfg["api_key"]
    primary_model = cfg["model"]
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY_MISSING")

    lang_rule = LANG_INSTRUCTIONS.get(language, LANG_INSTRUCTIONS["uz"])
    full_system = f"{system_prompt}\n\n{lang_rule}"

    contents: list[dict[str, Any]] = []
    if history:
        for item in history[-12:]:
            role = "model" if item.get("role") in ("assistant", "model") else "user"
            text = str(item.get("text") or "").strip()
            if text:
                contents.append({"role": role, "parts": [{"text": text[:3000]}]})
    contents.append({"role": "user", "parts": [{"text": user_prompt}]})

    payload = {
        "system_instruction": {"parts": [{"text": full_system}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.35,
            "maxOutputTokens": 4096,
        },
    }
    data = json.dumps(payload).encode("utf-8")

    models_to_try: list[str] = [primary_model]
    for fallback in FALLBACK_GEMINI_MODELS:
        if fallback not in models_to_try:
            models_to_try.append(fallback)

    body: dict[str, Any] | None = None
    last_error = ""
    had_overload = False
    for candidate_model in models_to_try:
        for attempt in range(2):
            try:
                body = _request_gemini(api_key, candidate_model, data)
                break
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", errors="ignore")
                last_error = f"Gemini API HTTP {exc.code}: {err_body[:300]}"
                if exc.code == 404:
                    break
                if exc.code in (429, 500, 502, 503, 504):
                    had_overload = True
                    if attempt == 0:
                        time.sleep(1.2)
                        continue
                    break
                raise RuntimeError(last_error) from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                raise RuntimeError(f"Gemini API ulanish xatosi: {exc}") from exc
        if body is not None:
            break

    if body is None:
        if had_overload:
            overload_msgs = {
                "uz": "Google Gemini serveri hozir vaqtincha band (503). Iltimos, 5–10 soniyadan keyin qayta yuboring.",
                "ru": "Сервер Google Gemini сейчас временно перегружен (503). Пожалуйста, повторите через 5–10 секунд.",
                "en": "Google Gemini servers are temporarily experiencing high demand (503). Please try again in 5–10 seconds.",
            }
            raise RuntimeError(overload_msgs.get(language, overload_msgs["uz"]))
        raise RuntimeError(last_error or "Gemini AI modeli topilmadi.")

    candidates = body.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini AI javob qaytarmadi.")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "\n".join(str(part.get("text", "")) for part in parts if part.get("text")).strip()
    if not text:
        raise RuntimeError("Gemini AI bo'sh javob qaytardi.")
    return text
