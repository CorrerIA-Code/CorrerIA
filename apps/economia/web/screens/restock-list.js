/* A tela Reposição: tudo o que volta, do que acaba antes para o que acaba depois. O que está na hora vem primeiro, com Pôr na lista e Já tenho. */
import { appliesFolds } from "../components/folds.js";
import { IC_PICK, cloneIcon } from "../components/icons.js";
import { renderSel } from "../components/selection.js";
import { bIc } from "../components/title-icons.js";
import { openPhotoLb } from "../components/window.js";
import { $, paintLater } from "../core/boot.js";
import { save } from "../core/save.js";
import { DEPARTMENTS, state, ui } from "../core/state.js";
import { brDate, todayISO } from "../helpers/format.js";
import { departmentOf } from "../helpers/price-math.js";
import { isEnding, restockEnd } from "../helpers/running-out.js";
import * as icons from "../shared/icon-set.js";
import { chunks, desenhoSvg, draw, html, keyedRow, keyedRows } from "../shared/lit.js";
import { foldTxt, hasAll } from "./ai-memory.js";
import { freeChip, freeOf } from "./benefits.js";
import { CHECK, SELL, closedTop, icAg } from "./list.js";
import { openRepeat } from "./restock-form.js";
import { everyOf, houseRhythm, suggestions } from "./restock-rhythm.js";
import { RESTOCK_APP, RESTOCK_PHOTO_FAILED, RESTOCK_Q, inSelList, putOrRemove, renderRestock, restockEveryTxt, restockNowTxt, restockOf, restockPhotoOf, restockPhotos, restockSince, restockUpcoming, restockWhen } from "./restock.js";
import { askHowLong } from "./to-restock.js";

// Sem escolha: no celular, o que está na hora e o depois; no computador, uma tabela só
var GROUP_BY = [['quando', 'Quando repor', 'clock'], ['categoria', 'Categoria', 'tag'], ['origem', 'De onde veio', 'layers'], ['nenhum', 'Nenhum', 'list']];
function groupBy(){ var v = ui.repAgrupar; return GROUP_BY.some(function(o){ return o[0] === v; }) ? v : window.innerWidth >= 1000 ? 'nenhum' : 'quando'; }
function groupOf(r, how){
  if (how === 'categoria'){ var st = departmentOf(r.nome) || (r.origem === 'cronologia' ? 'farmacias' : ''); return st ? [st, DEPARTMENTS[st]] : ['outros', 'Sem categoria']; }
  if (how === 'origem') return r.origem ? [r.origem, RESTOCK_APP[r.origem]] : ['voce', 'Você'];
  return isDue(r) ? ['hora', 'Está na hora'] : ['depois', 'Depois'];
}
var GROUP_IC = {mercados:IC_PICK.mercados, farmacias:IC_PICK.farmacias, petshops:IC_PICK.petshops, outros:'tag', hora:'clock', voce:desenhoSvg(icons.USER), cronologia:IC_PICK.farmacias, inventario:desenhoSvg(icons.BOX)};
var GROUP_ORDER = {mercados:1, farmacias:2, petshops:3, outros:9, hora:1, depois:2, voce:1, cronologia:2, inventario:3};
function isDue(r){ return isEnding(restockEnd(r)); }
function renderRestockGroups(){
  var el = $('restock-grouping'), cur = groupBy(), shut = closedTop('repAgruparFechado'), name = GROUP_BY.filter(function(o){ return o[0] === cur; })[0][1];
  el.className = 'grouping' + (shut ? ' is-closed' : '');
  draw(html`<button type="button" class="grouping-l" id="restock-grouping-l" tabindex="-1" data-rep-agrupar-dobra aria-expanded="${!shut}">${icAg('layers')}<span>Agrupar por</span>${shut ? html`<span class="grouping-val">· ${name}</span>` : ''}</button>${
    shut ? '' : html`<div class="seg grouping-seg" role="group" aria-labelledby="restock-grouping-l" data-n="${GROUP_BY.length}" style="--n:${GROUP_BY.length}">${GROUP_BY.map(function(o){
      return html`<button type="button" data-rep-agrupar="${o[0]}" aria-pressed="${o[0] === cur}">${icAg(o[2])}<span>${o[1]}</span></button>`;
    })}</div>`}`, el);
}
function photo(r, photos, opens){
  var ft = restockPhotoOf(r, photos), src = 'api/reposicao/foto?id=' + encodeURIComponent(ft);
  if (!ft) return '';
  return opens ? html`<img class="restock-photo" src="${src}" alt="" width="56" height="56" loading="lazy" decoding="async" data-ver-foto="${src}" data-ver-tit="${r.nome}" data-foto="${ft}">`
    : html`<img class="restock-photo" src="${src}" alt="" width="56" height="56" loading="lazy" decoding="async" data-foto="${ft}">`;
}
function restockName(r){ return html`<b>${r.nome}${r.origem ? html`<span class="restock-from">${RESTOCK_APP[r.origem]}</span>` : ''}${freeChip(freeOf(r.nome))}</b>`; }
var IC_HOME = html`<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.HOUSE)}</svg>`;
var ARROW = html`<svg class="restock-go" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg>`;
function restockSelRow(r, photos){
  var on = !!SELL.sel[r.id];
  return keyedRow(r.id, html`<li class="hist-row restock-sel${on ? ' on' : ''}"><button type="button" class="restock-selb" data-selrep="${r.id}" aria-pressed="${on}"><span
    class="sel-brand" aria-hidden="true">${CHECK}</span>${photo(r, photos)}<span class="hist-add">${restockName(r)}<small>${restockEveryTxt(r)} · ${restockWhen(r)}</small></span></button></li>`);
}
// Uma linha serve aos dois: no celular, o nome, a conta e, na hora, os dois botões; no computador, as colunas Última vez, A cada, Próxima e Pôr na lista
function restockRow(r, photos){
  var due = isDue(r), on = inSelList(r.nome);
  return keyedRow(r.id, html`<li class="restock-row${due ? ' due' : ''}">${photo(r, photos, true)}<button type="button" class="hist-add" data-rep="${r.id}" aria-label="Editar ${r.nome}">${restockName(r)}<small
    class="restock-phone">${restockEveryTxt(r)} · ${due ? html`<b>${restockNowTxt(r)}</b>` : restockWhen(r)}</small></button><span class="restock-col num">${brDate(restockSince(r))}</span><span class="restock-col">${everyOf(r)}</span><span
    class="restock-col restock-next">${due ? bIc('clock') : ''}${due ? restockNowTxt(r) : restockWhen(r)}</span>${due ? '' : ARROW}<div class="row-form restock-do">${
    on ? html`<span class="restock-on">${bIc('check')}Na lista</span>` : html`<button type="button" class="ghost big" data-restock-put="${r.nome}">${bIc('plus')}Pôr na lista</button>`}<button type="button" class="ghost big restock-have" data-restock-have="${r.nome}">${
    IC_HOME}Já tenho</button></div></li>`);
}
var HEAD = html`<li class="restock-row restock-head" aria-hidden="true"><span>Item</span><span>Última vez</span><span>A cada</span><span>Próxima</span><span></span></li>`;
function table(rows, photos){ return html`<ul class="restock-rows">${HEAD}${keyedRows(rows.map(function(r){ return restockRow(r, photos); }))}</ul>`; }
function card(id, name, n, body, k){
  return html`<section class="panel restock-grp" aria-labelledby="${id}"><div class="sec-head"><h2 id="${id}"><span class="h-ic" aria-hidden="true">${GROUP_IC[k] ? icAg(GROUP_IC[k]) : cloneIcon($('menu-restock').querySelector('.h-ic'))}</span>${name}${
    n != null ? html`<span class="sec-n">${n}</span>` : ''}</h2></div>${body}</section>`;
}
// O que a casa compra sempre e ainda não está na Reposição, com os dias já calculados
function suggested(list){
  return html`<ul class="restock-rows">${list.map(function(x){
    return html`<li class="restock-row restock-idea"><span class="hist-add"><b>${x.nome}</b><small>A cada ${x.dias} ${x.dias > 1 ? 'dias' : 'dia'}, pelas últimas compras</small></span><button
      type="button" class="ghost big" data-restock-take="${x.nome}" aria-label="Pôr ${x.nome} na reposição">${bIc('plus')}Pôr</button></li>`; })}</ul>`;
}
export function renderRestockList(){
  var all = state.reposicao.toSorted(function(a, b){ return restockUpcoming(a).localeCompare(restockUpcoming(b)) || a.nome.localeCompare(b.nome, 'pt-BR'); });
  var q = foldTxt(RESTOCK_Q), how = groupBy(), photos = restockPhotos(), sel = !!(SELL && SELL.rep);
  var seen = all.filter(function(r){ return !q || hasAll(foldTxt(r.nome + ' ' + (r.origem ? RESTOCK_APP[r.origem] : '')), q); });
  var ideas = sel ? [] : suggestions().filter(function(x){ return !q || hasAll(foldTxt(x.nome), q); });
  if (sel){  // Só o que está à vista fica marcado
    SELL.vis = seen.map(function(r){ return r.id; });
    Object.keys(SELL.sel).forEach(function(k){ if (SELL.vis.indexOf(k) < 0) delete SELL.sel[k]; });
  }
  var body = function(rows){ return sel ? html`<ul class="rep-items">${keyedRows(rows.map(function(r){ return restockSelRow(r, photos); }))}</ul>` : table(rows, photos); };
  var parts = [];
  if (!all.length) parts.push(card('h-rep', 'Itens da reposição', null, html`<p class="sec-meta">O que você compra de tempos em tempos. Na hora de comprar, o item aparece no Agora.</p>`));
  else if (how === 'nenhum'){ if (seen.length) parts.push(card('h-rep', 'Itens da reposição', seen.length, body(seen))); }
  else {
    var groups = {};
    seen.forEach(function(r){ var g = groupOf(r, how); (groups[g[0]] = groups[g[0]] || {nome:g[1], itens:[]}).itens.push(r); });
    Object.keys(groups).sort(function(a, b){ return GROUP_ORDER[a] - GROUP_ORDER[b]; }).forEach(function(k){
      parts.push(card('h-restock-group-' + how + '-' + k, groups[k].nome, groups[k].itens.length, body(groups[k].itens), k));
    });
  }
  if (ideas.length) parts.push(card('h-restock-ideas', 'Pelo que vocês já compraram', ideas.length, suggested(ideas), 'ideas'));
  draw(chunks(parts), $('restock-items'));
  $('restock-line').hidden = !all.length; $('restock-upper').hidden = !all.length;
  $('restock-nothing').hidden = !all.length || seen.length > 0 || ideas.length > 0;
  $('restock-bar').hidden = !all.length || sel;
  $('restock-n').textContent = (q && seen.length !== all.length ? seen.length + ' de ' + all.length : all.length) + (all.length === 1 ? ' item' : ' itens');
  if (sel) renderSel();
  if (all.length) renderRestockGroups();
  appliesFolds();
}
/* O Pôr da sugestão: a reposição nasce no ritmo da casa, contando da última compra */
export function takeSuggestion(name){
  var x = suggestions().filter(function(y){ return y.nome === name; })[0]; if (!x) return;
  var r = {id:'r' + Math.random().toString(36).slice(2, 10), nome:x.nome, item:x.nome, cada:x.dias, unidade:'dia', desde:x.desde || todayISO(), ritmo:true};
  houseRhythm(r);
  state.reposicao.push(r);
  save('"' + r.nome + '" volta a cada ' + r.cada + (r.cada > 1 ? ' dias' : ' dia')); renderRestock();
}
$('restock-items').addEventListener('error', function(e){
  var im = e.target;
  if (im && im.classList && im.classList.contains('restock-photo')){ RESTOCK_PHOTO_FAILED[im.dataset.foto] = true; paintLater(renderRestock); }
}, true);
$('restock-items').addEventListener('click', function(e){
  var find = function(s){ return e.target.closest(s); }, mark = find('[data-selrep]');
  if (mark && SELL && SELL.rep){  // No Selecionar, o toque marca ou desmarca
    if (SELL.sel[mark.dataset.selrep]) delete SELL.sel[mark.dataset.selrep]; else SELL.sel[mark.dataset.selrep] = true;
    renderRestock(); return;
  }
  var see = find('[data-ver-foto]'), put = find('[data-restock-put]'), have = find('[data-restock-have]'), take = find('[data-restock-take]'), open = find('[data-rep]');
  if (see && !(SELL && SELL.rep)) openPhotoLb(see.dataset.verFoto, see.dataset.verTit || '');
  else if (put) putOrRemove(put.dataset.restockPut);
  else if (have) askHowLong(have.dataset.restockHave);
  else if (take) takeSuggestion(take.dataset.restockTake);
  else if (open && restockOf(open.dataset.rep)) openRepeat(restockOf(open.dataset.rep));
});
window.matchMedia('(min-width:1000px)').addEventListener('change', function(){ if (state && !ui.repAgrupar) renderRestock(); });
