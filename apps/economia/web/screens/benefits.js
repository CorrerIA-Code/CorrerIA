/* Os benefícios. */
import suggestedNames from "../../app/tables/suggested-names.json";
import { noHA, toast } from "../api/server.js";
import { shortWhen } from "../components/ai-usage.js";
import { openDialog } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { isTracking } from "../core/save.js";
import { SUBS, D, G, STORE, MKT, MODE, state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { ICO_OPEN, IC_TAKE, IC_MEDICINE, openLink } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, asText, html, live, nothing, chunks } from "../shared/lit.js";
import { storeKey, host, renderStores } from "./stores.js";

// O clube de cada rede, com o preço de membro na loja ou no app: da tabela do servidor (o official_tables.py) ou, sem ele, da que veio com o módulo. Os outros vêm
// marcados pela busca com IA ("Clube" nas fontes). Sem nome: clube só de pontos ou cartão, que não muda o preço da prateleira
var CLUBS = suggestedNames.data.clubes;
export function setCLUBES(v) { return (CLUBS = arr(v).length ? v : suggestedNames.data.clubes); }
function clubOf(c, l){
  var n = ' ' + norm(G[l.rede].nome) + ' ';
  var club = CLUBS.filter(function(x){ return x.redes.some(function(network){ return n.indexOf(' ' + network + ' ') >= 0; }); })[0];
  if (club) return club.nome || null;
  return arr(c.contas).some(function(a){ return a.rede === l.rede; }) || arr(l.fontes).indexOf('Clube') >= 0 ? 'tem' : '';
}
export var SVG_CLUB = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TICKET)}</svg>`;
export function clubHtml(c, l){
  if (!/^(farmacias|mercados|petshops)$/.test(c.id)) return '';
  var k = clubOf(c, l), partner = state.clubes.indexOf(l.rede) >= 0, rb = BEN_CLUBS[storeKey(G[l.rede].nome)];
  // Os benefícios que a IA achou valem sobre a lista do app (o clube de pontos ganha o botão depois deles)
  var has = rb ? !!(rb.clube || arr(rb.beneficios).length) : k !== null;
  if (!has && !partner) return '';
  // Um botão do app com a caixinha de marcar, para ficar claro que o toque diz que você é do clube (o preço de sócio passa a valer); com o nome do
  // clube quando a busca sabe
  var labelText = 'Sou do ' + (rb && rb.clube ? rb.clube : k && k !== 'tem' ? k : 'clube');
  return html`<button type="button" class="ghost big ic-btn store-btn club" data-clube="${l.rede}" aria-pressed="${partner}" aria-label="${labelText + ': ' + G[l.rede].nome}" title="${labelText}">${
    smallBox(partner)}Sou do clube</button>`;
}
function smallBox(on){ return html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SQUARE)}${on ? desenhoSvg(icons.CHECK) : ''}</svg>`; }
// Nas lojas online, a assinatura com frete grátis (Prime, Meli+, Clube iFood) é o Sou do clube da linha, como nas outras
export function subscriptionHtml(name){
  var n = norm(name || ''), m = MKT.filter(function(x){ return n.indexOf(norm(x.nome)) === 0; })[0], a = m && SUBS.filter(function(x){ return x.loja === m.id; })[0];
  if (!a) return '';
  var id = a.id, on = state.online.assinaturas.indexOf(id) >= 0;
  return html`<button type="button" class="ghost big ic-btn store-btn club" data-assin="${id}" aria-pressed="${on}" aria-label="${'Sou do ' + a.nome + ': ' + name}" title="${'Sou do ' + a.nome}">${
    smallBox(on)}Sou do clube</button>`;
}
// Benefícios do clube: a IA procura o que o clube da loja dá (guardado no servidor, por loja); com a IA ligada
export var BEN_CLUBS = {}, CLUB_SEARCH = null, CLUB_OPEN = {};
export function setBENCLUBS(v) { return (BEN_CLUBS = v); }
export var SITE_SEARCHES = {};
export function setSITESEARCHES(v) { return (SITE_SEARCHES = v); }  // {loja: a busca do site, com {} no lugar das palavras}, das lojas em que ela funcionou no teste
export var LOVED = {};
export function setLOVED(v) { return (LOVED = v); }  // {produto: {nome, porque?, redes}}, os amados do InventarIA (o servidor diz quais lojas têm o amado)
export var ICO_LOVED = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.HEART)}</svg>`;
// o coração com o porquê e, com preço, a conta do amado contra o mais barato do item (os preços do mesmo tamanho): o que está na lista oficial do
// programa (o farmacia_popular.py: pelo código de barras ou pelo nome com a dose). A etiqueta vai no item, na Reposição e na oferta; a janela diz o
// que levar
export var FP = {itens:{}, ofertas:{}};
export function storeFree(fp){ FP = fp && fp.itens ? fp : {itens:{}, ofertas:{}}; }
export function freeOf(name){ return FP.itens[norm(name)] || null; }
var FREE_CHIP = html`<span class="chip seal" title="Na Farmácia Popular">De graça</span>`;
export function freeChip(g){ return g ? html` ${FREE_CHIP}` : ''; }
export function freeRow(name, offer){
  return !(offer ? FP.ofertas[name] : freeOf(name)) ? '' : html`<p class="i-choice-note">${FREE_CHIP} na Farmácia Popular. <button type="button" class="link" data-gratis="${name}" data-of=${offer ? '1' : nothing}>O que levar</button></p>`;
}
export function htmlFree(g, cls){
  return html`<div class="window-field"><span class="window-heading">${IC_MEDICINE}De graça na Farmácia Popular</span><p class="notice-prod"><b>${g.nome}</b><small>Para ${g.para} · lista de ${FP.lista}</small></p><p
    class="hint">${g.codigo ? 'Este produto está na lista do programa.' : 'O programa tem este remédio nesta dose. Pergunte na farmácia quais marcas saem de graça.'}</p></div><div
    class="window-field"><span class="window-heading">${IC_TAKE}O que levar</span><ol class="instructions"><li>Documento com foto e CPF.</li><li>Receita médica na validade, do SUS ou particular.</li></ol></div>${FP.farmacias ? html`<div
    class="row-form">${openLink({url:FP.farmacias}, cls + ' ic-btn', html`${ICO_OPEN}Ver farmácias do programa`)}</div>` : html`<p class="hint" id="fpNoSearch">Procure na fachada a placa <b>Aqui tem Farmácia Popular</b>.</p>`}`;
}
function openFree(name, offer){
  var g = offer ? FP.ofertas[name] : freeOf(name); if (!g) return;
  openDialog(name, '', html`<div class="brand-body">${htmlFree(g, 'btn')}</div>`);
  draw(IC_MEDICINE, $('window-ic'));
}
document.addEventListener('click', function(e){ var b = e.target.closest('[data-gratis]'); if (b) openFree(b.dataset.gratis, !!b.dataset.of); });
export function lovedBlock(x, p){
  var am = LOVED[x.it.produto];
  if (!am) return '';
  var who = norm(am.nome) === norm(x.it.produto) ? '' : ' ' + asText(am.nome);
  var h = html`<p class="i-loved">${ICO_LOVED}<span>Vocês amam${who}${am.porque ? ': ' + asText(am.porque) : ''}</span></p>`;
  var a = (p || []).filter(function(y){ return arr(am.redes).indexOf(y.id) >= 0; })[0], best = (p || [])[0];
  if (!a || !best) return h;
  if (a === best) return html`${h}<p class="i-loved num"><span>O que vocês amam é o mais barato: <b>${brl.format(a.v)}</b> (${G[a.id].nome}).</span></p>`;
  var pct = Math.round((a.v - best.v) / best.v * 100);
  return html`${h}<p class="i-loved num"><span>O que vocês amam sai <b>${brl.format(a.v)}</b> (${G[a.id].nome}), ${pct}% a mais que o mais barato: ${
    brl.format(best.v)}${best.obs ? ', ' + asText(best.obs) : ''}.</span></p>`;
}
export var SAVED_YES = {};
export function setSAVEDYES(v) { return (SAVED_YES = v); }  // {item: {em, itens}}, os similares que uma busca de antes achou (o servidor guarda)
// O nome que cada similar vira na lista (o itemName), para o Pôr na lista dele dizer Tirar da lista quando ele já está nela
export var YES_NAME = {};
// O nome da loja também das online que a busca ainda não trouxe (mkt:amazon), para os benefícios (Prime, Meli+)
export function storeName(rid){ return G[rid] ? G[rid].nome : ((MKT.filter(function(m){ return 'mkt:' + m.id === rid; })[0]) || {}).nome || ''; }
// O horário da loja só quando é um horário ("Aberta até 22h", "Seg-Sex 9h-19h", "24 horas"); "Online" não é
export function scheduleOf(l){ var h = String(l.horario || '').trim(); return /\d|fechad|abert/i.test(h) ? h : ''; }
export function benefitsHtml(c, l){
  if (c && !/^(farmacias|mercados|petshops|online)$/.test(c.id)) return '';
  var k = c ? clubOf(c, l) : '', name = storeName(l.rede), r = BEN_CLUBS[storeKey(name)];
  if (CLUB_SEARCH === l.rede) return html`<span class="testing">Procurando os benefícios…</span>`;
  if (k === null && !r) return '';
  if (!r) return '';  // O Benefícios do clube fica nos botões da loja
  // O botão Benefícios fica sempre nos botões da loja (os benefícios mudam: procura de novo daqui a meses); aqui, só o que foi achado. Sem clube,
  // nada (o aviso da procura já disse)
  if (!r.clube && !arr(r.beneficios).length) return '';
  var rows = chunks(arr(r.beneficios).map(function(b){ return html`<li><b>${b.titulo}</b>${b.detalhe ? ' ' + asText(b.detalhe) : ''}</li>`; }));
  var extra = chunks([r.custo ? 'Custo: ' + r.custo : '', r.como_entrar ? 'Como entrar: ' + r.como_entrar : ''].filter(Boolean).map(function(t){ return html`<li>${t}</li>`; }));
  var tit = 'Benefícios ' + (r.clube ? 'do ' + r.clube : 'do clube');
  return html`<details class="source-detail club-ben" ?open=${live(!!(CLUB_OPEN[l.rede]))} data-clube-det="${l.rede}"><summary>${tit}${
    r.em ? ' · ' + asText(shortWhen(r.em)) : ''}</summary><div class="fd-box">${chunks([rows, extra]) ? html`<ul>${rows}${extra}</ul>` : ''}${
    r.fonte ? html`<a class="linkbtn" href="${r.fonte}" target="_blank" rel="noopener">Fonte: ${host(r.fonte)}</a>` : ''}</div></details>`;
}
// lote (o Benefícios de todas): sem o aviso de cada loja e sem abrir os benefícios dela; devolve o erro, ou '' quando deu certo
export function searchBenefits(rid, batch){
  if (MODE !== 'addon'){ toast('No Home Assistant, a IA procura os benefícios do clube desta loja.'); return Promise.resolve('fora'); }
  var name = storeName(rid), cat = G[rid] ? (D.categorias.filter(function(c){ return c.id === G[rid].cat; })[0]) || {} : null, k = cat ? clubOf(cat, STORE[rid] || {rede:rid}) : '';
  CLUB_SEARCH = rid; if (!batch) CLUB_OPEN[rid] = true; renderStores();
  return fetch('api/clube/beneficios', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({nome:name, clube:k && k !== 'tem' ? k : ''})})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){
      CLUB_SEARCH = null;
      if (!x.ok){ if (!batch) toast(x.j.erro || 'Não consegui procurar agora. Tente de novo.'); renderStores(); return x.j.erro || 'Não consegui procurar agora. Tente de novo.'; }
      BEN_CLUBS[storeKey(name)] = x.j; renderStores();
      if (!batch) toast(x.j.clube || arr(x.j.beneficios).length ? 'Benefícios ' + (x.j.clube ? 'do ' + x.j.clube : 'do clube') + ' guardados' : 'Não achei clube de vantagens em ' + name);
      return '';
    })
    .catch(function(){ CLUB_SEARCH = null; if (!batch) toast(noHA()); renderStores(); return noHA(); });
}
// Benefícios de todas: as lojas que você acompanha nas abas com clube (uma por rede, pelo nome), menos as procuradas nos últimos 60 dias (o
// CLUB_DAYS do servidor; o Benefícios de cada loja procura de novo); uma de cada vez, com Parar
export var BEN_BATCH = null, BEN_DAYS = 60;
function benefitStores(){
  var sights = {}, ids = [], stale = Date.now() - BEN_DAYS * 864e5;
  var put = function(rid){
    var n = storeName(rid), k = n && storeKey(n), r = k && BEN_CLUBS[k];
    if (!k || sights[k]) return; sights[k] = 1;
    if (r && r.em && Date.parse(r.em) > stale) return;
    ids.push(rid);
  };
  D.categorias.forEach(function(c){
    if (!/^(farmacias|mercados|petshops|online)$/.test(c.id) || state.categorias.indexOf(c.id) < 0) return;
    arr(c.lojas).toSorted(function(a, b){ return (a.distancia_km == null ? 99 : a.distancia_km) - (b.distancia_km == null ? 99 : b.distancia_km); })
      .forEach(function(l){ if (G[l.rede] && isTracking(l.rede)) put(l.rede); });
  });
  if (state.categorias.indexOf('online') >= 0) state.online.marketplaces.forEach(function(id){ put('mkt:' + id); });
  return ids;
}
function renderAllBenefits(msg){
  var b = $('benefit-all'), m = $('benefit-all-msg');
  b.querySelector('span').textContent = BEN_BATCH ? 'Parar' : 'Benefícios de todas';
  b.setAttribute('aria-pressed', BEN_BATCH ? 'true' : 'false');
  if (msg != null){ m.textContent = msg; m.hidden = !msg; }
}
export function allBenefits(){
  if (BEN_BATCH){ BEN_BATCH.parar = true; renderAllBenefits('Parando depois desta loja…'); return; }
  if (MODE !== 'addon'){ toast('No Home Assistant, a IA procura os benefícios do clube de todas as lojas.'); return; }
  if (CLUB_SEARCH) return;
  var ids = benefitStores();
  if (!ids.length){ toast('Os benefícios de todas as lojas já foram procurados nos últimos ' + BEN_DAYS + ' dias.'); return; }
  var batch = BEN_BATCH = {parar:false}, i = 0, with_ = 0;
  var end = function(msg){ BEN_BATCH = null; renderAllBenefits(msg); renderStores(); };
  var nextOne = function(){
    if (batch.parar || i >= ids.length){
      var doneList = i;
      return end(doneList ? 'Benefícios procurados em ' + doneList + (doneList === 1 ? ' loja' : ' lojas') + (with_ ? ': ' + with_ + ' com clube.' : '. Nenhuma com clube.') : '');
    }
    var rid = ids[i];
    renderAllBenefits('Procurando os benefícios: ' + (i + 1) + ' de ' + ids.length + ' · ' + storeName(rid));
    searchBenefits(rid, true).then(function(error){
      if (error){ return end(error); }
      var r = BEN_CLUBS[storeKey(storeName(rid))];
      if (r && (r.clube || arr(r.beneficios).length)) with_++;
      i++; nextOne();
    });
  };
  nextOne();
}
