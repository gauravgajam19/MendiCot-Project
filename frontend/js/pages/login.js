/**
 * login.js — Login page module
 *
 * DOM elements:
 *   #login-username    – text input for the player name
 *   #login-submit-btn  – submit button
 *   #login-error       – span for validation error messages
 */

import { showToast } from '../components/toast.js';

const USERNAME_RE = /^[a-zA-Z0-9_]+$/;
const MAX_LENGTH  = 20;

/** @type {HTMLInputElement} */
let usernameInput;
/** @type {HTMLButtonElement} */
let submitBtn;
/** @type {HTMLSpanElement} */
let errorSpan;

/**
 * Validate the current input value.
 * @returns {string|null} Error message, or null if valid.
 */
function validate(value) {
  if (!value || value.length === 0) {
    return 'Username is required.';
  }
  if (value.length > MAX_LENGTH) {
    return `Username must be ${MAX_LENGTH} characters or fewer.`;
  }
  if (!USERNAME_RE.test(value)) {
    return 'Only letters, numbers, and underscores are allowed.';
  }
  return null;
}

/**
 * Handle a valid form submission.
 */
function handleSubmit(state, ws, router) {
  const username = usernameInput.value.trim();
  const error = validate(username);

  if (error) {
    errorSpan.textContent = error;
    return;
  }

  // Set player identity and connect
  state.setPlayer(username, username);
  ws.connect(username);
  router.navigate('create-room');
}

/**
 * Called once on startup. Wires the submit button and Enter key.
 */
export function init(state, ws, router) {
  usernameInput = document.getElementById('login-username');
  submitBtn     = document.getElementById('login-submit-btn');
  errorSpan     = document.getElementById('login-error');

  submitBtn.addEventListener('click', () => {
    handleSubmit(state, ws, router);
  });

  usernameInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleSubmit(state, ws, router);
    }
  });

  // Clear error text on any input change
  usernameInput.addEventListener('input', () => {
    errorSpan.textContent = '';
  });
}

/**
 * Called when the login page becomes active.
 */
export function onEnter(_state, _ws, _router) {
  // Reset the form for a clean experience
  if (usernameInput) {
    usernameInput.value = '';
  }
  if (errorSpan) {
    errorSpan.textContent = '';
  }
  if (usernameInput) {
    usernameInput.focus();
  }
}

/**
 * Called when navigating away from the login page.
 */
export function onLeave(_state, _ws, _router) {
  // No cleanup needed
}
