"""
Unit tests for the Deck's secure shuffle implementation.
"""
import unittest
from mendicot.core.models.deck import Deck

class TestSecureShuffle(unittest.TestCase):
    def test_secure_shuffle_requirements(self):
        reference_deck = Deck()
        original_cards = list(reference_deck.cards)
        unique_orders = set()
        
        num_runs = 1000
        for _ in range(num_runs):
            deck = Deck()
            deck.shuffle()
            
            # 1. Deck size remains 52
            self.assertEqual(len(deck.cards), 52)
            
            # 2. No duplicate cards after shuffle
            card_set = set((c.suit, c.rank) for c in deck.cards)
            self.assertEqual(len(card_set), 52)
            
            # 3. Card order changes after shuffle
            self.assertNotEqual(list(deck.cards), original_cards)
            
            # Record representation for uniqueness validation
            unique_orders.add(tuple((c.suit, c.rank) for c in deck.cards))
            
        # 4. Verify randomness: all 1000 shuffles should be unique
        self.assertEqual(len(unique_orders), num_runs)

if __name__ == '__main__':
    unittest.main()
