"""HTTP server and REST API for the empathetic AI companion web application."""

from __future__ import annotations

from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlparse

from .config import AI_DISCLAIMER, APP_NAME, APP_TAGLINE, CRISIS_RESOURCES, FRONTEND_DIR, get_settings
from .coping import COPING_LIBRARY
from .engine import CompanionEngine
from .storage import ConversationStore


class CompanionApp:
    """Holds shared engine, storage, and static directory."""

    def __init__(self, settings: dict | None = None) -> None:
        self.settings = settings or get_settings()
        self.store = ConversationStore(self.settings["db_path"])
        self.engine = CompanionEngine(self.settings)
        self.frontend_dir = Path(FRONTEND_DIR)


def make_handler(app: CompanionApp):
    """Create a BaseHTTPRequestHandler bound to a CompanionApp instance."""

    class CompanionHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            # Keep server output clean during tests and normal runs.
            return

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "app_name": APP_NAME,
                        "tagline": APP_TAGLINE,
                        "disclaimer": AI_DISCLAIMER,
                        "provider": app.engine.llm.active_provider,
                    },
                )
                return

            if path == "/api/coping":
                self._send_json(
                    HTTPStatus.OK,
                    {"strategies": [asdict(item) for item in COPING_LIBRARY]},
                )
                return

            if path == "/api/crisis-resources":
                self._send_json(HTTPStatus.OK, CRISIS_RESOURCES)
                return

            if path == "/api/conversations":
                conversations = app.store.list_conversations()
                self._send_json(HTTPStatus.OK, {"conversations": conversations})
                return

            if path.startswith("/api/conversations/"):
                conv_id = path.removeprefix("/api/conversations/").strip("/")
                conv = app.store.get_conversation(conv_id)
                if conv is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Conversation not found."})
                    return
                self._send_json(HTTPStatus.OK, conv)
                return

            self._serve_static(path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/conversations":
                body = self._read_json_body()
                title = (body.get("title") or "New Check-In").strip() if isinstance(body, dict) else "New Check-In"
                conv = app.store.create_conversation(title=title or "New Check-In")
                self._send_json(HTTPStatus.CREATED, conv)
                return

            if path == "/api/chat":
                body = self._read_json_body()
                if not isinstance(body, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON payload."})
                    return

                message = (body.get("message") or "").strip()
                if not message:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Message cannot be empty."})
                    return
                if len(message) > 4000:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Message is too long (max 4000 characters)."})
                    return

                conv_id = (body.get("conversation_id") or "").strip()
                if conv_id:
                    conv = app.store.get_conversation(conv_id)
                    if conv is None:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Conversation not found."})
                        return
                else:
                    conv = app.store.create_conversation()
                    conv_id = conv["id"]

                history = conv["messages"]
                reply = app.engine.respond(message, history=history)

                user_meta = {
                    "emotion": reply.emotion.primary,
                    "secondary_emotions": reply.emotion.secondary,
                    "intensity": reply.emotion.intensity,
                    "themes": reply.emotion.themes,
                }
                user_msg = app.store.add_message(conv_id, "user", message, user_meta)
                app.store.update_title_if_default(conv_id, message)
                assistant_msg = app.store.add_message(conv_id, "assistant", reply.reply, reply.metadata)

                payload = {
                    "conversation_id": conv_id,
                    "user_message": user_msg,
                    "assistant_message": assistant_msg,
                    "emotion": asdict(reply.emotion),
                    "safety_category": reply.safety_category,
                    "requires_crisis_card": reply.requires_crisis_card,
                    "crisis_resources": reply.crisis_resources,
                    "coping_suggestion": asdict(reply.coping_suggestion) if reply.coping_suggestion else None,
                    "provider": reply.provider,
                    "disclaimer": AI_DISCLAIMER,
                }
                self._send_json(HTTPStatus.OK, payload)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})

        def do_DELETE(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            if path.startswith("/api/conversations/"):
                conv_id = path.removeprefix("/api/conversations/").strip("/")
                deleted = app.store.delete_conversation(conv_id)
                if not deleted:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Conversation not found."})
                    return
                self._send_json(HTTPStatus.OK, {"deleted": True, "conversation_id": conv_id})
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})

        def _read_json_body(self) -> dict | None:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            try:
                return json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return None

        def _send_json(self, status: HTTPStatus, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _serve_static(self, req_path: str) -> None:
            rel_path = "index.html" if req_path in ("", "/") else req_path.lstrip("/")
            target = (app.frontend_dir / rel_path).resolve()
            if not str(target).startswith(str(app.frontend_dir.resolve())) or not target.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "File not found."})
                return

            mime_type, _ = mimetypes.guess_type(str(target))
            content_type = mime_type or "application/octet-stream"
            data = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8" if content_type.startswith("text/") or content_type == "application/javascript" else content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return CompanionHandler


def create_server(settings: dict | None = None) -> tuple[ThreadingHTTPServer, CompanionApp]:
    """Instantiate ThreadingHTTPServer and CompanionApp."""
    app = CompanionApp(settings=settings)
    host = app.settings["host"]
    port = app.settings["port"]
    server = ThreadingHTTPServer((host, port), make_handler(app))
    return server, app


def run_server() -> None:
    """Start the HTTP server until interrupted."""
    server, app = create_server()
    host, port = server.server_address
    print(f"{APP_NAME} ({APP_TAGLINE}) running at http://{host}:{port}")
    print(f"Engine mode: {app.engine.llm.active_provider}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down gently...")
    finally:
        server.server_close()
