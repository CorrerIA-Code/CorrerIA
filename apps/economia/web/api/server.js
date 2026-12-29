/* Os pedidos ao servidor. */
import { $, arr } from "../core/boot.js";
import { juntaChaves, juntaLista } from "../core/save.js";
import { setToastT, toastT } from "../core/state.js";
import { daCasa } from "../shared/house.js";
import { svg } from "../shared/lit.js";

// O fetch que cai (sem conexão) dá um TypeError em inglês («Failed to fetch»): a pessoa vê o aviso de sempre. E a página que o Home
// Assistant devolve enquanto o app reinicia, que não é um JSON («Unexpected token»)
export function erroMsg(e){ return !e || e instanceof TypeError || e instanceof SyntaxError || !e.message ? semHA() : e.message; }
// Por que o pedido não voltou. Com o app parado ou reiniciando, o Home Assistant responde uma página (502) no lugar dos dados; com a sessão dele
// acabada, outra (401). O resto é a conexão. O FORA guarda o último motivo, e o semHA diz a frase da família (curta: onde o Tentar de novo está ao
// lado)
export var FORA = 'rede', FORA_DO_AR = {rede:[`Sem conexão com o ${daCasa().onde}.`, 'Tente de novo.'], app:['O EconomIA não respondeu.', 'Espere um pouco e tente de novo.'],
  sessao:[`A sessão do ${daCasa().onde} expirou.`, 'Recarregue a página.']};
export function semHA(curta){ var f = FORA_DO_AR[FORA]; return curta && FORA !== 'sessao' ? f[0] : f.join(' '); }
var fetchDeles = window.fetch;
window.fetch = function(u, o){
  return fetchDeles.call(window, u, o).then(function(r){
    if (!r.ok && ((r.headers && r.headers.get('content-type')) || '').indexOf('json') < 0) FORA = r.status === 401 || r.status === 403 ? 'sessao' : 'app';
    return r;
  }, function(e){ FORA = 'rede'; throw e; });
};
// a resposta do app. Sem o erro dele (um envio grande demais para antes de chegar ao app), a frase de cada lugar. A página que o Home Assistant
// responde enquanto o app reinicia (502 a 504) é falta de conexão
export function lida(r, frase){
  return r.json().catch(function(){ return {}; }).then(function(j){
    if (r.ok) return j;
    throw !j.erro && (r.status >= 502 && r.status <= 504 || r.status === 401 || r.status === 403) ? new TypeError('sem o app') : new Error(j.erro || frase);
  });
}
export function toast(msg){
  var t = $('toast'); t.textContent = msg; t.hidden = false; t.classList.remove('com-acao');
  clearTimeout(toastT); setToastT(setTimeout(function(){ t.hidden = true; }, Math.min(9000, Math.max(2200, String(msg).length * 55))));
}
// O que chega sem a pessoa pedir não passa por cima de um aviso com botões (o Desfazer, o Quanto pagou?)
export function toastSozinho(msg){ if (!$('toast').classList.contains('com-acao')) toast(msg); }
/* O que a pessoa muda não se perde. A BASE é o config como o servidor o tem; o que ela mudou desde então entra por cima do que outro aparelho gravou
   (juntaTres), sem recusar o toque. Um Salvar por vez: o que muda durante um vai no seguinte. Sem rede, a mudança fica na tela e neste aparelho
   (KEY_PEND), com a linha «Sem conexão: 1 mudança por salvar.» no alto, e vai sozinha quando a rede volta, também depois de fechar e abrir o app. */
export var BASE = null, FILA = [], GRAVANDO = false, POR_SALVAR = 0, SALVA_ERRO = false, salvaT = null, KEY_PEND = 'ofertas-bairro:por-salvar';
export function setSalvaT(v) { return (salvaT = v); }
export function setGRAVANDO(v) { return (GRAVANDO = v); }
export function setFILA(v) { return (FILA = v); }
export function setSALVA_ERRO(v) { return (SALVA_ERRO = v); }
export function setPOR_SALVAR(v) { return (POR_SALVAR = v); }
export function setBASE(v) { return (BASE = v); }
export var IC_SEM_REDE = svg`<path d="M12 20h.01"/><path d="M8.5 16.4a5 5 0 0 1 7 0"/><path d="M5 12.9a10 10 0 0 1 5.2-2.7"/><path d="M19 12.9a10 10 0 0 0-2-1.5"/><path d="M2 8.8a15 15 0 0 1 4.2-2.6"/><path d="M22 8.8a15 15 0 0 0-11.3-3.8"/><path d="m2 2 20 20"/>`;
export function copia(o){ return JSON.parse(JSON.stringify(o)); }
export function tem(o, k){ return Object.prototype.hasOwnProperty.call(o, k); }
export function igual(a, b){
  if (a === b) return true;
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Array.isArray(a) !== Array.isArray(b)) return false;
  var ka = Object.keys(a);
  return ka.length === Object.keys(b).length && ka.every(function(k){ return tem(b, k) && igual(a[k], b[k]); });
}
// o que não se junta por partes: a loja escolhida do item, a lista do Roteiro (uma só) e o desconto de cada loja
var JUNTA_INTEIRO = /(^|\.)escolha$|^roteiro\.(listas|carro)$|^descontos\.[^.]+$/;
export function juntaTres(base, meu, deles, onde){
  onde = onde || '';
  if (igual(meu, base)) return deles;
  if (igual(deles, base) || igual(meu, deles) || JUNTA_INTEIRO.test(onde)) return meu;
  if (Array.isArray(meu) && Array.isArray(deles)) return juntaLista(arr(base), meu, deles, onde);
  if (!meu || !deles || typeof meu !== 'object' || typeof deles !== 'object' || Array.isArray(meu) || Array.isArray(deles)) return meu;
  return juntaChaves(base && typeof base === 'object' && !Array.isArray(base) ? base : {}, meu, deles, onde);
}
