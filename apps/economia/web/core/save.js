/* Salvar as mudanças: juntar com o que outra pessoa mudou, a fila e o Desfazer. */
import { BASE, QUEUE, OUT_MARK, OFFLINE, RECORDING, IC_OFFLINE, KEY_PEND, UNSAVED, SAVE_ERROR, backup, isEqual, mergeThree, saveT, noHA, setBASE, setQUEUE, setRECORDING, setTOSAVE, setSAVEERROR, setSaveT, has, toast } from "../api/server.js";
import { reloads } from "../api/search.js";
import { norm, todayISO } from "../helpers/format.js";
import { radiusOf } from "../helpers/offers.js";
import { dataAs, renderBackups } from "../screens/backups.js";
import { FP } from "../screens/benefits.js";
import { renderList } from "../screens/list.js";
import { regional } from "../screens/offers.js";
import { storeKey, simDelivery, mktOf } from "../screens/stores.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html } from "../shared/lit.js";
import { $, NEW, arr } from "./boot.js";
import { asksFromList, everything } from "./navigation.js";
import { newSaved } from "./new-from-correria.js";
import { G, TWIN_ONE, KEY, STORE, MODE, PAGE, state, writeLocal, normalizes, setState } from "./state.js";

// cada chave: mudada só por um, fica a dele; tirada por um e intacta no outro, sai; mudada pelos dois, junta (e, no valor, fica o meu)
function mergeKey(b, m, d, k, where){
  if (has(m, k) && has(d, k)) return mergeThree(b[k], m[k], d[k], where);
  var o = has(m, k) ? m : d;
  return has(b, k) && isEqual(o[k], b[k]) ? undefined : o[k];
}
export function mergeKeys(b, m, d, where){
  var o = {};
  Object.keys(d).concat(Object.keys(m)).forEach(function(k){
    if (has(o, k)) return;
    var v = mergeKey(b, m, d, k, where ? where + '.' + k : k);
    if (v !== undefined) o[k] = v;
  });
  return where === 'reposicao' ? latestCount(o, m, d) : o;
}
// A Reposição recomeçada nos dois lados conta da compra mais nova, e não da que chegou por último: a marcada sem sinal é mais antiga
function latestCount(o, m, d){
  if (!m.desde || !d.desde || m.desde === d.desde || o.desde !== m.desde || m.desde > d.desde) return o;
  o.desde = d.desde;
  if (d.vezes) o.vezes = d.vezes; else delete o.vezes;
  return o;
}
// O item que um tirou da lista e o outro só comprou continua fora: a compra vai para o Histórico dele, e o item não volta sozinho
var PURCHASE_FIELDS = ['compras', 'levou'];
function settleRemoved(base, sides, merged){
  var find = function(l, k){ return arr(l).filter(function(x){ return norm(x.produto) === k; })[0]; };
  arr(base && base.lista).forEach(function(stale){
    var k = norm(stale.produto), kept = sides.filter(function(s){ return find(s.lista, k); });
    if (kept.length !== 1) return;
    var item = find(kept[0].lista, k), rest = function(x){ var o = Object.assign({}, x); PURCHASE_FIELDS.forEach(function(f){ delete o[f]; }); return o; };
    if (!isEqual(rest(item), rest(stale))) return;
    var i = merged.lista.findIndex(function(x){ return norm(x.produto) === k; }); if (i < 0) return;
    merged.lista.splice(i, 1);
    var h = find(merged.historico, k);
    if (!h){ h = Object.assign({}, item, {saiu:todayISO()}); delete h.listas; delete h.desde; merged.historico.push(h); return; }
    h.compras = arr(h.compras).concat(arr(item.compras).filter(function(d){ return arr(h.compras).indexOf(d) < 0; })).sort();
    if (item.levou) h.levou = Object.assign({}, item.levou, h.levou);
  });
  return merged;
}
function listKeys(l){  // cada coisa da lista pela chave dela: o id, o produto, o nome (com a categoria) ou o próprio valor
  var o = {}, ks = [];
  l.forEach(function(x){
    var ob = x && typeof x === 'object', n = ob ? x.produto || x.nome : '', k = !ob ? 'v:' + JSON.stringify(x)
      : x.id ? 'i:' + x.id : n ? 'n:' + (norm(n) || String(n).toLowerCase()) + '|' + (x.categoria || '') : 'o:' + JSON.stringify(x), i = 1, k0 = k;
    while (has(o, k)) k = k0 + '#' + (++i);
    o[k] = x; ks.push(k);
  });
  return {o:o, ks:ks};
}
export function mergeList(base, myOne, theirs, where){
  var B = listKeys(base), M = listKeys(myOne), D3 = listKeys(theirs), v = {}, exit = [];
  M.ks.concat(D3.ks).forEach(function(k){ if (!has(v, k)) v[k] = mergeKey(B.o, M.o, D3.o, k, where); });
  var inThree = function(l){ return l.filter(function(k){ return has(B.o, k) && has(M.o, k) && has(D3.o, k); }).join('\n'); };
  var guide = inThree(M.ks) !== inThree(B.ks) ? M : D3, other = guide === M ? D3 : M;  // a ordem é a minha se fui eu que a mudei
  guide.ks.forEach(function(k){ if (v[k] !== undefined) exit.push(k); });
  other.ks.forEach(function(k, i){  // o que só o outro tem entra logo depois de quem vinha antes dele
    if (has(guide.o, k) || v[k] === undefined) return;
    var j = i - 1; while (j >= 0 && exit.indexOf(other.ks[j]) < 0) j--;
    exit.splice(j < 0 ? 0 : exit.indexOf(other.ks[j]) + 1, 0, k);
  });
  return exit.map(function(k){ return v[k]; });
}
// o config que o servidor mandou vira a tela: inteiro (abrir, restaurar, Começar do zero) ou com o que mudei desde a BASE
export function adopts(cfg){ setState(normalizes(cfg)); setBASE(backup(state)); setTOSAVE(0); setSAVEERROR(false); storePend(); renderUnsaved(); }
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
  ['export-xlsx', 'export-json', 'export-of', 'export-bank'].forEach(function(id){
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
  draw(n ? html`<div class="route-notice ra-line ra-err"><svg class="ra-ic" viewBox="0 0 24 24" aria-hidden="true">${SAVE_ERROR ? desenhoSvg(icons.CIRCLE_ALERT) : IC_OFFLINE}</svg><span class="ra-t">${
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
  setQUEUE([]); setRECORDING(true); clearTimeout(saveT);
  sendConfig(0).then(function(x){
    setRECORDING(false);
    if (x.como === 'cai' && !NEW){
      // Por cima do aviso com o Desfazer, não: a linha do alto já diz que a mudança espera
      if (mineList && !$('toast').classList.contains('with-action')) toast(x.erro || (OUT_MARK === 'sessao' ? noHA() : OUT_MARK === 'app' ? 'O EconomIA não respondeu. A mudança vai sozinha daqui a pouco.' : 'Sem conexão. A mudança vai quando a conexão voltar.'));
      setTOSAVE(UNSAVED + (mineList)); setSAVEERROR(!!x.erro);
      setSaveT(setTimeout(trySave, x.erro ? 20000 : 5000));
    } else if (x.como === 'ok' || x.como === 'junto'){
      setTOSAVE(0); setSAVEERROR(false);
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
export function isTracking(id){
  if (state.lojas.ignorar.indexOf(id) >= 0) return false;
  if (G[id] && G[id].cat === 'online'){  // desligados em Online: o marketplace fora da busca e os mercados da região
    if (regional(id) && !state.online.mercados_entrega) return false;
    var mk = mktOf(G[id].nome);
    if (mk && state.online.marketplaces.indexOf(mk) < 0) return false;
    var lr = STORE[id];  // O site disse que não entrega no CEP e você não confirmou
    if (regional(id) && lr && lr.entrega && lr.entrega.atende === false && !simDelivery(id)) return false;
  }
  if (state.lojas.manter.indexOf(id) >= 0) return true;
  var l = STORE[id];
  if (!l && G[id] && G[id].cat !== 'online'){  // a rede ficou sem loja (o mapa tirou: de outra categoria ou duplicada)
    var gm = TWIN_ONE[G[id].cat + '|' + storeKey(G[id].nome)];
    return gm && gm !== id ? isTracking(gm) : false;
  }
  return l ? (l.distancia_km == null || l.distancia_km <= radiusOf(id)) : true;
}
