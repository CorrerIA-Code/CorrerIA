/* A tela Agora. */
import { isRunningOut } from "../helpers/running-out.js";
import { appliesFolds } from "../components/folds.js";
import { SEARCHED_ONES } from "../components/nav.js";
import { openAdd } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { openMore, goTo, whyIs } from "../core/navigation.js";
import { DATA, isTracking } from "../core/save.js";
import { D, G, LABEL_TAG, state, example, setFilter, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { brDate, daysUntil, todayISO, norm } from "../helpers/format.js";
import { hidden } from "../helpers/offers.js";
import { itemOf, orderLines, pricesOf, pace, sumOf } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, nothing } from "../shared/lit.js";
import { bestSize, shortName, qtyOf } from "./compare.js";
import { myCoupons } from "./coupons.js";
import { toBuy } from "./lists.js";
import { renderScreenOffers } from "./offers.js";
import { computeRoute, economiaPlan, stopsTxt } from "./route.js";
import { openSection } from "./speak.js";

// ===== Abertura: oportunidades de economia =====
function opportunities(){
  var o = {total:0, acabando:0, acabandoNomes:[], paraVoce:0, cupom:null, tam:[], rot:null}, first = [], second = [];
  state.lista.filter(toBuy).forEach(function(it){  // a lista aberta (com as listas ligadas), sem o já comprado
    var x = {n:qtyOf(it)}, p = pricesOf(it.produto, x.n), r = pace(it), mt = p.length ? bestSize(it, r, p) : null;
    // Como no cartão do item, nunca contra um parecido
    if (p.length > 1 && !p[1].parecido){ first.push({x:x, y:p[0]}); second.push({x:x, y:p[1]}); }
    if (isRunningOut(it, r)){ o.acabando++; o.acabandoNomes.push(shortName(it.produto)); }
    if (mt && mt.economia > 0) o.tam.push({nome:shortName(it.produto), e:mt.economia});
  });
  o.total = Math.max(0, sumOf(orderLines(second)) - sumOf(orderLines(first)));  // em relação à segunda opção de cada item
  var c = state.lista.filter(toBuy).length ? computeRoute(true) : {};
  if (c.rec && c.rec.pl.ids.length) o.rot = {n:c.rec.pl.ids.length, ids:c.rec.pl.ids, online:c.rec.pl.online.length > 0, eco:economiaPlan(c.rec.pl), total:c.rec.pl.custo};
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
var SVG = function(d){ return html`<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`; };
var ICON_DEFAULT = {
  rota:SVG(desenhoSvg(icons.ROUTE)),
  caixa:SVG(desenhoSvg(icons.BOX)),
  relogio:SVG(desenhoSvg(icons.CLOCK)),
  etiqueta:SVG(desenhoSvg(icons.TAG)),
  cupom:SVG(desenhoSvg(icons.TICKET))
};
function oppRow(kind, goTo, cat, iconName, title, sub, value, label){
  return html`<button type="button" class="opp${kind ? ' ' + kind : ''}" data-ir="${goTo}" data-cat=${cat || nothing}><span
    class="opp-ic">${iconName}</span><span
    class="opp-txt"><b>${title}</b>${sub ? html`<small>${sub}</small>` : ''}</span><span
    class="opp-val num"><strong>${value}</strong><small>${label}</small></span><svg
    class="opp-arrow" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg></button>`;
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
// O cupom sem economia para somar diz por quê. O «Toque em Buscar…» saía também depois da busca, com um preço só em cada item
function couponWithoutValue(){
  var l = state.lista.filter(toBuy);
  if (!l.length) return 'Farmácias, mercados e pet shops perto de casa';
  var noP = arr((D.relatorio || {}).sem_preco).map(norm);
  var didSearch = !example && l.some(function(it){ var k = norm(it.produto); return itemOf(it.produto) || SEARCHED_ONES[k] || noP.indexOf(k) >= 0; });
  if (!didSearch) return 'Toque em Buscar para descobrir quanto dá para economizar na sua lista';
  var more = Math.max.apply(null, l.map(function(it){ return pricesOf(it.produto).filter(function(x){ return !x.parecido; }).length; }));
  return !more ? 'Nenhum item da sua lista tem preço nas lojas que você acompanha' : more === 1 ? 'Nenhum item da sua lista tem preço em mais de uma loja'
    : 'Os itens da sua lista custam o mesmo nas lojas';
}
export function renderHero(){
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
  $('hero-items').hidden = true;
  draw(nothing, $('hero-items'));
  if (o.total > 0){
    $('heroK').textContent = 'Economia possível';
    $('hero-value').textContent = brl.format(o.total);
    $('heroSub').textContent = '';
    $('heroSub').hidden = true;
  } else {
    $('heroK').textContent = 'Bem-vindo ao';
    $('hero-value').textContent = 'EconomIA';
    $('heroSub').textContent = couponWithoutValue();
    $('heroSub').hidden = false;
  }
  $('hero-value').style.setProperty('--letters', $('hero-value').textContent.length);
  var chips = [], sumSize = o.tam.reduce(function(s_, t){ return s_ + t.e; }, 0);
  var names = function(l){ return l.length > 2 ? l.slice(0, 2).join(', ') + ' e mais ' + (l.length - 2) : l.join(' e '); };
  if (o.rot) chips.push(oppRow('', 'roteiro', '', ICON_DEFAULT.rota, 'Roteiro em ' + stopsTxt(o.rot.n), names(o.rot.ids.map(function(id){ return G[id].nome; })) + (o.rot.online ? ' + online' : ''), o.rot.eco > 0 ? brl.format(o.rot.eco) : brl.format(o.rot.total), o.rot.eco > 0 ? 'economia' : 'total'));
  if (o.tam.length) chips.push(oppRow('', 'itens', '', ICON_DEFAULT.caixa, 'Melhor tamanho', 'Compensa em ' + names(o.tam.map(function(t){ return t.nome; })), brl.format(sumSize), 'economia'));
  if (o.acabando) chips.push(oppRow('warn', 'itens', '', ICON_DEFAULT.relogio, o.acabando > 1 ? 'Itens acabando' : 'Item acabando', names(o.acabandoNomes), String(o.acabando), o.acabando > 1 ? 'itens' : 'item'));
  if (o.paraVoce) chips.push(oppRow('neutro', 'ofertas', '', ICON_DEFAULT.etiqueta, 'Ofertas para você', state.perfil.interesses.length ? 'Combinam com ' + names(state.perfil.interesses.map(function(t){ return LABEL_TAG[t] || t; })) : 'Combinam com o perfil da casa', String(o.paraVoce), o.paraVoce > 1 ? 'ofertas' : 'oferta'));
  if (o.cupom) chips.push(oppRow('deal', 'ofertas', o.cupom.cat, ICON_DEFAULT.cupom, o.cupom.c.codigo ? 'Cupom ' + o.cupom.c.codigo : 'Seu cupom', G[o.cupom.c.rede].nome + ' · ' + o.cupom.c.beneficio, o.cupom.n === 0 ? 'Hoje' : o.cupom.n + (o.cupom.n > 1 ? ' dias' : ' dia'), o.cupom.n === 0 ? 'vence' : 'para vencer'));
  // O cabeçalho das Oportunidades
  draw(chips.length ? html`<div class="sec-head opps-h"><h2 id="h-opps"><span class="h-ic" aria-hidden="true"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TARGET)}</svg></span>Oportunidades</h2></div>${chips}` : '', $('heroChips'));
  $('heroChips').hidden = !chips.length;
  appliesFolds();  // As Oportunidades fecham pelo título, como os outros cartões
}
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-ir]'); if (!b) return;
  var openAt = b.dataset.ir;
  if (openAt === 'itens'){ $('wish').scrollIntoView({behavior:'smooth', block:'start'}); return; }
  if (openAt === 'lojasSec'){ openMore('lojas'); return; }
  if (openAt === 'cupons'){ openSection($('coupon-mine')); openMore('lojas', null, 'h-contas'); return; }  // O Mandar print
  if (openAt === 'importar'){ openMore('config', 'dados', 'h-imp'); return; }
  if (openAt === 'mais'){ openMore('config', 'casa'); return; }  // Salvar o CEP, Preencher o perfil
  if (openAt === 'item'){ openAdd(); return; }
  if (b.dataset.cat){ ui.aba = b.dataset.cat; saveUI(); setFilter('todas'); renderScreenOffers(); }
  goTo(openAt); window.scrollTo(0, 0);
});
