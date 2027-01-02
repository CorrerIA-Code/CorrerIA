/* Pedir e acompanhar a busca de preços. */
import { setScreens } from "../components/other-app.js";
import { setLastPaid } from "../helpers/last-paid.js";
import { renderUsage, setUSAGE } from "../components/ai-usage.js";
import { SEARCHING, SEARCH_IT, searchT, itSearch, itSearching, renderSide, setSEARCHING, setSEARCHIT, setSearchT, setSIMILAR, setSEARCHED } from "../components/nav.js";
import { $, EX, arr } from "../core/boot.js";
import { openMore, everything } from "../core/navigation.js";
import { D, MODE, example, state, indexes, setD, setSample, ui, useFlyers, useStores } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { validityError } from "../helpers/offers.js";
import { storeFree, setLOVED, setSITESEARCHES, setCLUBES, setBENCLUBS, setSAVEDYES } from "../screens/benefits.js";
import { setLOWS, setDAYPRICES } from "../screens/list-item.js";
import { renderList } from "../screens/list.js";
import { COMPARING, renderDeals, setCOMP, setCOMPARING, setRECLAMEON } from "../screens/offers.js";
import { loadsRoutes } from "../screens/route.js";
import { renderSync } from "../screens/settings-house.js";
import { setVIAAPI, setNOANSWER } from "../screens/stores.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, live, nothing } from "../shared/lit.js";
import { noHA, toast, toastAlone } from "./server.js";

export function searchPrice(name){
  if (MODE !== 'addon'){ toast('No Home Assistant, este botão procura o preço só deste item.'); return; }
  if (!state.cep){ openMore('config', 'casa'); toast('Salve o CEP antes de buscar.'); return; }
  if (itSearching(name)){ toast(itSearch(name) === 'fila' ? name + ' está na fila: começa quando a busca de agora terminar.' : 'Procurando o preço de ' + name + '…'); return; }
  var k = norm(name);
  SEARCH_IT[k] = {nome:name, estado:'fila', msg:'', local:true}; renderList();  // local: o servidor ainda não sabe
  fetch('api/buscar-itens', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({itens:[name]})})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){
      if (!x.ok){ SEARCH_IT[k] = {nome:name, estado:'erro', msg:x.j.erro || 'Não consegui começar a busca. Tente de novo.', local:true}; renderList(); return; }
      var e = (x.j.itens || {})[name] || {estado:'buscando'};
      SEARCH_IT[k] = {nome:name, estado:e.estado, msg:e.msg || ''}; renderList();
      toast(e.estado === 'fila' ? name + ' entrou na fila: começa quando a busca de agora terminar.' : 'Procurando o preço de ' + name + '. Leva cerca de 1 minuto.');
      followSearch(false);
    })
    .catch(function(){ SEARCH_IT[k] = {nome:name, estado:'erro', msg:noHA(), local:true}; renderList(); });
}
function searchComparisons(st){  // o Comparar de cada oferta pelo /api/busca; devolve uma que terminou agora (ou null)
  var now = {}, end = null, cmp = arr(st.comparando);
  cmp.forEach(function(id, i){ now[id] = i === 0 && st.rodando && st.tipo === 'comparar' ? 'buscando' : 'fila'; });
  Object.keys(COMPARING).forEach(function(id){ if (!now[id]){ if (COMPARING[id] === 'pede') now[id] = 'pede'; else end = end || id; } });
  var changed = JSON.stringify(now) !== JSON.stringify(COMPARING);
  setCOMPARING(now);
  if (changed && !end) renderDeals();
  return end;
}
function searchItems(st){  // o estado de cada item no /api/busca; devolve se algum terminou agora
  var before = SEARCH_IT, newItem = {}, finished = false, changed = false;
  Object.keys(st.itens || {}).forEach(function(n){
    var e = st.itens[n] || {}, k = norm(n), a = before[k];
    if (a && (a.estado === 'fila' || a.estado === 'buscando') && (e.estado === 'pronto' || e.estado === 'erro')) finished = true;
    if (e.estado === 'buscando' && e.msg === 'online' && !(a && a.msg === 'online')) finished = true;  // O dos sites aparece já
    if (e.estado === 'pronto' && !e.msg) return;  // achou: o preço é o aviso
    newItem[k] = {nome:n, estado:e.estado, msg:e.msg || ''};
  });
  Object.keys(before).forEach(function(k){ if (!newItem[k] && before[k].local) newItem[k] = before[k]; });  // o que o servidor não soube fica
  changed = JSON.stringify(newItem) !== JSON.stringify(before);
  setSEARCHIT(newItem);
  if (changed) renderList();
  return finished;
}
function searchButton(isRunning, txt){
  var b = $('fetch');
  b.disabled = isRunning; b.classList.toggle('spinning', isRunning);
  b.querySelector('.ic-search').toggleAttribute('hidden', isRunning); b.querySelector('.ic-rotate').toggleAttribute('hidden', !isRunning);  // svg: sem a propriedade hidden
  $('fetch-txt').textContent = isRunning ? (txt === 'Começando' ? 'Começando…' : txt === 'Na fila' ? 'Na fila…' : 'Buscando ofertas…') : 'Buscar ofertas';
  var t = $('fetch-top'); t.disabled = isRunning; t.classList.toggle('spinning', isRunning);
  t.querySelector('.ic-search').toggleAttribute('hidden', isRunning); t.querySelector('.ic-rotate').toggleAttribute('hidden', !isRunning);
  $('fetch-top-txt').textContent = isRunning ? (txt === 'Na fila' ? 'Na fila…' : 'Buscando…') : 'Buscar ofertas';
  if (SEARCHING !== isRunning){ setSEARCHING(isRunning); renderSide(); if (D && state) renderSync(); }
}
export function showSearch(st, initial){
  var m = $('search-msg');
  if (st.tipo === 'itens' || st.tipo === 'marcas') st = Object.assign({}, st, {erro:null, avisos:[]});  // O erro e o «não achei» ficam no card do item (e na janela Escolher a marca)
  if (st.erro && !validityError(st.erro)) st = Object.assign({}, st, {erro:null});
  // O Buscar ofertas gira só com a busca de tudo (rodando ou na fila); a de um item fica no card dele
  var everything = st.tudo != null ? st.tudo : st.rodando ? 'buscando' : '';
  if (st.rodando){
    searchButton(!!everything, everything === 'fila' ? 'Na fila' : 'Buscando');
    m.hidden = false; m.className = 'search-msg';
    draw(html`<div class="route-notice ra-line ra-rotate"><svg
      class="ra-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ROTATE_CW)}</svg><span
      class="ra-t">Buscando ${st.etapa || 'ofertas'}</span>${
      st.total > 1 ? html`<span class="ra-n num">${st.atual} de ${st.total}</span>` : ''}</div
      >`, m);
    return;
  }
  searchButton(false, 'Buscar');
  if (!initial && (st.erro || st.terminou_em) && ui.view !== 'ofertas') toast(st.erro ? st.erro : arr(st.avisos).length ? st.avisos[0] : 'Busca concluída');
  if (st.erro){
    m.hidden = false; m.className = 'search-msg err';
    draw(html`<div class="route-notice ra-line ra-err"><svg
      class="ra-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CIRCLE_ALERT)}</svg><span
      class="ra-t">${st.erro}</span></div
      >`, m);
  }
  // Terminou sem nada a dizer, a caixa some (os preços novos já dizem que acabou); só os avisos ficam. Um aviso só aparece inteiro, sem
  // precisar abrir a caixa
  else if (!initial && st.terminou_em && arr(st.avisos).length){
    var avs = arr(st.avisos);
    m.hidden = false; m.className = 'search-msg ok';
    draw(avs.length === 1 ? html`<div class="route-notice ra-line"><svg class="ra-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CIRCLE_ALERT)}</svg><span class="ra-t">${avs[0]}</span></div>`
      : html`<details class="route-notice" ?open=${live(false)}><summary><svg
      class="ra-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CIRCLE_ALERT)}</svg><span
      class="ra-t">Avisos da busca</span><span
      class="ra-n num">${avs.length}${avs.length === 1 ? ' aviso' : ' avisos'}</span><svg
      class="ra-ch" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_DOWN)}</svg></summary
      ><ul class="route-notice-list">${
      avs.map(function(a){ return html`<li>${a}</li>`; })}</ul
      ></details>`, m);
  }
  else { m.hidden = true; draw(nothing, m); }
}
export function followSearch(initial){
  clearTimeout(searchT);
  fetch('api/busca', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(st){
    showSearch(st, initial);
    var finished = searchItems(st), comp = searchComparisons(st);
    var advances = st.rodando || st.fila > 0 || Object.keys(SEARCH_IT).some(function(k){ return itSearching(SEARCH_IT[k].nome); });
    if (advances){
      setSearchT(setTimeout(function(){ followSearch(false); }, 3000));
      // O item ou a oferta que terminou mostra o resultado sem esperar os da fila
      if ((finished || comp) && !initial) reloads(comp);
    } else {
      if (!initial) reloads(comp, false, !!st.erro);  // com um erro no meio, o que já tinha vindo aparece
      else if (comp) renderDeals();
    }
  }).catch(function(){ setSearchT(setTimeout(function(){ followSearch(initial); }, 5000)); });
}
export function reloads(comp, silenced, stopped){  // calado: só os amados e os odiados do InventarIA, que chegaram depois
  fetch('api/estado', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(api){
    if (api.uso_ia){ setUSAGE(api.uso_ia); renderUsage(); }
    useStores(api.lojas_online); useFlyers(api.folhetos);
    setCOMP(api.comparacoes || {}); setLastPaid(api.pago_antes); setScreens(api.telas); setBENCLUBS(api.clubes || {}); setCLUBES(api.nomes_dos_clubes); setSITESEARCHES(api.buscas || {}); setSAVEDYES(api.similares || {}); setSIMILAR(api.parecidos || {}); setSEARCHED(api.procurados || {}); setDAYPRICES(api.precos_dia || {}); setLOWS(api.baixas || {}); setLOVED(api.amados || {}); storeFree(api.farmacia_popular); setRECLAMEON(!!api.reclame_aqui); setNOANSWER(api.sem_resposta || {}); setVIAAPI(arr(api.pela_api));
    if (api.ofertas && api.ofertas.categorias){ setD(api.ofertas); setSample(false); indexes(); renderSync(); everything(); loadsRoutes(); if (!comp && !silenced && !stopped && !arr((api.busca || {}).avisos).length) toastAlone('Ofertas atualizadas'); }
    else if (!example && MODE === 'addon'){ setD(EX); setSample(true); indexes(); renderSync(); everything(); }  // a casa mudou: as de antes não valem
    else if (comp) renderDeals();
    if (silenced) renderList();
    if (comp && ui.view === 'ofertas' && api.busca && arr(api.busca.avisos).length) toast(api.busca.avisos[0]);
  }).catch(function(){ if (comp) renderDeals(); });
}
$('fetch').addEventListener('click', function(){
  if (MODE !== 'addon'){ toast('No Home Assistant, este botão busca as ofertas do seu CEP na hora.'); return; }
  if (!state.cep){ openMore('config', 'casa'); toast('Salve o CEP antes de buscar.'); return; }
  searchButton(true, 'Começando');
  fetch('api/buscar', {method:'POST'})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){ if (!x.ok){ showSearch({erro:x.j.erro || 'Não consegui começar a busca. Tente de novo.'}); return; } toast(x.j.fila ? 'Na fila: começa quando a busca de agora terminar.' : 'Buscando os preços…'); followSearch(false); })
    .catch(function(){ showSearch({erro:noHA()}); });
});
