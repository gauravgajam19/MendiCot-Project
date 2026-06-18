"""
Unit and integration tests for security, validation, and defensive logic constraints.
"""
import unittest
from mendicot.core.models.card import Card, Suit, Rank
from mendicot.core.models.deck import Deck
from mendicot.core.models.player import Player
from mendicot.core.game.team import Team, TeamAssigner
from mendicot.core.game.trick import Trick
from mendicot.core.game.dealer import Dealer
from mendicot.core.game.engine import GameEngine, GameState


class TestSecurityAudit(unittest.TestCase):
    def test_card_validation(self):
        # Invalid suit type
        with self.assertRaises(ValueError):
            Card("NOT_A_SUIT", Rank.ACE)
        # Invalid rank type
        with self.assertRaises(ValueError):
            Card(Suit.SPADES, 999)

    def test_deck_validation(self):
        # Float deck size
        with self.assertRaises(ValueError):
            Deck(num_decks=1.5)
        # 0 decks
        with self.assertRaises(ValueError):
            Deck(num_decks=0)
        # Too many decks (DoS protection)
        with self.assertRaises(ValueError):
            Deck(num_decks=11)

    def test_player_validation(self):
        # Empty ID
        with self.assertRaises(ValueError):
            Player("", "Alice")
        # None ID
        with self.assertRaises(ValueError):
            Player(None, "Alice")
        # Empty name
        with self.assertRaises(ValueError):
            Player("p1", "   ")

    def test_team_validation(self):
        # Empty team ID
        with self.assertRaises(ValueError):
            Team("", "Team A")
        # Empty name
        with self.assertRaises(ValueError):
            Team("t1", "   ")
        # Invalid player add
        team = Team("t1", "Team 1")
        with self.assertRaises(ValueError):
            team.add_player("not_a_player")

    def test_team_assigner_unique_players(self):
        p1 = Player("p1", "Alice")
        p2 = Player("p1", "Bob") # Duplicate player ID!
        p3 = Player("p3", "Charlie")
        p4 = Player("p4", "Diana")
        
        with self.assertRaises(ValueError):
            TeamAssigner.assign_teams([p1, p2, p3, p4])

        with self.assertRaises(ValueError):
            TeamAssigner.assign_teams([p1, "not_a_player", p3, p4])

    def test_trick_validation_and_double_play(self):
        p1 = Player("p1", "Alice")
        p2 = Player("p2", "Bob")
        
        # Lead player type check
        with self.assertRaises(ValueError):
            Trick("not_a_player")

        trick = Trick(p1)
        c1 = Card(Suit.SPADES, Rank.ACE)
        c2 = Card(Suit.SPADES, Rank.KING)
        
        trick.add_card(p1, c1)
        
        # Check invalid card types in add_card
        with self.assertRaises(ValueError):
            trick.add_card("not_a_player", c2)
        with self.assertRaises(ValueError):
            trick.add_card(p2, "not_a_card")

        # Same player trying to play twice in same trick
        with self.assertRaises(ValueError):
            trick.add_card(p1, c2)

        # Same card instance trying to be played twice in trick
        trick_2 = Trick(p1)
        trick_2.add_card(p1, c1)
        with self.assertRaises(ValueError):
            trick_2.add_card(p2, c1)

    def test_dealer_exhaustion(self):
        deck = Deck()
        # Draw all cards
        while not deck.is_empty():
            deck.draw()
            
        p1 = Player("p1", "Alice")
        # Deal to players when deck is empty
        with self.assertRaises(ValueError):
            Dealer.deal_all(deck, [p1])
            
        deck_2 = Deck()
        # Deal batch larger than deck size
        with self.assertRaises(ValueError):
            Dealer.deal_batch(deck_2, [p1], batch_size=60)

    def test_engine_duplicate_players_and_restarts(self):
        p1 = Player("p1", "Alice")
        p2 = Player("p2", "Bob")
        p3 = Player("p3", "Charlie")
        p4 = Player("p1", "Diana") # Duplicate ID
        
        with self.assertRaises(ValueError):
            GameEngine([p1, p2, p3, p4])
            
        p4_correct = Player("p4", "Diana")
        engine = GameEngine([p1, p2, p3, p4_correct])
        
        # Verify card parameter checks in play_card
        engine.start_game()
        with self.assertRaises(ValueError):
            engine.play_card("p1", "not_a_card")
            
        # Verify game cannot be started twice
        with self.assertRaises(ValueError):
            engine.start_game()


if __name__ == '__main__':
    unittest.main()
