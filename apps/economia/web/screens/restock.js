/* A reposição. */
import { toast } from "../api/server.js";
import { DUE_DATES, RESTOCK_UNIT, enableDueDate, renderDueDate } from "../components/custom-field.js";
import { appliesFolds } from "../components/folds.js";
import { IC_PICK, cloneIcon } from "../components/icons.js";
import { renderAccount, renderSide } from "../components/nav.js";
import { enterSel, changeList, renderSel, removeFromList } from "../components/selection.js";
import { bIc } from "../components/title-icons.js";
import { DLG, openPhotoLb, openDialog, dialogBody, afterWindow, closeDialog } from "../components/window.js";
import { $, arr, brl, paintLater } from "../core/boot.js";
import { isTracking, save } from "../core/save.js";
import { D, G, MODE, NONE_OF_THEM, DEPARTMENTS, state, writeLocal, readLocal, ui } from "../core/state.js";
import { brDate, daysUntil, todayISO, norm, utc } from "../helpers/format.js";
import { departmentOf } from "../helpers/price-math.js";
import { goInHA } from "../shared/go-to-panel.js";
import * as icons from "../shared/icon-set.js";
import { attrs, draw, desenhoSvg, asText, html, doMerge, keyedRow, keyedRows, nothing, chunks } from "../shared/lit.js";
import { foldTxt, hasAll } from "./ai-memory.js";
import { freeChip, freeOf, freeRow } from "./benefits.js";
import { itemFromList } from "./chat.js";
import { CMP } from "./compare.js";
import { goesOnList, renderHist, goesToHistory } from "./history.js";
import { CHECK, INV_BEFORE, SELL, closedTop, icAg, renderList, setSELLUNDO, toastUndo } from "./list.js";
import { IC_L, bought, asList, currentList, listObj, listsOn, listName, canPut, byBlocked } from "./lists.js";
import { renderScreenOffers } from "./offers.js";
import { openRepeat, restockDelete } from "./restock-form.js";
import { ITINERARY, limitWithout, purchaseList, renderItinerary } from "./route.js";
import { asksAllergy, asksHome, asksPhotos, asksGenerics, asksLimit, renderAllergyOp, renderHomeOp, renderPhotosOp, renderGenericOp, renderLimitOp } from "./settings-extras.js";

// ===== Reposição ===== O que se compra de tempos em tempos (Mais › Reposição): cada item com o seu "A cada" (dias, semanas ou meses). O tempo conta
// de `desde`; na hora, o item aparece no cartão Hora de repor, no alto da Minha lista, com Pôr na lista e Já tenho (os dois recomeçam a contagem de
// hoje). Com a chave ligada em Opções, o item pode ser escolhido entre os remédios do CronologIA e os consumíveis do InventarIA
// (api/reposicao/fontes): fica guardado só o nome e de qual app veio.
var RESTOCK_APP = {cronologia:'CronologIA', inventario:'InventarIA'}, RESTOCK_GROUP = {cronologia:'Remédios e limpeza do CronologIA', inventario:'Consumíveis do InventarIA'};
var RESTOCK_EX = {cronologia:[{nome:'Vitamina C', detalhe:'1 comprimido'}, {nome:'Vitamina D', detalhe:'1 comprimido'}], inventario:[{nome:'Pilhas AA', detalhe:'Pilhas e eletrônicos', dias:180, dura_ate:'2020-01-01'}, {nome:'Filtro de café', detalhe:'Cozinha e despensa'}]};
export var RESTOCK_F = null, RESTOCK_F_ASKING = false, RESTOCK_F_T = 0, RESTOCK_EDIT = null, RESTOCK_SOURCE = '';
export function setREPSOURCE(v) { return (RESTOCK_SOURCE = v); }
export function setREPEDIT(v) { return (RESTOCK_EDIT = v); }
function restockEveryTxt(r){ return 'A cada ' + r.cada + ' ' + RESTOCK_UNIT[r.unidade][r.cada > 1 ? 1 : 0]; }
// O consumível do InventarIA que é o item deste nome: o de nome igual; o que já teve esse nome ou foi juntado com quem tinha (tambem); ou o
// parecido. A mesma escolha do consumivel_de do servidor
var CONS_OF = {de:null, m:{}};
export function consOf(name){
  var cs = restockSources().inventario.itens, k = norm(name), n;
  if (CONS_OF.de !== cs) CONS_OF = {de:cs, m:{}};
  if (k in CONS_OF.m) return CONS_OF.m[k];
  var c = cs.filter(function(c){ return c && norm(c.nome) === k; })[0]
    || cs.filter(function(c){ return c && arr(c.tambem).some(function(t){ return norm(t) === k; }); })[0];
  if (!c && (n = restockSimilar(name, cs.map(function(c){ return c.nome; })))) c = cs.filter(function(c){ return c.nome === n; })[0];
  return CONS_OF.m[k] = c || null;
}
// De onde o item conta: o desde dele ou, no que veio do InventarIA, a compra anotada lá depois (o Dura até menos a duração), como o
// repor_desde do servidor.
function restockSince(r){
  var c = r.origem === 'inventario' ? consOf(r.nome) : null;
  if (!c || !(c.dias > 0) || !/^\d{4}-\d{2}-\d{2}$/.test(String(c.dura_ate || ''))) return r.desde;
  var account = new Date(utc(c.dura_ate) - c.dias * 86400000).toISOString().slice(0, 10);
  return account > r.desde && account <= todayISO() ? account : r.desde;
}
// de: contando deste dia, no lugar do desde do item. Quem levou 3 no lugar de 1 espera 3 vezes o intervalo (o times_of do servidor)
export function restockUpcoming(r, src){
  var a = (src || restockSince(r)).split('-').map(Number), every = r.cada * (r.vezes || 1), d;
  if (r.unidade === 'mes' && every === Math.floor(every)){  // o mesmo dia do mês (ou o último dele: 31 de janeiro + 1 mês = 28 de fevereiro)
    d = new Date(Date.UTC(a[0], a[1] - 1 + every, 1));
    d.setUTCDate(Math.min(a[2], new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate()));
  } else d = new Date(Date.UTC(a[0], a[1] - 1, a[2] + Math.round(every * UNIT_DAYS[r.unidade])));
  return d.toISOString().slice(0, 10);
}
var UNIT_DAYS = {dia:1, semana:7, mes:30};
export function restartRestock(r, day, times){ r.desde = day; r.vezes = times > 0 && times !== 1 ? Math.round(times * 1000) / 1000 : undefined; }
// No Para repor do Agora, o vencido (de qualquer data), o do dia e o que vence em até 7 dias, como o Acabando no InventarIA; nunca antes de um dia
// da contagem (o de 1 semana entra 6 dias antes, o de 1 dia só no dia), para o Já tenho e o Pôr na lista, que recomeçam de hoje, tirarem o item do
// cartão. A mesma conta do repor_no_agora do servidor (o agora e o por_acabando do CorrerIA)
function restockInNow(r){
  var nxt = restockUpcoming(r);
  return daysUntil(nxt) <= Math.min(7, daysUntil(nxt) - daysUntil(restockSince(r)) - 1);
}
export function restockInNowList(){
  return state.reposicao.filter(restockInNow).toSorted(function(a, b){ return restockUpcoming(a).localeCompare(restockUpcoming(b)) || a.nome.localeCompare(b.nome, 'pt-BR'); });
}
function restockNowTxt(r){
  var nxt = restockUpcoming(r), n = daysUntil(nxt);
  return n < 0 ? 'Venceu em ' + brDate(nxt) : n === 0 ? 'Hora de repor' : n === 1 ? 'Repor amanhã' : 'Repor em ' + brDate(nxt);
}
/* A mesma frase, sem o negrito: para os avisos. */
export function restockWhenTxt(r){
  var n = daysUntil(restockUpcoming(r));
  return n <= 0 ? 'Hora de repor' : n === 1 ? 'amanhã' : n <= 60 ? 'em ' + n + ' dias' : 'em ' + brDate(restockUpcoming(r));
}
export function restockWhen(r){ return daysUntil(restockUpcoming(r)) <= 0 ? html`<b>${restockWhenTxt(r)}</b>` : restockWhenTxt(r); }
export function restockSources(){  // os itens de cada app com a chave ligada (no exemplo, uma casa inventada)
  var f = MODE === 'addon' ? RESTOCK_F || {} : {cronologia:{tem:true, itens:RESTOCK_EX.cronologia, aviso:''}, inventario:{tem:true, itens:RESTOCK_EX.inventario, aviso:''}};
  var out = {};
  ['cronologia', 'inventario'].forEach(function(app){
    var x = f[app] || {};
    out[app] = {tem:!!x.tem, aviso:String(x.aviso || ''), itens:state.repor[app] ? arr(x.itens) : [], lido:MODE !== 'addon' || !!RESTOCK_F};
  });
  return out;
}
export function loadsRepeatSources(){
  if (MODE !== 'addon'){ renderRestock(); renderRestockOptions(); return; }
  RESTOCK_F_ASKING = true;
  fetch('api/reposicao/fontes', {cache:'no-store', priority:'low'}).then(function(r){ return r.json(); })
    .then(function(j){ RESTOCK_F_ASKING = false; RESTOCK_F_T = Date.now(); RESTOCK_F = j && typeof j === 'object' ? j : {}; renderList(); renderRestockOptions(); })
    .catch(function(){ RESTOCK_F_ASKING = false; RESTOCK_F = RESTOCK_F || {}; renderRestock(); renderRestockOptions(); })
    .then(sendInv);  // O que esperava a conexão, só depois desta leitura: a resposta dela, de antes da compra, ficava por cima
}
// ao voltar para o app e a cada 10 minutos: o dia de hoje e o que mudou nos outros apps. O consumível comprado no InventarIA ficava no
// Acabando até a página abrir de novo
export function repCameBack(){
  if (document.hidden) return;
  if (state && state.repor.limite) asksLimit();
  if (state){ asksHome(); asksAllergy(); asksGenerics(); asksPhotos(); }
  renderRestock();
  if (MODE !== 'addon' || !RESTOCK_F || RESTOCK_F_ASKING || !(state.repor.inventario || state.repor.cronologia) || Date.now() - RESTOCK_F_T < 60000 || invInQueue().length) return;
  RESTOCK_F_ASKING = true;
  fetch('api/reposicao/fontes', {cache:'no-store', priority:'low'}).then(function(r){ return r.json(); }).then(function(j){
    RESTOCK_F_ASKING = false; RESTOCK_F_T = Date.now();
    if (!j || typeof j !== 'object' || JSON.stringify(j) === JSON.stringify(RESTOCK_F)) return;
    RESTOCK_F = j; renderRestock(); renderRestockOptions();
  }).catch(function(){ RESTOCK_F_ASKING = false; });
}
export function renderRestockOptions(){
  if (!$('option-rep-cron')) return;
  $('option-recipes').checked = state.repor.memoria;
  renderLimitOp(); renderHomeOp(); renderAllergyOp(); renderGenericOp(); renderPhotosOp();
  var f = restockSources();
  [['cronologia', 'option-rep-cron', 'remédio', 'remédios', 'O CronologIA não está nesta casa.', 'Os remédios do CronologIA entram na escolha da Reposição.'],
   ['inventario', 'option-rep-inv', 'consumível', 'consumíveis', 'O InventarIA não está nesta casa.', 'Os consumíveis do InventarIA entram na escolha da Reposição.']].forEach(function(x){
    var on = state.repor[x[0]], a = f[x[0]], n = a.itens.length;
    $(x[1]).checked = on;
    $(x[1] + '-st').textContent = !a.lido ? '' : !a.tem ? x[4] : !on ? x[5] : a.aviso ? a.aviso : n ? n + ' ' + x[n > 1 ? 3 : 2] + '.' : 'Nenhum ' + x[2] + ' cadastrado.';
    $(x[1] + '-st').className = 'ai-st' + (a.lido && a.tem && on ? (a.aviso ? ' error' : ' ok') : '');  // o ponto: ligado e lendo, ou o que falta no outro app
  });
}
// quantos dias o item ainda dura: o Dura até do InventarIA, a Reposição ou o ritmo das compras; null: não dá para saber
function durationDays(it, r){
  var c = consOf(it.produto), k = norm(it.produto), rep = state.reposicao.filter(function(x){ return norm(x.nome) === k; })[0];
  return c && /^\d{4}-\d{2}-\d{2}$/.test(String(c.dura_ate || '')) ? daysUntil(c.dura_ate) : rep ? daysUntil(restockUpcoming(rep)) : r && r.dias != null ? r.dias : null;
}
export function openLater(){
  var l = ITINERARY && ITINERARY.limite; if (!l) return;
  var itemList = purchaseList(), outside = [], cent = function(v){ return Math.round(v * 100) / 100; };
  var weight = function(x){ return x.d == null ? 0 : x.d > 0 ? 1 : -1; };
  var its = l.itens.map(function(z){ return {it:z.x.it, v:cent(z.v), q:z.x.n, d:durationDays(z.x.it, z.x.r)}; })
    .sort(function(a, b){ return weight(b) - weight(a) || (weight(a) ? b.d - a.d : 0) || b.v - a.v; });
  // O que fica é a conta do Roteiro sem os marcados: o frete de uma loja online passa para outro item dela, e só sai com o último
  var foot = function(){
    var now = outside.length ? limitWithout(outside.map(function(i){ return norm(its[i].it.produto); })) : l, stays = now ? now.soma : 0, missing = cent(stays - l.sobra);
    arr(now && now.itens).forEach(function(z){
      var i = its.findIndex(function(x){ return norm(x.it.produto) === norm(z.x.it.produto); }), el = i >= 0 && $('purchase-list').children[i];
      if (el) el.querySelector('.purchase-v').textContent = brl.format(z.v);
    });
    draw(html`<b>${brl.format(stays)}</b><span>${missing < 0.005 ? 'Cabe no limite' : l.sobra > 0 ? 'Passa ' + brl.format(missing) : 'O limite já ' + (l.sobra < 0 ? 'passou' : 'acabou')}</span>`, $('purchase-tot'));
    $('dep-end').disabled = !outside.length;
  };
  openDialog('Deixar para depois', '', html`<div class="purchase-list" id="purchase-list" role="group" aria-label="Itens da lista">${its.map(function(x, i){
    return html`<button type="button" class="purchase-l" role="checkbox" aria-checked="false" data-dep="${i}"><span class="sel-brand" aria-hidden="true">${CHECK}</span><span class="purchase-t"><b>${x.it.produto}</b>${
      x.q > 1 ? html`<small class="num">${x.q} unidades</small>` : ''}${x.d == null ? '' : html`<small class="r-tip">${x.d > 0 ? 'Dura mais ' + x.d + (x.d === 1 ? ' dia' : ' dias') : 'Já acabou'}</small>`}</span
      ><span class="purchase-v num">${brl.format(x.v)}</span></button>`; })}</div><div
    class="row-form window-actions purchase-footer"><p class="purchase-tot num" id="purchase-tot" aria-live="polite"></p><button type="button" class="btn" id="dep-end">${bIc('check')}Tirar da lista</button></div>`, function(e){
    var b = e.target.closest('[data-dep]');
    if (b){
      var i = Number(b.dataset.dep), j = outside.indexOf(i);
      if (j < 0) outside.push(i); else outside.splice(j, 1);
      b.setAttribute('aria-checked', String(j < 0)); foot(); return;
    }
    if (!e.target.closest('#dep-end') || !outside.length) return;
    var theyLeave = outside.map(function(n){ return its[n].it; });
    closeDialog(); afterWindow(function(){ changeList(function(){ removeFromList(theyLeave, itemList === NONE_OF_THEM ? '' : itemList); return (theyLeave.length === 1 ? '1 item saiu' : theyLeave.length + ' itens saíram') + ' da lista'; }); renderItinerary(); });
  });
  document.querySelector('#window .window').classList.add('purchase');
  draw(html`<svg viewBox="0 0 24 24" aria-hidden="true">${IC_PICK.relogio}</svg>`, $('window-ic'));
  foot();
}
[['option-rep-cron', 'cronologia'], ['option-rep-inv', 'inventario']].forEach(function(x){
  $(x[0]).addEventListener('change', function(){
    state.repor[x[1]] = this.checked;
    var p = save(RESTOCK_GROUP[x[1]] + (this.checked ? ': ligado' : ': desligado'));
    renderRestockOptions(); renderRestock();
    if (p && p.then) p.then(loadsRepeatSources); else loadsRepeatSources();  // o servidor só lê o outro app com a chave já gravada
  });
});
export function renderRestock(){
  if (!state || !$('restock-items')) return;
  renderRestockList();
  // escolher de outro app: só com alguma chave ligada e algo para escolher
  var f = restockSources(), has = {}, groups = '';
  state.reposicao.forEach(function(r){ if (!RESTOCK_EDIT || r.id !== RESTOCK_EDIT) has[norm(r.nome)] = true; });
  ['cronologia', 'inventario'].forEach(function(app){
    var ops = f[app].itens.filter(function(i){ return i && i.nome && !has[norm(i.nome)]; });
    groups = doMerge(groups, ops.length ? html`<optgroup label="${RESTOCK_GROUP[app]}">${ops.map(function(i){
      // A foto do consumível na opção
      var ft = app === 'inventario' && i.foto && !RESTOCK_PHOTO_FAILED[i.foto] ? 'api/reposicao/foto?id=' + encodeURIComponent(String(i.foto)) : nothing;
      return html`<option value="${app}|${i.nome}" data-foto=${ft}>${i.nome}${i.detalhe ? ' · ' + asText(i.detalhe) : ''}</option>`; })}</optgroup>` : '');
  });
  $('restock-source').hidden = !groups || !!RESTOCK_EDIT;  // Só na nova
  draw(html`<option value="">Escolher de outro módulo</option>${groups}`, $('restock-source'));
  // Minha lista: o cartão Hora de repor. «na lista» é na lista aberta (com as listas prontas, a selecionada), e o Pôr na lista do que já está nela
  // vira Tirar da lista
  var occasion = restockInNowList(), photos = restockPhotos();
  $('repAgora').hidden = !occasion.length;
  $('restock-now-n').textContent = occasion.length + (occasion.length > 1 ? ' itens' : ' item');
  // A linha diz quando (Venceu em, Hora de repor, Repor amanhã, Repor em) e, do InventarIA, tem a foto
  draw(chunks(occasion.map(function(r){
    return html`<li class="restock-turn">${restockNowRow('', restockPhotoOf(r, photos), r.nome, restockNowTxt(r))}${freeRow(r.nome)}<div
      class="row-form">${selectPutButton({'data-rep-por':r.id}, inSelList(r.nome))}<button
      type="button" class="ghost big" data-rep-tenho="${r.id}"><svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHECK)}</svg>Já tenho</button></div></li>`;
  })), $('restock-now-list'));
  $('restock-now-all').hidden = occasion.filter(function(r){ return !inSelList(r.nome); }).length < 2;
  renderInvNow(occasion); renderAccount();
}
// ----- O Pôr na lista dos dois cartões do Agora vai para a lista aberta na tela -----
var IC_PUT = html`<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PLUS)}</svg>`, IC_REMOVE = html`<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.MINUS)}</svg>`;
// De contorno também no Pôr na lista, como o Já tenho; o verde é do botão principal de um cartão, e aqui cada linha tem o seu
function selectPutButton(attr, na){
  return html`<button type="button" class="ghost big" ${attrs(attr)} aria-pressed="${na}">${na ? html`${IC_REMOVE}Tirar da lista` : html`${IC_PUT}Pôr na lista`}</button>`;
}
// está na lista aberta (com as listas prontas, na selecionada, e o comprado nesta rodada não conta)
function inSelList(name){
  var i = itemFromList(name); if (i < 0) return false;
  var it = state.lista[i], a = currentList();
  return !listsOn() || (asList(it, a) && !bought(it, a));
}
// está em alguma lista para comprar (o nomes_para_comprar do servidor): o comprado nesta rodada em todas as dele, não
export function willBuy(name){
  var it = state.lista[itemFromList(name)], ls = it && listsOn() ? arr(it.listas) : [];
  return !!it && (!ls.length || ls.some(function(l){ return !bought(it, l); }));
}
// põe na lista aberta: o que já está em outra lista entra também nesta, e o comprado nesta rodada volta a faltar
function putInSel(name){
  var i = itemFromList(name), a = currentList();
  if (i < 0) return goesOnList(name) ? 'voltou' : 'entrou';
  var it = state.lista[i], lo = listObj(a);
  if (listsOn() && !asList(it, a)) it.listas = arr(it.listas).concat([a]);
  if (lo) lo.comprados = arr(lo.comprados).filter(function(k){ return k !== norm(it.produto); });
  return 'entrou';
}
// tira da lista aberta: de uma lista pronta, se ele está em outras também; senão, vai para o histórico
function removeFromSel(name){
  var i = itemFromList(name), a = currentList(), it = state.lista[i];
  if (listsOn() && a && arr(it.listas).length > 1) it.listas = it.listas.filter(function(id){ return id !== a; });
  else goesToHistory(state.lista.splice(i, 1));
}
// o Pôr na lista ou o Tirar da lista de uma linha, com o Desfazer (que desfaz também o recomeço da Reposição)
function putOrRemove(name, onPut){
  var na = inSelList(name);
  if (!na && !canPut()){ toast(byBlocked()); return; }
  changeList(function(){
    if (na){ removeFromSel(name); return '"' + name + '" saiu ' + (listsOn() ? 'de ' + listName(currentList()) : 'da lista'); }
    var how = putInSel(name); if (onPut) onPut();
    return '"' + name + '" ' + (how === 'voltou' && !listsOn() ? 'voltou para a lista' : 'entrou ' + (listsOn() ? 'em ' + listName(currentList()) : 'na lista'));
  });
}
// o Pôr todos na lista: só os que faltam na lista aberta
function putAll(names, onPut){
  var stillMissing = names.filter(function(n){ return !inSelList(n); });
  if (!stillMissing.length) return;
  if (!canPut()){ toast(byBlocked()); return; }
  changeList(function(){
    stillMissing.forEach(function(n){ putInSel(n); if (onPut) onPut(n); });
    return (stillMissing.length > 1 ? stillMissing.length + ' itens entraram ' : '1 item entrou ') + (listsOn() ? 'em ' + listName(currentList()) : 'na lista');
  });
}
// os consumíveis do InventarIA que acabaram ou acabam em até 7 dias (o dura_ate), o mais perto primeiro; os que já estão no
// Hora de repor ficam só lá (o consumiveis_acabando do servidor faz a mesma conta, para o agora e o por_acabando do CorrerIA)
export function invRunningOut(occasion){
  if (!state.repor.inventario) return [];
  var until = new Date(utc(todayISO()) + 7 * 86400000).toISOString().slice(0, 10), already = {};
  arr(occasion).forEach(function(r){  // Também com outro nome lá
    var c = r.origem === 'inventario' ? consOf(r.nome) : null;
    already[norm(r.nome)] = true; if (c) already[norm(c.nome)] = true;
  });
  var seenItems = {};
  return restockSources().inventario.itens.filter(function(c){
    var k = c && c.nome ? norm(c.nome) : '';
    if (!k || already[k] || seenItems[k] || !/^\d{4}-\d{2}-\d{2}$/.test(String(c.dura_ate || '')) || c.dura_ate > until) return false;
    seenItems[k] = true; return true;
  }).toSorted(function(a, b){ return a.dura_ate.localeCompare(b.dura_ate) || a.nome.localeCompare(b.nome, 'pt-BR'); });
}
function invRunsOutTxt(until){
  var n = daysUntil(until);
  return n < 0 ? 'Acabou em ' + brDate(until) : n === 0 ? 'Acaba hoje' : n === 1 ? 'Acaba amanhã' : 'Acaba em ' + brDate(until);
}
function renderInvNow(occasion){
  var cs = invRunningOut(occasion);
  $('invAgora').hidden = !cs.length;
  $('inventory-now-n').textContent = cs.length + (cs.length > 1 ? ' itens' : ' item');
  // A foto do consumível, como na Reposição, e o toque na linha (fora do botão) abre a ficha dele no InventarIA, pelo painel do Home
  // Assistant (<painel>/i/<id>, o InventarIA); fora do Home Assistant (no exemplo), sem o toque
  var dashboard = MODE === 'addon' && RESTOCK_F && RESTOCK_F.inventario && /^\/app\/[a-z0-9_]{3,80}$/.test(String(RESTOCK_F.inventario.painel || '')) ? RESTOCK_F.inventario.painel : '';
  draw(chunks(cs.map(function(c){
    var ab = dashboard && c.id ? dashboard + '/i/' + encodeURIComponent(c.id) : '';
    return html`<li class="restock-turn">${restockNowRow(ab, c.foto && !RESTOCK_PHOTO_FAILED[c.foto] ? String(c.foto) : '', c.nome, invRunsOutTxt(c.dura_ate))}<div
      class="row-form">${selectPutButton({'data-inv-por':c.nome}, inSelList(c.nome))}</div></li>`;
  })), $('inventory-now-list'));
  $('inventory-now-all').hidden = cs.filter(function(c){ return !inSelList(c.nome); }).length < 2;
}
// a parte da linha com a foto, o nome e o quando; com `ab`, um link que abre a ficha no outro app (goInHA)
function restockNowRow(ab, ft, name, txt){
  var inside = html`${ft ? html`<img class="restock-photo" src="api/reposicao/foto?id=${encodeURIComponent(ft)}" alt="" width="56" height="56" loading="lazy" decoding="async" data-foto="${ft}">` : ''}<span
    class="restock-txt"><b>${name}</b><small>${txt}</small></span>`;
  return ab ? html`<a class="restock-ln" href="${ab}" target="_top" title="Abrir no InventarIA">${inside}</a>` : html`<div class="restock-ln">${inside}</div>`;
}
export function restockOf(id){ return state.reposicao.filter(function(r){ return r.id === id; })[0]; }
// Mais › Reposição com o Procurar e o Abrir tudo no alto, o Agrupar por (Categoria, Quando repor, De onde veio, Nenhum por último; ui.repAgrupar) e
// cada grupo num cartão que fecha; o toque na linha abre o Editar, e o Apagar fica dentro dele (o X da linha saiu)
export var RESTOCK_Q = '';
export function setREPQ(v) { return (RESTOCK_Q = v); }
var RESTOCK_GROUP_BY = [['categoria', 'Categoria', 'tag'], ['quando', 'Quando repor', 'clock'], ['origem', 'De onde veio', 'layers'], ['nenhum', 'Nenhum', 'list']];
function restockGroupBy(){ var v = ui.repAgrupar; return RESTOCK_GROUP_BY.some(function(o){ return o[0] === v; }) ? v : 'categoria'; }
function restockGroup(r, how){
  if (how === 'categoria'){ var st = departmentOf(r.nome) || (r.origem === 'cronologia' ? 'farmacias' : ''); return st ? [st, DEPARTMENTS[st]] : ['outros', 'Sem categoria']; }
  if (how === 'origem') return r.origem ? [r.origem, RESTOCK_APP[r.origem]] : ['voce', 'Você'];
  var d = daysUntil(restockUpcoming(r));
  return d <= 0 ? ['hora', 'Hora de repor'] : d <= 7 ? ['semana', 'Nesta semana'] : d <= 31 ? ['mes', 'Neste mês'] : ['depois', 'Mais tarde'];
}
// O ícone de cada grupo (eram todos o da tela)
var RESTOCK_IC = {mercados:IC_PICK.mercados, farmacias:IC_PICK.farmacias, petshops:IC_PICK.petshops, outros:'tag', hora:'clock', semana:IC_PICK.cal, mes:IC_PICK.cal, depois:IC_PICK.cal, voce:desenhoSvg(icons.USER), cronologia:IC_PICK.farmacias, inventario:desenhoSvg(icons.BOX)};
var RESTOCK_ORDER = {mercados:1, farmacias:2, petshops:3, outros:9, hora:1, semana:2, mes:3, depois:4, voce:1, cronologia:2, inventario:3};
function renderRestockGroupBy(){
  var el = $('restock-grouping'), cur = restockGroupBy(), shut = closedTop('repAgruparFechado'), name = RESTOCK_GROUP_BY.filter(function(o){ return o[0] === cur; })[0][1];
  el.className = 'grouping' + (shut ? ' is-closed' : '');
  draw(html`<button type="button" class="grouping-l" id="restock-grouping-l" tabindex="-1" data-rep-agrupar-dobra aria-expanded="${!shut}">${icAg('layers')}<span>Agrupar por</span>${shut ? html`<span class="grouping-val">· ${name}</span>` : ''}</button>${
    shut ? '' : html`<div class="seg grouping-seg" role="group" aria-labelledby="restock-grouping-l" data-n="${RESTOCK_GROUP_BY.length}" style="--n:${RESTOCK_GROUP_BY.length}">${RESTOCK_GROUP_BY.map(function(o){
      return html`<button type="button" data-rep-agrupar="${o[0]}" aria-pressed="${o[0] === cur}">${icAg(o[2])}<span>${o[1]}</span></button>`;
    })}</div>`}`, el);
}
// Na linha, fora do toque que abre o Editar, um dia a menos e um a mais no A cada (o item passa a contar em dias; nunca menos de 1 nem mais de 365);
// a linha muda na hora e o app grava uma vez, 900 ms depois do último toque, com o Desfazer. Com menos de 380 px, os dois viram o ⋯, que abre a
// janela com o − e o + grandes
var IC_DAY = {menos:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.MINUS)}</svg>`, mais:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PLUS)}</svg>`,
  tres:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ELLIPSIS)}</svg>`};
function restockDaysCal(r){ return Math.round((utc(restockUpcoming(r)) - utc(restockSince(r))) / 86400000); }  // o A cada em dias (os meses pelo calendário, como o repor_dias do servidor)
function restockButtons(r, big){
  var d = restockDaysCal(r), nm = r.nome;
  var b = function(n, ic, txt, off){
    return html`<button type="button" class="${big ? 'ghost big restock-dg' : 'restock-d'}" data-rep-dias="${n}" data-id="${r.id}" aria-label="${txt}${big ? '' : ': ' + nm}" title="${txt}" ?disabled=${off}>${ic}${big ? txt : ''}</button>`;
  };
  if (big) return html`<div class="restock-days-large">${b(-1, IC_DAY.menos, 'Um dia a menos', d <= 1)}${b(1, IC_DAY.mais, 'Um dia a mais', d >= 365)}</div>`;
  return html`<div class="restock-days" role="group" aria-label="Dias de ${nm}">${b(-1, IC_DAY.menos, 'Um dia a menos', d <= 1)}${b(1, IC_DAY.mais, 'Um dia a mais', d >= 365)}<button
    type="button" class="restock-d restock-erase-after" data-rep-apaga="${r.id}" aria-label="Apagar: ${nm}" title="Apagar">${IC_L.lixo}</button><button
    type="button" class="restock-d restock-dmenu" data-rep-dmenu="${r.id}" aria-label="Mudar os dias: ${nm}" title="Mudar os dias">${IC_DAY.tres}</button></div>`;
}
function restockDaysBody(r){ return html`<div class="window-form restock-days-window"><p class="restock-days-val"><b>${restockEveryTxt(r)}</b><small>${restockWhen(r)}</small></p>${restockButtons(r, true)}</div>`; }
function openRepeatDays(id){
  var r = restockOf(id); if (!r) return;
  openDialog(r.nome, 'menu-restock', restockDaysBody(r), function(e){ var b = e.target.closest('[data-rep-dias]'); if (b && !b.disabled) restockStep(restockOf(b.dataset.id), Number(b.dataset.repDias)); });
  DLG.repDias = r.id;
}
var RESTOCK_TAPS = {};
function restockStep(r, n){
  if (!r) return;
  var newItem = restockDaysCal(r) + n;
  if (newItem < 1 || newItem > 365) return;
  var t = RESTOCK_TAPS[r.id] || (RESTOCK_TAPS[r.id] = {cada:r.cada, unidade:r.unidade, timer:0});
  r.cada = newItem; r.unidade = 'dia';
  clearTimeout(t.timer);
  renderRestockList();
  if (DLG && DLG.repDias === r.id) dialogBody(restockDaysBody(r));
  t.timer = setTimeout(function(){ restockWriteDays(r.id, t); }, 900);
}
function restockWriteDays(id, t){
  delete RESTOCK_TAPS[id];
  var x = restockOf(id);
  renderRestock();
  if (!x || (x.cada === t.cada && x.unidade === t.unidade)) return;
  var v = JSON.parse(JSON.stringify({lista:state.lista, historico:state.historico, listas:state.listas, reposicao:state.reposicao}));
  v.reposicao.forEach(function(y){ if (y.id === id){ y.cada = t.cada; y.unidade = t.unidade; } });
  setSELLUNDO(JSON.stringify(v));
  save(false);
  toastUndo(x.nome + ': ' + restockEveryTxt(x).toLowerCase() + ', ' + restockWhenTxt(x).replace(/^Hora/, 'hora'));
}
// O consumível do InventarIA com foto (o `foto` da lista é o id dele lá); o servidor pede a miniatura ao InventarIA, guarda e manda (o navegador só
// fala com o EconomIA). Os remédios do CronologIA e os itens da pessoa não têm foto; a que não carrega sai da linha e não é pedida de novo
export var RESTOCK_PHOTO_FAILED = {};
export function restockPhotos(){
  var m = {};
  arr(state.reposicao).forEach(function(r){ if (r && r.origem === 'inventario' && r.foto && r.nome && !RESTOCK_PHOTO_FAILED[r.foto]) m[norm(r.nome)] = String(r.foto); });
  restockSources().inventario.itens.forEach(function(i){ if (i && i.foto && i.nome && !RESTOCK_PHOTO_FAILED[i.foto]) m[norm(i.nome)] = String(i.foto); });
  return m;
}
// A foto da linha, pelo id guardado no item (e, sem ele, pelo nome, como antes)
function restockPhotoOf(r, photos){
  if (r.origem !== 'inventario') return '';
  return r.foto && !RESTOCK_PHOTO_FAILED[r.foto] ? String(r.foto) : photos[norm(r.nome)] || '';
}
// a ordem é pela próxima vez; o que está nos toques do − e do +, pela de antes deles: a linha não sai de baixo do dedo, e a lista se arruma ao gravar
function ignoreTaps(r){ var t = RESTOCK_TAPS[r.id]; return t ? Object.assign({}, r, {cada:t.cada, unidade:t.unidade}) : r; }
function renderRestockList(){
  var allItems = state.reposicao.toSorted(function(a, b){ return utc(restockUpcoming(ignoreTaps(a))) - utc(restockUpcoming(ignoreTaps(b))) || a.nome.localeCompare(b.nome, 'pt-BR'); });
  var q = foldTxt(RESTOCK_Q), how = restockGroupBy(), ic = $('menu-restock').querySelector('.h-ic');
  var vis = allItems.filter(function(r){ return !q || hasAll(foldTxt(r.nome + ' ' + (r.origem ? RESTOCK_APP[r.origem] : '')), q); });
  var photos = restockPhotos(), sel = !!(SELL && SELL.rep);
  if (sel){  // Só o que está à vista fica marcado
    SELL.vis = vis.map(function(r){ return r.id; });
    Object.keys(SELL.sel).forEach(function(k){ if (SELL.vis.indexOf(k) < 0) delete SELL.sel[k]; });
  }
  var selRepRow = function(r){
    var on = !!SELL.sel[r.id], ft = restockPhotoOf(r, photos);
    return keyedRow(r.id, html`<li class="hist-row restock-sel${on ? ' on' : ''}"><button type="button" class="restock-selb" data-selrep="${r.id}" aria-pressed="${on}"><span
      class="sel-brand" aria-hidden="true">${CHECK}</span>${
      ft ? html`<img class="restock-photo" src="api/reposicao/foto?id=${encodeURIComponent(ft)}" alt="" width="56" height="56" loading="lazy" decoding="async" data-foto="${ft}">` : ''}<span
      class="hist-add"><b>${r.nome}${r.origem ? html`<span class="restock-from">${RESTOCK_APP[r.origem]}</span>` : ''}${freeChip(freeOf(r.nome))}</b><small>${restockEveryTxt(r)} · ${restockWhen(r)}</small></span></button></li>`);
  };
  var row = function(r){
    if (sel) return selRepRow(r);
    var ft = restockPhotoOf(r, photos);  // A foto do consumível, quando há
    return keyedRow(r.id, html`<li class="hist-row">${ft ? html`<img class="restock-photo" src="api/reposicao/foto?id=${encodeURIComponent(ft)}" alt="" width="56" height="56" loading="lazy" decoding="async" data-ver-foto="api/reposicao/foto?id=${encodeURIComponent(ft)}" data-ver-tit="${r.nome}" data-foto="${ft}">` : ''}<button
      type="button" class="hist-add" data-rep="${r.id}" aria-label="Editar ${r.nome}"><b>${r.nome}${r.origem ? html`<span class="restock-from">${RESTOCK_APP[r.origem]}</span>` : ''}${freeChip(freeOf(r.nome))}</b><small
      >${restockEveryTxt(r)} · ${restockWhen(r)}</small></button>${restockButtons(r)}</li>`);
  };
  var card = function(id, name, n, body, k){
    return html`<section class="panel restock-grp" aria-labelledby="${id}"><div class="sec-head"><h2 id="${id}"><span class="h-ic" aria-hidden="true">${RESTOCK_IC[k] ? icAg(RESTOCK_IC[k]) : cloneIcon(ic)}</span>${name}${
      n != null ? html`<span class="sec-n">${n}</span>` : ''}</h2></div>${body}</section>`;
  };
  var h;
  // O + do meio (e o Adicionar do alto no computador) cria a reposição. Nem com a lista vazia há a Nova reposição no fim; o cartão fica só com a
  // frase
  if (!allItems.length) h = card('h-rep', 'Itens da reposição', null, html`<p class="sec-meta">O que você compra de tempos em tempos. Na hora de comprar, o item aparece no Agora.</p>`);
  else if (how === 'nenhum') h = vis.length ? card('h-rep', 'Itens da reposição', vis.length, html`<ul class="rep-items">${keyedRows(vis.map(row))}</ul>`) : '';
  else {
    var gs = {}, order = [];
    vis.forEach(function(r){ var g = restockGroup(ignoreTaps(r), how); if (!gs[g[0]]){ gs[g[0]] = {nome:g[1], itens:[]}; order.push(g[0]); } gs[g[0]].itens.push(r); });
    order.sort(function(a, b){ return RESTOCK_ORDER[a] - RESTOCK_ORDER[b]; });
    h = chunks(order.map(function(k){ return card('h-restock-group-' + how + '-' + k, gs[k].nome, gs[k].itens.length, html`<ul class="rep-items">${keyedRows(gs[k].itens.map(row))}</ul>`, k); }));
  }
  draw(h, $('restock-items'));
  $('restock-line').hidden = !allItems.length; $('restock-upper').hidden = !allItems.length;
  $('restock-nothing').hidden = !allItems.length || vis.length > 0;
  $('restock-bar').hidden = !allItems.length || sel;
  $('restock-n').textContent = (q && vis.length !== allItems.length ? vis.length + ' de ' + allItems.length : allItems.length) + (allItems.length === 1 ? ' item' : ' itens');
  if (sel) renderSel();
  if (allItems.length) renderRestockGroupBy();
  appliesFolds();
}
// ----- O Comprei hoje e a Reposição (e o consumível do InventarIA) ----- O item comprado que está na Reposição, ou que é um consumível do
// InventarIA (pelo nome igual ou parecido: o mesmo tipo, a primeira palavra, e as palavras de um dentro das do outro), recomeça a contar de hoje; o
// InventarIA é avisado (lá, o Dura até do consumível volta a contar de hoje) e a tela pergunta por quanto tempo vai ter: a resposta vira o A cada da
// Reposição e a Duração estimada do consumível.
var RESTOCK_DUR = [[1, 'semana'], [15, 'dia'], [1, 'mes'], [2, 'mes'], [3, 'mes'], [6, 'mes'], [12, 'mes'], [24, 'mes']].map(function(d){ return {id:d[0] + d[1], n:d[0], un:d[1]}; });
var RESTOCK_EMPTY = ['de', 'da', 'do', 'das', 'dos', 'para', 'com', 'e', 'a', 'o', 'em'];
export var RESTOCK_COMP = null;
export function setREPCOMP(v) { return (RESTOCK_COMP = v); }
function restockKey(n){
  return norm(n).split(' ').filter(function(w){ return w && !/^[0-9]/.test(w) && RESTOCK_EMPTY.indexOf(w) < 0 && !/^(g|kg|ml|l|un|und)$/.test(w); })
    .map(function(w){ return w.length > 3 && /s$/.test(w) ? w.slice(0, -1) : w; });
}
function restockSimilar(name, names){
  var k = norm(name), i, a = restockKey(name), best = null;
  for (i = 0; i < names.length; i++) if (norm(names[i]) === k) return names[i];
  if (!a.length) return null;
  names.forEach(function(n){
    var b = restockKey(n);
    if (!b.length || b[0] !== a[0]) return;
    var aToB = a.every(function(w){ return b.indexOf(w) >= 0; }), bToA = b.every(function(w){ return a.indexOf(w) >= 0; });
    if (!aToB && !bToA) return;
    var note = (aToB ? 0 : 100) + Math.abs(b.length - a.length);
    if (!best || note < best[0]) best = [note, n];
  });
  return best ? best[1] : null;
}
export function restockDays(r){ return r.cada * (r.unidade === 'mes' ? 30 : r.unidade === 'semana' ? 7 : 1); }
// e o contrário, com a conta do servidor (_daysInEach): a duração de um consumível do InventarIA, em dias, no número e na
// unidade daqui; mais de um ano, numa conta quebrada (730), os meses mais próximos
export function restockOfDays(d){
  var u = d !== 365 && [[30, 'mes'], [7, 'semana'], [1, 'dia']].filter(function(x){ return d % x[0] === 0 && d / x[0] <= 365; })[0];
  return u ? [d / u[0], u[1]] : [Math.round(d / 30), 'mes'];
}
/* o aviso fica numa fila deste aparelho até o EconomIA responder, e vai na ordem, com o dia da compra (em). O k é o nome dele: o que
   chegou e ficou sem resposta vai de novo, e o servidor não o atende duas vezes */
var KEY_INV = 'ofertas-bairro:inventario-por-avisar', INV_MEM = null, INV_SENDING = false, invT = null;
function invInQueue(){ return INV_MEM || arr(readLocal(KEY_INV)); }
function storeInv(l){ INV_MEM = writeLocal(KEY_INV, l) ? null : l; }  // sem o armazenamento, até fechar a página
function notifiesInv(route, body){
  body.k = Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
  storeInv(invInQueue().concat([{rota:route, corpo:body}]));
  sendInv();
}
function sendInv(){
  var x = invInQueue()[0];
  if (!x || INV_SENDING || MODE !== 'addon') return;
  var c = window.AbortController ? new AbortController() : null, t = setTimeout(function(){ if (c) c.abort(); }, 30000);
  INV_SENDING = true; clearTimeout(invT);
  fetch('api/reposicao/' + x.rota, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(x.corpo), signal:c ? c.signal : undefined})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok && !(j && j.erro)) throw new Error('sem o app'); return j || {}; }); })
    .then(function(j){
      storeInv(invInQueue().filter(function(y){ return y.corpo.k !== x.corpo.k; }));
      inventariaDisse(x, j);
      return true;
    }).catch(function(){}).then(function(wasDone){
      clearTimeout(t); INV_SENDING = false;
      if (wasDone) sendInv(); else invT = setTimeout(sendInv, 5000);
    });
}
window.addEventListener('online', sendInv);
document.addEventListener('visibilitychange', function(){ if (!document.hidden) sendInv(); });
// o Dura até novo ou, no Desfazer, o de antes, sem esperar a próxima leitura. Com o aviso, ele vai depois
function inventariaDisse(x, j){
  var back = x.rota === 'desfeito', until = back ? x.corpo.dura_ate : j.dura_ate;
  if (!back && j.aviso && RESTOCK_COMP && RESTOCK_COMP.con === x.corpo.nome){ RESTOCK_COMP.aviso = j.aviso; restockBoughtTxt(); }
  if (!RESTOCK_F || !RESTOCK_F.inventario || !(back ? j.ok || j.aviso : until)) return;
  arr(RESTOCK_F.inventario.itens).forEach(function(c){ if (c && norm(c.nome) === norm(x.corpo.nome)){ if (until) c.dura_ate = until; else delete c.dura_ate; } });
  renderRestock();
}
function repAvisaInventaria(name, days, at){
  if (MODE !== 'addon' || !name) return;
  notifiesInv('comprado', days ? {nome:name, dias:days, em:at} : {nome:name, em:at});
}
// O Desfazer da compra: lá, o consumível volta a contar de onde estava. Na fila, vai depois do aviso da compra
export function repDesfazInventaria(x){ notifiesInv('desfeito', x); }
// O item da Reposição do que foi comprado: o de nome igual ou o parecido, nunca o de outro consumível do InventarIA (a compra do Shampoo Kids
// recomeçava a do Shampoo). A mesma escolha do _restockFromName do servidor. O que só se parece com o consumível não leva os parecidos dele (o
// Sabonete Dove recomeçava o Sabonete líquido)
export function repFromName(product, con){
  var yours = con ? [product, con.nome].concat(arr(con.tambem)) : [product], equal = yours.map(norm), names = state.reposicao.map(function(r){ return r.nome; });
  var n = names.filter(function(x){ return norm(x) === equal[0]; })[0] || names.filter(function(x){ return equal.indexOf(norm(x)) >= 0; })[0];
  if (!n){
    var thereOnes = restockSources().inventario.itens.map(function(c){ return norm(c.nome); });
    names = names.filter(function(x){ return thereOnes.indexOf(norm(x)) < 0; });
    (equal.indexOf(equal[0], 1) > 0 ? yours : [product]).some(function(s){ return (n = restockSimilar(s, names)); });
  }
  return n ? state.reposicao.filter(function(r){ return r.nome === n; })[0] : null;
}
export function restockBought(product, times){
  var con = consOf(product), rep = repFromName(product, con);
  if (!rep && !con){ RESTOCK_COMP = null; renderRestockBought(); return; }
  if (rep) restartRestock(rep, todayISO(), times);
  if (con){
    if (MODE === 'addon') INV_BEFORE.push({nome:con.nome, dura_ate:con.dura_ate || '', em:todayISO()});  // para o Desfazer; Vazio, não tinha duração
    repAvisaInventaria(con.nome, 0, todayISO());
  }
  var d = !rep && con ? Math.round(Number(con.dias)) || 0 : 0, c = d > 0 ? restockOfDays(d) : null;
  RESTOCK_COMP = {produto:product, em:todayISO(), vezes:times, rep:rep ? rep.id : null, con:con ? con.nome : null, n:rep ? rep.cada : c ? c[0] : 0, un:rep ? rep.unidade : c ? c[1] : 'dia'};
  DUE_DATES['restock-bought-op'].aberto = false;
  renderRestockBought();
}
export function renderRestockBought(){
  var c = RESTOCK_COMP;
  $('repComprou').hidden = !c;
  if (!c) return;
  restockBoughtTxt();
  renderDueDate('restock-bought-op');
  $('repComprou').scrollIntoView({block:'nearest'});
}
function restockBoughtTxt(){
  var c = RESTOCK_COMP;
  draw(html`Você comprou <b>${c.produto}</b>. Volta no Agora até 7 dias antes desse tempo${
    c.aviso ? '. ' + asText(c.aviso) : c.con ? ', e o InventarIA mostra até quando dura.' : '.'}`, $('restock-bought-txt'));
}
function restockChooseDur(n, unit){
  var c = RESTOCK_COMP, days = unit === 'mes' && n % 12 === 0 ? n / 12 * 365 : restockDays({cada:n, unidade:unit}); if (!c) return;
  var rep = c.rep ? restockOf(c.rep) : null;
  if (!rep){
    rep = {id:'r' + Math.random().toString(36).slice(2, 10), nome:c.con || c.produto, cada:n, unidade:unit};
    if (c.con) rep.origem = 'inventario';
    state.reposicao.push(rep);
  } else { rep.cada = n; rep.unidade = unit; }
  restartRestock(rep, c.em, c.vezes);  // O dia da compra, também respondendo noutro dia
  if (c.con) repAvisaInventaria(c.con, days, c.em);
  RESTOCK_COMP = null;
  save('"' + rep.nome + '" volta ' + restockWhenTxt(rep));
  renderRestockBought(); renderRestock();
}
enableDueDate('restock-bought-op', {prontos:RESTOCK_DUR, un:['dia', 'semana', 'mes'], rot:'Dura quanto tempo', ok:'restock-bought-ok',
  valor:function(){ return RESTOCK_COMP ? {n:RESTOCK_COMP.n, un:RESTOCK_COMP.un} : {n:0}; }, guarda:function(p){ restockChooseDur(p.n, p.un); }});
$('restock-bought-no').addEventListener('click', function(){ RESTOCK_COMP = null; renderRestockBought(); });
$('restock-items').addEventListener('error', function(e){
  var im = e.target;
  if (im && im.classList && im.classList.contains('restock-photo')){ RESTOCK_PHOTO_FAILED[im.dataset.foto] = true; paintLater(renderRestock); }
}, true);
$('restock-items').addEventListener('click', function(e){
  var sr = e.target.closest('[data-selrep]');
  if (sr && SELL && SELL.rep){  // No Selecionar, o toque marca ou desmarca
    if (SELL.sel[sr.dataset.selrep]) delete SELL.sel[sr.dataset.selrep]; else SELL.sel[sr.dataset.selrep] = true;
    renderRestock(); return;
  }
  var vf = e.target.closest('[data-ver-foto]');
  if (vf && !(SELL && SELL.rep)){ openPhotoLb(vf.dataset.verFoto, vf.dataset.verTit || ''); return; }
  var ed = e.target.closest('[data-rep]'), day = e.target.closest('[data-rep-dias]'), menu = e.target.closest('[data-rep-dmenu]'), deletes = e.target.closest('[data-rep-apaga]');
  if (deletes){ restockDelete(restockOf(deletes.dataset.repApaga)); return; }
  if (day){ if (!day.disabled) restockStep(restockOf(day.dataset.id), Number(day.dataset.repDias)); return; }
  if (menu){ openRepeatDays(menu.dataset.repDmenu); return; }
  if (ed && restockOf(ed.dataset.rep)) openRepeat(restockOf(ed.dataset.rep));
});
// O Selecionar da Reposição, pelo botão ou segurando o dedo num item (no celular, o contextmenu)
$('restock-sel').addEventListener('click', function(){ enterSel(null, true); });
$('restock-items').addEventListener('contextmenu', function(e){
  var b = e.target.closest && e.target.closest('#restock-items [data-rep]');
  if (!b || SELL || CMP || !restockOf(b.dataset.rep)) return;
  e.preventDefault();
  if (navigator.vibrate) navigator.vibrate(12);
  enterSel(b.dataset.rep, true);
});
$('restock-now-list').addEventListener('click', function(e){
  var by = e.target.closest('[data-rep-por]'), iHave = e.target.closest('[data-rep-tenho]');
  var r = restockOf(by ? by.dataset.repPor : iHave ? iHave.dataset.repTenho : ''); if (!r) return;
  // O Pôr na lista recomeça a contagem (o item sai do cartão); o Tirar da lista, não
  if (by){ putOrRemove(r.nome, function(){ restartRestock(r, todayISO()); }); return; }
  restartRestock(r, todayISO());
  save('"' + r.nome + '" volta ' + restockWhenTxt(r));
  renderList(); renderScreenOffers(); renderHist(); renderSide(); renderRestock();
});
$('restock-now-all').addEventListener('click', function(){
  var occasion = restockInNowList();
  putAll(occasion.map(function(r){ return r.nome; }), function(n){ occasion.forEach(function(r){ if (r.nome === n) restartRestock(r, todayISO()); }); });
});
$('inventory-now-list').addEventListener('click', function(e){
  var a = e.target.closest('a.restock-ln');
  if (a){ if (!e.ctrlKey && !e.metaKey && !e.shiftKey && goInHA(a.getAttribute('href'))) e.preventDefault(); return; }
  var b = e.target.closest('[data-inv-por]'); if (b) putOrRemove(b.dataset.invPor);
});
$('inventory-now-all').addEventListener('click', function(){
  putAll(invRunningOut(restockInNowList()).map(function(c){ return c.nome; }));
});
['restock-now-list', 'inventory-now-list'].forEach(function(id){  // a foto que não veio sai, como na Reposição
  $(id).addEventListener('error', function(e){
    var im = e.target;
    if (im && im.classList && im.classList.contains('restock-photo')){ RESTOCK_PHOTO_FAILED[im.dataset.foto] = true; paintLater(renderRestock); }
  }, true);
});

// ===== Lojas =====
// loja que a busca achou perto, mas sem nenhum preço (nem oferta, nem item da lista)
// as lojas do raio que a última busca deixou sem preço nenhum
export function noSearchPrices(c){
  var with_ = {};
  arr(c.ofertas).forEach(function(o){ with_[o.rede] = 1; });
  arr(D.lista).forEach(function(i){ Object.keys(i.precos || {}).forEach(function(r){ with_[r] = 1; }); arr(i.tamanhos).forEach(function(t){ with_[t.rede] = 1; }); });
  return arr(c.lojas).filter(function(l){ return G[l.rede] && !with_[l.rede] && !l.nova && isTracking(l.rede) && c.id !== 'online'; });
}
