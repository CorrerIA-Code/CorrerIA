/* Salvar as mudanças: juntar com o que outra pessoa mudou, a fila e o Desfazer. */
import { OUT_MARK, OFFLINE, noHA, toast } from "../api/server.js";
import { reloads } from "../api/search.js";
import { dataAs } from "../helpers/format.js";
import { renderBackups } from "../screens/backups.js";
import { drawIcon } from "../components/icons.js";
import { renderList } from "../screens/list.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html } from "../shared/lit.js";
import { NEW, $ } from "./boot.js";
import { backup, mergeThree, settleRemoved } from "./merge.js";
import { asksFromList, everything } from "./navigation.js";
import { newSaved } from "./new-from-correria.js";
import { FP } from "./server-data.js";
import { KEY, MODE, PAGE, state, writeLocal, normalizes, setState } from "./state.js";

/* O que a pessoa muda não se perde. A BASE é o config como o servidor o tem; o que ela mudou desde então entra por cima do que outro aparelho gravou
   (mergeThree), sem recusar o toque. Um Salvar por vez: o que muda durante um vai no seguinte. Sem rede, a mudança fica na tela e neste aparelho
   (KEY_PEND), com a linha «Sem conexão: 1 mudança por salvar.» no alto, e vai sozinha quando a rede volta, também depois de fechar e abrir o app. */
export var BASE = null, QUEUE = [], RECORDING = false, UNSAVED = 0, SAVE_ERROR = false, saveT = null, KEY_PEND = 'ofertas-bairro:por-salvar';
export function setTOSAVE(v) { return (UNSAVED = v); }
export function setBASE(v) { return (BASE = v); }
export var IC_OFFLINE = desenhoSvg(icons.WIFI_OFF);
// o config que o servidor mandou vira a tela: inteiro (abrir, restaurar, Começar do zero) ou com o que mudei desde a BASE
export function adopts(cfg){ setState(normalizes(cfg)); setBASE(backup(state)); setTOSAVE(0); SAVE_ERROR = false; storePend(); renderUnsaved(); }
/* O arquivo dos dados que estragou. O app voltou sozinho à última versão boa (o aviso fica até alguém da casa tocar em Entendi) ou, sem nenhuma, não
   grava nada por cima até restaurar, importar ou começar do zero; até lá, o Exportar e o Criar backup, que guardariam uma casa vazia, ficam
   apagados. */
export var DATA = {}, NO_BANK = false, CAN_IMPORT = false;
export function setIMPORT(v) { return (CAN_IMPORT = v); }
export function setNOBANK(v) { return (NO_BANK = v); }  // NO_BANK: os dados não passaram para o banco
export function renderData(d){
  DATA = d || {};
  var no = !!DATA.nao_abriu, owner = manages(), how = owner ? 'Restaure um backup ou importe um arquivo.' : 'Quem administra pode restaurar uma versão.';
  ['cfgImportar', 'cfgVersoes', 'cfgZerar', 'get-started-imp', 'export-back', 'backup-see', 'export-bank-li'].forEach(function(id){ $(id).hidden = !owner; });
  $('backup-see').parentNode.classList.toggle('two-cols', owner);  // sozinho, o Criar backup é como os outros botões da aba
  $('data-how-to').textContent = how;
  $('dadosAviso').hidden = !no && !DATA.voltou;
  $('data-txt').textContent = no ? 'Não consegui abrir os dados guardados. Nada foi apagado. ' + how
    : DATA.voltou ? 'O arquivo dos dados estragou. Voltei à versão de ' + dataAs(DATA.voltou).replace(' às ', ', ') + '. O que mudou depois dela se perdeu.' : '';
  $('data-got-it').hidden = no; $('data-see').hidden = no || !owner;
  $('data-backups').hidden = !no || !owner; $('dadosNao').hidden = !no; $('semBanco').hidden = no || !NO_BANK;
  $('data-got-it').parentNode.hidden = no && !owner;
  ['export-xlsx', 'export-json', 'export-bank'].forEach(function(id){
    var a = $(id);
    if (!a.dataset.href) a.dataset.href = a.getAttribute('href');
    if (no){ a.removeAttribute('href'); a.setAttribute('aria-disabled', 'true'); }
    else { a.setAttribute('href', a.dataset.href); a.removeAttribute('aria-disabled'); }
  });
  renderBackups();
}
// o Restaurar: o que a pessoa mudou enquanto os dados não abriam entra por cima do que voltou
export function didRestore(cfg){
  if (DATA.nao_abriu && UNSAVED){ mergeWith(cfg); save(false); } else adopts(cfg);
  renderData({});
}
export function mergeWith(cfg){
  var theirs = backup(normalizes(cfg));
  var mine = backup(state);
  setState(normalizes(BASE ? settleRemoved(BASE, [mine, theirs], backup(mergeThree(BASE, mine, theirs))) : theirs));
  state.rev = theirs.rev; setBASE(theirs);
}
// gravado por outra rota (a cor, a ordem dos Gráficos): a BASE também tem
export function writtenElsewhere(fields, rev){
  if (BASE) Object.keys(fields).forEach(function(k){ BASE[k] = fields[k]; });
  if (rev && rev === state.rev + 1){ state.rev = rev; if (BASE) BASE.rev = rev; }
}
export function storePend(){
  if (NEW) return;  // a janela do CorrerIA diz que não salvou, e a pessoa tenta de novo lá
  if (UNSAVED || RECORDING) writeLocal(KEY_PEND, {n:UNSAVED || 1, base:BASE, estado:state});
  else { try { localStorage.removeItem(KEY_PEND); } catch { /* sem o armazenamento */ } }
}
export function renderUnsaved(){
  var m = $('by-save'), n = UNSAVED;
  m.hidden = !n;
  draw(n ? html`<div class="route-notice ra-line ra-err">${drawIcon(SAVE_ERROR ? desenhoSvg(icons.CIRCLE_ALERT) : IC_OFFLINE, 'ra-ic')}<span class="ra-t">${
    SAVE_ERROR ? 'O ' + ofHome().onde + ' não gravou' : OUT_MARK === 'app' ? 'O EconomIA não respondeu' : OUT_MARK === 'sessao' ? OFFLINE.sessao[0].slice(0, -1) : 'Sem conexão'}: ${n}${n === 1 ? ' mudança' : ' mudanças'} por salvar.</span></div>` : '', m);
}
export function save(msg){  // devolve a promessa (o Buscar similares busca depois de gravar)
  if (MODE === 'addon') return new Promise(function(isReady){ QUEUE.push({msg:msg, pronto:isReady}); writeQueue(); });
  var wrote = writeLocal(KEY, state);
  if (msg !== false) toast(wrote ? (msg || 'Salvo') : 'Salvo só até fechar a página');
  newSaved(true);
  return Promise.resolve();
}
var AFTER = [];  // O aviso que não pode sumir embaixo do «Adicionado à lista» espera o Salvar que está indo
export function afterWrite(fn){ if (RECORDING) AFTER.push(fn); else fn(); }
function writeQueue(){
  if (RECORDING || !QUEUE.length) return;
  var batch = QUEUE, mineList = batch.filter(function(x){ return !x.denovo; }).length;
  QUEUE = []; RECORDING = true; clearTimeout(saveT);
  sendConfig(0).then(function(x){
    RECORDING = false;
    if (x.como === 'cai' && !NEW){
      // Por cima do aviso com o Desfazer, não: a linha do alto já diz que a mudança espera
      if (mineList && !$('toast').classList.contains('with-action')) toast(x.erro || (OUT_MARK === 'sessao' ? noHA() : OUT_MARK === 'app' ? 'O EconomIA não respondeu. A mudança vai sozinha daqui a pouco.' : 'Sem conexão. A mudança vai quando a conexão voltar.'));
      setTOSAVE(UNSAVED + (mineList)); SAVE_ERROR = !!x.erro;
      saveT = setTimeout(trySave, x.erro ? 20000 : 5000);
    } else if (x.como === 'ok' || x.como === 'junto'){
      setTOSAVE(0); SAVE_ERROR = false;
      var ms = batch.map(function(y){ return y.msg; }).filter(function(m){ return m !== false; });  // false: sem aviso
      if (x.como === 'junto') toast('Salvo, junto com o que mudou em outro lugar');
      else if (ms.length) toast(ms[ms.length - 1] || 'Salvo');
    } else toast(x.erro || (x.como === 'cai' ? noHA() : 'Não consegui salvar. Tente de novo.'));
    storePend(); renderUnsaved(); asksFromList();
    newSaved(x.como === 'ok' || x.como === 'junto');
    batch.forEach(function(y){ y.pronto(); });
    writeQueue();
    if (!RECORDING) AFTER.splice(0).forEach(function(f){ f(); });
  });
}
function sendConfig(occasion){
  var wasDone = backup(state), goes = backup(wasDone), c = window.AbortController ? new AbortController() : null, t = setTimeout(function(){ if (c) c.abort(); }, 20000);
  if (CAN_IMPORT) goes.importar = true;  // o único Salvar que grava por cima do arquivo que não abriu
  return fetch('api/config', {method:'PUT', headers:{'Content-Type':'application/json', 'X-Pagina':PAGE}, body:JSON.stringify(goes), signal:c ? c.signal : undefined})
    .then(function(r){
      if (r.status === 409 && occasion < 6) return r.json().then(function(j){  // outro aparelho gravou antes: o que mudei entra por cima e vai de novo
        mergeWith(j.config); everything();
        return sendConfig(occasion + 1);
      });
      if (r.ok) return r.json().then(function(j){
        var moved = BASE && BASE.cep !== wasDone.cep;
        setBASE(wasDone);
        BASE.rev = state.rev = Number(j && j.config && j.config.rev) || state.rev;
        // o que o servidor põe no item novo: quem pôs, e o pedido de quem só pede
        if (j && j.config && JSON.stringify(backup(normalizes(j.config)).lista) !== JSON.stringify(wasDone.lista)){ mergeWith(j.config); everything(); }
        if (CAN_IMPORT){ CAN_IMPORT = false; renderData({}); everything(); }
        if (moved) reloads(null, true);  // o que as buscas trouxeram é da casa antiga
        if (j && j.de_graca && JSON.stringify(j.de_graca) !== JSON.stringify(FP.itens)){ FP.itens = j.de_graca; renderList(); }  // O item que entrou agora
        return {como:occasion ? 'junto' : 'ok'};
      });
      // o Home Assistant sem o app (reiniciando) ou o disco cheio: a mudança espera; o que ele recusa, não
      var waits = r.status >= 500 || r.status === 401 || r.status === 404;
      return r.json().catch(function(){ return null; }).then(function(j){ return {como:waits ? 'cai' : 'recusa', erro:(j && j.erro) || ''}; });
    })
    .catch(function(){ return {como:'cai', erro:''}; })
    .then(function(x){ clearTimeout(t); return x; });
}
export function trySave(){
  if (!UNSAVED || RECORDING || !state) return;
  QUEUE.push({msg:'Salvo', denovo:true, pronto:function(){}}); writeQueue();
}
window.addEventListener('online', trySave);
document.addEventListener('visibilitychange', function(){ if (!document.hidden) trySave(); });
window.addEventListener('pagehide', function(){ if (state && MODE === 'addon' && (RECORDING || UNSAVED)) storePend(); });

// ---------- regras ----------
