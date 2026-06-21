import logging
from typing import Any, Dict
from mendicot.core.game.engine import GameEngine
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card
from mendicot.core.game.team import Team
from mendicot.core.game.trick import Trick

def serialize_card(card: Card) -> Dict[str, str]:
    return {
        "suit": card.suit.name,
        "rank": card.rank.name,
        "display": str(card)
    }

def serialize_player(player: Player, hide_hand: bool = False) -> Dict[str, Any]:
    return {
        "player_id": player.player_id,
        "name": player.name,
        "team_id": player.team_id,
        "hand": [] if hide_hand else [serialize_card(c) for c in player.hand],
        "hand_size": len(player.hand)
    }

def serialize_team(team: Team) -> Dict[str, Any]:
    return {
        "team_id": team.team_id,
        "name": team.name,
        "players": [p.player_id for p in team.players],
        "tricks_won": team.tricks_won,
        "mendicots_won": team.mendicots_won,
        "collected_mendi_cards": [serialize_card(c) for c in team.collected_mendi_cards]
    }

def serialize_trick(trick: Trick) -> Dict[str, Any]:
    winner = trick.get_winner()
    return {
        "lead_player": trick.lead_player.player_id if trick.lead_player else None,
        "lead_suit": trick.lead_suit.name if trick.lead_suit else None,
        "cards_played": [{"player_id": p.player_id, "card": serialize_card(c)} for p, c in trick.cards_played],
        "winner": winner.player_id if winner else None
    }

def serialize_game_state(engine: GameEngine, current_player_id: str) -> Dict[str, Any]:
    """
    Serializes the entire game state. Hides hands of other players.
    """
    return {
        "state": engine.state.name,
        "players": [serialize_player(p, hide_hand=(p.player_id != current_player_id)) for p in engine.players],
        "teams": [serialize_team(t) for t in engine.teams],
        "current_turn_index": engine.current_turn_index,
        "current_turn_player_id": engine.players[engine.current_turn_index].player_id if engine.players else None,
        "trump_suit": engine.trump_suit.name if engine.trump_suit else None,
        "current_trick": serialize_trick(engine.current_trick) if engine.current_trick else None,
        "winning_team": engine.winning_team.team_id if engine.winning_team else None
    }


def serialize_room_snapshot(room, current_player_id: str) -> Dict[str, Any]:
    """Builds the complete, authoritative room snapshot for a specific player.

    This is the ONLY state the frontend receives.  It contains everything
    needed to render the full UI: room metadata, player list, and game state.
    """
    logging.info("[LIVE MENDI TRACKER BROADCAST] Serializing room snapshot with mendi tracker data")
    snapshot = {
        "room_id": room.room_id,
        "game_mode": room.game_mode,
        "players": list(room.player_order),
        "player_count": len(room.player_order),
        "max_players": room.game_mode,
        "host_id": getattr(room, "host_id", None),
        "team_assignments": getattr(room, "team_assignments", {}),
        "team_names": getattr(room, "team_names", {"team_a": "Team A", "team_b": "Team B"}),
        "team_names_finalized": getattr(room, "team_names_finalized", {"team_a": False, "team_b": False}),
        "player_status": {p: (p in room.connections) for p in room.player_order},
        "status": "playing" if room.engine else "waiting",
    }
    if room.engine:
        snapshot["game_state"] = serialize_game_state(room.engine, current_player_id)
    return snapshot

