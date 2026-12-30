/* Pôr na página o claro ou o escuro e a cor do app. */
/* global haShell -- de cada app */
// o tema do Home Assistant, senão o do sistema
export function haTheme() {
  const ha = haShell(), dm = ha && ha.themes && ha.themes.darkMode;
  if (typeof dm === 'boolean') return dm ? 'dark' : 'light';
  return window.matchMedia && matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
}
// o tema escolhido no aparelho (claro, escuro ou, sem escolha, o do Home Assistant) posto na página
export function renderTheme(choice) {
  const t = choice === 'claro' ? 'light' : choice === 'escuro' ? 'dark' : haTheme(), root = document.documentElement;
  if (root.dataset.theme !== t) root.dataset.theme = t;
}
// a letra no tema escuro é a cor cheia; a do Vermelho, mais clara, se lê sobre o fundo clarinho dele
export function renderColor(fill, ink, light = fill === '#FF5A4F' ? '#FF7268' : fill) {
  const r = document.documentElement.style;
  r.setProperty('--accent', fill);
  r.setProperty('--accent-ink', ink);
  r.setProperty('--accent-claro', light);
}
