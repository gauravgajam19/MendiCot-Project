/**
 * profile.js — Profile page module
 *
 * DOM elements:
 *   #profile-avatar    – displays the first letter of the player name
 *   #profile-username  – displays the player name
 *   #profile-room      – displays the current room ID
 *   #profile-team      – displays the current team name
 *   #profile-status    – displays the connection status
 *   #profile-leave-btn – leaves the current room
 */

import { showToast } from '../components/toast.js';
import { initThemeSwitcher } from '../components/theme-selector.js';

/** @type {HTMLElement} */
let avatarEl;
/** @type {HTMLElement} */
let usernameEl;
/** @type {HTMLElement} */
let roomEl;
/** @type {HTMLElement} */
let teamEl;
/** @type {HTMLElement} */
let statusEl;
/** @type {HTMLButtonElement} */
let leaveBtn;

/**
 * Called once on startup. Wires the leave button.
 */
export function init(state, ws, router) {
  avatarEl   = document.getElementById('profile-avatar');
  usernameEl = document.getElementById('profile-username');
  roomEl     = document.getElementById('profile-room');
  teamEl     = document.getElementById('profile-team');
  statusEl   = document.getElementById('profile-status');
  leaveBtn   = document.getElementById('profile-leave-btn');

  if (leaveBtn) {
    leaveBtn.addEventListener('click', () => {
      ws.send('LEAVE_ROOM', state.roomId);
      state.setRoomId(null);
      state.clearRoomPlayers();
      router.navigate('create-room');
      showToast('Left room');
    });
  }
}

/**
 * Called when the profile page becomes active. Populates all fields.
 */
export function onEnter(state, _ws, _router) {
  initThemeSwitcher('theme-selector-container');

  const name = state.playerName || '';

  if (avatarEl) {
    avatarEl.textContent = name ? name.charAt(0).toUpperCase() : '?';
  }

  if (usernameEl) {
    usernameEl.textContent = name || '—';
  }

  if (roomEl) {
    roomEl.textContent = state.roomId || '—';
  }

  if (teamEl) {
    teamEl.textContent = state.myTeam?.name || '—';
  }

  if (statusEl) {
    statusEl.textContent = state.connectionStatus || 'unknown';
  }
}

/**
 * Called when navigating away from the profile page.
 */
export function onLeave(_state, _ws, _router) {
  // No cleanup needed
}
