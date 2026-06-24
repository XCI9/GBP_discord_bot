from __future__ import annotations

import copy
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


_SERVER: ThreadingHTTPServer | None = None
_LOCK = threading.Lock()
_DATA_DIR = Path(__file__).resolve().parent / "local_data"
_USERS_FILE = _DATA_DIR / "users.json"
DEFAULT_MAIN_SERVER = 0
DEFAULT_DISPLAYED_SERVER_LIST = [0]


def _default_user(platform: str, user_id: str) -> dict[str, Any]:
    return {
        "userId": user_id,
        "platform": platform,
        "mainServer": DEFAULT_MAIN_SERVER,
        "displayedServerList": list(DEFAULT_DISPLAYED_SERVER_LIST),
        "shareRoomNumber": False,
        "userPlayerIndex": 0,
        "userPlayerList": [],
    }


def _user_key(platform: str, user_id: str) -> str:
    if platform in {"onebot", "chronocat"}:
        platform = "red"
    return f"{platform}:{user_id}"


def _load_users() -> dict[str, Any]:
    if not _USERS_FILE.exists():
        return {}
    try:
        return json.loads(_USERS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save_users(users: dict[str, Any]) -> None:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    _USERS_FILE.write_text(
        json.dumps(users, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def _get_or_create_user(platform: str, user_id: str) -> dict[str, Any]:
    key = _user_key(platform, user_id)
    with _LOCK:
        users = _load_users()
        user = users.get(key)
        if not isinstance(user, dict):
            user = _default_user(platform, user_id)
            users[key] = user
            _save_users(users)
        return copy.deepcopy(user)


def _is_server(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 4


def _valid_update(update: Any) -> bool:
    if not isinstance(update, dict):
        return False
    if "mainServer" in update and not _is_server(update["mainServer"]):
        return False
    if "displayedServerList" in update:
        servers = update["displayedServerList"]
        if not isinstance(servers, list) or not servers or not all(_is_server(item) for item in servers):
            return False
    if "shareRoomNumber" in update and not isinstance(update["shareRoomNumber"], bool):
        return False
    if "userPlayerIndex" in update:
        index = update["userPlayerIndex"]
        if not isinstance(index, int) or isinstance(index, bool) or index < 0:
            return False
    return True


def _change_user_data(platform: str, user_id: str, update: dict[str, Any]) -> None:
    key = _user_key(platform, user_id)
    with _LOCK:
        users = _load_users()
        user = users.get(key)
        if not isinstance(user, dict):
            user = _default_user(platform, user_id)
        for field in ("mainServer", "displayedServerList", "shareRoomNumber", "userPlayerIndex"):
            if field in update:
                user[field] = update[field]
        users[key] = user
        _save_users(users)


class _Handler(BaseHTTPRequestHandler):
    server_version = "TsuguLocalDataBackend/1.0"

    def log_message(self, _format: str, *args: Any) -> None:
        return

    def _json_response(self, status_code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any] | None:
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None

    def do_GET(self) -> None:
        if self.path == "/health":
            self._json_response(200, {"status": "success", "data": "ok"})
            return
        if self.path == "/station/queryAllRoom":
            self._json_response(
                500,
                {
                    "status": "failed",
                    "data": "Local data backend does not support room list while the public Tsugu data backend is unavailable.",
                },
            )
            return
        self._json_response(404, {"status": "failed", "data": "Not found"})

    def do_POST(self) -> None:
        data = self._read_json()
        if data is None:
            self._json_response(400, {"status": "failed", "data": "Invalid JSON body"})
            return

        if self.path == "/user/getUserData":
            platform = data.get("platform")
            user_id = data.get("userId")
            if not isinstance(platform, str) or not isinstance(user_id, str):
                self._json_response(400, {"status": "failed", "data": "platform and userId are required"})
                return
            self._json_response(200, {"status": "success", "data": _get_or_create_user(platform, user_id)})
            return

        if self.path == "/user/changeUserData":
            platform = data.get("platform")
            user_id = data.get("userId")
            update = data.get("update")
            if not isinstance(platform, str) or not isinstance(user_id, str) or not _valid_update(update):
                self._json_response(400, {"status": "failed", "data": "Invalid user update"})
                return
            _change_user_data(platform, user_id, update)
            self._json_response(200, {"status": "success"})
            return

        if self.path in {"/user/bindPlayerRequest", "/user/bindPlayerVerification"}:
            self._json_response(
                500,
                {
                    "status": "failed",
                    "data": "Local data backend does not support player binding while the public Tsugu data backend is unavailable.",
                },
            )
            return

        if self.path == "/station/submitRoomNumber":
            self._json_response(
                500,
                {
                    "status": "failed",
                    "data": "Local data backend does not support room forwarding while the public Tsugu data backend is unavailable.",
                },
            )
            return

        self._json_response(404, {"status": "failed", "data": "Not found"})


def _configured_data_backend_url() -> str:
    try:
        from nonebot import get_driver

        return str(getattr(get_driver().config, "tsugu_data_backend_url", "") or "")
    except Exception:
        return ""


def start_local_data_backend(url: str | None = None) -> None:
    global _SERVER
    if _SERVER is not None:
        return

    data_backend_url = url or _configured_data_backend_url()
    parsed = urlparse(data_backend_url)
    if parsed.scheme not in {"http", "https"}:
        return
    if parsed.hostname not in {"127.0.0.1", "localhost"}:
        return

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        _SERVER = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    except OSError:
        return

    thread = threading.Thread(target=_SERVER.serve_forever, name="tsugu-local-data-backend", daemon=True)
    thread.start()
