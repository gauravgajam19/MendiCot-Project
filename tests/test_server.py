import pytest
from fastapi.testclient import TestClient
from mendicot.server.main import app

client = TestClient(app)

def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"status": "MendiCot Multiplayer Server is running"}

def test_websocket_create_and_join_room():
    with client.websocket_connect("/ws/player1") as websocket:
        websocket.send_json({"action": "CREATE_ROOM", "room_id": "room1", "data": {"game_mode": 4}})
        data = websocket.receive_json()
        assert data["action"] == "ROOM_SNAPSHOT"
        assert data["data"]["room_id"] == "room1"
        assert data["data"]["players"] == ["player1"]
        assert data["data"]["player_count"] == 1
        assert data["data"]["max_players"] == 4
        assert data["data"]["status"] == "waiting"

def test_websocket_4_players_start_game():
    with client.websocket_connect("/ws/p1") as ws1, \
         client.websocket_connect("/ws/p2") as ws2, \
         client.websocket_connect("/ws/p3") as ws3, \
         client.websocket_connect("/ws/p4") as ws4:

        # p1 creates the room
        ws1.send_json({"action": "CREATE_ROOM", "room_id": "room2", "data": {"game_mode": 4}})
        snap1 = ws1.receive_json()
        assert snap1["action"] == "ROOM_SNAPSHOT"
        assert snap1["data"]["players"] == ["p1"]

        # p2 joins
        ws2.send_json({"action": "JOIN_ROOM", "room_id": "room2"})
        # Both p1 and p2 get updated snapshot
        for ws in [ws1, ws2]:
            snap = ws.receive_json()
            assert snap["action"] == "ROOM_SNAPSHOT"
            assert snap["data"]["players"] == ["p1", "p2"]

        # p3 joins
        ws3.send_json({"action": "JOIN_ROOM", "room_id": "room2"})
        for ws in [ws1, ws2, ws3]:
            snap = ws.receive_json()
            assert snap["action"] == "ROOM_SNAPSHOT"
            assert snap["data"]["players"] == ["p1", "p2", "p3"]

        # p4 joins
        ws4.send_json({"action": "JOIN_ROOM", "room_id": "room2"})
        for ws in [ws1, ws2, ws3, ws4]:
            snap = ws.receive_json()
            assert snap["action"] == "ROOM_SNAPSHOT"
            assert snap["data"]["players"] == ["p1", "p2", "p3", "p4"]

        # Finalize team names
        ws1.send_json({"action": "TEAM_SET_NAME", "data": {"team_id": "team_a", "name": "Team A"}})
        for ws in [ws1, ws2, ws3, ws4]:
            snap = ws.receive_json() # consumes TEAM_NAME_UPDATED
            snap2 = ws.receive_json() # consumes ROOM_SNAPSHOT
            
        ws2.send_json({"action": "TEAM_SET_NAME", "data": {"team_id": "team_b", "name": "Team B"}})
        for ws in [ws1, ws2, ws3, ws4]:
            snap = ws.receive_json()
            snap2 = ws.receive_json()

        # p1 starts game
        ws1.send_json({"action": "START_GAME", "room_id": "room2"})

        # All players get ROOM_SNAPSHOT with status=playing and game_state
        for ws, pid in [(ws1, "p1"), (ws2, "p2"), (ws3, "p3"), (ws4, "p4")]:
            snap = ws.receive_json()
            assert snap["action"] == "ROOM_SNAPSHOT"
            assert snap["data"]["status"] == "playing"
            game_state = snap["data"]["game_state"]
            assert game_state["state"] == "PLAYING"
            # Check hand visibility: only the receiving player sees their hand
            players_data = game_state["players"]
            me = next(p for p in players_data if p["player_id"] == pid)
            others = [p for p in players_data if p["player_id"] != pid]
            assert len(me["hand"]) == 13
            for other in others:
                assert len(other["hand"]) == 0

def test_websocket_room_full():
    with client.websocket_connect("/ws/p1") as ws1, \
         client.websocket_connect("/ws/p2") as ws2, \
         client.websocket_connect("/ws/p3") as ws3, \
         client.websocket_connect("/ws/p4") as ws4, \
         client.websocket_connect("/ws/p5") as ws5:

        # p1 creates room
        ws1.send_json({"action": "CREATE_ROOM", "room_id": "room3", "data": {"game_mode": 4}})
        ws1.receive_json()  # snapshot

        # p2-p4 join
        ws2.send_json({"action": "JOIN_ROOM", "room_id": "room3"})
        ws1.receive_json()
        ws2.receive_json()

        ws3.send_json({"action": "JOIN_ROOM", "room_id": "room3"})
        ws1.receive_json()
        ws2.receive_json()
        ws3.receive_json()

        ws4.send_json({"action": "JOIN_ROOM", "room_id": "room3"})
        ws1.receive_json()
        ws2.receive_json()
        ws3.receive_json()
        ws4.receive_json()

        # p5 tries to join - should fail
        ws5.send_json({"action": "JOIN_ROOM", "room_id": "room3"})

        msg = ws5.receive_json()
        assert msg["action"] == "ERROR"
        assert "Room is full" in msg["error"]
