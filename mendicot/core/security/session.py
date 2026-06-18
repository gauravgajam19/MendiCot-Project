import hmac
import hashlib
import json
import time
import threading
from typing import Dict, Any, Optional

class SecurityError(Exception):
    """Base class for security-related exceptions."""
    pass

class ReplayAttackError(SecurityError):
    pass

class PacketTamperingError(SecurityError):
    pass

class SessionConflictError(SecurityError):
    pass

class RateLimitError(SecurityError):
    pass

class PlayerSession:
    """
    Represents an active, secure player connection.
    """
    def __init__(self, player_id: str, session_id: str, secret: str):
        self.player_id = player_id
        self.session_id = session_id
        self.secret = secret
        self.lock = threading.Lock()
        
        # State tracking for security
        self.last_action_id: int = 0
        self.used_nonces = set()
        
        # Reconnect rate limiting
        self.last_connect_time = 0.0
        self.connect_count = 0

    def validate_request(self, payload: Dict[str, Any], signature: str) -> None:
        """
        Validates a request to prevent tampering, replay attacks, and duplicate requests.
        Must be called while the session lock is held.
        """
        # 1. Prevent packet tampering (HMAC-SHA256 signature)
        expected_signature = self._generate_signature(payload)
        if not hmac.compare_digest(expected_signature, signature):
            raise PacketTamperingError("Invalid signature. Packet tampering detected.")

        # Extract anti-cheat fields
        action_id = payload.get("action_id")
        nonce = payload.get("nonce")

        if action_id is None or nonce is None:
            raise SecurityError("Missing action_id or nonce in payload.")

        if not isinstance(action_id, int):
            raise SecurityError("action_id must be an integer.")

        # 2 & 1. Action ID validation (monotonically increasing) & Prevent duplicate requests
        if action_id <= self.last_action_id:
            raise ReplayAttackError(f"Invalid or duplicate action_id: {action_id}. Expected > {self.last_action_id}")

        # 3. Nonce validation
        if nonce in self.used_nonces:
            raise ReplayAttackError("Duplicate nonce detected.")

        # If valid, update state
        self.last_action_id = action_id
        self.used_nonces.add(nonce)

    def _generate_signature(self, payload: Dict[str, Any]) -> str:
        """
        Generates an HMAC-SHA256 signature for the given payload using the session secret.
        """
        # Serialize payload deterministically
        serialized_payload = json.dumps(payload, separators=(',', ':'), sort_keys=True)
        return hmac.new(
            self.secret.encode('utf-8'),
            serialized_payload.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

class SessionManager:
    """
    Manages active player sessions and enforces session-level security policies.
    """
    def __init__(self):
        # player_id -> PlayerSession
        self.active_sessions: Dict[str, PlayerSession] = {}
        self.manager_lock = threading.Lock()
        
        self.RECONNECT_RATE_LIMIT = 5 # max connects
        self.RECONNECT_TIME_WINDOW = 10.0 # seconds

    def create_session(self, player_id: str, session_id: str, secret: str) -> PlayerSession:
        """
        Creates a new session for a player. 
        Detects duplicate sessions and reconnect abuse.
        """
        with self.manager_lock:
            # 9. Detect duplicate sessions
            if player_id in self.active_sessions:
                # 8. Detect reconnect abuse
                existing_session = self.active_sessions[player_id]
                now = time.time()
                
                if now - existing_session.last_connect_time < self.RECONNECT_TIME_WINDOW:
                    existing_session.connect_count += 1
                    if existing_session.connect_count > self.RECONNECT_RATE_LIMIT:
                        raise RateLimitError("Reconnect abuse detected. Please wait before reconnecting.")
                else:
                    existing_session.connect_count = 1
                
                existing_session.last_connect_time = now
                
                # Replace session with new one (invalidates old session ID)
                # In a real app, you might just want to reject the new session or kill the old.
                # We'll reject to enforce strict single active session until explicitly disconnected.
                raise SessionConflictError(f"Player {player_id} already has an active session.")

            session = PlayerSession(player_id, session_id, secret)
            session.last_connect_time = time.time()
            session.connect_count = 1
            self.active_sessions[player_id] = session
            return session

    def get_session(self, player_id: str) -> PlayerSession:
        with self.manager_lock:
            if player_id not in self.active_sessions:
                raise SecurityError(f"No active session for player {player_id}")
            return self.active_sessions[player_id]

    def destroy_session(self, player_id: str) -> None:
        with self.manager_lock:
            if player_id in self.active_sessions:
                del self.active_sessions[player_id]
