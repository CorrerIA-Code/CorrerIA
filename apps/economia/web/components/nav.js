/* A barra lateral e a de baixo. */
import { toRestock } from "../screens/to-restock.js";
import { daysLeft } from "../helpers/running-out.js";
import { searchPrice } from "../api/search.js";
import { $, brl } from "../core/boot.js";
import { MORE_SIDE, VERSION, openMore, goTo } from "../core/navigation.js";
import { D, MORE_SCREENS, MODE, TITLES, state, writeLocal, readLocal, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { norm } from "../helpers/format.js";
import { validityError } from "../helpers/offers.js";
import { pricesOf, pace } from "../helpers/price-math.js";
import { foldTxt, hasAll } from "../screens/ai-memory.js";
import { marksClick, htmlBrands, followsBrands } from "../screens/brands.js";
import { RES_OPEN, groupList, listGroups, renderList, summaryPrice } from "../screens/list.js";
import { qtyOf } from "../screens/compare.js";
import { bought, currentList, inCurrentList } from "../screens/lists.js";
import { NOTHING_FOUND } from "../screens/offers.js";
import { willBuy } from "../screens/restock.js";
import { asksGenerics } from "../screens/settings-extras.js";
import { openSection } from "../screens/speak.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, doMerge, nothing, valorVivo } from "../shared/lit.js";
import { DLG, openDialog } from "./window.js";

// o ícone do app ao lado do nome (no alto e na barra lateral), como nos outros apps: o cupom fiscal do ícone
// do Home Assistant, na cor escolhida em Aparência
export var APP_ICON = html`<svg class="app-ic" viewBox="0 0 32 32" aria-hidden="true"><path d="M6 5h20v22.5l-2.5-2.2-2.5 2.2-2.5-2.2-2.5 2.2-2.5-2.2-2.5 2.2-2.5-2.2-2.5 2.2z" fill="var(--accent)"/><rect x="3" y="2.5" width="26" height="4" rx="2" fill="currentColor"/><path d="M9 10.5h7M9 13.5h5" stroke="var(--on-accent)" stroke-opacity=".5" stroke-width="1.6" stroke-linecap="round"/><path d="M20.5 10.5h2.5M19.5 13.5h3.5" stroke="var(--on-accent)" stroke-width="1.6" stroke-linecap="round"/><path d="M9 16.6h14" stroke="var(--on-accent)" stroke-opacity=".55" stroke-width="1" stroke-dasharray="1 1.3"/><text x="16" y="24.6" text-anchor="middle" font-family="Barlow Condensed, Arial Narrow, sans-serif" font-weight="700" font-size="10.5" fill="var(--on-accent)">%</text></svg>`;
// ----- barra lateral do computador: telas, Buscar ofertas e as ofertas por tipo de loja -----
export var SEARCHING = false;
export function setSEARCHING(v) { return (SEARCHING = v); }
var IC_SIDE = {fecha:desenhoSvg(icons.PANEL_LEFT_CLOSE),
  abre:desenhoSvg(icons.PANEL_LEFT_OPEN),
  lista:desenhoSvg(icons.CLOCK),
  roteiro:desenhoSvg(icons.ROUTE),
  ofertas:desenhoSvg(icons.TAG),
  reposicao:desenhoSvg(icons.REPEAT),  // o mesmo do Mais
  graficos:desenhoSvg(icons.CHART_COLUMN),  // os do Mais
  relatorio:desenhoSvg(icons.CLIPBOARD_LIST),
  mais:desenhoSvg(icons.ELLIPSIS),
  busca:desenhoSvg(icons.SEARCH)};
var SIDE_Q = '';
function applySideSearch(){
  var q = foldTxt(SIDE_Q), bs = $('side-items') ? $('side-items').children : [], n = 0;
  [].forEach.call(bs, function(b){ var outside = !!q && !hasAll(b.dataset.bt, q); b.hidden = outside; if (!outside) n++; });
  if ($('side-nothing')) $('side-nothing').hidden = n > 0;
  if ($('side-search-x')) $('side-search-x').hidden = !SIDE_Q;
}
// o que falta comprar na lista aberta, na ordem do Agora (o que acaba antes primeiro)
function itemsToBuy(){
  var opened = currentList();
  return state.lista.map(function(it, i){ return {it:it, i:i, r:pace(it)}; })
    .map(function(x){ x.fim = daysLeft(x.it, x.r); return x; })
    .filter(function(x){ return inCurrentList(x.it) && !bought(x.it, opened); })
    .sort(function(a, b){ return (a.fim == null ? 9999 : a.fim) - (b.fim == null ? 9999 : b.fim) || a.i - b.i; });
}
// o toque num item da barra lateral: o Agora, com o cartão e o grupo dele abertos, o item no meio da tela, piscando
export function goToItem(k){
  goTo('lista');
  var items = itemsToBuy(), x = items.filter(function(y){ return norm(y.it.produto) === k; })[0];
  if (!x) return;
  var how = groupList(items);
  if (!how && ui.gruposLista && ui.gruposLista['nenhum:todos']){ delete ui.gruposLista['nenhum:todos']; saveUI(); }
  if (how){
    var g = listGroups(items, how).filter(function(g){ return g.itens.indexOf(x) >= 0; })[0];
    if (g && ui.gruposLista && ui.gruposLista[how + ':' + g.k]){ delete ui.gruposLista[how + ':' + g.k]; saveUI(); }
  }
  RES_OPEN[k] = true; renderList();
  var li = document.querySelector('#wish li[data-k="' + (window.CSS && CSS.escape ? CSS.escape(k) : k) + '"]');
  if (!li) return;
  openSection(li);
  var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  li.scrollIntoView({block:'center', behavior:calm ? 'auto' : 'smooth'});
  highlight(li);
}
// a linha procurada pisca, uma de cada vez; a pintura seguinte apaga, porque a mesma linha pode já ser de outro item
var highlightTimer = 0;
export function clearHighlight(){
  clearTimeout(highlightTimer);
  Array.prototype.forEach.call(document.querySelectorAll('.found'), function(li){ li.classList.remove('found'); });
}
export function highlight(li){
  clearHighlight(); void li.offsetWidth; li.classList.add('found');
  highlightTimer = setTimeout(clearHighlight, 2600);
}
/* O botão ao lado do nome recolhe a barra para só os ícones das telas, e a tela ganha a largura; o aparelho lembra. O side-short do body só vale com
   a barra à vista */
var SHORT_SIDE = 'economia.ladoCurto', SHORT = readLocal(SHORT_SIDE) === true;
function dressSide(){ document.body.classList.toggle('side-short', SHORT); }
function foldsSide(){
  SHORT = !SHORT;
  writeLocal(SHORT_SIDE, SHORT);
  dressSide(); renderSide();
  window.dispatchEvent(new Event('resize'));  // as colunas e os gráficos na largura nova
}
dressSide();
export function renderSide(){
  var el = $('sidebar'); if (!el || !state || !D) return;
  var v = ui.view, svgL = function(k){ return html`<svg viewBox="0 0 24 24" aria-hidden="true">${IC_SIDE[k]}</svg>`; };
  // O data-caminho do new-tab.js: a Reposição na barra, antes do Mais, marcada quando aberta (e o Mais, não): os Gráficos e o Relatório também, como
  // no GerencIA
  var inBar = v === 'mais' && MORE_SIDE.indexOf(ui.maisTela) >= 0;
  var here = function(k){ return MORE_SIDE.indexOf(k) >= 0 ? v === 'mais' && ui.maisTela === k : v === k && !(k === 'mais' && inBar); };
  var link = function(k, extra){ return html`<button type="button" class="side-link" data-lado="${k}" data-caminho="/${k === 'lista' ? '' : k === 'reposicao' ? 'mais/reposicao' : k}" aria-current=${here(k) ? 'page' : nothing} title=${SHORT ? TITLES[k] || MORE_SCREENS[k] : nothing}>${svgL(k)}<span>${TITLES[k] || MORE_SCREENS[k]}</span>${extra || ''}</button>`; };
  var hint = SHORT ? 'Abrir o menu' : 'Recolher o menu';
  var h = doMerge(html`<div class="side-upper"><button type="button" class="side-brand brand-mark" data-lado="lista" tabindex="-1" aria-label="EconomIA: ir para o Agora" title="Agora">${APP_ICON}${SHORT ? '' : html`Econom<span>IA</span>`}</button><button
    type="button" class="side-fold" tabindex="-1" aria-label="${hint}" title="${hint}">${svgL(SHORT ? 'abre' : 'fecha')}</button></div><nav class="side-nav" aria-label="Telas">${
    link('lista')}${link('roteiro')}${link('ofertas')}${link('reposicao')}${link('graficos')}${link('relatorio')}${link('mais')}</nav>`);  // O Buscar ofertas vai para o alto
  var to = itemsToBuy();
  h = doMerge(h, html`<div class="side-h"><span>Para comprar</span><small>${to.length}</small></div>`,
    html`<div class="search-quick side-find"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SEARCH)}</svg><input type="search" id="side-search-in" class="field" placeholder="Procurar" aria-label="Procurar nos itens para comprar" autocomplete="off" enterkeyhint="search" .value=${valorVivo(SIDE_Q)}><button type="button" class="search-x" id="side-search-x" tabindex="-1" aria-label="Limpar a busca" ?hidden=${!SIDE_Q}><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg></button></div>`,
    html`<div class="side-items" id="side-items" data-results>${to.map(function(x){
      var p = pricesOf(x.it.produto, qtyOf(x.it)), k = norm(x.it.produto);  // O preço que a lista mostra (a sua escolha, o tamanho que compensa ou o mais barato)
      return html`<button type="button" class="side-item" data-resultado data-lado-item="${k}" data-bt="${foldTxt(x.it.produto)}" title="${x.it.produto}"><span class="sl-name">${x.it.produto}</span>${
        summaryPrice(x, p) ? html`<span class="sl-num">${brl.format(summaryPrice(x, p).v)}</span>` : ''}</button>`;
    })}</div><p class="search-nothing side-nothing" id="side-nothing" hidden>${to.length ? NOTHING_FOUND : 'A lista está vazia.'}</p>`);
  draw(doMerge(h, html`<apps-do-site></apps-do-site><p class="side-foot">EconomIA${VERSION ? ' ' + VERSION : ''}${MODE !== 'addon' ? ' · exemplo' : ''}</p>`), el);
  applySideSearch(); renderAccount();
}
// As linhas do Para repor e do Acabando no InventarIA que faltam pôr na lista. O servidor faz a mesma conta (o precisam_de_atencao da ferramenta
// agora do CorrerIA)
function needActionItems(){
  return toRestock().filter(function(x){ return !willBuy(x.nome); }).length;
}
export function renderAccount(){
  if (!state) return;
  var n = needActionItems(), txt = 'Agora: ' + n + (n > 1 ? ' itens precisam' : ' item precisa') + ' de atenção';
  [['#sidebar .side-nav [data-lado="lista"]', 'side-badge'], ['#views [data-view="lista"]', 'badge']].forEach(function(x){
    var b = document.querySelector(x[0]), c = b && b.querySelector('.' + x[1]); if (!b) return;
    if (!n){ if (c) c.remove(); b.removeAttribute('aria-label'); return; }
    b.setAttribute('aria-label', txt);
    if (!c){ c = document.createElement('span'); c.className = x[1]; b.appendChild(c); }
    c.title = txt; c.textContent = n > 99 ? '99+' : n;
  });
}
$('sidebar').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.classList.contains('side-fold')){ foldsSide(); return; }
  if (b.id === 'side-search-x'){ SIDE_Q = ''; $('side-search-in').value = ''; applySideSearch(); $('side-search-in').focus(); return; }
  if (b.dataset.ladoItem){ goToItem(b.dataset.ladoItem); return; }
  if (MORE_SIDE.indexOf(b.dataset.lado) >= 0){ openMore(b.dataset.lado); return; }
  if (b.dataset.lado){ goTo(b.dataset.lado); window.scrollTo(0, 0); }
});

$('sidebar').addEventListener('input', function(e){ if (e.target.id === 'side-search-in'){ SIDE_Q = e.target.value; applySideSearch(); } });
$('sidebar').addEventListener('keydown', function(e){ if (e.target.id === 'side-search-in' && e.key === 'Escape' && SIDE_Q){ e.preventDefault(); e.stopPropagation(); SIDE_Q = ''; e.target.value = ''; applySideSearch(); } });

// ----- busca na hora -----: antes, um buscaItem só (o segundo toque tirava o «Buscando» do primeiro) e o servidor recusava o segundo (ja_rodando).
// Agora cada item tem o seu estado (SEARCH_IT, do /api/busca: fila, buscando, pronto ou erro, com a mensagem): o servidor põe na fila o que não
// começa agora, o card diz «Na fila» ou «Buscando…», o preço chega no card dele (pelo nome, mesmo com a lista redesenhada) e o erro fica só nele. O
// toque no item que já está buscando só diz o andamento
export var searchT = null, SEARCH_IT = {}, SIMILAR = {}, SEARCHED_ONES = {};
export function setSEARCHED(v) { return (SEARCHED_ONES = v); }
export function setSIMILAR(v) { return (SIMILAR = v); }
export function setSearchT(v) { return (searchT = v); }
export function setSEARCHIT(v) { return (SEARCH_IT = v); }
export function itSearch(name){ var e = SEARCH_IT[norm(name)]; return e ? e.estado : ''; }
export function itSearching(name){ var s = itSearch(name); return s === 'fila' || s === 'buscando'; }
// Os sites já acharam e a IA procura no online («Buscando online…»): o que os sites acharam já aparece
export function itSearchTxt(name){ var e = SEARCH_IT[norm(name)]; return itSearch(name) === 'fila' ? 'Na fila' : e && e.msg === 'online' ? 'Buscando online…' : 'Buscando…'; }
export function itError(name){ var e = SEARCH_IT[norm(name)]; return e && e.estado === 'erro' ? validityError(e.msg || 'A busca falhou. Tente de novo.') : ''; }
export function itNothing(name){ var e = SEARCH_IT[norm(name)]; return e && e.estado === 'pronto' ? e.msg : ''; }
// O que veio pela busca mais solta (a loja escreve de outro jeito) é parecido. A frase do item saiu; o selo Parecido no preço diz o mesmo
/* O Buscar item de um item sem marca (o servidor decide: item_generico) abre a janela Escolher a marca. A busca vai na fila (a mesma do Buscar
   item); a janela acompanha sozinha. Cada produto numa linha, com a foto, a loja, o preço e o preço por litro ou quilo; os amados no alto (o
   coração, «Vocês amam»), os odiados no fim (cinza, «Vocês não gostam», e ainda dá para escolher). Tocar na linha troca o item da lista pelo produto
   (com o Desfazer); o coração e o polegar para baixo marcam no InventarIA, e o mesmo toque tira. */
export var BRANDS_DLG = null, TASTE_UNDO = null;
export function setTASTEUNDO(v) { return (TASTE_UNDO = v); }
export var ICO_LOVE = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.HEART)}</svg>`;
export var ICO_HATE = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.THUMBS_DOWN)}</svg>`;
export var ICO_NOTICE = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TRIANGLE_ALERT)}</svg>`;
export function searchItem(name){
  if (MODE !== 'addon' || !state.cep || itSearching(name)){ searchPrice(name); return; }
  // Buscar item abre direto o Escolher a marca (sem so_generico); Buscar preço chama searchPrice direto
  fetch('api/marcas', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({item:name})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || ''); return j; }); })
    .then(function(j){ openMarks(name, j); })
    .catch(function(){ searchPrice(name); });
}
// Com `troca` ({produto, receita}), a busca é a do genérico e quem sai da lista é o remédio de agora
export function openMarks(name, j, swap){
  BRANDS_DLG = {item:name, dado:j, q:'', t:null, troca:swap || null};
  openDialog(swap ? 'Escolher o genérico' : 'Escolher a marca', 'h-lista', htmlBrands(BRANDS_DLG), marksClick, true);
  DLG.marcas = BRANDS_DLG;
  DLG.aoFechar = function(){ if (BRANDS_DLG) clearTimeout(BRANDS_DLG.t); if (BRANDS_DLG && BRANDS_DLG.troca) asksGenerics(true); BRANDS_DLG = null; };
  followsBrands();
}
