/* O cartão Para repor do Agora: o que está acabando, pela Reposição e pelo InventarIA, e ainda falta pôr na lista. O que já está nela vira uma linha. */
import { awayTxt } from "./away.js";
import { awayNow } from "../helpers/away.js";
import { lookAheadDay } from "../helpers/next-trip.js";
import { consOf, restockUpcoming, RESTOCK_KEPT } from "../helpers/restock-days.js";
import { drawIcon, IC_HOME } from "../components/icons.js";
import { bIc } from "../components/title-icons.js";
import { renderSide } from "../components/nav.js";
import { closeDialog, openDialog } from "../components/window.js";
import { paintLater, $ } from "../core/boot.js";
import { save } from "../core/save.js";
import { MODE, state } from "../core/state.js";
import { brDate, daysUntil, todayISO, total, joinWithAnd } from "../helpers/format.js";
import { goInHA } from "../shared/go-to-panel.js";
import * as icons from "../shared/icon-set.js";
import { chunks, draw, html, live } from "../shared/lit.js";
import { freeRow } from "./benefits.js";
import { renderHist } from "./history.js";
import { renderList } from "./list.js";
import { renderScreenOffers } from "./offers.js";
import { RESTOCK_PHOTO_FAILED, inSelList, invRunningOut, putAll, putOrRemove, renderRestock, restartRestock, restockInNowList, restockNowTxt, restockOf, restockOfDays, restockPhotoOf, restockPhotos, restockWhenTxt } from "./restock.js";

var ON_LIST_OPEN = false;
var IC_MINUS = drawIcon(icons.MINUS, 'b-ic'), IC_MORE = drawIcon(icons.CHEVRON_RIGHT, 'on-list-arrow');
function runsOutTxt(until){
  var n = daysUntil(until);
  return n < 0 ? 'Acabou em ' + brDate(until) : n === 0 ? 'Acaba hoje' : n === 1 ? 'Acaba amanhã' : 'Acaba em ' + brDate(until);
}
// A ficha do consumível no InventarIA, pelo painel do Home Assistant; fora dele, sem o toque
function inventoryCard(c){
  var panel = MODE === 'addon' && RESTOCK_KEPT.all && RESTOCK_KEPT.all.inventario && /^\/app\/[a-z0-9_]{3,80}$/.test(String(RESTOCK_KEPT.all.inventario.painel || '')) ? RESTOCK_KEPT.all.inventario.painel : '';
  return panel && c && c.id ? panel + '/i/' + encodeURIComponent(c.id) : '';
}
/* Os itens do cartão, o mais atrasado primeiro: {nome, quando, txt, foto, ficha, rep: o id da Reposição, ou vazio no que só o InventarIA conhece} */
export function toRestock(){
  if (awayNow()) return [];
  var turn = restockInNowList(), photos = restockPhotos();
  return turn.map(function(r){ return {nome:r.nome, quando:restockUpcoming(r), txt:restockNowTxt(r), foto:restockPhotoOf(r, photos), ficha:'', rep:r.id}; })
    .concat(invRunningOut(turn).map(function(c){ return {nome:c.nome, quando:c.dura_ate, txt:runsOutTxt(c.dura_ate), foto:c.foto && !RESTOCK_PHOTO_FAILED[c.foto] ? String(c.foto) : '', ficha:inventoryCard(c), rep:''}; }))
    .sort(function(a, b){ return a.quando.localeCompare(b.quando) || a.nome.localeCompare(b.nome, 'pt-BR'); });
}
function rowHead(x){
  var inside = html`${x.foto ? html`<img class="restock-photo" src="api/reposicao/foto?id=${encodeURIComponent(x.foto)}" alt="" width="56" height="56" loading="lazy" decoding="async" data-foto="${x.foto}">` : ''}<span
    class="restock-txt"><b>${x.nome}</b><small>${x.txt}</small></span>`;
  return x.ficha ? html`<a class="restock-ln" href="${x.ficha}" target="_top" title="Abrir no InventarIA">${inside}</a>` : html`<div class="restock-ln">${inside}</div>`;
}
function row(x, onList){
  return html`<li class="restock-turn">${rowHead(x)}${onList ? '' : freeRow(x.nome)}<div class="row-form"><button type="button" class="ghost big" data-turn-put="${x.nome}" aria-pressed="${onList}">${
    onList ? IC_MINUS : bIc('plus')}${onList ? 'Tirar da lista' : 'Pôr na lista'}</button><button type="button" class="ghost big" data-turn-have="${x.nome}">${IC_HOME}Já tenho</button></div></li>`;
}
export function renderToRestock(){
  if (!$('repAgora')) return;
  var all = toRestock(), missing = all.filter(function(x){ return !inSelList(x.nome); }), onList = all.filter(function(x){ return inSelList(x.nome); });
  $('repAgora').hidden = !all.length && !awayNow();
  $('restock-now-n').hidden = !missing.length;
  $('restock-now-n').textContent = missing.length + (missing.length > 1 ? ' itens' : ' item');
  draw(chunks(missing.map(function(x){ return row(x, false); })), $('restock-now-list'));
  draw(onList.length ? html`<details class="on-list" ?open=${live(ON_LIST_OPEN)}><summary>${bIc('check')}<span><b>${(missing.length ? '' : onList.length > 1 ? 'Os ' : 'O ') + onList.length + (onList.length > 1 ? ' já estão na lista' : ' já está na lista')}</b><small>${
    joinWithAnd(onList.map(function(x){ return x.nome; }))}.</small></span>${IC_MORE}</summary><ul class="rep-items">${onList.map(function(x){ return row(x, true); })}</ul></details>` : '', $('restock-on-list'));
  $('restock-now-all').hidden = missing.length < 2;
  $('restock-now-until').hidden = !lookAheadDay() && !awayNow(); $('restock-now-until').textContent = awayNow() ? awayTxt() : lookAheadDay() ? 'Com o que acaba antes da compra de ' + brDate(lookAheadDay()) + '.' : '';
}
var HAVE = [['semana', 7, 'Mais uma semana', 'calendar'], ['mes', 30, 'Mais um mês', 'calendar'], ['cheio', 0, 'Está cheio', 'check']];
/* O Já tenho: por mais quanto tempo? O tempo conta a partir de hoje; Está cheio recomeça o intervalo inteiro */
export function askHowLong(name){
  openDialog('Já tenho: por mais quanto tempo?', 'menu-restock', html`<div class="window-form"><p class="hint">${name}</p><div class="have-answers">${HAVE.map(function(h){
    return html`<button type="button" class="ghost big" data-have="${h[0]}">${bIc(h[3])}${h[2]}</button>`; })}</div></div>`, function(e){
    var b = e.target.closest('[data-have]'); if (!b) return;
    var days = HAVE.filter(function(h){ return h[0] === b.dataset.have; })[0][1];
    closeDialog(); stillHave(name, days);
  });
}
// days: por mais quantos dias; 0 recomeça o intervalo. O que só o InventarIA conhecia ganha uma linha na Reposição, com a duração de lá
export function stillHave(name, days){
  var x = toRestock().filter(function(y){ return y.nome === name; })[0], r = x && x.rep ? restockOf(x.rep) : null, c;
  if (!x) return;
  if (!r){
    c = consOf(name); var every = restockOfDays(c && c.dias > 0 ? Math.round(Number(c.dias)) : 30);
    r = {id:'r' + Math.random().toString(36).slice(2, 10), nome:name, cada:every[0], unidade:every[1], desde:todayISO(), origem:'inventario'};
    state.reposicao.push(r);
  }
  if (days) r.adiado = total(todayISO(), days); else restartRestock(r, todayISO());
  save('"' + r.nome + '" volta ' + restockWhenTxt(r));
  renderList(); renderScreenOffers(); renderHist(); renderSide(); renderRestock();
}
$('repAgora').addEventListener('click', function(e){
  var link = e.target.closest('a.restock-ln'), put = e.target.closest('[data-turn-put]'), have = e.target.closest('[data-turn-have]');
  if (link){ if (!e.ctrlKey && !e.metaKey && !e.shiftKey && goInHA(link.getAttribute('href'))) e.preventDefault(); return; }
  if (put) putOrRemove(put.dataset.turnPut);
  if (have) askHowLong(have.dataset.turnHave);
});
$('repAgora').addEventListener('toggle', function(e){ if (e.target.matches('.on-list')) ON_LIST_OPEN = e.target.open; }, true);
$('restock-now-all').addEventListener('click', function(){ putAll(toRestock().map(function(x){ return x.nome; })); });
$('repAgora').addEventListener('error', function(e){  // a foto que não veio sai, como na Reposição
  var im = e.target;
  if (im && im.classList && im.classList.contains('restock-photo')){ RESTOCK_PHOTO_FAILED[im.dataset.foto] = true; paintLater(renderRestock); }
}, true);
