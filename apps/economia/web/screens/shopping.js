/* Comprar agora e mandar a lista. */
import { copia, toast } from "../api/server.js";
import { mudaLista } from "../components/selection.js";
import { bIc } from "../components/title-icons.js";
import { JN, abreFotoLb, abreJanela, fechaJanela } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { G, estado, ui } from "../core/state.js";
import { salvarUI } from "../core/theme.js";
import { hojeSP, norm } from "../helpers/format.js";
import { noSetor, setorDe, vistoEm } from "../helpers/price-math.js";
import { attrs, desenhar, html, live, pedacos, repeat } from "../shared/lit.js";
import { chipGratis, gratisDe } from "./benefits.js";
import { noCelular } from "./chat.js";
import { qtdDe } from "./compare.js";
import { CHECK, compraHoje, compradosTxt, setSELL_JUNTO } from "./list.js";
import { emLista, iconeItem, listaAtual, listaObj, listasOn, nomeLista } from "./lists.js";
import { lojasPago, maisPago, pagoDoItem } from "./paid-price.js";
import { COMPRA, IC_CESTA, ROT, botaoCompra, calculaRoteiro, compraT, comprasComecadas, dicaParada, faltaComprar, guardaCompra, listaDaCompra, pintaRoteiro, setCOMPRA, setCompraT } from "./route.js";
import { fotoDe, verFoto } from "./settings-extras.js";

// a compra começada numa loja que saiu das paradas (os preços mudaram, outra busca)
export function comprasSoltas(ids){
  var g = comprasComecadas(), l = listaDaCompra();
  return pedacos(Object.keys(g).filter(function(k){ return g[k].lista === l && ids.indexOf(g[k].loja) < 0; }).map(function(k){
    var c = g[k], n = c.ok.length;
    return html`<div class="parada"><div class="parada-h"><b>${c.nome}</b><span class="sub num">${n}${n === 1 ? ' item marcado' : ' itens marcados'}</span></div><div class="row-form carrinho-row">${botaoCompra(c.loja)}</div></div>`;
  }));
}
export function abreCompra(id){
  var l = listaDaCompra(), chave = id + '|' + l, g = comprasComecadas()[chave] || {itens:[], ok:[], nome:''}, faltam = {}, ja = {}, agora = {}, itens = [];
  estado.lista.forEach(function(it){ if ((!l || emLista(it, l)) && faltaComprar(it, l)) faltam[norm(it.produto)] = it; });
  var daqui = arr(ROT && ROT.pl.lojas[id]).map(function(z){ return {k:norm(z.x.it.produto), n:z.x.it.produto, q:z.x.n, v:z.y.v, d:dicaParada(z, id), s:vistoEm(z.x.it.produto, id)}; });
  // e os sem preço aqui, que a loja pode ter: os do tipo dela (um remédio não aparece no mercado)
  if (daqui.length) daqui = daqui.concat(ROT.pl.fora.concat(ROT.sem).filter(function(x){ return noSetor(setorDe(x.it.produto))(id); }).map(function(x){ return {k:norm(x.it.produto), n:x.it.produto, q:qtdDe(x.it), v:0, d:''}; }));
  daqui.forEach(function(x){ agora[x.k] = x; });
  g.itens.concat(daqui).forEach(function(x){ if (faltam[x.k] && !ja[x.k]){ ja[x.k] = 1; itens.push(agora[x.k] || x); } });
  var c = setCOMPRA({chave:chave, loja:id, lista:l, nome:G[id] ? G[id].nome : g.nome, itens:itens, ok:g.ok.filter(function(k){ return ja[k]; })});
  if (!itens.length){ setCOMPRA(null); if (ui.compras) delete ui.compras[chave]; salvarUI(); pintaRoteiro(); toast('Os itens desta compra não estão mais na lista.'); return; }
  c.fotos = {};
  itens.forEach(function(x){ var f = fotoDe(faltam[x.k]); if (f) c.fotos[x.k] = f; });
  c.hasPhotos = Object.keys(c.fotos).length > 0;
  abreJanela('Compra em ' + c.nome, '', html`<div class="cp-lista${c.hasPhotos ? ' com-foto' : ''}" id="cpLista" role="group" aria-label="Itens da compra"></div><div
    class="row-form jn-acoes cp-pe"><p class="cp-tot num" id="cpTot" aria-live="polite"></p><button type="button" class="btn" id="cpFim">${bIc('check')}Terminar</button></div>`, cliqueCompra);
  document.querySelector('#janela .janela').classList.add('compra');
  desenhar(html`<svg viewBox="0 0 24 24" aria-hidden="true">${IC_CESTA}</svg>`, $('jnIc'));
  JN.aoFechar = function(){ clearTimeout(compraT); setCOMPRA(null); telaAcesa(false); pintaRoteiro(); };
  renderPurchaseRows(); pintaPeCompra(); telaAcesa(true);
}
function linhaCompra(x){
  var f = COMPRA.fotos[x.k];
  return html`<div class="cp-linha"><button type="button" class="cp-l" role="checkbox" aria-checked="${live(String(COMPRA.ok.indexOf(x.k) >= 0))}" data-cp="${x.k}"><span class="sel-marca" aria-hidden="true">${CHECK}</span><span
    class="cp-t"><b>${x.n}${chipGratis(gratisDe(x.n))}</b>${x.q > 1 ? html`<small class="num">${x.q}${x.v ? ' × ' + brl.format(x.v) : ' unidades'}</small>` : ''}${x.d ? html`<small class="r-dica">${x.d}</small>` : ''}${x.s ? html`<small class="i-visto">${x.s}</small>` : ''}</span><span
    class="cp-v num${x.v ? '' : ' sem'}">${x.v ? brl.format(x.v * x.q) : 'sem preço'}</span></button>${
    f ? html`<button type="button" class="cp-foto" ${attrs(verFoto(f))}><img src="${f.src}" alt="" width="48" height="48" decoding="async" data-foto="${f.id}"></button>` : COMPRA.hasPhotos ? html`<span class="cp-foto vazia" aria-hidden="true">${iconeItem(x.n)}</span>` : ''}</div>`;
}
function cliqueCompra(e){
  if (!COMPRA) return;
  if (e.target.closest('#cpFim')){ terminaCompra(); return; }
  var vf = e.target.closest('[data-ver-foto]'); if (vf){ abreFotoLb(vf.dataset.verFoto, vf.dataset.verTit, vf.dataset.verSub); return; }
  var b = e.target.closest('[data-cp]'); if (!b) return;
  var k = b.dataset.cp, i = COMPRA.ok.indexOf(k);
  if (i < 0) COMPRA.ok.push(k); else COMPRA.ok.splice(i, 1);
  b.setAttribute('aria-checked', String(i < 0));
  guardaCompra(COMPRA); pintaPeCompra();
  // a linha desce um instante depois: um segundo toque no mesmo lugar não marca a de baixo
  clearTimeout(compraT); setCompraT(setTimeout(arrumaCompra, 450));
}
function somaCompra(){
  return Math.round(COMPRA.itens.reduce(function(s, x){ return COMPRA.ok.indexOf(x.k) >= 0 ? s + x.v * x.q : s; }, 0) * 100) / 100;
}
function pintaPeCompra(){
  var n = COMPRA.itens.length - COMPRA.ok.length;
  desenhar(html`<b>${brl.format(somaCompra())}</b><span>no carrinho · ${n > 1 ? 'faltam ' + n : n ? 'falta 1' : 'não falta nada'}</span>`, $('cpTot'));
  $('cpFim').disabled = !COMPRA.ok.length;
}
// a ordem: os que faltam, os que faltam sem preço nesta loja (embaixo do título deles) e, no fim, os marcados
export function renderPurchaseRows(){
  if (!COMPRA || !$('cpLista')) return;
  var findItem = function(k){ return COMPRA.itens.filter(function(x){ return x.k === k; })[0]; }, missing = COMPRA.itens.filter(function(x){ return COMPRA.ok.indexOf(x.k) < 0; });
  var unpriced = missing.filter(function(x){ return !x.v; }), checked = COMPRA.ok.map(findItem), heading = {k:''};
  var rows = missing.filter(function(x){ return x.v; }).concat(unpriced.length ? [heading].concat(unpriced, checked) : checked.concat(heading));
  desenhar(repeat(rows, function(x){ return x.k; }, function(x){ return x === heading ? html`<p class="cp-sub" id="cpSub" ?hidden=${!unpriced.length}>Sem preço nesta loja</p>` : linhaCompra(x); }), $('cpLista'));
}
// as linhas mudam de lugar à vista
function arrumaCompra(){
  var ul = $('cpLista'); if (!COMPRA || !ul) return;
  var linhas = {}, antes = {}, foco = document.activeElement;
  [].forEach.call(ul.querySelectorAll('[data-cp]'), function(b){ linhas[b.dataset.cp] = b.parentNode; antes[b.dataset.cp] = b.getBoundingClientRect().top; });
  renderPurchaseRows();
  if (foco && foco.dataset && foco.dataset.cp && foco !== document.activeElement) foco.focus({preventScroll:true});
  if (!ul.animate || window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  Object.keys(linhas).forEach(function(k){
    var d = antes[k] - linhas[k].getBoundingClientRect().top;
    if (Math.abs(d) > 1) linhas[k].animate([{transform:'translateY(' + d + 'px)'}, {transform:'none'}], {duration:220, easing:'ease'});
  });
}
function terminaCompra(){
  var c = COMPRA, deles = {};
  estado.lista.forEach(function(it){ deles[norm(it.produto)] = it; });
  var feitos = c.ok.map(function(k){ return c.itens.filter(function(x){ return x.k === k; })[0]; }).filter(function(x){ return x && deles[x.k]; }), its = feitos.map(function(x){ return deles[x.k]; });
  if (!its.length) return;
  var guardada = copia(comprasComecadas()[c.chave] || null), msg = compradosTxt(its.length), pago, ok = function(id){ return !G[c.loja] || G[id].cat === G[c.loja].cat; };
  if (its.length === 1){
    pago = pagoDoItem(its[0]);
    if (G[c.loja]){ pago.loja = c.loja; pago.precos[c.loja] = feitos[0].v; pago.lojas = lojasPago([c.loja].concat(pago.lojas), ok); }
    pago.n = pago.itens[0].qtd = feitos[0].q; pago.msg = msg;
  } else pago = {nome:msg, msg:msg, total:somaCompra(), data:hojeSP(), loja:G[c.loja] ? c.loja : '', lojas:lojasPago([c.loja], ok),
    itens:feitos.map(function(x){ return {produto:x.n, qtd:x.q, preco:x.v}; })};
  c.ok = []; guardaCompra(c); fechaJanela();
  mudaLista(function(){ compraHoje(its, listaObj(c.lista)); return msg; }, maisPago(pago));
  setSELL_JUNTO(function(){ if (!guardada) return; ui.compras = comprasComecadas(); guardada.em = Date.now(); ui.compras[c.chave] = guardada; salvarUI(); });
}
// a tela acesa enquanto se compra: o Wake Lock do navegador. Sem ele (o app aberto em http, um iPhone antigo) ou recusado, um
// vídeo mudo de um quadro parado, que o navegador trata como vídeo na tela; sem os dois, a tela apaga como sempre
var ACESA = null;
function telaAcesa(liga){
  var a = ACESA;
  if (!liga){
    ACESA = null;
    if (a && a.trava) a.trava.release().catch(function(){});
    if (a && a.video){ a.video.srcObject.getTracks().forEach(function(t){ t.stop(); }); a.video.remove(); }
    return;
  }
  if (a && (a.video || a.pedindo || a.trava && !a.trava.released)) return;
  a = ACESA = {pedindo:true};
  var comVideo = function(){
    a.pedindo = false;
    if (ACESA !== a) return;
    try {
      var cv = document.createElement('canvas'), v = document.createElement('video');
      cv.width = cv.height = 2; cv.getContext('2d').fillRect(0, 0, 2, 2);
      v.muted = true; v.setAttribute('playsinline', ''); v.setAttribute('aria-hidden', 'true'); v.tabIndex = -1; v.className = 'tela-acesa';
      v.srcObject = cv.captureStream(1);
      document.body.appendChild(v); a.video = v;
      v.play().catch(function(){});
    } catch { /* sem vídeo de canvas: a tela apaga como sempre */ }
  };
  if (!navigator.wakeLock) return comVideo();
  navigator.wakeLock.request('screen').then(function(t){ a.pedindo = false; if (ACESA === a) a.trava = t; else t.release().catch(function(){}); }, comVideo);
}
// o navegador solta a trava quando o app sai da tela: na volta, pede de novo
document.addEventListener('visibilitychange', function(){ if (!document.hidden && COMPRA) telaAcesa(true); });

/* =====: o Mandar a lista: o que falta comprar na lista aberta, num texto simples, por loja (as paradas recomendadas do Roteiro, também com ele no
   Acabando), com o preço e o total; sem preço nenhum, a lista corrida. No celular, o compartilhar do aparelho; sem ele (ou no computador), copia */
export function temParaMandar(id){ return estado.lista.some(function(it){ return (!listasOn() || emLista(it, id)) && faltaComprar(it, id); }); }
// O frete que só se vê no carrinho, como no Roteiro
function maisFrete(its){ return its.some(function(z){ return z.y.carrinho; }) ? ' + frete' : ''; }
function textoDaLista(){
  var c = calculaRoteiro(true, true), pl = c.rec && c.rec.pl, aberta = listaAtual(), porNet = {};
  var nome = 'Lista de compras' + (listaObj(aberta) ? ': ' + nomeLista(aberta) : ''), item = function(x){ return '- ' + (x.n > 1 ? x.n + ' × ' : '') + x.it.produto; };
  if (!pl || !pl.cobre) return nome + '\n\n' + c.itens.map(item).join('\n');
  pl.online.forEach(function(z){ (porNet[z.y.id] = porNet[z.y.id] || []).push(z); });
  var grupos = pl.ids.map(function(id){ return {nome:G[id].nome, its:pl.lojas[id]}; })
    .concat(Object.keys(porNet).map(function(id){ return {nome:G[id].nome + ' (online)', its:porNet[id]}; }));
  var sem = pl.fora.concat(c.semPreco);
  return [nome].concat(grupos.map(function(g){
    var soma = g.its.reduce(function(s, z){ return s + z.y.v * z.x.n; }, 0);
    return g.nome + (grupos.length > 1 ? ': ' + brl.format(soma) + maisFrete(g.its) : '') + '\n' + g.its.map(function(z){
      var e = z.x.it.escolha, obs = [z.y.clube ? 'clube' : '', z.y.carrinho ? '' : z.y.frete ? 'com frete' : '', vistoEm(z.x.it.produto, z.y.id), z.x.auto ? z.y.obs : e && e.sim && e.rede === z.y.id ? 'similar: ' + e.obs : ''].filter(Boolean).join(', ');
      return item(z.x) + ': ' + brl.format(z.y.v * z.x.n) + maisFrete([z]) + (obs ? ' (' + obs + ')' : '');
    }).join('\n');
  }), sem.length ? [(pl.fora.length ? 'Sem preço nestas lojas' : 'Sem preço') + '\n' + sem.map(item).join('\n')] : [], ['Total: ' + brl.format(pl.total) + maisFrete(pl.online)]).join('\n\n').replace(/\u00a0/g, ' ');
}
export function mandaLista(){
  var t = textoDaLista(), copiar = function(){ copiaTexto(t, 'Lista copiada'); };
  if (!noCelular() || !navigator.share) return copiar();
  navigator.share({title:'Lista de compras', text:t}).catch(function(e){ if (!e || e.name !== 'AbortError') copiar(); });  // fechou sem escolher: nada
}
// copia também com o app aberto em http, onde o navegador não tem o clipboard
function copiaTexto(t, dito){
  var aMao = function(){
    var a = document.createElement('textarea'), foco = document.activeElement, foi = false;
    a.value = t; a.readOnly = true; a.className = 'copia-fora'; document.body.appendChild(a);
    a.select(); a.setSelectionRange(0, t.length);
    try { foi = document.execCommand('copy'); } catch { /* o navegador não deixa */ }
    a.remove(); if (foco && foco.focus) foco.focus({preventScroll:true});
    toast(foi ? dito : 'Não consegui copiar. Tente de novo.');
  };
  if (!navigator.clipboard) return aMao();
  navigator.clipboard.writeText(t).then(function(){ toast(dito); }, aMao);
}
