#!/usr/bin/env python3
"""
Test script to verify secure shuffle meets all requirements.
"""
import unittest
from mendicot.core.models.deck import Deck

class TestSecureShuffle(unittest.TestCase):
    def test_secure_shuffle_requirements(self):
        # We keep track of the original ordered deck representation for comparison
        reference_deck = Deck()
        original_cards = list(reference_deck.cards)
        
        # We will keep a set of all unique deck orders to verify randomness/variety
        unique_orders = set()
        
        # Run shuffle 1000 times to verify randomness
        num_runs = 1000
        for i in range(num_runs):
            deck = Deck()
            deck.shuffle()
            
            # 1. Deck size remains 52
            self.assertEqual(len(deck.cards), 52, f"Run {i}: Deck must contain exactly 52 cards.")
            
            # 2. No duplicate cards after shuffle
            card_set = set()
            for card in deck.cards:
                card_tuple = (card.suit, card.rank)
                self.assertNotIn(card_tuple, card_set, f"Run {i}: Duplicate card found: {card}")
                card_set.add(card_tuple)
            
            # 3. Card order changes after shuffle
            # Compare the shuffled cards list structure to original
            shuffled_cards = list(deck.cards)
            self.assertNotEqual(shuffled_cards, original_cards, f"Run {i}: Deck order did not change after shuffle.")
            
            # Convert to a hashable tuple representation to check uniqueness among runs
            card_tuple_list = tuple((card.suit, card.rank) for card in deck.cards)
            unique_orders.add(card_tuple_list)
            
        # 4. Verify randomness via uniqueness: all 1000 runs should produce distinct card sequences.
        self.assertEqual(
            len(unique_orders), 
            num_runs, 
            f"Expected {num_runs} unique deck orderings, but got {len(unique_orders)}."
        )

if __name__ == "__main__":
    unittest.main()
