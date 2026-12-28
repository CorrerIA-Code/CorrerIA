/* O roteiro das compras. */
import { erroMsg, toast } from "../api/server.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { T_IC, iconesGrupos } from "../components/title-icons.js";
import { abreJanela } from "../components/window.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { salvar } from "../core/save.js";
import { G, LOJA, MODO, NENHUMA, estado, exemplo, ui } from "../core/state.js";
import { salvarUI } from "../core/theme.js";
import { dataBR, hojeSP, km, norm } from "../helpers/format.js";
import { catDe, escolhaDe, pctTxt, precosDe, ritmo, setorDe, vistoHtml } from "../helpers/price-math.js";
import { melhorTamanho, vezesDe } from "./compare.js";
import { pintaHero } from "./home.js";
import { comprado, emLista, icLista, listaAtual, listaObj, listasOn, nomeLista, paraComprar, temNenhuma } from "./lists.js";
import { pintaDeals } from "./offers.js";
import { abreDepois } from "./restock.js";
import { limiteDe, pedeLimite } from "./settings-extras.js";
import { abreCompra, comprasSoltas } from "./shopping.js";

// ===== Roteiro de compras: em até N lojas, onde comprar cada item =====
export var rotVer = null;
export function setRotVer(v) { return (rotVer = v); }  // plano que a pessoa tocou para ver (null = o recomendado)
// De carro, pelo Routes do Google (a chave do Google Places): a ida da casa a cada loja e a melhor ordem do Roteiro
export var ROTAS = {}, ROTAS_LIGADO = false, ROTAS_ERRO = '', ROTA_ROT = {};
export function carregaRotas(){
  if (MODO !== 'addon' || exemplo) return;
  fetch('api/rotas').then(function(r){ return r.ok ? r.json() : null; }).then(function(j){
    if (!j) return;
    ROTAS = j.lojas || {}; ROTAS_LIGADO = !!j.ligado; ROTAS_ERRO = j.erro || ''; ROTA_ROT = {};
    var st = $('gRotasSt'); st.textContent = ROTAS_ERRO; st.hidden = !ROTAS_ERRO;
    pintaRoteiro(); pintaDeals();
  }).catch(function(){});
}
function minTxt(m){ return m < 60 ? m + ' min' : Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + String(m % 60).padStart(2, '0') : ''); }
function carroTxt(id){ var r = ROTAS[id]; return r ? km(r.km) + ' · ' + minTxt(r.min) + ' de carro' : ''; }
export function distLoja(id){ var r = ROTAS[id], l = LOJA[id]; return r ? r.km : l && l.distancia_km != null ? l.distancia_km : 5; }
// a melhor ordem pelo Google (um pedido por conjunto de lojas; o servidor guarda por 30 dias); sem ela, da mais perto
function ordemGoogle(ids){
  if (ids.length < 2 || !ROTAS_LIGADO || ROTAS_ERRO || MODO !== 'addon' || exemplo) return null;
  var k = ids.toSorted().join('|'), r = ROTA_ROT[k];
  if (r === undefined){
    ROTA_ROT[k] = 'pede';
    fetch('api/rotas/roteiro', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ids:ids})})
      .then(function(x){ return x.ok ? x.json() : {}; })
      .then(function(j){ ROTA_ROT[k] = j && arr(j.ordem).length ? j : null; if (j && j.erro){ ROTAS_ERRO = j.erro; } pintaRoteiro(); })
      .catch(function(){ ROTA_ROT[k] = null; });
    return null;
  }
  return r && r !== 'pede' ? r : null;
}
// principal: os da lista aberta (o cupom do Início); senão, os das listas escolhidas no Roteiro (nenhuma: todos)
// 1.25.0: sem uma escolha sua, o tamanho que compensa mais (a Melhor compra da Minha lista, numa loja física) vale como
// escolhido no roteiro: o preço do pacote e a loja dele; a escolha com o ✓ continua mandando
function compensaDe(it, p, r){
  if (it.escolha) return null;
  var mt = melhorTamanho(it, r, p), dc = mt && mt.principal ? mt.dica : null;
  if (!dc || dc.online || !G[dc.id]) return null;
  return {y:{id:dc.id, v:dc.total, preco:dc.total, frete:0, online:false, obs:dc.como, link:dc.link || ''}, emb:dc.como, total:dc.total, q:1, auto:true};
}
// o que falta comprar da lista: numa lista pronta, o que não está marcado como comprado; sem ela, o que não foi comprado hoje (depois do Comprar
// agora, o que já veio continuava no roteiro)
export function faltaComprar(it, id){ return listaObj(id) ? !comprado(it, id) : arr(it.compras).indexOf(hojeSP()) < 0; }
function itensDoRoteiro(principal, tudo){
  var ls = listasOn() && estado.listas.length ? [listaRoteiro()] : [];
  var res = estado.lista.filter(function(it){ return principal ? paraComprar(it) && faltaComprar(it, listaAtual()) : (!ls.length || emLista(it, ls[0])) && faltaComprar(it, ls[0]); }).map(function(it){ var p = precosDe(it.produto), r = ritmo(it.compras), es = escolhaDe(it, p) || compensaDe(it, p, r); return {it:it, r:r, p:es ? [es.y] : p, n:vezesDe(it, es), auto:!!(es && es.auto)}; })
    .filter(function(x){ return tudo || estado.roteiro.escopo !== 'acabando' || (x.r.dias != null && x.r.dias <= 7); });
  return res;
}
function avaliaPlano(itens, combo, online){
  var pl = {lojas:{}, online:[], fora:[], total:0, cobre:0};
  itens.forEach(function(x){
    var loja = x.p.filter(function(y){ return !y.online && combo.indexOf(y.id) >= 0; })[0];
    var net = online ? x.p.filter(function(y){ return y.online; })[0] : null;
    if (net && (!loja || net.v < loja.v)){ pl.online.push({x:x, y:net}); pl.total += net.v * x.n; pl.cobre++; return; }
    if (!loja){ pl.fora.push(x); return; }
    (pl.lojas[loja.id] = pl.lojas[loja.id] || []).push({x:x, y:loja}); pl.total += loja.v * x.n; pl.cobre++;
  });
  pl.total = Math.round(pl.total * 100) / 100;
  pl.ids = Object.keys(pl.lojas).sort(function(a, b){ return distLoja(a) - distLoja(b); });
  pl.dist = pl.ids.reduce(function(s, id){ return s + distLoja(id); }, 0);
  pl.custo = pl.total;  // Só os produtos (o combustível da ida e volta saiu do Roteiro)
  return pl;
}
function melhorPlano(a, b){
  if (!b) return true;
  if (a.cobre !== b.cobre) return a.cobre > b.cobre;
  if (Math.abs(a.custo - b.custo) > 0.004) return a.custo < b.custo;
  if (a.ids.length !== b.ids.length) return a.ids.length < b.ids.length;
  return a.dist < b.dist;
}
function planos(itens, K, online){
  var nota = {};
  itens.forEach(function(x){
    var min = (x.p.filter(function(y){ return !y.online; })[0] || {}).v;
    x.p.forEach(function(y){ if (!y.online) nota[y.id] = (nota[y.id] || 0) + min / y.v; });
  });
  // no máximo 16 lojas candidatas, as que mais aparecem com bom preço
  var ids = Object.keys(nota).sort(function(a, b){ return nota[b] - nota[a]; }).slice(0, 16);
  var porK = [], melhor = null;
  for (var k = 1; k <= Math.min(K, ids.length); k++){
    var c = [];
    (function vai(ini){
      if (c.length === k){ var pl = avaliaPlano(itens, c, online); if (melhorPlano(pl, melhor)) melhor = pl; return; }
      for (var i = ini; i < ids.length; i++){ c.push(ids[i]); vai(i + 1); c.pop(); }
    })(0);
    porK.push({k:k, pl:melhor});
  }
  if (!porK.length) porK.push({k:0, pl:avaliaPlano(itens, [], online)});
  return porK;
}
export function economiaPlano(pl){
  var e = 0;
  pl.online.concat.apply(pl.online, pl.ids.map(function(id){ return pl.lojas[id]; })).forEach(function(z){
    var p = z.x.p; e += (p.reduce(function(s, y){ return s + y.v; }, 0) / p.length - z.y.v) * z.x.n;
  });
  return Math.max(0, Math.round(e * 100) / 100);
}
export function calculaRoteiro(principal, tudo){
  var ro = estado.roteiro, itens = itensDoRoteiro(principal, tudo), comPreco = itens.filter(function(x){ return x.p.length; });
  var out = {itens:itens, comPreco:comPreco, semPreco:itens.filter(function(x){ return !x.p.length; })};
  if (!comPreco.length) return out;
  var online = estado.categorias.indexOf('online') >= 0;
  out.porK = planos(comPreco, ro.paradas, online);
  var max = out.porK[out.porK.length - 1].pl;
  // menos paradas quando a parada a mais economiza pouco; Com o carro, o combustível conta (mais paradas podem custar mais)
  var melhor = out.porK.filter(function(r){ return r.pl.cobre === max.cobre; }).reduce(function(m, r){ return !m || r.pl.custo < m.custo - 0.004 ? r.pl : m; }, null);
  out.rec = out.porK.filter(function(r){ return r.pl.cobre === max.cobre && r.pl.custo - melhor.custo < Math.max(5, Math.min(15, melhor.custo * 0.03)); })[0];
  out.max = max; out.melhor = melhor;
  var ideal = 0, lojasIdeal = {};
  comPreco.forEach(function(x){
    var y = x.p.filter(function(z){ return online || !z.online; })[0];
    if (!y) return;
    ideal += y.v * x.n; if (!y.online) lojasIdeal[y.id] = 1;
  });
  out.ideal = {total:Math.round(ideal * 100) / 100, n:Object.keys(lojasIdeal).length};
  return out;
}
function linkRota(ids){
  var casa = estado.cep ? estado.cep + ', Brasil' : '';
  var pts = ids.map(function(id){ var l = LOJA[id] || {}; return G[id].nome + (l.endereco ? ', ' + l.endereco : '') + (estado.cep ? ', ' + estado.cep : ''); });
  var u = 'https://www.google.com/maps/dir/?api=1&travelmode=driving';
  if (casa){ u += '&origin=' + encodeURIComponent(casa) + '&destination=' + encodeURIComponent(casa) + '&waypoints=' + pts.map(encodeURIComponent).join('%7C'); }
  else { u += '&destination=' + encodeURIComponent(pts[pts.length - 1]) + (pts.length > 1 ? '&waypoints=' + pts.slice(0, -1).map(encodeURIComponent).join('%7C') : ''); }
  return u;
}
export function paradasTxt(n){ return n + (n > 1 ? ' paradas' : ' parada'); }
function pintaRotCtrl(){
  var ro = estado.roteiro;
  $('rotParadas').innerHTML = [1, 2, 3, 4].map(function(n){ return '<button type="button" data-v="' + n + '" aria-pressed="' + (ro.paradas === n) + '">' + n + '</button>'; }).join('');
  $('rotEscopo').innerHTML = [['tudo', 'Lista toda', IC_PICK.lista], ['acabando', 'Acabando', IC_PICK.relogio]].map(function(t){ return '<button type="button" data-v="' + t[0] + '" aria-pressed="' + (ro.escopo === t[0]) + '">' + icPick(t[2]) + '<span>' + t[1] + '</span></button>'; }).join('');
  var ls = listasOn() ? estado.listas : [];
  $('rotListasG').hidden = !ls.length;
  var sel = listaRoteiro();  // Uma lista ou Nenhuma, sem Todas
  $('rotListas').innerHTML = !ls.length ? '' : idsRoteiro().map(function(id){ return '<button type="button" data-rl="' + esc(id) + '" aria-pressed="' + (id === sel) + '">' + icPick(icLista(id)) + '<span>' + esc(nomeLista(id)) + '</span></button>'; }).join('');
}
// O carrinho de verdade no site da loja (Giassi, Angeloni e as do mesmo site), pelo CEP: em cada parada dessas lojas, o Simular carrinho põe os
// itens da parada no carrinho do site (sem comprar) e mostra o preço de agora, o que está fora do estoque, o frete de entregar e de retirar, o frete
// grátis e as promoções
var CARRINHO = {};  // id da parada -> [{produto, quantidade}]
var IC_CARRINHO = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/><path d="M3 4h2l2.4 11h10.8L21 8H6.2"/></svg>';
var IC_MAPA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/></svg>';
export var LOJAS_CARRINHO = [];
export function setLOJAS_CARRINHO(v) { return (LOJAS_CARRINHO = v); }  // os nomes que o servidor manda (as lojas com o carrinho no site)
function carrinhoLoja(id){
  if (MODO !== 'addon' || !estado.cep || !G[id]) return false;
  var n = norm(G[id].nome || '');
  return LOJAS_CARRINHO.some(function(nome){ var m = norm(nome); return m && (n === m || n.indexOf(m + ' ') === 0); });
}
function botaoCarrinho(id, its){
  if (!carrinhoLoja(id)) return '';
  CARRINHO[id] = its.map(function(z){ return {produto: z.x.it.produto, quantidade: z.x.n}; });
  return '<button type="button" class="ghost big" data-carrinho="' + esc(id) + '">' + IC_CARRINHO + '<span>Simular carrinho</span></button>';
}
export function botaoCompra(id){
  return '<button type="button" class="ghost big" data-comprar="' + esc(id) + '"><svg viewBox="0 0 24 24" aria-hidden="true">' + IC_CESTA + '</svg><span>'
    + (comprasComecadas()[id + '|' + listaDaCompra()] ? 'Continuar a compra' : 'Comprar agora') + '</span></button>';
}
// a dica do tamanho ou do similar, na parada e no Comprar agora
export function dicaParada(z, id){
  var e = z.x.it.escolha, mt = e && e.sim || z.x.auto ? null : melhorTamanho(z.x.it, z.x.r, z.x.p);
  return z.x.auto ? z.y.obs + ', o que compensa mais' : e && e.sim && e.rede === id ? 'Similar: ' + e.obs : mt && mt.dica && mt.dica.id === id ? 'Compensa levar ' + mt.dica.txt : '';
}
function htmlCarrinho(j){
  var tot = j.subtotal || 0, h = '<ul class="carrinho-itens">';
  arr(j.itens).forEach(function(x){
    h += '<li><span>' + (x.quantidade > 1 ? x.quantidade + ' × ' : '') + esc(x.produto) + (x.de ? ' <small>de ' + brl.format(x.de) + '</small>' : '') + '</span><span class="num">' + brl.format(x.total) + '</span></li>';
  });
  h += '</ul><div class="rot-total"><span class="lbl">No site</span><span class="por num">' + brl.format(tot) + '</span></div>';
  var fr = [];
  if (j.retirada) fr.push('Retirar' + (j.retirada.onde ? ' (' + j.retirada.onde + ')' : '') + ': ' + (j.retirada.preco ? brl.format(j.retirada.preco) : 'grátis'));
  if (j.entrega) fr.push('Entregar: ' + (j.entrega.preco ? brl.format(j.entrega.preco) + ', total de ' + brl.format(tot + j.entrega.preco) : 'grátis'));
  if (fr.length) h += '<p class="hint">' + esc(fr.join(' · ')) + '</p>';
  if (j.frete_gratis) h += '<p class="hint">' + esc(j.frete_gratis) + '.</p>';
  if (arr(j.promocoes).length) h += '<p class="hint">Promoções no carrinho: ' + esc(j.promocoes.join('; ')) + '.</p>';
  if (arr(j.fora).length) h += '<p class="hint">Fora do estoque agora: ' + esc(j.fora.join(', ')) + '.</p>';
  if (arr(j.sem_produto).length) h += '<p class="hint">Sem o produto achado no site: ' + esc(j.sem_produto.join(', ')) + '.</p>';
  return h;
}
function simulaCarrinho(id, btn){
  if (btn.disabled || !G[id]) return;
  var antes = btn.innerHTML;
  btn.disabled = true; btn.innerHTML = IC_CARRINHO + '<span>Simulando…</span>';
  fetch('api/carrinho', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({loja: G[id].nome, itens: CARRINHO[id]})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'O site da loja não respondeu. Tente de novo.'); return j; }); })
    .then(function(j){ abreJanela('Carrinho no ' + j.loja, 'roteiro', htmlCarrinho(j), null, true); })
    .catch(function(e){ toast(erroMsg(e)); })
    .then(function(){ btn.disabled = false; btn.innerHTML = antes; });
}
export function pintaRoteiro(){
  pintaRotCtrl();
  var el = $('rotRes'), daLista = listaDaCompra();
  ROT = null;
  var vazio = function(t){ el.innerHTML = comprasSoltas([]) + '<p class="empty">' + t + '</p>'; };  // A compra começada continua à mão
  if (!estado.lista.length) return vazio('Adicione itens à lista para montar o roteiro.');
  if (!itensDoRoteiro().length && estado.roteiro.escopo !== 'acabando') return vazio(estado.lista.some(function(it){ return !daLista || emLista(it, daLista); }) ? 'Tudo comprado.' : 'Nenhum item nas listas escolhidas.');
  var c = calculaRoteiro();
  if (!c.itens.length) return vazio('Nada acaba nos próximos 7 dias. Escolha "Lista toda" para montar o roteiro com tudo.');
  if (!c.porK) return vazio('Os preços aparecem depois da próxima busca. Aí o roteiro fica pronto.');
  var ver = c.rec;
  if (rotVer != null) c.porK.forEach(function(r){ if (r.k === rotVer) ver = r; });
  var pl = ver.pl, n = pl.ids.length, eco = economiaPlano(pl);
  ROT = {pl:pl, sem:c.semPreco, limite:limiteDoRoteiro(pl, c.semPreco)};
  var h = comprasSoltas(pl.ids) + '<div class="rot-total"><span class="lbl">Total</span><span class="por num">' + brl.format(pl.custo) + '</span><span class="rot-sub">'
    + (n ? 'em ' + paradasTxt(n) : 'sem sair de casa') + (pl.online.length && n ? ' + pedido online' : '') + (eco > 0 ? ' · economia de ' + brl.format(eco) + ' sobre o preço médio' : '') + '</span></div>' + limiteHtml(ROT.limite);
  if (ver === c.rec && c.max.ids.length > n && c.max.cobre === pl.cobre){
    var dif = pl.custo - c.max.custo;
    h += '<p class="i-nota">' + esc('Com ' + paradasTxt(c.max.ids.length) + ' a economia sobe só ' + brl.format(dif) + ', por isso recomendo ' + paradasTxt(n) + '. Compare as opções abaixo.') + '</p>';
  }
  var og = ordemGoogle(pl.ids), ids = og ? og.ordem.filter(function(id){ return pl.lojas[id]; }) : pl.ids;
  if (ids.length !== pl.ids.length){ ids = pl.ids; og = null; }  // uma loja sem o lugar no mapa fica fora da rota do Google
  var lis = ids.map(function(id, i){
    var its = pl.lojas[id], sub = its.reduce(function(s, z){ return s + z.y.v * z.x.n; }, 0), l = LOJA[id];
    return '<li class="parada"><div class="parada-h"><span class="parada-n">' + (i + 1) + '</span><b>' + esc(G[id].nome) + '</b><span class="chip">' + esc(G[id].singular) + '</span><span class="sub num">' + (ROTAS[id] ? carroTxt(id) + ' · ' : l && l.distancia_km != null ? km(l.distancia_km) + ' · ' : '') + brl.format(sub) + '</span></div>'
      + '<ul>' + its.map(function(z){
        var dica = dicaParada(z, id);
        return '<li><span>' + (z.x.n > 1 ? z.x.n + ' × ' : '') + esc(z.x.it.produto) + (dica ? '<small class="r-dica">' + esc(dica) + '</small>' : '') + vistoHtml(z.x.it.produto, id) + '</span><span class="num">' + brl.format(z.y.v * z.x.n) + (z.y.clube ? ' <small>clube</small>' : '') + (z.y.desc ? ' <small>−' + pctTxt(z.y.desc) + '%</small>' : '') + '</span></li>';
      }).join('') + '</ul><div class="row-form carrinho-row">' + botaoCompra(id) + botaoCarrinho(id, its) + '</div></li>';
  });
  var porNet = {};  // um laço, não o Object.groupBy: num WebView antigo ele não existe
  pl.online.forEach(function(z){ (porNet[z.y.id] = porNet[z.y.id] || []).push(z); });
  Object.keys(porNet).forEach(function(id){
    var its = porNet[id], sub = its.reduce(function(s, z){ return s + z.y.v * z.x.n; }, 0), prazo = Math.max.apply(null, its.map(function(z){ return z.y.prazo || 0; }));
    lis.push('<li class="parada"><div class="parada-h"><span class="chip">Online</span><b>' + esc(G[id].nome) + '</b><span class="sub num">' + (prazo ? 'chega em ' + prazo + (prazo > 1 ? ' dias' : ' dia') + ' · ' : '') + brl.format(sub) + '</span></div>'
      + '<ul>' + its.map(function(z){ return '<li><span>' + (z.x.n > 1 ? z.x.n + ' × ' : '') + esc(z.x.it.produto) + vistoHtml(z.x.it.produto, id) + '</span><span class="num">' + brl.format(z.y.v * z.x.n) + (z.y.carrinho ? ' + frete' : z.y.frete ? ' c/ frete' : '') + '</span></li>'; }).join('') + '</ul></li>');
  });
  h += '<ol class="paradas">' + lis.join('') + '</ol>';
  if (n) h += (og ? '<p class="hint">Ordem pelo Google, de carro: ' + km(og.km) + ' e ' + minTxt(og.min) + ', ida e volta.</p>' : '')
    + (ROTAS_ERRO ? '<p class="hint">' + esc(ROTAS_ERRO) + '</p>' : '')
    + '<div class="row-form rota-row"><a class="ghost big" href="' + esc(linkRota(ids)) + '" target="_blank" rel="noopener">' + IC_MAPA + '<span>Abrir rota no Maps</span></a></div>';
  function blocoSemPreco(titulo, itens){
    if (!itens.length) return '';
    var qtd = itens.length + (itens.length === 1 ? ' item' : ' itens');
    return '<details class="rot-aviso"><summary>'
      + '<svg class="ra-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5h.01"/></svg>'
      + '<span class="ra-t">' + esc(titulo) + '</span>'
      + '<span class="ra-n num">' + qtd + '</span>'
      + '<svg class="ra-ch" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'
      + '</summary><ul class="rot-aviso-lista">'
      + itens.map(function(x){ return '<li>' + (x.n > 1 ? x.n + ' × ' : '') + esc(x.it.produto) + '</li>'; }).join('')
      + '</ul></details>';
  }
  h += blocoSemPreco('Sem preço nas lojas deste roteiro', pl.fora);
  h += blocoSemPreco('Sem preço em nenhuma loja', c.semPreco);
  var vistos = {}, ops = [];
  c.porK.forEach(function(r){
    var chaveP = r.pl.ids.toSorted().join('|') + '#' + r.pl.online.length;
    if (vistos[chaveP]) return; vistos[chaveP] = 1;
    var m = r.pl.ids.length, falta = c.comPreco.length - r.pl.cobre;
    ops.push('<li><button type="button" class="rot-op" data-rotk="' + r.k + '" aria-pressed="' + (r === ver) + '"><span>' + '<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">' + (m ? T_IC.pin : IC_PICK.online) + '</svg>' + (m ? paradasTxt(m) : 'Só online') + (r === c.rec ? ' · recomendado' : '') + '</span><span class="num">' + brl.format(r.pl.custo) + (falta ? ' · sem ' + falta + (falta > 1 ? ' itens' : ' item') : economiaPlano(r.pl) > 0 ? ' · economia de ' + brl.format(economiaPlano(r.pl)) : '') + '</span></button></li>');
  });
  if (ops.length > 1) h += '<div class="group"><h3>Compare</h3><ul class="rot-ops">' + ops.join('') + '</ul></div>';
  if (c.ideal.n > n && c.ideal.total < pl.total - 0.004) h += '<p class="hint">Sem limite de paradas: ' + c.ideal.n + ' lojas, ' + brl.format(c.ideal.total) + '.</p>';
  el.innerHTML = h; iconesGrupos(el);
}
$('rotParadas').addEventListener('click', function(e){ var b = e.target.closest('button'); if (!b) return; estado.roteiro.paradas = Number(b.dataset.v); rotVer = null; salvar(); pintaRoteiro(); pintaHero(); });
$('rotEscopo').addEventListener('click', function(e){ var b = e.target.closest('button'); if (!b) return; estado.roteiro.escopo = b.dataset.v; rotVer = null; salvar(); pintaRoteiro(); pintaHero(); });
// a lista do roteiro: uma lista pronta ou Nenhuma (os itens sem lista), uma escolha só; sem Todas. Sem escolha guardada, a lista aberta na Minha
// lista, ou a primeira
function idsRoteiro(){ return estado.listas.map(function(l){ return l.id; }).concat(temNenhuma() ? [NENHUMA] : []); }
function listaRoteiro(){
  var ids = idsRoteiro(), r = estado.roteiro.listas[0];
  return ids.indexOf(r) >= 0 ? r : listaAtual() || ids[0];
}
$('rotListas').addEventListener('click', function(e){
  var b = e.target.closest('[data-rl]'); if (!b || !b.dataset.rl) return;
  estado.roteiro.listas = [b.dataset.rl];
  rotVer = null; salvar(); pintaRoteiro();
});
$('rotRes').addEventListener('click', function(e){ var c = e.target.closest('[data-carrinho]'); if (c) return simulaCarrinho(c.dataset.carrinho, c); var cp = e.target.closest('[data-comprar]'); if (cp) return abreCompra(cp.dataset.comprar); if (e.target.closest('#rotDepois')) return abreDepois(); var b = e.target.closest('[data-rotk]'); if (!b) return; rotVer = Number(b.dataset.rotk); pintaRoteiro(); });

/* =====: o Comprar agora de cada parada: a lista daquela loja numa tela só, para marcar com uma mão. O que está marcado fica neste aparelho, por
   loja e lista, até 12 horas depois do último toque: a tela pode fechar e a conexão cair. O Terminar é o Comprei hoje dos marcados, com o Desfazer
   (que devolve a compra como estava) e o Quanto pagou?. */
export var IC_CESTA = '<path d="m15 11-1 9"/><path d="m19 11-4-7"/><path d="M2 11h20"/><path d="m3.5 11 1.6 7.4a2 2 0 0 0 2 1.6h9.8a2 2 0 0 0 2-1.6l1.7-7.4"/><path d="M4.5 15.5h15"/><path d="m5 11 4-7"/><path d="m9 11 1 9"/>';
export var ROT = null, COMPRA = null, COMPRA_MS = 12 * 3600000, compraT = null;
export function setCompraT(v) { return (compraT = v); }
export function setCOMPRA(v) { return (COMPRA = v); }  // ROT: o que o Roteiro mostra, {pl, sem: os itens sem preço}
export function listaDaCompra(){ return listasOn() && estado.listas.length ? listaRoteiro() : ''; }
// {'<loja>|<lista>': {loja, nome, lista, em, itens:[{k, n (o nome), q, v (o preço de cada um; 0: sem), d (a dica)}], ok:[k, na ordem dos toques]}}
export function comprasComecadas(){
  var g = ui.compras && typeof ui.compras === 'object' ? ui.compras : {}, out = {};
  Object.keys(g).forEach(function(k){ var c = g[k]; if (c && arr(c.ok).length && arr(c.itens).length && Date.now() - Number(c.em) < COMPRA_MS) out[k] = c; });
  return out;
}
export function guardaCompra(c){
  ui.compras = comprasComecadas();
  if (c.ok.length) ui.compras[c.chave] = {loja:c.loja, nome:c.nome, lista:c.lista, em:Date.now(), itens:c.itens, ok:c.ok.slice()};
  else delete ui.compras[c.chave];
  salvarUI();
}
// o que o roteiro compra em mercado (o remédio e a ração têm outra categoria no GerencIA) contra o que sobra do limite; null: sem o que dizer
function limiteDoRoteiro(pl, sem){
  if (!estado.repor.limite) return null;
  pedeLimite();
  var l = limiteDe(); if (!l || !(l.limite > 0) || !l.ate) return null;
  var its = [], tudo = 0;
  pl.ids.forEach(function(id){ tudo += pl.lojas[id].length; if (catDe(id) === 'mercados') its = its.concat(pl.lojas[id]); });
  pl.online.forEach(function(z){ tudo++; if (['farmacias', 'petshops'].indexOf(setorDe(z.x.it.produto)) < 0) its.push(z); });
  if (!its.length) return null;
  var n = pl.fora.concat(sem).filter(function(x){ return ['farmacias', 'petshops'].indexOf(setorDe(x.it.produto)) < 0; }).length;
  var cent = function(v){ return Math.round(v * 100) / 100; }, soma_ = cent(its.reduce(function(s, z){ return s + z.y.v * z.x.n; }, 0)), sobra = cent(l.limite - l.gasto);
  return {nome:l.nome, ate:l.ate, sobra:sobra, soma:soma_, passa:cent(soma_ - sobra), so:its.length === tudo, sem:n, itens:its};
}
function limiteHtml(l){
  if (!l) return '';
  var ate = ' até ' + dataBR(l.ate) + '. ', da = (l.so ? 'Esta lista dá ' : 'No mercado, esta lista dá ') + brl.format(l.soma), sem = l.sem ? (l.sem === 1 ? ' 1 item sem preço fica' : ' ' + l.sem + ' itens sem preço ficam') + ' fora da conta.' : '';
  if (l.passa < 0.005) return '<p class="hint rot-cabe" id="rotLimite">' + esc(l.nome + ': sobram ' + brl.format(l.sobra) + ' do limite' + ate + da + ' e cabe.' + sem) + '</p>';
  return '<div class="rot-aviso" id="rotLimite"><div class="rot-aviso ra-linha"><svg class="ra-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5h.01"/></svg><span class="ra-t">'
    + (l.sobra > 0 ? 'Passa ' + brl.format(l.passa) + ' do limite do mês' : 'O limite do mês já ' + (l.sobra < 0 ? 'passou' : 'acabou')) + '</span></div><div class="rot-aviso-acoes"><p class="rot-lim-t">'
    + esc(l.nome + ': ' + (l.sobra > 0 ? 'sobram ' + brl.format(l.sobra) : l.sobra < 0 ? brl.format(-l.sobra) + ' acima' : 'nada sobra') + ate + da + '.' + sem) + '</p>'
    + '<div class="row-form"><button type="button" class="ghost big" id="rotDepois">' + icPick(IC_PICK.relogio) + '<span>Deixar para depois</span></button></div></div></div>';
}
