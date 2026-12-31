// O aviso das vacinas no celular, antes de cada dose: quantos dias e a que hora, a casa escolhe (uma semana e 10h, de início). As contas ficam no vaccine-rules.js.
import { hashOf } from "./calendar-notices.js";
import { ymdOf } from "./kinds.js";
import { brDate, daysUntil, listNamesOf, pendingItems, whenText } from "./vaccine-rules.js";
import { chosenDays, isNoticeTime } from "./house-hours.js";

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
    if (!isNoticeTime("vacinas", vaccines.hora, now)) return;
    this.busy = true;
    try {
      const today = ymdOf(new Date(now));
      for (const { quem: who, doses } of pendingItems(people, today, chosenDays("vacinas", vaccines.antes)[0])) {
        // a que já tinha passado quando o aviso foi ligado fica só no Agora
        const newList = doses.filter((d) => daysUntil(d.quando, today) >= -3 && !this.store.wasSent(`vacina|${who}|${d.id}|${d.quando}`, "on", now));
        if (!newList.length) continue;
        const phones = this.celulares(who);
        for (const d of newList) this.store.markSent(`vacina|${who}|${d.id}|${d.quando}`, "on", phones);
        const day = newList[0].quando;
        const when = whenText(day, today);
        const n = await this.agenda.envia(phones, `💉 Vacinas de ${who}`, `${listNamesOf(newList, 5)}: ${when ? `${when}${/^em \d+\sdias$/.test(when) ? `, ${brDate(day).slice(0, 5)}` : ""}` : `desde ${brDate(day).slice(0, 5)}`}.`, `cronologia-vacina-${hashOf(who)}`);
        if (phones.length) for (const d of newList) this.store.received(`vacina|${who}|${d.id}|${d.quando}`, n, "on", now);
      }
    } finally {
      this.busy = false;
    }
  }
}
