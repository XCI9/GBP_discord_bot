from __future__ import annotations

from base64 import b64decode
from typing import Any

import httpx
from nonebot import get_driver, on_command
from nonebot.adapters.discord import Bot
from nonebot.adapters.discord.event import MessageEvent
from nonebot.adapters.discord.message import Message, MessageSegment
from nonebot.log import logger
from nonebot.matcher import Matcher
from nonebot.params import CommandArg


PENDING_TEXT = "生成中..."
DEFAULT_SERVER = 0
DEFAULT_DISPLAYED_SERVER_LIST = [0]
GACHA_TYPES = {
    "kirafes",
    "dreamfes",
    "limited",
    "permanent",
    "free",
    "birthday",
    "special",
    "miracle",
}

SERVER_ALIASES = {
    "jp": 0,
    "japan": 0,
    "日": 0,
    "日服": 0,
    "en": 1,
    "global": 1,
    "intl": 1,
    "國際": 1,
    "国际": 1,
    "tw": 2,
    "taiwan": 2,
    "台": 2,
    "台服": 2,
    "繁中": 2,
    "cn": 3,
    "china": 3,
    "国": 3,
    "國": 3,
    "国服": 3,
    "國服": 3,
    "kr": 4,
    "korea": 4,
    "韓": 4,
    "韩": 4,
    "韓服": 4,
    "韩服": 4,
}


def _message_text(message: Message) -> str:
    if hasattr(message, "extract_plain_text"):
        return message.extract_plain_text().strip()
    return message.extract_content().strip()


def _backend_url() -> str:
    url = str(getattr(get_driver().config, "tsugu_backend_url", "") or "http://127.0.0.1:3000")
    return url.rstrip("/")


def _data_backend_url() -> str:
    url = str(getattr(get_driver().config, "tsugu_data_backend_url", "") or "http://127.0.0.1:3002")
    return url.rstrip("/")


def _timeout() -> float:
    value = getattr(get_driver().config, "tsugu_timeout", 30)
    try:
        return float(value)
    except (TypeError, ValueError):
        return 30.0


def _server_id(token: str) -> int | None:
    return SERVER_ALIASES.get(token.lower())


def _int_or_none(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _is_int_string(value: str | None) -> bool:
    return _int_or_none(value) is not None


def _platform(bot: Bot) -> str:
    return bot.adapter.get_name().lower()


async def _get_user_main_server(platform: str, user_id: str) -> int:
    main_server, _ = await _get_user_servers(platform, user_id)
    return main_server


async def _get_user_servers(platform: str, user_id: str) -> tuple[int, list[int]]:
    async with httpx.AsyncClient(timeout=_timeout()) as client:
        response = await client.post(
            f"{_data_backend_url()}/user/getUserData",
            json={"platform": platform, "userId": user_id},
        )
        response.raise_for_status()
        data = response.json()

    user_data = data.get("data") if isinstance(data, dict) else None
    if not isinstance(user_data, dict):
        return DEFAULT_SERVER, list(DEFAULT_DISPLAYED_SERVER_LIST)

    try:
        main_server = int(user_data.get("mainServer", DEFAULT_SERVER))
    except (TypeError, ValueError):
        main_server = DEFAULT_SERVER
    if main_server < 0 or main_server > 4:
        main_server = DEFAULT_SERVER

    displayed = user_data.get("displayedServerList")
    if not isinstance(displayed, list):
        return main_server, [main_server]

    displayed_servers: list[int] = []
    for server in displayed:
        if isinstance(server, int) and not isinstance(server, bool) and 0 <= server <= 4 and server not in displayed_servers:
            displayed_servers.append(server)
    if not displayed_servers:
        displayed_servers.append(main_server)
    return main_server, displayed_servers


def _pop_flag_value(tokens: list[str], index: int, flag: str) -> tuple[str | None, int]:
    value = tokens[index][len(flag) :]
    if value:
        return value, index
    if index + 1 >= len(tokens):
        return None, index
    return tokens[index + 1], index + 1


def _parse_target(token: str) -> tuple[str, int] | None:
    lowered = token.lower()
    if lowered.startswith("t") and lowered[1:].isdigit():
        return "tier", int(lowered[1:])
    if token.isdigit():
        return "playerId", int(token)
    return None


def _parse_rate_args(text: str) -> dict[str, Any]:
    tokens = text.split()
    payload: dict[str, Any] = {"mainServer": DEFAULT_SERVER, "compress": True}

    index = 0
    while index < len(tokens):
        token = tokens[index]
        lowered = token.lower()

        if lowered in {"tier", "rank"}:
            if index + 1 >= len(tokens) or not tokens[index + 1].isdigit():
                raise ValueError("tier/rank 後面需要數字，例如：!查岗 tier 1")
            payload["tier"] = int(tokens[index + 1])
            index += 2
            continue

        if lowered in {"player", "uid"}:
            if index + 1 >= len(tokens) or not tokens[index + 1].isdigit():
                raise ValueError("player/uid 後面需要玩家 ID，例如：!查岗 player 12345678")
            payload["playerId"] = int(tokens[index + 1])
            index += 2
            continue

        if lowered in {"-d", "--day"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            if value is None or not value.isdigit():
                raise ValueError("-d/--day 後面需要數字")
            payload["day"] = int(value)
            index = consumed + 1
            continue

        if lowered in {"-c", "--count"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            if value is None or not value.isdigit():
                raise ValueError("-c/--count 後面需要數字")
            payload["count"] = int(value)
            index = consumed + 1
            continue

        if lowered in {"-e", "--event", "event"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            parsed_value = _int_or_none(value)
            if parsed_value is None:
                raise ValueError("-e/--event 後面需要活動 ID")
            payload["eventId"] = parsed_value
            index = consumed + 1
            continue

        if lowered in {"-s", "--server", "server"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            server = _server_id(value or "")
            if server is None:
                raise ValueError("伺服器請使用 jp/en/tw/cn/kr 或 日服/台服/國服/韓服")
            payload["mainServer"] = server
            index = consumed + 1
            continue

        server = _server_id(token)
        if server is not None:
            payload["mainServer"] = server
            index += 1
            continue

        target = _parse_target(token)
        if target and "playerId" not in payload and "tier" not in payload:
            payload[target[0]] = target[1]
            index += 1
            continue

        if _is_int_string(token) and "eventId" not in payload:
            payload["eventId"] = int(token)
            index += 1
            continue

        if "limit" not in payload:
            payload["limit"] = token
            index += 1
            continue

        raise ValueError(f"無法解析參數：{token}")

    if "playerId" not in payload and "tier" not in payload:
        raise ValueError("請提供玩家 ID 或 t1~t10，例如：!查岗 12345678 cn 或 !查岗 t1 cn")

    return payload


def _parse_sleep_args(text: str) -> dict[str, Any]:
    tokens = text.split()
    payload: dict[str, Any] = {"mainServer": DEFAULT_SERVER, "compress": True}

    index = 0
    while index < len(tokens):
        token = tokens[index]
        lowered = token.lower()

        if lowered in {"tier", "rank"}:
            if index + 1 >= len(tokens) or not tokens[index + 1].isdigit():
                raise ValueError("tier/rank 後面需要數字，例如：!查睡眠 tier 1")
            payload["tier"] = int(tokens[index + 1])
            index += 2
            continue

        if lowered in {"player", "uid"}:
            if index + 1 >= len(tokens) or not tokens[index + 1].isdigit():
                raise ValueError("player/uid 後面需要玩家 ID，例如：!查睡眠 player 12345678")
            payload["playerId"] = int(tokens[index + 1])
            index += 2
            continue

        if lowered in {"-t", "--time", "time"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            if value is None or not value.isdigit():
                raise ValueError("-t/--time 後面需要分鐘數，至少 5")
            payload["time"] = int(value)
            index = consumed + 1
            continue

        if lowered in {"-e", "--event", "event"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            parsed_value = _int_or_none(value)
            if parsed_value is None:
                raise ValueError("-e/--event 後面需要活動 ID")
            payload["eventId"] = parsed_value
            index = consumed + 1
            continue

        if lowered in {"-s", "--server", "server"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            server = _server_id(value or "")
            if server is None:
                raise ValueError("伺服器請使用 jp/en/tw/cn/kr 或 日服/台服/國服/韓服")
            payload["mainServer"] = server
            index = consumed + 1
            continue

        server = _server_id(token)
        if server is not None:
            payload["mainServer"] = server
            index += 1
            continue

        target = _parse_target(token)
        if target and "playerId" not in payload and "tier" not in payload:
            payload[target[0]] = target[1]
            index += 1
            continue

        if _is_int_string(token) and "eventId" not in payload:
            payload["eventId"] = int(token)
            index += 1
            continue

        raise ValueError(f"無法解析參數：{token}")

    if "playerId" not in payload and "tier" not in payload:
        raise ValueError("請提供玩家 ID 或 t1~t10，例如：!查睡眠 12345678 cn 或 !查睡眠 t1 cn")

    if "time" in payload and payload["time"] < 5:
        raise ValueError("time 至少需要 5 分鐘")

    return payload


def _parse_gacha_args(text: str, main_server: int) -> dict[str, Any]:
    tokens = text.split()
    payload: dict[str, Any] = {"mainServer": main_server, "compress": True}

    index = 0
    if index < len(tokens) and tokens[index].isdigit():
        payload["times"] = int(tokens[index])
        index += 1

    if index < len(tokens):
        selector = tokens[index].lower()
        selector_id = _int_or_none(selector)
        if selector_id is not None:
            payload["gachaId"] = selector_id
        elif selector in GACHA_TYPES:
            payload["gachaType"] = selector
            if index + 1 < len(tokens):
                offset_token = tokens[index + 1]
                try:
                    offset = int(offset_token)
                except ValueError as exc:
                    raise ValueError("gacha type offset must be -1, -2, ...") from exc
                if offset > 0:
                    raise ValueError("gacha type offset must be 0 or negative")
                payload["gachaOffset"] = offset
                index += 1
        else:
            raise ValueError("second argument must be a gacha id or one of kirafes/dreamfes/limited/permanent/free/birthday/special/miracle")
        index += 1

    if index < len(tokens):
        raise ValueError(f"unexpected argument: {tokens[index]}")

    return payload


def _parse_gacha_search_args(text: str, main_server: int, displayed_servers: list[int]) -> dict[str, Any]:
    tokens = text.split()
    payload: dict[str, Any] = {
        "mainServer": main_server,
        "displayedServerList": displayed_servers,
        "useEasyBG": True,
        "compress": True,
    }

    index = 0
    if index < len(tokens):
        selector = tokens[index].lower()
        selector_id = _int_or_none(selector)
        if selector_id is not None:
            payload["gachaId"] = selector_id
        elif selector in GACHA_TYPES:
            payload["gachaType"] = selector
            if index + 1 < len(tokens):
                offset_token = tokens[index + 1]
                try:
                    offset = int(offset_token)
                except ValueError as exc:
                    raise ValueError("gacha type offset must be -1, -2, ...") from exc
                if offset > 0:
                    raise ValueError("gacha type offset must be 0 or negative")
                payload["gachaOffset"] = offset
                index += 1
        else:
            raise ValueError("argument must be a gacha id or one of kirafes/dreamfes/limited/permanent/free/birthday/special/miracle")
        index += 1

    if index < len(tokens):
        raise ValueError(f"unexpected argument: {tokens[index]}")

    return payload


async def _gacha_payload_from_args(text: str, platform: str, user_id: str) -> dict[str, Any]:
    main_server = await _get_user_main_server(platform, user_id)
    return _parse_gacha_args(text, main_server)


async def _gacha_search_payload_from_args(text: str, platform: str, user_id: str) -> dict[str, Any]:
    main_server, displayed_servers = await _get_user_servers(platform, user_id)
    return _parse_gacha_search_args(text, main_server, displayed_servers)


async def _post_backend(endpoint: str, payload: dict[str, Any]) -> list[dict[str, str]]:
    async with httpx.AsyncClient(timeout=_timeout()) as client:
        response = await client.post(f"{_backend_url()}/{endpoint}", json=payload)
        response.raise_for_status()
        data = response.json()

    if not isinstance(data, list):
        raise RuntimeError(f"後端回傳格式不是 list：{data!r}")
    return data


def _to_discord_message(items: list[dict[str, str]]) -> Message:
    message = Message()
    for index, item in enumerate(items):
        item_type = item.get("type")
        value = item.get("string", "")
        if item_type == "string":
            message += MessageSegment.text(value)
        elif item_type == "base64":
            message += MessageSegment.attachment(
                file=f"xci9_result_{index}.jpg",
                content=b64decode(value),
            )
    if not message:
        return Message(MessageSegment.text("後端沒有回傳內容"))
    return message


async def _send_pending(bot: Bot, event: MessageEvent) -> tuple[Any, Any] | None:
    try:
        sent = await bot.send(event, PENDING_TEXT, reply_message=True)
        return sent.channel_id, sent.id
    except Exception as exc:
        logger.debug(f"Failed to send XCI9 pending message: {exc!r}")
        return None


async def _delete_pending(bot: Bot, pending: tuple[Any, Any] | None) -> None:
    if pending is None:
        return
    channel_id, message_id = pending
    try:
        await bot.delete_message(channel_id=channel_id, message_id=message_id)
    except Exception as exc:
        logger.debug(f"Failed to delete XCI9 pending message: {exc!r}")


top_rate = on_command(
    "查岗",
    aliases={"查崗", "top-rate", "toprate", "rate-detail", "check-rate"},
    priority=4,
    block=True,
)

top_sleep = on_command(
    "查睡眠",
    aliases={"sleep-stat", "topsleep", "top-sleep"},
    priority=4,
    block=True,
)


gacha_simulate = on_command(
    "抽卡模拟",
    aliases={"抽", "抽卡", "抽卡模擬", "gacha-sim", "gacha-simulate", "simulate-gacha", "roll", "rolls"},
    priority=0,
    block=True,
)

gacha_detail = on_command(
    "查卡池",
    aliases={"gacha", "search-gacha", "gacha-search"},
    priority=0,
    block=True,
)


@top_rate.handle()
async def _(bot: Bot, event: MessageEvent, matcher: Matcher, args: Message = CommandArg()) -> None:
    pending = await _send_pending(bot, event)
    try:
        payload = _parse_rate_args(_message_text(args))
        items = await _post_backend("topRateDetail", payload)
        result = _to_discord_message(items)
    except ValueError as exc:
        result = f"錯誤: {exc}"
    except Exception as exc:
        logger.opt(exception=exc).error("Failed to run XCI9 topRateDetail")
        result = f"後端錯誤: {exc}"
    finally:
        await _delete_pending(bot, pending)

    await matcher.finish(result)


@gacha_simulate.handle()
async def _(bot: Bot, event: MessageEvent, matcher: Matcher, args: Message = CommandArg()) -> None:
    pending = await _send_pending(bot, event)
    try:
        payload = await _gacha_payload_from_args(_message_text(args), _platform(bot), event.get_user_id())
        items = await _post_backend("gachaSimulate", payload)
        result = _to_discord_message(items)
    except ValueError as exc:
        result = f"参数错误: {exc}"
    except Exception as exc:
        logger.opt(exception=exc).error("Failed to run XCI9 gachaSimulate")
        result = f"抽卡模拟失败: {exc}"
    finally:
        await _delete_pending(bot, pending)

    await matcher.finish(result)


@gacha_detail.handle()
async def _(bot: Bot, event: MessageEvent, matcher: Matcher, args: Message = CommandArg()) -> None:
    pending = await _send_pending(bot, event)
    try:
        payload = await _gacha_search_payload_from_args(_message_text(args), _platform(bot), event.get_user_id())
        items = await _post_backend("searchGacha", payload)
        result = _to_discord_message(items)
    except ValueError as exc:
        result = f"参数错误: {exc}"
    except Exception as exc:
        logger.opt(exception=exc).error("Failed to run XCI9 searchGacha")
        result = f"查卡池失败: {exc}"
    finally:
        await _delete_pending(bot, pending)

    await matcher.finish(result)


@top_sleep.handle()
async def _(bot: Bot, event: MessageEvent, matcher: Matcher, args: Message = CommandArg()) -> None:
    pending = await _send_pending(bot, event)
    try:
        payload = _parse_sleep_args(_message_text(args))
        items = await _post_backend("topSleepStat", payload)
        result = _to_discord_message(items)
    except ValueError as exc:
        result = f"錯誤: {exc}"
    except Exception as exc:
        logger.opt(exception=exc).error("Failed to run XCI9 topSleepStat")
        result = f"後端錯誤: {exc}"
    finally:
        await _delete_pending(bot, pending)

    await matcher.finish(result)
