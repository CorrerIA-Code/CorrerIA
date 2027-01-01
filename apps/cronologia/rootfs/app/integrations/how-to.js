// Integrações › MemorIA › Como se faz: a folha do MemorIA que explica uma rotina, uma manutenção ou um remédio. Aqui fica só qual é, {id, titulo},
// por "cal|uid" (store.data.folhas): ela é da rotina inteira, e não de um dia, e segue com o evento que troca de uid (data/series.js e
// data/swap-event.js). Quem pede a lista ao MemorIA e diz o caminho que abre uma folha é o shared/how-to-pages.js, igual no ResolvIA. Desligado, nada vai para
// a tela, e o que foi escolhido continua guardado.
import { parseKind, isPossible } from "../services/kinds.js";
import { sheetOk } from "../shared/how-to-pages.js";
import { PLENTY } from "../helpers/plenty.js";

export const MAX_SHEET_COUNT = PLENTY;

/** As folhas guardadas, conferidas: {"cal|uid": {id, titulo}}. */
export function cleanSheets(raw) {
  const out = {};
  for (const [k, v] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(-MAX_SHEET_COUNT)) {
    const f = k.length <= 600 && /^calendar\.[a-z0-9_]+\|./.test(k) ? sheetOk(v) : null;
    if (f) out[k] = f;
  }
  return out;
}

export class HowTo {
  /** achar(cal, titulo, inicio, descricao): a chave "cal|uid" do evento que acabou de entrar no calendário (o server.js dá). */
  constructor({ store, log, home, achar: find = async () => Promise.reject(new Error("não achei no calendário")) }) {
    Object.assign(this, { store, log, home, achar: find });
  }

  get todas() {
    return this.store.data.folhas;
  }

  ligado() {
    return this.store.data.app.folhas_on === true;
  }

  /** Para a tela: {"cal|uid": {id, titulo}}; desligado, nada. */
  indice() {
    return this.ligado() ? { ...this.todas } : {};
  }

  /** A folha de um evento, ou null: desligado, ou sem nenhuma. */
  ofEvent(cal, uid) {
    return (this.ligado() && this.todas[`${cal}|${uid}`]) || null;
  }

  /** folha: {id, titulo}; null tira. */
  guarda(cal, uid, sheet) {
    this.put(`${cal}|${uid}`, sheet);
    this.home.changed();
  }

  put(key, sheet) {
    const f = sheetOk(sheet);
    delete this.todas[key];
    if (f) this.todas[key] = f;
    for (const stale of Object.keys(this.todas).slice(0, -MAX_SHEET_COUNT)) delete this.todas[stale];
    this.store.save();
  }

  /** De um evento que acabou de entrar no calendário: o Home Assistant não diz o uid dele, e ele leva um instante para aparecer. */
  async storeNew(cal, ev, sheet) {
    if (sheet === undefined || !isPossible((parseKind(ev.description) || {}).kind)) return;
    try {
      const key = await this.achar(cal, ev.summary, ev.start, ev.description);
      this.guarda(cal, key.slice(cal.length + 1), sheet);
    } catch (err) {
      this.log.warn(`Como se faz de «${ev.summary}»: ${err.message}`);
    }
  }

  /** A parte de uma série que virou outro evento leva a folha dela; a que já tem uma fica com a sua. */
  copia(src, to) {
    if (this.todas[src] && !this.todas[to]) this.put(to, this.todas[src]);
  }

  /** As férias tiraram o evento uid do calendário e o puseram de novo (integrations/away-calendar.js): o novo leva a folha, pelo uid dele, se já se sabe. */
  refeito(cal, uid, ev) {
    const f = this.todas[`${cal}|${uid}`];
    if (f && ev.uid) return this.copia(`${cal}|${uid}`, `${cal}|${ev.uid}`);
    return f ? this.storeNew(cal, ev, f) : undefined;
  }
}
