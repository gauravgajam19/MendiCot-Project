/**
 * Turn-indicator component for MendiCot.
 *
 * Shows a pulsing "Your Turn!" when it's the local player's turn,
 * or "{PlayerName}'s Turn" otherwise.
 *
 * Usage:
 *   initTurnIndicator('turn-indicator');
 *   updateTurnIndicator('p1', 'p1', playersArray);
 */

/** @type {HTMLElement|null} */
let container = null;

/** @type {HTMLElement|null} */
let indicatorEl = null;

/**
 * Initialise the turn indicator.
 * @param {string} containerId
 */
export function initTurnIndicator(containerId) {
  container = document.getElementById(containerId);
  if (!container) {
    console.warn(`[TurnIndicator] Container #${containerId} not found`);
    return;
  }

  // Create the indicator element once
  indicatorEl = document.createElement('div');
  indicatorEl.className = 'turn-indicator';
  indicatorEl.innerHTML = '<span class="turn-text"></span>';

  container.innerHTML = '';
  container.appendChild(indicatorEl);
}

/**
 * Update the turn indicator.
 *
 * @param {string|null} currentTurnPlayerId — who has the current turn
 * @param {string|null} myPlayerId          — local player's ID
 * @param {Array<{ player_id: string, name: string }>} players
 */
export function updateTurnIndicator(currentTurnPlayerId, myPlayerId, players) {
  if (!indicatorEl) return;

  if (!currentTurnPlayerId) {
    indicatorEl.className = 'turn-indicator';
    indicatorEl.querySelector('.turn-text').textContent = '';
    return;
  }

  const isMyTurn = currentTurnPlayerId === myPlayerId;

  indicatorEl.className = `turn-indicator${isMyTurn ? ' my-turn' : ''}`;

  const textEl = indicatorEl.querySelector('.turn-text');

  if (isMyTurn) {
    textEl.textContent = 'Your Turn!';
  } else {
    const player = players.find((p) => p.player_id === currentTurnPlayerId);
    const name   = player?.name ?? currentTurnPlayerId;
    textEl.textContent = `${name}'s Turn`;
  }
}
