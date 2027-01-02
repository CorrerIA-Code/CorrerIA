/* A Lista. */
import { seesByStore, storeTableHtml } from "./list-by-store.js";
import { renderQuickAdd } from "./quick-add.js";
import { keepOnly } from "./only-these.js";
import { RESTOCK_KEPT } from "../helpers/restock-days.js";
import { chosenTimes, noteTaken, takenOn, pace } from "../helpers/pace.js";
import { aisleOf, aisleName, aisleOrder } from "../helpers/aisles.js";
import { needTodayButton } from "../components/store-calls.js";
import { openRepeat } from "./restock-form.js";
import { hasToSend, printButton } from "./send-list.js";
import { lastPaidRow, purchasesRow } from "./past-purchases.js";
import { priceTimes } from "../helpers/how-much.js";
import { renderWaiting } from "./waiting-list.js";
import { clearsWait, whyWaits } from "../helpers/item-wait.js";
import { setToastT, toastT } from "../api/server.js";
import { backup, mergeThree } from "../core/merge.js";
import { LOVED } from "../core/server-data.js";
import { byName } from "../helpers/find-item.js";
import { currentList, inCurrentList, listName, listObj, listsOn, asList } from "../helpers/lists.js";
import { qtyOf } from "../helpers/quantity.js";
import { takeOf, takeTxt } from "../helpers/shopping-account.js";
import { packOffer } from "../components/pack-offer.js";
import { backRow } from "./item-back.js";
import { ownDiscountButton, refusedRow, tierRow } from "./own-price.js";
import { careButtons, seasonRow, spoiledRow } from "./care.js";
import { nextTierTxt } from "../helpers/price-tiers.js";
import { daysLeft, isRunningOut } from "../helpers/running-out.js";
import { IC_PICK, drawIcon } from "../components/icons.js";
import { clearHighlight, itSearchTxt, itSearching, itError, itNothing } from "../components/nav.js";
import { renderSel, leaveSel } from "../components/selection.js";
import { bIc } from "../components/title-icons.js";
import { arr, brl, paintLater, $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { D, G, MODE, DEPARTMENTS, state, ui, FAIR, iaOn } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { todayISO, norm, brDate } from "../helpers/format.js";
import { openLink, separateBlock, searchedBlock, chooseButton, isChoice, choiceOf, purchaseLink, pctTxt, pricesOf, linkArrow, departmentOf, watchedHtml, onlyHated, costOf, storeMeasure, unitLine, oneDraw, signHtml, pricesAge, expiredOf, hintTxt, DET_OPEN, notThisButton } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { attrs, draw, desenhoSvg, asText, html, keyed, keyedRow, keyedRows, live, nothing, chunks } from "../shared/lit.js";
import { ICO_LOVED, lovedBlock, freeChip, freeOf, freeRow } from "./benefits.js";
import { onComputer } from "./chat.js";
import { CMP, baseOf, similarBlock, cmpAttr, clubHint, bestSize, renderCmp, renderSectorAdd, plural, q0Of, leaveCompare, qtySelector, departmentSelector, setCMP_REG, enabledDepartments } from "./compare.js";
import { renderHero } from "./home.js";
import { historyBlock, choiceBox, writeOffChip, purchaseDetails, lowRow, whenPrices, putRow, usualRow, yieldRow } from "./list-item.js";
import { itemIcon, renderLists, didNotReply } from "./lists.js";
import { renderSameAsks } from "./same-question.js";
import { IC_ACTIONS } from "./offers.js";
import { undoPaid } from "./paid-price.js";
import { RESTOCK_PHOTO_FAILED, RESTOCK_F_ASKING, loadsRepeatSources, renderRestockBought, renderRestock, restockBought, repDesfazInventaria, restockPhotos, setREPCOMP, COMES_BACK, restockOf, restockWhenTxt, setREPSAID } from "./restock.js";
import { ICO_STAR } from "./review.js";
import { renderItinerary } from "./route.js";
import { aboveCls, photoButton, homeOf, allergyChip, photoOf, allergyRow, homeRow, genericRow, viewPhoto, asksAboutList } from "./settings-extras.js";
import { renderSync } from "./settings-house.js";

export function renderList(){ oneDraw(drawList); }
function drawList(){
  clearHighlight();
  asksAboutList();
  renderLists(); renderRestock();  // O Hora de repor diz o que já está na lista
  var opened = currentList();
  var allItems = state.lista.map(function(it, i){ var r = pace(it); return {it:it, i:i, r:r, fim:daysLeft(it, r)}; }).filter(function(x){ return inCurrentList(x.it); });
  allItems.forEach(function(x){ x.espera = whyWaits(x.it, x.r); });
  renderWaiting(allItems.filter(function(x){ return x.espera; }), allItems.filter(function(x){ return !x.espera && x.it.setor === FAIR; }));
  renderSameAsks(); renderAge(allItems.length);
  var items = allItems.filter(function(x){ return !x.espera && x.it.setor !== FAIR; })
    .sort(function(a, b){
      return (a.fim == null ? 9999 : a.fim) - (b.fim == null ? 9999 : b.fim) || a.i - b.i;
    });
  if (!SELL) items = keepOnly(items);
  renderSectorAdd();
  if (D) renderSync();  // A última busca some com a lista vazia
  setCMP_REG({});
  $('cmpBtn').hidden = !iaOn() || !items.some(function(x){ return pricesOf(x.it.produto).length; });
  if (CMP && $('cmpBtn').hidden) leaveCompare();
  $('selBtn').hidden = !!CMP || !items.length;
  $('list-n').textContent = items.length ? items.length + (items.length > 1 ? ' itens' : ' item') : ''; $('list-n').hidden = !items.length;  // A linha da contagem
  if (SELL && !SELL.rep && (!items.length || SELL.lista !== opened)) leaveSel();  // outra lista aberta: acaba a seleção
  if (!items.length || opened) $('clear-confirm').hidden = true;
  $('send-list').hidden = $('buy-now').hidden = listsOn() || !hasToSend(''); $('print-list').hidden = $('send-list').hidden || MODE !== 'addon'; draw(printButton(), $('print-list'));  // Com as Listas ligadas, no cartão delas
  $('clear-line').hidden = !items.length || !!opened || !$('clear-confirm').hidden;  // numa lista pronta, nada de limpar: ela é para usar de novo (em Nenhuma, limpa só os dela)
  renderItinerary();
  renderQuickAdd();
  var asTable = seesByStore(ui.lista, items.length), summarizedOne = asTable || ui.lista === 'resumida' && items.length >= 2;
  renderGroupBy(items);  // Antes da lista vazia também (o cartão do alto some; antes ficava o da última vez)
  renderViewAs(items, asTable ? 'lojas' : summarizedOne ? 'resumida' : 'completa');
  if (MODE === 'addon' && state.repor.inventario && !RESTOCK_KEPT.all && !RESTOCK_F_ASKING) loadsRepeatSources();
  if (!items.length && allItems.length){ renderHero(); draw(html`<li class="empty">${allItems.every(function(x){ return x.espera === 'casa'; }) ? 'Tudo comprado.' : 'Nada para comprar agora.'}</li>`, $('wish')); return; }
  if (!items.length){ renderHero(); draw(html`<li class="empty">${opened ? 'Nada em ' + asText(listName(opened)) + '. Adicione o que falta comprar.'
    : listsOn() ? 'Nenhuma lista. Crie a primeira em Nova lista.' : 'Sua lista está vazia. Adicione o que você compra sempre.'}</li>`, $('wish')); return; }
  renderHero();
  // o que vale para vários itens é dito uma vez só, aqui em cima, e não em cada cartão: sem a dica em cima da lista (a aba Documentação explica)
  if (SELL && !SELL.rep){
    var vis = items.map(function(x){ return norm(x.it.produto); });
    Object.keys(SELL.sel).forEach(function(k){ if (vis.indexOf(k) < 0) delete SELL.sel[k]; });  // só o que está na lista
    SELL.vis = vis;
    draw(keyedRows(items.map(function(x){ return keyedRow(norm(x.it.produto), selRow(x)); })), $('wish'));
    renderSel();
    return;
  }
  var photosList = restockPhotos();
  var photoItemHtml = function(prod){
    if (state.repor.fotos){
      var f = photoOf(byName(state.lista, prod));
      return f ? html`<button type="button" class="i-photo-btn" ${attrs(viewPhoto(f))}><img class="i-photo" src="${f.src}" alt="" width="48" height="48" loading="lazy" decoding="async" data-foto="${f.id}"></button>` : '';
    }
    var ft = photosList[norm(prod)] || '';
    if (!ft) return '';
    var src = 'api/reposicao/foto?id=' + encodeURIComponent(ft);
    return html`<button type="button" class="i-photo-btn" data-ver-foto="${src}" data-ver-tit="${prod}" aria-label="Ver foto de ${prod}" title="Ver foto maior"><img class="i-photo" src="${src}" alt="" width="48" height="48" loading="lazy" decoding="async" data-foto="${ft}"></button>`;
  };
  var card = function(x){
    var N = priceTimes(x.it), p = pricesOf(x.it.produto, N), soon = isRunningOut(x.it, x.r);
    if (summarizedOne && !RES_OPEN[norm(x.it.produto)]) return briefRow(x, p, soon);
    var wide = summarizedOne && onComputer();
    var iBought = html`<button type="button" class="btn i-bought" data-comprei="${x.i}">${drawIcon(icons.SHOPPING_BAG_CHECK)}Comprei hoje</button>`;
    // Só a quantidade e o Comprei hoje
    var actions = html`<div class="i-actions">${qtySelector(x)}${iBought}</div>`;
    // Buscar de novo, os similares, o setor e o tirar desta lista (ou remover) são botões como os outros do app, dois por linha na largura
    // do cartão; o item sem preço tem só o setor e o tirar
    var remove = html`<button type="button" class="ghost big ic-btn rm" data-rm="${x.i}">${drawIcon(icons.MINUS)}${opened ? 'Tirar desta lista' : 'Tirar da lista'}</button>`;
    // O Avaliar (a estrela), com a IA ligada; o Tirar da lista fica sozinho na linha de baixo quando sobra
    var rate = iaOn() ? html`<button type="button" class="ghost big ic-btn i-rate only-ai" data-avaliar="${x.it.produto}">${ICO_STAR}Avaliar</button>` : '';
    var buttons = function(more){ return html`${departmentSelector(x)}<div class="i-buttons" data-choice-grid>${more}${needTodayButton(x.it)}${rate}${photoButton(x)}${ownDiscountButton(x)}${careButtons(x)}<button type="button" class="ghost big ic-btn" data-rename="${x.i}">${bIc('edit')}Mudar o nome</button><button type="button" class="ghost big ic-btn" data-more-of="${x.i}">${bIc('calendar')}Recado e quando</button><button type="button" class="ghost big ic-btn" data-other-day="${x.i}">${bIc('history')}Foi outro dia</button>${remove}</div>`; };
    var kIt = norm(x.it.produto);
    var actionsBlock = function(more){
      var kAc = kIt + '|acoes';
      return html`<details class="i-detail i-actions-detail" data-det="${kAc}" ?open=${live(!!(DET_OPEN[kAc]))}><summary>${
        IC_ACTIONS}Mais ações</summary><div
        class="i-size">${buttons(more)}${putRow(x.it)}</div></details>`;
    };
    if (!p.length){
      var searched = arr((D.relatorio || {}).sem_preco).map(norm).indexOf(norm(x.it.produto)) >= 0;
      var hated = onlyHated(x.it.produto), silent = didNotReply((D.relatorio || {}).sem_resposta), silentTxt = silent ? ' ' + silent : '';
      var searching = itSearching(x.it.produto), errorB = itError(x.it.produto), sug = ((D.relatorio || {}).sugestoes || {})[x.it.produto];
      return itemSides('wait', x, wide, html`<div class="i-head" ${attrs(closeRes(x, summarizedOne))}>${itemIcon(x.it.produto)}<p class="i-prod">${x.it.produto}${aloneChip(x.it)}</p>${photoItemHtml(x.it.produto)}</div>${
        x.r.txt ? html`<p class="rhythm${soon ? ' soon' : ''}">${x.r.txt}</p>` : ''}${
        allergyRow(x)}${freeRow(x.it.produto)}${genericRow(x)}${homeRow(x, opened)}${seasonRow(x.it.produto)}${lowRow(x)}${lastPaidRow(x)}${lovedBlock(x, [])}<div
        class="i-best"><span class="lbl">Sem preço</span>${
        // O quadro só com o aviso e a sugestão numa linha dela; embaixo, as ações retraídas
        errorB ? html`<span class="i-wait i-error" role="status">${errorB}</span>` : hated ? html`<span class="i-wait">Só achei ${hated}, que está nos odiados.</span>` : itNothing(x.it.produto) ? html`<span class="i-wait">${itNothing(x.it.produto)}</span>` : expiredOf(x.it.produto) ? html`<span class="i-wait">${expiredOf(x.it.produto)}: o encarte venceu.</span>` : searched ? html`<span class="i-wait">A última busca não achou.${silentTxt}</span>${sug ? html`<span class="i-tried">Quis dizer <button type="button" class="link fix-btn" data-de="${x.it.produto}" data-para="${sug}">${sug}</button>? Toque no nome para trocar.</span>` : ''}` : ''}</div
        >${
        usualRow(x.it.produto)}`, '', actions, html`${separateBlock(x)}${searchedBlock(x.it.produto, '')}${backRow(x)}${
      purchasesRow(x)}${refusedRow(x)}${
        actionsBlock(html`<button type="button" class="ghost big ic-btn i-search" data-findprice="${x.i}" aria-busy=${searching ? 'true' : nothing}>${drawIcon(icons.TAG)}${searching ? itSearchTxt(x.it.produto) : 'Achar o preço'}</button>`)}`);
    }
    var best = p[0], account = {}, mt = bestSize(x.it, x.r, p), dc = mt && mt.principal ? mt.dica : null;
    var es = choiceOf(x.it, p), measure = storeMeasure(x.it.produto);
    p.forEach(function(y){ account[G[y.id].cat] = (account[G[y.id].cat] || 0) + 1; });
    var where = D.categorias.filter(function(c){ return account[c.id]; }).map(function(c){ return plural(account[c.id], c.id); }).join(' e ');
    // O próximo mais barato da Melhor compra vai para dentro das Outras opções (que aparecem também só com ele)
    var nextRow = !es && dc && dc.prox ? html`<p class="i-loose num">O próximo mais barato: <b>${brl.format(dc.prox.porUn)}</b> por ${dc.un} · ${dc.prox.rot} por ${brl.format(dc.prox.total)} (${openLink(purchaseLink(dc.prox.id, dc.prox.obs || x.it.produto, dc.prox.link), 'i-txtlink', G[dc.prox.id].nome)}${watchedHtml(x.it.produto, dc.prox.id, ', ')})</p>` : '';
    var otherChips = p.length > 1 && !(dc && dc.comum && !es);
    var clearBtn = html`<button type="button" class="i-clear-price" data-limpar-preco="${x.i}" aria-label="Limpar preços de ${x.it.produto}" title="Limpar preços">${drawIcon(icons.X)}</button>`;
    return itemSides('', x, wide, html`<div class="i-head" ${attrs(closeRes(x, summarizedOne))}>${itemIcon(x.it.produto, G[best.id].cat)}<p class="i-prod">${x.it.produto}${aloneChip(x.it)}</p>${photoItemHtml(x.it.produto)}</div>${
      x.r.txt ? html`<p class="rhythm${soon ? ' soon' : ''}">${x.r.txt}</p>` : ''}${
      allergyRow(x)}${freeRow(x.it.produto)}${genericRow(x)}${homeRow(x, opened)}${seasonRow(x.it.produto)}${lowRow(x)}${lastPaidRow(x)}${lovedBlock(x, p)}${
      x.it.escolha && !es ? html`<p class="i-choice-note">Sua escolha (${G[x.it.escolha.rede] ? G[x.it.escolha.rede].nome : 'a loja'}) não veio na última busca. <button type="button" class="link" data-desescolher="${x.i}">Desfazer escolha</button></p>` : ''}${
      es ? choiceBox(x, es, p, dc, clearBtn)
        : html`<div class="i-best-wrap">${openLink(purchaseLink(best.id, best.obs || x.it.produto, best.link), 'i-best i-link', html`<span class="lbl">${best.parecido ? 'Parecido' : 'Mais barato'}</span><span class="via num${aboveCls(x, best.id)}">${brl.format(costOf(best, N))}${unitLine(x.it.produto, best, N, true)}</span><span class="i-store">${G[best.id].nome} <span class="chip">${G[best.id].singular}</span>${signHtml(best, ' ')}${best.desc ? html` <span class="chip seal">−${pctTxt(best.desc)}%</span>` : ''}${watchedHtml(x.it.produto, best.id)}</span>${linkArrow(purchaseLink(best.id, '', best.link))}`, cmpAttr(x.it.produto, best.obs || x.it.produto, G[best.id].nome, best.v, q0Of(x.it.produto), baseOf(x.it.produto)))}${notThisButton(x.it, best.id, '', best.obs, 'i-clear-price')}${clearBtn}</div>`}`, html`${yieldRow(takeOf(x.it, p).y)}${tierRow(takeOf(x.it, p))}${
      spoiledRow(x, mt)}${dc ? packOffer(takeOf(x.it, p), dc) : ''}${dc && dc.comum && !es ? html`<p class="i-loose num">O comum é <b>${brl.format(dc.comum)}</b> por ${dc.un}, em ${dc.n} opções.</p>` : ''}${
      otherChips || nextRow ? html`<details class="i-detail i-more" data-det="${kIt + '|outras'}" ?open=${live(!!(DET_OPEN[kIt + '|outras'] || CMP || wide && DET_OPEN[kIt + '|outras'] === undefined))}><summary>${drawIcon(icons.TAG, 'detail-ic')}<span class="d-name">Outras lojas</span>${hintTxt(otherPrices(p.slice(1), N))}</summary><div class="i-size">${nextRow}${!otherChips ? '' : html`<ul class="i-others num">${p.slice(1).map(function(y){ return html`<li class=${isChoice(x.it, y.id, null, y.obs) ? 'chosen' : nothing} ${attrs(cmpAttr(x.it.produto, y.obs || x.it.produto, G[y.id].nome, y.v, q0Of(x.it.produto), baseOf(x.it.produto)))}>${openLink(purchaseLink(y.id, y.obs || x.it.produto, y.link), 'i-chip', html`<span class="ic-n">${G[y.id].nome}</span><b class="num${aboveCls(x, y.id)}">${brl.format(costOf(y, N))}</b>${signHtml(y)}${measure ? html`<small>${measure}</small>` : ''}${y.online && y.carrinho ? html`<small>+ frete</small>` : y.online && y.frete ? html`<small>c/ frete</small>` : ''}${y.clube ? html`<small>clube</small>` : ''}${y.desc ? html`<small>−${pctTxt(y.desc)}%</small>` : ''}${watchedHtml(x.it.produto, y.id)}`)}${chooseButton(x.it, y.id, null, y.obs, G[y.id].nome + ' por ' + brl.format(costOf(y, N)))}</li>`; })}</ul>`}</div></details>` : ''}`, actions, html`${
      separateBlock(x)}${
      clubHint(p, best)}${
      purchaseDetails(x, p, dc, mt)}${
      historyBlock(x)}${
      similarBlock(x, p)}${
      searchedBlock(x.it.produto, 'Em ' + where + whenPrices(p), p.length)}${
      backRow(x)}${
      purchasesRow(x)}${refusedRow(x)}${
      actionsBlock(html`<button type="button" class="ghost big ic-btn i-search-again" data-buscapreco="${x.i}" aria-busy=${itSearching(x.it.produto) ? 'true' : nothing}>${drawIcon(icons.ROTATE_CW)}${itSearching(x.it.produto) ? itSearchTxt(x.it.produto) : 'Buscar de novo'}</button>${
        // Os similares (a mesma seção da loja) só vêm da busca direta; ligados, o mesmo lugar os esconde
        html`<button type="button" class="ghost big ic-btn i-yes" data-sim="${x.i}" aria-pressed="${!!x.it.similares}" aria-label="${x.it.similares ? 'Esconder os similares' : 'Buscar similares'}" ?disabled=${itSearching(x.it.produto)}>${x.it.similares ? drawIcon(icons.SQUARE_CHECK) : drawIcon(icons.SQUARE)}Similares</button>`}`)}${
      // o erro da busca deste item, só nele
      itError(x.it.produto) ? html`<p class="i-error" role="status">${itError(x.it.produto)}</p>` : ''}`);
  };
  var how = groupList(items), closeDay = ui.gruposLista || {};
  // No Nenhum, a lista num cartão só, Itens, que fecha como um grupo (nenhum:todos), e o Abrir tudo aparece
  var gs = how ? listGroups(items, how) : [{k:'todos', nome:'Itens', ic:'list', itens:items}];
  draw(chunks(gs.map(function(g){
    var id = (how || 'nenhum') + ':' + g.k, off = !!closeDay[id];
    // O grupo é um cartão com o título e os itens dele numa lista de dentro (.grp-items), separados pela linha fina
    return html`<li class="wish-grp${off ? ' is-closed' : ''}"><button type="button" class="grp-h" tabindex="-1" data-grupo="${id}" aria-expanded="${!off}"><span class="grp-ic">${icAg(g.ic)}</span><b>${g.nome}</b><span class="grp-n">${g.itens.length === 1 ? '1 item' : g.itens.length + ' itens'}</span></button>${
      off ? '' : asTable ? storeTableHtml(g.itens, function(k){ return RES_OPEN[k]; }, card) : html`<ul class="grp-items">${keyedRows(g.itens.map(function(x){ return keyedRow(norm(x.it.produto), card(x)); }))}</ul>`}</li>`;
  })), $('wish'));
  renderCmp();
  requestAnimationFrame(alignBestList);
}
export function alignBestList(){
  [].forEach.call(document.querySelectorAll('#wish .grp-items'), function(ul){
    var cards = [].slice.call(ul.querySelectorAll(':scope > .item'));
    cards.forEach(function(li){ var b = li.querySelector('.i-best'); if (b) b.style.minHeight = ''; });
    if (cards.length < 2) return;
    var rows = [];
    cards.forEach(function(li){
      var top = Math.round(li.getBoundingClientRect().top);
      var row = rows.filter(function(r){ return Math.abs(r.top - top) <= 6; })[0];
      if (!row){ row = {top: top, bests: []}; rows.push(row); }
      var b = li.querySelector('.i-best');
      if (b && !li.classList.contains('wait')) row.bests.push(b);
    });
    rows.forEach(function(row){
      if (row.bests.length < 2) return;
      var maxH = 0;
      row.bests.forEach(function(b){ maxH = Math.max(maxH, Math.ceil(b.getBoundingClientRect().height)); });
      if (maxH > 0) row.bests.forEach(function(b){ b.style.minHeight = maxH + 'px'; });
    });
  });
}
var alignListT;
window.addEventListener('resize', function(){ clearTimeout(alignListT); alignListT = setTimeout(alignBestList, 80); });
// ----- Minha lista › Agrupar por Nenhum (a ordem de sempre), Onde comprar (o setor de cada item, com mais de um setor ligado) e Loja (onde está o
// preço escolhido: a sua escolha, a melhor compra ou o mais barato; sem preço no fim). O título fecha o bloco (fechado, o escolhido ao lado); cada
// grupo fecha pelo nome; o aparelho lembra (ui.agrupar, ui.agruparFechado, ui.gruposLista).
var IC_AG = {
  layers: desenhoSvg(icons.LAYERS), aisles: desenhoSvg(icons.ARROW_UP_DOWN), list: desenhoSvg(icons.LIST),
  tag: desenhoSvg(icons.TAG), store: desenhoSvg(icons.STORE),
  clock: desenhoSvg(icons.CLOCK), globe: desenhoSvg(icons.GLOBE),
  grid: desenhoSvg(icons.LAYOUT_GRID),
  cards: desenhoSvg(icons.ROWS_2),
  ordenar: desenhoSvg(icons.ARROW_UP_DOWN)
};
export function icAg(k){ return drawIcon(IC_AG[k] || k); }  // Ou o desenho, direto (o do setor)
// Na primeira vez, o Filtros das Lojas e o Agrupar por da Reposição nascem fechados no celular e abertos no computador; depois, vale o que o aparelho
// lembra. O Agrupar por e o Ver como da lista nascem fechados, numa linha só, com o escolhido ao lado
export function closedTop(k){ return typeof ui[k] === 'boolean' ? ui[k] : !onComputer(); }
// de início, a que mais ajuda (a primeira); o Nenhum por último
function groupByOptions(){
  return (enabledDepartments().length > 1 ? [['setor', 'Onde comprar', 'tag']] : []).concat([['loja', 'Loja', 'store'], ['corredor', 'Corredor', 'aisles'], ['nenhum', 'Nenhum', 'list']]);
}
export function groupList(items){
  if (items.length < 2) return '';
  var v = ui.agrupar || '', ops = groupByOptions();
  var k = ops.some(function(o){ return o[0] === v; }) ? v : ops[0][0];
  return k === 'nenhum' ? '' : k;
}
export function listGroups(items, how){
  var by = {}, order = [];
  var put = function(k, name, ic, x){ if (!by[k]){ by[k] = {k:k, nome:name, ic:ic, itens:[]}; order.push(k); } by[k].itens.push(x); };
  items.forEach(function(x){
    if (how === 'corredor'){ var a = aisleOf(x.it.produto); put(a, aisleName(a), 'aisles', x); return; }
    if (how === 'setor'){ var s = departmentOf(x.it.produto); put(s || '_', s ? DEPARTMENTS[s] : 'Qualquer lugar', s ? IC_PICK[s] : 'globe', x); return; }
    var p = pricesOf(x.it.produto, priceTimes(x.it));
    if (!p.length){ put('_', 'Sem preço', 'clock', x); return; }
    var id = takeOf(x.it, p).y.id; put(id, (G[id] || {}).nome || id, 'store', x);
  });
  var departments = how === 'corredor' ? aisleOrder('') : Object.keys(DEPARTMENTS);
  return order.map(function(k){ return by[k]; }).sort(function(a, b){
    if ((a.k === '_') !== (b.k === '_')) return a.k === '_' ? 1 : -1;
    if (how !== 'loja') return departments.indexOf(a.k) - departments.indexOf(b.k);
    return (b.itens.length - a.itens.length) || a.nome.localeCompare(b.nome, 'pt-BR');
  });
}
function renderGroupBy(items){
  var el = $('list-grouping'), ok = items.length >= 1 && !(SELL && !SELL.rep);
  el.hidden = !ok; $('list-upper').hidden = !ok;  // O cartão do alto da lista (.upper-list) some junto
  if (!ok){ draw(nothing, el); return; }
  var ops = groupByOptions(), cur = groupList(items) || 'nenhum', shut = ui.agruparFechado !== false;
  var name = (ops.filter(function(o){ return o[0] === cur; })[0] || ops[0])[1];
  el.className = 'grouping' + (shut ? ' is-closed' : '');
  draw(html`<button type="button" class="grouping-l" id="list-grouping-l" tabindex="-1" data-agrupar-dobra aria-expanded="${!shut}">${icAg('layers')}<span>Agrupar por</span>${shut ? html`<span class="grouping-val"><i>· </i>${name}</span>` : ''}</button>${
    shut ? '' : html`<div class="seg grouping-seg" role="group" aria-labelledby="list-grouping-l" data-n="${ops.length}" style="--n:${ops.length}">${ops.map(function(o){
      return html`<button type="button" data-agrupar="${o[0]}" aria-pressed="${o[0] === cur}">${icAg(o[2])}<span>${o[1]}</span></button>`;
    })}</div>`}`, el);
}
var LIST_VIEWS = [['completa', 'Completa', 'cards'], ['resumida', 'Resumida', 'list'], ['lojas', 'Por loja', 'store']];
function renderViewAs(items, cur){
  var el = $('vis-list'), ok = items.length >= 2 && !(SELL && !SELL.rep);
  el.hidden = !ok;
  if (!ok){ draw(nothing, el); return; }
  var shut = ui.verFechado !== false, ops = LIST_VIEWS.filter(function(o){ return o[0] !== 'lojas' || onComputer(); }), name = ops.filter(function(o){ return o[0] === cur; })[0][1];
  el.className = 'grouping' + (shut ? ' is-closed' : '');
  draw(html`<button type="button" class="grouping-l" id="list-see-l" tabindex="-1" data-ver-dobra aria-expanded="${!shut}">${icAg('grid')}<span>Ver como</span>${shut ? html`<span class="grouping-val"><i>· </i>${name}</span>` : ''}</button>${
    shut ? '' : html`<div class="seg grouping-seg" role="group" aria-labelledby="list-see-l" data-n="${ops.length}" style="--n:${ops.length}">${ops.map(function(o){
      return html`<button type="button" data-vis="${o[0]}" aria-pressed="${o[0] === cur}">${icAg(o[2])}<span>${o[1]}</span></button>`;
    })}</div>`}`, el);
}
// ----- a lista resumida: o item, o preço escolhido (a sua escolha, a melhor compra ou o mais barato) e onde comprar -----
export var RES_OPEN = {};
export function setRESOPEN(v) { return (RES_OPEN = v); }
export function summaryPrice(x, p){
  var t = takeOf(x.it, p);
  return t.y && {id:t.y.id, v:t.v, onde:takeTxt(t), mais:nextTierTxt(t.y, t.n), y:t.es && t.es.sim ? null : t.y, emb:!!(t.es && (t.es.sim || t.es.emb))};
}
// o que a Reposição pôs na lista no dia, sem ninguém pedir
function aloneChip(it){ return it.origem === 'auto' ? html` <span class="chip">entrou sozinho</span>` : ''; }
// «Acaba hoje», por escrito: no celular, a cor sozinha não dizia nada
function soonTxt(x){ var d = x.r.dias; return d == null || d > 1 ? 'Acaba em ' + (d == null ? 'poucos' : d) + ' dias' : d === 1 ? 'Acaba amanhã' : d === 0 ? 'Acaba hoje' : 'Já deve ter acabado'; }
// os preços de mais de 7 dias: a faixa diz de quando são, e o Buscar procura os de hoje
function renderAge(n){
  var age = n ? pricesAge() : '';
  $('old-prices').hidden = !age; $('old-prices-t').textContent = age;
}
$('old-prices').addEventListener('click', function(){ $('fetch').click(); });
// «de R$ 18,90 a R$ 27,39», as outras lojas, sem abrir a linha
function otherPrices(p, n){
  var vs = p.map(function(y){ return costOf(y, n); }).sort(function(a, b){ return a - b; });
  return !vs.length ? '' : vs.length === 1 || vs[0] === vs[vs.length - 1] ? brl.format(vs[0]) : 'de ' + brl.format(vs[0]) + ' a ' + brl.format(vs[vs.length - 1]);
}
// embaixo do nome: a loja, de onde veio o preço, o dia dele e quando o item acaba
function whereRow(x, r, soon){
  return html`${noteRow(x.it)}<small class="i-at">${r.onde}${signHtml(r.y, ' · ')}${watchedHtml(x.it.produto, r.id, ' · ')}${soon ? html` · <b class="i-soon">${soonTxt(x)}</b>` : ''}${r.mais ? html` · <span class="num">${r.mais}</span>` : ''}</small>`;
}
// o recado de quem pôs («o da tampa azul»)
export function noteRow(it){ return it.recado ? html`<small class="i-note">${it.recado}</small>` : ''; }
function goneRow(x, soon){
  var gone = expiredOf(x.it.produto);
  return !gone && !soon ? '' : html`<small class="i-at">${gone ? html`${gone} · <small class="i-sign gone">Encarte vencido</small>` : ''}${gone && soon ? ' · ' : ''}${soon ? html`<b class="i-soon">${soonTxt(x)}</b>` : ''}</small>`;
}
function briefRow(x, p, soon){
  var r = summaryPrice(x, p), k = norm(x.it.produto);
  return html`<li class="item mini" data-k="${k}"><button type="button" class="i-mini" data-abrir="${k}" aria-expanded="false">${itemIcon(x.it.produto, p.length ? G[p[0].id].cat : null)}<span
    class="i-prod">${x.it.produto}${aloneChip(x.it)}${freeChip(freeOf(x.it.produto))}${homeOf(x.it.produto) ? html` <span class="chip seal">Tem em casa</span>` : ''}${writeOffChip(x)}${allergyChip(x.it.produto)}${r ? whereRow(x, r, soon) : goneRow(x, soon)}</span>${LOVED[x.it.produto] ? html`<span class="i-mini-loved" title="Vocês amam">${ICO_LOVED}</span>` : ''}${
    r ? html`<span class="i-mini-v num"><b class="num${aboveCls(x, r.emb ? '' : r.id)}">${brl.format(r.v)}</b></span>`
      : html`<span class="i-mini-v no"><b>${itSearching(x.it.produto) ? itSearchTxt(x.it.produto) : 'Sem preço'}</b></span>`}</button></li>`;
}
// ----- Selecionar, como no InventarIA, no ResolvIA e no GerencIA: Selecionar (ou segurar o dedo num item), marcar vários (ou Todos) e, de uma vez,
// Comprei hoje ou Alterar (onde comprar e, com as listas prontas, para qual lista), ou Tirar da lista; depois, o Desfazer. A seleção vale só para o
// que está na lista aberta; o Voltar do celular sai.
export var SELL = null, SELL_UNDO = null, SELL_AFTER = {}, SELL_TOGETHER = null, TOAST_MORE = [], PAID_DONE = null, SELL_INV = [], INV_BEFORE = [];
export function setSELLTOGETHER(v) { return (SELL_TOGETHER = v); }
export function setPAIDDONE(v) { return (PAID_DONE = v); }
export function setSELLINV(v) { return (SELL_INV = v); }
export function setINVBEFORE(v) { return (INV_BEFORE = v); }
// O que o Desfazer do aviso põe de volta: a lista, o histórico, as listas prontas e a Reposição como eram, ou só os campos pedidos
export function undoCopy(fields){ var o = {}; (fields || ['lista', 'historico', 'listas', 'reposicao']).forEach(function(k){ o[k] = state[k]; }); return JSON.stringify(o); }
export function keepForUndo(copy){ SELL_UNDO = copy || undoCopy(); }
export function setSELL(v) { return (SELL = v); }
export var CHECK = drawIcon(icons.CHECK);
export var IC_SEL = {
  comprei: drawIcon(icons.SHOPPING_BAG_CHECK),
  alterar: drawIcon(icons.PENCIL),
  apagar: drawIcon(icons.TRASH),
  salvar: drawIcon(icons.CHECK),
  todos: drawIcon(icons.LIST_CHECKS)
};
export function histSel(){ try { return !!(history.state && history.state.sell); } catch { return false; } }
function selRow(x){
  var k = norm(x.it.produto), on = !!SELL.sel[k], p = pricesOf(x.it.produto, priceTimes(x.it)), r = summaryPrice(x, p);
  return html`<li class="item mini sel${on ? ' on' : ''}" data-k="${k}"><button type="button" class="i-mini" data-selit="${k}" aria-pressed="${on}"><span
    class="sel-brand" aria-hidden="true">${CHECK}</span>${itemIcon(x.it.produto, p.length ? G[p[0].id].cat : null)}<span
    class="i-prod">${x.it.produto}${x.it.quanto || qtyOf(x.it) > 1 ? ' · ' + (x.it.quanto || qtyOf(x.it)) : ''}${freeChip(freeOf(x.it.produto))}${r ? whereRow(x, r) : ''}</span>${
    r ? html`<span class="i-mini-v num"><b>${brl.format(r.v)}</b></span>` : ''}</button></li>`;
}
// o Comprei hoje de um item, dos marcados no Selecionar e do Comprar agora: a compra de hoje, o comprado da lista pronta (lo; sem ela, como na
// Conversa, as listas prontas do item) e a Reposição, que recomeça de hoje (o InventarIA fica sabendo e a tela pergunta quanto dura). day: o do Foi
// outro dia; uma compra de antes da última só guarda o dia, como no servidor (purchase_record.py)
export function purchaseToday(its, lo, day){
  var today = day || todayISO();
  setREPCOMP(null);
  its.forEach(function(it){
    var latest = !arr(it.compras).some(function(d){ return d > today; });
    if (arr(it.compras).indexOf(today) < 0){
      it.compras = arr(it.compras).concat([today]).toSorted();
      noteTaken(it, today, it.escolha && (it.escolha.q || it.escolha.sim) ? 1 : qtyOf(it), chosenTimes(it));
      if (it.origem === 'auto') it.origem = undefined;
    }
    if (!latest) return;
    clearsWait(it);
    (Array.isArray(lo) ? lo.filter(function(l){ return l && asList(it, l.id); }) : lo !== undefined ? [lo] : listsOn() ? arr(it.listas).map(listObj) : []).forEach(function(l){
      if (l && arr(l.comprados).indexOf(norm(it.produto)) < 0) l.comprados = arr(l.comprados).concat([norm(it.produto)]);
    });
    restockBought(it.produto, takenOn(it, today), today);
  });
}
export function toastUndo(msg, more){
  // como ficou: o Desfazer desfaz só esta mudança (o que entrou depois dela, daqui ou de outro aparelho, fica)
  SELL_AFTER = {}; PAID_DONE = null; SELL_TOGETHER = null; SELL_INV = [];
  Object.keys(JSON.parse(SELL_UNDO || '{}')).forEach(function(k){ if (state[k] !== undefined) SELL_AFTER[k] = backup(state[k]); });
  // a compra de um item da Reposição diz quando ele volta, com o Mudar
  var back = COMES_BACK && COMES_BACK.id && restockOf(COMES_BACK.id), one = COMES_BACK && COMES_BACK.id; setREPSAID();
  if (back) showUndo(msg + '. Volta ' + restockWhenTxt(back).toLowerCase() + '.', [more, {rot:'Mudar', ic:bIc('clock'), faz:function(){ openRepeat(restockOf(one), back.item || back.nome); }}]);
  else showUndo(msg, more);
}
var ICON_UNDO = drawIcon(icons.UNDO_2, 'toast-ic');
export function showUndo(msg, more, noUndo){
  var t = $('toast');
  TOAST_MORE = [].concat(more || []).filter(Boolean);
  draw(keyed({}, html`<span class="toast-m">${msg}</span> <span class="toast-as">${
    TOAST_MORE.map(function(x, i){ return html`<button type="button" class="link toast-a" id="${i ? 'toast-also' : 'toast-more'}" data-toast="${i}">${x.ic}${x.rot}</button> `; })}${
    noUndo ? '' : html`<button type="button" class="link toast-a" id="sel-undo">${ICON_UNDO}Desfazer</button>`}</span>`), t);  // nasce de novo: o leitor de tela lê também o aviso igual ao de antes
  t.hidden = false; t.classList.add('with-action');
  clearTimeout(toastT); setToastT(setTimeout(function(){ t.hidden = true; t.classList.remove('with-action'); }, 7000));
}
// O aviso com o Desfazer do que não mora no config (o de cima devolve o config)
export function toastDoes(msg, labelText, does){
  showUndo(msg, {ic:ICON_UNDO, rot:labelText, faz:does}, true);
}
$('toast').addEventListener('click', function(e){
  var said = e.target.closest('[data-toast]'), more = said && TOAST_MORE[Number(said.dataset.toast)];
  if (more){
    TOAST_MORE = [];
    this.hidden = true; this.classList.remove('with-action'); clearTimeout(toastT);
    more.faz(); return;
  }
  if (!e.target.closest('#sel-undo') || !SELL_UNDO) return;
  var v = JSON.parse(SELL_UNDO); SELL_UNDO = null;
  Object.keys(v).forEach(function(k){ state[k] = state[k] === undefined ? v[k] : mergeThree(SELL_AFTER[k], v[k], backup(state[k]), k); });
  if (v.reposicao){ setREPCOMP(null); renderRestockBought(); }  // a pergunta de quanto dura era da compra desfeita
  if (SELL_TOGETHER){ SELL_TOGETHER(); SELL_TOGETHER = null; }  // O que ficou marcado no Comprar agora volta
  if (PAID_DONE){ undoPaid(PAID_DONE); PAID_DONE = null; }  // e o preço pago sai junto
  SELL_INV.forEach(repDesfazInventaria); SELL_INV = [];  // Lá também
  this.hidden = true; this.classList.remove('with-action');
  save('Desfeito'); everything();
});
/* =====: o Quanto pagou?, do aviso do Comprei hoje e do fim do Comprar agora. O preço vai à parte da lista (POST api/pago): entra no Histórico de
   preços do item e no Gasto por mês e por loja dos Gráficos. Sem conexão, fica neste aparelho (KEY_PAID) e vai quando ela volta, como as mudanças da
   lista. */
export var KEY_PAID = 'ofertas-bairro:pago-por-salvar';
export var IC_PAID = desenhoSvg(icons.BANKNOTE);
export function boughtTxt(n, day){ return (n === 1 ? '1 item comprado' : n + ' itens comprados') + (day && day !== todayISO() ? ' em ' + brDate(day) : ' hoje'); }
// «1.299,90», «12,5» e «12.50» → o número (0 sem um)
export function readBrl(t){
  t = String(t || '').replace(/[^\d.,]/g, '');
  if (t.indexOf(',') >= 0 || /^\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, '').replace(',', '.');
  var n = Math.round(Number(t) * 100) / 100;
  return n > 0 && n < 1000000 ? n : 0;
}
// o item inteiro: o preço e as outras lojas, a quantidade e o Comprei hoje, e o resto. Aberto na Resumida do computador, ocupa a linha toda, em dois lados
function itemSides(kind, x, wide, price, others, buy, rest){
  return html`<li class="item${kind ? ' ' + kind : ''}${wide ? ' is-wide' : ''}" data-k="${norm(x.it.produto)}">${wide ? html`<div class="i-side">${price}${others}</div><div class="i-side">${buy}${rest}</div>`
    : html`${price}${buy}${others}${rest}`}</li>`;
}
function closeRes(x, summarizedOne){
  return summarizedOne ? {'data-close':norm(x.it.produto), role:'button', tabindex:'0', 'aria-expanded':'true', title:'Resumir'} : null;
}
$('vis-list').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.hasAttribute('data-ver-dobra')){ ui.verFechado = ui.verFechado === false; saveUI(); renderList(); return; }
  ui.lista = b.dataset.vis; saveUI(); RES_OPEN = {}; renderList();
});
$('list-grouping').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.hasAttribute('data-agrupar-dobra')) ui.agruparFechado = ui.agruparFechado === false;
  else ui.agrupar = b.dataset.agrupar || '';
  saveUI(); renderList();
});
$('wish').addEventListener('click', function(e){
  var gh = e.target.closest('[data-grupo]');
  if (gh){ var f = ui.gruposLista || {}; if (f[gh.dataset.grupo]) delete f[gh.dataset.grupo]; else f[gh.dataset.grupo] = true; ui.gruposLista = f; saveUI(); renderList(); return; }
  var a = e.target.closest('[data-abrir]');
  if (a){ RES_OPEN[a.dataset.abrir] = true; renderList(); return; }
  // o nome do cartão aberto (na resumida) fecha; os botões e os links dele, não
  var f = e.target.closest('.i-head[data-close]');
  if (f && !e.target.closest('a, button')){ delete RES_OPEN[f.dataset.close]; renderList(); }
});
$('wish').addEventListener('error', function(e){
  var im = e.target;
  if (im && im.classList && im.classList.contains('i-photo')){
    RESTOCK_PHOTO_FAILED[im.dataset.foto] = true; paintLater(renderList);
  }
}, true);
$('wish').addEventListener('keydown', function(e){
  var f = e.target.closest && e.target.closest('.i-head[data-close]');
  if (f && (e.key === 'Enter' || e.key === ' ')){ e.preventDefault(); delete RES_OPEN[f.dataset.close]; renderList(); }
});
