/* O Relatório. */
import { api } from "../api/server.js";
import { stored, stash, ic } from "../components/icons.js";
import { WAS_MISSING, cardAgain, toSee, came } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { hdr, setNoFold, rowTitle } from "../core/theme.js";
import { asText, html, doMerge, nothing, chunks } from "../shared/lit.js";
import { HOME_IC, NO_CARDS, orderButton, homeCardG, loadHome, homeError, sortCards } from "./charts.js";
import { APP_ICON, REL_DATE_RANGES, brDay, isoDay, screenTop, whatItIs } from "./more.js";
import { ring } from "./rounds-ask.js";

/* O mês no desenho da família, nunca a janela de data do navegador: as setas trocam o mês, e o nome dele mostra os meses do ano, para
   uma data longe. c: o S.rel.cal; valor: o dia escolhido; ate: o último dia que dá para escolher */
function calendarCal(c, value, until) {
  const [y, m] = c.mes.split('-').map(Number), today = isoDay(new Date()), two = n => String(n).padStart(2, '0');
  const arrow = (n, name, can) => html`<button type="button" class="bt-icon small" data-a="cal-mes" data-v="${n}" aria-label="${name}" ?disabled=${!can}>${ic(n < 0 ? 'back' : 'chev', 'ic-s')}</button>`;
  const topEdge = (n, title, says, back, goes, can) => html`<div class="tcal-h">${arrow(-n, back, true)}<button type="button" class="tcal-t" data-a="cal-meses" aria-live="polite" aria-label="${title}: ${says}">${title}</button>${arrow(n, goes, can)}</div>`;
  const className = (k, on, hj) => `${k}${on ? ' on' : ''}${hj ? ' hoje' : ''}`;
  if (c.meses) {
    return html`<div class="tcal ${c.lado}" role="group" aria-label="Escolher o mês">${topEdge(12, String(y), 'voltar aos dias', 'Ano anterior', 'Próximo ano', y < Number(until.slice(0, 4)))}
        <div class="tcal-m">${['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'].map((name, k) => { const x = `${y}-${two(k + 1)}`; return html`<button type="button" class="${className('tcal-month', x === value.slice(0, 7), x === today.slice(0, 7))}" data-a="cal-ir" data-v="${x}" ?disabled=${x > until.slice(0, 7)}>${name}</button>`; })}</div></div>`;
  }
  const name = new Date(y, m - 1, 1).toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' }), title = name[0].toUpperCase() + name.slice(1);
  const days = Array.from({ length: new Date(y, m, 0).getDate() }, (_, k) => `${c.mes}-${two(k + 1)}`);
  return html`<div class="tcal ${c.lado}" role="group" aria-label="Escolher a data">${topEdge(1, title, 'escolher o mês e o ano', 'Mês anterior', 'Próximo mês', c.mes < until.slice(0, 7))}
      <div class="tcal-g">${['D', 'S', 'T', 'Q', 'Q', 'S', 'S'].map(d => html`<span class="tcal-w" aria-hidden="true">${d}</span>`)}${Array.from({ length: new Date(y, m - 1, 1).getDay() }, () => html`<span></span>`)}${days.map((x, k) => html`<button type="button" class="${className('tcal-d', x === value, x === today)}" data-a="cal-dia" data-v="${x}" aria-pressed="${x === value}" aria-label="${brDay(x)}" ?disabled=${x > until}>${k + 1}</button>`)}</div></div>`;
}
function periodField() {
  const R = S.rel;
  const chip = (v, txt, iconName) => html`<button role="radio" aria-checked="${R.periodo === v}" class="chip${R.periodo === v ? ' on' : ''}" data-a="rel-periodo" data-v="${v}">${ic(iconName, 'ic-s')}${txt}</button>`;
  const side = (v, txt) => html`<button type="button" class="chip" id="rel-${v}" data-a="rel-dia" data-v="${v}" aria-expanded="${!!R.cal && R.cal.lado === v}">${ic('calendar', 'ic-s')}${txt} ${brDay(R[v])}</button>`;
  return html`<div class="form-field">${rowTitle('calendar', 'Período')}
        <div class="chips-time report-per" id="rel-periodo" role="radiogroup" aria-label="Período">${REL_DATE_RANGES.map(([v, txt]) => chip(v, txt, 'calendar'))}${chip('outro', 'Outro', 'pencil')}</div>
        ${R.periodo !== 'outro' ? '' : html`<div class="sub-box report-dates"><div class="chips-time" role="group" aria-label="As datas do período">${side('de', 'De')}${side('ate', 'Até')}${R.cal ? calendarCal(R.cal, R[R.cal.lado], isoDay(new Date())) : ''}</div></div>`}</div>`;
}
/* A Ronda em botões, todas à vista, com Todas na frente; com uma só, não há o que escolher */
function roundField(options) {
  if (options.length < 2 && !S.rel.ronda) return '';
  const chip = (v, name, iconName) => html`<button role="radio" aria-checked="${S.rel.ronda === v}" class="chip${S.rel.ronda === v ? ' on' : ''}" data-a="rel-ronda" data-v="${v}">${ic(iconName, 'ic-s')}<span>${name}</span></button>`;
  return html`<div class="form-field">${rowTitle('ronda', 'Ronda')}
        <div class="chips-time report-which" id="rel-ronda" role="radiogroup" aria-label="Ronda">${chip('', 'Todas', 'layers')}${options.map(o => chip(o.id, o.nome, 'ronda'))}</div></div>`;
}
/* A chave Mostrar histórico (o Mostrar itens dos outros apps), guardada no aparelho; desligada, a tela e o PDF sem o Histórico */
const REL_HIST = 'correria.relHistorico';
export const relHist = () => stored(REL_HIST) === '1';
export const REL_CLOSED = 'correria.relFiltrosFechado', relClosed = () => { const v = stored(REL_CLOSED); return v === null ? !lateral() : v === '1'; };
function reportQuery() {
  const q = new URLSearchParams();
  q.set('periodo', S.rel.periodo || '30d');
  if (S.rel.periodo === 'outro') { q.set('de', S.rel.de); q.set('ate', S.rel.ate); }
  if (S.rel.ronda) q.set('ronda', S.rel.ronda);
  q.set('historico', relHist() ? '1' : '0');
  if (relHist() && S.rel.quantas) q.set('quantas', S.rel.quantas);  // o Ver mais do Histórico, também no PDF
  const hex = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
  if (/^#[0-9a-f]{6}$/i.test(hex)) q.set('cor', hex);
  return q.toString();
}
export function replaceHist() {
  stash(REL_HIST, relHist() ? '0' : '1');
  loadReport(true);
  render();
}
export function loadReport(force) {
  const qs = reportQuery();
  if (!force && S.rel.qs === qs && (S.rel.dados || S.rel.lendo)) return;
  S.rel.qs = qs; S.rel.lendo = true; came('relatorio');
  if (S.tela === 'relatorio') render();
  api.relatorio(qs).then(r => { if (S.rel.qs === qs) { S.rel.dados = toSee(r); S.rel.lendo = false; if (S.tela === 'relatorio') render(); } })
    .catch(err => { if (S.rel.qs === qs) { WAS_MISSING.relatorio = err; S.rel.lendo = false; if (S.tela === 'relatorio') render(); } });
}
/* Os gráficos da casa também no Relatório (e no PDF), os mesmos dos Gráficos (a mesma leitura, api/casa/graficos, guardada 10 minutos), os cinco,
   depois do Por pessoa; são os números de agora, e o período e a ronda não mudam eles */
// Sem a nota «Gráficos da casa» em cima
/* Os cartões do Relatório, na ordem guardada (relatorio.ordem e relatorio.ocultos, para a casa toda); o PDF segue a mesma (o em_ordem do
   relatorio.py). O que não tem nada neste período fica na janela, para dar para pôr no lugar. A chave do Histórico é a do Mostrar
   histórico do Filtros, a mesma deste aparelho. */
export function cardsReport(e, d) {
  const G = e.relatorio || { ordem: [], ocultos: [] }, oc = new Set(G.ocultos), r = d.resumo;
  const card = (id, iconName, name, has, draws, more) => ({ id, ic: iconName, nome: name, off: oc.has(id), sub: has ? '' : 'Sem nada neste período', html: has ? draws : null, ...more });
  const bars = (id, iconName, title, itemList) => card(id, iconName, title, itemList.length, () => {
    const mx = Math.max(1, ...itemList.map(x => x.vezes));
    return html`<section class="card" id="rel-${id}">${hdr(iconName, title)}<div class="report-bars">${itemList.map(x => html`<div class="report-bar">
          <div class="report-bar-top"><b>${x.nome}</b><span>${x.vezes}x${x.ultima ? ` · ${asText(x.ultima.slice(0, 10))}` : ''}</span></div>
          <div class="report-track"><i class="report-fill" style="width:${Math.max(4, Math.round((x.vezes / mx) * 100))}%"></i></div></div>`)}</div></section>`;
  }, { grafico: true });
  return sortCards([
    card('resumo', 'gauge', 'Resumo', true, () => html`<section class="card" id="rel-resumo">${hdr('gauge', 'Resumo', '', 'Resumo do relatório')}<div class="report-kpis">
          <div class="report-kpi"><span class="report-kpi-ic">${ic('ronda', 'ic-s')}</span><span>Rondas feitas</span><b>${r.feitas}</b><small>${r.perguntas} ${r.perguntas === 1 ? 'etapa' : 'etapas'}</small></div>
          <div class="report-kpi${r.atrasadas ? ' risk' : ''}"><span class="report-kpi-ic">${ic('alert', 'ic-s')}</span><span>Atrasadas</span><b>${r.atrasadas}</b><small>${r.atrasadas === 1 ? 'precisa de atenção' : r.atrasadas ? 'precisam de atenção' : r.com_prazo ? 'tudo em dia' : 'nenhum prazo vencido'}</small></div>
          <div class="report-kpi${r.com_prazo ? ' with-ring' : ''}"><span class="report-kpi-ic">${ic('check', 'ic-s')}</span><span>Em dia</span><b>${r.em_dia}</b>${r.com_prazo ? ring(r.em_dia, r.com_prazo, r.atrasadas ? 'bad' : '') : ''}<small>${r.com_prazo ? `de ${r.com_prazo} com prazo` : 'nenhuma com prazo'}</small></div>
          <div class="report-kpi"><span class="report-kpi-ic">${ic('casa', 'ic-s')}</span><span>Cômodos</span><b>${r.comodos}</b><small>checados no período</small></div>
        </div></section>`),
    card('atrasadas', 'alert', 'Rondas atrasadas', d.atrasadas.length, () => html`<section class="card" id="rel-atras">${hdr('alert', 'Rondas atrasadas')}<ul class="report-list">${d.atrasadas.map(a => html`<li class="behind"><span class="report-m"><b>${a.nome}${a.onde ? ` — ${asText(a.onde)}` : ''}</b><small>Prazo: ${a.prazo} ${a.prazo === 1 ? 'dia' : 'dias'}</small></span><span class="report-r">${a.dias == null ? 'nunca feita' : `há ${a.dias} dias`}</span></li>`)}</ul></section>`),
    bars('rondas', 'ronda', 'Por ronda', d.por_ronda),
    bars('comodos', 'door-open', 'Por cômodo', d.por_comodo),
    bars('pessoas', 'users', 'Por pessoa', d.por_pessoa.length > 1 ? d.por_pessoa : []),
    ...(S.casaG || []).map(g => card('casa:' + g.id, HOME_IC[g.id] || 'chart', g.titulo, true, () => homeCardG(g), { grafico: true })),
    card('historico', 'history', 'Histórico', true, () => (d.historico.length ? html`<section class="card" id="rel-hist">${hdr('clock', `Histórico (${d.historico_total})`)}<ul class="report-list">${d.historico.map(h => html`<li><span class="report-m"><b>${h.nome}${h.onde ? ` · ${asText(h.onde)}` : ''}</b><small>${h.pessoa}${h.perguntas ? ` · ${h.perguntas} ${h.perguntas === 1 ? 'etapa' : 'etapas'}` : ''}</small></span><span class="report-r">${h.quando}</span></li>`)}</ul>${(n => n > 0 ? html`<div class="data-actions"><button class="btn out" data-a="rel-mais" tabindex="-1">${ic('chev', 'ic-s')}Ver mais (${n})</button></div>` : '')(d.historico_total - d.historico.length)}</section>` : html`<section class="card"><p class="empty-text">Nenhuma ronda concluída nesse período.</p></section>`), { off: !relHist(), nota: 'Só neste aparelho' }),
  ], G.ordem);
}
// Ao filtrar, cada bloco do relatório de antes (o cabeçalho, os cartões e a marca) fica apagado até o novo chegar; O ano da casa também
export function markReading() {
  if (S.tela !== 'relatorio' && S.tela !== 'ano') return;
  const R = S.tela === 'ano' ? S.ano : S.rel, reading = !!(R.lendo && R.dados && !WAS_MISSING[S.tela]);
  document.querySelectorAll('#app .report-header, #app section[class], #app .report-brand').forEach(x => {
    x.classList.toggle('reading', reading);
    if (reading) x.setAttribute('aria-busy', 'true'); else x.removeAttribute('aria-busy');
  });
}
// Os cartões do Relatório sem a seta, como na Prévia do quadro (o semDobra)
export function reportScreen() { setNoFold(true); try { return reportScreenBody(); } finally { setNoFold(false); } }
function reportScreenBody() {
  if (S.casaG === undefined && S.e && S.e.apps.length) { S.casaG = null; loadHome(); }
  const d = S.rel.dados, options = (d && d.opcoes) || [], qs = reportQuery();
  // O que se escolhe fica no Filtros, que fecha pelo título (o aparelho lembra; de início, fechado só no celular)
  const closed = relClosed(), per = REL_DATE_RANGES.find(([k]) => k === S.rel.periodo);
  const val = [per ? per[1] : `${brDay(S.rel.de)} a ${brDay(S.rel.ate)}`, (options.find(o => o.id === S.rel.ronda) || {}).nome, relHist() && 'com o histórico'].filter(Boolean).join(', ');
  // Com todos os cartões escondidos, o PDF sairia vazio: o Baixar PDF fica apagado
  const visible = d ? cardsReport(S.e, d).filter(x => x.html && !x.off) : [], pdf = html`${ic('baixar', 'ic-s')}Baixar PDF`;
  const filters = html`<div class="report-tools"><div class="upper-card"><div class="grouping${closed ? ' is-closed' : ''}"><button type="button" class="grouping-l" id="rel-filtros" tabindex="-1" data-a="rel-filtros" aria-expanded="${!closed}">${ic('sliders-horizontal', 'ic-s')}<span>Filtros</span>${closed ? html`<span class="grouping-val">· ${val}</span>` : ''}${ic('chev', 'ic-s arrow')}</button>
      ${closed ? '' : html`<div class="report-filter">${periodField()}
        ${roundField(options)}
        <button type="button" class="btn out report-sw" data-a="rel-hist" role="switch" aria-checked="${relHist()}"><span class="report-sw-l">${ic('clock', 'ic-s')}<span>Mostrar histórico</span></span><span class="sw${relHist() ? ' on' : ''}" aria-hidden="true"></span></button></div>`}</div></div>
      ${d && !visible.length ? html`<button type="button" class="btn pri" disabled>${pdf}</button>` : html`<a class="btn pri" href="api/relatorio.pdf?${qs}" download="correria-rondas.pdf">${pdf}</a>`}</div>`;
  let body = '';
  if (WAS_MISSING.relatorio) body = cardAgain('relatorio');
  // O esqueleto só na primeira vez; ao filtrar, o relatório de antes fica, apagado (.reading), até o novo chegar
  else if (!d) body = html`<section class="card"><p class="sr-only">Montando relatório das rondas…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:42%"></div><div class="skel-bar" style="width:92%"></div><div class="skel-bar" style="width:70%"></div></div></section>`;
  else {
    const r = d.resumo;
    /* O cabeçalho dos relatórios dos apps, como o do InventarIA: o cartão com a faixa na cor do app, o ícone, Correr**IA** · o que é o app, o
       título, a contagem e quando; os números; e, no fim, a marca CorrerIA Code como no Sobre */
    const now = new Date(), dd = n => String(n).padStart(2, '0');
    const when = `${dd(now.getDate())}/${dd(now.getMonth() + 1)}/${now.getFullYear()} às ${dd(now.getHours())}:${dd(now.getMinutes())}`;
    const countdown = `${r.feitas} ${r.feitas === 1 ? 'ronda feita' : 'rondas feitas'}`;
    // Os gráficos (Por ronda, Por cômodo, Por pessoa e os da casa) na grade dos Gráficos, em duas colunas no computador (o mosaico); Os que ficam
    // seguidos na Ordem dos cartões, na mesma grade
    const blocks = [];
    visible.forEach(x => {
      const last = blocks[blocks.length - 1];
      if (x.grafico && last && last.grade) last.html = doMerge(last.html, x.html()); else blocks.push({ grade: !!x.grafico, html: x.html() });
    });
    const missing = homeError(), grids = blocks.map(b => b.grade), cardList = blocks.map((b, i) => (b.grade ? html`<div class="now-grid" id=${i === grids.indexOf(true) ? 'rel-graficos' : nothing}>${b.html}</div>` : b.html));
    if (missing) cardList.splice(grids.includes(true) ? grids.lastIndexOf(true) + 1 : cardList.length, 0, missing);
    body = html`<header class="card report-header">${APP_ICON}<div class="report-header-t"><p class="report-app"><span class="sb-wm">Correr<span>IA</span></span> · ${whatItIs()}</p>
        <h2 class="report-heading">Relatório</h2>
        <p class="report-meta">${d.ronda ? `${asText(d.ronda_nome)} · ` : ''}${countdown} · ${d.periodo.texto} · ${when}</p></div></header>
        ${chunks(cardList) || html`<section class="card" id="rel-nada"><p class="empty-text">${NO_CARDS}</p></section>`}
        <footer class="report-brand"><span class="report-bolt" aria-hidden="true">${ic('zap')}</span><span><b class="sb-wm">Correr<span>IA</span> Code</b><small>desenvolvimento de softwares</small></span></footer>${orderButton('rel')}`;
  }
  return chunks([screenTop('Relatório', lateral() ? '' : 'Mais'), filters, body]);  // Só «Relatório», como na barra
}
