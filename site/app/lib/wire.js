// O fio de um app: a ligação (WebSocket) dele, com a casa do site de um lado e o Home Assistant do outro. Com a base no Home Assistant, a queda
// dele fecha a do app, que liga de novo sozinho. Com ele só para os aparelhos, a do app continua, e os aparelhos vêm vazios até ele voltar.
import { HomeConnection, matcher } from "./requests.js";

const WAITING = 5000; // com o Home Assistant só para os aparelhos, ninguém espera por ele mais do que isto

export class Wire {
  /** ponte: a Ponte; app: a ligação do app, já apresentada; fechar(): encerra a do app (e chama o fechar daqui). */
  constructor(bridge, app, close) {
    Object.assign(this, { ponte: bridge, app, encerrar: close, ha: null, pronta: false, sem: false, fechado: false, fila: [], modo: bridge.modo() });
    this.daqui = new HomeConnection(bridge.casa, (x) => app.enviar(JSON.stringify(x)));
    this.junta = matcher(bridge.casa);
    if (this.modo !== "ha") app.enviar(JSON.stringify({ type: "auth_ok", ha_version: "" }));
    if (this.modo === "site") return;
    if (this.modo === "aparelhos" && bridge.fora) this.sem = true;
    else this._open();
  }

  fechar() {
    this.fechado = true; // foi o app que saiu: a queda da ligação de lá não diz nada do Home Assistant
    clearTimeout(this.espera);
    this.daqui.fechar();
    if (this.ha) this.ha.close();
  }

  _open() {
    const ha = (this.ha = this.ponte.wsHA());
    ha.binaryType = "arraybuffer";
    if (this.modo === "aparelhos") this.espera = setTimeout(() => this._fell(), WAITING);
    ha.addEventListener("close", () => this._fell());
    ha.addEventListener("error", () => {
      if (this.fechado) return;
      this.ponte.log("Ponte: sem ligação com o Home Assistant");
      this._fell();
    });
    ha.addEventListener("message", (ev) => {
      if (this.pronta) return this._came(ev.data);
      const v = JSON.parse(ev.data);
      if (v.type === "auth_required") return ha.send(JSON.stringify({ type: "auth", access_token: this.ponte.token }));
      clearTimeout(this.espera);
      if (this.modo === "ha") this.app.enviar(ev.data); // auth_ok ou auth_invalid
      if (v.type !== "auth_ok") return this._fell();
      this.pronta = true;
      for (const x of this.fila.splice(0)) this.ponte.doApp(x, ha, this.app);
    });
  }

  _came(datum) {
    if (typeof datum !== "string") return this.app.enviar(Buffer.from(datum));
    const t = this.junta.veio(datum);
    if (t) this.app.enviar(t);
  }

  _fell() {
    clearTimeout(this.espera);
    if (this.fechado || this.sem) return;
    if (this.modo === "ha") return this.encerrar();
    this.sem = true;
    this.pronta = false;
    this.ponte.caiu();
    const l = [...this.junta.espera.values()];
    this.junta.espera.clear();
    this.fila = [];
    for (const d of l) this.daqui.asked(d, true);
    if (this.ha) this.ha.close();
  }

  /** O que é daqui é respondido aqui; o resto vai ao Home Assistant como veio. */
  mensagem(m) {
    let l = null;
    if (typeof m === "string") {
      try {
        l = [].concat(JSON.parse(m)).filter((d) => d && typeof d === "object");
      } catch {
        return this.ponte.log("Ponte: um módulo mandou algo que não é um pedido");
      }
    }
    const goes = l && l.filter((d) => !this.daqui.asked(d, this.sem));
    if (this.modo === "site" || this.sem || (l && !goes.length)) return;
    for (const d of goes || []) this.junta.asked(d);
    const text = !l || goes.length === l.length ? m : JSON.stringify(goes.length === 1 ? goes[0] : goes);
    if (this.pronta) this.ponte.doApp(text, this.ha, this.app);
    else this.fila.push(text);
  }
}
