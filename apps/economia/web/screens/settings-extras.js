/* Configurações › Opções: as receitas, o limite, as fotos, a alergia e os genéricos. */
import { renderScreenOffers } from "./offers.js";
import { renderFoodPeople } from "./food-people.js";
import * as icms from "../../app/tables/medicine-icms.json";
import { searchPrice } from "../api/search.js";
import { errorMsg, noHA, toast, toastAlone } from "../api/server.js";
import { icPick } from "../components/icons.js";
import { ICO_NOTICE, openMarks } from "../components/nav.js";
import { changeList } from "../components/selection.js";
import { T_IC } from "../components/title-icons.js";
import { DLG } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { offerOf } from "../core/navigation.js";
import { afterWrite, save } from "../core/save.js";
import { D, MODE, state } from "../core/state.js";
import { yearDate, todayISO, norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, asText, html, doMerge, chunks, travar } from "../shared/lit.js";
import { shrinks } from "./list-photo.js";
import { renderList } from "./list.js";
import { joinWithAnd } from "./lists.js";
import { RESTOCK_PHOTO_FAILED } from "./restock.js";
import { PURCHASE, renderItinerary } from "./route.js";
import { renderPurchaseRows } from "./shopping.js";

// Opções › Lista de compras › Receitas do MemorIA: os ingredientes de uma folha de lá vêm para a lista
$('option-recipes').addEventListener('change', function(){
  state.repor.memoria = this.checked;
  save('Receitas do MemorIA' + (this.checked ? ': ligado' : ': desligado'));
});
/* =====: o Limite por mês da categoria do mercado, que o GerencIA diz por /api/limite. A chave e a categoria ficam em Opções › Lista de
   compras; no Roteiro, embaixo do total, quanto sobra e se a compra cabe. Não cabe: o que dá para deixar para depois, a começar pelo que
   ainda dura mais. ===== */
var LIM = null, LIM_T = 0, LIM_REQUESTING = false;
export function limitOf(){
  if (MODE === 'addon') return LIM;
  var h = todayISO().split('-').map(Number), cs = [{nome:'Mercado', gasto:520, limite:800}, {nome:'Restaurante', gasto:180, limite:300}];  // o exemplo
  return Object.assign({tem:true, ligado:true, aviso:'', ate:new Date(Date.UTC(h[0], h[1], 0)).toISOString().slice(0, 10), categorias:cs.map(function(c){ return c.nome; })},
    cs.filter(function(c){ return c.nome === state.repor.limite_cat; })[0] || cs[0]);
}
export function asksLimit(already){
  if (MODE !== 'addon' || LIM_REQUESTING || !already && LIM && Date.now() - LIM_T < 60000) return;
  LIM_REQUESTING = true;
  fetch('api/limite', {cache:'no-store', priority:'low'}).then(function(r){ return r.json(); }).then(function(j){
    var before = JSON.stringify(LIM);
    LIM_REQUESTING = false; LIM_T = Date.now(); LIM = j && typeof j === 'object' ? j : {};
    if (JSON.stringify(LIM) !== before){ renderLimitOp(); if (!DLG) renderItinerary(); }
  }).catch(function(){ LIM_REQUESTING = false; LIM_T = Date.now(); LIM = LIM || {}; });
}
export function renderLimitOp(){
  var on = state.repor.limite, l = on && limitOf() || {}, cs = arr(l.categorias), bom = on && l.limite > 0;
  $('option-limit').checked = on;
  $('option-limit-st').textContent = !on ? 'O Roteiro diz se a compra cabe no Limite por mês do GerencIA.' : l.aviso ? l.aviso
    : bom ? l.nome + ': ' + brl.format(l.gasto) + ' de ' + brl.format(l.limite) + ' neste mês.' : '';
  $('option-limit-st').className = 'ai-st' + (bom ? ' ok' : on && l.aviso ? ' error' : '');
  $('option-limit-g').hidden = !on || !cs.length;
  draw(chunks(cs.map(function(c){ return html`<button type="button" class="pick" data-v="${c}" aria-pressed="${c === l.nome}">${icPick(T_IC.tag)}<span>${c}</span></button>`; })), $('option-limit-cat'));
}
$('option-limit').addEventListener('change', function(){
  state.repor.limite = this.checked; LIM = null;
  var p = save('Limite do mercado' + (this.checked ? ': ligado' : ': desligado'));
  renderLimitOp(); renderItinerary();
  if (this.checked && p && p.then) p.then(function(){ asksLimit(true); });  // o servidor só lê o GerencIA com a chave já gravada
});
$('option-limit-cat').addEventListener('click', function(e){
  var b = e.target.closest('.pick'); if (!b || b.dataset.v === (limitOf() || {}).nome) return;
  state.repor.limite_cat = b.dataset.v;
  var p = save();
  if (MODE !== 'addon'){ renderLimitOp(); renderItinerary(); } else if (p && p.then) p.then(function(){ asksLimit(true); });
});
/* =====: cada item da lista que já existe no InventarIA diz quantos há e em que cômodo, com o Tirar da lista. O servidor compara os nomes
   (at_home_rules.py) e guarda a resposta de lá por 5 minutos. ===== */
export var HOME = null, HOME_T = 0, HOME_ASKING = false, HOME_NAMES = '', HOME_WAIT = false, HOME_SAID = {};
export function homeOf(name){
  if (!atHomeOn()) return null;
  if (MODE !== 'addon') return norm(name) === 'detergente 500 ml' ? {txt:'Tem 2, na Lavanderia', quais:''} : null;  // o exemplo
  return HOME && HOME.itens[name] || null;
}
// A pergunta que não chegou: o que já se sabia fica, e a opção diz que não deu para perguntar, e não que a casa não tem nada
function homeSilent(before){ return Object.assign({tem:true, total:0, itens:{}}, before, {aviso:'Não consegui perguntar ao InventarIA agora. Tento de novo em alguns minutos.'}); }
export function asksHome(already){
  if (MODE !== 'addon' || state.repor.sem_casa || HOME_ASKING) return;
  var names = state.lista.map(function(i){ return i.produto; }), k = JSON.stringify(names);
  if (!already && HOME && k === HOME_NAMES && Date.now() - HOME_T < 300000) return;
  HOME_ASKING = true;
  fetch('api/em-casa', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({nomes:names})}).then(function(r){ if (!r.ok) throw new Error(); return r.json(); }).then(function(j){
    var before = HOME && HOME.itens, staleList = HOME_NAMES ? JSON.parse(HOME_NAMES) : [];
    HOME_ASKING = false; HOME_T = Date.now(); HOME_NAMES = k;
    HOME = {tem:!!(j && j.tem), ligado:!!(j && j.ligado), aviso:j && j.aviso || '', total:j && j.total || 0, itens:j && j.itens && typeof j.itens === 'object' ? j.itens : {}};
    renderHomeOp();
    if (JSON.stringify(before) !== JSON.stringify(HOME.itens)) renderList();
    // o que acabou de entrar na lista e já existe em casa: dito na hora
    var newItem = before && names.filter(function(n){ return staleList.indexOf(n) < 0 && HOME.itens[n] && !HOME_SAID[n]; });
    names.forEach(function(n){ HOME_SAID[n] = true; });  // uma vez só: o Desfazer do Tirar da lista não avisa de novo
    if (newItem && newItem.length === 1) toastAlone(newItem[0] + ': ' + HOME.itens[newItem[0]].txt.charAt(0).toLowerCase() + HOME.itens[newItem[0]].txt.slice(1) + '.');
    if (JSON.stringify(state.lista.map(function(i){ return i.produto; })) !== k) asksHome();
  }).catch(function(){ HOME_ASKING = false; HOME_T = Date.now(); HOME_NAMES = k; HOME = homeSilent(HOME); renderHomeOp(); });
}
export function homeRow(x, opened){
  var c = homeOf(x.it.produto);
  return !c ? '' : html`<p class="i-choice-note i-house">${c.txt + (c.quais ? ' (' + c.quais + ')' : '')}. <button type="button" class="link" data-rm="${x.i}">${opened ? 'Tirar desta lista' : 'Tirar da lista'}</button></p>`;
}
export function renderHomeOp(){
  var on = atHomeOn(), c = MODE !== 'addon' ? {tem:true, aviso:'', total:128} : HOME, st = $('option-house-st');
  $('option-house').checked = on;
  st.textContent = !on ? 'A lista mostra o que a casa já tem, pelo InventarIA.' : !c ? '' : c.aviso || (c.total ? c.total.toLocaleString('pt-BR') + (c.total > 1 ? ' itens' : ' item') + ' no InventarIA.' : 'Nenhum item no InventarIA.');
  st.className = 'ai-st' + (on && c ? (c.aviso ? ' error' : c.total ? ' ok' : '') : '');
}
$('option-house').addEventListener('change', function(){
  state.repor.casa = this.checked; state.repor.sem_casa = !this.checked; HOME = null; HOME_NAMES = ''; HOME_WAIT = this.checked;  // a pergunta, só depois de gravar a chave
  var p = save('Já tem em casa' + (this.checked ? ': ligado' : ': desligado'));
  renderHomeOp(); renderList();
  if (this.checked && p && p.then) p.then(function(){ HOME_WAIT = false; asksHome(true); });
});
/* =====: na lista e no Comprar agora, a foto do que foi comprado por último (o consumível do InventarIA) com o preço pago; num item novo, a que a
   pessoa põe (fica em /data/fotos-item e ganha da outra) ===== */
export var PHOTOS = null, PHOTOS_T = 0, PHOTOS_REQUESTING = false, PHOTOS_K = '', PHOTOS_WAIT = false, PHOTO_FOR = null, NEW_PHOTO = '', PHOTO_GOES = null;
export function setNEWPHOTO(v) { return (NEW_PHOTO = v); }
var IC_CAMERA = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CAMERA)}</svg>`;
// {id, src, tit, sub} do item, ou null
export function photoOf(it){
  if (!it || !state.repor.fotos) return null;
  var f = PHOTOS && PHOTOS.itens[it.produto] || {}, myOwn = it.foto && !RESTOCK_PHOTO_FAILED['i:' + it.foto];
  if (!myOwn && (!f.foto || RESTOCK_PHOTO_FAILED[f.foto])) return null;
  return {id:myOwn ? 'i:' + it.foto : f.foto, src:myOwn ? 'api/foto-item?id=' + it.foto : 'api/reposicao/foto?id=' + encodeURIComponent(f.foto), tit:myOwn ? it.produto : f.nome || it.produto,
    sub:f.preco ? 'Última compra: ' + [brl.format(f.preco), f.loja, yearDate(f.dia)].filter(Boolean).join(' · ') : ''};
}
export function viewPhoto(f){ return {'data-ver-foto':f.src, 'data-ver-tit':f.tit, 'data-ver-sub':f.sub || '', 'aria-label':'Ver foto de ' + f.tit, title:'Ver foto maior'}; }
export function asksPhotos(already){
  if (MODE !== 'addon' || !state.repor.fotos || PHOTOS_REQUESTING) return;
  var names = state.lista.map(function(i){ return i.produto; }), k = JSON.stringify(names);
  if (!already && PHOTOS && k === PHOTOS_K && Date.now() - PHOTOS_T < 300000) return;
  PHOTOS_REQUESTING = true;
  fetch('api/fotos-da-lista', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({nomes:names})}).then(function(r){ if (!r.ok) throw r; return r.json(); }).then(function(j){
    var before = JSON.stringify(PHOTOS && PHOTOS.itens);
    PHOTOS_REQUESTING = false; PHOTOS_T = Date.now(); PHOTOS_K = k; PHOTOS = Object.assign({itens:{}}, j);
    renderPhotosOp();
    if (before !== JSON.stringify(PHOTOS.itens)) renderList();
    if (JSON.stringify(state.lista.map(function(i){ return i.produto; })) !== k) asksPhotos();
  }).catch(function(){ PHOTOS_REQUESTING = false; PHOTOS_T = Date.now(); PHOTOS_K = k; PHOTOS = PHOTOS || {tem:true, aviso:'', total:0, itens:{}}; });
}
export function renderPhotosOp(){
  var on = state.repor.fotos, c = MODE !== 'addon' ? {tem:true, aviso:'', total:14} : PHOTOS, st = $('option-photos-st');
  $('option-photos').checked = on;
  st.textContent = !on ? 'A lista e o Comprar agora mostram a foto de cada produto.' : !c ? '' : c.aviso || (c.total ? c.total.toLocaleString('pt-BR') + (c.total > 1 ? ' consumíveis' : ' consumível') + ' com foto no InventarIA. ' : '') + 'Num item sem foto, ponha a sua em Mais ações.';
  st.className = 'ai-st' + (on && c ? (c.aviso ? ' error' : ' ok') : '');
  $('add-photo').hidden = !on || MODE !== 'addon';
}
$('option-photos').addEventListener('change', function(){
  state.repor.fotos = this.checked; PHOTOS = null; PHOTOS_K = ''; PHOTOS_WAIT = this.checked;  // a pergunta, só depois de gravar a chave
  var p = save('Foto do que vocês compram' + (this.checked ? ': ligado' : ': desligado'));
  renderPhotosOp(); renderList();
  if (this.checked && p && p.then) p.then(function(){ PHOTOS_WAIT = false; asksPhotos(true); });
});
document.addEventListener('error', function(e){  // a foto do Comprar agora que não abre: fica o desenho do item
  var im = e.target, b = im && im.closest && im.closest('.purchase-photo'); if (!b || !PURCHASE) return;
  RESTOCK_PHOTO_FAILED[im.dataset.foto] = true;
  delete PURCHASE.fotos[b.parentNode.querySelector('.purchase-l').dataset.cp]; renderPurchaseRows();
}, true);
// o botão que põe também tira
export function photoButton(x){
  return !state.repor.fotos ? '' : x.it.foto ? html`<button type="button" class="ghost big ic-btn" data-tira-foto="${x.i}">${IC_CAMERA}Tirar a foto</button>`
    : html`<button type="button" class="ghost big ic-btn" data-por-foto="${x.it.produto}">${IC_CAMERA}Pôr foto</button>`;
}
function sendPhoto(f){  // a página manda pequena: 900 px no lado maior
  return shrinks(f, 900, 0.78).catch(function(){ throw Error('Não consegui abrir essa foto. Tente outra.'); }).then(function(d){
    return fetch('api/foto-item', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({foto:d})}).catch(function(){ throw Error(noHA()); });
  }).then(function(r){ return r.json().catch(function(){ return {}; }); }).then(function(j){ if (!j.id) throw Error(j.erro || noHA()); return j.id; });
}
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-por-foto], [data-tira-foto]'); if (!b) return;
  if (b.dataset.tiraFoto != null){
    var it = state.lista[+b.dataset.tiraFoto]; if (!it) return;
    changeList(function(){ delete it.foto; return 'Foto tirada de ' + it.produto; }); return;
  }
  if (MODE !== 'addon'){ toast('No Home Assistant, a foto do item entra por aqui.'); return; }
  PHOTO_FOR = b.dataset.porFoto; $('item-photo-file').value = ''; $('item-photo-file').click();
});
$('item-photo-file').addEventListener('change', function(){
  var f = this.files && this.files[0], to = PHOTO_FOR; if (!f || to == null) return;
  if (!to){  // a janela Novo item
    travar($('new-photo-bt'));
    PHOTO_GOES = sendPhoto(f).then(function(id){ NEW_PHOTO = id; }, function(er){ toast(er.message); }).then(function(){ PHOTO_GOES = null; $('new-photo-bt').disabled = false; renderNewPhoto(); });
    return;
  }
  sendPhoto(f).then(function(id){
    var it = state.lista.filter(function(i){ return i.produto === to; })[0];
    if (it) changeList(function(){ it.foto = id; return 'Foto em ' + it.produto; });
  }).catch(function(er){ toast(er.message); });
});
export function renderNewPhoto(){
  var v = $('new-photo-view');
  v.hidden = !NEW_PHOTO;
  draw(NEW_PHOTO ? html`<div class="photo-th"><img src="api/foto-item?id=${NEW_PHOTO}" alt="A foto do item"><button type="button" class="photo-rm" aria-label="Tirar a foto">×</button></div>` : '', v);
  $('new-photo-bt').querySelector('span').textContent = NEW_PHOTO ? 'Trocar a foto' : 'Escolher foto';
  $('add-photo').querySelector('.fl-val').textContent = NEW_PHOTO ? '· 1 foto' : '· Nenhuma';
}
$('new-photo-view').addEventListener('click', function(e){ if (e.target.closest('.photo-rm')){ NEW_PHOTO = ''; renderNewPhoto(); } });
/* =====: cada item que alguém da casa não pode comer, pelas Alergias da pessoa no CronologIA. O nome diz o que é («Leite»), e o código de barras, o
   que a base aberta sabe (allergy_rules.py). Sem saber: «Leia o rótulo». ===== */
// Ligam sozinhos quando há alguém com algo marcado, aqui ou no CronologIA; o desligado à mão fica desligado
// ligam sozinhos quando há o que mostrar (o servidor diz), como os avisos de alergia
function atHomeOn(){ return !state.repor.sem_casa && (state.repor.casa || MODE === 'addon' && !!HOME && !!HOME.ligado); }
function genericOn(){ return !state.repor.sem_generico && (state.repor.generico || MODE === 'addon' && !!GEN && !!GEN.ligado); }
function allergyOn(){ return !state.repor.sem_alergia && (MODE !== 'addon' ? state.repor.alergia : !ALLERG || ALLERG.ligado); }
export var ALLERG = null, ALLERG_T = 0, ALLERG_ASKING = false, ALLERG_K = '', ALLERG_WAIT = false, ALLERG_SAID = {};
function allergyOf(name){
  if (!allergyOn()) return null;
  if (MODE !== 'addon') return /^(leite|iogurte|queijo)/.test(norm(name)) ? {txt:'Tem leite: Davi não pode.', curto:'Tem leite', tipo:'tem'} : null;  // o exemplo
  return ALLERG && ALLERG.itens[name] || null;
}
function allergyItems(){ return state.lista.map(function(i){ return {produto:i.produto, ean:i.ean, setor:i.setor}; }); }
export function asksAllergy(already){
  if (MODE !== 'addon' || state.repor.sem_alergia || ALLERG_ASKING) return;
  var items = allergyItems(), k = JSON.stringify(items);
  if (!already && ALLERG && k === ALLERG_K && Date.now() - ALLERG_T < 300000) return;
  ALLERG_ASKING = true;
  fetch('api/alergias', {method:'POST', headers:{'Content-Type':'application/json'}, body:k.length > 2 ? '{"itens":' + k + '}' : '{"itens":[]}'}).then(function(r){ return r.json(); }).then(function(j){
    var before = ALLERG && ALLERG.itens, staleList = ALLERG_K ? JSON.parse(ALLERG_K).map(function(i){ return i.produto; }) : [];
    ALLERG_ASKING = false; ALLERG_T = Date.now(); ALLERG_K = k;
    ALLERG = {ligado:!!(j && j.ligado), de_la:arr(j && j.de_la), ofertas:j && j.ofertas || {}, aviso:j && j.aviso || '', pessoas:arr(j && j.pessoas), itens:j && j.itens && typeof j.itens === 'object' ? j.itens : {}};
    renderAllergyOp(); renderFoodPeople();
    if (JSON.stringify(before) !== JSON.stringify(ALLERG.itens)) renderList();
    if (Object.keys(ALLERG.ofertas).length) renderScreenOffers();
    // o que acabou de entrar na lista: dito na hora, uma vez só
    var names = items.map(function(i){ return i.produto; });
    var newItem = before && names.filter(function(n){ return staleList.indexOf(n) < 0 && ALLERG.itens[n] && ALLERG.itens[n].tipo !== 'rotulo' && !ALLERG_SAID[n]; });
    names.forEach(function(n){ ALLERG_SAID[n] = true; });
    if (newItem && newItem.length === 1){ var spoken = ALLERG.itens[newItem[0]].txt; afterWrite(function(){ toastAlone(newItem[0] + ': ' + spoken.charAt(0).toLowerCase() + spoken.slice(1)); }); }
    if (j && j.falta > 0 || JSON.stringify(allergyItems()) !== k) asksAllergy(true);
  }).catch(function(){ ALLERG_ASKING = false; ALLERG_T = Date.now(); ALLERG_K = k; ALLERG = ALLERG || {ligado:false, de_la:[], ofertas:{}, aviso:'', pessoas:[], itens:{}}; });
}
export function allergyRow(x){
  var a = allergyOf(x.it.produto);
  return a ? html`<p class="i-choice-note i-allergy${a.tipo === 'tem' ? ' has' : ''}">${ICO_NOTICE}<span>${a.txt}</span></p>` : '';
}
export function allergyChip(name){
  var a = allergyOf(name);
  return a ? html` <span class="chip allergy${a.tipo === 'tem' ? ' has' : ''}">${a.curto}</span>` : '';
}
/* O aviso de uma oferta, pelo nome do produto */
export function offerAllergy(o){ var a = allergyOn() && ALLERG && ALLERG.ofertas[o.produto]; return a ? html`<span class="chip allergy${a.tipo === 'tem' ? ' has' : ''}" title="${a.txt}">${a.txt}</span>` : ''; }
export function renderAllergyOp(){
  var on = allergyOn(), c = MODE !== 'addon' ? {aviso:'', pessoas:['Davi']} : ALLERG, st = $('option-allergy-st');
  $('option-allergy').checked = on;
  st.textContent = !on ? 'A lista avisa quando alguém não pode comer o produto.' : !c ? '' : c.aviso || (c.pessoas.length ? 'De ' + joinWithAnd(c.pessoas) + '. Sem aviso não quer dizer que pode: leia o rótulo.' : '');
  st.className = 'ai-st' + (on && c ? (c.aviso ? ' error' : c.pessoas.length ? ' ok' : '') : '');
}
$('option-allergy').addEventListener('change', function(){
  state.repor.alergia = this.checked; state.repor.sem_alergia = !this.checked; ALLERG = null; ALLERG_K = ''; ALLERG_WAIT = this.checked;  // a pergunta, só depois de gravar a chave
  var p = save('Avisos do que não pode comer' + (this.checked ? ': ligado' : ': desligado'));
  renderAllergyOp(); renderList();
  if (this.checked && p && p.then) p.then(function(){ ALLERG_WAIT = false; asksAllergy(true); });
});
/* =====: embaixo do remédio, quantos genéricos há com a mesma substância e dose, o mais barato que as farmácias já mostraram e o preço máximo por
   lei do estado da casa. A conta é do servidor (cmed.py, a tabela da Anvisa); o preço acima do máximo fica vermelho. Trocar é da pessoa: o Procurar
   genéricos abre a janela das marcas com o nome do genérico. ===== */
export var GEN = null, GEN_T = 0, GEN_REQUESTING = false, GEN_K = '', GEN_WAIT = false, GEN_CLOCK = null;
export var GEN_RECIPE = 'Com receita, a troca é com o farmacêutico ou o médico.';
function genericOf(name){
  if (!genericOn()) return null;
  if (MODE !== 'addon') return /\d ?mg\b/.test(name) ? {genericos:6, receita:true, maximo:38.2, quantos:'', acima:[], acima_nomes:[], mais_barato:null, busca:name} : null;  // o exemplo
  return GEN && GEN.itens[name] || null;
}
function genKey(){ return JSON.stringify([allergyItems(), D ? offerOf() : '']); }
export function asksGenerics(already, again){
  if (MODE !== 'addon' || state.repor.sem_generico || GEN_REQUESTING) return;
  var k = genKey();
  if (!already && GEN && k === GEN_K && Date.now() - GEN_T < 300000) return;
  GEN_REQUESTING = true; clearTimeout(GEN_CLOCK);
  fetch('api/genericos', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({itens:allergyItems(), de_novo:!!again})}).then(function(r){ return r.json(); }).then(function(j){
    var before = GEN && JSON.stringify(GEN.itens);
    GEN_REQUESTING = false; GEN_T = Date.now(); GEN_K = k;
    GEN = {aviso:j && j.aviso || '', buscando:!!(j && j.buscando), tabela:j && j.tabela || '', velha:!!(j && j.velha), pagina:j && j.pagina || '', uf:j && j.uf || '', icms:j && j.icms || null, itens:j && j.itens && typeof j.itens === 'object' ? j.itens : {}};
    renderGenericOp();
    if (before !== JSON.stringify(GEN.itens)) renderList();
    if (GEN.buscando) GEN_CLOCK = setTimeout(function(){ if (document.hidden) GEN_T = 0; else asksGenerics(true); }, 4000);  // a tabela está baixando
    else if (genKey() !== k) asksGenerics(true);
  }).catch(function(){ GEN_REQUESTING = false; GEN_T = Date.now(); GEN_K = k; GEN = GEN || {aviso:'', itens:{}}; });
}
export function aboveCls(x, network){
  var g = network && genericOf(x.it.produto);
  return g && g.acima.indexOf(network) >= 0 ? ' above' : '';
}
export function genericRow(x){
  var g = genericOf(x.it.produto), h = '';
  if (!g) return '';
  h = doMerge(h, g.genericos ? html`<p class="i-choice-note i-gen num">Há ${g.genericos === 1 ? '1 genérico' : g.genericos + ' genéricos'} com a mesma substância e dose.${
    g.mais_barato ? html` O mais barato, <b>${brl.format(g.mais_barato.preco)}</b> (${g.mais_barato.loja}).` : ''} <button
    type="button" class="link" data-generico="${x.i}" aria-label="Procurar genéricos de ${x.it.produto}">Procurar genéricos</button>${g.receita ? html`<br>${GEN_RECIPE}` : ''}</p>` : '');
  h = doMerge(h, g.maximo ? html`<p class="i-choice-note i-max num">Preço máximo por lei${g.tabela_velha ? ' (tabela de ' + g.tabela_velha + ')' : ''}: <b>${brl.format(g.maximo)}</b>${g.quantos ? ' (' + asText(g.quantos) + ')' : ''}.${
    g.acima_nomes.length ? html` <span class="i-above">Acima dele: ${joinWithAnd(g.acima_nomes)}.</span>${g.conferir ? ' Confira se é o mesmo laboratório.' : ''}` : ''}</p>` : '');
  return h;
}
function rateText(rate){ return rate.replace('.', ',') + '%'; }
// o ICMS do estado da casa: o da tabela ou um dos que a planilha da Anvisa tem
function renderRate(rate){
  var own = rate && rate.opcoes.indexOf(state.repor.icms) >= 0 ? state.repor.icms : '';
  $('option-icms-g').hidden = !rate;
  if (!rate) return;
  draw(html`<option value="">O da tabela</option>${rate.opcoes.map(function(r){ return html`<option value=${r}>${rateText(r)}</option>`; })}`, $('option-icms'));
  $('option-icms').value = own;
  $('option-icms-st').textContent = 'Muda o preço máximo por lei. Na tabela de ' + yearDate(rate.conferida) + ', é ' + rateText(rate.tabela) + '.';
}
$('option-icms').addEventListener('change', function(){
  state.repor.icms = this.value || undefined;
  var p = save('ICMS do remédio: ' + (this.value ? rateText(this.value) : 'o da tabela'));
  if (p && p.then) p.then(function(){ asksGenerics(true); });
});
// Na página solta, o ICMS de hoje do estado inventado, pela tabela que veio com o módulo
function icmsOf(uf){ return icms.data.geral.filter(function(r){ return r.uf === uf && r.desde <= todayISO(); }).pop().icms; }
export function renderGenericOp(){
  var on = genericOn(), c = MODE !== 'addon' ? {tabela:'2026-12-24', uf:'ES', icms:{tabela:icmsOf('ES'), conferida:icms.updated, opcoes:['12', '17', '17.5', '18', '19', '19.5', '20', '20.5', '21', '22', '22.5', '23']}} : GEN, st = $('option-generic-st');
  renderRate(on && c && c.icms);
  $('option-generic').checked = on;
  var old = on && c && c.tabela && c.velha;
  st.textContent = !on ? 'Os genéricos do remédio da lista e o preço máximo por lei, pela tabela da Anvisa.' : !c ? ''
    : !c.tabela ? (c.buscando ? 'Baixando a tabela da Anvisa…' : c.aviso || '')
    : !c.uf ? 'Salve o CEP em Configurações › Casa para ver o preço máximo do seu estado.' : 'Tabela da Anvisa de ' + yearDate(c.tabela) + ', com o preço máximo de ' + c.uf + '.'
      + (old ? ' Ela tem mais de 60 dias, e um preço pode ter mudado.' : '');
  $('option-generic-old').hidden = !old;
  if (old) $('option-generic-old').href = c.pagina;
  st.className = 'ai-st' + (on && c ? (c.tabela && c.uf && !old ? ' ok' : c.tabela || c.aviso && !c.buscando ? ' error' : '') : '');
}
$('option-generic').addEventListener('change', function(){
  state.repor.generico = this.checked; state.repor.sem_generico = !this.checked; GEN = null; GEN_K = ''; GEN_WAIT = this.checked;  // a pergunta, só depois de gravar a chave
  clearTimeout(GEN_CLOCK);
  var p = save('O mesmo remédio, mais barato' + (this.checked ? ': ligado' : ': desligado'));
  renderGenericOp(); renderList();
  if (this.checked && p && p.then) p.then(function(){ GEN_WAIT = false; asksGenerics(true, true); });
});
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-generico]'), it = b && state.lista[+b.dataset.generico], g = it && genericOf(it.produto);
  if (!g) return;
  if (MODE !== 'addon'){ searchPrice(it.produto); return; }
  if (!state.cep){ toast('Salve o CEP em Configurações › Casa antes de buscar.'); return; }
  travar(b);
  fetch('api/marcas', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({item:g.busca, genericos_de:it.produto})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui começar a busca. Tente de novo.'); return j; }); })
    .then(function(j){ b.disabled = false; openMarks(g.busca, j, {produto:it.produto, receita:g.receita}); })
    .catch(function(err){ b.disabled = false; toast(errorMsg(err)); });
});
