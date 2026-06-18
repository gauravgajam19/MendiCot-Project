/**
 * Toast notification system for MendiCot.
 *
 * Usage:
 *   initToast('toast-container');
 *   showToast('Something went wrong', 'error');
 *   showToast('Room created!', 'success', 3000);
 */

const MAX_VISIBLE = 5;

/** @type {HTMLElement|null} */
let container = null;

/**
 * Initialise the toast system.
 * @param {string} containerId — id of the container element in the DOM
 */
export function initToast(containerId) {
  container = document.getElementById(containerId);
  if (!container) {
    console.warn(`[Toast] Container #${containerId} not found`);
  }
}

/**
 * Show a toast message.
 * @param {string}  message
 * @param {'error'|'success'|'info'|'warning'} type
 * @param {number}  duration — ms before auto-dismiss
 */
export function showToast(message, type = 'error', duration = 4000) {
  if (!container) {
    console.warn('[Toast] Not initialised — call initToast first');
    return;
  }

  // Enforce max-visible cap: remove oldest
  while (container.children.length >= MAX_VISIBLE) {
    removeToast(container.firstElementChild);
  }

  // Build toast element
  const toast = document.createElement('div');
  toast.className = `toast ${type} toast-enter`;
  toast.innerHTML = `${escapeHtml(message)}<button class="toast-close">&times;</button>`;

  // Close on button click
  toast.querySelector('.toast-close').addEventListener('click', () => removeToast(toast));

  container.appendChild(toast);

  // Auto-dismiss
  const timer = setTimeout(() => removeToast(toast), duration);
  toast._timer = timer;
}

/* -------------------------------------------------------------------- */
/*  Helpers                                                             */
/* -------------------------------------------------------------------- */

function removeToast(toast) {
  if (!toast || !toast.parentNode) return;
  clearTimeout(toast._timer);
  toast.classList.remove('toast-enter');
  toast.classList.add('toast-exit');

  // Wait for CSS exit animation, then remove from DOM
  toast.addEventListener('animationend', () => toast.remove(), { once: true });

  // Fallback if no animation runs
  setTimeout(() => {
    if (toast.parentNode) toast.remove();
  }, 500);
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}
