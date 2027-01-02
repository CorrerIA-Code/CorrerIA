/* Configurações: as pessoas, o CEP e as lojas perto. */
import { reloads } from "../api/search.js";
import { noHA, toast } from "../api/server.js";
import { enableDueDate, dueDateTxt } from "../components/custom-field.js";
import { bIc } from "../components/title-icons.js";
import { $, toggles } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { DATA, save } from "../core/save.js";
import { MODE, PETS, state, example, n0, ui } from "../core/state.js";
import { neverProduct, removeNever } from "../helpers/offers.js";
import { STOCK_ID, stockOf } from "../helpers/price-math.js";
import { draw, html, travar } from "../shared/lit.js";
import { allBenefits } from "./benefits.js";
import { setCOMB } from "./fuel.js";
import { renderList } from "./list.js";
import { renderScreenOffers } from "./offers.js";
import { renderProfile } from "./settings-look.js";
import { readyKms } from "./settings-options.js";

var TARGET = {'household-int':function(){ return state.perfil.interesses; },
  'household-never':function(){ return state.perfil.nunca; }, 'd-market':function(){ return state.cotidiano.mercado; }, 'd-pharmacy':function(){ return state.cotidiano.farmacia; }};
$('household-never-prod').addEventListener('click', function(e){
  var b = e.target.closest('[data-termo]'); if (!b) return;
  removeNever(b.dataset.termo); save('“' + b.dataset.termo + '” volta a aparecer'); renderProfile(); renderScreenOffers();
});
$('f-never-prod').addEventListener('submit', function(e){
  e.preventDefault();
  var inp = $('never-prod-in'), t = inp.value.trim();
  if (!neverProduct(t)){ toast('Escreva uma palavra do produto.'); return; }
  inp.value = '';
  save('Você não vai mais ver ofertas com “' + t + '”'); renderProfile(); renderScreenOffers();
});
$('v-mais').addEventListener('click', function(e){
  var b = e.target.closest('.pick'); if (!b || !b.parentNode) return;  // O pick que outro ouvinte já desenhou de novo
  var group = b.parentNode.id; if (!TARGET[group]) return;
  toggles(TARGET[group](), b.dataset.v);
  save(); everything();
});
// O campo é texto com inputmode="numeric", e o que não é número sai ao digitar
['household-adults', 'household-children', 'household-babies', 'household-dogs', 'household-cats', 'household-others'].forEach(function(id){
  $(id).addEventListener('input', function(){ var v = this.value.replace(/\D/g, ''); if (v !== this.value) this.value = v; });
});
['household-adults', 'household-children', 'household-babies'].forEach(function(id){
  $(id).addEventListener('change', function(){
    var field = {'household-adults':'adultos', 'household-children':'criancas', 'household-babies':'bebes'}[id];
    state.perfil[field] = n0(this.value, 0); this.value = state.perfil[field];
    save(); everything();
  });
});
PETS.forEach(function(x){
  $(x.campo).addEventListener('change', function(){
    state.perfil.pets[x.id] = n0(this.value, 0); this.value = state.perfil.pets[x.id];
    save(); everything();
  });
});
enableDueDate('estoque', {prontos:STOCK_ID, un:['dia', 'semana', 'mes'], rot:'Espaço para estoque', valor:function(){ return stockOf(state.cotidiano.estoque); },
  guarda:function(p){ state.cotidiano.estoque = p.id || p.n + p.un; save('Espaço para estoque: ' + dueDateTxt(p.n, p.un)); renderList(); }});

export function mask(v){ var d = v.replace(/\D/g, '').slice(0, 8); return d.length > 5 ? d.slice(0, 5) + '-' + d.slice(5) : d; }
// O CEP com os 8 números traz a rua, o bairro e a cidade (o api/cep, guardado no servidor e aqui); sem internet, nada aparece e o campo fica à mão.
// No exemplo, um endereço inventado
var CEP_ADDR;
export function zipAddress(cep, cb){
  CEP_ADDR = CEP_ADDR || {};
  var d = String(cep || '').replace(/\D/g, '');
  if (d.length !== 8){ cb(null); return; }
  if (CEP_ADDR[d]){ cb(CEP_ADDR[d]); return; }
  if (MODE !== 'addon'){ cb(CEP_ADDR[d] = {ok:true, cep:mask(d), rua:'Rua das Flores', bairro:'Centro', cidade:'Exemplópolis', uf:'SP', endereco:'Rua das Flores, Centro, Exemplópolis - SP'}); return; }
  fetch('api/cep?cep=' + d, {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    var ok = j && (j.ok || j.nada) ? j : null;
    if (ok) CEP_ADDR[d] = ok;
    cb(ok);
  }).catch(function(){ cb(null); });
}
export function renderHomeCep(){
  var cep = $('cep').value;
  zipAddress(cep, function(j){
    var el = $('cepEnd');
    if (cep !== $('cep').value) return;  // já mudou de novo
    el.textContent = !j ? '' : j.ok ? j.endereco : 'Não achei esse CEP. Confira os números.';
    el.className = 'hint cep-end' + (j && !j.ok ? ' err' : '');
    el.hidden = !el.textContent;
  });
}
function markedCats(){ return Array.prototype.map.call($('catsCfg').querySelectorAll('.pick[aria-pressed="true"]:not([data-v="postos"])'), function(b){ return b.dataset.v; }); }
// O CEP (com os 8 números), a distância e os tipos de loja se salvam sozinhos, como as outras opções; o CEP pela metade não vale, e o aviso diz
function whereNotice(t){ var m = $('where-msg'); m.className = t ? 'hint err' : 'hint'; m.textContent = t || ''; }
function saveWhere(notifies, km){
  var cep = mask($('cep').value), ok = cep.replace('-', '').length === 8, radius = km || state.raio_km, cats = markedCats();
  if (!ok && cep && notifies) whereNotice('Digite os 8 números do CEP.');
  else if ($('where-msg').classList.contains('err')) whereNotice('');
  var newCep = ok ? cep : state.cep;
  if (newCep === state.cep && radius === state.raio_km && cats.join() === (state.categorias || []).join()) return;
  if (radius !== state.raio_km || newCep !== state.cep) setCOMB(null);  // a distância dos postos é esta, e a cidade, a do CEP
  state.cep = newCep; state.raio_km = radius; state.categorias = cats;
  save(km ? 'Distância salva' : 'Endereço salvo'); everything();
}
$('cep').addEventListener('input', function(){ this.value = mask(this.value); if (this.value.length === 9) saveWhere(false); renderHomeCep(); });
$('cep').addEventListener('change', function(){ saveWhere(true); });
enableDueDate('raio', {prontos:readyKms([1, 2, 5]), un:['km'], ex:3, rot:'Distância em km', valor:function(){ return {n:state.raio_km, un:'km'}; }, guarda:function(p){ saveWhere(false, p.n); }});
$('catsCfg').addEventListener('click', function(e){
  var b = e.target.closest('.pick'); if (!b) return;
  var turnsOn = b.getAttribute('aria-pressed') !== 'true';
  if (b.dataset.v === 'postos'){
    state.postos = turnsOn; setCOMB(null);
    if (!turnsOn && ui.maisTela === 'combustivel') ui.maisTela = '';
    save(turnsOn ? 'Postos de combustível ligados' : 'Postos de combustível desligados'); everything(); return;
  }
  if (!turnsOn && markedCats().length < 2){ whereNotice('Marque pelo menos um tipo de loja.'); return; }
  b.setAttribute('aria-pressed', String(turnsOn));
  saveWhere(false);
});
$('where-form').addEventListener('submit', function(e){ e.preventDefault(); saveWhere(true); });

// Encontrar lojas: só o mapa, na hora, sem buscar preços
function locateStores(b, msg, inStores){
  if (MODE !== 'addon'){ toast('No Home Assistant, este botão registra as lojas perto de casa pelo mapa.'); return; }
  var cats = markedCats();
  travar(b); msg.className = 'hint'; msg.textContent = 'Procurando as lojas no mapa…';
  fetch('api/lojas-mapa/atualizar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({raio_km:state.raio_km, categorias:cats})})
    .then(function(r){ return r.json(); })
    .then(function(j){
      msg.className = 'hint ' + (j.ok ? 'ok' : 'err');
      if (!j.ok){ b.disabled = false; msg.textContent = j.msg || 'Sem resposta.'; return; }
      reloads();
      var didFind = j.msg;
      var follows = function(){
        fetch('api/lojas-mapa/teste', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(t){
          if (t.rodando){
            msg.className = 'hint'; msg.textContent = didFind + (t.etapa === 'clubes' ? ' Procurando os benefícios do clube: ' + (t.loja || '') + '…'
              : ' Testando o preço de cada loja' + (t.total ? ': ' + (t.loja || '') + ' (' + t.atual + ' de ' + t.total + ')' : '') + '…');
            setTimeout(follows, 2000); return;
          }
          b.disabled = false; msg.className = 'hint ok';
          draw(html`${didFind + ' ' + (t.resumo || '')}<span class="row-form msg-bts">${inStores ? '' : html`<button type="button" class="ghost big" data-ir="lojasSec">${bIc('store')}Ver lojas</button>`}<button type="button" class="ghost big" data-buscar-ja="1">${bIc('search')}Buscar preços agora</button></span>`, msg);
          reloads();
        }).catch(function(){ setTimeout(follows, 4000); });
      };
      follows();
    })
    .catch(function(){ b.disabled = false; msg.className = 'hint err'; msg.textContent = noHA(); });
}
$('find-stores').addEventListener('click', function(){ locateStores(this, $('where-msg'), false); });
$('benefit-all').addEventListener('click', allBenefits);
$('find-stores-2').addEventListener('click', function(){ $('stores-find-msg').hidden = false; locateStores(this, $('stores-find-msg'), true); });
$('stores-find-msg').addEventListener('click', function(e){ if (e.target.closest('[data-buscar-ja]')) $('fetch').click(); });

$('where-msg').addEventListener('click', function(e){ if (e.target.closest('[data-buscar-ja]')) $('fetch').click(); });

// ---------- início ---------- O aviso do Exemplo, embaixo do título. A data da última busca saiu da tela
export function renderSync(){
  $('banner').hidden = !example;
  $('bannerTxt').textContent = MODE !== 'addon'
    ? 'As lojas, os preços e os itens são inventados. No Home Assistant, o Buscar ofertas traz os do seu bairro.'
    : 'As lojas e os preços daqui são inventados.' + (DATA.nao_abriu ? '' : (state.cep ? ' Toque' : ' Salve o CEP e toque') + ' em Buscar ofertas para ver os do seu bairro.');
  $('banner-action').hidden = MODE !== 'addon' || !!state.cep || !!DATA.nao_abriu;
}
