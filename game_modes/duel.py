import asyncio
import random
from typing import Any

import discord

from .bot_opponent import BotOpponent

stats: Any
active_games: Any
active_fighters: Any
update_stats: Any
GAME_DUEL: Any
remove_users_from_game: Any
assign_users_to_game: Any
user_can_join_game: Any


class ChallengeView(discord.ui.View):
    def __init__(self, challenger, opponent):
        super().__init__(timeout=60.0)
        self.challenger = challenger
        self.opponent = opponent
        self.accepted = None

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.green)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            return await interaction.response.send_message("This isn't your challenge!", ephemeral=True)
        self.accepted = True
        self.stop()

    @discord.ui.button(label="Decline", style=discord.ButtonStyle.red)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            return await interaction.response.send_message("Only the opponent can decline.", ephemeral=True)
        self.accepted = False
        self.stop()


class DuelView(discord.ui.View):
    def __init__(self, p1, p2, message=None):
        super().__init__(timeout=300)
        self.p1, self.p2 = p1, p2
        self.has_bot_opponent = getattr(p2, "is_game_bot", False)
        self.message = message
        self.hp = {p1.id: 100, p2.id: 100}
        self.turn = p1
        self.uppercut_spent = {p1.id: False, p2.id: False}
        self.awaiting_finish = False
        self.last_action_time = asyncio.get_event_loop().time()
        self.last_status = "Duel started."

    async def on_timeout(self):
        if self.message:
            active_games.pop(self.message.id, None)
        active_fighters.pop(self.p1.id, None)
        active_fighters.pop(self.p2.id, None)
        remove_users_from_game([self.p1.id, self.p2.id])
        if self.message:
            await self.message.edit(content="⏰ Duel timed out with no winner.", view=None)

    def get_embed(self, action_log="The duel begins!"):
        title = "⚔️ Solo Duel" if self.has_bot_opponent else "⚔️ PVP Duel"
        embed = discord.Embed(title=title, color=discord.Color.red())

        def status(player):
            player_data = stats.get(str(player.id), {"level": 1})
            text = f"Lvl {player_data['level']} | HP: **{self.hp[player.id]}**"
            if self.hp[player.id] <= 25:
                text += " 💢 **RAGE**"
            return text

        embed.add_field(name=self.p1.name, value=status(self.p1), inline=True)
        embed.add_field(name=self.p2.name, value=status(self.p2), inline=True)
        turn_text = f"🚨 {self.turn.name} FINISHER!" if self.awaiting_finish else f"Turn: {self.turn.name}"
        embed.description = f"{action_log}\n\n**{turn_text}**"
        return embed

    def update_buttons(self):
        self.clear_items()
        defender_id = self.p2.id if self.turn == self.p1 else self.p1.id

        if 0 < self.hp[defender_id] <= 15:
            self.awaiting_finish = True
            button = discord.ui.Button(label="🔥 FINISHING SHOT", style=discord.ButtonStyle.secondary)
            button.callback = self.finisher_callback
            self.add_item(button)
            return

        self.awaiting_finish = False
        self.add_item(self.punch_btn)
        self.add_item(self.kick_btn)
        if not self.uppercut_spent[self.turn.id]:
            self.add_item(self.uppercut_btn)

    async def finisher_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.turn.id:
            return
        attacker = self.turn
        defender = self.p2 if self.turn == self.p1 else self.p1
        self.last_action_time = asyncio.get_event_loop().time()
        if random.choice(["heads", "tails"]) == "heads":
            self.last_status = f"🪙 Heads! {attacker.name} hit the Finisher!"
            await self.end_game(interaction, attacker, defender, self.last_status)
        else:
            self.turn = defender
            self.last_status = "❌ Finisher missed!"
            self.update_buttons()
            await interaction.response.edit_message(embed=self.get_embed(self.last_status), view=self)
            if self.has_bot_opponent and getattr(self.turn, "is_game_bot", False):
                await self.play_bot_turn()

    async def handle_attack(self, interaction, style):
        if interaction and interaction.user.id != self.turn.id:
            return
        attacker = self.turn
        defender = self.p2 if self.turn == self.p1 else self.p1
        dmg, fail, backfire = 0, 0, False

        if style == "Punch":
            fail, dmg = 10, random.randint(1, 20)
            if dmg == 1:
                backfire = True
        elif style == "Kick":
            fail, dmg = 20, random.randint(5, 15)
            if dmg == 5:
                backfire = True
        elif style == "Uppercut":
            fail, dmg = 40, random.randint(16, 26)
            self.uppercut_spent[attacker.id] = True

        if not backfire and dmg > 0 and self.hp[attacker.id] <= 25:
            dmg += 5

        if backfire:
            self.hp[attacker.id] -= 5
            log = f"🥴 {attacker.name} tripped! -5 HP backfire."
        elif random.randint(1, 100) <= fail:
            log = f"🛡️ {attacker.name} missed the {style}!"
        else:
            self.hp[defender.id] -= dmg
            log = f"💥 {attacker.name} landed {style} for {dmg} damage!"

        self.last_action_time = asyncio.get_event_loop().time()
        self.last_status = log

        if self.hp[defender.id] <= 0:
            await self.end_game(interaction, attacker, defender, log)
        elif self.hp[attacker.id] <= 0:
            await self.end_game(interaction, defender, attacker, f"{log}\n{attacker.name} knocked themselves out!")
        else:
            if self.hp[defender.id] > 15:
                self.turn = defender
            self.update_buttons()
            if interaction:
                await interaction.response.edit_message(embed=self.get_embed(log), view=self)
            else:
                await self.message.edit(embed=self.get_embed(log), view=self)
            if self.has_bot_opponent and getattr(self.turn, "is_game_bot", False):
                await self.play_bot_turn()

    async def end_game(self, interaction, winner, loser, log):
        active_games.pop(self.message.id, None)
        await update_stats(winner, loser, GAME_DUEL)
        active_fighters.pop(winner.id, None)
        active_fighters.pop(loser.id, None)
        remove_users_from_game([winner.id, loser.id])
        content = f"{log}\n🏆 **{winner.name} WINS! (+50 XP)**"
        if interaction:
            await interaction.response.edit_message(content=content, embed=self.get_embed(), view=None)
        else:
            await self.message.edit(content=content, embed=self.get_embed(), view=None)
        self.stop()

    async def play_bot_turn(self):
        await asyncio.sleep(0.8)
        if not self.has_bot_opponent or not getattr(self.turn, "is_game_bot", False):
            return
        if self.awaiting_finish:
            attacker = self.turn
            defender = self.p2 if self.turn == self.p1 else self.p1
            self.last_action_time = asyncio.get_event_loop().time()
            if random.choice(["heads", "tails"]) == "heads":
                self.last_status = f"🪙 {attacker.name} hit the Finisher!"
                await self.end_game(None, attacker, defender, self.last_status)
            else:
                self.turn = defender
                self.last_status = "❌ Gifsk Bot missed the Finisher!"
                self.update_buttons()
                await self.message.edit(embed=self.get_embed(self.last_status), view=self)
            return
        attacks = ["Punch", "Kick"]
        if not self.uppercut_spent[self.turn.id]:
            attacks.append("Uppercut")
        await self.handle_attack(None, random.choice(attacks))

    @discord.ui.button(label="Punch", style=discord.ButtonStyle.primary)
    async def punch_btn(self, interaction, btn):
        await self.handle_attack(interaction, "Punch")

    @discord.ui.button(label="Kick", style=discord.ButtonStyle.success)
    async def kick_btn(self, interaction, btn):
        await self.handle_attack(interaction, "Kick")

    @discord.ui.button(label="Uppercut", style=discord.ButtonStyle.danger)
    async def uppercut_btn(self, interaction, btn):
        await self.handle_attack(interaction, "Uppercut")


async def duel(ctx, opponent: discord.Member = None):
    playing_bot = opponent is None
    if playing_bot:
        opponent = BotOpponent()
    elif opponent.bot or opponent == ctx.author:
        return await ctx.send("You cannot duel bots or yourself!")

    if (
        ctx.author.id in active_fighters
        or opponent.id in active_fighters
        or not user_can_join_game(ctx.author.id)
        or not user_can_join_game(opponent.id)
    ):
        return await ctx.send("❌ One of you is already in a duel or in another game!")

    if playing_bot:
        assign_users_to_game([ctx.author.id], GAME_DUEL)
        duel_view = DuelView(ctx.author, opponent)
        active_fighters[ctx.author.id] = duel_view
        duel_view.update_buttons()
        msg = await ctx.send(embed=duel_view.get_embed(), view=duel_view)
        duel_view.message = msg
        active_games[msg.id] = {'view': duel_view}
        return

    active_fighters[ctx.author.id] = "PENDING"
    active_fighters[opponent.id] = "PENDING"

    view = ChallengeView(ctx.author, opponent)
    msg = await ctx.send(f"⚔️ {opponent.mention}, {ctx.author.mention} wants to duel! (60s to Respond)", view=view)
    await view.wait()

    if view.accepted:
        duel_view = DuelView(ctx.author, opponent, message=msg)
        active_fighters[ctx.author.id] = duel_view
        active_fighters[opponent.id] = duel_view
        assign_users_to_game([ctx.author.id, opponent.id], GAME_DUEL)
        duel_view.update_buttons()
        active_games[msg.id] = {'view': duel_view}
        await msg.edit(content=None, embed=duel_view.get_embed(), view=duel_view)
    else:
        active_fighters.pop(ctx.author.id, None)
        active_fighters.pop(opponent.id, None)
        await msg.edit(content="Challenge declined or timed out.", view=None)


def format_duel_snapshot(view: DuelView):
    return (
        f"Duel snapshot:\n"
        f"- {view.p1.name}: {view.hp[view.p1.id]} HP\n"
        f"- {view.p2.name}: {view.hp[view.p2.id]} HP\n"
        f"- Turn: {view.turn.name}\n"
        f"- Last action: {view.last_status}\n"
    )


def determine_auto_winner(view: DuelView, canceller: discord.Member):
    p1_hp = view.hp[view.p1.id]
    p2_hp = view.hp[view.p2.id]
    opponent = view.p2 if canceller.id == view.p1.id else view.p1

    if view.turn.id == canceller.id and (asyncio.get_event_loop().time() - view.last_action_time) > 30:
        return opponent, canceller, "Timeout delay penalty"
    if (canceller.id == view.p1.id and p1_hp <= 25 and p1_hp < p2_hp) or (
        canceller.id == view.p2.id and p2_hp <= 25 and p2_hp < p1_hp
    ):
        return opponent, canceller, "Low HP disadvantage"
    if p1_hp > p2_hp:
        return view.p1, view.p2, "Higher HP advantage"
    if p2_hp > p1_hp:
        return view.p2, view.p1, "Higher HP advantage"
    return opponent, canceller, "Tied HP, canceller loses"


duel_command = duel


def configure(shared):
    globals().update({key: value for key, value in shared.items() if not key.startswith("__")})


def register_commands(bot, shared):
    configure(shared)
    bot.command()(duel_command)
