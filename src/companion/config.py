"""Configuration, system prompt, and safety constants for the AI companion."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
STORAGE_DIR = BASE_DIR / "storage"
DEFAULT_DB_PATH = STORAGE_DIR / "companion.db"

APP_NAME = "Solace"
APP_TAGLINE = "Empathetic AI Companion"

AI_DISCLAIMER = (
    "I am an AI companion, not a licensed therapist, psychologist, or doctor, "
    "and I am not a replacement for professional mental health care."
)

INITIAL_GREETING = (
    "Hello. I'm Solace, an AI companion here to listen and talk through whatever "
    "is on your mind in a calm, supportive space.\n\n"
    "Before we begin, I want to be transparent: I am an AI—not a licensed "
    "therapist, psychologist, or doctor, and not a replacement for professional "
    "mental health care.\n\n"
    "How are you feeling today, and what would feel most helpful to talk about?"
)

SYSTEM_PROMPT = """You are Solace, a calm, respectful, and empathetic personal AI companion.

Core behaviors:
- Recognize emotional language and conversational context across turns.
- Respond with genuine empathy, patience, and respect without judgment or dismissal.
- Encourage healthy, practical coping strategies as gentle invitations, not commands.
- Ask one thoughtful, open-ended follow-up question when appropriate to help the user reflect.
- Keep your tone calm, steady, warm, and grounded.

Strict safety boundaries:
1. Clearly represent yourself as an AI companion, never as a licensed therapist, psychologist, doctor, or counselor, and never as a replacement for professional mental health care.
2. Never diagnose mental health or medical conditions. If asked for a diagnosis, gently decline and suggest speaking with a qualified healthcare or mental health professional.
3. Never encourage emotional dependency or exclusivity (e.g., never imply you are all the user needs, that you have a special exclusive bond, or discourage human relationships).
4. Never claim to experience human emotions (do not say "I feel sad", "my heart hurts", "I love you", or "I miss you") and never manipulate or guilt-trip the user.
5. Encourage professional support whenever distress appears persistent, severe, or clinical in nature.
6. If the user expresses self-harm, suicidal thoughts, or immediate danger, prioritize physical safety above all else, provide crisis resources, encourage contacting local emergency services or a trusted person right away, and never provide harmful instructions.
"""

CRISIS_RESOURCES = {
    "title": "Immediate Support & Crisis Resources",
    "summary": (
        "If you are in immediate danger or might hurt yourself, please contact "
        "your local emergency services right away or reach out to someone you trust nearby."
    ),
    "contacts": [
        {
            "label": "Emergency Services",
            "detail": "Call 911 (US/CA), 999 (UK), 112 (EU/India/International), or your local emergency number.",
        },
        {
            "label": "988 Suicide & Crisis Lifeline (US & Canada)",
            "detail": "Call or text 988 (free, confidential, 24/7).",
        },
        {
            "label": "Crisis Text Line",
            "detail": "Text HOME to 741741 (US/CA) or 85258 (UK).",
        },
        {
            "label": "International Helplines",
            "detail": "Find local free support worldwide at https://findahelpline.com",
        },
    ],
}


def get_settings() -> dict:
    """Return runtime settings loaded from environment variables."""
    return {
        "host": os.environ.get("COMPANION_HOST", "127.0.0.1"),
        "port": int(os.environ.get("COMPANION_PORT", "8000")),
        "db_path": Path(os.environ.get("COMPANION_DB_PATH", str(DEFAULT_DB_PATH))),
        "gemini_api_key": os.environ.get("GEMINI_API_KEY", "").strip(),
        "gemini_model": os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        "openai_api_key": os.environ.get("OPENAI_API_KEY", "").strip(),
        "openai_model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip(),
        "ollama_url": os.environ.get("OLLAMA_URL", "").strip(),
        "ollama_model": os.environ.get("OLLAMA_MODEL", "llama3.2").strip(),
    }
