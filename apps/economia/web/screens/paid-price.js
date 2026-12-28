/* Quanto pagou. */
import { erroMsg, lida, toast } from "../api/server.js";
import { icPick } from "../components/icons.js";
import { sugFechar } from "../components/suggestions.js";
import { T_IC, bIc } from "../components/title-icons.js";
import { JN, abreJanela, fechaJanela, fotoJn } from "../components/window.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { acompanha } from "../core/save.js";
import { G, LOJA, MODO, gravarLocal, lerLocal } from "../core/state.js";
import { corta, hojeSP, norm } from "../helpers/format.js";
import { catAtiva } from "../helpers/offers.js";
import { escolhaDe, noSetor, precosDe, setorDe } from "../helpers/price-math.js";
import { recusar } from "../shared/refuse-field.js";
import { vezesDe } from "./compare.js";
import { IC_PAGO, KEY_PAGO, PAGO, PAGO_FEITO, PAGO_VAI, lerReais, mostraDesfazer, pagoT, setPAGO, setPAGO_FEITO, setPAGO_VAI, setPagoT } from "./list.js";
import { distLoja } from "./route.js";

function reaisTxt(v){ return v ? Number(v).toFixed(2).replace('.', ',') : ''; }
// as lojas da janela: as do começo (as que têm o preço) e as mais perto, sem repetir o nome; até 7, mais o Outra
export function lojasPago(comeco, ok){
  var vistos = {}, perto = Object.keys(LOJA).filter(function(id){ return G[id] && G[id].cat !== 'online' && catAtiva(id) && acompanha(id) && ok(id); })
    .sort(function(a, b){ return distLoja(a) - distLoja(b); });
  return comeco.concat(perto).filter(function(id){
    var k = G[id] ? norm(G[id].nome) : '';
    if (!k || vistos[k]) return false;
    vistos[k] = true; return true;
  }).slice(0, 7);
}
// de um item: o preço de cada um na loja escolhida (ou na mais barata), e o de cada outra loja, para quando ela troca
export function pagoDoItem(it){
  var ps = precosDe(it.produto), es = escolhaDe(it, ps), precos = {}, n = vezesDe(it, es), loja = es ? es.y.id : ps.length ? ps[0].id : '';
  ps.forEach(function(y){ precos[y.id] = y.v; });
  if (es) precos[loja] = es.y.v;
  return {nome:it.produto, itens:[{produto:it.produto, qtd:n}], n:n, precos:precos, loja:loja, data:hojeSP(), msg:'Comprado: ' + it.produto,
    lojas:lojasPago((loja ? [loja] : []).concat(ps.map(function(y){ return y.id; })), noSetor(setorDe(it.produto)))};
}
export function maisPago(c){
  return MODO === 'addon' ? {rot:'Quanto pagou?', ic:'<svg class="toast-ic" viewBox="0 0 24 24" aria-hidden="true">' + IC_PAGO + '</svg>', faz:function(){ abrePago(c); }} : null;
}
// c: {nome, itens:[{produto, qtd, preco?}], data, lojas, loja, msg} e, de um item, n e precos; de uma compra de vários, total
function abrePago(c){
  setPAGO(c); c.mexeu = false;
  var compra = c.total != null, v = compra ? c.total : c.precos[c.loja], semLoja = !c.lojas.length, ic = function(d){ return '<svg viewBox="0 0 24 24" aria-hidden="true">' + d + '</svg>'; };
  abreJanela('Quanto pagou?', '', '<form class="jn-form" id="pagoForm" novalidate><p class="hint">' + esc(c.nome) + '</p>'
    + '<div class="jn-campo"><label class="jn-tit" for="pagoPreco">' + ic(T_IC.tag) + (compra ? 'Total' : c.n > 1 ? 'Preço de cada um' : 'Preço') + '</label>'
    + '<div class="reais"><input class="field num" id="pagoPreco" type="text" inputmode="decimal" maxlength="12" autocomplete="off" enterkeyhint="done" aria-required="true" placeholder="0,00" value="' + reaisTxt(v) + '"></div>'
    + '<p class="hint num" id="pagoVezes" aria-live="polite" hidden></p></div>'
    + '<div class="jn-campo"><' + (semLoja ? 'label for="pagoOutra"' : 'span') + ' class="jn-tit">' + ic(T_IC.store) + 'Loja</' + (semLoja ? 'label' : 'span') + '>'
    + '<input type="hidden" id="pagoLoja" value="' + esc(c.loja || '') + '">'
    + (semLoja ? '' : '<div class="seg escolhas" id="pagoLojas" role="group" aria-label="Loja">' + c.lojas.map(function(id){
        return '<button type="button" data-ploja="' + esc(id) + '" aria-pressed="' + (id === c.loja) + '">' + icPick(T_IC.store) + '<span>' + esc(G[id].nome) + '</span></button>';
      }).join('') + '<button type="button" data-ploja="" aria-pressed="false">' + icPick(T_IC.edit) + '<span>Outra</span></button></div>')
    + '<input class="field" id="pagoOutra" data-sug="pagoLojas" maxlength="60" autocomplete="off" aria-label="Nome da loja" placeholder="Ex.: Mercado Sol, Atacado Estrela"' + (semLoja ? '' : ' hidden') + '></div>'
    + '<p class="hint err" id="pagoErro" role="alert" hidden></p>'
    + '<div class="row-form jn-acoes"><button type="submit" class="btn" id="pagoSalvar">' + bIc('check') + 'Salvar</button></div></form>', cliquePago);
  $('jnIc').innerHTML = ic(IC_PAGO);
  pintaPagoVezes();
  JN.foto = fotoJn(); JN.salvar = salvaPago;
  // fechada sem salvar, o aviso da compra volta, com o Desfazer
  JN.aoFechar = function(){ sugFechar(); if (PAGO === c){ setPAGO(null); mostraDesfazer(c.msg, maisPago(c)); } };
}
function pintaPagoVezes(){
  var c = PAGO, el = $('pagoVezes'), v = c && c.n > 1 ? lerReais($('pagoPreco').value) : 0;
  el.hidden = !v; el.textContent = v ? c.n + ' unidades: ' + brl.format(v * c.n) : '';
}
function cliquePago(e){
  var b = e.target.closest('[data-ploja]'); if (!b || !PAGO) return;
  [].forEach.call($('pagoLojas').children, function(x){ x.setAttribute('aria-pressed', String(x === b)); });
  var id = b.dataset.ploja;
  $('pagoLoja').value = id || 'outra'; $('pagoOutra').hidden = !!id;
  if (PAGO.precos && !PAGO.mexeu) $('pagoPreco').value = reaisTxt(PAGO.precos[id]);  // o preço acompanha a loja até a pessoa escrever o dela
  pintaPagoVezes();
}
$('jnCorpo').addEventListener('input', function(e){
  if (!PAGO || e.target.id !== 'pagoPreco') return;
  PAGO.mexeu = true; $('pagoErro').hidden = true; pintaPagoVezes();
});
$('jnCorpo').addEventListener('submit', function(e){ if (e.target.id === 'pagoForm'){ e.preventDefault(); salvaPago(); } });
function salvaPago(){
  var c = PAGO, v = lerReais($('pagoPreco').value), id = $('pagoLoja').value, outra = !$('pagoOutra').hidden, bt = $('pagoSalvar');
  var erro = function(t){ $('pagoErro').textContent = t; $('pagoErro').hidden = !t; };
  if (!c || bt.disabled) return;
  erro('');
  if (!v){ erro('Escreva quanto pagou, em reais.'); recusar($('pagoPreco')); return; }
  var loja = outra ? corta($('pagoOutra').value.replace(/\s+/g, ' ').trim(), 60) : G[id] ? G[id].nome : '';
  if (outra && $('pagoLojas') && !loja){ erro('Escreva o nome da loja.'); recusar($('pagoOutra')); return; }
  var compra = c.total != null, igual = compra && Math.abs(v - c.total) < 0.005;  // o total da lista: cada item custou o que ela diz
  var corpo = {data:c.data, loja:loja, itens:c.itens.map(function(x){ var o = {produto:x.produto, qtd:x.qtd}, y = compra ? (igual ? x.preco : 0) : v; if (y) o.preco = y; return o; })};
  if (compra) corpo.total = v;
  bt.disabled = true;
  guardaPago(corpo).then(function(f){
    if (PAGO !== c){ desfazPago(f); return; }  // fechou enquanto gravava
    setPAGO(null); JN.foto = null; fechaJanela();
    setPAGO_FEITO(f);
    mostraDesfazer(f.k ? 'Sem conexão. O preço vai quando a conexão voltar.' : c.nome + ': ' + brl.format(v * (c.n || 1)) + (loja ? ' em ' + loja : ''));
  }, function(e){ if (PAGO === c){ bt.disabled = false; erro(erroMsg(e)); } });
}
function pedePago(corpo){
  return fetch('api/pago', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(corpo)})
    .then(function(r){ return lida(r, 'Não consegui guardar o preço. Tente de novo.'); });
}
function pagosNaFila(){ return arr(lerLocal(KEY_PAGO)); }
function tiraDaFila(k){ gravarLocal(KEY_PAGO, pagosNaFila().filter(function(x){ return x.k !== k; })); }
// devolve o que o Desfazer usa: {id} (o servidor guardou) ou {k} (sem conexão, na fila deste aparelho)
function guardaPago(corpo){
  return pedePago(corpo).then(function(j){ return {id:j.id}; }, function(e){
    if (!(e instanceof TypeError)) throw e;
    var f = {k:Date.now().toString(36) + Math.random().toString(36).slice(2, 6), corpo:corpo};
    gravarLocal(KEY_PAGO, pagosNaFila().concat([f]).slice(-20));
    clearTimeout(pagoT); setPagoT(setTimeout(mandaPagos, 20000));
    return {k:f.k};
  });
}
export function mandaPagos(){
  var f = pagosNaFila()[0];
  if (!f || PAGO_VAI || MODO !== 'addon') return;
  setPAGO_VAI(true); clearTimeout(pagoT);
  pedePago(f.corpo || {}).then(function(j){
    if (PAGO_FEITO && PAGO_FEITO.k === f.k) PAGO_FEITO.id = j.id;
    if (!pagosNaFila().some(function(x){ return x.k === f.k; }) && j.id) desfazPago({id:j.id});  // desfeito enquanto ia
    return true;
  }, function(e){ return !(e instanceof TypeError); }).then(function(foi){  // o que o servidor recusa também sai da fila
    setPAGO_VAI(false);
    if (!foi){ setPagoT(setTimeout(mandaPagos, 20000)); return; }
    tiraDaFila(f.k); mandaPagos();
  });
}
export function desfazPago(f){
  if (f.k && !f.id){ tiraDaFila(f.k); return; }
  guardaPago({desfazer:f.id}).catch(function(e){ toast(erroMsg(e)); });
}
window.addEventListener('online', mandaPagos);
document.addEventListener('visibilitychange', function(){ if (!document.hidden) mandaPagos(); });
