/**
 * Turn-indicator component for MendiCot.
 *
 * Shows a pulsing "Your Turn!" when it's the local player's turn,
 * or "{PlayerName}'s Turn" otherwise.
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
  if (!container) return;

  // Create the indicator element once
  indicatorEl = document.createElement('div');
  indicatorEl.className = 'turn-indicator';

  const textSpan = document.createElement('span');
  textSpan.className = 'turn-text';
  indicatorEl.appendChild(textSpan);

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
