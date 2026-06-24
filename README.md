# Tsugu Discord Runtime

Standalone Discord runtime for Tsugu commands. The normal entry point is
`bot.py`, which uses `discord.py` directly through `discord_api_bot.py`.

`bot_nonebot.py` is kept only as a historical fallback snapshot. New installs
should use `bot.py`.

## Quick Start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python bot.py
```

Set `DISCORD_TOKEN` in `.env` before starting the bot.

For an existing conda environment:

```powershell
conda run --no-capture-output -n tsugu-discord-bot python bot.py
```

## Discord Settings

Enable these in the Discord Developer Portal:

- Message Content Intent
- View Channels
- Send Messages
- Read Message History
- Attach Files
- Embed Links
- Send Messages in Threads

Recommended invite permission integer:

```text
274878024704
```

## Configuration

Create `.env` from `.env.example`. The real `.env` file is intentionally ignored
by git.

| Variable | Default | Notes |
| --- | --- | --- |
| `DISCORD_TOKEN` | empty | Required unless `DISCORD_BOTS` is used. |
| `LOG_LEVEL` | `INFO` | Python logging level. |
| `TSUGU_BACKEND_URL` | `http://tsugubot.com:8080` | Tsugu API backend. |
| `TSUGU_DATA_BACKEND_URL` | `http://127.0.0.1:3002` | User-data backend; localhost starts the built-in local stub. |
| `TSUGU_TIMEOUT` | `60` | Request timeout in seconds. |
| `TSUGU_USE_EASY_BG` | `True` | Passed to `tsugu-api-python`. |
| `TSUGU_COMPRESS` | `True` | Passed to `tsugu-api-python`. |
| `TSUGU_ALLOWED_CHANNEL_IDS` | empty | Empty allows every channel. Accepts comma, space, or JSON-list syntax. |
| `TSUGU_THREAD_JOIN_INTERVAL` | `300` | Seconds between active-thread scans. |
| `TSUGU_THREAD_AUTO_ARCHIVE_DURATION` | `10080` | Discord thread archive duration in minutes. |
| `TSUGU_SYNC_SLASH_ON_READY` | `False` | Set true only when you want startup slash-command sync. |
| `TSUGU_SYNC_SLASH_GUILD_IDS` | empty | Optional guild ids for guild-only slash sync. |

## Commands

Text commands use `!` or `/` as prefixes:

```text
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
```

The runtime also supports `/tsugu command:<text>`.

## Thread Handling

Allowed-channel filtering accepts both a thread id and its parent channel id. If
`TSUGU_ALLOWED_CHANNEL_IDS` contains a parent forum or text channel id, commands
inside its threads are allowed.

When the bot sees or discovers an allowed active thread, it tries to join the
thread and extend its auto-archive duration.

## Repository Notes

The repository is set up to avoid committing secrets and runtime state:

- `.env` and `.env.*` are ignored.
- `local_data/users.json` is ignored.
- Python caches, logs, build output, and virtual environments are ignored.

To publish a new GitHub repository:

```powershell
git remote add origin https://github.com/<owner>/<repo>.git
git push -u origin main
```
