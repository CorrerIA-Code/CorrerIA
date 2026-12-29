/* As abas que rolam, o texto que se ajusta e o que abre e fecha. */
import { $, $$ } from "../core/constants.js";
import { S } from "../core/state.js";
import { desenharFluxo, desenharSaldo } from "../screens/cash-flow.js";
import { DESENHOS } from "../screens/charts.js";
import { desenharEvolucao } from "../screens/investments-charts.js";
import { desenhar } from "../shared/lit.js";
import { mosaicoG } from "./drag-row.js";
import { maisTela } from "./search.js";

// Números grandes que não cabem diminuem até caber. Pela proporção (largura que cabe ÷ largura do texto), em até 4 passos:
// funciona também quando o celular aumenta as letras (fonte grande no Android), em que o tamanho medido não é o aplicado.
export function ajustarTextos() {
  const els = $$('.stat-duo b, .inv-valor, .hl-n, .cxv-v, .inv-sec > .rot > b');  // Os números do Caixa do mês
  els.forEach(el => { el.style.fontSize = ''; });
  for (const el of els) {
    for (let n = 0; n < 4 && el.scrollWidth > el.clientWidth + 1; n++) {
      const atual = parseFloat(el.style.fontSize) || parseFloat(getComputedStyle(el).fontSize);
      el.style.fontSize = Math.max(12, atual * (el.clientWidth / el.scrollWidth) * 0.97).toFixed(2) + 'px';
    }
  }
  // Os três valores embaixo do placar encolhem juntos, até a soma das colunas caber no painel
  $$('.placar-cols').forEach(g => {
    const bs = $$('b', g), soma = () => [...g.children].reduce((s, e) => s + e.offsetWidth, 0);
    bs.forEach(b => { b.style.fontSize = ''; });
    for (let fs = 19; fs >= 12 && soma() > g.clientWidth + 1; fs--) bs.forEach(b => { b.style.fontSize = fs + 'px'; });
  });
  // Vencimentos com muitas colunas (muitos anos, 320 px). A letra não desce de 12 px (chegava a 9): os nomes do eixo que não cabem ficam um sim, um
  // não, e os valores em cima das colunas saem (tocar na coluna mostra os dois)
  $$('.venc-card').forEach(c => {
    const nomes = $$('.venc-eixo span', c), hoje = Math.max(0, nomes.findIndex(e => e.classList.contains('hoje')));
    c.classList.remove('um-sim', 'sem-valor');
    nomes.forEach(e => e.classList.remove('pula'));
    if (nomes.some(e => e.scrollWidth > e.clientWidth + 1)) {  // o de hoje e o Imediato (que tem a largura dele) nunca saem
      c.classList.add('um-sim');
      nomes.forEach((e, k) => e.classList.toggle('pula', (k - hoje) % 2 !== 0 && e.textContent !== 'Imediato'));
    }
    if ($$('.venc-bar small', c).some(e => e.scrollWidth > e.parentElement.clientWidth + 1)) c.classList.add('sem-valor');
  });
  // os dois números de cada par ficam do mesmo tamanho (o menor dos dois)
  $$('.stat-duo').forEach(duo => {
    const bs = $$('b', duo).filter(b => b.parentElement.parentElement === duo && b.style.fontSize);
    if (!bs.length) return;
    const fs = Math.min(...bs.map(b => parseFloat(b.style.fontSize)));
    $$('b', duo).filter(b => b.parentElement.parentElement === duo).forEach(b => { b.style.fontSize = fs + 'px'; });
  });
}
export function desenharGraficos() {
  for (const [k, draw] of DESENHOS) { const el = $(`[data-des="${k}"]`); if (el) desenhar(draw(), el); }
  if (S.ui.tab === 'investimentos' && $('#ch-evo')) desenharEvolucao();
  if (S.ui.tab === 'caixa' && S.ui.cxModo === 'fluxo') { desenharFluxo(); desenharSaldo(); }
  if (maisTela() === 'graficos') {  // Os gráficos e, depois deles (a altura de cada cartão), o mosaico
    desenharFluxo(); desenharSaldo();
    if ($('#ch-evo')) desenharEvolucao();
    mosaicoG();
  }
  if (maisTela() === 'config') mosaicoG();  // As Configurações em duas colunas
}
try { document.fonts.ready.then(() => { ajustarTextos(); desenharGraficos(); }); } catch { /* ok */ }

/* toda seção (cartão com cabeçalho) fecha e abre num toque no cabeçalho, com a seta no canto; o aparelho lembra as fechadas (a chave é o
   id do cartão, o data-card ou o título) */
const DOBRA_KEY = 'gerencia.fechadas';
let FECHADAS = null;
export function fechadas() {
  if (!FECHADAS) { try { FECHADAS = new Set(JSON.parse(localStorage.getItem(DOBRA_KEY) || '[]')); } catch { FECHADAS = new Set(); } }
  return FECHADAS;
}
const chaveDobra = card => {
  const t = card && card.querySelector(':scope > .mais-head h2, :scope > .rot .rot-t');
  return card ? card.id || (card.dataset && card.dataset.card) || (t ? t.textContent.trim() : '') : '';
};
export function aplicarDobras(raiz = document) {
  const f = fechadas();
  for (const cab of raiz.querySelectorAll('.card > .mais-head, .card > .rot')) {
    const card = cab.parentElement, k = chaveDobra(card);
    if (!k) continue;
    // Um cartão com data-fechado começa fechado (a Tabela por mês do Fluxo); aberto, fica guardado como «+chave»
    const off = card.hasAttribute('data-fechado') ? !f.has(`+${k}`) : f.has(k);
    card.classList.add('dobra');
    card.classList.toggle('fechada', off);
    cab.setAttribute('role', 'button');
    cab.tabIndex = -1;
    cab.setAttribute('aria-expanded', off ? 'false' : 'true');
  }
}
export function alternarDobra(cab) {
  const card = cab.parentElement, k0 = chaveDobra(card);
  if (!k0) return;
  const k = card.hasAttribute('data-fechado') ? `+${k0}` : k0;
  const f = fechadas();
  if (f.has(k)) f.delete(k); else f.add(k);
  try { localStorage.setItem(DOBRA_KEY, JSON.stringify([...f])); } catch { /* janela anônima: só por agora */ }
  aplicarDobras();
  ajustarTextos();
  desenharGraficos();
}
const cabDobra = ev => {
  const cab = ev.target.closest && ev.target.closest('.card.dobra > .mais-head, .card.dobra > .rot');
  return cab && !ev.target.closest('button, a, input, select, textarea, label, summary, [data-a]') ? cab : null;
};
document.addEventListener('click', ev => { const cab = cabDobra(ev); if (cab) alternarDobra(cab); });
document.addEventListener('keydown', ev => {
  if (ev.key !== 'Enter' && ev.key !== ' ') return;
  const cab = cabDobra(ev);
  if (cab) { ev.preventDefault(); alternarDobra(cab); }
});
