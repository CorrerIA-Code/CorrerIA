/* Gravar o microfone para o Falar, e a frase de quando ele não abre. */
/* global noSite -- de cada app */
// O microfone grava PCM cru, 16 kHz, 16 bits, mono (o que a fala para texto do Home Assistant recebe, igual ao Assist).
// O aoNivel recebe o volume (0 a 1), para a tela; o start() falha com o erro do navegador, que o microphoneError explica.
export const VOICE_RATE_PT = 16000, SPEECH_MAX_S = 120;
export class VoiceRecorder {
  constructor(onLevel) { this.aoNivel = onLevel; this.pedacos = []; this.total = 0; this.taxa = VOICE_RATE_PT; }
  async start() {
    const md = navigator.mediaDevices;
    if (!md || !md.getUserMedia) throw Object.assign(new Error('sem api'), { name: 'NoApi' });
    this.stream = await md.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    const AC = window.AudioContext || window.webkitAudioContext;
    try { this.ctx = new AC({ sampleRate: VOICE_RATE_PT }); } catch { this.ctx = new AC(); } // alguns navegadores só gravam na taxa deles: reamostra no fim
    if (this.ctx.state === 'suspended') await this.ctx.resume().catch(() => {});
    this.taxa = this.ctx.sampleRate;
    this.src = this.ctx.createMediaStreamSource(this.stream);
    this.no = this.ctx.createScriptProcessor(4096, 1, 1);
    this.no.onaudioprocess = e => {
      const d = e.inputBuffer.getChannelData(0);
      this.pedacos.push(new Float32Array(d));
      this.total += d.length;
      let s = 0;
      for (let i = 0; i < d.length; i += 4) s += d[i] * d[i];
      if (this.aoNivel) this.aoNivel(Math.min(1, Math.sqrt(s / (d.length / 4)) * 5));
    };
    this.src.connect(this.no);
    this.no.connect(this.ctx.destination); // a saída fica muda; só mantém o nó rodando
  }
  segundos() { return this.total / this.taxa; }
  stop() {
    this._requestClose();
    const everything = new Float32Array(this.total);
    let o = 0;
    for (const c of this.pedacos) { everything.set(c, o); o += c.length; }
    this.pedacos = [];
    const k = this.taxa / VOICE_RATE_PT, n = Math.floor(everything.length / k), out = new Int16Array(n);
    for (let i = 0; i < n; i++) {
      // a média de cada janela: um passa-baixa simples quando o navegador gravou a 44,1/48 kHz
      const a = Math.floor(i * k), b = Math.max(a + 1, Math.min(everything.length, Math.floor((i + 1) * k)));
      let s = 0;
      for (let j = a; j < b; j++) s += everything[j];
      const v = Math.max(-1, Math.min(1, s / (b - a)));
      out[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
    }
    return out;
  }
  cancel() { this._requestClose(); this.pedacos = []; this.total = 0; }
  _requestClose() {
    try { if (this.no) this.no.onaudioprocess = null; if (this.src) this.src.disconnect(); if (this.no) this.no.disconnect(); } catch { /* já fechado */ }
    if (this.stream) for (const t of this.stream.getTracks()) t.stop();
    if (this.ctx && this.ctx.state !== 'closed') this.ctx.close().catch(() => {});
    this.stream = null; this.no = null; this.src = null;
  }
}
export function microphoneError(err) {
  const n = (err && err.name) || '';
  if (n === 'NotAllowedError' || n === 'SecurityError') return `O microfone está bloqueado para o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}. Libere no cadeado ao lado do endereço ou, no celular, nas permissões do app.`;
  if (n === 'NotFoundError' || n === 'OverconstrainedError') return 'Não achei um microfone neste aparelho.';
  if (n === 'NotReadableError') return 'O microfone está sendo usado por outro app. Feche o outro e tente de novo.';
  if (n === 'NoApi') return window.isSecureContext === false
    ? (noSite() ? 'O microfone só funciona num endereço seguro (https).' : 'O microfone só funciona com o Home Assistant num endereço seguro (https), como o do Home Assistant Cloud.')
    : 'Este navegador não deixa usar o microfone aqui.';
  console.warn('Microfone:', err);  // a frase do navegador vem em inglês: fica no registro da tela
  return 'Não consegui abrir o microfone. Tente de novo.';
}
