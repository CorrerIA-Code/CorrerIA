/* Abrir uma tela, o Voltar e o histórico do navegador. */
import { oneDraw } from "../helpers/price-math.js";
import { BASE, errorMsg, read, toast } from "../api/server.js";
import { USAGE, loadsUsage } from "../components/ai-usage.js";
import { closeDueDates } from "../components/custom-field.js";
import { markTabs } from "../components/folds.js";
import { renderSide } from "../components/nav.js";
import { CFG_Q, applySearchCfg, setCFGQ } from "../components/search-box.js";
import { renderSel } from "../components/selection.js";
import { key, yearDate, pct } from "../helpers/format.js";
import { idOf } from "../helpers/offers.js";
import { loadsNews } from "../screens/about.js";
import { loadsAccess } from "../screens/access.js";
import { loadsBackups } from "../screens/backups.js";
import { loadsCharts } from "../screens/charts.js";
import { CMP, renderCmp, setCMP } from "../screens/compare.js";
import { renderAccounts } from "../screens/coupons.js";
import { loadsFuel, peopleAgain } from "../screens/fuel.js";
import { renderHist } from "../screens/history.js";
import { renderHero } from "../screens/home.js";
import { loadsShopee } from "../screens/integrations.js";
import { SELL, alignBestList, renderList, setSELL } from "../screens/list.js";
import { homeColor, renderScreenOffers } from "../screens/offers.js";
import { restockEdit } from "../screens/restock-form.js";
import { loadsRepeatSources, renderRestock } from "../screens/restock.js";
import { renderProfile } from "../screens/settings-look.js";
import { loadsDirect, iaOn } from "../screens/settings-options.js";
import { renderStores } from "../screens/stores.js";
import { holdPlace } from "../shared/hold-place.js";
import { draw, html, chunks } from "../shared/lit.js";
import { dragScreens } from "../shared/swipe.js";
import { $, arr } from "./boot.js";
import { writtenElsewhere } from "./save.js";
import { CONFIG_TABS, D, KEY, MORE_IDS, MORE_SCREENS, MODE, PAGE, TITLES, VIEWS, state, example, writeLocal, ui } from "./state.js";
import { saveUI } from "./theme.js";

/* Quais ofertas são um item da lista, quem diz é o servidor (o ofertas_na_lista: a regra do Buscar item, a mesma do aviso de oferta no celular). A
   conta daqui, que vale até ele responder e no exemplo, só vê o nome que começa pelas mesmas três palavras. Ele conta com o que está gravado (a
   BASE): pergunta de novo só quando muda algo que mexe na resposta. */
var OF_LIST = {}, OF_HOUSE = {}, DL_DE = '', DL_D = null, DL_T = null;  // DL_DE: a última pergunta; DL_D: de que ofertas é a última resposta
export function inList(o){
  var k = key(o.produto), dele = arr(OF_LIST[idOf(o)]), l = state.lista;
  for (var i = 0; i < l.length; i++) if (key(l[i].produto) === k || dele.indexOf(l[i].produto) >= 0) return true;
  return false;
}
export function offerOf(){ return [D.atualizado_em, D.gerado_em].join(); }
export function ofListReading(){ return MODE === 'addon' && !example && DL_D !== offerOf(); }
export function asksFromList(){
  clearTimeout(DL_T);
  if (MODE !== 'addon' || example || !(state.lista.length || state.historico.length)) return;
  DL_T = setTimeout(function(){
    var c = BASE || state, d = offerOf(), names = state.lista.map(function(i){ return i.produto; });
    var src = JSON.stringify([d, names, c.ocultas, c.perfil, c.lojas, c.categorias, c.opcoes]);
    if (src === DL_DE) return;
    DL_DE = src;
    var came = function(r, house){
      if (src !== DL_DE) return;  // mudou enquanto ele contava: vem outra resposta
      var change = ofListReading() || !!r && JSON.stringify([r, house]) !== JSON.stringify([OF_LIST, OF_HOUSE]);
      DL_D = d;
      if (r){ OF_LIST = r; OF_HOUSE = house || {}; } else DL_DE = '';  // sem resposta, vale a conta daqui; a próxima pintura pergunta de novo
      if (!change) return;
      if (!$('term-in')) renderScreenOffers();  // a palavra que a pessoa está escrevendo no Nunca mostrar fica
      // no Agora aberto, só o número muda: uma linha nova nas Oportunidades empurraria a lista
      if (ui.view !== 'lista' || document.querySelector('#heroChips .neutro')) renderHero();
    };
    fetch('api/ofertas/da-lista', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({itens:names})})
      .then(function(r){ return r.ok ? r.json() : null; }).then(function(j){ came(j && j.da_lista, j && j.da_casa); }, function(){ came(null); });
  }, 300);
}
// o que a casa já comprou ou ama e não está na lista agora
function usual(o){ return arr(OF_HOUSE[idOf(o)])[0]; }
export function whyIs(o){
  if (inList(o)) return 'Está na sua lista';
  var i = usual(o); if (i) return 'Vocês costumam levar ' + i;
  if (pct(o) >= 50 && !o.site_novo) return 'Mais de 50% de desconto';
  return '';
}
// A oferta de um site com menos de 6 meses fica na lista com a etiqueta, sempre por último, e nunca é o Destaque nem o menor preço
export function newChip(since){ return html`<span class="chip deal" title="O site existe desde ${yearDate(since)}">Site novo</span>`; }
export function note(o){ return (inList(o) ? 1000 : 0) + (usual(o) ? 500 : 0) + pct(o) - (o.tipo === 'clube' && state.clubes.indexOf(o.rede) < 0 ? 300 : 0); }

// ---------- telas ----------
// Mais é um menu, como no GerencIA e no InventarIA: Casa e Lojas (as funções do app), Configurações (em abas) e, por
// último, Sobre, cada um na sua tela. tela: uma de MORE_IDS abre a tela; sem ela, Mais abre no menu, e qualquer outro
// caminho (abas de baixo, barra lateral, arrastar, ‹ Mais) sai da tela.
export function inFuel(){ return ui.view === 'mais' && ui.maisTela === 'combustivel'; }
export function inRestock(){ return ui.view === 'mais' && ui.maisTela === 'reposicao'; }
export function inStores(){ return ui.view === 'mais' && ui.maisTela === 'lojas'; }
export function inOffers(){ return ui.view === 'ofertas'; }
export var MORE_SIDE = ['reposicao', 'graficos', 'relatorio'];  // as telas do Mais que ficam também na barra lateral
var SCREEN_OF = null;  // a aba de baixo de onde um atalho abriu a tela (Preencher o perfil, Buscar sem CEP): o Voltar volta para ela
export function goTo(v, screen){
  if (CMP && v !== 'lista'){ setCMP(null); renderCmp(); }  // o Comparar é só da Minha lista
  if (SELL && (SELL.rep ? !(v === 'mais' && screen === 'reposicao') : v !== 'lista')){ var rs = SELL.rep; setSELL(null); renderSel(); if (rs) renderRestock(); }  // o Selecionar também (o da Reposição acaba ao sair dela)
  closeDueDates();
  var src = ui.view, before = ui.view === 'mais' ? ui.maisTela : '';
  ui.view = v; ui.maisTela = v === 'mais' && MORE_IDS.indexOf(screen) >= 0 ? screen : ''; saveUI();
  var t = ui.maisTela, menu = v === 'mais' && !t, cls = document.documentElement.classList;
  if (!t) SCREEN_OF = null;
  else if (t !== before) SCREEN_OF = before || src === 'mais' ? null : src;  // do menu (ou de outra tela de Mais), o Voltar vai ao menu
  // O título com o ícone da tela num quadrado (o da aba de baixo ou o da linha de Mais)
  var icT = t ? document.querySelector('#more-menu [data-mais="' + t + '"] .h-ic svg') : document.querySelector('#views [data-view="' + v + '"] svg');
  draw(chunks([icT ? html`<span class="screen-ic" aria-hidden="true">${icT.cloneNode(true)}</span>` : '', t ? MORE_SCREENS[t] : TITLES[v]]), $('screenTitle'));
  VIEWS.forEach(function(x){ $('v-' + x).hidden = x !== v; });
  if (v === 'lista' && typeof alignBestList === 'function') requestAnimationFrame(alignBestList);
  Array.prototype.forEach.call($('views').querySelectorAll('button[data-view]'), function(b){
    if (b.dataset.view === v) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
  cls.toggle('in-menu', menu); cls.toggle('on-screen', !!t); cls.toggle('in-about', t === 'sobre');
  $('more-back').hidden = !t; $('more-back').classList.toggle('in-side', MORE_SIDE.indexOf(t) >= 0);
  $('more-menu').hidden = !menu;
  $('more-tabs').hidden = t !== 'config';
  if ($('more-tabs').parentElement.classList.contains('tab-row-wrap')){ $('more-tabs').parentElement.hidden = t !== 'config'; if (t === 'config') setTimeout(markTabs, 0); }
  ['lojas', 'reposicao', 'combustivel', 'graficos', 'relatorio', 'sobre'].forEach(function(x){ $('mp-' + x).hidden = t !== x; });
  if (t === 'reposicao' && typeof loadsRepeatSources === 'function'){ restockEdit(null); loadsRepeatSources(); }
  if (t === 'combustivel' && typeof loadsFuel === 'function') loadsFuel(false);
  if (t === 'sobre') loadsNews();
  if ((t === 'graficos' || t === 'relatorio') && typeof loadsCharts === 'function') loadsCharts();
  $('cfg-line').hidden = t !== 'config';  // a busca e, ao lado, o Abrir tudo e o Fechar tudo
  if (t !== 'config' && CFG_Q){ setCFGQ(''); $('cfg-search-in').value = ''; applySearchCfg(); }
  if (t === 'config') configTab(ui.maisAba); else CONFIG_TABS.forEach(function(x){ $('mp-' + x).hidden = true; });
  if (t === 'config' && CFG_Q) applySearchCfg();
  // Em Mais › Reposição, o Adicionar do alto (e o F2) é a Nova reposição; o botão do fim fica só no celular, que não tem o Adicionar do alto: o
  // laranja do alto e o + da barra dizem sempre Adicionar, com a ação da tela; como o addButton do CorrerIA, o aria-label diz «Adicionar: <a
  // coisa>» e o title, a coisa (a janela que abre)
  var thing = t === 'reposicao' ? 'Nova reposição' : t === 'lojas' ? 'Nova loja' : t === 'combustivel' ? 'Abasteci' : (v === 'ofertas' && iaOn()) ? 'Encarte ou print de preços' : 'Novo item';
  [$('add-top'), $('tabAdd')].forEach(function(b){ b.setAttribute('aria-label', 'Adicionar: ' + thing.toLowerCase()); b.title = thing; });
  $('more-footer').hidden = !!t;  // Só embaixo do menu Mais
  markScreen();
  renderSide();
}
// Configurações em abas, como nos outros apps: Integrações, Dados, Aparência e Opções (a aba fica guardada)
export function configTab(k){
  if (CONFIG_TABS.indexOf(k) < 0) k = 'integracoes';
  ui.maisAba = k; saveUI(); closeDueDates();
  CONFIG_TABS.forEach(function(x){
    var b = $('tab-' + x), on = x === k;
    b.setAttribute('aria-selected', String(on)); b.tabIndex = on ? 0 : -1; $('mp-' + x).hidden = !on;
  });
  var t = $('more-tabs'), b = $('tab-' + k);
  if (t.offsetParent){ var l = b.offsetLeft - 8, r = b.offsetLeft + b.offsetWidth + 8; if (l < t.scrollLeft) t.scrollLeft = l; else if (r > t.scrollLeft + t.clientWidth) t.scrollLeft = r - t.clientWidth; }
  if (k === 'integracoes' && USAGE) loadsUsage();
  if (k === 'opcoes' && typeof loadsDirect === 'function') loadsDirect();
  if (k === 'opcoes' && typeof loadsRepeatSources === 'function') loadsRepeatSources();
  if (k === 'opcoes'){ loadsAccess(); peopleAgain(); }
  if (k === 'dados') loadsBackups();
  if (k === 'integracoes' && typeof loadsShopee === 'function') loadsShopee();
}
// abre uma tela de Mais (com a aba, em Configurações), no alto ou no quadro pedido
export function openMore(screen, tab, target){
  if (tab) ui.maisAba = tab;
  goTo('mais', screen);
  if (target && $(target)) $(target).scrollIntoView({block:'start'}); else window.scrollTo(0, 0);
}
$('more-menu').addEventListener('click', function(e){ var b = e.target.closest('[data-mais]'); if (b) openMore(b.dataset.mais); });
$('more-tabs').addEventListener('click', function(e){
  var b = e.target.closest('[data-aba]'); if (!b) return;
  configTab(b.dataset.aba);
  var top = $('v-mais').getBoundingClientRect().top + window.scrollY - 8;
  if (window.scrollY > top) window.scrollTo(0, top);
});
$('more-tabs').addEventListener('keydown', function(e){
  if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
  var i = CONFIG_TABS.indexOf(ui.maisAba) + (e.key === 'ArrowRight' ? 1 : -1);
  configTab(CONFIG_TABS[(i + CONFIG_TABS.length) % CONFIG_TABS.length]); $('tab-' + ui.maisAba).focus(); e.preventDefault();
});
$('views').addEventListener('click', function(e){ var b = e.target.closest('button[data-view]'); if (b){ goTo(b.dataset.view); window.scrollTo(0, 0); } });

// ----- Mais › Sobre: a última linha do menu de Mais. Quem faz os apps (CorrerIA Code), os apps da família, cada um com a sua
// linha e o link para o GitHub, e Meu GitHub. A mesma página dos outros apps (o about.js do CronologIA): só muda "Este app".
// a versão fica só no config.yaml: o tools/build_page.py põe aqui, na página do add-on (na fonte, fica o marcador)
export var VERSION = '__VERSAO__';
if (!/^\d/.test(VERSION)) VERSION = '';
$('more-back').addEventListener('click', function(){ goTo('mais'); window.scrollTo(0, 0); });
// Uma tela de Mais (Casa, Lojas, Configurações, Sobre) ocupa uma entrada no histórico ({tela}), como no GerencIA: o
// Voltar do celular volta para o menu (ou para a aba de baixo do atalho que abriu a tela). Saindo de outro jeito
// (‹ Mais, as abas de baixo, a barra lateral, arrastar), a entrada é desfeita, para o Voltar seguinte não cair nela.
/* O Chrome pula no Voltar a entrada de onde se pôs outra sem um toque, e o Voltar sai do app. Sem um toque agora (a tela aberta pelo aviso ou pelo
   atalho, o Novo item do atalho, o segurar o dedo num item), a entrada espera o próximo toque; cada uma entra só se o que ela marca ainda está
   aberto. */
var INPUT_WAIT = INPUT_WAIT || [];
function withTap(){ var u = navigator.userActivation; return !u || !!u.isActive; }
function putExpected(){
  var l = INPUT_WAIT; INPUT_WAIT = [];
  l.forEach(function(x){ if (x.aberto()){ try { history.pushState(x.estado(), '', x.url); } catch { /* sem histórico */ } } });
}
export function putEntry(state, isOpen, url){
  (INPUT_WAIT = INPUT_WAIT || []).push({estado:state, aberto:isOpen, url:url});
  if (withTap()) putExpected();
}
function onTap(){ if (INPUT_WAIT.length && withTap()) putExpected(); }
document.addEventListener('click', onTap, true);
document.addEventListener('keydown', onTap, true);
var SCREEN_VIEW = '';
// Saindo de uma tela de Mais pela barra ou por um atalho, a entrada dela é desfeita, e o navegador poria na tela nova a rolagem de antes: aqui ela
// fica onde quem chamou o goTo a pôs. O Voltar e o ‹ Mais continuam no lugar do menu em que a pessoa estava
var leavingTo = null;
function keepStart(){
  var y = leavingTo;
  leavingTo = null;
  if (y === null) return;
  holdPlace(function(){ window.scrollTo(0, y); });
}
export function histScreen(){ try { return (history.state && history.state.tela) || ''; } catch { return ''; } }
function markScreen(){
  var now = ui.view === 'mais' ? ui.maisTela : '', before = SCREEN_VIEW;
  SCREEN_VIEW = now;
  if (now === before) return;
  try {
    // O Relatório tem a rota dele (#/relatorio, como no InventarIA); as outras telas, o endereço sem ela
    var url = now === 'relatorio' ? '#/relatorio' : location.pathname + location.search;
    if (now){ if (histScreen()) history.replaceState({tela:now}, '', url); else putEntry(function(){ return {tela:now}; }, function(){ return SCREEN_VIEW === now; }, url); }
    else if (histScreen() === before){
      if (ui.view !== 'mais'){ leavingTo = 0; queueMicrotask(function(){ if (leavingTo !== null) leavingTo = window.scrollY; }); }  // depois da rolagem de quem chamou
      history.back();
    }
  } catch { /* sem histórico: fica só a tela */ }
}
window.addEventListener('popstate', function(){
  keepStart();
  if (!state) return;
  var t = histScreen(), now = ui.view === 'mais' ? ui.maisTela : '';
  if (t && t !== now){ try { history.back(); } catch { /* ok */ } }  // uma entrada que sobrou: volta mais uma
  else if (!t && now){ var src = SCREEN_OF; SCREEN_VIEW = ''; goTo(src || 'mais'); window.scrollTo(0, 0); }
});

// Arrastar para o lado troca de aba no celular, como no InventarIA, no GerencIA, no ResolvIA e no CronologIA:
// Minha lista ⇄ Roteiro ⇄ Ofertas ⇄ Mais, com a tela nova entrando pelo lado. Não vale começando na borda da tela
// (é o Voltar do celular), num campo, numa fileira que rola para o lado ou no computador (lá há a barra lateral).
dragScreens({pode:function(){ return state && !window.matchMedia('(min-width: 1000px)').matches; }, fora:'#views', trocar:function(d){
  var i = VIEWS.indexOf(ui.view), j = i + d;
  if (ui.view === 'mais' && ui.maisTela && d < 0) j = i;  // numa tela de Mais, para a direita volta para o menu
  else if (i < 0 || j < 0 || j >= VIEWS.length) return;
  goTo(VIEWS[j]); window.scrollTo(0, 0);
  var v = $('v-' + VIEWS[j]);
  if (v.animate && !window.matchMedia('(prefers-reduced-motion: reduce)').matches)
    v.animate([{opacity:0, transform:'translateX(' + (d > 0 ? 40 : -40) + 'px)'}, {opacity:1, transform:'none'}], {duration:280, easing:'cubic-bezier(0.2, 0.8, 0.2, 1)'});
}});

export function everything(){ oneDraw(function(){ homeColor(); renderScreenOffers(); renderList(); renderStores(); renderAccounts(); renderProfile(); renderSide(); renderHist(); renderRestock(); }); }
// A cor do app vale para a casa toda, como nos outros apps: fica no config.json (cor, cor_dia). O aparelho guarda uma cópia (ui.cor, ui.corDia) só
// para o script do <head> pintar sem piscar. Na primeira vez, a casa adota a deste aparelho. só a cor vai para o servidor (api/cor), sem mexer no
// resto da configuração; fora do add-on, fica no exemplo
export function writeColor(msg){
  if (MODE !== 'addon'){ writeLocal(KEY, state); if (msg) toast(msg); return; }
  var wasDone = {cor:state.cor, cor_dia:state.cor_dia};
  fetch('api/cor', {method:'POST', headers:{'Content-Type':'application/json', 'X-Pagina':PAGE}, body:JSON.stringify(wasDone)})
    .then(function(r){ return read(r, 'Não consegui salvar a cor. Tente de novo.'); })
    .then(function(j){ if (j.rev) writtenElsewhere(wasDone, j.rev); if (msg) toast(msg); })
    .catch(function(e){ toast(errorMsg(e)); });
}
