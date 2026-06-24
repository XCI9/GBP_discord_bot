from __future__ import annotations

from nonebot import get_driver
from nonebot.adapters import Event
from nonebot.adapters.discord.event import MessageEvent
from nonebot.adapters.discord.message import Message
from nonebot.log import logger
from nonebot.message import event_preprocessor

try:
    from opencc import OpenCC
except ImportError:
    OpenCC = None


_OPENCC = OpenCC("t2s") if OpenCC else None

COMMAND_ALIASES = {
    "help": "help",
    "commands": "help",
    "card": "查卡",
    "cards": "查卡",
    "search-card": "查卡",
    "card-search": "查卡",
    "card-art": "查卡面",
    "card-illustration": "查卡面",
    "illustration": "查卡面",
    "character": "查角色",
    "char": "查角色",
    "search-character": "查角色",
    "event": "查活动",
    "search-event": "查活动",
    "event-search": "查活动",
    "song": "查曲",
    "search-song": "查曲",
    "song-search": "查曲",
    "chart": "查谱面",
    "song-chart": "查谱面",
    "random": "随机曲",
    "random-song": "随机曲",
    "meta": "查询分数表",
    "song-meta": "查询分数表",
    "score-meta": "查询分数表",
    "score-table": "查询分数表",
    "stage": "查试炼",
    "event-stage": "查试炼",
    "trial": "查试炼",
    "gacha": "查卡池",
    "search-gacha": "查卡池",
    "gacha-search": "查卡池",
    "room": "ycm",
    "rooms": "ycm",
    "car": "ycm",
    "player": "查玩家",
    "search-player": "查玩家",
    "player-search": "查玩家",
    "status": "玩家状态",
    "profile": "玩家状态",
    "player-status": "玩家状态",
    "profiles": "玩家状态列表",
    "player-list": "玩家状态列表",
    "player-status-list": "玩家状态列表",
    "server": "主服务器",
    "main-server": "主服务器",
    "set-server": "主服务器",
    "display-servers": "设置显示服务器",
    "set-display-servers": "设置显示服务器",
    "default-servers": "设置显示服务器",
    "player-index": "玩家默认ID",
    "default-player": "玩家默认ID",
    "default-player-id": "玩家默认ID",
    "cutoff": "ycx",
    "rank": "ycx",
    "tier": "ycx",
    "cutoff-all": "ycxall",
    "ycx-all": "ycxall",
    "predict-line": "ycxall",
    "rank-all": "ycxall",
    "rankall": "ycxall",
    "tierall": "ycxall",
    "cutoff-history": "lsycx",
    "rank-history": "lsycx",
    "tier-history": "lsycx",
    "gacha-sim": "抽卡模拟",
    "gacha-simulate": "抽卡模拟",
    "simulate-gacha": "抽卡模拟",
    "roll": "抽卡模拟",
    "rolls": "抽卡模拟",
    "抽": "抽卡模拟",
    "抽卡": "抽卡模拟",
    "bind": "绑定玩家",
    "bind-player": "绑定玩家",
    "unbind": "解除绑定",
    "unbind-player": "解除绑定",
    "forward-on": "开启车牌转发",
    "enable-forward": "开启车牌转发",
    "room-forward-on": "开启车牌转发",
    "forward-off": "关闭车牌转发",
    "disable-forward": "关闭车牌转发",
    "room-forward-off": "关闭车牌转发",
}

ENGLISH_COMMAND_ALIASES = COMMAND_ALIASES

_PHRASE_MAP = {
    "查活動": "查活动",
    "查詢活動": "查询活动",
    "查詢玩家": "查询玩家",
    "查詢分數表": "查询分数表",
    "查分數表": "查分数表",
    "查分數榜": "查分数榜",
    "查譜面": "查谱面",
    "隨機曲": "随机曲",
    "抽卡模擬": "抽卡模拟",
    "玩家狀態列表": "玩家状态列表",
    "玩家狀態": "玩家状态",
    "玩家資訊列表": "玩家信息列表",
    "主伺服器": "主服务器",
    "伺服器模式": "服务器模式",
    "切換伺服器": "切换服务器",
    "設定顯示伺服器": "设置显示服务器",
    "設定預設伺服器": "设置默认服务器",
    "預測線": "ycx",
    "預設伺服器": "默认服务器",
    "玩家預設ID": "玩家默认ID",
    "預設玩家ID": "默认玩家ID",
    "預設玩家": "默认玩家",
    "綁定玩家": "绑定玩家",
    "解綁玩家": "解绑玩家",
    "開啟車牌轉發": "开启车牌转发",
    "關閉車牌轉發": "关闭车牌转发",
    "有車嗎": "有车吗",
    "車來": "车来",
}

_CHAR_MAP = str.maketrans(
    {
        "啟": "启",
        "閉": "闭",
        "綁": "绑",
        "預": "预",
        "設": "设",
        "顯": "显",
        "態": "态",
        "動": "动",
        "詢": "询",
        "隨": "随",
        "機": "机",
        "譜": "谱",
        "數": "数",
        "錶": "表",
        "試": "试",
        "煉": "炼",
        "擬": "拟",
        "資": "资",
        "訊": "讯",
        "務": "务",
        "器": "器",
        "轉": "转",
        "發": "发",
        "車": "车",
        "來": "来",
        "嗎": "吗",
        "開": "开",
        "關": "关",
        "簡": "简",
        "體": "体",
        "國": "国",
        "臺": "台",
        "灣": "湾",
        "檔": "档",
        "線": "线",
        "綠": "绿",
        "藍": "蓝",
        "黃": "黄",
        "紅": "红",
        "樂": "乐",
        "隊": "队",
        "節": "节",
        "奏": "奏",
    }
)


def _enabled() -> bool:
    return bool(getattr(get_driver().config, "tsugu_auto_t2s", True))


def _aliases_enabled() -> bool:
    return bool(getattr(get_driver().config, "tsugu_english_aliases", True))


def to_simplified(text: str) -> str:
    if not text or not _enabled():
        return text
    if _OPENCC is not None:
        return _OPENCC.convert(text)

    converted = text
    for trad, simp in _PHRASE_MAP.items():
        converted = converted.replace(trad, simp)
    return converted.translate(_CHAR_MAP)


def apply_command_alias(text: str, *, allow_bare_alias: bool = False) -> str:
    if not text or not _aliases_enabled():
        return text

    leading = text[: len(text) - len(text.lstrip())]
    rest = text[len(leading) :]
    prefix = ""

    if rest.startswith(("/", "!")):
        prefix = rest[0]
        rest = rest[1:].lstrip()
    elif not allow_bare_alias:
        return text

    if not rest:
        return text

    command, _, args = rest.partition(" ")
    target = COMMAND_ALIASES.get(command) or COMMAND_ALIASES.get(command.lower())
    if target is None:
        return text

    separator = " " if args else ""
    return f"{leading}{prefix}{target}{separator}{args}"


def apply_english_alias(text: str, *, allow_bare_alias: bool = False) -> str:
    return apply_command_alias(text, allow_bare_alias=allow_bare_alias)


def normalize_command_text(text: str, *, allow_bare_alias: bool = False) -> str:
    return apply_command_alias(to_simplified(text), allow_bare_alias=allow_bare_alias)


def _convert_message(message: Message) -> tuple[Message, bool]:
    converted = message.clone()
    changed = False

    for segment in converted:
        if segment.type != "text":
            continue
        original = segment.data.get("text", "")
        simplified = normalize_command_text(original)
        if simplified != original:
            segment.data["text"] = simplified
            changed = True

    return converted, changed


@event_preprocessor
async def normalize_traditional_chinese(event: Event) -> None:
    if not isinstance(event, MessageEvent) or (not _enabled() and not _aliases_enabled()):
        return

    try:
        message, changed = _convert_message(event.get_message())
    except Exception as exc:
        logger.debug(f"Failed to normalize Discord message text: {exc!r}")
        return

    if changed:
        event._message = message
