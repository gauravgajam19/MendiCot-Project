/**
 * join-room.js — Join Room page module
 *
 * DOM elements:
 *   #join-room-code       – text input for room code
 *   #join-room-btn        – join button
 *   #join-room-error      – span for error messages
 *   #join-room-create-btn – navigate back to create-room
 */

const ROOM_CODE_RE = /^[a-zA-Z0-9_-]+$/;

/** @type {HTMLInputElement} */
let codeInput;
/** @type {HTMLButtonElement} */
let joinBtn;
/** @type {HTMLSpanElement} */
let errorSpan;
/** @type {HTMLButtonElement} */
let createBtn;

/**
 * Validate the room code.
 * @param {string} value
 * @returns {string|null} Error message, or null if valid.
 */
function validate(value) {
  if (!value || value.length === 0) {
    return 'Please enter a room code.';
  }
  if (!ROOM_CODE_RE.test(value)) {
    return 'Room code can only contain letters, numbers, dashes, and underscores.';
  }
  return null;
}

/**
 * Attempt to join the room.
 */
function handleJoin(state, ws, router) {
  const roomCode = codeInput.value.trim();
  const error = validate(roomCode);

  if (error) {
    errorSpan.textContent = error;
    return;
  }

  // Guard: WebSocket must be connected before we can send
  if (ws.getStatus() !== 'CONNECTED') {
    console.warn('[JOIN] WebSocket not connected, status:', ws.getStatus());
    errorSpan.textContent = 'Not connected to server. Please wait or re-login.';
    return;
  }

  console.log('[JOIN] Sending JOIN_ROOM for room:', roomCode);

  // Server adds us to the room and sends back a ROOM_SNAPSHOT.
  // No client-side state pre-population.
  const sent = ws.send('JOIN_ROOM', roomCode);
  if (sent) {
    console.log('[JOIN] JOIN_ROOM sent successfully, navigating to waiting room');
    router.navigate('waiting');
  } else {
    console.error('[JOIN] JOIN_ROOM send failed — socket dropped the message');
    errorSpan.textContent = 'Failed to send join request. Please try again.';
  }
}

/**
 * Called once on startup.
 */
export function init(state, ws, router) {
  codeInput = document.getElementById('join-room-code');
  joinBtn   = document.getElementById('join-room-btn');
  errorSpan = document.getElementById('join-room-error');
  createBtn = document.getElementById('join-room-create-btn');

  joinBtn.addEventListener('click', () => {
    handleJoin(state, ws, router);
  });

  codeInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleJoin(state, ws, router);
    }
  });

  // Clear error on input change
  codeInput.addEventListener('input', () => {
    errorSpan.textContent = '';
  });

  createBtn.addEventListener('click', () => {
    router.navigate('create-room');
  });
}

/**
 * Called when this page becomes active.
 */
export function onEnter(_state, _ws, _router) {
  if (codeInput) {
    codeInput.value = '';
  }
  if (errorSpan) {
    errorSpan.textContent = '';
  }
  if (codeInput) {
    codeInput.focus();
  }
}

/**
 * Called when navigating away.
 */
export function onLeave(_state, _ws, _router) {
  // No cleanup needed
}
