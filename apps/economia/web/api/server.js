/* Os pedidos ao servidor. */
import { $, arr } from "../core/boot.js";
import { mergeKeys, mergeList } from "../core/save.js";
import { setToastT, toastT } from "../core/state.js";
import { ofHome } from "../shared/house.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg } from "../shared/lit.js";

// O fetch que cai (sem conexão) dá um TypeError em inglês («Failed to fetch»): a pessoa vê o aviso de sempre. E a página que o Home
// Assistant devolve enquanto o app reinicia, que não é um JSON («Unexpected token»)
export function errorMsg(e){ return !e || e instanceof TypeError || e instanceof SyntaxError || !e.message ? noHA() : e.message; }
// Por que o pedido não voltou. Com o app parado ou reiniciando, o Home Assistant responde uma página (502) no lugar dos dados; com a sessão dele
// acabada, outra (401). O resto é a conexão. O FORA guarda o último motivo, e o noHA diz a frase da família (curta: onde o Tentar de novo está ao
// lado)
export var OUT_MARK = 'rede', OFFLINE = {rede:[`Sem conexão com o ${ofHome().onde}.`, 'Tente de novo.'], app:['O EconomIA não respondeu.', 'Espere um pouco e tente de novo.'],
  sessao:[`A sessão do ${ofHome().onde} expirou.`, 'Recarregue a página.']};
export function noHA(isShort){ var f = OFFLINE[OUT_MARK]; return isShort && OUT_MARK !== 'sessao' ? f[0] : f.join(' '); }
var theirFetch = window.fetch;
window.fetch = function(u, o){
  return theirFetch.call(window, u, o).then(function(r){
    if (!r.ok && ((r.headers && r.headers.get('content-type')) || '').indexOf('json') < 0) OUT_MARK = r.status === 401 || r.status === 403 ? 'sessao' : 'app';
    return r;
  }, function(e){ OUT_MARK = 'rede'; throw e; });
};
// a resposta do app. Sem o erro dele (um envio grande demais para antes de chegar ao app), a frase de cada lugar. A página que o Home Assistant
// responde enquanto o app reinicia (502 a 504) é falta de conexão
export function read(r, sentence){
  return r.json().catch(function(){ return {}; }).then(function(j){
    if (r.ok) return j;
    throw !j.erro && (r.status >= 502 && r.status <= 504 || r.status === 401 || r.status === 403) ? new TypeError('sem o app') : Object.assign(new Error(j.erro || sentence), {status:r.status, resposta:j});
  });
}
/* Um pedido e a resposta dele, já lida. `sentence` é o que a pessoa lê quando o servidor recusa sem dizer por quê (o read); sem ela, a recusa volta como
   dados, para quem mostra o `msg` ou o `erro` que vem neles. O catch de quem pede diz a falha com o errorMsg, que já sabe dizer «sem conexão» */
function request(route, options, sentence){ return fetch(route, options).then(function(r){ return sentence === undefined ? r.json() : read(r, sentence); }); }
export function getJson(route, sentence, options){ return request(route, Object.assign({cache:'no-store'}, options), sentence); }
export function sendJson(route, body, sentence, options){
  var more = options || {};
  return request(route, Object.assign({method:'POST', body:JSON.stringify(body)}, more, {headers:Object.assign({'Content-Type':'application/json'}, more.headers)}), sentence);
}
// O que enche um cartão com o Tentar de novo embaixo: o erro do servidor não diz nada à pessoa, e as frases são curtas (o noResponseTxt)
export function openJson(route, options){
  return fetch(route, Object.assign({cache:'no-store'}, options)).then(function(r){
    if (r.ok) return r.json();
    return r.json().catch(function(){ return {}; }).then(function(j){ throw r.status === 500 ? new Error('Não consegui abrir agora.') : r.status === 503 && j.erro ? new Error(j.erro) : new TypeError('sem o app'); });
  });
}
export function noResponseTxt(e){ return e instanceof TypeError || e instanceof SyntaxError ? noHA(true) : e.message; }
// A fala da pessoa, para virar texto
export function sendVoice(pcm){
  return fetch('api/voz', {method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:pcm.buffer}).then(function(r){ return read(r, 'Não consegui transcrever. Tente de novo.'); });
}
export function toast(msg){
  var t = $('toast'); t.textContent = msg; t.hidden = false; t.classList.remove('with-action');
  clearTimeout(toastT); setToastT(setTimeout(function(){ t.hidden = true; }, Math.min(9000, Math.max(2200, String(msg).length * 55))));
}
// O que chega sem a pessoa pedir não passa por cima de um aviso com botões (o Desfazer, o Quanto pagou?)
export function toastAlone(msg){ if (!$('toast').classList.contains('with-action')) toast(msg); }
/* O que a pessoa muda não se perde. A BASE é o config como o servidor o tem; o que ela mudou desde então entra por cima do que outro aparelho gravou
   (mergeThree), sem recusar o toque. Um Salvar por vez: o que muda durante um vai no seguinte. Sem rede, a mudança fica na tela e neste aparelho
   (KEY_PEND), com a linha «Sem conexão: 1 mudança por salvar.» no alto, e vai sozinha quando a rede volta, também depois de fechar e abrir o app. */
export var BASE = null, QUEUE = [], RECORDING = false, UNSAVED = 0, SAVE_ERROR = false, saveT = null, KEY_PEND = 'ofertas-bairro:por-salvar';
export function setSaveT(v) { return (saveT = v); }
export function setRECORDING(v) { return (RECORDING = v); }
export function setQUEUE(v) { return (QUEUE = v); }
export function setSAVEERROR(v) { return (SAVE_ERROR = v); }
export function setTOSAVE(v) { return (UNSAVED = v); }
export function setBASE(v) { return (BASE = v); }
export var IC_OFFLINE = desenhoSvg(icons.WIFI_OFF);
export function backup(o){ return JSON.parse(JSON.stringify(o)); }
export function has(o, k){ return Object.prototype.hasOwnProperty.call(o, k); }
export function isEqual(a, b){
  if (a === b) return true;
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Array.isArray(a) !== Array.isArray(b)) return false;
  var ka = Object.keys(a);
  return ka.length === Object.keys(b).length && ka.every(function(k){ return has(b, k) && isEqual(a[k], b[k]); });
}
// o que não se junta por partes: a loja escolhida do item, a lista do Roteiro (uma só) e o desconto de cada loja
var MERGE_WHOLE = /(^|\.)escolha$|^roteiro\.(listas|carro)$|^descontos\.[^.]+$/;
export function mergeThree(base, myOne, theirs, where){
  where = where || '';
  if (isEqual(myOne, base)) return theirs;
  if (isEqual(theirs, base) || isEqual(myOne, theirs) || MERGE_WHOLE.test(where)) return myOne;
  if (Array.isArray(myOne) && Array.isArray(theirs)) return mergeList(arr(base), myOne, theirs, where);
  if (!myOne || !theirs || typeof myOne !== 'object' || typeof theirs !== 'object' || Array.isArray(myOne) || Array.isArray(theirs)) return myOne;
  return mergeKeys(base && typeof base === 'object' && !Array.isArray(base) ? base : {}, myOne, theirs, where);
}
