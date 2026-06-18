"""
Player model for Mendicot.
"""
from typing import List, Optional
from mendicot.core.models.card import Card

class Player:
    """
    Represents a player in the Mendicot game.
    """
    def __init__(self, player_id: str, name: str):
        """
        Initializes a new player.

        Args:
            player_id: Unique identifier for the player.
            name: The display name of the player.
        """
        if not isinstance(player_id, str) or not player_id.strip():
            raise ValueError("player_id must be a non-empty string.")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name must be a non-empty string.")
        self.player_id = player_id
        self.name = name
        self.hand: List[Card] = []
        self.team_id: Optional[str] = None

    def receive_card(self, card: Card) -> None:
        """
        Adds a card to the player's hand.

        Args:
            card: The Card object to add.
            
        Raises:
            ValueError: If the card instance is already in the player's hand, or if it is invalid.
        """
        from mendicot.core.models.card import Suit, Rank
        if not isinstance(card, Card):
            raise ValueError("card must be a Card instance.")
        if not isinstance(card.suit, Suit) or not isinstance(card.rank, Rank):
            raise ValueError("card must contain a valid Suit and Rank.")
            
        if any(c is card for c in self.hand):
            raise ValueError(f"Card instance {card} is already in {self.name}'s hand.")
        self.hand.append(card)

    def receive_cards(self, cards: List[Card]) -> None:
        """
        Adds multiple cards to the player's hand.

        Args:
            cards: A list of Card objects to add.
            
        Raises:
            ValueError: If any card instance is already in the player's hand, or if there are duplicate card instances in the list, or if any card is invalid.
        """
        from mendicot.core.models.card import Suit, Rank
        seen_ids = set()
        for card in cards:
            if not isinstance(card, Card):
                raise ValueError("card must be a Card instance.")
            if not isinstance(card.suit, Suit) or not isinstance(card.rank, Rank):
                raise ValueError("card must contain a valid Suit and Rank.")
            if any(c is card for c in self.hand):
                raise ValueError(f"Card instance {card} is already in {self.name}'s hand.")
            if id(card) in seen_ids:
                raise ValueError(f"Duplicate card instance {card} found in the input list.")
            seen_ids.add(id(card))
            
        self.hand.extend(cards)

    def play_card(self, card: Card) -> Card:
        """
        Plays a card from the player's hand, removing it.

        Args:
            card: The Card object to play.

        Returns:
            The played Card object.
            
        Raises:
            ValueError: If the card is not in the player's hand, or if it is invalid.
        """
        from mendicot.core.models.card import Suit, Rank
        if not isinstance(card, Card):
            raise ValueError("card must be a Card instance.")
        if not isinstance(card.suit, Suit) or not isinstance(card.rank, Rank):
            raise ValueError("card must contain a valid Suit and Rank.")
        if card not in self.hand:
            raise ValueError(f"{self.name} does not have {card} in hand.")
        
        self.hand.remove(card)
        return card

    def clear_hand(self) -> None:
        """
        Removes all cards from the player's hand.
        """
        self.hand.clear()

    def __str__(self):
        return f"Player(name={self.name}, team={self.team_id}, hand_size={len(self.hand)})"
