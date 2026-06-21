import asyncio
import logging
from typing import Dict, Any, Optional, List
from fastapi import WebSocket

from mendicot.core.game.engine import GameEngine
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank
from mendicot.server.schemas import ServerMessage
from mendicot.server.serializers import serialize_room_snapshot
from mendicot.db.cache import save_room_state, save_game_state, delete_room_state, save_team_assignments, delete_team_assignments

logger = logging.getLogger(__name__)


class Room:
    """Server-authoritative room.

    Every piece of room / game state lives here.  The frontend is a dumb
    renderer that replaces its entire state with the ROOM_SNAPSHOT this
    class broadcasts after every mutation.

    Concurrency safety is provided by ``self._lock`` — an asyncio.Lock
    that serialises all mutations so no two coroutines can interleave
    state changes.
    """

    def __init__(self, room_id: str, game_mode: int = 4, host_id: Optional[str] = None):
        if game_mode not in (4, 6, 8):
            raise ValueError(f"game_mode must be 4, 6, or 8, got {game_mode}")

        self.room_id: str = room_id
        self.game_mode: int = game_mode
        self.player_order: List[str] = []          # ordered list — source of truth
        self.connections: Dict[str, WebSocket] = {} # player_id → websocket
        self.engine: Optional[GameEngine] = None
        self.host_id: Optional[str] = host_id
        self.team_assignments: Dict[str, str] = {}
        self.team_names: Dict[str, str] = {"team_a": "Team A", "team_b": "Team B"}
        self.team_names_finalized: Dict[str, bool] = {"team_a": False, "team_b": False}
        self.on_destroy = None
        self._cleanup_task: Optional[asyncio.Task] = None
        self._abandon_tasks: Dict[str, asyncio.Task] = {}
        self._lock = asyncio.Lock()
        print(f"DEBUG New Room() object created! room_id={room_id}, memory id={id(self)}")
        logger.info("room created: %s", self.room_id)

    # ------------------------------------------------------------------
    #  Snapshot helpers
    # ------------------------------------------------------------------

    def _build_snapshot(self, current_player_id: str) -> Dict[str, Any]:
        """Build a per-player ROOM_SNAPSHOT payload."""
        import json
        print(f"DEBUG Before building snapshot: room_id={self.room_id}, players={self.player_order}")
        snapshot = serialize_room_snapshot(self, current_player_id)
        print(f"DEBUG After snapshot built: {json.dumps(snapshot)}")
        return snapshot

    async def _broadcast_snapshot(self) -> None:
        """Send a ROOM_SNAPSHOT to every connected client.

        Each client receives a snapshot customised for them (e.g. only
        their own hand is visible).
        """
        import json
        logger.info("[SENDING GAME STATE]")
        if hasattr(self, "team_names"):
            logger.info("team_a_name = %s", self.team_names.get("team_a"))
            logger.info("team_b_name = %s", self.team_names.get("team_b"))
        dead: List[str] = []
        for player_id, ws in self.connections.items():
            snapshot = self._build_snapshot(player_id)
            msg = ServerMessage(action="ROOM_SNAPSHOT", data=snapshot)
            payload = msg.dict(exclude_none=True)
            print(f"DEBUG Sending snapshot to player {player_id}")
            print(f"DEBUG Room object memory id = {id(self)}")
            print(f"DEBUG Sending to {player_id}:\n{json.dumps(payload)}")
            try:
                await ws.send_json(payload)
            except Exception as exc:
                logger.error("Error sending snapshot to %s: %s", player_id, exc)
                dead.append(player_id)

        # Clean up dead connections *without* re-entering the lock.
        for pid in dead:
            self._remove_connection(pid)

        # Backup to Redis (fire-and-forget style, errors logged).
        try:
            await save_room_state(self.room_id, {
                "room_id": self.room_id,
                "game_mode": self.game_mode,
                "players": list(self.player_order),
                "host_id": self.host_id,
                "team_names": getattr(self, "team_names", {"team_a": "Team A", "team_b": "Team B"}),
                "team_names_finalized": getattr(self, "team_names_finalized", {"team_a": False, "team_b": False}),
            })
            logger.info("REDIS STATE UPDATED")
        except Exception as exc:
            logger.error("Redis backup failed for room %s: %s", self.room_id, exc)

    async def _send_snapshot_to(self, player_id: str) -> None:
        """Send a snapshot to a single player."""
        ws = self.connections.get(player_id)
        if not ws:
            return
        import json
        snapshot = self._build_snapshot(player_id)
        msg = ServerMessage(action="ROOM_SNAPSHOT", data=snapshot)
        payload = msg.dict(exclude_none=True)
        print(f"DEBUG Sending snapshot to player {player_id}")
        print(f"DEBUG Room object memory id = {id(self)}")
        print(f"DEBUG Sending to {player_id}:\n{json.dumps(payload)}")
        try:
            await ws.send_json(payload)
        except Exception as exc:
            logger.error("Error sending snapshot to %s: %s", player_id, exc)
            self._remove_connection(player_id)

    # ------------------------------------------------------------------
    #  Connection bookkeeping (no lock required — called under lock)
    # ------------------------------------------------------------------

    def _remove_connection(self, player_id: str) -> None:
        """Remove a connection without broadcasting (caller handles that)."""
        self.connections.pop(player_id, None)

    # ------------------------------------------------------------------
    #  Public mutations — all acquire the lock
    # ------------------------------------------------------------------

    async def add_player(self, player_id: str, websocket: WebSocket) -> bool:
        """Add a player to the room.  Returns True on success."""
        async with self._lock:
            if player_id in self.connections:
                # Reconnect: replace the websocket reference.
                if self._cleanup_task:
                    self._cleanup_task.cancel()
                    self._cleanup_task = None
                    logger.info("[ROOM CLEANUP CANCELLED]")

                self.connections[player_id] = websocket
                logger.info("[PLAYER RECONNECTED SUCCESSFULLY] %s", player_id)
                if player_id == self.host_id:
                    logger.info("[HOST RECONNECTED] %s", player_id)
                
                await self._broadcast_snapshot()
                return True

            if len(self.player_order) >= self.game_mode:
                await self._send_error(player_id, websocket, "Room is full")
                return False

            # Add player to ordered list AND connection map atomically.
            self.player_order.append(player_id)
            self.connections[player_id] = websocket
            
            # Auto-assign team if new
            if player_id not in self.team_assignments:
                team_a_count = sum(1 for t in self.team_assignments.values() if t == "team_a")
                team_b_count = sum(1 for t in self.team_assignments.values() if t == "team_b")
                self.team_assignments[player_id] = "team_a" if team_a_count <= team_b_count else "team_b"
                logger.info("player joined room: %s in room %s, assigned to %s", player_id, self.room_id, self.team_assignments[player_id])
                # Save to redis
                asyncio.create_task(save_team_assignments(self.room_id, self.team_assignments))
            
            # Assign host if none exists
            if self.host_id is None:
                self.host_id = player_id
                logger.info("host assigned: %s for room %s", player_id, self.room_id)

            logger.info("Player %s joined room %s (%d/%d)",
                        player_id, self.room_id,
                        len(self.player_order), self.game_mode)

            # Broadcast updated state to ALL players (including the new one).
            await self._broadcast_snapshot()
            return True

    async def remove_player(self, player_id: str) -> None:
        """Remove a player from the room and broadcast."""
        async with self._lock:
            if player_id not in self.connections and player_id not in self.player_order:
                return

            self._remove_connection(player_id)
            if player_id in self.player_order:
                self.player_order.remove(player_id)

            logger.info("Player %s left room %s", player_id, self.room_id)

            if player_id == self.host_id:
                if self.player_order:
                    self.host_id = self.player_order[0]
                    logger.info("host assigned: %s for room %s (reassignment)", self.host_id, self.room_id)
                else:
                    self.host_id = None

            if player_id in self.team_assignments:
                del self.team_assignments[player_id]
                logger.info("team assignment removed for %s in room %s", player_id, self.room_id)
                asyncio.create_task(save_team_assignments(self.room_id, self.team_assignments))

            if self.connections:
                await self._broadcast_snapshot()
            else:
                # Room is empty — clean up Redis backup.
                try:
                    await delete_room_state(self.room_id)
                    await delete_team_assignments(self.room_id)
                except Exception as exc:
                    logger.error("Redis cleanup failed for room %s: %s", self.room_id, exc)

    async def reconnect_player(self, player_id: str, websocket: WebSocket) -> bool:
        """Re-associate a websocket for a player already in the room."""
        async with self._lock:
            if player_id not in self.player_order:
                return False
                
            if player_id in self._abandon_tasks:
                self._abandon_tasks[player_id].cancel()
                del self._abandon_tasks[player_id]
                logger.info("[ABANDON TASK CANCELLED] %s reconnected.", player_id)

            if self._cleanup_task:
                self._cleanup_task.cancel()
                self._cleanup_task = None
                logger.info("[ROOM CLEANUP CANCELLED]")

            self.connections[player_id] = websocket
            logger.info("[PLAYER RECONNECTED SUCCESSFULLY] %s", player_id)
            if player_id == self.host_id:
                logger.info("[HOST RECONNECTED] %s", player_id)
                
            await self._broadcast_snapshot()
            return True

    async def mark_disconnected(self, player_id: str) -> None:
        """Handle a temporary disconnect while keeping the player in the room."""
        async with self._lock:
            if player_id in self.connections:
                self.connections.pop(player_id, None)
                logger.info("[PLAYER MARKED DISCONNECTED] %s", player_id)

                if player_id == self.host_id:
                    logger.info("[HOST TEMPORARILY DISCONNECTED] %s", player_id)

                # Start 5 minute abandoned session cleanup timer
                if player_id in self._abandon_tasks:
                    self._abandon_tasks[player_id].cancel()
                self._abandon_tasks[player_id] = asyncio.create_task(self._abandon_player_cleanup(player_id))
                logger.info("[ABANDON TASK STARTED] 5 min timer for %s", player_id)

                await self._broadcast_snapshot()

                if not self.connections:
                    logger.info("[ROOM CLEANUP STARTED]")
                    self._cleanup_task = asyncio.create_task(self._room_cleanup())

    async def _abandon_player_cleanup(self, player_id: str) -> None:
        """Wait for timeout, then permanently remove player if they haven't reconnected."""
        try:
            await asyncio.sleep(300) # 5 minutes
            
            # Check if still disconnected
            async with self._lock:
                if player_id in self.connections:
                    return # Player reconnected, but task wasn't cancelled properly? Just ignore.
                    
            logger.info("[PLAYER PERMANENTLY ABANDONED] Removing ghost player %s from room %s", player_id, self.room_id)
            await self.remove_player(player_id)
            
        except asyncio.CancelledError:
            pass

    async def _room_cleanup(self) -> None:
        await asyncio.sleep(60)
        async with self._lock:
            if not self.connections:
                if self.on_destroy:
                    self.on_destroy()
                try:
                    await delete_room_state(self.room_id)
                    await delete_team_assignments(self.room_id)
                except Exception as exc:
                    logger.error("Redis cleanup failed for room %s: %s", self.room_id, exc)
                logger.info("[ROOM DESTROYED AFTER TIMEOUT] %s", self.room_id)

    async def handle_action(self, player_id: str, action: str, data: Optional[Dict[str, Any]]) -> None:
        """Handle a game action from a player."""
        async with self._lock:
            if action == "START_GAME":
                await self._handle_start_game(player_id)
            elif action == "PLAY_CARD":
                await self._handle_play_card(player_id, data)
            elif action == "SWITCH_TEAM":
                await self._handle_switch_team(player_id, data)
            elif action == "TEAM_SET_NAME":
                await self._handle_set_team_name(player_id, data)
            else:
                await self._send_error_by_id(player_id, f"Unknown action: {action}")

    # ------------------------------------------------------------------
    #  Game action handlers (called under lock)
    # ------------------------------------------------------------------

    async def _handle_switch_team(self, player_id: str, data: Optional[Dict[str, Any]]) -> None:
        logger.info(f"Team switch request received from {player_id} in room {self.room_id} with data {data}")
        if self.engine:
            await self._send_error_by_id(player_id, "Cannot switch teams after game started.")
            return

        if not data or "target_team" not in data:
            await self._send_error_by_id(player_id, "target_team is required.")
            return

        target_team = data["target_team"]
        if target_team not in ("team_a", "team_b"):
            await self._send_error_by_id(player_id, "Invalid team.")
            return

        current_team = self.team_assignments.get(player_id)
        if current_team == target_team:
            return

        # Check capacity
        target_team_count = sum(1 for t in self.team_assignments.values() if t == target_team)
        max_per_team = self.game_mode // 2
        if target_team_count >= max_per_team:
            logger.warning("invalid team switch: %s tried to join %s in room %s: team full", player_id, target_team, self.room_id)
            await self._send_error_by_id(player_id, f"{target_team} is full.")
            return

        self.team_assignments[player_id] = target_team
        logger.info("player switched team: %s from %s to %s in room %s", player_id, current_team, target_team, self.room_id)
        
        asyncio.create_task(save_team_assignments(self.room_id, self.team_assignments))
        await self._broadcast_snapshot()

    async def _handle_set_team_name(self, player_id: str, data: Optional[Dict[str, Any]]) -> None:
        logger.info(f"TEAM NAME REQUEST RECEIVED from {player_id} in room {self.room_id} with data {data}")
        
        if not data or "team" not in data or "team_name" not in data:
            await self._send_error_by_id(player_id, "team and team_name are required.")
            return

        team = data["team"]
        team_name = data["team_name"]

        if team not in ("team_a", "team_b"):
            await self._send_error_by_id(player_id, "Invalid team.")
            return

        if self.team_assignments.get(player_id) != team:
            await self._send_error_by_id(player_id, "You can only edit your own team's name.")
            return

        if not isinstance(team_name, str) or not team_name.strip():
            await self._send_error_by_id(player_id, "Team name cannot be empty.")
            return

        team_name = team_name.strip()
        if len(team_name) > 20:
            await self._send_error_by_id(player_id, "Team name must be 20 characters or less.")
            return

        # Strip unsafe characters
        import re
        team_name = re.sub(r'[^\w\s-]', '', team_name).strip()
        if not team_name:
            await self._send_error_by_id(player_id, "Team name contains invalid characters.")
            return

        logger.info("TEAM NAME VALIDATED")

        if not hasattr(self, "team_names"):
            self.team_names = {"team_a": "Team A", "team_b": "Team B"}
        if not hasattr(self, "team_names_finalized"):
            self.team_names_finalized = {"team_a": False, "team_b": False}

        self.team_names[team] = team_name
        self.team_names_finalized[team] = True
        logger.info("[TEAM NAME UPDATED]")
        logger.info("%s = %s", team, team_name)

        # Save to DB asynchronously
        asyncio.create_task(self._persist_team_names())

        # Sync to Redis by calling _broadcast_snapshot
        await self._broadcast_snapshot()
        
        # Broadcast custom message
        logger.info("BROADCAST SENT TO PLAYERS")
        msg = ServerMessage(action="TEAM_NAME_UPDATED", data={
            "team_a_name": self.team_names["team_a"],
            "team_b_name": self.team_names["team_b"]
        })
        payload = msg.dict(exclude_none=True)
        for pid, ws in self.connections.items():
            try:
                await ws.send_json(payload)
            except Exception:
                pass
        
        logger.info(f"Player {player_id} changed {team} name to {team_name}")

    async def _persist_team_names(self) -> None:
        try:
            from mendicot.db.postgres import AsyncSessionLocal
            from mendicot.db.crud import update_team_names
            async with AsyncSessionLocal() as session:
                await update_team_names(session, self.room_id, self.team_names["team_a"], self.team_names["team_b"])
            logger.info("DATABASE UPDATED")
        except Exception as exc:
            logger.error("Failed to update team names in DB: %s", exc)

    async def _handle_start_game(self, player_id: str) -> None:
        if self.host_id and player_id != self.host_id:
            logger.warning("unauthorized player attempted game start: %s in room %s", player_id, self.room_id)
            await self._send_error_by_id(player_id, "Only the room host can start the game.")
            return

        logger.info("host requested game start: %s in room %s", player_id, self.room_id)
        logger.info("[GAME STARTING]")
        if hasattr(self, "team_names"):
            logger.info("Team A Name = %s", self.team_names.get("team_a"))
            logger.info("Team B Name = %s", self.team_names.get("team_b"))

        if self.engine:
            await self._send_error_by_id(player_id, "Game already started.")
            return

        if len(self.player_order) != self.game_mode:
            await self._send_error_by_id(
                player_id,
                f"Need exactly {self.game_mode} players to start. Currently {len(self.player_order)}.")
            return

        # Validate team balance
        team_a_count = sum(1 for t in self.team_assignments.values() if t == "team_a")
        team_b_count = sum(1 for t in self.team_assignments.values() if t == "team_b")
        if team_a_count != team_b_count:
            logger.warning("game start blocked: invalid team configuration in room %s", self.room_id)
            await self._send_error_by_id(player_id, "Teams must be balanced to start.")
            return
            
        if not getattr(self, "team_names_finalized", {}).get("team_a") or not getattr(self, "team_names_finalized", {}).get("team_b"):
            logger.warning("game start blocked: team names not finalized in room %s", self.room_id)
            await self._send_error_by_id(player_id, "Both teams must finalize names before starting.")
            return

        logger.info("team assignment validated for room %s: %s", self.room_id, self.team_assignments)

        players = [Player(pid, f"Player {pid}") for pid in self.player_order]
        # Assign chosen teams
        for player in players:
            player.team_id = self.team_assignments.get(player.player_id)

        try:
            self.engine = GameEngine(players, team_names=getattr(self, "team_names", None))
            self.engine.start_game()
            logger.info("[GAME STATE CREATED]")
            if hasattr(self, "team_names"):
                logger.info("team_a_name = %s", self.team_names.get("team_a"))
                logger.info("team_b_name = %s", self.team_names.get("team_b"))
            logger.info("game started successfully in room %s", self.room_id)
            await self._broadcast_snapshot()
        except Exception as exc:
            self.engine = None
            logger.error("Failed to start game in room %s: %s", self.room_id, exc)
            await self._send_error_by_id(player_id, str(exc))

    async def _handle_play_card(self, player_id: str, data: Optional[Dict[str, Any]]) -> None:
        if not self.engine:
            await self._send_error_by_id(player_id, "Game has not started.")
            return

        if not data:
            await self._send_error_by_id(player_id, "Card data is required.")
            return

        try:
            suit_str = data.get("suit")
            rank_str = data.get("rank")
            if not suit_str or not rank_str:
                raise ValueError("Card 'suit' and 'rank' are required.")

            suit = Suit[suit_str.upper()]
            rank = Rank[rank_str.upper()]
            card = Card(suit=suit, rank=rank)

            self.engine.play_card(player_id, card)
            await self._broadcast_snapshot()
        except KeyError as exc:
            await self._send_error_by_id(player_id, f"Invalid suit or rank: {exc}")
        except Exception as exc:
            await self._send_error_by_id(player_id, str(exc))

    # ------------------------------------------------------------------
    #  Error helpers
    # ------------------------------------------------------------------

    @staticmethod
    async def _send_error(player_id: str, websocket: WebSocket, error_msg: str) -> None:
        try:
            msg = ServerMessage(action="ERROR", error=error_msg)
            await websocket.send_json(msg.dict(exclude_none=True))
        except Exception:
            logger.error("Failed to send error to %s", player_id)

    async def _send_error_by_id(self, player_id: str, error_msg: str) -> None:
        ws = self.connections.get(player_id)
        if ws:
            await self._send_error(player_id, ws, error_msg)

    # ------------------------------------------------------------------
    #  Introspection
    # ------------------------------------------------------------------

    @property
    def is_empty(self) -> bool:
        return len(self.player_order) == 0
