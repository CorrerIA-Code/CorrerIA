// O aviso das vacinas no celular, uma semana antes de cada dose, de dia. As contas ficam no vaccine-rules.js.
import { hashDe } from "./calendar-notices.js";
import { ymdOf } from "./kinds.js";
import { dataBR, diasAte, nomesDe, pendentes, quandoTexto } from "./vaccine-rules.js";

const HORAS = [10, 20];
const ANTES = 7;

export class Vacinas {
  constructor({ store, log, home, agenda }) {
    Object.assign(this, { store, log, home, agenda });
    this.busy = false;
  }

  /** Quem recebe: o celular da pessoa (ou de quem recebe por ela), o de Quem cuida ou, sem ninguém, os de todos. */
  celulares(nome) {
    const dela = this.home.phonesOf(nome);
    if (dela.length) return dela;
    const cuida = this.home.carePhones();
    return cuida.length ? cuida : this.agenda.todos();
  }

  async tick(agora = Date.now()) {
    const { vacinas, people } = this.store.data.app;
    if (!vacinas || !vacinas.on || !vacinas.avisar || this.busy) return;
    const h = new Date(agora).getHours();
    if (h < HORAS[0] || h >= HORAS[1]) return;
    this.busy = true;
    try {
      const hoje = ymdOf(new Date(agora));
      for (const { quem, doses } of pendentes(people, hoje, ANTES)) {
        // a que já tinha passado quando o aviso foi ligado fica só no Agora
        const novas = doses.filter((d) => diasAte(d.quando, hoje) >= -3 && !this.store.data.sent[`vacina|${quem}|${d.id}|${d.quando}`]);
        if (!novas.length) continue;
        const celulares = this.celulares(quem);
        for (const d of novas) this.store.markSent(`vacina|${quem}|${d.id}|${d.quando}`, "on", celulares);
        const dia = novas[0].quando;
        const quando = quandoTexto(dia, hoje);
        await this.agenda.envia(celulares, `💉 Vacinas de ${quem}`, `${nomesDe(novas, 5)}: ${quando ? `${quando}${/^em \d+\sdias$/.test(quando) ? `, ${dataBR(dia).slice(0, 5)}` : ""}` : `desde ${dataBR(dia).slice(0, 5)}`}.`, `cronologia-vacina-${hashDe(quem)}`);
      }
    } finally {
      this.busy = false;
    }
  }
}
