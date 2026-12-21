import asyncio
import random
from typing import Any

import discord

from .bot_opponent import BotOpponent

InteractionContext: Any
active_games: Any
active_fighters: Any
rr_lobbies: Any
player_game: Any
GAME_RR: Any
normalize_lobby_id: Any
user_can_join_game: Any
assign_users_to_game: Any
remove_users_from_game: Any
save_lobbies_state: Any
normalize_stats_player: Any
stats: Any
save_stats: Any


def create_rr_lobby_id(guild_id, preferred=None):
    lobby_map = rr_lobbies.setdefault(guild_id, {})
    if preferred:
        lid = normalize_lobby_id(preferred)
        if not lid:
            return None
        if lid not in lobby_map:
            return lid
        suffix = 2
        while True:
            candidate = (
                f"{lid[:6-(len(str(suffix))+1)]}#{suffix}"
                if len(lid) + len(str(suffix)) + 1 > 6
                else f"{lid}#{suffix}"
            )
            if candidate not in lobby_map and len(candidate) <= 6:
                return candidate
            suffix += 1
            if suffix > 99:
                break
        return None

    base = 1
    while base <= 999999:
        lid = str(base)
        if lid not in lobby_map:
            return lid
        base += 1
    return None


async def update_stats_rr(winner, losers):
    winner_is_bot = getattr(winner, "is_game_bot", False)
    if not winner_is_bot:
        await normalize_stats_player(winner)
    for loser in losers:
        if not getattr(loser, "is_game_bot", False):
            await normalize_stats_player(loser)

    if not winner_is_bot:
        winner_id = str(winner.id)
        stats[winner_id]["wins"] += 1
        stats[winner_id]["streak"] += 1
        stats[winner_id]["wins_rr"] += 1
        stats[winner_id]["games_rr"] += 1
        if stats[winner_id]["streak"] > stats[winner_id]["highest_streak"]:
            stats[winner_id]["highest_streak"] = stats[winner_id]["streak"]
        stats[winner_id]["xp"] += 50
        if stats[winner_id]["xp"] >= (stats[winner_id]["level"] * 100):
            stats[winner_id]["level"] += 1
            stats[winner_id]["xp"] = 0

    for loser in losers:
        if getattr(loser, "is_game_bot", False):
            continue
        loser_id = str(loser.id)
        stats[loser_id]["games_rr"] += 1
        stats[loser_id]["streak"] = 0
    save_stats()


class RussianRouletteView(discord.ui.View):
    def __init__(self, players, message=None):
        super().__init__(timeout=300)
        self.players = list(players)
        self.message = message
        self.current = 0
        self.last_action_time = asyncio.get_event_loop().time()
        self.notified = False
        self.chamber = None
        self.running = True
        self.eliminated = []
        self.auto_task = asyncio.create_task(self.auto_watch())

    def get_status(self):
        alive = ', '.join([player.name for player in self.players])
        return f"Current: {self.players[self.current].name}\nAlive: {alive}"

    def get_embed(self, text="Russian Roulette"):
        return discord.Embed(
            title="🔫 Russian Roulette",
            description=f"{text}\n{self.get_status()}",
            color=discord.Color.dark_red(),
        )

    async def end_game(self, winner):
        active_games.pop(self.message.id, None)
        losers = [player for player in self.eliminated if player.id != winner.id]
        losers += [player for player in self.players if player.id != winner.id]

        await update_stats_rr(winner, losers)
        remove_users_from_game([player.id for player in self.players] + [player.id for player in self.eliminated])
        for player in self.players + self.eliminated:
            active_fighters.pop(player.id, None)
        self.running = False
        if self.auto_task and not self.auto_task.done():
            self.auto_task.cancel()
        await self.message.edit(
            embed=discord.Embed(
                title="🏆 Russian Roulette Winner",
                description=f"{winner.name} survives and wins!",
                color=discord.Color.gold(),
            ),
            view=None,
        )
        self.stop()

    def _use_chamber(self):
        if self.chamber is not None:
            chamber = self.chamber
            self.chamber = None
        else:
            chamber = random.randint(1, 6)
        return chamber

    async def process_shot(self, actor, chamber):
        if chamber == 1:
            dead = self.players.pop(self.current)
            self.eliminated.append(dead)
            active_fighters.pop(dead.id, None)
            remove_users_from_game([dead.id])

            if len(self.players) == 1:
                await self.message.channel.send(f"💥 {dead.name} is dead. {self.players[0].name} wins!")
                await self.end_game(self.players[0])
                return
            self.current = 0 if self.current >= len(self.players) else self.current
            await self.message.channel.send(f"💥 {dead.name} is dead.")
            await self.message.edit(embed=self.get_embed(f"{dead.name} died. Next turn."))
            self.last_action_time = asyncio.get_event_loop().time()
            self.notified = False
            return

        self.current = (self.current + 1) % len(self.players)
        await self.message.channel.send("🟢 Click! You're alive.")
        await self.message.edit(embed=self.get_embed(f"{actor.name} is safe. Next turn."))
        self.last_action_time = asyncio.get_event_loop().time()
        self.notified = False

    @discord.ui.button(label="Pull Trigger", style=discord.ButtonStyle.danger)
    async def pull(self, interaction, button):
        actor = interaction.user
        if actor.id != self.players[self.current].id:
            return await interaction.response.send_message("Not your turn.", ephemeral=True)

        chamber = self._use_chamber()
        await interaction.response.send_message(f"🎯 {actor.name} pulled the trigger (chamber={chamber})", ephemeral=False)
        await self.process_shot(actor, chamber)

    @discord.ui.button(label="Spin Barrel", style=discord.ButtonStyle.secondary)
    async def spin(self, interaction, button):
        actor = interaction.user
        if actor.id != self.players[self.current].id:
            return await interaction.response.send_message("Not your turn.", ephemeral=True)

        self.chamber = random.randint(1, 6)
        self.last_action_time = asyncio.get_event_loop().time()
        self.notified = False
        await interaction.response.send_message(f"🎲 {actor.name} spun the barrel (next shot is set).", ephemeral=False)
        await self.message.edit(embed=self.get_embed(f"{actor.name} spun the barrel."))

    async def auto_watch(self):
        try:
            while self.running and len(self.players) > 1:
                elapsed = asyncio.get_event_loop().time() - self.last_action_time
                if getattr(self.players[self.current], "is_game_bot", False):
                    await asyncio.sleep(1)
                    if self.running and len(self.players) > 1 and getattr(
                        self.players[self.current], "is_game_bot", False
                    ):
                        actor = self.players[self.current]
                        if random.random() < 0.2:
                            self.chamber = random.randint(1, 6)
                        await self.process_shot(actor, self._use_chamber())
                elif elapsed >= 30:
                    actor = self.players[self.current]
                    await self.message.channel.send(f"⏰ {actor.mention} took too long; auto pulling trigger.")
                    await self.process_shot(actor, self._use_chamber())
                elif elapsed >= 15 and not self.notified:
                    actor = self.players[self.current]
                    self.notified = True
                    await self.message.channel.send(f"⏰ {actor.mention}, your turn in Russian Roulette. You have 15s to act.")
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass


async def rr(ctx, action: str = None, lobby_id: str = None):
    guild = ctx.guild
    if not guild:
        return await ctx.send("Russian Roulette is a server/game command, not DM.")

    target_channel = ctx.channel
    if isinstance(ctx.channel, discord.Thread) and ctx.channel.parent:
        await ctx.send(
            f"ℹ️ Russian Roulette controls are not usable inside a thread; "
            f"using parent channel {ctx.channel.parent.mention} for the game menu."
        )
        target_channel = ctx.channel.parent

    async def reply(msg):
        if isinstance(ctx, InteractionContext):
            return await ctx.send(msg)
        return await target_channel.send(msg)

    action = (action or "status").lower()
    server_lobbies = rr_lobbies.setdefault(guild.id, {})
    normalized_lobby_id = normalize_lobby_id(lobby_id)
    requested_lobby_id = normalized_lobby_id if normalized_lobby_id else None
    member_lobby_id = None
    for lid, lobby in server_lobbies.items():
        if ctx.author in lobby['players']:
            member_lobby_id = lid
            break

    if action in ('create', 'join', 'start', 'solo') and ctx.author.id in player_game and player_game[ctx.author.id] != GAME_RR:
        return await reply(f"🚫 You are already in another game ({player_game[ctx.author.id]}), cannot {action} Russian Roulette.")

    if action == 'solo':
        if not user_can_join_game(ctx.author.id):
            return await reply("You are already in another game.")
        players = [ctx.author, BotOpponent()]
        if isinstance(ctx.channel, discord.Thread):
            parent_channel = ctx.channel.parent
            thread_channel = ctx.channel
        else:
            parent_channel = ctx.channel
            thread_channel = None
        parent_msg = await parent_channel.send(
            "🔫 Solo Russian Roulette initialized. The game thread will contain the action menu and live updates."
        )
        if thread_channel is None:
            try:
                thread_channel = await parent_msg.create_thread(name="Russian Roulette vs Gifsk Bot")
                await thread_channel.send("ℹ️ Game actions take place in this thread.")
            except (discord.Forbidden, discord.HTTPException):
                return await reply("Failed to create game thread. Please try again.")
        else:
            await thread_channel.send("ℹ️ Using this thread for the solo game.")

        rr_view = RussianRouletteView(players, message=None)
        game_msg = await thread_channel.send(
            embed=rr_view.get_embed("Solo Russian Roulette started against Gifsk Bot."),
            view=rr_view,
        )
        rr_view.message = game_msg
        assign_users_to_game([ctx.author.id], GAME_RR)
        active_fighters[ctx.author.id] = rr_view
        active_games[game_msg.id] = {'view': rr_view}
        return await reply(f"✅ Solo Russian Roulette started in {thread_channel.mention}.")

    if action == 'create':
        if member_lobby_id:
            return await reply(f"You are already in lobby '{member_lobby_id}', cannot create another.")
        if not user_can_join_game(ctx.author.id):
            return await reply("You are already in another game.")
        lid = create_rr_lobby_id(guild.id, lobby_id)
        if not lid:
            return await reply("Unable to create a lobby ID (max 6 chars and capacity exceeded).")
        server_lobbies[lid] = {'host': ctx.author.id, 'host_name': ctx.author.name, 'players': [ctx.author], 'message': None}
        assign_users_to_game([ctx.author.id], GAME_RR)
        save_lobbies_state()
        return await reply(
            f"🔫 Russian Roulette lobby '{lid}' created by {ctx.author.mention}. "
            f"Join with `,rr join {lid}` or `/rr action:join lobby_id:{lid}`. "
            f"The host can start with `,rr start {lid}` or `/rr action:start lobby_id:{lid}`."
        )

    if action == 'join':
        if not requested_lobby_id:
            return await reply("Specify a lobby ID with `,rr join <id>` or choose `join` in `/rr`.")
        if member_lobby_id:
            return await reply(f"You are already in lobby '{member_lobby_id}', cannot join another.")
        if not user_can_join_game(ctx.author.id):
            return await reply("You are already in another game.")
        lobby = server_lobbies.get(requested_lobby_id)
        if not lobby:
            return await reply(f"No Russian Roulette lobby '{requested_lobby_id}' exists.")
        if ctx.author in lobby['players']:
            return await reply("You are already in this Russian Roulette lobby.")
        if len(lobby['players']) >= 6:
            return await reply("Russian Roulette lobby is full (max 6 players).")
        lobby['players'].append(ctx.author)
        assign_users_to_game([ctx.author.id], GAME_RR)
        save_lobbies_state()
        return await reply(
            f"✅ {ctx.author.mention} joined Russian Roulette lobby '{requested_lobby_id}' "
            f"({len(lobby['players'])}/6)."
        )

    if action == 'leave':
        chosen_id = requested_lobby_id or member_lobby_id
        if not chosen_id:
            return await reply(
                "No Russian Roulette lobby specified and you're not in any lobby. "
                "Use `,rr leave <id>` or choose `leave` in `/rr`."
            )
        lobby = server_lobbies.get(chosen_id)
        if lobby and ctx.author in lobby['players']:
            lobby['players'].remove(ctx.author)
            remove_users_from_game([ctx.author.id])
            if ctx.author.id == lobby['host'] and lobby['players']:
                lobby['host'] = lobby['players'][0].id
                lobby['host_name'] = lobby['players'][0].name
            if len(lobby['players']) < 2:
                remaining = [player.id for player in lobby['players']]
                server_lobbies.pop(chosen_id, None)
                if remaining:
                    remove_users_from_game(remaining)
                save_lobbies_state()
                return await reply(f"{ctx.author.mention} left. Russian Roulette lobby '{chosen_id}' dissolved (too few players).")
            save_lobbies_state()
            return await reply(
                f"{ctx.author.mention} left Russian Roulette lobby '{chosen_id}' ({len(lobby['players'])}/6)."
            )

        if ctx.author.id in player_game and player_game[ctx.author.id] == GAME_RR and ctx.author.id in active_fighters:
            rr_view = active_fighters.get(ctx.author.id)
            if isinstance(rr_view, RussianRouletteView):
                for player in rr_view.players:
                    if player.id == ctx.author.id:
                        rr_view.eliminated.append(player)
                        rr_view.players.remove(player)
                        break
                active_fighters.pop(ctx.author.id, None)
                remove_users_from_game([ctx.author.id])
                if len(rr_view.players) == 1:
                    winner = rr_view.players[0]
                    await rr_view.end_game(winner)
                    return await ctx.send(f"{ctx.author.mention} left Russian Roulette. {winner.name} wins by default.")
                if rr_view.current >= len(rr_view.players):
                    rr_view.current = 0
                await rr_view.message.edit(embed=rr_view.get_embed(f"{ctx.author.name} left the game."))
                return await reply(f"{ctx.author.mention} left the active Russian Roulette game.")
        return await reply("You are not in a Russian Roulette lobby or active Russian Roulette game.")

    if action == 'start':
        chosen_id = requested_lobby_id or member_lobby_id
        if not chosen_id:
            return await reply(
                "Specify a lobby ID or join a lobby first. Use `,rr start <id>` or choose `start` in `/rr`."
            )
        lobby = server_lobbies.get(chosen_id)
        if not lobby:
            return await reply(f"No Russian Roulette lobby '{chosen_id}' exists.")
        if ctx.author.id != lobby['host']:
            return await reply("Only the Russian Roulette host can start the game.")
        players = lobby['players']
        if len(players) < 2:
            return await reply("Need at least 2 players to start.")
        for player in players:
            if player.bot:
                return await reply("All players must be real users not bots.")
            if player.id in player_game and player_game[player.id] != GAME_RR:
                return await reply("All players must not be in another active game.")
        for player in players:
            assign_users_to_game([player.id], GAME_RR)

        if isinstance(ctx.channel, discord.Thread):
            parent_channel = ctx.channel.parent
            thread_channel = ctx.channel
        else:
            parent_channel = ctx.channel
            thread_channel = None
        parent_msg = await parent_channel.send(
            f"🔫 Russian Roulette '{chosen_id}' initialized. Game thread will contain the action menu and live updates."
        )
        if thread_channel is None:
            try:
                thread_channel = await parent_msg.create_thread(name=f"Russian Roulette {chosen_id}")
                await thread_channel.send(f"ℹ️ Thread created for Russian Roulette {chosen_id}. Game actions occur here.")
            except Exception:
                return await reply("Failed to create game thread. Please try again.")
        else:
            await thread_channel.send(f"ℹ️ Using existing thread for Russian Roulette {chosen_id}.")

        rr_view = RussianRouletteView(players, message=None)
        game_msg = await thread_channel.send(
            embed=rr_view.get_embed(f"Russian Roulette {chosen_id} started with {', '.join(p.name for p in players)}"),
            view=rr_view,
        )
        rr_view.message = game_msg
        for player in players:
            active_fighters[player.id] = rr_view
        server_lobbies.pop(chosen_id, None)
        save_lobbies_state()
        active_games[game_msg.id] = {'view': rr_view}
        if isinstance(ctx, InteractionContext):
            await ctx.send(f"✅ Russian Roulette '{chosen_id}' started in {thread_channel.mention}.")
        return game_msg

    if action == 'status':
        status_id = requested_lobby_id or member_lobby_id
        if status_id:
            lobby = server_lobbies.get(status_id)
            if not lobby:
                return await reply(f"No Russian Roulette lobby '{status_id}' exists.")
            host_member = guild.get_member(lobby['host'])
            host_mention = host_member.mention if host_member else lobby.get('host_name', 'unknown')
            players_list = ', '.join([player.name for player in lobby['players']])
            return await reply(
                f"🔫 Russian Roulette lobby '{status_id}' host: {host_mention}\n"
                f"Players ({len(lobby['players'])}/6): {players_list}\n"
                f"Use `,rr join {status_id}`, `,rr leave {status_id}`, or `,rr start {status_id}`; "
                f"slash users can choose the matching action in `/rr`."
            )
        if server_lobbies:
            lines = []
            for lid, lobby in server_lobbies.items():
                member = guild.get_member(lobby['host'])
                host_name = member.name if member else 'unknown'
                lines.append(f"{lid}: host={host_name}, players={len(lobby['players'])}/6")
            return await reply("🔫 Active Russian Roulette lobbies:\n" + "\n".join(lines))
        return await reply("No Russian Roulette lobby active. Create one with `,rr create [lobby_id]` or choose `create` in `/rr`.")

    return await reply("Russian Roulette actions: create, join, leave, start, status, or solo. Use `,rr <action> [lobby_id]` or choose an action in `/rr`.")


rr_command = rr


def configure(shared):
    globals().update({key: value for key, value in shared.items() if not key.startswith("__")})


def register_commands(bot, shared):
    configure(shared)
    bot.command()(rr_command)
