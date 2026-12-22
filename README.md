# Gifsk

Gifsk is a Discord minigames bot focused on duels, with Rock-Paper-Scissors (RPS), Russian Roulette, and Mafia.

## Commands

Use the slash commands in a server:

- `/duel [opponent:<member>]` and `/rps [opponent:<member>]` (omit the opponent to play Gifsk Bot)
- `/rr` (the Russian Roulette command) with the `action` option (`create`, `join`, `leave`, `start`, `status`, or `solo`) and optional `lobby_id`
- `/mafia` with the `action` option (`create`, `join`, `leave`, `start`, or `status`) and optional `lobby_id`
- `/cancel`, `/lobby`, `/stats_check`, `/game_state`, `/leaderboard`, and `/streaks`
- `/help [topic]` and `/info command:<name>`
- `/force_cancel member:<member>` (admins only)

The bot also supports prefix commands using `,` (for example, `,help`, `,duel`, `,rps`, and `,rr solo`). Russian Roulette uses `rr` as its command name. Admin controls use `,e` in DMs only. The legacy UNO code is not exposed as a command.

## Setup notes

- Add `DISCORD_TOKEN` to `.env`.
- Invite the bot with both the `bot` and `applications.commands` scopes.
- Enable the **Message Content Intent** for the bot in the Discord Developer Portal for prefix commands. Slash commands do not depend on this intent.
- Slash commands are synced globally at startup. Legacy guild-scoped copies are cleared to prevent duplicate slash commands.

The in-app `/help` and `/info` commands are the current Gifsk command reference. Edit the Markdown files in `help/` to update those menus and command descriptions.
