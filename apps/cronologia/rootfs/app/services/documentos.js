// O aviso dos documentos que vencem no celular (90 e 30 dias antes e no dia) e a faxina das fotos do documento apagado. As contas ficam no
// documentos-regras.js; a foto nunca vai para a IA, o Gemini Notebook nem os outros apps (server.js).
import { hashDe } from "./agenda-avisa.js";
import { avisosDe, nomeDoc, situacao } from "./documentos-regras.js";
import { ymdOf } from "./kinds.js";
import { dataBR } from "./vacinas-regras.js";

const HORAS = [10, 20];

export class Documentos {
  constructor({ store, log, home, agenda }) {
    Object.assign(this, { store, log, home, agenda });
    this.busy = false;
  }

  /** Os ids de todos os documentos da casa, para a faxina das fotos. */
  ids() {
    return new Set(Object.values(this.store.data.app.people || {}).flatMap((p) => ((p && p.docs) || []).map((d) => d.id)));
  }

  async tick(agora = Date.now()) {
    if (this.store.anexos) this.store.anexos.varrerDocumentos(this.ids(), agora);
    const { documentos, people } = this.store.data.app;
    if (!documentos || !documentos.on || !documentos.avisar || this.busy) return;
    const h = new Date(agora).getHours();
    if (h < HORAS[0] || h >= HORAS[1]) return;
    this.busy = true;
    try {
      const hoje = ymdOf(new Date(agora));
      for (const { quem, d, marco } of avisosDe(people, hoje)) {
        const chave = `documento|${d.id}|${marco}|${d.vence}`;
        if (this.store.data.sent[chave]) continue;
        const celulares = this.home.vacinas.celulares(quem);
        this.store.markSent(chave, "on", celulares);
        const t = situacao(d, hoje).texto;
        await this.agenda.envia(celulares, `🪪 ${nomeDoc(d)} de ${quem}`, `${t[0].toUpperCase()}${t.slice(1)}${/dias$/.test(t) ? `, em ${dataBR(d.vence)}` : ""}.`, `cronologia-documento-${hashDe(d.id)}`);
      }
    } finally {
      this.busy = false;
    }
  }
}
