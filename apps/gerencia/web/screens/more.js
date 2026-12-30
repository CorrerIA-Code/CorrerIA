/* O Mais: o menu e as telas dele. */
import { MISSING } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { header, syncInfo } from "../components/header.js";
import { CONFIG_TABS, MORE_SCREENS, searchField, foldTxt, iaOn, moreTab, screenTitle, moreSection, hasSearch, hasAll } from "../components/search.js";
import { DEMO, VERSION } from "../core/constants.js";
import { S } from "../core/state.js";
import { plural } from "../helpers/format.js";
import { html, nothing, chunks } from "../shared/lit.js";
import { moreAbout } from "./about.js";
import { moreBenefits } from "./benefits.js";
import { categoriesCard, activeRecurrings } from "./cash-categories.js";
import { chartsScreen } from "./charts.js";
import { moreBanks, moreCash, moreInvest } from "./more-sections.js";
import { oportOn } from "./promotions.js";
import { finCard, finOn } from "./purchase-simulator.js";
import { refundsCard, openRefunds, refundOn } from "./refunds.js";
import { tabsHtml, reportTabs, relTab, reportScreen, reportChartScreen, reportScreenOB } from "./report.js";
import { joinAnd, yearlyTipsOn } from "./saving-tips.js";
import { moreData } from "./settings-data.js";
import { moreAppearance, moreIntegrations, moreOptions } from "./settings.js";

// O nome, a versão e o que o app é (a linha do Sobre), só embaixo do menu Mais
const moreFooter = () => html`<p class="foot"><b>Gerenc<span class="ai-mark">IA</span></b><br>${DEMO ? 'Prévia' : `v${VERSION}`} · Caixa, contas, cartões, investimentos, metas e benefícios.</p>`;
export function moreScreen() {
  const screen = moreSection();
  if (!screen) return moreMenu();
  const d = S.d;
  let status = ['', `GerencIA ${VERSION}`], body;
  if (screen === 'bancos') {
    const cs = d.bancos.flatMap(b => b.contas || []);
    status = ['', d.bancos.length ? `${plural(d.bancos.length, 'banco', 'bancos')} · ${plural(cs.length, 'conta', 'contas')} · ${plural(cs.filter(c => c.cartao).length, 'cartão', 'cartões')}` : 'Nenhum banco'];
    // O .g-two do CSS, também nos Fixos e nos Benefícios
    body = html`<div class="more-panel g-two">${moreBanks()}</div>`;
  } else if (screen === 'caixa') {
    const n = activeRecurrings().length;
    status = ['', n ? plural(n, 'fixo', 'fixos') : 'Nenhum fixo'];
    body = html`<div class="more-panel g-two g-lines">${moreCash()}</div>`;  // Cada cartão na sua linha
  } else if (screen === 'financia') {
    const n = d.financiamentos.length;
    status = ['', n ? plural(n, 'financiamento', 'financiamentos') : 'Nenhum financiamento'];
    body = html`<div class="more-panel">${finCard()}</div>`;
  } else if (screen === 'reembolsos') {
    const n = openRefunds().length;
    status = ['', n ? plural(n, 'reembolso', 'reembolsos') : 'Nenhum reembolso'];
    body = html`<div class="more-panel">${refundsCard()}</div>`;
  } else if (screen === 'categorias') {
    status = ['', plural(d.categorias.length, 'categoria', 'categorias')];
    body = html`<div class="more-panel">${categoriesCard()}</div>`;
  } else if (screen === 'invest') {
    status = syncInfo();
    body = html`<div class="more-panel">${moreInvest()}</div>`;
  } else if (screen === 'beneficios') {
    const n = d.beneficios.length;
    status = ['', n ? plural(n, 'benefício', 'benefícios') : 'Nenhum benefício'];
    // Os Benefícios Gerais e os de Cartões cada um na sua linha, os grupos de dentro em duas colunas
    body = html`<div class="more-panel g-two g-lines">${moreBenefits()}</div>`;
  } else if (screen === 'graficos') {
    return chartsScreen();
  } else if (screen === 'relatorio') { // O relatório é uma tela do app; Com o título, como as outras, e o
    // ‹ Mais só no celular (no computador ele vem da barra lateral, não do Mais): o de patrimônio e o de benefícios e oportunidades são as duas abas
    // da mesma tela
    return chunks([header(MORE_SCREENS.relatorio, '', false, 'lateral'), reportTabs(), relTab() === 'ob' ? reportScreenOB() : relTab() === 'graficos' ? reportChartScreen() : reportScreen()]);
  } else if (screen === 'sobre') { // a versão já está em "Este app": sem a linha embaixo do título nem o rodapé
    return html`${header('Sobre', '', false, true)}<div class="more-panel sb-page">${moreAbout()}</div>`;
  } else {
    const tab = moreTab();
    if (tab === 'integracoes') status = !iaOn() ? ['manual', 'IA desligada'] : DEMO ? ['', 'IA simulada na prévia'] : !S.ia ? (MISSING.has('ia') ? ['error', MISSING.get('ia').texto] : ['manual', 'Verificando a IA…']) : S.ia.pronta ? ['', 'IA pronta'] : ['error', S.ia.motivo || 'IA não está pronta'];
    const fns = { integracoes: moreIntegrations, dados: moreData, aparencia: moreAppearance, opcoes: moreOptions };
    // O botão do fold-all.js (o mesmo em todos os apps), à direita, na linha da busca
    const search = searchField('config', 'Procurar',
      html`<button type="button" class="fold-all-button" data-cabecas=".card > .more-head, .card > .rot" data-escopo=".more-panel" data-todas hidden></button>`);
    // a busca no mesmo lugar nas duas: o campo é o mesmo ao escrever
    if (hasSearch('config') || S.cfgTodas) body = chunks([search, html`<div class="more-panel config-everything g-pairs">${CONFIG_TABS.map(([k]) => fns[k]())}</div>`]);
    else body = chunks([search, html`${tabsHtml(CONFIG_TABS, tab, 'mais-aba', 'Seções de Configurações', 'cfg')}
      <div class="more-panel tab-row g-pairs" role="tabpanel" aria-label="${CONFIG_TABS.find(([k]) => k === tab)[1]}">${fns[tab]()}</div>`]);
  }
  // O campo no alto, com o Abrir tudo à direita; procura nas linhas dos cartões
  if (SEARCH_MORE[screen]) body = chunks([searchField('mais-' + screen, screen === 'invest' ? investSearch() : SEARCH_MORE[screen],
    html`<button type="button" class="fold-all-button" data-cabecas=".card > .more-head" data-escopo=".more-panel" hidden></button>`), body]);
  return chunks([header(screenTitle(screen), '', status, true), body]);
}
const SEARCH_MORE = { bancos: 'Procurar nos bancos', caixa: 'Procurar nos fixos', financia: 'Procurar nos financiamentos', reembolsos: 'Procurar nos reembolsos', categorias: 'Procurar nas categorias', invest: 'Procurar nos índices', beneficios: 'Procurar nos benefícios' };
const investSearch = () => `${SEARCH_MORE.invest}${oportOn() && yearlyTipsOn() ? ', oportunidades e dicas' : oportOn() ? ' e oportunidades' : yearlyTipsOn() ? ' e dicas' : ''}`;
// o que a busca de uma tela do Mais esconde: a linha que não casa; o grupo e o cartão sem nenhuma (o título do cartão casando,
// o cartão fica inteiro)
const RESULTS = '.bank-row, .benefit-row, .idx-row, .subscription-row, .op, .chip[data-a="categoria"], .chip[data-a="banco-sug"]';  // A seta para baixo do Procurar anda por elas
const SEARCH_ROWS = '.bank-row, .benefit-row, .idx-row, .subscription-row, .op, .assets-tx, .chip[data-a="categoria"], .chip[data-a="banco-sug"], .line-sw';
export function searchRows(q) {
  let someOne = false;
  for (const l of document.querySelectorAll('#app .more-panel')) { l.setAttribute('data-results', ''); for (const x of l.querySelectorAll(RESULTS)) x.setAttribute('data-resultado', ''); }
  for (const card of document.querySelectorAll('#app .more-panel > section.card')) {
    const hdr = card.querySelector(':scope > .more-head');
    const integer = !q || (hdr && hasAll(foldTxt(hdr.textContent), q));
    let has = integer;
    for (const l of card.querySelectorAll(SEARCH_ROWS)) { const ok = integer || hasAll(foldTxt(l.textContent), q); l.hidden = !ok; if (ok) has = true; }
    for (const gr of card.querySelectorAll('.benefit-group, .op-group, .chips, .collapsed')) gr.hidden = !integer && !gr.querySelector(`${SEARCH_ROWS.split(', ').map(x => x + ':not([hidden])').join(', ')}`);
    card.hidden = !has;
    if (has) someOne = true;
  }
  return someOne;
}

/* --------- o menu: uma linha por função (o ícone no quadradinho dos títulos das seções), Configurações e Sobre por último */
function moreMenu() {
  const rows = [
    ['bancos', 'bank', 'Bancos', 'Quem tem conta e os cartões.'],
    // Os ajustes do Caixa têm o nome deles
    ['caixa', 'repeat', 'Fixos', 'Os gastos e recebimentos de todo mês.'],
    ...(finOn() ? [['financia', 'hand-coins', 'Financiamentos', 'Quanto falta pagar e se vale antecipar.']] : []),
    ...(refundOn() ? [['reembolsos', 'banknote-down', 'Reembolsos', 'O que pedir de volta e o que falta cair.']] : []),
    ['categorias', 'tag', 'Categorias', 'O nome e a cor de cada categoria.'],
    // O nome do que há na tela (Invest é a aba dos seus investimentos)
    ['invest', 'trend', screenTitle('invest'), oportOn() && yearlyTipsOn() ? 'O CDI e a Selic, onde investir e como economizar.'
      : `${joinAnd(['O CDI', 'a Selic', ...(oportOn() ? ['onde investir'] : yearlyTipsOn() ? ['como economizar'] : [])])}.`],
    ['beneficios', 'gift', 'Benefícios', 'Salas VIP, créditos e vantagens dos seus planos e cartões.'],
    ['graficos', 'chart-column', 'Gráficos', 'Fluxo de caixa, gastos e patrimônio.'],
    ['relatorio', 'clipboard-list', 'Relatório', oportOn() ? 'Patrimônio, benefícios e oportunidades, em PDF.' : 'Patrimônio e benefícios, em PDF.'],
    ['config', 'sliders', 'Configurações', 'Integrações, dados, aparência e opções.'],
    ['sobre', 'info', 'Sobre', 'CorrerIA Code, os módulos e o GitHub.'],
  ];
  return html`${header('Mais', '', false)}
    <nav aria-label="Mais"><ul class="menu-list">${rows.map(([k, i, t, s]) => html`<li class=${k === 'relatorio' || k === 'graficos' ? 'in-side' : nothing}><button class="menu-row" data-a="mais-tela" data-v="${k}">
      <span class="more-ic" aria-hidden="true">${ic(i)}</span><span class="mb"><b>${t}</b><span>${s}</span></span>${ic('chev', 'chev')}</button></li>`)}</ul></nav>
    ${moreFooter()}`;
}
