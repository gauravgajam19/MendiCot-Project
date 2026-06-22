/**
 * theme-selector.js — Theme Switcher UI Component
 *
 * Dynamically generates the theme selector UI using the THEME_REGISTRY
 * from theme-manager.js and attaches event listeners.
 */

import { THEME_REGISTRY, setTheme, getCurrentTheme } from '../theme-manager.js';

let isInitialized = false;

/**
 * Initializes the theme switcher UI in the provided container.
 * 
 * @param {string} containerId - The ID of the container element.
 */
export function initThemeSwitcher(containerId) {
  const container = document.getElementById(containerId);
  if (!container) {
    console.warn(`[ThemeSelector] Container #${containerId} not found`);
    return;
  }

  // Prevent duplicate DOM generation
  container.innerHTML = '';
  
  // Only attach global listeners or set state once if needed, 
  // but we regenerate the DOM each time the profile page is entered 
  // to ensure active state is correct.
  const currentTheme = getCurrentTheme();

  Object.entries(THEME_REGISTRY).forEach(([themeId, themeConfig]) => {
    // Create theme card
    const card = document.createElement('div');
    card.className = `theme-card ${themeId === currentTheme ? 'active' : ''}`;
    card.dataset.themeId = themeId;
    
    // Create miniature preview thumbnail
    const preview = document.createElement('div');
    preview.className = 'theme-preview';
    preview.style.background = themeConfig.previewGradient;
    
    const content = document.createElement('div');
    content.className = 'theme-content';
    
    const title = document.createElement('h3');
    title.className = 'theme-title';
    title.textContent = themeConfig.name;
    
    const desc = document.createElement('p');
    desc.className = 'theme-desc';
    desc.textContent = themeConfig.description;
    
    content.appendChild(title);
    content.appendChild(desc);
    
    card.appendChild(preview);
    card.appendChild(content);
    
    // Attach event listener to set theme
    card.addEventListener('click', () => {
      setTheme(themeId);
      
      // Update active state in UI
      const allCards = container.querySelectorAll('.theme-card');
      allCards.forEach(c => c.classList.remove('active'));
      card.classList.add('active');
    });
    
    container.appendChild(card);
  });
}
