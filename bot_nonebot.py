from pathlib import Path

import nonebot
from nonebot.adapters.discord import Adapter as DiscordAdapter

from tsugu_discord_adapter_patch import apply_discord_payload_patch
from tsugu_local_data_backend import start_local_data_backend


nonebot.init(_env_file=Path(__file__).with_name(".env"))
apply_discord_payload_patch()
start_local_data_backend()

driver = nonebot.get_driver()
driver.register_adapter(DiscordAdapter)

nonebot.load_plugin("tsugu_discord_channel_filter")
nonebot.load_plugin("tsugu_discord_thread_keeper")
nonebot.load_plugin("tsugu_text_normalizer")
nonebot.load_plugin("tsugu_discord_help")
nonebot.load_plugin("tsugu_discord_pending")
nonebot.load_plugin("nonebot_plugin_tsugu_bangdream_bot")
nonebot.load_plugin("tsugu_xci9_commands")
nonebot.load_plugin("tsugu_discord_slash")


if __name__ == "__main__":
    nonebot.run()
