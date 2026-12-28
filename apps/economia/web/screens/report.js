/* O Relatório. */
import { ICONE_APP } from "../components/nav.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { DADOS } from "../core/save.js";
import { CARTOES, estado, ui } from "../core/state.js";
import { corCss, salvarUI } from "../core/theme.js";
import { dataBR, hojeSP } from "../helpers/format.js";
import { svgSobre } from "./about.js";
import { GR, TUDO_ESCONDIDO, blocoGr, botaoOrdem, cartoesAMostrar, cartoesDaTela, icGr } from "./charts.js";
import { poe, semResposta } from "./fuel.js";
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
  if (GR.erro){ poe($('relCorpo'), semResposta(GR.erro, 'graficos')); return; }
  var n = arr(GR.itens).length, d = GR.em || hojeSP();
  var cab = '<header class="rel-cab"><span class="rel-ic">' + ICONE_APP + '</span><div><p class="rel-app">Econom<span>IA</span> <small>· compras</small></p>'
    + '<h2 class="rel-tit">Relatório</h2><p class="rel-meta">' + n + (n === 1 ? ' item' : ' itens') + ' na lista · ' + d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(0, 4) + '</p></div></header>';
  var nums = arr(GR.resumo).length ? '<div class="g-nums">' + GR.resumo.map(function(x){ return '<div class="fact g-num s-' + esc(x.sinal) + '"><span class="fact-ic" aria-hidden="true">' + icGr(x.ic) + '</span><span class="k">' + esc(x.nome) + '</span><b class="v">' + esc(x.valor) + '</b>' + (x.sub ? '<span class="s">' + esc(x.sub) + '</span>' : '') + '</div>'; }).join('') + '</div>' : '';
  var lista = it && n ? '<section class="panel" aria-labelledby="rel-h-itens"><div class="sec-head"><h2 id="rel-h-itens"><span class="h-ic" aria-hidden="true">' + icGr('lista') + '</span>Itens</h2></div><ul class="rel-lista">'
    + GR.itens.map(function(x){ return '<li><span>' + esc(x.produto) + '</span><span class="m">' + esc(x.loja || '—') + (x.visto ? '<small class="i-visto">visto em ' + dataBR(x.visto) + '</small>' : '') + '</span><b>' + (x.preco != null ? brl.format(x.preco) : 'sem preço') + '</b></li>'; }).join('') + '</ul></section>' : '';
  var marca = '<footer class="rel-marca"><span class="rel-raio" aria-hidden="true">' + svgSobre('zap') + '</span><b>Correr<span>IA</span> Code</b><small>desenvolvimento de softwares</small></footer>';
  var tem = cartoesDaTela('relatorio'), vao = cartoesAMostrar('relatorio', estado).filter(function(id){ return tem[id]; }).map(function(id){ return id === 'numeros' ? nums : id === 'itens' ? lista : tem[id]; })
    .concat(GR.blocos.filter(function(b){ return CARTOES.relatorio.indexOf(b.id) < 0; }));
  // no computador, os gráficos são dois por linha: o que sobra sozinho antes de um cartão da largura toda (ou no fim) ocupa a linha
  var lado = 0, corpo = vao.map(function(b, i){
    if (typeof b === 'string'){ lado = 0; return b; }
    lado++;
    return blocoGr(b, 'rel-', lado % 2 === 1 && (i === vao.length - 1 || typeof vao[i + 1] === 'string'));
  }).join('');
  var algum = Object.keys(tem).length;
  if (algum && !vao.length) poePdf('');  // Nem com todos os cartões escondidos (como no ResolvIA e no OdisseIA)
  poe($('relCorpo'), cab + corpo + (algum && !vao.length ? TUDO_ESCONDIDO : '') + marca + (algum ? botaoOrdem('relOrdem', 'relatorio') : ''));
}
// sem endereço, o botão desligado no lugar do link
function poePdf(href){
  var el = $('relPdf');
  if (!href === (el.tagName === 'A')){
    var n = document.createElement(href ? 'a' : 'button');
    n.className = el.className; n.id = el.id; n.innerHTML = el.innerHTML;
    if (href) n.setAttribute('download', ''); else { n.type = 'button'; n.disabled = true; }
    el.replaceWith(n); el = n;
  }
  if (href) el.href = href;
}
$('relFiltrosL').addEventListener('click', function(){ ui.relFiltrosFechado = !altoFechado('relFiltrosFechado'); salvarUI(); pintaRelatorio(); });
$('relItens').addEventListener('change', function(){ ui.relItens = this.checked; salvarUI(); pintaRelatorio(); });
