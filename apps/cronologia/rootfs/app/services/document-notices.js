// O aviso dos documentos que vencem no celular (90 e 30 dias antes e no dia, ou os dias e a hora que a casa escolhe) e a faxina das fotos do documento apagado. As contas ficam no
// document-rules.js; a foto nunca vai para a IA, o Gemini Notebook nem os outros apps (server.js).
import { hashOf } from "./calendar-notices.js";
import { noticesOf, docName, situation } from "./document-rules.js";
import { ymdOf } from "./kinds.js";
import { brDate } from "./vaccine-rules.js";
import { chosenDays, isNoticeTime } from "./house-hours.js";

export class Documents {
  constructor({ store, log, home, agenda: calendar }) {
    Object.assign(this, { store, log, home, agenda: calendar });
    this.busy = false;
  }

  /** Os ids de todos os documentos da casa, para a faxina das fotos. */
  ids() {
    return new Set(Object.values(this.store.data.app.people || {}).flatMap((p) => ((p && p.docs) || []).map((d) => d.id)));
  }

  async tick(now = Date.now()) {
    if (this.store.anexos) this.store.anexos.scanDocuments(this.ids(), now);
    const { documentos: documents, people } = this.store.data.app;
    if (!documents || !documents.on || !documents.avisar || this.busy) return;
    if (!isNoticeTime("documentos", documents.hora, now)) return;
    this.busy = true;
    try {
      const today = ymdOf(new Date(now));
      for (const { quem: who, d, marco: milestone } of noticesOf(people, today, chosenDays("documentos", documents.antes))) {
        const key = `documento|${d.id}|${milestone}|${d.vence}`;
        if (this.store.wasSent(key, "on", now)) continue;
        const phones = this.home.vacinas.celulares(who);
        this.store.markSent(key, "on", phones);
        const t = situation(d, today).texto;
        const n = await this.agenda.envia(phones, `🪪 ${docName(d)} de ${who}`, `${t[0].toUpperCase()}${t.slice(1)}${/dias$/.test(t) ? `, em ${brDate(d.vence)}` : ""}.`, `cronologia-documento-${hashOf(d.id)}`);
        if (phones.length) this.store.received(key, n, "on", now);
      }
    } finally {
      this.busy = false;
    }
  }
}
