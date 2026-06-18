import unittest
from mendicot.core.game.trick import Trick
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank

class TestTrick(unittest.TestCase):
    def setUp(self):
        self.p1 = Player("p1", "Alice")
        self.p2 = Player("p2", "Bob")
        self.p3 = Player("p3", "Charlie")
        self.p4 = Player("p4", "Diana")

    def test_no_trump_standard_win(self):
        trick = Trick(lead_player=self.p1)
        trick.add_card(self.p1, Card(Suit.SPADES, Rank.TWO))
        trick.add_card(self.p2, Card(Suit.SPADES, Rank.TEN))
        trick.add_card(self.p3, Card(Suit.SPADES, Rank.ACE))
        trick.add_card(self.p4, Card(Suit.SPADES, Rank.KING))
        
        self.assertEqual(trick.get_winner(), self.p3)
        self.assertEqual(trick.get_mendis(), 1)
        
    def test_no_trump_different_suit(self):
        trick = Trick(lead_player=self.p1)
        trick.add_card(self.p1, Card(Suit.HEARTS, Rank.JACK))
        trick.add_card(self.p2, Card(Suit.SPADES, Rank.ACE)) # Different suit, doesn't win without trump
        trick.add_card(self.p3, Card(Suit.HEARTS, Rank.TEN))
        trick.add_card(self.p4, Card(Suit.HEARTS, Rank.QUEEN))
        
        self.assertEqual(trick.get_winner(), self.p4)
        self.assertEqual(trick.get_mendis(), 1)
        
    def test_trump_wins(self):
        trick = Trick(lead_player=self.p1)
        trick.add_card(self.p1, Card(Suit.CLUBS, Rank.ACE), global_trump=Suit.DIAMONDS)
        trick.add_card(self.p2, Card(Suit.CLUBS, Rank.KING), global_trump=Suit.DIAMONDS)
        trick.add_card(self.p3, Card(Suit.DIAMONDS, Rank.TWO), global_trump=Suit.DIAMONDS) # Trumped!
        trick.add_card(self.p4, Card(Suit.CLUBS, Rank.QUEEN), global_trump=Suit.DIAMONDS)
        
        self.assertEqual(trick.get_winner(), self.p3)
        
    def test_higher_trump_wins(self):
        trick = Trick(lead_player=self.p1)
        trick.add_card(self.p1, Card(Suit.CLUBS, Rank.ACE), global_trump=Suit.DIAMONDS)
        trick.add_card(self.p2, Card(Suit.DIAMONDS, Rank.TWO), global_trump=Suit.DIAMONDS) # Trumped
        trick.add_card(self.p3, Card(Suit.DIAMONDS, Rank.TEN), global_trump=Suit.DIAMONDS) # Higher trump
        trick.add_card(self.p4, Card(Suit.CLUBS, Rank.QUEEN), global_trump=Suit.DIAMONDS)
        
        self.assertEqual(trick.get_winner(), self.p3)
        self.assertEqual(trick.get_mendis(), 1)

if __name__ == '__main__':
    unittest.main()
