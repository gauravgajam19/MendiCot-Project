import pytest
import time
import threading
import json
import hmac
import hashlib
from mendicot.core.security.session import (
    SessionManager, PlayerSession, SecurityError, ReplayAttackError,
    PacketTamperingError, SessionConflictError, RateLimitError
)
from mendicot.core.security.anti_cheat import AntiCheatSystem, InvalidMoveInjectionError
from mendicot.core.game.engine import GameEngine
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank

@pytest.fixture
def session_manager():
    return SessionManager()

@pytest.fixture
def engine():
    players = [
        Player("p1", "Player 1"),
        Player("p2", "Player 2"),
        Player("p3", "Player 3"),
        Player("p4", "Player 4"),
    ]
    eng = GameEngine(players)
    eng.start_game()
    return eng

@pytest.fixture
def anti_cheat(engine, session_manager):
    return AntiCheatSystem(engine, session_manager)

def generate_signature(payload: dict, secret: str) -> str:
    serialized = json.dumps(payload, separators=(',', ':'), sort_keys=True)
    return hmac.new(
        secret.encode('utf-8'),
        serialized.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()

def test_session_creation_and_duplicate(session_manager):
    # Rule 9: Detect duplicate sessions
    session_manager.create_session("p1", "sess1", "secret1")
    assert "p1" in session_manager.active_sessions
    
    with pytest.raises(SessionConflictError):
        session_manager.create_session("p1", "sess2", "secret2")

def test_reconnect_abuse(session_manager):
    # Rule 8: Detect reconnect abuse
    session_manager.create_session("p1", "sess1", "secret1")
    
    for i in range(4): # Limit is 5, already connected once, 4 more allowed before error
        with pytest.raises(SessionConflictError):
            session_manager.create_session("p1", f"sess{i+2}", "secret1")
            
    # The 6th connection (5th reconnect) should trigger RateLimitError
    with pytest.raises(RateLimitError):
        session_manager.create_session("p1", "sess_over_limit", "secret1")

def test_packet_tampering(session_manager):
    # Rule 5: Prevent packet tampering
    session = session_manager.create_session("p1", "sess1", "secret")
    payload = {"action_id": 1, "nonce": "abc"}
    
    valid_sig = generate_signature(payload, "secret")
    
    # Valid signature
    session.validate_request(payload, valid_sig)
    
    # Invalid signature (tampering with payload)
    tampered_payload = {"action_id": 1, "nonce": "abc", "injected": True}
    with pytest.raises(PacketTamperingError):
        session.validate_request(tampered_payload, valid_sig)
        
    # Invalid signature (wrong secret)
    wrong_sig = generate_signature(payload, "wrong_secret")
    with pytest.raises(PacketTamperingError):
        session.validate_request(payload, wrong_sig)

def test_action_id_and_duplicate_requests(session_manager):
    # Rule 1 & 2: Prevent duplicate requests & Action ID validation
    session = session_manager.create_session("p1", "sess1", "secret")
    
    payload1 = {"action_id": 1, "nonce": "n1"}
    sig1 = generate_signature(payload1, "secret")
    session.validate_request(payload1, sig1)
    
    # Duplicate action_id
    payload2 = {"action_id": 1, "nonce": "n2"}
    sig2 = generate_signature(payload2, "secret")
    with pytest.raises(ReplayAttackError, match="Invalid or duplicate action_id"):
        session.validate_request(payload2, sig2)
        
    # Older action_id
    payload3 = {"action_id": 0, "nonce": "n3"}
    sig3 = generate_signature(payload3, "secret")
    with pytest.raises(ReplayAttackError, match="Invalid or duplicate action_id"):
        session.validate_request(payload3, sig3)

    # Valid increasing action_id
    payload4 = {"action_id": 2, "nonce": "n4"}
    sig4 = generate_signature(payload4, "secret")
    session.validate_request(payload4, sig4)

def test_nonce_validation(session_manager):
    # Rule 3: Nonce validation
    session = session_manager.create_session("p1", "sess1", "secret")
    
    payload1 = {"action_id": 1, "nonce": "n1"}
    session.validate_request(payload1, generate_signature(payload1, "secret"))
    
    # Reuse nonce with new action_id
    payload2 = {"action_id": 2, "nonce": "n1"}
    with pytest.raises(ReplayAttackError, match="Duplicate nonce"):
        session.validate_request(payload2, generate_signature(payload2, "secret"))

def test_session_locking(session_manager):
    # Rule 4: Session locking
    # We can test that the lock is actually acquired by trying to acquire it in a thread.
    session = session_manager.create_session("p1", "sess1", "secret")
    
    lock_acquired = False
    
    def lock_tester():
        nonlocal lock_acquired
        # Attempt to acquire lock without blocking to check if it's held
        lock_acquired = session.lock.acquire(blocking=False)
        if lock_acquired:
            session.lock.release()
            
    with session.lock: # simulate processing a request
        t = threading.Thread(target=lock_tester)
        t.start()
        t.join()
        
    assert lock_acquired is False, "Lock was not held securely!"

def test_card_ownership_and_invalid_move(anti_cheat, engine, session_manager):
    # Rule 6 & 7: Validate card ownership & Detect invalid move injection
    session_manager.create_session("p1", "sess1", "secret")
    
    p1 = engine.get_player_by_id("p1")
    p2 = engine.get_player_by_id("p2")
    
    # Find a card p1 doesn't own
    unowned_card = p2.hand[0]
    
    payload = {
        "action_id": 1,
        "nonce": "n1",
        "type": "play_card",
        "card": {"suit": unowned_card.suit.name, "rank": unowned_card.rank.name}
    }
    sig = generate_signature(payload, "secret")
    
    with pytest.raises(InvalidMoveInjectionError, match="ownership validation failed"):
        anti_cheat.process_action("p1", payload, sig)
        
    # Find a card p1 does own, but play it out of turn
    engine.current_turn_index = 1 # make it p2's turn
    owned_card = p1.hand[0]
    
    payload_out_of_turn = {
        "action_id": 2,
        "nonce": "n2",
        "type": "play_card",
        "card": {"suit": owned_card.suit.name, "rank": owned_card.rank.name}
    }
    sig2 = generate_signature(payload_out_of_turn, "secret")
    
    with pytest.raises(InvalidMoveInjectionError, match="not p1's turn"):
        anti_cheat.process_action("p1", payload_out_of_turn, sig2)
