/* Quanto pagou. */
import { errorMsg, read, toast } from "../api/server.js";
import { icPick } from "../components/icons.js";
import { sugClosing } from "../components/suggestions.js";
import { T_IC, bIc } from "../components/title-icons.js";
import { DLG, openDialog, closeDialog, photoJn } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { isTracking } from "../core/save.js";
import { G, STORE, MODE, writeLocal, readLocal } from "../core/state.js";
import { cuts, todayISO, norm } from "../helpers/format.js";
import { activeCategory } from "../helpers/offers.js";
import { choiceOf, costOf, inSector, pricesOf, departmentOf } from "../helpers/price-math.js";
import { draw, html, travar, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { qtyOf, timesOf } from "./compare.js";
import { IC_PAID, KEY_PAID, PAID, PAID_DONE, PAID_GOES, readBrl, showUndo, paidT, setPAID, setPAIDDONE, setPAIDGOING, setPaidT } from "./list.js";
import { storeDist } from "./route.js";
import { NAME } from "../shared/text-sizes.js";

function brlTxt(v){ return v ? Number(v).toFixed(2).replace('.', ',') : ''; }
// as lojas da janela: as do começo (as que têm o preço) e as mais perto, sem repetir o nome; até 7, mais o Outra
export function paidStores(beginning, ok){
  var seenItems = {}, near = Object.keys(STORE).filter(function(id){ return G[id] && G[id].cat !== 'online' && activeCategory(id) && isTracking(id) && ok(id); })
    .sort(function(a, b){ return storeDist(a) - storeDist(b); });
  return beginning.concat(near).filter(function(id){
    var k = G[id] ? norm(G[id].nome) : '';
    if (!k || seenItems[k]) return false;
    seenItems[k] = true; return true;
  }).slice(0, 7);
}
// de um item: o preço de cada um na loja escolhida (ou na mais barata), e o de cada outra loja, para quando ela troca
export function itemPaid(it){
  var ps = pricesOf(it.produto, qtyOf(it)), es = choiceOf(it, ps), priceValues = {}, n = timesOf(it, es), store = es ? es.y.id : ps.length ? ps[0].id : '';
  // O Preço de cada um leva a parte dele do frete, que é um só no pedido
  ps.concat(es ? [es.y] : []).forEach(function(y){ priceValues[y.id] = Math.round(costOf(y, n) / n * 100) / 100; });
  return {nome:it.produto, itens:[{produto:it.produto, qtd:n}], n:n, precos:priceValues, loja:store, data:todayISO(), msg:'Comprado: ' + it.produto,
    lojas:paidStores((store ? [store] : []).concat(ps.map(function(y){ return y.id; })), inSector(departmentOf(it.produto)))};
}
export function morePaid(c){
  return MODE === 'addon' ? {rot:'Quanto pagou?', ic:html`<svg class="toast-ic" viewBox="0 0 24 24" aria-hidden="true">${IC_PAID}</svg>`, faz:function(){ openPaid(c); }} : null;
}
// c: {nome, itens:[{produto, qtd, preco?}], data, lojas, loja, msg} e, de um item, n e precos; de uma compra de vários, total
function openPaid(c){
  setPAID(c); c.mexeu = false;
  var purchase = c.total != null, v = purchase ? c.total : c.precos[c.loja], noStore = !c.lojas.length, ic = function(d){ return html`<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`; };
  openDialog('Quanto pagou?', '', html`<form class="window-form" id="paid-form" novalidate><p class="hint">${c.nome}</p><div
    class="window-field"><label class="window-heading" for="paid-price">${ic(T_IC.tag)}${purchase ? 'Total' : c.n > 1 ? 'Preço de cada um' : 'Preço'}</label><div
    class="brl"><input class="field num" id="paid-price" type="text" inputmode="decimal" maxlength="12" autocomplete="off" enterkeyhint="done" aria-required="true" placeholder="0,00" .value=${valorVivo(brlTxt(v))}></div><p
    class="hint num" id="paid-times" aria-live="polite" hidden></p></div><div
    class="window-field">${noStore ? html`<label for="paid-other" class="window-heading">${ic(T_IC.store)}Loja</label>` : html`<span class="window-heading">${ic(T_IC.store)}Loja</span>`}<input
    type="hidden" id="paid-store" value="${c.loja || ''}">${
    noStore ? '' : html`<div class="seg choices" id="paid-stores" role="group" aria-label="Loja">${c.lojas.map(function(id){
        return html`<button type="button" data-ploja="${id}" aria-pressed="${id === c.loja}">${icPick(T_IC.store)}<span>${G[id].nome}</span></button>`;
      })}<button type="button" data-ploja="" aria-pressed="false">${icPick(T_IC.edit)}<span>Outra</span></button></div>`}<input
    class="field" id="paid-other" data-sug="pagoLojas" maxlength="${NAME}" autocomplete="off" aria-label="Nome da loja" placeholder="Ex.: Mercado Sol, Atacado Estrela" ?hidden=${!noStore}></div><p
    class="hint err" id="paid-error" role="alert" hidden></p><div
    class="row-form window-actions"><button type="submit" class="btn" id="paid-save">${bIc('check')}Salvar</button></div></form>`, paidClick);
  draw(ic(IC_PAID), $('window-ic'));
  renderPaidTimes();
  DLG.foto = photoJn(); DLG.salvar = savePaid;
  // fechada sem salvar, o aviso da compra volta, com o Desfazer
  DLG.aoFechar = function(){ sugClosing(); if (PAID === c){ setPAID(null); showUndo(c.msg, morePaid(c)); } };
}
function renderPaidTimes(){
  var c = PAID, el = $('paid-times'), v = c && c.n > 1 ? readBrl($('paid-price').value) : 0;
  el.hidden = !v; el.textContent = v ? c.n + ' unidades: ' + brl.format(v * c.n) : '';
}
function paidClick(e){
  var b = e.target.closest('[data-ploja]'); if (!b || !PAID) return;
  [].forEach.call($('paid-stores').children, function(x){ x.setAttribute('aria-pressed', String(x === b)); });
  var id = b.dataset.ploja;
  $('paid-store').value = id || 'outra'; $('paid-other').hidden = !!id;
  if (PAID.precos && !PAID.mexeu) $('paid-price').value = brlTxt(PAID.precos[id]);  // o preço acompanha a loja até a pessoa escrever o dela
  renderPaidTimes();
}
$('window-body').addEventListener('input', function(e){
  if (!PAID || e.target.id !== 'paid-price') return;
  PAID.mexeu = true; $('paid-error').hidden = true; renderPaidTimes();
});
$('window-body').addEventListener('submit', function(e){ if (e.target.id === 'paid-form'){ e.preventDefault(); savePaid(); } });
function savePaid(){
  var c = PAID, v = readBrl($('paid-price').value), id = $('paid-store').value, another = !$('paid-other').hidden, bt = $('paid-save');
  var error = function(t){ $('paid-error').textContent = t; $('paid-error').hidden = !t; };
  if (!c || bt.disabled) return;
  error('');
  if (!v){ error('Escreva quanto pagou, em reais.'); refuse($('paid-price')); return; }
  var store = another ? cuts($('paid-other').value.replace(/\s+/g, ' ').trim(), NAME) : G[id] ? G[id].nome : '';
  if (another && $('paid-stores') && !store){ error('Escreva o nome da loja.'); refuse($('paid-other')); return; }
  var purchase = c.total != null, isEqual = purchase && Math.abs(v - c.total) < 0.005;  // o total da lista: cada item custou o que ela diz
  var body = {data:c.data, loja:store, itens:c.itens.map(function(x){ var o = {produto:x.produto, qtd:x.qtd}, y = purchase ? (isEqual ? x.preco : 0) : v; if (y) o.preco = y; return o; })};
  if (purchase) body.total = v;
  travar(bt);
  storePaid(body).then(function(f){
    if (PAID !== c){ undoPaid(f); return; }  // fechou enquanto gravava
    setPAID(null); DLG.foto = null; closeDialog();
    setPAIDDONE(f);
    showUndo(f.k ? 'Sem conexão. O preço vai quando a conexão voltar.' : c.nome + ': ' + brl.format(v * (c.n || 1)) + (store ? ' em ' + store : ''));
  }, function(e){ if (PAID === c){ bt.disabled = false; error(errorMsg(e)); } });
}
function asksPaid(body){
  return fetch('api/pago', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)})
    .then(function(r){ return read(r, 'Não consegui guardar o preço. Tente de novo.'); });
}
function paidInQueue(){ return arr(readLocal(KEY_PAID)); }
function dequeue(k){ writeLocal(KEY_PAID, paidInQueue().filter(function(x){ return x.k !== k; })); }
// devolve o que o Desfazer usa: {id} (o servidor guardou) ou {k} (sem conexão, na fila deste aparelho)
function storePaid(body){
  return asksPaid(body).then(function(j){ return {id:j.id}; }, function(e){
    if (!(e instanceof TypeError)) throw e;
    var f = {k:Date.now().toString(36) + Math.random().toString(36).slice(2, 6), corpo:body};
    writeLocal(KEY_PAID, paidInQueue().concat([f]));
    clearTimeout(paidT); setPaidT(setTimeout(sendPaid, 20000));
    return {k:f.k};
  });
}
export function sendPaid(){
  var f = paidInQueue()[0];
  if (!f || PAID_GOES || MODE !== 'addon') return;
  setPAIDGOING(true); clearTimeout(paidT);
  asksPaid(f.corpo || {}).then(function(j){
    if (PAID_DONE && PAID_DONE.k === f.k) PAID_DONE.id = j.id;
    if (!paidInQueue().some(function(x){ return x.k === f.k; }) && j.id) undoPaid({id:j.id});  // desfeito enquanto ia
    return true;
  }, function(e){ return !(e instanceof TypeError); }).then(function(wasDone){  // o que o servidor recusa também sai da fila
    setPAIDGOING(false);
    if (!wasDone){ setPaidT(setTimeout(sendPaid, 20000)); return; }
    dequeue(f.k); sendPaid();
  });
}
export function undoPaid(f){
  if (f.k && !f.id){ dequeue(f.k); return; }
  storePaid({desfazer:f.id}).catch(function(e){ toast(errorMsg(e)); });
}
window.addEventListener('online', sendPaid);
document.addEventListener('visibilitychange', function(){ if (!document.hidden) sendPaid(); });
