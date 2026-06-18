"""
Comprehensive Phase 2 Test Suite for MendiCot.
Tests turn management, move validation, follow suit rules, trick winner logic, score calculations, and game state transitions.
"""
import unittest
from mendicot.core.game.engine import GameEngine
from mendicot.core.game.state import GameState
from mendicot.core.game.trick import Trick
from mendicot.core.game.team import Team
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank
from mendicot.core.models.deck import Deck

class TestPhase2Suite(unittest.TestCase):
    def setUp(self):
        self.players = [
            Player("p1", "Player 1"),
            Player("p2", "Player 2"),
            Player("p3", "Player 3"),
            Player("p4", "Player 4")
        ]
        self.engine = GameEngine(self.players)

    # ==========================================
    # 1. TURN MANAGER TESTS
    # ==========================================

    def test_turn_manager_sequence_and_trick_lead(self):
        """1.1 Turn manager follows sequential rotation and gives trick winner lead (Valid moves)"""
        self.engine.start_game()
        
        # Override player hands with known cards for controlled plays
        for p in self.engine.players:
            p.clear_hand()

        c1 = Card(Suit.SPADES, Rank.TWO)
        c2 = Card(Suit.SPADES, Rank.THREE)
        c3 = Card(Suit.SPADES, Rank.ACE) # Winner card
        c4 = Card(Suit.SPADES, Rank.FOUR)

        self.engine.players[0].receive_card(c1)
        self.engine.players[1].receive_card(c2)
        self.engine.players[2].receive_card(c3)
        self.engine.players[3].receive_card(c4)

        # Verify initial turn is index 0 (p1)
        self.assertEqual(self.engine.current_turn_index, 0)
        
        # Play sequence: 0 -> 1 -> 2 -> 3
        self.engine.play_card("p1", c1)
        self.assertEqual(self.engine.current_turn_index, 1)
        
        self.engine.play_card("p2", c2)
        self.assertEqual(self.engine.current_turn_index, 2)
        
        self.engine.play_card("p3", c3)
        self.assertEqual(self.engine.current_turn_index, 3)

        # p4 plays, resolving the trick
        self.engine.play_card("p4", c4)
        
        # Trick resolved. Player 3 (index 2) had the Ace, so they win the trick.
        # Verify turn index transitions to the winner (index 2) for the next trick.
        self.assertEqual(self.engine.current_turn_index, 2)

    def test_turn_manager_out_of_turn_rejection(self):
        """1.2 Turn manager rejects out-of-turn play requests (Invalid moves / Cheating)"""
        self.engine.start_game()
        
        # Current turn is p1 (index 0)
        p2_card = self.engine.players[1].hand[0]
        
        with self.assertRaisesRegex(ValueError, "It is not p2's turn."):
            self.engine.play_card("p2", p2_card)

        # Even player 3 trying to play out of turn
        p3_card = self.engine.players[2].hand[0]
        with self.assertRaisesRegex(ValueError, "It is not p3's turn."):
            self.engine.play_card("p3", p3_card)

    def test_turn_manager_cheating_same_player_plays_twice(self):
        """1.3 Turn manager blocks cheating: same player playing multiple cards in a single trick"""
        self.engine.start_game()
        
        p1 = self.engine.players[0]
        p1_card1 = p1.hand[0]
        p1_card2 = p1.hand[1]

        # First card play is valid
        self.engine.play_card("p1", p1_card1)
        
        # Attempt to play another card as p1 immediately (which is not p1's turn anymore)
        with self.assertRaisesRegex(ValueError, "It is not p1's turn."):
            self.engine.play_card("p1", p1_card2)

    def test_turn_manager_stranger_player_attempt(self):
        """1.4 Turn manager rejects unknown/stranger players trying to play (Cheating attempt)"""
        self.engine.start_game()
        
        c = Card(Suit.SPADES, Rank.TWO)
        with self.assertRaisesRegex(ValueError, "It is not p_fake's turn."):
            self.engine.play_card("p_fake", c)

    # ==========================================
    # 2. MOVE VALIDATOR TESTS
    # ==========================================

    def test_move_validator_valid_play(self):
        """2.1 Move validator accepts a valid card in hand played on player's turn"""
        self.engine.start_game()
        p1 = self.engine.players[0]
        c = p1.hand[0]
        
        # Should execute without error
        self.engine.play_card("p1", c)
        self.assertNotIn(c, p1.hand)

    def test_move_validator_card_not_in_hand_rejection(self):
        """2.2 Move validator rejects card not in player's hand (Invalid moves / Cheating)"""
        self.engine.start_game()
        
        # Take a card belonging to p2
        p2_card = self.engine.players[1].hand[0]
        
        # Player 1 tries to play Player 2's card
        with self.assertRaisesRegex(ValueError, "Player p1 does not have .* in hand."):
            self.engine.play_card("p1", p2_card)

    def test_move_validator_duplicate_card_replayed_rejection(self):
        """2.3 Move validator blocks replaying a card already played (Cheating attempt)"""
        self.engine.start_game()
        p1 = self.engine.players[0]
        c = p1.hand[0]
        
        # Remove from hand manually to simulate it has been played/discarded
        p1.hand.remove(c)
        
        # Try to play it anyway on p1's turn
        with self.assertRaisesRegex(ValueError, "Player p1 does not have .* in hand."):
            self.engine.play_card("p1", c)

    def test_move_validator_wrong_state_rejection(self):
        """2.4 Move validator rejects plays during non-PLAYING states (Edge case)"""
        # Game is in WAITING state initially
        c = Card(Suit.SPADES, Rank.ACE)
        with self.assertRaisesRegex(ValueError, "Cannot play card. Game is in state: GameState.WAITING"):
            self.engine.play_card("p1", c)

    # ==========================================
    # 3. FOLLOW SUIT RULE TESTS
    # ==========================================

    def test_follow_suit_rule_valid_follow(self):
        """3.1 Follow suit rule allows playing matching lead suit"""
        self.engine.start_game()
        for p in self.engine.players:
            p.clear_hand()

        c1 = Card(Suit.SPADES, Rank.TWO)
        c2 = Card(Suit.SPADES, Rank.ACE)

        self.engine.players[0].receive_card(c1)
        self.engine.players[1].receive_card(c2)

        self.engine.play_card("p1", c1)
        # Should succeed
        self.engine.play_card("p2", c2)

    def test_follow_suit_rule_invalid_reneging_rejection(self):
        """3.2 Follow suit rule blocks reneging when matching suit is in hand (Cheating / Invalid)"""
        self.engine.start_game()
        for p in self.engine.players:
            p.clear_hand()

        c1 = Card(Suit.SPADES, Rank.TWO)
        c2_hearts = Card(Suit.HEARTS, Rank.ACE)
        c2_spades = Card(Suit.SPADES, Rank.TEN) # matching suit exists in hand

        self.engine.players[0].receive_card(c1)
        self.engine.players[1].receive_card(c2_hearts)
        self.engine.players[1].receive_card(c2_spades)

        self.engine.play_card("p1", c1)
        
        # Player 2 tries to play Hearts instead of Spades, despite having Spades
        with self.assertRaisesRegex(ValueError, "Player must follow suit \\(Spades\\)."):
            self.engine.play_card("p2", c2_hearts)

    def test_follow_suit_dynamic_trump_selection_and_persistence(self):
        """3.3 Follow suit failure establishes trump suit dynamically (Edge cases)"""
        self.engine.start_game()
        for p in self.engine.players:
            p.clear_hand()

        c1 = Card(Suit.SPADES, Rank.TWO)
        c2_hearts = Card(Suit.HEARTS, Rank.ACE) # No spades, plays Hearts -> Sets Trump!
        c3_diamonds = Card(Suit.DIAMONDS, Rank.FIVE) # No spades, plays Diamonds -> Trump is already set, should not change
        c4_spades = Card(Suit.SPADES, Rank.KING)

        self.engine.players[0].receive_card(c1)
        self.engine.players[1].receive_card(c2_hearts)
        self.engine.players[2].receive_card(c3_diamonds)
        self.engine.players[3].receive_card(c4_spades)

        self.assertIsNone(self.engine.trump_suit)

        self.engine.play_card("p1", c1)
        self.assertIsNone(self.engine.trump_suit)

        # Player 2 has no Spades and plays Hearts. Trump is dynamically set.
        self.engine.play_card("p2", c2_hearts)
        self.assertEqual(self.engine.trump_suit, Suit.HEARTS)

        # Player 3 has no Spades and plays Diamonds. Trump should remain Hearts.
        self.engine.play_card("p3", c3_diamonds)
        self.assertEqual(self.engine.trump_suit, Suit.HEARTS)

        # Player 4 has Spades, follows suit. Trump remains Hearts.
        self.engine.play_card("p4", c4_spades)
        self.assertEqual(self.engine.trump_suit, Suit.HEARTS)

    def test_follow_suit_trump_persistence_subsequent_tricks(self):
        """3.4 Trump suit is fixed and persists across subsequent tricks (Edge case)"""
        self.engine.start_game()
        for p in self.engine.players:
            p.clear_hand()

        # Trick 1 cards (Trump will be set to Clubs)
        t1_c1 = Card(Suit.SPADES, Rank.TWO)
        t1_c2 = Card(Suit.CLUBS, Rank.ACE) # Sets trump to Clubs
        t1_c3 = Card(Suit.SPADES, Rank.TEN)
        t1_c4 = Card(Suit.SPADES, Rank.KING)

        # Trick 2 cards
        t2_c1 = Card(Suit.HEARTS, Rank.FOUR)
        t2_c2 = Card(Suit.DIAMONDS, Rank.ACE) # Fail to follow suit, but trump is already set to Clubs!
        
        self.engine.players[0].receive_card(t1_c1)
        self.engine.players[1].receive_cards([t1_c2, t2_c2])
        self.engine.players[2].receive_cards([t1_c3, t2_c1])
        self.engine.players[3].receive_card(t1_c4)

        # Play Trick 1
        self.engine.play_card("p1", t1_c1)
        self.engine.play_card("p2", t1_c2)
        self.assertEqual(self.engine.trump_suit, Suit.CLUBS)
        self.engine.play_card("p3", t1_c3)
        self.engine.play_card("p4", t1_c4)

        # Verify Trick 1 winner is p2 (trumped with Clubs) and leads Trick 2
        self.assertEqual(self.engine.current_turn_index, 1)

        # Play Trick 2: p2 leads with Diamonds
        self.engine.play_card("p2", t2_c2) # Leads with Diamonds (p2 won trick 1, lead suit is Diamonds)
        self.engine.play_card("p3", t2_c1) # p3 has no Diamonds, plays Hearts.
        
        # Trump should still be CLUBS, not Hearts or Diamonds.
        self.assertEqual(self.engine.trump_suit, Suit.CLUBS)

    # ==========================================
    # 4. TRICK WINNER LOGIC TESTS
    # ==========================================

    def test_trick_winner_no_trump_standard(self):
        """4.1 Trick winner with no trump: Highest card of the lead suit wins"""
        trick = Trick(lead_player=self.players[0])
        trick.add_card(self.players[0], Card(Suit.SPADES, Rank.TWO))
        trick.add_card(self.players[1], Card(Suit.SPADES, Rank.TEN))
        trick.add_card(self.players[2], Card(Suit.SPADES, Rank.ACE)) # Highest Spade
        trick.add_card(self.players[3], Card(Suit.SPADES, Rank.KING))

        self.assertEqual(trick.get_winner(), self.players[2])

    def test_trick_winner_no_trump_off_suit_ignored(self):
        """4.2 Trick winner with no trump: Off-suit cards are ignored regardless of rank"""
        trick = Trick(lead_player=self.players[0])
        trick.add_card(self.players[0], Card(Suit.SPADES, Rank.NINE)) # Lead Spade
        trick.add_card(self.players[1], Card(Suit.HEARTS, Rank.ACE)) # Higher rank, but off-suit
        trick.add_card(self.players[2], Card(Suit.SPADES, Rank.TEN)) # Higher Spade
        trick.add_card(self.players[3], Card(Suit.DIAMONDS, Rank.KING)) # Off-suit

        self.assertEqual(trick.get_winner(), self.players[2])

    def test_trick_winner_trump_wins(self):
        """4.3 Trick winner: Any trump card beats any lead suit or off-suit card"""
        trick = Trick(lead_player=self.players[0])
        trick.add_card(self.players[0], Card(Suit.SPADES, Rank.ACE), global_trump=Suit.DIAMONDS)
        trick.add_card(self.players[1], Card(Suit.DIAMONDS, Rank.TWO), global_trump=Suit.DIAMONDS) # Trumped!
        trick.add_card(self.players[2], Card(Suit.SPADES, Rank.KING), global_trump=Suit.DIAMONDS)
        trick.add_card(self.players[3], Card(Suit.HEARTS, Rank.ACE), global_trump=Suit.DIAMONDS) # Off-suit

        self.assertEqual(trick.get_winner(), self.players[1])

    def test_trick_winner_multiple_trumps_highest_wins(self):
        """4.4 Trick winner: Highest rank of trump wins if multiple trumps played"""
        trick = Trick(lead_player=self.players[0])
        trick.add_card(self.players[0], Card(Suit.SPADES, Rank.ACE), global_trump=Suit.DIAMONDS)
        trick.add_card(self.players[1], Card(Suit.DIAMONDS, Rank.TEN), global_trump=Suit.DIAMONDS) # Trump 1
        trick.add_card(self.players[2], Card(Suit.DIAMONDS, Rank.KING), global_trump=Suit.DIAMONDS) # Higher trump
        trick.add_card(self.players[3], Card(Suit.SPADES, Rank.TWO), global_trump=Suit.DIAMONDS)

        self.assertEqual(trick.get_winner(), self.players[2])

    def test_trick_winner_trump_suit_led(self):
        """4.5 Trick winner: Trump suit is lead suit, normal highest rank wins"""
        trick = Trick(lead_player=self.players[0])
        trick.add_card(self.players[0], Card(Suit.DIAMONDS, Rank.TEN), global_trump=Suit.DIAMONDS)
        trick.add_card(self.players[1], Card(Suit.DIAMONDS, Rank.KING), global_trump=Suit.DIAMONDS)
        trick.add_card(self.players[2], Card(Suit.DIAMONDS, Rank.ACE), global_trump=Suit.DIAMONDS) # Highest
        trick.add_card(self.players[3], Card(Suit.DIAMONDS, Rank.TWO), global_trump=Suit.DIAMONDS)

        self.assertEqual(trick.get_winner(), self.players[2])

    # ==========================================
    # 5. SCORE CALCULATION TESTS
    # ==========================================

    def test_score_calculation_tricks_and_mendis_accumulation(self):
        """5.1 Score calculation accumulates tricks and Mendis (tens) properly"""
        self.engine.start_game()
        for p in self.engine.players:
            p.clear_hand()

        # p1 and p3 are Team A. p2 and p4 are Team B.
        c1 = Card(Suit.SPADES, Rank.TWO)
        c2 = Card(Suit.SPADES, Rank.TEN) # 1 Mendi
        c3 = Card(Suit.SPADES, Rank.ACE) # Winner (p3 - Team A)
        c4 = Card(Suit.SPADES, Rank.TEN) # 1 Mendi

        self.engine.players[0].receive_card(c1)
        self.engine.players[1].receive_card(c2)
        self.engine.players[2].receive_card(c3)
        self.engine.players[3].receive_card(c4)

        self.engine.play_card("p1", c1)
        self.engine.play_card("p2", c2)
        self.engine.play_card("p3", c3)
        self.engine.play_card("p4", c4)

        # Team A (p1, p3) won the trick. Check tricks won and Mendis won.
        team_a = self.engine.teams[0]
        team_b = self.engine.teams[1]

        self.assertEqual(team_a.tricks_won, 1)
        self.assertEqual(team_a.mendicots_won, 2) # Tens of Spades from p2 & p4
        self.assertEqual(team_b.tricks_won, 0)
        self.assertEqual(team_b.mendicots_won, 0)

    def test_determine_match_winner_by_mendis(self):
        """5.2 Match winner determined primarily by Mendis won (Score calculation)"""
        # Manually set Mendis won
        team_a = self.engine.teams[0]
        team_b = self.engine.teams[1]

        team_a.mendicots_won = 3
        team_a.tricks_won = 5
        
        team_b.mendicots_won = 1
        team_b.tricks_won = 8

        # Team B has more tricks, but Team A has more Mendis. Team A should win.
        self.engine._determine_match_winner()
        self.assertEqual(self.engine.winning_team, team_a)

    def test_determine_match_winner_by_tricks_tiebreaker(self):
        """5.3 Match winner resolved by tricks won in case of Mendi tie (Score calculation)"""
        team_a = self.engine.teams[0]
        team_b = self.engine.teams[1]

        # Mendi tie: 2-2
        team_a.mendicots_won = 2
        team_a.tricks_won = 7
        
        team_b.mendicots_won = 2
        team_b.tricks_won = 6

        # Team A should win by having 7 tricks vs 6
        self.engine._determine_match_winner()
        self.assertEqual(self.engine.winning_team, team_a)

    def test_determine_match_winner_true_draw(self):
        """5.4 Match winner is None if both Mendis and tricks won are tied (Edge case)"""
        team_a = self.engine.teams[0]
        team_b = self.engine.teams[1]

        team_a.mendicots_won = 2
        team_a.tricks_won = 6
        
        team_b.mendicots_won = 2
        team_b.tricks_won = 6

        self.engine._determine_match_winner()
        self.assertIsNone(self.engine.winning_team)

    # ==========================================
    # 6. STATE MACHINE TESTS
    # ==========================================

    def test_state_machine_valid_transitions(self):
        """6.1 State machine flows correctly: WAITING -> DEALING -> PLAYING -> MATCH_OVER"""
        self.assertEqual(self.engine.state, GameState.WAITING)
        
        self.engine.start_game()
        # During start_game it briefly hits DEALING then lands in PLAYING
        self.assertEqual(self.engine.state, GameState.PLAYING)

        # Auto-play simulation until hands are empty to reach MATCH_OVER
        while self.engine.state == GameState.PLAYING:
            player = self.engine.players[self.engine.current_turn_index]
            card_to_play = None
            if self.engine.current_trick and self.engine.current_trick.cards_played:
                lead_suit = self.engine.current_trick.lead_suit
                lead_suit_cards = [c for c in player.hand if c.suit == lead_suit]
                if lead_suit_cards:
                    card_to_play = lead_suit_cards[0]
                else:
                    card_to_play = player.hand[0]
            else:
                card_to_play = player.hand[0]

            self.engine.play_card(player.player_id, card_to_play)

        # Check end state
        self.assertEqual(self.engine.state, GameState.MATCH_OVER)
        self.assertIsNotNone(self.engine.winning_team)

    def test_state_machine_illegal_play_during_waiting(self):
        """6.2 State machine blocks plays in WAITING state"""
        self.assertEqual(self.engine.state, GameState.WAITING)
        card = Card(Suit.SPADES, Rank.ACE)
        with self.assertRaisesRegex(ValueError, "Cannot play card. Game is in state: GameState.WAITING"):
            self.engine.play_card("p1", card)

    def test_state_machine_illegal_play_after_match_over(self):
        """6.3 State machine blocks plays after MATCH_OVER state"""
        self.engine.start_game()
        # Empty all player hands directly
        for p in self.engine.players:
            p.clear_hand()

        # Simulate trick resolution on last trick
        # Trick winner calls _determine_match_winner and transitions state
        c = Card(Suit.SPADES, Rank.ACE)
        self.engine.players[0].receive_card(c)
        self.engine.current_trick = Trick(self.players[0])
        self.engine.current_trick.add_card(self.players[0], c)
        self.engine.players[0].play_card(c) # Simulating play (hand is now empty)
        self.engine._resolve_trick()
        
        self.assertEqual(self.engine.state, GameState.MATCH_OVER)
        card = Card(Suit.SPADES, Rank.ACE)
        with self.assertRaisesRegex(ValueError, "Cannot play card. Game is in state: GameState.MATCH_OVER"):
            self.engine.play_card("p1", card)

if __name__ == '__main__':
    unittest.main()
