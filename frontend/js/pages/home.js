/**
 * home.js — Home page module (Landing Page)
 *
 * Handles the landing page with hero section, features, and how-to-play.
 */

/** @type {HTMLElement} */
let rulesPanel;

/**
 * Handle play button clicks - navigate to login or create-room.
 */
function handlePlayClick(state, router) {
  if (state.playerId) {
    router.navigate('create-room');
  } else {
    router.navigate('login');
  }
}

/**
 * Called once on startup. Wires button click handlers.
 */
export function init(state, ws, router) {
  rulesPanel = document.getElementById('rules-panel');

  // Hero play button
  const playBtn = document.getElementById('home-play-btn');
  if (playBtn) {
    playBtn.addEventListener('click', () => handlePlayClick(state, router));
  }

  // Header play button
  const landingPlayBtn = document.getElementById('landing-play-btn');
  if (landingPlayBtn) {
    landingPlayBtn.addEventListener('click', () => handlePlayClick(state, router));
  }

  // CTA play button
  const playBtn2 = document.getElementById('home-play-btn-2');
  if (playBtn2) {
    playBtn2.addEventListener('click', () => handlePlayClick(state, router));
  }

  // Smooth scroll for anchor links
  document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', (e) => {
      const targetId = anchor.getAttribute('href').slice(1);
      const target = document.getElementById(targetId);
      if (target) {
        e.preventDefault();
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });
}

/**
 * Called every time the home page becomes the active page.
 */
export function onEnter(_state, _ws, _router) {
  // Scroll to top on enter
  window.scrollTo({ top: 0, behavior: 'instant' });
}

/**
 * Called when navigating away from the home page.
 */
export function onLeave(_state, _ws, _router) {
  // Collapse the rules panel when leaving
  if (rulesPanel && !rulesPanel.classList.contains('hidden')) {
    rulesPanel.classList.add('hidden');
  }
}
