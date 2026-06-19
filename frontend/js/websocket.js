/**
 * GameWebSocket — MendiCot WebSocket client.
 *
 * Features:
 *   • Auto-reconnect with exponential back-off (1 s → 30 s cap)
 *   • Automatic PONG reply to server PING
 *   • Event-based message dispatch
 *   • Connection-status tracking with listener notifications
 */

const STATUS = Object.freeze({
  CONNECTING:   'CONNECTING',
  CONNECTED:    'CONNECTED',
  DISCONNECTED: 'DISCONNECTED',
  RECONNECTING: 'RECONNECTING',
});

const BASE_DELAY_MS  = 1000;
const MAX_DELAY_MS   = 30000;

const isDev = () =>
  location.hostname === 'localhost' || location.hostname === '127.0.0.1';

export class GameWebSocket {
  /** @type {WebSocket|null} */
  #socket = null;

  /** @type {string|null} */
  #playerId = null;

  /** @type {string} */
  #status = STATUS.DISCONNECTED;

  /** @type {Map<string, Set<Function>>} */
  #handlers = new Map();

  /** @type {Set<Function>} */
  #statusListeners = new Set();

  /** @type {number} */
  #reconnectAttempt = 0;

  /** @type {number|null} */
  #reconnectTimer = null;

  /** @type {boolean} */
  #intentionalClose = false;

  /* ------------------------------------------------------------------ */
  /*  Public API                                                        */
  /* ------------------------------------------------------------------ */

  constructor() {
    // nothing required
  }

  /**
   * Open a WebSocket connection for the given player.
   * @param {string} playerId
   */
  connect(playerId) {
    if (this.#socket && (this.#socket.readyState === WebSocket.OPEN ||
                         this.#socket.readyState === WebSocket.CONNECTING)) {
      console.warn('[WS] Already connected / connecting');
      return;
    }

    this.#playerId = playerId;
    this.#intentionalClose = false;
    this.#openSocket();
  }

  /** Gracefully close the connection (no auto-reconnect). */
  disconnect() {
    console.debug(`[WS] disconnect() called for ${this.#playerId}. Tearing down socket.`);
    this.#intentionalClose = true;
    this.#clearReconnectTimer();

    if (this.#socket) {
      this.#socket.close();
      this.#socket = null;
    }

    this.#setStatus(STATUS.DISCONNECTED);
  }

  /**
   * Send an action message to the server.
   * @param {string} action
   * @param {string|null} roomId
   * @param {object|null} data
   * @returns {boolean} true if the message was sent, false if dropped
   */
  send(action, roomId = null, data = null) {
    if (!this.#socket || this.#socket.readyState !== WebSocket.OPEN) {
      console.warn(`[WS] Cannot send "${action}" — socket is not open (status: ${this.#status})`);
      return false;
    }

    // Guard: if roomId is not a string, the caller likely forgot the roomId
    // argument and passed the data object in its place.
    if (roomId !== null && typeof roomId !== 'string') {
      console.error(
        `[WS] BUG: roomId is not a string for action "${action}". ` +
        `Got ${typeof roomId}:`, roomId,
        '— Treating it as data instead.'
      );
      data = roomId;
      roomId = null;
    }

    const payload = { action };
    if (roomId !== null) payload.room_id = roomId;
    if (data !== null) payload.data = data;

    const raw = JSON.stringify(payload);
    console.log(`[WS ➤] SENDING MESSAGE:`);
    console.log(`       action: ${action}`);
    console.log(`       roomId: ${roomId}`);
    console.log(`       data: ${JSON.stringify(data)}`);
    console.log(`       final payload: ${raw}`);
    this.#socket.send(raw);
    return true;
  }

  /**
   * Register a handler for a server action (e.g. 'STATE_SYNC').
   * @param {string} eventName
   * @param {Function} callback
   */
  on(eventName, callback) {
    if (!this.#handlers.has(eventName)) {
      this.#handlers.set(eventName, new Set());
    }
    this.#handlers.get(eventName).add(callback);
  }

  /**
   * Unregister a previously-registered handler.
   * @param {string} eventName
   * @param {Function} callback
   */
  off(eventName, callback) {
    this.#handlers.get(eventName)?.delete(callback);
  }

  /** @returns {'CONNECTING'|'CONNECTED'|'DISCONNECTED'|'RECONNECTING'} */
  getStatus() {
    return this.#status;
  }

  /**
   * Be notified whenever the connection status changes.
   * @param {Function} callback  — called with (newStatus)
   */
  onStatusChange(callback) {
    this.#statusListeners.add(callback);
  }

  /* ------------------------------------------------------------------ */
  /*  Internals                                                         */
  /* ------------------------------------------------------------------ */

  #openSocket() {
    this.#setStatus(
      this.#reconnectAttempt > 0 ? STATUS.RECONNECTING : STATUS.CONNECTING,
    );

    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const url = `${protocol}//${location.host}/ws/${this.#playerId}`;
    if (isDev()) console.debug('[WS] Opening', url);

    this.#socket = new WebSocket(url);

    this.#socket.addEventListener('open', () => {
      if (isDev()) console.debug('[WS] Connected');
      this.#reconnectAttempt = 0;
      this.#setStatus(STATUS.CONNECTED);
    });

    this.#socket.addEventListener('message', (event) => {
      this.#handleMessage(event.data);
    });

    this.#socket.addEventListener('close', () => {
      if (isDev()) console.debug('[WS] Closed');
      this.#socket = null;

      if (!this.#intentionalClose) {
        this.#scheduleReconnect();
      } else {
        this.#setStatus(STATUS.DISCONNECTED);
      }
    });

    this.#socket.addEventListener('error', (err) => {
      console.error('[WS] Error', err);
      // The 'close' event will follow automatically.
    });
  }

  /** Parse incoming JSON, auto-PONG, and dispatch to handlers. */
  #handleMessage(raw) {
    if (isDev()) console.debug('[WS ◂]', raw);

    let msg;
    try {
      msg = JSON.parse(raw);
    } catch {
      console.warn('[WS] Non-JSON message', raw);
      return;
    }

    const { action } = msg;
    if (!action) return;

    // Automatic PONG for server PING
    if (action === 'PING') {
      this.send('PONG');
      return;
    }

    // Dispatch to registered handlers
    const payload = msg.data ?? msg;
    const handlers = this.#handlers.get(action);
    if (handlers) {
      for (const fn of handlers) {
        try {
          fn(payload);
        } catch (e) {
          console.error(`[WS] Handler error for "${action}"`, e);
        }
      }
    }
  }

  /** Exponential back-off reconnect. */
  #scheduleReconnect() {
    this.#setStatus(STATUS.RECONNECTING);
    const delay = Math.min(
      BASE_DELAY_MS * Math.pow(2, this.#reconnectAttempt),
      MAX_DELAY_MS,
    );
    if (isDev()) console.debug(`[WS] Reconnecting in ${delay}ms (attempt ${this.#reconnectAttempt + 1})`);
    this.#reconnectTimer = setTimeout(() => {
      this.#reconnectAttempt++;
      this.#openSocket();
    }, delay);
  }

  #clearReconnectTimer() {
    if (this.#reconnectTimer !== null) {
      clearTimeout(this.#reconnectTimer);
      this.#reconnectTimer = null;
    }
  }

  #setStatus(newStatus) {
    if (newStatus === this.#status) return;
    this.#status = newStatus;
    for (const fn of this.#statusListeners) {
      try {
        fn(newStatus);
      } catch (e) {
        console.error('[WS] Status-change listener error', e);
      }
    }
  }
}
