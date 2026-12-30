/* Pedir e acompanhar a busca de preços. */
import { pintaUso, setUSO } from "../components/ai-usage.js";
import { BUSCANDO, BUSCA_IT, buscaT, itBusca, itBuscando, pintaLado, setBUSCANDO, setBUSCA_IT, setBuscaT, setPARECIDOS, setPROCURADOS } from "../components/nav.js";
import { $, arr } from "../core/boot.js";
import { abrirMais, tudo } from "../core/navigation.js";
import { D, MODO, estado, indexa, setD, setExemplo, ui, useFlyers, useStores } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { erroVale } from "../helpers/offers.js";
import { guardaGratis, setAMADOS, setBUSCAS_SITE, setCLUBES, setCLUBES_BEN, setSIM_SALVOS } from "../screens/benefits.js";
import { setBAIXAS, setPRECOS_DIA } from "../screens/list-item.js";
import { pintaLista } from "../screens/list.js";
import { COMPARANDO, pintaDeals, setCOMP, setCOMPARANDO, setRECLAME_ON } from "../screens/offers.js";
import { carregaRotas } from "../screens/route.js";
import { pintaSync } from "../screens/settings-house.js";
import { setPELA_API, setSEM_RESPOSTA } from "../screens/stores.js";
import { desenhar, html, live, nothing } from "../shared/lit.js";
import { semHA, toast, toastSozinho } from "./server.js";

export function buscaPreco(nome){
  if (MODO !== 'addon'){ toast('No Home Assistant, este botão procura o preço só deste item.'); return; }
  if (!estado.cep){ abrirMais('config', 'casa'); toast('Salve o CEP antes de buscar.'); return; }
  if (itBuscando(nome)){ toast(itBusca(nome) === 'fila' ? nome + ' está na fila: começa quando a busca de agora terminar.' : 'Procurando o preço de ' + nome + '…'); return; }
  var k = norm(nome);
  BUSCA_IT[k] = {nome:nome, estado:'fila', msg:'', local:true}; pintaLista();  // local: o servidor ainda não sabe
  fetch('api/buscar-itens', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({itens:[nome]})})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){
      if (!x.ok){ BUSCA_IT[k] = {nome:nome, estado:'erro', msg:x.j.erro || 'Não consegui começar a busca. Tente de novo.', local:true}; pintaLista(); return; }
      var e = (x.j.itens || {})[nome] || {estado:'buscando'};
      BUSCA_IT[k] = {nome:nome, estado:e.estado, msg:e.msg || ''}; pintaLista();
      toast(e.estado === 'fila' ? nome + ' entrou na fila: começa quando a busca de agora terminar.' : 'Procurando o preço de ' + nome + '. Leva cerca de 1 minuto.');
      acompanhaBusca(false);
    })
    .catch(function(){ BUSCA_IT[k] = {nome:nome, estado:'erro', msg:semHA(), local:true}; pintaLista(); });
}
function comparacoesDaBusca(st){  // o Comparar de cada oferta pelo /api/busca; devolve uma que terminou agora (ou null)
  var agora = {}, fim = null, cmp = arr(st.comparando);
  cmp.forEach(function(id, i){ agora[id] = i === 0 && st.rodando && st.tipo === 'comparar' ? 'buscando' : 'fila'; });
  Object.keys(COMPARANDO).forEach(function(id){ if (!agora[id]){ if (COMPARANDO[id] === 'pede') agora[id] = 'pede'; else fim = fim || id; } });
  var mudou = JSON.stringify(agora) !== JSON.stringify(COMPARANDO);
  setCOMPARANDO(agora);
  if (mudou && !fim) pintaDeals();
  return fim;
}
function itensDaBusca(st){  // o estado de cada item no /api/busca; devolve se algum terminou agora
  var antes = BUSCA_IT, novo = {}, terminou = false, mudou = false;
  Object.keys(st.itens || {}).forEach(function(n){
    var e = st.itens[n] || {}, k = norm(n), a = antes[k];
    if (a && (a.estado === 'fila' || a.estado === 'buscando') && (e.estado === 'pronto' || e.estado === 'erro')) terminou = true;
    if (e.estado === 'buscando' && e.msg === 'online' && !(a && a.msg === 'online')) terminou = true;  // O dos sites aparece já
    if (e.estado === 'pronto' && !e.msg) return;  // achou: o preço é o aviso
    novo[k] = {nome:n, estado:e.estado, msg:e.msg || ''};
  });
  Object.keys(antes).forEach(function(k){ if (!novo[k] && antes[k].local) novo[k] = antes[k]; });  // o que o servidor não soube fica
  mudou = JSON.stringify(novo) !== JSON.stringify(antes);
  setBUSCA_IT(novo);
  if (mudou) pintaLista();
  return terminou;
}
function botaoBusca(rodando, txt){
  var b = $('buscar');
  b.disabled = rodando; b.classList.toggle('girando', rodando);
  b.querySelector('.ic-busca').toggleAttribute('hidden', rodando); b.querySelector('.ic-gira').toggleAttribute('hidden', !rodando);  // svg: sem a propriedade hidden
  $('buscarTxt').textContent = rodando ? (txt === 'Começando' ? 'Começando…' : txt === 'Na fila' ? 'Na fila…' : 'Buscando ofertas…') : 'Buscar ofertas';
  var t = $('buscarTop'); t.disabled = rodando; t.classList.toggle('girando', rodando);
  t.querySelector('.ic-busca').toggleAttribute('hidden', rodando); t.querySelector('.ic-gira').toggleAttribute('hidden', !rodando);
  $('buscarTopTxt').textContent = rodando ? (txt === 'Na fila' ? 'Na fila…' : 'Buscando…') : 'Buscar ofertas';
  if (BUSCANDO !== rodando){ setBUSCANDO(rodando); pintaLado(); if (D && estado) pintaSync(); }
}
export function mostraBusca(st, inicial){
  var m = $('buscaMsg');
  if (st.tipo === 'itens' || st.tipo === 'marcas') st = Object.assign({}, st, {erro:null, avisos:[]});  // O erro e o «não achei» ficam no card do item (e na janela Escolher a marca)
  if (st.erro && !erroVale(st.erro)) st = Object.assign({}, st, {erro:null});
  // O Buscar ofertas gira só com a busca de tudo (rodando ou na fila); a de um item fica no card dele
  var tudo = st.tudo != null ? st.tudo : st.rodando ? 'buscando' : '';
  if (st.rodando){
    botaoBusca(!!tudo, tudo === 'fila' ? 'Na fila' : 'Buscando');
    m.hidden = false; m.className = 'busca-msg';
    desenhar(html`<div class="rot-aviso ra-linha ra-gira"><svg
      class="ra-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 5v6h-6"/></svg><span
      class="ra-t">Buscando ${st.etapa || 'ofertas'}</span>${
      st.total > 1 ? html`<span class="ra-n num">${st.atual} de ${st.total}</span>` : ''}</div
      >`, m);
    return;
  }
  botaoBusca(false, 'Buscar');
  if (!inicial && (st.erro || st.terminou_em) && ui.view !== 'ofertas') toast(st.erro ? st.erro : arr(st.avisos).length ? st.avisos[0] : 'Busca concluída');
  if (st.erro){
    m.hidden = false; m.className = 'busca-msg err';
    desenhar(html`<div class="rot-aviso ra-linha ra-err"><svg
      class="ra-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5h.01"/></svg><span
      class="ra-t">${st.erro}</span></div
      >`, m);
  }
  // Terminou sem nada a dizer, a caixa some (os preços novos já dizem que acabou); só os avisos ficam. Um aviso só aparece inteiro, sem
  // precisar abrir a caixa
  else if (!inicial && st.terminou_em && arr(st.avisos).length){
    var avs = arr(st.avisos);
    m.hidden = false; m.className = 'busca-msg ok';
    desenhar(avs.length === 1 ? html`<div class="rot-aviso ra-linha"><svg class="ra-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5h.01"/></svg><span class="ra-t">${avs[0]}</span></div>`
      : html`<details class="rot-aviso" ?open=${live(false)}><summary><svg
      class="ra-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5h.01"/></svg><span
      class="ra-t">Avisos da busca</span><span
      class="ra-n num">${avs.length}${avs.length === 1 ? ' aviso' : ' avisos'}</span><svg
      class="ra-ch" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg></summary
      ><ul class="rot-aviso-lista">${
      avs.map(function(a){ return html`<li>${a}</li>`; })}</ul
      ></details>`, m);
  }
  else { m.hidden = true; desenhar(nothing, m); }
}
export function acompanhaBusca(inicial){
  clearTimeout(buscaT);
  fetch('api/busca', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(st){
    mostraBusca(st, inicial);
    var terminou = itensDaBusca(st), comp = comparacoesDaBusca(st);
    var anda = st.rodando || st.fila > 0 || Object.keys(BUSCA_IT).some(function(k){ return itBuscando(BUSCA_IT[k].nome); });
    if (anda){
      setBuscaT(setTimeout(function(){ acompanhaBusca(false); }, 3000));
      // O item ou a oferta que terminou mostra o resultado sem esperar os da fila
      if ((terminou || comp) && !inicial) recarrega(comp);
    } else {
      if (!inicial && !st.erro) recarrega(comp);
      else if (comp) pintaDeals();
    }
  }).catch(function(){ setBuscaT(setTimeout(function(){ acompanhaBusca(inicial); }, 5000)); });
}
export function recarrega(comp, calado){  // calado: só os amados e os odiados do InventarIA, que chegaram depois
  fetch('api/estado', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(api){
    if (api.uso_ia){ setUSO(api.uso_ia); pintaUso(); }
    useStores(api.lojas_online); useFlyers(api.folhetos);
    setCOMP(api.comparacoes || {}); setCLUBES_BEN(api.clubes || {}); setCLUBES(api.nomes_dos_clubes); setBUSCAS_SITE(api.buscas || {}); setSIM_SALVOS(api.similares || {}); setPARECIDOS(api.parecidos || {}); setPROCURADOS(api.procurados || {}); setPRECOS_DIA(api.precos_dia || {}); setBAIXAS(api.baixas || {}); setAMADOS(api.amados || {}); guardaGratis(api.farmacia_popular); setRECLAME_ON(!!api.reclame_aqui); setSEM_RESPOSTA(api.sem_resposta || {}); setPELA_API(arr(api.pela_api));
    if (api.ofertas && api.ofertas.categorias){ setD(api.ofertas); setExemplo(false); indexa(); pintaSync(); tudo(); carregaRotas(); if (!comp && !calado && !arr((api.busca || {}).avisos).length) toastSozinho('Ofertas atualizadas'); }
    else if (comp) pintaDeals();
    if (calado) pintaLista();
    if (comp && ui.view === 'ofertas' && api.busca && arr(api.busca.avisos).length) toast(api.busca.avisos[0]);
  }).catch(function(){ if (comp) pintaDeals(); });
}
$('buscar').addEventListener('click', function(){
  if (MODO !== 'addon'){ toast('No Home Assistant, este botão busca as ofertas do seu CEP na hora.'); return; }
  if (!estado.cep){ abrirMais('config', 'casa'); toast('Salve o CEP antes de buscar.'); return; }
  botaoBusca(true, 'Começando');
  fetch('api/buscar', {method:'POST'})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){ if (!x.ok){ mostraBusca({erro:x.j.erro || 'Não consegui começar a busca. Tente de novo.'}); return; } toast(x.j.fila ? 'Na fila: começa quando a busca de agora terminar.' : 'Buscando os preços…'); acompanhaBusca(false); })
    .catch(function(){ mostraBusca({erro:semHA()}); });
});
