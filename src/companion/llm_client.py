"""Optional LLM client using Python standard library HTTP requests."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .config import SYSTEM_PROMPT


class OptionalLLMClient:
    """Calls Gemini, OpenAI, or Ollama when configured; returns None otherwise."""

    def __init__(self, settings: dict) -> None:
        self.settings = settings

    @property
    def active_provider(self) -> str:
        if self.settings.get("gemini_api_key"):
            return "gemini"
        if self.settings.get("openai_api_key"):
            return "openai"
        if self.settings.get("ollama_url"):
            return "ollama"
        return "local_empathetic_engine"

    def generate(
        self,
        history: list[dict],
        user_message: str,
        guidance_note: str,
    ) -> str | None:
        """Generate a response from the configured LLM provider, or None."""
        provider = self.active_provider
        if provider == "local_empathetic_engine":
            return None

        system_instruction = f"{SYSTEM_PROMPT}\n\nTurn context:\n{guidance_note}"
        recent_turns = history[-10:]

        try:
            if provider == "gemini":
                return self._call_gemini(system_instruction, recent_turns, user_message)
            if provider == "openai":
                return self._call_openai(system_instruction, recent_turns, user_message)
            if provider == "ollama":
                return self._call_ollama(system_instruction, recent_turns, user_message)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, ValueError):
            return None
        return None

    def _call_gemini(self, system_instruction: str, history: list[dict], user_message: str) -> str | None:
        api_key = self.settings["gemini_api_key"]
        model = self.settings["gemini_model"]
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        contents = []
        for msg in history:
            role = "model" if msg.get("role") == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": msg.get("content", "")}]})
        contents.append({"role": "user", "parts": [{"text": user_message}]})

        payload = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.65, "maxOutputTokens": 450},
        }
        data = self._post_json(url, payload)
        candidates = data.get("candidates") or []
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts).strip()
        return text or None

    def _call_openai(self, system_instruction: str, history: list[dict], user_message: str) -> str | None:
        api_key = self.settings["openai_api_key"]
        model = self.settings["openai_model"]
        messages = [{"role": "system", "content": system_instruction}]
        for msg in history:
            role = "assistant" if msg.get("role") == "assistant" else "user"
            messages.append({"role": role, "content": msg.get("content", "")})
        messages.append({"role": "user", "content": user_message})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.65,
            "max_tokens": 450,
        }
        headers = {"Authorization": f"Bearer {api_key}"}
        data = self._post_json("https://api.openai.com/v1/chat/completions", payload, headers)
        choices = data.get("choices") or []
        if not choices:
            return None
        return (choices[0].get("message", {}).get("content") or "").strip() or None

    def _call_ollama(self, system_instruction: str, history: list[dict], user_message: str) -> str | None:
        base_url = self.settings["ollama_url"].rstrip("/")
        model = self.settings["ollama_model"]
        messages = [{"role": "system", "content": system_instruction}]
        for msg in history:
            role = "assistant" if msg.get("role") == "assistant" else "user"
            messages.append({"role": role, "content": msg.get("content", "")})
        messages.append({"role": "user", "content": user_message})

        payload = {"model": model, "messages": messages, "stream": False}
        data = self._post_json(f"{base_url}/api/chat", payload)
        return (data.get("message", {}).get("content") or "").strip() or None

    @staticmethod
    def _post_json(url: str, payload: dict, extra_headers: dict | None = None) -> dict:
        body = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if extra_headers:
            headers.update(extra_headers)
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
