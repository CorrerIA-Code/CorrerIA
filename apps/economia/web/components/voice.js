/* Gravar a voz e o Falar. */
import { $, arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { renderSending } from "../screens/chat.js";
import { iaOn } from "../screens/settings-options.js";
import { CHAT } from "../screens/speak.js";
import { ofHome } from "../shared/house.js";
import { draw, asText, html } from "../shared/lit.js";
import { renderTalkTime } from "../screens/backups.js";

// ===== Falar: o add-on manda o áudio para o assistente de voz preferido; o texto passa pela mesma leitura por IA de uma mensagem colada.
export var VOICE_ST = null, REC = null, recT = null, recLevel = 0, voiceRec = 'off';
export function setRecT(v) { return (recT = v); }
export function setREC(v) { return (REC = v); }
export function setRecLevel(v) { return (recLevel = v); }
export function setVOICEST(v) { return (VOICE_ST = v); }
export function setVoiceRec(v) { return (voiceRec = v); }
export function readyVoice(){ return iaOn() && !!(VOICE_ST && VOICE_ST.pronta); }
export function renderVoice(){
  renderTalkTime();
  var ok = readyVoice();
  [].forEach.call(document.querySelectorAll('.only-speech'), function(el){ el.hidden = !ok; });
  if (CHAT) renderSending();  // na Conversa, o microfone divide o botão com o Enviar
  // O cartão Falar com os textos dos outros apps (Pronto para ouvir · Transcreve com…, Automático: nome, Como configurar)
  var el = $('speech-st'), v = VOICE_ST, sel = $('ai-speech'), ops = arr(v && v.opcoes);
  // a escolha como o servidor entende (uma de antes, de um assistente, vira o motor dele: voice_input.py, igual ao do GerencIA)
  var chosen = (v && v.selecionada) || state.ia.voz || '';
  if (!ops.some(function(o){ return o.id === chosen; })) chosen = '';  // a que sumiu do Home Assistant: vale o automático
  draw(html`<option value="">Automático${!chosen && v && v.pronta && v.nome ? ': ' + asText(v.nome) : ''}</option>${
    ops.map(function(o){ return html`<option value="${o.id}">${o.nome}</option>`; })}`, sel);
  sel.value = chosen;
  $('speech-line').hidden = !ops.length;
  // O Gemini do CorrerIA (ou o ChatGPT): para onde o áudio vai
  $('speech-outside').textContent = (ops.filter(function(o){ return o.id === chosen; })[0] || {}).aviso || '';
  $('speech-outside').hidden = !$('speech-outside').textContent;
  $('speech-how-to').hidden = !v || !!v.pronta || !!v.fora;  // sem a resposta do Home Assistant, os passos não ajudam
  el.className = 'ai-st' + (v && v.pronta ? ' ok' : v && v.pronta === false ? ' error' : '');
  var st = !v ? ['Verificando…', ''] : v.pronta
    ? ['Pronto para ouvir', 'Transcreve com ' + asText(v.nome || 'a fala para texto do Home Assistant') + '.' + (v.escolha_sumiu ? ' O escolhido não foi encontrado: usando o automático.' : '')]
    : ['Sem fala para texto', ofHome().ha ? v.motivo || '' : 'Veja abaixo como ligar.'];
  draw(html`<span><b>${st[0]}</b>${st[1] ? ' · ' + st[1] : ''}</span>`, el);
}
