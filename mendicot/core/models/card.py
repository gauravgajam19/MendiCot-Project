"""
Card model for Mendicot.
"""
from enum import Enum
from dataclasses import dataclass
from functools import total_ordering

class Suit(Enum):
    CLUBS = 1
    DIAMONDS = 2
    HEARTS = 3
    SPADES = 4

    def __str__(self):
        return self.name.capitalize()

class Rank(Enum):
    TWO = 2
    THREE = 3
    FOUR = 4
    FIVE = 5
    SIX = 6
    SEVEN = 7
    EIGHT = 8
    NINE = 9
    TEN = 10
    JACK = 11
    QUEEN = 12
    KING = 13
    ACE = 14

    def __str__(self):
        return self.name.capitalize()

@total_ordering
@dataclass(frozen=True)
class Card:
    """
    Represents a standard playing card with a suit and a rank.
    """
    suit: Suit
    rank: Rank

    def __post_init__(self):
        if not isinstance(self.suit, Suit):
            raise ValueError("suit must be a valid Suit enum member.")
        if not isinstance(self.rank, Rank):
            raise ValueError("rank must be a valid Rank enum member.")


    def __str__(self):
        return f"{self.rank} of {self.suit}"

    def __repr__(self):
        return f"Card(suit={self.suit}, rank={self.rank})"

    def __eq__(self, other):
        if not isinstance(other, Card):
            return NotImplemented
        return self.rank == other.rank and self.suit == other.suit

    def __lt__(self, other):
        if not isinstance(other, Card):
            return NotImplemented
        # In typical card games, comparison is primarily by rank.
        # Suit comparison can be added if needed for specific sorting,
        # but for gameplay mechanics like trick taking, rank matters most.
        if self.rank == other.rank:
            return self.suit.value < other.suit.value
        return self.rank.value < other.rank.value
