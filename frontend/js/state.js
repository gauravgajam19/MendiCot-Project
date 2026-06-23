/**
 * GameState — server-authoritative state container for MendiCot.
 *
 * The frontend is a *dumb renderer*. This class holds exactly:
 *   1. Local identity (playerId / playerName) — set once at login.
 *   2. Connection status — tracked by the WebSocket layer.
 *   3. The latest ROOM_SNAPSHOT received from the server.
 *
 * It NEVER constructs, merges, or patches state on its own.
 * Every derived getter reads directly from the server snapshot.
 *
 * Extends EventTarget so consumers can listen for:
 *   snapshotchange  — a new ROOM_SNAPSHOT arrived
 *   playerchange    — local identity changed
 *   connectionchange — WebSocket status changed
 */

export class GameState extends EventTarget {
  /** @type {string|null} */
  playerId = null;

  /** @type {string|null} */
  playerName = null;

  /** @type {string} */
  connectionStatus = 'DISCONNECTED';

  /** @type {object|null} — latest ROOM_SNAPSHOT from the server */
  roomSnapshot = null;

  /* ------------------------------------------------------------------ */
  /*  Mutators                                                          */
  /* ------------------------------------------------------------------ */

  /**
   * Set the current player identity (called once at login).
   * @param {string} id
   * @param {string} name
   */
  setPlayer(id, name) {
    this.playerId = id;
    this.playerName = name;
    sessionStorage.setItem('playerId', id);
    sessionStorage.setItem('playerName', name);
    this.dispatchEvent(new CustomEvent('playerchange', { detail: { id, name } }));
  }

  /**
   * Update the WebSocket connection status.
   * @param {string} status
   */
  setConnectionStatus(status) {
    this.connectionStatus = status;
    this.dispatchEvent(new CustomEvent('connectionchange', { detail: { status } }));
  }

  /**
   * Replace the entire room snapshot with the latest from the server.
   * This is the ONLY way room/game state enters the frontend.
   * @param {object} snapshot
   */
  updateFromSnapshot(snapshot) {
    this.roomSnapshot = snapshot;
    if (snapshot && snapshot.room_id) {
      sessionStorage.setItem('roomId', snapshot.room_id);
    }
    this.dispatchEvent(new CustomEvent('snapshotchange', { detail: snapshot }));
  }

  /** Reset all state to initial values (e.g. on logout). */
  reset() {
    this.playerId = null;
    this.playerName = null;
    this.connectionStatus = 'DISCONNECTED';
    this.roomSnapshot = null;

    sessionStorage.removeItem('playerId');
    sessionStorage.removeItem('playerName');
    sessionStorage.removeItem('roomId');

    this.dispatchEvent(new CustomEvent('playerchange', { detail: null }));
    this.dispatchEvent(new CustomEvent('connectionchange', { detail: { status: 'DISCONNECTED' } }));
    this.dispatchEvent(new CustomEvent('snapshotchange', { detail: null }));
  }

  /** Clear only the room state when kicked or gracefully leaving a room. */
  clearRoom() {
    this.roomSnapshot = null;
    sessionStorage.removeItem('roomId');
    this.dispatchEvent(new CustomEvent('snapshotchange', { detail: null }));
  }

  /** Set the room ID (used by profile page leave functionality). */
  setRoomId(roomId) {
    if (roomId) {
      sessionStorage.setItem('roomId', roomId);
    } else {
      sessionStorage.removeItem('roomId');
    }
  }

  /** Clear room players list (used by profile page leave functionality). */
  clearRoomPlayers() {
    // This is a no-op since roomPlayers is derived from roomSnapshot
    // The method exists for API compatibility
  }

  /** Restore session from sessionStorage on browser refresh. */
  restoreSession() {
    const savedId = sessionStorage.getItem('playerId');
    const savedName = sessionStorage.getItem('playerName');

    if (savedId && savedName) {
      this.playerId = savedId;
      this.playerName = savedName;
      this.dispatchEvent(new CustomEvent('playerchange', { detail: { id: savedId, name: savedName } }));
      return true;
    }
    return false;
  }

  /* ------------------------------------------------------------------ */
  /*  Derived getters — all read from roomSnapshot                      */
  /* ------------------------------------------------------------------ */

  /** @returns {string|null} Room ID from the server snapshot. */
  get roomId() {
    return this.roomSnapshot?.room_id ?? null;
  }

  /** @returns {string|null} The host ID of the room. */
  get hostId() {
    return this.roomSnapshot?.host_id ?? null;
  }

  /** @returns {number|null} Game mode (4, 6, or 8). */
  get gameMode() {
    return this.roomSnapshot?.game_mode ?? null;
  }

  /** @returns {number|null} Maximum players for this room. */
  get maxPlayers() {
    return this.roomSnapshot?.max_players ?? null;
  }

  /** @returns {string[]} Ordered player IDs from the server. */
  get roomPlayers() {
    return this.roomSnapshot?.players ?? [];
  }

  /** @returns {number} Current player count. */
  get playerCount() {
    return this.roomSnapshot?.player_count ?? 0;
  }

  /** @returns {string|null} Room status: 'waiting' or 'playing'. */
  get status() {
    return this.roomSnapshot?.status ?? null;
  }

  /** @returns {object} Dictionary mapping player IDs to team IDs. */
  get teamAssignments() {
    return this.roomSnapshot?.team_assignments ?? {};
  }

  /** @returns {object} Dictionary mapping team IDs to team names. */
  get teamNames() {
    return this.roomSnapshot?.team_names ?? { team_a: "", team_b: "" };
  }

  /** @returns {object} Dictionary mapping team IDs to finalized status. */
  get teamNamesFinalized() {
    return this.roomSnapshot?.team_names_finalized ?? { team_a: false, team_b: false };
  }

  /** @returns {object} Dictionary mapping player IDs to boolean connected status. */
  get playerStatus() {
    return this.roomSnapshot?.player_status ?? {};
  }

  /** @returns {object|null} The game_state sub-object (only when playing). */
  get serverState() {
    return this.roomSnapshot?.game_state ?? null;
  }

  /** @returns {string|null} Current game phase (WAITING, DEALING, PLAYING, …). */
  get gamePhase() {
    return this.serverState?.state ?? null;
  }

  /** @returns {Array} Cards in the local player's hand. */
  get myHand() {
    if (!this.serverState?.players) return [];
    const me = this.serverState.players.find((p) => p.player_id === this.playerId);
    return me?.hand ?? [];
  }

  /** @returns {object|null} Team object the local player belongs to. */
  get myTeam() {
    if (!this.serverState?.teams) return null;
    return this.serverState.teams.find((t) => t.players.includes(this.playerId)) ?? null;
  }

  /** @returns {boolean} True when it's the local player's turn. */
  get isMyTurn() {
    return this.serverState?.current_turn_player_id === this.playerId;
  }

  /** @returns {string|null} Player ID whose turn it is. */
  get currentTurnPlayerId() {
    return this.serverState?.current_turn_player_id ?? null;
  }

  /** @returns {Array} All players from latest game state. */
  get players() {
    return this.serverState?.players ?? [];
  }

  /** @returns {Array} All teams from latest game state. */
  get teams() {
    return this.serverState?.teams ?? [];
  }

  /** @returns {object|null} Current trick data. */
  get currentTrick() {
    return this.serverState?.current_trick ?? null;
  }

  /** @returns {string|null} Current trump suit. */
  get trumpSuit() {
    return this.serverState?.trump_suit ?? null;
  }

  /** @returns {string|null} Winning team ID (set at MATCH_OVER). */
  get winningTeam() {
    return this.serverState?.winning_team ?? null;
  }
}
