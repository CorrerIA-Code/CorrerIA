/* Os Gráficos. */
import { copia, erroMsg, toast } from "../api/server.js";
import { aplicaDobras } from "../components/folds.js";
import { JN, abreJanela, corpoJanela } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { gravadoFora } from "../core/save.js";
import { CARTOES, KEY, MODO, PAGINA, estado, gravarLocal, ui } from "../core/state.js";
import { hojeSP } from "../helpers/format.js";
import { cartoesGraf, moverGrafico, ordemGraficos } from "../shared/card-order.js";
import { aoPegarAlca, levarLinha, linhasIrmas } from "../shared/drag-rows.js";
import * as icons from "../shared/icon-set.js";
import { desenhar, desenhoSvg, emTexto, html, live, pedacos, pronto } from "../shared/lit.js";
import { carregaBackups, carregaVersoes } from "./backups.js";
import { carregaComb, respostaJson, semResposta, semRespostaTxt, setCOMB_ERRO } from "./fuel.js";
import { INTEG, carregaShopee, cotasGraficoHtml, hasQuotas } from "./integrations.js";
import { pintaRelatorio } from "./report.js";
import { carregaDiretas } from "./settings-options.js";

// Mais › Gráficos e Mais › Relatório. O servidor faz as contas e o desenho (graficos.py: a tela, o PDF e a ferramenta indicadores do CorrerIA saem
// das mesmas funções) e manda o SVG pronto. Abrir de novo não pisca: o que está à vista fica, apagado depois de 150 ms (aria-busy), até chegar o
// novo; o «Carregando» só aparece na primeira vez.
export var GR = null, GR_LENDO = false, GR_T = null;
var IC_GR = {cesta:desenhoSvg(icons.SHOPPING_BAG), seta:desenhoSvg(icons.TRENDING_UP),
  porco:desenhoSvg(icons.PIGGY_BANK),
  repor:desenhoSvg(icons.REPEAT),
  subindo:desenhoSvg(icons.CHART_LINE),
  bomba:desenhoSvg(icons.FUEL),
  lista:desenhoSvg(icons.LIST),
  resumo:desenhoSvg(icons.CHART_PIE)};
export function icGr(k){ return html`<svg viewBox="0 0 24 24" aria-hidden="true">${IC_GR[k] || IC_GR.lista}</svg>`; }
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
    if (GR_LENDO && !GR) desenhar(html`<p class="hint g-esperando">Carregando…</p>`, el);
  });
}
export function blocoGr(b, pre, so){  // so: o que sobra sozinho na última linha de dois (na largura toda, com o desenho dela)
  var id = pre + emTexto(b.id);
  var leg = arr(b.legenda).length ? html`<ul class="g-leg">${b.legenda.map(function(l){ return html`<li><i class="c-${l[0]}"></i>${l[1]}</li>`; })}</ul>` : '';
  var sinal = !b.vazio && (b.sinal === 'ruim' || b.sinal === 'bom') ? html`<span class="g-sinal s-${b.sinal}">${b.sinal === 'ruim' ? 'Atenção' : 'Bom'}</span>` : '';
  return html`<section class="panel g-bloco${so ? ' so' : ''}" data-g="${b.id}" aria-labelledby="${id}"><div class="sec-head"><h2 id="${id}"><span class="h-ic" aria-hidden="true">${icGr(b.ic)}</span>${b.titulo}</h2>${sinal}</div>${
    b.texto ? html`<p class="g-frase s-${b.sinal}">${b.texto}</p>` : ''}${
    b.vazio ? html`<p class="g-vazio">${b.vazio}</p>` : html`<div class="g-desenho">${pronto(so && b.svg_cheia || b.svg)}</div>${leg}`}<p
    class="sec-meta g-nota">${b.nota}</p></section>`;
}
export function pintaGraficos(){
  pintaLendo();
  if (!GR) return;
  // Na Ordem dos cartões, sem os escondidos; no fim, o botão dela
  var vistos = blocosGr(), mostra = cartoesAMostrar('graficos', estado).filter(function(id){ return vistos[id]; }).map(function(id){ return vistos[id]; })
    .concat(GR.blocos.filter(function(b){ return CARTOES.graficos.indexOf(b.id) < 0; }));
  var n = mostra.length + (hasQuotas() ? 1 : 0), so = n % 2 ? n - 1 : -1, cotas = cotasGraficoHtml(so === mostra.length);
  desenhar([GR.erro ? semResposta(GR.erro, 'graficos')
    : !GR.blocos.length ? html`<p class="hint">Os gráficos aparecem no EconomIA instalado, com as suas compras.</p>` : '',
  mostra.map(function(b, i){ return blocoGr(b, 'gr-', i === so); }), cotas, GR.blocos.length && !mostra.length ? TUDO_ESCONDIDO : '', GR.blocos.length ? botaoOrdem('grOrdem', 'graficos') : ''], $('grCorpo'));
  pintaRelatorio();
  aplicaDobras();  // Os cartões abrem e fecham pela seta, e o Abrir tudo no alto
  if (!ARRASTANDO) pintaOrdemJn();  // no meio de um arrastar, a janela espera o soltar
}
/* A Ordem dos cartões do ResolvIA (o _renderOrderSheet), do GerencIA e do InventarIA. O Relatório também, com a dele (os números, cada
   gráfico e os itens), e o Baixar PDF sai igual. CARTOES: os de cada tela na ordem de sempre (o CARTOES do graficos.py); a ordem e os
   escondidos ficam no config.json (<tela>_ordem, <tela>_ocultos), os mesmos em todo aparelho, gravados pelo api/graficos/ordem. As
   contas são as do graficos.py (cartoes_graficos, ordem_graficos, cartoes_a_mostrar, ordem_para_guardar). */
var IC_ORD = {
  grip:desenhoSvg(icons.GRIP_VERTICAL),
  sliders:desenhoSvg(icons.SLIDERS_HORIZONTAL),
  volta:desenhoSvg(icons.ROTATE_CCW)};
export var TUDO_ESCONDIDO = html`<p class="hint ordem-vazio">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>`;
export function botaoOrdem(id, tela){ return html`<button type="button" class="ordem-fim" id="${id}" data-ordem="${tela}"><svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${IC_ORD.sliders}</svg>Ordem dos cartões</button>`; }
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
  var linhas = pedacos(ids.map(function(id){
    var b = vistos[id], off = oc.indexOf(id) >= 0, nome = b.titulo;
    return html`<li class="ord-linha${off ? ' ord-off' : ''}" data-cartao="${id}"><span class="h-ic" aria-hidden="true">${icGr(b.ic)}</span><b class="ord-nome">${nome}</b>${
      ids.length > 1 ? html`<button type="button" class="grip" data-arrasta tabindex="-1" aria-label="Arrastar ${nome}" title="Arrastar para mudar a ordem"><svg viewBox="0 0 24 24" aria-hidden="true">${IC_ORD.grip}</svg></button>` : ''}<input
      type="checkbox" class="switch" role="switch" data-mostrar="${id}" aria-label="Mostrar ${nome}" .checked=${live(!off)}></li>`;
  }));
  return html`<p class="hint ord-nota">${tela === 'relatorio' ? 'A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.' : 'A ordem dos Gráficos e quais cartões aparecem, para todos da casa.'}</p><ol class="ord-lista">${linhas}</ol><div
    class="row-form jn-acoes"><button type="button" class="ghost big ord-voltar" id="ordVoltar" ?disabled=${ordem.join() === CARTOES[tela].join()}><svg viewBox="0 0 24 24" aria-hidden="true">${IC_ORD.volta}</svg>Voltar à ordem de sempre</button></div>`;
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
  desenhar(html`<svg viewBox="0 0 24 24" aria-hidden="true">${IC_ORD.sliders}</svg>`, $('jnIc'));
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
