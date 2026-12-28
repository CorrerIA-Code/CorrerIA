/* Lista: os detalhes de um item. */
import { toast } from "../api/server.js";
import { quandoCurto } from "../components/ai-usage.js";
import { aoAbrir } from "../components/title-icons.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { chipNovo } from "../core/navigation.js";
import { G } from "../core/state.js";
import { hojeSP, norm } from "../helpers/format.js";
import { abreLink, decisaoOnline, ehSim, freteTxt, linkCompra, setaLink, similaresDe, vistoHtml } from "../helpers/price-math.js";
import { abreChat, enviaChat } from "./chat.js";
import { CMP, CMP_REG, MAX_CMP, baseDe, cmpAttr, entraComparar, linhaCmp, pintaCmp, q0De, saiComparar, vezesDe } from "./compare.js";
import { consDe, repDoNome, repProxima } from "./restock.js";
import { acimaCls } from "./settings-extras.js";
import { CHAT } from "./speak.js";

export function caixaEscolha(x, es, best, dc, limpaBtn){
  var y = es.y, l = linkCompra(y.id, y.obs || x.it.produto, y.link);
  var barato = dc && dc.total < es.total - 0.004 && dc.porBase < best.v ? ('A melhor compra é ' + dc.como + ' por ' + brl.format(dc.total) + ' no ' + G[dc.id].nome + '.')
    : y.id === best.id && !es.q ? 'É também o mais barato.' : 'O mais barato é ' + brl.format(best.v) + ' no ' + G[best.id].nome + '.';
  if (es.sim) barato = 'Similar no lugar do item. O item pedido sai ' + brl.format(best.v) + ' no ' + G[best.id].nome + '.';
  var N = vezesDe(x.it, es);
  var cmp = cmpAttr(x.it.produto, y.obs || es.emb || x.it.produto, G[y.id].nome, es.total, es.q || q0De(x.it.produto), es.sim ? {unidade:(similaresDe(x.it).filter(function(z){ return ehSim(x.it, z); })[0] || {}).unidade} : baseDe(x.it.produto));
  return '<div class="i-best-wrap">' + abreLink(l, 'i-best i-link', '<span class="lbl">' + (es.sim ? 'Sua escolha · similar' : 'Sua escolha') + '</span><span class="por num' + acimaCls(x, es.sim || es.emb ? '' : y.id) + '">' + brl.format(es.total * N) + (N > 1 ? '<span class="un">' + N + ' × ' + brl.format(es.total) + '</span>' : '') + '</span><span class="i-store">' + (es.emb ? esc(es.emb) + ' · ' : '') + esc(G[y.id].nome) + ' <span class="chip">' + esc(G[y.id].singular) + '</span>' + (y.novo ? ' ' + chipNovo(y.novo) : '') + (y.online ? '<small>' + esc(freteTxt(y, true)) + '</small>' : '') + vistoHtml(x.it.produto, y.id) + '</span>' + setaLink(l), cmp) + (limpaBtn || '') + '</div>'
    + '<p class="i-esc-nota num">' + esc(barato) + ' <button type="button" class="link" data-desescolher="' + x.i + '">Desfazer escolha</button></p>';
}
export function quandoPrecos(p){
  var em = p.map(function(y){ return y.em || ''; }).filter(Boolean).sort();
  return em.length ? ' · preços de ' + quandoCurto(em[em.length - 1]) : '';
}
// online ou na loja e os tamanhos: recolhidos, como o Comparar tamanhos; o dia a dia é a Melhor compra, acima
export var DET_ABERTO = {};
// O menor preço de cada dia (o servidor guarda a cada busca, desde a 1.58.0), num gráfico pequeno dentro do item, que fecha e abre como os outros
// blocos dele; fechado, o título diz o de hoje contra a média.
export var PRECOS_DIA = {};
export function setPRECOS_DIA(v) { return (PRECOS_DIA = v); }
/* A conta das baixas vem pronta do servidor (baixas.py), só do item com três ou mais no histórico. O Dá para esperar é daqui (a compra e a Reposição
   mudam na tela): o que há em casa dura até a próxima baixa. */
export var BAIXAS = {};
export function setBAIXAS(v) { return (BAIXAS = v); }
// até quando dura o que há em casa: o Dura até do InventarIA ou a última compra mais o A cada (o _tem_ate do servidor)
function temAte(it){
  var r = repDoNome(it.produto, consDe(it.produto)), c = r && r.origem === 'inventario' ? consDe(r.nome) : null, dia = /^\d{4}-\d{2}-\d{2}$/;
  if (!r) return '';
  if (c && dia.test(String(c.dura_ate || ''))) return c.dura_ate;
  var cs = arr(it.compras).filter(function(d){ return dia.test(d) && d <= hojeSP(); }).toSorted();
  return cs.length ? repProxima(r, cs[cs.length - 1]) : '';
}
function baixaDe(x){
  var b = BAIXAS[norm(x.it.produto)];
  if (!b) return null;
  return {txt:b.txt, agora:!!b.agora, esperar:!b.agora && b.proxima > hojeSP() && !(x.r.dias != null && x.r.dias <= 3) && temAte(x.it) >= b.proxima};
}
export function linhaBaixa(x){
  var b = baixaDe(x);
  return b ? '<p class="i-esc-nota i-baixa">' + esc(b.txt) + (b.esperar ? ' <b>Dá para esperar.</b>' : '') + '</p>' : '';
}
export function chipBaixa(x){
  var b = baixaDe(x);
  return b && (b.agora || b.esperar) ? ' <span class="chip selo">' + (b.agora ? 'Na baixa' : 'Dá para esperar') + '</span>' : '';
}
function contraMedia(v, media){
  var pct = media ? Math.round((v - media) / media * 100) : 0;
  return pct === 0 ? 'na média' : Math.abs(pct) + '% ' + (pct < 0 ? 'abaixo' : 'acima') + ' da média';
}
export function blocoHistorico(x){
  var k = norm(x.it.produto), d = arr(PRECOS_DIA[k]).filter(function(y){ return y && /^\d{4}-\d{2}-\d{2}$/.test(y[0]) && y[1] > 0; });
  if (d.length < 2) return '';
  var vs = d.map(function(y){ return y[1]; }), min = Math.min.apply(null, vs), max = Math.max.apply(null, vs);
  var media = Math.round(vs.reduce(function(a, b){ return a + b; }, 0) / vs.length * 100) / 100, ult = d[d.length - 1];
  var iMin = vs.indexOf(min), iMax = vs.indexOf(max);
  // o tempo no eixo de baixo (os dias sem busca ficam no lugar deles), o preço no de lado, com folga em cima e embaixo
  var t0 = Date.parse(d[0][0]), t1 = Date.parse(ult[0]), W = 300, H = 72, P = 6;
  var X = function(y){ return t1 > t0 ? P + (Date.parse(y[0]) - t0) / (t1 - t0) * (W - 2 * P) : W / 2; };
  var Y = function(v){ return max > min ? H - P - (v - min) / (max - min) * (H - 2 * P) : H / 2; };
  var pts = d.map(function(y){ return X(y).toFixed(1) + ',' + Y(y[1]).toFixed(1); }).join(' ');
  var dm = function(iso){ return iso.slice(8, 10) + '/' + iso.slice(5, 7); };
  var graf = '<svg class="hist-graf" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" role="img" aria-label="O menor preço de cada dia, de ' + dm(d[0][0]) + ' a ' + dm(ult[0]) + '">'
    + '<line class="hist-media" x1="' + P + '" x2="' + (W - P) + '" y1="' + Y(media).toFixed(1) + '" y2="' + Y(media).toFixed(1) + '"/>'
    + '<polyline class="hist-linha" points="' + pts + '"/>'
    + '<circle class="hist-ponto" cx="' + X(ult).toFixed(1) + '" cy="' + Y(ult[1]).toFixed(1) + '" r="3.5"/></svg>';
  return '<details class="i-det i-hist" data-det="' + esc(k + '|hist') + '"' + (DET_ABERTO[k + '|hist'] ? ' open' : '') + '><summary>'
    + '<svg class="det-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/></svg>Histórico de preços · ' + esc(contraMedia(ult[1], media)) + '</summary>'
    + '<div class="i-tam">' + graf
    + '<p class="hist-datas num"><span>' + dm(d[0][0]) + '</span><span>' + dm(ult[0]) + '</span></p>'
    + '<p class="i-sub num">' + (ult[0] === hojeSP() ? 'Hoje' : 'Em ' + dm(ult[0])) + ' <b>' + brl.format(ult[1]) + '</b>' + (ult[2] ? ' (' + esc(ult[2]) + ')' : '') + ' · média <b>' + brl.format(media) + '</b> em ' + d.length + ' dias</p>'
    + '<p class="i-sub num">Menor <b>' + brl.format(min) + '</b> em ' + dm(d[iMin][0]) + (d[iMin][2] ? ' (' + esc(d[iMin][2]) + ')' : '') + ' · maior <b>' + brl.format(max) + '</b> em ' + dm(d[iMax][0]) + '</p>'
    + '</div></details>';
}
export function detalhesCompra(x, p, dc, mt){
  var on = decisaoOnline(x.r, p, dc);
  if (!on && !mt) return '';
  var k = norm(x.it.produto);
  var rot = on && mt ? 'Online e tamanhos' : on ? 'Online ou na loja' : 'Comparar tamanhos (' + mt.n + ')';
  var ic = on && !mt ? '<svg class="det-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7h11v9H3zM14 10h4l3 3v3h-7z"/><circle cx="7" cy="18" r="1.6"/><circle cx="17.5" cy="18" r="1.6"/></svg>'
    : '<svg class="det-ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="12" width="7" height="8" rx="1.2"/><rect x="13" y="5" width="8" height="15" rx="1.2"/><path d="M5.5 15h2M15.5 9h3"/></svg>';
  return '<details class="i-det" data-det="' + esc(k) + '"' + (DET_ABERTO[k] ? ' open' : '') + '><summary>' + ic + rot + '</summary>' + on
    + (mt ? mt.html + '<div class="i-tam"><p class="i-sub">' + (on ? 'Tamanhos (' + mt.n + '), ' : '') + 'do mais barato por ' + esc(mt.un) + ' para o mais caro</p><ul class="tam-list num">' + mt.lista + '</ul></div>' : '')
    + '</details>'
    + (mt && mt.nFora ? '<details class="i-det i-fora" data-det="' + esc(k + '|fora') + '"' + (DET_ABERTO[k + '|fora'] ? ' open' : '') + '><summary><svg class="det-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M5.6 5.6l12.8 12.8"/></svg>Desconsiderados (' + mt.nFora + ')</summary>'
      + '<div class="i-tam"><p class="i-sub">' + esc(mt.foraTxt) + '</p><ul class="tam-list num">' + mt.fora + '</ul></div></details>' : '');
}
aoAbrir($('wish'), function(d, abriu){ if (d.classList.contains('i-det')) DET_ABERTO[d.dataset.det] = abriu; });
// Comparar: o toque numa opção marca ou desmarca (e não abre o link nem escolhe)
$('wish').addEventListener('click', function(e){
  if (!CMP) return;
  var el = e.target.closest && e.target.closest('[data-cmp]'); if (!el) return;
  e.preventDefault(); e.stopPropagation();
  var k = el.dataset.cmp;
  if (CMP.sel[k]) delete CMP.sel[k];
  else if (Object.keys(CMP.sel).length >= MAX_CMP){ toast('No máximo ' + MAX_CMP + ' opções'); return; }
  else if (CMP_REG[k]) CMP.sel[k] = CMP_REG[k];
  pintaCmp();
}, true);
$('cmpBtn').addEventListener('click', function(){ if (CMP) saiComparar(); else entraComparar(); });
$('cmpCancel').addEventListener('click', function(){ saiComparar(); });
$('cmpGo').addEventListener('click', function(){
  var ops = CMP ? Object.keys(CMP.sel).map(function(k){ return CMP.sel[k]; }) : [];
  if (ops.length < 2) return;
  var t = 'Compare e diga o que vale mais a pena comprar:\n' + ops.map(function(o, i){ return (i + 1) + '. ' + linhaCmp(o); }).join('\n');
  saiComparar(function(){ if (!CHAT.aberto) abreChat(); enviaChat(t, true); });
});
