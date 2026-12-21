import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from game_modes import duel as duel_mode
from game_modes import rock_paper_scissors as rps_mode
from game_modes import russian_roulette as rr_mode
from game_modes.bot_opponent import BotOpponent


class SoloDuelTests(unittest.IsolatedAsyncioTestCase):
    async def test_bot_turn_chooses_and_executes_an_attack(self):
        human = SimpleNamespace(id=42, name="Player")
        bot = BotOpponent()
        view = duel_mode.DuelView(human, bot)
        view.turn = bot

        with (
            patch.object(duel_mode.asyncio, "sleep", new=AsyncMock()),
            patch.object(duel_mode.random, "choice", return_value="Kick"),
            patch.object(view, "handle_attack", new=AsyncMock()) as handle_attack,
        ):
            await view.play_bot_turn()

        handle_attack.assert_awaited_once_with(None, "Kick")


class SoloRpsTests(unittest.IsolatedAsyncioTestCase):
    async def test_human_choice_resolves_against_bot(self):
        human = SimpleNamespace(id=42, name="Player")
        bot = BotOpponent()
        message = SimpleNamespace(id=8, edit=AsyncMock())
        stats_update = AsyncMock()
        rps_mode.configure({
            "active_games": {8: {}},
            "active_fighters": {human.id: "active"},
            "remove_users_from_game": Mock(),
            "update_stats": stats_update,
            "GAME_RPS": "rps",
            "assign_users_to_game": Mock(),
            "user_can_join_game": Mock(return_value=True),
        })
        view = rps_mode.RPSView(human, bot, message)
        interaction = SimpleNamespace(
            user=human,
            response=SimpleNamespace(send_message=AsyncMock()),
        )

        with patch.object(rps_mode.random, "choice", return_value="scissors"):
            await view.choose(interaction, "rock")

        stats_update.assert_awaited_once_with(human, bot, "rps")
        self.assertEqual(view.choices[bot.id], "scissors")
        self.assertNotIn(8, rps_mode.active_games)


class SoloRussianRouletteStatsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.human = SimpleNamespace(id=42, name="Player")
        self.stats = {
            "42": {
                "wins": 0,
                "streak": 2,
                "highest_streak": 2,
                "wins_rr": 0,
                "games_rr": 0,
                "xp": 0,
                "level": 1,
            }
        }
        self.normalize = AsyncMock()
        self.save = Mock()
        rr_mode.configure({
            "normalize_stats_player": self.normalize,
            "stats": self.stats,
            "save_stats": self.save,
        })

    async def test_bot_win_counts_human_loss_without_bot_stats(self):
        await rr_mode.update_stats_rr(BotOpponent(), [self.human])

        self.assertEqual(self.stats["42"]["games_rr"], 1)
        self.assertEqual(self.stats["42"]["streak"], 0)
        self.assertNotIn("-1", self.stats)
        self.normalize.assert_awaited_once_with(self.human)

    async def test_human_win_counts_win_without_bot_stats(self):
        await rr_mode.update_stats_rr(self.human, [BotOpponent()])

        self.assertEqual(self.stats["42"]["games_rr"], 1)
        self.assertEqual(self.stats["42"]["wins_rr"], 1)
        self.assertEqual(self.stats["42"]["wins"], 1)
        self.assertNotIn("-1", self.stats)
        self.normalize.assert_awaited_once_with(self.human)


if __name__ == "__main__":
    unittest.main()
