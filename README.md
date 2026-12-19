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
- For free-tier AI replies, add a Gemini API key as `GEMINI_API_KEY` in `.env` (create one in [Google AI Studio](https://aistudio.google.com/apikey)). In a DM with Gifsk, use `,e ai true` to enable replies in servers, or `,e ai false` to disable them. When enabled, Gifsk replies when mentioned by Discord mention, addressed by name, or when a user replies to one of its messages. Triggered message text is sent to Google Gemini; review Google's free-tier data-use terms before enabling. Free-tier quotas vary and can throttle requests.
- Slash commands are synced globally at startup. Legacy guild-scoped copies are cleared to prevent duplicate slash commands.

The in-app `/help` and `/info` commands are the current Gifsk command reference. Edit the Markdown files in `help/` to update those menus and command descriptions.
