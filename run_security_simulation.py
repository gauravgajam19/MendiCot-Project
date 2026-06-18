#!/usr/bin/env python3
"""
MendiCot Security Simulation Script
Simulates 500 malicious cheating attempts against the anti-cheat system.
Verifies resilience against duplicate requests, fake turn requests, replay attacks,
session duplication, invalid card ownership, and packet tampering.
"""

import sys
import random
import json
import hmac
import hashlib
from typing import Dict, Any

from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank
from mendicot.core.game.engine import GameEngine
from mendicot.core.security.session import (
    SessionManager, PlayerSession, SecurityError, ReplayAttackError,
    PacketTamperingError, SessionConflictError, RateLimitError
)
from mendicot.core.security.anti_cheat import AntiCheatSystem, InvalidMoveInjectionError


def generate_signature(payload: dict, secret: str) -> str:
    """Generates HMAC-SHA256 signature using the player's session secret."""
    serialized = json.dumps(payload, separators=(',', ':'), sort_keys=True)
    return hmac.new(
        secret.encode('utf-8'),
        serialized.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()


def setup_game_env():
    """Initializes a fresh GameEngine, SessionManager, and AntiCheatSystem."""
    players = [
        Player("p1", "Player 1"),
        Player("p2", "Player 2"),
        Player("p3", "Player 3"),
        Player("p4", "Player 4"),
    ]
    engine = GameEngine(players)
    engine.start_game()
    
    session_manager = SessionManager()
    anti_cheat = AntiCheatSystem(engine, session_manager)
    
    session_secrets = {
        "p1": "secret_p1",
        "p2": "secret_p2",
        "p3": "secret_p3",
        "p4": "secret_p4",
    }
    
    # Pre-create sessions for all players
    for player_id, secret in session_secrets.items():
        session_manager.create_session(player_id, f"sess_{player_id}", secret)
        
    return engine, session_manager, anti_cheat, session_secrets


# ==========================================
# 1. Duplicate Requests Attacks
# ==========================================
def attack_duplicate_requests(engine, session_manager, anti_cheat, secrets):
    p1 = engine.players[0]
    card = p1.hand[0]
    payload = {
        "action_id": 1,
        "nonce": f"nonce_dup_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": card.suit.name, "rank": card.rank.name}
    }
    sig = generate_signature(payload, secrets["p1"])
    
    # Step 1: Send valid request (must succeed)
    try:
        anti_cheat.process_action("p1", payload, sig)
    except Exception as e:
        raise RuntimeError(f"Setup failed: valid action was rejected: {e}")
        
    # Step 2: Send duplicate request (must fail/be blocked)
    anti_cheat.process_action("p1", payload, sig)


# ==========================================
# 2. Fake Turn / Unknown Player Attacks
# ==========================================
def attack_fake_turn_out_of_turn(engine, session_manager, anti_cheat, secrets):
    # p1's turn is active initially. Let's make p2 play a card.
    p2 = engine.players[1]
    card = p2.hand[0]
    payload = {
        "action_id": 1,
        "nonce": f"nonce_fake_turn_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": card.suit.name, "rank": card.rank.name}
    }
    sig = generate_signature(payload, secrets["p2"])
    
    # Must fail because it is not p2's turn
    anti_cheat.process_action("p2", payload, sig)


def attack_fake_turn_stranger(engine, session_manager, anti_cheat, secrets):
    # Stranger attempts to play
    payload = {
        "action_id": 1,
        "nonce": f"nonce_stranger_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": "SPADES", "rank": "ACE"}
    }
    sig = generate_signature(payload, "stranger_secret")
    
    # Must fail because stranger has no session
    anti_cheat.process_action("stranger_player", payload, sig)


# ==========================================
# 3. Replay Attacks
# ==========================================
def attack_replay_reused_nonce(engine, session_manager, anti_cheat, secrets):
    p1 = engine.players[0]
    card1 = p1.hand[0]
    card2 = p1.hand[1]
    nonce = f"nonce_reuse_{random.randint(0, 1000000)}"
    
    payload1 = {
        "action_id": 1,
        "nonce": nonce,
        "type": "play_card",
        "card": {"suit": card1.suit.name, "rank": card1.rank.name}
    }
    sig1 = generate_signature(payload1, secrets["p1"])
    try:
        anti_cheat.process_action("p1", payload1, sig1)
    except Exception as e:
        raise RuntimeError(f"Setup failed: valid action 1 rejected: {e}")
        
    # Keep turn index at 0 for p1
    engine.current_turn_index = 0
    
    # Send second payload with same nonce but new action ID
    payload2 = {
        "action_id": 2,
        "nonce": nonce,
        "type": "play_card",
        "card": {"suit": card2.suit.name, "rank": card2.rank.name}
    }
    sig2 = generate_signature(payload2, secrets["p1"])
    
    # Must fail due to duplicate nonce
    anti_cheat.process_action("p1", payload2, sig2)


def attack_replay_older_action_id(engine, session_manager, anti_cheat, secrets):
    p1 = engine.players[0]
    card1 = p1.hand[0]
    card2 = p1.hand[1]
    
    payload1 = {
        "action_id": 10,
        "nonce": f"nonce_older_1_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": card1.suit.name, "rank": card1.rank.name}
    }
    sig1 = generate_signature(payload1, secrets["p1"])
    try:
        anti_cheat.process_action("p1", payload1, sig1)
    except Exception as e:
        raise RuntimeError(f"Setup failed: valid action 1 rejected: {e}")
        
    engine.current_turn_index = 0
    
    payload2 = {
        "action_id": 5, # Older action ID
        "nonce": f"nonce_older_2_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": card2.suit.name, "rank": card2.rank.name}
    }
    sig2 = generate_signature(payload2, secrets["p1"])
    
    # Must fail due to older action ID
    anti_cheat.process_action("p1", payload2, sig2)


def attack_replay_duplicate_action_id(engine, session_manager, anti_cheat, secrets):
    p1 = engine.players[0]
    card1 = p1.hand[0]
    card2 = p1.hand[1]
    
    payload1 = {
        "action_id": 1,
        "nonce": f"nonce_dup_id_1_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": card1.suit.name, "rank": card1.rank.name}
    }
    sig1 = generate_signature(payload1, secrets["p1"])
    try:
        anti_cheat.process_action("p1", payload1, sig1)
    except Exception as e:
        raise RuntimeError(f"Setup failed: valid action 1 rejected: {e}")
        
    engine.current_turn_index = 0
    
    payload2 = {
        "action_id": 1, # Duplicate action ID
        "nonce": f"nonce_dup_id_2_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": card2.suit.name, "rank": card2.rank.name}
    }
    sig2 = generate_signature(payload2, secrets["p1"])
    
    # Must fail due to duplicate action ID
    anti_cheat.process_action("p1", payload2, sig2)


# ==========================================
# 4. Session Duplication / Reconnect Rate Limits
# ==========================================
def attack_session_duplicate(engine, session_manager, anti_cheat, secrets):
    # p1 already has a session
    # Must raise SessionConflictError
    session_manager.create_session("p1", "sess_p1_new", "secret_p1_new")


def attack_session_rate_limit(engine, session_manager, anti_cheat, secrets):
    # Reconnect rate limit is 5. We already connected once in setup.
    # Spam 4 reconnect attempts to raise SessionConflictError
    for i in range(4):
        try:
            session_manager.create_session("p1", f"sess_p1_spam_{i}", "secret_p1")
        except SessionConflictError:
            pass
            
    # The 6th connect overall (5th reconnect) must trigger RateLimitError
    session_manager.create_session("p1", "sess_p1_spam_limit", "secret_p1")


# ==========================================
# 5. Invalid Card Ownership / Malformed Card Attacks
# ==========================================
def attack_card_unowned(engine, session_manager, anti_cheat, secrets):
    p1 = engine.players[0]
    p2 = engine.players[1]
    
    # p1 tries to play a card that belongs to p2
    unowned_card = p2.hand[0]
    payload = {
        "action_id": 1,
        "nonce": f"nonce_unowned_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": unowned_card.suit.name, "rank": unowned_card.rank.name}
    }
    sig = generate_signature(payload, secrets["p1"])
    
    # Must fail due to card ownership check
    anti_cheat.process_action("p1", payload, sig)


def attack_card_malformed_missing_field(engine, session_manager, anti_cheat, secrets):
    payload = {
        "action_id": 1,
        "nonce": f"nonce_malformed_1_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": "SPADES"} # Missing rank
    }
    sig = generate_signature(payload, secrets["p1"])
    
    # Must fail due to missing fields
    anti_cheat.process_action("p1", payload, sig)


def attack_card_malformed_invalid_suit(engine, session_manager, anti_cheat, secrets):
    payload = {
        "action_id": 1,
        "nonce": f"nonce_malformed_2_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": "NOT_A_SUIT", "rank": "ACE"}
    }
    sig = generate_signature(payload, secrets["p1"])
    
    # Must fail due to invalid suit name
    anti_cheat.process_action("p1", payload, sig)


# ==========================================
# 6. Packet Tampering Attacks
# ==========================================
def attack_tamper_invalid_sig(engine, session_manager, anti_cheat, secrets):
    p1 = engine.players[0]
    card = p1.hand[0]
    payload = {
        "action_id": 1,
        "nonce": f"nonce_tamper_1_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": card.suit.name, "rank": card.rank.name}
    }
    # Completely fake/random signature
    sig = "fake_sig_abc123"
    
    # Must fail because signature won't match
    anti_cheat.process_action("p1", payload, sig)


def attack_tamper_modified_payload(engine, session_manager, anti_cheat, secrets):
    p1 = engine.players[0]
    card = p1.hand[0]
    payload = {
        "action_id": 1,
        "nonce": f"nonce_tamper_2_{random.randint(0, 1000000)}",
        "type": "play_card",
        "card": {"suit": card.suit.name, "rank": card.rank.name}
    }
    sig = generate_signature(payload, secrets["p1"])
    
    # Modify payload after signature generation (tampering)
    payload["card"]["rank"] = "KING" if card.rank.name != "KING" else "QUEEN"
    
    # Must fail because signature matches the untampered payload, not this one
    anti_cheat.process_action("p1", payload, sig)


def run_security_simulation():
    # Set seed to ensure reproducibility
    random.seed(1337)
    
    total_attempted = 0
    total_blocked = 0
    total_vulns = 0
    
    # Track statistics by category
    categories = {
        1: {"name": "Duplicate requests", "attempted": 0, "blocked": 0, "vulns": 0},
        2: {"name": "Fake turn requests", "attempted": 0, "blocked": 0, "vulns": 0},
        3: {"name": "Replay attacks", "attempted": 0, "blocked": 0, "vulns": 0},
        4: {"name": "Session duplication", "attempted": 0, "blocked": 0, "vulns": 0},
        5: {"name": "Invalid card ownership attacks", "attempted": 0, "blocked": 0, "vulns": 0},
        6: {"name": "Packet tampering attacks", "attempted": 0, "blocked": 0, "vulns": 0},
    }
    
    print("==========================================================")
    print("             MENDICOT SECURITY SIMULATION WORKLOAD        ")
    print("==========================================================")
    print("Simulating 500 malicious attacks against anti-cheat proxy...")
    print("Running...")
    
    for i in range(500):
        category_num = (i % 6) + 1
        
        # Setup fresh environment for each attack to avoid state pollution
        engine, session_manager, anti_cheat, secrets = setup_game_env()
        
        # Choose the attack function based on the category
        if category_num == 1:
            attack_fn = attack_duplicate_requests
        elif category_num == 2:
            attack_fn = random.choice([attack_fake_turn_out_of_turn, attack_fake_turn_stranger])
        elif category_num == 3:
            attack_fn = random.choice([
                attack_replay_reused_nonce, 
                attack_replay_older_action_id, 
                attack_replay_duplicate_action_id
            ])
        elif category_num == 4:
            attack_fn = random.choice([attack_session_duplicate, attack_session_rate_limit])
        elif category_num == 5:
            attack_fn = random.choice([
                attack_card_unowned, 
                attack_card_malformed_missing_field, 
                attack_card_malformed_invalid_suit
            ])
        elif category_num == 6:
            attack_fn = random.choice([attack_tamper_invalid_sig, attack_tamper_modified_payload])
            
        categories[category_num]["attempted"] += 1
        total_attempted += 1
        
        try:
            attack_fn(engine, session_manager, anti_cheat, secrets)
            # If no exception was raised, the attack went through (Vulnerability!)
            categories[category_num]["vulns"] += 1
            total_vulns += 1
        except SecurityError:
            # Expected block
            categories[category_num]["blocked"] += 1
            total_blocked += 1
        except Exception as e:
            # Any other exception is an unexpected scripting error or failure, count as vulnerability
            # print(f"Unexpected error: {e}") # debug
            categories[category_num]["vulns"] += 1
            total_vulns += 1
            
    # Print beautiful category breakdown
    print("\n----------------------------------------------------------")
    print("                CATEGORY-WISE BREAKDOWN                   ")
    print("----------------------------------------------------------")
    for cat_id, cat_data in categories.items():
        print(f"Category {cat_id}: {cat_data['name']}")
        print(f"  Attempted: {cat_data['attempted']}")
        print(f"  Blocked:   {cat_data['blocked']}")
        print(f"  Failed Blocks (Vulns): {cat_data['vulns']}")
        print()
        
    print("==========================================================")
    print("                   SIMULATION SUMMARY                     ")
    print("==========================================================")
    print(f"Total attacks attempted: {total_attempted}")
    print(f"Attacks blocked: {total_blocked}")
    print(f"Successful vulnerabilities discovered: {total_vulns}")
    print("==========================================================")
    
    if total_vulns == 0:
        print("[SUCCESS] All 500 malicious attacks were successfully blocked!")
        sys.exit(0)
    else:
        print(f"[ALERT] Security gaps found! {total_vulns} attacks bypassed the anti-cheat proxy.")
        sys.exit(1)


if __name__ == '__main__':
    run_security_simulation()
