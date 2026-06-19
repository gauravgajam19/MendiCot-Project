import pytest
from fastapi.testclient import TestClient
from mendicot.server.main import app, manager
from mendicot.server.schemas import ServerMessage

@pytest.fixture(autouse=True)
def reset_manager():
    """Resets the connection manager state before each test to ensure isolation."""
    manager.active_connections.clear()
    manager.rooms.clear()
    manager.player_rooms.clear()
    if manager.heartbeat_task:
        manager.heartbeat_task.cancel()
        manager.heartbeat_task = None
    yield


# ---------------------------------------------------------------------------
#  Helper: create a room and have N players join, returning websockets + snapshots
# ---------------------------------------------------------------------------

def _create_room_with_players(client, room_id, player_ids, game_mode=4):
    """Creates a room with the first player and joins the rest.

    Returns a list of (websocket, last_snapshot_data) tuples in player order.
    The caller is responsible for closing websockets.
    """
    websockets = []
    for pid in player_ids:
        ws = client.websocket_connect(f"/ws/{pid}")
        websockets.append(ws)

    # First player creates the room
    websockets[0].send_json({
        "action": "CREATE_ROOM",
        "room_id": room_id,
        "data": {"game_mode": game_mode}
    })
    snap = websockets[0].receive_json()
    assert snap["action"] == "ROOM_SNAPSHOT"

    # Remaining players join
    for i in range(1, len(player_ids)):
        websockets[i].send_json({"action": "JOIN_ROOM", "room_id": room_id})
        # All connected players (0..i) receive the updated snapshot
        for j in range(i + 1):
            snap = websockets[j].receive_json()
            assert snap["action"] == "ROOM_SNAPSHOT"
            assert snap["data"]["player_count"] == i + 1

    return websockets


def test_room_creation():
    """Test 1: Verify room creation upon CREATE_ROOM."""
    client = TestClient(app)
    room_id = "test_room_create"
    player_id = "player1"

    with client.websocket_connect(f"/ws/{player_id}") as ws:
        ws.send_json({
            "action": "CREATE_ROOM",
            "room_id": room_id,
            "data": {"game_mode": 4}
        })

        resp = ws.receive_json()
        assert resp["action"] == "ROOM_SNAPSHOT"
        assert resp["data"]["room_id"] == room_id
        assert resp["data"]["players"] == [player_id]
        assert resp["data"]["player_count"] == 1
        assert resp["data"]["max_players"] == 4
        assert resp["data"]["status"] == "waiting"

        # Verify backend manager has the room
        assert room_id in manager.rooms
        room = manager.rooms[room_id]
        assert room.room_id == room_id
        assert player_id in room.connections
        assert player_id in room.player_order
        assert manager.player_rooms[player_id] == room_id


def test_player_joining_room():
    """Test 2: Verify players joining room, snapshot broadcasts, and room-full limit."""
    client = TestClient(app)
    room_id = "test_room_join"

    with client.websocket_connect("/ws/p1") as ws1, \
         client.websocket_connect("/ws/p2") as ws2, \
         client.websocket_connect("/ws/p3") as ws3, \
         client.websocket_connect("/ws/p4") as ws4:

        # Player 1 creates room
        ws1.send_json({"action": "CREATE_ROOM", "room_id": room_id, "data": {"game_mode": 4}})
        snap = ws1.receive_json()
        assert snap["data"]["players"] == ["p1"]

        # Player 2 joins — both get snapshot
        ws2.send_json({"action": "JOIN_ROOM", "room_id": room_id})
        for ws in [ws1, ws2]:
            snap = ws.receive_json()
            assert snap["data"]["players"] == ["p1", "p2"]

        # Player 3 joins
        ws3.send_json({"action": "JOIN_ROOM", "room_id": room_id})
        for ws in [ws1, ws2, ws3]:
            snap = ws.receive_json()
            assert snap["data"]["players"] == ["p1", "p2", "p3"]

        # Player 4 joins
        ws4.send_json({"action": "JOIN_ROOM", "room_id": room_id})
        for ws in [ws1, ws2, ws3, ws4]:
            snap = ws.receive_json()
            assert snap["data"]["players"] == ["p1", "p2", "p3", "p4"]

        # Verify Room has exactly 4 players
        assert len(manager.rooms[room_id].player_order) == 4

        # 5th player attempts to join
        with client.websocket_connect("/ws/p5") as ws5:
            ws5.send_json({"action": "JOIN_ROOM", "room_id": room_id})
            err_msg = ws5.receive_json()
            assert err_msg["action"] == "ERROR"
            assert "Room is full" in err_msg["error"]

            assert "p5" not in manager.player_rooms
            assert "p5" not in manager.rooms[room_id].player_order


def test_player_leaving_room():
    """Test 3: Verify players leaving room via action and room cleanup."""
    client = TestClient(app)
    room_id = "test_room_leave"

    ws1 = client.websocket_connect("/ws/p1")
    ws2 = client.websocket_connect("/ws/p2")

    # p1 creates room
    ws1.send_json({"action": "CREATE_ROOM", "room_id": room_id, "data": {"game_mode": 4}})
    ws1.receive_json()  # snapshot

    # p2 joins
    ws2.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    ws1.receive_json()  # snapshot
    ws2.receive_json()  # snapshot

    # Player 2 leaves room via LEAVE_ROOM action
    ws2.send_json({"action": "LEAVE_ROOM"})

    # Player 1 should receive updated ROOM_SNAPSHOT without p2
    msg = ws1.receive_json()
    assert msg["action"] == "ROOM_SNAPSHOT"
    assert "p2" not in msg["data"]["players"]
    assert msg["data"]["player_count"] == 1

    # Verify state
    assert "p2" not in manager.player_rooms
    assert "p2" not in manager.rooms[room_id].player_order

    # Close connections
    ws2.close()
    ws1.close()

    # Once all players are gone, the room must be deleted
    import time
    for _ in range(20):
        if room_id not in manager.rooms:
            break
        time.sleep(0.05)
    assert room_id not in manager.rooms


def test_player_disconnect_cleanup():
    """Test 3 (disconnection): Verify cleanup and notifications on unexpected WebSocket disconnection."""
    client = TestClient(app)
    room_id = "test_room_disconnect"

    ws1 = client.websocket_connect("/ws/p1")
    ws2 = client.websocket_connect("/ws/p2")

    ws1.send_json({"action": "CREATE_ROOM", "room_id": room_id, "data": {"game_mode": 4}})
    ws1.receive_json()  # snapshot

    ws2.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    ws1.receive_json()  # snapshot
    ws2.receive_json()  # snapshot

    # Disconnect p2 (close client socket)
    ws2.close()

    # Player 1 should receive updated ROOM_SNAPSHOT showing p2's connection status change
    # Wait, the snapshot doesn't track connection status. It just broadcasts.
    # Actually, we no longer broadcast on disconnect since they are kept in the room!
    # So we don't expect a ROOM_SNAPSHOT here.
    
    # Wait for the async disconnect task to run
    import time
    for _ in range(20):
        if "p2" not in manager.active_connections:
            break
        time.sleep(0.05)
    
    assert "p2" not in manager.active_connections
    assert manager.player_rooms.get("p2") == room_id  # Kept in room!

    ws1.close()
    
    # Wait for room to be destroyed
    for _ in range(20):
        if room_id not in manager.rooms:
            break
        time.sleep(0.05)
    
    # Now ALL players (p1, p2) are disconnected, so room should be destroyed
    assert room_id not in manager.rooms


def test_state_synchronization():
    """Test 5: Verify game state synchronization and hand secrecy."""
    client = TestClient(app)
    room_id = "test_sync_room"

    ws1 = client.websocket_connect("/ws/p1")
    ws2 = client.websocket_connect("/ws/p2")
    ws3 = client.websocket_connect("/ws/p3")
    ws4 = client.websocket_connect("/ws/p4")
    players_ws = [(ws1, "p1"), (ws2, "p2"), (ws3, "p3"), (ws4, "p4")]

    # Create room and join all 4
    ws1.send_json({"action": "CREATE_ROOM", "room_id": room_id, "data": {"game_mode": 4}})
    ws1.receive_json()

    ws2.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    ws1.receive_json()
    ws2.receive_json()

    ws3.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    ws1.receive_json()
    ws2.receive_json()
    ws3.receive_json()

    ws4.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    ws1.receive_json()
    ws2.receive_json()
    ws3.receive_json()
    ws4.receive_json()

    # Start the game
    ws1.send_json({"action": "START_GAME"})

    player_map = {}
    for ws, pid in players_ws:
        snap = ws.receive_json()
        assert snap["action"] == "ROOM_SNAPSHOT"
        assert snap["data"]["status"] == "playing"

        state = snap["data"]["game_state"]
        assert state["state"] == "PLAYING"

        # Verify hand secrecy
        for p_info in state["players"]:
            if p_info["player_id"] == pid:
                assert len(p_info["hand"]) == 13
                assert p_info["hand_size"] == 13
                player_map[pid] = {
                    "ws": ws,
                    "hand": p_info["hand"],
                    "current_turn_player_id": state["current_turn_player_id"]
                }
            else:
                assert len(p_info["hand"]) == 0
                assert p_info["hand_size"] == 13

    # Play a card
    turn_pid = player_map["p1"]["current_turn_player_id"]
    card_to_play = player_map[turn_pid]["hand"][0]

    player_map[turn_pid]["ws"].send_json({
        "action": "PLAY_CARD",
        "data": {
            "suit": card_to_play["suit"],
            "rank": card_to_play["rank"]
        }
    })

    # All players receive updated ROOM_SNAPSHOT
    for ws, pid in players_ws:
        updated = ws.receive_json()
        assert updated["action"] == "ROOM_SNAPSHOT"
        game_state = updated["data"]["game_state"]
        trick = game_state["current_trick"]
        assert trick is not None
        assert len(trick["cards_played"]) == 1
        assert trick["cards_played"][0]["player_id"] == turn_pid
        assert trick["cards_played"][0]["card"]["suit"] == card_to_play["suit"]
        assert trick["cards_played"][0]["card"]["rank"] == card_to_play["rank"]

    for ws, _ in players_ws:
        ws.close()


def test_all_clients_see_identical_room_state():
    """Test: Every client receives exactly the same player list in every snapshot."""
    client = TestClient(app)
    room_id = "test_identical_state"

    ws1 = client.websocket_connect("/ws/p1")
    ws2 = client.websocket_connect("/ws/p2")
    ws3 = client.websocket_connect("/ws/p3")

    ws1.send_json({"action": "CREATE_ROOM", "room_id": room_id, "data": {"game_mode": 4}})
    snap1 = ws1.receive_json()
    assert snap1["data"]["players"] == ["p1"]

    ws2.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    s1 = ws1.receive_json()
    s2 = ws2.receive_json()
    assert s1["data"]["players"] == s2["data"]["players"] == ["p1", "p2"]

    ws3.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    s1 = ws1.receive_json()
    s2 = ws2.receive_json()
    s3 = ws3.receive_json()
    assert s1["data"]["players"] == s2["data"]["players"] == s3["data"]["players"] == ["p1", "p2", "p3"]

    ws1.close()
    ws2.close()
    ws3.close()


def test_websocket_reconnect_logic():
    """Test 7: Verify WebSocket reconnection logic, state restoration, and play continuation."""
    client = TestClient(app)
    room_id = "test_reconnect_room"

    ws1 = client.websocket_connect("/ws/p1")
    ws2 = client.websocket_connect("/ws/p2")
    ws3 = client.websocket_connect("/ws/p3")
    ws4 = client.websocket_connect("/ws/p4")

    # Create room and join all 4
    ws1.send_json({"action": "CREATE_ROOM", "room_id": room_id, "data": {"game_mode": 4}})
    ws1.receive_json()

    ws2.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    ws1.receive_json()
    ws2.receive_json()

    ws3.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    ws1.receive_json()
    ws2.receive_json()
    ws3.receive_json()

    ws4.send_json({"action": "JOIN_ROOM", "room_id": room_id})
    ws1.receive_json()
    ws2.receive_json()
    ws3.receive_json()
    ws4.receive_json()

    # Start game
    ws1.send_json({"action": "START_GAME"})

    p1_initial_hand = None
    for ws in [ws1, ws2, ws3, ws4]:
        snap = ws.receive_json()
        assert snap["action"] == "ROOM_SNAPSHOT"
        assert snap["data"]["status"] == "playing"
        if ws == ws1:
            p1_data = next(p for p in snap["data"]["game_state"]["players"] if p["player_id"] == "p1")
            p1_initial_hand = p1_data["hand"]

    assert p1_initial_hand is not None
    assert len(p1_initial_hand) == 13

    # Disconnect Player 1
    ws1.close()

    # Players no longer receive an updated snapshot simply on disconnect
    # because p1 is retained in the room's player_order.
    
    # Wait for the async disconnect task to run
    for _ in range(20):
        if "p1" not in manager.rooms[room_id].connections:
            break
        time.sleep(0.05)
    
    assert "p1" not in manager.rooms[room_id].connections

    # Reconnect Player 1 via RECONNECT
    ws1_reconnected = client.websocket_connect("/ws/p1")

    # Since p1 is kept in player_order on disconnect,
    # RECONNECT will successfully find them.
    ws1_reconnected.send_json({"action": "RECONNECT", "room_id": room_id})

    # All players get updated snapshot with p1 back
    for ws in [ws1_reconnected, ws2, ws3, ws4]:
        snap = ws.receive_json()
        assert snap["action"] == "ROOM_SNAPSHOT"
        assert "p1" in snap["data"]["players"]

    ws1_reconnected.close()
    ws2.close()
    ws3.close()
    ws4.close()


def test_join_nonexistent_room():
    """Test: Joining a room that doesn't exist returns an error."""
    client = TestClient(app)

    with client.websocket_connect("/ws/p1") as ws:
        ws.send_json({"action": "JOIN_ROOM", "room_id": "nonexistent"})
        msg = ws.receive_json()
        assert msg["action"] == "ERROR"
        assert "does not exist" in msg["error"]


def test_create_duplicate_room():
    """Test: Creating a room with an existing ID returns an error."""
    client = TestClient(app)

    with client.websocket_connect("/ws/p1") as ws1, \
         client.websocket_connect("/ws/p2") as ws2:
        ws1.send_json({"action": "CREATE_ROOM", "room_id": "dup_room", "data": {"game_mode": 4}})
        ws1.receive_json()  # snapshot

        ws2.send_json({"action": "CREATE_ROOM", "room_id": "dup_room", "data": {"game_mode": 4}})
        msg = ws2.receive_json()
        assert msg["action"] == "ERROR"
        assert "already exists" in msg["error"]
