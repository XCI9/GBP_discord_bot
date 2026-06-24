from typing import Any

from nonebot import get_driver, on_message
from nonebot.adapters import Event
from nonebot.adapters.discord import Bot
from nonebot.adapters.discord.event import MessageEvent
from nonebot.log import logger
from nonebot.message import event_postprocessor
from nonebot.rule import Rule

from tsugu_text_normalizer import normalize_command_text


PENDING_TEXT = "請稍後..."

SLOW_TEXT_COMMANDS = {
    "查卡",
    "查卡牌",
    "查卡面",
    "查卡插画",
    "查插画",
    "查角色",
    "查活动",
    "查曲",
    "查谱面",
    "随机曲",
    "随机",
    "查询分数表",
    "查分数表",
    "查询分数榜",
    "查分数榜",
    "查试炼",
    "查stage",
    "查舞台",
    "查festival",
    "查5v5",
    "查卡池",
    "ycm",
    "有车吗",
    "车来",
    "查玩家",
    "查询玩家",
    "玩家状态",
    "ycx",
    "ycxall",
    "myycx",
    "lsycx",
    "抽卡模拟",
}

REQUIRE_ARGS = {
    "查卡",
    "查卡牌",
    "查卡面",
    "查卡插画",
    "查插画",
    "查角色",
    "查曲",
    "查谱面",
    "查玩家",
    "查询玩家",
    "ycx",
    "lsycx",
}

INTEGER_FIRST_ARG = {
    "查卡面",
    "查卡插画",
    "查插画",
    "查谱面",
    "查玩家",
    "查询玩家",
    "ycx",
    "lsycx",
}

_pending_messages: dict[str, tuple[Any, Any]] = {}


def _command_prefixes() -> tuple[str, ...]:
    prefixes = getattr(get_driver().config, "command_start", None) or {"/", "!"}
    return tuple(sorted((str(prefix) for prefix in prefixes if prefix), key=len, reverse=True))


def _split_command_text(text: str) -> tuple[str, str] | None:
    normalized = normalize_command_text(text).strip()
    for prefix in _command_prefixes():
        if normalized.startswith(prefix):
            body = normalized[len(prefix) :].strip()
            break
    else:
        return None

    if not body:
        return None

    name, _, args = body.partition(" ")
    return name, args.strip()


def _looks_like_valid_slow_command(text: str) -> bool:
    parsed = _split_command_text(text)
    if parsed is None:
        return False

    name, args = parsed
    if name not in SLOW_TEXT_COMMANDS:
        return False

    if name in REQUIRE_ARGS and not args:
        return False

    if name in INTEGER_FIRST_ARG:
        first_arg = args.split(maxsplit=1)[0] if args else ""
        if not first_arg.isdigit():
            return False

    return True


async def _is_valid_slow_command(event: Event) -> bool:
    if not isinstance(event, MessageEvent):
        return False
    try:
        text = event.get_message().extract_content()
    except Exception as exc:
        logger.debug(f"Failed to read Discord message for pending rule: {exc!r}")
        return False
    return _looks_like_valid_slow_command(text)


pending_message = on_message(rule=Rule(_is_valid_slow_command), priority=0, block=False)


@pending_message.handle()
async def _(bot: Bot, event: MessageEvent) -> None:
    try:
        text = event.get_message().extract_content()
    except Exception as exc:
        logger.debug(f"Failed to read Discord message for pending hint: {exc!r}")
        return

    try:
        message = await bot.send(event, PENDING_TEXT, reply_message=True)
    except Exception as exc:
        logger.debug(f"Failed to send Discord pending hint: {exc!r}")
        return

    _pending_messages[str(event.id)] = (message.channel_id, message.id)


@event_postprocessor
async def _(bot: Bot, event: Event) -> None:
    if not isinstance(event, MessageEvent):
        return

    pending = _pending_messages.pop(str(event.id), None)
    if pending is None:
        return

    channel_id, message_id = pending
    try:
        await bot.delete_message(channel_id=channel_id, message_id=message_id)
    except Exception as exc:
        logger.debug(f"Failed to delete Discord pending hint: {exc!r}")
