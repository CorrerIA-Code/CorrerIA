/* Abrir uma tela, o Voltar e o histórico do navegador. */
import { BASE, erroMsg, lida, toast } from "../api/server.js";
import { USO, carregaUso } from "../components/ai-usage.js";
import { fechaPrazos } from "../components/custom-field.js";
import { marcaAbas } from "../components/folds.js";
import { pintaLado } from "../components/nav.js";
import { CFG_Q, aplicaBuscaCfg, setCFG_Q } from "../components/search-box.js";
import { pintaSel } from "../components/selection.js";
import { chave, dataAno, pct } from "../helpers/format.js";
import { idOf } from "../helpers/offers.js";
import { carregaNovidades } from "../screens/about.js";
import { carregaAcesso } from "../screens/access.js";
import { carregaBackups } from "../screens/backups.js";
import { carregaGraficos } from "../screens/charts.js";
import { CMP, pintaCmp, setCMP } from "../screens/compare.js";
import { pintaContas } from "../screens/coupons.js";
import { carregaComb } from "../screens/fuel.js";
import { pintaHist } from "../screens/history.js";
import { pintaHero } from "../screens/home.js";
import { carregaShopee } from "../screens/integrations.js";
import { SELL, alinhaMelhorLista, pintaLista, setSELL } from "../screens/list.js";
import { corDaCasa, pintaOfertasTela } from "../screens/offers.js";
import { repEditar } from "../screens/restock-form.js";
import { carregaRepFontes, pintaReposicao } from "../screens/restock.js";
import { pintaPerfil } from "../screens/settings-look.js";
import { carregaDiretas, iaOn } from "../screens/settings-options.js";
import { pintaLojas } from "../screens/stores.js";
import { holdPlace } from "../shared/hold-place.js";
import { desenhar, html, pedacos } from "../shared/lit.js";
import { arrastarTelas } from "../shared/swipe.js";
import { $, arr } from "./boot.js";
import { gravadoFora } from "./save.js";
import { CONFIG_ABAS, D, KEY, MAIS_IDS, MAIS_TELAS, MODO, PAGINA, ROTULO_TAG, TITULOS, VIEWS, estado, exemplo, gravarLocal, ui } from "./state.js";
import { salvarUI } from "./theme.js";

/* Quais ofertas são um item da lista, quem diz é o servidor (o ofertas_na_lista: a regra do Buscar item, a mesma do aviso de oferta no celular). A
   conta daqui, que vale até ele responder e no exemplo, só vê o nome que começa pelas mesmas três palavras. Ele conta com o que está gravado (a
   BASE): pergunta de novo só quando muda algo que mexe na resposta. */
var DA_LISTA = {}, DL_DE = '', DL_D = null, DL_T = null;  // DL_DE: a última pergunta; DL_D: de que ofertas é a última resposta
export function naLista(o){
  var k = chave(o.produto), dele = arr(DA_LISTA[idOf(o)]), l = estado.lista;
  for (var i = 0; i < l.length; i++) if (chave(l[i].produto) === k || dele.indexOf(l[i].produto) >= 0) return true;
  return false;
}
export function ofDe(){ return [D.atualizado_em, D.gerado_em].join(); }
export function daListaLendo(){ return MODO === 'addon' && !exemplo && DL_D !== ofDe(); }
export function pedeDaLista(){
  clearTimeout(DL_T);
  if (MODO !== 'addon' || exemplo || !estado.lista.length) return;
  DL_T = setTimeout(function(){
    var c = BASE || estado, d = ofDe(), nomes = estado.lista.map(function(i){ return i.produto; });
    var de = JSON.stringify([d, nomes, c.ocultas, c.perfil, c.lojas, c.categorias, c.opcoes]);
    if (de === DL_DE) return;
    DL_DE = de;
    var veio = function(r){
      if (de !== DL_DE) return;  // mudou enquanto ele contava: vem outra resposta
      var muda = daListaLendo() || !!r && JSON.stringify(r) !== JSON.stringify(DA_LISTA);
      DL_D = d;
      if (r) DA_LISTA = r; else DL_DE = '';  // sem resposta, vale a conta daqui; a próxima pintura pergunta de novo
      if (!muda) return;
      if (!$('termoIn')) pintaOfertasTela();  // a palavra que a pessoa está escrevendo no Nunca mostrar fica
      // no Agora aberto, só o número muda: uma linha nova nas Oportunidades empurraria a lista
      if (ui.view !== 'lista' || document.querySelector('#heroChips .neutro')) pintaHero();
    };
    fetch('api/ofertas/da-lista', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({itens:nomes})})
      .then(function(r){ return r.ok ? r.json() : null; }).then(function(j){ veio(j && j.da_lista); }, function(){ veio(null); });
  }, 300);
}
function interesse(o){ return arr(o.tags).filter(function(t){ return estado.perfil.interesses.indexOf(t) >= 0; })[0]; }
export function porQue(o){
  if (naLista(o)) return 'Está na sua lista';
  var i = interesse(o); if (i) return 'Você se interessa por ' + ROTULO_TAG[i];
  if (pct(o) >= 50 && !o.site_novo) return 'Mais de 50% de desconto';
  return '';
}
// A oferta de um site com menos de 6 meses fica na lista com a etiqueta, sempre por último, e nunca é o Destaque nem o menor preço
export function chipNovo(desde){ return html`<span class="chip deal" title="O site existe desde ${dataAno(desde)}">Site novo</span>`; }
export function nota(o){ return (naLista(o) ? 1000 : 0) + (interesse(o) ? 500 : 0) + pct(o) - (o.tipo === 'clube' && estado.clubes.indexOf(o.rede) < 0 ? 300 : 0); }

// ---------- telas ----------
// Mais é um menu, como no GerencIA e no InventarIA: Casa e Lojas (as funções do app), Configurações (em abas) e, por
// último, Sobre, cada um na sua tela. tela: uma de MAIS_IDS abre a tela; sem ela, Mais abre no menu, e qualquer outro
// caminho (abas de baixo, barra lateral, arrastar, ‹ Mais) sai da tela.
export function naReposicao(){ return ui.view === 'mais' && ui.maisTela === 'reposicao'; }
export function naLojas(){ return ui.view === 'mais' && ui.maisTela === 'lojas'; }
export function naOfertas(){ return ui.view === 'ofertas'; }
export var LADO_MAIS = ['reposicao', 'graficos', 'relatorio'];  // as telas do Mais que ficam também na barra lateral
var TELA_DE = null;  // a aba de baixo de onde um atalho abriu a tela (Preencher o perfil, Buscar sem CEP): o Voltar volta para ela
export function irPara(v, tela){
  if (CMP && v !== 'lista'){ setCMP(null); pintaCmp(); }  // o Comparar é só da Minha lista
  if (SELL && (SELL.rep ? !(v === 'mais' && tela === 'reposicao') : v !== 'lista')){ var rs = SELL.rep; setSELL(null); pintaSel(); if (rs) pintaReposicao(); }  // o Selecionar também (o da Reposição acaba ao sair dela)
  fechaPrazos();
  var de = ui.view, antes = ui.view === 'mais' ? ui.maisTela : '';
  ui.view = v; ui.maisTela = v === 'mais' && MAIS_IDS.indexOf(tela) >= 0 ? tela : ''; salvarUI();
  var t = ui.maisTela, menu = v === 'mais' && !t, cls = document.documentElement.classList;
  if (!t) TELA_DE = null;
  else if (t !== antes) TELA_DE = antes || de === 'mais' ? null : de;  // do menu (ou de outra tela de Mais), o Voltar vai ao menu
  // O título com o ícone da tela num quadrado (o da aba de baixo ou o da linha de Mais)
  var icT = t ? document.querySelector('#maisMenu [data-mais="' + t + '"] .h-ic svg') : document.querySelector('#views [data-view="' + v + '"] svg');
  desenhar(pedacos([icT ? html`<span class="tela-ic" aria-hidden="true">${icT.cloneNode(true)}</span>` : '', t ? MAIS_TELAS[t] : TITULOS[v]]), $('screenTitle'));
  VIEWS.forEach(function(x){ $('v-' + x).hidden = x !== v; });
  if (v === 'lista' && typeof alinhaMelhorLista === 'function') requestAnimationFrame(alinhaMelhorLista);
  Array.prototype.forEach.call($('views').querySelectorAll('button[data-view]'), function(b){
    if (b.dataset.view === v) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
  cls.toggle('na-menu', menu); cls.toggle('na-tela', !!t); cls.toggle('na-sobre', t === 'sobre');
  $('maisVolta').hidden = !t; $('maisVolta').classList.toggle('na-lateral', LADO_MAIS.indexOf(t) >= 0);
  $('maisMenu').hidden = !menu;
  $('maisAbas').hidden = t !== 'config';
  if ($('maisAbas').parentElement.classList.contains('abas-wrap')){ $('maisAbas').parentElement.hidden = t !== 'config'; if (t === 'config') setTimeout(marcaAbas, 0); }
  ['lojas', 'reposicao', 'combustivel', 'graficos', 'relatorio', 'sobre'].forEach(function(x){ $('mp-' + x).hidden = t !== x; });
  if (t === 'reposicao' && typeof carregaRepFontes === 'function'){ repEditar(null); carregaRepFontes(); }
  if (t === 'combustivel' && typeof carregaComb === 'function') carregaComb(false);
  if (t === 'sobre') carregaNovidades();
  if ((t === 'graficos' || t === 'relatorio') && typeof carregaGraficos === 'function') carregaGraficos();
  $('cfgLinha').hidden = t !== 'config';  // a busca e, ao lado, o Abrir tudo e o Fechar tudo
  if (t !== 'config' && CFG_Q){ setCFG_Q(''); $('cfgBuscaIn').value = ''; aplicaBuscaCfg(); }
  if (t === 'config') abaConfig(ui.maisAba); else CONFIG_ABAS.forEach(function(x){ $('mp-' + x).hidden = true; });
  if (t === 'config' && CFG_Q) aplicaBuscaCfg();
  // Em Mais › Reposição, o Adicionar do alto (e o F2) é a Nova reposição; o botão do fim fica só no celular, que não tem o Adicionar do alto: o
  // laranja do alto e o + da barra dizem sempre Adicionar, com a ação da tela; como o botaoAdicionar do CorrerIA, o aria-label diz «Adicionar: <a
  // coisa>» e o title, a coisa (a janela que abre)
  var coisa = t === 'reposicao' ? 'Nova reposição' : t === 'lojas' ? 'Nova loja' : (v === 'ofertas' && iaOn()) ? 'Encarte ou print de preços' : 'Novo item';
  [$('adicionarTop'), $('tabAdd')].forEach(function(b){ b.setAttribute('aria-label', 'Adicionar: ' + coisa.toLowerCase()); b.title = coisa; });
  $('maisPe').hidden = !!t;  // Só embaixo do menu Mais
  marcarTela();
  pintaLado();
}
// Configurações em abas, como nos outros apps: Integrações, Dados, Aparência e Opções (a aba fica guardada)
export function abaConfig(k){
  if (CONFIG_ABAS.indexOf(k) < 0) k = 'integracoes';
  ui.maisAba = k; salvarUI(); fechaPrazos();
  CONFIG_ABAS.forEach(function(x){
    var b = $('aba-' + x), on = x === k;
    b.setAttribute('aria-selected', String(on)); b.tabIndex = on ? 0 : -1; $('mp-' + x).hidden = !on;
  });
  var t = $('maisAbas'), b = $('aba-' + k);
  if (t.offsetParent){ var l = b.offsetLeft - 8, r = b.offsetLeft + b.offsetWidth + 8; if (l < t.scrollLeft) t.scrollLeft = l; else if (r > t.scrollLeft + t.clientWidth) t.scrollLeft = r - t.clientWidth; }
  if (k === 'integracoes' && USO) carregaUso();
  if (k === 'opcoes' && typeof carregaDiretas === 'function') carregaDiretas();
  if (k === 'opcoes' && typeof carregaRepFontes === 'function') carregaRepFontes();
  if (k === 'opcoes') carregaAcesso();
  if (k === 'dados') carregaBackups();
  if (k === 'integracoes' && typeof carregaShopee === 'function') carregaShopee();
}
// abre uma tela de Mais (com a aba, em Configurações), no alto ou no quadro pedido
export function abrirMais(tela, aba, alvo){
  if (aba) ui.maisAba = aba;
  irPara('mais', tela);
  if (alvo && $(alvo)) $(alvo).scrollIntoView({block:'start'}); else window.scrollTo(0, 0);
}
$('maisMenu').addEventListener('click', function(e){ var b = e.target.closest('[data-mais]'); if (b) abrirMais(b.dataset.mais); });
$('maisAbas').addEventListener('click', function(e){
  var b = e.target.closest('[data-aba]'); if (!b) return;
  abaConfig(b.dataset.aba);
  var topo = $('v-mais').getBoundingClientRect().top + window.scrollY - 8;
  if (window.scrollY > topo) window.scrollTo(0, topo);
});
$('maisAbas').addEventListener('keydown', function(e){
  if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
  var i = CONFIG_ABAS.indexOf(ui.maisAba) + (e.key === 'ArrowRight' ? 1 : -1);
  abaConfig(CONFIG_ABAS[(i + CONFIG_ABAS.length) % CONFIG_ABAS.length]); $('aba-' + ui.maisAba).focus(); e.preventDefault();
});
$('views').addEventListener('click', function(e){ var b = e.target.closest('button[data-view]'); if (b){ irPara(b.dataset.view); window.scrollTo(0, 0); } });

// ----- Mais › Sobre: a última linha do menu de Mais. Quem faz os apps (CorrerIA Code), os apps da família, cada um com a sua
// linha e o link para o GitHub, e Meu GitHub. A mesma página dos outros apps (o about.js do CronologIA): só muda "Este app".
// a versão fica só no config.yaml: o tools/montar_pagina.py põe aqui, na página do add-on (na fonte, fica o marcador)
export var VERSAO = '__VERSAO__';
if (!/^\d/.test(VERSAO)) VERSAO = '';
$('maisVolta').addEventListener('click', function(){ irPara('mais'); window.scrollTo(0, 0); });
// Uma tela de Mais (Casa, Lojas, Configurações, Sobre) ocupa uma entrada no histórico ({tela}), como no GerencIA: o
// Voltar do celular volta para o menu (ou para a aba de baixo do atalho que abriu a tela). Saindo de outro jeito
// (‹ Mais, as abas de baixo, a barra lateral, arrastar), a entrada é desfeita, para o Voltar seguinte não cair nela.
/* O Chrome pula no Voltar a entrada de onde se pôs outra sem um toque, e o Voltar sai do app. Sem um toque agora (a tela aberta pelo aviso ou pelo
   atalho, o Novo item do atalho, o segurar o dedo num item), a entrada espera o próximo toque; cada uma entra só se o que ela marca ainda está
   aberto. */
var ESPERA_ENTRADA = ESPERA_ENTRADA || [];
function comToque(){ var u = navigator.userActivation; return !u || !!u.isActive; }
function poeEsperadas(){
  var l = ESPERA_ENTRADA; ESPERA_ENTRADA = [];
  l.forEach(function(x){ if (x.aberto()){ try { history.pushState(x.estado(), '', x.url); } catch { /* sem histórico */ } } });
}
export function poeEntrada(estado, aberto, url){
  (ESPERA_ENTRADA = ESPERA_ENTRADA || []).push({estado:estado, aberto:aberto, url:url});
  if (comToque()) poeEsperadas();
}
function aoToque(){ if (ESPERA_ENTRADA.length && comToque()) poeEsperadas(); }
document.addEventListener('click', aoToque, true);
document.addEventListener('keydown', aoToque, true);
var TELA_VISTA = '';
// Saindo de uma tela de Mais pela barra ou por um atalho, a entrada dela é desfeita, e o navegador poria na tela nova a rolagem de antes: aqui ela
// fica onde quem chamou o irPara a pôs. O Voltar e o ‹ Mais continuam no lugar do menu em que a pessoa estava
var leavingTo = null;
function keepStart(){
  var y = leavingTo;
  leavingTo = null;
  if (y === null) return;
  holdPlace(function(){ window.scrollTo(0, y); });
}
export function histTela(){ try { return (history.state && history.state.tela) || ''; } catch { return ''; } }
function marcarTela(){
  var agora = ui.view === 'mais' ? ui.maisTela : '', antes = TELA_VISTA;
  TELA_VISTA = agora;
  if (agora === antes) return;
  try {
    // O Relatório tem a rota dele (#/relatorio, como no InventarIA); as outras telas, o endereço sem ela
    var url = agora === 'relatorio' ? '#/relatorio' : location.pathname + location.search;
    if (agora){ if (histTela()) history.replaceState({tela:agora}, '', url); else poeEntrada(function(){ return {tela:agora}; }, function(){ return TELA_VISTA === agora; }, url); }
    else if (histTela() === antes){
      if (ui.view !== 'mais'){ leavingTo = 0; queueMicrotask(function(){ if (leavingTo !== null) leavingTo = window.scrollY; }); }  // depois da rolagem de quem chamou
      history.back();
    }
  } catch { /* sem histórico: fica só a tela */ }
}
window.addEventListener('popstate', function(){
  keepStart();
  if (!estado) return;
  var t = histTela(), agora = ui.view === 'mais' ? ui.maisTela : '';
  if (t && t !== agora){ try { history.back(); } catch { /* ok */ } }  // uma entrada que sobrou: volta mais uma
  else if (!t && agora){ var de = TELA_DE; TELA_VISTA = ''; irPara(de || 'mais'); window.scrollTo(0, 0); }
});

// Arrastar para o lado troca de aba no celular, como no InventarIA, no GerencIA, no ResolvIA e no CronologIA:
// Minha lista ⇄ Roteiro ⇄ Ofertas ⇄ Mais, com a tela nova entrando pelo lado. Não vale começando na borda da tela
// (é o Voltar do celular), num campo, numa fileira que rola para o lado ou no computador (lá há a barra lateral).
arrastarTelas({pode:function(){ return estado && !window.matchMedia('(min-width: 1000px)').matches; }, fora:'#views', trocar:function(d){
  var i = VIEWS.indexOf(ui.view), j = i + d;
  if (ui.view === 'mais' && ui.maisTela && d < 0) j = i;  // numa tela de Mais, para a direita volta para o menu
  else if (i < 0 || j < 0 || j >= VIEWS.length) return;
  irPara(VIEWS[j]); window.scrollTo(0, 0);
  var v = $('v-' + VIEWS[j]);
  if (v.animate && !window.matchMedia('(prefers-reduced-motion: reduce)').matches)
    v.animate([{opacity:0, transform:'translateX(' + (d > 0 ? 40 : -40) + 'px)'}, {opacity:1, transform:'none'}], {duration:280, easing:'cubic-bezier(0.2, 0.8, 0.2, 1)'});
}});

export function tudo(){ corDaCasa(); pintaOfertasTela(); pintaLista(); pintaLojas(); pintaContas(); pintaPerfil(); pintaLado(); pintaHist(); pintaReposicao(); }
// A cor do app vale para a casa toda, como nos outros apps: fica no config.json (cor, cor_dia). O aparelho guarda uma cópia (ui.cor, ui.corDia) só
// para o script do <head> pintar sem piscar. Na primeira vez, a casa adota a deste aparelho. só a cor vai para o servidor (api/cor), sem mexer no
// resto da configuração; fora do add-on, fica no exemplo
export function gravaCor(msg){
  if (MODO !== 'addon'){ gravarLocal(KEY, estado); if (msg) toast(msg); return; }
  var foi = {cor:estado.cor, cor_dia:estado.cor_dia};
  fetch('api/cor', {method:'POST', headers:{'Content-Type':'application/json', 'X-Pagina':PAGINA}, body:JSON.stringify(foi)})
    .then(function(r){ return lida(r, 'Não consegui salvar a cor. Tente de novo.'); })
    .then(function(j){ if (j.rev) gravadoFora(foi, j.rev); if (msg) toast(msg); })
    .catch(function(e){ toast(erroMsg(e)); });
}
