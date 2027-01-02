/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { loadsCare } from "../helpers/care-tables.js";
import { setScreens } from "../components/other-app.js";
import { setLastPaid } from "../helpers/last-paid.js";
import { followSearch, reloads } from "../api/search.js";
import { BASE, KEY_PEND, backup, isEqual, mergeThree, noHA, setBASE, setTOSAVE } from "../api/server.js";
import { loadsAIs, loadsUsage } from "../components/ai-usage.js";
import { haAndroid } from "../components/barcode.js";
import { appliesFolds, cfgPairsObserve, markTabs } from "../components/folds.js";
import { APP_ICON, setSIMILAR, setSEARCHED } from "../components/nav.js";
import { buttonIcons, groupIcons, titleIcons } from "../components/title-icons.js";
import { testaIA } from "../screens/ai-settings.js";
import { storeFree, setLOVED, setSITESEARCHES, setCLUBES, setBENCLUBS, setSAVEDYES } from "../screens/benefits.js";
import { loadsLists, pullState, syncNow } from "../screens/home-assistant-lists.js";
import { setLOWS, setDAYPRICES } from "../screens/list-item.js";
import { setCOMP, setRECLAMEON } from "../screens/offers.js";
import { sendPaid } from "../screens/paid-price.js";
import { repCameBack } from "../screens/restock.js";
import { loadsRoutes, setCARTSTORES } from "../screens/route.js";
import { renderSync } from "../screens/settings-house.js";
import { loadsMemory, setCORRERIAST } from "../screens/settings-options.js";
import { loadsVoice } from "../screens/speak.js";
import { setVIAAPI, setNOANSWER } from "../screens/stores.js";
import { renderTables } from "../screens/tables.js";
import { draw, html } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { $, EX, NEW, EARLY_TAP, arr, setEARLYTAP } from "./boot.js";
import { goTo, everything } from "./navigation.js";
import { opensNew } from "./new-from-correria.js";
import { storePend, renderData, renderUnsaved, setNOBANK, trySave } from "./save.js";
import { D, KEY, MODE, state, indexes, readLocal, normalizes, renderShortcut, setD, setState, setSample, setMODE, setUser, ui, useFlyers, useStores, user } from "./state.js";

function begin(){
  loadScreen('');
  cfgPairsObserve();
  if (haAndroid()) ['flyer-file', 'photo-file', 'coupon-file'].forEach(function(id){ var x = $(id); if (x) x.multiple = false; });  // Uma foto de cada vez lá
  titleIcons(); groupIcons(); buttonIcons(); appliesFolds(); markTabs();
  // Também nos botões desenhados depois (as janelas, as confirmações, as listas), uma vez por quadro
  var icPend = false;
  new MutationObserver(function(){
    if (icPend) return;
    icPend = true;
    requestAnimationFrame(function(){ icPend = false; buttonIcons(); });
  }).observe(document.body, { childList: true, characterData: true, subtree: true });  // characterData: o Lit troca só o texto do botão
  draw(html`<button type="button" class="brand brand-mark" data-acao="agora" tabindex="-1" aria-label="EconomIA: ir para o Agora" title="Agora">${APP_ICON}Econom<span>IA</span></button>${user ? html`<span class="eb-sep"> · </span>Olá, ${user}` : ''}`, $('hello'));
  renderSync(); everything(); goTo(ui.view, ui.maisTela);
  loadsLists(); loadsAIs(); loadsUsage(); loadsVoice(); loadsMemory();
  // A Reposição olha o dia de hoje: com a página aberta de um dia para o outro, o cartão aparece ao voltar a ela
  document.addEventListener('visibilitychange', repCameBack);
  setInterval(repCameBack, 600000);
  if (MODE === 'addon'){
    testaIA('fotos');
    followSearch(true);
    if (!NEW){  // A janela do CorrerIA só cadastra (a lista que chega do Home Assistant não é o que a pessoa pôs)
      syncNow();
      setInterval(function(){ if (!document.hidden) pullState(); }, 45000);
    }
  }
  if (NEW) opensNew();
  if (EARLY_TAP){ var early = EARLY_TAP; setEARLYTAP(null); if (early.isConnected && !early.disabled) early.click(); }
}
function useSample(){
  setMODE('exemplo'); setD(EX); setSample(true); indexes();
  setState(normalizes(readLocal(KEY) || EX.config_exemplo)); renderTables(null); begin();
}
/* Dentro do Home Assistant, o Exemplo nunca. Sem resposta, a tela diz «Sem conexão com o Home Assistant.», sem nada que grave, e tenta de novo
   sozinha. Só a página solta (um arquivo, ou um endereço sem servidor do app: a 1ª resposta é um 404 ou outra página) usa o Exemplo. */
var IN_HA = location.pathname.indexOf('/hassio_ingress/') >= 0, LOAD_TIME = 0, LOAD_T = null;
function loadScreen(which){  // '': os dados chegaram; 'caiu': sem conexão; 'de novo': a logo da abertura outra vez
  var cls = document.documentElement.classList;
  cls.toggle('no-data', !!which); cls.toggle('fell', which === 'caiu');
  opening(which === 'de novo');
  if (which === 'caiu') $('load-txt').textContent = noHA(true);
  $('v-carga').hidden = $('load-action').hidden = which !== 'caiu';
}
// o toque de antes de os dados chegarem (o + logo ao abrir) espera por eles: o begin() toca de novo
document.addEventListener('click', function(e){
  if (state || !e.target.closest || e.target.closest('#v-carga')) return;
  e.stopImmediatePropagation(); e.preventDefault();
  setEARLYTAP(e.target.closest('button, a') || EARLY_TAP);
}, true);
$('load-retry').addEventListener('click', function(){ loadScreen('de novo'); loads(); });
window.addEventListener('online', function(){ if (!state) loads(); });
document.addEventListener('visibilitychange', function(){ if (!document.hidden && !state && LOAD_T) loads(); });
function loads(){
  clearTimeout(LOAD_T); LOAD_T = null;
  if (location.protocol === 'file:'){ useSample(); return; }
  if (LOAD_TIME++){ if (ctrl) ctrl.abort(); ctrl = window.AbortController ? new AbortController() : null; }
  var occasion = LOAD_TIME, myOne = ctrl, limit = setTimeout(function(){ if (myOne) myOne.abort(); }, 20000);
  fetch('api/estado', {headers:{Accept:'application/json'}, cache:'no-store', signal:myOne ? myOne.signal : undefined})
    .then(function(r){
      if (r.ok && (r.headers.get('content-type') || '').indexOf('json') >= 0) return r.json();
      if (!IN_HA && occasion === 1 && (r.ok || r.status === 404)) return null;
      throw new Error('sem resposta');
    })
    .then(function(api){ clearTimeout(limit); if (state || occasion !== LOAD_TIME) return; if (api) arrived(api); else useSample(); },
      function(){ clearTimeout(limit); if (state || occasion !== LOAD_TIME) return; loadScreen('caiu'); LOAD_T = setTimeout(loads, 5000); });
}
function arrived(api){
    setMODE('addon'); setUser(api.usuario || null); setCOMP(api.comparacoes || {}); setLastPaid(api.pago_antes); setScreens(api.telas); setCARTSTORES(arr(api.carrinho)); setBENCLUBS(api.clubes || {}); setCLUBES(api.nomes_dos_clubes); setSITESEARCHES(api.buscas || {}); setSAVEDYES(api.similares || {}); setSIMILAR(api.parecidos || {}); setSEARCHED(api.procurados || {}); setDAYPRICES(api.precos_dia || {}); setLOWS(api.baixas || {}); setLOVED(api.amados || {}); storeFree(api.farmacia_popular); setCORRERIAST(api.correria || null); setRECLAMEON(!!api.reclame_aqui); setNOANSWER(api.sem_resposta || {}); setVIAAPI(arr(api.pela_api));
    renderShortcut(api.atalho);
    useStores(api.lojas_online); useFlyers(api.folhetos); loadsCare(everything);
    // Sem uma busca ainda, as ofertas do Exemplo são só para ver; a casa nova começa vazia (o Exemplo virava a lista dela no 1º Salvar)
    setD(api.ofertas && api.ofertas.categorias ? api.ofertas : EX); setSample(D === EX); indexes();
    setNOBANK(!!api.sem_banco); renderData(api.dados); renderTables(arr(api.tabelas));
    setState(normalizes(api.config)); setBASE(backup(state));
    var pend = NEW ? null : readLocal(KEY_PEND);
    if (pend && pend.base && pend.estado){  // o app fechou com uma mudança por salvar: ela entra por cima do que o servidor tem
      setState(normalizes(mergeThree(pend.base, pend.estado, BASE))); state.rev = BASE.rev;
      setTOSAVE(isEqual(backup(state), BASE) ? 0 : Number(pend.n) || 1);
    }
    begin(); loadsRoutes(); sendPaid();
    if (pend){ storePend(); renderUnsaved(); trySave(); }
    if (api.gostos_depois) setTimeout(function(){ reloads(null, true); }, 8000);
}
// Dentro do Home Assistant, o add-on responde em api/estado.
var ctrl = window.AbortController ? new AbortController() : null;
loads();
