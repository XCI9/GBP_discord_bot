from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import dotenv_values


APP_DIR = Path(__file__).resolve().parent
ENV_FILE = APP_DIR / ".env"


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return default


def _as_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: Any, default: int) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _split_ids(value: Any) -> set[int]:
    if value is None:
        return set()
    text = str(value).strip()
    if not text:
        return set()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = None

    values: list[Any]
    if isinstance(parsed, list):
        values = parsed
    else:
        values = text.replace(",", " ").split()

    result: set[int] = set()
    for item in values:
        try:
            result.add(int(str(item).strip()))
        except (TypeError, ValueError):
            continue
    return result


def _env(env: dict[str, str], key: str, default: str = "") -> str:
    return os.environ.get(key) or env.get(key) or default


def _load_discord_bot(env: dict[str, str]) -> tuple[str, dict[str, bool]]:
    token = _env(env, "DISCORD_TOKEN")
    intents: dict[str, bool] = {}

    raw_bots = _env(env, "DISCORD_BOTS")
    if raw_bots:
        bots = json.loads(raw_bots)
        if not isinstance(bots, list) or not bots or not isinstance(bots[0], dict):
            raise ValueError("DISCORD_BOTS must be a non-empty JSON array")
        first_bot = bots[0]
        token = token or str(first_bot.get("token") or "")
        raw_intents = first_bot.get("intent")
        if isinstance(raw_intents, dict):
            intents = {str(key): bool(value) for key, value in raw_intents.items()}

    return token, intents


@dataclass(frozen=True)
class RuntimeConfig:
    discord_token: str
    discord_intents: dict[str, bool] = field(default_factory=dict)
    log_level: str = "INFO"
    backend_url: str = "http://tsugubot.com:8080"
    data_backend_url: str = "http://127.0.0.1:3002"
    timeout: float = 60.0
    use_easy_bg: bool = True
    compress: bool = True
    allowed_channel_ids: set[int] = field(default_factory=set)
    thread_join_interval: int = 300
    thread_auto_archive_duration: int = 10080
    sync_slash_on_ready: bool = False
    sync_slash_guild_ids: set[int] = field(default_factory=set)


def load_config(env_file: Path = ENV_FILE) -> RuntimeConfig:
    loaded = dotenv_values(env_file) if env_file.exists() else {}
    env = {str(key): str(value) for key, value in loaded.items() if value is not None}
    token, intents = _load_discord_bot(env)

    return RuntimeConfig(
        discord_token=token,
        discord_intents=intents,
        log_level=_env(env, "LOG_LEVEL", "INFO").upper(),
        backend_url=_env(env, "TSUGU_BACKEND_URL", "http://tsugubot.com:8080").rstrip("/"),
        data_backend_url=_env(env, "TSUGU_DATA_BACKEND_URL", "http://127.0.0.1:3002").rstrip("/"),
        timeout=_as_float(_env(env, "TSUGU_TIMEOUT", "60"), 60.0),
        use_easy_bg=_as_bool(_env(env, "TSUGU_USE_EASY_BG", "True"), True),
        compress=_as_bool(_env(env, "TSUGU_COMPRESS", "True"), True),
        allowed_channel_ids=_split_ids(_env(env, "TSUGU_ALLOWED_CHANNEL_IDS")),
        thread_join_interval=_as_int(_env(env, "TSUGU_THREAD_JOIN_INTERVAL", "300"), 300),
        thread_auto_archive_duration=_as_int(
            _env(env, "TSUGU_THREAD_AUTO_ARCHIVE_DURATION", "10080"),
            10080,
        ),
        sync_slash_on_ready=_as_bool(_env(env, "TSUGU_SYNC_SLASH_ON_READY", "False"), False),
        sync_slash_guild_ids=_split_ids(_env(env, "TSUGU_SYNC_SLASH_GUILD_IDS")),
    )
