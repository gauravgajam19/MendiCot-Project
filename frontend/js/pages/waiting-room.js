/**
 * waiting-room.js — Waiting Room page module
 *
 * Renders the waiting room entirely from the server's ROOM_SNAPSHOT.
 * The frontend never maintains its own player list.
 *
 * DOM elements:
 *   #waiting-room-code-display – displays the current room code
 *   #waiting-copy-code-btn     – copies room code to clipboard
 *   #waiting-seats-container   – container for dynamically generated seats
 *   #waiting-player-count      – "X / N players" text
 *   #waiting-start-btn         – starts the game (enabled when full)
 *   #waiting-leave-btn         – leaves the room
 */

import { showToast } from '../components/toast.js';

/** @type {HTMLElement} */
let codeDisplay;
/** @type {HTMLButtonElement} */
let copyBtn;

/** @type {HTMLElement} */
let playerCount;
/** @type {HTMLButtonElement} */
let startBtn;
/** @type {HTMLButtonElement} */
let leaveBtn;

/** Bound handler reference so we can remove it on leave. */
let snapshotHandler = null;

/**
 * Render seats based on the server snapshot by updating static HTML elements.
 * @param {import('../state.js').GameState} state
 */
function renderSeats(state) {
  console.log('[TRACE] E) renderLobby() called');

  const players    = state.roomPlayers;
  console.log('[TRACE] F) renderLobby() actual players array:', JSON.stringify(players));
  const maxPlayers = state.maxPlayers || 4;

  for (let i = 0; i < maxPlayers; i++) {
    const seat = document.getElementById(`waiting-seat-${i}`);
    if (!seat) continue;

    const playerId = players[i] || null;

    if (playerId) {
      seat.classList.add('occupied');
      seat.innerHTML = `
        <div class="seat-avatar">${playerId.charAt(0).toUpperCase()}</div>
        <div class="seat-name">${playerId}</div>
      `;
    } else {
      seat.classList.remove('occupied');
      seat.innerHTML = `
        <div class="seat-avatar">?</div>
        <div class="seat-name">Waiting...</div>
      `;
    }
  }

  // Update player count display
  if (playerCount) {
    playerCount.textContent = `${players.length} / ${maxPlayers} players`;
  }

  // Enable/disable start button
  if (startBtn) {
    startBtn.disabled = players.length !== maxPlayers;
  }
}

/**
 * Called once on startup. Wires button handlers.
 */
export function init(state, ws, router) {
  codeDisplay    = document.getElementById('waiting-room-code-display');
  copyBtn        = document.getElementById('waiting-copy-code-btn');
  playerCount    = document.getElementById('waiting-player-count');
  startBtn       = document.getElementById('waiting-start-btn');
  leaveBtn       = document.getElementById('waiting-leave-btn');



  // Copy room code to clipboard
  copyBtn.addEventListener('click', () => {
    const code = state.roomId || '';
    if (navigator.clipboard) {
      navigator.clipboard.writeText(code).then(() => {
        showToast('Code copied!');
      }).catch(() => {
        showToast('Failed to copy code.', 'error');
      });
    } else {
      showToast('Clipboard not available.', 'error');
    }
  });

  // Start game (only works when room is full)
  startBtn.addEventListener('click', () => {
    if (state.playerCount === state.maxPlayers) {
      ws.send('START_GAME', state.roomId);
    }
  });

  // Leave room
  leaveBtn.addEventListener('click', () => {
    ws.send('LEAVE_ROOM', state.roomId);
    router.navigate('create-room');
  });
}

/**
 * Called when the waiting room becomes active.
 */
export function onEnter(state, _ws, _router) {
  // Display room code from snapshot
  if (codeDisplay) {
    codeDisplay.textContent = state.roomId || '—';
  }

  // Initial render
  renderSeats(state);

  // Listen for snapshot changes to re-render seats in real time
  snapshotHandler = () => {
    console.log('[TRACE] D) waiting-room.js received snapshotchange');
    // Update room code display in case snapshot arrived after page entered
    if (codeDisplay && state.roomId) {
      codeDisplay.textContent = state.roomId;
    }
    renderSeats(state);
  };
  state.addEventListener('snapshotchange', snapshotHandler);
}

/**
 * Called when navigating away from the waiting room.
 */
export function onLeave(state, _ws, _router) {
  if (snapshotHandler) {
    state.removeEventListener('snapshotchange', snapshotHandler);
    snapshotHandler = null;
  }
}
