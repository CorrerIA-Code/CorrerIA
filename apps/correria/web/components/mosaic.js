/* Os cartões em duas colunas, em mosaico. */
import { DESK } from "../core/state.js";

/* No computador, a .ag-grade é um mosaico. As linhas da grade têm 2 px e cada cartão ocupa as linhas da altura dele (com o vão), então o seguinte
   entra na coluna mais curta, logo embaixo do que acabou. No fim de cada trecho (até um cartão na largura toda, como o Hoje nos apps), o último de
   cada coluna estica até o fim do mais comprido: a borda de baixo continua alinhada; o fechado não estica. As Configurações (a .cfg-grade de cada
   aba) em duas colunas; sem o mosaico, em linhas de dois (o CSS), e aqui só o .mos-um: o cartão que a busca deixou sozinho usa a largura toda. */
const MOSAIC_ROW = 2, MOSAIC_GAP = 18;
export function mosaic() {
  document.querySelectorAll('#app .ag-grade').forEach(mosaicGrid);
  document.querySelectorAll('#app .cfg-grade').forEach(g => {
    g.classList.toggle('mos-um', [...g.children].filter(c => !c.hidden).length < 2);
  });
}
function mosaicGrid(g) {
  const cards = [...g.children].filter(c => !c.hidden);
  [...g.children].forEach(c => { c.style.removeProperty('--mos'); });  // as linhas de cada um (o CSS só usa no computador)
  g.classList.remove('mosaico');
  g.classList.toggle('mos-um', cards.length < 2);
  if (cards.length < 2 || !(DESK && DESK.matches) || getComputedStyle(g).gridTemplateColumns.split(' ').length < 2) return;
  g.classList.add('mosaico', 'medindo');  // as alturas sem esticar
  const alt = cards.map(c => c.getBoundingClientRect().height);
  g.classList.remove('medindo');
  const span = cards.map((c, i) => Math.max(1, Math.ceil((alt[i] + MOSAIC_GAP) / MOSAIC_ROW)));
  cards.forEach((c, i) => { c.style.setProperty('--mos', span[i]); });
  const wid = g.getBoundingClientRect().width;
  const end = ts => {  // o último de cada coluna do trecho estica até o mais comprido
    const last = new Map();
    ts.forEach(i => {
      const r = cards[i].getBoundingClientRect(), x = Math.round(r.left);
      if (!last.has(x) || r.bottom > last.get(x).b) last.set(x, { i, b: r.bottom });
    });
    const max = Math.max(...[...last.values()].map(u => u.b));
    last.forEach(({ i, b }) => {
      const n = Math.round((max - b) / MOSAIC_ROW);
      if (n > 0 && !cards[i].classList.contains('fechada')) cards[i].style.setProperty('--mos', span[i] + n);
    });
  };
  let excerpt = [];
  cards.forEach((c, i) => {
    if (c.getBoundingClientRect().width > wid * 0.75) { if (excerpt.length) end(excerpt); excerpt = []; } else excerpt.push(i);
  });
  if (excerpt.length) end(excerpt);
}
let scheduledMosaic = false;
export const mosaicLater = () => {
  if (scheduledMosaic) return;
  scheduledMosaic = true;
  requestAnimationFrame(() => { scheduledMosaic = false; mosaic(); });
};
window.addEventListener('resize', mosaicLater);
if (DESK && DESK.addEventListener) DESK.addEventListener('change', mosaicLater);
if (document.fonts && document.fonts.ready) document.fonts.ready.then(mosaicLater);
