"""
Unit tests for the Dealer logic.
"""
import unittest
from mendicot.core.models.deck import Deck
from mendicot.core.models.player import Player
from mendicot.core.game.dealer import Dealer

class TestDealer(unittest.TestCase):
    def setUp(self):
        self.players_4 = [Player(player_id=f"p{i}", name=f"Player {i}") for i in range(4)]
        self.players_6 = [Player(player_id=f"p{i}", name=f"Player {i}") for i in range(6)]

    def test_deal_all_4_players_1_deck(self):
        deck = Deck(num_decks=1) # 52 cards
        leftovers = Dealer.deal_all(deck, self.players_4)
        
        self.assertEqual(len(leftovers), 0)
        self.assertTrue(deck.is_empty())
        
        for player in self.players_4:
            self.assertEqual(len(player.hand), 13)

    def test_deal_all_6_players_2_decks(self):
        deck = Deck(num_decks=2) # 104 cards
        leftovers = Dealer.deal_all(deck, self.players_6)
        
        # 104 / 6 = 17 cards per player, 2 leftovers
        self.assertEqual(len(leftovers), 2)
        self.assertTrue(deck.is_empty())
        
        for player in self.players_6:
            self.assertEqual(len(player.hand), 17)

    def test_deal_batch(self):
        deck = Deck(num_decks=1)
        Dealer.deal_batch(deck, self.players_4, batch_size=5)
        
        for player in self.players_4:
            self.assertEqual(len(player.hand), 5)
            
        self.assertEqual(len(deck), 52 - (4 * 5)) # 32 left

    def test_deal_batch_insufficient_cards(self):
        deck = Deck(num_decks=1) # 52 cards
        with self.assertRaises(ValueError):
            # 4 players * 15 cards = 60 cards needed
            Dealer.deal_batch(deck, self.players_4, batch_size=15)

if __name__ == '__main__':
    unittest.main()
