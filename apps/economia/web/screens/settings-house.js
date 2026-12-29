/* Configurações: as pessoas, o CEP e as lojas perto. */
import { recarrega } from "../api/search.js";
import { semHA, toast } from "../api/server.js";
import { ligaPrazo, prazoTxt } from "../components/custom-field.js";
import { bIc } from "../components/title-icons.js";
import { $, alterna } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { DADOS, salvar } from "../core/save.js";
import { MODO, PETS, estado, exemplo, n0, ui } from "../core/state.js";
import { nuncaProduto, tiraNunca } from "../helpers/offers.js";
import { ESTOQUE_ID, estoqueDe } from "../helpers/price-math.js";
import { desenhar, html, travar } from "../shared/lit.js";
import { beneficiosTodas } from "./benefits.js";
import { setCOMB } from "./fuel.js";
import { pintaLista } from "./list.js";
import { pintaOfertasTela } from "./offers.js";
import { pintaPerfil } from "./settings-look.js";
import { kmProntos } from "./settings-options.js";

var ALVO = {pRestr:function(){ return estado.perfil.restricoes; }, pInt:function(){ return estado.perfil.interesses; },
  pNunca:function(){ return estado.perfil.nunca; }, dMercado:function(){ return estado.cotidiano.mercado; }, dFarmacia:function(){ return estado.cotidiano.farmacia; }};
$('pNuncaProd').addEventListener('click', function(e){
  var b = e.target.closest('[data-termo]'); if (!b) return;
  tiraNunca(b.dataset.termo); salvar('“' + b.dataset.termo + '” volta a aparecer'); pintaPerfil(); pintaOfertasTela();
});
$('fNuncaProd').addEventListener('submit', function(e){
  e.preventDefault();
  var inp = $('nuncaProdIn'), t = inp.value.trim();
  if (!nuncaProduto(t)){ toast('Escreva uma palavra do produto.'); return; }
  inp.value = '';
  salvar('Você não vai mais ver ofertas com “' + t + '”'); pintaPerfil(); pintaOfertasTela();
});
$('v-mais').addEventListener('click', function(e){
  var b = e.target.closest('.pick'); if (!b || !b.parentNode) return;  // O pick que outro ouvinte já desenhou de novo
  var grupo = b.parentNode.id; if (!ALVO[grupo]) return;
  alterna(ALVO[grupo](), b.dataset.v);
  salvar(); tudo();
});
// O campo é texto com inputmode="numeric", e o que não é número sai ao digitar
['pAdultos', 'pCriancas', 'pBebes', 'pCaes', 'pGatos', 'pOutros'].forEach(function(id){
  $(id).addEventListener('input', function(){ var v = this.value.replace(/\D/g, ''); if (v !== this.value) this.value = v; });
});
['pAdultos', 'pCriancas', 'pBebes'].forEach(function(id){
  $(id).addEventListener('change', function(){
    var campo = {pAdultos:'adultos', pCriancas:'criancas', pBebes:'bebes'}[id];
    estado.perfil[campo] = n0(this.value, 0); this.value = estado.perfil[campo];
    salvar(); tudo();
  });
});
PETS.forEach(function(x){
  $(x.campo).addEventListener('change', function(){
    estado.perfil.pets[x.id] = n0(this.value, 0); this.value = estado.perfil.pets[x.id];
    salvar(); tudo();
  });
});
ligaPrazo('estoque', {prontos:ESTOQUE_ID, un:['dia', 'semana', 'mes'], rot:'Espaço para estoque', valor:function(){ return estoqueDe(estado.cotidiano.estoque); },
  guarda:function(p){ estado.cotidiano.estoque = p.id || p.n + p.un; salvar('Espaço para estoque: ' + prazoTxt(p.n, p.un)); pintaLista(); }});

export function mascara(v){ var d = v.replace(/\D/g, '').slice(0, 8); return d.length > 5 ? d.slice(0, 5) + '-' + d.slice(5) : d; }
// O CEP com os 8 números traz a rua, o bairro e a cidade (o api/cep, guardado no servidor e aqui); sem internet, nada aparece e o campo fica à mão.
// No exemplo, um endereço inventado
var CEP_END;
export function enderecoCep(cep, cb){
  CEP_END = CEP_END || {};
  var d = String(cep || '').replace(/\D/g, '');
  if (d.length !== 8){ cb(null); return; }
  if (CEP_END[d]){ cb(CEP_END[d]); return; }
  if (MODO !== 'addon'){ cb(CEP_END[d] = {ok:true, cep:mascara(d), rua:'Rua das Flores', bairro:'Centro', cidade:'Exemplópolis', uf:'SP', endereco:'Rua das Flores, Centro, Exemplópolis - SP'}); return; }
  fetch('api/cep?cep=' + d, {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    var ok = j && (j.ok || j.nada) ? j : null;
    if (ok) CEP_END[d] = ok;
    cb(ok);
  }).catch(function(){ cb(null); });
}
export function pintaCepCasa(){
  var cep = $('cep').value;
  enderecoCep(cep, function(j){
    var el = $('cepEnd');
    if (cep !== $('cep').value) return;  // já mudou de novo
    el.textContent = !j ? '' : j.ok ? j.endereco : 'Não achei esse CEP. Confira os números.';
    el.className = 'hint cep-end' + (j && !j.ok ? ' err' : '');
    el.hidden = !el.textContent;
  });
}
function catsMarcadas(){ return Array.prototype.map.call($('catsCfg').querySelectorAll('.pick[aria-pressed="true"]:not([data-v="postos"])'), function(b){ return b.dataset.v; }); }
// O CEP (com os 8 números), a distância e os tipos de loja se salvam sozinhos, como as outras opções; o CEP pela metade não vale, e o aviso diz
function ondeAviso(t){ var m = $('ondeMsg'); m.className = t ? 'hint err' : 'hint'; m.textContent = t || ''; }
function salvaOnde(avisa, km){
  var cep = mascara($('cep').value), ok = cep.replace('-', '').length === 8, raio = km || estado.raio_km, cats = catsMarcadas();
  if (!ok && cep && avisa) ondeAviso('Digite os 8 números do CEP.');
  else if ($('ondeMsg').classList.contains('err')) ondeAviso('');
  var novoCep = ok ? cep : estado.cep;
  if (novoCep === estado.cep && raio === estado.raio_km && cats.join() === (estado.categorias || []).join()) return;
  if (raio !== estado.raio_km) setCOMB(null);  // A distância dos postos é esta
  estado.cep = novoCep; estado.raio_km = raio; estado.categorias = cats;
  salvar(km ? 'Distância salva' : 'Endereço salvo'); tudo();
}
$('cep').addEventListener('input', function(){ this.value = mascara(this.value); if (this.value.length === 9) salvaOnde(false); pintaCepCasa(); });
$('cep').addEventListener('change', function(){ salvaOnde(true); });
ligaPrazo('raio', {prontos:kmProntos([1, 2, 5]), un:['km'], ex:3, rot:'Distância em km', valor:function(){ return {n:estado.raio_km, un:'km'}; }, guarda:function(p){ salvaOnde(false, p.n); }});
$('catsCfg').addEventListener('click', function(e){
  var b = e.target.closest('.pick'); if (!b) return;
  var liga = b.getAttribute('aria-pressed') !== 'true';
  if (b.dataset.v === 'postos'){
    estado.postos = liga; setCOMB(null);
    if (!liga && ui.maisTela === 'combustivel') ui.maisTela = '';
    salvar(liga ? 'Postos de combustível ligados' : 'Postos de combustível desligados'); tudo(); return;
  }
  if (!liga && catsMarcadas().length < 2){ ondeAviso('Marque pelo menos um tipo de loja.'); return; }
  b.setAttribute('aria-pressed', String(liga));
  salvaOnde(false);
});
$('ondeForm').addEventListener('submit', function(e){ e.preventDefault(); salvaOnde(true); });

// Encontrar lojas: só o mapa, na hora, sem buscar preços
function encontrarLojas(b, msg, naLojas){
  if (MODO !== 'addon'){ toast('No Home Assistant, este botão registra as lojas perto de casa pelo mapa.'); return; }
  var cats = catsMarcadas();
  travar(b); msg.className = 'hint'; msg.textContent = 'Procurando as lojas no mapa…';
  fetch('api/lojas-mapa/atualizar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({raio_km:estado.raio_km, categorias:cats})})
    .then(function(r){ return r.json(); })
    .then(function(j){
      msg.className = 'hint ' + (j.ok ? 'ok' : 'err');
      if (!j.ok){ b.disabled = false; msg.textContent = j.msg || 'Sem resposta.'; return; }
      recarrega();
      var achou = j.msg;
      var acompanha_ = function(){
        fetch('api/lojas-mapa/teste', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(t){
          if (t.rodando){
            msg.className = 'hint'; msg.textContent = achou + (t.etapa === 'clubes' ? ' Procurando os benefícios do clube: ' + (t.loja || '') + '…'
              : ' Testando o preço de cada loja' + (t.total ? ': ' + (t.loja || '') + ' (' + t.atual + ' de ' + t.total + ')' : '') + '…');
            setTimeout(acompanha_, 2000); return;
          }
          b.disabled = false; msg.className = 'hint ok';
          desenhar(html`${achou + ' ' + (t.resumo || '')}<span class="row-form msg-bts">${naLojas ? '' : html`<button type="button" class="ghost big" data-ir="lojasSec">${bIc('store')}Ver lojas</button>`}<button type="button" class="ghost big" data-buscar-ja="1">${bIc('search')}Buscar preços agora</button></span>`, msg);
          recarrega();
        }).catch(function(){ setTimeout(acompanha_, 4000); });
      };
      acompanha_();
    })
    .catch(function(){ b.disabled = false; msg.className = 'hint err'; msg.textContent = semHA(); });
}
$('acharLojas').addEventListener('click', function(){ encontrarLojas(this, $('ondeMsg'), false); });
$('benTodas').addEventListener('click', beneficiosTodas);
$('acharLojas2').addEventListener('click', function(){ $('lojasAcharMsg').hidden = false; encontrarLojas(this, $('lojasAcharMsg'), true); });
$('lojasAcharMsg').addEventListener('click', function(e){ if (e.target.closest('[data-buscar-ja]')) $('buscar').click(); });

$('ondeMsg').addEventListener('click', function(e){ if (e.target.closest('[data-buscar-ja]')) $('buscar').click(); });

// ---------- início ---------- O aviso do Exemplo, embaixo do título. A data da última busca saiu da tela
export function pintaSync(){
  $('banner').hidden = !exemplo;
  $('bannerTxt').textContent = MODO !== 'addon'
    ? 'As lojas, os preços e os itens são inventados. No Home Assistant, o Buscar ofertas traz os do seu bairro.'
    : 'As lojas e os preços daqui são inventados.' + (DADOS.nao_abriu ? '' : (estado.cep ? ' Toque' : ' Salve o CEP e toque') + ' em Buscar ofertas para ver os do seu bairro.');
  $('bannerAcao').hidden = MODO !== 'addon' || !!estado.cep || !!DADOS.nao_abriu;
}
