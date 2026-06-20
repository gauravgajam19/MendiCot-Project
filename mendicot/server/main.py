import logging
import asyncio
import os
import sys
from typing import Dict, Any
from pathlib import Path

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import ValidationError

from mendicot.server.connection_manager import ConnectionManager
from mendicot.server.schemas import ClientMessage, ServerMessage

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = FastAPI(title="MendiCot Multiplayer Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

manager = ConnectionManager()

from mendicot.db.postgres import init_db, close_db
from mendicot.db.redis import init_redis, close_redis

@app.on_event("startup")
async def startup_event():
    print("STARTING APP")
    logger.info("Starting MendiCot application...")
    
    # 1. Database Connection Attempt
    try:
        print("CONNECTING DATABASE")
        logger.info("Attempting database initialization...")
        await init_db()
        print("DATABASE CONNECTED")
        logger.info("Database initialized successfully.")
    except Exception as e:
        print(f"DATABASE CONNECTION FAILED: {e}")
        logger.error(f"Database initialization failed during startup: {e}", exc_info=True)
        # Do not crash the app; allow startup to proceed

    # 2. Redis Connection Attempt
    try:
        print("CONNECTING REDIS")
        logger.info("Attempting Redis initialization...")
        await init_redis()
        print("REDIS CONNECTED")
        logger.info("Redis initialized successfully.")
    except Exception as e:
        print(f"REDIS CONNECTION FAILED: {e}")
        logger.error(f"Redis initialization failed during startup: {e}", exc_info=True)
        # Do not crash the app; allow startup to proceed
        
    try:
        manager.start_heartbeat()
        print("APP STARTED")
        logger.info("MendiCot application started successfully.")
    except Exception as e:
        print(f"HEARTBEAT STARTUP FAILED: {e}")
        logger.error(f"Failed to start connection manager heartbeat: {e}", exc_info=True)

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down MendiCot application...")
    try:
        await close_db()
    except Exception as e:
        logger.error(f"Error closing database: {e}", exc_info=True)
    try:
        await close_redis()
    except Exception as e:
        logger.error(f"Error closing Redis: {e}", exc_info=True)


@app.websocket("/ws/{player_id}")
async def websocket_endpoint(websocket: WebSocket, player_id: str):

    logger.warning(
        f"BLOCKED TEST CONNECTION -> player={player_id}, client={websocket.client}"
    )

    await websocket.close(code=1008)
    return

    logger.warning(
        f"WEBSOCKET CONNECTION ATTEMPT -> player={player_id}, client={websocket.client}"
    )

    await manager.connect(websocket, player_id)
    try:
        while True:
            data = await websocket.receive_json()
            logger.info(f"Received payload from {player_id}: {data}")
            
            # Validate input structure using Pydantic
            try:
                msg = ClientMessage(**data)
            except ValidationError as e:
                logger.warning(f"Invalid payload rejected from {player_id}: {data} - Error: {e}")
                error_resp = ServerMessage(action="ERROR", error=f"Invalid message format: {e}")
                await websocket.send_json(error_resp.dict(exclude_none=True))
                continue
                
            await manager.handle_message(player_id, msg.action, {"room_id": msg.room_id, "game_mode": msg.game_mode, **(msg.data or {})})
            
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for player {player_id}. Heartbeat loop will naturally bypass this closed socket.")
        await manager.disconnect(player_id, websocket)
    except Exception as e:
        logger.error(f"Unexpected error for player {player_id}: {e}")
        await manager.disconnect(player_id, websocket)

@app.api_route("/join", methods=["GET", "POST"])
async def join_endpoint():
    """Health-check / diagnostic endpoint.

    The actual join flow uses WebSockets:
      1. Client opens WS to /ws/{player_id}
      2. Client sends {"action": "JOIN_ROOM", "room_id": "<code>"}
      3. Server broadcasts ROOM_SNAPSHOT to all players in the room
    """
    return {
        "success": True,
        "message": "Server is reachable. Join flow uses WebSocket, not this endpoint.",
        "active_rooms": list(manager.rooms.keys()),
        "connected_players": list(manager.active_connections.keys()),
        "websocket_url_pattern": "/ws/{player_id}",
    }

# --- Static Frontend Serving ---
# Resolve frontend directory relative to project root
_project_root = Path(__file__).resolve().parent.parent.parent
_frontend_dir = _project_root / "frontend"

if _frontend_dir.is_dir():
    @app.get("/")
    async def serve_index():
        return FileResponse(_frontend_dir / "index.html")

    print("MOUNTING FRONTEND")
    app.mount("/", StaticFiles(directory=str(_frontend_dir)), name="frontend")
    logger.info(f"Serving frontend from {_frontend_dir}")
else:
    @app.get("/")
    def read_root():
        return {"status": "MendiCot Multiplayer Server is running"}
    logger.warning(f"Frontend directory not found at {_frontend_dir}. Serving API only.")

if __name__ == "__main__":
    import uvicorn
    # Render sets the PORT environment variable
    port = int(os.environ.get("PORT", 8000))
    logger.info(f"Starting uvicorn server on port {port}")
    uvicorn.run("mendicot.server.main:app", host="0.0.0.0", port=port, reload=False)

