"""
Unit tests for the Player requirements:
1. Add card
2. Remove card
3. Reject duplicate cards
4. Validate ownership check
"""
import unittest
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank

class TestPlayerRequirements(unittest.TestCase):
    def setUp(self):
        self.player = Player(player_id="test_p1", name="Bob")
        self.card_ah = Card(Suit.HEARTS, Rank.ACE)
        self.card_kd = Card(Suit.DIAMONDS, Rank.KING)

    def test_1_add_card(self):
        """1. Add card to player's hand"""
        self.assertEqual(len(self.player.hand), 0)
        self.player.receive_card(self.card_ah)
        self.assertEqual(len(self.player.hand), 1)
        self.assertIn(self.card_ah, self.player.hand)

    def test_2_remove_card(self):
        """2. Remove card from player's hand"""
        self.player.receive_card(self.card_ah)
        played = self.player.play_card(self.card_ah)
        self.assertEqual(played, self.card_ah)
        self.assertEqual(len(self.player.hand), 0)

    def test_3_reject_duplicate_cards(self):
        """3. Reject duplicate card instances (preventing adding same card instance again)"""
        self.player.receive_card(self.card_ah)
        
        # Adding the same instance again should fail
        with self.assertRaises(ValueError):
            self.player.receive_card(self.card_ah)
            
        # Adding a list containing a duplicate instance should fail
        with self.assertRaises(ValueError):
            self.player.receive_cards([self.card_kd, self.card_kd])

    def test_4_validate_ownership_check(self):
        """4. Validate ownership check (cannot play card not in player's hand)"""
        self.player.receive_card(self.card_ah)
        
        # Try playing a card that isn't in hand
        with self.assertRaises(ValueError):
            self.player.play_card(self.card_kd)

if __name__ == "__main__":
    unittest.main()
