from typing import Any

from nonebot.log import logger
from nonebot.adapters.discord import Bot, CommandOption, on_slash_command
from nonebot.adapters.discord.api import (
    InteractionCallbackType,
    InteractionResponse,
    StringOption,
)
from nonebot.adapters.discord.event import ApplicationCommandInteractionEvent
from nonebot.adapters.discord.message import Message, MessageSegment, parse_message
from nonebot_plugin_alconna.uniseg import UniMessage
from nonebot_plugin_tsugu_bangdream_bot._commands import (
    event_stage,
    get_card_illustration,
    get_player_list,
    player_info,
    random_song,
    room_list,
    search_card,
    search_character,
    search_event,
    search_lsycx,
    search_player,
    search_song,
    search_ycx,
    search_ycx_all,
    set_default_servers,
    simulate_gacha,
    song_chart,
    song_meta,
    switch_main_server,
    switch_player_index,
)
from nonebot_plugin_tsugu_bangdream_bot._commands import (
    difficulty_id_fuzzy_search,
    server_name_fuzzy_search,
)
from nonebot_plugin_tsugu_bangdream_bot._utils import server_name_to_id
from tsugu_discord_help import get_help_text
from tsugu_text_normalizer import normalize_command_text
from tsugu_xci9_commands import (
    _gacha_payload_from_args,
    _gacha_search_payload_from_args,
    _parse_rate_args,
    _parse_sleep_args,
    _post_backend,
    _to_discord_message,
)


PENDING_TEXT = "生成中..."

SLOW_COMMAND_NAMES = {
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
    "查岗",
    "查崗",
    "top-rate",
    "toprate",
    "rate-detail",
    "check-rate",
    "查睡眠",
    "sleep-stat",
    "topsleep",
    "top-sleep",
    "抽卡模拟",
}

HELP_TEXT = """Tsugu commands

Text command help:
!help
!help 查卡

Slash wrapper:
/tsugu command:<original command text>

Slash-supported commands:
查卡, 查卡面, 查角色, 查活动, 查曲, 查谱面, 随机曲
查询分数表, 查试炼, 查卡池, ycm
查玩家, 玩家状态, 玩家状态列表
主服务器, 设置显示服务器, 玩家默认ID
ycx, ycxall, lsycx, 查岗, 查睡眠, 抽卡模拟

English aliases:
card, card-art, character, event, song, chart, random-song
meta, stage, gacha, room, player, status, player-list
server, display-servers, player-index
cutoff, cutoff-all, cutoff-history, top-rate, sleep-stat, gacha-sim
bind, unbind, forward-on, forward-off

Aliases include:
查卡牌, 查卡插画, 查插画, 随机, 查分数表, 查分数榜
查stage, 查舞台, 查festival, 查5v5, 有车吗, 车来
查询玩家, 玩家列表, 玩家信息列表, 服务器模式, 切换服务器
默认服务器, 设置默认服务器, 默认玩家ID, 默认玩家, 玩家ID, myycx

Examples:
/tsugu command:查卡 1399
/tsugu command:card 1399
/tsugu command:查曲 fire bird
/tsugu command:song fire bird
/tsugu command:查活动 177
/tsugu command:查活动 -1
/tsugu command:查卡池 limited -1
/tsugu command:查玩家 10000000 jp
/tsugu command:ycx 1000
/tsugu command:查岗 t1 cn
/tsugu command:查睡眠 12345678 cn
/tsugu command:ycm 大分

Text-only multi-step commands:
!绑定玩家
!解除绑定
!开启车牌转发
!关闭车牌转发
"""


tsugu_slash = on_slash_command(
    name="tsugu",
    description="Run a Tsugu BangDream command",
    options=[
        StringOption(
            name="command",
            description="Original Tsugu command, e.g. 查卡 1399",
            required=True,
        )
    ],
)


def _platform(bot: Bot) -> str:
    return bot.adapter.get_name().lower()


def _split_command(command: str) -> tuple[str, list[str], str]:
    text = command.strip()
    while text.startswith(("/", "!")):
        text = text[1:].strip()
    if not text:
        return "", [], ""
    parts = text.split()
    name = parts[0]
    raw_args = text[len(name) :].strip()
    return name, parts[1:], raw_args


async def _server_id(server_name: str) -> Any:
    try:
        return server_name_to_id(server_name)
    except ValueError:
        return await server_name_fuzzy_search(server_name)


def _int_arg(value: str, usage: str) -> int:
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(usage) from exc


def _int_or_none(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _should_show_pending(command: str) -> bool:
    command = normalize_command_text(command, allow_bare_alias=True)
    name, _, _ = _split_command(command)
    return name in SLOW_COMMAND_NAMES


async def _defer(bot: Bot, event: ApplicationCommandInteractionEvent) -> None:
    try:
        await bot.create_interaction_response(
            interaction_id=event.id,
            interaction_token=event.token,
            response=InteractionResponse(
                type=InteractionCallbackType.DEFERRED_CHANNEL_MESSAGE_WITH_SOURCE
            ),
        )
    except Exception as exc:
        logger.debug(f"Failed to defer Discord interaction: {exc!r}")


async def _show_pending(bot: Bot, event: ApplicationCommandInteractionEvent) -> None:
    try:
        await bot.edit_origin_interaction_response(
            application_id=event.application_id,
            interaction_token=event.token,
            content=PENDING_TEXT,
        )
    except Exception as exc:
        logger.debug(f"Failed to set Discord pending response: {exc!r}")


async def _respond(
    bot: Bot,
    event: ApplicationCommandInteractionEvent,
    result: str | UniMessage | Message,
) -> None:
    if isinstance(result, UniMessage):
        message = await result.export(bot, fallback=True)
    elif isinstance(result, Message):
        message = result
    else:
        message = Message(MessageSegment.text(str(result)))

    try:
        await bot.edit_origin_interaction_response(
            application_id=event.application_id,
            interaction_token=event.token,
            **parse_message(message),
        )
    except Exception:
        logger.exception("Failed to edit Discord interaction response, sending followup")
        await bot.send(event, message)


async def _execute(command: str, bot: Bot, event: ApplicationCommandInteractionEvent):
    command = normalize_command_text(command, allow_bare_alias=True)
    name, args, raw_args = _split_command(command)
    platform = _platform(bot)
    user_id = event.get_user_id()

    if not name or name in {"help", "commands", "帮助", "指令", "菜单"}:
        return get_help_text(raw_args)

    if name in {"查卡", "查卡牌"}:
        return await search_card(platform, user_id, raw_args)

    if name in {"查卡面", "查卡插画", "查插画"}:
        if not args:
            return "用法: 查卡面 <card_id>"
        return await get_card_illustration(_int_arg(args[0], "card_id 必须是数字"))

    if name == "查角色":
        return await search_character(platform, user_id, raw_args)

    if name == "查活动":
        return await search_event(platform, user_id, raw_args)

    if name == "查曲":
        return await search_song(platform, user_id, raw_args)

    if name == "查谱面":
        if not args:
            return "用法: 查谱面 <song_id> [difficulty]"
        difficulty = args[1] if len(args) > 1 else "expert"
        difficulty_id = await difficulty_id_fuzzy_search(difficulty)
        return await song_chart(
            platform,
            user_id,
            _int_arg(args[0], "song_id 必须是数字"),
            difficulty_id,
        )

    if name in {"随机曲", "随机"}:
        return await random_song(platform, user_id, raw_args)

    if name in {"查询分数表", "查分数表", "查询分数榜", "查分数榜"}:
        server = await _server_id(args[0]) if args else None
        return await song_meta(platform, user_id, server)

    if name in {"查试炼", "查stage", "查舞台", "查festival", "查5v5"}:
        meta = "-m" in args
        event_id = next((value for value in (_int_or_none(arg) for arg in args) if value is not None), None)
        return await event_stage(platform, user_id, event_id, meta)

    if name == "查卡池":
        payload = await _gacha_search_payload_from_args(raw_args, platform, user_id)
        return _to_discord_message(await _post_backend("searchGacha", payload))

    if name in {"ycm", "有车吗", "车来"}:
        return await room_list(raw_args or None)

    if name in {"查玩家", "查询玩家"}:
        if not args:
            return "用法: 查玩家 <player_id> [server_name]"
        server = await _server_id(args[1]) if len(args) > 1 else None
        return await search_player(
            platform,
            user_id,
            _int_arg(args[0], "player_id 必须是数字"),
            server,
        )

    if name == "玩家状态":
        index = int(args[0]) if args and args[0].isdigit() else None
        server_name = None
        if index is not None and len(args) > 1:
            server_name = args[1]
        elif index is None and args:
            server_name = args[0]
        return await player_info(platform, user_id, index, server_name)

    if name in {"玩家状态列表", "玩家列表", "玩家信息列表"}:
        return await get_player_list(platform, user_id)

    if name in {"主服务器", "服务器模式", "切换服务器"}:
        if not args:
            return "用法: 主服务器 <server_name>"
        return await switch_main_server(platform, user_id, await _server_id(args[0]))

    if name in {"设置显示服务器", "默认服务器", "设置默认服务器"}:
        if not args:
            return "用法: 设置显示服务器 <server_name...>"
        servers = [server_name_to_id(arg) for arg in args]
        return await set_default_servers(platform, user_id, servers)

    if name in {"玩家默认ID", "默认玩家ID", "默认玩家", "玩家ID"}:
        if not args:
            return "用法: 玩家默认ID <index>"
        return await switch_player_index(platform, user_id, _int_arg(args[0], "index 必须是数字"))

    if name == "ycx":
        if not args:
            return "用法: ycx <tier> [event_id] [server_name]"
        tier = _int_arg(args[0], "tier 必须是数字")
        event_id = _int_or_none(args[1]) if len(args) > 1 else None
        server_index = 2 if event_id is not None else 1
        server = await _server_id(args[server_index]) if len(args) > server_index else None
        return await search_ycx(platform, user_id, tier, event_id, server)

    if name in {"ycxall", "myycx"}:
        event_id = _int_or_none(args[0]) if args else None
        server_index = 1 if event_id is not None else 0
        server = await _server_id(args[server_index]) if len(args) > server_index else None
        return await search_ycx_all(platform, user_id, server, event_id)

    if name == "lsycx":
        if not args:
            return "用法: lsycx <tier> [event_id] [server_name]"
        tier = _int_arg(args[0], "tier 必须是数字")
        event_id = _int_or_none(args[1]) if len(args) > 1 else None
        server_index = 2 if event_id is not None else 1
        server = await _server_id(args[server_index]) if len(args) > server_index else None
        return await search_lsycx(platform, user_id, tier, event_id, server)

    if name in {"查岗", "查崗", "top-rate", "toprate", "rate-detail", "check-rate"}:
        payload = _parse_rate_args(raw_args)
        return _to_discord_message(await _post_backend("topRateDetail", payload))

    if name in {"查睡眠", "sleep-stat", "topsleep", "top-sleep"}:
        payload = _parse_sleep_args(raw_args)
        return _to_discord_message(await _post_backend("topSleepStat", payload))

    if name == "抽卡模拟":
        payload = await _gacha_payload_from_args(raw_args, platform, user_id)
        return _to_discord_message(await _post_backend("gachaSimulate", payload))

    if name in {"绑定玩家", "解除绑定", "解绑玩家", "开启车牌转发", "关闭车牌转发"}:
        return f"Discord slash wrapper 暂不支持 `{name}` 这种多步骤流程，请改用文字指令 `!{name}`。"

    return f"未知指令: {name}\n输入 `/tsugu command:help` 查看可用示例。"


@tsugu_slash.handle()
async def _(
    bot: Bot,
    event: ApplicationCommandInteractionEvent,
    command: CommandOption[str],
) -> None:
    await _defer(bot, event)
    if _should_show_pending(command):
        await _show_pending(bot, event)

    try:
        result = await _execute(command, bot, event)
    except ValueError as exc:
        result = f"错误: {exc}"
    except Exception as exc:
        logger.opt(exception=exc).error("Failed to run Tsugu slash command")
        result = f"执行失败: {exc}"

    await _respond(bot, event, result)
