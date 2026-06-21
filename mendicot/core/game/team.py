"""
Team and team assignment logic for Mendicot.
"""
from typing import List, Dict
from mendicot.core.models.player import Player

class Team:
    """
    Represents a team of players.
    """
    def __init__(self, team_id: str, name: str):
        if not isinstance(team_id, str) or not team_id.strip():
            raise ValueError("team_id must be a non-empty string.")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name must be a non-empty string.")
        self.team_id = team_id
        self.name = name
        self.players: List[Player] = []
        self.score: int = 0
        self.tricks_won: int = 0
        self.mendicots_won: int = 0 # Fives or tens captured depending on rules
        self.collected_mendi_cards: List['Card'] = [] # specific mendi cards captured

    def add_player(self, player: Player) -> None:
        """
        Adds a player to the team.
        """
        if not isinstance(player, Player):
            raise ValueError("player must be a Player instance.")
        self.players.append(player)
        player.team_id = self.team_id

    def __str__(self):
        player_names = ", ".join([p.name for p in self.players])
        return f"Team {self.name} (Players: {player_names})"


class TeamAssigner:
    """
    Handles assigning players to teams based on the number of players.
    """
    
    @staticmethod
    def assign_teams(players: List[Player], team_names: Dict[str, str] = None) -> List[Team]:
        """
        Assigns players to teams.
        
        Assumes alternating seating arrangement around the table:
        Team A: Player 0, Player 2, Player 4...
        Team B: Player 1, Player 3, Player 5...
        
        Supports 4, 6, and 8 players as 2 opposing teams.
        
        Args:
            players: A list of Player objects in table seating order.
            team_names: Optional dictionary mapping team IDs to their custom names.
            
        Returns:
            A list of Team objects with assigned players.
            
        Raises:
            ValueError: If the number of players is not 4, 6, or 8, or if any elements are invalid.
        """
        num_players = len(players)
        
        if num_players not in [4, 6, 8]:
            raise ValueError("Mendicot currently only supports 4, 6, or 8 players.")
            
        if not all(isinstance(p, Player) for p in players):
            raise ValueError("All players in the list must be Player instances.")
            
        player_ids = [p.player_id for p in players]
        if len(set(player_ids)) != num_players:
            raise ValueError("All players must have unique player IDs.")
            
        team_a_name = team_names.get("team_a", "Team A") if team_names else "Team A"
        team_b_name = team_names.get("team_b", "Team B") if team_names else "Team B"
        
        team_a = Team(team_id="team_a", name=team_a_name)
        team_b = Team(team_id="team_b", name=team_b_name)
        
        for i, player in enumerate(players):
            if i % 2 == 0:
                team_a.add_player(player)
            else:
                team_b.add_player(player)
                
        return [team_a, team_b]
