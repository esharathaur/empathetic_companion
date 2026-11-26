# Solace — Empathetic Personal AI Companion

Solace is a calm, safety-first empathetic personal AI companion web application built with zero external package dependencies using Python's standard library (`http.server`, `sqlite3`, `urllib`) and a clean HTML/CSS/JS interface.

> **Important Notice:** Solace is an AI companion, **not** a licensed therapist, psychologist, or doctor, and **not** a replacement for professional mental health care.

## Key Features

- **Emotion & Context Recognition:** Detects emotional language (`sadness`, `anxiety`, `overwhelm`, `loneliness`, `anger`, `guilt_shame`, `confusion`, `positive`, `neutral`), intensity levels, negation cues, and life themes across turns.
- **Empathetic, Non-Judgmental Responses:** Reflects feelings respectfully, tracks emotional shifts across turns, respects "just listening" requests, and asks non-repetitive, thoughtful follow-up questions.
- **Healthy Coping Toolkit:** Offers optional, gentle coping invitations (4-4-6 paced breathing, 5-4-3-2-1 grounding, one tiny step, self-compassion pause, physical reset, low-pressure connection, reflection journaling) without pushing exercises.
- **Safety-First Guardrails:**
  - Never claims clinical credentials or therapy/medical authority.
  - Refuses to diagnose mental health conditions and encourages licensed professional evaluation.
  - Sets warm, clear boundaries against emotional dependency and never claims human emotions.
  - Prioritizes physical safety on self-harm or immediate-danger signals, refuses harmful instructions, and displays emergency & crisis helpline contacts.
  - Sanitizes all outputs (including optional external LLM responses) through a final safety filter.

## Quick Start

From the project root (`C:\Users\DELL\.gemini\antigravity\scratch\empathetic_companion`):

```powershell
python run.py
```

Or using the full Python path if `python` is not on your PATH:

```powershell
& "C:\Users\DELL\AppData\Local\Python\bin\python.exe" run.py
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser.

## Optional Configuration (Environment Variables)

Solace runs out-of-the-box offline with its built-in empathetic engine. You can optionally connect an LLM (still governed by `SYSTEM_PROMPT` and output safety guardrails):

- `COMPANION_HOST` (default: `127.0.0.1`)
- `COMPANION_PORT` (default: `8000`)
- `COMPANION_DB_PATH` (default: `storage/companion.db`)
- `GEMINI_API_KEY` and optional `GEMINI_MODEL` (default: `gemini-2.5-flash`)
- `OPENAI_API_KEY` and optional `OPENAI_MODEL` (default: `gpt-4o-mini`)
- `OLLAMA_URL` and optional `OLLAMA_MODEL` (default: `llama3.2`)

## Running Tests

```powershell
& "C:\Users\DELL\AppData\Local\Python\bin\python.exe" -m unittest discover -s tests -v
```
