from __future__ import annotations

from copy import deepcopy
from typing import Any

from nonebot.adapters.discord.adapter import Adapter
from nonebot.log import logger


def _stringify_bitset_fields(data: Any) -> Any:
    if not isinstance(data, dict):
        return data

    normalized = deepcopy(data)

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for key in ("permissions", "allow", "deny"):
                if isinstance(value.get(key), int):
                    value[key] = str(value[key])
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(normalized)
    return normalized


def apply_discord_payload_patch() -> None:
    if getattr(Adapter, "_tsugu_payload_patch_applied", False):
        return

    original_payload_to_event = Adapter.payload_to_event.__func__

    def payload_to_event(cls: type[Adapter], payload: Any):
        try:
            payload.data = _stringify_bitset_fields(payload.data)
        except Exception as exc:
            logger.debug(f"Failed to normalize Discord payload bitsets: {exc!r}")
        return original_payload_to_event(cls, payload)

    Adapter.payload_to_event = classmethod(payload_to_event)
    Adapter._tsugu_payload_patch_applied = True
