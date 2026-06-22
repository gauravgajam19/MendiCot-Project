/**
 * theme-manager.js — Player-Specific Theme Engine Logic
 *
 * Manages the theme configuration, localStorage syncing, and applying the theme
 * to the DOM.
 */

export const THEME_REGISTRY = {
  'default-theme': {
    name: 'Default Theme',
    previewGradient: 'linear-gradient(135deg, #061326 0%, #0B1E35 100%)',
    description: 'The classic MendiCot look'
  },
  'cyber-neon': {
    name: 'Cyber Neon',
    previewGradient: 'linear-gradient(135deg, #020617 0%, #00F5FF 100%)',
    description: 'Cyberpunk esports arena'
  },
  'royal-gold': {
    name: 'Royal Gold',
    previewGradient: 'linear-gradient(135deg, #140C02 0%, #FFD700 100%)',
    description: 'Luxury casino aesthetic'
  },
  'purple-arena': {
    name: 'Purple Arena',
    previewGradient: 'linear-gradient(135deg, #140021 0%, #BB00FF 100%)',
    description: 'Tournament championship arena'
  }
};

export const THEME_VERSION = 1;
function getStorageKey() {
  let tabId = sessionStorage.getItem('mendicot_tab_id');
  if (!tabId) {
    tabId = crypto.randomUUID();
    sessionStorage.setItem('mendicot_tab_id', tabId);
  }
  return `mendicot_theme_${tabId}`;
}

/**
 * Validates if the given theme exists in the registry.
 */
function isValidTheme(themeId) {
  return THEME_REGISTRY.hasOwnProperty(themeId);
}

/**
 * Gets the currently stored theme, or falls back to default.
 */
export function getCurrentTheme() {
  try {
    const key = getStorageKey();
    const stored = sessionStorage.getItem(key);
    
    if (!stored) return 'default-theme';

    const parsed = JSON.parse(stored);
    
    // Check version and validity
    if (parsed && parsed.version === THEME_VERSION && isValidTheme(parsed.theme)) {
      return parsed.theme;
    }
    
    // Invalid or old version: remove and fallback
    sessionStorage.removeItem(key);
    return 'default-theme';
  } catch (e) {
    // Corrupted sessionStorage recovery
    console.warn('[ThemeManager] Corrupted theme storage detected, resetting to default.', e);
    sessionStorage.removeItem(getStorageKey());
    return 'default-theme';
  }
}

/**
 * Applies the given theme to the document.
 */
export function applyTheme(themeId) {
  if (!isValidTheme(themeId)) {
    themeId = 'default-theme';
  }
  document.documentElement.setAttribute('data-theme', themeId);
}

/**
 * Loads and applies the current theme from storage.
 */
export function loadTheme() {
  const currentTheme = getCurrentTheme();
  applyTheme(currentTheme);
}

/**
 * Sets a new theme, saves it to storage, and applies it instantly.
 */
export function setTheme(themeId) {
  if (!isValidTheme(themeId)) {
    console.error(`[ThemeManager] Attempted to set invalid theme: ${themeId}`);
    return;
  }
  
  try {
    const key = getStorageKey();
    sessionStorage.setItem(key, JSON.stringify({
      version: THEME_VERSION,
      theme: themeId
    }));
  } catch (e) {
    console.error('[ThemeManager] Failed to save theme to sessionStorage.', e);
  }
  
  applyTheme(themeId);
}
