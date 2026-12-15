# Villain

Villain is a Discord minigames bot focused on duels, with Rock-Paper-Scissors (RPS), Russian Roulette (RR), and Mafia.

## Commands

Use the slash commands in a server:

- `/duel opponent:<member>` and `/rps opponent:<member>`
- `/rr` with the `action` option (`create`, `join`, `leave`, `start`, or `status`) and optional `lobby_id`
- `/mafia` with the `action` option (`create`, `join`, `leave`, `start`, or `status`) and optional `lobby_id`
- `/cancel`, `/lobby`, `/stats_check`, `/game_state`, `/leaderboard`, and `/streaks`
- `/help [topic]` and `/info command:<name>`
- `/force_cancel member:<member>` (admins only)

The bot also supports prefix commands using `,` (for example, `,help` and `,rr create`). Admin controls use `,e` in DMs only. The legacy UNO code is not exposed as a command.

## Setup notes

- Add `DISCORD_TOKEN` to `.env`.
- Invite the bot with both the `bot` and `applications.commands` scopes.
- Enable the **Message Content Intent** for the bot in the Discord Developer Portal for prefix commands. Slash commands do not depend on this intent.
- Slash commands are synced globally at startup and copied to the configured fast-sync servers and any new server the bot joins.

The in-app `/help` and `/info` commands are the current command reference.
