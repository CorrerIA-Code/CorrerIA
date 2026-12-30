/* O que abre e fecha, e as abas que rolam. */
import { foldButton } from "../shared/fold-title.js";
import * as icons from "../shared/icon-set.js";
import { append, desenhoSvg, html } from "../shared/lit.js";
import { CLOSED_KEY, closedList } from "./title-icons.js";

function sectionKey(p){ var h = p.querySelector('h2'); return (h && h.id) || p.getAttribute('aria-labelledby') || ''; }
export function appliesFolds(){
  var f = closedList();
  Array.prototype.forEach.call(document.querySelectorAll('.panel'), function(p){
    var hdr = p.firstElementChild;
    if (!hdr || !(hdr.classList.contains('set-head') || hdr.classList.contains('sec-head'))) return;
    if (p.id === 'dadosAviso' || p.id === 'comecar' || p.closest('#report-body')) return;
    var k = sectionKey(p), h = hdr.querySelector('h2, h3'); if (!k || !h) return;
    // Um cartão com o data-inicio-fechado (o Mais fontes de preço) começa fechado, e a chave guardada diz que a pessoa o abriu, como no ResolvIA e
    // no MemorIA; com o que se procura dentro dele, aparece aberto (buscando)
    var off = (f.indexOf(k) >= 0) !== p.hasAttribute('data-inicio-fechado') && !p.classList.contains('searching');
    p.classList.add('fold'); p.classList.toggle('folded', off);
    foldButton(h).setAttribute('aria-expanded', String(!off));
  });
}
export function togglesFold(target){
  var p = target.closest('.panel'), k = sectionKey(p), f = closedList(), i = f.indexOf(k);
  // aberto só pela busca (a pessoa o deixou fechado): o toque fecha, sem guardar nada
  var searchOnly = p.classList.contains('searching') && (i >= 0) !== p.hasAttribute('data-inicio-fechado');
  p.classList.remove('searching');
  if (!searchOnly){
    if (i >= 0) f.splice(i, 1); else f.push(k);
    try { localStorage.setItem(CLOSED_KEY, JSON.stringify(f)); } catch {}
  }
  // O título tocado fica no mesmo lugar da tela, também no fim da página (o steady-title.js)
  window.semPular.segurar(target);
  appliesFolds();
  window.semPular.acertar();
}
// O cabeçalho inteiro fecha e abre com o mouse e o dedo; o teclado e o leitor de tela, pelo botão de dentro do título
function foldTarget(e){
  if (e.target.closest('button:not(.fold-btn), a, input, select, textarea, label')) return null;
  return e.target.closest('.panel.fold > .set-head > h2, .panel.fold > .sec-head');
}
document.addEventListener('click', function(e){ var a = foldTarget(e); if (a) togglesFold(a); });
// As pontas valem para as três barras (as Configurações, as Lojas e as categorias das Ofertas)
export function markTabs(){ Array.prototype.forEach.call(document.querySelectorAll('.more-tab-row'), tabEnds); }
function tabEnds(t){
  var w = t.parentElement;
  if (!w.classList.contains('tab-row-wrap')){
    w = document.createElement('div'); w.className = 'tab-row-wrap'; t.parentElement.insertBefore(w, t); w.appendChild(t);
    append(html`<span class="tab-row-end at-left" aria-hidden="true"><svg viewBox="0 0 24 24">${desenhoSvg(icons.CHEVRON_LEFT)}</svg></span><span class="tab-row-end at-right" aria-hidden="true"><svg viewBox="0 0 24 24">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg></span>`, w);
    t.addEventListener('scroll', function(){ tabEnds(t); });
    if (window.ResizeObserver){ var ro = new ResizeObserver(function(){ tabEnds(t); }); ro.observe(t); Array.prototype.forEach.call(t.querySelectorAll('button'), function(b){ ro.observe(b); }); }
  }
  w.classList.toggle('has-left', t.scrollLeft > 2);
  w.classList.toggle('has-right', t.scrollLeft + t.clientWidth < t.scrollWidth - 2);
}
/* No computador, os cartões de Integrações, Dados, Aparência e Opções em linhas de dois (o CSS da .cfg-pairs). Aqui só o .mosaic-one: com menos de dois
   cartões à vista (a busca, a IA desligada), o que sobrou usa a largura toda. O ResizeObserver de cada cartão chama de novo quando um aparece ou
   some (a altura vai a zero ou volta). */
var PAIRS_RAF = 0;
function cfgPairs(){
  PAIRS_RAF = 0;
  Array.prototype.forEach.call(document.querySelectorAll('.more-panel.cfg-pairs'), function(g){
    if (g.hidden) return;
    var n = Array.prototype.filter.call(g.children, function(c){ return c.getClientRects().length > 0; }).length;
    g.classList.toggle('mosaic-one', n < 2);
  });
}
function cfgPairsAfter(){ if (!PAIRS_RAF) PAIRS_RAF = requestAnimationFrame(cfgPairs); }
export function cfgPairsObserve(){
  if (!window.ResizeObserver) return;
  var ro = new ResizeObserver(cfgPairsAfter);
  Array.prototype.forEach.call(document.querySelectorAll('.more-panel.cfg-pairs'), function(g){
    ro.observe(g);
    Array.prototype.forEach.call(g.children, function(c){ ro.observe(c); });
  });
}
