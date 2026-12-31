/* O preço dos combustíveis. */
import { noHA, toast } from "../api/server.js";
import { comma } from "../components/custom-field.js";
import { appliesFolds } from "../components/folds.js";
import { T_IC, bIc } from "../components/title-icons.js";
import { $, arr, brl } from "../core/boot.js";
import { COMB_KINDS, MODE, state, ui } from "../core/state.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, asText, html, doMerge, nothing, renderAfter } from "../shared/lit.js";
import { foldTxt, hasAll } from "./ai-memory.js";
import { renderStoresOp } from "./settings-options.js";

// Mais › Combustíveis: os preços dos postos da cidade pela pesquisa semanal da ANP. O servidor só baixa o arquivo quando alguém pede (o botão) e
// guarda só a cidade; buscando, a tela pergunta de novo a cada 3 s.
export var COMB = null, COMB_T = null, COMB_ERROR = '';
export function setCOMB(v) { return (COMB = v); }
export function setCOMBERROR(v) { return (COMB_ERROR = v); }
var COMB_EX = {cidade:'Exemplópolis', uf:'EX', buscado_em:'2026-11-24T09:00:00+00:00', buscando:false, erro:'', fonte:'https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis', produtos:[
  {produto:'gasolina', nome:'Gasolina', data:'2026-11-23', media:6.09, n:2, postos:[{posto:'Posto Da Ana', bairro:'Centro', rua:'Rua Das Flores 10', preco:5.99, data:'2026-11-23', km:1.2}, {posto:'Posto Do Beto', bairro:'Jardim', rua:'Rua Do Sol 20', preco:6.19, data:'2026-11-23', km:4.6}]},
  {produto:'etanol', nome:'Etanol', data:'2026-11-23', media:4.19, n:1, postos:[{posto:'Posto Da Ana', bairro:'Centro', rua:'Rua Das Flores 10', preco:4.19, data:'2026-11-23', km:1.2}]}]};
// o exemplo com a Distância (a do Onde): só os postos no raio, com o km
function combEx(){
  var r = state.raio_km || 2, ps = [];
  COMB_EX.produtos.forEach(function(p){
    var xs = p.postos.filter(function(x){ return x.km <= r; });
    if (xs.length) ps.push({produto:p.produto, nome:p.nome, data:p.data, media:p.media, n:xs.length, postos:xs});
  });
  return {cidade:COMB_EX.cidade, uf:COMB_EX.uf, buscado_em:COMB_EX.buscado_em, buscando:false, erro:'', raio_km:r, produtos:ps};
}
export function loadsFuel(fetchData){
  if (MODE !== 'addon'){ COMB = fetchData ? combEx() : (COMB || {cidade:'Exemplópolis', produtos:[], buscando:false, erro:''}); renderFuel(); return; }
  clearTimeout(COMB_T);
  if (!COMB && !COMB_ERROR) renderFuel();
  fetch('api/combustivel' + (fetchData ? '?buscar=1' : ''), {cache:'no-store'}).then(jsonResponse).then(function(j){
    COMB = j; COMB_ERROR = ''; renderFuel();
    if (j.buscando && inFuel()) COMB_T = setTimeout(function(){ loadsFuel(false); }, 3000);
  }).catch(function(e){
    COMB_ERROR = noResponseTxt(e);
    if (fetchData && COMB){ COMB.buscando = false; toast(COMB_ERROR + ' Tente de novo.'); }
    renderFuel();
    COMB_T = setTimeout(tryFuel, 5000);
  });
}
// A espera, a frase da família com o botão e, com a conexão de volta, os preços sozinhos. Com os preços já na tela, eles ficam, e ela tenta de novo
// por trás
function inFuel(){ return ui.view === 'mais' && ui.maisTela === 'combustivel'; }
function tryFuel(){ if (COMB_ERROR && inFuel()) loadsFuel(false); }
window.addEventListener('online', tryFuel);
// o que não veio: a frase do servidor (503: os dados que não abriram), «Não consegui abrir agora.» num erro dele e, com uma página no lugar da resposta, a do noHA
export function jsonResponse(r){
  if (r.ok) return r.json();
  return r.json().catch(function(){ return {}; }).then(function(j){ throw r.status === 500 ? new Error('Não consegui abrir agora.') : r.status === 503 && j.erro ? new Error(j.erro) : new TypeError('sem o app'); });
}
export function noResponseTxt(e){ return e instanceof TypeError || e instanceof SyntaxError ? noHA(true) : e.message; }
export function noResponse(txt, which){ return html`<div class="panel"><p class="hint" role="status">${txt}</p><div class="row-form"><button type="button" class="ghost big" data-tenta="${which}">${bIc('refresh')}Tentar de novo</button></div></div>`; }
// o cartão que se lê sozinho ganha o botão embaixo do aviso; quando a resposta vem, o botão sai
export function tryHere(el, which){
  renderAfter(which ? html`<div class="row-form" data-tenta-em><button type="button" class="ghost big" data-tenta="${which}">${bIc('refresh')}Tentar de novo</button></div>` : nothing, el.closest('.set-row') || el);
}
// Mais › Combustíveis, um cartão por combustível escolhido em Opções (combSel), com os postos mais baratos; o Procurar acha um posto ou um bairro
var COMB_Q = '';
export function combSel(){
  var v = arr(state.combustiveis), ks = COMB_KINDS.map(function(t){ return t[0]; });
  var sel = ks.filter(function(k){ return v.indexOf(k) >= 0; });
  return sel.length ? sel : ks;
}
// O Mapa de um posto, pelo nome e o endereço da ANP (a cidade da casa quando o posto é dela), no Google Maps
function stationMap(x, c){
  var q = [x.posto, x.rua, x.bairro, x.cidade || c.cidade, c.uf].filter(Boolean).join(', ');
  return html`<a class="src map-a" href="https://www.google.com/maps/search/?api=1&amp;query=${encodeURIComponent(q)}" target="_blank" rel="noopener" aria-label="Abrir ${x.posto} no mapa"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.MAP_PIN)}</svg>Mapa</a>`;
}
export function renderFuel(){
  var el = $('fuel-body'); if (!el) return;
  if (!COMB){ $('fuel-line').hidden = $('fuel-nothing').hidden = true; draw(COMB_ERROR ? noResponse(COMB_ERROR, 'comb') : html`<p class="hint g-waiting">Carregando…</p>`, el); return; }
  var c = COMB, dm = function(iso){ return iso ? iso.slice(8, 10) + '/' + iso.slice(5, 7) : ''; }, h = '', sel = combSel(), q = foldTxt(COMB_Q), didFind = false;
  var anpLink = html`<a class="site" href="${c.fonte || COMB_EX.fonte}" target="_blank" rel="noopener noreferrer">ANP</a>`;
  var fuel = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.FUEL)}</svg>`;
  var ps = arr(c.produtos).filter(function(p){ return sel.indexOf(p.produto) >= 0; });
  ps.forEach(function(p){
    var gasStations = arr(p.postos).filter(function(x){ return !q || hasAll(foldTxt([p.nome, x.posto, x.bairro, x.rua].join(' ')), q); });
    if (!gasStations.length) return;
    didFind = true;
    var id = 'h-fuel-' + p.produto.replace(/\W+/g, '-');
    h = doMerge(h, html`<section class="panel fuel-card" data-produto="${p.produto}" aria-labelledby="${id}"><div class="sec-head"><h2 id="${id}"><span class="h-ic" aria-hidden="true">${fuel}</span>${p.nome}</h2></div><p
      class="sec-meta">Média de ${brl.format(p.media)} em ${p.n} posto${p.n === 1 ? '' : 's'}, coleta de ${dm(p.data)}.</p><ul
      class="fuel-stations">${gasStations.map(function(x){
        var km = x.km != null ? String(x.km).replace('.', ',') + ' km' : '';
        return html`<li><span class="fuel-p"><b>${x.posto}</b><span>${[km, x.bairro, x.rua, x.cidade].filter(Boolean).join(' · ')}</span>${stationMap(x, c)}</span><b class="fuel-v">${brl.format(x.preco)}</b></li>`;
      })}</ul></section>`);
  });
  var has = ps.length > 0;
  h = doMerge(h, html`<section class="panel" id="combustivel" aria-labelledby="h-comb"><div class="sec-head"><h2 id="h-comb"><span class="h-ic" aria-hidden="true"><svg viewBox="0 0 24 24" aria-hidden="true">${T_IC.refresh}</svg></span>Pesquisa da ANP</h2></div><p
    class="sec-meta" id="fuel-hint">${c.buscando ? 'Buscando os preços…' : has ? html`${c.raio_km ? 'Postos a até ' + comma(c.raio_km) + ' km de casa' : 'Postos de ' + asText(c.cidade)} na pesquisa semanal da ${anpLink}. Nem todo posto entra toda semana.${c.aviso ? ' ' + asText(c.aviso) : ''}`
      : c.erro || '' || html`Os preços dos postos da cidade, pela pesquisa semanal da ${anpLink}.`}</p><div
    class="row-form"><button type="button" class="ghost big" id="fuel-search-button" @click=${searchFuel} ?disabled=${c.buscando}>${bIc('refresh')}${c.buscando ? 'Buscando…' : has ? 'Atualizar' : 'Ver preços dos postos'}</button></div></section>`);
  draw(h, el);
  $('fuel-nothing').hidden = !q || didFind;
  $('fuel-line').hidden = !has;
  appliesFolds();
}
function searchFuel(){ if (COMB) COMB.buscando = MODE === 'addon'; renderFuel(); loadsFuel(true); }
$('fuel-search').addEventListener('input', function(){ COMB_Q = this.value; renderFuel(); });
// Opções › Lojas, o Encontrar lojas a cada e o Procurar os benefícios a cada (o servidor faz sozinho), cada um com o Avisar no celular e, ligado, o
// Quem recebe (as pessoas da casa, pelo api/avisos/pessoas) e o Testar no meu celular
export var AV_PEOPLE, AV_ORDER = null;
var USERS_PATHS = desenhoSvg(icons.USERS);
export var IC_USERS = html`<svg viewBox="0 0 24 24" aria-hidden="true">${USERS_PATHS}</svg>`, ICON_USERS_BUTTON = html`<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${USERS_PATHS}</svg>`;
export var IC_PERSON = html`<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.USER)}</svg>`;
export var IC_SEND = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SEND)}</svg>`;
export function noticePeople(){
  if (AV_ORDER || AV_PEOPLE !== undefined) return;
  if (MODE !== 'addon'){ AV_PEOPLE = {pessoas:[{id:'person.ana', nome:'Ana', celular:true, eu:true}, {id:'person.beto', nome:'Beto', celular:false, eu:false}]}; return; }
  AV_ORDER = fetch('api/avisos/pessoas', {cache:'no-store'}).then(function(r){ return r.json(); }).catch(function(){ return {pessoas:null}; })
    .then(function(j){ AV_PEOPLE = j; AV_ORDER = null; renderStoresOp(); });
}
// a leitura que não deu: abrir as Opções de novo, ou a conexão voltar, pede outra vez
export function peopleAgain(){ if (AV_PEOPLE && !AV_PEOPLE.pessoas){ AV_PEOPLE = undefined; renderStoresOp(); } }
window.addEventListener('online', peopleAgain);
