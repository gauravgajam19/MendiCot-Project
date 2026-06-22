/**
 * app.js — MendiCot frontend entry point.
 *
 * Bootstraps the WebSocket, Router, GameState, all pages, and
 * global UI components, then starts the router.
 */

/* -------------------------------------------------------------------- */
/*  Core infrastructure                                                 */
/* -------------------------------------------------------------------- */

import { GameWebSocket }      from './websocket.js';
import { Router }             from './router.js';
import { GameState }          from './state.js';

/* -------------------------------------------------------------------- */
/*  Page modules                                                        */
/* -------------------------------------------------------------------- */

import { init as initHome, onEnter as enterHome, onLeave as leaveHome }               from './pages/home.js';
import { init as initLogin, onEnter as enterLogin, onLeave as leaveLogin }             from './pages/login.js';
import { init as initCreateRoom, onEnter as enterCreateRoom, onLeave as leaveCreateRoom } from './pages/create-room.js';
import { init as initJoinRoom, onEnter as enterJoinRoom, onLeave as leaveJoinRoom }    from './pages/join-room.js';
import { init as initWaitingRoom, onEnter as enterWaitingRoom, onLeave as leaveWaitingRoom } from './pages/waiting-room.js';
import { init as initGame, onEnter as enterGame, onLeave as leaveGame }                from './pages/game.js';
import { init as initProfile, onEnter as enterProfile, onLeave as leaveProfile }       from './pages/profile.js';


/* -------------------------------------------------------------------- */
/*  Components                                                          */
/* -------------------------------------------------------------------- */

import { initConnectionStatus, updateConnectionStatus } from './components/connection-status.js';
import { initToast, showToast }                          from './components/toast.js';
import { initScoreboard, updateScoreboard }              from './components/scoreboard.js';
import { initTimer, resetTimer }                         from './components/timer.js';
import { initTurnIndicator, updateTurnIndicator }        from './components/turn-indicator.js';

/* -------------------------------------------------------------------- */
/*  Create singletons                                                   */
/* -------------------------------------------------------------------- */

const ws     = new GameWebSocket();
const state  = new GameState();
const router = new Router();

/* -------------------------------------------------------------------- */
/*  Page lifecycle map                                                   */
/* -------------------------------------------------------------------- */

const pageLifecycle = {
  'home':        { enter: enterHome,       leave: leaveHome },
  'login':       { enter: enterLogin,      leave: leaveLogin },
  'create-room': { enter: enterCreateRoom, leave: leaveCreateRoom },
  'join-room':   { enter: enterJoinRoom,   leave: leaveJoinRoom },
  'waiting':     { enter: enterWaitingRoom,leave: leaveWaitingRoom },
  'game':        { enter: enterGame,       leave: leaveGame },
  'profile':     { enter: enterProfile,    leave: leaveProfile },
};

let currentPageName = null;

router.onNavigate((pageName) => {
  // Call onLeave for previous page
  if (currentPageName && pageLifecycle[currentPageName]?.leave) {
    try { pageLifecycle[currentPageName].leave(state, ws, router); } catch (e) { console.error('[App] onLeave error', e); }
  }
  // Call onEnter for new page
  if (pageLifecycle[pageName]?.enter) {
    try { pageLifecycle[pageName].enter(state, ws, router); } catch (e) { console.error('[App] onEnter error', e); }
  }
  currentPageName = pageName;
});

/* -------------------------------------------------------------------- */
/*  Wire WebSocket → State                                              */
/* -------------------------------------------------------------------- */

ws.on('ROOM_SNAPSHOT', (data) => {
  console.log('[TRACE] A) ROOM_SNAPSHOT received', data);
  const prevStatus  = state.status;
  const prevPlayers = [...state.roomPlayers];

  state.updateFromSnapshot(data);

  // Auto-navigate on status transitions or initial reconnect load
  if (data.status === 'playing' && prevStatus !== 'playing') {
    router.navigate('game');
    if (prevStatus !== null) {
      showToast('Game started!', 'success', 3000);
    } else {
      console.log('[RECONNECT SUCCESS] Restored active game UI.');
      showToast('Reconnected to game!', 'success', 3000);
    }
  } else if (data.status === 'waiting' && prevStatus === null) {
    console.log('[RECONNECT SUCCESS] Restored waiting lobby UI.');
    router.navigate('waiting');
  }

  // Show join / leave toasts by diffing previous vs new player lists
  const newPlayers = data.players || [];
  const joined = newPlayers.filter((p) => !prevPlayers.includes(p));
  const left   = prevPlayers.filter((p) => !newPlayers.includes(p));
  for (const p of joined) {
    if (p !== state.playerId) showToast(`${p} joined the room`, 'info', 3000);
  }
  for (const p of left) {
    showToast(`${p} left the room`, 'warning', 3000);
  }
});

ws.on('ERROR', (data) => {
  const message = typeof data === 'string' ? data : data.error || 'Unknown error';
  showToast(message, 'error');

  // If the server rejects our room membership, clear ghost state and force navigation
  if (message.includes('Not in a room') || 
      message.includes('Room no longer exists') || 
      message.includes('You are not a member') ||
      message.includes('room_id is required for RECONNECT')) {
    console.warn('[RECONNECT FAILED] Server rejected session. Clearing local state.');
    ws.disconnect(); // Stop reconnect loops
    state.reset();   // Wipes in-memory and sessionStorage
    router.navigate('home');
  }
});

ws.on('TEAM_NAME_UPDATED', (data) => {
  showToast('Team names updated!', 'success', 3000);
});

ws.onStatusChange((status) => {
  state.setConnectionStatus(status);

  // On reconnect, rejoin the room if we were in one
  if (status === 'CONNECTED') {
    const savedRoomId = sessionStorage.getItem('roomId') || state.roomId;
    if (savedRoomId) {
      console.log('[RECONNECT ATTEMPT] Delaying 500ms before RECONNECT payload to prevent race conditions.');
      setTimeout(() => {
        ws.send('RECONNECT', savedRoomId);
      }, 500);
    }
  }
});

/* -------------------------------------------------------------------- */
/*  Init all page modules                                               */
/* -------------------------------------------------------------------- */

initHome(state, ws, router);
initLogin(state, ws, router);
initCreateRoom(state, ws, router);
initJoinRoom(state, ws, router);
initWaitingRoom(state, ws, router);
initGame(state, ws, router);
initProfile(state, ws, router);

/* -------------------------------------------------------------------- */
/*  Init global components                                              */
/* -------------------------------------------------------------------- */

initConnectionStatus('connection-status-badge');
initToast('toast-container');
initScoreboard('game-scoreboard');
initTimer('game-timer');
initTurnIndicator('turn-indicator');

/* -------------------------------------------------------------------- */
/*  Wire state changes → component updates                              */
/* -------------------------------------------------------------------- */

state.addEventListener('connectionchange', (e) => {
  updateConnectionStatus(e.detail.status);
});

state.addEventListener('snapshotchange', () => {
  // Scoreboard
  const myTeamId = state.myTeam?.team_id ?? null;
  updateScoreboard(state.teams, myTeamId);

  // Turn indicator
  updateTurnIndicator(state.currentTurnPlayerId, state.playerId, state.players);

  // Reset timer on each state sync (pages can start their own timers)
  resetTimer();
});

/* -------------------------------------------------------------------- */
/*  Wire nav-bar buttons                                                */
/* -------------------------------------------------------------------- */

document.getElementById('nav-home-btn')?.addEventListener('click', () => {
  router.navigate('home');
});

document.getElementById('nav-profile-btn')?.addEventListener('click', () => {
  router.navigate('profile');
});

document.getElementById('nav-logout-btn')?.addEventListener('click', () => {
  if (state.roomId) {
    ws.send('LEAVE_ROOM', state.roomId);
  }
  ws.disconnect();
  state.reset();
  router.navigate('login');
});

/* -------------------------------------------------------------------- */
/*  Start                                                               */
/* -------------------------------------------------------------------- */

// Ensure we gracefully tear down the WebSocket if the user manually changes
// the URL back to login or home (e.g., using the back button).
router.onNavigate((pageName) => {
  if (pageName === 'login' || pageName === 'home') {
    if (state.roomId) {
      ws.send('LEAVE_ROOM', state.roomId);
    }
    ws.disconnect();
    state.reset();
  }
});

// Restore session from sessionStorage on browser refresh
if (state.restoreSession()) {
  ws.connect(state.playerId);
}

router.start();

console.log('[MendiCot] App initialised');
