# Gifsk

Gifsk is a Discord minigames bot focused on duels, with Rock-Paper-Scissors (RPS), Russian Roulette, and Mafia.

## Commands

Use the slash commands in a server:

- `/duel opponent:<member>` and `/rps opponent:<member>`
- `/rr` (the Russian Roulette command) with the `action` option (`create`, `join`, `leave`, `start`, or `status`) and optional `lobby_id`
- `/mafia` with the `action` option (`create`, `join`, `leave`, `start`, or `status`) and optional `lobby_id`
- `/cancel`, `/lobby`, `/stats_check`, `/game_state`, `/leaderboard`, and `/streaks`
- `/help [topic]` and `/info command:<name>`
- `/force_cancel member:<member>` (admins only)

The bot also supports prefix commands using `,` (for example, `,help` and `,rr create`). Russian Roulette uses `rr` as its command name. Admin controls use `,e` in DMs only. The legacy UNO code is not exposed as a command.

## Setup notes

- Add `DISCORD_TOKEN` to `.env`.
- Invite the bot with both the `bot` and `applications.commands` scopes.
- Enable the **Message Content Intent** for the bot in the Discord Developer Portal for prefix commands. Slash commands do not depend on this intent.
- For local AI replies, install and run [Ollama](https://ollama.com/download), then pull `qwen3:8b` with `ollama pull qwen3:8b`. The bot and Ollama must run on the same machine by default; set `OLLAMA_BASE_URL` in `.env` only if Ollama is hosted elsewhere. To allow Ollama to select the integrated GPU on Windows, set the user environment variable `OLLAMA_IGPU_ENABLE=1` and restart Ollama. AI replies are off by default in every server. In a DM with Gifsk, use `,e ai list` to find server IDs, then `,e ai <server_id> on` to enable replies for a server or `,e ai <server_id> off` to disable them. Use `,e ai stop` to disable AI in all servers and unload the model from Ollama; this does not stop the Ollama service. When enabled, Gifsk replies when mentioned by Discord mention, addressed by name, or when a user replies to one of its messages.
- Slash commands are synced globally at startup. Legacy guild-scoped copies are cleared to prevent duplicate slash commands.

The in-app `/help` and `/info` commands are the current Gifsk command reference. Edit the Markdown files in `help/` to update those menus and command descriptions.
