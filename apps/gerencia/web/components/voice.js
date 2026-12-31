/* Gravar a voz e o Falar. */
import { MISSING, wasMissing } from "../api/server.js";
import { $, DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { aiRead } from "../screens/ai-reader.js";
import { html, live } from "../shared/lit.js";
import { SimulatedRecorder } from "../shared/voice-demo.js";
import { Recorder, talkFor, VOICE_MAX_S, VOICE_RATE, micError } from "../shared/voice-recorder.js";
import { usageChartData } from "./ai-usage.js";
import { ic } from "./date-field.js";
import { iaOn, moreSection } from "./search.js";
import { TOP_SHEET, renderSheet } from "./sheet.js";
import { numberValue } from "./number-choice.js";

/* --------- leitor por IA (caixa e investimentos) */
export let AIS = null;
export function setAIS(v) { return (AIS = v); }

export const readyVoice = () => iaOn() && !!(S.voz && S.voz.pronta) && (DEMO || !S.ia || S.ia.pronta !== false);
export function loadVoice(newItem) {
  if (!iaOn()) { S.voz = null; return Promise.resolve({ pronta: false }); }
  MISSING.delete('voz');
  return api.spokenStatus(newItem === true).then(v => (S.voz = v), e => {
    S.voz = null;
    if (e.semRede) wasMissing('voz', e, loadVoice); else S.voz = { pronta: false, fora: true, motivo: e.message };
    return { pronta: false, motivo: e.message };
  }).then(v => { if (!TOP_SHEET) render(); return v; });
}
// a situação da IA: pedida ao abrir o Mais e no Verificar de novo (um pedido de cada vez)
export function loadIA() {
  MISSING.delete('ia');
  if (!S.iaPedido) {
    S.iaPedido = api.iaStatus().then(st => (S.ia = st), e => { wasMissing('ia', e, loadIA); return { pronta: false, motivo: e.message }; })
      .then(st => { S.iaPedido = null; if (S.ui.tab === 'mais') render(); return st; });
  }
  return S.iaPedido;
}
// o Uso da IA, das Configurações e dos Gráficos: de novo depois de 30 s; nos Gráficos, desenha de novo só se o cartão mudou
export const staleUsage = () => iaOn() && !S.usoPedido && !MISSING.has('uso') && (!S.uso || Date.now() - (S.usoEm || 0) > 30000);
export function loadUsage() {
  const before = moreSection() === 'graficos' ? usageChartData(S.uso) : null;
  S.usoPedido = true;
  api.aiUsage().then(u => { S.uso = u; }, e => { if (!S.uso) wasMissing('uso', e, loadUsage); })
    .then(() => { S.usoPedido = false; S.usoEm = Date.now(); if (moreSection() === 'graficos' ? usageChartData(S.uso) !== before : S.ui.tab === 'mais') render(); });
}
export const speakButton = () => readyVoice() ? html`<button class="mic-top" data-a="falar" aria-label="Falar: adicionar lançamento falando" title="Falar">${ic('mic')}<span class="top-lbl">Falar</span></button>` : '';

export let REC = null, recTimer = null, recLevel = 0;
export async function startSpeech() {
  if (REC || !AIS) return;
  Object.assign(AIS, { etapa: 'voz', rec: 'starting', secs: 0, erro: '' });
  renderSheet();
  const g = DEMO && !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia) ? new SimulatedRecorder(l => (recLevel = l)) : new Recorder(l => (recLevel = l));
  REC = g;
  try { await g.start(); }
  catch (err) {
    g.cancel();
    if (REC === g) REC = null;
    if (DEMO) { // na prévia, sem permissão de microfone: segue simulado
      const yes = new SimulatedRecorder(l => (recLevel = l)); REC = yes; await yes.start();
    } else { if (AIS && AIS.etapa === 'voz') { AIS.rec = 'off'; AIS.erro = micError(err); renderSheet(); } return; }
  }
  if (!AIS || AIS.etapa !== 'voz') { if (REC) REC.cancel(); REC = null; return; }
  AIS.rec = 'on'; renderSheet();
  talkFor(numberValue('falar_minutos'));
  clearInterval(recTimer);
  recTimer = setInterval(() => {
    if (!REC) return clearInterval(recTimer);
    const secs = REC.seconds();
    const m = $('.speech-mic'), t = $('.speech-time');
    if (m) m.style.setProperty('--lvl', recLevel.toFixed(2));
    if (t) t.textContent = `${Math.floor(secs / 60)}:${String(Math.floor(secs % 60)).padStart(2, '0')}`;
    if (secs >= VOICE_MAX_S) finishSpeaking();
  }, 120);
}
export function stopSpeech() { clearInterval(recTimer); if (REC) REC.cancel(); REC = null; }
export async function finishSpeaking() {
  const g = REC, s = AIS;
  if (!g || !s) return;
  clearInterval(recTimer); REC = null;
  const pcm = g.stop();
  if (pcm.length < VOICE_RATE * 0.4) { s.rec = 'off'; s.erro = 'Não ouvi nada. Toque no microfone e fale.'; renderSheet(); return; }
  s.etapa = 'transcrevendo'; s.erro = ''; renderSheet();
  try {
    const r = await api.spokenText(pcm);
    if (AIS !== s) return;  // Fechou antes de a fala virar texto (e talvez já abriu outra janela)
    s.texto = r.texto; s.ouvido = r.texto;
    aiRead();
  } catch (e) {
    if (AIS !== s) return;
    Object.assign(s, { etapa: 'voz', rec: 'off', erro: e.message || 'Não consegui transcrever.' });
    renderSheet();
  }
}
export function speechScreen() {
  const s = AIS, on = s.rec === 'on';
  const ex = s.dica === 'invest' ? html`<i>“Apliquei 2 mil num CDB do Banco Sol a 110% do CDI, vence em março de 2028”</i> ou <i>“Paguei a luz, 180 reais”</i>`
    : html`<i>“Gastei 45 no mercado hoje no cartão do Banco Lua”</i>, <i>“Tenho que pagar o IPVA dia 10”</i> ou <i>“Apliquei 2 mil no CDB do Banco Sol”</i>`;
  return {
    titulo: 'Falar', falar: true,  // A janela pequena no computador (o .speak do renderSheet)
    corpo: html`<div class="speech${on ? ' on' : ''}">
        <button class="speech-mic" style=${live('--lvl:0')} data-a="fala-mic" aria-label="${on ? 'Pronto: enviar o que falei' : 'Começar a falar'}"><span class="speech-ring"></span>${ic(on ? 'check' : 'mic')}</button>
        <div class="speech-state">${on ? html`<b>Ouvindo…</b> <span class="speech-time">0:00</span>` : s.rec === 'starting' ? 'Abrindo o microfone…' : 'Toque no microfone e fale'}</div>
        <p class="speech-tip">${on ? 'Toque de novo quando terminar.' : html`Por exemplo: ${ex}.`}</p>
      </div>
      ${s.erro ? html`<div class="msg-error">${s.erro}</div>` : ''}`,
    // Só o Pronto; o X e o Voltar fecham
    pe: html`<button class="btn pri" data-a="fala-ok" ?disabled=${!on}>${ic('check', 'ic-s')}Pronto</button>`,
  };
}
export const heardHTML = s => s.ouvido ? html`<div class="transcript">${ic('mic', 'ic-s')}<span>“${s.ouvido}”</span></div>` : '';
