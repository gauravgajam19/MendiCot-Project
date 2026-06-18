/**
 * home.js — Home page module
 *
 * DOM elements:
 *   #home-play-btn   – navigates to create-room (logged in) or login
 *   #home-rules-btn  – toggles the rules panel visibility
 *   #rules-panel     – collapsible rules section
 */

/** @type {HTMLButtonElement} */
let playBtn;
/** @type {HTMLButtonElement} */
let rulesBtn;
/** @type {HTMLElement} */
let rulesPanel;

/**
 * Called once on startup. Wires button click handlers.
 * @param {import('../state.js').GameState} state
 * @param {import('../ws.js').WebSocketClient} ws
 * @param {import('../router.js').Router} router
 */
export function init(state, ws, router) {
  playBtn    = document.getElementById('home-play-btn');
  rulesBtn   = document.getElementById('home-rules-btn');
  rulesPanel = document.getElementById('rules-panel');

  playBtn.addEventListener('click', () => {
    if (state.playerId) {
      router.navigate('create-room');
    } else {
      router.navigate('login');
    }
  });

  rulesBtn.addEventListener('click', () => {
    rulesPanel.classList.toggle('hidden');
  });
}

/**
 * Called every time the home page becomes the active page.
 * @param {import('../state.js').GameState} _state
 * @param {import('../ws.js').WebSocketClient} _ws
 * @param {import('../router.js').Router} _router
 */
export function onEnter(_state, _ws, _router) {
  // Nothing special needed on re-entry
}

/**
 * Called when navigating away from the home page.
 * @param {import('../state.js').GameState} _state
 * @param {import('../ws.js').WebSocketClient} _ws
 * @param {import('../router.js').Router} _router
 */
export function onLeave(_state, _ws, _router) {
  // Collapse the rules panel when leaving so it starts closed next visit
  if (rulesPanel && !rulesPanel.classList.contains('hidden')) {
    rulesPanel.classList.add('hidden');
  }
}
