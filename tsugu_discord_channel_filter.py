from __future__ import annotations

from typing import Any

from nonebot import get_driver
from nonebot.adapters import Event
from nonebot.adapters.discord import Bot
from nonebot.adapters.discord.api.types import ChannelType, is_unset
from nonebot.adapters.discord.event import MessageEvent
from nonebot.exception import IgnoredException
from nonebot.log import logger
from nonebot.message import event_preprocessor

_THREAD_CHANNEL_TYPES = {
    ChannelType.ANNOUNCEMENT_THREAD,
    ChannelType.PUBLIC_THREAD,
    ChannelType.PRIVATE_THREAD,
}
_CHANNEL_PARENT_CACHE: dict[str, str | None] = {}
_MAX_PARENT_CACHE_SIZE = 4096


def _allowed_channel_ids() -> set[str]:
    raw = getattr(get_driver().config, "tsugu_allowed_channel_ids", "") or ""
    if isinstance(raw, (list, tuple, set)):
        return {str(item).strip() for item in raw if str(item).strip()}
    return {
        item.strip()
        for item in str(raw).replace(";", ",").split(",")
        if item.strip()
    }


def _string_id(value: Any) -> str | None:
    if value is None or is_unset(value):
        return None
    text = str(value).strip()
    return text or None


def _is_thread_channel(channel: Any) -> bool:
    channel_type = getattr(channel, "type", None)
    if channel_type is None or is_unset(channel_type):
        return False
    if channel_type in _THREAD_CHANNEL_TYPES:
        return True
    raw_value = getattr(channel_type, "value", channel_type)
    return str(raw_value) in {"10", "11", "12"}


def _thread_parent_id_from_channel(channel: Any) -> str | None:
    if channel is None or is_unset(channel) or not _is_thread_channel(channel):
        return None
    return _string_id(getattr(channel, "parent_id", None))


def _cache_parent(channel_id: str, parent_id: str | None) -> None:
    if len(_CHANNEL_PARENT_CACHE) >= _MAX_PARENT_CACHE_SIZE:
        _CHANNEL_PARENT_CACHE.clear()
    _CHANNEL_PARENT_CACHE[channel_id] = parent_id


async def _thread_parent_channel_id(bot: Bot, event: MessageEvent) -> str | None:
    channel_id = _string_id(getattr(event, "channel_id", None))
    if channel_id is None:
        return None

    embedded_parent_id = _thread_parent_id_from_channel(getattr(event, "thread", None))
    if embedded_parent_id is not None:
        _cache_parent(channel_id, embedded_parent_id)
        return embedded_parent_id

    if channel_id in _CHANNEL_PARENT_CACHE:
        return _CHANNEL_PARENT_CACHE[channel_id]

    try:
        channel = await bot.get_channel(channel_id=channel_id)
    except Exception as exc:
        logger.debug(f"Failed to resolve Discord channel {channel_id}: {exc!r}")
        return None

    parent_id = _thread_parent_id_from_channel(channel)
    _cache_parent(channel_id, parent_id)
    return parent_id


@event_preprocessor
async def filter_discord_message_channel(bot: Bot, event: Event) -> None:
    if not isinstance(event, MessageEvent):
        return

    allowed_channel_ids = _allowed_channel_ids()
    if not allowed_channel_ids:
        return

    channel_id = _string_id(getattr(event, "channel_id", None)) or ""
    if channel_id in allowed_channel_ids:
        return

    parent_channel_id = await _thread_parent_channel_id(bot, event)
    if parent_channel_id in allowed_channel_ids:
        logger.debug(
            "Allowed Discord thread message from channel "
            f"{channel_id}; parent={parent_channel_id}"
        )
        return

    logger.debug(
        "Ignored Discord message from channel "
        f"{channel_id}; parent={parent_channel_id}; "
        f"allowed={sorted(allowed_channel_ids)}"
    )
    raise IgnoredException(f"Discord channel {channel_id} is not allowed")
