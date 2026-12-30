// O Gravar conversa: o microfone do Falar (voice.js) que grava por muito tempo. O som sai da memória a cada pedaço (drena) e vai para o MemorIA em
// ordem, cada um a partir do byte em que o de antes parou (envia); sem a rede, espera na fila.
import { Recorder, VOICE_RATE } from "../shared/voice.js";

const CHUNK = VOICE_RATE * 2 * 30; // 30 s de cada vez
const STOPPED_MS = 4000;

export class VoiceRecorder extends Recorder {
  /** manda(pos, bytes): grava o pedaço no servidor; um erro {code: "falta", tem} diz de onde ele quer continuar. */
  constructor(onLevel, send) {
    super(onLevel);
    this.manda = send;
    this.fila = [];
    this.pos = 0;
    this.antes = 0; // os segundos de antes de um Continuar
    this.sobra = new Float32Array(0);
    this.ouvido = { length: 0, em: Date.now() };
  }

  seconds() {
    return this.antes + super.seconds();
  }

  /** O celular dormiu ou outro app pegou o microfone: nada novo há 4 segundos. */
  parou() {
    if (this.length !== this.ouvido.length) this.ouvido = { length: this.length, em: Date.now() };
    const band = this.stream && this.stream.getTracks()[0];
    return !band || band.readyState === "ended" || Date.now() - this.ouvido.em > STOPPED_MS;
  }

  /** O que foi ouvido desde o último pedaço, pronto para ir. */
  drain() {
    const all = new Float32Array(this.sobra.length + this.chunks.reduce((n, c) => n + c.length, 0));
    all.set(this.sobra);
    let o = this.sobra.length;
    for (const c of this.chunks) {
      all.set(c, o);
      o += c.length;
    }
    this.chunks = [];
    // a conversão é a do Falar; o resto que não dá um ponto inteiro espera o pedaço seguinte
    const r = new Recorder();
    r.rate = this.rate;
    r.chunks = [all];
    r.length = all.length;
    const pcm = r.stop();
    this.sobra = all.slice(Math.min(all.length, Math.round((pcm.length * this.rate) / VOICE_RATE)));
    const bytes = new Uint8Array(pcm.buffer);
    for (let i = 0; i < bytes.length; i += CHUNK) this.fila.push(bytes.subarray(i, i + CHUNK));
  }

  /** Manda a fila, um pedaço de cada vez; o que não foi continua nela. */
  envia() {
    if (!this.indo) this.indo = this._sends().finally(() => (this.indo = null));
    return this.indo;
  }

  async _sends() {
    while (this.fila.length) {
      const p = this.fila[0];
      try {
        await this.manda(this.pos, p);
      } catch (err) {
        if (err.code === "falta" && Number.isInteger(err.tem)) this.pos = err.tem;
        throw err;
      }
      this.pos += p.length;
      this.fila.shift();
    }
  }

  /** De novo, com o microfone aberto outra vez. */
  async continues() {
    this.fecha();
    this.antes = this.seconds();
    this.length = 0;
    this.ouvido = { length: 0, em: Date.now() };
    await this.start();
  }

  /** Solta o microfone; o que foi ouvido fica na fila. */
  fecha() {
    this._close();
    this.drain();
  }
}
