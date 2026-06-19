/**
 * create-room.js — Create Room page module
 *
 * DOM elements:
 *   #create-room-code          – text input for room code
 *   #create-room-generate-btn  – regenerate a random code
 *   #create-room-btn           – create (and join) the room
 *   #create-room-join-btn      – navigate to the join-room page instead
 */

import { showToast } from '../components/toast.js';

const ROOM_CODE_RE = /^[a-zA-Z0-9_-]+$/;

/** @type {HTMLInputElement} */
let codeInput;
/** @type {HTMLButtonElement} */
let generateBtn;
/** @type {HTMLButtonElement} */
let createBtn;
/** @type {HTMLButtonElement} */
let joinBtn;

/**
 * Generate a random 6-character uppercase alphanumeric code.
 * @returns {string}
 */
function generateRoomCode() {
  return Math.random().toString(36).substring(2, 8).toUpperCase();
}

/**
 * Called once on startup.
 */
export function init(state, ws, router) {
  codeInput   = document.getElementById('create-room-code');
  generateBtn = document.getElementById('create-room-generate-btn');
  createBtn   = document.getElementById('create-room-btn');
  joinBtn     = document.getElementById('create-room-join-btn');

  // Generate a new random room code
  generateBtn.addEventListener('click', () => {
    codeInput.value = generateRoomCode();
  });

  // Create the room and navigate to waiting
  createBtn.addEventListener('click', () => {
    const roomCode = codeInput.value.trim();

    if (!roomCode) {
      showToast('Please enter a room code.', 'error');
      return;
    }

    if (!ROOM_CODE_RE.test(roomCode)) {
      showToast('Room code can only contain letters, numbers, dashes, and underscores.', 'error');
      return;
    }

    // Guard: WebSocket must be connected before we can send
    if (ws.getStatus() !== 'CONNECTED') {
      console.warn('[CREATE] WebSocket not connected, status:', ws.getStatus());
      showToast('Not connected to server. Please wait or re-login.', 'error');
      return;
    }

    console.log('[CREATE] Sending CREATE_ROOM for room:', roomCode);

    // Server creates the room and sends back a ROOM_SNAPSHOT.
    // No client-side state pre-population.
    const sent = ws.send('CREATE_ROOM', roomCode, { game_mode: 4 });
    if (sent) {
      console.log('[CREATE] CREATE_ROOM sent successfully, navigating to waiting room');
      router.navigate('waiting');
    } else {
      console.error('[CREATE] CREATE_ROOM send failed — socket dropped the message');
      showToast('Failed to create room. Please try again.', 'error');
    }
  });

  // Navigate to the join-room page
  joinBtn.addEventListener('click', () => {
    router.navigate('join-room');
  });
}

/**
 * Called when this page becomes active.
 * Auto-generates a room code so the input is pre-filled.
 */
export function onEnter(_state, _ws, _router) {
  if (codeInput) {
    codeInput.value = generateRoomCode();
  }
}

/**
 * Called when navigating away.
 */
export function onLeave(_state, _ws, _router) {
  // No cleanup needed
}
