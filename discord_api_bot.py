from __future__ import annotations

import asyncio
import logging
from io import BytesIO
from typing import Iterable

import discord
from discord import app_commands

from discord_env import RuntimeConfig, load_config
from tsugu_local_data_backend import start_local_data_backend
from tsugu_standalone_commands import ReplyPart, configure_tsugu, execute_command, is_command_message


PENDING_TEXT = "Working..."
TEXT_LIMIT = 1900


def _build_intents(config: RuntimeConfig) -> discord.Intents:
    intents = discord.Intents.default()
    intents.guilds = True
    intents.messages = True
    intents.guild_messages = True
    intents.dm_messages = True
    intents.message_content = True

    for name, enabled in config.discord_intents.items():
        if hasattr(intents, name):
            setattr(intents, name, enabled)
    intents.guilds = True
    intents.messages = True
    intents.guild_messages = True
    intents.message_content = True
    return intents


def _channel_ids(channel: object) -> set[int]:
    ids: set[int] = set()
    channel_id = getattr(channel, "id", None)
    if isinstance(channel_id, int):
        ids.add(channel_id)
    parent_id = getattr(channel, "parent_id", None)
    if isinstance(parent_id, int):
        ids.add(parent_id)
    parent = getattr(channel, "parent", None)
    parent_obj_id = getattr(parent, "id", None)
    if isinstance(parent_obj_id, int):
        ids.add(parent_obj_id)
    return ids


def _channel_allowed(config: RuntimeConfig, channel: object) -> bool:
    return not config.allowed_channel_ids or bool(_channel_ids(channel) & config.allowed_channel_ids)


async def _join_thread(channel: object) -> None:
    if isinstance(channel, discord.Thread):
        try:
            await channel.join()
        except (discord.Forbidden, discord.HTTPException):
            logging.debug("Could not join thread %s", channel.id, exc_info=True)


async def _maybe_extend_thread(channel: object, config: RuntimeConfig) -> None:
    if not isinstance(channel, discord.Thread):
        return
    duration = config.thread_auto_archive_duration
    if duration not in {60, 1440, 4320, 10080}:
        return
    if channel.auto_archive_duration == duration:
        return
    try:
        await channel.edit(auto_archive_duration=duration)
    except (discord.Forbidden, discord.HTTPException):
        logging.debug("Could not edit thread %s auto archive duration", channel.id, exc_info=True)


def _split_text(text: str) -> Iterable[str]:
    current = text
    while len(current) > TEXT_LIMIT:
        split_at = current.rfind("\n", 0, TEXT_LIMIT)
        if split_at < 500:
            split_at = TEXT_LIMIT
        yield current[:split_at]
        current = current[split_at:].lstrip()
    if current:
        yield current


async def _send_message_parts(message: discord.Message, parts: list[ReplyPart]) -> None:
    first = True
    for part in parts or [ReplyPart(text="No response.")]:
        if part.text:
            for chunk in _split_text(part.text):
                if first:
                    await message.reply(chunk, mention_author=False)
                    first = False
                else:
                    await message.channel.send(chunk)
        if part.file_bytes is not None:
            file = discord.File(BytesIO(part.file_bytes), filename=part.filename)
            if first:
                await message.reply(file=file, mention_author=False)
                first = False
            else:
                await message.channel.send(file=file)


async def _send_interaction_parts(interaction: discord.Interaction, parts: list[ReplyPart]) -> None:
    for part in parts or [ReplyPart(text="No response.")]:
        if part.text:
            for chunk in _split_text(part.text):
                await interaction.followup.send(chunk)
        if part.file_bytes is not None:
            await interaction.followup.send(file=discord.File(BytesIO(part.file_bytes), filename=part.filename))


async def _thread_keeper(client: discord.Client, config: RuntimeConfig) -> None:
    await client.wait_until_ready()
    while not client.is_closed():
        try:
            for guild in client.guilds:
                try:
                    threads = await guild.active_threads()
                except (discord.Forbidden, discord.HTTPException, AttributeError):
                    continue
                for thread in threads:
                    if _channel_allowed(config, thread):
                        await _join_thread(thread)
                        await _maybe_extend_thread(thread, config)
        except Exception:
            logging.debug("Thread keeper iteration failed", exc_info=True)
        await asyncio.sleep(max(60, config.thread_join_interval))


def build_client(config: RuntimeConfig) -> tuple[discord.Client, app_commands.CommandTree]:
    client = discord.Client(intents=_build_intents(config))
    tree = app_commands.CommandTree(client)
    background_started = False

    @client.event
    async def on_ready() -> None:
        nonlocal background_started
        logging.info("Logged in as %s (%s)", client.user, getattr(client.user, "id", "?"))
        if not background_started:
            background_started = True
            if config.thread_join_interval > 0:
                asyncio.create_task(_thread_keeper(client, config))
            asyncio.create_task(_sync_tree(client, tree, config))

    @client.event
    async def on_message(message: discord.Message) -> None:
        if message.author.bot:
            return
        if not _channel_allowed(config, message.channel):
            return
        if not is_command_message(message.content or ""):
            return

        await _join_thread(message.channel)
        await _maybe_extend_thread(message.channel, config)

        pending: discord.Message | None = None
        try:
            pending = await message.reply(PENDING_TEXT, mention_author=False)
        except discord.HTTPException:
            pending = None

        try:
            parts = await execute_command(message.content, str(message.author.id))
        finally:
            if pending is not None:
                try:
                    await pending.delete()
                except discord.HTTPException:
                    pass

        await _send_message_parts(message, parts)

    @tree.command(name="tsugu", description="Run a Tsugu text command")
    @app_commands.describe(command="Example: card 1399")
    async def tsugu(interaction: discord.Interaction, command: str) -> None:
        channel = interaction.channel
        if channel is not None and not _channel_allowed(config, channel):
            await interaction.response.send_message("This channel is not enabled for Tsugu.", ephemeral=True)
            return

        if channel is not None:
            await _join_thread(channel)
            await _maybe_extend_thread(channel, config)

        await interaction.response.defer(thinking=True)
        user_id = str(interaction.user.id)
        parts = await execute_command(command, user_id)
        await _send_interaction_parts(interaction, parts)

    return client, tree


async def _sync_tree(client: discord.Client, tree: app_commands.CommandTree, config: RuntimeConfig) -> None:
    await client.wait_until_ready()
    if not config.sync_slash_on_ready:
        return
    try:
        if config.sync_slash_guild_ids:
            for guild_id in config.sync_slash_guild_ids:
                guild = discord.Object(id=guild_id)
                tree.copy_global_to(guild=guild)
                await tree.sync(guild=guild)
        else:
            await tree.sync()
        logging.info("Synced slash commands")
    except Exception:
        logging.warning("Failed to sync slash commands", exc_info=True)


def main() -> None:
    config = load_config()
    logging.basicConfig(level=getattr(logging, config.log_level, logging.INFO), format="%(asctime)s %(levelname)s %(message)s")

    if not config.discord_token:
        raise SystemExit("Discord bot token is missing in .env")

    configure_tsugu(config)
    start_local_data_backend(config.data_backend_url)

    client, tree = build_client(config)
    client.run(config.discord_token)


if __name__ == "__main__":
    main()
