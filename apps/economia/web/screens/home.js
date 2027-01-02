/* A tela Agora. */
import { showOnly } from "./only-these.js";
import { pace } from "../helpers/pace.js";
import { priceTimes } from "../helpers/how-much.js";
import { drawIcon } from "../components/icons.js";
import { SEARCHED_ONES } from "../core/server-data.js";
import { isRunningOut } from "../helpers/running-out.js";
import { appliesFolds } from "../components/folds.js";
import { openAdd } from "../components/window.js";
import { arr, $ } from "../core/boot.js";
import { openMore, goTo, whyIs } from "../core/navigation.js";
import { DATA } from "../core/save.js";
import { D, G, state, example, setFilter, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { brDate, daysUntil, todayISO, norm } from "../helpers/format.js";
import { hidden } from "../helpers/offers.js";
import { itemOf, pricesOf, oneDraw } from "../helpers/price-math.js";
import { isTracking } from "../helpers/stores.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, nothing } from "../shared/lit.js";
import { bestSize, shortName } from "./compare.js";
import { myCoupons } from "./coupons.js";
import { drawCoupon } from "./coupon-card.js";
import { toBuy } from "./lists.js";
import { renderScreenOffers } from "./offers.js";
import { computeRoute, economiaPlan } from "./route.js";
import { openSection } from "./speak.js";

// ===== Abertura: oportunidades de economia =====
export function opportunities(){
  var o = {total:0, acabando:0, acabandoNomes:[], paraVoce:0, cupom:null, tam:[], conta:{}};
  state.lista.filter(toBuy).forEach(function(it){  // a lista aberta (com as listas ligadas), sem o já comprado
    var x = {n:priceTimes(it)}, p = pricesOf(it.produto, x.n), r = pace(it), mt = p.length ? bestSize(it, r, p) : null;
    if (isRunningOut(it, r)){ o.acabando++; o.acabandoNomes.push(it.produto); }
    if (mt && mt.economia > 0) o.tam.push(it.produto);
  });
  var c = o.conta = state.lista.filter(toBuy).length ? computeRoute(true) : {};
  if (c.rec) o.total = economiaPlan(c.rec.pl);  // o mesmo número que o Roteiro mostra
  D.categorias.forEach(function(c){
    if (state.categorias.indexOf(c.id) < 0) return;
    arr(c.ofertas).forEach(function(of){ if (isTracking(of.rede) && !hidden(of) && !of.site_novo && whyIs(of)) o.paraVoce++; });
    myCoupons(c.id).concat(arr(c.cupons)).forEach(function(k){
      if ((!k.meu && (!isTracking(k.rede) || !k.codigo || k.status !== 'confirmado')) || !k.valido_ate) return;
      var n = daysUntil(k.valido_ate);
      if (n >= 0 && n <= 10 && (!o.cupom || n < o.cupom.n)) o.cupom = {c:k, n:n, cat:c.id};
    });
  });
  return o;
}
var SVG = function(d){ return drawIcon(d); };
var ICON_DEFAULT = {
  caixa:SVG(desenhoSvg(icons.BOX)),
  relogio:SVG(desenhoSvg(icons.CLOCK)),
  etiqueta:SVG(desenhoSvg(icons.TAG)),
  cupom:SVG(desenhoSvg(icons.TICKET))
};
function oppRow(kind, goTo, cat, iconName, title, sub, value, label){
  return html`<button type="button" class="opp${kind ? ' ' + kind : ''}" data-ir="${goTo}" data-cat=${cat || nothing}><span
    class="opp-ic">${iconName}</span><span
    class="opp-txt"><b>${title}</b>${sub ? html`<small>${sub}</small>` : ''}</span><span
    class="opp-val num"><strong>${value}</strong><small>${label}</small></span>${drawIcon(icons.CHEVRON_RIGHT, 'opp-arrow')}</button>`;
}
// nada em nenhuma lista, no Histórico nem na Reposição, nada marcado nas listas e o perfil como veio (1 adulto, nada mais)
function reallyNew(){
  var p = state.perfil || {}, pets = p.pets || {};
  return !state.lista.length && !arr(state.historico).length && !arr(state.reposicao).length
    && !state.listas.some(function(l){ return arr(l.comprados).length; })
    && (Number(p.adultos) || 0) <= 1 && !Number(p.criancas) && !Number(p.bebes)
    && !Object.keys(pets).some(function(k){ return Number(pets[k]) > 0; })
    && !['restricoes', 'interesses', 'nunca', 'nunca_produtos'].some(function(k){ return arr(p[k]).length; });
}
// O cupom sem preço nenhum diz por quê
function couponWithoutValue(){
  var l = state.lista.filter(toBuy);
  if (!l.length) return 'Farmácias, mercados e pet shops perto de casa';
  var noP = arr((D.relatorio || {}).sem_preco).map(norm);
  var didSearch = !example && l.some(function(it){ var k = norm(it.produto); return itemOf(it.produto) || SEARCHED_ONES[k] || noP.indexOf(k) >= 0; });
  if (!didSearch) return 'Toque em Buscar para descobrir quanto dá para economizar na sua lista';
  return 'Nenhum item da sua lista tem preço nas lojas que você acompanha';
}
export function renderHero(){ oneDraw(drawHero); }
function drawHero(){
  var o = opportunities();
  $('heroData').textContent = brDate(todayISO());
  // O Vamos começar é só para quem começa: lista vazia e nada no Histórico (limpar a lista leva tudo para lá). Só na instalação nova de verdade (o
  // reallyNew)
  $('comecar').hidden = !!DATA.nao_abriu || !reallyNew();
  // o passo certo primeiro. Com o CEP salvo, é o primeiro item, e o do CEP vira o resto do perfil (as pessoas e os pets)
  var hasCep = !!state.cep, cepB = $('get-started-cep'), itemB = $('get-started-item');
  $('get-started-txt').textContent = hasCep ? 'Adicione o que vocês compram sempre, como café ou sabão.' : 'Salve o CEP: é com ele que o EconomIA acha as lojas perto de casa.';
  $('get-started-cep-txt').textContent = hasCep ? 'Preencher o perfil' : 'Salvar o CEP';
  cepB.className = hasCep ? 'ghost big' : 'btn'; itemB.className = hasCep ? 'btn new-button' : 'ghost big';
  cepB.parentNode.insertBefore(hasCep ? itemB : cepB, cepB.parentNode.firstChild);
  drawCoupon(o.conta, o.total, couponWithoutValue());
  var chips = [];
  var names = function(all){ var l = all.map(shortName); return l.length > 2 ? l.slice(0, 2).join(', ') + ' e mais ' + (l.length - 2) : l.join(' e '); };
  if (o.tam.length) chips.push(oppRow('', 'tamanho', '', ICON_DEFAULT.caixa, 'Melhor tamanho', 'Compensa em ' + names(o.tam), String(o.tam.length), o.tam.length > 1 ? 'itens' : 'item'));
  if (o.acabando) chips.push(oppRow('warn', 'acabando', '', ICON_DEFAULT.relogio, o.acabando > 1 ? 'Itens acabando' : 'Item acabando', names(o.acabandoNomes), String(o.acabando), o.acabando > 1 ? 'itens' : 'item'));
  if (o.paraVoce) chips.push(oppRow('neutro', 'ofertas', '', ICON_DEFAULT.etiqueta, 'Ofertas para você', 'Do que vocês compram', String(o.paraVoce), o.paraVoce > 1 ? 'ofertas' : 'oferta'));
  if (o.cupom) chips.push(oppRow('deal', 'ofertas', o.cupom.cat, ICON_DEFAULT.cupom, o.cupom.c.codigo ? 'Cupom ' + o.cupom.c.codigo : 'Seu cupom', G[o.cupom.c.rede].nome + ' · ' + o.cupom.c.beneficio, o.cupom.n === 0 ? 'Hoje' : o.cupom.n + (o.cupom.n > 1 ? ' dias' : ' dia'), o.cupom.n === 0 ? 'vence' : 'para vencer'));
  // O cabeçalho das Oportunidades
  draw(chips.length ? html`<div class="sec-head opps-h"><h2 id="h-opps"><span class="h-ic" aria-hidden="true">${drawIcon(icons.TARGET)}</span>Oportunidades</h2></div>${chips}` : '', $('heroChips'));
  $('heroChips').hidden = !chips.length;
  appliesFolds();  // As Oportunidades fecham pelo título, como os outros cartões
}
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-ir]'); if (!b) return;
  var openAt = b.dataset.ir;
  if (openAt === 'tamanho' || openAt === 'acabando'){ var o = opportunities(); showOnly(openAt, openAt === 'tamanho' ? o.tam : o.acabandoNomes); return; }
  if (openAt === 'lojasSec'){ openMore('lojas'); return; }
  if (openAt === 'cupons'){ openSection($('coupon-mine')); openMore('lojas', null, 'h-contas'); return; }  // O Mandar print
  if (openAt === 'importar'){ openMore('config', 'dados', 'h-imp'); return; }
  if (openAt === 'mais'){ openMore('config', 'casa'); return; }  // Salvar o CEP, Preencher o perfil
  if (openAt === 'item'){ openAdd(); return; }
  if (b.dataset.cat){ ui.aba = b.dataset.cat; saveUI(); setFilter('todas'); renderScreenOffers(); }
  goTo(openAt); window.scrollTo(0, 0);
});
