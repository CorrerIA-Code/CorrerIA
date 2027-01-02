/* Lista: os detalhes de um item. */
import { usualOf, usualTxt } from "../helpers/usual-store.js";
import { yieldTxt } from "../helpers/yield-price.js";
import { priceTimes } from "../helpers/how-much.js";
import { isRunningOut } from "../helpers/running-out.js";
import { shortWhen } from "../components/ai-usage.js";
import { onOpen } from "../components/title-icons.js";
import { $, arr, brl } from "../core/boot.js";
import { newChip } from "../core/navigation.js";
import { G } from "../core/state.js";
import { todayISO, norm } from "../helpers/format.js";
import { openLink, byCost, costOf, onlineDecision, isYes, shippingTxt, purchaseLink, linkArrow, similarTo, unitLine, signHtml, watchedHtml, hintTxt, rightOnes } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, asText, html, live } from "../shared/lit.js";
import { opensChat, sendsChat } from "./chat.js";
import { CMP, CMP_REG, baseOf, cmpAttr, enterCompare, cmpRow, renderCmp, q0Of, qtyOf, leaveCompare, timesOf } from "./compare.js";
import { consOf, repFromName, restockUpcoming } from "./restock.js";
import { aboveCls } from "./settings-extras.js";
import { CHAT } from "./speak.js";

export function choiceBox(x, es, p, dc, clearBtn){
  var N = timesOf(x.it, es), best = byCost(p, N)[0], bestTxt = brl.format(costOf(best, N)) + ' no ' + G[best.id].nome;
  var y = es.y, l = purchaseLink(y.id, y.obs || x.it.produto, y.link);
  var cheap = dc && dc.total < es.total - 0.004 && dc.porBase < costOf(best, N) / N ? ('A melhor compra é ' + dc.como + ' por ' + brl.format(dc.total) + ' no ' + G[dc.id].nome + '.')
    : y.id === best.id && !es.q ? 'É também o mais barato.' : 'O mais barato é ' + bestTxt + '.';
  if (es.sim) cheap = 'Similar no lugar do item. O item pedido sai ' + bestTxt + '.';
  var cmp = cmpAttr(x.it.produto, y.obs || es.emb || x.it.produto, G[y.id].nome, es.total, es.q || q0Of(x.it.produto), es.sim ? {unidade:(similarTo(x.it).filter(function(z){ return isYes(x.it, z); })[0] || {}).unidade} : baseOf(x.it.produto));
  return html`<div class="i-best-wrap">${openLink(l, 'i-best i-link', html`<span class="lbl">${es.sim ? 'Sua escolha · similar' : 'Sua escolha'}</span><span class="via num${aboveCls(x, es.sim || es.emb ? '' : y.id)}">${brl.format(costOf(y, N))}${unitLine(x.it.produto, y, N, !es.sim && !es.emb)}</span><span class="i-store">${es.emb ? asText(es.emb) + ' · ' : ''}${G[y.id].nome} <span class="chip">${G[y.id].singular}</span>${es.sim ? '' : signHtml(y, ' ')}${y.novo ? html` ${newChip(y.novo)}` : ''}${y.online ? html`<small>${shippingTxt(y, true)}</small>` : ''}${watchedHtml(x.it.produto, y.id)}</span>${linkArrow(l)}`, cmp)}${clearBtn || ''}</div><p
    class="i-choice-note num">${cheap} <button type="button" class="link" data-desescolher="${x.i}">Desfazer escolha</button></p>`;
}
export function whenPrices(p){
  var at = p.map(function(y){ return y.em || ''; }).filter(Boolean).sort();
  return at.length ? ' · preços de ' + shortWhen(at[at.length - 1]) : '';
}
// online ou na loja e os tamanhos: recolhidos, como o Comparar tamanhos; o dia a dia é a Melhor compra, acima
export var DET_OPEN = {};
// O menor preço de cada dia (o servidor guarda a cada busca,), num gráfico pequeno dentro do item, que fecha e abre como os outros
// blocos dele; fechado, o título diz o de hoje contra a média.
export var DAY_PRICES = {};
export function setDAYPRICES(v) { return (DAY_PRICES = v); }
/* A conta das baixas vem pronta do servidor (price_rhythm.py), só do item com três ou mais no histórico. O Dá para esperar é daqui (a compra e a Reposição
   mudam na tela): o que há em casa dura até a próxima baixa. */
export var WRITE_OFFS = {};
export function setLOWS(v) { return (WRITE_OFFS = v); }
// até quando dura o que há em casa: o Dura até do InventarIA ou a última compra mais o A cada (o _hasUntil do servidor)
function hasUntil(it){
  var r = repFromName(it.produto, consOf(it.produto)), c = r && r.origem === 'inventario' ? consOf(r.nome) : null, day = /^\d{4}-\d{2}-\d{2}$/;
  if (!r) return '';
  if (c && day.test(String(c.dura_ate || ''))) return c.dura_ate;
  var cs = arr(it.compras).filter(function(d){ return day.test(d) && d <= todayISO(); }).toSorted();
  return cs.length ? restockUpcoming(r, cs[cs.length - 1]) : '';
}
function writeOffOf(x){
  var b = WRITE_OFFS[norm(x.it.produto)];
  if (!b) return null;
  return {txt:b.txt, agora:!!b.agora, esperar:!b.agora && b.proxima > todayISO() && !isRunningOut(x.it, x.r) && hasUntil(x.it) >= b.proxima};
}
export function writeOffText(x){ var b = writeOffOf(x); return b && b.agora ? 'na baixa' : ''; }
export function lowRow(x){
  var b = writeOffOf(x);
  return b ? html`<p class="i-choice-note i-drop">${b.txt}${b.esperar ? html` <b>Dá para esperar.</b>` : ''}</p>` : '';
}
export function writeOffChip(x){
  var b = writeOffOf(x);
  return b && (b.agora || b.esperar) ? html` <span class="chip seal">${b.agora ? 'Na baixa' : 'Dá para esperar'}</span>` : '';
}
// no item sem preço: onde ele costuma sair mais barato
export function usualRow(product){ var u = usualOf(product); return u ? html`<p class="i-choice-note num">${usualTxt(u)}</p>` : ''; }
// embaixo do preço: «R$ 0,64 por lavagem, segundo a embalagem»
export function yieldRow(y){ return y && y.rende ? html`<p class="i-sub i-tier num">${yieldTxt(y.v, y.rende)}.</p>` : ''; }
function contraMedia(v, media){
  var pct = media ? Math.round((v - media) / media * 100) : 0;
  return pct === 0 ? 'na média' : Math.abs(pct) + '% ' + (pct < 0 ? 'abaixo' : 'acima') + ' da média';
}
export function historyBlock(x){
  var k = norm(x.it.produto), d = arr(DAY_PRICES[k]).filter(function(y){ return y && /^\d{4}-\d{2}-\d{2}$/.test(y[0]) && y[1] > 0; });
  if (d.length < 2) return '';
  var vs = d.map(function(y){ return y[1]; }), min = Math.min.apply(null, vs), max = Math.max.apply(null, vs);
  var media = Math.round(vs.reduce(function(a, b){ return a + b; }, 0) / vs.length * 100) / 100, last = d[d.length - 1];
  var iMin = vs.indexOf(min), iMax = vs.indexOf(max);
  // o tempo no eixo de baixo (os dias sem busca ficam no lugar deles), o preço no de lado, com folga em cima e embaixo
  var t0 = Date.parse(d[0][0]), t1 = Date.parse(last[0]), W = 300, H = 72, P = 6;
  var X = function(y){ return t1 > t0 ? P + (Date.parse(y[0]) - t0) / (t1 - t0) * (W - 2 * P) : W / 2; };
  var Y = function(v){ return max > min ? H - P - (v - min) / (max - min) * (H - 2 * P) : H / 2; };
  var pts = d.map(function(y){ return X(y).toFixed(1) + ',' + Y(y[1]).toFixed(1); }).join(' ');
  var dm = function(iso){ return iso.slice(8, 10) + '/' + iso.slice(5, 7); };
  var graph = html`<svg class="hist-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="O menor preço de cada dia: ${d.map(function(y){ return dm(y[0]) + ', ' + brl.format(y[1]); }).join('; ')}"><line
    class="hist-average" x1="${P}" x2="${W - P}" y1="${Y(media).toFixed(1)}" y2="${Y(media).toFixed(1)}"/><polyline
    class="hist-line" points="${pts}"/><circle
    class="hist-dot" cx="${X(last).toFixed(1)}" cy="${Y(last[1]).toFixed(1)}" r="3.5"/></svg>`;
  var usual = usualOf(x.it.produto);
  return html`<details class="i-detail i-hist" data-det="${k + '|hist'}" ?open=${live(!!(DET_OPEN[k + '|hist']))}><summary><svg
    class="detail-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TRENDING_UP)}</svg>Histórico${hintTxt(contraMedia(last[1], media))}</summary><div
    class="i-size">${graph}<p
    class="hist-dates num"><span>${dm(d[0][0])}</span><span>${dm(last[0])}</span></p><p
    class="i-sub num">${last[0] === todayISO() ? 'Hoje' : 'Em ' + dm(last[0])} <b>${brl.format(last[1])}</b>${last[2] ? ' (' + asText(last[2]) + ')' : ''} · média <b>${brl.format(media)}</b> em ${d.length} dias</p><p
    class="i-sub num">Menor <b>${brl.format(min)}</b> em ${dm(d[iMin][0])}${d[iMin][2] ? ' (' + asText(d[iMin][2]) + ')' : ''} · maior <b>${brl.format(max)}</b> em ${dm(d[iMax][0])}</p>${usual ? html`<p class="i-sub num">${usualTxt(usual)}</p>` : ''}</div
    ></details>`;
}
// «R$ 18,99, não compensa»: o online sem abrir a linha
function onlineHint(p, n){
  var right = byCost(rightOnes(p), n), net = right.filter(function(y){ return y.online; })[0], store = right.filter(function(y){ return !y.online; })[0];
  if (!net) return '';
  return brl.format(costOf(net, n)) + (!store ? ', só online' : costOf(net, n) < costOf(store, n) ? ', compensa' : ', não compensa');
}
// quem pôs o item, e quando: «Posto por Aurora na terça, pela Conversa»
export function putRow(it){
  var p = it.posto; if (!p || !p.em) return '';
  return html`<p class="i-sub i-put">Posto${p.por ? ' por ' + p.por : ''} ${shortWhen(p.em)}${p.via ? ', pela ' + p.via : ''}.</p>`;
}
export function purchaseDetails(x, p, dc, mt){
  var on = onlineDecision(x.r, p, dc, qtyOf(x.it));
  if (!on && !mt) return '';
  var k = norm(x.it.produto);
  var labelText = html`${on && mt ? 'Online e tamanhos' : on ? 'Online' : 'Tamanhos'}${hintTxt(on ? onlineHint(p, priceTimes(x.it)) : mt.n + (mt.n > 1 ? ' tamanhos' : ' tamanho'))}`;
  var ic = on && !mt ? html`<svg class="detail-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TRUCK)}</svg>`
    : html`<svg class="detail-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.COMPARE_SIZES)}</svg>`;
  return html`<details class="i-detail" data-det="${k}" ?open=${live(!!(DET_OPEN[k]))}><summary>${ic}${labelText}</summary>${on}${
    mt ? html`${mt.html}<div class="i-size"><p class="i-sub">${on ? 'Tamanhos (' + mt.n + '), ' : ''}do mais barato por ${mt.un} para o mais caro</p><ul class="size-list num">${mt.lista}</ul>${mt.mais}</div>` : ''}</details
    >${
    mt && mt.nFora ? html`<details class="i-detail i-outside" data-det="${k + '|fora'}" ?open=${live(!!(DET_OPEN[k + '|fora']))}><summary><svg class="detail-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.BAN)}</svg>Desconsiderados (${mt.nFora})</summary><div
      class="i-size"><p class="i-sub">${mt.foraTxt}</p><ul class="size-list num">${mt.fora}</ul>${mt.foraMais}</div></details>` : ''}`;
}
onOpen($('wish'), function(d, didOpen){ if (d.classList.contains('i-detail')) DET_OPEN[d.dataset.det] = didOpen; });
// Comparar: o toque numa opção marca ou desmarca (e não abre o link nem escolhe)
$('wish').addEventListener('click', function(e){
  if (!CMP) return;
  var el = e.target.closest && e.target.closest('[data-cmp]'); if (!el) return;
  e.preventDefault(); e.stopPropagation();
  var k = el.dataset.cmp;
  if (CMP.sel[k]) delete CMP.sel[k];
  else if (CMP_REG[k]) CMP.sel[k] = CMP_REG[k];
  renderCmp();
}, true);
$('cmpBtn').addEventListener('click', function(){ if (CMP) leaveCompare(); else enterCompare(); });
$('cmpCancel').addEventListener('click', function(){ leaveCompare(); });
$('cmpGo').addEventListener('click', function(){
  var ops = CMP ? Object.keys(CMP.sel).map(function(k){ return CMP.sel[k]; }) : [];
  if (ops.length < 2) return;
  var t = 'Compare e diga o que vale mais a pena comprar:\n' + ops.map(function(o, i){ return (i + 1) + '. ' + cmpRow(o); }).join('\n');
  leaveCompare(function(){ if (!CHAT.aberto) opensChat(); sendsChat(t, true); });
});
