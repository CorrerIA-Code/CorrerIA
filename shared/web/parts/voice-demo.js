/* O microfone de mentira da demonstração. */
/* global VOICE_RATE_PT -- de cada app */
// na prévia, sem microfone: finge que ouviu, para mostrar o caminho todo
export class SimulatedRecorder {
  constructor(onLevel) { this.aoNivel = onLevel; this.t0 = 0; }
  async start() { this.t0 = Date.now(); this.iv = setInterval(() => this.aoNivel && this.aoNivel(0.2 + Math.random() * 0.6), 120); }
  segundos() { return (Date.now() - this.t0) / 1000; }
  stop() { clearInterval(this.iv); return new Int16Array(Math.round(VOICE_RATE_PT * Math.max(1, this.segundos()))); }
  cancel() { clearInterval(this.iv); }
}
