/* A barra lateral e a de baixo. */
import { $, DEMO, VERSION } from "../core/constants.js";
import { render } from "../core/render.js";
import { S, saveUI } from "../core/state.js";
import { sideBrl, colorOk } from "../helpers/format.js";
import { bankOf, colorOfPerson, owner, peopleList, todayValue } from "../helpers/investments-math.js";
import { speechNow, numberNow, badgeNow, setNUMBER } from "../screens/home.js";
import { attrs, draw, html, doMerge, nothing, chunks } from "../shared/lit.js";
import { SHORT, foldsSide, putOnSide } from "../shared/side-menu.js";
import { ic } from "./date-field.js";
import { appIcon } from "./header.js";
import { moreSection } from "./search.js";

/* ------------------------------------------------------------------ render */
const TABS = [
  ['inicio', 'Agora', 'clock'], ['caixa', 'Caixa', 'fluxo'], ['add', 'Adicionar', 'plus'],
  ['investimentos', 'Invest', 'wallet'], ['mais', 'Mais', 'dots'],
];
// O laranja do alto e o + da barra dizem sempre Adicionar, com a ação de cada tela (o case 'novo'); como o addButton do CorrerIA, quando o
// toque cria uma coisa só, o aria-label diz «Adicionar: <a coisa>» e o title, a coisa; quando abre a escolha (Agora, Mais e as outras telas), os
// dois «Adicionar»
function newThing() {
  const t = S.ui.tab === 'mais' && S.ui.maisTela;
  if (t) return { bancos: 'Novo banco', caixa: 'Novo fixo', financia: 'Novo financiamento', reembolsos: 'Nova despesa', categorias: 'Nova categoria' }[t] || '';  // Nos Benefícios, a escolha
  if (S.ui.tab === 'investimentos') return 'Novo investimento';
  if (S.ui.tab === 'caixa') return S.ui.cxFiltro === 'entradas' ? 'Novo recebimento' : 'Nova despesa';
  return '';
}
export function addAttrs() {
  const c = newThing();
  return c ? { 'aria-label': `Adicionar: ${c.toLowerCase()}`, title: c } : { 'aria-label': 'Adicionar', title: 'Adicionar' };
}
export function renderNav() {
  setNUMBER(numberNow());
  draw(chunks(TABS.map(([k, n, i]) => k === 'add'
    ? html`<button class="add" data-a="novo" ${attrs(addAttrs())}><span class="pill">${ic('plus')}</span></button>`
    : html`<button class="${S.ui.tab === k ? 'on' : ''}" data-a="tab" data-v="${k}" aria-current=${S.ui.tab === k ? 'page' : nothing} ${attrs(k === 'inicio' ? speechNow() : null)}>${ic(i)}${n}${k === 'inicio' ? badgeNow() : ''}</button>`)), $('#nav .in'));
}

// Computador (1000 px ou mais): barra lateral no lugar das abas de baixo, como no ResolvIA, no CronologIA e no InventarIA.
// Seções, Buscar (tecla /), os bancos e as pessoas com dinheiro aqui; cada um abre a Carteira já filtrada.
export function goFetch() {
  // como o Buscar dos outros apps: procura em todos os investimentos
  Object.assign(S.ui, { tab: 'investimentos', filtro: 'todos', pessoa: null, banco: null });
  saveUI(); render(); window.scrollTo(0, 0);
  const q = $('#q'); if (q) q.focus();
}
putOnSide();
export function paintSide() {
  let el = $('#sidebar');
  if (!el) { el = document.createElement('aside'); el.id = 'sidebar'; el.setAttribute('aria-label', 'Menu'); document.body.prepend(el); }
  const d = S.d, u = S.ui, tab = u.tab;
  // com um banco ou uma pessoa aberta, só ele fica marcado (como a lista aberta no ResolvIA)
  const inWallet = tab === 'investimentos';
  const openedItem = inWallet && ((u.banco && u.filtro === 'todos') || (u.filtro === 'terc' && u.pessoa && !u.banco));
  // O data-caminho do new-tab.js
  const inRel = tab === 'mais' && (moreSection() === 'relatorio' || moreSection() === 'graficos');
  const link = (k, n, i) => html`<button class="side-link" data-a="tab" data-v="${k}" data-caminho="/${k === 'inicio' ? 'agora' : k}" aria-current=${tab === k && !(k === 'investimentos' && openedItem) && !(k === 'mais' && inRel) ? 'page' : nothing} ${attrs(k === 'inicio' ? speechNow() : null)} title=${SHORT ? n : nothing}>${ic(i)}<span>${n}</span>${k === 'inicio' ? badgeNow() : ''}</button>`;
  let h = doMerge(html`<div class="side-upper"><button type="button" class="side-brand brand-mark" data-a="tab" data-v="inicio" tabindex="-1" aria-label="GerencIA: ir para o Agora" title="Agora">${appIcon()}${SHORT ? '' : html`Gerenc<span>IA</span>`}</button>${foldsSide()}</div><nav class="side-nav" aria-label="Seções">
    ${link('inicio', 'Agora', 'clock')}
    ${/* Sem o Buscar; a tecla / continua */ ''}
    ${/* Sem o número das atrasadas */ ''}    ${link('caixa', 'Caixa', 'fluxo')}
    ${link('investimentos', 'Investimentos', 'wallet')}
    ${ ''}<button class="side-link" data-a="mais-tela" data-v="graficos" data-caminho="/graficos" aria-current=${moreSection() === 'graficos' ? 'page' : nothing} title=${SHORT ? 'Gráficos' : nothing}>${ic('chart-column')}<span>Gráficos</span></button>
    <button class="side-link" data-a="mais-tela" data-v="relatorio" data-caminho="/relatorio" aria-current=${moreSection() === 'relatorio' ? 'page' : nothing} title=${SHORT ? 'Relatório' : nothing}>${ic('clipboard-list')}<span>Relatório</span></button>
    ${/* O Relatório de oportunidades e benefícios é uma aba do Relatório (sem a linha Oportunidades) */ ''}
    ${link('mais', 'Mais', 'dots')}</nav>`);
  const pb = new Map();
  for (const i of d.investimentos) pb.set(i.banco || '', (pb.get(i.banco || '') || 0) + todayValue(i));
  const banks = [...pb].sort((a, b) => b[1] - a[1]);
  if (banks.length) {
    h = doMerge(h, html`<div class="side-h"><span>Bancos</span><small>${banks.length}</small></div><div class="side-items">${banks.map(([id, v]) => {
      const b = bankOf(id), on = inWallet && u.banco === (id || '-') && u.filtro === 'todos';
      return html`<button class="side-item" data-a="lado-banco" data-v="${id || '-'}" data-caminho="/banco/${encodeURIComponent(id || '-')}" aria-current=${on ? 'page' : nothing}><span class="side-tile" style="--c:${colorOk(b?.cor) || 'var(--c0)'}">${(b?.nome || '?').slice(0, 1).toUpperCase()}</span><span class="sl-name">${b?.nome || 'Sem banco'}</span><span class="sl-num">${sideBrl(v)}</span></button>`;
    })}</div>`);
  }
  const ps = peopleList();
  if (ps.length) {
    h = doMerge(h, html`<div class="side-h"><span>De terceiros</span><small>${ps.length}</small></div><div class="side-items">${ps.map(p => {
      const v = d.investimentos.filter(i => i.titular === 'terceiros' && owner(i) === p).reduce((s2, i) => s2 + todayValue(i), 0);
      const on = inWallet && u.filtro === 'terc' && u.pessoa === p && !u.banco;
      return html`<button class="side-item" data-a="pessoa" data-v="${p}" data-caminho="/pessoa/${encodeURIComponent(p)}" aria-current=${on ? 'page' : nothing}><span class="side-tile${colorOfPerson(p) ? '' : ' third'}" style=${colorOfPerson(p) ? `--c:${colorOfPerson(p)}` : nothing}>${p.slice(0, 1).toUpperCase()}</span><span class="sl-name">${p}</span><span class="sl-num">${sideBrl(v)}</span></button>`;
    })}</div>`);
  }
  h = doMerge(h, html`<apps-do-site></apps-do-site><p class="side-foot">GerencIA ${VERSION}${DEMO ? ' · prévia' : ''}</p>`);
  draw(h, el);
}
