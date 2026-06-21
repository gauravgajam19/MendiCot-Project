from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.sql import func
from mendicot.db.postgres import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=True) # Optional for now if anonymous
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class GameRoom(Base):
    __tablename__ = "game_rooms"

    id = Column(Integer, primary_key=True, index=True)
    room_code = Column(String, unique=True, index=True, nullable=False)
    host_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    status = Column(String, default="waiting") # waiting, playing, finished
    team_a_name = Column(String, default="Team A")
    team_b_name = Column(String, default="Team B")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class MatchHistory(Base):
    __tablename__ = "match_history"

    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, ForeignKey("game_rooms.id"), nullable=False)
    winner_team = Column(Integer, nullable=True) # 1 for Team A, 2 for Team B
    team_1_score = Column(Integer, default=0)
    team_2_score = Column(Integer, default=0)
    completed_at = Column(DateTime(timezone=True), server_default=func.now())

class RoomTeamAssignment(Base):
    __tablename__ = "room_team_assignments"

    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, ForeignKey("game_rooms.id"), nullable=False)
    player_id = Column(String, nullable=False, index=True)
    team_id = Column(String, nullable=False) # 'team_a' or 'team_b'
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
