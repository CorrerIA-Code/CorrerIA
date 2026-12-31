/* As abas que rolam, o texto que se ajusta e o que abre e fecha. */
import { $, $$ } from "../core/constants.js";
import { S } from "../core/state.js";
import { drawFlow, drawBalance } from "../screens/cash-flow.js";
import { DRAWINGS } from "../screens/charts.js";
import { drawTrend } from "../screens/investments-charts.js";
import { draw } from "../shared/lit.js";
import { mosaicG } from "./drag-row.js";
import { moreSection } from "./search.js";

// Números grandes que não cabem diminuem até caber. Pela proporção (largura que cabe ÷ largura do texto), em até 4 passos:
// funciona também quando o celular aumenta as letras (fonte grande no Android), em que o tamanho medido não é o aplicado.
export function adjustTexts() {
  const els = $$('.stat-duo b, .assets-evo b, .invest-value, .hl-n, .cash-view-v, .invest-sec > .rot > b');  // Os números do Caixa do mês
  els.forEach(el => { el.style.fontSize = ''; });
  for (const el of els) {
    for (let n = 0; n < 4 && el.scrollWidth > el.clientWidth + 1; n++) {
      const current = parseFloat(el.style.fontSize) || parseFloat(getComputedStyle(el).fontSize);
      el.style.fontSize = Math.max(12, current * (el.clientWidth / el.scrollWidth) * 0.97).toFixed(2) + 'px';
    }
  }
  // Os três valores embaixo do placar encolhem juntos, até a soma das colunas caber no painel
  $$('.scoreboard-cols').forEach(g => {
    const bs = $$('b', g), total = () => [...g.children].reduce((s, e) => s + e.offsetWidth, 0);
    bs.forEach(b => { b.style.fontSize = ''; });
    for (let fs = 19; fs >= 12 && total() > g.clientWidth + 1; fs--) bs.forEach(b => { b.style.fontSize = fs + 'px'; });
  });
  // Vencimentos com muitas colunas (muitos anos, 320 px). A letra não desce de 12 px (chegava a 9): os nomes do eixo que não cabem ficam um sim, um
  // não, e os valores em cima das colunas saem (tocar na coluna mostra os dois)
  $$('.due-card').forEach(c => {
    const names = $$('.due-axis span', c), today = Math.max(0, names.findIndex(e => e.classList.contains('hoje')));
    c.classList.remove('one-yes', 'no-value');
    names.forEach(e => e.classList.remove('skip'));
    if (names.some(e => e.scrollWidth > e.clientWidth + 1)) {  // o de hoje e o Imediato (que tem a largura dele) nunca saem
      c.classList.add('one-yes');
      names.forEach((e, k) => e.classList.toggle('skip', (k - today) % 2 !== 0 && e.textContent !== 'Imediato'));
    }
    if ($$('.due-bar small', c).some(e => e.scrollWidth > e.parentElement.clientWidth + 1)) c.classList.add('no-value');
  });
  // os números de cada grupo ficam do mesmo tamanho (o menor deles)
  $$('.stat-duo, .assets-evo').forEach(duo => {
    const bs = $$('b', duo).filter(b => b.parentElement.parentElement === duo && b.style.fontSize);
    if (!bs.length) return;
    const fs = Math.min(...bs.map(b => parseFloat(b.style.fontSize)));
    $$('b', duo).filter(b => b.parentElement.parentElement === duo).forEach(b => { b.style.fontSize = fs + 'px'; });
  });
}
export function drawCharts() {
  for (const [k, drawAll] of DRAWINGS) { const el = $(`[data-des="${k}"]`); if (el) draw(drawAll(), el); }
  if (S.ui.tab === 'investimentos' && $('#ch-evo')) drawTrend();
  if (S.ui.tab === 'caixa' && S.ui.cxModo === 'fluxo') { drawFlow(); drawBalance(); }
  if (moreSection() === 'graficos') {  // Os gráficos e, depois deles (a altura de cada cartão), o mosaico
    drawFlow(); drawBalance();
    if ($('#ch-evo')) drawTrend();
    mosaicG();
  }
  if (moreSection() === 'config') mosaicG();  // As Configurações em duas colunas
}
try { document.fonts.ready.then(() => { adjustTexts(); drawCharts(); }); } catch { /* ok */ }

/* toda seção (cartão com cabeçalho) fecha e abre num toque no cabeçalho, com a seta no canto; o aparelho lembra as fechadas (a chave é o
   id do cartão, o data-card ou o título) */
const FOLD_KEY = 'gerencia.fechadas';
let CLOSED_LIST = null;
export function closedList() {
  if (!CLOSED_LIST) { try { CLOSED_LIST = new Set(JSON.parse(localStorage.getItem(FOLD_KEY) || '[]')); } catch { CLOSED_LIST = new Set(); } }
  return CLOSED_LIST;
}
const foldKey = card => {
  const t = card && card.querySelector(':scope > .more-head h2, :scope > .rot .rot-t');
  return card ? card.id || (card.dataset && card.dataset.card) || (t ? t.textContent.trim() : '') : '';
};
export function applyFolds(root = document) {
  const f = closedList();
  for (const hdr of root.querySelectorAll('.card > .more-head, .card > .rot')) {
    const card = hdr.parentElement, k = foldKey(card);
    if (!k) continue;
    // Um cartão com data-fechado começa fechado (a Tabela por mês do Fluxo); aberto, fica guardado como «+chave»
    const off = card.hasAttribute('data-fechado') ? !f.has(`+${k}`) : f.has(k);
    card.classList.add('fold');
    card.classList.toggle('folded', off);
    hdr.setAttribute('role', 'button');
    hdr.tabIndex = -1;
    hdr.setAttribute('aria-expanded', off ? 'false' : 'true');
  }
}
export function toggleFold(hdr) {
  const card = hdr.parentElement, k0 = foldKey(card);
  if (!k0) return;
  const k = card.hasAttribute('data-fechado') ? `+${k0}` : k0;
  const f = closedList();
  if (f.has(k)) f.delete(k); else f.add(k);
  try { localStorage.setItem(FOLD_KEY, JSON.stringify([...f])); } catch { /* janela anônima: só por agora */ }
  applyFolds();
  adjustTexts();
  drawCharts();
}
const foldHdr = ev => {
  const hdr = ev.target.closest && ev.target.closest('.card.fold > .more-head, .card.fold > .rot');
  return hdr && !ev.target.closest('button, a, input, select, textarea, label, summary, [data-a]') ? hdr : null;
};
document.addEventListener('click', ev => { const hdr = foldHdr(ev); if (hdr) toggleFold(hdr); });
document.addEventListener('keydown', ev => {
  if (ev.key !== 'Enter' && ev.key !== ' ') return;
  const hdr = foldHdr(ev);
  if (hdr) { ev.preventDefault(); toggleFold(hdr); }
});
