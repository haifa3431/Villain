import random
from typing import Any

import discord

from .bot_opponent import BotOpponent
from .duel import ChallengeView

active_games: Any
active_fighters: Any
remove_users_from_game: Any
update_stats: Any
GAME_RPS: Any
assign_users_to_game: Any
user_can_join_game: Any


class RPSView(discord.ui.View):
    def __init__(self, p1, p2, message=None):
        super().__init__(timeout=120)
        self.p1 = p1
        self.p2 = p2
        self.message = message
        self.choices = {}
        self.has_bot_opponent = getattr(p2, "is_game_bot", False)

    async def on_timeout(self):
        if self.message:
            active_games.pop(self.message.id, None)
        active_fighters.pop(self.p1.id, None)
        active_fighters.pop(self.p2.id, None)
        remove_users_from_game([self.p1.id, self.p2.id])
        if self.message:
            await self.message.edit(content="⏰ RPS match timed out.", view=None)

    def get_embed(self, text="Rock-Paper-Scissors"):
        c1 = self.choices.get(self.p1.id)
        c2 = self.choices.get(self.p2.id)

        def label(choice):
            if choice is None:
                return "..."
            if c1 is not None and c2 is not None:
                return choice
            return "[CHOSEN]"

        status = f"{self.p1.name}: {label(c1)} | {self.p2.name}: {label(c2)}"
        if c1 is not None and c2 is not None:
            status = f"{self.p1.name}: {c1} | {self.p2.name}: {c2}"
        return discord.Embed(
            title="✊ Rock Paper Scissors",
            description=f"{text}\n{status}",
            color=discord.Color.purple(),
        )

    async def resolve(self):
        c1 = self.choices.get(self.p1.id)
        c2 = self.choices.get(self.p2.id)
        if c1 == c2:
            result = "draw"
        elif (c1 == 'rock' and c2 == 'scissors') or (c1 == 'paper' and c2 == 'rock') or (
            c1 == 'scissors' and c2 == 'paper'
        ):
            result = 'p1'
        else:
            result = 'p2'

        if result == 'draw':
            active_games.pop(self.message.id, None)
            active_fighters.pop(self.p1.id, None)
            active_fighters.pop(self.p2.id, None)
            remove_users_from_game([self.p1.id, self.p2.id])
            await self.message.edit(embed=self.get_embed("It is a draw! Rematch by reusing /rps command."), view=None)
            self.stop()
            return

        winner = self.p1 if result == 'p1' else self.p2
        loser = self.p2 if result == 'p1' else self.p1
        active_games.pop(self.message.id, None)
        active_fighters.pop(winner.id, None)
        active_fighters.pop(loser.id, None)
        await update_stats(winner, loser, GAME_RPS)
        remove_users_from_game([self.p1.id, self.p2.id])
        await self.message.edit(
            embed=discord.Embed(
                title="🎉 RPS Result",
                description=f"{winner.name} wins! ({c1} vs {c2})",
                color=discord.Color.gold(),
            ),
            view=None,
        )
        self.stop()

    async def choose(self, interaction, choice):
        if interaction.user.id not in (self.p1.id, self.p2.id):
            return await interaction.response.send_message("You are not in this RPS match.", ephemeral=True)
        if interaction.user.id in self.choices:
            return await interaction.response.send_message("You already chose.", ephemeral=True)

        self.choices[interaction.user.id] = choice
        if self.has_bot_opponent:
            self.choices[self.p2.id] = random.choice(("rock", "paper", "scissors"))
        await interaction.response.send_message(f"You chose {choice}.", ephemeral=True)
        await self.message.edit(embed=self.get_embed())
        if len(self.choices) == 2:
            await self.resolve()

    @discord.ui.button(label="Rock", style=discord.ButtonStyle.primary)
    async def rock_btn(self, interaction, button):
        await self.choose(interaction, 'rock')

    @discord.ui.button(label="Paper", style=discord.ButtonStyle.success)
    async def paper_btn(self, interaction, button):
        await self.choose(interaction, 'paper')

    @discord.ui.button(label="Scissors", style=discord.ButtonStyle.danger)
    async def scissors_btn(self, interaction, button):
        await self.choose(interaction, 'scissors')


async def rps(ctx, opponent: discord.Member = None):
    playing_bot = opponent is None
    if playing_bot:
        opponent = BotOpponent()
    elif opponent.bot or opponent == ctx.author:
        return await ctx.send("You cannot play RPS against bots or yourself!")

    if not user_can_join_game(ctx.author.id) or (
        not playing_bot and not user_can_join_game(opponent.id)
    ):
        return await ctx.send("One of you is already in a game.")

    if playing_bot:
        assign_users_to_game([ctx.author.id], GAME_RPS)
        rps_view = RPSView(ctx.author, opponent)
        active_fighters[ctx.author.id] = rps_view
        msg = await ctx.send(embed=rps_view.get_embed(), view=rps_view)
        rps_view.message = msg
        active_games[msg.id] = {'view': rps_view}
        return

    assign_users_to_game([ctx.author.id, opponent.id], GAME_RPS)
    view = ChallengeView(ctx.author, opponent)
    msg = await ctx.send(f"✊🎏 {opponent.mention}, {ctx.author.mention} challenged you to RPS! (60s)", view=view)
    await view.wait()

    if view.accepted:
        rps_view = RPSView(ctx.author, opponent, message=msg)
        active_fighters[ctx.author.id] = rps_view
        active_fighters[opponent.id] = rps_view
        active_games[msg.id] = {'view': rps_view}
        await msg.edit(content=None, embed=rps_view.get_embed(), view=rps_view)
    else:
        remove_users_from_game([ctx.author.id, opponent.id])
        await msg.edit(content="RPS challenge declined or timed out.", view=None)


rps_command = rps


def configure(shared):
    globals().update({key: value for key, value in shared.items() if not key.startswith("__")})


def register_commands(bot, shared):
    configure(shared)
    bot.command()(rps_command)
