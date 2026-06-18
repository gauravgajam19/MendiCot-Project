import asyncio
import websockets
import json
import time
import random
import sys

SERVER_URL = "ws://localhost:8000/ws/{player_id}"
NUM_USERS = 100
PLAYERS_PER_ROOM = 4
NUM_ROOMS = NUM_USERS // PLAYERS_PER_ROOM

# Stats
failed_sessions = 0
ui_sync_failures = 0
performance_issues = []

class Client:
    def __init__(self, player_id, room_id):
        self.player_id = player_id
        self.room_id = room_id
        self.ws = None
        self.state = None
        self.connected = False
        self.last_sync_time = 0
        self.disconnect_task = None
        self.listen_task = None

    async def connect(self):
        url = SERVER_URL.format(player_id=self.player_id)
        start_time = time.time()
        try:
            self.ws = await websockets.connect(url)
            self.connected = True
            await self.send("JOIN_ROOM", {"room_id": self.room_id})
            connect_time = time.time() - start_time
            if connect_time > 1.0:
                performance_issues.append(f"Slow connection for {self.player_id}: {connect_time:.2f}s")
            self.listen_task = asyncio.create_task(self.listen())
            return True
        except Exception as e:
            global failed_sessions
            failed_sessions += 1
            print(f"Connection failed for {self.player_id}: {e}")
            return False

    async def send(self, action, data):
        if not self.ws or not self.connected:
            return
        msg = {
            "action": action,
            "room_id": self.room_id,
            "data": data
        }
        try:
            await self.ws.send(json.dumps(msg))
        except Exception:
            pass

    async def disconnect(self):
        if self.ws and self.connected:
            try:
                await self.ws.close()
            except Exception:
                pass
        self.connected = False
        if self.listen_task:
            self.listen_task.cancel()

    async def listen(self):
        try:
            async for message in self.ws:
                data = json.loads(message)
                await self.handle_message(data)
        except websockets.exceptions.ConnectionClosed:
            self.connected = False
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self.connected = False

    async def handle_message(self, msg):
        global ui_sync_failures
        action = msg.get("action")
        if action == "PING":
            await self.send("PONG", {})
        elif action == "STATE_SYNC":
            self.state = msg.get("data")
            self.last_sync_time = time.time()
            
            # Check for UI Sync
            if not self.state or "state" not in self.state:
                ui_sync_failures += 1
                return
            
            # If it's my turn, play a card
            if self.state.get("state") == "PLAYING" and self.state.get("current_turn_player_id") == self.player_id:
                # Small delay to simulate thinking and concurrency
                await asyncio.sleep(random.uniform(0.1, 0.4))
                await self.play_card()
                
        elif action == "ERROR":
            print(f"Error for {self.player_id}: {msg.get('error')}")

    async def play_card(self):
        my_player = next((p for p in self.state.get("players", []) if p["player_id"] == self.player_id), None)
        if not my_player or not my_player.get("hand"):
            return
        
        hand = my_player["hand"]
        trick = self.state.get("current_trick")
        
        card_to_play = None
        if trick and trick.get("lead_suit"):
            lead_suit = trick["lead_suit"]
            matching = [c for c in hand if c["suit"] == lead_suit]
            if matching:
                card_to_play = random.choice(matching)
                
        if not card_to_play:
            card_to_play = random.choice(hand)
            
        start_time = time.time()
        await self.send("PLAY_CARD", {"suit": card_to_play["suit"], "rank": card_to_play["rank"]})
        play_time = time.time() - start_time
        if play_time > 0.5:
            performance_issues.append(f"Slow card play for {self.player_id}: {play_time:.2f}s")


async def simulate_room(room_id):
    players = [Client(f"player_{room_id}_{i}", room_id) for i in range(4)]
    
    # 1. Join room
    conn_results = await asyncio.gather(*(p.connect() for p in players))
    if not all(conn_results):
        return

    await asyncio.sleep(1) # wait for JOIN_ROOM messages to be processed
    
    # Check if all connected
    if not all(p.connected for p in players):
        global failed_sessions
        failed_sessions += sum(1 for p in players if not p.connected)
        for p in players:
            await p.disconnect()
        return
        
    # Start game
    await players[0].send("START_GAME", {})
    
    timeout = 60 # max duration for a simulated game
    start_time = time.time()
    
    disconnected = False
    game_finished = False
    
    while time.time() - start_time < timeout:
        # Check if match is over
        game_over = False
        for p in players:
            if p.state and p.state.get("state") == "MATCH_OVER":
                game_over = True
                break
                
        if game_over:
            game_finished = True
            break
            
        # 3. & 4. Disconnect and Reconnect
        if not disconnected and time.time() - start_time > 5:
            # Randomly disconnect player 1 and reconnect
            p_disc = players[1]
            await p_disc.disconnect()
            await asyncio.sleep(2)
            await p_disc.connect() # Connects and sends JOIN_ROOM
            disconnected = True
            
        await asyncio.sleep(0.5)
        
    global ui_sync_failures, failed_sessions
    
    if game_finished:
        # 6. Score updates
        final_state = players[0].state
        if final_state and final_state.get("state") == "MATCH_OVER":
            teams = final_state.get("teams", [])
            if not teams or "tricks_won" not in teams[0] or "mendicots_won" not in teams[0]:
                ui_sync_failures += 1
        else:
            ui_sync_failures += 1
    else:
        print(f"Room {room_id} timed out before finishing.")
        failed_sessions += 1

    # Cleanup
    for p in players:
        await p.disconnect()

async def main():
    print(f"Starting frontend simulation test with {NUM_USERS} concurrent users ({NUM_ROOMS} rooms)...")
    
    rooms = [f"sim_room_{i}" for i in range(NUM_ROOMS)]
    
    start_time = time.time()
    tasks = [simulate_room(r) for r in rooms]
    await asyncio.gather(*tasks)
    duration = time.time() - start_time
    
    print("\n--- Frontend Simulation Test Results ---")
    print(f"Total time elapsed: {duration:.2f}s")
    print(f"Failed sessions: {failed_sessions}")
    print(f"UI sync failures: {ui_sync_failures}")
    print(f"Performance issues: {len(performance_issues)}")
    if performance_issues:
        for issue in performance_issues[:10]:
            print(f" - {issue}")
        if len(performance_issues) > 10:
            print(f"   ... and {len(performance_issues) - 10} more.")
            
    if failed_sessions > 0 or ui_sync_failures > 0 or len(performance_issues) > 50:
        sys.exit(1)
    else:
        sys.exit(0)

if __name__ == "__main__":
    asyncio.run(main())
