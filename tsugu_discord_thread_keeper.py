from __future__ import annotations

import asyncio
from typing import Any

from nonebot import get_driver
from nonebot.adapters import Event
from nonebot.adapters.discord import Bot
from nonebot.adapters.discord.api.types import ChannelType, is_unset
from nonebot.adapters.discord.event import (
    MessageEvent,
    ReadyEvent,
    ThreadCreateEvent,
    ThreadListSyncEvent,
    ThreadUpdateEvent,
)
from nonebot.log import logger
from nonebot.message import event_preprocessor


_THREAD_CHANNEL_TYPES = {
    ChannelType.ANNOUNCEMENT_THREAD,
    ChannelType.PUBLIC_THREAD,
    ChannelType.PRIVATE_THREAD,
}
_JOINED_THREAD_IDS: set[str] = set()
_TOUCHED_THREAD_IDS: set[str] = set()
_JOIN_TASKS: set[asyncio.Task] = set()
_PERIODIC_TASKS: dict[str, asyncio.Task] = {}


def _int_config(name: str, default: int) -> int:
    value = getattr(get_driver().config, name, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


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


def _thread_ids_from_event(event: Event) -> list[tuple[str, str | None]]:
    if isinstance(event, ThreadListSyncEvent):
        pairs: list[tuple[str, str | None]] = []
        for thread in event.threads:
            if not _is_thread_channel(thread):
                continue
            thread_id = _string_id(getattr(thread, "id", None))
            if thread_id is not None:
                pairs.append((thread_id, _string_id(getattr(thread, "parent_id", None))))
        return pairs

    if isinstance(event, (ThreadCreateEvent, ThreadUpdateEvent)):
        if not _is_thread_channel(event):
            return []
        thread_id = _string_id(getattr(event, "id", None))
        if thread_id is None:
            return []
        return [(thread_id, _string_id(getattr(event, "parent_id", None)))]

    if isinstance(event, MessageEvent):
        channel_id = _string_id(getattr(event, "channel_id", None))
        embedded_thread = getattr(event, "thread", None)
        if channel_id is None or not _is_thread_channel(embedded_thread):
            return []
        return [(channel_id, _string_id(getattr(embedded_thread, "parent_id", None)))]

    return []


def _thread_join_interval() -> int:
    return max(0, _int_config("tsugu_thread_join_interval", 300))


def _thread_auto_archive_duration() -> int:
    duration = _int_config("tsugu_thread_auto_archive_duration", 10080)
    return duration if duration in {0, 60, 1440, 4320, 10080} else 10080


async def _extend_thread_lifetime(bot: Bot, thread_id: str) -> None:
    duration = _thread_auto_archive_duration()
    if not duration or thread_id in _TOUCHED_THREAD_IDS:
        return

    try:
        await bot.modify_thread(
            channel_id=thread_id,
            auto_archive_duration=duration,
        )
    except Exception as exc:
        logger.debug(
            "Failed to extend Discord thread "
            f"{thread_id} auto-archive duration to {duration}: {exc!r}"
        )
        return

    _TOUCHED_THREAD_IDS.add(thread_id)
    logger.debug(
        "Extended Discord thread "
        f"{thread_id} auto-archive duration to {duration}"
    )


async def _join_thread(bot: Bot, thread_id: str) -> None:
    await _extend_thread_lifetime(bot, thread_id)
    if thread_id in _JOINED_THREAD_IDS:
        return
    try:
        await bot.join_thread(channel_id=thread_id)
    except Exception as exc:
        logger.debug(f"Failed to join Discord thread {thread_id}: {exc!r}")
        return
    _JOINED_THREAD_IDS.add(thread_id)
    logger.debug(f"Joined Discord thread {thread_id}")


async def _join_active_threads(bot: Bot, event: ReadyEvent) -> None:
    allowed_channel_ids = _allowed_channel_ids()
    if not allowed_channel_ids:
        return

    for guild in event.guilds:
        guild_id = _string_id(getattr(guild, "id", None))
        if guild_id is None:
            continue
        try:
            response = await bot.list_active_guild_threads(guild_id=guild_id)
        except Exception as exc:
            logger.debug(f"Failed to list active Discord threads for guild {guild_id}: {exc!r}")
            continue
        for thread in getattr(response, "threads", []):
            parent_id = _string_id(getattr(thread, "parent_id", None))
            thread_id = _string_id(getattr(thread, "id", None))
            if thread_id is not None and parent_id in allowed_channel_ids:
                await _join_thread(bot, thread_id)


async def _periodically_join_active_threads(bot: Bot, event: ReadyEvent) -> None:
    while True:
        await _join_active_threads(bot, event)
        interval = _thread_join_interval()
        if not interval:
            return
        await asyncio.sleep(interval)


def _schedule_join_active_threads(bot: Bot, event: ReadyEvent) -> None:
    bot_id = str(bot.self_id)
    if bot_id in _PERIODIC_TASKS and not _PERIODIC_TASKS[bot_id].done():
        return

    task = asyncio.create_task(_periodically_join_active_threads(bot, event))
    _PERIODIC_TASKS[bot_id] = task
    _JOIN_TASKS.add(task)
    task.add_done_callback(_JOIN_TASKS.discard)


@event_preprocessor
async def keep_discord_threads_joined(bot: Bot, event: Event) -> None:
    if isinstance(event, ReadyEvent):
        _schedule_join_active_threads(bot, event)
        return

    allowed_channel_ids = _allowed_channel_ids()
    if not allowed_channel_ids:
        return

    for thread_id, parent_id in _thread_ids_from_event(event):
        if parent_id in allowed_channel_ids:
            await _join_thread(bot, thread_id)
