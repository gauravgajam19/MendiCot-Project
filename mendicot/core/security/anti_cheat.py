from typing import Dict, Any
from mendicot.core.security.session import SessionManager, SecurityError, PacketTamperingError, ReplayAttackError
from mendicot.core.game.engine import GameEngine
from mendicot.core.models.card import Card, Suit, Rank

class InvalidMoveInjectionError(SecurityError):
    pass

class AntiCheatSystem:
    """
    Acts as a secure proxy between the network layer and the GameEngine.
    Enforces all anti-cheat rules before allowing the engine to process a move.
    """
    def __init__(self, engine: GameEngine, session_manager: SessionManager):
        self.engine = engine
        self.session_manager = session_manager

    def process_action(self, player_id: str, payload: Dict[str, Any], signature: str) -> None:
        """
        Processes an incoming action request securely.
        
        Args:
            player_id: The ID of the player making the request.
            payload: The parsed JSON payload of the request.
            signature: The HMAC signature of the payload.
        """
        # 9. Duplicate sessions, 8. Reconnect abuse handled by SessionManager at connection time
        session = self.session_manager.get_session(player_id)

        # 4. Session locking (prevent race conditions for the same player)
        with session.lock:
            # 1. Prevent duplicate requests
            # 2. Action ID validation
            # 3. Nonce validation
            # 5. Prevent packet tampering
            session.validate_request(payload, signature)

            action_type = payload.get("type")
            if action_type == "play_card":
                self._handle_play_card(player_id, payload)
            else:
                raise SecurityError(f"Unknown action type: {action_type}")

    def _handle_play_card(self, player_id: str, payload: Dict[str, Any]) -> None:
        """
        Validates and executes a play_card action.
        """
        # Parse card data
        card_data = payload.get("card", {})
        suit_name = card_data.get("suit")
        rank_name = card_data.get("rank")

        if not suit_name or not rank_name:
            raise InvalidMoveInjectionError("Missing suit or rank in play_card payload.")

        try:
            suit = Suit[suit_name]
            rank = Rank[rank_name]
            card_to_play = Card(suit, rank)
        except KeyError:
            raise InvalidMoveInjectionError(f"Invalid suit or rank injected: {suit_name}, {rank_name}")

        # 6. Validate card ownership (Engine does this, but we explicitly catch it for anti-cheat)
        player = self.engine.get_player_by_id(player_id)
        if card_to_play not in player.hand:
            # Player tried to play a card they don't own!
            raise InvalidMoveInjectionError(f"Card ownership validation failed. {player_id} does not own {card_to_play}")

        # 7. Detect invalid move injection
        try:
            self.engine.play_card(player_id, card_to_play)
        except ValueError as e:
            # Any ValueError from the engine (e.g., didn't follow suit, not their turn)
            # is treated as a potential invalid move injection attempt if it reached here.
            raise InvalidMoveInjectionError(str(e))
