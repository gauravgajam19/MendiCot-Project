import { describe, it, expect, beforeEach } from 'vitest';
import { GameState } from '../frontend/js/state.js';

describe('GameState', () => {
  let state;

  beforeEach(() => {
    state = new GameState();
  });

  it('should initialize with default empty values', () => {
    expect(state.playerId).toBeNull();
    expect(state.playerName).toBeNull();
    expect(state.roomId).toBeNull();
    expect(state.connectionStatus).toBe('DISCONNECTED');
    expect(state.serverState).toBeNull();
    expect(state.roomPlayers).toEqual([]);
  });

  it('should update player and dispatch playerchange event', () => {
    let firedEvent = null;
    state.addEventListener('playerchange', (e) => {
      firedEvent = e.detail;
    });

    state.setPlayer('p-123', 'Alice');
    expect(state.playerId).toBe('p-123');
    expect(state.playerName).toBe('Alice');
    expect(firedEvent).toEqual({ id: 'p-123', name: 'Alice' });
  });

  it('should update room ID and dispatch roomchange event', () => {
    let firedEvent = null;
    state.addEventListener('roomchange', (e) => {
      firedEvent = e.detail;
    });

    state.setRoomId('ROOM-ABC');
    expect(state.roomId).toBe('ROOM-ABC');
    expect(firedEvent).toEqual({ roomId: 'ROOM-ABC' });
  });

  it('should update connection status and dispatch connectionchange event', () => {
    let firedEvent = null;
    state.addEventListener('connectionchange', (e) => {
      firedEvent = e.detail;
    });

    state.setConnectionStatus('CONNECTED');
    expect(state.connectionStatus).toBe('CONNECTED');
    expect(firedEvent).toEqual({ status: 'CONNECTED' });
  });

  it('should ingest server state and dispatch statechange event', () => {
    let firedEvent = null;
    state.addEventListener('statechange', (e) => {
      firedEvent = e.detail;
    });

    const mockPayload = {
      state: 'PLAYING',
      players: [{ player_id: 'alice', hand: [] }],
      teams: []
    };

    state.updateFromServer(mockPayload);
    expect(state.serverState).toEqual(mockPayload);
    expect(firedEvent).toEqual(mockPayload);
  });

  it('should manage room players list correctly', () => {
    let changeCount = 0;
    state.addEventListener('roomchange', () => {
      changeCount++;
    });

    // Add player
    state.addRoomPlayer('p1');
    expect(state.roomPlayers).toEqual(['p1']);
    expect(changeCount).toBe(1);

    // Duplicate add should be ignored
    state.addRoomPlayer('p1');
    expect(state.roomPlayers).toEqual(['p1']);
    expect(changeCount).toBe(1); // remain 1

    // Add another
    state.addRoomPlayer('p2');
    expect(state.roomPlayers).toEqual(['p1', 'p2']);
    expect(changeCount).toBe(2);

    // Remove player
    state.removeRoomPlayer('p1');
    expect(state.roomPlayers).toEqual(['p2']);
    expect(changeCount).toBe(3);

    // Clear
    state.clearRoomPlayers();
    expect(state.roomPlayers).toEqual([]);
    expect(changeCount).toBe(4);
  });

  it('should reset all states back to defaults', () => {
    state.setPlayer('p1', 'Alice');
    state.setRoomId('room1');
    state.setConnectionStatus('CONNECTED');
    state.addRoomPlayer('p1');
    state.updateFromServer({ state: 'PLAYING' });

    let eventsFired = [];
    state.addEventListener('playerchange', () => eventsFired.push('player'));
    state.addEventListener('roomchange', () => eventsFired.push('room'));
    state.addEventListener('connectionchange', () => eventsFired.push('connection'));
    state.addEventListener('statechange', () => eventsFired.push('state'));

    state.reset();

    expect(state.playerId).toBeNull();
    expect(state.roomId).toBeNull();
    expect(state.connectionStatus).toBe('DISCONNECTED');
    expect(state.serverState).toBeNull();
    expect(state.roomPlayers).toEqual([]);
    expect(eventsFired).toEqual(expect.arrayContaining(['player', 'room', 'connection', 'state']));
  });

  describe('Derived Getters', () => {
    const mockSyncState = {
      state: 'DEALING',
      players: [
        { player_id: 'alice', name: 'Alice', hand: [{ suit: 'HEARTS', rank: 'TEN' }], hand_size: 1 },
        { player_id: 'bob', name: 'Bob', hand: [], hand_size: 1 }
      ],
      teams: [
        { team_id: 'team_a', name: 'Team Alpha', players: ['alice', 'charlie'], tricks_won: 0, mendicots_won: 0 },
        { team_id: 'team_b', name: 'Team Beta', players: ['bob', 'david'], tricks_won: 0, mendicots_won: 0 }
      ],
      current_turn_player_id: 'alice',
      current_trick: { cards_played: [] },
      trump_suit: 'HEARTS',
      winning_team: 'team_a'
    };

    beforeEach(() => {
      state.setPlayer('alice', 'Alice');
      state.updateFromServer(mockSyncState);
    });

    it('should get gamePhase', () => {
      expect(state.gamePhase).toBe('DEALING');
    });

    it('should get myHand', () => {
      expect(state.myHand).toEqual([{ suit: 'HEARTS', rank: 'TEN' }]);
    });

    it('should get myTeam', () => {
      expect(state.myTeam).toEqual(mockSyncState.teams[0]);
    });

    it('should calculate isMyTurn correctly', () => {
      expect(state.isMyTurn).toBe(true);

      // Change player ID to someone else
      state.setPlayer('bob', 'Bob');
      expect(state.isMyTurn).toBe(false);
    });

    it('should get currentTurnPlayerId', () => {
      expect(state.currentTurnPlayerId).toBe('alice');
    });

    it('should get players', () => {
      expect(state.players).toEqual(mockSyncState.players);
    });

    it('should get teams', () => {
      expect(state.teams).toEqual(mockSyncState.teams);
    });

    it('should get currentTrick', () => {
      expect(state.currentTrick).toEqual(mockSyncState.current_trick);
    });

    it('should get trumpSuit', () => {
      expect(state.trumpSuit).toBe('HEARTS');
    });

    it('should get winningTeam', () => {
      expect(state.winningTeam).toBe('team_a');
    });
  });
});
