"""
Unit tests for the Deck model.
"""
import unittest
from mendicot.core.models.deck import Deck
from mendicot.core.models.card import Card

class TestDeck(unittest.TestCase):
    def test_deck_initialization(self):
        # 1 deck
        deck1 = Deck()
        self.assertEqual(len(deck1), 52)
        
        # 2 decks
        deck2 = Deck(num_decks=2)
        self.assertEqual(len(deck2), 104)

        # Invalid deck count
        with self.assertRaises(ValueError):
            Deck(num_decks=0)

    def test_deck_draw(self):
        deck = Deck()
        initial_length = len(deck)
        card = deck.draw()
        
        self.assertIsInstance(card, Card)
        self.assertEqual(len(deck), initial_length - 1)

    def test_deck_draw_empty(self):
        deck = Deck()
        for _ in range(52):
            deck.draw()
            
        self.assertTrue(deck.is_empty())
        self.assertIsNone(deck.draw())

    def test_deck_shuffle(self):
        deck1 = Deck()
        deck2 = Deck()
        
        # It's highly improbable that a shuffled deck matches an unshuffled one exactly
        deck1.shuffle()
        
        # Check if the order changed. Note: there is an infinitesimally small
        # chance this could falsely fail if the shuffle results in the original order.
        cards1 = [card for card in deck1.cards]
        cards2 = [card for card in deck2.cards]
        
        self.assertNotEqual(cards1, cards2)

if __name__ == '__main__':
    unittest.main()
