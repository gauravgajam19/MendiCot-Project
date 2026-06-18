"""
Deck model for Mendicot.
"""
import secrets
from typing import List, Optional
from mendicot.core.models.card import Card, Suit, Rank

class Deck:
    """
    Represents a deck or multiple decks of playing cards.
    """
    def __init__(self, num_decks: int = 1):
        """
        Initializes the Deck.

        Args:
            num_decks: Number of standard 52-card decks to include. Defaults to 1.
        """
        if not isinstance(num_decks, int) or num_decks < 1 or num_decks > 10:
            raise ValueError("Number of decks must be an integer between 1 and 10.")
        
        self.cards: List[Card] = []
        for _ in range(num_decks):
            for suit in Suit:
                for rank in Rank:
                    self.cards.append(Card(suit=suit, rank=rank))
                    
        # Cryptographically secure random generator
        self._rng = secrets.SystemRandom()

    def shuffle(self) -> None:
        """
        Shuffles the deck using a cryptographically secure random number generator.
        """
        # secrets.SystemRandom().shuffle is the secure way to shuffle in Python
        self._rng.shuffle(self.cards)

    def draw(self) -> Optional[Card]:
        """
        Draws the top card from the deck.

        Returns:
            The Card object, or None if the deck is empty.
        """
        if not self.cards:
            return None
        return self.cards.pop()

    def __len__(self) -> int:
        """
        Returns the number of cards remaining in the deck.
        """
        return len(self.cards)

    def is_empty(self) -> bool:
        """
        Checks if the deck is empty.
        """
        return len(self.cards) == 0
