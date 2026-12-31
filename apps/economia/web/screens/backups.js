/* Os backups, as versões anteriores e o Importar. */
import { reloads } from "../api/search.js";
import { errorMsg, noHA, toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { DLG, openDialog, dialogBody, closeDialog } from "../components/window.js";
import { $, EX, arr } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { DATA, adopts, renderData, didRestore, save } from "../core/save.js";
import { MODE, state, indexes, setD, setSample } from "../core/state.js";
import { ofHome } from "../shared/house.js";
import * as icons from "../shared/icon-set.js";
import { attrs, desenhoSvg, asText, draw, html, nothing, travar, valorVivo } from "../shared/lit.js";
import { backupEvery, HISTORY_NUMBERS, numberFields, USAGE_NUMBERS, VOICE_NUMBERS } from "../shared/number-field.js";
import { jsonResponse, noResponseTxt, tryHere } from "./fuel.js";
import { setCOMP } from "./offers.js";
import { renderSync } from "./settings-house.js";

var fmtDataAs = new Intl.DateTimeFormat('pt-BR', {day:'2-digit', month:'2-digit', year:'numeric', hour:'2-digit', minute:'2-digit'});
export function dataAs(iso){ var p = {}; fmtDataAs.formatToParts(new Date(iso)).forEach(function(x){ p[x.type] = x.value; }); return p.day + '/' + p.month + '/' + p.year + ' às ' + p.hour + ':' + p.minute; }
var ICO_REST = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ARCHIVE_RESTORE)}</svg>`;
var ICO_X = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg>`;
// chave e i: o botão da linha i leva data-<chave>="i", e na pergunta data-<chave>-sim e data-<chave>-nao
function restoreRow(name, sub, conf, key, question, i){
  var buildButtonAttrs = function(suffix){ return attrs({['data-' + key + suffix]:i}); };
  return html`<li><div><b>${name}</b><span>${sub}</span></div>${
    conf ? html`<span class="confirm">${question}<button type="button" class="btn" ${buildButtonAttrs('-sim')}>${ICO_REST}Restaurar</button><button type="button" class="ghost big" ${buildButtonAttrs('-nao')}>${ICO_X}Cancelar</button></span>`
      : html`<button type="button" class="ghost big" ${buildButtonAttrs('')}>${ICO_REST}Restaurar</button>`}</li>`;
}

// ----- Versões anteriores: as 3 cópias mais recentes do config.json, na janela -----
var VERSIONS = null, viewConf = null;
// O que não veio (o erro do app, sem conexão) nunca é «nenhuma»: a janela diz o que houve, com o Tentar de novo; e o Restaurar que falhou deixa a
// lista embaixo do aviso, para tocar outra vez
var IS_LOADING = html`<p class="hint">Carregando…</p>`;
function dialogError(e, which){ return html`<p class="hint err" role="status">${noResponseTxt(e)}</p><div class="row-form"><button type="button" class="ghost big" data-tenta="${which}">${bIc('refresh')}Tentar de novo</button></div>`; }
function dialogNotice(msg){ return msg ? html`<p class="hint${msg.err ? ' err' : ''}" role=${msg.err ? 'status' : nothing}>${msg.t}</p>` : ''; }
// a lista de uma janela de restaurar: linha(v) → [o que diz em cima, o que diz embaixo]; conf: a que espera o Sim; m: o data- dela
function restoreList(l, msg, blank, id, m, conf, question, row){
  if (msg && !(msg.err && l.length)) return dialogNotice(msg);
  if (!l.length) return html`<p class="hint">${blank}</p>`;
  return html`${dialogNotice(msg)}<ul class="see-list" id="${id}">${l.map(function(v, i){
    var t = row(v);
    return restoreRow(t[0], t[1], conf === i, m, question, i);
  })}</ul>`;
}
function restores(route, v){
  return fetch(route, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({nome:v.nome})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui restaurar. Tente de novo.'); return j; }); });
}
function htmlVersions(msg){
  return restoreList(arr(VERSIONS), msg, 'Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.', 'verLista', 'ver', viewConf, 'Restaurar esta versão?', function(v){
    return [dataAs(v.quando), asText(v.motivo) + ' · ' + v.itens + (v.itens === 1 ? ' item' : ' itens') + (v.cep ? ' · CEP ' + asText(v.cep) : '')];
  });
}
function versionsClick(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.dataset.ver){ viewConf = +b.dataset.ver; dialogBody(htmlVersions()); return; }
  if (b.dataset.verNao){ viewConf = null; dialogBody(htmlVersions()); return; }
  if (!b.dataset.verSim) return;
  var v = arr(VERSIONS)[+b.dataset.verSim]; if (!v) return;
  travar(b);
  restores('api/versoes/restaurar', v)
    .then(function(j){ didRestore(j.config); closeDialog(); everything(); toast('Versão restaurada'); reloads(true); })  // as ofertas e o histórico de preços voltam junto
    .catch(function(err){ viewConf = null; dialogBody(htmlVersions({t:errorMsg(err), err:true})); });
}
export function loadsVersions(){
  dialogBody(IS_LOADING);
  fetch('api/versoes', {cache:'no-store'}).then(jsonResponse).then(function(j){ VERSIONS = arr(j.versoes); if (DLG && DLG.ver) dialogBody(htmlVersions()); })
    .catch(function(e){ if (DLG && DLG.ver) dialogBody(dialogError(e, 'versoes')); });
}
$('see-btn').addEventListener('click', function(){
  viewConf = null;
  if (MODE !== 'addon'){ openDialog('Versões anteriores', 'h-ver', htmlVersions({t:'No Home Assistant, aqui aparecem as cópias.'})); return; }
  openDialog('Versões anteriores', 'h-ver', '', versionsClick);
  DLG.ver = true;
  loadsVersions();
});

// ----- Backup na pasta share (como nos outros apps): o Criar backup no cartão e, no Ver backups, a janela -----
var BACKUPS = null, bkConf = null;
function sizeTxt(n){ return n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB'; }
export function renderBackups(){
  $('backup-create').disabled = $('backup-auto').disabled = !!DATA.nao_abriu || !!(BACKUPS && BACKUPS.disponivel === false);
  $('backup-msg').className = 'hint'; tryHere($('backup-msg'));
  $('backup-msg').textContent = BACKUPS && BACKUPS.disponivel === false ? ofHome().noFolder('EconomIA')
    : BACKUPS && BACKUPS.sem_espaco && state.opcoes.backup_auto !== false ? 'O backup sozinho está parado: falta espaço livre no ' + ofHome().maquina + '. Libere espaço.' : '';
  if (!state) return;  // antes de a configuração chegar
  $('backup-every').textContent = backupEvery(state.opcoes.backup_dias);
  draw(html`${COPIES.backup(state.opcoes, state.opcoes.backup_auto !== false)}`, $('backup-numbers'));
  draw(COPIES.versions(state.opcoes), $('version-numbers'));
  draw(COPIES.of('where', {...HISTORY_NUMBERS, ...(state.usar_ia === false ? {} : USAGE_NUMBERS)}, state.opcoes), $('usage-numbers'));
  renderTalkTime();
}
// Integrações › Falar › Mais opções: até quando o microfone ouve
export function renderTalkTime(){
  if (state && COPIES) draw(COPIES.of('speak', VOICE_NUMBERS, state.opcoes), $('speech-numbers'));
}
// quantas cópias guardar, de quanto em quanto tempo e quanto deixar livre
var COPY_ICON = {calendar:icons.CALENDAR, archive:icons.ARCHIVE, database:icons.DATABASE, 'archive-restore':icons.ARCHIVE_RESTORE, gauge:icons.GAUGE, mic:icons.MIC, pencil:icons.PENCIL, activity:icons.ACTIVITY};
var titleIcon = function(d){ return html`<svg class="t-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(d)}</svg>`; };
// os números das Configurações, com a cara do EconomIA
export function numberLook(redraw){
  return {field:'group deadline', group:'picks', choice:'pick', other:'restock-every single', input:'field num', error:'hint err', redraw:redraw,
    label:function(name, title){ return html`<h3>${titleIcon(COPY_ICON[name])}${title}</h3>`; }, ic:function(name){ return html`<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(COPY_ICON[name])}</svg>`; },
    rowIc:function(){ return titleIcon(icons.SLIDERS_HORIZONTAL); }, box:function(fields){ return html`<div class="notice-op"><div class="sub-box">${fields}</div></div>`; }};
}
var COPIES = numberFields({html:html, live:valorVivo, save:function(key, n){ state.opcoes[key] = n; renderBackups(); save('Salvo'); },
  look:numberLook(function(){ renderBackups(); })});
function htmlBackups(msg){
  return restoreList(arr(BACKUPS && BACKUPS.backups), msg, 'Nenhum backup. Toque em Criar backup.', 'bkLista', 'bk', bkConf, 'Restaurar este backup?', function(v){
    return [dataAs(v.quando), sizeTxt(v.tamanho) + ' · ' + asText(v.nome)];
  });
}
export function loadsBackups(){
  renderBackups();  // os números das cópias não esperam a lista
  if (MODE !== 'addon'){ $('backup-msg').className = 'hint'; $('backup-msg').textContent = 'No Home Assistant, o backup vai para a pasta share/economia.'; return; }
  var na = DLG && DLG.bk ? DLG : null;
  if (na && na.semLista) dialogBody(IS_LOADING);  // o Tentar de novo da janela
  fetch('api/backups', {cache:'no-store'}).then(jsonResponse).then(function(j){
    var change = JSON.stringify(j) !== JSON.stringify(BACKUPS) || !!(DLG && DLG.semLista);
    BACKUPS = j; renderBackups();
    if (!change) return;  // A mesma lista (a resposta que chega depois do toque tirava o «Restaurar este backup?» da tela)
    bkConf = null; if (DLG && DLG.bk){ DLG.semLista = false; dialogBody(htmlBackups()); }
  })
    .catch(function(e){
      $('backup-msg').className = 'hint err'; $('backup-msg').textContent = noResponseTxt(e); tryHere($('backup-msg'), 'backups');
      // A lista de antes fica; sem nenhum backup nela, vale o erro (o que não respondeu não é «Nenhum backup.»)
      if (DLG && DLG.bk && !arr(BACKUPS && BACKUPS.backups).length){ DLG.semLista = true; dialogBody(dialogError(e, 'backups')); }
    });
}
function backupsClick(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.dataset.bk){ bkConf = +b.dataset.bk; dialogBody(htmlBackups()); return; }
  if (b.dataset.bkNao){ bkConf = null; dialogBody(htmlBackups()); return; }
  if (!b.dataset.bkSim) return;
  var v = arr(BACKUPS && BACKUPS.backups)[+b.dataset.bkSim]; if (!v) return;
  travar(b);
  restores('api/backup/restaurar', v)
    .then(function(j){
      var no = !!DATA.nao_abriu;
      didRestore(j.config); bkConf = null; closeDialog(); everything(); toast('Backup restaurado' + (no ? '' : '. Uma cópia de antes ficou em Versões anteriores.')); reloads(true);
    })
    .catch(function(err){ bkConf = null; dialogBody(htmlBackups({t:errorMsg(err), err:true})); });
}
$('backup-see').addEventListener('click', function(){
  bkConf = null;
  if (MODE !== 'addon'){ openDialog('Backups', 'h-bk', htmlBackups({t:'No Home Assistant, aqui aparecem os backups da pasta share/economia.'})); return; }
  openDialog('Backups', 'h-bk', BACKUPS ? htmlBackups() : '', backupsClick);
  DLG.bk = true; DLG.semLista = !BACKUPS;
  loadsBackups();
});
$('backup-create').addEventListener('click', function(){
  if (MODE !== 'addon'){ toast('No Home Assistant, este botão grava o backup na pasta share/economia.'); return; }
  var b = this; travar(b);
  fetch('api/backup', {method:'POST'})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui criar o backup. Tente de novo.'); return j; }); })
    .then(function(j){ BACKUPS = j; bkConf = null; renderBackups(); toast('Backup criado'); })
    .catch(function(err){ $('backup-msg').className = 'hint err'; $('backup-msg').textContent = errorMsg(err); })
    .then(function(){ b.disabled = !!(BACKUPS && BACKUPS.disponivel === false); });
});

$('data-see').addEventListener('click', function(){ $('see-btn').click(); });
$('data-backups').addEventListener('click', function(){ $('backup-see').click(); });
$('data-got-it').addEventListener('click', function(){
  var b = this; travar(b);
  fetch('api/dados/entendi', {method:'POST'}).then(function(r){ if (!r.ok) throw new Error(); renderData({}); })
    .catch(function(){ toast(noHA()); }).then(function(){ b.disabled = false; });
});

// ----- Começar do zero: apaga tudo com uma confirmação em vermelho; antes, uma versão do que existe -----
$('zeroBtn').addEventListener('click', function(){
  var n = state.lista.length, h = arr(state.historico).length;
  $('zeroTxt').textContent = DATA.nao_abriu ? 'A lista, o perfil e as configurações começam vazios. O arquivo que não abriu continua guardado.' : 'Saem ' + n + (n === 1 ? ' item' : ' itens') + ' da lista' + (h ? ', ' + h + ' do histórico' : '') + ', o perfil, as lojas e as ofertas. Uma cópia fica em Versões anteriores.';
  $('zero-confirm').hidden = false; $('zeroBtn').hidden = true; $('zeroMsg').textContent = '';
});
$('zero-no').addEventListener('click', function(){ $('zero-confirm').hidden = true; $('zeroBtn').hidden = false; });
$('zero-yes').addEventListener('click', function(){
  var b = this, end = function(){ $('zero-confirm').hidden = true; $('zeroBtn').hidden = false; b.disabled = false; };
  if (MODE !== 'addon'){ end(); toast('No Home Assistant, este botão apaga tudo (com uma cópia em Versões anteriores).'); return; }
  travar(b);
  fetch('api/zerar', {method:'POST'})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui apagar. Tente de novo.'); return j; }); })
    .then(function(j){
      // sem a última busca, as ofertas voltam a ser as do exemplo, como numa instalação nova
      var no = !!DATA.nao_abriu;
      adopts(j.config); renderData({}); setD(EX); setSample(true); setCOMP({}); indexes(); end(); renderSync(); everything();
      toast('Tudo apagado' + (no ? '' : '. Uma cópia ficou em Versões anteriores.'));
    })
    .catch(function(err){ end(); $('zeroMsg').className = 'hint err'; $('zeroMsg').textContent = errorMsg(err); });
});
