/**
 * Connection-status badge component for MendiCot.
 *
 * Renders a coloured dot + human-readable status text.
 *
 * Usage:
 *   initConnectionStatus('connection-status-badge');
 *   updateConnectionStatus('CONNECTED');
 */

const STATUS_TEXT = Object.freeze({
  CONNECTING:   'Connecting...',
  CONNECTED:    'Connected',
  DISCONNECTED: 'Offline',
  RECONNECTING: 'Reconnecting...',
});

/** @type {HTMLElement|null} */
let container = null;

/** @type {HTMLElement|null} */
let badgeEl = null;

/**
 * Initialise the connection-status badge.
 * @param {string} containerId — id of the wrapper element
 */
export function initConnectionStatus(containerId) {
  container = document.getElementById(containerId);
  if (!container) {
    console.warn(`[ConnectionStatus] Container #${containerId} not found`);
    return;
  }

  // Build initial badge
  badgeEl = document.createElement('div');
  badgeEl.className = 'connection-badge DISCONNECTED';
  badgeEl.innerHTML =
    '<span class="connection-dot"></span>' +
    '<span class="connection-text">Offline</span>';

  container.appendChild(badgeEl);
}

/**
 * Update the badge to reflect a new status.
 * @param {'CONNECTING'|'CONNECTED'|'DISCONNECTED'|'RECONNECTING'} status
 */
export function updateConnectionStatus(status) {
  if (!badgeEl) return;

  // Remove all previous status classes, add the new one
  badgeEl.className = `connection-badge ${status}`;

  const textEl = badgeEl.querySelector('.connection-text');
  if (textEl) {
    textEl.textContent = STATUS_TEXT[status] ?? status;
  }
}
