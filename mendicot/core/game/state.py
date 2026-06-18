"""
Game State Enum for MendiCot.
"""
from enum import Enum, auto

class GameState(Enum):
    """
    Represents the various phases of a MendiCot match.
    """
    WAITING = auto()       # Waiting for players to join / match to start
    DEALING = auto()       # Dealer is distributing cards
    PLAYING = auto()       # Standard trick-taking phase
    TRICK_OVER = auto()    # A trick has just finished
    MATCH_OVER = auto()    # Match is finished
