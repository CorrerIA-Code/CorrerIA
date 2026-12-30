/* A barra lateral e a de baixo. */
import { buscaPreco } from "../api/search.js";
import { $, brl } from "../core/boot.js";
import { LADO_MAIS, VERSAO, abrirMais, irPara } from "../core/navigation.js";
import { D, MAIS_TELAS, MODO, TITULOS, estado, gravarLocal, lerLocal, ui } from "../core/state.js";
import { salvarUI } from "../core/theme.js";
import { norm } from "../helpers/format.js";
import { erroVale } from "../helpers/offers.js";
import { precosDe, ritmo } from "../helpers/price-math.js";
import { dobraTxt, temTudo } from "../screens/ai-memory.js";
import { cliqueMarcas, htmlMarcas, segueMarcas } from "../screens/brands.js";
import { RES_ABERTO, agruparLista, gruposLista, pintaLista, precoResumido } from "../screens/list.js";
import { comprado, listaAtual, naListaAtual } from "../screens/lists.js";
import { NADA_ACHADO } from "../screens/offers.js";
import { invAcabando, repNoAgoraLista, vaiComprar } from "../screens/restock.js";
import { pedeGenericos } from "../screens/settings-extras.js";
import { abreSecao } from "../screens/speak.js";
import * as icons from "../shared/icon-set.js";
import { desenhar, desenhoSvg, html, juntar, nothing, valorVivo } from "../shared/lit.js";
import { JN, abreJanela } from "./window.js";

// o ícone do app ao lado do nome (no alto e na barra lateral), como nos outros apps: o cupom fiscal do ícone
// do Home Assistant, na cor escolhida em Aparência
export var ICONE_APP = html`<svg class="app-ic" viewBox="0 0 32 32" aria-hidden="true"><path d="M6 5h20v22.5l-2.5-2.2-2.5 2.2-2.5-2.2-2.5 2.2-2.5-2.2-2.5 2.2-2.5-2.2-2.5 2.2z" fill="var(--accent)"/><rect x="3" y="2.5" width="26" height="4" rx="2" fill="currentColor"/><path d="M9 10.5h7M9 13.5h5" stroke="var(--on-accent)" stroke-opacity=".5" stroke-width="1.6" stroke-linecap="round"/><path d="M20.5 10.5h2.5M19.5 13.5h3.5" stroke="var(--on-accent)" stroke-width="1.6" stroke-linecap="round"/><path d="M9 16.6h14" stroke="var(--on-accent)" stroke-opacity=".55" stroke-width="1" stroke-dasharray="1 1.3"/><text x="16" y="24.6" text-anchor="middle" font-family="Barlow Condensed, Arial Narrow, sans-serif" font-weight="700" font-size="10.5" fill="var(--on-accent)">%</text></svg>`;
// ----- barra lateral do computador: telas, Buscar ofertas e as ofertas por tipo de loja -----
export var BUSCANDO = false;
export function setBUSCANDO(v) { return (BUSCANDO = v); }
var IC_LADO = {fecha:desenhoSvg(icons.PANEL_LEFT_CLOSE),
  abre:desenhoSvg(icons.PANEL_LEFT_OPEN),
  lista:desenhoSvg(icons.CLOCK),
  roteiro:desenhoSvg(icons.ROUTE),
  ofertas:desenhoSvg(icons.TAG),
  reposicao:desenhoSvg(icons.REPEAT),  // o mesmo do Mais
  graficos:desenhoSvg(icons.CHART_COLUMN),  // os do Mais
  relatorio:desenhoSvg(icons.CLIPBOARD_LIST),
  mais:desenhoSvg(icons.ELLIPSIS),
  busca:desenhoSvg(icons.SEARCH)};
var LADO_Q = '';
function aplicaBuscaLado(){
  var q = dobraTxt(LADO_Q), bs = $('ladoItens') ? $('ladoItens').children : [], n = 0;
  [].forEach.call(bs, function(b){ var fora = !!q && !temTudo(b.dataset.bt, q); b.hidden = fora; if (!fora) n++; });
  if ($('ladoNada')) $('ladoNada').hidden = n > 0;
  if ($('ladoBuscaX')) $('ladoBuscaX').hidden = !LADO_Q;
}
// o que falta comprar na lista aberta, na ordem do Agora (o que acaba antes primeiro)
function itensParaComprar(){
  var aberta = listaAtual();
  return estado.lista.map(function(it, i){ return {it:it, i:i, r:ritmo(it.compras)}; })
    .filter(function(x){ return naListaAtual(x.it) && !comprado(x.it, aberta); })
    .sort(function(a, b){ var x = a.r.dias == null ? 9999 : a.r.dias, y = b.r.dias == null ? 9999 : b.r.dias; return x - y || a.i - b.i; });
}
// o toque num item da barra lateral: o Agora, com o cartão e o grupo dele abertos, o item no meio da tela, piscando
export function irAoItem(k){
  irPara('lista');
  var itens = itensParaComprar(), x = itens.filter(function(y){ return norm(y.it.produto) === k; })[0];
  if (!x) return;
  var como = agruparLista(itens);
  if (!como && ui.gruposLista && ui.gruposLista['nenhum:todos']){ delete ui.gruposLista['nenhum:todos']; salvarUI(); }
  if (como){
    var g = gruposLista(itens, como).filter(function(g){ return g.itens.indexOf(x) >= 0; })[0];
    if (g && ui.gruposLista && ui.gruposLista[como + ':' + g.k]){ delete ui.gruposLista[como + ':' + g.k]; salvarUI(); }
  }
  RES_ABERTO[k] = true; pintaLista();
  var li = document.querySelector('#wish li[data-k="' + (window.CSS && CSS.escape ? CSS.escape(k) : k) + '"]');
  if (!li) return;
  abreSecao(li);
  var calmo = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  li.scrollIntoView({block:'center', behavior:calmo ? 'auto' : 'smooth'});
  highlight(li);
}
// a linha procurada pisca, uma de cada vez; a pintura seguinte apaga, porque a mesma linha pode já ser de outro item
var highlightTimer = 0;
export function clearHighlight(){
  clearTimeout(highlightTimer);
  Array.prototype.forEach.call(document.querySelectorAll('.achada'), function(li){ li.classList.remove('achada'); });
}
export function highlight(li){
  clearHighlight(); void li.offsetWidth; li.classList.add('achada');
  highlightTimer = setTimeout(clearHighlight, 2600);
}
/* O botão ao lado do nome recolhe a barra para só os ícones das telas, e a tela ganha a largura; o aparelho lembra. O lado-curto do body só vale com
   a barra à vista */
var LADO_CURTO = 'economia.ladoCurto', CURTO = lerLocal(LADO_CURTO) === true;
function vesteLado(){ document.body.classList.toggle('lado-curto', CURTO); }
function dobraLado(){
  CURTO = !CURTO;
  gravarLocal(LADO_CURTO, CURTO);
  vesteLado(); pintaLado();
  window.dispatchEvent(new Event('resize'));  // as colunas e os gráficos na largura nova
}
vesteLado();
export function pintaLado(){
  var el = $('lado'); if (!el || !estado || !D) return;
  var v = ui.view, svgL = function(k){ return html`<svg viewBox="0 0 24 24" aria-hidden="true">${IC_LADO[k]}</svg>`; };
  // O data-caminho do new-tab.js: a Reposição na barra, antes do Mais, marcada quando aberta (e o Mais, não): os Gráficos e o Relatório também, como
  // no GerencIA
  var naBarra = v === 'mais' && LADO_MAIS.indexOf(ui.maisTela) >= 0;
  var aqui = function(k){ return LADO_MAIS.indexOf(k) >= 0 ? v === 'mais' && ui.maisTela === k : v === k && !(k === 'mais' && naBarra); };
  var link = function(k, extra){ return html`<button type="button" class="side-link" data-lado="${k}" data-caminho="/${k === 'lista' ? '' : k === 'reposicao' ? 'mais/reposicao' : k}" aria-current=${aqui(k) ? 'page' : nothing} title=${CURTO ? TITULOS[k] || MAIS_TELAS[k] : nothing}>${svgL(k)}<span>${TITULOS[k] || MAIS_TELAS[k]}</span>${extra || ''}</button>`; };
  var dica = CURTO ? 'Abrir o menu' : 'Recolher o menu';
  var h = juntar(html`<div class="side-alto"><button type="button" class="side-brand marca" data-lado="lista" tabindex="-1" aria-label="EconomIA: ir para o Agora" title="Agora">${ICONE_APP}${CURTO ? '' : html`Econom<span>IA</span>`}</button><button
    type="button" class="side-dobra" tabindex="-1" aria-label="${dica}" title="${dica}">${svgL(CURTO ? 'abre' : 'fecha')}</button></div><nav class="side-nav" aria-label="Telas">${
    link('lista')}${link('roteiro')}${link('ofertas')}${link('reposicao')}${link('graficos')}${link('relatorio')}${link('mais')}</nav>`);  // O Buscar ofertas vai para o alto
  var para = itensParaComprar();
  h = juntar(h, html`<div class="side-h"><span>Para comprar</span><small>${para.length}</small></div>`,
    html`<div class="busca-rapida side-procurar"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SEARCH)}</svg><input type="search" id="ladoBuscaIn" class="field" placeholder="Procurar" aria-label="Procurar nos itens para comprar" autocomplete="off" enterkeyhint="search" .value=${valorVivo(LADO_Q)}><button type="button" class="busca-x" id="ladoBuscaX" tabindex="-1" aria-label="Limpar a busca" ?hidden=${!LADO_Q}><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg></button></div>`,
    html`<div class="side-lista" id="ladoItens" data-resultados>${para.map(function(x){
      var p = precosDe(x.it.produto), k = norm(x.it.produto);  // O preço que a lista mostra (a sua escolha, o tamanho que compensa ou o mais barato)
      return html`<button type="button" class="side-item" data-resultado data-lado-item="${k}" data-bt="${dobraTxt(x.it.produto)}" title="${x.it.produto}"><span class="sl-nome">${x.it.produto}</span>${
        p.length ? html`<span class="sl-num">${brl.format(precoResumido(x, p).v)}</span>` : ''}</button>`;
    })}</div><p class="busca-nada side-nada" id="ladoNada" hidden>${para.length ? NADA_ACHADO : 'A lista está vazia.'}</p>`);
  desenhar(juntar(h, html`<apps-do-site></apps-do-site><p class="side-foot">EconomIA${VERSAO ? ' ' + VERSAO : ''}${MODO !== 'addon' ? ' · exemplo' : ''}</p>`), el);
  aplicaBuscaLado(); pintaConta();
}
// As linhas do Para repor e do Acabando no InventarIA que faltam pôr na lista. O servidor faz a mesma conta (o precisam_de_atencao da ferramenta
// agora do CorrerIA)
function pedemAcao(){
  var vez = repNoAgoraLista();
  return vez.concat(invAcabando(vez)).filter(function(x){ return !vaiComprar(x.nome); }).length;
}
export function pintaConta(){
  if (!estado) return;
  var n = pedemAcao(), txt = 'Agora: ' + n + (n > 1 ? ' itens precisam' : ' item precisa') + ' de atenção';
  [['#lado .side-nav [data-lado="lista"]', 'side-badge'], ['#views [data-view="lista"]', 'badge']].forEach(function(x){
    var b = document.querySelector(x[0]), c = b && b.querySelector('.' + x[1]); if (!b) return;
    if (!n){ if (c) c.remove(); b.removeAttribute('aria-label'); return; }
    b.setAttribute('aria-label', txt);
    if (!c){ c = document.createElement('span'); c.className = x[1]; b.appendChild(c); }
    c.title = txt; c.textContent = n > 99 ? '99+' : n;
  });
}
$('lado').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.classList.contains('side-dobra')){ dobraLado(); return; }
  if (b.id === 'ladoBuscaX'){ LADO_Q = ''; $('ladoBuscaIn').value = ''; aplicaBuscaLado(); $('ladoBuscaIn').focus(); return; }
  if (b.dataset.ladoItem){ irAoItem(b.dataset.ladoItem); return; }
  if (LADO_MAIS.indexOf(b.dataset.lado) >= 0){ abrirMais(b.dataset.lado); return; }
  if (b.dataset.lado){ irPara(b.dataset.lado); window.scrollTo(0, 0); }
});

$('lado').addEventListener('input', function(e){ if (e.target.id === 'ladoBuscaIn'){ LADO_Q = e.target.value; aplicaBuscaLado(); } });
$('lado').addEventListener('keydown', function(e){ if (e.target.id === 'ladoBuscaIn' && e.key === 'Escape' && LADO_Q){ e.preventDefault(); e.stopPropagation(); LADO_Q = ''; e.target.value = ''; aplicaBuscaLado(); } });

// ----- busca na hora -----: antes, um buscaItem só (o segundo toque tirava o «Buscando» do primeiro) e o servidor recusava o segundo (ja_rodando).
// Agora cada item tem o seu estado (BUSCA_IT, do /api/busca: fila, buscando, pronto ou erro, com a mensagem): o servidor põe na fila o que não
// começa agora, o card diz «Na fila» ou «Buscando…», o preço chega no card dele (pelo nome, mesmo com a lista redesenhada) e o erro fica só nele. O
// toque no item que já está buscando só diz o andamento
export var buscaT = null, BUSCA_IT = {}, PARECIDOS = {}, PROCURADOS = {};
export function setPROCURADOS(v) { return (PROCURADOS = v); }
export function setPARECIDOS(v) { return (PARECIDOS = v); }
export function setBuscaT(v) { return (buscaT = v); }
export function setBUSCA_IT(v) { return (BUSCA_IT = v); }
export function itBusca(nome){ var e = BUSCA_IT[norm(nome)]; return e ? e.estado : ''; }
export function itBuscando(nome){ var s = itBusca(nome); return s === 'fila' || s === 'buscando'; }
// Os sites já acharam e a IA procura no online («Buscando online…»): o que os sites acharam já aparece
export function itBuscaTxt(nome){ var e = BUSCA_IT[norm(nome)]; return itBusca(nome) === 'fila' ? 'Na fila' : e && e.msg === 'online' ? 'Buscando online…' : 'Buscando…'; }
export function itErro(nome){ var e = BUSCA_IT[norm(nome)]; return e && e.estado === 'erro' ? erroVale(e.msg || 'A busca falhou. Tente de novo.') : ''; }
export function itNada(nome){ var e = BUSCA_IT[norm(nome)]; return e && e.estado === 'pronto' ? e.msg : ''; }
// O que veio pela busca mais solta (a loja escreve de outro jeito) é parecido. A frase do item saiu; o selo Parecido no preço diz o mesmo
/* O Buscar item de um item sem marca (o servidor decide: item_generico) abre a janela Escolher a marca. A busca vai na fila (a mesma do Buscar
   item); a janela acompanha sozinha. Cada produto numa linha, com a foto, a loja, o preço e o preço por litro ou quilo; os amados no alto (o
   coração, «Vocês amam»), os odiados no fim (cinza, «Vocês não gostam», e ainda dá para escolher). Tocar na linha troca o item da lista pelo produto
   (com o Desfazer); o coração e o polegar para baixo marcam no InventarIA, e o mesmo toque tira. */
export var MARCAS_JN = null, GOSTO_DESFAZ = null;
export function setGOSTO_DESFAZ(v) { return (GOSTO_DESFAZ = v); }
export var ICO_AMAR = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.HEART)}</svg>`;
export var ICO_ODIAR = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.THUMBS_DOWN)}</svg>`;
export var ICO_AVISO = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TRIANGLE_ALERT)}</svg>`;
export function buscarItem(nome){
  if (MODO !== 'addon' || !estado.cep || itBuscando(nome)){ buscaPreco(nome); return; }
  // Buscar item abre direto o Escolher a marca (sem so_generico); Buscar preço chama buscaPreco direto
  fetch('api/marcas', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({item:nome})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || ''); return j; }); })
    .then(function(j){ abreMarcas(nome, j); })
    .catch(function(){ buscaPreco(nome); });
}
// Com `troca` ({produto, receita}), a busca é a do genérico e quem sai da lista é o remédio de agora
export function abreMarcas(nome, j, troca){
  MARCAS_JN = {item:nome, dado:j, q:'', t:null, troca:troca || null};
  abreJanela(troca ? 'Escolher o genérico' : 'Escolher a marca', 'h-lista', htmlMarcas(MARCAS_JN), cliqueMarcas, true);
  JN.marcas = MARCAS_JN;
  JN.aoFechar = function(){ if (MARCAS_JN) clearTimeout(MARCAS_JN.t); if (MARCAS_JN && MARCAS_JN.troca) pedeGenericos(true); MARCAS_JN = null; };
  segueMarcas();
}
