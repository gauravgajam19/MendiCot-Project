"""
Unit tests for the Player model.
"""
import unittest
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank

class TestPlayer(unittest.TestCase):
    def setUp(self):
        self.player = Player(player_id="p1", name="Alice")
        self.card1 = Card(Suit.HEARTS, Rank.ACE)
        self.card2 = Card(Suit.SPADES, Rank.TEN)

    def test_player_initialization(self):
        self.assertEqual(self.player.player_id, "p1")
        self.assertEqual(self.player.name, "Alice")
        self.assertEqual(len(self.player.hand), 0)
        self.assertIsNone(self.player.team_id)

    def test_receive_card(self):
        self.player.receive_card(self.card1)
        self.assertEqual(len(self.player.hand), 1)
        self.assertIn(self.card1, self.player.hand)

    def test_receive_cards(self):
        self.player.receive_cards([self.card1, self.card2])
        self.assertEqual(len(self.player.hand), 2)
        self.assertIn(self.card1, self.player.hand)
        self.assertIn(self.card2, self.player.hand)

    def test_play_card(self):
        self.player.receive_cards([self.card1, self.card2])
        
        played_card = self.player.play_card(self.card1)
        
        self.assertEqual(played_card, self.card1)
        self.assertEqual(len(self.player.hand), 1)
        self.assertNotIn(self.card1, self.player.hand)
        self.assertIn(self.card2, self.player.hand)

    def test_play_card_not_in_hand(self):
        self.player.receive_card(self.card1)
        card_not_in_hand = Card(Suit.CLUBS, Rank.TWO)
        
        with self.assertRaises(ValueError):
            self.player.play_card(card_not_in_hand)

    def test_clear_hand(self):
        self.player.receive_cards([self.card1, self.card2])
        self.player.clear_hand()
        self.assertEqual(len(self.player.hand), 0)

if __name__ == '__main__':
    unittest.main()
