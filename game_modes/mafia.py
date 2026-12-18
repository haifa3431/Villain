import asyncio
import random
from typing import Any

import discord

player_game: Any
active_fighters: Any
active_mafia_games: Any
active_games: Any
mafia_lobbies: Any
GAME_MAFIA: Any
normalize_lobby_id: Any
user_can_join_game: Any
assign_users_to_game: Any
remove_users_from_game: Any
save_lobbies_state: Any
stats: Any
normalize_stats_player: Any
save_stats: Any


class MafiaGame:
    def __init__(self, guild_id, channel, host, lobby_id):
        self.guild_id = guild_id
        self.channel = channel
        self.host = host
        self.players = []
        self.started = False
        self.lobby_id = lobby_id
        self.participants = set()
        self.alive = set()
        self.mafia_id = None
        self.phase = 'lobby'
        self.votes = {}
        self.voted = set()
        self.status_message = None
        self.vote_task = None
        self.current_view = None
        self.kill_view = None

    def add_player(self, player):
        if player in self.players:
            return False
        self.players.append(player)
        self.participants.add(player.id)
        return True

    def remove_player(self, player):
        if player in self.players:
            self.players.remove(player)
            self.alive.discard(player.id)
            player_game.pop(player.id, None)
            return True
        return False

    def get_member_by_id(self, user_id):
        for player in self.players:
            if player.id == user_id:
                return player
        return None

    def start(self):
        if self.phase != 'lobby' or len(self.players) < 3:
            return False
        self.alive = {player.id for player in self.players}
        self.mafia_id = random.choice(list(self.alive))
        self.phase = 'night'
        self.votes = {}
        self.voted = set()
        return True

    def status_embed(self):
        alive_names = ', '.join(
            [self.get_member_by_id(uid).name for uid in self.alive if self.get_member_by_id(uid)]
        )
        mafia_hint = 'Hidden (Mafia has secret kill option)' if self.phase in ['night', 'voting'] else 'N/A'
        embed = discord.Embed(title=f"Mafia Game '{self.lobby_id}'", color=discord.Color.dark_blue())
        embed.add_field(name='Host', value=self.host.name, inline=True)
        embed.add_field(name='Phase', value=self.phase.capitalize(), inline=True)
        embed.add_field(name='Alive', value=alive_names or 'None', inline=False)
        embed.add_field(name='Mafia', value=mafia_hint, inline=False)
        if self.phase == 'voting':
            embed.add_field(name='VotesCast', value=f"{len(self.voted)}/{len(self.alive)} (status only)", inline=False)
        return embed

    async def send_mafia_menu(self):
        mafia = self.get_member_by_id(self.mafia_id)
        if not mafia or mafia.id not in self.alive:
            return
        view = MafiaKillView(self)
        self.kill_view = view
        try:
            await mafia.send('🎭 You are mafia. Choose your target to kill:', view=view)
        except Exception:
            pass

    async def send_vote_menu(self):
        self.votes = {}
        self.voted = set()
        if len(self.alive) <= 2:
            await self.channel.send('🔚 Only 2 players remain. Mafia wins.')
            await self.end_game(mafia_won=True)
            return

        self.phase = 'voting'
        vote_view = MafiaVoteView(self)
        self.current_view = vote_view
        if self.vote_task:
            self.vote_task.cancel()
            self.vote_task = None
        self.vote_task = asyncio.create_task(mafia_vote_timer(self))

        if self.status_message:
            try:
                await self.status_message.edit(embed=self.status_embed(), view=vote_view)
            except Exception:
                pass
        else:
            try:
                self.status_message = await self.channel.send(embed=self.status_embed(), view=vote_view)
            except Exception:
                pass
        await self.channel.send('🗳️ Voting begins now! All alive players can vote with buttons. 90s.')

    async def kill_target(self, target_id):
        if self.phase != 'night':
            return False
        if target_id not in self.alive or target_id == self.mafia_id:
            return False
        self.alive.remove(target_id)
        victim = self.get_member_by_id(target_id)
        if victim:
            await self.channel.send(f'☠️ {victim.mention} was killed overnight.')
        if len(self.alive) <= 2:
            await self.channel.send('🔚 Only 2 players remain. Mafia wins.')
            await self.end_game(mafia_won=True)
            return True

        self.votes = {}
        self.voted = set()
        await self.send_vote_menu()
        return True

    async def finalize_vote(self):
        if self.phase != 'voting':
            return

        self.phase = 'night'
        if self.vote_task:
            self.vote_task.cancel()
            self.vote_task = None
        if not self.votes:
            await self.channel.send('😶 No votes cast. Night continues.')
            self.votes = {}
            self.voted = set()
            await self.send_mafia_menu()
            return

        vote_tally = {}
        for voter_id, target_id in self.votes.items():
            if voter_id not in self.alive or target_id not in self.alive:
                continue
            vote_tally[target_id] = vote_tally.get(target_id, 0) + 1
        if not vote_tally:
            await self.channel.send('😶 No valid votes. Night continues.')
            await self.send_mafia_menu()
            return

        max_votes = max(vote_tally.values())
        candidates = [uid for uid, votes in vote_tally.items() if votes == max_votes]
        selected = random.choice(candidates)
        suspect = self.get_member_by_id(selected)
        if selected == self.mafia_id:
            await self.channel.send(f'🎉 Mafia was caught: {suspect.mention}! Town wins!')
            await self.end_game(mafia_won=False)
            return

        self.alive.remove(selected)
        await self.channel.send(f'❌ Town voted out {suspect.mention}, but it was not mafia. Game continues.')
        if self.mafia_id not in self.alive:
            await self.channel.send('🟢 Mafia has been eliminated. Town wins!')
            await self.end_game(mafia_won=False)
            return
        if len(self.alive) <= 2:
            await self.channel.send('🔚 Too few town members left. Mafia wins.')
            await self.end_game(mafia_won=True)
            return

        await self.channel.send('🌙 Night falls again. Mafia chooses a target.')
        await self.send_mafia_menu()

    async def end_game(self, mafia_won: bool | None = None):
        self.phase = 'ended'
        if mafia_won is not None:
            await update_stats_mafia(self, mafia_won)
        for user_id in self.participants:
            player_game.pop(user_id, None)
            active_fighters.pop(user_id, None)
        if self.vote_task:
            self.vote_task.cancel()
            self.vote_task = None
        self.players.clear()
        self.participants.clear()
        self.alive.clear()
        active_mafia_games.pop(self.lobby_id, None)
        if self.status_message:
            try:
                await self.status_message.edit(content='⚠️ Mafia game ended.', embed=None, view=None)
            except Exception:
                pass


class MafiaKillView(discord.ui.View):
    def __init__(self, game: MafiaGame):
        super().__init__(timeout=90)
        self.game = game
        for uid in list(game.alive):
            if uid == game.mafia_id:
                continue
            member = game.get_member_by_id(uid)
            if not member:
                continue
            button = discord.ui.Button(label=member.name, style=discord.ButtonStyle.danger)

            async def btn_callback(interaction: discord.Interaction, target_id=uid, target_name=member.name):
                if interaction.user.id != self.game.mafia_id:
                    return await interaction.response.send_message('Only mafia can choose kills.', ephemeral=True)
                valid = await self.game.kill_target(target_id)
                if not valid:
                    return await interaction.response.send_message('Invalid kill target.', ephemeral=True)
                self.stop()
                return await interaction.response.send_message(f'You targeted {target_name}.', ephemeral=True)

            button.callback = btn_callback
            self.add_item(button)

    async def on_timeout(self):
        if self.game.phase == 'night':
            await self.game.channel.send('⏰ Mafia did not act. Voting proceeds with no kill.')
            self.game.votes = {}
            await self.game.send_vote_menu()


class MafiaVoteView(discord.ui.View):
    def __init__(self, game: MafiaGame):
        super().__init__(timeout=90)
        self.game = game
        for uid in sorted(game.alive):
            member = game.get_member_by_id(uid)
            if not member:
                continue
            button = discord.ui.Button(
                label=member.name,
                style=discord.ButtonStyle.primary,
                custom_id=f"mafia_vote_{uid}",
            )

            async def vote_callback(interaction: discord.Interaction, target_id=uid, target_name=member.name):
                if self.game.phase != 'voting':
                    return await interaction.response.send_message('Voting is not active.', ephemeral=True)
                if interaction.user.id not in self.game.alive:
                    return await interaction.response.send_message('Only alive players can vote.', ephemeral=True)

                already_voted = interaction.user.id in self.game.voted
                self.game.votes[interaction.user.id] = target_id
                self.game.voted.add(interaction.user.id)
                if self.game.status_message:
                    try:
                        await self.game.status_message.edit(embed=self.game.status_embed(), view=self)
                    except Exception:
                        pass
                await interaction.response.send_message(
                    f'Vote registered{ " (changed)" if already_voted else ""}.', ephemeral=True
                )
                if len(self.game.voted) >= len(self.game.alive):
                    if self.game.vote_task:
                        self.game.vote_task.cancel()
                        self.game.vote_task = None
                    await self.game.channel.send('🕒 All alive players have voted; tallying now...')
                    self.stop()
                    await self.game.finalize_vote()

            button.callback = vote_callback
            self.add_item(button)

    async def on_timeout(self):
        if self.game.phase == 'voting':
            await self.game.channel.send('⏰ Voting time is over.')
            await self.game.finalize_vote()


async def mafia_vote_timer(game: MafiaGame):
    await asyncio.sleep(90)
    await game.channel.send('⏰ Voting time is over.')
    await game.finalize_vote()


async def update_stats_mafia(game, mafia_won):
    for player in game.players:
        await normalize_stats_player(player)
        pid = str(player.id)
        stats[pid]["games_mafia"] += 1

        is_mafia = player.id == game.mafia_id
        if mafia_won:
            if is_mafia:
                stats[pid]["wins_mafia"] += 1
                stats[pid]["wins"] += 1
                stats[pid]["streak"] += 1
            else:
                stats[pid]["losses_town"] += 1
                stats[pid]["streak"] = 0
        elif is_mafia:
            stats[pid]["losses_mafia"] += 1
            stats[pid]["streak"] = 0
        else:
            stats[pid]["wins_town"] += 1
            stats[pid]["wins"] += 1
            stats[pid]["streak"] += 1

        if stats[pid]["streak"] > stats[pid].get("highest_streak", 0):
            stats[pid]["highest_streak"] = stats[pid]["streak"]
    save_stats()


async def mafia(ctx, action: str = None, lobby_id: str = None, *, rest: str = None):
    guild = ctx.guild
    action = (action or 'status').lower()
    server_lobbies = mafia_lobbies.setdefault(guild.id if guild else 0, {})
    member_lobby = None
    for lid, lobby in server_lobbies.items():
        if ctx.author in lobby['players']:
            member_lobby = lid
            break

    if action in ('create', 'join', 'start') and ctx.author.id in player_game and player_game[ctx.author.id] != GAME_MAFIA:
        return await ctx.send(f"🚫 You are already in another game ({player_game[ctx.author.id]}), cannot {action} Mafia.")

    if action == 'create':
        if member_lobby:
            return await ctx.send(f"You are already in Mafia lobby '{member_lobby}'.")
        if not user_can_join_game(ctx.author.id):
            return await ctx.send("You are already in another game.")
        lid = normalize_lobby_id(lobby_id or str(random.randint(100, 999)))
        if not lid:
            return await ctx.send("Invalid lobby ID.")
        if lid in server_lobbies:
            return await ctx.send("Lobby ID taken, choose another.")
        server_lobbies[lid] = {'host': ctx.author.id, 'host_name': ctx.author.name, 'players': [ctx.author]}
        assign_users_to_game([ctx.author.id], GAME_MAFIA)
        save_lobbies_state()
        return await ctx.send(
            f"🟡 Mafia lobby '{lid}' created. Join with `,mafia join {lid}` or `/mafia action:join lobby_id:{lid}`. "
            f"The host can start with `,mafia start {lid}` or `/mafia action:start lobby_id:{lid}`."
        )

    if action == 'join':
        if not lobby_id:
            return await ctx.send("Specify a lobby ID with `,mafia join <id>` or choose `join` in `/mafia`.")
        if member_lobby:
            return await ctx.send(f"You are already in Mafia lobby '{member_lobby}'.")
        if not user_can_join_game(ctx.author.id):
            return await ctx.send("You are already in another game.")
        lobby = server_lobbies.get(lobby_id)
        if not lobby:
            return await ctx.send(f"No Mafia lobby '{lobby_id}'.")
        if ctx.author in lobby['players']:
            return await ctx.send("You are already in this Mafia lobby.")
        lobby['players'].append(ctx.author)
        assign_users_to_game([ctx.author.id], GAME_MAFIA)
        save_lobbies_state()
        return await ctx.send(f"✅ {ctx.author.mention} joined Mafia lobby '{lobby_id}' ({len(lobby['players'])} players).")

    if action in ('leave', 'quit'):
        lid = lobby_id or member_lobby
        active_game = next((game for game in active_mafia_games.values() if ctx.author in game.players), None)
        if active_game:
            active_game.remove_player(ctx.author)
            remove_users_from_game([ctx.author.id])
            active_fighters.pop(ctx.author.id, None)
            if len(active_game.alive) <= 2:
                await active_game.channel.send("🏁 Game ended because player left; mafia or town wins lab check.")
                await active_game.end_game()
                return await ctx.send(f"You left active Mafia game '{active_game.lobby_id}' and game ended.")
            if active_game.status_message:
                await active_game.status_message.edit(embed=active_game.status_embed())
            return await ctx.send(f"You left active Mafia game '{active_game.lobby_id}'.")

        if not lid:
            return await ctx.send("You are not in a Mafia lobby.")
        lobby = server_lobbies.get(lid)
        if not lobby or ctx.author not in lobby['players']:
            return await ctx.send("You are not in that Mafia lobby.")
        lobby['players'].remove(ctx.author)
        remove_users_from_game([ctx.author.id])
        if ctx.author.id == lobby['host'] and lobby['players']:
            lobby['host'] = lobby['players'][0].id
            lobby['host_name'] = lobby['players'][0].name
        if len(lobby['players']) < 3:
            server_lobbies.pop(lid, None)
            save_lobbies_state()
            return await ctx.send(f"Mafia lobby '{lid}' dissolved (too few players).")
        save_lobbies_state()
        return await ctx.send(f"Left Mafia lobby '{lid}'.")

    if action == 'status':
        if not server_lobbies:
            return await ctx.send("No Mafia lobbies.")
        desc = []
        for lid, lobby in server_lobbies.items():
            desc.append(f"- `{lid}` host {lobby['host_name']} ({len(lobby['players'])} players)")
        return await ctx.send(
            embed=discord.Embed(title='Mafia Lobbies', description='\n'.join(desc), color=discord.Color.dark_blue())
        )

    if action == 'start':
        lid = lobby_id or member_lobby
        if not lid:
            return await ctx.send("Specify lobby ID or be in a lobby.")
        lobby = server_lobbies.get(lid)
        if not lobby:
            return await ctx.send(f"No Mafia lobby '{lid}'.")
        if ctx.author.id != lobby['host']:
            return await ctx.send("Only the lobby host can start.")
        if len(lobby['players']) < 3:
            return await ctx.send("Need at least 3 players to start Mafia.")
        game = MafiaGame(guild.id, ctx.channel, ctx.author, lid)
        for player in lobby['players']:
            game.add_player(player)
        if not game.start():
            return await ctx.send("Unable to start Mafia.")

        active_mafia_games[lid] = game
        server_lobbies.pop(lid, None)
        for player in game.players:
            active_games[player.id] = {'view': None}
            active_fighters[player.id] = game
        save_lobbies_state()
        if isinstance(ctx.channel, discord.Thread):
            thread_channel = ctx.channel
        else:
            kickoff = await ctx.send(f"🔪 Mafia '{lid}' started. Thread created for gameplay.")
            thread_channel = await kickoff.create_thread(name=f"Mafia {lid}")
        status_msg = await thread_channel.send(embed=game.status_embed())
        game.status_message = status_msg
        game.channel = thread_channel
        await ctx.send(f"✅ Mafia '{lid}' started in thread {thread_channel.mention}.")
        await game.send_mafia_menu()
        return

    if action == 'vote':
        return await ctx.send('Voting is now handled by buttons in the game thread. Use the vote buttons during voting phase.')
    return await ctx.send("Unknown Mafia action. Use `,mafia <action> [lobby_id]` or choose an action in `/mafia`.")


mafia_command = mafia


def configure(shared):
    globals().update({key: value for key, value in shared.items() if not key.startswith("__")})


def register_commands(bot, shared):
    configure(shared)
    bot.command()(mafia_command)
