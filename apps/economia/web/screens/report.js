/* O Relatório. */
import { openTrip } from "./past-purchases.js";
import { bIc } from "../components/title-icons.js";
import { dayInWords } from "../helpers/last-paid.js";
import { APP_ICON } from "../components/nav.js";
import { arr, brl, $ } from "../core/boot.js";
import { DATA } from "../core/save.js";
import { CARDS, state, ui } from "../core/state.js";
import { cssColor, saveUI } from "../core/theme.js";
import { brDate, todayISO } from "../helpers/format.js";
import { draw, html, chunks } from "../shared/lit.js";
import { svgOver } from "./about.js";
import { GR, ALL_HIDDEN, blockGr, orderButton, cardsToShow, screenCards, icGr } from "./charts.js";
import { noResponse } from "./fuel.js";
import { closedTop } from "./list.js";

// o Relatório: o Baixar PDF (feito pelo servidor: o app do Home Assistant não imprime) e o Mostrar itens em cima; embaixo, o cartão do app, os
// números, os mesmos gráficos e, com o Mostrar itens (desligado de início; o aparelho guarda), a lista. Na Ordem dos cartões dele, sem os
// escondidos, com o botão no fim (o cabeçalho e a marca não mudam de lugar)
export function renderReport(){
  var it = !!ui.relItens;
  $('report-items').checked = it;
  var shut = closedTop('relFiltrosFechado');
  $('report-filters').classList.toggle('is-closed', shut);
  $('report-filters-l').setAttribute('aria-expanded', String(!shut));
  $('report-filters-body').hidden = shut;
  $('report-filters-val').hidden = !shut;
  $('report-filters-val').textContent = '· ' + (it ? 'Com os itens' : 'Sem os itens');
  var pdf = 'api/relatorio.pdf?itens=' + (it ? 1 : 0) + '&cor=' + encodeURIComponent(cssColor('--accent')) + '&tinta=' + encodeURIComponent(cssColor('--accent-ink'));  // A cheia e a da letra (a que se lê no papel)
  putPdf(DATA.nao_abriu ? '' : pdf);  // Sem os dados, não há o que baixar (como o Exportar)
  if (!GR) return;
  if (GR.erro){ draw(noResponse(GR.erro, 'graficos'), $('report-body')); return; }
  var n = arr(GR.itens).length, d = GR.em || todayISO();
  var hdr = html`<header class="report-header"><span class="report-ic">${APP_ICON}</span><div><p class="report-app">Econom<span>IA</span> <small>· compras</small></p><h2
    class="report-heading">Relatório</h2><p class="report-meta">${n}${n === 1 ? ' item' : ' itens'} na lista · ${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}</p></div></header>`;
  var nums = arr(GR.resumo).length ? html`<div class="g-nums">${GR.resumo.map(function(x){ return html`<div class="fact g-num s-${x.sinal}"><span class="fact-ic" aria-hidden="true">${icGr(x.ic)}</span><span class="k">${x.nome}</span><b class="v">${x.valor}</b>${x.sub ? html`<span class="s">${x.sub}</span>` : ''}</div>`; })}</div>` : '';
  var itemList = it && n ? html`<section class="panel" aria-labelledby="rel-h-itens"><div class="sec-head"><h2 id="rel-h-itens"><span class="h-ic" aria-hidden="true">${icGr('lista')}</span>Itens</h2></div><ul class="report-list">${
    GR.itens.map(function(x){ return html`<li><span>${x.produto}</span><span class="m">${x.loja || '—'}${x.visto ? html`<small class="i-watched">visto em ${brDate(x.visto)}</small>` : ''}</span><b>${x.preco != null ? brl.format(x.preco) : 'sem preço'}</b></li>`; })}</ul></section>` : '';
  var brand = html`<footer class="report-brand"><span class="report-bolt" aria-hidden="true">${svgOver('zap')}</span><b>Correr<span>IA</span> Code</b><small>desenvolvimento de softwares</small></footer>`;
  var has = screenCards('relatorio'), gap = cardsToShow('relatorio', state).filter(function(id){ return has[id] && !has[id].vazio; }).map(function(id){ return id === 'compras' ? tripsCard() : id === 'numeros' ? nums : id === 'itens' ? itemList : has[id]; })
    .concat(GR.blocos.filter(function(b){ return CARDS.relatorio.indexOf(b.id) < 0 && !b.vazio; }));
  // no computador, os gráficos são dois por linha: o que sobra sozinho antes de um cartão da largura toda (ou no fim) ocupa a linha
  var isBlock = function(b){ return !!b.id; }, side = 0, body = chunks(gap.map(function(b, i){
    if (!isBlock(b)){ side = 0; return b; }
    side++;
    return blockGr(b, 'rel-', side % 2 === 1 && (i === gap.length - 1 || !isBlock(gap[i + 1])));
  }));
  var someOne = Object.keys(has).length;
  if (someOne && !gap.length) putPdf('');  // Nem com todos os cartões escondidos (como no ResolvIA e no OdisseIA)
  draw([hdr, body, someOne && !gap.length ? ALL_HIDDEN : '', brand, someOne ? orderButton('relOrdem', 'relatorio') : ''], $('report-body'));
}
// as compras do período, a mais nova primeiro; o toque abre o que veio nela
var TRIPS_ALL = false, SOME_TRIPS = 8;
function tripsCard(){
  var l = arr(GR.compras), left = TRIPS_ALL ? 0 : l.length - SOME_TRIPS;
  return html`<section class="panel" aria-labelledby="rel-h-compras"><div class="sec-head"><h2 id="rel-h-compras"><span class="h-ic" aria-hidden="true">${icGr('lista')}</span>Compras</h2><p class="sec-meta">${
    l.length === 1 ? '1 compra' : l.length + ' compras'} nos últimos 12 meses</p></div><ul class="refuels">${l.slice(0, l.length - Math.max(left, 0)).map(function(t, i){
      return html`<li><button type="button" data-report-trip="${i}"><span class="fuel-p"><b>${[dayInWords(t.dia), t.loja].filter(Boolean).join(' · ')}</b><span>${t.itens.join(', ') || 'Só o total'}</span></span><b class="fuel-v num">${t.total ? brl.format(t.total) : 'sem preço'}</b></button></li>`; })}</ul>${
    left > 0 ? html`<button type="button" class="ghost big" id="report-trips-all">${bIc('plus')}Ver todas (${l.length})</button>` : ''}</section>`;
}
$('report-body').addEventListener('click', function(e){
  if (e.target.closest('#report-trips-all')){ TRIPS_ALL = true; renderReport(); return; }
  var b = e.target.closest('[data-report-trip]'), t = b && GR.compras[Number(b.dataset.reportTrip)]; if (!t || !t.itens.length) return;
  openTrip({dia:t.dia, loja:t.loja, total:t.total, itens:t.itens.map(function(n){ return {produto:n}; })});
});
// sem endereço, o botão desligado no lugar do link
function putPdf(href){
  var el = $('report-pdf');
  if (!href === (el.tagName === 'A')){
    var n = document.createElement(href ? 'a' : 'button');
    n.className = el.className; n.id = el.id; n.append(...el.childNodes);
    if (href) n.setAttribute('download', ''); else { n.type = 'button'; n.disabled = true; }
    el.replaceWith(n); el = n;
  }
  if (href) el.href = href;
}
$('report-filters-l').addEventListener('click', function(){ ui.relFiltrosFechado = !closedTop('relFiltrosFechado'); saveUI(); renderReport(); });
$('report-items').addEventListener('change', function(){ ui.relItens = this.checked; saveUI(); renderReport(); });
