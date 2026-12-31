// Trazer do ResolvIA: as tarefas de uma lista viram rotinas na agenda.
import { foldText, buildDescription, isoWithOffset } from "./kinds.js";
import { toHAEvent } from "../helpers/events.js";
import { taskKey } from "../integrations/todos.js";
import { toIsoDay } from "../shared/dates.js";
import { F, coded } from "./home-values.js";

/** De quanto em quanto tempo a rotina volta. O ResolvIA diz os dias; mais de 365 só na repetição por meses, que ele manda como 30 dias cada um. */
const afterOf = (every) => (!every ? null : every > 365 ? { n: Math.round(every / 30), unit: "meses" } : { n: every, unit: "dias" });

export const BringFromResolvia = (Base) => class extends Base {
  /**
   * The tasks of a to-do list as routines would come out of them (Mais › Configurações › Integrações ›
   * Trazer uma lista): points and repetition from the ResolvIA, the first date, and
   * whether a routine with that name already exists here.
   */
  bringPreview(entityId) {
    if (this.store.data.app.resolvia_on !== true) throw coded("resolvia_off", "A integração com o ResolvIA está desligada em Mais › Configurações › Integrações.");
    const allItems = this.todos;
    const st = allItems && allItems.states.get(entityId);
    if (!st) throw coded("not_found", "Essa lista não existe mais");
    const f = Number((st.attributes && st.attributes.supported_features) || 0);
    const app = allItems.app(Date.now(), { fresh: true });
    const every = (uid) => {
      const n = Number(app && app.repete && app.repete[entityId] && app.repete[entityId][uid]);
      return Number.isFinite(n) && n > 0 ? Math.round(n) : null;
    };
    const today = new Date();
    const t0 = toIsoDay(today);
    const existing = new Set([...this.occurrences()].filter((o) => o.k.kind === "rotina").map((o) => foldText(o.raw.summary)));
    const datesAreDeadlines = !!(f & (16 | 32)) && !(app && (app.semPrazo || []).includes(entityId));
    // Numa lista que não aceita data, o prazo é o que o ResolvIA guarda, o mesmo do cartão das tarefas; e a já concluída volta no dia que ele diz (o
    // de antes não diz: hoje mais os dias da repetição)
    const stored = (app && app.prazos !== false && app.prazosApp && app.prazosApp[entityId]) || {};
    const comeBack = (app && app.volta && app.volta[entityId]) || {};
    const notesList = (app && app.notasApp && app.notasApp[entityId]) || {}; // As que a lista não aceita e o ResolvIA guarda
    const attachments = (app && app.anexos && app.anexos[entityId]) || {};
    const steps = (app && app.passos && app.passos[entityId]) || {};
    // A rotina não tem passos: eles vão para as observações dela, um por linha
    const withSteps = (text, itemList) => (itemList && itemList.length ? [text, `Passos:\n${itemList.map((x) => `- ${x}`).join("\n")}`].filter(Boolean).join("\n\n") : text);
    const out = [];
    for (const i of allItems.items.get(entityId) || []) {
      if (!i.uid || !String(i.summary || "").trim()) continue;
      if (/\[cr:[0-9a-f]{8}\]/.test(i.description || "")) continue; // a maintenance/routine of this app (Levar para o ResolvIA)
      const n = every(i.uid);
      const done = i.status === "completed";
      if (done && !n) continue; // finished and doesn't come back: nothing to bring
      const due = String((datesAreDeadlines && i.due) || stored[taskKey(i.summary)] || "");
      let date = t0;
      let time = null;
      if (done) {
        const day = (comeBack[i.uid] || "").slice(0, 10) || toIsoDay(new Date(today.getFullYear(), today.getMonth(), today.getDate() + n));
        date = day > t0 ? day : t0;
      } else if (due) {
        const day = due.slice(0, 10);
        // a late task that repeats stays late (it shows in red); a one-off one starts today
        date = n || day >= t0 ? day : t0;
        if (due.length > 10) {
          const d = new Date(due);
          if (Number.isFinite(d.getTime())) time = `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
        }
      }
      out.push({ uid: i.uid, summary: String(i.summary).trim().slice(0, 200), notes: withSteps(String(i.description || "").trim() || notesList[taskKey(i.summary)] || "", steps[taskKey(i.summary)]).slice(0, 2000), anexos: attachments[taskKey(i.summary)] || 0, points: allItems.pointsOf(entityId, i.summary, app), every: n, date, time, done, exists: existing.has(foldText(i.summary)) });
    }
    out.sort((a, b) => (a.every || 999) - (b.every || 999) || a.summary.localeCompare(b.summary, "pt-BR"));
    return { entity_id: entityId, name: (st.attributes && st.attributes.friendly_name) || entityId, canDelete: !!(f & 2), items: out };
  }

  /**
   * Creates one Rotina da casa per chosen task ("Depois de feita" N days when it repeats in
   * the ResolvIA, "Só uma vez" otherwise) and takes the tasks out of the list.
   */
  async bring({ entity_id, calendar, uids, remove = true }) {
    const preview = this.bringPreview(entity_id);
    const feat = this.features(calendar);
    if (!/^calendar\.[a-z0-9_]+$/.test(calendar || "") || !(feat & F.CREATE)) throw coded("not_supported", "Esse calendário não aceita compromissos novos");
    const want = new Set(Array.isArray(uids) ? uids : []);
    const chosen = preview.items.filter((i) => want.has(i.uid));
    if (!chosen.length) throw coded("invalid_format", "Escolha ao menos uma tarefa");
    const created = [];
    for (const it of chosen) {
      const k = { kind: "rotina", who: "", points: it.points || 0, notes: it.notes, after: afterOf(it.every), history: [] };
      const event = { summary: it.summary, description: buildDescription(k) };
      const [y, m, d] = it.date.split("-").map(Number);
      if (it.time) {
        const [h, mi] = it.time.split(":").map(Number);
        const s = new Date(y, m - 1, d, h, mi);
        event.start = isoWithOffset(s);
        event.end = isoWithOffset(new Date(s.getTime() + 30 * 60000));
      } else {
        event.start = it.date;
        event.end = toIsoDay(new Date(y, m - 1, d + 1));
      }
      await this.ha.send({ type: "calendar/event/create", entity_id: calendar, event: toHAEvent(event) });
      created.push(it);
    }
    this.refreshCalendar(calendar);
    let removed = 0;
    if (remove && preview.canDelete) {
      // a done task that repeats would be created again by the ResolvIA: open it first, then delete it
      const done = created.filter((i) => i.done);
      for (const i of done) await this.todos.setDone(entity_id, i.uid, false).catch(() => {});
      if (done.length) await new Promise((r) => setTimeout(r, 1200));
      await this.ha.send({ type: "call_service", domain: "todo", service: "remove_item", service_data: { item: created.map((i) => i.uid) }, target: { entity_id } });
      removed = created.length;
      // and tell the ResolvIA (2.10.2+) to forget their repetition and points
      await this.paraResolvia("resolvia_esquecer", { entity_id, uids: created.map((i) => i.uid), tarefas: created.map((i) => i.summary), origem: "CronologIA" });
      this.todos.refresh(entity_id);
    }
    this.log.info(`Trazidas do ResolvIA (${preview.name}): ${created.length} rotinas em ${calendar}${removed ? ", tiradas da lista" : ""}`);
    this.changed();
    return { created: created.length, removed, calendar };
  }
};
