/**
 * Connection-status badge component for MendiCot.
 *
 * Renders a coloured dot + human-readable status text.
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
  if (!container) return;

  // Build initial badge
  badgeEl = document.createElement('div');
  badgeEl.className = 'connection-badge DISCONNECTED';

  const dot = document.createElement('span');
  dot.className = 'connection-dot';

  const text = document.createElement('span');
  text.className = 'connection-text';
  text.textContent = 'Offline';

  badgeEl.appendChild(dot);
  badgeEl.appendChild(text);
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
