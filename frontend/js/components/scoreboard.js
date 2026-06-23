/**
 * Scoreboard component for MendiCot.
 *
 * Compact esports-style scoreboard with suit symbols.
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
}

/**
 * Re-render the scoreboard with compact esports style.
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
    container.innerHTML = '<div class="scoreboard-empty">—</div>';
    return;
  }

  for (const team of teams) {
    const isMyTeam = team.team_id === myTeamId;

    const teamEl = document.createElement('div');
    teamEl.className = `scoreboard-team${isMyTeam ? ' my-team' : ''}`;

    // Build mendi suits icons
    const mendiSuits = (team.collected_mendi_cards || []).map(card => {
      const suit = card.suit ? card.suit.toLowerCase() : '';
      const symbol = getSuitSymbol(card.suit);
      const span = document.createElement('span');
      span.className = `mendi-icon suit-${suit}`;
      span.textContent = symbol;
      return span;
    });

    const mName = document.createElement('span');
    mName.className = 'sb-team-name';
    mName.textContent = team.name || team.team_id;

    const mStats = document.createElement('div');
    mStats.className = 'sb-stats';

    // Tricks row
    const tricksRow = document.createElement('div');
    tricksRow.className = 'sb-stat';
    const tricksLabel = document.createElement('span');
    tricksLabel.className = 'sb-stat-label';
    tricksLabel.textContent = 'T';
    const tricksVal = document.createElement('span');
    tricksVal.className = 'sb-stat-val';
    tricksVal.textContent = team.tricks_won ?? 0;
    tricksRow.appendChild(tricksLabel);
    tricksRow.appendChild(tricksVal);

    // Mendis row
    const mendiRow = document.createElement('div');
    mendiRow.className = 'sb-stat';
    const mendiLabel = document.createElement('span');
    mendiLabel.className = 'sb-stat-label';
    mendiLabel.textContent = 'M';
    const mendiVal = document.createElement('span');
    mendiVal.className = 'sb-stat-val';
    mendiVal.textContent = team.mendicots_won ?? 0;
    mendiRow.appendChild(mendiLabel);
    mendiRow.appendChild(mendiVal);

    // Mendi suits collected
    const suitsRow = document.createElement('div');
    suitsRow.className = 'sb-mendi-suits';
    mendiSuits.forEach(s => suitsRow.appendChild(s));

    mStats.appendChild(tricksRow);
    mStats.appendChild(mendiRow);

    teamEl.appendChild(mName);
    teamEl.appendChild(mStats);
    teamEl.appendChild(suitsRow);

    container.appendChild(teamEl);
  }
}
