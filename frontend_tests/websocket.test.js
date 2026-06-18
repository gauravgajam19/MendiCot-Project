import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { GameWebSocket } from '../frontend/js/websocket.js';

describe('GameWebSocket', () => {
  let ws;

  beforeEach(() => {
    vi.useFakeTimers();
    MockWebSocket.instances = [];
    ws = new GameWebSocket();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  it('should initialize in DISCONNECTED status', () => {
    expect(ws.getStatus()).toBe('DISCONNECTED');
  });

  it('should transition status to CONNECTING and then CONNECTED', async () => {
    let statusChanges = [];
    ws.onStatusChange((status) => {
      statusChanges.push(status);
    });

    ws.connect('player1');
    expect(ws.getStatus()).toBe('CONNECTING');

    // Run pending timers to trigger MockWebSocket's auto-open setTimeout
    await vi.runAllTimersAsync();

    expect(ws.getStatus()).toBe('CONNECTED');
    expect(statusChanges).toEqual(['CONNECTING', 'CONNECTED']);
  });

  it('should send stringified actions through the socket', async () => {
    ws.connect('player1');
    await vi.runAllTimersAsync();

    const socketInstance = MockWebSocket.instances[0];
    expect(socketInstance).toBeDefined();

    ws.send('JOIN_ROOM', 'room123', { some: 'data' });
    
    expect(socketInstance.sentData.length).toBe(1);
    const sent = JSON.parse(socketInstance.sentData[0]);
    expect(sent).toEqual({
      action: 'JOIN_ROOM',
      room_id: 'room123',
      data: { some: 'data' }
    });
  });

  it('should handle incoming messages and dispatch events to handlers', async () => {
    ws.connect('player1');
    await vi.runAllTimersAsync();

    const socketInstance = MockWebSocket.instances[0];
    let syncData = null;
    
    ws.on('STATE_SYNC', (data) => {
      syncData = data;
    });

    socketInstance.trigger('message', JSON.stringify({
      action: 'STATE_SYNC',
      data: { state: 'PLAYING', round: 1 }
    }));

    expect(syncData).toEqual({ state: 'PLAYING', round: 1 });
  });

  it('should respond to PING with PONG automatically', async () => {
    ws.connect('player1');
    await vi.runAllTimersAsync();

    const socketInstance = MockWebSocket.instances[0];
    socketInstance.trigger('message', JSON.stringify({ action: 'PING' }));

    expect(socketInstance.sentData.length).toBe(1);
    const sent = JSON.parse(socketInstance.sentData[0]);
    expect(sent).toEqual({ action: 'PONG' });
  });

  it('should support unregistering handlers via off', async () => {
    ws.connect('player1');
    await vi.runAllTimersAsync();

    const socketInstance = MockWebSocket.instances[0];
    let callCount = 0;
    const handler = () => { callCount++; };

    ws.on('TEST_EVENT', handler);
    socketInstance.trigger('message', JSON.stringify({ action: 'TEST_EVENT' }));
    expect(callCount).toBe(1);

    ws.off('TEST_EVENT', handler);
    socketInstance.trigger('message', JSON.stringify({ action: 'TEST_EVENT' }));
    expect(callCount).toBe(1); // remain 1
  });

  it('should transition to DISCONNECTED when calling disconnect intentionally', async () => {
    ws.connect('player1');
    await vi.runAllTimersAsync();
    expect(ws.getStatus()).toBe('CONNECTED');

    ws.disconnect();
    expect(ws.getStatus()).toBe('DISCONNECTED');
    expect(MockWebSocket.instances[0].readyState).toBe(3); // CLOSED
  });

  it('should schedule a reconnect with exponential back-off on unintentional close', async () => {
    ws.connect('player1');
    const firstSocket = MockWebSocket.instances[0];

    // Trigger close before it opens (reconnectAttempt = 0)
    firstSocket.trigger('close');
    expect(ws.getStatus()).toBe('RECONNECTING');
    expect(MockWebSocket.instances.length).toBe(1);

    // 1st delay: 1000 * 2^0 = 1000ms
    await vi.advanceTimersByTimeAsync(999);
    expect(MockWebSocket.instances.length).toBe(1);
    
    await vi.advanceTimersByTimeAsync(1);
    expect(MockWebSocket.instances.length).toBe(2); // second attempt created

    // Trigger close on second socket before it opens (reconnectAttempt = 1)
    const secondSocket = MockWebSocket.instances[1];
    secondSocket.trigger('close');
    expect(ws.getStatus()).toBe('RECONNECTING');

    // 2nd delay: 1000 * 2^1 = 2000ms
    await vi.advanceTimersByTimeAsync(1999);
    expect(MockWebSocket.instances.length).toBe(2);

    await vi.advanceTimersByTimeAsync(1);
    expect(MockWebSocket.instances.length).toBe(3); // third attempt created
  });
});
