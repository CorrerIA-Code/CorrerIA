// O aviso das vacinas no celular, uma semana antes de cada dose, de dia. As contas ficam no vaccine-rules.js.
import { hashOf } from "./calendar-notices.js";
import { ymdOf } from "./kinds.js";
import { brDate, daysUntil, listNamesOf, pendingItems, whenText } from "./vaccine-rules.js";

const HOURS = [10, 20];
const BEFORE = 7;

export class Vaccines {
  constructor({ store, log, home, agenda: calendar }) {
    Object.assign(this, { store, log, home, agenda: calendar });
    this.busy = false;
  }

  /** Quem recebe: o celular da pessoa (ou de quem recebe por ela), o de Quem cuida ou, sem ninguém, os de todos. */
  celulares(name) {
    const its = this.home.phonesOf(name);
    if (its.length) return its;
    const takesCare = this.home.carePhones();
    return takesCare.length ? takesCare : this.agenda.todos();
  }

  async tick(now = Date.now()) {
    const { vacinas: vaccines, people } = this.store.data.app;
    if (!vaccines || !vaccines.on || !vaccines.avisar || this.busy) return;
    const h = new Date(now).getHours();
    if (h < HOURS[0] || h >= HOURS[1]) return;
    this.busy = true;
    try {
      const today = ymdOf(new Date(now));
      for (const { quem: who, doses } of pendingItems(people, today, BEFORE)) {
        // a que já tinha passado quando o aviso foi ligado fica só no Agora
        const newList = doses.filter((d) => daysUntil(d.quando, today) >= -3 && !this.store.data.sent[`vacina|${who}|${d.id}|${d.quando}`]);
        if (!newList.length) continue;
        const phones = this.celulares(who);
        for (const d of newList) this.store.markSent(`vacina|${who}|${d.id}|${d.quando}`, "on", phones);
        const day = newList[0].quando;
        const when = whenText(day, today);
        await this.agenda.envia(phones, `💉 Vacinas de ${who}`, `${listNamesOf(newList, 5)}: ${when ? `${when}${/^em \d+\sdias$/.test(when) ? `, ${brDate(day).slice(0, 5)}` : ""}` : `desde ${brDate(day).slice(0, 5)}`}.`, `cronologia-vacina-${hashOf(who)}`);
      }
    } finally {
      this.busy = false;
    }
  }
}
