/**
 * game.js — Game page module (most complex page)
 *
 * Responsible for rendering the full game state received from the server:
 *   - Player seats (bottom = me, left/top/right = opponents)
 *   - My hand (playable cards when it's my turn)
 *   - Trick area (cards played in current trick)
 *   - Scoreboard, trump badge, turn indicator, timer
 *   - Game-over overlay
 *
 * DOM elements: see inline references below.
 */

import { createCard } from '../components/card-ui.js';
import { getSuitSymbol } from '../components/suit-renderer.js';
import { updateScoreboard } from '../components/scoreboard.js';
import { startTimer, resetTimer } from '../components/timer.js';
import { updateTurnIndicator } from '../components/turn-indicator.js';
import { showToast } from '../components/toast.js';

// ── DOM references ──────────────────────────────────────────────────────────
let trumpBadge, trumpSuitEl;
let trickArea, trickCards;
let myHandEl;
let seatTop, seatLeft, seatRight, seatBottom;
let seatTopName, seatLeftName, seatRightName;
let seatTopCount, seatLeftCount, seatRightCount;
let seatTopHand, seatLeftHand, seatRightHand;
let turnIndicatorEl;
let gameOverOverlay, gameOverTitle, gameOverScores, gameOverHomeBtn;

// ── Internal tracking ───────────────────────────────────────────────────────
/** Track the previous turn player so we only reset the timer on change. */
let prevTurnPlayerId = null;

/** Bound statechange handler reference. */
let stateChangeHandler = null;

// ── Seat mapping helpers ────────────────────────────────────────────────────

/**
 * Map players to seats relative to the current player.
 * Bottom is always the local player.
 *
 * @param {Array} players
 * @param {string} myId
 * @returns {{ bottom: Object|null, right: Object|null, top: Object|null, left: Object|null }}
 */
function mapSeats(players, myId) {
  if (!players || players.length === 0) {
    return { bottom: null, right: null, top: null, left: null };
  }

  const myIndex = players.findIndex((p) => p.player_id === myId);
  if (myIndex === -1) {
    return { bottom: null, right: null, top: null, left: null };
  }

  return {
    bottom: players[myIndex],
    right:  players[(myIndex + 1) % 4] || null,
    top:    players[(myIndex + 2) % 4] || null,
    left:   players[(myIndex + 3) % 4] || null,
  };
}

/**
 * Determine which seat position a given player occupies.
 * @param {string} playerId
 * @param {Object} seatMap  Output of mapSeats()
 * @returns {'bottom'|'right'|'top'|'left'|null}
 */
function getSeatPosition(playerId, seatMap) {
  for (const [pos, player] of Object.entries(seatMap)) {
    if (player && player.player_id === playerId) return pos;
  }
  return null;
}

// ── Render functions ────────────────────────────────────────────────────────

/**
 * Render a single opponent seat (name, card count, face-down cards, turn class).
 */
function renderOpponentSeat(player, nameEl, countEl, handEl, seatEl, currentTurnId, state) {
  if (!player) {
    if (nameEl)  nameEl.textContent = '';
    if (countEl) countEl.textContent = '';
    if (handEl)  handEl.innerHTML = '';
    if (seatEl) {
      seatEl.classList.remove('active-turn');
      seatEl.classList.remove('disconnected');
    }
    return;
  }

  if (nameEl) {
    const isConnected = state.playerStatus[player.player_id] !== false;
    nameEl.textContent = player.player_id + ' ';
    if (!isConnected) {
      const discBadge = document.createElement('span');
      discBadge.title = 'Disconnected';
      discBadge.textContent = '🔌';
      nameEl.appendChild(discBadge);
    }
  }

  const cardCount = player.hand_size ?? 0;
  if (countEl) {
    countEl.textContent = `${cardCount} card${cardCount !== 1 ? 's' : ''}`;
  }

  // Render face-down cards
  if (handEl) {
    handEl.innerHTML = '';
    for (let i = 0; i < cardCount; i++) {
      const card = createCard(null, { faceDown: true, size: 'small' });
      handEl.appendChild(card);
    }
  }

  // Active turn & connection status highlight
  if (seatEl) {
    if (currentTurnId === player.player_id) {
      seatEl.classList.add('active-turn');
    } else {
      seatEl.classList.remove('active-turn');
    }
    
    if (state.playerStatus[player.player_id] === false) {
      seatEl.classList.add('disconnected');
    } else {
      seatEl.classList.remove('disconnected');
    }
  }
}

/**
 * Render the local player's hand with clickable cards when it's their turn.
 */
function renderMyHand(state, ws) {
  if (!myHandEl) return;
  myHandEl.innerHTML = '';

  const hand = state.myHand || [];
  for (const card of hand) {
    const cardEl = createCard(card, {
      playable: state.isMyTurn,
      onClick: () => playCard(card, state, ws),
    });
    myHandEl.appendChild(cardEl);
  }

  // Highlight bottom seat if it's my turn
  if (seatBottom) {
    if (state.isMyTurn) {
      seatBottom.classList.add('active-turn');
    } else {
      seatBottom.classList.remove('active-turn');
    }
  }
}

/**
 * Render the trick area — cards played in the current trick.
 */
function renderTrickArea(state, seatMap) {
  if (!trickCards) return;
  trickCards.innerHTML = '';

  const trick = state.currentTrick;
  if (!trick || !trick.cards_played) return;

  for (const play of trick.cards_played) {
    const wrapper = document.createElement('div');
    wrapper.classList.add('trick-card-wrapper');

    // Determine seat position for CSS placement
    const pos = getSeatPosition(play.player_id, seatMap);
    if (pos) {
      wrapper.classList.add(`trick-pos-${pos}`);
    }

    // Player name label
    const label = document.createElement('div');
    label.classList.add('trick-card-label');
    label.textContent = play.player_id;
    wrapper.appendChild(label);

    // The card itself
    const cardEl = createCard(
      { suit: play.card.suit, rank: play.card.rank },
      { size: 'small' }
    );
    wrapper.appendChild(cardEl);

    trickCards.appendChild(wrapper);
  }
}

/**
 * Update the trump suit badge.
 */
function renderTrumpBadge(state) {
  if (!trumpBadge || !trumpSuitEl) return;

  const suit = state.trumpSuit;
  if (suit) {
    trumpBadge.classList.remove('hidden');
    const symbol = getSuitSymbol(suit);
    trumpSuitEl.textContent = symbol;
    
    // Clear old suit classes
    trumpSuitEl.className = 'trump-suit';
    trumpSuitEl.classList.add(`suit-${suit.toLowerCase()}`);
  } else {
    trumpBadge.classList.add('hidden');
  }
}

/**
 * Render the game-over overlay when the match is finished.
 */
function renderGameOver(state) {
  if (!gameOverOverlay) return;

  if (state.gamePhase !== 'MATCH_OVER') {
    gameOverOverlay.classList.add('hidden');
    return;
  }

  gameOverOverlay.classList.remove('hidden');

  // Determine outcome
  const myTeamId   = state.myTeam?.team_id;
  const winnerId   = state.winningTeam;

  if (gameOverTitle) {
    if (winnerId === null || winnerId === undefined) {
      gameOverTitle.textContent = '🤝 Draw';
    } else if (winnerId === myTeamId) {
      gameOverTitle.textContent = '🎉 Victory!';
    } else {
      gameOverTitle.textContent = '😔 Defeat';
    }
  }

  // Show final scores for both teams
  if (gameOverScores) {
    gameOverScores.innerHTML = '';
    const teams = state.teams || [];
    for (const team of teams) {
      const row = document.createElement('div');
      row.classList.add('game-over-team-row');

      const isMyTeam = team.team_id === myTeamId;
      if (isMyTeam) row.classList.add('my-team');

      const nameEl = document.createElement('span');
      nameEl.className = 'team-name';
      nameEl.textContent = team.name || team.team_id;

      const tricksEl = document.createElement('span');
      tricksEl.className = 'team-tricks';
      tricksEl.textContent = `Tricks: ${team.tricks_won ?? 0}`;

      const mendiEl = document.createElement('span');
      mendiEl.className = 'team-mendicots';
      mendiEl.textContent = `Mendicots: ${team.mendicots_won ?? 0} `;

      // Mendi suit icons
      const mendiCards = team.collected_mendi_cards || [];
      if (mendiCards.length > 0) {
        const trackerEl = document.createElement('span');
        trackerEl.className = 'mendi-tracker';
        trackerEl.style.marginLeft = '8px';
        trackerEl.style.fontSize = '0.9em';
        for (const card of mendiCards) {
          const suit = card.suit ? card.suit.toLowerCase() : '';
          const symbol = getSuitSymbol(card.suit);
          const iconEl = document.createElement('span');
          iconEl.className = `mendi-tracker-icon suit-${suit}`;
          iconEl.textContent = symbol;
          trackerEl.appendChild(iconEl);
        }
        mendiEl.appendChild(trackerEl);
      }

      row.appendChild(nameEl);
      row.appendChild(tricksEl);
      row.appendChild(mendiEl);
      gameOverScores.appendChild(row);
    }
  }
}

// ── Main render orchestrator ────────────────────────────────────────────────

/**
 * Master render function. Called on every statechange event.
 * Reads the full server state and updates every part of the game UI.
 */
function renderGameState(state, ws) {
  const players = state.players || [];
  const seatMap = mapSeats(players, state.playerId);

  // 1. Opponent seats
  renderOpponentSeat(
    seatMap.top,
    seatTopName, seatTopCount, seatTopHand, seatTop,
    state.currentTurnPlayerId, state
  );
  renderOpponentSeat(
    seatMap.left,
    seatLeftName, seatLeftCount, seatLeftHand, seatLeft,
    state.currentTurnPlayerId, state
  );
  renderOpponentSeat(
    seatMap.right,
    seatRightName, seatRightCount, seatRightHand, seatRight,
    state.currentTurnPlayerId, state
  );

  // 2. My hand
  renderMyHand(state, ws);

  // 3. Trick area
  renderTrickArea(state, seatMap);

  // 4. Scoreboard
  updateScoreboard(state.teams, state.myTeam?.team_id);

  // 5. Trump badge
  renderTrumpBadge(state);

  // 6. Turn indicator
  updateTurnIndicator(state.currentTurnPlayerId, state.playerId, state.players);

  // 7. Timer — reset only when the active turn changes
  const currentTurn = state.currentTurnPlayerId;
  if (currentTurn !== prevTurnPlayerId) {
    prevTurnPlayerId = currentTurn;
    resetTimer();
    if (currentTurn) {
      startTimer();
    }
  }

  // 8. Game over
  renderGameOver(state);
}

// ── Card play action ────────────────────────────────────────────────────────

/**
 * Send a PLAY_CARD action to the server. No client-side validation —
 * the server is authoritative.
 */
function playCard(card, state, ws) {
  ws.send('PLAY_CARD', state.roomId, { suit: card.suit, rank: card.rank });
}

// ── Page lifecycle ──────────────────────────────────────────────────────────

/**
 * Called once on startup.
 */
export function init(state, ws, router) {
  // Cache DOM references
  trumpBadge      = document.getElementById('game-trump-badge');
  trumpSuitEl     = document.getElementById('game-trump-suit');
  trickArea       = document.getElementById('trick-area');
  trickCards      = document.getElementById('trick-cards');
  myHandEl        = document.getElementById('my-hand');

  seatTop         = document.getElementById('seat-top');
  seatLeft        = document.getElementById('seat-left');
  seatRight       = document.getElementById('seat-right');
  seatBottom      = document.getElementById('seat-bottom');

  seatTopName     = document.getElementById('seat-top-name');
  seatLeftName    = document.getElementById('seat-left-name');
  seatRightName   = document.getElementById('seat-right-name');

  seatTopCount    = document.getElementById('seat-top-count');
  seatLeftCount   = document.getElementById('seat-left-count');
  seatRightCount  = document.getElementById('seat-right-count');

  seatTopHand     = document.getElementById('seat-top-hand');
  seatLeftHand    = document.getElementById('seat-left-hand');
  seatRightHand   = document.getElementById('seat-right-hand');

  turnIndicatorEl = document.getElementById('turn-indicator');

  gameOverOverlay = document.getElementById('game-over-overlay');
  gameOverTitle   = document.getElementById('game-over-title');
  gameOverScores  = document.getElementById('game-over-scores');
  gameOverHomeBtn = document.getElementById('game-over-home-btn');

  // Game-over → back to create-room
  if (gameOverHomeBtn) {
    gameOverHomeBtn.addEventListener('click', () => {
      state.reset();
      router.navigate('create-room');
    });
  }

  // Listen for state changes → re-render
  stateChangeHandler = () => renderGameState(state, ws);
  state.addEventListener('snapshotchange', stateChangeHandler);
}

/**
 * Called when the game page becomes the active page.
 */
export function onEnter(state, ws, _router) {
  // Reset turn tracking
  prevTurnPlayerId = null;

  // If we already have state, do an initial render
  if (state.serverState) {
    renderGameState(state, ws);
  }

  // Hide game-over overlay initially
  if (gameOverOverlay) {
    gameOverOverlay.classList.add('hidden');
  }
}

/**
 * Called when navigating away from the game page.
 */
export function onLeave(state, _ws, _router) {
  // Stop the timer
  resetTimer();
  prevTurnPlayerId = null;

  // Remove event listener to prevent memory leak
  if (stateChangeHandler) {
    state.removeEventListener('snapshotchange', stateChangeHandler);
    stateChangeHandler = null;
  }
}
