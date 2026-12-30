/* Os Gráficos. */
import { handle, askFor } from "../api/server.js";
import { usageGroup } from "../components/ai-usage.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, cardAgain, toSee, usd, came } from "../components/news-badge.js";
import { CR_RECURRINGS } from "../components/window.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr } from "../core/theme.js";
import { brandName } from "../shared/about.js";
import { asText, html, keyedRow, keyedRows, nothing, chunks } from "../shared/lit.js";
import { IC_MODEL, icList } from "./boards.js";
import { boardsOn } from "./find-things.js";
import { todayAppsCard, pageCard, scoreboardNowCard, inNow } from "./home.js";
import { cardsReport } from "./report.js";

let homeReading = false;
export function loadHome(newItem) {
  if (homeReading) return;
  homeReading = true;
  askFor('casa/graficos' + (newItem ? '?novo=1' : ''), { cache: 'no-store', priority: 'low' })
    .then(r => { S.casaG = toSee(r.graficos || []); S.casaEm = Date.now(); came('casa'); })
    .catch(err => { S.casaG = S.casaG || []; S.casaEm = Date.now(); WAS_MISSING.casa = err; })
    .finally(() => { homeReading = false; if (inNow() || S.tela === 'relatorio') render(); });
}
export const homeError = () => (WAS_MISSING.casa && !(S.casaG || []).length ? cardAgain('casa', 'Não consegui ler os gráficos da casa. ') : '');
export const HOME_IC = { saude_da_casa: 'activity', carga_por_pessoa: 'users', o_que_piorou: 'trending-up', orcamento_realizado: 'wallet', acaba_14_dias: 'hourglass' };
const cgSentence = g => (g.frase ? html`<p class="chart-phrase s-${g.sinal || 'neutro'}"><i aria-hidden="true"></i><span>${g.frase}</span></p>` : '');
const cgBar = (n, max, cls = '') => html`<span class="chart-bar${cls ? ` ${cls}` : ''}" aria-hidden="true"><i style="width:${max > 0 ? Math.max(n > 0 ? 3 : 0, Math.round((n / max) * 100)) : 0}%"></i></span>`;
const cgRow = (x, value, cls = '') => html`<li class=${cls || nothing}><span class="chart-t"><b>${x.titulo}</b><small>${[x.nome, x.detalhe].filter(Boolean).join(' · ')}</small></span><span class="chart-v">${value}</span></li>`;
const HOME_BODY = {
  saude_da_casa: g => html`<div class="chart-note s-${g.sinal}"><b>${g.nota}</b><span>de 100</span></div>
      <ul class="chart-apps">${g.apps.map(a => html`<li><span class="chart-an">${brandName(a.nome)}</span>${cgBar(a.total - a.ruins, a.total, a.ruins ? '' : 'ok')}<small>${a.ruins ? `${a.ruins} de ${a.total} ${a.ruins === 1 ? 'pede' : 'pedem'} atenção` : 'tudo bem'}</small></li>`)}</ul>
      ${g.linhas.length ? html`<ul class="chart-line">${g.linhas.map(x => cgRow(x, x.valor, 'ruim'))}</ul>` : ''}`,
  carga_por_pessoa: g => {
    const doneList = p => p.numeros.filter(x => x.id === 'feitas_30_dias').reduce((s, x) => s + x.valor, 0);
    const max = Math.max(0, ...g.pessoas.map(doneList));
    return html`<ul class="chart-people">${g.pessoas.map(p => html`<li class=${p.atrasadas ? 'ruim' : nothing}><span class="chart-pn">${p.nome}</span>${max ? cgBar(doneList(p), max) : ''}<small>${p.texto || ''}</small></li>`)}</ul>`;
  },
  o_que_piorou: g => (g.linhas.length ? html`<ul class="chart-line">${g.linhas.map(x => cgRow({ titulo: x.titulo, nome: x.nome }, `${x.antes} → ${x.agora}`, 'ruim'))}</ul>` : ''),
  orcamento_realizado: g => {
    return html`<ul class="chart-budget">${g.linhas.map(x => { const max = Math.max(x.realizado, x.orcamento);
      return html`<li class="${x.acima ? 'ruim' : ''}"><span class="chart-on">${x.titulo}</span><span class="chart-ob" aria-hidden="true"><i style="width:${max ? Math.round((x.realizado / max) * 100) : 0}%"></i><u style="left:${max ? Math.round((x.orcamento / max) * 100) : 0}%"></u></span>
          <small>${x.texto_realizado} de ${x.texto_orcamento}${(x.outros || []).map(o => ` · ${asText(o.nome)}: ${asText(o.valor)}`)}</small></li>`; })}</ul>
        <p class="chart-leg"><i aria-hidden="true"></i>a média do gasto da casa nos 3 últimos meses</p>`;
  },
  acaba_14_dias: g => (g.linhas.length ? html`<ul class="chart-line">${g.linhas.map(x => cgRow(x, x.valor, x.sinal === 'ruim' ? 'ruim' : ''))}</ul>` : ''),
};
/* O cartão Uso da IA nos Gráficos: em cima, o custo do mês (com a previsão até o fim), os tokens, os pedidos e o de hoje; embaixo, o
   custo por app, os tokens por tipo, o custo por IA e o custo por dia. Os nomes são os do Agrupar por do Uso da IA (usageGroup). */
function aiUsageCardG(c) {
  const thousandT = n => n >= 1e6 ? `${String(Math.round(n / 1e5) / 10).replace('.', ',')} mi` : n >= 1000 ? `${String(Math.round(n / 100) / 10).replace('.', ',')} mil` : String(Math.round(n || 0));
  const tok = t => (t.entrada || 0) + (t.cache_lida || 0) + (t.cache_gravada || 0) + (t.saida || 0);
  const total = (by, val) => {
    const g = {};
    for (const t of c.tipos) { const k = usageGroup(t.tipo, by, t.ia); g[k] = (g[k] || 0) + val(t); }
    return Object.entries(g).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
  };
  const now = new Date(), nDays = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
  const tokens = c.tipos.reduce((s, t) => s + tok(t), 0), requests = c.tipos.reduce((s, t) => s + (t.chamadas || 0), 0);
  const tile = (k, v, s) => html`<div class="usage-t money-tile"><span class="k">${k}</span><b>${v}</b>${s ? html`<span class="s">${s}</span>` : ''}</div>`;
  const bars = (labelText, lin, fmt) => html`<ul class="ai-bars" aria-label="${labelText}">${lin.map(([k, v]) => html`<li><span class="ai-n">${k}</span>${cgBar(v, lin[0][1])}<span class="ai-v">${fmt(v)}</span></li>`)}</ul>`;
  const block = (title, body, cls = '') => html`<div class="ai-b${cls}"><div class="ai-st">${title}</div>${body}</div>`;
  const byAI = total('ia', t => +t.usd || 0), totAI = byAI.reduce((s, [, v]) => s + v, 0) || 1;
  const aiColor = k => ({ 'Claude API': 'ia-c', 'Gemini API': 'ai-gem', 'ChatGPT API': 'ai-gpt', 'OpenRouter API': 'ai-or' })[k] || 'ai-o';
  return html`<section class="card now-house now-ai" id="cg-uso-ia">${hdr('sparkles', 'Uso da IA')}
      <div class="usage-ts ai-ts">${tile('Custo do mês', usd(c.mes), `previsão: ${usd(c.mes / now.getDate() * nDays)}`)}${tile('Tokens do mês', thousandT(tokens), `${requests} ${requests === 1 ? 'pedido' : 'pedidos'}`)}${tile('Hoje', usd(c.hoje), `7 dias: ${usd(c.semana)}`)}</div>
      <div class="ai-chart">
        ${block('Custo por módulo', bars('Custo por módulo', total('app', t => +t.usd || 0), usd))}
        ${block('Custo por IA', html`<div class="ai-div" aria-hidden="true">${byAI.map(([k, v]) => html`<i class="${aiColor(k)}" style="flex:${Math.max(1, Math.round(v / totAI * 100))}"></i>`)}</div>
          <ul class="ai-leg">${byAI.map(([k, v]) => html`<li><i class="${aiColor(k)}" aria-hidden="true"></i>${k} · ${usd(v)} (${Math.round(v / totAI * 100)}%)</li>`)}</ul>`)}
        ${/* Na largura do cartão */
        block('Tokens por tipo', bars('Tokens por tipo', total('tipo', tok), thousandT), ' ai-wide')}
      </div></section>`;
}
export function homeCardG(g) {  // o homeCard é o da Casa nas Configurações
  const body = g.vazio ? chunks(g.vazio.map(v => html`<p class="chart-empty">${ic('info', 'ic-s')}${v}</p>`)) : chunks([cgSentence(g), (HOME_BODY[g.id] || (() => ''))(g)]);
  return html`<section class="card now-house" id="cg-${g.id}">${hdr(HOME_IC[g.id] || 'chart', g.titulo)}${body}
      ${(g.faltam || []).map(v => html`<p class="chart-missing">${ic('info', 'ic-s')}${v}</p>`)}</section>`;
}
// O gráfico da casa que também é um quadro ligado (Saúde, O que piorou, O que acaba, Orçamento) aparece uma vez só
const BOARD_HOME = { saude_da_casa: 'saude', o_que_piorou: 'piorou', acaba_14_dias: 'acaba', orcamento_realizado: 'orcamento' };
/* A Ordem dos cartões no fim dos Gráficos, como a do ResolvIA: os cartões vêm na ordem guardada (graficos.ordem, a mesma para a casa
   toda; vazia, a de sempre), e um novo entra no lugar de sempre. A chave Mostrar de um quadro é a dele nos Quadros (ligada); a de Hoje
   nos apps e a de um gráfico da casa, graficos.ocultos. */
export function sortCards(rows, wasSaved) {
  const pos = new Map(wasSaved.map((id, i) => [id, i]));
  const out = rows.filter(r => pos.has(r.id)).sort((a, b) => pos.get(a.id) - pos.get(b.id));
  rows.forEach((r, i) => { if (!pos.has(r.id)) out.splice(Math.min(i, out.length), 0, r); });
  return out;
}
/* A ordem que se grava leva também o cartão que não está na janela agora (sem dado, os Quadros desligados), depois do mesmo vizinho:
   senão, arrastar outro o tiraria da ordem. O quadro apagado sai. */
export function fullOrder(ids, wasSaved) {
  const everything = [...ids], ha = id => !id.startsWith('q:') || S.e.quadro.listas.some(l => 'q:' + l.id === id);
  wasSaved.forEach((id, i) => {
    if (everything.includes(id) || !ha(id)) return;
    let before = i - 1;
    while (before >= 0 && !everything.includes(wasSaved[before])) before -= 1;
    everything.splice(before < 0 ? 0 : everything.indexOf(wasSaved[before]) + 1, 0, id);
  });
  return everything;
}
/* A mesma janela para os Gráficos e o Relatório: o que cada um ordena, a ordem guardada e as chaves dela no config */
export const ORDER = {
  gr: { diz: 'A ordem dos Gráficos e quais cartões aparecem, para todos da casa.', rows: e => (S.ag ? chartCards(e, S.ag) : []), abrindo: () => !S.ag, de: e => e.graficos || {}, ordem: 'graficos_ordem', ocultos: 'graficos_ocultos' },
  rel: { diz: 'A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.', rows: e => (S.rel.dados ? cardsReport(e, S.rel.dados) : []), abrindo: () => !S.rel.dados, de: e => e.relatorio || {}, ordem: 'relatorio_ordem', ocultos: 'relatorio_ocultos' },
};
export const NO_CARDS = 'Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.';
export const orderButton = g => html`<button type="button" class="order-end" data-a="${g}-ordem-abrir">${ic('sliders-horizontal')}Ordem dos cartões</button>`;
export function bodyOrder(g, e) {
  const O = ORDER[g], rows = O.rows(e);
  // O Voltar sempre à vista (preso no fim da janela); na ordem de sempre, apagado
  return html`<p class="lead charts-note">${O.diz}</p>
        ${O.abrindo() ? html`<p class="empty-text">Abrindo…</p>` : ''}<ol class="charts-order">${keyedRows(rows.map((r, i) => keyedRow(r.id, html`<li class="charts-line${r.off || r.sub ? ' off' : ''}" data-ordem="${i}" data-cartao="${r.id}"><span class="rot-ic">${ic(r.ic)}</span>
          <div class="charts-name"><b>${r.nome}</b>${r.sub || r.nota ? html`<small>${r.sub || r.nota}</small>` : ''}</div>${rows.length > 1 ? handle(g, r.nome) : ''}
          <button class="sw${r.off ? '' : ' on'}" data-a="${g}-mostrar" data-v="${r.id}" role="switch" aria-checked="${!r.off}" aria-label="Mostrar ${r.nome}"></button></li>`)))}</ol>
        <div class="window-footer"><button class="btn out charts-back" data-a="${g}-ordem-voltar" ?disabled=${!(O.de(e).ordem || []).length}>${ic('rotate-ccw', 'ic-s')}Voltar à ordem de sempre</button></div>`;
}
export function chartCards(e, A) {
  const G = e.graficos || { ordem: [], ocultos: [] }, oc = new Set(G.ocultos), rows = [];
  if (A.apps.length || A.sem_resposta) rows.push({ id: 'hoje', ic: 'layers', nome: 'Hoje nos módulos', off: oc.has('hoje'), html: () => todayAppsCard(A) });
  const pgs = new Map(A.paginas.filter(p => !p.fixo).map(p => [p.id, p]));
  const pageNo = p => () => (p.placar ? scoreboardNowCard(p) : pageCard(p));
  const allLists = boardsOn(e) ? e.quadro.listas.filter(l => !CR_RECURRINGS.includes(l.pronta)) : [];
  allLists.forEach(l => {
    const p = pgs.get(l.id);
    rows.push({ id: 'q:' + l.id, ic: icList(l), nome: l.nome, off: !l.ligada, sub: l.ligada && !p ? 'Sem nada agora' : '', html: p ? pageNo(p) : null });
  });
  // A página que ainda não está nas listas (a leitura do Agora chegou antes do config) aparece, depois dos quadros
  pgs.forEach(p => { if (!allLists.some(l => l.id === p.id)) rows.push({ id: 'q:' + p.id, ic: IC_MODEL[p.id] || 'gauge', nome: p.titulo, off: false, sub: '', html: pageNo(p) }); });
  // Os da casa, no fim (de início); só os porquês (nenhum gráfico com números) não tiram o caminho para os Quadros
  if (e.apps.length && (A.apps.length || pgs.size || (S.casaG || []).some(g => !g.vazio))) {
    (S.casaG || []).filter(g => !A.paginas.some(p => p.id === BOARD_HOME[g.id])).forEach(g => {
      rows.push({ id: 'casa:' + g.id, ic: HOME_IC[g.id] || 'chart', nome: g.titulo, off: oc.has('casa:' + g.id), html: () => homeCardG(g) });
    });
  }
  // Aparece direto nos Gráficos (sem duplicar se o quadro Cotas já estiver ligado)
  if (A.cotas && !pgs.has('cotas')) rows.push({ id: 'cotas', ic: 'gauge', nome: 'Limites das integrações', off: oc.has('cotas'), html: () => pageCard(A.cotas) });
  // O Uso da IA, com o custo do mês; sem custo neste mês, sem o cartão
  const ci = e.custo_ia;
  if (ci && ci.mes > 0 && (ci.tipos || []).length) rows.push({ id: 'uso_ia', ic: 'sparkles', nome: 'Uso da IA', off: oc.has('uso_ia'), html: () => aiUsageCardG(ci) });
  return sortCards(rows, G.ordem);
}
