/**
 * suit-renderer.js — Centralized Suit Renderer
 * 
 * Exclusively provides the mapping from suit string to symbol.
 * No frontend component is allowed to manually render suit symbols.
 */

const SUIT_SYMBOL_MAP = {
  SPADES: '♠',
  HEARTS: '♥',
  DIAMONDS: '♦',
  CLUBS: '♣'
};

/**
 * Returns the symbol for a given suit.
 * @param {string} suit - The suit name (e.g., 'SPADES')
 * @returns {string} The corresponding suit symbol or empty string.
 */
export function getSuitSymbol(suit) {
  if (!suit) return '';
  return SUIT_SYMBOL_MAP[suit.toUpperCase()] || suit.toUpperCase();
}
