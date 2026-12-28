/* Os Gráficos. */
import { copia, erroMsg, toast } from "../api/server.js";
import { aplicaDobras } from "../components/folds.js";
import { JN, abreJanela, corpoJanela } from "../components/window.js";
import { $, arr, esc } from "../core/boot.js";
import { gravadoFora } from "../core/save.js";
import { CARTOES, KEY, MODO, PAGINA, estado, gravarLocal, ui } from "../core/state.js";
import { hojeSP } from "../helpers/format.js";
import { cartoesGraf, moverGrafico, ordemGraficos } from "../shared/card-order.js";
import { aoPegarAlca, levarLinha, linhasIrmas } from "../shared/drag-rows.js";
import { carregaBackups, carregaVersoes } from "./backups.js";
import { carregaComb, poe, respostaJson, semResposta, semRespostaTxt, setCOMB_ERRO } from "./fuel.js";
import { INTEG, carregaShopee, cotasGraficoHtml } from "./integrations.js";
import { pintaRelatorio } from "./report.js";
import { carregaDiretas } from "./settings-options.js";

// Mais › Gráficos e Mais › Relatório. O servidor faz as contas e o desenho (graficos.py: a tela, o PDF e a ferramenta indicadores do CorrerIA saem
// das mesmas funções) e manda o SVG pronto. Abrir de novo não pisca: o que está à vista fica, apagado depois de 150 ms (aria-busy), até chegar o
// novo; o «Carregando» só aparece na primeira vez.
export var GR = null, GR_LENDO = false, GR_T = null;
var IC_GR = {cesta:'<path d="M5 8h14l-1.2 12H6.2z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>', seta:'<path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
  porco:'<path d="M19 9c1.5.5 2 2 2 3.5h-2a7 7 0 0 1-2.5 3.5V19h-3v-2h-3v2h-3v-3A6 6 0 0 1 5 9a6 6 0 0 1 6-3h3l3-2v3.5z"/>',
  repor:'<path d="M17 2l4 4-4 4"/><path d="M3 11V9a3 3 0 0 1 3-3h15"/><path d="M7 22l-4-4 4-4"/><path d="M21 13v2a3 3 0 0 1-3 3H3"/>',
  subindo:'<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M19 9l-5 5-4-4-3 3"/>',
  bomba:'<path d="M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16M3 21h12M6 8h6"/><path d="M14 11h2a2 2 0 0 1 2 2v3a1.5 1.5 0 0 0 3 0V9l-3-3"/>',
  lista:'<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01"/>',
  resumo:'<path d="M21 12c.55 0 1-.45.95-1A10 10 0 0 0 13 2.05c-.55-.05-1 .4-1 .95v8a1 1 0 0 0 1 1z"/><path d="M21.21 15.89A10 10 0 1 1 8 2.83"/>'};
export function icGr(k){ return '<svg viewBox="0 0 24 24" aria-hidden="true">' + (IC_GR[k] || IC_GR.lista) + '</svg>'; }
export function carregaGraficos(){
  if (MODO !== 'addon'){ GR = GR || {em:hojeSP(), resumo:[], blocos:[], itens:[]}; pintaGraficos(); return; }
  clearTimeout(GR_T);
  GR_LENDO = true; pintaLendo();
  if (!INTEG && MODO === 'addon') carregaShopee(false);
  var l = largGr();
  fetch('api/graficos' + (l[0] ? '?larg=' + l[0] + (l[1] ? '&cheia=' + l[1] : '') : ''), {cache:'no-store'}).then(respostaJson)
    .then(function(j){ GR = j; }).catch(function(e){ GR = GR && !GR.erro ? GR : {erro:semRespostaTxt(e), resumo:[], blocos:[], itens:[]}; })
    .then(function(){ GR_LENDO = false; pintaGraficos(); if (GR.erro) GR_T = setTimeout(tentaGraficos, 5000); });
}
// O servidor desenha na largura do cartão (sem os 18 px de cada lado e a borda), com a letra de 12 px: [a do cartão, a do que sobra sozinho em
// linhas de dois]. No computador, conta com a barra de rolagem, que aparece quando os gráficos chegam; e uma diferença de até 9 px não pede tudo de
// novo
var GR_LARG = [0, 0], GR_RZ = null;
function naGraficos(){ return ui.view === 'mais' && /^(graficos|relatorio)$/.test(ui.maisTela); }
function largGr(){
  var el = $(ui.maisTela === 'relatorio' ? 'relCorpo' : 'grCorpo'), w = el.clientWidth, dois = getComputedStyle(el).display === 'grid';
  if (!w) return GR_LARG;
  if (dois && innerWidth === document.documentElement.clientWidth) w -= 16;
  var l = dois ? [Math.floor((w - 18) / 2) - 38, w - 38] : [w - 38, 0];
  if (Math.abs(l[0] - GR_LARG[0]) > 9 || !l[1] !== !GR_LARG[1]) GR_LARG = l;
  return GR_LARG;
}
window.addEventListener('resize', function(){
  clearTimeout(GR_RZ);
  GR_RZ = setTimeout(function(){ var l = GR_LARG; if (naGraficos() && GR && !GR.erro && largGr() !== l) carregaGraficos(); }, 200);
});
// A frase da família, o botão embaixo e, com a conexão de volta, os Gráficos e o Relatório carregam sozinhos
function tentaGraficos(){ if (GR && GR.erro && !GR_LENDO && naGraficos()) carregaGraficos(); }
window.addEventListener('online', tentaGraficos);
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('[data-tenta]'); if (!b) return;
  var q = b.dataset.tenta;
  if (q === 'graficos'){ GR = null; carregaGraficos(); } else if (q === 'diretas') carregaDiretas(); else if (q === 'integ') carregaShopee(true);
  else if (q === 'backups') carregaBackups(); else if (q === 'versoes') carregaVersoes(); else { setCOMB_ERRO(''); carregaComb(false); }
});
function pintaLendo(){
  ['grCorpo', 'relCorpo'].forEach(function(id){
    var el = $(id);
    el.classList.toggle('lendo', GR_LENDO && !!GR);
    if (GR_LENDO) el.setAttribute('aria-busy', 'true'); else el.removeAttribute('aria-busy');
    if (GR_LENDO && !GR) el.innerHTML = '<p class="hint g-esperando">Carregando…</p>';
  });
}
export function blocoGr(b, pre, so){  // so: o que sobra sozinho na última linha de dois (na largura toda, com o desenho dela)
  var id = pre + esc(b.id);
  var leg = arr(b.legenda).length ? '<ul class="g-leg">' + b.legenda.map(function(l){ return '<li><i class="c-' + esc(l[0]) + '"></i>' + esc(l[1]) + '</li>'; }).join('') + '</ul>' : '';
  var sinal = !b.vazio && (b.sinal === 'ruim' || b.sinal === 'bom') ? '<span class="g-sinal s-' + b.sinal + '">' + (b.sinal === 'ruim' ? 'Atenção' : 'Bom') + '</span>' : '';
  return '<section class="panel g-bloco' + (so ? ' so' : '') + '" data-g="' + esc(b.id) + '" aria-labelledby="' + id + '"><div class="sec-head"><h2 id="' + id + '"><span class="h-ic" aria-hidden="true">' + icGr(b.ic) + '</span>' + esc(b.titulo) + '</h2>' + sinal + '</div>'
    + (b.texto ? '<p class="g-frase s-' + esc(b.sinal) + '">' + esc(b.texto) + '</p>' : '')
    + (b.vazio ? '<p class="g-vazio">' + esc(b.vazio) + '</p>' : '<div class="g-desenho">' + (so && b.svg_cheia || b.svg) + '</div>' + leg)
    + '<p class="sec-meta g-nota">' + esc(b.nota) + '</p></section>';
}
export function pintaGraficos(){
  pintaLendo();
  if (!GR) return;
  // Na Ordem dos cartões, sem os escondidos; no fim, o botão dela
  var vistos = blocosGr(), mostra = cartoesAMostrar('graficos', estado).filter(function(id){ return vistos[id]; }).map(function(id){ return vistos[id]; })
    .concat(GR.blocos.filter(function(b){ return CARTOES.graficos.indexOf(b.id) < 0; }));
  var cotas = cotasGraficoHtml(), n = mostra.length + (cotas ? 1 : 0), so = n % 2 ? n - 1 : -1;
  poe($('grCorpo'), (GR.erro ? semResposta(GR.erro, 'graficos')
    : !GR.blocos.length ? '<p class="hint">Os gráficos aparecem no app instalado, com as suas compras.</p>' : '')
    + mostra.map(function(b, i){ return blocoGr(b, 'gr-', i === so); }).join('')
    + (so === mostra.length ? cotas.replace('g-bloco', 'g-bloco so') : cotas)
    + (GR.blocos.length ? (mostra.length ? '' : TUDO_ESCONDIDO) + botaoOrdem('grOrdem', 'graficos') : ''));
  pintaRelatorio();
  aplicaDobras();  // Os cartões abrem e fecham pela seta, e o Abrir tudo no alto
  if (!ARRASTANDO) pintaOrdemJn();  // no meio de um arrastar, a janela espera o soltar
}
/* A Ordem dos cartões do ResolvIA 2.165.3 (o _renderOrderSheet), do GerencIA 1.172.0 e do InventarIA 1.187.0. O Relatório também, com a dele (os
   números, cada gráfico e os itens), e o Baixar PDF sai igual. CARTOES: os de cada tela na ordem de sempre (o CARTOES do graficos.py); a ordem e os
   escondidos ficam no config.json (<tela>_ordem, <tela>_ocultos), os mesmos em todo aparelho, gravados pelo api/graficos/ordem. As contas são as do
   graficos.py (cartoes_graficos, ordem_graficos, cartoes_a_mostrar, ordem_para_guardar). */
var IC_ORD = {
  grip:'<circle cx="9" cy="12" r="1"/><circle cx="9" cy="5" r="1"/><circle cx="9" cy="19" r="1"/><circle cx="15" cy="12" r="1"/><circle cx="15" cy="5" r="1"/><circle cx="15" cy="19" r="1"/>',
  sliders:'<path d="M10 5H3"/><path d="M12 19H3"/><path d="M14 3v4"/><path d="M16 17v4"/><path d="M21 12h-9"/><path d="M21 19h-5"/><path d="M21 5h-7"/><path d="M8 10v4"/><path d="M8 12H3"/>',
  volta:'<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>'};
export var TUDO_ESCONDIDO = '<p class="hint ordem-vazio">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>';
export function botaoOrdem(id, tela){ return '<button type="button" class="ordem-fim" id="' + id + '" data-ordem="' + tela + '"><svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">' + IC_ORD.sliders + '</svg>Ordem dos cartões</button>'; }
// os ids guardados que existem, sem repetir (um desconhecido sai)
export function soCartoes(tela, lista){ return cartoesGraf(lista, CARTOES[tela]); }
// a ordem guardada primeiro; um cartão que ela não tem (um novo) vai para o fim
function ordemCartoes(tela, salva){ return ordemGraficos(salva, CARTOES[tela]); }
// na ordem da casa, sem os escondidos (um novo entra ligado)
export function cartoesAMostrar(tela, c){ var oc = soCartoes(tela, c[tela + '_ocultos']); return ordemCartoes(tela, c[tela + '_ordem']).filter(function(id){ return oc.indexOf(id) < 0; }); }
// a ordem de sempre fica vazia (um cartão novo vai para o lugar dele, não para o fim)
function ordemParaGuardar(tela, lista){ var o = soCartoes(tela, lista); return ordemCartoes(tela, o).join() === CARTOES[tela].join() ? [] : o; }
function blocosGr(){ var o = {}; arr(GR && GR.blocos).forEach(function(b){ o[b.id] = b; }); return o; }
// os que a tela tem agora ({id: {titulo, ic}}): no Relatório, também os números e, com o Mostrar itens, a lista
export function cartoesDaTela(tela){
  var o = blocosGr();
  if (tela === 'relatorio'){
    if (arr(GR && GR.resumo).length) o.numeros = {titulo:'Resumo', ic:'resumo'};
    if (ui.relItens && arr(GR && GR.itens).length) o.itens = {titulo:'Itens', ic:'lista'};
  }
  return o;
}
// a janela aberta também, com o foco na mesma chave (pelo teclado)
export var GRAF_IDS = CARTOES.graficos, ARRASTANDO = false;
function pintaOrdemJn(){
  if (!JN || !JN.ordem) return;
  var f = document.activeElement, k = f && f.getAttribute && f.getAttribute('data-mostrar');
  corpoJanela(ordemCorpo());
  var n = k && $('jnCorpo').querySelector('[data-mostrar="' + k + '"]');
  if (n) n.focus({preventScroll:true});
}
// A janela: a frase do ResolvIA, uma linha por cartão que a tela tem (o ícone, o nome, a alça e a chave Mostrar; o
// desligado fica apagado) e, no pé, o Voltar à ordem de sempre (na ordem de sempre, desativado), que volta só a ordem.
// Um cartão sem nada para mostrar segue a regra dele (o Combustível sem os Postos não vem do servidor: nem na janela)
function ordemCorpo(){
  var tela = ORD_TELA, ordem = ordemCartoes(tela, estado[tela + '_ordem']), oc = soCartoes(tela, estado[tela + '_ocultos']), vistos = cartoesDaTela(tela);
  var ids = ordem.filter(function(id){ return vistos[id]; });
  var linhas = ids.map(function(id){
    var b = vistos[id], off = oc.indexOf(id) >= 0, nome = esc(b.titulo);
    return '<li class="ord-linha' + (off ? ' ord-off' : '') + '" data-cartao="' + esc(id) + '"><span class="h-ic" aria-hidden="true">' + icGr(b.ic) + '</span><b class="ord-nome">' + nome + '</b>'
      + (ids.length > 1 ? '<button type="button" class="grip" data-arrasta tabindex="-1" aria-label="Arrastar ' + nome + '" title="Arrastar para mudar a ordem"><svg viewBox="0 0 24 24" aria-hidden="true">' + IC_ORD.grip + '</svg></button>' : '')
      + '<input type="checkbox" class="switch" role="switch" data-mostrar="' + esc(id) + '" aria-label="Mostrar ' + nome + '"' + (off ? '' : ' checked') + '></li>';
  }).join('');
  return '<p class="hint ord-nota">' + (tela === 'relatorio' ? 'A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.' : 'A ordem dos Gráficos e quais cartões aparecem, para todos da casa.') + '</p><ol class="ord-lista">' + linhas + '</ol>'
    + '<div class="row-form jn-acoes"><button type="button" class="ghost big ord-voltar" id="ordVoltar"' + (ordem.join() === CARTOES[tela].join() ? ' disabled' : '') + '><svg viewBox="0 0 24 24" aria-hidden="true">' + IC_ORD.volta + '</svg>Voltar à ordem de sempre</button></div>';
}
var ORD_TELA = 'graficos';  // a tela da janela aberta
function abreOrdem(tela){
  ORD_TELA = tela;
  abreJanela('Ordem dos cartões', '', '', function(e){
    var sw = e.target.closest('[data-mostrar]');
    if (sw){ mostraCartao(sw.dataset.mostrar, sw.checked); return; }
    if (e.target.closest('#ordVoltar')) guardaOrdem('_ordem', []);  // só a ordem: o escondido continua escondido
  });
  JN.ordem = true;
  corpoJanela(ordemCorpo());
  $('jnIc').innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true">' + IC_ORD.grip + '</svg>';
}
function guardaOrdem(k, v){ var muda = {}; muda[ORD_TELA + k] = v; mudaOrdem(muda); }
function mostraCartao(id, on){
  var oc = soCartoes(ORD_TELA, estado[ORD_TELA + '_ocultos']).filter(function(x){ return x !== id; });
  guardaOrdem('_ocultos', on ? oc : oc.concat(id));
}
function soltaCartao(id, para){ guardaOrdem('_ordem', ordemParaGuardar(ORD_TELA, moverGrafico(ordemCartoes(ORD_TELA, estado[ORD_TELA + '_ordem']), id, para))); }
// muda na hora (a tela e a janela) e grava em fila; com erro, volta e avisa. Fora do add-on, fica no aparelho
var ORD_FILA = Promise.resolve();
function mudaOrdem(muda){
  var antes = {};
  Object.keys(muda).forEach(function(k){ antes[k] = estado[k]; estado[k] = muda[k]; });
  pintaGraficos();
  if (MODO !== 'addon'){ gravarLocal(KEY, estado); return; }
  ORD_FILA = ORD_FILA.then(function(){
    return fetch('api/graficos/ordem', {method:'POST', headers:{'Content-Type':'application/json', 'X-Pagina':PAGINA}, body:JSON.stringify(muda)})
      .then(function(r){ if (!r.ok) throw new Error('Não consegui salvar. Tente de novo.'); return r.json(); })
      .then(function(j){ if (j && j.rev) gravadoFora(copia(muda), j.rev); })
      .catch(function(e){
        Object.keys(muda).forEach(function(k){ if (estado[k] === muda[k]) estado[k] = antes[k]; });
        pintaGraficos(); toast(erroMsg(e));
      });
  });
}
document.addEventListener('click', function(e){ var b = e.target.closest && e.target.closest('[data-ordem]'); if (b) abreOrdem(b.dataset.ordem); });
aoPegarAlca(function(ev, grip){
  var linhas = linhasIrmas(grip.closest('[data-cartao]'), '[data-cartao]'), jn = $('jnCorpo');
  ARRASTANDO = levarLinha(ev, grip, linhas, function(de, para){ soltaCartao(linhas[de].dataset.cartao, linhas[para].dataset.cartao); },
    {rola:jn, pe:jn.querySelector('.jn-acoes'), fim:function(mudou){ ARRASTANDO = false; if (!mudou) pintaOrdemJn(); }});  // o que chegou no meio do arrastar
});
