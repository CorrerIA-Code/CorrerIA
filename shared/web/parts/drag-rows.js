/* Arrastar uma linha para mudar a ordem. */
export const moverEm = (lista, de, para) => { const [x] = lista.splice(de, 1); lista.splice(para, 0, x); return lista; };
// o que rola em volta de um elemento: um painel, uma janela ou a página
export const rolaPagina = () => document.scrollingElement || document.documentElement;
export function rolante(el) {
  for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
    const o = getComputedStyle(p).overflowY;
    if ((o === 'auto' || o === 'scroll') && p.scrollHeight > p.clientHeight) return p;
  }
  return rolaPagina();
}
/* O PADROES.md, «Mudar a ordem é arrastar e soltar»: a alça (o .grip com o data-arrasta) leva a linha, as outras abrem o espaço
   dela e o soltar grava a ordem nova. Pelo ponteiro (o dedo e o mouse), como o _cardDragStart do ResolvIA. Perto da borda, a
   janela (ou a página) rola sozinha, só para o lado em que a linha foi: pegar a que já está na borda não rola nada.
   linhas: as que trocam de lugar; soltou(de, para), nas posições delas. rola: o que rola; borda e passo: a distância da borda e o
   máximo de cada passo; pe: os botões presos no pé, onde a borda de baixo começa; presa: a linha não passa das pontas da lista;
   fim(mudou): sempre, no soltar. Pelo teclado (o «row-move» do accessibility.js, Alt com as setas), uma posição por vez, sem arrastar */
export const FIM_ALCA = ['pointerup', 'pointercancel', 'lostpointercapture'];
export function levarLinha(ev, grip, linhas, soltou, { rola = rolante(grip), borda = 48, passo = 10, pe = null, presa = false, fim = () => {} } = {}) {
  const linha = linhas.find(x => x.contains(grip)), de = linhas.indexOf(linha);
  if (ev.button > 0 || de < 0 || linhas.length < 2) return false;
  if (ev.type === 'row-move') { const to = de + ev.detail.step; if (linhas[to]) soltou(de, to); return false; }
  ev.preventDefault();
  const pagina = rola === rolaPagina(), rola0 = rola.scrollTop;
  const maximo = rola.scrollHeight - rola.clientHeight;  // medido antes: a linha que passa do pé faria a janela crescer
  const rects = linhas.map(r => r.getBoundingClientRect()), meios = rects.map(r => r.top + r.height / 2);
  const cima = Math.min(...rects.map(r => r.top)) - rects[de].top, baixo = Math.max(...rects.map(r => r.bottom)) - rects[de].bottom;
  // o espaço que se abre é o da linha levada (com o vão), não o das outras: um nome de duas linhas encostava
  const espaco = rects[de].height + Math.max(0, rects[1].top - rects[0].bottom);
  const y0 = ev.clientY;
  let y = y0, alvo = de, raf = 0;
  try { grip.setPointerCapture(ev.pointerId); } catch { /* sem captura */ }
  linha.classList.add('arrastando');
  linhas.forEach((r, i) => i !== de && r.classList.add('abrindo'));
  const pos = () => {
    const d = y - y0 + rola.scrollTop - rola0;
    linha.style.transform = `translateY(${presa ? Math.max(cima, Math.min(baixo, d)) : d}px)`;
    alvo = linhas.filter((r, i) => i !== de && meios[i] < meios[de] + d).length;
    linhas.forEach((r, i) => {
      if (i === de) return;
      const vai = de < alvo && i > de && i <= alvo ? -1 : alvo < de && i >= alvo && i < de ? 1 : 0;
      r.style.transform = vai ? `translateY(${vai * espaco}px)` : '';
    });
  };
  const rolar = () => {
    const c = pagina ? { top: 0, bottom: innerHeight } : rola.getBoundingClientRect(), fundo = pe ? Math.min(c.bottom, pe.getBoundingClientRect().top) : c.bottom;
    const alto = c.top + borda, baixa = fundo - borda, falta = y < Math.min(y0, alto) ? y - alto : y > Math.max(y0, baixa) ? y - baixa : 0;
    const vai = Math.max(0, Math.min(maximo, rola.scrollTop + Math.sign(falta) * Math.min(passo, Math.ceil(Math.abs(falta) / 6))));
    if (falta && vai !== rola.scrollTop) { rola.scrollTop = vai; pos(); }
    raf = requestAnimationFrame(rolar);
  };
  raf = requestAnimationFrame(rolar);
  const mover = e => { y = e.clientY; pos(); };
  const soltar = () => {
    cancelAnimationFrame(raf);
    grip.removeEventListener('pointermove', mover);
    for (const t of FIM_ALCA) grip.removeEventListener(t, soltar);
    linhas.forEach(r => { r.style.transform = ''; r.classList.remove('arrastando', 'abrindo'); });
    fim(alvo !== de);
    if (alvo !== de) soltou(de, alvo);
  };
  grip.addEventListener('pointermove', mover);
  for (const t of FIM_ALCA) grip.addEventListener(t, soltar);
  return true;
}
export const linhasIrmas = (linha, qual) => (linha ? [...linha.parentElement.children].filter(x => x.matches(qual)) : []);
export const aoPegarAlca = pegar => { for (const type of ['pointerdown', 'row-move']) document.addEventListener(type, ev => { const g = ev.target && ev.target.closest && ev.target.closest('.grip[data-arrasta]'); if (g) pegar(ev, g); }); };
