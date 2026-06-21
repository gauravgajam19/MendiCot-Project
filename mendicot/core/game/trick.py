"""
Trick management for MendiCot.
"""
from typing import List, Optional, Tuple
from mendicot.core.models.card import Card, Suit
from mendicot.core.models.player import Player

class Trick:
    """
    Represents a single trick in MendiCot.
    """
    def __init__(self, lead_player: Player):
        if not isinstance(lead_player, Player):
            raise ValueError("lead_player must be a Player instance.")
        self.lead_player = lead_player
        self.cards_played: List[Tuple[Player, Card]] = []
        self.lead_suit: Optional[Suit] = None
        # The trump suit applicable for this trick (and the rest of the game)
        self.trump_suit: Optional[Suit] = None
        
    def add_card(self, player: Player, card: Card, global_trump: Optional[Suit] = None) -> None:
        """
        Adds a played card to the trick. If this is the first card, sets the lead suit.
        """
        from mendicot.core.models.card import Suit, Rank
        if not isinstance(player, Player):
            raise ValueError("player must be a Player instance.")
        if not isinstance(card, Card):
            raise ValueError("card must be a Card instance.")
        if not isinstance(card.suit, Suit) or not isinstance(card.rank, Rank):
            raise ValueError("card must contain a valid Suit and Rank.")
        if global_trump is not None and not isinstance(global_trump, Suit):
            raise ValueError("global_trump must be a Suit instance or None.")

        # Enforce that the same player cannot play twice in the same trick
        if any(p.player_id == player.player_id for p, _ in self.cards_played):
            raise ValueError(f"Player {player.player_id} has already played a card in this trick.")

        # Enforce that the exact same card instance cannot be played twice in the same trick
        if any(c is card for _, c in self.cards_played):
            raise ValueError(f"Card {card} has already been played in this trick.")

        if not self.cards_played:
            self.lead_suit = card.suit
            
        self.cards_played.append((player, card))
        self.trump_suit = global_trump

    def get_winner(self) -> Optional[Player]:
        """
        Determines the winner of the trick based on standard ranking, lead suit, and trump suit.
        """
        if not self.cards_played:
            return None
            
        winning_card = self.cards_played[0][1]
        winning_player = self.cards_played[0][0]

        for player, card in self.cards_played[1:]:
            # If trump is in play
            if self.trump_suit:
                if card.suit == self.trump_suit:
                    if winning_card.suit != self.trump_suit or card.rank.value > winning_card.rank.value:
                        winning_card = card
                        winning_player = player
                elif card.suit == self.lead_suit and winning_card.suit != self.trump_suit:
                    if card.rank.value > winning_card.rank.value:
                        winning_card = card
                        winning_player = player
            else:
                # No trump in play, standard follow suit
                if card.suit == self.lead_suit and winning_card.suit == self.lead_suit:
                    if card.rank.value > winning_card.rank.value:
                        winning_card = card
                        winning_player = player
                        
        return winning_player

    def get_mendis(self) -> int:
        """
        Returns the number of Mendis (10s) played in this trick.
        """
        return sum(1 for _, card in self.cards_played if card.rank.value == 10)

    def get_mendi_cards(self) -> List[Card]:
        """
        Returns the actual Mendi cards (10s) played in this trick.
        """
        return [card for _, card in self.cards_played if card.rank.value == 10]
