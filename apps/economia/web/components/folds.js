/* O que abre e fecha, e as abas que rolam. */
import { foldButton } from "../shared/fold-title.js";
import * as icons from "../shared/icon-set.js";
import { acrescentar, desenhoSvg, html } from "../shared/lit.js";
import { FECHADAS_KEY, fechadas } from "./title-icons.js";

function chaveSecao(p){ var h = p.querySelector('h2'); return (h && h.id) || p.getAttribute('aria-labelledby') || ''; }
export function aplicaDobras(){
  var f = fechadas();
  Array.prototype.forEach.call(document.querySelectorAll('.panel'), function(p){
    var cab = p.firstElementChild;
    if (!cab || !(cab.classList.contains('set-head') || cab.classList.contains('sec-head'))) return;
    if (p.id === 'dadosAviso' || p.id === 'comecar' || p.closest('#relCorpo')) return;
    var k = chaveSecao(p), h = cab.querySelector('h2, h3'); if (!k || !h) return;
    // Um cartão com o data-inicio-fechado (o Mais fontes de preço) começa fechado, e a chave guardada diz que a pessoa o abriu, como no ResolvIA e
    // no MemorIA; com o que se procura dentro dele, aparece aberto (buscando)
    var off = (f.indexOf(k) >= 0) !== p.hasAttribute('data-inicio-fechado') && !p.classList.contains('buscando');
    p.classList.add('dobra'); p.classList.toggle('fechada', off);
    foldButton(h).setAttribute('aria-expanded', String(!off));
  });
}
export function alternaDobra(alvo){
  var p = alvo.closest('.panel'), k = chaveSecao(p), f = fechadas(), i = f.indexOf(k);
  // aberto só pela busca (a pessoa o deixou fechado): o toque fecha, sem guardar nada
  var soBusca = p.classList.contains('buscando') && (i >= 0) !== p.hasAttribute('data-inicio-fechado');
  p.classList.remove('buscando');
  if (!soBusca){
    if (i >= 0) f.splice(i, 1); else f.push(k);
    try { localStorage.setItem(FECHADAS_KEY, JSON.stringify(f)); } catch {}
  }
  // O título tocado fica no mesmo lugar da tela, também no fim da página (o steady-title.js)
  window.semPular.segurar(alvo);
  aplicaDobras();
  window.semPular.acertar();
}
// O cabeçalho inteiro fecha e abre com o mouse e o dedo; o teclado e o leitor de tela, pelo botão de dentro do título
function alvoDobra(e){
  if (e.target.closest('button:not(.fold-btn), a, input, select, textarea, label')) return null;
  return e.target.closest('.panel.dobra > .set-head > h2, .panel.dobra > .sec-head');
}
document.addEventListener('click', function(e){ var a = alvoDobra(e); if (a) alternaDobra(a); });
// As pontas valem para as três barras (as Configurações, as Lojas e as categorias das Ofertas)
export function marcaAbas(){ Array.prototype.forEach.call(document.querySelectorAll('.mais-abas'), pontasDasAbas); }
function pontasDasAbas(t){
  var w = t.parentElement;
  if (!w.classList.contains('abas-wrap')){
    w = document.createElement('div'); w.className = 'abas-wrap'; t.parentElement.insertBefore(w, t); w.appendChild(t);
    acrescentar(html`<span class="abas-fim esq" aria-hidden="true"><svg viewBox="0 0 24 24">${desenhoSvg(icons.CHEVRON_LEFT)}</svg></span><span class="abas-fim dir" aria-hidden="true"><svg viewBox="0 0 24 24">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg></span>`, w);
    t.addEventListener('scroll', function(){ pontasDasAbas(t); });
    if (window.ResizeObserver){ var ro = new ResizeObserver(function(){ pontasDasAbas(t); }); ro.observe(t); Array.prototype.forEach.call(t.querySelectorAll('button'), function(b){ ro.observe(b); }); }
  }
  w.classList.toggle('tem-esq', t.scrollLeft > 2);
  w.classList.toggle('tem-dir', t.scrollLeft + t.clientWidth < t.scrollWidth - 2);
}
/* No computador, os cartões de Integrações, Dados, Aparência e Opções em linhas de dois (o CSS da .cfg-pares). Aqui só o .mos-um: com menos de dois
   cartões à vista (a busca, a IA desligada), o que sobrou usa a largura toda. O ResizeObserver de cada cartão chama de novo quando um aparece ou
   some (a altura vai a zero ou volta). */
var PARES_RAF = 0;
function cfgPares(){
  PARES_RAF = 0;
  Array.prototype.forEach.call(document.querySelectorAll('.mais-painel.cfg-pares'), function(g){
    if (g.hidden) return;
    var n = Array.prototype.filter.call(g.children, function(c){ return c.getClientRects().length > 0; }).length;
    g.classList.toggle('mos-um', n < 2);
  });
}
function cfgParesDepois(){ if (!PARES_RAF) PARES_RAF = requestAnimationFrame(cfgPares); }
export function cfgParesObservar(){
  if (!window.ResizeObserver) return;
  var ro = new ResizeObserver(cfgParesDepois);
  Array.prototype.forEach.call(document.querySelectorAll('.mais-painel.cfg-pares'), function(g){
    ro.observe(g);
    Array.prototype.forEach.call(g.children, function(c){ ro.observe(c); });
  });
}
