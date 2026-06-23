/**
 * Card UI component for MendiCot.
 *
 * Exports constants for suits/ranks and a factory function
 * that returns a fully-structured DOM element for a playing card.
 */

import { getSuitSymbol } from './suit-renderer.js';

/* -------------------------------------------------------------------- */
/*  Constants                                                           */
/* -------------------------------------------------------------------- */

/**
 * @deprecated Use getSuitSymbol from suit-renderer.js instead.
 */
export const SUIT_SYMBOLS = Object.freeze({
  CLUBS:    '♣',
  DIAMONDS: '♦',
  HEARTS:   '♥',
  SPADES:   '♠',
});

/**
 * @deprecated Suit colors are now theme-aware and mapped to CSS classes directly.
 */
export const SUIT_COLORS = Object.freeze({
  CLUBS:    'clubs',
  DIAMONDS: 'diamonds',
  HEARTS:   'hearts',
  SPADES:   'spades',
});

export const RANK_DISPLAY = Object.freeze({
  TWO:   '2',
  THREE: '3',
  FOUR:  '4',
  FIVE:  '5',
  SIX:   '6',
  SEVEN: '7',
  EIGHT: '8',
  NINE:  '9',
  TEN:   '10',
  JACK:  'J',
  QUEEN: 'Q',
  KING:  'K',
  ACE:   'A',
});

/* -------------------------------------------------------------------- */
/*  Factory                                                             */
/* -------------------------------------------------------------------- */

/**
 * Create a card DOM element.
 *
 * @param {{ suit: string, rank: string, display?: string }} cardData
 * @param {{
 *   faceDown?: boolean,
 *   playable?: boolean,
 *   onClick?:  Function|null,
 *   size?:     'normal'|'small'
 * }} options
 * @returns {HTMLElement}
 */
export function createCard(cardData, options = {}) {
  const {
    faceDown = false,
    playable = false,
    onClick  = null,
    size     = 'normal',
  } = options;

  const suit = cardData?.suit ?? '';
  const rank = cardData?.rank ?? '';
  const suitSymbol  = getSuitSymbol(suit);
  const rankDisplay = RANK_DISPLAY[rank] ?? rank;
  const suitClass   = suit ? suit.toLowerCase() : 'unknown';

  // Root container
  const container = document.createElement('div');
  container.className = [
    'card-container',
    faceDown ? 'face-down' : '',
    playable ? 'playable'  : '',
    `suit-${suitClass}`,
    size === 'small' ? 'card-small' : '',
  ].filter(Boolean).join(' ');

  container.dataset.suit = suit;
  container.dataset.rank = rank;

  // Inner wrapper (for potential 3-D flip)
  const inner = document.createElement('div');
  inner.className = 'card-inner';

  // ---- Front face ----
  const front = document.createElement('div');
  front.className = 'card-front';

  // Top-left corner
  const cornerTL = document.createElement('div');
  cornerTL.className = 'card-corner top-left';
  const rankSpanTL = document.createElement('span');
  rankSpanTL.className = 'card-rank';
  rankSpanTL.textContent = rankDisplay;
  const suitSpanTL = document.createElement('span');
  suitSpanTL.className = 'card-suit-symbol';
  suitSpanTL.textContent = suitSymbol;
  cornerTL.appendChild(rankSpanTL);
  cornerTL.appendChild(suitSpanTL);

  // Center suit
  const centerSuit = document.createElement('div');
  centerSuit.className = 'card-center-suit';
  centerSuit.textContent = suitSymbol;

  // Bottom-right corner
  const cornerBR = document.createElement('div');
  cornerBR.className = 'card-corner bottom-right';
  const rankSpanBR = document.createElement('span');
  rankSpanBR.className = 'card-rank';
  rankSpanBR.textContent = rankDisplay;
  const suitSpanBR = document.createElement('span');
  suitSpanBR.className = 'card-suit-symbol';
  suitSpanBR.textContent = suitSymbol;
  cornerBR.appendChild(rankSpanBR);
  cornerBR.appendChild(suitSpanBR);

  front.appendChild(cornerTL);
  front.appendChild(centerSuit);
  front.appendChild(cornerBR);

  // ---- Back face ----
  const back = document.createElement('div');
  back.className = 'card-back';

  inner.appendChild(front);
  inner.appendChild(back);
  container.appendChild(inner);

  // Click interaction
  if (playable && typeof onClick === 'function') {
    container.addEventListener('click', () => onClick(cardData));
    container.style.cursor = 'pointer';
  }

  // Accessibility
  if (!faceDown) {
    container.setAttribute('aria-label', cardData.display ?? `${rankDisplay} of ${suit}`);
  } else {
    container.setAttribute('aria-label', 'Face-down card');
  }

  return container;
}
