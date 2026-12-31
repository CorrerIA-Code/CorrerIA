/* O Relatório. */
import { failureHtml, offline, jsonOk, askFor, whenToReturn } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { moreSection, rowTitle } from "../components/search.js";
import { $, DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cardsChart } from "../shared/card-order.js";
import { draw, asText, html, nothing, chunks, isReady } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { filtersHtml } from "./cash.js";
import { REL_IDS, orderButton, groupFil, secWho } from "./charts.js";
import { didNotOpen } from "./home.js";
import { assetsOn } from "./house-goods.js";
import { oportOn } from "./promotions.js";
import { hoursCfg } from "./salary-hours.js";

// o relatório (uma página do servidor) abre no mesmo tema que o app está usando agora
/* Mais › Relatório de patrimônio é uma tela do app (S.ui.maisTela 'relatorio'), com a barra lateral e o ‹ Mais: em cima, o Detalhar e o Baixar PDF
   (o PDF continua o do servidor); embaixo, a parte que o servidor faz (relatorio?parte=1) num Shadow DOM só dela (#report-body): o visual do relatório
   não mexe no do app. REL: a escolha, a parte que chegou e as escolhas dela (data-escolhas). */
export const REL = { detalhar: false, chave: null, html: '', escolhas: null };
const relQuery = (part) => {
  const q = new URLSearchParams();
  if (REL.detalhar) q.set('detalhar', '1');
  if (part) { q.set('parte', '1'); q.set('tema', document.documentElement.dataset.theme === 'light' ? 'claro' : 'escuro'); }
  return q.toString();
};
const REL_NOTICE = t => html`<p class="report-notice">${t}</p>`;
function partData(t) {
  const m = /<(?:main|div)\b[^>]*\sdata-escolhas="([^"]*)"/.exec(String(t || ''));
  if (!m) return null;
  try { return JSON.parse(m[1].replace(/&quot;/g, '"').replace(/&#x27;|&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')); } catch { return null; }
}
// O Relatório é da casa toda, na tela e no PDF; o De quem fica nos Gráficos e nas listas. Sem nenhum bem, não sobra o que escolher: só o
// Baixar PDF. Com os dados que não abriram, o PDF sairia da casa vazia: desligado, com o porquê no lugar do relatório. E com todos os
// cartões da aba escondidos (R: a escolha e a parte da aba), como no ResolvIA
const relAllHidden = R => relCards(R).length > 0 && relCards(R).every(id => cardsChart(S.d.ajustes.relatorio_ocultos, REL_IDS).includes(id));
const pdfButton = (href, name, R) => S.d.dados.nao_abriu || relAllHidden(R) ? html`<button class="btn pri" disabled>${ic('download', 'ic-s')}Baixar PDF</button>`
  : html`<a class="btn pri" data-a="rel-pdf" href="${href}" download="${name}">${ic('download', 'ic-s')}Baixar PDF</a>`;
const hasAssetsRel = () => assetsOn() || S.d.investimentos.some(i => i.tipo === 'bens' && i.titular !== 'terceiros');
/* Embaixo de cada aba do Relatório, o botão Ordem dos cartões (o dos Gráficos), quando há cartões (escolhas.cartoes: os que têm o que mostrar) */
const reportBody = R => html`<div id="report-body" class="report-body"></div>${relCards(R).length ? orderButton('rel-ordem') : ''}`;
export const relCards = R => (R.escolhas && R.escolhas.cartoes) || [];
export function reportScreen() {
  const e = REL.escolhas || { tem_bens: hasAssetsRel(), rotulo_det: 'Detalhar bens', pdf: 'patrimonio.pdf' }, q = relQuery(false);
  const pdf = pdfButton(`relatorio.pdf${q ? `?${asText(q)}` : ''}`, e.pdf, REL);
  if (!e.tem_bens) return html`<div class="report-tools report-only-pdf">${pdf}</div>${reportBody(REL)}`;
  // O Detalhar no Filtros, num cartão (o alto das listas), e o Baixar PDF ao lado, com 280 px no computador
  const body = html`<div class="line-sw report-detail"><div>${rowTitle('car', e.rotulo_det)}<span>Um bem por linha, no relatório e no PDF.</span></div><button class="sw${REL.detalhar ? ' on' : ''}" data-a="rel-det" role="switch" aria-checked="${REL.detalhar}" aria-label="${e.rotulo_det}"></button></div>`;
  return html`<div class="report-tools">
    <div class="card upper-list">${filtersHtml('relatorio', REL.detalhar ? 'Bens detalhados' : 'Bens resumidos', body)}</div>
    ${pdf}
  </div>${reportBody(REL)}`;
}
/* Mais › Relatório de oportunidades e benefícios, a mesma tela (S.ui.maisTela 'relob'): em cima, o Mostrar (Tudo, Benefícios, Oportunidades) no
   Filtros e o Baixar PDF; embaixo, a parte do servidor (relatorio-oportunidades?parte=1). Sem as Oportunidades, a aba é a Benefícios, sem o Mostrar */
export const REL_OB = { mostrar: 'tudo', chave: null, html: '', escolhas: null };
const SHOW_OB = [['tudo', 'Tudo', 'layers'], ['beneficios', 'Benefícios', 'gift'], ['oportunidades', 'Oportunidades', 'target']];
const relObQuery = (part) => {
  const q = new URLSearchParams({ mostrar: oportOn() ? REL_OB.mostrar : 'tudo' });
  if (part) q.set('tema', document.documentElement.dataset.theme === 'light' ? 'claro' : 'escuro'), q.set('parte', '1');
  return q.toString();
};
export function reportScreenOB() {
  const e = REL_OB.escolhas || { pdf: 'relatorio.pdf' }, pdf = pdfButton(`relatorio-oportunidades.pdf?${asText(relObQuery(false))}`, e.pdf, REL_OB);
  if (!oportOn()) return html`<div class="report-tools report-only-pdf">${pdf}</div>${reportBody(REL_OB)}`;
  const body = groupFil('eye', 'Mostrar', secWho(REL_OB.mostrar, 'relob-mostrar', null, SHOW_OB));
  const val = (SHOW_OB.find(([k]) => k === REL_OB.mostrar) || SHOW_OB[0])[1];
  return html`<div class="report-tools">
    <div class="card upper-list">${filtersHtml('relob', val, body)}</div>
    ${pdf}
  </div>${reportBody(REL_OB)}`;
}
// Mais › Relatório › Gráficos, os mesmos dos Gráficos (o servidor desenha pelo graficos.py): o Baixar PDF e a parte
export const REL_GR = { chave: null, html: '', escolhas: null, horas: false, larg: 0, ano: null };
// O servidor desenha na largura do cartão do gráfico (sem o respiro; em duas colunas a partir de 900 px, o @container do CSS_REPORT), para a
// letra sair com 12 px; a barra de rolagem que aparece não pede tudo de novo
function reportChartWidth() {
  const w = ($('#report-body') || {}).clientWidth, l = w ? Math.round((w >= 900 ? (w - 18) / 2 : w) - 34) : 0;
  if (l && Math.abs(l - REL_GR.larg) > 9) REL_GR.larg = l;
  return REL_GR.larg;
}
const relGrQuery = part => {
  const q = new URLSearchParams();
  if (REL_GR.horas && hoursCfg().ligado) q.set('horas', '1');
  if (REL_GR.ano) q.set('ano', REL_GR.ano);  // O do Imposto de renda
  if (part) q.set('tema', document.documentElement.dataset.theme === 'light' ? 'claro' : 'escuro'), q.set('parte', '1'), q.set('larg', reportChartWidth());
  return q.toString();
};
/* Com o Salário por hora ligado, o Filtros com a chave Apontamento de horas (desligada de início): as horas do mês passado e do mês de hoje, dia a
   dia, no fim da parte e do PDF */
export function reportChartScreen() {
  const e = REL_GR.escolhas || { pdf: 'graficos.pdf' }, h = hoursCfg().ligado, q = relGrQuery(false);
  const pdf = pdfButton(`relatorio-graficos.pdf${q ? `?${asText(q)}` : ''}`, e.pdf, REL_GR);
  // O Imposto de renda com gastos de mais de um ano: qual deles aparece
  const years = (e.anos_ir || []).length > 1 ? groupFil('receipt', 'Ano do Imposto de renda', secWho(String(e.ano_ir), 'relgr-ano', null, e.anos_ir.map(a => [String(a), `Gastos de ${a}`, 'calendar']))) : '';
  if (!h && !years) return html`<div class="report-tools report-only-pdf">${pdf}</div>${reportBody(REL_GR)}`;
  const body = chunks([years, h ? html`<div class="line-sw report-detail report-hours"><div>${rowTitle('clock', 'Apontamento de horas')}<span>As horas lançadas, dia a dia, no relatório e no PDF.</span></div><button class="sw${REL_GR.horas ? ' on' : ''}" data-a="relgr-horas" role="switch" aria-checked="${REL_GR.horas}" aria-label="Apontamento de horas"></button></div>` : '']);
  return html`<div class="report-tools">
    <div class="card upper-list">${filtersHtml('relgr', [years && `Gastos de ${e.ano_ir}`, h && (REL_GR.horas ? 'Com as horas' : 'Sem as horas')].filter(Boolean).join(' · '), body)}</div>
    ${pdf}
  </div>${reportBody(REL_GR)}`;
}
// depois de cada render: numa aba que acabou de abrir o #report-body é novo, e a parte vai para ele; pede ao servidor quando a escolha muda
export function drawReport() {
  // a tela de novo quando muda o que ela mostra (o Detalhar, o nome do PDF que o Baixar PDF dá, a Ordem dos cartões)
  const changed = (a, b) => !a || a.pdf !== b.pdf || !!a.tem_bens !== !!b.tem_bens || (a.cartoes || []).join() !== (b.cartoes || []).join()
    || a.ano_ir !== b.ano_ir || (a.anos_ir || []).join() !== (b.anos_ir || []).join();
  renderReportPart(REL, 'patrimonio', 'relatorio', relQuery, changed);
  renderReportPart(REL_OB, 'ob', 'relatorio-oportunidades', relObQuery, changed);
  renderReportPart(REL_GR, 'graficos', 'relatorio-graficos', relGrQuery, changed);
}
// As abas do Relatório (o padrão das abas da família, as mesmas das Configurações): a aba dos gráficos se chama Financeiro (o id continua graficos)
export const REL_TABS = [['patrimonio', 'Patrimônio', 'wallet'], ['graficos', 'Financeiro', 'chart-column'], ['ob', 'Benefícios e oportunidades', 'target']];
const tabsShown = () => REL_TABS.map(([k, n, i]) => [k, k === 'ob' && !oportOn() ? 'Benefícios' : n, i]);
export const relTab = () => ['ob', 'graficos'].includes(S.ui.relAba) ? S.ui.relAba : 'patrimonio';
// As abas da família num lugar só (as Configurações, o Relatório e o Caixa)
export const tabsHtml = (items, current, action, label, cls = '') => html`<div class="tab-row-wrap${cls ? ' ' + cls : ''}"><div class="more-tab-row" role="tablist" aria-label="${label}">${items.map(([k, n, i]) =>
  html`<button role="tab" class="${current === k ? 'on' : ''}" aria-selected="${current === k}" data-a="${action}" data-v="${k}">${ic(i, 'ic-s')}<span>${n}</span></button>`)}</div>
  <span class="tab-row-end at-left" aria-hidden="true">${ic('back', 'ic-s')}</span><span class="tab-row-end at-right" aria-hidden="true">${ic('chev', 'ic-s')}</span></div>`;
export const reportTabs = () => tabsHtml(tabsShown(), relTab(), 'rel-aba', 'Relatórios', 'rel-abas');
// R: a escolha e a parte de um relatório; aba: a do Relatório; url: a página do servidor; mudou: as escolhas novas pedem a tela de novo
function renderReportPart(R, tab, url, query, changed) {
  const el = document.getElementById('report-body'), here = moreSection() === 'relatorio' && relTab() === tab;
  if (!here || !el) { if (!here) { R.chave = null; R.falhou = ''; } return; }
  const root = el.shadowRoot || el.attachShadow({ mode: 'open' });
  if (DEMO) { draw(REL_NOTICE('Na prévia, o relatório não abre.'), root); return; }
  const q = query(true), aj = S.d.ajustes, key = [q, aj.relatorio_ordem, aj.relatorio_ocultos, S.d.rev].join('|');  // A ordem da casa e a revisão: o que se lança com ele aberto entra nele
  if (R.chave !== key) {
    R.chave = key; R.falhou = '';
    if (!R.html) R.html = REL_NOTICE('Abrindo o relatório…');
    askFor(url + '?' + q).then(r => (r.ok ? r.text() : jsonOk(r))).then(t => {
      if (R.chave !== key) return;
      const before = R.escolhas, choices = partData(t);
      if (!choices) throw offline('app');  // Outra página no lugar dele (a de entrar, a de um endereço que mudou)
      R.html = t;
      R.escolhas = choices;
      if (changed(before, choices)) render(); else renderReportPart(R, tab, url, query, changed);
    }).catch(e => {
      if (R.chave !== key) return;
      R.html = ''; R.falhou = e.semRede ? e.curto : e.codigo === 'nao_abriu' ? didNotOpen() : 'Não consegui abrir o relatório.';
      if (e.semRede) whenToReturn('relatorio', relAgain);
      renderReportPart(R, tab, url, query, changed);
    });
  }
  // O que não abriu tem onde tocar; fora do shadow, na página, para o botão ser o de sempre
  if (R.falhou) { draw(html`<slot></slot>`, root); draw(failureHtml(R.falhou, { 'data-a': 'rel-de-novo' }), el); return; }
  draw(nothing, el);
  if (el.parte !== R.html) { el.parte = R.html; draw(typeof R.html === 'string' ? isReady(R.html) : R.html, root); }  // a parte vem pronta do nosso servidor
}
export function relAgain() {
  for (const R of [REL, REL_OB, REL_GR]) if (R.falhou) { R.chave = null; R.falhou = ''; }
  drawReport();
}
// o Baixar PDF pela página do Home Assistant (o app do Android só baixa o que ela pede); na prévia, o aviso
export function downloadReportPdf(ev, a) {
  if (DEMO) { ev.preventDefault(); toast('Na prévia o PDF não é baixado.'); return; }
  try {
    const d = window.top.document, l = d.createElement('a');
    l.href = a.href; l.download = a.getAttribute('download') || ''; l.target = '_blank'; l.style.display = 'none';
    d.body.appendChild(l); l.dispatchEvent(new MouseEvent('click')); d.body.removeChild(l);
    ev.preventDefault();
    toast('Baixando o PDF…');
  } catch { /* outra origem: o link baixa como sempre */ }
}
