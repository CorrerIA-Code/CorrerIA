/* Os cartões em duas colunas, em mosaico. */
import { MOSAIC_ROW } from "../screens/charts.js";

// O ingresso do Agora sozinho na coluna dele cresce até o fim da coluna do lado; se fosse deixar de parecer um ingresso, vai para a largura toda (o
// inteiro), com os cartões embaixo
export function mosaicGrid(g, integer) {
  const cards = [...g.children].filter(c => !c.hidden), ing = cards.find(c => c.classList.contains('ticket'));
  // Um .broad (os três Quero) corta o mosaico em trechos, e as duas colunas de cada um terminam juntas; o cartão sozinho no trecho dele e o ingresso
  // sem ninguém ao lado ocupam a largura toda: nada solto no vazio
  const wide = c => c.classList.contains('broad'), excerpts = [[]];
  if (ing && cards.length > 1 && wide(cards[cards.indexOf(ing) + 1] || ing)) integer = true;
  cards.forEach(c => { if (wide(c) || (integer && c === ing)) excerpts.push([]); else excerpts[excerpts.length - 1].push(c); });
  cards.forEach(c => { c.style.removeProperty('--mosaic'); c.classList.remove('mosaic-only'); });
  excerpts.forEach(x => { if (x.length === 1) x[0].classList.add('mosaic-only'); });
  g.classList.remove('mosaic-on');
  g.classList.toggle('mosaic-one', cards.length - (integer ? 1 : 0) < 2);
  if (ing) ing.classList.toggle('full-width', !!integer);
  if (ing && !ing.dataset.nivel) ing.style.removeProperty('min-height');
  if (cards.length < 2 || getComputedStyle(g).gridTemplateColumns.split(' ').length < 2) return;
  g.classList.add('mosaic-on', 'measuring');
  const gap = parseFloat(getComputedStyle(g).getPropertyValue('--mosaic-gap')) || 0;
  const span = new Map(cards.map(c => [c, Math.max(1, Math.ceil((c.getBoundingClientRect().height + gap) / MOSAIC_ROW))]));
  g.classList.remove('measuring');
  span.forEach((n, c) => c.style.setProperty('--mosaic', n));
  // o último de cada coluna, em cada trecho
  const viewEnds = () => excerpts.filter(x => x.length).map(x => {
    const last = new Map();
    x.forEach(c => { const r = c.getBoundingClientRect(), k = Math.round(r.left); if (!last.has(k) || r.bottom > last.get(k).b) last.set(k, { c, b: r.bottom }); });
    return { us: [...last.values()], max: Math.max(...[...last.values()].map(u => u.b)) };
  });
  let endList = viewEnds();
  if (ing && !integer && endList.some(f => f.us.some(u => u.c === ing && f.max > u.b))) {
    const r = ing.getBoundingClientRect(), f = endList.find(x => x.us.some(u => u.c === ing));
    if (f.max - r.top > Math.min(320, r.width / 1.5)) { mosaicGrid(g, true); return; }
  }
  /* O cartão embaixo do ingresso começa na altura de um da outra coluna. Com o nome comprido, o ingresso passa dos dois cartões fechados e cresce
     até o seguinte */
  if (ing && !integer && !ing.dataset.nivel) {
    const r = ing.getBoundingClientRect(), end = r.bottom + gap, topList = cards.map(c => c.getBoundingClientRect()).filter(c => Math.abs(c.left - r.left) > 1).map(c => c.top);
    const n = Math.round((Math.min(...topList.filter(y => y >= end - 1)) - end) / MOSAIC_ROW);
    if (n > 0 && n * MOSAIC_ROW <= 100) {
      ing.style.minHeight = `${r.height + n * MOSAIC_ROW}px`; ing.dataset.nivel = '1';
      mosaicGrid(g); delete ing.dataset.nivel; return;
    }
  }
  // dois cartões lado a lado que terminariam quase juntos terminam juntos, e os de baixo começam na mesma linha
  excerpts.forEach(x => x.forEach(c => {
    if (c === ing || c.classList.contains('folded')) return;
    const r = c.getBoundingClientRect(), missing = x.map(o => o.getBoundingClientRect()).filter(o => Math.abs(o.left - r.left) > 1).map(o => o.bottom - r.bottom).filter(d => d > 1 && d <= 24);
    if (!missing.length) return;
    span.set(c, span.get(c) + Math.round(Math.min(...missing) / MOSAIC_ROW));
    c.style.setProperty('--mosaic', span.get(c));
  }));
  endList = viewEnds();
  endList.forEach(f => f.us.forEach(({ c, b }) => {
    const n = Math.round((f.max - b) / MOSAIC_ROW);
    if (n > 0 && !c.classList.contains('folded')) c.style.setProperty('--mosaic', span.get(c) + n);
  }));
}
/* No computador, os cartões de cada aba das Configurações em duas colunas. Sem o mosaico, em linhas de dois (o CSS: os dois de uma linha com a
   altura do maior); aqui só o .mosaic-one: o cartão que a busca deixou sozinho usa a largura toda. No celular, um embaixo do outro. */
// Também o que sobra sozinho na última linha (ou antes do Uso da IA, que já usa a largura toda): o .cfg-only
export function mosaic() {
  document.querySelectorAll('#app .cfg-grid').forEach(g => {
    const v = [...g.children].filter(c => { c.classList.remove('cfg-only'); return !c.hidden; });
    g.classList.toggle('mosaic-one', v.length < 2);
    let halfHour = null;  // o cartão à espera do par
    const so = c => c && c.classList.add('cfg-only');
    const whole = c => c.id === 'uso-ia' || c.id === 'streamings' || (c.id === 'novidades' && !!c.querySelector('.choices.every'));  // Ligadas, as sete escolhas não cabem em meia tela
    v.forEach(c => {
      if (whole(c)) { so(halfHour); so(c); halfHour = null; } else halfHour = halfHour ? null : c;
    });
    so(halfHour);
  });
}
