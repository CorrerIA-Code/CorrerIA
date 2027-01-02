/* As contas do preço de um item: escolher a oferta, comparar a unidade e o ritmo. */
import { getJson } from "../api/server.js";
import { IC_PICK, drawIcon } from "../components/icons.js";
import { arr, brl } from "../core/boot.js";
import { D, G, MKT, MODE, DEPARTMENTS, state, example, petsTotal, FAIR, iaOn, nameOfStoreId } from "../core/state.js";
import { SAVED_YES, SEARCHED_ONES, SIMILAR_ONES } from "../core/server-data.js";
import * as icons from "../shared/icon-set.js";
import { attrs, desenhoSvg, asText, html, live, chunks } from "../shared/lit.js";
import { STOCK_ID, otherStock, restockDays } from "./due-dates.js";
import { byName } from "./find-item.js";
import { yearDate, brDate, fmtDayISO, longDay, daysUntil, todayISO, norm, total, joinWithAnd } from "./format.js";
import { mktOf, regional, activeCategory, isTracking } from "./stores.js";
import { withoutRefused, productOf } from "./not-this.js";
import { dealsFor, pctOff, unitWith } from "./own-discount.js";
import { missingToday, paidByStore, paidOnTxt, shelfOf, seenOnShelf } from "./last-paid.js";
import { lowestFor, tiersOf } from "./price-tiers.js";
import { notBoughtAt } from "./store-parts.js";
import { streetStore } from "./usual-store.js";
// online ou na loja e os tamanhos: recolhidos, como o Comparar tamanhos; o dia a dia é a Melhor compra, acima
export var DET_OPEN = {};

// ===== Minha lista =====
// Nada se compara entre setores (álcool de 30 ml da farmácia e galão de 5 L do atacado são compras diferentes). Cada item fica num setor: o
// escolhido (mercado, farmácia ou pet shop) ou, sem escolha, o das lojas físicas em que ele mais aparece; as lojas online valem com qualquer um
function chosenDepartment(product){
  var it = byName(state.lista, product);
  return it && DEPARTMENTS[it.setor] ? it.setor : '';
}
function autoDepartment(uncooked){
  var account = {}, base = {};
  var total = function(id, b){ var c = catOf(id); if (!DEPARTMENTS[c] || !activeCategory(id) || !isTracking(id)) return; account[c] = (account[c] || 0) + 1; base[c] = (base[c] || 0) + b; };
  Object.keys((uncooked && uncooked.precos) || {}).forEach(function(id){ total(id, 1); });
  arr(uncooked && uncooked.tamanhos).forEach(function(t){ total(t.rede, 0); });
  return Object.keys(DEPARTMENTS).filter(function(c){ return account[c]; }).sort(function(a, b){ return (account[b] - account[a]) || (base[b] - base[a]); })[0] || '';
}
export function departmentOf(product){ return onceDrawn('setor', product, function(p){ return chosenDepartment(p) || autoDepartment(rawItem(p)); }); }
export function catOf(id){ return (G[id] || {}).cat || ''; }
export function inSector(s){ return function(id){ var c = catOf(id); return s !== FAIR && (!s || c === s || c === 'online'); }; }
// O item que entrou na lista (novo ou de volta do Histórico) só mostra o preço visto depois disso: um preço de antes daria a falsa ideia de que é o
// de agora. A marca é a hora do servidor dos dados de agora (sem depender do relógio do celular): só vale o preço visto por uma busca depois dela
export function markSince(){ return String((D && !example && (D.atualizado_em || D.gerado_em)) || new Date().toISOString()); }
function sinceOf(product){
  var it = byName(state.lista, product);
  return it && it.desde ? Date.parse(it.desde) || 0 : 0;
}
// O preço do encarte sai com ele, como a oferta: o servidor já tira, e a página que ficou aberta na virada do dia também
function withoutExpired(item){
  var seen = (item && item.vistos) || {}, gone = function(v){ return !!v && !!v.ate && daysUntil(v.ate) < 0; }, ids = Object.keys((item && item.precos) || {}), stay = ids.filter(function(id){ return !gone(seen[id]); });
  var sizes = arr(item && item.tamanhos), good = sizes.filter(function(t){ return !gone(t); });
  return stay.length === ids.length && good.length === sizes.length ? item
    : Object.assign({}, item, {precos:Object.fromEntries(stay.map(function(id){ return [id, item.precos[id]]; })), tamanhos:good});
}
// O encarte que era o único preço do item, e venceu: «Encarte vencido», sem entrar em conta nenhuma
export function expiredOf(product){
  var raw = byName(D.lista, product), item = withoutExpired(raw), e = (raw && raw.encarte_vencido) || null;
  if (!item || Object.keys(item.precos || {}).length) return '';
  if (!e && item !== raw) e = Object.keys(raw.precos || {}).map(function(id){ return {rede:id, preco:priceOf(id, raw.precos[id]).v}; }).sort(function(a, b){ return a.preco - b.preco; })[0];
  return e && G[e.rede] && isTracking(e.rede) ? G[e.rede].nome + ', ' + brl.format(e.preco) : '';
}
/* O item da lista com este nome, com as escolhas da casa para ele */
function listedItem(product){ return onceDrawn('dalista', product, function(p){ var k = norm(p); return state.lista.filter(function(i){ return norm(i.produto) === k; })[0] || null; }); }
function rawItem(product){
  var uncooked = withoutRefused(withoutExpired(byName(D.lista, product)), listedItem(product)), d = sinceOf(product);
  if (!uncooked || !d) return uncooked;
  var seenItems = uncooked.vistos || {}, priceValues = {}, now = function(id){ return !!seenItems[id] && Date.parse(seenItems[id].em) > d; };
  Object.keys(uncooked.precos || {}).forEach(function(id){ if (now(id)) priceValues[id] = uncooked.precos[id]; });
  var sizes = arr(uncooked.tamanhos).filter(function(t){ return now(t.rede); });  // a loja que só tem outro tamanho também foi vista
  return Object.keys(priceValues).length || sizes.length ? Object.assign({}, uncooked, {precos:priceValues, tamanhos:sizes}) : null;
}
// O odiado que era o único preço do item (o so_odiado do servidor), numa busca de depois de ele entrar na lista
export function onlyHated(product){
  var raw = byName(D.lista, product), d = sinceOf(product);
  if (!raw || !raw.so_odiado) return '';
  var seenItems = raw.vistos || {};
  return !d || Object.keys(seenItems).some(function(id){ return Date.parse(seenItems[id].em) > d; }) ? raw.so_odiado : '';
}
export function itemOf(product){ return onceDrawn('item', product, buildsItem); }
function buildsItem(product){
  var uncooked = rawItem(product), s = departmentOf(product);
  if (!uncooked || !s) return uncooked;
  var ok = inSector(s), dele = function(id){ return catOf(id) === s; };
  var priceValues = {}, links = Object.assign({}, uncooked.links || {});
  Object.keys(uncooked.precos || {}).forEach(function(id){ if (ok(id)) priceValues[id] = uncooked.precos[id]; });
  var sizeList = arr(uncooked.tamanhos).filter(function(t){ return ok(t.rede); });
  var out = Object.assign({}, uncooked, {precos:priceValues, tamanhos:sizeList, similares:arr(uncooked.similares).filter(function(x){ return ok(x.rede); })});
  // nenhuma loja do setor no tamanho de sempre, mas em outros tamanhos: o mais comum deles vira o de sempre
  var otherItems = sizeList.filter(function(t){ return dele(t.rede) && Number(t.quantidade) > 0; });
  if (!uncooked.base || Object.keys(priceValues).some(dele) || !otherItems.length) return out;
  var account = {};
  otherItems.forEach(function(t){ account[Number(t.quantidade)] = (account[Number(t.quantidade)] || 0) + 1; });
  var q = Object.keys(account).map(Number).sort(function(a, b){ return (account[b] - account[a]) || a - b; })[0];
  var newP = {}, newsT = [], q0 = Number(uncooked.base.quantidade);
  var sn = uncooked.sites_novos || {};
  Object.keys(priceValues).forEach(function(id){  // os do tamanho de antes (online) viram outro tamanho
    var v = priceValues[id], t = {rede:id, quantidade:q0, preco:Number(v && typeof v === 'object' ? v.preco : v)};
    if (v && typeof v === 'object' && 'frete' in v){ t.frete = v.frete; if (v.prazo_dias != null) t.prazo_dias = v.prazo_dias; }
    if (v && v.obs) t.embalagem = v.obs;
    if (v && v.nome) t.nome = v.nome;
    if (v && v.rende) t.rende = v.rende;
    if (links[id]) t.fonte = links[id];
    if (sn[id]) t.site_novo = sn[id];
    newsT.push(t);
  });
  sizeList.forEach(function(t){
    if (t.site_novo || !sameQ(Number(t.quantidade), q)){ newsT.push(t); return; }  // O de um site novo nunca é o de sempre
    newP[t.rede] = 'frete' in t ? {preco:t.preco, frete:t.frete, prazo_dias:t.prazo_dias} : {preco:t.preco, obs:t.embalagem || ''};
    if (t.nome) newP[t.rede].nome = t.nome;
    if (t.rende) newP[t.rede].rende = t.rende;
    if (t.fonte) links[t.rede] = t.fonte; else delete links[t.rede];
  });
  return Object.assign(out, {base:Object.assign({}, uncooked.base, {quantidade:q}), precos:newP, tamanhos:newsT, links:links});
}
// onde comprar: o link que a busca trouxe ou, sem ele, a busca do produto na própria loja
// O link que a IA dá para um marketplace (Americanas, Amazon, Magalu…) muitas vezes não abre o produto (um
// anúncio inventado ou fora do ar: "nenhum resultado encontrado"). Nele, só o de um anúncio do Mercado Livre (MLB…) ou
// da Shopee vale; o resto vira Procurar, na busca do próprio marketplace
export function marketLink(id, u){
  var m = mktOf((G[id] || {}).nome || '');  // o id do marketplace pelo nome da loja ('' numa loja que não é marketplace)
  return !m || (m === 'mercadolivre' && /MLB-?\d{6,}/i.test(u)) || (m === 'shopee' && /-i\.\d+\.\d+/.test(u)) || (m === 'aliexpress' && /\/item\/\d{6,}\.html/.test(u)) || (m === 'amazon' && /\/dp\/[A-Z0-9]{10}/i.test(u));
}
export function purchaseLink(id, product, link){
  if (/^https?:\/\//.test(link || '')) return {url:link, achado:true};
  var name = (G[id] || {}).nome || '', n = norm(name), q = String(product || '').split(' · ')[0].trim();
  var store = MKT.filter(function(m){ return [m.nome].concat(m.apelidos || []).some(function(x){ var k = n.indexOf(norm(x)); return k === 0 || k > 0 && m.no_meio; }); })[0];
  var base = store && store.busca ? store.busca.replace('{q-}', function(){ return norm(q).replace(/ /g, '-'); }).replace('{q}', function(){ return encodeURIComponent(q); })
    : 'https://www.google.com/search?q=' + encodeURIComponent(name.replace(/^(iFood|Rappi) · /, '') + ' ' + q);
  return {url:base, achado:false};
}
export function openLink(l, cls, inside, more){
  return html`<a class="${cls}" href="${l.url}" target="_blank" rel="noopener" ${attrs(more || null)}>${inside}</a>`;
}
export var ICO_OPEN = drawIcon(icons.EXTERNAL_LINK);
export var IC_MEDICINE = drawIcon(IC_PICK.farmacias), IC_TAKE = drawIcon(icons.FILE_TEXT);
export function linkArrow(l){ return html`<span class="i-open">${l.achado ? 'Abrir' : 'Procurar'} ${drawIcon(icons.EXTERNAL_LINK)}</span>`; }
// O preço que não veio na última busca diz o dia em que foi visto. A última é a de todos (gerado_em) ou a só do item (o preço mais novo dele); a que
// passa da meia-noite é uma só: 1 hora de folga. O servidor faz a mesma conta para o CorrerIA (vistos_antes)
export function watchedAt(product, id){
  var vs = (itemOf(product) || {}).vistos || {}, t = vs[id] ? +new Date(vs[id].em) : 0, known = paidHere(product).filter(function(y){ return y.id === id; })[0];
  if (known && known.prateleira) return seenOnShelf(known.pago, known.oferta);
  if (!t) return known ? paidOnTxt(known.pago) : '';
  var last = Math.max.apply(null, Object.keys(vs).map(function(r){ return +new Date(vs[r].em) || 0; }).concat(+new Date(D.gerado_em) || 0));
  var day = last - t > 36e5 ? fmtDayISO.format(new Date(t)) : '';
  return day && day < fmtDayISO.format(new Date(last)) ? 'visto em ' + brDate(day) : '';
}
export function watchedHtml(product, id, before){ var d = watchedAt(product, id); return d ? html`${before || ''}<small class="i-watched">${d}</small>` : ''; }
// n: quantas unidades. Com mais de uma, o frete de cada loja online se divide, e a mais barata pode ser outra
// De onde veio o preço: Clube, Encarte até 24/11, Encarte vencido ou Da internet; o do site da loja não diz nada
export function priceSign(y){
  if (!y) return null;
  if (y.clube) return {t:'Clube', c:'club'};
  if (y.via === 'encarte') return !y.ate ? {t:'Encarte', c:'flyer'} : y.ate < todayISO() ? {t:'Encarte vencido', c:'gone'} : {t:'Encarte até ' + brDate(y.ate).slice(0, 5), c:'flyer'};
  return y.via === 'web' ? {t:'Da internet', c:'web'} : null;
}
// o que é só desta casa: «com o seu cupom», «com o seu desconto»
export function ownSign(y){ return y && y.meu ? 'com o seu ' + y.meu : ''; }
export function signHtml(y, before){
  var s = priceSign(y), own = ownSign(y);
  return s || own ? html`${s ? html`${before || ''}<small class="i-sign ${s.c}">${s.t}</small>` : ''}${own ? html`${before || ''}<small class="i-sign mine">${own}</small>` : ''}` : '';
}
// Os preços de mais de 7 dias: «Preços de 30/10, há 22 dias»
export var OLD_PRICES = 7;
function searchedToday(){ return D.gerado_em && fmtDayISO.format(new Date(D.gerado_em)) === todayISO(); }
export function pricesAge(){
  var day = D.gerado_em && +new Date(D.gerado_em) ? fmtDayISO.format(new Date(D.gerado_em)) : '', n = day ? -daysUntil(day) : 0;
  return n > OLD_PRICES ? 'Preços de ' + brDate(day).slice(0, 5) + ', há ' + n + ' dias' : '';
}
/* Enquanto fn desenha, a conta de cada item é feita uma vez só: a lista, os grupos, o Roteiro e o cupom perguntam a mesma */
var DRAWN = null;
export function oneDraw(fn){
  if (DRAWN) return fn();
  DRAWN = new Map();
  try { return fn(); } finally { DRAWN = null; }
}
function onceDrawn(what, product, fn){
  if (!DRAWN) return fn(product);
  var k = what + '|' + product;
  if (!DRAWN.has(k)) DRAWN.set(k, fn(product));
  return DRAWN.get(k);
}
export function pricesOf(product, n){ return onceDrawn('p' + (n || 1), product, function(p){ return countsPrices(p, n); }).slice(); }
// O que a casa pagou nas lojas da rua que a busca não trouxe (o _paid_rows do servidor): o preço já é o do caixa, sem outro desconto
function paidHere(product){ return onceDrawn('pago', product, readsPaid); }
function readsPaid(product){
  var it = listedItem(product), item = itemOf(product), s = departmentOf(product); if (!it || it.setor === FAIR) return [];
  var shelf = shelfOf(it).filter(function(y){ return G[y.id] && activeCategory(y.id) && isTracking(y.id); });
  return shelf.concat(paidByStore(it).map(function(p){ var v = Math.round(p.preco * 100) / 100; return {id:streetStore(p.loja), v:v, preco:v, frete:0, pago:p.dia, velho:p.velho, link:''}; })
    .filter(function(y){ return y.id && !isOnShelf(shelf, y.id) && !(item && item.precos && y.id in item.precos) && (!s || catOf(y.id) === s); }));
}
function isOnShelf(l, id){ return l.some(function(y){ return y.prateleira && y.id === id; }); }
// por que o preço desta loja fica fora da conta da casa: o que ela não compra ali, ou o que faltou hoje; null quando ele entra (o _why_not do servidor)
function whyNot(id, product){
  var part = notBoughtAt(id, product);
  return part ? {parte:part, motivo:'nao_compro'} : missingToday(listedItem(product), id) ? {parte:'', motivo:'faltou'} : null;
}
function countsPrices(product, n){
  var item = itemOf(product), known = paidHere(product), mine = known.filter(function(y){ return !y.velho && !whyNot(y.id, product); });
  if (!item || !item.precos) return byCost(mine, n);
  // O preço à parte (sem tamanho, ou fora do comum: um kit) não entra; o parecido (a busca solta) vem depois dos achados pelo nome e nunca é o mais
  // barato deles. Tudo o que o cartão diz (o mais barato, a economia, o por litro do item nos Similares e no Comparar tamanhos) sai desta lista
  var links = item.links || {}, seenItems = item.vistos || {}, ap = item.a_parte || {}, pair = arr(SIMILAR_ONES[norm(product)]);
  return byCost(Object.keys(item.precos).filter(function(id){ return activeCategory(id) && isTracking(id) && !ap[id] && !isOnShelf(known, id) && !whyNot(id, product); })
    .map(function(id){
      var x = ownPrice(priceOf(id, item.precos[id]), product, item.precos[id], n);
      x.link = links[id] || '';
      if (item.precos[id] && item.precos[id].rende) x.rende = item.precos[id].rende;
      if (seenItems[id]){ x.via = seenItems[id].via; x.em = seenItems[id].em; x.ate = seenItems[id].ate || ''; }
      if (x.link && x.via === 'web' && !marketLink(id, x.link)) x.link = '';  // Preço da IA num marketplace: Procurar nele
      if (G[id] && pair.indexOf(G[id].nome) >= 0) x.parecido = true;
      return x;
    }).filter(function(x){ return x.v > 0; }).concat(mine), n);
}
// O preço que veio sem tamanho, ou com o preço por litro mais de 3 vezes o dos outros (um kit), aparece numa linha à parte, com o porquê, fora das
// contas 1.144.0: e o preço baixo demais (o erro da loja) e o muito diferente do único outro, que pede para conferir
var PQ_SEPARATE = {kit:'preço fora do comum: pode ser um kit', baixo:'preço baixo demais: confira na loja', confira:'os preços estão muito diferentes: confira', pago:'faz mais de um mês: fora da conta', faltou:'não tinha hoje'};
// E o de um site com menos de 6 meses (o servidor diz: a_parte «novo» e o dia em sites_novos), com os outros tamanhos dele
function partOf(product){
  var item = itemOf(product), ap = (item && item.a_parte) || {}, links = (item && item.links) || {}, sn = (item && item.sites_novos) || {};
  var known = paidHere(product), serve = function(id){ return activeCategory(id) && isTracking(id) && G[id]; };
  return Object.keys((item && item.precos) || {}).filter(function(id){ return serve(id) && !isOnShelf(known, id) && (ap[id] || whyNot(id, product)); })
    .map(function(id){ var x = ownPrice(priceOf(id, item.precos[id]), product, item.precos[id]), why = whyNot(id, product); x.link = links[id] || ''; x.novo = why ? '' : sn[id]; return Object.assign(x, why || {parte:'', motivo:ap[id]}); })
    .concat(arr(item && item.tamanhos).filter(function(t){ return t.site_novo && serve(t.rede); }).map(function(t){
      var x = priceOf(t.rede, t); x.link = t.fonte || ''; x.obs = t.embalagem || ''; x.novo = t.site_novo; x.tam = item.base ? measurementTxt(Number(t.quantidade), item.base) : ''; return x; }))
    .concat(known.map(function(y){ return Object.assign({}, y, whyNot(y.id, product) || {parte:'', motivo:y.velho ? 'pago' : ''}); }).filter(function(y){ return y.motivo; }))
    .filter(function(x){ return x.v > 0; });
}
export function separateBlock(x){
  var a = partOf(x.it.produto);
  return chunks(a.map(function(y){
    return html`<p class="i-sub i-aside num">${openLink(purchaseLink(y.id, y.obs || x.it.produto, y.link), 'i-txtlink', G[y.id].nome)}${y.tam ? ' · ' + asText(y.tam) : ''} · ${brl.format(y.v)}${
      y.online ? shippingTxt(y, true) : ''}${y.novo ? html` ${newChip(y.novo)} <span class="i-aside-why">existe desde ${yearDate(y.novo)}: confira a loja antes de comprar</span>`
        : html` · <span class="i-aside-why">${y.parte ? 'aqui você não compra ' + y.parte : PQ_SEPARATE[y.motivo] || 'tamanho não informado'}</span>`}${watchedHtml(x.it.produto, y.id, ' · ')}</p>`;
  }));
}
// Onde o Buscar item procurou, as lojas que não acharam nada, as que não responderam e a IA no online
function wantedTxt(product){
  var d = SEARCHED_ONES[norm(product)];
  if (!d) return '';
  var ls = arr(d.achou).concat(arr(d.nada).map(function(n){ return n + ' (nada)'; }), arr(d.falhou).map(function(n){ return n + ' (sem resposta)'; }));
  var ia = d.ia || {}, mk = arr(ia.mkts), mkTxt = joinWithAnd(mk);
  // Com todas as lojas online pela API, os nomes delas já estão na lista; com nenhuma marcada, isso, e não «a IA». Sem o Usar IA, nada fala dela
  var iaTxt = ia.estado === 'nenhuma' ? 'nenhuma loja online marcada (Mais › Lojas)' : ia.estado === 'desligada' || ia.estado === 'pela_api' ? ''
    : !iaOn() ? (ia.estado === 'ok' ? mkTxt : '') : ia.estado === 'ok' ? mkTxt + ' pela IA' : ia.estado === 'falhou' ? 'a IA não respondeu' : 'online pela IA: desligado (Mais › Lojas)';
  var txt = [ls.join(', '), iaTxt].filter(Boolean).join(' · ');
  return txt ? html`<p class="i-sub i-searched">${txt}</p>` : '';
}
// Os dois num grupo recolhido, como os Similares
// a resposta ao lado do nome de uma linha fechada
export function hintTxt(t){ return t ? html`<span class="d-hint">· ${t}</span>` : ''; }
export function searchedBlock(product, foot, n){
  var t = wantedTxt(product);
  if (!t && !foot) return '';
  var k = norm(product) + '|proc';
  return html`<details class="i-detail i-searching" data-det="${k}" ?open=${live(!!(DET_OPEN[k]))}><summary>${drawIcon(icons.SEARCH, 'detail-ic')}${n ? 'Preços' + (searchedToday() ? ' de hoje' : '') : 'Procurado em'}${hintTxt(n ? n + (n > 1 ? ' lojas' : ' loja') : '')}</summary><div
    class="i-size">${t}${foot ? html`<p class="i-sub i-foot">${foot}</p>` : ''}</div></details>`;
}
// O desconto fixo da loja (Mais › Lojas › Desconto: o cartão da loja, o cashback): sai do preço, não do frete, e vale em tudo (o mais barato, o
// tamanho que compensa, o roteiro): sem um desconto pela rede, o do nome da loja (discountKey), o da loja que ainda não tem a rede: o marketplace que
// a busca não trouxe e a loja posta à mão
export var DISCOUNT_NAME = {};
export function discountKey(name){ return 'nome:' + norm(name); }
export function discountName(id){ return G[id] ? G[id].nome : DISCOUNT_NAME[id] || ''; }
export function discountOf(id){
  var ds = state.descontos || {}, d = ds[id], n = discountName(id);
  if (!(d && d.pct > 0) && n) d = ds[discountKey(n)];
  return d && d.pct > 0 ? d : null;
}
export function withDiscount(id, v){ var d = discountOf(id); return d && v ? pctOff(v, d.pct) : v; }
export function pctTxt(n){ return String(n).replace('.', ','); }
// ----- A conta da compra, uma só para a Minha lista, o Agora, o Roteiro, o Deixar para depois e o Mandar a lista. O servidor faz a mesma no cheapest.py,
// para a IA, os sensores, a planilha e os avisos: mudou uma, mude a outra (o tests/test_same_bill.py compara as duas) -----
// Quanto dão n unidades nesta loja: online, o frete é um só por pedido, e não um por unidade (o y.v é o de uma, com o frete)
export function costOf(y, n){ return y.net != null ? lowestFor(y, n).cost : Math.round((y.v * n - (y.online ? (y.frete || 0) * (n - 1) : 0)) * 100) / 100; }
// O preço de cada uma das n, com a parte dela do frete
export function eachOf(y, n){ return Math.round(Math.round(costOf(y, n) * 100) / n) / 100; }
// Do que sai mais barato para n unidades ao mais caro. O parecido fica no fim: nunca ganha do produto certo. No empate, antes a loja do bairro
export function byCost(prices, n){
  return prices.toSorted(function(a, b){ return (a.parecido ? 1 : 0) - (b.parecido ? 1 : 0) || costOf(a, n || 1) - costOf(b, n || 1) || (a.online ? 1 : 0) - (b.online ? 1 : 0); });
}
// O parecido só entra na conta quando nenhuma loja tem o produto certo
export function rightOnes(prices){ var r = prices.filter(function(y){ return !y.parecido; }); return r.length ? r : prices; }
// O que cada linha ({x:{n}, y: o preço}) custa, no z.v, com um frete por loja: os itens da mesma loja vão num pedido só, e o maior frete deles fica
// na linha dele
export function orderLines(lines){
  var payer = {};
  lines.forEach(function(z){ var m = payer[z.y.id]; if (!m || (z.y.frete || 0) > (m.y.frete || 0)) payer[z.y.id] = z; });
  lines.forEach(function(z){ z.noFrete = !!z.y.frete && payer[z.y.id] !== z; z.v = Math.round((costOf(z.y, z.x.n) - (z.noFrete ? z.y.frete : 0)) * 100) / 100; });
  return lines;
}
export function sumOf(lines){ return Math.round(lines.reduce(function(s, z){ return s + z.v; }, 0) * 100) / 100; }
// O preço (o do priceOf) com o que é só desta casa: a faixa da quantidade, o desconto do item e os cupons; n: para quantas ele diz o que baixou. tiered: falso
// num outro tamanho, que a faixa não conhece. O price_here do servidor faz a mesma conta
export function ownPrice(x, product, value, n, tiered){
  var it = listedItem(product), fr = x.online ? x.frete || 0 : 0;
  if (!(x.v > 0)) return x;
  x.net = Math.round((x.v - fr) * 100) / 100; x.la = productOf(value).nome;
  x.faixas = tiered === false ? [] : tiersOf(value, it, x.id).map(function(t){ return {n:t.n, preco:withDiscount(x.id, t.preco)}; });
  x.ofertas = dealsFor(it, product, x.id, x.la);
  var one = lowestFor(x, 1);
  x.v = one.cost; x.meu = lowestFor(x, n || 1).deal.de;
  if (x.online) x.preco = Math.round((x.v - fr) * 100) / 100;
  if (x.precoClube) x.precoClube = Math.min.apply(null, [x.precoClube].concat(x.ofertas.map(function(d){ return unitWith(x.precoClube, d); })));
  return x;
}
// O que cada uma custa na prateleira levando n, e o que o cupom tira uma vez só da compra
function unitOf(y, n){ return y.net != null ? lowestFor(y, n).unit : y.online && y.frete ? y.preco : y.v; }
// O preço de cada uma no Comprar agora: com a faixa ou o cupom, a parte dela no que dão as n
export function priceEach(y, n){ return y.net != null && (y.faixas.length || y.meu) ? eachOf(y, n) : y.v; }
// «3 × R$ 10,00» e, online, «3 × R$ 6,00 + frete R$ 9,00»
export function unitsTxt(y, n){ return String(n).replace('.', ',') + ' × ' + (y.online && y.frete ? brl.format(unitOf(y, n)) + ' + frete ' + brl.format(y.frete) : brl.format(unitOf(y, n)))
  + (y.net != null && lowestFor(y, n).deal.uma ? ' − ' + brl.format(lowestFor(y, n).deal.uma) : ''); }
// Embaixo do preço do cartão: as unidades que somam nele e, quando a loja vende de outro jeito, de quanto ele é
export function unitLine(product, y, n, ofItem){
  var txt = [n !== 1 ? unitsTxt(y, n) : '', ofItem ? storeMeasure(product) : ''].filter(Boolean).join(' ');
  return txt ? html`<span class="unit">${txt}</span>` : '';
}
function priceOf(id, v){
  var d = discountOf(id), x;
  if (v && typeof v === 'object' && 'frete' in v){
    var pr = withDiscount(id, Number(v.preco) || 0), fr = Number(v.frete) || 0;
    x = {id:id, v:Math.round((pr + fr) * 100) / 100, preco:pr, frete:fr, carrinho:v.frete == null, prazo:v.prazo_dias == null ? null : Number(v.prazo_dias), obs:v.obs || '', online:true};
  } else if (v && typeof v === 'object'){  // loja com preço de clube: vale só para quem é do clube
    var pn = Number(v.preco) || 0, cl = Number(v.clube) || 0, partner = state.clubes.indexOf(id) >= 0, hasClub = cl > 0 && (!pn || cl < pn);
    x = {id:id, v:withDiscount(id, partner && hasClub ? cl : pn), clube:partner && hasClub, precoClube:hasClub ? withDiscount(id, cl) : 0, socio:partner, obs:v.obs || ''};
  } else x = {id:id, v:withDiscount(id, Number(v))};
  if (d) x.desc = d.pct;
  return x;
}
// frete de um preço online: "(frete R$ 9,90)", "(frete grátis)" ou "(frete no carrinho)"
export function shippingTxt(o, short){
  if (o.carrinho) return short ? ' + frete' : ' (frete no carrinho)';
  return o.frete ? (short ? ' com frete' : ' (frete ' + brl.format(o.frete) + ')') : (short ? ' frete grátis' : ' (frete grátis)');
}
// compensa pedir online ou comprar na loja?
export function onlineDecision(r, prices, dc, units){
  var loose = !!dc, N = loose ? 1 : units || 1, p = byCost(rightOnes(prices), N);
  var store = p.filter(function(y){ return !y.online; })[0], net = p.filter(function(y){ return y.online; })[0];
  if (!net) return '';
  if (dc && !dc.online && dc.porBase < net.v - 0.004){
    return html`<div class="i-online"><span class="dchip">Compra na loja</span><p>${'Avulso online: ' + brl.format(net.v) + ' na ' + G[net.id].nome + shippingTxt(net)}</p><p
      class="i-note">${dc.como + ' na ' + G[dc.id].nome + ' sai ' + brl.format(dc.porUn) + ' por ' + dc.un + '; o avulso online, ' + brl.format(net.v / dc.q0) + ' por ' + dc.un + '.'}</p></div>`;
  }
  var day = function(n){ return n + (n > 1 ? ' dias' : ' dia'); };
  var netV = costOf(net, N), storeV = store ? costOf(store, N) : 0;
  var row = (loose ? 'Avulso online: ' : 'Online: ') + brl.format(netV) + (N > 1 ? ' por ' + N + ' unidades' : '') + ' na ' + G[net.id].nome + shippingTxt(net)
    + (net.prazo != null ? (net.prazo === 0 ? ', chega hoje' : ', chega em ' + day(net.prazo)) : '') + (net.obs ? ' · ' + net.obs : '');  // Sem "preço visto … pela busca na web": o pé do cartão já diz de quando são os preços
  var chip, note = '';
  // data limite para o pedido chegar antes de acabar (um dia de folga)
  var askUntil = r.dias != null && net.prazo != null ? total(todayISO(), r.dias - net.prazo - 1) : null;
  if (!store){ chip = html`<span class="dchip on">Só online</span>`; }
  else if (netV < storeV){
    var diff = brl.format(storeV - netV);
    if (r.dias != null && net.prazo != null && net.prazo > r.dias){
      chip = html`<span class="dchip warn">Compra na loja agora</span>`;
      var nxt = r.media ? total(todayISO(), r.media - net.prazo - 1) : null;
      note = 'Online sai ' + diff + ' mais barato, mas chega depois de acabar.' + (nxt ? ' Na próxima, peça até ' + longDay(nxt) + '.' : '');
    } else if (net.carrinho){
      chip = html`<span class="dchip">Confira o frete</span>`;
      note = 'Online sai ' + diff + ' mais barato antes do frete, que só aparece no carrinho' + (regional(net.id) ? ' (no mercado, costuma ser grátis acima de um valor de compra)' : '') + '.';
    } else {
      chip = html`<span class="dchip on">Compensa pedir</span>`;
      note = 'Economiza ' + diff + ' pedindo online.' + (askUntil && daysUntil(askUntil) >= 0 ? ' Peça até ' + longDay(askUntil) + ' para chegar antes de acabar.' : '');
    }
  } else {
    chip = html`<span class="dchip">Compra na loja</span>`;
    note = net.carrinho ? 'Mesmo antes do frete, o online sai ' + brl.format(netV - storeV) + ' mais caro que na loja.'
      : net.frete ? 'Com o frete de ' + brl.format(net.frete) + ', o online sai ' + brl.format(netV - storeV) + ' mais caro.'
      : 'Mesmo com frete grátis, o online sai ' + brl.format(netV - storeV) + ' mais caro que na loja.';
  }
  return html`<div class="i-online">${chip}<p>${row}</p>${note ? html`<p class="i-note">${note}</p>` : ''}</div>`;
}
export function stockOf(v){ return STOCK_ID.filter(function(p){ return p.id === v; })[0] || otherStock(v) || STOCK_ID[2]; }
export function stockDays(v){ var p = stockOf(v); return p.id === 'bastante' ? 365 : restockDays({cada:p.n, unidade:p.un}); }
function fmtQ(q){ return String(Math.round(q * 1000) / 1000).replace('.', ','); }
export function measurementTxt(q, b){
  if (b.unidade === 'L' && q < 1) return fmtQ(q * 1000) + ' ml';
  if (b.unidade === 'kg' && q < 1) return fmtQ(q * 1000) + ' g';
  if (b.unidade === 'un') return fmtQ(q) + ' ' + (b.rotulo ? (q > 1 && b.varios) || b.rotulo + (q > 1 ? 's' : '') : (q > 1 ? 'unidades' : 'unidade'));
  return fmtQ(q) + ' ' + b.unidade;
}
export function perUnit(total, q, b){ return brl.format(total / q) + (b.unidade === 'un' ? ' por ' + (b.rotulo || 'unidade') : '/' + b.unidade); }
// A medida de comparar é sempre a de costume (quilo, litro, metro ou unidade), nunca o tamanho de sempre do item (400 g, 30 ml)
export function unitName(b){ return b.unidade === 'un' ? (b.rotulo || 'unidade') : b.unidade === 'L' ? 'litro' : b.unidade === 'kg' ? 'quilo' : 'metro'; }
// «R$ 5,99 o quilo»: a medida da loja, no item contado em unidades que ela vende por quilo («Banana 6 unidades»). Como o store_measure do servidor
export function storeMeasure(product){
  var b = (itemOf(product) || {}).base, q = b ? Number(b.quantidade) : 0;
  return !b || !b.da_loja ? '' : sameQ(q, 1) ? 'o ' + unitName(b) : 'por ' + measurementTxt(q, b);
}
export function timeTxt(d){ return d <= 1 ? 'um dia' : 'uns ' + (d < 45 ? d + ' dias' : Math.round(d / 30) + ' meses'); }
// Quem consome o item, de Configurações › Casa: as pessoas (bebê conta meia) ou, num item de pet shop, os pets
export function whoConsumes(it){
  var p = state.perfil, pet = departmentOf(it.produto) === 'petshops';
  var n = pet ? petsTotal() : (Number(p.adultos) || 0) + (Number(p.criancas) || 0) + (Number(p.bebes) || 0) * 0.5;
  n = Math.max(1, n);
  var k = Math.round(n);
  return {n:n, txt:pet ? (k > 1 ? k + ' pets' : '1 pet') : (k > 1 ? k + ' pessoas' : '1 pessoa')};
}
export function sameQ(a, b){ return Math.abs(a - b) <= b * 0.01; }
// "Escolher esse": a pessoa fixa uma loja (e um tamanho) para o item, mesmo que não seja o mais barato
export var SVG_ESC = drawIcon(icons.CHECK);
export function isChoice(it, id, q, obs){
  var e = it.escolha, info = itemOf(it.produto), q0 = info && info.base ? Number(info.base.quantidade) : null;
  if (!e || e.rede !== id || e.sim) return false;
  var qq = q && q0 && !sameQ(q, q0) ? q : null;
  return (e.q || null) === null ? qq === null : !!(qq && sameQ(qq, e.q) && (!e.obs || !obs || norm(e.obs) === norm(obs)));
}
export function notThisButton(it, id, q, obs, cls){
  var label = 'Não é este produto: ' + (obs || it.produto) + ' no ' + nameOfStoreId(id);
  return html`<button type="button" class="${cls || 'choice-btn'} not-this" data-not-this="${state.lista.indexOf(it)}" data-not-store="${id}" data-not-size="${q || ''}" data-not-obs="${obs || ''}" aria-label="${label}" title="Não é este produto">${drawIcon(icons.BAN)}</button>`;
}
export function chooseButton(it, id, q, obs, label){
  var on = isChoice(it, id, q, obs), i = state.lista.indexOf(it);
  return html`<button type="button" class="choice-btn" data-esc-i="${i}" data-esc-rede="${id}" data-esc-q="${q || ''}" data-esc-obs="${obs || ''}" aria-pressed="${on}" aria-label="${(on ? 'Escolhido: ' : 'Escolher: ') + label}" title="${on ? 'Sua escolha' : 'Escolher esse'}">${SVG_ESC}</button>${notThisButton(it, id, q, obs)}`;
}
export function choiceOf(it, p){  // a escolha guardada, com o preço da última busca (null se a loja não trouxe)
  var e = it.escolha; if (!e || !G[e.rede] || !isTracking(e.rede)) return null;
  if (e.sim){  // um similar da mesma seção da loja ("sobrecoxa" no lugar da "coxinha da asa")
    var s = similarTo(it).filter(function(z){ return isYes(it, z); })[0];
    if (!s) return null;
    var v = withDiscount(s.rede, Number(s.preco)), d = discountOf(s.rede);
    return {y:{id:s.rede, v:v, preco:v, frete:0, online:catOf(s.rede) === 'online', obs:s.nome, link:s.fonte || '', novo:s.site_novo, desc:d ? d.pct : undefined}, emb:s.nome, total:v, q:Number(s.quantidade), sim:true};
  }
  if (!e.q){  // A escolha da pessoa vale também num site novo, com a etiqueta
    var y = p.concat(partOf(it.produto).filter(function(z){ return (z.novo || z.parte) && !z.tam; })).filter(function(z){ return z.id === e.rede; })[0];
    return y ? {y:y, emb:'', total:y.v} : null;
  }
  var info = itemOf(it.produto); if (!info || !info.base) return null;
  var ops = sizeOptions(info, p.concat(partOf(it.produto).filter(function(z){ return z.parte && !z.tam; })), true).filter(function(o){ return o.id === e.rede && sameQ(o.q, e.q); });
  var o = ops.filter(function(o){ return !e.obs || norm(o.obs || o.emb) === norm(e.obs); })[0] || ops[0];
  return o ? {y:{id:o.id, v:o.total, preco:o.preco, frete:o.frete, carrinho:o.carrinho, online:o.online, obs:o.obs || o.emb, link:o.link, novo:o.novo, meu:o.y && o.y.meu}, emb:o.emb || measurementTxt(o.q, info.base), total:o.total, q:o.q} : null;
}
// Similares: produtos da mesma seção da loja (Açougue › Aves) mais em conta pelo preço do quilo ou litro, só para o item que pediu
export var ICON_SIMILAR = desenhoSvg(icons.SIMILAR);
// os da última busca; sem eles, os guardados de uma busca de antes (yesSavedAt diz de quando)
export function yesSavedAt(it){
  var info = itemOf(it.produto), sv = SAVED_YES[it.produto], d = sinceOf(it.produto);
  // Os guardados de antes de o item entrar na lista ficam de fora (preço antigo)
  var old = d && sv && String(sv.em || '') <= fmtDayISO.format(new Date(d));
  return !arr(info && info.similares).length && sv && arr(sv.itens).length && !old ? String(sv.em || '') : '';
}
export function similarTo(it){
  var info = itemOf(it.produto), lst = arr(info && info.similares);
  if (yesSavedAt(it)) lst = arr(SAVED_YES[it.produto].itens);
  var ok = inSector(departmentOf(it.produto));
  return lst.filter(function(s){ return s && G[s.rede] && activeCategory(s.rede) && isTracking(s.rede) && ok(s.rede) && Number(s.preco) > 0 && Number(s.quantidade) > 0 && s.nome; });
}
// O nome do item, sem a marca, o tamanho e a embalagem ("Frango a Passarinho Congelado IQF Pratinho Pacote 1kg" → "Frango a passarinho congelado");
// quem sabe as marcas é o servidor. Na prévia, só sai o tamanho.
export function itemName(name){
  var local = function(){ var t = String(name || '').replace(/\d+(?:[.,]\d+)?\s*(?:ml|l|lt|kg|g|gr|un|und|unid)\b/gi, ' ').replace(/\s+/g, ' ').trim(); return t || name; };
  if (MODE !== 'addon') return Promise.resolve(local());
  return getJson('api/nome-item?nome=' + encodeURIComponent(name))
    .then(function(j){ return (j && j.nome) || local(); }).catch(local);
}
// O item leva as compras que o histórico tem com o nome dele, e elas saem de lá. Antes, no nome trocado, elas se perdiam. No servidor: do_historico
/* O que o item leva para o Histórico e traz de volta (o KEPT_FIELDS do item_record.py) */
export var KEPT_FIELDS = ['quanto', 'recado', 'ean', 'foto', 'similares', 'setor', 'qtd', 'escolha', 'prateleira', 'recusados', 'desconto', 'faixas', 'trocas_nao', 'congela', 'estragou'];
/* Um item novo da lista, venha de onde vier (o new_item do servidor): com as compras e as escolhas que o Histórico tem dele, que sai de lá, e com o desde,
   que deixa de fora o preço visto antes. more: o que quem chama já sabe dele, e vale primeiro */
export function newItem(name, more){
  var h = byName(state.historico, name), it = {produto:h ? h.produto : name, compras:[], desde:markSince()};
  KEPT_FIELDS.forEach(function(f){ if (h && h[f]) it[f] = h[f]; });
  Object.keys(more || {}).forEach(function(f){ if (more[f] !== undefined) it[f] = more[f]; });
  ofHistory(it, name);
  return it;
}
export function ofHistory(it, name){
  var k = norm(name), theirOwn = arr(it.compras), taken = Object.assign({}, it.levou);
  state.historico = state.historico.filter(function(h){
    if (norm(h.produto) !== k) return true;
    theirOwn = theirOwn.concat(arr(h.compras).filter(function(d){ return theirOwn.indexOf(d) < 0; })).sort();
    taken = Object.assign({}, h.levou, taken);
    return false;
  });
  it.compras = theirOwn;
  it.levou = Object.keys(taken).length ? taken : undefined;
}
export function isYes(it, s){ var e = it.escolha; return !!(e && e.sim && e.rede === s.rede && norm(e.obs) === norm(s.nome)); }
// A oferta de um site com menos de 6 meses fica na lista com a etiqueta, sempre por último, e nunca é o Destaque nem o menor preço
export function newChip(since){ return html`<span class="chip deal" title="O site existe desde ${yearDate(since)}">Site novo</span>`; }
export function sizeOptions(info, p, withNew){  // comNovos: os de um site novo, só para a escolha que a pessoa já fez
  var q0 = Number(info.base.quantidade), ops = [];
  p.forEach(function(y){ ops.push({y:y, id:y.id, q:q0, total:y.v, preco:y.online ? y.preco : y.v, frete:y.online ? y.frete : 0, carrinho:!!y.carrinho, online:!!y.online, prazo:y.prazo, emb:'', link:y.link || '', obs:y.obs || '', parecido:y.parecido, pago:y.pago, rende:y.rende}); });
  arr(info.tamanhos).forEach(function(t){
    var q = Number(t.quantidade), y = ownPrice({id:t.rede, v:Math.round((withDiscount(t.rede, Number(t.preco)) + (Number(t.frete) || 0)) * 100) / 100, frete:Number(t.frete) || 0, online:'frete' in t}, info.produto, {obs:t.embalagem}, 1, false), fr = y.frete, pr = Math.round((y.v - fr) * 100) / 100;
    if (!(q > 0 && pr > 0) || !G[t.rede] || !activeCategory(t.rede) || !isTracking(t.rede) || ((t.site_novo || notBoughtAt(t.rede, info.produto)) && !withNew)) return;
    ops.push({y:y, id:t.rede, q:q, total:y.v, preco:pr, frete:fr, carrinho:t.frete === null || !!t.carrinho, online:'frete' in t, prazo:t.prazo_dias == null ? null : Number(t.prazo_dias), emb:t.embalagem || '', link:t.fonte || '', novo:t.site_novo, rende:t.rende});
  });
  var seenItems = {};  // a mesma loja, o mesmo tamanho e o mesmo preço contam uma vez só
  return ops.filter(function(o){ var k = o.id + '|' + o.q + '|' + o.total; if (seenItems[k]) return false; seenItems[k] = 1; return true; });
}
