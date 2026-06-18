#!/usr/bin/env python3
"""
Test script to verify Deck generation meets all requirements.
"""
import unittest
from mendicot.core.models.deck import Deck
from mendicot.core.models.card import Suit, Rank

class TestDeckGeneration(unittest.TestCase):
    def setUp(self):
        self.deck = Deck(num_decks=1)

    def test_deck_has_exactly_52_cards(self):
        """1. Deck should contain exactly 52 cards"""
        self.assertEqual(len(self.deck.cards), 52, "Deck must contain exactly 52 cards.")

    def test_no_duplicate_cards_allowed(self):
        """2. No duplicate cards allowed"""
        card_set = set()
        for card in self.deck.cards:
            card_tuple = (card.suit, card.rank)
            self.assertNotIn(card_tuple, card_set, f"Duplicate card found: {card}")
            card_set.add(card_tuple)

    def test_all_suits_exist(self):
        """3. All suits should exist"""
        suits_in_deck = {card.suit for card in self.deck.cards}
        expected_suits = set(Suit)
        self.assertEqual(suits_in_deck, expected_suits, f"Missing suits. Found: {suits_in_deck}")

    def test_all_ranks_exist(self):
        """4. All ranks should exist"""
        ranks_in_deck = {card.rank for card in self.deck.cards}
        expected_ranks = set(Rank)
        self.assertEqual(ranks_in_deck, expected_ranks, f"Missing ranks. Found: {ranks_in_deck}")

if __name__ == "__main__":
    unittest.main()
