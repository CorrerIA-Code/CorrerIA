/* As listas do Home Assistant. */
import { reloads } from "../api/search.js";
import { RECORDING, toastAlone } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { mergeWith, renderData, save, setNOBANK } from "../core/save.js";
import { MODE, state } from "../core/state.js";
import { when } from "../helpers/format.js";
import { draw, html, doMerge } from "../shared/lit.js";
import { renderCorreria, setCORRERIAST } from "./settings-options.js";

// lista do Home Assistant
var HA_LISTS = null, lastSync = null;
export function loadsLists(){
  if (MODE !== 'addon'){
    HA_LISTS = [{id:'todo.shopping_list', nome:'Lista de compras'}, {id:'todo.compras', nome:'Compras (Google Tasks)'}];
    renderSyncUI(); return;
  }
  fetch('api/todos', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    HA_LISTS = arr(j.listas); renderSyncUI();
    if (j.erro) $('syncInfo').textContent = j.erro;
  }).catch(function(){ HA_LISTS = []; renderSyncUI(); });
}
function renderSyncInfo(){
  var el = $('syncInfo'), st = lastSync;
  if (!state.sync.ativo){ el.textContent = ''; return; }
  if (MODE !== 'addon'){ el.textContent = ''; return; }
  if (st && st.erro){ el.textContent = st.erro; return; }
  el.textContent = st && st.ultima ? 'Conferida ' + when(st.ultima) + '.' : '';
}
export function renderSyncUI(){
  var sel = $('sync-incoming'), s = state.sync, allLists = HA_LISTS || [];
  $('syncDesc').hidden = !s.ativo;  // "o que entrar lá aparece aqui" só sincronizando
  var opts = doMerge(html`<option value="">Não sincronizar</option>`, allLists.map(function(l){ return html`<option value="${l.id}">${l.nome}</option>`; }));
  opts = doMerge(opts, (s.entidade && !allLists.some(function(l){ return l.id === s.entidade; })) ? html`<option value="${s.entidade}">${s.entidade}</option>` : '');
  draw(opts, sel);
  sel.value = s.ativo ? s.entidade : '';
  $('sync-new').checked = s.enviar_novos; $('sync-ending').checked = s.enviar_acabando;
  $('sync-new').disabled = $('sync-ending').disabled = !s.ativo;
  renderSyncInfo();
}
function asksFor(route){ return fetch(route, {cache:'no-store'}).then(function(r){ return r.json(); }); }
// Com um Salvar a caminho, a resposta dele já traz (ou junta) o que chegou
function isNewer(rev){ return !RECORDING && Number(rev) > state.rev; }
/* A cada 45 segundos, com a tela à vista: pergunta só a revisão, e a casa inteira só quando ela é maior que a daqui. A sincronização, o CorrerIA e o
   aviso dos dados mudam sem mexer na revisão: vêm na própria pergunta. O andamento da busca é do followSearch, de 3 em 3 segundos. */
export function pullState(){
  if (MODE !== 'addon') return;
  asksFor('api/rev').then(function(now){
    if (now.sync){ lastSync = now.sync; renderSyncInfo(); }
    if (now.correria){ setCORRERIAST(now.correria); renderCorreria(); }
    setNOBANK(!!now.sem_banco);
    if (now.dados) renderData(now.dados);  // o Entendi de outro aparelho
    return isNewer(now.rev) ? asksFor('api/estado').then(bringsList) : null;
  }).catch(function(){});
}
function bringsList(api){
  if (!api.config || !isNewer(api.config.rev)) return;
  var cep = state.cep;
  mergeWith(api.config); everything();
  if (cep !== state.cep) reloads(null, true);
  toastAlone('Sua lista foi atualizada ' + ({CorrerIA:'pelo CorrerIA', InventarIA:'pelo InventarIA', CronologIA:'pelo CronologIA', 'Home Assistant':'pelo Home Assistant'}[api.config.mudou_por] || 'em outro aparelho'));
}
export function syncNow(){
  if (MODE !== 'addon') return;
  if (!state.sync.ativo) return pullState();
  fetch('api/sincronizar-lista', {method:'POST'}).then(function(){ pullState(); }).catch(function(){});
}
$('sync-incoming').addEventListener('change', function(){
  state.sync.entidade = this.value; state.sync.ativo = !!this.value;
  save(this.value ? 'Sincronizando com ' + this.options[this.selectedIndex].text : 'Sincronização desligada');
  renderSyncUI();
  if (this.value) setTimeout(syncNow, 1500);
});
$('sync-new').addEventListener('change', function(){ state.sync.enviar_novos = this.checked; save(); });
$('sync-ending').addEventListener('change', function(){ state.sync.enviar_acabando = this.checked; save(); });
document.addEventListener('visibilitychange', function(){ if (!document.hidden) syncNow(); });
