// Integrações › MemorIA › Como se faz: a folha do MemorIA que explica uma rotina, uma manutenção ou um remédio. Aqui fica só qual é, {id, titulo},
// por "cal|uid" (store.data.folhas): ela é da rotina inteira, e não de um dia, e segue com o evento que troca de uid (data/series.js e
// data/swap-event.js). Quem pede a lista ao MemorIA e diz o caminho que abre uma folha é o shared/how-to-pages.js, igual no ResolvIA. Desligado, nada vai para
// a tela, e o que foi escolhido continua guardado.
import { parseKind, temComo } from "../services/kinds.js";
import { folhaOk } from "../shared/how-to-pages.js";

export const MAX_FOLHAS = 500;

/** As folhas guardadas, conferidas: {"cal|uid": {id, titulo}}. */
export function limpaFolhas(raw) {
  const out = {};
  for (const [k, v] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(-MAX_FOLHAS)) {
    const f = k.length <= 600 && /^calendar\.[a-z0-9_]+\|./.test(k) ? folhaOk(v) : null;
    if (f) out[k] = f;
  }
  return out;
}

export class Como {
  /** achar(cal, titulo, inicio, descricao): a chave "cal|uid" do evento que acabou de entrar no calendário (o server.js dá). */
  constructor({ store, log, home, achar = async () => Promise.reject(new Error("não achei no calendário")) }) {
    Object.assign(this, { store, log, home, achar });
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
  doEvento(cal, uid) {
    return (this.ligado() && this.todas[`${cal}|${uid}`]) || null;
  }

  /** folha: {id, titulo}; null tira. */
  guarda(cal, uid, folha) {
    this.poe(`${cal}|${uid}`, folha);
    this.home.changed();
  }

  poe(chave, folha) {
    const f = folhaOk(folha);
    delete this.todas[chave];
    if (f) this.todas[chave] = f;
    for (const velha of Object.keys(this.todas).slice(0, -MAX_FOLHAS)) delete this.todas[velha];
    this.store.save();
  }

  /** De um evento que acabou de entrar no calendário: o Home Assistant não diz o uid dele, e ele leva um instante para aparecer. */
  async guardaNovo(cal, ev, folha) {
    if (folha === undefined || !temComo((parseKind(ev.description) || {}).kind)) return;
    try {
      const chave = await this.achar(cal, ev.summary, ev.start, ev.description);
      this.guarda(cal, chave.slice(cal.length + 1), folha);
    } catch (err) {
      this.log.warn(`Como se faz de «${ev.summary}»: ${err.message}`);
    }
  }

  /** A parte de uma série que virou outro evento leva a folha dela; a que já tem uma fica com a sua. */
  copia(de, para) {
    if (this.todas[de] && !this.todas[para]) this.poe(para, this.todas[de]);
  }

  /** As férias tiraram a série uid do calendário e a puseram de novo (integrations/away-calendar.js): o evento novo leva a folha. */
  refeito(cal, uid, ev) {
    const f = this.todas[`${cal}|${uid}`];
    return f ? this.guardaNovo(cal, ev, f) : undefined;
  }
}
