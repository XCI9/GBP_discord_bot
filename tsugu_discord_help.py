from __future__ import annotations

from nonebot import on_command
from nonebot.adapters import Message
from nonebot.matcher import Matcher
from nonebot.params import CommandArg

from tsugu_text_normalizer import normalize_command_text


HELP_COMMAND_NAMES = {"help", "commands", "帮助", "指令", "菜单"}

HELP_TEXT = """Tsugu 可用命令

文字 help:
!help
!help 查卡
!help 抽

Slash wrapper:
/tsugu command:<原 Tsugu 指令>
/tsugu command:help
/tsugu command:help 抽

查詢/產圖:
查卡, 查卡面, 查角色, 查活动, 查曲, 查谱面, 随机曲
查询分数表, 查试炼, 查卡池, ycm
查玩家, 玩家状态, 玩家状态列表

設定/資料:
主服务器, 设置显示服务器, 玩家默认ID
绑定玩家, 解除绑定, 开启车牌转发, 关闭车牌转发

排名/活動:
ycx, ycxall, lsycx
查岗, 查睡眠

抽卡:
抽卡模拟

常用 alias:
card, card-art, character, event, song, chart, random-song
meta, stage, gacha, room, player, status, player-list
server, display-servers, player-index
cutoff, cutoff-all, cutoff-history, gacha-sim, roll
top-rate, sleep-stat
抽, 抽卡

Examples:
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
!查岗 t1 cn
!查睡眠 12345678 cn
!抽 10
/tsugu command:抽 10
"""

COMMAND_HELP: dict[str, str] = {
    "查卡": """查卡
用法: `!查卡 <關鍵字或 card_id>`
Alias: `!card`, `!cards`, `!search-card`
例: `!card 1399`""",
    "查卡面": """查卡面
用法: `!查卡面 <card_id>`
Alias: `!card-art`, `!card-illustration`, `!illustration`
例: `!card-art 1399`""",
    "查角色": """查角色
用法: `!查角色 <角色名或關鍵字>`
Alias: `!character`, `!char`
例: `!char kasumi`""",
    "查活动": """查活动
用法: `!查活动 <活動名或 event_id> [offset]`
Alias: `!event`, `!search-event`
offset: `-1` 上一个，`-2` 上上个；也可单独使用 `!event -1`
例: `!event 177`, `!event 177 -1`, `!event -1`""",
    "查曲": """查曲
用法: `!查曲 <曲名或 song_id>`
Alias: `!song`, `!search-song`
例: `!song fire bird`""",
    "查谱面": """查谱面
用法: `!查谱面 <song_id> [difficulty]`
Alias: `!chart`, `!song-chart`
例: `!chart 1 expert`""",
    "随机曲": """随机曲
用法: `!随机曲 [條件]`
Alias: `!random`, `!random-song`
例: `!random-song`""",
    "查询分数表": """查询分数表
用法: `!查询分数表 [server]`
Alias: `!meta`, `!song-meta`, `!score-meta`, `!score-table`
例: `!meta jp`""",
    "查试炼": """查试炼
用法: `!查试炼 [event_id] [-m]`
Alias: `!stage`, `!event-stage`, `!trial`
例: `!stage 177`""",
    "查卡池": """查卡池
用法: `!查卡池 [gacha_id|卡池類型] [offset]`
Alias: `!gacha`, `!search-gacha`
不加參數時依目前開放卡池照抽卡模擬預設順序選擇。
卡池類型: `kirafes`, `dreamfes`, `limited`, `permanent`, `free`, `birthday`, `special`, `miracle`
offset: `-1` 上一個，`-2` 上上個
例: `!gacha`, `!gacha 1000`, `!gacha -1`, `!gacha limited`, `!gacha limited -1`""",
    "ycm": """ycm
用法: `!ycm [關鍵字]`
Alias: `!room`, `!rooms`, `!car`, `!有车吗`, `!车来`
例: `!room 大分`""",
    "查玩家": """查玩家
用法: `!查玩家 <player_id> [server]`
Alias: `!player`, `!search-player`
例: `!player 10000000 jp`""",
    "玩家状态": """玩家状态
用法: `!玩家状态 [index] [server]`
Alias: `!status`, `!profile`, `!player-status`
例: `!status jp`""",
    "玩家状态列表": """玩家状态列表
用法: `!玩家状态列表`
Alias: `!profiles`, `!player-list`, `!player-status-list`""",
    "主服务器": """主服务器
用法: `!主服务器 <server_name>`
Alias: `!server`, `!main-server`, `!set-server`
例: `!server jp`""",
    "设置显示服务器": """设置显示服务器
用法: `!设置显示服务器 <server_name...>`
Alias: `!display-servers`, `!set-display-servers`, `!default-servers`
例: `!display-servers jp tw`""",
    "玩家默认ID": """玩家默认ID
用法: `!玩家默认ID <index>`
Alias: `!player-index`, `!default-player`, `!default-player-id`
例: `!player-index 1`""",
    "ycx": """ycx
用法: `!ycx <tier> [event_id] [server]`
Alias: `!cutoff`, `!rank`, `!tier`
例: `!cutoff 1000`, `!rank 1000 -1`""",
    "ycxall": """ycxall
用法: `!ycxall [event_id] [server]`
Alias: `!cutoff-all`, `!ycx-all`, `!predict-line`, `!rank-all`
例: `!cutoff-all jp`, `!cutoff-all -1 cn`""",
    "lsycx": """lsycx
用法: `!lsycx <tier> [event_id] [server]`
Alias: `!cutoff-history`, `!rank-history`, `!tier-history`
例: `!cutoff-history 1000`, `!cutoff-history 1000 -1`""",
    "查岗": """查岗
用法: `!查岗 <player_id|t1~t10> [limit] [event_id] [server]`
Alias: `!查崗`, `!top-rate`, `!toprate`, `!rate-detail`, `!check-rate`
例: `!查岗 12345678 cn` 或 `!查岗 t1 cn -d 1 -c 5`""",
    "查睡眠": """查睡眠
用法: `!查睡眠 <player_id|t1~t10> [event_id] [server]`
Alias: `!sleep-stat`, `!topsleep`, `!top-sleep`
例: `!查睡眠 12345678 cn` 或 `!查睡眠 t1 cn -t 10`""",
    "抽卡模拟": """抽卡模拟
用法: `!抽卡模拟 [次數] [卡池ID|卡池類型] [位移]`
Alias: `!抽`, `!抽卡`, `!gacha-sim`, `!gacha-simulate`, `!simulate-gacha`, `!roll`
卡池類型: `kirafes`, `dreamfes`, `limited`, `permanent`, `free`, `birthday`, `special`, `miracle`
卡池 ID 可用負數表示相對目前卡池；卡池類型後也可接 `-1`、`-2`
例: `!抽 10`, `!抽 10 1869`, `!抽 10 -1`, `!抽 10 limited`, `!抽 10 limited -1`""",
    "绑定玩家": """绑定玩家
用法: `!绑定玩家 <player_id> [server]`
Alias: `!bind`, `!bind-player`""",
    "解除绑定": """解除绑定
用法: `!解除绑定`
Alias: `!unbind`, `!unbind-player`""",
    "开启车牌转发": """开启车牌转发
用法: `!开启车牌转发`
Alias: `!forward-on`, `!enable-forward`, `!room-forward-on`""",
    "关闭车牌转发": """关闭车牌转发
用法: `!关闭车牌转发`
Alias: `!forward-off`, `!disable-forward`, `!room-forward-off`""",
}

COMMAND_HELP_ALIASES: dict[str, str] = {
    "查卡": "查卡",
    "查卡牌": "查卡",
    "查卡面": "查卡面",
    "查卡插画": "查卡面",
    "查插画": "查卡面",
    "查角色": "查角色",
    "查活动": "查活动",
    "查曲": "查曲",
    "查谱面": "查谱面",
    "随机曲": "随机曲",
    "随机": "随机曲",
    "查询分数表": "查询分数表",
    "查分数表": "查询分数表",
    "查询分数榜": "查询分数表",
    "查分数榜": "查询分数表",
    "查试炼": "查试炼",
    "查stage": "查试炼",
    "查舞台": "查试炼",
    "查festival": "查试炼",
    "查5v5": "查试炼",
    "查卡池": "查卡池",
    "ycm": "ycm",
    "有车吗": "ycm",
    "车来": "ycm",
    "查玩家": "查玩家",
    "查询玩家": "查玩家",
    "玩家状态": "玩家状态",
    "玩家状态列表": "玩家状态列表",
    "玩家列表": "玩家状态列表",
    "玩家信息列表": "玩家状态列表",
    "主服务器": "主服务器",
    "服务器模式": "主服务器",
    "切换服务器": "主服务器",
    "设置显示服务器": "设置显示服务器",
    "默认服务器": "设置显示服务器",
    "设置默认服务器": "设置显示服务器",
    "玩家默认ID": "玩家默认ID",
    "默认玩家ID": "玩家默认ID",
    "默认玩家": "玩家默认ID",
    "玩家ID": "玩家默认ID",
    "ycx": "ycx",
    "ycxall": "ycxall",
    "myycx": "ycxall",
    "lsycx": "lsycx",
    "查岗": "查岗",
    "查崗": "查岗",
    "top-rate": "查岗",
    "toprate": "查岗",
    "rate-detail": "查岗",
    "check-rate": "查岗",
    "查睡眠": "查睡眠",
    "sleep-stat": "查睡眠",
    "topsleep": "查睡眠",
    "top-sleep": "查睡眠",
    "抽卡模拟": "抽卡模拟",
    "绑定玩家": "绑定玩家",
    "解除绑定": "解除绑定",
    "解绑玩家": "解除绑定",
    "开启车牌转发": "开启车牌转发",
    "关闭车牌转发": "关闭车牌转发",
}


def _strip_command_prefix(text: str) -> str:
    text = text.strip()
    while text.startswith(("/", "!")):
        text = text[1:].strip()
    return text


def _command_name_from_query(query: str) -> str:
    normalized = normalize_command_text(query, allow_bare_alias=True)
    normalized = _strip_command_prefix(normalized)
    if not normalized:
        return ""
    return normalized.split(maxsplit=1)[0]


def get_help_text(query: str = "") -> str:
    name = _command_name_from_query(query)
    if not name or name in HELP_COMMAND_NAMES:
        return HELP_TEXT

    canonical = COMMAND_HELP_ALIASES.get(name) or COMMAND_HELP_ALIASES.get(name.lower())
    if canonical is None:
        return f"找不到 `{name}` 的說明。\n輸入 `!help` 查看所有可用命令。"

    return COMMAND_HELP[canonical]


discord_help = on_command(
    "help",
    aliases={"commands", "帮助", "指令", "菜单"},
    priority=0,
    block=True,
)


@discord_help.handle()
async def _(matcher: Matcher, arg: Message = CommandArg()) -> None:
    await matcher.finish(get_help_text(arg.extract_plain_text()))
