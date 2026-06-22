/**
 * waiting-room.js — Waiting Room page module
 *
 * Renders the waiting room entirely from the server's ROOM_SNAPSHOT.
 * The frontend never maintains its own player list.
 *
 * DOM elements:
 *   #waiting-room-code-display – displays the current room code
 *   #waiting-copy-code-btn     – copies room code to clipboard
 *   #waiting-seats-container   – container for dynamically generated seats
 *   #waiting-player-count      – "X / N players" text
 *   #waiting-start-btn         – starts the game (enabled when full)
 *   #waiting-leave-btn         – leaves the room
 */

import { showToast } from '../components/toast.js';

/** @type {HTMLElement} */
let codeDisplay;
/** @type {HTMLButtonElement} */
let copyBtn;

/** @type {HTMLElement} */
let playerCount;
/** @type {HTMLButtonElement} */
let startBtn;
/** @type {HTMLButtonElement} */
let leaveBtn;

/** Bound handler reference so we can remove it on leave. */
let snapshotHandler = null;

/** Safety timeout ID — if no snapshot arrives within this period, we bail. */
let joinTimeoutId = null;

/** How long to wait for a ROOM_SNAPSHOT before giving up (ms). */
const JOIN_TIMEOUT_MS = 5000;

/**
 * Render teams based on the server snapshot.
 * @param {import('../state.js').GameState} state
 */
function renderSeats(state) {
  console.log('[TRACE] E) renderLobby() called');

  const players = state.roomPlayers;
  const assignments = state.teamAssignments || {};
  const teamNames = state.teamNames || { team_a: "", team_b: "" };
  const teamNamesFinalized = state.teamNamesFinalized || { team_a: false, team_b: false };
  const maxPlayers = state.maxPlayers || 4;
  const maxPerTeam = Math.floor(maxPlayers / 2);

  document.getElementById('team-a-display-name').innerHTML = teamNames.team_a + (teamNamesFinalized.team_a ? ' <span title="Finalized" class="team-name-finalized">✅</span>' : '');
  document.getElementById('team-b-display-name').innerHTML = teamNames.team_b + (teamNamesFinalized.team_b ? ' <span title="Finalized" class="team-name-finalized">✅</span>' : '');

  const myTeam = assignments[state.playerId];
  
  const editA = document.getElementById('team-a-name-edit');
  if (myTeam === 'team_a') {
    editA.classList.remove('hidden');
    if (!document.activeElement || document.activeElement.id !== 'team-a-name-input') {
      document.getElementById('team-a-name-input').value = teamNames.team_a;
    }
  } else {
    editA.classList.add('hidden');
  }

  const editB = document.getElementById('team-b-name-edit');
  if (myTeam === 'team_b') {
    editB.classList.remove('hidden');
    if (!document.activeElement || document.activeElement.id !== 'team-b-name-input') {
      document.getElementById('team-b-name-input').value = teamNames.team_b;
    }
  } else {
    editB.classList.add('hidden');
  }

  const teamA = players.filter(p => assignments[p] === 'team_a');
  const teamB = players.filter(p => assignments[p] === 'team_b');

  const renderTeam = (teamId, teamPlayers) => {
    const slotsContainer = document.getElementById(`${teamId}-slots`);
    if (!slotsContainer) return;
    
    let html = '';
    for (let i = 0; i < maxPerTeam; i++) {
      const playerId = teamPlayers[i] || null;
      if (playerId) {
        const isHost = playerId === state.hostId;
        const isMe = playerId === state.playerId;
        const isConnected = state.playerStatus[playerId] !== false;
        html += `
          <div class="team-seat occupied ${isMe ? 'is-me' : ''} ${!isConnected ? 'disconnected' : ''}">
            <div class="seat-avatar">${playerId.charAt(0).toUpperCase()}</div>
            <div class="seat-name">
              ${playerId} ${isHost ? '<span title="Room Host">👑</span>' : ''} ${!isConnected ? '<span class="offline-badge" title="Disconnected">🔌</span>' : ''}
            </div>
          </div>
        `;
      } else {
        html += `
          <div class="team-seat empty">
            <div class="seat-avatar">?</div>
            <div class="seat-name">Empty</div>
          </div>
        `;
      }
    }
    slotsContainer.innerHTML = html;

    // Update button states
    const btn = document.getElementById(`join-${teamId}-btn`);
    if (btn) {
      if (assignments[state.playerId] === teamId) {
        btn.disabled = true;
        btn.textContent = "Your Team";
        btn.classList.add("current-team");
      } else if (teamPlayers.length >= maxPerTeam) {
        btn.disabled = true;
        btn.textContent = "Full";
        btn.classList.remove("current-team");
      } else {
        btn.disabled = false;
        const tKey = teamId === 'team-a' ? 'team_a' : 'team_b';
        btn.textContent = `Join ${teamNames[tKey] || ''}`;
        btn.classList.remove("current-team");
      }
    }
  };

  renderTeam('team-a', teamA);
  renderTeam('team-b', teamB);

  // Update player count display
  if (playerCount) {
    playerCount.textContent = `${players.length} / ${maxPlayers} players`;
  }

  // Enable/disable start button
  if (startBtn) {
    const isHost = state.playerId === state.hostId;
    const namesFinalized = teamNamesFinalized.team_a && teamNamesFinalized.team_b;
    
    if (!isHost) {
      startBtn.disabled = true;
      startBtn.title = "Only the host can start the game";
      startBtn.textContent = "Waiting for Host...";
    } else {
      if (players.length !== maxPlayers) {
        startBtn.disabled = true;
        startBtn.title = "Waiting for more players";
        startBtn.textContent = "Waiting for Players...";
      } else if (!namesFinalized) {
        startBtn.disabled = true;
        startBtn.title = "Both teams must finalize names before starting.";
        startBtn.textContent = "Waiting for Team Names...";
      } else {
        startBtn.disabled = false;
        startBtn.title = "";
        startBtn.textContent = "Start Game";
      }
    }
  }
}

/**
 * Called once on startup. Wires button handlers.
 */
export function init(state, ws, router) {
  codeDisplay    = document.getElementById('waiting-room-code-display');
  copyBtn        = document.getElementById('waiting-copy-code-btn');
  playerCount    = document.getElementById('waiting-player-count');
  startBtn       = document.getElementById('waiting-start-btn');
  leaveBtn       = document.getElementById('waiting-leave-btn');



  // Copy room code to clipboard
  copyBtn.addEventListener('click', () => {
    const code = state.roomId || '';
    if (navigator.clipboard) {
      navigator.clipboard.writeText(code).then(() => {
        showToast('Code copied!');
      }).catch(() => {
        showToast('Failed to copy code.', 'error');
      });
    } else {
      showToast('Clipboard not available.', 'error');
    }
  });

  // Start game (only works when room is full and player is host)
  startBtn.addEventListener('click', () => {
    if (state.playerCount === state.maxPlayers && state.playerId === state.hostId) {
      ws.send('START_GAME', state.roomId);
    }
  });

  // Leave room
  leaveBtn.addEventListener('click', () => {
    ws.send('LEAVE_ROOM', state.roomId);
    router.navigate('create-room');
  });

  // Team selection
  const joinTeamBtns = document.querySelectorAll('.join-team-btn');
  joinTeamBtns.forEach(btn => {
    btn.addEventListener('click', (e) => {
      const targetTeam = e.target.dataset.team;
      if (targetTeam && targetTeam !== state.teamAssignments?.[state.playerId]) {
        console.log(`[WAITING] Requesting team switch to ${targetTeam} for room ${state.roomId}`);
        ws.send('SWITCH_TEAM', state.roomId, { target_team: targetTeam });
      }
    });
  });

  // Team Naming
  document.getElementById('save-team-a-name-btn')?.addEventListener('click', () => {
    const val = document.getElementById('team-a-name-input').value.trim();
    if (val) {
      ws.send('TEAM_SET_NAME', state.roomId, { team: 'team_a', team_name: val });
    } else {
      showToast('Team name cannot be empty', 'error');
    }
  });

  document.getElementById('save-team-b-name-btn')?.addEventListener('click', () => {
    const val = document.getElementById('team-b-name-input').value.trim();
    if (val) {
      ws.send('TEAM_SET_NAME', state.roomId, { team: 'team_b', team_name: val });
    } else {
      showToast('Team name cannot be empty', 'error');
    }
  });
}

/**
 * Called when the waiting room becomes active.
 */
export function onEnter(state, _ws, router) {
  console.log('[WAITING] onEnter — roomId:', state.roomId, 'snapshot:', !!state.roomSnapshot);

  // Display room code from snapshot
  if (codeDisplay) {
    codeDisplay.textContent = state.roomId || '—';
  }

  // Initial render
  renderSeats(state);

  // Listen for snapshot changes to re-render seats in real time
  snapshotHandler = () => {
    console.log('[TRACE] D) waiting-room.js received snapshotchange');

    // Snapshot arrived — cancel the safety timeout
    if (joinTimeoutId) {
      clearTimeout(joinTimeoutId);
      joinTimeoutId = null;
      console.log('[WAITING] Snapshot received, safety timeout cleared');
    }

    // Update room code display in case snapshot arrived after page entered
    if (codeDisplay && state.roomId) {
      codeDisplay.textContent = state.roomId;
    }
    renderSeats(state);
  };
  state.addEventListener('snapshotchange', snapshotHandler);

  // Safety timeout: if we entered the waiting room but no snapshot arrives
  // (e.g. the join/create message was dropped), bail back to create-room.
  if (!state.roomSnapshot) {
    console.log('[WAITING] No snapshot yet — starting safety timeout (%dms)', JOIN_TIMEOUT_MS);
    joinTimeoutId = setTimeout(() => {
      joinTimeoutId = null;
      // Only bail if we still have no snapshot
      if (!state.roomSnapshot) {
        console.error('[WAITING] Safety timeout: no ROOM_SNAPSHOT received. Navigating back.');
        showToast('Failed to join room — no response from server. Please try again.', 'error');
        router.navigate('create-room');
      }
    }, JOIN_TIMEOUT_MS);
  }
}

/**
 * Called when navigating away from the waiting room.
 */
export function onLeave(state, _ws, _router) {
  if (snapshotHandler) {
    state.removeEventListener('snapshotchange', snapshotHandler);
    snapshotHandler = null;
  }
  if (joinTimeoutId) {
    clearTimeout(joinTimeoutId);
    joinTimeoutId = null;
  }
}
