"""
Unit tests for the Card model.
"""
import unittest
from mendicot.core.models.card import Card, Suit, Rank

class TestCard(unittest.TestCase):
    def test_card_creation(self):
        card = Card(suit=Suit.HEARTS, rank=Rank.ACE)
        self.assertEqual(card.suit, Suit.HEARTS)
        self.assertEqual(card.rank, Rank.ACE)
        self.assertEqual(str(card), "Ace of Hearts")

    def test_card_equality(self):
        card1 = Card(suit=Suit.SPADES, rank=Rank.TEN)
        card2 = Card(suit=Suit.SPADES, rank=Rank.TEN)
        card3 = Card(suit=Suit.CLUBS, rank=Rank.TEN)
        
        self.assertEqual(card1, card2)
        self.assertNotEqual(card1, card3)

    def test_card_comparison(self):
        card_low = Card(suit=Suit.HEARTS, rank=Rank.TWO)
        card_high = Card(suit=Suit.HEARTS, rank=Rank.ACE)
        card_same_rank_diff_suit = Card(suit=Suit.SPADES, rank=Rank.TWO) # Spades(4) > Hearts(3)
        
        self.assertTrue(card_low < card_high)
        self.assertTrue(card_low < card_same_rank_diff_suit)
        self.assertFalse(card_high < card_low)

if __name__ == '__main__':
    unittest.main()
