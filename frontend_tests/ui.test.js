import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { Router } from '../frontend/js/router.js';
import { GameState } from '../frontend/js/state.js';
import { GameWebSocket } from '../frontend/js/websocket.js';
import { init as initCreateRoom, onEnter as enterCreateRoom } from '../frontend/js/pages/create-room.js';
import { init as initJoinRoom, onEnter as enterJoinRoom } from '../frontend/js/pages/join-room.js';
import { initToast } from '../frontend/js/components/toast.js';

describe('UI and Routing', () => {
  let state;
  let ws;
  let router;

  beforeEach(() => {
    // Reset the mock DOM
    global.resetDOM();
    
    // Initialize required singletons/components
    state = new GameState();
    ws = new GameWebSocket();
    router = new Router();
    initToast('toast-container');
  });

  afterEach(() => {
    document.body.innerHTML = '';
    vi.restoreAllMocks();
  });

  describe('Router / Page Rendering', () => {
    it('should initialize and show home page by default', () => {
      router.start();
      
      const homePage = document.getElementById('page-home');
      const loginPage = document.getElementById('page-login');
      const navBar = document.getElementById('nav-bar');

      expect(homePage.className).toContain('active');
      expect(loginPage.className).not.toContain('active');
      expect(navBar.className).toContain('hidden');
    });

    it('should change page visibility and toggle nav-bar appropriately', () => {
      router.start();
      const navBar = document.getElementById('nav-bar');

      // Navigate to login (nav-bar should still be hidden)
      router.navigate('login');
      expect(document.getElementById('page-login').className).toContain('active');
      expect(document.getElementById('page-home').className).not.toContain('active');
      expect(navBar.className).toContain('hidden');

      // Navigate to profile (nav-bar should be visible)
      router.navigate('profile');
      expect(document.getElementById('page-profile').className).toContain('active');
      expect(navBar.className).not.toContain('hidden');
    });
  });

  describe('Create Room Page (create-room.js)', () => {
    let codeInput;
    let generateBtn;
    let createBtn;

    beforeEach(() => {
      initCreateRoom(state, ws, router);
      enterCreateRoom(state, ws, router);

      codeInput = document.getElementById('create-room-code');
      generateBtn = document.getElementById('create-room-generate-btn');
      createBtn = document.getElementById('create-room-btn');
    });

    it('should pre-fill room code with a random 6-character string on enter', () => {
      expect(codeInput.value).toBeDefined();
      expect(codeInput.value.length).toBe(6);
    });

    it('should regenerate code when clicking generate button', () => {
      const code1 = codeInput.value;
      generateBtn.click();
      const code2 = codeInput.value;

      expect(code1).not.toBe(code2);
      expect(code2.length).toBe(6);
    });

    it('should join and navigate to waiting room when creating with a valid room code', () => {
      const navigateSpy = vi.spyOn(router, 'navigate');
      const sendSpy = vi.spyOn(ws, 'send');
      
      state.setPlayer('p-1', 'Player One');
      codeInput.value = 'COOLRM';

      createBtn.click();

      expect(state.roomId).toBe('COOLRM');
      expect(state.roomPlayers).toEqual(['p-1']);
      expect(sendSpy).toHaveBeenCalledWith('JOIN_ROOM', 'COOLRM');
      expect(navigateSpy).toHaveBeenCalledWith('waiting');
    });

    it('should show error toast and not navigate when code is invalid', () => {
      const navigateSpy = vi.spyOn(router, 'navigate');
      const sendSpy = vi.spyOn(ws, 'send');
      
      // Empty code
      codeInput.value = '';
      createBtn.click();
      expect(navigateSpy).not.toHaveBeenCalled();
      expect(sendSpy).not.toHaveBeenCalled();

      // Invalid character
      codeInput.value = 'COOL@RM';
      createBtn.click();
      expect(navigateSpy).not.toHaveBeenCalled();
      expect(sendSpy).not.toHaveBeenCalled();
    });
  });

  describe('Join Room Page (join-room.js)', () => {
    let codeInput;
    let joinBtn;
    let errorSpan;

    beforeEach(() => {
      initJoinRoom(state, ws, router);
      enterJoinRoom(state, ws, router);

      codeInput = document.getElementById('join-room-code');
      joinBtn = document.getElementById('join-room-btn');
      errorSpan = document.getElementById('join-room-error');
    });

    it('should start with empty input and clear error', () => {
      codeInput.value = 'SOMETHING';
      errorSpan.textContent = 'Some error';

      enterJoinRoom(state, ws, router);

      expect(codeInput.value).toBe('');
      expect(errorSpan.textContent).toBe('');
    });

    it('should validate room code and show inline errors', () => {
      const sendSpy = vi.spyOn(ws, 'send');
      
      // Empty check
      joinBtn.click();
      expect(errorSpan.textContent).toBe('Please enter a room code.');
      expect(sendSpy).not.toHaveBeenCalled();

      // Invalid characters check
      codeInput.value = 'INVALID#CODE';
      joinBtn.click();
      expect(errorSpan.textContent).toBe('Room code can only contain letters, numbers, dashes, and underscores.');
      expect(sendSpy).not.toHaveBeenCalled();
    });

    it('should clear inline error when user types into the input', () => {
      errorSpan.textContent = 'An error';
      
      // Dispatch input event to simulate typing
      codeInput.dispatchEvent(new Event('input'));

      expect(errorSpan.textContent).toBe('');
    });

    it('should send JOIN_ROOM and navigate when entering a valid code', () => {
      const navigateSpy = vi.spyOn(router, 'navigate');
      const sendSpy = vi.spyOn(ws, 'send');

      codeInput.value = 'ROOM_123';
      joinBtn.click();

      expect(state.roomId).toBe('ROOM_123');
      expect(sendSpy).toHaveBeenCalledWith('JOIN_ROOM', 'ROOM_123');
      expect(navigateSpy).toHaveBeenCalledWith('waiting');
    });

    it('should submit form when pressing Enter key in input field', () => {
      const sendSpy = vi.spyOn(ws, 'send');
      
      codeInput.value = 'MY_ROOM';
      
      // Create and dispatch keydown event for Enter
      const enterEvent = new KeyboardEvent('keydown', { key: 'Enter' });
      codeInput.dispatchEvent(enterEvent);

      expect(state.roomId).toBe('MY_ROOM');
      expect(sendSpy).toHaveBeenCalledWith('JOIN_ROOM', 'MY_ROOM');
    });
  });
});
