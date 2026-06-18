"""
Comprehensive testing suite for the MendiCot anti-cheat system.
Tests 7 primary vulnerability vectors:
1. Duplicate action requests
2. Reused nonce attacks
3. Same player opening multiple sessions (and connection rate-limiting)
4. Invalid card submissions (malformed structure, unowned cards, out of turn, suit follow violation)
5. Fake packet injections (tampered payloads, invalid HMAC signatures)
6. Forced score manipulation attempts
7. Replay attack attempts (older/duplicate action IDs)
"""
import unittest
import time
import json
import hmac
import hashlib
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank
from mendicot.core.game.engine import GameEngine
from mendicot.core.security.session import (
    SessionManager, SecurityError, PacketTamperingError, ReplayAttackError,
    SessionConflictError, RateLimitError
)
from mendicot.core.security.anti_cheat import AntiCheatSystem, InvalidMoveInjectionError

class TestAntiCheatSuite(unittest.TestCase):
    def setUp(self):
        # Initialize 4 players
        self.players = [
            Player("p1", "Player 1"),
            Player("p2", "Player 2"),
            Player("p3", "Player 3"),
            Player("p4", "Player 4"),
        ]
        # Set up GameEngine and start it
        self.engine = GameEngine(self.players)
        self.engine.start_game()
        
        # Initialize SessionManager and AntiCheatSystem
        self.session_manager = SessionManager()
        self.anti_cheat = AntiCheatSystem(self.engine, self.session_manager)
        
        # Create sessions for players
        self.session_secrets = {
            "p1": "secret_p1",
            "p2": "secret_p2",
            "p3": "secret_p3",
            "p4": "secret_p4",
        }
        for player_id, secret in self.session_secrets.items():
            self.session_manager.create_session(player_id, f"sess_{player_id}", secret)

    def generate_signature(self, player_id: str, payload: dict) -> str:
        """
        Generates HMAC-SHA256 signature using the player's session secret.
        """
        secret = self.session_secrets[player_id]
        serialized = json.dumps(payload, separators=(',', ':'), sort_keys=True)
        return hmac.new(
            secret.encode('utf-8'),
            serialized.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

    def test_duplicate_action_requests(self):
        """
        Test 1: Duplicate Action Requests
        Verify that duplicate action requests with the same action ID are blocked.
        """
        # Ensure it is p1's turn
        self.engine.current_turn_index = 0
        p1 = self.players[0]
        card_to_play = p1.hand[0]
        
        payload = {
            "action_id": 1,
            "nonce": "nonce_dup_1",
            "type": "play_card",
            "card": {"suit": card_to_play.suit.name, "rank": card_to_play.rank.name}
        }
        sig = self.generate_signature("p1", payload)
        
        # Valid Case: first execution should succeed
        self.anti_cheat.process_action("p1", payload, sig)
        
        # Malicious Case: Duplicate request with identical payload and signature
        with self.assertRaises(ReplayAttackError):
            self.anti_cheat.process_action("p1", payload, sig)
            
        # Malicious Case: Duplicate action_id but different nonce/payload
        payload_dup_id = {
            "action_id": 1,
            "nonce": "nonce_dup_2",
            "type": "play_card",
            "card": {"suit": card_to_play.suit.name, "rank": card_to_play.rank.name}
        }
        sig_dup_id = self.generate_signature("p1", payload_dup_id)
        with self.assertRaises(ReplayAttackError):
            self.anti_cheat.process_action("p1", payload_dup_id, sig_dup_id)

    def test_reused_nonce_attack(self):
        """
        Test 2: Reused Nonce Attack
        Verify that reusing a previously used nonce in a new request (even with a new action ID) is blocked.
        """
        # Ensure it is p1's turn
        self.engine.current_turn_index = 0
        p1 = self.players[0]
        
        # Get two cards to play
        card1 = p1.hand[0]
        card2 = p1.hand[1]
        
        # Action 1: Valid request with nonce_reuse_1
        payload1 = {
            "action_id": 1,
            "nonce": "nonce_reuse_1",
            "type": "play_card",
            "card": {"suit": card1.suit.name, "rank": card1.rank.name}
        }
        sig1 = self.generate_signature("p1", payload1)
        self.anti_cheat.process_action("p1", payload1, sig1)
        
        # Keep the turn on p1 so we can perform another action
        self.engine.current_turn_index = 0
        
        # Malicious Case: Action 2 with a new action_id, but reusing nonce_reuse_1
        payload2 = {
            "action_id": 2,
            "nonce": "nonce_reuse_1",
            "type": "play_card",
            "card": {"suit": card2.suit.name, "rank": card2.rank.name}
        }
        sig2 = self.generate_signature("p1", payload2)
        with self.assertRaises(ReplayAttackError):
            self.anti_cheat.process_action("p1", payload2, sig2)

    def test_same_player_multiple_sessions(self):
        """
        Test 3: Same Player Opening Multiple Sessions
        Verify that a player cannot establish a new session while an active session exists.
        Verify that reconnect abuse/rapid connection rate limit is enforced.
        """
        # Valid Case: "p1" session was already created in setUp()
        
        # Malicious Case: Attempting to create a second session for "p1" (2nd connection attempt)
        with self.assertRaises(SessionConflictError):
            self.session_manager.create_session("p1", "sess_p1_new", "new_secret")
            
        # Malicious Case: Reconnect rate-limiting abuse (spamming session creation)
        # Note: setUp already did 1 connection (count = 1).
        # The 2nd attempt was above.
        # Now do 3rd, 4th, and 5th connection attempts (count -> 3, 4, 5) within the RECONNECT_TIME_WINDOW
        for i in range(3):
            with self.assertRaises(SessionConflictError):
                self.session_manager.create_session("p1", f"sess_p1_{i}", "secret")
        
        # 6th connection attempt (count -> 6) exceeds RECONNECT_RATE_LIMIT (5) and raises RateLimitError
        with self.assertRaises(RateLimitError):
            self.session_manager.create_session("p1", "sess_p1_spam", "secret")

    def test_invalid_card_submission(self):
        """
        Test 4: Invalid Card Submission
        Verify that playing invalid cards (malformed structure, unowned cards, out of turn,
        or failing to follow suit) is blocked with InvalidMoveInjectionError.
        """
        # Ensure it is p1's turn
        self.engine.current_turn_index = 0
        p1 = self.players[0]
        p2 = self.players[1]
        
        # Clear hands and deal specific cards for strict validation
        for p in self.players:
            p.clear_hand()
            
        p1.receive_card(Card(Suit.SPADES, Rank.ACE))
        p1.receive_card(Card(Suit.SPADES, Rank.TWO))
        p2.receive_card(Card(Suit.SPADES, Rank.KING))
        p2.receive_card(Card(Suit.HEARTS, Rank.ACE))
        
        # Valid Case: p1 plays a valid card in hand
        payload_valid = {
            "action_id": 1,
            "nonce": "n_valid",
            "type": "play_card",
            "card": {"suit": "SPADES", "rank": "ACE"}
        }
        sig_valid = self.generate_signature("p1", payload_valid)
        self.anti_cheat.process_action("p1", payload_valid, sig_valid)
        
        # Malicious Case 1: Invalid Suit name injected
        payload_invalid_suit = {
            "action_id": 2,
            "nonce": "n_inv_suit",
            "type": "play_card",
            "card": {"suit": "NOT_A_SUIT", "rank": "TWO"}
        }
        sig_invalid_suit = self.generate_signature("p1", payload_invalid_suit)
        with self.assertRaises(InvalidMoveInjectionError):
            self.anti_cheat.process_action("p1", payload_invalid_suit, sig_invalid_suit)
            
        # Malicious Case 2: Missing field in card structure
        payload_missing_rank = {
            "action_id": 3,
            "nonce": "n_missing_rank",
            "type": "play_card",
            "card": {"suit": "SPADES"}
        }
        sig_missing_rank = self.generate_signature("p1", payload_missing_rank)
        with self.assertRaises(InvalidMoveInjectionError):
            self.anti_cheat.process_action("p1", payload_missing_rank, sig_missing_rank)
            
        # Malicious Case 3: Card ownership validation (p1 tries to play a card that belongs to p2)
        payload_unowned = {
            "action_id": 4,
            "nonce": "n_unowned",
            "type": "play_card",
            "card": {"suit": "SPADES", "rank": "KING"}
        }
        sig_unowned = self.generate_signature("p1", payload_unowned)
        with self.assertRaises(InvalidMoveInjectionError):
            self.anti_cheat.process_action("p1", payload_unowned, sig_unowned)
            
        # Now it is p2's turn in the engine (as p1's valid card play advanced the turn)
        # Malicious Case 4: Out-of-turn play (p1 tries to play another card now)
        payload_out_of_turn = {
            "action_id": 5,
            "nonce": "n_out_of_turn",
            "type": "play_card",
            "card": {"suit": "SPADES", "rank": "TWO"}
        }
        sig_out_of_turn = self.generate_signature("p1", payload_out_of_turn)
        with self.assertRaises(InvalidMoveInjectionError):
            self.anti_cheat.process_action("p1", payload_out_of_turn, sig_out_of_turn)
            
        # Malicious Case 5: Suit follow rule violation (p2 has SPADES.KING in hand, but tries to play HEARTS.ACE)
        payload_not_follow = {
            "action_id": 1,
            "nonce": "n_p2_not_follow",
            "type": "play_card",
            "card": {"suit": "HEARTS", "rank": "ACE"}
        }
        sig_not_follow = self.generate_signature("p2", payload_not_follow)
        with self.assertRaises(InvalidMoveInjectionError):
            self.anti_cheat.process_action("p2", payload_not_follow, sig_not_follow)

    def test_fake_packet_injection(self):
        """
        Test 5: Fake Packet Injection
        Verify that tampered packets or packets with invalid signatures are rejected.
        """
        # Ensure it is p1's turn
        self.engine.current_turn_index = 0
        p1 = self.players[0]
        card = p1.hand[0]
        
        payload = {
            "action_id": 1,
            "nonce": "n_sig_test",
            "type": "play_card",
            "card": {"suit": card.suit.name, "rank": card.rank.name}
        }
        
        # Valid signature
        valid_sig = self.generate_signature("p1", payload)
        
        # Malicious Case 1: Arbitrary random signature
        with self.assertRaises(PacketTamperingError):
            self.anti_cheat.process_action("p1", payload, "invalid_sig_abc_123")
            
        # Malicious Case 2: Signature generated with a different player's secret
        wrong_sig = self.generate_signature("p2", payload)
        with self.assertRaises(PacketTamperingError):
            self.anti_cheat.process_action("p1", payload, wrong_sig)
            
        # Malicious Case 3: Payload tampered after signature generation
        # (e.g. changing card details)
        tampered_payload = payload.copy()
        tampered_payload["card"] = {"suit": "HEARTS", "rank": "ACE"} # Tampered card details
        with self.assertRaises(PacketTamperingError):
            self.anti_cheat.process_action("p1", tampered_payload, valid_sig)

    def test_forced_score_manipulation(self):
        """
        Test 6: Forced Score Manipulation
        Verify that team scores/tricks won are calculated authoritative-only on the backend.
        Verify that extra fields in play payload are ignored and don't affect scores.
        Verify that unauthorized actions attempting to change scores/winners are rejected.
        """
        # Ensure it is p1's turn
        self.engine.current_turn_index = 0
        p1 = self.players[0]
        
        # Verify initial tricks and mendicots won
        self.assertEqual(self.engine.teams[0].tricks_won, 0)
        self.assertEqual(self.engine.teams[0].mendicots_won, 0)
        
        # Malicious Case 1: Injected score-altering parameters in play_card action
        card = p1.hand[0]
        payload_tampered_score = {
            "action_id": 1,
            "nonce": "n_score_manip",
            "type": "play_card",
            "card": {"suit": card.suit.name, "rank": card.rank.name},
            "tricks_won": 10,       # Injected field
            "mendicots_won": 5,     # Injected field
            "score": 9999           # Injected field
        }
        sig = self.generate_signature("p1", payload_tampered_score)
        
        # System should successfully process the valid play action, but ignore the injected fields
        self.anti_cheat.process_action("p1", payload_tampered_score, sig)
        
        # Verify that tricks/mendicots won remain 0 (uninfulenced by payload)
        self.assertEqual(self.engine.teams[0].tricks_won, 0)
        self.assertEqual(self.engine.teams[0].mendicots_won, 0)
        
        # Malicious Case 2: Unauthorized action type attempting to update score or set winner
        payload_unauth_action = {
            "action_id": 2,
            "nonce": "n_unauth",
            "type": "update_score", # Invalid/unauthorized action type
            "score": 100
        }
        sig_unauth = self.generate_signature("p1", payload_unauth_action)
        with self.assertRaises(SecurityError):
            self.anti_cheat.process_action("p1", payload_unauth_action, sig_unauth)

    def test_replay_attack_attempts(self):
        """
        Test 7: Replay Attack Attempts
        Verify that replaying past messages or using older action IDs (lower or equal)
        is strictly prevented.
        """
        # Ensure it is p1's turn
        self.engine.current_turn_index = 0
        p1 = self.players[0]
        
        # Set up specific cards in hand to allow sequential actions
        for p in self.players:
            p.clear_hand()
        p1.receive_card(Card(Suit.SPADES, Rank.ACE))
        p1.receive_card(Card(Suit.SPADES, Rank.TWO))
        p1.receive_card(Card(Suit.SPADES, Rank.THREE))
        
        # Valid action 1
        payload1 = {
            "action_id": 10, # Action ID starts at 10
            "nonce": "n_seq_1",
            "type": "play_card",
            "card": {"suit": "SPADES", "rank": "ACE"}
        }
        sig1 = self.generate_signature("p1", payload1)
        self.anti_cheat.process_action("p1", payload1, sig1)
        
        # Reset turn index and trick for sequential testing of valid plays by the same player
        from mendicot.core.game.trick import Trick
        self.engine.current_trick = Trick(p1)
        self.engine.current_turn_index = 0
        
        # Valid action 2
        payload2 = {
            "action_id": 11, # Monotonically increasing
            "nonce": "n_seq_2",
            "type": "play_card",
            "card": {"suit": "SPADES", "rank": "TWO"}
        }
        sig2 = self.generate_signature("p1", payload2)
        self.anti_cheat.process_action("p1", payload2, sig2)
        
        # Reset turn index and trick for subsequent tests
        self.engine.current_trick = Trick(p1)
        self.engine.current_turn_index = 0
        
        # Malicious Case 1: Replay of exact payload1 (action_id=10, nonce="n_seq_1")
        with self.assertRaises(ReplayAttackError):
            self.anti_cheat.process_action("p1", payload1, sig1)
            
        # Malicious Case 2: Attempting a lower action_id (e.g. 5) with a new nonce
        payload_lower_id = {
            "action_id": 5,
            "nonce": "n_seq_3",
            "type": "play_card",
            "card": {"suit": "SPADES", "rank": "THREE"}
        }
        sig_lower_id = self.generate_signature("p1", payload_lower_id)
        with self.assertRaises(ReplayAttackError):
            self.anti_cheat.process_action("p1", payload_lower_id, sig_lower_id)

if __name__ == '__main__':
    unittest.main()
