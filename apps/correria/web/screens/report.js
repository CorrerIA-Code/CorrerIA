/* O Relatório. */
import { api } from "../api/server.js";
import { guardada, guardar, ic } from "../components/icons.js";
import { FALTOU, cardDeNovo, paraVer, veio } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { cab, setSemDobra, tituloLinha } from "../core/theme.js";
import { emTexto, html, juntar, nothing, pedacos } from "../shared/lit.js";
import { CASA_IC, SEM_CARTOES, botaoOrdem, cardCasaG, carregarCasa, casaErro, ordenarCartoes } from "./charts.js";
import { ICONE_APP, REL_PERIODOS, diaBR, isoDia, topoTela } from "./more.js";
import { anel } from "./rounds-ask.js";

/* O mês no desenho da família, nunca a janela de data do navegador: as setas trocam o mês, e o nome dele mostra os meses do ano, para
   uma data longe. c: o S.rel.cal; valor: o dia escolhido; ate: o último dia que dá para escolher */
function calendario(c, valor, ate) {
  const [y, m] = c.mes.split('-').map(Number), hoje = isoDia(new Date()), dois = n => String(n).padStart(2, '0');
  const seta = (n, nome, pode) => html`<button type="button" class="bt-icone peq" data-a="cal-mes" data-v="${n}" aria-label="${nome}" ?disabled=${!pode}>${ic(n < 0 ? 'back' : 'chev', 'ic-s')}</button>`;
  const alto = (n, titulo, diz, volta, vai, pode) => html`<div class="tcal-h">${seta(-n, volta, true)}<button type="button" class="tcal-t" data-a="cal-meses" aria-live="polite" aria-label="${titulo}: ${diz}">${titulo}</button>${seta(n, vai, pode)}</div>`;
  const classe = (k, on, hj) => `${k}${on ? ' on' : ''}${hj ? ' hoje' : ''}`;
  if (c.meses) {
    return html`<div class="tcal ${c.lado}" role="group" aria-label="Escolher o mês">${alto(12, String(y), 'voltar aos dias', 'Ano anterior', 'Próximo ano', y < Number(ate.slice(0, 4)))}
        <div class="tcal-m">${['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'].map((nome, k) => { const x = `${y}-${dois(k + 1)}`; return html`<button type="button" class="${classe('tcal-mes', x === valor.slice(0, 7), x === hoje.slice(0, 7))}" data-a="cal-ir" data-v="${x}" ?disabled=${x > ate.slice(0, 7)}>${nome}</button>`; })}</div></div>`;
  }
  const nome = new Date(y, m - 1, 1).toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' }), titulo = nome[0].toUpperCase() + nome.slice(1);
  const dias = Array.from({ length: new Date(y, m, 0).getDate() }, (_, k) => `${c.mes}-${dois(k + 1)}`);
  return html`<div class="tcal ${c.lado}" role="group" aria-label="Escolher a data">${alto(1, titulo, 'escolher o mês e o ano', 'Mês anterior', 'Próximo mês', c.mes < ate.slice(0, 7))}
      <div class="tcal-g">${['D', 'S', 'T', 'Q', 'Q', 'S', 'S'].map(d => html`<span class="tcal-w" aria-hidden="true">${d}</span>`)}${Array.from({ length: new Date(y, m - 1, 1).getDay() }, () => html`<span></span>`)}${dias.map((x, k) => html`<button type="button" class="${classe('tcal-d', x === valor, x === hoje)}" data-a="cal-dia" data-v="${x}" aria-pressed="${x === valor}" aria-label="${diaBR(x)}" ?disabled=${x > ate}>${k + 1}</button>`)}</div></div>`;
}
function campoPeriodo() {
  const R = S.rel;
  const chip = (v, txt, icone) => html`<button role="radio" aria-checked="${R.periodo === v}" class="chip${R.periodo === v ? ' on' : ''}" data-a="rel-periodo" data-v="${v}">${ic(icone, 'ic-s')}${txt}</button>`;
  const lado = (v, txt) => html`<button type="button" class="chip" id="rel-${v}" data-a="rel-dia" data-v="${v}" aria-expanded="${!!R.cal && R.cal.lado === v}">${ic('calendar', 'ic-s')}${txt} ${diaBR(R[v])}</button>`;
  return html`<div class="campo">${tituloLinha('calendar', 'Período')}
        <div class="chips-tempo rel-per" id="rel-periodo" role="radiogroup" aria-label="Período">${REL_PERIODOS.map(([v, txt]) => chip(v, txt, 'calendar'))}${chip('outro', 'Outro', 'pencil')}</div>
        ${R.periodo !== 'outro' ? '' : html`<div class="sub-box rel-datas"><div class="chips-tempo" role="group" aria-label="As datas do período">${lado('de', 'De')}${lado('ate', 'Até')}${R.cal ? calendario(R.cal, R[R.cal.lado], isoDia(new Date())) : ''}</div></div>`}</div>`;
}
/* A Ronda em botões, todas à vista, com Todas na frente; com uma só, não há o que escolher */
function campoRonda(opcoes) {
  if (opcoes.length < 2 && !S.rel.ronda) return '';
  const chip = (v, nome, icone) => html`<button role="radio" aria-checked="${S.rel.ronda === v}" class="chip${S.rel.ronda === v ? ' on' : ''}" data-a="rel-ronda" data-v="${v}">${ic(icone, 'ic-s')}<span>${nome}</span></button>`;
  return html`<div class="campo">${tituloLinha('ronda', 'Ronda')}
        <div class="chips-tempo rel-qual" id="rel-ronda" role="radiogroup" aria-label="Ronda">${chip('', 'Todas', 'layers')}${opcoes.map(o => chip(o.id, o.nome, 'ronda'))}</div></div>`;
}
/* A chave Mostrar histórico (o Mostrar itens dos outros apps), guardada no aparelho; desligada, a tela e o PDF sem o Histórico */
const REL_HIST = 'correria.relHistorico';
export const relHist = () => guardada(REL_HIST) === '1';
export const REL_FECHADO = 'correria.relFiltrosFechado', relFechado = () => { const v = guardada(REL_FECHADO); return v === null ? !lateral() : v === '1'; };
function relatorioQuery() {
  const q = new URLSearchParams();
  q.set('periodo', S.rel.periodo || '30d');
  if (S.rel.periodo === 'outro') { q.set('de', S.rel.de); q.set('ate', S.rel.ate); }
  if (S.rel.ronda) q.set('ronda', S.rel.ronda);
  q.set('historico', relHist() ? '1' : '0');
  const hex = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
  if (/^#[0-9a-f]{6}$/i.test(hex)) q.set('cor', hex);
  return q.toString();
}
export function trocarHist() {
  guardar(REL_HIST, relHist() ? '0' : '1');
  carregarRelatorio(true);
  render();
}
export function carregarRelatorio(forcar) {
  const qs = relatorioQuery();
  if (!forcar && S.rel.qs === qs && (S.rel.dados || S.rel.lendo)) return;
  S.rel.qs = qs; S.rel.lendo = true; veio('relatorio');
  if (S.tela === 'relatorio') render();
  api.relatorio(qs).then(r => { if (S.rel.qs === qs) { S.rel.dados = paraVer(r); S.rel.lendo = false; if (S.tela === 'relatorio') render(); } })
    .catch(err => { if (S.rel.qs === qs) { FALTOU.relatorio = err; S.rel.lendo = false; if (S.tela === 'relatorio') render(); } });
}
/* Os gráficos da casa também no Relatório (e no PDF), os mesmos dos Gráficos (a mesma leitura, api/casa/graficos, guardada 10 minutos), os cinco,
   depois do Por pessoa; são os números de agora, e o período e a ronda não mudam eles */
// Sem a nota «Gráficos da casa» em cima
/* Os cartões do Relatório, na ordem guardada (relatorio.ordem e relatorio.ocultos, para a casa toda); o PDF segue a mesma (o em_ordem do
   relatorio.py). O que não tem nada neste período fica na janela, para dar para pôr no lugar. A chave do Histórico é a do Mostrar
   histórico do Filtros, a mesma deste aparelho. */
export function cartoesRelatorio(e, d) {
  const G = e.relatorio || { ordem: [], ocultos: [] }, oc = new Set(G.ocultos), r = d.resumo;
  const cartao = (id, icone, nome, tem, desenha, mais) => ({ id, ic: icone, nome, off: oc.has(id), sub: tem ? '' : 'Sem nada neste período', html: tem ? desenha : null, ...mais });
  const barras = (id, icone, titulo, lista) => cartao(id, icone, titulo, lista.length, () => {
    const mx = Math.max(1, ...lista.map(x => x.vezes));
    return html`<section class="card" id="rel-${id}">${cab(icone, titulo)}<div class="rel-bars">${lista.map(x => html`<div class="rel-bar">
          <div class="rel-bar-top"><b>${x.nome}</b><span>${x.vezes}x${x.ultima ? ` · ${emTexto(x.ultima.slice(0, 10))}` : ''}</span></div>
          <div class="rel-track"><i class="rel-fill" style="width:${Math.max(4, Math.round((x.vezes / mx) * 100))}%"></i></div></div>`)}</div></section>`;
  }, { grafico: true });
  return ordenarCartoes([
    cartao('resumo', 'gauge', 'Resumo', true, () => html`<section class="card" id="rel-resumo">${cab('gauge', 'Resumo', '', 'Resumo do relatório')}<div class="rel-kpis">
          <div class="rel-kpi"><span class="rel-kpi-ic">${ic('ronda', 'ic-s')}</span><span>Rondas feitas</span><b>${r.feitas}</b><small>${r.perguntas} ${r.perguntas === 1 ? 'etapa' : 'etapas'}</small></div>
          <div class="rel-kpi${r.atrasadas ? ' perigo' : ''}"><span class="rel-kpi-ic">${ic('alert', 'ic-s')}</span><span>Atrasadas</span><b>${r.atrasadas}</b><small>${r.atrasadas === 1 ? 'precisa de atenção' : r.atrasadas ? 'precisam de atenção' : r.com_prazo ? 'tudo em dia' : 'nenhum prazo vencido'}</small></div>
          <div class="rel-kpi${r.com_prazo ? ' com-anel' : ''}"><span class="rel-kpi-ic">${ic('check', 'ic-s')}</span><span>Em dia</span><b>${r.em_dia}</b>${r.com_prazo ? anel(r.em_dia, r.com_prazo, r.atrasadas ? 'bad' : '') : ''}<small>${r.com_prazo ? `de ${r.com_prazo} com prazo` : 'nenhuma com prazo'}</small></div>
          <div class="rel-kpi"><span class="rel-kpi-ic">${ic('casa', 'ic-s')}</span><span>Cômodos</span><b>${r.comodos}</b><small>checados no período</small></div>
        </div></section>`),
    cartao('atrasadas', 'alert', 'Rondas atrasadas', d.atrasadas.length, () => html`<section class="card" id="rel-atras">${cab('alert', 'Rondas atrasadas')}<ul class="rel-list">${d.atrasadas.map(a => html`<li class="atras"><span class="rel-m"><b>${a.nome}${a.onde ? ` — ${emTexto(a.onde)}` : ''}</b><small>Prazo: ${a.prazo} ${a.prazo === 1 ? 'dia' : 'dias'}</small></span><span class="rel-r">${a.dias == null ? 'nunca feita' : `há ${a.dias} dias`}</span></li>`)}</ul></section>`),
    barras('rondas', 'ronda', 'Por ronda', d.por_ronda),
    barras('comodos', 'door-open', 'Por cômodo', d.por_comodo),
    barras('pessoas', 'users', 'Por pessoa', d.por_pessoa.length > 1 ? d.por_pessoa : []),
    ...(S.casaG || []).map(g => cartao('casa:' + g.id, CASA_IC[g.id] || 'chart', g.titulo, true, () => cardCasaG(g), { grafico: true })),
    cartao('historico', 'history', 'Histórico', true, () => (d.historico.length ? html`<section class="card" id="rel-hist">${cab('clock', `Histórico (${d.historico_total})`)}<ul class="rel-list">${d.historico.map(h => html`<li><span class="rel-m"><b>${h.nome}${h.onde ? ` · ${emTexto(h.onde)}` : ''}</b><small>${h.pessoa}${h.perguntas ? ` · ${h.perguntas} ${h.perguntas === 1 ? 'etapa' : 'etapas'}` : ''}</small></span><span class="rel-r">${h.quando}</span></li>`)}</ul></section>` : html`<section class="card"><p class="vazio">Nenhuma ronda concluída nesse período.</p></section>`), { off: !relHist(), nota: 'Só neste aparelho' }),
  ], G.ordem);
}
// Ao filtrar, cada bloco do relatório de antes (o cabeçalho, os cartões e a marca) fica apagado até o novo chegar; O ano da casa também
export function markReading() {
  if (S.tela !== 'relatorio' && S.tela !== 'ano') return;
  const R = S.tela === 'ano' ? S.ano : S.rel, reading = !!(R.lendo && R.dados && !FALTOU[S.tela]);
  document.querySelectorAll('#app .rel-cab, #app section[class], #app .rel-marca').forEach(x => {
    x.classList.toggle('lendo', reading);
    if (reading) x.setAttribute('aria-busy', 'true'); else x.removeAttribute('aria-busy');
  });
}
// Os cartões do Relatório sem a seta, como na Prévia do quadro (o semDobra)
export function telaRelatorio() { setSemDobra(true); try { return telaRelatorioCorpo(); } finally { setSemDobra(false); } }
function telaRelatorioCorpo() {
  if (S.casaG === undefined && S.e && S.e.apps.length) { S.casaG = null; carregarCasa(); }
  const d = S.rel.dados, opcoes = (d && d.opcoes) || [], qs = relatorioQuery();
  // O que se escolhe fica no Filtros, que fecha pelo título (o aparelho lembra; de início, fechado só no celular)
  const fechado = relFechado(), per = REL_PERIODOS.find(([k]) => k === S.rel.periodo);
  const val = [per ? per[1] : `${diaBR(S.rel.de)} a ${diaBR(S.rel.ate)}`, (opcoes.find(o => o.id === S.rel.ronda) || {}).nome, relHist() && 'com o histórico'].filter(Boolean).join(', ');
  // Com todos os cartões escondidos, o PDF sairia vazio: o Baixar PDF fica apagado
  const visiveis = d ? cartoesRelatorio(S.e, d).filter(x => x.html && !x.off) : [], pdf = html`${ic('baixar', 'ic-s')}Baixar PDF`;
  const filtros = html`<div class="rel-tools"><div class="alto-card"><div class="agrupar${fechado ? ' fechado' : ''}"><button type="button" class="agrupar-l" id="rel-filtros" tabindex="-1" data-a="rel-filtros" aria-expanded="${!fechado}">${ic('sliders-horizontal', 'ic-s')}<span>Filtros</span>${fechado ? html`<span class="agrupar-val">· ${val}</span>` : ''}${ic('chev', 'ic-s seta')}</button>
      ${fechado ? '' : html`<div class="rel-fil">${campoPeriodo()}
        ${campoRonda(opcoes)}
        <button type="button" class="btn out rel-sw" data-a="rel-hist" role="switch" aria-checked="${relHist()}"><span class="rel-sw-l">${ic('clock', 'ic-s')}<span>Mostrar histórico</span></span><span class="sw${relHist() ? ' on' : ''}" aria-hidden="true"></span></button></div>`}</div></div>
      ${d && !visiveis.length ? html`<button type="button" class="btn pri" disabled>${pdf}</button>` : html`<a class="btn pri" href="api/relatorio.pdf?${qs}" download="correria-rondas.pdf">${pdf}</a>`}</div>`;
  let corpo = '';
  if (FALTOU.relatorio) corpo = cardDeNovo('relatorio');
  // O esqueleto só na primeira vez; ao filtrar, o relatório de antes fica, apagado (.lendo), até o novo chegar
  else if (!d) corpo = html`<section class="card"><p class="sr-only">Montando relatório das rondas…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:42%"></div><div class="skel-bar" style="width:92%"></div><div class="skel-bar" style="width:70%"></div></div></section>`;
  else {
    const r = d.resumo;
    /* O cabeçalho dos relatórios dos apps, como o do InventarIA: o cartão com a faixa na cor do app, o ícone, Correr**IA** · o que é o app, o
       título, a contagem e quando; os números; e, no fim, a marca CorrerIA Code como no Sobre */
    const agora = new Date(), dd = n => String(n).padStart(2, '0');
    const quando = `${dd(agora.getDate())}/${dd(agora.getMonth() + 1)}/${agora.getFullYear()} às ${dd(agora.getHours())}:${dd(agora.getMinutes())}`;
    const contagem = `${r.feitas} ${r.feitas === 1 ? 'ronda feita' : 'rondas feitas'}`;
    // Os gráficos (Por ronda, Por cômodo, Por pessoa e os da casa) na grade dos Gráficos, em duas colunas no computador (o mosaico); Os que ficam
    // seguidos na Ordem dos cartões, na mesma grade
    const blocos = [];
    visiveis.forEach(x => {
      const ult = blocos[blocos.length - 1];
      if (x.grafico && ult && ult.grade) ult.html = juntar(ult.html, x.html()); else blocos.push({ grade: !!x.grafico, html: x.html() });
    });
    const falta = casaErro(), grades = blocos.map(b => b.grade), cartoes = blocos.map((b, i) => (b.grade ? html`<div class="ag-grade" id=${i === grades.indexOf(true) ? 'rel-graficos' : nothing}>${b.html}</div>` : b.html));
    if (falta) cartoes.splice(grades.includes(true) ? grades.lastIndexOf(true) + 1 : cartoes.length, 0, falta);
    corpo = html`<header class="card rel-cab">${ICONE_APP}<div class="rel-cab-t"><p class="rel-app"><span class="sb-wm">Correr<span>IA</span></span> · os módulos na Conversa, no WhatsApp e em outras IAs</p>
        <h2 class="rel-tit">Relatório</h2>
        <p class="rel-meta">${d.ronda ? `${emTexto(d.ronda_nome)} · ` : ''}${contagem} · ${d.periodo.texto} · ${quando}</p></div></header>
        ${pedacos(cartoes) || html`<section class="card" id="rel-nada"><p class="vazio">${SEM_CARTOES}</p></section>`}
        <footer class="rel-marca"><span class="rel-raio" aria-hidden="true">${ic('zap')}</span><span><b class="sb-wm">Correr<span>IA</span> Code</b><small>desenvolvimento de softwares</small></span></footer>${botaoOrdem('rel')}`;
  }
  return pedacos([topoTela('Relatório', lateral() ? '' : 'Mais'), filtros, corpo]);  // Só «Relatório», como na barra
}
