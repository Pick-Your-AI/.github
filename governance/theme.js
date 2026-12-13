'use strict';
// Loaded in <head> so a stored theme applies before the first paint.
const themeRoot = document.documentElement;
const systemLight = window.matchMedia('(prefers-color-scheme: light)');
let storedTheme = null;
try { storedTheme = localStorage.getItem('theme'); } catch { /* storage blocked: follow the system */ }
if (storedTheme === 'light' || storedTheme === 'dark') themeRoot.dataset.theme = storedTheme;
function currentTheme() {
  return themeRoot.dataset.theme || (systemLight.matches ? 'light' : 'dark');
}
document.addEventListener('DOMContentLoaded', () => {
  const button = document.querySelector('#theme');
  const show = () => { button.textContent = currentTheme() === 'dark' ? 'Use light theme' : 'Use dark theme'; };
  button.addEventListener('click', () => {
    themeRoot.dataset.theme = currentTheme() === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('theme', themeRoot.dataset.theme); } catch { /* applies to this visit only */ }
    show();
  });
  systemLight.addEventListener('change', show);
  show();
  button.hidden = false;
});
