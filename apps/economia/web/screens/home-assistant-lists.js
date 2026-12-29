/* As listas do Home Assistant. */
import { GRAVANDO, toastSozinho } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { juntaCom, pintaDados, salvar, setSEM_BANCO } from "../core/save.js";
import { MODO, estado } from "../core/state.js";
import { quando } from "../helpers/format.js";
import { desenhar, html, juntar } from "../shared/lit.js";
import { pintaCorreria, setCORRERIA_ST } from "./settings-options.js";

// lista do Home Assistant
var LISTAS_HA = null, ultimoSync = null;
export function carregaListas(){
  if (MODO !== 'addon'){
    LISTAS_HA = [{id:'todo.shopping_list', nome:'Lista de compras'}, {id:'todo.compras', nome:'Compras (Google Tasks)'}];
    pintaSyncUI(); return;
  }
  fetch('api/todos', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    LISTAS_HA = arr(j.listas); pintaSyncUI();
    if (j.erro) $('syncInfo').textContent = j.erro;
  }).catch(function(){ LISTAS_HA = []; pintaSyncUI(); });
}
function pintaSyncInfo(){
  var el = $('syncInfo'), st = ultimoSync;
  if (!estado.sync.ativo){ el.textContent = ''; return; }
  if (MODO !== 'addon'){ el.textContent = ''; return; }
  if (st && st.erro){ el.textContent = st.erro; return; }
  el.textContent = st && st.ultima ? 'Conferida ' + quando(st.ultima) + '.' : '';
}
export function pintaSyncUI(){
  var sel = $('syncEnt'), s = estado.sync, listas = LISTAS_HA || [];
  $('syncDesc').hidden = !s.ativo;  // "o que entrar lá aparece aqui" só sincronizando
  var opts = juntar(html`<option value="">Não sincronizar</option>`, listas.map(function(l){ return html`<option value="${l.id}">${l.nome}</option>`; }));
  opts = juntar(opts, (s.entidade && !listas.some(function(l){ return l.id === s.entidade; })) ? html`<option value="${s.entidade}">${s.entidade}</option>` : '');
  desenhar(opts, sel);
  sel.value = s.ativo ? s.entidade : '';
  $('syncNovos').checked = s.enviar_novos; $('syncAcabando').checked = s.enviar_acabando;
  $('syncNovos').disabled = $('syncAcabando').disabled = !s.ativo;
  pintaSyncInfo();
}
export function puxaEstado(){
  if (MODO !== 'addon') return;
  fetch('api/estado', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(api){
    if (api.sync){ ultimoSync = api.sync; pintaSyncInfo(); }
    if (api.correria){ setCORRERIA_ST(api.correria); pintaCorreria(); }
    setSEM_BANCO(!!api.sem_banco);
    if (api.dados) pintaDados(api.dados);  // o Entendi de outro aparelho
    // Com um Salvar a caminho, a resposta dele já traz (ou junta) o que chegou
    if (GRAVANDO || !api.config || !(Number(api.config.rev) > estado.rev)) return;
    juntaCom(api.config); tudo();
    toastSozinho('Sua lista foi atualizada ' + ({CorrerIA:'pelo CorrerIA', InventarIA:'pelo InventarIA', CronologIA:'pelo CronologIA', 'Home Assistant':'pelo Home Assistant'}[api.config.mudou_por] || 'em outro aparelho'));
  }).catch(function(){});
}
export function sincronizaAgora(){
  if (MODO !== 'addon') return;
  if (!estado.sync.ativo) return puxaEstado();
  fetch('api/sincronizar-lista', {method:'POST'}).then(function(){ puxaEstado(); }).catch(function(){});
}
$('syncEnt').addEventListener('change', function(){
  estado.sync.entidade = this.value; estado.sync.ativo = !!this.value;
  salvar(this.value ? 'Sincronizando com ' + this.options[this.selectedIndex].text : 'Sincronização desligada');
  pintaSyncUI();
  if (this.value) setTimeout(sincronizaAgora, 1500);
});
$('syncNovos').addEventListener('change', function(){ estado.sync.enviar_novos = this.checked; salvar(); });
$('syncAcabando').addEventListener('change', function(){ estado.sync.enviar_acabando = this.checked; salvar(); });
document.addEventListener('visibilitychange', function(){ if (!document.hidden) sincronizaAgora(); });
