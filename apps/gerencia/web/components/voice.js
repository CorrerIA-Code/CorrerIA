/* Gravar a voz e o Falar. */
import { FALTA, faltou } from "../api/server.js";
import { $, DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { iaLer } from "../screens/ai-reader.js";
import { html, live } from "../shared/lit.js";
import { GravadorSimulado } from "../shared/voice-demo.js";
import { Gravador, VOZ_MAX_S, VOZ_TAXA, erroMicrofone } from "../shared/voice-recorder.js";
import { usageChartText } from "./ai-usage.js";
import { ic } from "./date-field.js";
import { iaOn, maisTela } from "./search.js";
import { FOLHA, pintarFolha } from "./sheet.js";

/* --------- leitor por IA (caixa e investimentos) */
export let IAS = null;
export function setIAS(v) { return (IAS = v); }

export const vozPronta = () => iaOn() && !!(S.voz && S.voz.pronta) && (DEMO || !S.ia || S.ia.pronta !== false);
export function carregarVoz(novo) {
  if (!iaOn()) { S.voz = null; return Promise.resolve({ pronta: false }); }
  FALTA.delete('voz');
  return api.vozStatus(novo === true).then(v => (S.voz = v), e => {
    S.voz = null;
    if (e.semRede) faltou('voz', e, carregarVoz); else S.voz = { pronta: false, fora: true, motivo: e.message };
    return { pronta: false, motivo: e.message };
  }).then(v => { if (!FOLHA) render(); return v; });
}
// a situação da IA: pedida ao abrir o Mais e no Verificar de novo (um pedido de cada vez)
export function carregarIA() {
  FALTA.delete('ia');
  if (!S.iaPedido) {
    S.iaPedido = api.iaStatus().then(st => (S.ia = st), e => { faltou('ia', e, carregarIA); return { pronta: false, motivo: e.message }; })
      .then(st => { S.iaPedido = null; if (S.ui.tab === 'mais') render(); return st; });
  }
  return S.iaPedido;
}
// o Uso da IA, das Configurações e dos Gráficos: de novo depois de 30 s; nos Gráficos, desenha de novo só se o cartão mudou
export const usoVelho = () => iaOn() && !S.usoPedido && !FALTA.has('uso') && (!S.uso || Date.now() - (S.usoEm || 0) > 30000);
export function carregarUso() {
  const antes = maisTela() === 'graficos' ? usageChartText(S.uso) : null;
  S.usoPedido = true;
  api.iaUso().then(u => { S.uso = u; }, e => { if (!S.uso) faltou('uso', e, carregarUso); })
    .then(() => { S.usoPedido = false; S.usoEm = Date.now(); if (maisTela() === 'graficos' ? usageChartText(S.uso) !== antes : S.ui.tab === 'mais') render(); });
}
export const botaoFalar = () => vozPronta() ? html`<button class="mic-top" data-a="falar" aria-label="Falar: adicionar lançamento falando" title="Falar">${ic('mic')}<span class="top-lbl">Falar</span></button>` : '';

export let GRAV = null, gravTimer = null, gravNivel = 0;
export async function comecarFala() {
  if (GRAV || !IAS) return;
  Object.assign(IAS, { etapa: 'voz', rec: 'starting', secs: 0, erro: '' });
  pintarFolha();
  const g = DEMO && !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia) ? new GravadorSimulado(l => (gravNivel = l)) : new Gravador(l => (gravNivel = l));
  GRAV = g;
  try { await g.start(); }
  catch (err) {
    g.cancel();
    if (GRAV === g) GRAV = null;
    if (DEMO) { // na prévia, sem permissão de microfone: segue simulado
      const sim = new GravadorSimulado(l => (gravNivel = l)); GRAV = sim; await sim.start();
    } else { if (IAS && IAS.etapa === 'voz') { IAS.rec = 'off'; IAS.erro = erroMicrofone(err); pintarFolha(); } return; }
  }
  if (!IAS || IAS.etapa !== 'voz') { if (GRAV) GRAV.cancel(); GRAV = null; return; }
  IAS.rec = 'on'; pintarFolha();
  clearInterval(gravTimer);
  gravTimer = setInterval(() => {
    if (!GRAV) return clearInterval(gravTimer);
    const secs = GRAV.segundos();
    const m = $('.voz-mic'), t = $('.voz-tempo');
    if (m) m.style.setProperty('--lvl', gravNivel.toFixed(2));
    if (t) t.textContent = `${Math.floor(secs / 60)}:${String(Math.floor(secs % 60)).padStart(2, '0')}`;
    if (secs >= VOZ_MAX_S) terminarFala();
  }, 120);
}
export function pararFala() { clearInterval(gravTimer); if (GRAV) GRAV.cancel(); GRAV = null; }
export async function terminarFala() {
  const g = GRAV;
  if (!g || !IAS) return;
  clearInterval(gravTimer); GRAV = null;
  const pcm = g.stop();
  if (pcm.length < VOZ_TAXA * 0.4) { IAS.rec = 'off'; IAS.erro = 'Não ouvi nada. Toque no microfone e fale.'; pintarFolha(); return; }
  IAS.etapa = 'transcrevendo'; IAS.erro = ''; pintarFolha();
  try {
    const r = await api.vozTexto(pcm);
    if (!IAS) return;
    IAS.texto = r.texto; IAS.ouvido = r.texto;
    iaLer();
  } catch (e) {
    if (!IAS) return;
    Object.assign(IAS, { etapa: 'voz', rec: 'off', erro: e.message || 'Não consegui transcrever.' });
    pintarFolha();
  }
}
export function telaFala() {
  const s = IAS, on = s.rec === 'on';
  const ex = s.dica === 'invest' ? html`<i>“Apliquei 2 mil num CDB do Banco Sol a 110% do CDI, vence em março de 2028”</i> ou <i>“Paguei a luz, 180 reais”</i>`
    : html`<i>“Gastei 45 no mercado hoje no cartão do Banco Lua”</i>, <i>“Tenho que pagar o IPVA dia 10”</i> ou <i>“Apliquei 2 mil no CDB do Banco Sol”</i>`;
  return {
    titulo: 'Falar', falar: true,  // A janela pequena no computador (o .falar do pintarFolha)
    corpo: html`<div class="voz${on ? ' on' : ''}">
        <button class="voz-mic" style=${live('--lvl:0')} data-a="fala-mic" aria-label="${on ? 'Pronto: enviar o que falei' : 'Começar a falar'}"><span class="voz-anel"></span>${ic(on ? 'check' : 'mic')}</button>
        <div class="voz-estado">${on ? html`<b>Ouvindo…</b> <span class="voz-tempo">0:00</span>` : s.rec === 'starting' ? 'Abrindo o microfone…' : 'Toque no microfone e fale'}</div>
        <p class="voz-dica">${on ? 'Toque de novo quando terminar.' : html`Por exemplo: ${ex}.`}</p>
      </div>
      ${s.erro ? html`<div class="msg-erro">${s.erro}</div>` : ''}`,
    // Só o Pronto; o X e o Voltar fecham
    pe: html`<button class="btn pri" data-a="fala-ok" ?disabled=${!on}>${ic('check', 'ic-s')}Pronto</button>`,
  };
}
export const ouvidoHTML = s => s.ouvido ? html`<div class="ouvido">${ic('mic', 'ic-s')}<span>“${s.ouvido}”</span></div>` : '';
