/* Pôr na página o claro ou o escuro e a cor do app. */
/* global cascaHA -- de cada app */
// o tema do Home Assistant, senão o do sistema
export function temaHA() {
  const ha = cascaHA(), dm = ha && ha.themes && ha.themes.darkMode;
  if (typeof dm === 'boolean') return dm ? 'dark' : 'light';
  return window.matchMedia && matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
}
// o tema escolhido no aparelho (claro, escuro ou, sem escolha, o do Home Assistant) posto na página
export function pintarTema(escolha) {
  const t = escolha === 'claro' ? 'light' : escolha === 'escuro' ? 'dark' : temaHA(), raiz = document.documentElement;
  if (raiz.dataset.theme !== t) raiz.dataset.theme = t;
}
// a letra no tema escuro é a cor cheia; a do Vermelho, mais clara, se lê sobre o fundo clarinho dele
export function pintarCor(fill, ink, claro = fill === '#FF5A4F' ? '#FF7268' : fill) {
  const r = document.documentElement.style;
  r.setProperty('--accent', fill);
  r.setProperty('--accent-ink', ink);
  r.setProperty('--accent-claro', claro);
}
