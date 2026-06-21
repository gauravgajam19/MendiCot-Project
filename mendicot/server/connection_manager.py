import asyncio
import logging
from typing import Dict, List, Optional
from fastapi import WebSocket

from mendicot.server.room import Room
from mendicot.server.schemas import ServerMessage

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections and routes messages to rooms.

    Responsibilities:
      * Track every open WebSocket by player_id
      * Track which room each player is in
      * Route incoming messages to the correct Room
      * Handle CREATE_ROOM / JOIN_ROOM / LEAVE_ROOM / RECONNECT
      * Clean up on disconnect
      * Heartbeat / keep-alive pings
    """

    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.rooms: Dict[str, Room] = {}
        self.player_rooms: Dict[str, str] = {}   # player_id → room_id
        self.heartbeat_task: Optional[asyncio.Task] = None
        self.last_activity: Dict[str, float] = {}
        self.missed_heartbeats: Dict[str, int] = {}
        self.cleanup_tasks: Dict[str, asyncio.Task] = {}
        self._player_locks: Dict[str, asyncio.Lock] = {}

    def _get_player_lock(self, player_id: str) -> asyncio.Lock:
        if player_id not in self._player_locks:
            self._player_locks[player_id] = asyncio.Lock()
        return self._player_locks[player_id]

    # ------------------------------------------------------------------
    #  Connection lifecycle
    # ------------------------------------------------------------------

    async def connect(self, websocket: WebSocket, player_id: str) -> None:
        """Accept an incoming WebSocket and register the player."""
        async with self._get_player_lock(player_id):
            old_ws = self.active_connections.get(player_id)
            if old_ws:
                logger.warning("Duplicate connection detected for %s. Closing old connection.", player_id)
                try:
                    await old_ws.close()
                except Exception:
                    pass

            await websocket.accept()
            self.active_connections[player_id] = websocket
            self.last_activity[player_id] = asyncio.get_event_loop().time()
            self.missed_heartbeats[player_id] = 0
            logger.info("Player %s connected via WebSocket.", player_id)

    async def disconnect(self, player_id: str, websocket: Optional[WebSocket] = None) -> None:
        """Handle a player disconnect: close socket, but keep in room for reconnect."""
        async with self._get_player_lock(player_id):
            # Only remove the websocket if it matches the currently active one (fixes race condition)
            if websocket is None or self.active_connections.get(player_id) == websocket:
                ws = self.active_connections.pop(player_id, None)
                self.last_activity.pop(player_id, None)
                if ws:
                    logger.info("PLAYER REMOVED FROM ACTIVE CONNECTIONS")
                    try:
                        await ws.close()
                    except Exception:
                        pass
                    logger.info("Player %s disconnected.", player_id)
                
                # Keep player in room but mark disconnected
                room_id = self.player_rooms.get(player_id)
                if room_id:
                    room = self.rooms.get(room_id)
                    if room:
                        await room.mark_disconnected(player_id)

    # ------------------------------------------------------------------
    #  Message routing
    # ------------------------------------------------------------------

    async def handle_message(self, player_id: str, action: str,
                             data: Optional[Dict] = None) -> None:
        """Route an incoming client message to the appropriate handler."""

        if action not in ("PONG", "RECONNECT"):
            self.last_activity[player_id] = asyncio.get_event_loop().time()

        if action == "CREATE_ROOM":
            await self._handle_create_room(player_id, data)

        elif action == "JOIN_ROOM":
            await self._handle_join_room(player_id, data)

        elif action == "LEAVE_ROOM":
            await self._handle_leave_room(player_id)

        elif action == "RECONNECT":
            await self._handle_reconnect(player_id, data)

        elif action == "TEAM_SET_NAME":
            room_id = self.player_rooms.get(player_id)
            if not room_id:
                await self._send_error(player_id, "Not in a room.")
                return
            room = self.rooms.get(room_id)
            if not room:
                await self._send_error(player_id, "Room no longer exists.")
                return
            await room.handle_action(player_id, action, data)

        elif action == "PONG":
            pass  # heartbeat response — no action needed

        else:
            # All other actions are forwarded to the player's room.
            room_id = self.player_rooms.get(player_id)
            if not room_id:
                await self._send_error(player_id, "Not in a room.")
                return
            room = self.rooms.get(room_id)
            if not room:
                await self._send_error(player_id, "Room no longer exists.")
                self.player_rooms.pop(player_id, None)
                return
            await room.handle_action(player_id, action, data)

    # ------------------------------------------------------------------
    #  Room operations
    # ------------------------------------------------------------------

    async def _handle_create_room(self, player_id: str,
                                  data: Optional[Dict]) -> None:
        logger.info("[JOIN-TRACE] CREATE_ROOM received from player=%s data=%s", player_id, data)
        room_id = data.get("room_id") if data else None
        if not room_id:
            logger.warning("[JOIN-TRACE] CREATE_ROOM rejected: no room_id from player=%s", player_id)
            await self._send_error(player_id, "room_id is required for CREATE_ROOM.")
            return

        game_mode = data.get("game_mode", 4) if data else 4
        if game_mode not in (4, 6, 8):
            logger.warning("[JOIN-TRACE] CREATE_ROOM rejected: bad game_mode=%s from player=%s", game_mode, player_id)
            await self._send_error(player_id, "game_mode must be 4, 6, or 8.")
            return

        if room_id in self.rooms:
            logger.warning("[JOIN-TRACE] CREATE_ROOM rejected: room=%s already exists (player=%s)", room_id, player_id)
            await self._send_error(player_id, f"Room {room_id} already exists.")
            return

        # Leave current room if any
        await self._leave_current_room(player_id)

        # Create and join
        ws = self.active_connections.get(player_id)
        if not ws:
            logger.error("[JOIN-TRACE] CREATE_ROOM failed: no active WS for player=%s", player_id)
            return

        room = Room(room_id, game_mode=game_mode)
        room.on_destroy = lambda: self.rooms.pop(room_id, None)
        self.rooms[room_id] = room
        success = await room.add_player(player_id, ws)
        if success:
            self.player_rooms[player_id] = room_id
            logger.info("[JOIN-TRACE] CREATE_ROOM success: room=%s player=%s mode=%d. Broadcasting snapshot.", room_id, player_id, game_mode)
        else:
            logger.error("[JOIN-TRACE] CREATE_ROOM failed: add_player returned False for room=%s player=%s", room_id, player_id)

    async def _handle_join_room(self, player_id: str,
                                data: Optional[Dict]) -> None:
        logger.info("[JOIN-TRACE] JOIN_ROOM received from player=%s data=%s", player_id, data)
        room_id = data.get("room_id") if data else None
        if not room_id:
            logger.warning("[JOIN-TRACE] JOIN_ROOM rejected: no room_id from player=%s", player_id)
            await self._send_error(player_id, "room_id is required for JOIN_ROOM.")
            return

        if room_id not in self.rooms:
            logger.warning("[JOIN-TRACE] JOIN_ROOM rejected: room=%s does not exist (player=%s). Known rooms: %s", room_id, player_id, list(self.rooms.keys()))
            await self._send_error(player_id, f"Room {room_id} does not exist.")
            return

        # Leave current room if any
        await self._leave_current_room(player_id)

        ws = self.active_connections.get(player_id)
        if not ws:
            logger.error("[JOIN-TRACE] JOIN_ROOM failed: no active WS for player=%s", player_id)
            return

        room = self.rooms[room_id]
        success = await room.add_player(player_id, ws)
        if success:
            self.player_rooms[player_id] = room_id
            logger.info("[JOIN-TRACE] JOIN_ROOM success: player=%s joined room=%s (%d/%d). Broadcasting snapshot.", player_id, room_id, len(room.player_order), room.game_mode)
        else:
            logger.warning("[JOIN-TRACE] JOIN_ROOM failed: add_player returned False for player=%s room=%s (room full?)", player_id, room_id)

    async def _handle_leave_room(self, player_id: str) -> None:
        await self._leave_current_room(player_id)

    async def _handle_reconnect(self, player_id: str,
                                data: Optional[Dict]) -> None:
        """Reconnect to a room the player was previously in."""
        logger.info("[RECONNECT ATTEMPT] Player %s attempting to reconnect. Data: %s", player_id, data)
        room_id = data.get("room_id") if data else None
        if not room_id:
            logger.warning("[RECONNECT FAILED] Player %s provided no room_id.", player_id)
            await self._send_error(player_id, "room_id is required for RECONNECT.")
            return

        room = self.rooms.get(room_id)
        if not room:
            logger.warning("[RECONNECT FAILED] Player %s attempted to join non-existent room %s.", player_id, room_id)
            await self._send_error(player_id, f"Room {room_id} no longer exists.")
            return

        ws = self.active_connections.get(player_id)
        if not ws:
            logger.warning("[RECONNECT FAILED] Player %s has no active websocket.", player_id)
            return

        success = await room.reconnect_player(player_id, ws)
        if success:
            self.player_rooms[player_id] = room_id
            logger.info("[RECONNECT SUCCESS] Player %s reconnected to room %s.", player_id, room_id)
        else:
            logger.warning("[RECONNECT FAILED] Player %s is not a member of room %s.", player_id, room_id)
            await self._send_error(player_id, f"You are not a member of room {room_id}.")

    async def _leave_current_room(self, player_id: str) -> None:
        """Leave the current room (if any)."""
        room_id = self.player_rooms.pop(player_id, None)
        if room_id:
            room = self.rooms.get(room_id)
            if room:
                await room.remove_player(player_id)
                if room.is_empty:
                    del self.rooms[room_id]
                    logger.info("Room %s destroyed (empty).", room_id)

    # ------------------------------------------------------------------
    #  Error helper
    # ------------------------------------------------------------------

    async def _send_error(self, player_id: str, error_msg: str) -> None:
        ws = self.active_connections.get(player_id)
        if ws:
            try:
                msg = ServerMessage(action="ERROR", error=error_msg)
                await ws.send_json(msg.dict(exclude_none=True))
            except Exception:
                pass

    # ------------------------------------------------------------------
    #  Heartbeat
    # ------------------------------------------------------------------

    async def _heartbeat_loop(self) -> None:
        while True:
            await asyncio.sleep(10)
            now = asyncio.get_event_loop().time()
            dead: List[tuple[str, WebSocket]] = []
            timeout: List[tuple[str, WebSocket]] = []
            
            for player_id, ws in self.active_connections.items():
                try:
                    await ws.send_json(
                        ServerMessage(action="PING").dict(exclude_none=True)
                    )
                except Exception:
                    dead.append((player_id, ws))
                    continue

                last_time = self.last_activity.get(player_id, now)
                # If last activity is older than 15s, they missed the response to the previous PING
                if now - last_time > 15.0:
                    count = self.missed_heartbeats.get(player_id, 0) + 1
                    self.missed_heartbeats[player_id] = count
                    if count >= 3:
                        logger.info("[PLAYER HEARTBEAT TIMEOUT] %s", player_id)
                        timeout.append((player_id, ws))
                    else:
                        logger.info("[HEARTBEAT MISSED %d] %s", count, player_id)
                else:
                    self.missed_heartbeats[player_id] = 0

            for pid, ws in timeout:
                await self.disconnect(pid, ws)

            for pid, ws in dead:
                await self.disconnect(pid, ws)

    def start_heartbeat(self) -> None:
        if self.heartbeat_task is None:
            self.heartbeat_task = asyncio.create_task(self._heartbeat_loop())
