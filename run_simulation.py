#!/usr/bin/env python3
"""
MendiCot Match Simulator
Simulates 1000 complete games of MendiCot to verify correctness of card dealing,
turn progression, trick winner logic, score calculation, and state transitions.
"""
import random
import sys
from typing import List, Tuple, Optional

from mendicot.core.game.engine import GameEngine
from mendicot.core.game.state import GameState
from mendicot.core.models.player import Player
from mendicot.core.models.card import Card, Suit, Rank


def determine_expected_winner(
    cards_played: List[Tuple[Player, Card]],
    trump_suit: Optional[Suit],
    lead_suit: Suit
) -> Player:
    """
    Independent implementation of MendiCot trick winner logic to verify engine results.
    """
    winning_player, winning_card = cards_played[0]

    for player, card in cards_played[1:]:
        if trump_suit:
            if card.suit == trump_suit:
                if winning_card.suit != trump_suit or card.rank.value > winning_card.rank.value:
                    winning_card = card
                    winning_player = player
            elif card.suit == lead_suit and winning_card.suit != trump_suit:
                if card.rank.value > winning_card.rank.value:
                    winning_card = card
                    winning_player = player
        else:
            if card.suit == lead_suit and winning_card.suit == lead_suit:
                if card.rank.value > winning_card.rank.value:
                    winning_card = card
                    winning_player = player

    return winning_player


def simulate_single_match(match_id: int) -> Tuple[bool, List[str]]:
    """
    Simulates a single complete MendiCot match, asserting correctness at each step.
    Returns (success_boolean, list_of_error_messages).
    """
    errors = []

    # 1. State transitions test: Initial state WAITING
    players = [
        Player("p1", "Player 1"),
        Player("p2", "Player 2"),
        Player("p3", "Player 3"),
        Player("p4", "Player 4")
    ]
    
    engine = GameEngine(players)
    if engine.state != GameState.WAITING:
        errors.append(f"Match {match_id}: Expected initial state WAITING, got {engine.state}")

    # Illegal action test: Cannot play card in WAITING state
    dummy_card = Card(Suit.SPADES, Rank.ACE)
    try:
        engine.play_card("p1", dummy_card)
        errors.append(f"Match {match_id}: Illegal play allowed during WAITING state.")
    except ValueError:
        pass  # Expected behavior
    except Exception as e:
        errors.append(f"Match {match_id}: Unexpected exception playing card in WAITING: {e}")

    # Start the game
    try:
        engine.start_game()
    except Exception as e:
        errors.append(f"Match {match_id}: Failed to start game: {e}")
        return False, errors

    # State transitions test: PLAYING
    if engine.state != GameState.PLAYING:
        errors.append(f"Match {match_id}: Expected state PLAYING after start_game, got {engine.state}")

    # 2. Card Dealing Checks
    all_dealt_cards = []
    for p in engine.players:
        if len(p.hand) != 13:
            errors.append(f"Match {match_id}: Player {p.name} has {len(p.hand)} cards instead of 13")
        all_dealt_cards.extend(p.hand)

    if len(all_dealt_cards) != 52:
        errors.append(f"Match {match_id}: Dealt total of {len(all_dealt_cards)} cards instead of 52")

    # Check for duplicate card objects/values
    seen_cards = set()
    for card in all_dealt_cards:
        card_repr = (card.suit, card.rank)
        if card_repr in seen_cards:
            errors.append(f"Match {match_id}: Duplicate card dealt: {card}")
        seen_cards.add(card_repr)

    if len(engine.deck) != 0:
        errors.append(f"Match {match_id}: Deck is not empty after dealing, size = {len(engine.deck)}")

    # 3. Turn progression, Trick winner logic & Score calculation simulation
    expected_turn_idx = engine.current_turn_index

    # 13 tricks in a match
    for trick_num in range(1, 14):
        if engine.state != GameState.PLAYING:
            errors.append(f"Match {match_id} Trick {trick_num}: State is {engine.state} instead of PLAYING")
            break

        if engine.current_trick is None:
            errors.append(f"Match {match_id} Trick {trick_num}: current_trick is None")
            break

        trick_lead_player = engine.players[expected_turn_idx]
        if engine.current_trick.lead_player != trick_lead_player:
            errors.append(
                f"Match {match_id} Trick {trick_num}: Expected trick lead player "
                f"{trick_lead_player.player_id}, got {engine.current_trick.lead_player.player_id}"
            )

        trick_cards_played = []

        # 4 cards per trick
        for play_num in range(1, 5):
            current_player = engine.players[expected_turn_idx]

            # Turn progression check: Verify engine agrees with current player turn index
            if engine.current_turn_index != expected_turn_idx:
                errors.append(
                    f"Match {match_id} Trick {trick_num} Play {play_num}: "
                    f"Engine turn index is {engine.current_turn_index}, expected {expected_turn_idx}"
                )

            # Choose a card to play legally
            player_hand = current_player.hand
            if not player_hand:
                errors.append(f"Match {match_id} Trick {trick_num}: Player {current_player.player_id} has empty hand.")
                break

            lead_suit = engine.current_trick.lead_suit
            if lead_suit is not None:
                # Must follow suit if possible
                matching_suit_cards = [c for c in player_hand if c.suit == lead_suit]
                if matching_suit_cards:
                    card_to_play = random.choice(matching_suit_cards)
                else:
                    card_to_play = random.choice(player_hand)
            else:
                # Starting card of the trick can be anything
                card_to_play = random.choice(player_hand)

            # Record for expected winner calculation
            trick_cards_played.append((current_player, card_to_play))

            # Play the card
            try:
                engine.play_card(current_player.player_id, card_to_play)
            except Exception as e:
                errors.append(
                    f"Match {match_id} Trick {trick_num} Play {play_num}: "
                    f"play_card exception for player {current_player.player_id}: {e}"
                )
                break

            # Turn progression check: Verify next turn index after play (for plays 1-3)
            if play_num < 4:
                expected_turn_idx = (expected_turn_idx + 1) % 4
                if engine.current_turn_index != expected_turn_idx:
                    errors.append(
                        f"Match {match_id} Trick {trick_num} Play {play_num}: "
                        f"After play, turn index is {engine.current_turn_index}, expected {expected_turn_idx}"
                    )

        if errors:
            break

        # Trick is now resolved. Let's verify Trick Winner and Score Calculation
        # The engine should have updated turn index to the winner of the resolved trick.
        # Find expected winner
        resolved_lead_suit = trick_cards_played[0][1].suit
        expected_winner = determine_expected_winner(
            trick_cards_played,
            engine.trump_suit,
            resolved_lead_suit
        )

        actual_winner_idx = engine.current_turn_index
        actual_winner = engine.players[actual_winner_idx]

        if actual_winner != expected_winner:
            errors.append(
                f"Match {match_id} Trick {trick_num}: Winner mismatch. "
                f"Expected {expected_winner.player_id}, got {actual_winner.player_id}"
            )

        # Set next trick's start index to trick winner
        expected_turn_idx = actual_winner_idx

    # 4. State Transitions and Score Calculation at MATCH_OVER
    if not errors:
        if engine.state != GameState.MATCH_OVER:
            errors.append(f"Match {match_id}: Expected final state MATCH_OVER, got {engine.state}")

        # Check hands are empty
        for p in engine.players:
            if len(p.hand) != 0:
                errors.append(f"Match {match_id}: Player {p.player_id} has cards remaining at match end.")

        # Check score calculations
        team_a, team_b = engine.teams[0], engine.teams[1]
        
        total_tricks = team_a.tricks_won + team_b.tricks_won
        if total_tricks != 13:
            errors.append(f"Match {match_id}: Total tricks won is {total_tricks} instead of 13")

        total_mendis = team_a.mendicots_won + team_b.mendicots_won
        if total_mendis != 4:
            errors.append(f"Match {match_id}: Total Mendis won is {total_mendis} instead of 4")

        # Verify correct match winner determination
        expected_match_winner = None
        if team_a.mendicots_won > team_b.mendicots_won:
            expected_match_winner = team_a
        elif team_b.mendicots_won > team_a.mendicots_won:
            expected_match_winner = team_b
        else:
            # Tie breaker: tricks won
            if team_a.tricks_won > team_b.tricks_won:
                expected_match_winner = team_a
            elif team_b.tricks_won > team_a.tricks_won:
                expected_match_winner = team_b
            else:
                expected_match_winner = None  # Draw

        if engine.winning_team != expected_match_winner:
            expected_name = expected_match_winner.name if expected_match_winner else "None"
            actual_name = engine.winning_team.name if engine.winning_team else "None"
            errors.append(
                f"Match {match_id}: Winning team mismatch. "
                f"Expected {expected_name}, got {actual_name}"
            )

        # Illegal action test: Cannot play card in MATCH_OVER state
        try:
            engine.play_card("p1", dummy_card)
            errors.append(f"Match {match_id}: Play allowed during MATCH_OVER state.")
        except ValueError:
            pass  # Expected behavior
        except Exception as e:
            errors.append(f"Match {match_id}: Unexpected exception playing card in MATCH_OVER: {e}")

    return len(errors) == 0, errors


def run_simulation(num_matches: int = 1000):
    """
    Runs the 1000-match simulation and outputs results.
    """
    # Seed random for deterministic but comprehensive run if needed
    # We can also keep it random, but seeding helps with reproducibility.
    random.seed(42)

    total_matches = num_matches
    failed_matches = 0
    detected_errors = []

    print(f"Starting MendiCot Simulation of {num_matches} matches...")

    for i in range(1, num_matches + 1):
        success, match_errors = simulate_single_match(i)
        if not success:
            failed_matches += 1
            detected_errors.extend(match_errors)

    # Printing final summary as requested:
    # Total matches run
    # Number of failed matches
    # Detected logic errors
    print("\n" + "=" * 40)
    print("MENDICOT SIMULATION REPORT")
    print("=" * 40)
    print(f"Total matches run: {total_matches}")
    print(f"Number of failed matches: {failed_matches}")
    
    print("Detected logic errors:")
    if detected_errors:
        # Limit to print first 20 errors to avoid flooding console, but list all counts
        for err in detected_errors[:20]:
            print(f" - {err}")
        if len(detected_errors) > 20:
            print(f" ... and {len(detected_errors) - 20} more errors.")
    else:
        print(" None")
    print("=" * 40)

    if failed_matches > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    run_simulation()
