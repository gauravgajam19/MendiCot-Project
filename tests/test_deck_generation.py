#!/usr/bin/env python3
"""
Executable test script to verify that the generated deck meets all requirements.
"""
import unittest
import sys
import os

# Ensure the root directory is in the path so we can import mendicot
sys.path.insert(0, os.path.abspath(os.path.dirname(os.path.dirname(__file__))))

from mendicot.core.models.deck import Deck
from mendicot.core.models.card import Suit, Rank

class TestDeckGenerationRequirements(unittest.TestCase):
    def setUp(self):
        self.deck = Deck()

    def test_deck_contains_exactly_52_cards(self):
        """1. Deck should contain exactly 52 cards"""
        self.assertEqual(len(self.deck.cards), 52, f"Expected 52 cards, got {len(self.deck.cards)}")

    def test_no_duplicate_cards_allowed(self):
        """2. No duplicate cards allowed"""
        seen_cards = set()
        for card in self.deck.cards:
            card_repr = (card.suit, card.rank)
            self.assertNotIn(card_repr, seen_cards, f"Duplicate card found: {card}")
            seen_cards.add(card_repr)

    def test_all_suits_exist(self):
        """3. All suits should exist"""
        suits_present = {card.suit for card in self.deck.cards}
        all_suits = set(Suit)
        self.assertEqual(suits_present, all_suits, f"Missing suits: {all_suits - suits_present}")

    def test_all_ranks_exist(self):
        """4. All ranks should exist"""
        ranks_present = {card.rank for card in self.deck.cards}
        all_ranks = set(Rank)
        self.assertEqual(ranks_present, all_ranks, f"Missing ranks: {all_ranks - ranks_present}")

if __name__ == "__main__":
    unittest.main()
