/* A Conversa. */
import { searchPrice } from "../api/search.js";
import { errorMsg, read, noHA, toast } from "../api/server.js";
import { openCam, camCan, haAndroid } from "../components/barcode.js";
import { renderSide } from "../components/nav.js";
import { REC, readyVoice } from "../components/voice.js";
import { $, arr, brl } from "../core/boot.js";
import { openMore, histScreen, goTo, everything } from "../core/navigation.js";
import { save, mergeWith } from "../core/save.js";
import { CONFIG_TABS, G, MORE_SCREENS, MODE, TITLES, state, writeLocal, readLocal, ui } from "../core/state.js";
import { cuts, yearDate, norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, doMerge, nothing, chunks, excerpts, valorVivo } from "../shared/lit.js";
import { SimulatedRecorder } from "../shared/voice-demo.js";
import { Recorder, talkFor, VOICE_MAX_S, VOICE_RATE, micError } from "../shared/voice-recorder.js";
import { goesOnList, joinsList, renderHist, goesToHistory } from "./history.js";
import { addList } from "./item-window.js";
import { shrinks } from "./list-photo.js";
import { purchaseToday, renderList } from "./list.js";
import { canPut, byBlocked, listName } from "./lists.js";
import { renderScreenOffers } from "./offers.js";
import { renderRestock } from "./restock.js";
import { iaOn } from "./settings-options.js";
import { CHAT, CHAT_SHOWN, KEY_CHAT } from "./speak.js";
import { NAME, TEXT } from "../shared/text-sizes.js";
import { pastedFiles } from "../shared/pasted-files.js";

// Perguntas prontas: as da tela até a pessoa editar (Editar perguntas, guardadas no aparelho); o ✨ abre a qualquer momento
export var KEY_ASK = 'ofertas-bairro:perguntas';
var SVG_GLOW = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SPARKLES)}</svg>`;
var SVG_PENCIL = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PENCIL)}</svg>`;
var SVG_CLIP = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PAPERCLIP)}</svg>`;
var SVG_PDF = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.FILE_TEXT)}</svg>`;
// as primeiras de cada tela; as outras vêm de QUESTIONS_APP (6 à vista e mais 20 modelos em Editar perguntas)
var SUG_CHAT = {
  roteiro:['Vale a pena ir em duas lojas?', 'Onde compro tudo de uma vez?'],
  ofertas:['Quais ofertas valem a pena para mim?', 'Tem cupom bom agora?', 'Um jantar com o que está em oferta'],
  mais:['O que está mais barato hoje?', 'Monte uma lista para a semana']
};
// Só perguntas que valem em qualquer casa, sem itens nem lojas inventados
var QUESTIONS_APP = ['Onde a compra fica mais barata?', 'O que está acabando?', 'Monte uma lista para receber visitas', 'Quanto vai dar a compra da lista?',
  'Quais ofertas valem a pena para mim?', 'Tem cupom bom agora?', 'Vale a pena ir em duas lojas?', 'Onde compro tudo de uma vez?',
  'Como faço para guardar um cupom?',  // «Como faço para…?», pelo manual
  'O que está mais barato hoje?', 'Monte uma lista para a semana', 'Um jantar com o que está em oferta', 'O que eu compro toda semana?',
  'O que está na hora de repor?', 'Qual item da lista está mais caro que o normal?', 'Qual mercado tem mais itens da lista?',
  'Tem oferta de algum item da lista?', 'Monte um cardápio barato para a semana', 'Quanto economizo comprando no mais barato?',
  'O que dá para trocar por uma marca mais barata?', 'Quais itens eu comprei este mês?', 'Monte uma lista de limpeza da casa',
  'Qual embalagem compensa mais nos itens da lista?', 'Tem oferta nos itens que eu sempre compro?', 'Quanto custa cada item da lista em cada loja?',
  'Quanto eu gasto por mês em compras?', 'O que eu esqueço de comprar?', 'Quais lojas eu acompanho?'];
function questionModels(){ var at = defaultQuestions(); return QUESTIONS_APP.filter(function(t){ return at.indexOf(t) < 0; }).slice(0, 20); }
var CHAT_ACTION = {
  por_na_lista:{ic:desenhoSvg(icons.PLUS), faz:'Pôr na lista: ', feito:'Na lista: '},
  tirar_da_lista:{ic:desenhoSvg(icons.MINUS), faz:'Tirar da lista: ', feito:'Saiu da lista: '},
  comprei:{ic:desenhoSvg(icons.SHOPPING_BAG_CHECK), faz:'Comprei hoje: ', feito:'Compra registrada: '},
  buscar:{ic:desenhoSvg(icons.SEARCH), faz:'Buscar o preço: ', feito:'Buscando: '},
  abrir:{ic:desenhoSvg(icons.ARROW_RIGHT), faz:'Abrir ', feito:'Abrir '},
  ferramenta:{ic:desenhoSvg(icons.PENCIL), faz:'', feito:''}  // uma mudança do CorrerIA: o servidor faz, no toque
};
var SVG_DONE = desenhoSvg(icons.CHECK);
var SVG_X = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg>`;
var SVG_MORE = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PLUS)}</svg>`;
var SVG_UNDO = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ROTATE_CCW)}</svg>`;
export var SVG_DONE_BTN = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHECK)}</svg>`;
function actionOk(a){ return !!(a && CHAT_ACTION[a.tipo] && (a.tipo === 'ferramenta' ? typeof a.ferramenta === 'string' && !!a.entrada && !!a.texto : a.tipo === 'abrir' ? TITLES[a.tela] : typeof a.produto === 'string' && a.produto.trim().length > 1)); }
(function(){
  var c = readLocal(KEY_CHAT);
  CHAT.sairam = !!(c && c.sairam);
  CHAT.msgs = arr(c && c.msgs).filter(function(m){ return m && (m.de === 'eu' || m.de === 'ia') && typeof m.texto === 'string'; })
    .map(function(m){ var an = m.de === 'eu' ? arr(m.anexos).filter(function(x){ return typeof x === 'string' && x; }) : [];
      return {de:m.de, texto:String(m.texto || ''), acoes:m.de === 'ia' ? arr(m.acoes).filter(actionOk) : undefined, caminhos:m.de === 'ia' && arr(m.caminhos).length ? arr(m.caminhos).slice(0, 2) : undefined, web:m.web === true || undefined, anexos:an.length ? an : undefined}; });
})();
// A Conversa inteira fica no aparelho. Se o espaço dele acabar, saem as mais antigas: um aviso na hora e, no lugar delas, uma frase que fica (CHAT.sairam)
function storeChat(){
  var kept = CHAT.msgs.filter(function(m){ return m.de !== 'erro'; }), left = kept.length;
  while (kept.length && !writeLocal(KEY_CHAT, {msgs:kept, sairam:CHAT.sairam || kept.length < left})) kept = kept.slice(Math.ceil(kept.length / 4));
  if (kept.length === left || !kept.length) return;
  CHAT.sairam = true; CHAT.msgs = CHAT.msgs.filter(function(m){ return m.de === 'erro' || kept.indexOf(m) >= 0; });
  toast('O espaço deste aparelho acabou: as mensagens mais antigas saíram da Conversa.');
}
// De um pedido comprido (a compra do mês), os botões à vista; os outros abrem no Ver mais, e o Fazer todas pega todos
var ACTIONS_SHOWN = 6;
function isPending(a){ return !a.feito && a.tipo !== 'abrir'; }
function actionText(a, done){ return a.tipo === 'ferramenta' ? a.texto :  CHAT_ACTION[a.tipo][done ? 'feito' : 'faz'] + (a.tipo === 'abrir' ? TITLES[a.tela] : a.produto); }
function fmtChat(t){ return excerpts(String(t || '').replace(/^#+\s*/gm, ''), /\*\*([^*\n]+)\*\*|\n/g, function(m){ return m[1] ? html`<b>${m[1]}</b>` : html`<br>`; }); }
// As telas que a resposta diz, cada uma com o Abrir (o open-path.js, igual em todos os apps, abre a tela, a aba e o cartão e mostra o lugar)
export function screenMap(){
  return {telas:Object.keys(MORE_SCREENS).map(function(k){ return [k, MORE_SCREENS[k]]; }), config:'config',
    abas:CONFIG_TABS.map(function(k){ return [k, $('tab-' + k).textContent.trim()]; }),
    abre:function(screen, tab){ return new Promise(function(ok){ var goTo = function(){ openMore(screen, tab); ok(); }; if (CHAT.aberto) closeChatPanel(goTo); else goTo(); }); },
    raiz:function(){ return document; }, fora:'#sidebar, #views, #chat, #more-tabs, #more-menu, #toast', cor:'var(--accent)'};
}
window.abreCaminho.mapa = screenMap;  // o teste abre cada caminho do manual
var screenOk = function(c){ return Array.isArray(c) && c.every(function(x){ return typeof x === 'string'; }) && !!window.abreCaminho.sabe(c, screenMap()); };
function chatScreens(m){
  return chunks(arr(m.caminhos).filter(screenOk).map(function(c){
    return html`<div class="chat-msg-screen"><span class="h-ic" aria-hidden="true"><svg viewBox="0 0 24 24">${desenhoSvg(icons.MAP_PIN)}</svg></span><span
      class="chat-msg-screen-t"><b>${c[c.length - 1]}</b><small>${c.slice(0, -1).join(' › ')}</small></span><button
      type="button" class="ghost big" data-chat-tela="${c.map(encodeURIComponent).join('/')}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg>Abrir</button></div>`;
  }));
}
export var pathOf = function(t){ try { return t.split('/').map(decodeURIComponent).filter(Boolean).slice(0, 8); } catch { return []; } };  // um endereço quebrado
function renderChat(){
  var h = doMerge(!CHAT.msgs.length && !CHAT.esperando ? html`<p class="chat-blank">Pergunte sobre a lista, as ofertas ou o que quiser. A IA sugere; você confirma.</p>` : '');
  var hidden = Math.max(0, CHAT.msgs.length - (CHAT.vistas || CHAT_SHOWN));
  if (hidden) h = doMerge(h, html`<button type="button" class="ghost" data-chat-antes>Mensagens anteriores</button>`);
  else if (CHAT.sairam && CHAT.msgs.length) h = doMerge(h, html`<p class="chat-blank" id="chat-left">As mensagens mais antigas saíram: acabou o espaço deste aparelho.</p>`);
  CHAT.msgs.forEach(function(m, i){
    if (i < hidden) return;
    if (m.de === 'eu'){ h = doMerge(h, html`<div class="chat-msg-body from-me">${arr(m.anexos).map(function(n){ return html`<p class="chat-msg-file">${SVG_CLIP}${n}</p>`; })}${m.texto ? html`<p>${m.texto}</p>` : ''}</div>`); return; }
    if (m.de === 'erro'){ h = doMerge(h, html`<div class="chat-msg-body error" role="alert">${m.texto} <button type="button" class="link" data-chat-repete="1">Tentar de novo</button></div>`); return; }
    var actions = arr(m.acoes), shown = m.todas ? actions.length : ACTIONS_SHOWN, more = actions.length - shown, pending = actions.filter(isPending).length;
    h = doMerge(h, html`<div class="chat-msg-body ai-mark">${m.texto ? html`<p>${fmtChat(m.texto)}</p>` : ''}${actions.length ? html`<div class="chat-msg-actions">${actions.slice(0, shown).map(function(a, j){
      var done = !!a.feito && a.tipo !== 'abrir';
      return html`<button type="button" class="chat-msg-action" data-chat-m="${i}" data-chat-a="${j}" ?disabled=${done || !!a.vai}><svg viewBox="0 0 24 24" aria-hidden="true">${
        done ? SVG_DONE : CHAT_ACTION[a.tipo].ic}</svg><span>${actionText(a, done)}${a.tipo === 'ferramenta' ? html`<small>${a.vai ? 'Fazendo…' : a.disse || a.detalhe}</small>` : ''}</span></button>`;
    })}${more > 0 ? html`<button type="button" class="ghost big" data-chat-more="${i}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_DOWN)}</svg>Ver mais (${more})</button>` : ''}${
      pending > 1 ? html`<button type="button" class="ghost big" data-chat-all="${i}"><svg viewBox="0 0 24 24" aria-hidden="true">${SVG_DONE}</svg>Fazer todas (${pending})</button>` : ''}</div>` : ''}${chatScreens(m)}</div>`);
  });
  h = doMerge(h, CHAT.esperando ? html`<div class="chat-msg-body ai-mark thinking" role="status" aria-label="A IA está respondendo"><i></i><i></i><i></i></div>` : '');
  var box = $('chatMsgs'); draw(h, box); box.scrollTop = box.scrollHeight;
  renderSug(); renderFiles();
  $('chat-new').hidden = !CHAT.msgs.length; $('chat-new').disabled = CHAT.esperando;  // Só com mensagens, como nos outros apps
  renderSending();
}
function defaultQuestions(){
  var l = (SUG_CHAT[ui.view] || []).concat(QUESTIONS_APP);
  return l.filter(function(t, i){ return l.indexOf(t) === i; }).slice(0, 6);
}
function questions(){
  var v = readLocal(KEY_ASK);
  return Array.isArray(v) ? v.filter(function(x){ return typeof x === 'string' && x.trim(); }) : defaultQuestions();
}
function storeQuestions(l){ if (l === null){ try { localStorage.removeItem(KEY_ASK); } catch { /* modo privado */ } } else writeLocal(KEY_ASK, l); }
// Em Editar perguntas, Perguntas prontas e Mais perguntas fecham num toque no título, com a seta no canto (o aparelho lembra); de início, as duas
// abertas. Um toque numa pergunta muda o texto dela.
var KEY_ASK_CLOSED = 'ofertas-bairro:perguntas-fechadas';
var SVG_ARROW = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg>`;
function editClosed(){ var v = readLocal(KEY_ASK_CLOSED); return Array.isArray(v) ? v : []; }
function editFold(k){ var f = editClosed(), i = f.indexOf(k); if (i < 0) f.push(k); else f.splice(i, 1); writeLocal(KEY_ASK_CLOSED, f); }
function editHeader(k, ic, title, closed, cls){
  return html`<button type="button" class="chat-ed-h chat-ed-fold${cls || ''}" data-chat-ed="dobra" data-k="${k}" aria-expanded="${String(!closed)}">${ic}<span>${title}</span><span class="chat-ed-arrow">${SVG_ARROW}</span></button>`;
}
// as perguntas: na conversa vazia, à vista; com a conversa andando, pelo ✨; Editar perguntas vira uma lista para mudar
function renderSug(){
  ovChat();
  var box = $('chatSug'), walking = CHAT.msgs.length > 0, shows = !CHAT.esperando && (!walking || CHAT.rapidas || !!CHAT.ed);
  box.hidden = !shows; box.classList.toggle('is-open', shows && walking);
  var q = $('chatQ'), isOpen = walking && (CHAT.rapidas || !!CHAT.ed);
  q.hidden = !walking || !!CHAT.arqs.length; q.classList.toggle('on', isOpen); q.setAttribute('aria-expanded', String(isOpen));
  if (!shows){ draw(nothing, box); return; }
  var ed = CHAT.ed;
  if (ed){
    var F = editClosed(), fp = F.indexOf('prontas') >= 0, fm = F.indexOf('mais') >= 0;
    draw(html`<div class="chat-ed">${editHeader('prontas', SVG_PENCIL, 'Perguntas prontas (' + ed.lista.length + ')', fp)}${
      fp ? '' : html`${ed.lista.map(function(t, i){ return html`<div class="chat-ed-line"><textarea class="chat-ed-txt" data-ed-q="${i}" rows="${Math.min(4, Math.max(1, Math.ceil(t.length / 32)))}" maxlength="${NAME}" enterkeyhint="done" data-size="off" aria-label="Mudar “${t}”" .value=${valorVivo(t)}></textarea><button type="button" data-chat-ed="tirar" data-i="${i}" aria-label="Tirar “${t}”" title="Tirar">${SVG_X}</button></div>`; })}<div
      class="chat-ed-add"><input id="chatEdTxt" maxlength="${NAME}" placeholder="Nova pergunta" aria-label="Nova pergunta" enterkeyhint="done" .value=${valorVivo(ed.rascunho)}><button
      type="button" class="btn new-button big" data-chat-ed="add">${SVG_MORE}Adicionar</button></div>`}${
      (function(more){ return more.length ? chunks([editHeader('mais', SVG_GLOW, 'Mais perguntas (' + more.length + ')', fm, ' chat-ed-more'), fm ? '' : more.map(function(t){ return html`<button type="button" class="chat-ed-line chat-ed-template" data-chat-ed="por" data-t="${t}" aria-label="Pôr “${t}”"><span>${t}</span><span class="chat-ed-more-ic">${SVG_MORE}</span></button>`; })]) : ''; })(
          questionModels().filter(function(t){ return ed.lista.indexOf(t) < 0; }))}<div
      class="chat-ed-bts"><button type="button" class="ghost big" data-chat-ed="padrao">${SVG_UNDO}Padrão</button><button type="button" class="btn" data-chat-ed="pronto">${SVG_DONE_BTN}Pronto</button></div></div>`, box);
    return;
  }
  var l = questions();
  draw(html`${l.length ? html`<div class="chat-sug-l">${l.map(function(t){ return html`<button type="button" data-chat-sug="${t}">${SVG_GLOW}<span>${t}</span></button>`; })}</div>` : ''}<button
    type="button" class="chat-ed-show" data-chat-ed="abrir">${SVG_PENCIL}Editar perguntas</button>`, box);
}
function renderFiles(){
  ovChat();
  var box = $('chat-files');
  $('chatMenu').hidden = !CHAT.menu;
  var c = $('chatClip'); c.classList.toggle('on', CHAT.menu); c.setAttribute('aria-expanded', String(CHAT.menu)); c.disabled = CHAT.esperando;
  box.hidden = !CHAT.arqs.length;
  draw(chunks([CHAT.arqs.map(function(a, i){
    return html`<div class="chat-attached">${a.pdf ? html`<span class="chat-pdf">${SVG_PDF}</span>` : html`<img src="${a.b64}" alt="" width="36" height="36" decoding="async">`}<span class="chat-attached-n">${a.nome}</span><button
      type="button" data-chat-arq-rm="${i}" aria-label="Tirar ${a.nome}" tabindex="-1">${SVG_X}</button></div>`;
  }), CHAT.voz === 'off' ? html`<button type="button" class="chat-more" data-chat-mais>${SVG_MORE}<span>Adicionar mais</span></button>` : '']), box);
}
// o botão redondo da direita: com a caixa vazia, o microfone (gravando, o Pronto); com texto ou arquivo, o Enviar: com arquivo e a caixa vazia, o
// Falar ao lado do Enviar; o que se fala vai para a caixa e segue com os arquivos
export function renderSending(){
  var empty = !$('chatTxt').value.trim() && !CHAT.arqs.length, mic = readyVoice() && (empty || CHAT.voz !== 'off'),
      together = readyVoice() && CHAT.voz === 'off' && !!CHAT.arqs.length && !$('chatTxt').value.trim();
  $('chatMic').hidden = !(mic || together); $('chatEnv').hidden = mic && !together;
  $('chatMic').classList.toggle('chat-speak-2', together);
  if (CHAT.voz === 'off') $('chatMic').setAttribute('aria-label', together ? 'Falar: junto com os arquivos' : 'Falar');
  $('chatEnv').disabled = CHAT.esperando || empty;
}
function adjustTxt(){ var t = $('chatTxt'); t.style.height = '44px'; t.style.height = Math.min(132, Math.max(44, t.scrollHeight + 2)) + 'px'; }
function markBubble(on){ [].forEach.call(document.querySelectorAll('[data-acao="chat"]'), function(b){ b.setAttribute('aria-expanded', String(on)); }); }
export function onComputer(){ return window.matchMedia('(min-width: 1000px)').matches; }
// No celular, a Conversa ocupa uma entrada no histórico (como nos outros apps): o Voltar do celular fecha só ela.
// Fechada de outro jeito (X, tocar fora, uma ação), a entrada é desfeita; depois (de) roda quando o histórico voltou.
var CHAT_RETURN = null;
function histChat(){ try { return !!(history.state && history.state.chat); } catch { return false; } }
// O menu do clipe e as perguntas prontas ganham uma entrada no histórico quando abrem, no toque; pôr a entrada depois do Voltar não serve: o Chrome
// pula a entrada posta sem um toque, e o Voltar seguinte sairia do app
var OV_BACK = false, OV_AFTER = null;
function histOv(){ try { return !!(history.state && history.state.ov); } catch { return false; } }
function ovWants(){ return !!(CHAT.aberto && !onComputer() && (CHAT.menu || (CHAT.msgs.length && (CHAT.rapidas || CHAT.ed)))); }
function ovChat(){
  if (!CHAT.aberto || onComputer() || CHAT_RETURN) return;
  var wants = ovWants(), has = histOv();
  if (wants && !has && histChat() && !histWrite()){ try { history.pushState(Object.assign({}, history.state || {}, {ov:true}), ''); } catch { /* sem histórico */ } }
  else if (!wants && has && !OV_BACK && !histWrite()){ OV_BACK = true; try { history.back(); } catch { OV_BACK = false; } }
}
export function opensChat(){
  if (!iaOn()) return;
  CHAT.entrada = !onComputer();
  if (!onComputer() && !histChat()){ try { history.pushState({tela:histScreen() || undefined, chat:true}, ''); } catch { /* sem histórico */ } }
  CHAT.menu = false; CHAT.rapidas = false; CHAT.ed = null;   // A Conversa abre sempre no chat
  CHAT.aberto = true; $('chat').hidden = false; $('chat-backdrop').hidden = false;
  document.documentElement.classList.add('chat-open');
  markBubble(true);
  renderChat(); adjustTxt();
  if (onComputer()) $('chatTxt').focus();
}
export function closeChatPanel(after){
  var isRecording = histWrite(), ov = histOv();
  CHAT.aberto = false;
  toVoiceChat(true);
  $('chat').hidden = true; $('chat-backdrop').hidden = true;
  document.documentElement.classList.remove('chat-open');
  markBubble(false);
  var end = typeof after === 'function' ? after : null;
  if (histChat()){
    CHAT_RETURN = end || function(){};
    try { history.go(-1 - (isRecording ? 1 : 0) - (ov ? 1 : 0)); } catch { var f = CHAT_RETURN; CHAT_RETURN = null; f(); }
  } else {
    if (isRecording) recOutHistory();
    if (end) end();
  }
}
window.addEventListener('popstate', function(){
  if (CHAT_RETURN){ var f = CHAT_RETURN; CHAT_RETURN = null; f(); return; }  // a entrada desfeita ao fechar
  // Saiu a entrada do menu do clipe (ou das perguntas prontas), posta no toque que abriu (ovChat): fecha só ele
  if (OV_BACK){ OV_BACK = false; if (OV_AFTER){ var g = OV_AFTER; OV_AFTER = null; g(); } return; }
  if (CHAT.aberto && histChat() && !histOv() && ovWants()){ CHAT.menu = false; CHAT.rapidas = false; CHAT.ed = null; renderSug(); renderFiles(); return; }
  if (CHAT.aberto && CHAT.entrada && !histChat()) closeChatPanel();  // o Voltar do celular; no computador ela não põe entrada, e a volta é de outra parte (o Comparar)
});
$('chat-close').addEventListener('click', function(){ closeChatPanel(); });
$('chat-backdrop').addEventListener('click', function(){ closeChatPanel(); });
document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && CHAT.aberto) closeChatPanel(); });
// O keyboard-keys.js (igual em todos os apps) abre pelo Conversar e, com uma janela aberta (a Conversa é uma), deixa a tecla passar; aqui, com a Conversa
// por cima (nenhuma janela nem caixa de seleção sobre ela), o F3 fecha pelo mesmo caminho do X dela
/* A tecla «/» leva ao Procurar da tela, como no ResolvIA; sem ele, ao das Ofertas. Não vale com uma janela aberta nem enquanto se escreve. */
document.addEventListener('keydown', function(e){
  if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented || CHAT.aberto || !$('window').hidden || !$('leave-window').hidden || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  if (e.target.closest && e.target.closest('input, textarea, select, [contenteditable]')) return;
  e.preventDefault();
  var field = function(){ return [...document.querySelectorAll('.wrap input[type=search]')].find(function(i){ return i.offsetWidth; }); };
  if (!field()) goTo('ofertas');
  var c = field(); if (c){ c.focus(); c.select(); }
});
document.addEventListener('keydown', function(e){
  if (e.key !== 'F3' || e.shiftKey || e.ctrlKey || e.altKey || e.metaKey || e.repeat || e.defaultPrevented || !CHAT.aberto) return;
  if (!$('window').hidden || !$('leave-window').hidden || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  e.preventDefault();
  closeChatPanel();
});
$('chat-new').addEventListener('click', function(){ if (CHAT.esperando) return; CHAT.msgs = []; CHAT.sairam = false; CHAT.rapidas = false; CHAT.menu = false; storeChat(); renderChat(); });
// "Vale a pena?" numa oferta: a conversa abre e a IA avalia o produto com a busca na web (avaliações, reclamações, preço de costume)
export function ratesOffer(o){
  if (!iaOn()) return;
  var t = 'Vale a pena? ' + o.produto + ', ' + brl.format(o.preco_oferta) + (o.preco_normal ? ' (era ' + brl.format(o.preco_normal) + ')' : '')
    + ' no ' + G[o.rede].nome + (typeof o.frete === 'number' ? (o.frete ? ', frete ' + brl.format(o.frete) : ', frete grátis') : '')
    + (o.site_novo ? ', um site que existe desde ' + yearDate(o.site_novo) : '') + '.';
  if (!CHAT.aberto) opensChat();
  sendsChat(t.replace(/\u00a0/g, ' '), true);
}
function chatSample(){
  var last = CHAT.msgs[CHAT.msgs.length - 1];
  if (last && last.web && /^Compare/.test(last.texto)) return {resposta:'No Home Assistant, a sua IA compara as opções: se a marca é boa e confiável, o rendimento de verdade (como o osso do frango) e o preço do que se aproveita, e diz qual levar.', acoes:[]};
  if (last && last.web) return {resposta:'Depende. No Home Assistant, a sua IA procura na web a nota e as avaliações de quem comprou, as reclamações e o preço de costume deste produto, e diz se vale a pena.', acoes:[]};
  if (last && /^como faço/i.test(last.texto)) return {resposta:'No Home Assistant, a sua IA responde pelo manual do EconomIA, com o caminho da tela. Por exemplo, os cupons ficam em Mais › Lojas.', acoes:[], caminhos:[['Mais', 'Lojas']]};
  if (CHAT.envArqs.length) return {resposta:'No Home Assistant, a sua IA olha ' + (CHAT.envArqs.length > 1 ? 'os ' + CHAT.envArqs.length + ' arquivos' : 'o arquivo') + ' (uma nota, um encarte, uma lista) e responde.', acoes:[]};
  var newItem = ['Detergente 500 ml', 'Papel toalha', 'Sabonete'].filter(function(n){ return itemFromList(n) < 0; })[0];
  return {resposta:'No Home Assistant, a sua IA responde aqui, com a sua lista, os preços e as ofertas. Quando ela sugerir uma mudança, só acontece com o seu toque:',
    acoes:(newItem ? [{tipo:'por_na_lista', produto:newItem}] : []).concat([{tipo:'abrir', tela:'ofertas'}])};
}
// web: o Vale a pena?, com a busca na internet; ready: uma pergunta pronta. Os dois vêm de um toque e não mexem no que está escrito na caixa
export function sendsChat(text, web, ready){
  text = cuts(String(text || '').trim(), TEXT);
  var fileList = web ? [] : CHAT.arqs;
  if (!text && !fileList.length) return;
  if (CHAT.esperando){ if (web) CHAT.next = text; return; }  // o toque no Vale a pena? ou no Comparar espera a resposta de agora
  // A pergunta de antes falhou: os arquivos dela, que a IA não chegou a ver, vão com esta. O Vale a pena? é outra coisa, e vai sem eles. Os que foram
  // recusados não voltam: com eles, toda pergunta seguinte falhava igual
  var last = CHAT.msgs[CHAT.msgs.length - 1], unseen = !web && last && last.de === 'erro' && !last.recusado ? CHAT.envArqs : [];
  CHAT.msgs = CHAT.msgs.filter(function(m){ return m.de !== 'erro'; });
  var m = web ? {de:'eu', texto:text, web:true} : {de:'eu', texto:text};
  if (fileList.length) m.anexos = fileList.map(function(a){ return a.nome; });
  CHAT.msgs.push(m);
  CHAT.envArqs = unseen.filter(function(a){ return !fileList.some(function(b){ return b.b64 === a.b64; }); }).concat(fileList); CHAT.menu = false; CHAT.rapidas = false; CHAT.ed = null;
  if (!web) CHAT.arqs = [];
  if (!web && !ready) $('chatTxt').value = '';
  adjustTxt();
  asksChat();
}
function myLast(){ for (var i = CHAT.msgs.length - 1; i >= 0; i--) if (CHAT.msgs[i].de === 'eu') return CHAT.msgs[i]; return {}; }
function asksChat(){
  CHAT.msgs = CHAT.msgs.filter(function(m){ return m.de !== 'erro'; });
  if (!CHAT.msgs.length || CHAT.esperando) return;
  CHAT.esperando = true; storeChat(); renderChat();
  // o que a IA sugeriu e o que a pessoa fez vão junto, para a IA saber do que se fala
  var hist = CHAT.msgs.map(function(m){
    var ac = arr(m.acoes), h = {de:m.de, texto:m.texto + (ac.length ? '\n(Sugeri: ' + ac.map(function(a){ return actionText(a, false) + (a.feito ? ', feito' : ''); }).join('; ') + ')' : '')};
    if (m.anexos) h.anexos = m.anexos;
    return h;
  });
  // os arquivos vão só com a mensagem em que foram escolhidos (e de novo no Tentar de novo, ou na seguinte, se ela falhou)
  var body = {mensagens:hist, tela:ui.view, web:!!myLast().web};
  if (CHAT.envArqs.length) body.anexos = CHAT.envArqs.map(function(a){ return {nome:a.nome, b64:a.b64}; });
  var resp = MODE !== 'addon' ? new Promise(function(ok){ setTimeout(function(){ ok(chatSample()); }, 700); })
    : fetch('api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)})
      .then(function(r){ return read(r, 'A IA não respondeu. Tente de novo.'); },
        function(){ throw new Error(noHA()); });
  resp.then(function(j){
    CHAT.esperando = false; CHAT.envArqs = [];
    CHAT.msgs.push({de:'ia', texto:String(j.resposta || ''), acoes:arr(j.acoes).filter(actionOk), caminhos:arr(j.caminhos).length ? arr(j.caminhos) : undefined});
    storeChat(); renderChat();
  }).catch(function(err){
    CHAT.esperando = false;
    CHAT.msgs.push({de:'erro', texto:errorMsg(err), recusado:!!err && (err.status === 413 || !!(err.resposta && err.resposta.arquivo_recusado))}); renderChat();
  }).then(function(){ var next = CHAT.next; CHAT.next = ''; if (next) sendsChat(next, true); });
}
$('chatForm').addEventListener('submit', function(e){ e.preventDefault(); sendsChat($('chatTxt').value); });
$('chatTxt').addEventListener('input', function(){ adjustTxt(); renderSending(); });
// o clipe: Tirar foto (a câmera do celular), Escolher fotos (a galeria) e Escolher arquivo (uma foto ou um PDF)
$('chatClip').addEventListener('click', function(){ CHAT.menu = !CHAT.menu; if (CHAT.menu){ CHAT.rapidas = false; CHAT.ed = null; } renderSug(); renderFiles(); });
$('chatMenu').addEventListener('click', function(e){
  var b = e.target.closest('[data-chat-op]'); if (!b) return;
  var op = b.dataset.chatOp;
  CHAT.menu = false; CHAT.fonte = op; renderFiles();
  // Tirar foto é a câmera do app (o app do Home Assistant no Android ignora o capture e abria a galeria). A câmera abre depois que a
  // entrada do menu do clipe saiu do histórico; antes, a entrada da câmera (cam) entrava antes desse Voltar terminar, ele caía na de antes
  // e o popstate fechava a câmera na hora
  if (op === 'camera' && camCan()){ if (OV_BACK) OV_AFTER = function(){ openCam('chat'); }; else openCam('chat'); return; }
  chooseChatFile(op);
});
export function chooseChatFile(op){
  var inp = document.createElement('input');
  inp.type = 'file'; inp.accept = op === 'arquivo' ? 'image/*,application/pdf' : 'image/*'; inp.style.display = 'none';
  if (op === 'camera') inp.setAttribute('capture', 'environment');
  if (op !== 'camera') inp.multiple = !haAndroid();  // o app do Android perde as escolhidas com multiple: uma de cada vez lá
  inp.addEventListener('change', function(){ var l = [].slice.call(inp.files || []); inp.remove(); if (l.length) putFiles(l); });
  document.body.appendChild(inp); inp.click();
}
export function putFiles(l){
  var f = l.shift(); if (!f){ renderFiles(); renderSending(); renderSug(); return; }
  var pdf = f.type === 'application/pdf' || /\.pdf$/i.test(f.name || '');
  if (!pdf && f.type && !/^image\//.test(f.type)){ toast('Escolha uma foto ou um PDF.'); return putFiles(l); }
  if (pdf && f.size > 15 * 1024 * 1024){ toast('O arquivo passa de 15 MB. Escolha um menor.'); return putFiles(l); }
  var done = function(b64){
    CHAT.arqs.push({nome:f.name || (pdf ? 'arquivo.pdf' : 'Foto ' + (CHAT.arqs.length + 1) + '.jpg'), pdf:pdf, b64:b64});
    putFiles(l);
  };
  if (pdf){ var r = new FileReader(); r.onload = function(){ done(String(r.result).replace(/^data:[^;,]*/, 'data:application/pdf')); }; r.onerror = function(){ toast('Não consegui abrir esse arquivo. Escolha outro.'); putFiles(l); }; r.readAsDataURL(f); }
  else shrinks(f).then(done, function(){ toast('Não consegui abrir essa foto. Use JPG ou PNG.'); putFiles(l); });
}
// O Ctrl+V com uma foto ou um PDF na área de transferência anexa como o clipe, até os 6; o texto colado continua indo para a caixa
document.addEventListener('paste', function(e){
  if (!CHAT.aberto || CHAT.esperando || CHAT.voz !== 'off') return;
  var l = pastedFiles(e).filter(function(f){ return /^image\//.test(f.type) || f.type === 'application/pdf'; });
  if (!l.length) return;
  e.preventDefault();
  if (!CHAT.fonte) CHAT.fonte = 'arquivo';
  putFiles(l);
});
$('chat-files').addEventListener('click', function(e){
  if (e.target.closest('[data-chat-mais]')){ var op = CHAT.fonte || 'fotos'; if (op === 'camera' && camCan()) openCam('chat'); else chooseChatFile(op); return; }
  var b = e.target.closest('[data-chat-arq-rm]'); if (!b) return; CHAT.arqs.splice(Number(b.dataset.chatArqRm), 1); renderFiles(); renderSending(); renderSug(); });
$('chatQ').addEventListener('click', function(){ CHAT.rapidas = !(CHAT.rapidas || CHAT.ed); CHAT.ed = null; CHAT.menu = false; renderSug(); renderFiles(); });
function newQuestion(){
  var ed = CHAT.ed, t = ed && String(ed.rascunho || '').trim(); if (!t) return;
  ed.lista.push(cuts(t, NAME)); ed.rascunho = ''; renderSug();
  var i = $('chatEdTxt'); if (i) i.focus();
}
$('chatSug').addEventListener('input', function(e){
  if (e.target.id === 'chatEdTxt' && CHAT.ed) CHAT.ed.rascunho = e.target.value;
  if (e.target.dataset.edQ != null && CHAT.ed) CHAT.ed.lista[Number(e.target.dataset.edQ)] = e.target.value;  // mudar uma pergunta
});
$('chatSug').addEventListener('keydown', function(e){
  if (e.target.id === 'chatEdTxt' && e.key === 'Enter' && !e.isComposing){ e.preventDefault(); newQuestion(); }
  if (e.target.dataset.edQ != null && e.key === 'Enter' && !e.isComposing){ e.preventDefault(); e.target.blur(); }
});
// No celular (o teclado da tela), o Enter da Conversa vai para a próxima linha e quem envia é o botão
export var onCellphone = function(){ return window.matchMedia && matchMedia('(hover: none) and (pointer: coarse)').matches; };
$('chatTxt').setAttribute('enterkeyhint', onCellphone() ? 'enter' : 'send');
$('chatTxt').addEventListener('keydown', function(e){ if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && !onCellphone()){ e.preventDefault(); sendsChat(this.value); } });
$('chatSug').addEventListener('click', function(e){
  var b = e.target.closest('[data-chat-sug]'); if (b){ CHAT.rapidas = false; sendsChat(b.dataset.chatSug, false, true); return; }
  var ed = e.target.closest('[data-chat-ed]'); if (!ed) return;
  var o = ed.dataset.chatEd;
  if (o === 'abrir') CHAT.ed = {lista:questions().slice(), rascunho:''};
  else if (o === 'tirar') CHAT.ed.lista.splice(Number(ed.dataset.i), 1);
  else if (o === 'por'){ if (CHAT.ed.lista.indexOf(ed.dataset.t) < 0) CHAT.ed.lista.push(ed.dataset.t); }
  else if (o === 'add') return newQuestion();
  else if (o === 'dobra') editFold(ed.dataset.k);
  else if (o === 'padrao'){ storeQuestions(null); CHAT.ed = {lista:defaultQuestions().slice(), rascunho:''}; }
  else if (o === 'pronto'){
    // uma pergunta mudada vale como ficou; uma apagada até ficar vazia sai
    var t = String(CHAT.ed.rascunho || '').trim(), l = CHAT.ed.lista.map(function(q){ return String(q || '').trim(); }).filter(Boolean).concat(t ? [cuts(t, NAME)] : []);
    storeQuestions(l.join('\n') === defaultQuestions().join('\n') ? null : l);  // as da tela: seguem a tela
    CHAT.ed = null;
  }
  renderSug();
});
export function itemFromList(name){ var k = norm(name); for (var i = 0; i < state.lista.length; i++) if (norm(state.lista[i].produto) === k) return i; return -1; }
// together: no Fazer todas, quem grava, desenha e avisa uma vez só é o doAllChat
/* A mudança que o servidor faz, pela mesma função do CorrerIA; a tela junta a configuração nova com o que ainda não foi salvo daqui */
function doesTool(a){
  if (MODE !== 'addon'){ toast('No Home Assistant, este botão faz a mudança.'); return false; }
  a.vai = true;
  fetch('api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({fazer:{ferramenta:a.ferramenta, entrada:a.entrada}})})
    .then(function(r){ return read(r, 'Não consegui fazer. Tente de novo.'); })
    .then(function(j){ a.feito = true; a.disse = j.texto; mergeWith(j.config); everything(); }, function(e){ a.disse = errorMsg(e); })
    .then(function(){ delete a.vai; storeChat(); redrawInPlace(); });
  return true;
}
function doChatAction(a, together){
  if (a.tipo === 'ferramenta') return doesTool(a);
  var isDone = function(msg){ if (!together){ save(msg); renderAfterChat(); } return true; };
  if (a.tipo === 'abrir'){
    var openAt = function(){ goTo(a.tela); window.scrollTo(0, 0); };
    if (onComputer()) openAt(); else closeChatPanel(openAt);  // no celular, a Conversa fecha antes (o histórico dela sai primeiro)
    return true;
  }
  var i = itemFromList(a.produto);
  if (a.tipo === 'por_na_lista'){
    if (joinsList(a.produto)) return isDone('"' + state.lista[i].produto + '" entrou em ' + listName(addList()));
    if (i >= 0){ toast('"' + state.lista[i].produto + '" já está na lista'); return true; }
    if (!canPut()){ toast(byBlocked()); return false; }
    var cameBack = goesOnList(a.produto);
    return isDone('"' + a.produto + '" ' + (cameBack ? 'voltou para a lista' : 'entrou na lista'));
  }
  if (i < 0){ toast('"' + a.produto + '" não está mais na lista'); return false; }
  if (a.tipo === 'tirar_da_lista'){
    goesToHistory(state.lista.splice(i, 1));
    return isDone('"' + a.produto + '" saiu da lista e ficou no histórico');
  }
  if (a.tipo === 'comprei'){
    var it = state.lista[i];
    purchaseToday([it]);  // Como o Comprei hoje da lista; só a data ficava anotada
    return isDone('Compra registrada: ' + it.produto);
  }
  if (a.tipo === 'buscar'){
    if (MODE === 'addon' && !state.cep) closeChatPanel();
    searchPrice(state.lista[i].produto);
    return MODE === 'addon' && !!state.cep;
  }
  return false;
}
function renderAfterChat(){ renderList(); renderScreenOffers(); renderHist(); renderSide(); renderRestock(); }
function doAllChat(m){
  var every = arr(m && m.acoes).filter(isPending), made = 0, puts = 0, changed = 0;
  every.every(function(a){
    if (!doChatAction(a, true)) return a.tipo !== 'buscar' || itemFromList(a.produto) < 0;  // sem o CEP, nenhuma busca começa: o aviso sai uma vez
    if (a.tipo === 'ferramenta') return true;  // o servidor responde depois, e o botão diz
    a.feito = true; made++;
    if (a.tipo === 'por_na_lista') puts++;
    if (a.tipo !== 'buscar') changed++;
    return true;
  });
  if (changed){
    save(made < every.length ? made + ' de ' + every.length + ' feitas' : puts === made ? made + ' itens entraram na lista' : made + ' feitas');
    renderAfterChat();
  }
  storeChat(); redrawInPlace();
}
// Um toque num botão da resposta não leva a conversa para o fim: numa lista comprida, o próximo botão continua debaixo do dedo
function redrawInPlace(){ if (!CHAT.aberto) return; var box = $('chatMsgs'), at = box.scrollTop; renderChat(); box.scrollTop = at; }
$('chatMsgs').addEventListener('click', function(e){
  if (e.target.closest('[data-chat-repete]')){ asksChat(); return; }
  if (e.target.closest('[data-chat-antes]')){
    var box = $('chatMsgs'), under = box.scrollHeight - box.scrollTop;
    CHAT.vistas = (CHAT.vistas || CHAT_SHOWN) + CHAT_SHOWN; renderChat(); box.scrollTop = box.scrollHeight - under;
    return;
  }
  var tl = e.target.closest('[data-chat-tela]'); if (tl){ window.abreCaminho.ir(pathOf(tl.dataset.chatTela), screenMap()); return; }
  var mo = e.target.closest('[data-chat-more]');
  if (mo){
    var k = mo.dataset.chatMore;
    CHAT.msgs[Number(k)].todas = true; redrawInPlace();
    var nxt = $('chatMsgs').querySelector('[data-chat-m="' + k + '"][data-chat-a="' + ACTIONS_SHOWN + '"]'); if (nxt) nxt.focus({preventScroll:true});
    return;
  }
  var al = e.target.closest('[data-chat-all]'); if (al){ doAllChat(CHAT.msgs[Number(al.dataset.chatAll)]); return; }
  var b = e.target.closest('[data-chat-a]'); if (!b) return;
  var m = CHAT.msgs[Number(b.dataset.chatM)], a = m && arr(m.acoes)[Number(b.dataset.chatA)];
  if (!a || (a.feito && a.tipo !== 'abrir')) return;
  if (a.tipo === 'ferramenta'){ doesTool(a); redrawInPlace(); return; }
  if (doChatAction(a)){ a.feito = true; storeChat(); redrawInPlace(); }
});
// microfone da conversa: o que você falar vira texto na caixa, para conferir antes de enviar
function voiceChatMsg(t, err){ var o = $('chat-listening'); o.hidden = !t; o.textContent = t || ''; o.className = 'chat-listening' + (err ? ' err' : ''); }
function renderChatMic(){
  renderSending();
  var b = $('chatMic'), on = CHAT.voz === 'on';
  b.classList.toggle('on', on); b.disabled = CHAT.voz === 'starting' || CHAT.voz === 'enviando';
  b.setAttribute('aria-label', on ? 'Pronto: transcrever o que falei' : CHAT.arqs.length ? 'Falar: junto com os arquivos' : 'Falar');
  $('chatMicN').textContent = on ? 'Pronto' : 'Falar';
  // Ouvindo, o clipe dá lugar ao Cancelar (o microfone para e nada vai para a caixa)
  $('chatMicX').hidden = !on; $('chatClip').hidden = on;
}
function startsChatVoice(){
  if (CHAT.grav || REC) return;
  CHAT.voz = 'starting'; renderChatMic(); voiceChatMsg('Abrindo o microfone…');
  var simulate = MODE !== 'addon' && !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  var g = simulate ? new SimulatedRecorder() : new Recorder();
  CHAT.grav = g; recInHistory();
  g.start().catch(function(err){
    g.cancel(); if (CHAT.grav === g) CHAT.grav = null;
    if (MODE !== 'addon'){ var s = new SimulatedRecorder(); CHAT.grav = s; return s.start(); }
    throw err;
  }).then(function(){
    if (!CHAT.grav || !CHAT.aberto){ toVoiceChat(); return; }
    CHAT.voz = 'on'; renderChatMic(); voiceChatMsg('Ouvindo… toque no microfone quando terminar.');
    talkFor(state.opcoes.falar_minutos);
    clearInterval(CHAT.gravT);
    CHAT.gravT = setInterval(function(){ if (!CHAT.grav) return clearInterval(CHAT.gravT); if (CHAT.grav.seconds() >= VOICE_MAX_S) finishVoiceChat(); }, 250);
  }, function(err){ CHAT.grav = null; recOutHistory(); CHAT.voz = 'off'; renderChatMic(); voiceChatMsg(micError(err), true); });
}
export function toVoiceChat(noHist){
  clearInterval(CHAT.gravT); if (CHAT.grav) CHAT.grav.cancel(); CHAT.grav = null;
  if (!noHist) recOutHistory();
  if (CHAT.voz !== 'enviando'){ CHAT.voz = 'off'; renderChatMic(); voiceChatMsg(''); }
}
function finishVoiceChat(){
  var g = CHAT.grav; if (!g) return;
  clearInterval(CHAT.gravT); CHAT.grav = null; recOutHistory();
  var pcm = g.stop();
  if (pcm.length < VOICE_RATE * 0.4){ CHAT.voz = 'off'; renderChatMic(); voiceChatMsg('Não ouvi nada. Toque no microfone e fale.', true); return; }
  CHAT.voz = 'enviando'; renderChatMic(); voiceChatMsg('Transcrevendo…');
  var tr = MODE !== 'addon' ? new Promise(function(ok){ setTimeout(function(){ ok({texto:'Onde a compra fica mais barata?'}); }, 700); })
    : fetch('api/voz', {method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:pcm.buffer})
      .then(function(r){ return read(r, 'Não consegui transcrever. Tente de novo.'); });
  tr.then(function(r){
    CHAT.voz = 'off'; renderChatMic(); voiceChatMsg('');
    var t = $('chatTxt'), spoken = String(r.texto || '').trim();
    if (!spoken){ voiceChatMsg('Não entendi. Tente de novo.', true); return; }
    t.value = (t.value.trim() ? t.value.trim() + ' ' : '') + spoken; adjustTxt(); renderSending(); t.focus();
  }).catch(function(err){ CHAT.voz = 'off'; renderChatMic(); voiceChatMsg(errorMsg(err), true); });
}
$('chatMic').addEventListener('click', function(){ if (CHAT.voz === 'on') finishVoiceChat(); else if (CHAT.voz === 'off') startsChatVoice(); });
$('chatMicX').addEventListener('click', function(){ if (CHAT.voz === 'on'){ toVoiceChat(); $('chatTxt').focus(); } });
// A gravação ocupa uma entrada no histórico; o Voltar do celular só para a gravação (o que foi gravado sai)
export var REC_RETURN = false;
export function setRECBACK(v) { return (REC_RETURN = v); }
export function histWrite(){ try { return !!(history.state && history.state.gravando); } catch { return false; } }
export function recInHistory(){ if (!histWrite()){ try { history.pushState(Object.assign({}, history.state || {}, {gravando:true}), ''); } catch { /* sem histórico */ } } }
export function recOutHistory(){ if (histWrite()){ REC_RETURN = true; try { history.back(); } catch { REC_RETURN = false; } } }
