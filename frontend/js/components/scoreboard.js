/**
 * Scoreboard component for MendiCot.
 *
 * Renders two team rows with tricks won and mendicots won.
 * Highlights the player's own team.
 *
 * Usage:
 *   initScoreboard('scoreboard');
 *   updateScoreboard(teamsArray, 'team_a');
 */
import { getSuitSymbol } from './suit-renderer.js';
/** @type {HTMLElement|null} */
let container = null;

/**
 * Initialise the scoreboard.
 * @param {string} containerId
 */
export function initScoreboard(containerId) {
  container = document.getElementById(containerId);
  if (!container) {
    console.warn(`[Scoreboard] Container #${containerId} not found`);
  }
}

/**
 * Re-render the scoreboard.
 *
 * @param {Array<{
 *   team_id: string,
 *   name: string,
 *   tricks_won: number,
 *   mendicots_won: number,
 *   collected_mendi_cards: Array<{suit: string, rank: string, display: string}>
 * }>} teams
 * @param {string|null} myTeamId — team_id of the local player's team
 */
export function updateScoreboard(teams, myTeamId) {
  if (!container) return;

  container.innerHTML = '';

  if (!teams || teams.length === 0) {
    container.innerHTML = '<div class="scoreboard-empty">No team data</div>';
    return;
  }

  for (const team of teams) {
    const isMyTeam = team.team_id === myTeamId;

    const teamEl = document.createElement('div');
    teamEl.className = `scoreboard-team${isMyTeam ? ' my-team' : ''}`;

    const mendiSuitsHtml = (team.collected_mendi_cards || []).map(card => {
        const suit = card.suit ? card.suit.toLowerCase() : '';
        const symbol = getSuitSymbol(card.suit);
        return `<span class="mendi-tracker-icon suit-${suit}">${symbol}</span>`;
    }).join('');

    const mendiCount = team.mendicots_won ?? 0;

    teamEl.innerHTML = `
      <span class="team-name">${escapeHtml(team.name)}</span>
      <div class="score-row">
        <span class="score-label">Tricks</span>
        <span class="score-value">${team.tricks_won ?? 0}</span>
      </div>
      <div class="mendi-premium-tracker">
        <div class="mendi-tracker-divider"></div>
        <div class="mendi-tracker-title">MENDIS COLLECTED</div>
        <div class="mendi-tracker-count">[ ${mendiCount} ]</div>
        ${mendiSuitsHtml ? `<div class="mendi-tracker-suits">${mendiSuitsHtml}</div>` : ''}
        <div class="mendi-tracker-divider"></div>
      </div>`;

    container.appendChild(teamEl);
  }
}

/* -------------------------------------------------------------------- */
/*  Helpers                                                             */
/* -------------------------------------------------------------------- */

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}
