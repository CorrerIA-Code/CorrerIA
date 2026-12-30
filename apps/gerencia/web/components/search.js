/* O campo de busca e a busca dentro das Configurações. */
import { nothingFound } from "../api/server.js";
import { rgbHex } from "../core/constants.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { appColor } from "../core/theme.js";
import { searchRows } from "../screens/more.js";
import { oportOn } from "../screens/promotions.js";
import { finOn } from "../screens/purchase-simulator.js";
import { refundOn } from "../screens/refunds.js";
import { html, live, valorVivo } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { ic } from "./date-field.js";
import { mosaicG } from "./drag-row.js";

/* ------------------------------------------------------------------ Mais: um menu, como no InventarIA */
// Mais abre um menu: cada função tem a sua linha e a sua tela (Bancos, Caixa, Invest), o Relatório de patrimônio abre
// direto, depois Configurações, com as abas Integrações, Dados, Aparência e Opções, e Sobre por último.
// A tela aberta fica em S.ui.maisTela ('' é o menu); a aba de Configurações, em S.ui.maisAba.
export const MORE_SCREENS = { bancos: 'Bancos', caixa: 'Fixos', financia: 'Financiamentos', reembolsos: 'Reembolsos', categorias: 'Categorias', invest: 'Índices e oportunidades', beneficios: 'Benefícios', graficos: 'Gráficos', relatorio: 'Relatório', config: 'Configurações', sobre: 'Sobre' };
// O nome na tela segue o que está ligado; o do MORE_SCREENS é o dos caminhos do manual, que valem nos dois casos
export const screenTitle = k => k === 'invest' && !oportOn() ? 'Índices' : MORE_SCREENS[k];
export const CONFIG_TABS = [
  ['integracoes', 'Integrações', 'blocks'], ['dados', 'Dados', 'archive'], ['aparencia', 'Aparência', 'palette'], ['opcoes', 'Opções', 'toggle-right'],
];
export const moreSection = () => S.ui.tab === 'mais' && Object.keys(MORE_SCREENS).includes(S.ui.maisTela) && (S.ui.maisTela !== 'financia' || finOn()) && (S.ui.maisTela !== 'reembolsos' || refundOn()) ? S.ui.maisTela : '';
export const moreTab = () => CONFIG_TABS.some(([k]) => k === S.ui.maisAba) ? S.ui.maisAba : 'integracoes';
export const iaOn = () => S.d.ajustes.ia !== false;
// cabeçalho de seção: o ícone num quadradinho no tom da cor do app e o título grande
// the header of a card: an icon tile (like the CronologIA and the ResolvIA), the title and, on the right, a number
export const labelIc = (iconName, hue = '') => html`<span class="rot-ic ${hue}" aria-hidden="true">${ic(iconName)}</span>`;
export const moreHeader = (iconName, title, aside = '', extra = '') => html`<div class="more-head"><span class="more-ic" aria-hidden="true">${ic(iconName)}</span>${aside ? html`<div class="more-t"><h2>${title}</h2><b class="more-aside">${aside}</b></div>` : html`<h2>${title}</h2>`}${extra}</div>`;
// O Abrir tudo do que está dentro de um cartão vai no título dele, à direita, antes da seta
export const foldLabel = (heads, scope) => html`<button type="button" class="fold-all-button dt-rot" data-cabecas="${heads}" data-escopo="${scope}" data-min="1" hidden></button>`;
export const moreLead = t => html`<p class="panel-intro">${t}</p>`;
export const key = (k, on, label, action = 'ajuste', outside = false) => html`<button class="sw${on ? ' on' : ''}" data-a="${action}" data-k="${k}" role="switch" aria-checked="${on}" aria-label="${label}" ?disabled=${outside}></button>`;
export const DEFAULT_DISABLED = new Set(['dividir', 'reembolsos', 'financia', 'dicas_aviso', 'email', 'compras', 'openfinance', 'email_aviso', 'correria', 'op_aviso', 'hora_on', 'en_aviso', 'ben_auto', 'hora_aviso', 'conta_aviso', 'inv_aviso']);
// toda linha com título tem um ícone pequeno antes dele
const ROW_ICON = { 'ias-guardar': 'lock', 'iac-futuras': 'card', ia: 'ia', email: 'mail', compras: 'card', openfinance: 'bank', 'lf-ir': 'receipt', op_aviso: 'bell', en_aviso: 'bell', sensores: 'activity', fundos: 'layers', cor_dia: 'calendar', dicas: 'percent',
  prever_dia: 'fluxo', dividir: 'users', financia: 'hand-coins', reembolsos: 'banknote-down', 'lf-racha': 'users', 'lf-reemb': 'banknote-down', 'lf-gratis': 'hourglass', corrigir: 'refresh', dicas_auto: 'clock', dicas_aviso: 'bell', email_aviso: 'bell', conta_aviso: 'bell', inv_aviso: 'bell', oportunidades: 'target', bens: 'car', correria: 'zap', integracao: 'calendar-days', hora_on: 'clock', ben_auto: 'ia', hora_aviso: 'bell', backup_auto: 'calendar-clock' };
export const rowTitle = (iconName, title) => html`<b>${ic(iconName, 'ic-s')}${title}</b>`;
// O título de um campo é um só em toda tela; o rowTitle, claro e forte, é o nome de uma linha com a chave. Com o id, é o <label> do campo
export const fieldLabel = (iconName, title, id) => id ? html`<label for="${id}">${ic(iconName, 'ic-s')}${title}</label>` : html`<div class="lbl">${ic(iconName, 'ic-s')}${title}</div>`;
export const keyRow = (k, on, title, text, action, outside) => html`<div class="line-sw"><div>${rowTitle(ROW_ICON[k] || 'toggle-right', title)}<span>${text}</span></div>${key(k, on, title, action, outside)}</div>`;
const TAG_SW = 'M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z', SW_HOLE = 'M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z';
// A escolha de uma cor é uma só (a do app, na Aparência, a da categoria e a do banco): as 12 etiquetas com o nome embaixo, a escolhida com
// o contorno e o ✓
export const tagColors = (current, action, label) => html`<div class="tag-colors" role="radiogroup" aria-label="${label}">${PALETTE.map(({ nome: n, fill: hex }) =>
  html`<button type="button" class="tsw${current === hex ? ' on' : ''}" role="radio" aria-checked="${current === hex}" style="--a:${hex}" data-a="${action}" data-v="${hex}">
    <svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${TAG_SW}"/><path class="sw-gap" d="${TAG_SW}"/><path class="sw-fill" d="${TAG_SW}${SW_HOLE}"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg>
    <span>${n}</span></button>`)}</div>`;
// a etiqueta marcada: a da cor que vale agora (com a Cor do dia, a do dia)
export function currentAppColor() {
  const [r, g, b] = rgbHex(appColor().toUpperCase());
  let best = null, dist = 1e9;
  for (const { fill: hex } of PALETTE) { const [r2, g2, b2] = rgbHex(hex); const dd = Math.abs(r - r2) + Math.abs(g - g2) + Math.abs(b - b2); if (dd < dist) { dist = dd; best = hex; } }
  return dist <= 24 ? best : null;
}

/* O campo fica sempre no alto e filtra enquanto se escreve, sem acento nem maiúscula; o X limpa. Nas Configurações, com algo escrito, os cartões de
   todas as abas. BUSCA: o que está escrito em cada busca (config, mem). */
export const SEARCHES = {};
export const foldTxt = t => String(t == null ? '' : t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já sem acento nem maiúscula
export const hasAll = (txt, q) => q.split(' ').every(p => txt.includes(p));
export const hasSearch = k => !!foldTxt(SEARCHES[k]);
// Lado, o que vai na mesma linha, à direita do campo. Dentro, só «Procurar»; o ph é o nome para o leitor de tela («Procurar na memória»)
export const searchField = (k, ph, side = '') => {
  const field = html`<div class="search search-quick">${ic('search', 'ic-s')}<input type="search" data-ui="busca-${k}" data-busca="${k}" .value=${valorVivo(SEARCHES[k] || '')} placeholder="Procurar" autocomplete="off" enterkeyhint="search" aria-label="${ph}"><kbd aria-hidden="true">/</kbd>
    <button class="icbtn mini" data-a="busca-x" data-v="${k}" aria-label="Limpar a busca" ?hidden=${live(!SEARCHES[k])}>${ic('x', 'ic-s')}</button></div>`;
  return html`${side ? html`<div class="search-line">${field}${side}</div>` : field}
  <div class="empty-text search-nothing" data-busca-nada="${k}" hidden>${nothingFound({ 'data-a': 'busca-x', 'data-v': k })}</div>`;
};
// esconde o que não casa sem desenhar de novo (o teclado não fecha)
export function applySearches() {
  for (const inp of document.querySelectorAll('#app input[data-busca]')) {
    const k = inp.dataset.busca, q = foldTxt(SEARCHES[k]);
    const x = inp.parentNode.querySelector('[data-a="busca-x"]');
    if (x) x.hidden = !SEARCHES[k];
    if (k.startsWith('mais-')) {
      const someOne = searchRows(q);
      const nothingVal = document.querySelector(`#app [data-busca-nada="${k}"]`);
      if (nothingVal) nothingVal.hidden = !q || someOne;
      continue;
    }
    const targets = k === 'config' ? [...document.querySelectorAll('#app .more-panel.tab-row > section.card, #app .more-panel.config-everything > section.card')]
      : k === 'mem' ? [...document.querySelectorAll('#memoria-ia .mem-list > .password-l')] : [];
    let someOne = false;
    for (const a of targets) { const ok = !q || hasAll(foldTxt(a.textContent), q); a.hidden = !ok; if (ok) someOne = true; }
    const nothingVal = document.querySelector(`#app [data-busca-nada="${k}"]`);
    if (nothingVal) nothingVal.hidden = !q || someOne;
  }
  if (moreSection() === 'config') mosaicG();  // o cartão que a busca deixou sozinho, na largura toda
}
document.addEventListener('input', ev => {
  const inp = ev.target.closest && ev.target.closest('#app input[data-busca]');
  if (!inp) return;
  const k = inp.dataset.busca, before = hasSearch(k);
  SEARCHES[k] = inp.value;
  // nas Configurações, o primeiro caractere (e o campo vazio de novo) troca a aba pelos cartões de todas
  if (k === 'config' && before !== hasSearch(k)) render(); else applySearches();
});
