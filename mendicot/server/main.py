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
    try:
        print("CONNECTING DATABASE")
        await init_db()
        print("DATABASE CONNECTED")
        
        print("CONNECTING REDIS")
        await init_redis()
        print("REDIS CONNECTED")
        
        manager.start_heartbeat()
        print("APP STARTED")
        logger.info("MendiCot application started successfully.")
    except Exception as e:
        logger.critical(f"UNCAUGHT EXCEPTION DURING STARTUP: {e}", exc_info=True)
        print(f"STARTUP FAILED: {e}")
        raise

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down MendiCot application...")
    await close_db()
    await close_redis()


@app.websocket("/ws/{player_id}")
async def websocket_endpoint(websocket: WebSocket, player_id: str):
    await manager.connect(websocket, player_id)
    try:
        while True:
            data = await websocket.receive_json()
            
            # Validate input structure using Pydantic
            try:
                msg = ClientMessage(**data)
            except ValidationError as e:
                error_resp = ServerMessage(action="ERROR", error=f"Invalid message format: {e}")
                await websocket.send_json(error_resp.dict(exclude_none=True))
                continue
                
            await manager.handle_message(player_id, msg.action, {"room_id": msg.room_id, "game_mode": msg.game_mode, **(msg.data or {})})
            
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for player {player_id}")
        await manager.disconnect(player_id)
    except Exception as e:
        logger.error(f"Unexpected error for player {player_id}: {e}")
        await manager.disconnect(player_id)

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

