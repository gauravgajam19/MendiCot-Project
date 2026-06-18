"""
Unit tests for the Team logic.
"""
import unittest
from mendicot.core.models.player import Player
from mendicot.core.game.team import Team, TeamAssigner

class TestTeam(unittest.TestCase):
    def test_team_add_player(self):
        team = Team(team_id="t1", name="Team One")
        player = Player(player_id="p1", name="Alice")
        
        team.add_player(player)
        
        self.assertIn(player, team.players)
        self.assertEqual(player.team_id, "t1")

class TestTeamAssigner(unittest.TestCase):
    def setUp(self):
        self.players_4 = [Player(player_id=f"p{i}", name=f"Player {i}") for i in range(4)]
        self.players_6 = [Player(player_id=f"p{i}", name=f"Player {i}") for i in range(6)]
        self.players_8 = [Player(player_id=f"p{i}", name=f"Player {i}") for i in range(8)]
        self.players_invalid = [Player(player_id=f"p{i}", name=f"Player {i}") for i in range(5)]

    def test_assign_4_players(self):
        teams = TeamAssigner.assign_teams(self.players_4)
        
        self.assertEqual(len(teams), 2)
        team_a, team_b = teams
        
        self.assertEqual(len(team_a.players), 2)
        self.assertEqual(len(team_b.players), 2)
        
        self.assertIn(self.players_4[0], team_a.players)
        self.assertIn(self.players_4[2], team_a.players)
        self.assertIn(self.players_4[1], team_b.players)
        self.assertIn(self.players_4[3], team_b.players)

    def test_assign_6_players(self):
        teams = TeamAssigner.assign_teams(self.players_6)
        
        self.assertEqual(len(teams), 2)
        team_a, team_b = teams
        
        self.assertEqual(len(team_a.players), 3)
        self.assertEqual(len(team_b.players), 3)
        
        self.assertIn(self.players_6[0], team_a.players)
        self.assertIn(self.players_6[4], team_a.players)
        self.assertIn(self.players_6[5], team_b.players)

    def test_assign_8_players(self):
        teams = TeamAssigner.assign_teams(self.players_8)
        
        self.assertEqual(len(teams), 2)
        team_a, team_b = teams
        
        self.assertEqual(len(team_a.players), 4)
        self.assertEqual(len(team_b.players), 4)

    def test_assign_invalid_players(self):
        with self.assertRaises(ValueError):
            TeamAssigner.assign_teams(self.players_invalid)

if __name__ == '__main__':
    unittest.main()
