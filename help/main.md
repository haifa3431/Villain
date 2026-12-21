# Gifsk // Fight Club Help

Gifsk is the server game bot for duels, Rock-Paper-Scissors, Russian Roulette, Mafia, and more.
Use `/` commands in supported servers. Admin controls remain `,e` in DM only.
Want full command details? Use `/info command:<name>`.

## Core Battles
`/duel [opponent:@user]` — challenge someone to a 1v1 duel, or leave opponent blank to play Gifsk Bot.
`/rps [opponent:@user]` — play Rock-Paper-Scissors (RPS) against a player or Gifsk Bot.
`/cancel` — auto-resolve your current duel.

## Server Games
`/rr action:create [lobby_id]` — create a Russian Roulette lobby. The command is `/rr`; the game is Russian Roulette.
`/rr action:join lobby_id:<id>` — join a Russian Roulette lobby; actions also include leave, start, and status.
`/rr action:solo` — play Russian Roulette against Gifsk Bot.
`/mafia action:create [lobby_id]` — create a Mafia lobby.
`/mafia action:join lobby_id:<id>` — join a Mafia lobby; actions also include leave, start, and status.
`/lobby` — list open Russian Roulette and Mafia lobbies.

## Stats & Rankings
`/stats_check [member]` — show player stats.
`/game_state [member]` — inspect an active game.
`/leaderboard [overall|duel|rps|rr|level]` — top performers. The `rr` category is Russian Roulette.
`/streaks` — highest streak leaderboard.

## Help & Admin
`/help [topic]` — show help; topics include `russian_roulette` (or `rr`) and `mafia`.
`/info command:<name>` — show details for a command.
`/force_cancel member:@user` — admin-only game cancellation.
Owner/admin controls are available with `,e` in DMs only.

## Reminder
Only one active game per player at a time. Choose the right game style and keep matches fair.

## Support Server
https://discord.gg/Mzx2Ufe7fg

> footer: Gifsk — Support
