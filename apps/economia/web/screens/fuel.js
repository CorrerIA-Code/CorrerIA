/* O preço dos combustíveis. */
import { save } from "../core/save.js";
import { noHA, toast } from "../api/server.js";
import { comma } from "../components/custom-field.js";
import { appliesFolds } from "../components/folds.js";
import { T_IC, bIc } from "../components/title-icons.js";
import { $, arr } from "../core/boot.js";
import { inFuel } from "../core/navigation.js";
import { COMB_KINDS, MODE, state } from "../core/state.js";
import { brDate, fmtDayISO } from "../helpers/format.js";
import { GAS } from "../helpers/refuels.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, asText, html, nothing, renderAfter, repeat } from "../shared/lit.js";
import { foldTxt, hasAll } from "./ai-memory.js";
import { answerCard, gasCard, refuelsCard, stationCard } from "./fuel-cards.js";
import { openRefuel } from "./refuel-form.js";
import { renderStoresOp, marksWhoTurnedOn } from "./settings-options.js";

// Mais › Combustíveis: os preços dos postos da cidade pela pesquisa semanal da ANP. O servidor só baixa o arquivo quando alguém pede (o botão) e
// guarda só a cidade; buscando, a tela pergunta de novo a cada 3 s.
export var COMB = null, COMB_T = null, COMB_ERROR = '';
export function setCOMB(v) { return (COMB = v); }
export function setCOMBERROR(v) { return (COMB_ERROR = v); }
var ANA = {posto:'Posto Da Ana', rua:'Rua Das Flores 10', nome:'Posto da Ana', endereco:'Rua das Flores, 10', bairro:'Centro', cidade:'', km:1.2, data:'2026-11-23', compensa:true, precos:[
  {produto:'etanol', nome:'Etanol', preco:4.19, data:'2026-11-23'}, {produto:'gasolina', nome:'Gasolina', preco:5.99, data:'2026-11-23'}]};
var BETO = {posto:'Posto Do Beto', rua:'Rua Do Sol 20', nome:'Posto do Beto', endereco:'Rua do Sol, 20', bairro:'Jardim', cidade:'', km:4.6, data:'2026-11-23', compensa:false,
  ida:'Em 40 litros, economiza R$ 2 e gasta uns R$ 3 a mais para ir e voltar, a 10 km por litro. Não compensa.', precos:[{produto:'etanol', nome:'Etanol', preco:4.14, data:'2026-11-23'}, {produto:'gasolina', nome:'Gasolina', preco:6.19, data:'2026-11-23'}]};
var COMB_EX = {cidade:'Exemplópolis', uf:'EX', buscado_em:'2026-11-24T09:00:00+00:00', buscando:false, erro:'', fonte:'https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis',
  gas:{data:'2026-11-23', media:108.5, n:2, postos:[{posto:'Gás Da Aurora', bairro:'Centro', rua:'Rua Da Praia 7', preco:105, data:'2026-11-23'}, {posto:'Gás Do Davi', bairro:'Jardim', rua:'Rua Do Sol 90', preco:112, data:'2026-11-23'}]}};
// o exemplo com a Distância (a do Onde): só os postos no raio
function combEx(){
  var r = state.raio_km || 2, near = [ANA, BETO].filter(function(s){ return s.km <= r; });
  return {...COMB_EX, raio_km:r, postos:near, carros:[], resposta:{abasteca:'etanol', pct:near.length > 1 ? 68.4 : 69.9, limite:70, onde:'dos postos a até ' + comma(r) + ' km de casa'}};
}
export function loadsFuel(fetchData){
  if (MODE !== 'addon'){ COMB = fetchData ? combEx() : (COMB || {cidade:'Exemplópolis', postos:[], buscando:false, erro:''}); renderFuel(); return; }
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
// Mais › Combustíveis: a resposta, cada posto uma vez só, com os preços dos combustíveis escolhidos em Opções (combSel), o botijão e os abastecimentos. Só os
// primeiros aparecem; o Procurar acha em todos
var COMB_Q = '', FIRST = 5, EVERY_STATION = false, EVERY_REFUEL = false;
export function combSel(){
  var v = arr(state.combustiveis), ks = COMB_KINDS.map(function(t){ return t[0]; });
  var sel = ks.filter(function(k){ return v.indexOf(k) >= 0; });
  return sel.length ? sel : ks;
}
function stationsFound(c, q){
  var sel = combSel();
  return arr(c.postos).map(function(s){ return {...s, precos:s.precos.filter(function(p){ return sel.indexOf(p.produto) >= 0; })}; })
    .filter(function(s){ return s.precos.length && (!q || hasAll(foldTxt([s.nome, s.bairro, s.endereco, s.cidade].concat(s.precos.map(function(p){ return p.nome; })).join(' ')), q)); });
}
function shopsFound(c, q){
  if (combSel().indexOf(GAS) < 0 || !c.gas) return [];
  return c.gas.postos.filter(function(x){ return !q || hasAll(foldTxt(['Gás de cozinha', x.posto, x.bairro, x.rua].join(' ')), q); });
}
function surveyCard(c, has){
  var anpLink = html`<a class="site" href="${c.fonte || COMB_EX.fonte}" target="_blank" rel="noopener noreferrer">ANP</a>`;
  return html`<section class="panel" id="combustivel" aria-labelledby="h-comb"><div class="sec-head"><h2 id="h-comb"><span class="h-ic" aria-hidden="true"><svg viewBox="0 0 24 24" aria-hidden="true">${T_IC.refresh}</svg></span>Pesquisa da ANP</h2></div>${c.erro && has && !c.buscando
    ? html`<p class="hint err" id="fuel-error" role="status">${c.erro}${c.buscado_em ? ' Os preços são da última leitura, de ' + brDate(fmtDayISO.format(new Date(c.buscado_em))) + '.' : ''}</p>` : nothing}<p
    class="sec-meta" id="fuel-hint">${c.buscando ? 'Buscando os preços…' : has ? html`${c.raio_km ? 'Postos a até ' + comma(c.raio_km) + ' km de casa' : 'Postos de ' + asText(c.cidade)} na pesquisa semanal da ${anpLink}. Nem todo posto entra toda semana.${c.aviso ? ' ' + asText(c.aviso) : ''}`
      : c.erro || html`Os preços dos postos da cidade, pela pesquisa semanal da ${anpLink}.`}</p><div
    class="row-form"><button type="button" class="ghost big" id="fuel-search-button" @click=${searchFuel} ?disabled=${c.buscando}>${bIc('refresh')}${c.buscando ? 'Buscando…' : has ? 'Atualizar' : 'Ver preços dos postos'}</button></div></section>`;
}
export function renderFuel(){
  var el = $('fuel-body'); if (!el) return;
  if (!COMB){ $('fuel-line').hidden = $('fuel-nothing').hidden = true; draw(COMB_ERROR ? noResponse(COMB_ERROR, 'comb') : html`<p class="hint g-waiting">Carregando…</p>`, el); return; }
  var c = COMB, q = foldTxt(COMB_Q), all = stationsFound(c, ''), found = stationsFound(c, q), shops = shopsFound(c, q), has = all.length > 0 || shopsFound(c, '').length > 0;
  var shown = q || EVERY_STATION ? found : found.slice(0, FIRST), left = found.length - shown.length;
  draw(html`${has ? nothing : surveyCard(c, has)}${q ? nothing : answerCard(c.resposta)}${repeat(shown, function(s){ return s.posto + s.rua + s.cidade; }, function(s){ return stationCard(s, c); })}${left ? html`<div class="row-form fuel-more"><button
    type="button" class="ghost big" id="fuel-more" @click=${function(){ EVERY_STATION = true; renderFuel(); }}>${left === 1 ? 'Ver o outro posto' : 'Ver os outros ' + left + ' postos'}</button></div>` : nothing}${shops.length ? gasCard(c, shops.slice(0, FIRST)) : nothing}${q || !hasCarFuel() ? nothing
    : refuelsCard(c, EVERY_REFUEL, function(){ openRefuel(); }, function(){ EVERY_REFUEL = true; renderFuel(); })}${has ? surveyCard(c, has) : nothing}`, el);
  $('fuel-nothing').hidden = !q || found.length + shops.length > 0;
  $('fuel-line').hidden = !has;
  appliesFolds();
}
function hasCarFuel(){ return combSel().some(function(k){ return k !== GAS; }); }
$('fuel-body').addEventListener('click', function(e){ var b = e.target.closest('[data-refuel]'); if (b) openRefuel(b.dataset.refuel); });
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
    .then(function(j){ AV_PEOPLE = j; AV_ORDER = null; if (marksWhoTurnedOn()) save(false); renderStoresOp(); });
}
// a leitura que não deu: abrir as Opções de novo, ou a conexão voltar, pede outra vez
export function peopleAgain(){ if (AV_PEOPLE && !AV_PEOPLE.pessoas){ AV_PEOPLE = undefined; renderStoresOp(); } }
window.addEventListener('online', peopleAgain);
