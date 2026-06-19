import logging
from typing import Dict, Any, Optional
from pydantic import BaseModel, root_validator

logger = logging.getLogger(__name__)

class ClientMessage(BaseModel):
    """Message received from a client."""
    action: str
    room_id: Optional[str] = None
    game_mode: Optional[int] = None
    data: Optional[Dict[str, Any]] = None

    @root_validator(pre=True)
    def fix_malformed_room_id(cls, values):
        """Handle malformed payloads where room_id is a dict instead of str.

        This happens when the frontend mistakenly passes the data object
        as the roomId argument to ws.send(), e.g.:
            ws.send('SWITCH_TEAM', { target_team: 'team_a' })
        instead of:
            ws.send('SWITCH_TEAM', roomId, { target_team: 'team_a' })
        """
        rid = values.get('room_id')
        if isinstance(rid, dict):
            logger.warning(
                "room_id received as dict instead of str: %s — "
                "frontend sent a malformed payload. "
                "Merging dict into data field and setting room_id=None.",
                rid,
            )
            # Merge the misplaced dict into the data field so the
            # action handler can still access the intended fields.
            existing_data = values.get('data') or {}
            existing_data.update(rid)
            values['data'] = existing_data
            values['room_id'] = None
        return values

class ServerMessage(BaseModel):
    """Message sent to a client."""
    action: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
