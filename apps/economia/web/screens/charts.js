/* Os Gráficos. */
import { adjustDaysButton } from "./real-days.js";
import { errorMsg, toast, openJson, sendJson, noResponseTxt } from "../api/server.js";
import { appliesFolds } from "../components/folds.js";
import { drawIcon } from "../components/icons.js";
import { DLG, openDialog, dialogBody } from "../components/window.js";
import { arr, $ } from "../core/boot.js";
import { backup } from "../core/merge.js";
import { writtenElsewhere } from "../core/save.js";
import { CARDS, KEY, MODE, PAGE, state, writeLocal, ui, cardsOnly } from "../core/state.js";
import { todayISO } from "../helpers/format.js";
import { moveChart, chartsSortOrder } from "../shared/card-order.js";
import { onGrabHandle, moveRow, siblingRows } from "../shared/drag-rows.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, asText, html, live, chunks, isReady } from "../shared/lit.js";
import { loadsBackups, loadsVersions } from "./backups.js";
import { loadsFuel, noResponse, setCOMBERROR } from "./fuel.js";
import { INTEG, loadsShopee, quotasChartHtml, hasQuotas } from "./integrations.js";
import { renderReport } from "./report.js";
import { loadsDirect, loadsMemory } from "./settings-options.js";

// Mais › Gráficos e Mais › Relatório. O servidor faz as contas e o desenho (graficos.py: a tela, o PDF e a ferramenta indicadores do CorrerIA saem
// das mesmas funções) e manda o SVG pronto. Abrir de novo não pisca: o que está à vista fica, apagado depois de 150 ms (aria-busy), até chegar o
// novo; o «Carregando» só aparece na primeira vez.
export var GR = null, GR_READING = false, GR_T = null;
var IC_GR = {cesta:desenhoSvg(icons.SHOPPING_BAG), seta:desenhoSvg(icons.TRENDING_UP),
  porco:desenhoSvg(icons.PIGGY_BANK),
  repor:desenhoSvg(icons.REPEAT),
  subindo:desenhoSvg(icons.CHART_LINE),
  bomba:desenhoSvg(icons.FUEL),
  lista:desenhoSvg(icons.LIST),
  resumo:desenhoSvg(icons.CHART_PIE)};
export function icGr(k){ return drawIcon(IC_GR[k] || IC_GR.lista); }
export function loadsCharts(){
  if (MODE !== 'addon'){ GR = GR || {em:todayISO(), resumo:[], blocos:[], itens:[]}; renderCharts(); return; }
  clearTimeout(GR_T);
  GR_READING = true; renderReading();
  if (!INTEG && MODE === 'addon') loadsShopee(false);
  var l = chartWidth();
  openJson('api/graficos' + (l[0] ? '?larg=' + l[0] + (l[1] ? '&cheia=' + l[1] : '') : ''))
    .then(function(j){ GR = j; }).catch(function(e){ GR = GR && !GR.erro ? GR : {erro:noResponseTxt(e), resumo:[], blocos:[], itens:[]}; })
    .then(function(){ GR_READING = false; renderCharts(); if (GR.erro) GR_T = setTimeout(tryCharts, 5000); });
}
// O servidor desenha na largura do cartão (sem os 18 px de cada lado e a borda), com a letra de 12 px: [a do cartão, a do que sobra sozinho em
// linhas de dois]. No computador, conta com a barra de rolagem, que aparece quando os gráficos chegam; e uma diferença de até 9 px não pede tudo de
// novo
var GR_WIDE = [0, 0], GR_RZ = null;
function inCharts(){ return ui.view === 'mais' && /^(graficos|relatorio)$/.test(ui.maisTela); }
// dois por linha no notebook e três no monitor
function columnsOf(el){ return getComputedStyle(el).gridTemplateColumns.split(' ').length; }
function chartWidth(){
  var el = $(ui.maisTela === 'relatorio' ? 'report-body' : 'gr-body'), w = el.clientWidth, two = getComputedStyle(el).display === 'grid';
  if (!w) return GR_WIDE;
  if (two && innerWidth === document.documentElement.clientWidth) w -= 16;
  var cols = two ? columnsOf(el) : 1, l = two ? [Math.floor((w - 18 * (cols - 1)) / cols) - 38, w - 38] : [w - 38, 0];
  if (Math.abs(l[0] - GR_WIDE[0]) > 9 || !l[1] !== !GR_WIDE[1]) GR_WIDE = l;
  return GR_WIDE;
}
window.addEventListener('resize', function(){
  clearTimeout(GR_RZ);
  GR_RZ = setTimeout(function(){ var l = GR_WIDE; if (inCharts() && GR && !GR.erro && chartWidth() !== l) loadsCharts(); }, 200);
});
// A frase da família, o botão embaixo e, com a conexão de volta, os Gráficos e o Relatório carregam sozinhos
function tryCharts(){ if (GR && GR.erro && !GR_READING && inCharts()) loadsCharts(); }
window.addEventListener('online', tryCharts);
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('[data-tenta]'); if (!b) return;
  var q = b.dataset.tenta;
  if (q === 'graficos'){ GR = null; loadsCharts(); } else if (q === 'diretas') loadsDirect(); else if (q === 'integ') loadsShopee(true);
  else if (q === 'backups') loadsBackups(); else if (q === 'versoes') loadsVersions(); else if (q === 'memoria') loadsMemory(); else { setCOMBERROR(''); loadsFuel(false); }
});
function renderReading(){
  ['gr-body', 'report-body'].forEach(function(id){
    var el = $(id);
    el.classList.toggle('reading', GR_READING && !!GR);
    if (GR_READING) el.setAttribute('aria-busy', 'true'); else el.removeAttribute('aria-busy');
    if (GR_READING && !GR) draw(html`<p class="hint g-waiting">Carregando…</p>`, el);
  });
}
export function blockGr(b, pre, so){  // so: o que sobra sozinho na última linha de dois (na largura toda, com o desenho dela)
  var id = pre + asText(b.id);
  var leg = arr(b.legenda).length ? html`<ul class="g-leg">${b.legenda.map(function(l){ return html`<li><i class="c-${l[0]}"></i>${l[1]}</li>`; })}</ul>` : '';
  var signal = !b.vazio && (b.sinal === 'ruim' || b.sinal === 'bom') ? html`<span class="g-sign s-${b.sinal}">${b.sinal === 'ruim' ? 'Atenção' : 'Bom'}</span>` : '';
  return html`<section class="panel g-block${so ? ' only' : ''}" data-g="${b.id}" aria-labelledby="${id}"><div class="sec-head"><h2 id="${id}"><span class="h-ic" aria-hidden="true">${icGr(b.ic)}</span>${b.titulo}</h2>${signal}</div>${
    b.texto ? html`<p class="g-phrase s-${b.sinal}">${b.texto}</p>` : ''}${
    b.vazio ? html`<p class="g-no-data">${b.vazio}</p>` : html`<div class="g-drawing">${isReady(so && b.svg_cheia || b.svg)}</div>${leg}`}${pre === 'gr-' ? adjustDaysButton(b) : ''}<p
    class="sec-meta g-note">${b.nota}</p></section>`;
}
// os que não têm o que mostrar ficam num cartão só, com o que falta para cada um
export function missingCharts(l){
  return !l.length ? '' : html`<section class="panel g-missing" aria-labelledby="gr-missing-t"><div class="sec-head"><h2 id="gr-missing-t"><span class="h-ic" aria-hidden="true">${icGr('lista')}</span>${l.length > 1 ? 'Os outros gráficos' : 'O outro gráfico'}</h2></div><ul class="rows">${
    l.map(function(b){ return html`<li class="row"><span class="r-name">${b.titulo}<small>${b.vazio}</small></span></li>`; })}</ul></section>`;
}
export function renderCharts(){
  renderReading();
  if (!GR) return;
  // Na Ordem dos cartões, sem os escondidos; no fim, o botão dela
  var seenItems = blocksGr(), shows = cardsToShow('graficos', state).filter(function(id){ return seenItems[id]; }).map(function(id){ return seenItems[id]; })
    .concat(GR.blocos.filter(function(b){ return CARDS.graficos.indexOf(b.id) < 0; }));
  var lacks = shows.filter(function(b){ return b.vazio; }); shows = shows.filter(function(b){ return !b.vazio; });
  var n = shows.length + (hasQuotas() ? 1 : 0), so = n % columnsOf($('gr-body')) === 1 ? n - 1 : -1, quotas = quotasChartHtml(so === shows.length);
  draw([GR.erro ? noResponse(GR.erro, 'graficos')
    : !GR.blocos.length ? html`<p class="hint">Os gráficos aparecem no EconomIA instalado, com as suas compras.</p>` : '',
  shows.map(function(b, i){ return blockGr(b, 'gr-', i === so); }), quotas, missingCharts(lacks), GR.blocos.length && !shows.length && !lacks.length ? ALL_HIDDEN : '', GR.blocos.length ? orderButton('grOrdem', 'graficos') : ''], $('gr-body'));
  renderReport();
  appliesFolds();  // Os cartões abrem e fecham pela seta, e o Abrir tudo no alto
  if (!DRAGGING) renderDialogOrder();  // no meio de um arrastar, a janela espera o soltar
}
/* A Ordem dos cartões do ResolvIA (o _renderOrderSheet), do GerencIA e do InventarIA. O Relatório também, com a dele (os números, cada
   gráfico e os itens), e o Baixar PDF sai igual. CARTOES: os de cada tela na ordem de sempre (o CARTOES do graficos.py); a ordem e os
   escondidos ficam no config.json (<tela>_ordem, <tela>_ocultos), os mesmos em todo aparelho, gravados pelo api/graficos/ordem. As
   contas são as do graficos.py (cartoes_graficos, ordem_graficos, cartoes_a_mostrar, ordem_para_guardar). */
var IC_ORD = {
  grip:desenhoSvg(icons.GRIP_VERTICAL),
  sliders:desenhoSvg(icons.SLIDERS_HORIZONTAL),
  volta:desenhoSvg(icons.ROTATE_CCW)};
export var ALL_HIDDEN = html`<p class="hint order-empty">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>`;
export function orderButton(id, screen){ return html`<button type="button" class="order-end" id="${id}" data-ordem="${screen}">${drawIcon(IC_ORD.sliders, 'b-ic')}Ordem dos cartões</button>`; }
// a ordem guardada primeiro; um cartão que ela não tem (um novo) vai para o fim
function cardsOrder(screen, saves){ return chartsSortOrder(saves, CARDS[screen]); }
// na ordem da casa, sem os escondidos (um novo entra ligado)
export function cardsToShow(screen, c){ var oc = cardsOnly(screen, c[screen + '_ocultos']); return cardsOrder(screen, c[screen + '_ordem']).filter(function(id){ return oc.indexOf(id) < 0; }); }
// a ordem de sempre fica vazia (um cartão novo vai para o lugar dele, não para o fim)
function orderToStore(screen, itemList){ var o = cardsOnly(screen, itemList); return cardsOrder(screen, o).join() === CARDS[screen].join() ? [] : o; }
function blocksGr(){ var o = {}; arr(GR && GR.blocos).forEach(function(b){ o[b.id] = b; }); return o; }
// os que a tela tem agora ({id: {titulo, ic}}): no Relatório, também os números e, com o Mostrar itens, a lista
export function screenCards(screen){
  var o = blocksGr();
  if (screen === 'relatorio'){
    if (arr(GR && GR.compras).length) o.compras = {titulo:'Compras', ic:'lista'};
    if (arr(GR && GR.resumo).length) o.numeros = {titulo:'Resumo', ic:'resumo'};
    if (ui.relItens && arr(GR && GR.itens).length) o.itens = {titulo:'Itens', ic:'lista'};
  }
  return o;
}
// a janela aberta também, com o foco na mesma chave (pelo teclado)
export var GRAPH_IDS = CARDS.graficos, DRAGGING = false;
function renderDialogOrder(){
  if (!DLG || !DLG.ordem) return;
  var f = document.activeElement, k = f && f.getAttribute && f.getAttribute('data-mostrar');
  dialogBody(bodyOrder());
  var n = k && $('window-body').querySelector('[data-mostrar="' + k + '"]');
  if (n) n.focus({preventScroll:true});
}
// A janela: a frase do ResolvIA, uma linha por cartão que a tela tem (o ícone, o nome, a alça e a chave Mostrar; o
// desligado fica apagado) e, no pé, o Voltar à ordem de sempre (na ordem de sempre, desativado), que volta só a ordem.
// Um cartão sem nada para mostrar segue a regra dele (o Combustível sem os Postos não vem do servidor: nem na janela)
function bodyOrder(){
  var screen = ORD_SCREEN, order = cardsOrder(screen, state[screen + '_ordem']), oc = cardsOnly(screen, state[screen + '_ocultos']), seenItems = screenCards(screen);
  var ids = order.filter(function(id){ return seenItems[id]; });
  var rows = chunks(ids.map(function(id){
    var b = seenItems[id], off = oc.indexOf(id) >= 0, name = b.titulo;
    return html`<li class="ord-line${off ? ' ord-off' : ''}" data-cartao="${id}"><span class="h-ic" aria-hidden="true">${icGr(b.ic)}</span><b class="ord-name">${name}</b>${
      ids.length > 1 ? html`<button type="button" class="grip" data-arrasta tabindex="-1" aria-label="Arrastar ${name}" title="Arrastar para mudar a ordem">${drawIcon(IC_ORD.grip)}</button>` : ''}<input
      type="checkbox" class="switch" role="switch" data-mostrar="${id}" aria-label="Mostrar ${name}" .checked=${live(!off)}></li>`;
  }));
  return html`<p class="hint ord-note">${screen === 'relatorio' ? 'A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.' : 'A ordem dos Gráficos e quais cartões aparecem, para todos da casa.'}</p><ol class="ord-list">${rows}</ol><div
    class="row-form window-actions"><button type="button" class="ghost big ord-back" id="ord-back" ?disabled=${order.join() === CARDS[screen].join()}>${drawIcon(IC_ORD.volta)}Voltar à ordem de sempre</button></div>`;
}
var ORD_SCREEN = 'graficos';  // a tela da janela aberta
function openOrder(screen){
  ORD_SCREEN = screen;
  openDialog('Ordem dos cartões', '', '', function(e){
    var sw = e.target.closest('[data-mostrar]');
    if (sw){ showCard(sw.dataset.mostrar, sw.checked); return; }
    if (e.target.closest('#ord-back')) storeOrder('_ordem', []);  // só a ordem: o escondido continua escondido
  });
  DLG.ordem = true;
  dialogBody(bodyOrder());
  draw(drawIcon(IC_ORD.sliders), $('window-ic'));
}
function storeOrder(k, v){ var change = {}; change[ORD_SCREEN + k] = v; changeOrder(change); }
function showCard(id, on){
  var oc = cardsOnly(ORD_SCREEN, state[ORD_SCREEN + '_ocultos']).filter(function(x){ return x !== id; });
  storeOrder('_ocultos', on ? oc : oc.concat(id));
}
function releaseCard(id, to){ storeOrder('_ordem', orderToStore(ORD_SCREEN, moveChart(cardsOrder(ORD_SCREEN, state[ORD_SCREEN + '_ordem']), id, to))); }
// muda na hora (a tela e a janela) e grava em fila; com erro, volta e avisa. Fora do add-on, fica no aparelho
var ORD_QUEUE = Promise.resolve();
function changeOrder(change){
  var before = {};
  Object.keys(change).forEach(function(k){ before[k] = state[k]; state[k] = change[k]; });
  renderCharts();
  if (MODE !== 'addon'){ writeLocal(KEY, state); return; }
  ORD_QUEUE = ORD_QUEUE.then(function(){
    return sendJson('api/graficos/ordem', change, 'Não consegui salvar. Tente de novo.', {headers:{'X-Pagina':PAGE}})
      .then(function(j){ if (j && j.rev) writtenElsewhere(backup(change), j.rev); })
      .catch(function(e){
        Object.keys(change).forEach(function(k){ if (state[k] === change[k]) state[k] = before[k]; });
        renderCharts(); toast(errorMsg(e));
      });
  });
}
document.addEventListener('click', function(e){ var b = e.target.closest && e.target.closest('[data-ordem]'); if (b) openOrder(b.dataset.ordem); });
onGrabHandle(function(ev, grip){
  var rows = siblingRows(grip.closest('[data-cartao]'), '[data-cartao]'), dlg = $('window-body');
  DRAGGING = moveRow(ev, grip, rows, function(src, to){ releaseCard(rows[src].dataset.cartao, rows[to].dataset.cartao); },
    {rola:dlg, pe:dlg.querySelector('.window-actions'), fim:function(changed){ DRAGGING = false; if (!changed) renderDialogOrder(); }});  // o que chegou no meio do arrastar
});
