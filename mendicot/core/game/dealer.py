"""
Dealer logic for Mendicot.
"""
from typing import List
from mendicot.core.models.deck import Deck
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card

class Dealer:
    """
    Handles shuffling and dealing cards to players.
    """
    
    @staticmethod
    def deal_all(deck: Deck, players: List[Player]) -> List[Card]:
        """
        Shuffles the deck and distributes all cards evenly among players.
        Any remaining cards that cannot be distributed evenly are returned.
        
        Args:
            deck: The Deck to deal from.
            players: The list of Player objects to receive cards.
            
        Returns:
            A list of Card objects that were left over (if any).
        """
        if not isinstance(deck, Deck):
            raise ValueError("deck must be a Deck instance.")
        if not players:
            raise ValueError("Must have at least one player to deal.")
        if not all(isinstance(p, Player) for p in players):
            raise ValueError("All players must be Player instances.")
        if len(deck) < len(players):
            raise ValueError("Not enough cards in the deck to deal to all players.")
            
        deck.shuffle()
        
        num_players = len(players)
        total_cards = len(deck)
        cards_per_player = total_cards // num_players
        
        for _ in range(cards_per_player):
            for player in players:
                card = deck.draw()
                if card is None:
                    raise ValueError("Deck was empty before all cards were dealt.")
                player.receive_card(card)
                    
        # Return leftovers
        leftovers = []
        while not deck.is_empty():
            card = deck.draw()
            if card:
                leftovers.append(card)
                
        return leftovers

    @staticmethod
    def deal_batch(deck: Deck, players: List[Player], batch_size: int = 5) -> None:
        """
        Deals a specific number of cards to each player.
        Often used in Mendicot to deal the first 5 cards to determine trump.
        
        Args:
            deck: The Deck to deal from (should be shuffled beforehand if needed).
            players: The list of Player objects to receive cards.
            batch_size: Number of cards to deal to each player.
            
        Raises:
            ValueError: If there are not enough cards in the deck to fulfill the batch, or if inputs are invalid.
        """
        if not isinstance(deck, Deck):
            raise ValueError("deck must be a Deck instance.")
        if not players:
            raise ValueError("Must have at least one player to deal.")
        if not all(isinstance(p, Player) for p in players):
            raise ValueError("All players must be Player instances.")
        if not isinstance(batch_size, int) or batch_size < 1:
            raise ValueError("batch_size must be a positive integer.")
            
        if len(deck) < len(players) * batch_size:
            raise ValueError("Not enough cards in the deck to deal the requested batch size.")
            
        for _ in range(batch_size):
            for player in players:
                card = deck.draw()
                if card is None:
                    raise ValueError("Deck was empty before the batch could be completely dealt.")
                player.receive_card(card)
