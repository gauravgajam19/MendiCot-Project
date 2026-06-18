from typing import Dict, Any, Optional
from pydantic import BaseModel

class ClientMessage(BaseModel):
    """Message received from a client."""
    action: str
    room_id: Optional[str] = None
    game_mode: Optional[int] = None
    data: Optional[Dict[str, Any]] = None

class ServerMessage(BaseModel):
    """Message sent to a client."""
    action: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
