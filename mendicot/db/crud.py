import re
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.exc import IntegrityError
from mendicot.db.models import User, GameRoom, MatchHistory, RoomTeamAssignment
from typing import Optional, List, Dict

def validate_db_input(val: str, name: str) -> None:
    if not val or not isinstance(val, str) or not val.strip():
        raise ValueError(f"{name} cannot be empty")
    if not re.match(r"^[a-zA-Z0-9_\-]+$", val):
        raise ValueError(f"{name} contains invalid characters: {val}")

async def create_user(session: AsyncSession, username: str, password_hash: Optional[str] = None) -> Optional[User]:
    """Creates a new user. Returns None if username already exists."""
    validate_db_input(username, "username")
    user = User(username=username, password_hash=password_hash)
    session.add(user)
    try:
        await session.commit()
        await session.refresh(user)
        return user
    except IntegrityError:
        await session.rollback()
        return None
    except Exception:
        await session.rollback()
        raise

async def get_user_by_username(session: AsyncSession, username: str) -> Optional[User]:
    """Retrieves a user by username."""
    validate_db_input(username, "username")
    result = await session.execute(select(User).where(User.username == username))
    return result.scalars().first()

async def create_game_room(session: AsyncSession, room_code: str, host_id: Optional[int] = None) -> GameRoom:
    """Creates a persistent record of a game room."""
    validate_db_input(room_code, "room_code")
    room = GameRoom(room_code=room_code, host_user_id=host_id)
    session.add(room)
    try:
        await session.commit()
        await session.refresh(room)
        return room
    except Exception:
        await session.rollback()
        raise

async def update_game_room_status(session: AsyncSession, room_code: str, status: str) -> Optional[GameRoom]:
    """Updates the status of a game room."""
    validate_db_input(room_code, "room_code")
    if status not in {"waiting", "playing", "finished"}:
        raise ValueError(f"Invalid game room status: {status}")
    
    try:
        result = await session.execute(select(GameRoom).where(GameRoom.room_code == room_code))
        room = result.scalars().first()
        if room:
            room.status = status
            await session.commit()
            await session.refresh(room)
        return room
    except Exception:
        await session.rollback()
        raise

async def update_team_names(session: AsyncSession, room_code: str, team_a_name: str, team_b_name: str) -> Optional[GameRoom]:
    """Updates the team names for a game room."""
    validate_db_input(room_code, "room_code")
    try:
        result = await session.execute(select(GameRoom).where(GameRoom.room_code == room_code))
        room = result.scalars().first()
        if room:
            room.team_a_name = team_a_name
            room.team_b_name = team_b_name
            await session.commit()
            await session.refresh(room)
        return room
    except Exception:
        await session.rollback()
        raise

async def record_match_history(session: AsyncSession, room_id: int, winner_team: int, team_1_score: int, team_2_score: int) -> MatchHistory:
    """Records the outcome of a match."""
    if winner_team not in {1, 2}:
        raise ValueError(f"Invalid winner_team: {winner_team}. Must be 1 or 2.")
    if team_1_score < 0 or team_2_score < 0:
        raise ValueError("Scores must be non-negative.")
        
    history = MatchHistory(
        room_id=room_id,
        winner_team=winner_team,
        team_1_score=team_1_score,
        team_2_score=team_2_score
    )
    session.add(history)
    try:
        await session.commit()
        await session.refresh(history)
        return history
    except Exception:
        await session.rollback()
        raise

async def save_player_team_assignment(session: AsyncSession, room_id: int, player_id: str, team_id: str) -> RoomTeamAssignment:
    """Saves or updates a player's team assignment for a specific room."""
    if team_id not in ("team_a", "team_b"):
        raise ValueError("Invalid team_id. Must be 'team_a' or 'team_b'.")

    result = await session.execute(
        select(RoomTeamAssignment)
        .where(RoomTeamAssignment.room_id == room_id)
        .where(RoomTeamAssignment.player_id == player_id)
    )
    assignment = result.scalars().first()

    if assignment:
        assignment.team_id = team_id
    else:
        assignment = RoomTeamAssignment(room_id=room_id, player_id=player_id, team_id=team_id)
        session.add(assignment)

    try:
        await session.commit()
        await session.refresh(assignment)
        return assignment
    except Exception:
        await session.rollback()
        raise

async def get_room_team_assignments(session: AsyncSession, room_id: int) -> Dict[str, str]:
    """Returns a dictionary of player_id -> team_id for a specific room."""
    result = await session.execute(
        select(RoomTeamAssignment)
        .where(RoomTeamAssignment.room_id == room_id)
    )
    assignments = result.scalars().all()
    return {a.player_id: a.team_id for a in assignments}
