"""
Gameplay Engine for MendiCot.
"""
from typing import List, Optional, Dict
import logging
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit
from mendicot.core.models.deck import Deck
from mendicot.core.game.state import GameState
from mendicot.core.game.team import Team, TeamAssigner
from mendicot.core.game.dealer import Dealer
from mendicot.core.game.trick import Trick

class GameEngine:
    """
    Backend-authoritative gameplay engine for MendiCot.
    Handles turn management, move validation, trick evaluation, and scoring.
    """
    def __init__(self, players: List[Player], team_names: Optional[Dict[str, str]] = None):
        if len(players) not in (4, 6, 8):
            raise ValueError("MendiCot requires 4, 6, or 8 players.")
        if not all(isinstance(p, Player) for p in players):
            raise ValueError("All players must be Player instances.")
        player_ids = [p.player_id for p in players]
        if len(set(player_ids)) != len(players):
            raise ValueError("Player IDs must be unique.")
            
        self.players = players
        self.teams = TeamAssigner.assign_teams(self.players, team_names)
        self.state = GameState.WAITING
        self.deck = Deck()
        
        self.current_turn_index = 0
        self.trump_suit: Optional[Suit] = None
        self.current_trick: Optional[Trick] = None
        self.tricks_history: List[Trick] = []
        self.winning_team: Optional[Team] = None

    def start_game(self) -> None:
        """
        Starts the game by dealing cards and setting the initial state.
        """
        if self.state != GameState.WAITING:
            raise ValueError(f"Cannot start game. Game is in state: {self.state}")
        self.state = GameState.DEALING
        # Ensure player hands are cleared before dealing
        for player in self.players:
            player.clear_hand()
        Dealer.deal_all(self.deck, self.players)
        self.state = GameState.PLAYING
        self.current_trick = Trick(lead_player=self.players[self.current_turn_index])

    def get_player_by_id(self, player_id: str) -> Player:
        for p in self.players:
            if p.player_id == player_id:
                return p
        raise ValueError(f"Player {player_id} not found.")

    def play_card(self, player_id: str, card: Card) -> None:
        """
        Allows a player to play a card. Validates the move according to rules.
        """
        if not isinstance(player_id, str) or not player_id.strip():
            raise ValueError("player_id must be a non-empty string.")
            
        if not isinstance(card, Card):
            raise ValueError("card must be a Card instance.")
        from mendicot.core.models.card import Suit, Rank
        if not isinstance(card.suit, Suit) or not isinstance(card.rank, Rank):
            raise ValueError("card must contain a valid Suit and Rank.")

        if self.state != GameState.PLAYING:
            raise ValueError(f"Cannot play card. Game is in state: {self.state}")

        if self.current_trick is None:
            raise ValueError("No active trick to play into.")

        player = self.players[self.current_turn_index]
        if player.player_id != player_id:
            raise ValueError(f"It is not {player_id}'s turn.")

        if card not in player.hand:
            raise ValueError(f"Player {player_id} does not have {card} in hand.")

        # Follow suit validation
        if self.current_trick.cards_played:
            lead_suit = self.current_trick.lead_suit
            if card.suit != lead_suit:
                # Check if player could have followed suit
                has_lead_suit = any(c.suit == lead_suit for c in player.hand)
                if has_lead_suit:
                    raise ValueError(f"Player must follow suit ({lead_suit}).")
                
                # Dynamic trump selection: First time a player cannot follow suit, their card's suit becomes trump.
                if self.trump_suit is None:
                    self.trump_suit = card.suit

        # Move is valid, play the card
        player.play_card(card)
        self.current_trick.add_card(player, card, global_trump=self.trump_suit)

        # Check if trick is over
        if len(self.current_trick.cards_played) == len(self.players):
            self._resolve_trick()
        else:
            # Move to next player
            self.current_turn_index = (self.current_turn_index + 1) % len(self.players)

    def _resolve_trick(self) -> None:
        """
        Resolves the current trick, updates scores, and prepares for the next trick or ends the game.
        """
        winner = self.current_trick.get_winner()
        mendis_in_trick = self.current_trick.get_mendis()
        
        # Award to winner's team
        winner_team = None
        for t in self.teams:
            if winner in t.players:
                winner_team = t
                break
        if winner_team is None:
            raise ValueError("Trick winner is not assigned to any team.")
        winner_team.tricks_won += 1
        winner_team.mendicots_won += mendis_in_trick

        mendi_cards = self.current_trick.get_mendi_cards()
        for card in mendi_cards:
            logging.info(f"[MENDI SUIT DETECTED] {card.suit.name}")
            winner_team.collected_mendi_cards.append(card)
            logging.info(f"[MENDI SUIT ASSIGNED TO TEAM] {card.suit.name} to {winner_team.name}")

        self.tricks_history.append(self.current_trick)
        
        # Set next turn to trick winner
        self.current_turn_index = self.players.index(winner)

        # Check for game over (all hands empty)
        if all(len(p.hand) == 0 for p in self.players):
            self.state = GameState.MATCH_OVER
            self._determine_match_winner()
        else:
            self.current_trick = Trick(lead_player=winner)

    def _determine_match_winner(self) -> None:
        """
        Determines the winner of the match based on Mendis and Tricks won.
        """
        team_a, team_b = self.teams[0], self.teams[1]
        
        if team_a.mendicots_won > team_b.mendicots_won:
            self.winning_team = team_a
        elif team_b.mendicots_won > team_a.mendicots_won:
            self.winning_team = team_b
        else:
            # Tie-breaker based on tricks won
            if team_a.tricks_won > team_b.tricks_won:
                self.winning_team = team_a
            elif team_b.tricks_won > team_a.tricks_won:
                self.winning_team = team_b
            else:
                self.winning_team = None # True draw, though rare with 13 tricks total
