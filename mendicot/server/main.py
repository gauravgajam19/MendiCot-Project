import logging
import asyncio
import os
import sys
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

# CORS configuration - allow all origins for development
# In production, this should be restricted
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
    logger.info("Starting MendiCot application...")

    # Database connection
    try:
        await init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")

    # Redis connection
    try:
        await init_redis()
        logger.info("Redis initialized")
    except Exception as e:
        logger.error(f"Redis initialization failed: {e}")

    manager.start_heartbeat()
    logger.info("MendiCot application started")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down MendiCot application...")
    try:
        await close_db()
    except Exception as e:
        logger.error(f"Error closing database: {e}")
    try:
        await close_redis()
    except Exception as e:
        logger.error(f"Error closing Redis: {e}")


@app.websocket("/ws/{player_id}")
async def websocket_endpoint(websocket: WebSocket, player_id: str):
    await manager.connect(websocket, player_id)
    logger.info("WebSocket connected: %s", player_id)

    try:
        while True:
            data = await websocket.receive_json()

            # Validate input structure using Pydantic
            try:
                msg = ClientMessage(**data)
            except ValidationError as e:
                logger.warning("Invalid payload from %s: %s", player_id, e)
                error_resp = ServerMessage(action="ERROR", error=f"Invalid message format: {e}")
                await websocket.send_json(error_resp.dict(exclude_none=True))
                continue

            await manager.handle_message(player_id, msg.action, {"room_id": msg.room_id, "game_mode": msg.game_mode, **(msg.data or {})})

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected: %s", player_id)
        await manager.disconnect(player_id, websocket)
    except Exception as e:
        logger.error("WebSocket error for %s: %s", player_id, e)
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
_project_root = Path(__file__).resolve().parent.parent.parent
_frontend_dir = _project_root / "frontend"

if _frontend_dir.is_dir():
    @app.get("/")
    async def serve_index():
        return FileResponse(_frontend_dir / "index.html")

    app.mount("/", StaticFiles(directory=str(_frontend_dir)), name="frontend")
    logger.info("Serving frontend from %s", _frontend_dir)
else:
    @app.get("/")
    def read_root():
        return {"status": "MendiCot Multiplayer Server is running"}
    logger.warning("Frontend directory not found at %s", _frontend_dir)

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("mendicot.server.main:app", host="0.0.0.0", port=port, reload=False)

