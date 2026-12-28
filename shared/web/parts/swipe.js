/* Arrastar para o lado no celular: a tela do lado. */
/* Não vale começando na borda da tela (é o Voltar do celular), num campo nem numa fileira que rola para o lado.
   pode(): se a tela aceita agora; fora: o que também não arrasta (os gráficos, a barra de baixo); trocar(d): 1, a próxima (o
   dedo para a esquerda), ou -1, a anterior */
export function arrastarTelas({ pode, fora = '', trocar }) {
  let inicio = null;
  const parado = `input, textarea, select, [contenteditable], [data-noswipe]${fora && `, ${fora}`}`;
  document.addEventListener('touchstart', ev => {
    inicio = null;
    if (!ev.touches || ev.touches.length !== 1 || !pode()) return;
    const t = ev.touches[0];
    if (t.clientX < 24 || t.clientX > window.innerWidth - 24) return;
    for (let el = ev.target instanceof Element ? ev.target : ev.target.parentElement; el && el !== document.body; el = el.parentElement) {
      if (el.matches(parado)) return;
      const st = getComputedStyle(el);
      if ((st.overflowX === 'auto' || st.overflowX === 'scroll') && el.scrollWidth > el.clientWidth + 2) return;
    }
    inicio = { x: t.clientX, y: t.clientY, at: Date.now() };
  }, { passive: true });
  document.addEventListener('touchend', ev => {
    const s = inicio;
    inicio = null;
    if (!s || !ev.changedTouches || !ev.changedTouches.length || !pode()) return;
    const t = ev.changedTouches[0], dx = t.clientX - s.x, dy = t.clientY - s.y;
    if (Math.abs(dx) < 70 || Math.abs(dx) < Math.abs(dy) * 2 || Date.now() - s.at > 800) return;
    trocar(dx < 0 ? 1 : -1);
  }, { passive: true });
  document.addEventListener('touchcancel', () => { inicio = null; }, { passive: true });
}
