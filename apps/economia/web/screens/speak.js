/* O Falar. */
import { errorMsg, read, noHA } from "../api/server.js";
import { togglesFold } from "../components/folds.js";
import { REC, recLevel, recT, renderVoice, setREC, setRecLevel, setRecT, setVOICEST, setVoiceRec, readyVoice, voiceRec } from "../components/voice.js";
import { DLG, openAdd, openDialog, addNow, dialogBody, afterWindow, closeDialog, setJNBACK } from "../components/window.js";
import { $ } from "../core/boot.js";
import { goTo } from "../core/navigation.js";
import { openAddField } from "../core/new-from-correria.js";
import { MODE, state } from "../core/state.js";
import { draw, html } from "../shared/lit.js";
import { SimulatedRecorder } from "../shared/voice-demo.js";
import { Recorder, talkFor, VOICE_MAX_S, VOICE_RATE, micError } from "../shared/voice-recorder.js";
import { SVG_DONE_BTN, opensChat, closeChatPanel, recOutHistory, recInHistory, histWrite, setRECBACK } from "./chat.js";
import { putSectorAdd } from "./compare.js";
import { ADD_LIST, renderListAdd, setADDSPEECH, setADDLIST } from "./item-window.js";
import { opensPhoto, readingTurn, waitReading, sampleReading, showRead, setReadingT } from "./list-photo.js";
import { tasteHint } from "./review.js";
import { iaOn } from "./settings-options.js";

export function loadsVoice(newItem){  // novo: o Verificar de novo (o servidor lê os motores outra vez)
  if (!iaOn()){ setVOICEST(null); renderVoice(); return; }
  if (MODE !== 'addon'){
    var ops = [{id:'stt.home_assistant_cloud', nome:'Home Assistant Cloud', preferido:true}, {id:'stt.google_generative_ai_stt', nome:'Google Generative AI STT', preferido:false}];
    var u = ops.filter(function(o){ return o.id === state.ia.voz; })[0] || ops[0];
    setVOICEST({pronta:true, nome:u.nome, opcoes:ops, escolha:state.ia.voz, selecionada:u.id === state.ia.voz ? u.id : ''}); renderVoice(); return;
  }
  fetch('api/voz/status' + (newItem === true ? '?novo=1' : ''), {cache:'no-store', priority:'low'}).then(function(r){ return r.json(); }).then(function(j){ setVOICEST(j); renderVoice(); })
    .catch(function(){ setVOICEST({pronta:false, fora:true, motivo:noHA()}); renderVoice(); });
}
export function renderRecording(){
  var on = voiceRec === 'on', box = $('speech-box'), busy = voiceRec === 'starting' || voiceRec === 'enviando' || voiceRec === 'lendo';
  box.classList.toggle('on', on);
  box.querySelector('.vz-mic').toggleAttribute('hidden', on); box.querySelector('.vz-ok').toggleAttribute('hidden', !on);  // svg: sem a propriedade hidden
  $('speech-mic-button').setAttribute('aria-label', on ? 'Pronto: enviar o que falei' : 'Começar a falar');
  $('speech-mic-button').disabled = busy;
  draw(on ? html`<b>Ouvindo…</b> <span class="speech-time" id="speech-time-left">0:00</span>`
    : voiceRec === 'starting' ? 'Abrindo o microfone…' : voiceRec === 'enviando' ? 'Transcrevendo o que você disse…'
      : voiceRec === 'lendo' ? 'A IA está separando os itens…' : 'Toque no microfone e fale', $('speech-state'));
  $('speech-tip').textContent = on ? 'Toque de novo quando terminar.' : busy ? '' : 'Por exemplo: “leite integral, 2 pacotes de café 500 g e detergente”. Até 2 minutos de cada vez.';
}
// Com o cartão «Itens da lista» fechado, o Falar gravava escondido; o Falar, o Ler com IA e o Adicionar abrem antes o cartão onde vão escrever
export function openSection(el){
  var p = el && el.closest('.panel.fold.folded'); if (!p) return;
  var hdr = p.firstElementChild; togglesFold(hdr.classList.contains('set-head') ? hdr.querySelector('h2') : hdr);
}
/* O Falar abre a janela Falar, como na CronologIA e no GerencIA: o círculo do microfone, o tempo e, embaixo, só o Pronto verde (o X, o toque fora e
   o Voltar fecham; gravando, o primeiro Voltar só para de gravar). O Pronto (ou o toque no círculo) fecha a janela, e o que foi dito vai para o
   Adicionar item do Agora, onde os itens aparecem para conferir. */
export var HOME_VOICE = null, VOICE_READY = false;
function openSpeech(){
  if (!readyVoice()) return;
  // Aberto do Novo item, o Falar toma o lugar dele e, ao fechar, ele volta (com o que foi dito para conferir) (com o que já estava escrito nele)
  var doAdd = !!(DLG && DLG.add), writtenText = doAdd ? [$('new-item').value, $('new-aisle').value, ADD_LIST] : null;
  openDialog('Falar', 'ic-speak', '', function(e){ if (e.target.closest('#speech-ready')) readySpeech(); });
  // No computador, até 440 px, no meio
  document.querySelector('#window .window').classList.add('speak');
  opensPhoto('voz');
  var box = $('speech-box');
  HOME_VOICE = {pai:box.parentNode, prox:box.nextSibling}; VOICE_READY = false;
  dialogBody(html`${box}<div class="row-form window-actions speech-footer"><button type="button" class="btn" id="speech-ready">${SVG_DONE_BTN}Pronto</button></div>`);
  $('photo-box').hidden = true;  // a caixa do Adicionar item volta só com o que foi dito
  DLG.aoFechar = function(){
    var b = $('speech-box'), two = false, send = VOICE_READY && !!REC;
    if (HOME_VOICE){ HOME_VOICE.pai.insertBefore(b, HOME_VOICE.prox); HOME_VOICE = null; }
    if (REC){
      two = histWrite();
      if (send) finishSpeech(true); else { stopSpeech(true); renderRecording(); }
    }
    VOICE_READY = false;
    $('photo-box').hidden = !send; if (!send) b.hidden = true;  // o X, o Voltar ou nada gravado: a caixa some
    if (send || doAdd) afterWindow(function(){ setADDSPEECH(send); openAdd(true); setADDSPEECH(false); if (writtenText && DLG){ $('new-item').value = writtenText[0]; putSectorAdd(writtenText[1]); setADDLIST(writtenText[2]); renderListAdd(); tasteHint(); } if (send){ openAddField('trazer'); $('photo-box').scrollIntoView({block:'nearest'}); } });
    // a entrada da gravação e a da janela saem num Voltar só (dois history.back seguidos se atropelam)
    if (two){ setRECBACK(true); setJNBACK(true); try { history.go(-2); } catch { setRECBACK(false); setJNBACK(null); } return true; }
    return false;
  };
  startsSpeech();
}
function readySpeech(){ VOICE_READY = true; closeDialog(); }
function startsSpeech(){
  if (REC) return;
  setVoiceRec('starting'); $('photo-msg').textContent = ''; $('speech-transcript').hidden = true; renderRecording();
  var simulate = MODE !== 'addon' && !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  var g = simulate ? new SimulatedRecorder(function(l){ setRecLevel(l); }) : new Recorder(function(l){ setRecLevel(l); });
  setREC(g); recInHistory();
  g.start().catch(function(err){
    g.cancel(); if (REC === g) setREC(null);
    if (MODE !== 'addon'){ var yes = new SimulatedRecorder(function(l){ setRecLevel(l); }); setREC(yes); return yes.start(); }
    throw err;
  }).then(function(){
    if (!REC || $('speech-box').hidden){ if (REC) REC.cancel(); setREC(null); return; }
    setVoiceRec('on'); renderRecording();
    talkFor(state.opcoes.falar_minutos);
    clearInterval(recT);
    setRecT(setInterval(function(){
      if (!REC) return clearInterval(recT);
      var secs = REC.seconds(), t = $('speech-time-left');
      $('speech-mic-button').style.setProperty('--lvl', recLevel.toFixed(2));
      if (t) t.textContent = Math.floor(secs / 60) + ':' + String(Math.floor(secs % 60)).padStart(2, '0');
      if (secs >= VOICE_MAX_S) finishSpeech();
    }, 120));
  }, function(err){
    setVoiceRec('off'); renderRecording(); recOutHistory();
    $('photo-msg').className = 'hint err'; $('photo-msg').textContent = micError(err);
    if (HOME_VOICE) $('speech-tip').textContent = micError(err);  // Na janela do Falar, o porquê fica à vista
  });
}
export function stopSpeech(noHist){ clearInterval(recT); if (REC) REC.cancel(); setREC(null); if (voiceRec === 'on' || voiceRec === 'starting') setVoiceRec('off'); if (!noHist) recOutHistory(); }
function finishSpeech(noHist){
  var g = REC; if (!g) return;
  clearInterval(recT); setREC(null); if (!noHist) recOutHistory();
  var pcm = g.stop(), msg = $('photo-msg');
  $('speech-mic-button').style.setProperty('--lvl', '0');
  if (pcm.length < VOICE_RATE * 0.4){ setVoiceRec('off'); renderRecording(); msg.className = 'hint err'; msg.textContent = 'Não ouvi nada. Toque no microfone e fale.'; return; }
  setVoiceRec('enviando'); renderRecording(); msg.textContent = '';
  var turn = readingTurn();
  var transcribes = MODE !== 'addon'
    ? new Promise(function(ok){ setTimeout(function(){ ok({texto:'Leite integral, 2 pacotes de café 500 g e detergente'}); }, 800); })
    : fetch('api/voz', {method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:pcm.buffer})
      .then(function(r){ return read(r, 'Não consegui transcrever. Tente de novo.'); });
  transcribes.then(function(r){
    if (turn !== readingTurn()) return;  // a caixa já é de outra leitura, ou fechou
    var o = $('speech-transcript'); o.querySelector('span').textContent = '“' + r.texto + '”'; o.hidden = false;
    setVoiceRec('lendo'); renderRecording();
    if (MODE !== 'addon'){
      setReadingT(setTimeout(function(){ setVoiceRec('off'); $('speech-box').hidden = true; renderRecording(); showRead(sampleReading(r.texto)); if ($('photo-items').children.length) msg.textContent += ' No Home Assistant, o seu assistente de voz transcreve e a IA separa os itens.'; }, 700));
      return;
    }
    return fetch('api/ler-lista', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({texto:r.texto, origem:'fala'})})
      .then(function(x){ return read(x, 'Não consegui enviar. Tente de novo.'); })
      .then(function(j){ if (turn === readingTurn()) waitReading(j.id, 0, turn); });
  }).catch(function(err){ if (turn !== readingTurn()) return; setVoiceRec('off'); renderRecording(); msg.className = 'hint err'; msg.textContent = errorMsg(err); });
}
$('speech-mic-button').addEventListener('click', function(){ if (voiceRec === 'on'){ if (HOME_VOICE) readySpeech(); else finishSpeech(); } else if (voiceRec === 'off') startsSpeech(); });
$('speak-btn').addEventListener('click', function(){ openSpeech(); });
// ações do alto (Falar no celular e no computador; Adicionar item no computador). O Ler com IA saiu: ler foto ou mensagem é pelos quadrinhos do Novo
// item
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-acao]'); if (!b) return;
  var a = b.dataset.acao;
  if (a === 'falar') openSpeech();
  else if (a === 'adicionar') addNow();
  else if (a === 'buscar'){ $('fetch').click(); }  // O Buscar ofertas do alto, no computador
  else if (a === 'chat'){ if (CHAT.aberto) closeChatPanel(); else opensChat(); }
  else if (a === 'agora'){ goTo('lista'); window.scrollTo(0, 0); } // O ícone e o nome do alto
});

// ===== Conversa com a IA: sobre a tela aberta ou qualquer assunto. A IA só sugere; cada ação acontece com um toque =====
export var KEY_CHAT = 'ofertas-bairro:chat', CHAT_SHOWN = 60;
export var CHAT = {aberto:false, esperando:false, msgs:[], next:'', grav:null, gravT:null, voz:'off', arqs:[], fonte:'', envArqs:[], menu:false, rapidas:false, ed:null};
