/* Arrastar uma linha para mudar a ordem. */
export const moveAt = (itemList, src, to) => { const [x] = itemList.splice(src, 1); itemList.splice(to, 0, x); return itemList; };
// o que rola em volta de um elemento: um painel, uma janela ou a página
export const scrollPage = () => document.scrollingElement || document.documentElement;
export function scrollable(el) {
  for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
    const o = getComputedStyle(p).overflowY;
    if ((o === 'auto' || o === 'scroll') && p.scrollHeight > p.clientHeight) return p;
  }
  return scrollPage();
}
/* O PADROES.md, «Mudar a ordem é arrastar e soltar»: a alça (o .grip com o data-arrasta) leva a linha, as outras abrem o espaço
   dela e o soltar grava a ordem nova. Pelo ponteiro (o dedo e o mouse), como o _cardDragStart do ResolvIA. Perto da borda, a
   janela (ou a página) rola sozinha, só para o lado em que a linha foi: pegar a que já está na borda não rola nada.
   linhas: as que trocam de lugar; dropped(de, para), nas posições delas. rola: o que rola; borda e passo: a distância da borda e o
   máximo de cada passo; pe: os botões presos no pé, onde a borda de baixo começa; presa: a linha não passa das pontas da lista;
   fim(mudou): sempre, no soltar. Pelo teclado (o «row-move» do accessibility.js, Alt com as setas), uma posição por vez, sem arrastar */
export const END_HANDLE = ['pointerup', 'pointercancel', 'lostpointercapture'];
export function moveRow(ev, grip, rows, dropped, { rola: scrolls = scrollable(grip), borda: border = 48, passo: step = 10, pe: foot = null, presa: stuck = false, fim: end = () => {} } = {}) {
  const row = rows.find(x => x.contains(grip)), src = rows.indexOf(row);
  if (ev.button > 0 || src < 0 || rows.length < 2) return false;
  if (ev.type === 'row-move') { const to = src + ev.detail.step; if (rows[to]) dropped(src, to); return false; }
  ev.preventDefault();
  const page = scrolls === scrollPage(), scroll0 = scrolls.scrollTop;
  const maximum = scrolls.scrollHeight - scrolls.clientHeight;  // medido antes: a linha que passa do pé faria a janela crescer
  const rects = rows.map(r => r.getBoundingClientRect()), middles = rects.map(r => r.top + r.height / 2);
  const upward = Math.min(...rects.map(r => r.top)) - rects[src].top, low = Math.max(...rects.map(r => r.bottom)) - rects[src].bottom;
  // o espaço que se abre é o da linha levada (com o vão), não o das outras: um nome de duas linhas encostava
  const space = rects[src].height + Math.max(0, rects[1].top - rects[0].bottom);
  const y0 = ev.clientY;
  let y = y0, target = src, raf = 0;
  try { grip.setPointerCapture(ev.pointerId); } catch { /* sem captura */ }
  row.classList.add('drag-active');
  rows.forEach((r, i) => i !== src && r.classList.add('opening'));
  const pos = () => {
    const d = y - y0 + scrolls.scrollTop - scroll0;
    row.style.transform = `translateY(${stuck ? Math.max(upward, Math.min(low, d)) : d}px)`;
    target = rows.filter((r, i) => i !== src && middles[i] < middles[src] + d).length;
    rows.forEach((r, i) => {
      if (i === src) return;
      const goes = src < target && i > src && i <= target ? -1 : target < src && i >= target && i < src ? 1 : 0;
      r.style.transform = goes ? `translateY(${goes * space}px)` : '';
    });
  };
  const scroll = () => {
    const c = page ? { top: 0, bottom: innerHeight } : scrolls.getBoundingClientRect(), background = foot ? Math.min(c.bottom, foot.getBoundingClientRect().top) : c.bottom;
    const topEdge = c.top + border, lowers = background - border, missing = y < Math.min(y0, topEdge) ? y - topEdge : y > Math.max(y0, lowers) ? y - lowers : 0;
    const goes = Math.max(0, Math.min(maximum, scrolls.scrollTop + Math.sign(missing) * Math.min(step, Math.ceil(Math.abs(missing) / 6))));
    if (missing && goes !== scrolls.scrollTop) { scrolls.scrollTop = goes; pos(); }
    raf = requestAnimationFrame(scroll);
  };
  raf = requestAnimationFrame(scroll);
  const move = e => { y = e.clientY; pos(); };
  const drop = () => {
    cancelAnimationFrame(raf);
    grip.removeEventListener('pointermove', move);
    for (const t of END_HANDLE) grip.removeEventListener(t, drop);
    rows.forEach(r => { r.style.transform = ''; r.classList.remove('drag-active', 'opening'); });
    end(target !== src);
    if (target !== src) dropped(src, target);
  };
  grip.addEventListener('pointermove', move);
  for (const t of END_HANDLE) grip.addEventListener(t, drop);
  return true;
}
export const siblingRows = (row, which) => (row ? [...row.parentElement.children].filter(x => x.matches(which)) : []);
export const onGrabHandle = getItem => { for (const type of ['pointerdown', 'row-move']) document.addEventListener(type, ev => { const g = ev.target && ev.target.closest && ev.target.closest('.grip[data-arrasta]'); if (g) getItem(ev, g); }); };
