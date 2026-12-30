/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { acompanhaBusca, recarrega } from "../api/search.js";
import { BASE, KEY_PEND, copia, igual, juntaTres, semHA, setBASE, setPOR_SALVAR } from "../api/server.js";
import { carregaIAs, carregaUso } from "../components/ai-usage.js";
import { haAndroid } from "../components/barcode.js";
import { aplicaDobras, cfgParesObservar, marcaAbas } from "../components/folds.js";
import { ICONE_APP, setPARECIDOS, setPROCURADOS } from "../components/nav.js";
import { iconesBotoes, iconesGrupos, iconesTitulos } from "../components/title-icons.js";
import { testaIA } from "../screens/ai-settings.js";
import { guardaGratis, setAMADOS, setBUSCAS_SITE, setCLUBES, setCLUBES_BEN, setSIM_SALVOS } from "../screens/benefits.js";
import { carregaListas, puxaEstado, sincronizaAgora } from "../screens/home-assistant-lists.js";
import { setBAIXAS, setPRECOS_DIA } from "../screens/list-item.js";
import { setCOMP, setRECLAME_ON } from "../screens/offers.js";
import { mandaPagos } from "../screens/paid-price.js";
import { repVoltou } from "../screens/restock.js";
import { carregaRotas, setLOJAS_CARRINHO } from "../screens/route.js";
import { pintaSync } from "../screens/settings-house.js";
import { carregaMemoria, setCORRERIA_ST } from "../screens/settings-options.js";
import { carregaVoz } from "../screens/speak.js";
import { setPELA_API, setSEM_RESPOSTA } from "../screens/stores.js";
import { renderTables } from "../screens/tables.js";
import { desenhar, html } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { $, EX, NOVO, TOQUE_CEDO, arr, setTOQUE_CEDO } from "./boot.js";
import { irPara, tudo } from "./navigation.js";
import { abreNovo } from "./new-from-correria.js";
import { guardaPend, pintaDados, pintaPorSalvar, setSEM_BANCO, tentaSalvar } from "./save.js";
import { D, KEY, MODO, estado, indexa, lerLocal, normaliza, pintaAtalho, setD, setEstado, setExemplo, setMODO, setUsuario, ui, useFlyers, useStores, usuario } from "./state.js";

function iniciar(){
  telaCarga('');
  cfgParesObservar();
  if (haAndroid()) ['encArq', 'fotoArq', 'cupArq'].forEach(function(id){ var x = $(id); if (x) x.multiple = false; });  // Uma foto de cada vez lá
  iconesTitulos(); iconesGrupos(); iconesBotoes(); aplicaDobras(); marcaAbas();
  // Também nos botões desenhados depois (as janelas, as confirmações, as listas), uma vez por quadro
  var icPend = false;
  new MutationObserver(function(){
    if (icPend) return;
    icPend = true;
    requestAnimationFrame(function(){ icPend = false; iconesBotoes(); });
  }).observe(document.body, { childList: true, characterData: true, subtree: true });  // characterData: o Lit troca só o texto do botão
  desenhar(html`<button type="button" class="brand marca" data-acao="agora" tabindex="-1" aria-label="EconomIA: ir para o Agora" title="Agora">${ICONE_APP}Econom<span>IA</span></button>${usuario ? html`<span class="eb-sep"> · </span>Olá, ${usuario}` : ''}`, $('hello'));
  pintaSync(); tudo(); irPara(ui.view, ui.maisTela);
  carregaListas(); carregaIAs(); carregaUso(); carregaVoz(); carregaMemoria();
  // A Reposição olha o dia de hoje: com a página aberta de um dia para o outro, o cartão aparece ao voltar a ela
  document.addEventListener('visibilitychange', repVoltou);
  setInterval(repVoltou, 600000);
  if (MODO === 'addon'){
    testaIA('fotos');
    acompanhaBusca(true);
    if (!NOVO){  // A janela do CorrerIA só cadastra (a lista que chega do Home Assistant não é o que a pessoa pôs)
      sincronizaAgora();
      setInterval(function(){ if (!document.hidden) puxaEstado(); }, 45000);
    }
  }
  if (NOVO) abreNovo();
  if (TOQUE_CEDO){ var cedo = TOQUE_CEDO; setTOQUE_CEDO(null); if (cedo.isConnected && !cedo.disabled) cedo.click(); }
}
function usarExemplo(){
  setMODO('exemplo'); setD(EX); setExemplo(true); indexa();
  setEstado(normaliza(lerLocal(KEY) || EX.config_exemplo)); renderTables(null); iniciar();
}
/* Dentro do Home Assistant, o Exemplo nunca. Sem resposta, a tela diz «Sem conexão com o Home Assistant.», sem nada que grave, e tenta de novo
   sozinha. Só a página solta (um arquivo, ou um endereço sem servidor do app: a 1ª resposta é um 404 ou outra página) usa o Exemplo. */
var NO_HA = location.pathname.indexOf('/hassio_ingress/') >= 0, CARGA_VEZ = 0, CARGA_T = null;
function telaCarga(qual){  // '': os dados chegaram; 'caiu': sem conexão; 'de novo': a logo da abertura outra vez
  var cls = document.documentElement.classList;
  cls.toggle('sem-dados', !!qual); cls.toggle('caiu', qual === 'caiu');
  opening(qual === 'de novo');
  if (qual === 'caiu') $('cargaTxt').textContent = semHA(true);
  $('v-carga').hidden = $('cargaAcao').hidden = qual !== 'caiu';
}
// o toque de antes de os dados chegarem (o + logo ao abrir) espera por eles: o iniciar() toca de novo
document.addEventListener('click', function(e){
  if (estado || !e.target.closest || e.target.closest('#v-carga')) return;
  e.stopImmediatePropagation(); e.preventDefault();
  setTOQUE_CEDO(e.target.closest('button, a') || TOQUE_CEDO);
}, true);
$('cargaTentar').addEventListener('click', function(){ telaCarga('de novo'); carrega(); });
window.addEventListener('online', function(){ if (!estado) carrega(); });
document.addEventListener('visibilitychange', function(){ if (!document.hidden && !estado && CARGA_T) carrega(); });
function carrega(){
  clearTimeout(CARGA_T); CARGA_T = null;
  if (location.protocol === 'file:'){ usarExemplo(); return; }
  if (CARGA_VEZ++){ if (ctrl) ctrl.abort(); ctrl = window.AbortController ? new AbortController() : null; }
  var vez = CARGA_VEZ, meu = ctrl, limite = setTimeout(function(){ if (meu) meu.abort(); }, 20000);
  fetch('api/estado', {headers:{Accept:'application/json'}, cache:'no-store', signal:meu ? meu.signal : undefined})
    .then(function(r){
      if (r.ok && (r.headers.get('content-type') || '').indexOf('json') >= 0) return r.json();
      if (!NO_HA && vez === 1 && (r.ok || r.status === 404)) return null;
      throw new Error('sem resposta');
    })
    .then(function(api){ clearTimeout(limite); if (estado || vez !== CARGA_VEZ) return; if (api) chegou(api); else usarExemplo(); },
      function(){ clearTimeout(limite); if (estado || vez !== CARGA_VEZ) return; telaCarga('caiu'); CARGA_T = setTimeout(carrega, 5000); });
}
function chegou(api){
    setMODO('addon'); setUsuario(api.usuario || null); setCOMP(api.comparacoes || {}); setLOJAS_CARRINHO(arr(api.carrinho)); setCLUBES_BEN(api.clubes || {}); setCLUBES(api.nomes_dos_clubes); setBUSCAS_SITE(api.buscas || {}); setSIM_SALVOS(api.similares || {}); setPARECIDOS(api.parecidos || {}); setPROCURADOS(api.procurados || {}); setPRECOS_DIA(api.precos_dia || {}); setBAIXAS(api.baixas || {}); setAMADOS(api.amados || {}); guardaGratis(api.farmacia_popular); setCORRERIA_ST(api.correria || null); setRECLAME_ON(!!api.reclame_aqui); setSEM_RESPOSTA(api.sem_resposta || {}); setPELA_API(arr(api.pela_api));
    pintaAtalho(api.atalho);
    useStores(api.lojas_online); useFlyers(api.folhetos);
    // Sem uma busca ainda, as ofertas do Exemplo são só para ver; a casa nova começa vazia (o Exemplo virava a lista dela no 1º Salvar)
    setD(api.ofertas && api.ofertas.categorias ? api.ofertas : EX); setExemplo(D === EX); indexa();
    setSEM_BANCO(!!api.sem_banco); pintaDados(api.dados); renderTables(arr(api.tabelas));
    setEstado(normaliza(api.config)); setBASE(copia(estado));
    var pend = NOVO ? null : lerLocal(KEY_PEND);
    if (pend && pend.base && pend.estado){  // o app fechou com uma mudança por salvar: ela entra por cima do que o servidor tem
      setEstado(normaliza(juntaTres(pend.base, pend.estado, BASE))); estado.rev = BASE.rev;
      setPOR_SALVAR(igual(copia(estado), BASE) ? 0 : Number(pend.n) || 1);
    }
    iniciar(); carregaRotas(); mandaPagos();
    if (pend){ guardaPend(); pintaPorSalvar(); tentaSalvar(); }
    if (api.gostos_depois) setTimeout(function(){ recarrega(null, true); }, 8000);
}
// Dentro do Home Assistant, o add-on responde em api/estado.
var ctrl = window.AbortController ? new AbortController() : null;
carrega();
