import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { createCard } from '../frontend/js/components/card-ui.js';
import { initScoreboard, updateScoreboard } from '../frontend/js/components/scoreboard.js';
import { initTurnIndicator, updateTurnIndicator } from '../frontend/js/components/turn-indicator.js';

describe('UI Components', () => {

  describe('Card UI Component (card-ui.js)', () => {
    it('should render a face-up card correctly', () => {
      const cardData = { suit: 'HEARTS', rank: 'TEN', display: '10 of HEARTS' };
      const cardEl = createCard(cardData, { faceDown: false });

      expect(cardEl.className).toContain('card-container');
      expect(cardEl.className).toContain('suit-hearts');
      expect(cardEl.dataset.suit).toBe('HEARTS');
      expect(cardEl.dataset.rank).toBe('TEN');
      expect(cardEl.getAttribute('aria-label')).toBe('10 of HEARTS');

      // Check for front face element
      const frontFace = cardEl.querySelector('.card-front');
      expect(frontFace).toBeDefined();
      expect(frontFace.innerHTML).toContain('10');
      expect(frontFace.innerHTML).toContain('♥');
    });

    it('should render a face-down card correctly', () => {
      const cardEl = createCard(null, { faceDown: true });

      expect(cardEl.className).toContain('face-down');
      expect(cardEl.getAttribute('aria-label')).toBe('Face-down card');

      const backFace = cardEl.querySelector('.card-back');
      expect(backFace).toBeDefined();
    });

    it('should support rendering small size cards', () => {
      const cardEl = createCard({ suit: 'SPADES', rank: 'ACE' }, { size: 'small' });
      expect(cardEl.className).toContain('card-small');
    });

    it('should handle playable state and clicks', () => {
      const cardData = { suit: 'DIAMONDS', rank: 'KING' };
      let clickedCard = null;
      const onClick = (card) => { clickedCard = card; };

      const cardEl = createCard(cardData, { playable: true, onClick });

      expect(cardEl.className).toContain('playable');
      expect(cardEl.style.cursor).toBe('pointer');

      // Click
      cardEl.click();
      expect(clickedCard).toEqual(cardData);
    });

    it('should not fire click handler if card is not playable', () => {
      const cardData = { suit: 'DIAMONDS', rank: 'KING' };
      let clicked = false;
      const onClick = () => { clicked = true; };

      const cardEl = createCard(cardData, { playable: false, onClick });
      cardEl.click();
      expect(clicked).toBe(false);
    });
  });

  describe('Scoreboard Component (scoreboard.js)', () => {
    let container;

    beforeEach(() => {
      container = document.createElement('div');
      container.id = 'game-scoreboard';
      document.body.appendChild(container);
      initScoreboard('game-scoreboard');
    });

    afterEach(() => {
      document.body.innerHTML = '';
    });

    it('should render empty state when no team data exists', () => {
      updateScoreboard([], null);
      expect(container.textContent).toContain('No team data');
    });

    it('should render team names and scores, highlighting the local player team', () => {
      const teams = [
        { team_id: 't1', name: 'Team One', tricks_won: 3, mendicots_won: 1 },
        { team_id: 't2', name: 'Team Two', tricks_won: 5, mendicots_won: 0 }
      ];

      updateScoreboard(teams, 't1');

      const teamElements = container.querySelectorAll('.scoreboard-team');
      expect(teamElements.length).toBe(2);

      // t1 should have my-team class
      expect(teamElements[0].className).toContain('my-team');
      expect(teamElements[0].innerHTML).toContain('Team One');
      expect(teamElements[0].innerHTML).toContain('3');
      expect(teamElements[0].innerHTML).toContain('1');

      // t2 should NOT have my-team class
      expect(teamElements[1].className).not.toContain('my-team');
      expect(teamElements[1].innerHTML).toContain('Team Two');
      expect(teamElements[1].innerHTML).toContain('5');
      expect(teamElements[1].innerHTML).toContain('0');
    });
  });

  describe('Turn Indicator Component (turn-indicator.js)', () => {
    let container;

    beforeEach(() => {
      container = document.createElement('div');
      container.id = 'turn-indicator';
      document.body.appendChild(container);
      initTurnIndicator('turn-indicator');
    });

    afterEach(() => {
      document.body.innerHTML = '';
    });

    it('should display nothing if currentTurnPlayerId is null', () => {
      updateTurnIndicator(null, 'p1', []);
      const textEl = container.querySelector('.turn-text');
      expect(textEl.textContent).toBe('');
    });

    it('should display "Your Turn!" if it matches local player', () => {
      updateTurnIndicator('p1', 'p1', []);
      
      const indicator = container.querySelector('.turn-indicator');
      expect(indicator.className).toContain('my-turn');
      
      const textEl = container.querySelector('.turn-text');
      expect(textEl.textContent).toBe('Your Turn!');
    });

    it('should display "{PlayerName}\'s Turn" if it is another player\'s turn', () => {
      const players = [
        { player_id: 'p1', name: 'Alice' },
        { player_id: 'p2', name: 'Bob' }
      ];

      updateTurnIndicator('p2', 'p1', players);

      const indicator = container.querySelector('.turn-indicator');
      expect(indicator.className).not.toContain('my-turn');

      const textEl = container.querySelector('.turn-text');
      expect(textEl.textContent).toBe("Bob's Turn");
    });

    it('should fallback to player_id if name is not found', () => {
      updateTurnIndicator('p3', 'p1', []);
      const textEl = container.querySelector('.turn-text');
      expect(textEl.textContent).toBe("p3's Turn");
    });
  });
});
