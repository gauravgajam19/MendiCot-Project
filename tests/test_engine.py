import unittest
from mendicot.core.game.engine import GameEngine, GameState
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank

class TestGameEngine(unittest.TestCase):
    def setUp(self):
        players = [
            Player("p1", "P1"),
            Player("p2", "P2"),
            Player("p3", "P3"),
            Player("p4", "P4")
        ]
        self.engine = GameEngine(players)

    def test_start_game(self):
        self.assertEqual(self.engine.state, GameState.WAITING)
        self.engine.start_game()
        self.assertEqual(self.engine.state, GameState.PLAYING)
        for p in self.engine.players:
            self.assertEqual(len(p.hand), 13)
        self.assertEqual(self.engine.current_turn_index, 0)
        self.assertIsNotNone(self.engine.current_trick)

    def test_play_card_out_of_turn(self):
        self.engine.start_game()
        # p2 tries to play out of turn
        card = self.engine.players[1].hand[0]
        with self.assertRaises(ValueError):
            self.engine.play_card("p2", card)

    def test_play_card_not_in_hand(self):
        self.engine.start_game()
        # p1 tries to play a card they don't have
        card = self.engine.players[1].hand[0] 
        with self.assertRaises(ValueError):
            self.engine.play_card("p1", card)

    def test_follow_suit_validation(self):
        self.engine.start_game()
        for p in self.engine.players:
            p.clear_hand()
            
        c1 = Card(Suit.SPADES, Rank.ACE)
        c2 = Card(Suit.HEARTS, Rank.ACE)
        c2_spades = Card(Suit.SPADES, Rank.TWO)
        
        self.engine.players[0].receive_card(c1)
        self.engine.players[1].receive_card(c2)
        self.engine.players[1].receive_card(c2_spades)
        
        self.engine.play_card("p1", c1)
        
        # P2 has Spades but tries to play Hearts
        with self.assertRaisesRegex(ValueError, "Player must follow suit"):
            self.engine.play_card("p2", c2)
            
        # P2 plays Spades successfully
        self.engine.play_card("p2", c2_spades)
        
    def test_dynamic_trump_selection(self):
        self.engine.start_game()
        for p in self.engine.players:
            p.clear_hand()
            
        c1 = Card(Suit.SPADES, Rank.ACE)
        c2 = Card(Suit.HEARTS, Rank.ACE) # No Spades, plays Hearts
        
        self.engine.players[0].receive_card(c1)
        self.engine.players[1].receive_card(c2)
        
        self.engine.play_card("p1", c1)
        self.assertIsNone(self.engine.trump_suit)
        
        self.engine.play_card("p2", c2) # Plays Hearts, sets trump
        self.assertEqual(self.engine.trump_suit, Suit.HEARTS)
        
    def test_trick_resolution(self):
        self.engine.start_game()
        for p in self.engine.players:
            p.clear_hand()
            
        c1 = Card(Suit.SPADES, Rank.TWO)
        c2 = Card(Suit.SPADES, Rank.TEN)
        c3 = Card(Suit.SPADES, Rank.ACE)
        c4 = Card(Suit.SPADES, Rank.KING)
        
        self.engine.players[0].receive_card(c1)
        self.engine.players[1].receive_card(c2)
        self.engine.players[2].receive_card(c3)
        self.engine.players[3].receive_card(c4)
        
        self.engine.play_card("p1", c1)
        self.engine.play_card("p2", c2)
        self.engine.play_card("p3", c3)
        self.engine.play_card("p4", c4)
        
        # Trick should be resolved. P3 wins (index 2).
        self.assertEqual(self.engine.current_turn_index, 2)
        self.assertEqual(len(self.engine.tricks_history), 1)
        
        # P1 & P3 are Team A. P2 & P4 are Team B. P3 is Team A.
        self.assertEqual(self.engine.teams[0].mendicots_won, 1) # P2 played 10 of spades
        self.assertEqual(self.engine.teams[0].tricks_won, 1)
        
        # All hands empty, should be MATCH_OVER
        self.assertEqual(self.engine.state, GameState.MATCH_OVER)

if __name__ == '__main__':
    unittest.main()
