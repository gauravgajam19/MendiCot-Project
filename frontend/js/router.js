/**
 * Router — hash-based single-page-application router for MendiCot.
 *
 * Each route maps a name (e.g. 'home') to a DOM element id (e.g. 'page-home').
 * Navigation sets the hash, toggles the `.active` class on `.page` divs,
 * and manages `#nav-bar` visibility.
 */

const ROUTES = Object.freeze({
  'home':        'page-home',
  'login':       'page-login',
  'create-room': 'page-create-room',
  'join-room':   'page-join-room',
  'waiting':     'page-waiting',
  'game':        'page-game',
  'profile':     'page-profile',
});

/** Pages where the nav-bar should be hidden. */
const HIDE_NAV_PAGES = new Set(['home', 'login']);

const DEFAULT_ROUTE = 'home';

export class Router {
  /** @type {Set<Function>} */
  #listeners = new Set();

  /** @type {string} */
  #currentPage = DEFAULT_ROUTE;

  constructor() {
    // nothing else needed; start() wires the listener
  }

  /* ------------------------------------------------------------------ */
  /*  Public API                                                        */
  /* ------------------------------------------------------------------ */

  /**
   * Navigate to a named page.
   * @param {string} pageName — one of the ROUTES keys
   */
  navigate(pageName) {
    if (!(pageName in ROUTES)) {
      console.warn(`[Router] Unknown page "${pageName}"`);
      pageName = DEFAULT_ROUTE;
    }

    location.hash = pageName;
    // hashchange handler will call #show
  }

  /** @returns {string} current page name */
  getCurrentPage() {
    return this.#currentPage;
  }

  /**
   * Register a callback invoked on every navigation.
   * @param {Function} callback — called with (pageName)
   */
  onNavigate(callback) {
    this.#listeners.add(callback);
  }

  /** Bootstrap: read current hash and listen for changes. */
  start() {
    window.addEventListener('hashchange', () => this.#onHash());
    this.#onHash();               // apply initial hash
  }

  /* ------------------------------------------------------------------ */
  /*  Internals                                                         */
  /* ------------------------------------------------------------------ */

  #onHash() {
    const raw = location.hash.replace(/^#\/?/, '').trim();
    const page = raw && raw in ROUTES ? raw : DEFAULT_ROUTE;
    this.#show(page);
  }

  #show(pageName) {
    this.#currentPage = pageName;

    // Toggle .active on every .page div
    document.querySelectorAll('.page').forEach((el) => {
      el.classList.toggle('active', el.id === ROUTES[pageName]);
    });

    // Show / hide nav-bar
    const nav = document.getElementById('nav-bar');
    if (nav) {
      nav.classList.toggle('hidden', HIDE_NAV_PAGES.has(pageName));
    }

    // Toggle body class for game layout lockdown
    document.body.classList.toggle('in-game', pageName === 'game');

    // Notify listeners
    for (const fn of this.#listeners) {
      try {
        fn(pageName);
      } catch (e) {
        console.error('[Router] Navigate listener error', e);
      }
    }
  }
}
