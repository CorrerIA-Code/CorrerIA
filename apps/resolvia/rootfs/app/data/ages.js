// Sugestões: how long each pending item has been on its list. Home Assistant doesn't keep when an item was created, so the app notes the first time
// it sees each pending item (the document idades of the banco, data/tables.js). Items already on the lists when this started count from that day. A
// completed item leaves the file; if it comes back (reopened, repeated), it counts again from then. Inicio, since when it notes (the Idade das
// pendências says «desde» for the items it found already there); a file of before gets its oldest one.
export class Ages {
  constructor({ banco, log }) {
    this.banco = banco; // shared/database.js
    this.log = log;
    this.map = {}; // entity_id -> {uid: first seen (ms)}
    this.inicio = 0; // since when (ms)
    this.timer = null;
    this.faltaLer = true; // what couldn't be read is never written over: it is read, and joined, before the first save
    banco.aoRefazer.push(() => this.flush());
    try {
      this._ler();
    } catch (err) {
      log.warn(`Não consegui ler as idades: ${err.message}. Tento de novo antes de gravar.`);
    }
  }

  _ler() {
    if (!this.faltaLer) return;
    const raw = this.banco.lerSe("idades");
    const daqui = this.map;
    this.map = {};
    for (const [id, uids] of Object.entries(raw.itens && typeof raw.itens === "object" ? raw.itens : {})) {
      if (!/^todo\.[a-z0-9_]+$/.test(id) || !uids || typeof uids !== "object") continue;
      const clean = {};
      // a list seen since then: only what is still on it, each since when it was first seen
      for (const [uid, at] of Object.entries(uids)) if (Number.isFinite(at) && (!daqui[id] || Object.hasOwn(daqui[id], uid))) clean[uid] = at;
      this.map[id] = clean;
    }
    for (const [id, uids] of Object.entries(daqui)) this.map[id] = { ...uids, ...this.map[id] };
    this.inicio = Number.isFinite(raw.inicio) ? raw.inicio : this.inicio;
    if (!Number.isFinite(raw.inicio)) {
      const vistos = Object.values(this.map).flatMap((m) => Object.values(m));
      this.inicio = vistos.length ? Math.min(...vistos) : 0; // gravado na próxima mudança; sem nada, o da primeira vez
    }
    this.faltaLer = false;
  }

  /**
   * The current items of a list (from todo/item/subscribe). voltaram: the ones Restaurar put back, Map uid → since when each was on its list (0: the
   * copy doesn't say).
   */
  track(id, items, now = Date.now(), voltaram = null) {
    if (!this.inicio) this.inicio = now;
    const before = this.map[id] || {};
    const next = {};
    let changed = false;
    for (const i of items || []) {
      if (!i || !i.uid || i.status === "completed") continue;
      if (before[i.uid]) next[i.uid] = before[i.uid];
      else {
        next[i.uid] = (voltaram && voltaram.get(i.uid)) || now;
        this.inicio = Math.min(this.inicio, next[i.uid]);
        changed = true;
      }
    }
    if (!changed && Object.keys(before).length !== Object.keys(next).length) changed = true;
    if (!changed) return;
    if (Object.keys(next).length) this.map[id] = next;
    else delete this.map[id];
    this._save();
  }

  all() {
    return this.map;
  }

  /** Lists whose entity_id changed in Home Assistant ({old: new}): each item keeps the day it was first seen. */
  renameLists(troca) {
    if (!Object.keys(this.map).some((id) => Object.hasOwn(troca, id))) return;
    const out = {};
    for (const [id, uids] of Object.entries(this.map)) {
      const m = (out[Object.hasOwn(troca, id) ? troca[id] : id] ||= {});
      for (const [uid, at] of Object.entries(uids)) m[uid] = Math.min(at, m[uid] || at);
    }
    this.map = out;
    this._save();
  }

  _save() {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.flush(), 2000);
  }

  flush() {
    clearTimeout(this.timer);
    this.timer = null;
    try {
      this._ler();
      this.banco.gravar("idades", { versao: 1, inicio: this.inicio, itens: this.map });
    } catch (err) {
      this.log.warn(`Não consegui gravar as idades: ${err.message}`);
    }
  }
}
