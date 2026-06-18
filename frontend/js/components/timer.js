/**
 * Turn-timer component for MendiCot.
 *
 * Provides a smooth countdown bar that transitions through
 * normal → warning (≤10 s) → danger (≤5 s) states.
 * Purely visual — no game-logic enforcement.
 *
 * Usage:
 *   initTimer('turn-timer');
 *   startTimer(30);
 *   resetTimer();
 */

/** @type {HTMLElement|null} */
let container = null;

/** @type {HTMLElement|null} */
let barEl = null;

/** @type {number|null} */
let rafId = null;

/** @type {number} */
let startTime = 0;

/** @type {number} */
let durationMs = 0;

/* -------------------------------------------------------------------- */
/*  Public API                                                          */
/* -------------------------------------------------------------------- */

/**
 * Initialise the timer component.
 * @param {string} containerId
 */
export function initTimer(containerId) {
  container = document.getElementById(containerId);
  if (!container) {
    console.warn(`[Timer] Container #${containerId} not found`);
    return;
  }

  // Build inner bar
  barEl = document.createElement('div');
  barEl.className = 'timer-bar';
  barEl.style.width = '100%';
  container.innerHTML = '';
  container.appendChild(barEl);
}

/**
 * Start a countdown.
 * @param {number} durationSeconds — total seconds (default 30)
 */
export function startTimer(durationSeconds = 30) {
  if (!barEl) return;

  stopTimer();

  durationMs = durationSeconds * 1000;
  startTime = performance.now();

  tick();
}

/** Reset to full bar and stop any running countdown. */
export function resetTimer() {
  stopTimer();
  if (barEl) {
    barEl.style.width = '100%';
    barEl.className = 'timer-bar';
  }
}

/** Stop the countdown without resetting the bar position. */
export function stopTimer() {
  if (rafId !== null) {
    cancelAnimationFrame(rafId);
    rafId = null;
  }
}

/* -------------------------------------------------------------------- */
/*  Animation loop                                                      */
/* -------------------------------------------------------------------- */

function tick() {
  const elapsed = performance.now() - startTime;
  const remaining = Math.max(0, durationMs - elapsed);
  const fraction = remaining / durationMs;

  barEl.style.width = `${(fraction * 100).toFixed(2)}%`;

  // Colour thresholds
  const remainingSec = remaining / 1000;
  if (remainingSec <= 5) {
    barEl.className = 'timer-bar danger';
  } else if (remainingSec <= 10) {
    barEl.className = 'timer-bar warning';
  } else {
    barEl.className = 'timer-bar';
  }

  if (remaining > 0) {
    rafId = requestAnimationFrame(tick);
  } else {
    rafId = null;
  }
}
