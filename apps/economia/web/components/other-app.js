/* A janela de cadastro de outro módulo, num quadro da mesma origem: <tela>/?novo=<tipo>&janela=1 (o contrato do Adicionar pelo CorrerIA). Ela avisa
   pronto, salvo e fechou; o X e o Esc daqui pedem para ela fechar, e com uma mudança ela pergunta se salva. */
import { toast } from "../api/server.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, html } from "../shared/lit.js";
import { DLG, afterWindow, closeDialog, openDialog } from "./window.js";

// as telas dos outros módulos no navegador ({cronologia, gerencia}), que o servidor diz
var SCREENS = {}, WAIT_MS = 10000;
export function setScreens(s){ SCREENS = s || {}; }
export function screenOf(app){ return SCREENS[app] || ''; }
/* saved(nome): depois de salvar lá. params: o que a janela já abre preenchido */
export function openInApp(app, name, params, saved){
  var url = screenOf(app) + '/?' + new URLSearchParams(Object.assign({janela:'1'}, params)).toString(), ready = false, frame, dlg;
  var ends = function(fn){ if (DLG !== dlg) return; dlg.guard = null; closeDialog(); afterWindow(fn); };
  var hears = function(e){
    if (!frame || e.source !== frame.contentWindow || e.origin !== location.origin || !e.data || typeof e.data.novo !== 'string') return;
    if (e.data.novo === 'pronto'){ ready = true; document.querySelector('#window .window').classList.add('is-ready'); frame.focus(); }
    else if (e.data.novo === 'salvo') ends(function(){ saved(typeof e.data.nome === 'string' ? e.data.nome.slice(0, 120) : ''); });
    else if (e.data.novo === 'fechou') ends(function(){});
  };
  openDialog(name, '', html`<p class="hint app-waiting" role="status">Abrindo o ${name}…</p><iframe class="app-frame" title="${name}" src="${url}"></iframe>`, null, true);
  dlg = DLG; frame = document.querySelector('#window-body .app-frame');
  document.querySelector('#window .window').classList.add('of-app');
  window.addEventListener('message', hears);
  dlg.guard = function(){ if (!ready) return true; frame.contentWindow.postMessage({novo:'fechar'}, location.origin); return false; };
  var late = setTimeout(function(){ if (!ready) ends(function(){ toast('O ' + name + ' não abriu. Tente de novo.'); }); }, WAIT_MS);
  dlg.aoFechar = function(){ clearTimeout(late); window.removeEventListener('message', hears); document.querySelector('#window .window').classList.remove('of-app', 'is-ready'); };
}
export var IC_AGENDA = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CALENDAR_PLUS)}</svg>`;
