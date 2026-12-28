/* O preço dos combustíveis. */
import { semHA, toast } from "../api/server.js";
import { virgula } from "../components/custom-field.js";
import { aplicaDobras } from "../components/folds.js";
import { bIc } from "../components/title-icons.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { COMB_TIPOS, MODO, estado, ui } from "../core/state.js";
import { dobraTxt, temTudo } from "./ai-memory.js";
import { pintaOpLojas } from "./settings-options.js";

// Mais › Combustíveis: os preços dos postos da cidade pela pesquisa semanal da ANP. O servidor só baixa o arquivo quando alguém pede (o botão) e
// guarda só a cidade; buscando, a tela pergunta de novo a cada 3 s.
export var COMB = null, COMB_T = null, COMB_ERRO = '';
export function setCOMB(v) { return (COMB = v); }
export function setCOMB_ERRO(v) { return (COMB_ERRO = v); }
var COMB_EX = {cidade:'Exemplópolis', uf:'EX', buscado_em:'2026-11-24T09:00:00+00:00', buscando:false, erro:'', produtos:[
  {produto:'gasolina', nome:'Gasolina', data:'2026-11-23', media:6.09, n:2, postos:[{posto:'Posto Da Ana', bairro:'Centro', rua:'Rua Das Flores 10', preco:5.99, data:'2026-11-23', km:1.2}, {posto:'Posto Do Beto', bairro:'Jardim', rua:'Rua Do Sol 20', preco:6.19, data:'2026-11-23', km:4.6}]},
  {produto:'etanol', nome:'Etanol', data:'2026-11-23', media:4.19, n:1, postos:[{posto:'Posto Da Ana', bairro:'Centro', rua:'Rua Das Flores 10', preco:4.19, data:'2026-11-23', km:1.2}]}]};
// o exemplo com a Distância (a do Onde): só os postos no raio, com o km
function combEx(){
  var r = estado.raio_km || 2, ps = [];
  COMB_EX.produtos.forEach(function(p){
    var xs = p.postos.filter(function(x){ return x.km <= r; });
    if (xs.length) ps.push({produto:p.produto, nome:p.nome, data:p.data, media:p.media, n:xs.length, postos:xs});
  });
  return {cidade:COMB_EX.cidade, uf:COMB_EX.uf, buscado_em:COMB_EX.buscado_em, buscando:false, erro:'', raio_km:r, produtos:ps};
}
export function carregaComb(buscar){
  if (MODO !== 'addon'){ COMB = buscar ? combEx() : (COMB || {cidade:'Exemplópolis', produtos:[], buscando:false, erro:''}); pintaComb(); return; }
  clearTimeout(COMB_T);
  if (!COMB && !COMB_ERRO) pintaComb();
  fetch('api/combustivel' + (buscar ? '?buscar=1' : ''), {cache:'no-store'}).then(respostaJson).then(function(j){
    COMB = j; COMB_ERRO = ''; pintaComb();
    if (j.buscando && naComb()) COMB_T = setTimeout(function(){ carregaComb(false); }, 3000);
  }).catch(function(e){
    COMB_ERRO = semRespostaTxt(e);
    if (buscar && COMB){ COMB.buscando = false; toast(COMB_ERRO + ' Tente de novo.'); }
    pintaComb();
    COMB_T = setTimeout(tentaComb, 5000);
  });
}
// A espera, a frase da família com o botão e, com a conexão de volta, os preços sozinhos. Com os preços já na tela, eles ficam, e ela tenta de novo
// por trás
function naComb(){ return ui.view === 'mais' && ui.maisTela === 'combustivel'; }
function tentaComb(){ if (COMB_ERRO && naComb()) carregaComb(false); }
window.addEventListener('online', tentaComb);
// o que não veio: a frase do servidor (503: os dados que não abriram), «Não consegui abrir agora.» num erro dele e, com uma página no lugar da resposta, a do semHA
export function respostaJson(r){
  if (r.ok) return r.json();
  return r.json().catch(function(){ return {}; }).then(function(j){ throw r.status === 500 ? new Error('Não consegui abrir agora.') : r.status === 503 && j.erro ? new Error(j.erro) : new TypeError('sem o app'); });
}
export function semRespostaTxt(e){ return e instanceof TypeError || e instanceof SyntaxError ? semHA(true) : e.message; }
export function semResposta(txt, qual){ return '<div class="panel"><p class="hint" role="status">' + esc(txt) + '</p><div class="row-form"><button type="button" class="ghost big" data-tenta="' + qual + '">' + bIc('refresh') + 'Tentar de novo</button></div></div>'; }
// 1.150.0 (o teste igual dos 8 apps: o aviso dizia «Tente de novo.» e não havia onde tocar): o cartão que se lê sozinho ganha
// o botão embaixo do aviso; quando a resposta vem, o botão sai
export function tentaAqui(el, qual){
  var onde = el.closest('.set-row') || el, b = onde.nextElementSibling, tem = !!b && b.matches('[data-tenta-em]');
  if (tem && !qual) b.remove();
  if (!tem && qual) onde.insertAdjacentHTML('afterend', '<div class="row-form" data-tenta-em><button type="button" class="ghost big" data-tenta="' + qual + '">' + bIc('refresh') + 'Tentar de novo</button></div>');
}
// O app tenta de novo sozinho a cada 5 s. Com a mesma resposta, o aviso e o botão ficam os que já estão na tela: trocados por outros iguais, o toque
// e o cursor do teclado se perdiam
export function poe(el, h){ if (el._posto === h && el.querySelector('[data-tenta]')) return; el._posto = h; el.innerHTML = h; }
// Mais › Combustíveis, um cartão por combustível escolhido em Opções (combSel), com os postos mais baratos; o Procurar acha um posto ou um bairro
var COMB_Q = '';
export function combSel(){
  var v = arr(estado.combustiveis), ks = COMB_TIPOS.map(function(t){ return t[0]; });
  var sel = ks.filter(function(k){ return v.indexOf(k) >= 0; });
  return sel.length ? sel : ks;
}
// O Mapa de um posto, pelo nome e o endereço da ANP (a cidade da casa quando o posto é dela), no Google Maps
function mapaPosto(x, c){
  var q = [x.posto, x.rua, x.bairro, x.cidade || c.cidade, c.uf].filter(Boolean).join(', ');
  return '<a class="src map-a" href="https://www.google.com/maps/search/?api=1&amp;query=' + esc(encodeURIComponent(q)) + '" target="_blank" rel="noopener" aria-label="Abrir ' + esc(x.posto) + ' no mapa"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>Mapa</a>';
}
export function pintaComb(){
  var el = $('combCorpo'); if (!el) return;
  if (!COMB){ $('combLinha').hidden = $('combNada').hidden = true; poe(el, COMB_ERRO ? semResposta(COMB_ERRO, 'comb') : '<p class="hint g-esperando">Carregando…</p>'); return; }
  var c = COMB, dm = function(iso){ return iso ? iso.slice(8, 10) + '/' + iso.slice(5, 7) : ''; }, h = '', sel = combSel(), q = dobraTxt(COMB_Q), achou = false;
  var anpLink = '<a class="site" href="https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis" target="_blank" rel="noopener noreferrer">ANP</a>';
  var fuel = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16M3 21h12M6 8h6"/><path d="M14 11h2a2 2 0 0 1 2 2v3a1.5 1.5 0 0 0 3 0V8l-3-3"/></svg>';
  var ps = arr(c.produtos).filter(function(p){ return sel.indexOf(p.produto) >= 0; });
  ps.forEach(function(p){
    var postos = arr(p.postos).filter(function(x){ return !q || temTudo(dobraTxt([p.nome, x.posto, x.bairro, x.rua].join(' ')), q); });
    if (!postos.length) return;
    achou = true;
    var id = 'h-comb-' + p.produto.replace(/\W+/g, '-');
    h += '<section class="panel comb-card" data-produto="' + esc(p.produto) + '" aria-labelledby="' + id + '"><div class="sec-head"><h2 id="' + id + '"><span class="h-ic" aria-hidden="true">' + fuel + '</span>' + esc(p.nome) + '</h2></div>'
      + '<p class="sec-meta">Média de ' + brl.format(p.media) + ' em ' + p.n + ' posto' + (p.n === 1 ? '' : 's') + ', coleta de ' + dm(p.data) + '.</p>'
      + '<ul class="comb-postos">' + postos.map(function(x){
        var km = x.km != null ? String(x.km).replace('.', ',') + ' km' : '';
        return '<li><span class="comb-p"><b>' + esc(x.posto) + '</b><span>' + esc([km, x.bairro, x.rua, x.cidade].filter(Boolean).join(' · ')) + '</span>' + mapaPosto(x, c) + '</span><b class="comb-v">' + brl.format(x.preco) + '</b></li>';
      }).join('') + '</ul></section>';
  });
  var tem = ps.length > 0;
  h += '<section class="panel" id="combustivel" aria-labelledby="h-comb"><div class="sec-head"><h2 id="h-comb"><span class="h-ic" aria-hidden="true">' + bIc('refresh').replace(' class="b-ic"', '') + '</span>Pesquisa da ANP</h2></div>'
    + '<p class="sec-meta" id="combHint">' + (c.buscando ? 'Buscando os preços…' : tem ? (c.raio_km ? 'Postos a até ' + virgula(c.raio_km) + ' km de casa' : 'Postos de ' + esc(c.cidade)) + ' na pesquisa semanal da ' + anpLink + '. Nem todo posto entra toda semana.' + (c.aviso ? ' ' + esc(c.aviso) : '')
      : esc(c.erro || '') || 'Os preços dos postos da cidade, pela pesquisa semanal da ' + anpLink + '.') + '</p>'
    + '<div class="row-form"><button type="button" class="ghost big" id="combBuscar"' + (c.buscando ? ' disabled' : '') + '>' + bIc('refresh') + (c.buscando ? 'Buscando…' : tem ? 'Atualizar' : 'Ver preços dos postos') + '</button></div></section>';
  el.innerHTML = h;
  $('combNada').hidden = !q || achou;
  $('combLinha').hidden = !tem;
  aplicaDobras();
  $('combBuscar').addEventListener('click', function(){ if (COMB) COMB.buscando = MODO === 'addon'; pintaComb(); carregaComb(true); });
}
$('combBusca').addEventListener('input', function(){ COMB_Q = this.value; pintaComb(); });
// Opções › Lojas, o Encontrar lojas a cada e o Procurar os benefícios a cada (o servidor faz sozinho), cada um com o Avisar no celular e, ligado, o
// Quem recebe (as pessoas da casa, pelo api/avisos/pessoas) e o Testar no meu celular
export var AV_PESSOAS, AV_PEDIDO = null;
export var IC_USERS = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0M16 4a4 4 0 0 1 0 8M22 21a7 7 0 0 0-4-6.3"/></svg>';
export var IC_PESSOA = '<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>';
export var IC_MANDAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z"/><path d="m21.854 2.147-10.94 10.939"/></svg>';
export function pessoasAviso(){
  if (AV_PEDIDO || AV_PESSOAS !== undefined) return;
  if (MODO !== 'addon'){ AV_PESSOAS = {pessoas:[{id:'person.ana', nome:'Ana', celular:true, eu:true}, {id:'person.beto', nome:'Beto', celular:false, eu:false}]}; return; }
  AV_PEDIDO = fetch('api/avisos/pessoas', {cache:'no-store'}).then(function(r){ return r.json(); }).catch(function(){ return {pessoas:null}; })
    .then(function(j){ AV_PESSOAS = j; AV_PEDIDO = null; pintaOpLojas(); });
}
