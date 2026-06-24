from __future__ import annotations

from base64 import b64decode
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

import httpx
import tsugu_api_async
from tsugu_api_core.exception import FailedException

from discord_env import RuntimeConfig


PLATFORM = "discord"
DEFAULT_SERVER = 0
DEFAULT_DISPLAYED_SERVERS = [0]
SERVER_NAMES = {
    0: "jp",
    1: "en",
    2: "tw",
    3: "cn",
    4: "kr",
}
SERVER_FULL_NAMES = {
    0: "日服",
    1: "国际服",
    2: "台服",
    3: "国服",
    4: "韩服",
}
SERVER_ALIASES = {
    "0": 0,
    "jp": 0,
    "japan": 0,
    "日": 0,
    "日服": 0,
    "1": 1,
    "en": 1,
    "global": 1,
    "intl": 1,
    "國際": 1,
    "国际": 1,
    "國際服": 1,
    "国际服": 1,
    "2": 2,
    "tw": 2,
    "taiwan": 2,
    "台": 2,
    "台服": 2,
    "繁中": 2,
    "3": 3,
    "cn": 3,
    "china": 3,
    "国": 3,
    "國": 3,
    "国服": 3,
    "國服": 3,
    "4": 4,
    "kr": 4,
    "korea": 4,
    "韓": 4,
    "韩": 4,
    "韓服": 4,
    "韩服": 4,
}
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
DIFFICULTY_ALIASES = {
    "0": 0,
    "ez": 0,
    "easy": 0,
    "简单": 0,
    "簡單": 0,
    "1": 1,
    "nm": 1,
    "normal": 1,
    "普通": 1,
    "2": 2,
    "hd": 2,
    "hard": 2,
    "困难": 2,
    "困難": 2,
    "3": 3,
    "ex": 3,
    "expert": 3,
    "专家": 3,
    "專家": 3,
    "4": 4,
    "sp": 4,
    "special": 4,
    "特殊": 4,
}


@dataclass(frozen=True)
class ReplyPart:
    text: str | None = None
    file_bytes: bytes | None = None
    filename: str = "tsugu_result.jpg"


_CONFIG: RuntimeConfig | None = None


HELP_TEXT = """Tsugu commands

Common:
!help
!card 1399
!song fire bird
!event 177
!event -1
!rank 1000 -1
!cutoff-all -1 cn
!gacha limited -1
!gacha -1
!player 10000000 jp
!cutoff 1000
!roll 10 -1
!top-rate t1 -1 cn
!sleep-stat 12345678 -1 cn

Aliases:
card, card-art, character, event, song, chart, random-song
meta, stage, gacha, room, player, status, profiles
server, display-servers, player-index
cutoff, cutoff-all, cutoff-history, gacha-sim, roll
top-rate, sleep-stat

Chinese command names from Tsugu are also accepted, such as 查卡, 查活动, 查曲,
查卡池, 抽, 抽卡, 查岗, 查睡眠.
"""


COMMAND_ALIASES = {
    "help": "help",
    "commands": "help",
    "查卡": "card",
    "card": "card",
    "cards": "card",
    "search-card": "card",
    "card-search": "card",
    "查卡面": "card_art",
    "card-art": "card_art",
    "card-illustration": "card_art",
    "illustration": "card_art",
    "查角色": "character",
    "character": "character",
    "char": "character",
    "search-character": "character",
    "查活动": "event",
    "查活動": "event",
    "event": "event",
    "search-event": "event",
    "event-search": "event",
    "查曲": "song",
    "song": "song",
    "search-song": "song",
    "song-search": "song",
    "查谱面": "chart",
    "查譜面": "chart",
    "chart": "chart",
    "song-chart": "chart",
    "随机曲": "random",
    "隨機曲": "random",
    "随机": "random",
    "隨機": "random",
    "random": "random",
    "random-song": "random",
    "查询分数表": "meta",
    "查詢分數表": "meta",
    "查分数表": "meta",
    "查分數表": "meta",
    "meta": "meta",
    "song-meta": "meta",
    "score-meta": "meta",
    "score-table": "meta",
    "查试炼": "stage",
    "查試煉": "stage",
    "查stage": "stage",
    "查舞台": "stage",
    "stage": "stage",
    "event-stage": "stage",
    "trial": "stage",
    "查卡池": "gacha",
    "gacha": "gacha",
    "search-gacha": "gacha",
    "gacha-search": "gacha",
    "ycm": "room",
    "room": "room",
    "rooms": "room",
    "car": "room",
    "查玩家": "player",
    "player": "player",
    "search-player": "player",
    "player-search": "player",
    "玩家状态": "status",
    "玩家狀態": "status",
    "status": "status",
    "profile": "status",
    "player-status": "status",
    "玩家状态列表": "profiles",
    "玩家狀態列表": "profiles",
    "profiles": "profiles",
    "player-list": "profiles",
    "player-status-list": "profiles",
    "主服务器": "server",
    "主伺服器": "server",
    "server": "server",
    "main-server": "server",
    "set-server": "server",
    "设置显示服务器": "display_servers",
    "設定顯示伺服器": "display_servers",
    "设置默认服务器": "display_servers",
    "設定預設伺服器": "display_servers",
    "display-servers": "display_servers",
    "set-display-servers": "display_servers",
    "default-servers": "display_servers",
    "玩家默认ID": "player_index",
    "玩家預設ID": "player_index",
    "player-index": "player_index",
    "default-player": "player_index",
    "default-player-id": "player_index",
    "ycx": "cutoff",
    "cutoff": "cutoff",
    "rank": "cutoff",
    "tier": "cutoff",
    "ycxall": "cutoff_all",
    "cutoff-all": "cutoff_all",
    "ycx-all": "cutoff_all",
    "predict-line": "cutoff_all",
    "rank-all": "cutoff_all",
    "rankall": "cutoff_all",
    "tierall": "cutoff_all",
    "lsycx": "cutoff_history",
    "cutoff-history": "cutoff_history",
    "rank-history": "cutoff_history",
    "tier-history": "cutoff_history",
    "抽卡模拟": "gacha_sim",
    "抽卡模擬": "gacha_sim",
    "抽卡": "gacha_sim",
    "抽": "gacha_sim",
    "gacha-sim": "gacha_sim",
    "gacha-simulate": "gacha_sim",
    "simulate-gacha": "gacha_sim",
    "roll": "gacha_sim",
    "rolls": "gacha_sim",
    "查岗": "top_rate",
    "查崗": "top_rate",
    "top-rate": "top_rate",
    "toprate": "top_rate",
    "rate-detail": "top_rate",
    "check-rate": "top_rate",
    "查睡眠": "sleep_stat",
    "sleep-stat": "sleep_stat",
    "topsleep": "sleep_stat",
    "top-sleep": "sleep_stat",
    "绑定玩家": "bind",
    "綁定玩家": "bind",
    "bind": "bind",
    "bind-player": "bind",
    "解除绑定": "unbind",
    "解除綁定": "unbind",
    "unbind": "unbind",
    "unbind-player": "unbind",
    "开启车牌转发": "forward_on",
    "開啟車牌轉發": "forward_on",
    "forward-on": "forward_on",
    "enable-forward": "forward_on",
    "关闭车牌转发": "forward_off",
    "關閉車牌轉發": "forward_off",
    "forward-off": "forward_off",
    "disable-forward": "forward_off",
}

COMPACT_ALIASES = {
    "抽",
    "抽卡",
    "抽卡模拟",
    "抽卡模擬",
    "查岗",
    "查崗",
    "查睡眠",
}


def configure_tsugu(config: RuntimeConfig) -> None:
    global _CONFIG
    _CONFIG = config
    tsugu_api_async.settings.backend_url = config.backend_url
    tsugu_api_async.settings.userdata_backend_url = config.data_backend_url
    tsugu_api_async.settings.timeout = config.timeout
    tsugu_api_async.settings.use_easy_bg = config.use_easy_bg
    tsugu_api_async.settings.compress = config.compress


def _config() -> RuntimeConfig:
    if _CONFIG is None:
        raise RuntimeError("Tsugu runtime was not configured")
    return _CONFIG


def _parts_from_tsugu_response(items: Sequence[dict[str, Any]]) -> list[ReplyPart]:
    parts: list[ReplyPart] = []
    for index, item in enumerate(items):
        value = str(item.get("string") or "")
        if item.get("type") == "string":
            if value:
                parts.append(ReplyPart(text=value))
        elif item.get("type") == "base64":
            try:
                parts.append(
                    ReplyPart(
                        file_bytes=b64decode(value),
                        filename=f"tsugu_result_{index + 1}.jpg",
                    )
                )
            except Exception as exc:
                parts.append(ReplyPart(text=f"Failed to decode image response: {exc}"))
    return parts or [ReplyPart(text="No response from Tsugu.")]


def _text_response(text: str) -> list[ReplyPart]:
    return [ReplyPart(text=text)]


async def _post_backend(endpoint: str, payload: dict[str, Any]) -> list[ReplyPart]:
    async with httpx.AsyncClient(timeout=_config().timeout) as client:
        response = await client.post(f"{_config().backend_url}/{endpoint}", json=payload)
        response.raise_for_status()
        data = response.json()
    if not isinstance(data, list):
        return _text_response(f"Unexpected backend response from {endpoint}: {data!r}")
    return _parts_from_tsugu_response(data)


async def _api_call(call: Any, *args: Any, **kwargs: Any) -> list[ReplyPart]:
    try:
        response = await call(*args, **kwargs)
    except FailedException as exc:
        return _text_response(str(exc.data))
    except Exception as exc:
        return _text_response(f"Error: {exc}")
    return _parts_from_tsugu_response(response)


def _server_id(token: str | None) -> int | None:
    if not token:
        return None
    return SERVER_ALIASES.get(token.strip().lower())


async def _get_user(platform: str, user_id: str) -> dict[str, Any] | None:
    try:
        response = await tsugu_api_async.get_user_data(platform, user_id)
    except Exception:
        return None
    data = response.get("data") if isinstance(response, dict) else None
    return data if isinstance(data, dict) else None


async def _user_servers(platform: str, user_id: str) -> tuple[int, list[int]]:
    user = await _get_user(platform, user_id)
    if not user:
        return DEFAULT_SERVER, list(DEFAULT_DISPLAYED_SERVERS)

    main_server = user.get("mainServer", DEFAULT_SERVER)
    if not isinstance(main_server, int) or isinstance(main_server, bool) or main_server not in SERVER_NAMES:
        main_server = DEFAULT_SERVER

    displayed = user.get("displayedServerList")
    if not isinstance(displayed, list):
        return main_server, [main_server]

    displayed_servers: list[int] = []
    for server in displayed:
        if isinstance(server, int) and not isinstance(server, bool) and server in SERVER_NAMES and server not in displayed_servers:
            displayed_servers.append(server)
    return main_server, displayed_servers or [main_server]


def _strip_prefix(text: str) -> str:
    stripped = text.strip()
    while stripped.startswith(("!", "/")):
        stripped = stripped[1:].lstrip()
    if stripped.lower().startswith("tsugu "):
        stripped = stripped[6:].lstrip()
    if stripped.lower().startswith("command:"):
        stripped = stripped[8:].lstrip()
    return stripped


def parse_command(text: str) -> tuple[str, str] | None:
    stripped = _strip_prefix(text)
    if not stripped:
        return None

    lowered = stripped.lower()
    for alias in sorted(COMMAND_ALIASES, key=len, reverse=True):
        alias_key = alias.lower()
        if lowered == alias_key:
            return COMMAND_ALIASES[alias], ""
        if lowered.startswith(alias_key + " "):
            return COMMAND_ALIASES[alias], stripped[len(alias) :].strip()
        if alias in COMPACT_ALIASES and stripped.startswith(alias):
            return COMMAND_ALIASES[alias], stripped[len(alias) :].strip()

    name, _, rest = stripped.partition(" ")
    command = COMMAND_ALIASES.get(name) or COMMAND_ALIASES.get(name.lower())
    if command:
        return command, rest.strip()
    return None


def is_command_message(text: str) -> bool:
    stripped = text.lstrip()
    return stripped.startswith(("!", "/")) and parse_command(stripped) is not None


def _tokens(args: str) -> list[str]:
    return args.split()


def _pop_server(tokens: list[str]) -> tuple[int | None, list[str]]:
    output = list(tokens)
    for index in range(len(output) - 1, -1, -1):
        server = _server_id(output[index])
        if server is not None:
            del output[index]
            return server, output
    return None, output


def _int_or_none(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _is_int_string(value: str | None) -> bool:
    return _int_or_none(value) is not None


def _parse_cutoff_args(args: str, *, needs_tier: bool) -> tuple[int | None, int | None, int | None]:
    tokens = _tokens(args)
    server, tokens = _pop_server(tokens)
    tier: int | None = None
    event_id: int | None = None

    if needs_tier:
        if not tokens:
            raise ValueError("tier is required")
        tier = _int_or_none(tokens.pop(0))
        if tier is None:
            raise ValueError("tier must be an integer")

    if tokens:
        event_id = _int_or_none(tokens.pop(0))
        if event_id is None:
            raise ValueError("event id must be an integer")
    if tokens:
        raise ValueError(f"unexpected argument: {tokens[0]}")
    return tier, event_id, server


async def _server_or_user_default(platform: str, user_id: str, server: int | None) -> int:
    if server is not None:
        return server
    main_server, _ = await _user_servers(platform, user_id)
    return main_server


def _difficulty_id(token: str | None) -> int:
    if not token:
        return 3
    value = DIFFICULTY_ALIASES.get(token.lower())
    if value is None:
        raise ValueError("difficulty must be easy, normal, hard, expert, or special")
    return value


def _parse_gacha_payload(args: str, main_server: int, displayed_servers: list[int]) -> dict[str, Any]:
    tokens = _tokens(args)
    payload: dict[str, Any] = {
        "mainServer": main_server,
        "displayedServerList": displayed_servers,
        "useEasyBG": _config().use_easy_bg,
        "compress": _config().compress,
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
                offset = _int_or_none(tokens[index + 1])
                if offset is None or offset > 0:
                    raise ValueError("gacha type offset must be 0 or negative")
                payload["gachaOffset"] = offset
                index += 1
        else:
            raise ValueError("argument must be a gacha id or a gacha type")
        index += 1
    if index < len(tokens):
        raise ValueError(f"unexpected argument: {tokens[index]}")
    return payload


def _parse_gacha_sim_payload(args: str, main_server: int) -> dict[str, Any]:
    tokens = _tokens(args)
    payload: dict[str, Any] = {"mainServer": main_server, "compress": _config().compress}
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
                offset = _int_or_none(tokens[index + 1])
                if offset is None or offset > 0:
                    raise ValueError("gacha type offset must be 0 or negative")
                payload["gachaOffset"] = offset
                index += 1
        else:
            raise ValueError("second argument must be a gacha id or a gacha type")
        index += 1
    if index < len(tokens):
        raise ValueError(f"unexpected argument: {tokens[index]}")
    return payload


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


def _parse_rate_args(args: str) -> dict[str, Any]:
    tokens = _tokens(args)
    payload: dict[str, Any] = {"mainServer": DEFAULT_SERVER, "compress": _config().compress}
    index = 0
    while index < len(tokens):
        token = tokens[index]
        lowered = token.lower()
        if lowered in {"tier", "rank"}:
            if index + 1 >= len(tokens) or not tokens[index + 1].isdigit():
                raise ValueError("tier/rank requires an integer")
            payload["tier"] = int(tokens[index + 1])
            index += 2
            continue
        if lowered in {"player", "uid"}:
            if index + 1 >= len(tokens) or not tokens[index + 1].isdigit():
                raise ValueError("player/uid requires a player id")
            payload["playerId"] = int(tokens[index + 1])
            index += 2
            continue
        if lowered in {"-d", "--day", "-c", "--count", "-e", "--event", "event"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            parsed_value = _int_or_none(value)
            key = {"-d": "day", "--day": "day", "-c": "count", "--count": "count"}.get(lowered, "eventId")
            if parsed_value is None or (key != "eventId" and parsed_value < 0):
                raise ValueError(f"{token} requires an integer")
            payload[key] = parsed_value
            index = consumed + 1
            continue
        if lowered in {"-s", "--server", "server"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            server = _server_id(value)
            if server is None:
                raise ValueError("server must be jp/en/tw/cn/kr")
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
        raise ValueError(f"unexpected argument: {token}")

    if "playerId" not in payload and "tier" not in payload:
        raise ValueError("player id or t1-t10 is required")
    return payload


def _parse_sleep_args(args: str) -> dict[str, Any]:
    tokens = _tokens(args)
    payload: dict[str, Any] = {"mainServer": DEFAULT_SERVER, "compress": _config().compress}
    index = 0
    while index < len(tokens):
        token = tokens[index]
        lowered = token.lower()
        if lowered in {"tier", "rank"}:
            if index + 1 >= len(tokens) or not tokens[index + 1].isdigit():
                raise ValueError("tier/rank requires an integer")
            payload["tier"] = int(tokens[index + 1])
            index += 2
            continue
        if lowered in {"player", "uid"}:
            if index + 1 >= len(tokens) or not tokens[index + 1].isdigit():
                raise ValueError("player/uid requires a player id")
            payload["playerId"] = int(tokens[index + 1])
            index += 2
            continue
        if lowered in {"-t", "--time", "time", "-e", "--event", "event"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            parsed_value = _int_or_none(value)
            is_time = lowered in {"-t", "--time", "time"}
            if parsed_value is None or (is_time and parsed_value < 0):
                raise ValueError(f"{token} requires an integer")
            payload["time" if is_time else "eventId"] = parsed_value
            index = consumed + 1
            continue
        if lowered in {"-s", "--server", "server"}:
            value, consumed = _pop_flag_value(tokens, index, token)
            server = _server_id(value)
            if server is None:
                raise ValueError("server must be jp/en/tw/cn/kr")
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
        raise ValueError(f"unexpected argument: {token}")

    if "playerId" not in payload and "tier" not in payload:
        raise ValueError("player id or t1-t10 is required")
    if "time" in payload and payload["time"] < 5:
        raise ValueError("time must be at least 5")
    return payload


async def _change_user(platform: str, user_id: str, update: dict[str, Any]) -> str:
    try:
        response = await tsugu_api_async.change_user_data(platform, user_id, update)
    except Exception as exc:
        return f"Error: {exc}"
    if isinstance(response, dict) and response.get("status") == "failed":
        return str(response.get("data") or "failed")
    return "Updated."


async def _profiles(platform: str, user_id: str) -> list[ReplyPart]:
    user = await _get_user(platform, user_id)
    if not user:
        return _text_response("No user data is available.")
    players = user.get("userPlayerList")
    lines: list[str] = []
    if isinstance(players, list) and players:
        lines.append("Bound players:")
        for index, player in enumerate(players, 1):
            server = player.get("server")
            server_name = SERVER_FULL_NAMES.get(server, str(server))
            lines.append(f"{index}. {server_name}: {player.get('playerId')}")
        lines.append(f"Current player index: {int(user.get('userPlayerIndex', 0)) + 1}")
    else:
        lines.append("No bound players.")
    main = user.get("mainServer", DEFAULT_SERVER)
    displayed = user.get("displayedServerList", [main])
    lines.append(f"Main server: {SERVER_FULL_NAMES.get(main, main)}")
    lines.append("Displayed servers: " + ", ".join(SERVER_FULL_NAMES.get(item, str(item)) for item in displayed))
    return _text_response("\n".join(lines))


async def execute_command(raw_text: str, user_id: str, platform: str = PLATFORM) -> list[ReplyPart]:
    parsed = parse_command(raw_text)
    if parsed is None:
        return []
    command, args = parsed

    try:
        main_server, displayed_servers = await _user_servers(platform, user_id)

        if command == "help":
            return _text_response(HELP_TEXT)
        if command == "card":
            return await _api_call(tsugu_api_async.search_card, displayed_servers, args)
        if command == "card_art":
            card_id = _int_or_none(args.strip())
            if card_id is None:
                return _text_response("card id is required")
            return await _api_call(tsugu_api_async.get_card_illustration, card_id)
        if command == "character":
            return await _api_call(tsugu_api_async.search_character, displayed_servers, text=args)
        if command == "event":
            return await _api_call(tsugu_api_async.search_event, displayed_servers, text=args)
        if command == "song":
            return await _api_call(tsugu_api_async.search_song, displayed_servers, text=args)
        if command == "chart":
            tokens = _tokens(args)
            if not tokens or not tokens[0].isdigit():
                return _text_response("song id is required")
            difficulty = _difficulty_id(tokens[1] if len(tokens) > 1 else None)
            return await _api_call(tsugu_api_async.song_chart, displayed_servers, int(tokens[0]), difficulty)
        if command == "random":
            return await _api_call(tsugu_api_async.song_random, main_server, text=args)
        if command == "meta":
            server = _server_id(args.strip()) if args.strip() else main_server
            if server is None:
                return _text_response("server must be jp/en/tw/cn/kr")
            return await _api_call(tsugu_api_async.song_meta, displayed_servers, server)
        if command == "stage":
            tokens = [token for token in _tokens(args) if token not in {"-m", "--meta"}]
            meta = any(token in {"-m", "--meta"} for token in _tokens(args))
            event_id = _int_or_none(tokens[0]) if tokens else None
            return await _api_call(tsugu_api_async.event_stage, main_server, event_id, meta)
        if command == "gacha":
            payload = _parse_gacha_payload(args, main_server, displayed_servers)
            return await _post_backend("searchGacha", payload)
        if command == "room":
            try:
                rooms = await tsugu_api_async.station_query_all_room()
                data = rooms.get("data") if isinstance(rooms, dict) else []
                if args:
                    data = [room for room in data if args in str(room)]
                return _parts_from_tsugu_response(await tsugu_api_async.room_list(data))
            except FailedException as exc:
                return _text_response(str(exc.data))
            except Exception as exc:
                return _text_response(f"Error: {exc}")
        if command == "player":
            tokens = _tokens(args)
            server, tokens = _pop_server(tokens)
            if not tokens or not tokens[0].isdigit():
                return _text_response("player id is required")
            server = await _server_or_user_default(platform, user_id, server)
            return await _api_call(tsugu_api_async.search_player, int(tokens[0]), server)
        if command == "status":
            user = await _get_user(platform, user_id)
            players = user.get("userPlayerList") if isinstance(user, dict) else None
            if not isinstance(players, list) or not players:
                return _text_response("No bound players.")
            index = int(user.get("userPlayerIndex", 0))
            if index < 0 or index >= len(players):
                index = 0
            player = players[index]
            return await _api_call(tsugu_api_async.search_player, int(player["playerId"]), int(player["server"]))
        if command == "profiles":
            return await _profiles(platform, user_id)
        if command == "server":
            server = _server_id(args.strip())
            if server is None:
                return _text_response("server must be jp/en/tw/cn/kr")
            result = await _change_user(platform, user_id, {"mainServer": server})
            return _text_response(f"{result} Main server: {SERVER_FULL_NAMES[server]}")
        if command == "display_servers":
            servers = [_server_id(token) for token in _tokens(args)]
            if not servers or any(server is None for server in servers):
                return _text_response("usage: !display-servers jp tw")
            result = await _change_user(platform, user_id, {"displayedServerList": servers})
            names = ", ".join(SERVER_FULL_NAMES[int(server)] for server in servers if server is not None)
            return _text_response(f"{result} Displayed servers: {names}")
        if command == "player_index":
            index = _int_or_none(args.strip())
            if index is None or index < 1:
                return _text_response("usage: !player-index 1")
            result = await _change_user(platform, user_id, {"userPlayerIndex": index - 1})
            return _text_response(f"{result} Player index: {index}")
        if command == "cutoff":
            tier, event_id, server = _parse_cutoff_args(args, needs_tier=True)
            server = await _server_or_user_default(platform, user_id, server)
            return await _api_call(tsugu_api_async.cutoff_detail, server, int(tier), event_id)
        if command == "cutoff_all":
            _, event_id, server = _parse_cutoff_args(args, needs_tier=False)
            server = await _server_or_user_default(platform, user_id, server)
            return await _api_call(tsugu_api_async.cutoff_all, server, event_id)
        if command == "cutoff_history":
            tier, event_id, server = _parse_cutoff_args(args, needs_tier=True)
            server = await _server_or_user_default(platform, user_id, server)
            return await _api_call(tsugu_api_async.cutoff_list_of_recent_event, server, int(tier), event_id)
        if command == "gacha_sim":
            payload = _parse_gacha_sim_payload(args, main_server)
            return await _post_backend("gachaSimulate", payload)
        if command == "top_rate":
            return await _post_backend("topRateDetail", _parse_rate_args(args))
        if command == "sleep_stat":
            return await _post_backend("topSleepStat", _parse_sleep_args(args))
        if command == "forward_on":
            result = await _change_user(platform, user_id, {"shareRoomNumber": True})
            return _text_response(f"{result} Room forwarding enabled.")
        if command == "forward_off":
            result = await _change_user(platform, user_id, {"shareRoomNumber": False})
            return _text_response(f"{result} Room forwarding disabled.")
        if command in {"bind", "unbind"}:
            return _text_response("Player bind/unbind is not implemented in the standalone Discord runtime yet.")
    except ValueError as exc:
        return _text_response(f"Argument error: {exc}")
    except Exception as exc:
        return _text_response(f"Error: {exc}")

    return _text_response(f"Unsupported command: {command}")
