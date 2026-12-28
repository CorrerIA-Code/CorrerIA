/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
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
  }).observe(document.body, { childList: true, subtree: true });
  $('hello').innerHTML = '<button type="button" class="brand marca" data-acao="agora" tabindex="-1" aria-label="Ir para o Agora" title="Agora">' + ICONE_APP + 'Econom<span>IA</span></button>' + (usuario ? '<span class="eb-sep"> · </span>Olá, ' + esc(usuario) : '');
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
  if (TOQUE_CEDO){ var cedo = TOQUE_CEDO; TOQUE_CEDO = null; if (cedo.isConnected && !cedo.disabled) cedo.click(); }
}
function usarExemplo(){
  MODO = 'exemplo'; D = EX; exemplo = true; indexa();
  estado = normaliza(lerLocal(KEY) || EX.config_exemplo); iniciar();
}
/* Dentro do Home Assistant, o Exemplo nunca. Sem resposta, a tela diz «Sem conexão com o Home Assistant.», sem nada que grave, e tenta de novo
   sozinha. Só a página solta (um arquivo, ou um endereço sem servidor do app: a 1ª resposta é um 404 ou outra página) usa o Exemplo. */
var NO_HA = location.pathname.indexOf('/hassio_ingress/') >= 0, CARGA_VEZ = 0, CARGA_T = null, TOQUE_CEDO = null;
function telaCarga(qual){  // '': os dados chegaram; 'caiu': sem conexão
  var cls = document.documentElement.classList;
  cls.toggle('sem-dados', !!qual); cls.toggle('caiu', qual === 'caiu');
  $('v-carga').hidden = !qual;
  $('cargaTxt').textContent = qual === 'caiu' ? semHA(true) : 'Carregando…';
  $('cargaAcao').hidden = qual !== 'caiu';
}
// o toque de antes de os dados chegarem (o + logo ao abrir) espera por eles: o iniciar() toca de novo
document.addEventListener('click', function(e){
  if (estado || !e.target.closest || e.target.closest('#v-carga')) return;
  e.stopImmediatePropagation(); e.preventDefault();
  TOQUE_CEDO = e.target.closest('button, a') || TOQUE_CEDO;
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
    MODO = 'addon'; usuario = api.usuario || null; COMP = api.comparacoes || {}; LOJAS_CARRINHO = arr(api.carrinho); CLUBES_BEN = api.clubes || {}; BUSCAS_SITE = api.buscas || {}; SIM_SALVOS = api.similares || {}; PARECIDOS = api.parecidos || {}; PROCURADOS = api.procurados || {}; PRECOS_DIA = api.precos_dia || {}; BAIXAS = api.baixas || {}; AMADOS = api.amados || {}; guardaGratis(api.farmacia_popular); CORRERIA_ST = api.correria || null; RECLAME_ON = !!api.reclame_aqui; SEM_RESPOSTA = api.sem_resposta || {}; PELA_API = arr(api.pela_api);
    pintaAtalho(api.atalho);
    // Sem uma busca ainda, as ofertas do Exemplo são só para ver; a casa nova começa vazia (o Exemplo virava a lista dela no 1º Salvar)
    D = api.ofertas && api.ofertas.categorias ? api.ofertas : EX; exemplo = D === EX; indexa();
    SEM_BANCO = !!api.sem_banco; pintaDados(api.dados);
    estado = normaliza(api.config); BASE = copia(estado);
    var pend = NOVO ? null : lerLocal(KEY_PEND);
    if (pend && pend.base && pend.estado){  // o app fechou com uma mudança por salvar: ela entra por cima do que o servidor tem
      estado = normaliza(juntaTres(pend.base, pend.estado, BASE)); estado.rev = BASE.rev;
      POR_SALVAR = igual(copia(estado), BASE) ? 0 : Number(pend.n) || 1;
    }
    iniciar(); carregaRotas(); mandaPagos();
    if (pend){ guardaPend(); pintaPorSalvar(); tentaSalvar(); }
    if (api.gostos_depois) setTimeout(function(){ recarrega(null, true); }, 8000);
}
// Dentro do Home Assistant, o add-on responde em api/estado.
var ctrl = window.AbortController ? new AbortController() : null;
carrega();
