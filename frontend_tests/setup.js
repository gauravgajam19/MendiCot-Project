import { vi } from 'vitest';
import fs from 'fs';
import path from 'path';

// Load index.html content
const htmlPath = path.resolve(__dirname, '../frontend/index.html');
const indexHtml = fs.readFileSync(htmlPath, 'utf8');

// Helper to reset DOM to original index.html
global.resetDOM = () => {
  // Extract body content or load full HTML
  const bodyMatch = indexHtml.match(/<body[^>]*>([\s\S]*)<\/body>/i);
  document.body.innerHTML = bodyMatch ? bodyMatch[1] : indexHtml;
};

// Mock WebSocket class
class MockWebSocket {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;

  static instances = [];

  constructor(url) {
    this.url = url;
    this.readyState = MockWebSocket.CONNECTING;
    this.listeners = {};
    this.sentData = [];
    MockWebSocket.instances.push(this);
    
    // Auto open after a tick unless directed otherwise
    setTimeout(() => {
      if (this.readyState === MockWebSocket.CONNECTING) {
        this.readyState = MockWebSocket.OPEN;
        this.trigger('open');
      }
    }, 0);
  }

  addEventListener(event, cb) {
    if (!this.listeners[event]) this.listeners[event] = [];
    this.listeners[event].push(cb);
  }

  removeEventListener(event, cb) {
    if (this.listeners[event]) {
      this.listeners[event] = this.listeners[event].filter(l => l !== cb);
    }
  }

  send(data) {
    this.sentData.push(data);
  }

  close() {
    this.readyState = MockWebSocket.CLOSED;
    this.trigger('close');
  }

  trigger(event, data) {
    const eventObj = { data };
    if (this.listeners[event]) {
      for (const cb of this.listeners[event]) {
        cb(eventObj);
      }
    }
  }
}

// Ensure the constants are also on the class instance prototype/constructor scope for external reference
MockWebSocket.prototype.CONNECTING = 0;
MockWebSocket.prototype.OPEN = 1;
MockWebSocket.prototype.CLOSING = 2;
MockWebSocket.prototype.CLOSED = 3;

global.WebSocket = MockWebSocket;
global.MockWebSocket = MockWebSocket;

// Stub location with a reactive hash setter
let currentHash = '';
const mockLocation = {
  host: 'localhost:8000',
  hostname: 'localhost',
  href: 'http://localhost:8000/',
  get hash() {
    return currentHash;
  },
  set hash(val) {
    const oldVal = currentHash;
    currentHash = val.startsWith('#') ? val : '#' + val;
    window.dispatchEvent(new HashChangeEvent('hashchange', {
      oldURL: `http://localhost:8000/${oldVal}`,
      newURL: `http://localhost:8000/${currentHash}`
    }));
  }
};
vi.stubGlobal('location', mockLocation);
