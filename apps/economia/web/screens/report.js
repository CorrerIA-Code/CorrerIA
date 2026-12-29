/* O Relatório. */
import { ICONE_APP } from "../components/nav.js";
import { $, arr, brl } from "../core/boot.js";
import { DADOS } from "../core/save.js";
import { CARTOES, estado, ui } from "../core/state.js";
import { corCss, salvarUI } from "../core/theme.js";
import { dataBR, hojeSP } from "../helpers/format.js";
import { desenhar, html, pedacos } from "../shared/lit.js";
import { svgSobre } from "./about.js";
import { GR, TUDO_ESCONDIDO, blocoGr, botaoOrdem, cartoesAMostrar, cartoesDaTela, icGr } from "./charts.js";
import { semResposta } from "./fuel.js";
import { altoFechado } from "./list.js";

// o Relatório: o Baixar PDF (feito pelo servidor: o app do Home Assistant não imprime) e o Mostrar itens em cima; embaixo, o cartão do app, os
// números, os mesmos gráficos e, com o Mostrar itens (desligado de início; o aparelho guarda), a lista. Na Ordem dos cartões dele, sem os
// escondidos, com o botão no fim (o cabeçalho e a marca não mudam de lugar)
export function pintaRelatorio(){
  var it = !!ui.relItens;
  $('relItens').checked = it;
  var shut = altoFechado('relFiltrosFechado');
  $('relFiltros').classList.toggle('fechado', shut);
  $('relFiltrosL').setAttribute('aria-expanded', String(!shut));
  $('relFiltrosCorpo').hidden = shut;
  $('relFiltrosVal').hidden = !shut;
  $('relFiltrosVal').textContent = '· ' + (it ? 'Com os itens' : 'Sem os itens');
  var pdf = 'api/relatorio.pdf?itens=' + (it ? 1 : 0) + '&cor=' + encodeURIComponent(corCss('--accent')) + '&tinta=' + encodeURIComponent(corCss('--accent-ink'));  // A cheia e a da letra (a que se lê no papel)
  poePdf(DADOS.nao_abriu ? '' : pdf);  // Sem os dados, não há o que baixar (como o Exportar)
  if (!GR) return;
  if (GR.erro){ desenhar(semResposta(GR.erro, 'graficos'), $('relCorpo')); return; }
  var n = arr(GR.itens).length, d = GR.em || hojeSP();
  var cab = html`<header class="rel-cab"><span class="rel-ic">${ICONE_APP}</span><div><p class="rel-app">Econom<span>IA</span> <small>· compras</small></p><h2
    class="rel-tit">Relatório</h2><p class="rel-meta">${n}${n === 1 ? ' item' : ' itens'} na lista · ${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}</p></div></header>`;
  var nums = arr(GR.resumo).length ? html`<div class="g-nums">${GR.resumo.map(function(x){ return html`<div class="fact g-num s-${x.sinal}"><span class="fact-ic" aria-hidden="true">${icGr(x.ic)}</span><span class="k">${x.nome}</span><b class="v">${x.valor}</b>${x.sub ? html`<span class="s">${x.sub}</span>` : ''}</div>`; })}</div>` : '';
  var lista = it && n ? html`<section class="panel" aria-labelledby="rel-h-itens"><div class="sec-head"><h2 id="rel-h-itens"><span class="h-ic" aria-hidden="true">${icGr('lista')}</span>Itens</h2></div><ul class="rel-lista">${
    GR.itens.map(function(x){ return html`<li><span>${x.produto}</span><span class="m">${x.loja || '—'}${x.visto ? html`<small class="i-visto">visto em ${dataBR(x.visto)}</small>` : ''}</span><b>${x.preco != null ? brl.format(x.preco) : 'sem preço'}</b></li>`; })}</ul></section>` : '';
  var marca = html`<footer class="rel-marca"><span class="rel-raio" aria-hidden="true">${svgSobre('zap')}</span><b>Correr<span>IA</span> Code</b><small>desenvolvimento de softwares</small></footer>`;
  var tem = cartoesDaTela('relatorio'), vao = cartoesAMostrar('relatorio', estado).filter(function(id){ return tem[id]; }).map(function(id){ return id === 'numeros' ? nums : id === 'itens' ? lista : tem[id]; })
    .concat(GR.blocos.filter(function(b){ return CARTOES.relatorio.indexOf(b.id) < 0; }));
  // no computador, os gráficos são dois por linha: o que sobra sozinho antes de um cartão da largura toda (ou no fim) ocupa a linha
  var isBlock = function(b){ return !!b.id; }, lado = 0, corpo = pedacos(vao.map(function(b, i){
    if (!isBlock(b)){ lado = 0; return b; }
    lado++;
    return blocoGr(b, 'rel-', lado % 2 === 1 && (i === vao.length - 1 || !isBlock(vao[i + 1])));
  }));
  var algum = Object.keys(tem).length;
  if (algum && !vao.length) poePdf('');  // Nem com todos os cartões escondidos (como no ResolvIA e no OdisseIA)
  desenhar([cab, corpo, algum && !vao.length ? TUDO_ESCONDIDO : '', marca, algum ? botaoOrdem('relOrdem', 'relatorio') : ''], $('relCorpo'));
}
// sem endereço, o botão desligado no lugar do link
function poePdf(href){
  var el = $('relPdf');
  if (!href === (el.tagName === 'A')){
    var n = document.createElement(href ? 'a' : 'button');
    n.className = el.className; n.id = el.id; n.append(...el.childNodes);
    if (href) n.setAttribute('download', ''); else { n.type = 'button'; n.disabled = true; }
    el.replaceWith(n); el = n;
  }
  if (href) el.href = href;
}
$('relFiltrosL').addEventListener('click', function(){ ui.relFiltrosFechado = !altoFechado('relFiltrosFechado'); salvarUI(); pintaRelatorio(); });
$('relItens').addEventListener('change', function(){ ui.relItens = this.checked; salvarUI(); pintaRelatorio(); });
