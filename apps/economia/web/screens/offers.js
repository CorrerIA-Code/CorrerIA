/* As Ofertas. */
import { offerAllergy } from "./settings-extras.js";
import { followSearch, showSearch, reloads } from "../api/search.js";
import { noHA, toast } from "../api/server.js";
import { markTabs } from "../components/folds.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { clearHighlight, highlight } from "../components/nav.js";
import { T_IC, onOpen, bIc, groupIcons } from "../components/title-icons.js";
import { DLG, openDialog, dialogBody } from "../components/window.js";
import { $, arr, brl, strip } from "../core/boot.js";
import { openMore, newChip, ofListReading, writeColor, inList, note, asksFromList, whyIs } from "../core/navigation.js";
import { isTracking, save } from "../core/save.js";
import { CAT, D, G, STORE, MODE, NEVER, LABEL_TAG, state, example, filterSel, sourceLink, openMenu, petsTotal, setCAT, setFilter, setMenuOpen, setTermOpen, openTerm, ui } from "../core/state.js";
import { applyColor, currentColor, paletteColor, saveUI } from "../core/theme.js";
import { yearDate, brDate, daysUntil, fmtDayISO, todayISO, km, offerLink, norm, pct, validity } from "../helpers/format.js";
import { NO_ONLINE, hidden, idOf, neverProduct, wordOf, removeNever } from "../helpers/offers.js";
import { ICO_OPEN, openLink, measurementTxt, perUnit } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, asText, html, doMerge, keyedRow, keyedRows, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { goodPriceBlock } from "./ai-settings.js";
import { freeRow } from "./benefits.js";
import { ratesOffer } from "./chat.js";
import { renderCoupons } from "./coupons.js";
import { INTEG, PB_ON, PB_ASKS, goodPrice } from "./integrations.js";
import { closedTop, icAg } from "./list.js";
import { ICO_STAR, noteBR, qtyBR } from "./review.js";
import { ROUTE_LIST } from "./route.js";
import { renderColors, renderProfile } from "./settings-look.js";
import { iaOn } from "./settings-options.js";
import { noPrices } from "./stores.js";
import { NAME } from "../shared/text-sizes.js";
import { didNotReply } from "./lists.js";

export function homeColor(){
  if (!state) return;
  if (state.cor === null && state.cor_dia === null){
    state.cor = paletteColor(ui.cor) || null; state.cor_dia = ui.corDia !== false;
    writeColor();
  }
  var color = paletteColor(state.cor) || undefined, day = state.cor_dia !== false;
  if (ui.cor !== color || ui.corDia !== day){ ui.cor = color; ui.corDia = day; saveUI(); }
  applyColor(currentColor());
  if ($('colors')) renderColors();
}

// ===== Ofertas =====
export function renderScreenOffers(){
  var active = D.categorias.filter(function(c){ return state.categorias.indexOf(c.id) >= 0; });
  if (!active.some(function(c){ return c.id === ui.aba; })) ui.aba = active[0].id;
  setCAT(active.filter(function(c){ return c.id === ui.aba; })[0]);
  draw(chunks(active.map(function(c){ var p = IC_PICK[c.id]; return html`<button type="button" role="tab" data-cat="${c.id}" aria-selected="${c.id === CAT.id}">${p ? html`<svg viewBox="0 0 24 24" aria-hidden="true">${p}</svg>` : ''}<span>${c.nome}</span></button>`; })), $('cats'));
  $('cats').hidden = active.length < 2; markTabs();
  var sp = noPrices(CAT);
  $('no-prices').hidden = !sp.length;
  draw(sp.length ? html`<details class="route-notice" ?open=${live(false)}><summary><svg
    class="ra-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CIRCLE_ALERT)}</svg><span
    class="ra-t">Sem preços</span><span
    class="ra-n num">${sp.length}${sp.length === 1 ? ' loja' : ' lojas'}</span><svg
    class="ra-ch" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_DOWN)}</svg></summary
    ><ul class="route-notice-list">${
    sp.map(function(l){ return html`<li>${G[l.rede].nome}</li>`; })}</ul
    ><div class="i-buttons route-notice-actions"><button
    type="button" class="ghost big only-ai" data-enc="${sp.length === 1 ? G[sp[0].rede].nome : ''}">${bIc('image')}Mandar encarte</button><button
    type="button" class="ghost big" data-ir="lojasSec">${bIc('plus')}Adicionar site</button></div
    ></details>` : '', $('no-prices'));
  $('catNote').textContent = CAT.id === 'petshops' && !petsTotal() ? 'Sem pets no seu perfil, as ofertas daqui ficam escondidas. Ajuste em Configurações › Casa.' : (example && CAT.aviso ? CAT.aviso : '');
  $('offers-meta').textContent = CAT.id === 'farmacias'
    ? ''
    : CAT.id === 'online'
    ? 'Preço com frete para o seu CEP.'
    : CAT.id === 'petshops'
    ? 'Só para os pets do seu perfil.'
    : '';
  if (filterSel !== 'todas' && (!isTracking(filterSel) || !withOffer()[filterSel])) setFilter('todas');
  renderSummary(); renderFilters(); renderDeals(); renderCoupons(); asksFromList();
}
$('cats').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  ui.aba = b.dataset.cat; saveUI(); setFilter('todas'); setMenuOpen(null);
  renderScreenOffers();
});

// A vencida sai da tela, a mesma regra do _live_offers do servidor (a Conversa, as ferramentas e o sensor)
function tabOffers(){ return arr(CAT.ofertas).filter(function(o){ return isTracking(o.rede) && !(o.valido_ate && daysUntil(o.valido_ate) < 0); }); }
function renderSummary(){
  var coup = arr(CAT.cupons).filter(function(c){ return isTracking(c.rede) && c.status === 'confirmado' && c.codigo && (!c.valido_ate || daysUntil(c.valido_ate) >= 0); })
    .sort(function(a, b){ return (b.valor || 0) - (a.valor || 0); })[0];
  $('sum-coupon').textContent = coup ? coup.codigo : '—';
  $('sum-coupon-s').textContent = coup ? G[coup.rede].nome + ' · ' + (/^R\$/.test(coup.beneficio) ? coup.beneficio : coup.beneficio.charAt(0).toLowerCase() + coup.beneficio.slice(1)) + ' · ' + validity(coup).t.toLowerCase() : 'Os cupons do app da loja entram pelo print, em Mais › Lojas';
  var itemList = tabOffers(), vis = itemList.filter(function(o){ return !hidden(o); }).sort(function(a, b){ return note(b) - note(a); });
  var top = vis.filter(function(o){ return !o.site_novo; })[0];
  TOP_ID = top ? idOf(top) : null;
  $('sumTop').textContent = top ? (top.preco_normal ? '−' + pct(top) + '%' : brl.format(top.preco_oferta)) : '—';
  $('sumTopS').textContent = top ? top.produto.split(' · ')[0] + ' · ' + G[top.rede].nome + (whyIs(top) ? ' · ' + whyIs(top).toLowerCase() : '') : 'Nada por enquanto';
  // quadro vazio não ocupa espaço: sem cupom ou sem destaque, ele some (as escondidas ficam no fim das ofertas)
  $('fact-coupon').hidden = !coup; $('factTop').hidden = !top;
  showSummary();
}
// Procurando, só o que é achado
function showSummary(){ $('resumo').hidden = !!OF_SEARCH || ($('fact-coupon').hidden && $('factTop').hidden); }
var TOP_ID = null;
// tocar no Destaque leva à oferta: Todas as lojas, a linha no meio da tela, piscando
$('factTop').addEventListener('click', function(){
  if (!TOP_ID) return;
  if (ui.ofSoLista && !tabOffers().some(function(o){ return idOf(o) === TOP_ID && inList(o); })) listOnly(false);
  if (filterSel !== 'todas' || OF_SEARCH){ setFilter('todas'); OF_SEARCH = ''; $('of-search').value = ''; showSummary(); renderFilters(); renderCoupons(); }
  setMenuOpen(null); renderDeals();
  var li = [].filter.call($('deals').children, function(x){ return x.dataset.oferta === TOP_ID; })[0];
  if (!li) return;
  var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  li.scrollIntoView({block:'center', behavior:calm ? 'auto' : 'smooth'});
  highlight(li);
});

export function regional(id){ return !!(STORE[id] && STORE[id].regional); }
function withOffer(){  // as lojas que têm oferta para mostrar (as escondidas não contam)
  var has = {};
  tabOffers().forEach(function(o){ if (!hidden(o)) has[o.rede] = true; });
  return has;
}
function renderFilters(){
  var has = withOffer(), networks = arr(CAT.redes).filter(function(r){ return isTracking(r.id) && has[r.id]; });
  // A loja em botões, todas à vista, no Filtros (era uma caixa de seleção). Com uma loja só, o Filtros fica com o Só o que está na
  // lista
  $('of-upper').hidden = $('of-filters').hidden = !networks.length;
  if (filterSel !== 'todas' && !networks.some(function(r){ return r.id === filterSel; })) setFilter('todas');
  var bt = function(r){ return html`<button type="button" class="pick" data-loja="${r.id}" aria-pressed="${r.id === filterSel}">${
    r.id === 'todas' ? icPick(T_IC.store) : icPick(IC_PICK[CAT.id])}<span>${r.nome}</span></button>`; };
  var group = function(title, l){ return html`<div class="group"><h3>${title}</h3><div class="picks" role="group" aria-label="${title}">${l.map(bt)}</div></div>`; };
  var reg = CAT.id === 'online' ? networks.filter(function(r){ return regional(r.id); }) : [];
  var mkt = networks.filter(function(r){ return reg.indexOf(r) < 0; });
  draw(html`<label class="ghost big report-items"><span class="report-items-l">${icPick(IC_PICK.lista)}<span>Só o que está na lista</span></span><input type="checkbox" class="switch" role="switch" id="of-only-list"></label>${
    networks.length > 1 ? chunks([group('Loja', [{id:'todas', nome:'Todas'}].concat(mkt)), reg.length ? group('Mercados da região que entregam', reg) : '']) : ''}`, $('filters'));
  groupIcons($('filters'));
  brandFilter(); renderOfferOrder();
}
function brandFilter(){  // a escolhida nos botões e, com o Filtros fechado, ao lado do nome
  var shut = closedTop('ofFiltrosFechado');
  $('of-filters').classList.toggle('is-closed', shut);
  $('of-filters-l').setAttribute('aria-expanded', String(!shut));
  $('filters').hidden = shut;
  $('of-filters-val').hidden = !shut;
  var store = filterSel === 'todas' ? '' : (G[filterSel] || {}).nome || '';  // o nome é o da rede: a loja (LOJA) só tem o endereço
  $('of-filters-val').textContent = '· ' + (!ui.ofSoLista ? store || 'Todas as lojas' : store ? store + ', só o que está na lista' : 'Só o que está na lista');
  $('of-only-list').checked = !!ui.ofSoLista;
  Array.prototype.forEach.call($('filters').querySelectorAll('.pick'), function(b){ b.setAttribute('aria-pressed', String(b.dataset.loja === filterSel)); });
}
$('of-filters-l').addEventListener('click', function(){ ui.ofFiltrosFechado = !closedTop('ofFiltrosFechado'); saveUI(); brandFilter(); });
$('filters').addEventListener('click', function(ev){
  var b = ev.target.closest('.pick');
  if (!b) return;
  setFilter(b.dataset.loja); setMenuOpen(null); brandFilter(); renderDeals();
});
function listOnly(on){ ui.ofSoLista = on || undefined; saveUI(); setMenuOpen(null); brandFilter(); renderDeals(); }
$('filters').addEventListener('change', function(ev){ if (ev.target.id === 'of-only-list') listOnly(ev.target.checked); });
// O Ordenar por. O Para você é a ordem de sempre (o que está na lista, o que a casa costuma levar, o desconto)
var OF_SORTS = [['voce', 'Para você', desenhoSvg(icons.STAR)],
  ['desconto', 'Maior desconto', desenhoSvg(icons.PERCENT)],
  ['preco', 'Menor preço', desenhoSvg(icons.ARROW_DOWN)]];
function offerOrder(){ return OF_SORTS.filter(function(x){ return x[0] === ui.ofOrdem; })[0] || OF_SORTS[0]; }
function sortOffers(l){
  var k = offerOrder()[0], n = k === 'voce' ? note : k === 'desconto' ? pct : function(o){ return -o.preco_oferta; };
  return l.map(function(o){ return {o:o, n:n(o)}; }).sort(function(a, b){ return !!a.o.site_novo - !!b.o.site_novo || b.n - a.n || (k === 'desconto' ? a.o.preco_oferta - b.o.preco_oferta : 0); }).map(function(x){ return x.o; });
}
function renderOfferOrder(){
  var el = $('of-order'), shut = closedTop('ofOrdemFechado'), k = offerOrder();
  el.className = 'grouping' + (shut ? ' is-closed' : '');
  draw(html`<button type="button" class="grouping-l" id="of-order-l" tabindex="-1" aria-expanded="${!shut}">${icAg('ordenar')}<span>Ordenar por</span>${shut ? html`<span class="grouping-val">· ${k[1]}</span>` : ''}</button>${
    shut ? '' : html`<div class="seg grouping-seg" role="group" aria-labelledby="of-order-l" data-n="3">${OF_SORTS.map(function(x){
      return html`<button type="button" data-ord="${x[0]}" aria-pressed="${x === k}">${icAg(x[2])}<span>${x[1]}</span></button>`; })}</div>`}`, el);
}
$('of-order').addEventListener('click', function(ev){
  var b = ev.target.closest('button'), v = b && b.dataset.ord; if (!b) return;
  if (v) ui.ofOrdem = v; else ui.ofOrdemFechado = !closedTop('ofOrdemFechado');
  saveUI(); renderOfferOrder();
  var f = $('of-order').querySelector(v ? '[data-ord="' + v + '"]' : '#of-order-l'); if (f) f.focus({preventScroll:true});
  if (v){ setMenuOpen(null); renderDeals(); }
});
// A busca que não acha nada: a mesma frase em toda tela e o Limpar, que é o X do campo (o nosso ou o do navegador). Onde o campo está logo em cima
// (a barra lateral), só a frase
export var NOTHING_FOUND = 'Nada com esse nome. Tente outra palavra.';
export function nothingFound(field){ return html`<p>${NOTHING_FOUND}</p><button type="button" class="ghost big" data-limpa-busca="${field}">${bIc('x')}Limpar</button>`; }
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('[data-limpa-busca]'), i = b && $(b.dataset.limpaBusca), x = i && i.parentNode.querySelector('.search-x');
  if (!i) return;
  if (x) x.click(); else { i.value = ''; i.dispatchEvent(new Event('input', {bubbles:true})); }
  i.focus({preventScroll:true});
});
export var OF_SEARCH = '';
$('of-search').addEventListener('input', function(){ OF_SEARCH = norm(this.value); setMenuOpen(null); showSummary(); renderDeals(); renderCoupons(); });
function homeSearch(t){ return OF_SEARCH.split(' ').every(function(w){ return !w || t.indexOf(w) >= 0; }); }
// O Procurar do alto vale também para os cupons (a loja, o benefício, a condição e o código)
export function findCoupon(c){ return !OF_SEARCH || homeSearch(norm([(G[c.rede] || {}).nome, c.beneficio, c.condicao, c.codigo].join(' '))); }
function findOffer(o){
  if (!OF_SEARCH) return true;
  return homeSearch(norm(o.produto + ' ' + ((G[o.rede] || {}).nome || '')));
}

var PRICE_LABEL = {promo:'De', clube:'Sem clube', atacado:'Unitário'};
function mainTag(o){ return arr(o.tags).filter(function(t){ return NEVER.indexOf(t) >= 0; })[0] || arr(o.tags).filter(function(t){ return LABEL_TAG[t] && t !== 'alimentos'; })[0]; }
export function renderDeals(){
  clearHighlight();
  var everyOne = tabOffers().filter(function(o){ return (filterSel === 'todas' || o.rede === filterSel) && findOffer(o); }), base = ui.ofSoLista ? everyOne.filter(inList) : everyOne;
  var vis = sortOffers(base.filter(function(o){ return !hidden(o); }));
  $('of-order').hidden = vis.length < 2;  // sem o que ordenar, sai: procurando o que não há, a resposta fica à vista
  // as escondidas (pelo perfil, por Nunca mostrar ou só esta oferta) no fim, em Escondidas (N), recolhidas até um toque
  var ocu = base.filter(function(o){ return hidden(o); });
  draw(ocu.length ? html`<details class="inactive" data-inat="ofertas" ?open=${live(!!HIDDEN_OPEN)}><summary>Escondidas (${ocu.length})</summary><ul class="deals">${
    keyedRows(ocu.map(function(o){ return keyedRow(idOf(o), offerRow(o, hidden(o))); }))}</ul></details>` : '', $('deals-inactive'));
  if (!vis.length && ui.ofSoLista && everyOne.some(function(o){ return !hidden(o); })){
    // Há ofertas, e nenhuma é de um item da lista
    var isReading = state.lista.length && ofListReading(), where = filterSel !== 'todas' ? 'nesta loja' : ({farmacias:'nas farmácias', petshops:'nos pet shops', online:'nas lojas online'})[CAT.id] || 'nos mercados';
    draw(html`<li class="search-nothing" role="status"><p>${!state.lista.length ? 'Sua lista está vazia. Adicione os itens no Agora.' : isReading ? 'Procurando os itens da sua lista…'
      : OF_SEARCH ? 'Nada com esse nome na sua lista.' : 'Nenhum item da sua lista está em oferta ' + where + '.'}</p>${isReading ? '' : html`<button type="button" class="ghost big" data-todas-ofertas>${bIc('tag')}Ver todas as ofertas</button>`}</li>`, $('deals'));
    return;
  }
  if (!vis.length){
    var n = filterSel !== 'todas' && G[filterSel] ? G[filterSel].nota : '';
    draw(OF_SEARCH ? html`<li class="search-nothing" role="status">${nothingFound('of-search')}</li>` : html`<li class="empty">${n || (base.length ? 'Todas as ofertas daqui foram escondidas pelo seu perfil.'
      : CAT.id === 'online' && !state.online.marketplaces.length ? NO_ONLINE
      : D.gerado_em ? 'Nenhuma oferta nas lojas que você acompanha, na busca de ' + brDate(String(D.gerado_em).slice(0, 10)) + '.'
      : 'Nenhuma oferta nas lojas que você acompanha. Toque em Buscar ofertas.')}</li>`, $('deals'));
    return;
  }
  draw(keyedRows(vis.map(function(o){ return keyedRow(idOf(o), offerRow(o, null)); })), $('deals'));
}
export var HIDDEN_OPEN = false, OVERDUE_OPEN = false, OF_ACTIONS = {};
export function setOVERDUEOPEN(v) { return (OVERDUE_OPEN = v); }  // abertas só até sair do app
export var IC_ACTIONS = html`<svg class="detail-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SLIDERS_HORIZONTAL)}</svg>`;  // o das Ações, no item do Agora e na oferta
// As Ações da oferta e da loja: um botão que mostra o resto embaixo (no item do Agora, a linha que dobra)
export function actionsButton(cls, id, opened){
  return html`<button type="button" class="ghost big ic-btn ${cls} opener-actions" data-acoes="${id}" aria-expanded="${!!opened}">${IC_ACTIONS}Ações</button>`;
}
function offerRow(o, oc){
  var kind = o.tipo || 'promo', id = idOf(o);
  var rec = o.receita === 'tarja' ? html`<span class="band">Tarja vermelha · com receita</span>` : o.receita === 'mip' ? html`<span class="band mip">Sem receita</span>` : '';
  var cond = doMerge(o.condicao ? html`<span>${o.condicao}</span>` : '');
  if (typeof o.frete === 'number') cond = doMerge(cond, html`<span>${o.frete ? 'Frete ' + brl.format(o.frete) : 'Frete grátis'}</span>`);
  else cond = doMerge(cond, o.frete_carrinho ? html`<span>Frete no carrinho</span>` : '');
  cond = doMerge(cond, regional(o.rede) ? html`<span>Mercado da região</span>` : '');
  cond = doMerge(cond, (o.prazo_dias != null) ? html`<span>${o.prazo_dias === 0 ? 'Chega hoje' : 'Chega em ' + o.prazo_dias + (o.prazo_dias > 1 ? ' dias' : ' dia')}</span>` : '');
  cond = doMerge(cond, o.valido_ate ? html`<span>Até ${brDate(o.valido_ate)}</span>` : '');
  cond = doMerge(cond, o.vendedor ? html`<span>${o.oficial ? 'Loja oficial' : 'Vendido por ' + asText(o.vendedor)}</span>` : '');
  cond = doMerge(cond, o.importado ? html`<span class="chip warn">Importado</span>` : '');
  if (o.site_novo) cond = chunks([newChip(o.site_novo), cond]);
  cond = doMerge(offerAllergy(o), cond);
  var badge = kind === 'clube' ? (state.clubes.indexOf(o.rede) >= 0 ? html`<span class="chip seal">Seu clube</span>` : html`<span class="chip">Preço de clube</span>`) : kind === 'atacado' ? html`<span class="chip seal">Atacado</span>` : '';
  var unit = o.unidade ? html`<span class="unit">/${o.unidade}</span>` : '';
  var why = oc ? html`<p class="why off-why">${oc.txt}</p>` : (whyIs(o) ? html`<p class="why">${whyIs(o)}</p>` : '');
  var action, rest = '';
  if (oc){
    // Os botões da oferta no padrão do app (dois por linha na largura do cartão)
    action = oc.tipo === 'perfil'
      ? html`<button type="button" class="ghost big ic-btn d-btn" data-act="perfil">Ajustar no perfil</button>`
      : html`<button type="button" class="ghost big ic-btn d-btn" data-act="mostrar" data-id="${id}" data-tag=${oc.tag || nothing} data-termo=${oc.termo || nothing}>Mostrar de novo</button>`;
  } else {
    action = chunks([openLink(offerLink(o), 'ghost big ic-btn d-btn d-abrir', html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.EXTERNAL_LINK)}</svg>Abrir na loja`), actionsButton('d-btn', id, OF_ACTIONS[id])]);
    // O que não é ir à loja fica nas Ações, com o nome e o ícone das Ações do item do Agora; abrem embaixo
    if (OF_ACTIONS[id]) rest = html`<button type="button" class="ghost big ic-btn d-btn" data-act="comparar" data-id="${id}" ?disabled=${COMPARING[id]}><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SEARCH)}</svg>${COMPARING[id] ? (COMPARING[id] === 'fila' ? 'Na fila' : 'Comparando…') : 'Comparar preço'}</button>${
      iaOn() ? html`<button type="button" class="ghost big ic-btn d-btn only-ai" data-act="avaliar" data-id="${id}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.MESSAGE_SQUARE)}</svg>Vale a pena?</button>` : ''}${
      PB_ON ? html`<button type="button" class="ghost big ic-btn d-btn" data-act="precobom" data-id="${id}" ?disabled=${PB_ASKS[id]}><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TAG)}</svg>Esse preço está bom?</button>` : ''}<button
      type="button" class="ghost big ic-btn d-btn" data-act="menu" data-id="${id}" aria-expanded="${openMenu === id}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.EYE_OFF)}</svg>Não mostrar</button>`;
  }
  var menu = '';
  if (!oc && openMenu === id && openTerm === id){
    // Nunca mostrar uma palavra: dá para trocar a palavra antes de esconder
    menu = html`<form class="hide-menu term-form" data-id="${id}"><label for="term-in">Nunca mostrar ofertas com</label><input
      class="field" id="term-in" .value=${valorVivo(TERM_TYPED === null ? wordOf(o.produto) : TERM_TYPED)} maxlength="${NAME}" autocomplete="off" enterkeyhint="done"><button
      type="submit" class="btn">Esconder</button><button type="button" class="ghost big" data-act="fechar">Cancelar</button></form>`;
  } else if (!oc && openMenu === id){
    var tp = mainTag(o), pal = wordOf(o.produto);
    menu = html`<div class="hide-menu"><span>Esconder</span><button
      type="button" class="ghost big" data-act="esconder" data-id="${id}">Só esta oferta</button>${
      // um botão só quando a palavra e o tipo escondem a mesma coisa
      tp && norm(pal) === norm(LABEL_TAG[tp]) ? html`<button type="button" class="ghost big" data-act="nunca" data-tag="${tp}" data-also="${pal}">Tudo de ${LABEL_TAG[tp]}</button>` : html`${pal ? html`<button type="button" class="ghost big" data-act="termo" data-id="${id}">Nunca “${pal}”</button>` : ''}${
      tp ? html`<button type="button" class="ghost big" data-act="nunca" data-tag="${tp}">Nada de ${LABEL_TAG[tp]}</button>` : ''}`}<button
      type="button" class="ghost big" data-act="fechar">Cancelar</button></div>`;
  }
  return html`<li class="deal${oc ? ' muted' : ''}" data-oferta="${id}"><div
    class="d-txt"><p class="d-prod">${o.produto}</p>${why}<p
    class="d-meta"><span>${G[o.rede].nome}</span>${badge}${cond}${rec}${oc ? sourceLink(o.fonte) : ''}</p>${oc ? '' : freeRow(o.produto, true)}</div><div
    class="price num${o.preco_normal ? '' : ' only-price'}"><span class="de">${o.preco_normal ? html`${PRICE_LABEL[kind]} <s>${brl.format(o.preco_normal)}</s>` : o.encarte || kind === 'encarte' ? 'Encarte' : 'Preço atual'}</span><span class="via">${brl.format(o.preco_oferta)}${unit}</span>${o.tamanho && Number(o.tamanho.quantidade) > 0 && !o.unidade ? html`<span class="de">${perUnit(o.preco_oferta, Number(o.tamanho.quantidade), o.tamanho)}</span>` : o.unidades > 1 ? html`<span class="de">${brl.format(o.preco_oferta / o.unidades)} cada</span>` : ''}</div>${
    o.preco_normal ? html`<span class="off num">−${pct(o)}%</span>` : ''}<div
    class="d-acts" data-choice-grid>${action}</div>${rest ? html`<div class="d-acts d-rest" data-choice-grid>${rest}</div>` : ''}${menu}${oc ? '' : chunks([compareBlock(o, id), goodPriceBlock(id)])}</li>`;
}
// Comparar preço: o mesmo produto nas outras lojas (o servidor procura como no Buscar item, sem pôr na lista). O preço de cada loja vale no tamanho
// da oferta ("equivale"); outro tamanho aparece com o tamanho dela. O Comparar de cada oferta tem o seu estado (id -> 'fila' ou 'buscando'), do
// /api/busca; antes, um comparando só
export var COMP = {}, COMPARING = {};
export function setCOMPARING(v) { return (COMPARING = v); }
export function setCOMP(v) { return (COMP = v); }
function offerPrice(o){ return Number(o.preco_oferta) + (typeof o.frete === 'number' ? o.frete : 0); }
function compareBlock(o, id){
  var c = COMP[id];
  if (!c || COMPARING[id]) return '';
  var ps = arr(c.precos), target = offerPrice(o);
  var silent = didNotReply(c.sem_resposta);
  if (!ps.length) return silent ? html`<p class="hint">${silent} Compare de novo mais tarde.</p>` : '';  // Sem o «Não achei em outras lojas»
  // O preço de um site novo aparece depois dos outros, com a etiqueta, e não é o menor de nenhum
  var correct = ps.filter(function(p){ return !p.site_novo; }), newOnes = ps.filter(function(p){ return p.site_novo; });
  var cheap = correct.filter(function(p){ return p.equivale < target - 0.005; });
  var day = c.em ? fmtDayISO.format(new Date(c.em)) : '';
  var when = day && day !== todayISO() ? ' · ' + brDate(day) : '';
  var tit = cheap.length ? (cheap.length > 1 ? 'Mais barato em ' + cheap.length + ' lojas' : 'Mais barato em outra loja')
    : !correct.length ? 'Preço só em site novo' : o.site_novo ? 'Preço em ' + (correct.length > 1 ? 'outras ' + correct.length + ' lojas' : 'outra loja') : 'Menor preço entre ' + (correct.length + 1) + ' lojas';
  var chip = function(p){
    var inside = html`<span class="ic-n">${p.loja}</span><b>${brl.format(p.preco)}</b>${
      p.quantidade ? html`<small>${measurementTxt(p.quantidade, {unidade:p.unidade})}</small>` : ''}${p.carrinho ? html`<small>+ frete</small>` : ''}${p.site_novo ? newChip(p.site_novo) : ''}`;
    return html`<li class=${cheap.indexOf(p) >= 0 ? 'cheap' : nothing} title=${p.obs || nothing}>${
      p.online ? html`<button type="button" class="i-chip" data-act="reclame" data-id="${id}" data-loja="${p.loja}" title="Conferir a loja">${ICO_SHIELD}${inside}</button>`
        : p.fonte ? openLink({url:p.fonte}, 'i-chip', inside) : html`<span class="i-chip">${inside}</span>`}</li>`;
  };
  // Na mais barata, o que economiza e os km a mais de carro (ida e volta), pelo Routes
  var far = '', b0 = cheap[0], a = ROUTE_LIST[o.rede], idB = b0 ? Object.keys(G).filter(function(k){ return G[k].nome === b0.loja; })[0] : null;
  if (a && idB && ROUTE_LIST[idB] && ROUTE_LIST[idB].km > a.km + 0.05){
    far = html`<p class="hint cmp-km">${b0.loja}: economiza ${brl.format(target - b0.equivale)}, mas são ${km(Math.round((ROUTE_LIST[idB].km - a.km) * 20) / 10)} a mais (ida e volta).</p>`;
  }
  // Recolhido, como o Comparar tamanhos da Minha lista (aberto logo depois de comparar)
  return html`<details class="i-detail cmp${cheap.length ? ' expensive' : correct.length && !o.site_novo ? ' ok' : ''}" data-cmpdet="${id}" ?open=${live(!!(CMP_OPEN[id]))}><summary class="cmp-t">${tit}${when}</summary><ul
    class="i-others num">${correct.slice(0, 4).concat(newOnes).map(chip)}</ul>${far}${silent ? html`<p class="hint">${silent}</p>` : ''}</details>`;
}
var CMP_OPEN = {};
function compare(id){
  if (MODE !== 'addon'){ toast('No Home Assistant, este botão procura o mesmo produto nas outras lojas.'); return; }
  if (!state.cep){ openMore('config', 'casa'); toast('Salve o CEP antes de buscar.'); return; }
  if (COMPARING[id]){ toast(COMPARING[id] === 'fila' ? 'Na fila: começa quando a busca de agora terminar.' : 'Procurando nas outras lojas…'); return; }
  COMPARING[id] = 'pede'; CMP_OPEN[id] = true;  // pede: o servidor ainda não respondeu
  setMenuOpen(null); renderDeals();  // O Buscar ofertas não gira com o Comparar de uma oferta (o botão dela diz)
  var release = function(){ delete COMPARING[id]; renderDeals(); };
  fetch('api/comparar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id:id})})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){
      if (!x.ok){ release(); showSearch({erro:x.j.erro || 'Não consegui começar a busca. Tente de novo.'}); toast(x.j.erro || 'Não consegui começar a busca. Tente de novo.'); return; }
      COMPARING[id] = x.j.fila ? 'fila' : 'buscando'; renderDeals();
      toast(x.j.fila ? 'Na fila: começa quando a busca de agora terminar.' : 'Procurando nas outras lojas. Leva cerca de 1 minuto.'); followSearch(false);
    })
    .catch(function(){ release(); showSearch({erro:noHA()}); });
}
// A loja da internet do Comparar preço abre a janela dela: o preço, a nota no Reclame Aqui (o servidor pergunta ao SerpApi e guarda por 30 dias) e o
// Abrir na loja. E, primeiro, desde quando o site existe, que não pede chave: sem a do SerpApi, só ele
export var RECLAME_ON = false, RA = null, RA_COLOR = {ra1000:'seal', great:'seal', good:'seal', bad:'warn', not_recommended:'warn', suspended:'warn'};
export function setRECLAMEON(v) { return (RECLAME_ON = v); }
var ICO_SHIELD = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SHIELD_CHECK)}</svg>`;
function reclameOn(){ return INTEG && INTEG.serpapi ? !!INTEG.serpapi.tem_chave : RECLAME_ON; }  // a chave que entrou ou saiu agora já vale
function openComplaint(id, store){
  var c = COMP[id] || {}, p = arr(c.precos).filter(function(x){ return x.loja === store; })[0], o = tabOffers().filter(function(x){ return idOf(x) === id; })[0];
  if (!p) return;
  RA = {loja:store, produto:(o && o.produto) || c.produto || '', p:p, nota:reclameOn(), site:null, dado:null};
  openDialog(store, 'h-lojas', htmlComplain(RA), function(e){ if (e.target.closest('[data-ra="de-novo"]')) asksReclame(); });
  DLG.aoFechar = function(){ RA = null; };
  asksReclame();
}
function renderReclame(){  // a resposta que chega não tira o foco do Abrir na loja
  var f = document.activeElement, open = f && f.matches && f.matches('#window-body a.btn');
  dialogBody(htmlComplain(RA));
  if (open) document.querySelector('#window-body a.btn').focus({preventScroll:true});
}
function asksReclame(){  // o que ainda falta (no Tentar de novo, só o que não veio)
  var a = RA, asks = function(k, route, failure){
    if (a[k] && !a[k].msg) return;
    a[k] = null;
    var end = function(j){ a[k] = j; if (RA === a) renderReclame(); };
    fetch(route, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({loja:a.loja, link:a.p.fonte || ''})})
      .then(function(r){ return r.json(); })
      .then(function(j){
        end(j.ok ? j : {msg:j.msg || j.erro || failure});
        if (j.novo && !a.p.site_novo){ a.p.site_novo = j.desde; reloads(false, true); }  // soube agora: a etiqueta em todo lugar
      })
      .catch(function(){ end({msg:noHA()}); });
  };
  asks('site', 'api/site-da-loja', 'Não consegui saber agora desde quando o site existe. Tente de novo.');
  if (a.nota) asks('dado', 'api/reclame-aqui', 'Não consegui ler o Reclame Aqui. Tente de novo.');
  renderReclame();
}
function raMoves(t){ return html`<p class="hint brand-moving" role="status"><svg class="brand-rotate" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ROTATE_CW)}</svg><span>${t}</span></p>`; }
function storeSite(s){
  if (!s) return raMoves('Vendo desde quando o site existe…');
  if (s.msg) return html`<p class="hint err" role="alert">${s.msg}</p>`;
  if (!s.desde) return html`<p class="hint" role="status">Não consegui saber desde quando o site dessa loja existe.</p>`;
  return html`<div class="window-field" role="status"><span class="window-heading">${icAg('globe')}Site da loja</span><p
    class="notice-prod num"><b>Existe desde ${yearDate(s.desde)}${s.novo ? html` ${newChip(s.desde)}` : ''}</b><small>${s.site}</small></p>${
    s.novo ? html`<p class="hint err">Tem menos de 6 meses. Confira bem a loja antes de comprar.</p>` : ''}</div>`;
}
function htmlComplain(a){
  var j = a.dado, e = j && j.empresa, p = a.p, h = doMerge(html`<p class="notice-prod"><b>${a.produto}</b><small>${brl.format(p.preco)}${
    p.quantidade ? ' · ' + asText(measurementTxt(p.quantidade, {unidade:p.unidade})) : ''}${p.carrinho ? ' + frete' : ''}</small></p>`, storeSite(a.site));
  if (!a.nota) j = null;
  else if (!j) h = doMerge(h, raMoves('Procurando a loja no Reclame Aqui…'));
  else if (j.msg) h = doMerge(h, html`<p class="hint err" role="alert">${j.msg}</p>`);
  else if (!e) h = doMerge(h, html`<p class="hint" role="status">Não achei essa loja no Reclame Aqui.</p>`);
  else {
    var n = e.reclamacoes, day = j.em ? fmtDayISO.format(new Date(j.em)) : '';
    h = doMerge(h, html`<div class="window-field" role="status"><span class="window-heading">${ICO_SHIELD}Reclame Aqui</span><p class="notice-average num">${
      e.nota != null ? html`${ICO_STAR}<b>${noteBR(e.nota)}</b><span>de 10</span>` : ''}<span class="chip ${RA_COLOR[e.selo] || ''}">${e.reputacao}</span></p><p
      class="notice-prod num"><small>${[n == null ? '' : n ? qtyBR(n) + (n === 1 ? ' reclamação' : ' reclamações') : 'Nenhuma reclamação', e.resolve != null && n !== 0 ? 'resolve ' + noteBR(e.resolve) + '%' : '',
        day && day !== todayISO() ? 'visto em ' + brDate(day) : ''].filter(Boolean).join(' · ')}</small><small
      >${e.nome}${e.site ? ' · ' + asText(e.site) : ''}</small></p></div>`);
  }
  var foot = chunks([e ? openLink({url:e.link}, 'ghost big ic-btn', html`${ICO_SHIELD}Ver reclamações`) : (j && j.msg) || (a.site && a.site.msg) ? html`<button type="button" class="ghost big" data-ra="de-novo">Tentar de novo</button>` : '', p.fonte ? openLink({url:p.fonte}, 'btn ic-btn', html`${ICO_OPEN}Abrir na loja`) : '']);
  return html`<div class="brand-body">${h}${foot ? html`<div class="row-form window-actions">${foot}</div>` : ''}</div>`;
}
var TERM_TYPED = null;  // a palavra que se escreve no Nunca mostrar (a busca que acaba pinta as ofertas de novo)
$('deals').addEventListener('input', function(e){ if (e.target.id === 'term-in') TERM_TYPED = e.target.value; });
function offerAction(e){
  var ac = e.target.closest('[data-acoes]');
  if (ac){
    var which = ac.dataset.acoes;
    OF_ACTIONS[which] = !OF_ACTIONS[which];
    if (openMenu === which) setMenuOpen(setTermOpen(null));  // o Não mostrar fecha junto
    renderDeals(); return;
  }
  var b = e.target.closest('button[data-act]'); if (!b) return;
  var act = b.dataset.act;
  if (act === 'comparar'){ compare(b.dataset.id); return; }
  if (act === 'reclame'){ openComplaint(b.dataset.id, b.dataset.loja); return; }
  if (act === 'menu'){ setMenuOpen(openMenu === b.dataset.id ? null : b.dataset.id); setTermOpen(null); renderDeals(); return; }
  if (act === 'fechar'){ setMenuOpen(setTermOpen(null)); renderDeals(); return; }
  if (act === 'termo'){ setTermOpen(b.dataset.id); TERM_TYPED = null; renderDeals(); var ti = $('term-in'); if (ti){ ti.focus(); ti.select(); } return; }
  if (act === 'perfil'){ openMore('config', 'casa'); return; }
  if (act === 'precobom'){ goodPrice(b.dataset.id); return; }
  if (act === 'avaliar'){ var oa = tabOffers().filter(function(o){ return idOf(o) === b.dataset.id; })[0]; if (oa) ratesOffer(oa); return; }
  if (act === 'esconder'){ state.ocultas.push(b.dataset.id); setMenuOpen(null); save('Oferta escondida'); }
  if (act === 'nunca'){ if (b.dataset.also) neverProduct(b.dataset.also); if (state.perfil.nunca.indexOf(b.dataset.tag) < 0) state.perfil.nunca.push(b.dataset.tag); setMenuOpen(null); save('Você não vai mais ver ' + LABEL_TAG[b.dataset.tag]); }
  if (act === 'mostrar'){ if (b.dataset.termo) removeNever(b.dataset.termo); else if (b.dataset.tag) strip(state.perfil.nunca, b.dataset.tag); else strip(state.ocultas, b.dataset.id); save('Volta a aparecer'); }
  renderScreenOffers(); renderProfile();
}
$('deals').addEventListener('click', offerAction);
$('deals').addEventListener('click', function(e){ if (e.target.closest('[data-todas-ofertas]')) listOnly(false); });
onOpen($('deals'), function(d, didOpen){ if (d.dataset.cmpdet) CMP_OPEN[d.dataset.cmpdet] = didOpen; });
$('deals').addEventListener('submit', function(e){
  var f = e.target.closest('.term-form'); if (!f) return;
  e.preventDefault();
  var t = $('term-in').value.trim();
  if (!neverProduct(t)){ toast('Escreva uma palavra do produto.'); return; }
  setMenuOpen(setTermOpen(null));
  save('Você não vai mais ver ofertas com “' + t + '”');
  renderScreenOffers(); renderProfile();
});
$('deals-inactive').addEventListener('click', offerAction);
onOpen($('deals-inactive'), function(d, didOpen){ if (d.dataset.inat === 'ofertas') HIDDEN_OPEN = didOpen; });
