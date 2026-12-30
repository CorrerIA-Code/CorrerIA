// A pontuação, as recompensas e as tarefas do ResolvIA.
import { store, resolviaOn } from "../services/context.js";
import { allItems, home } from "../services/wiring.js";
import { PLENTY } from "../helpers/plenty.js";

/** A pontuação e as recompensas. */
export const scoreRoutes = {
  "cronologia/score/reassign"(id, type, msg) {
    home.reassign(String(msg.key || ""), String(msg.who || ""));
    return this.result(id);
  },

  "cronologia/score/extra"(id, type, msg) {
    home.extraPoints(String(msg.who || ""), msg.points, msg.title);
    return this.result(id);
  },

  "cronologia/score/demerit"(id, type, msg) {
    return this.result(id, home.demerit(String(msg.demerit || ""), String(msg.who || "")));
  },

  "cronologia/score/remove"(id, type, msg) {
    home.removePoints(String(msg.key || ""));
    return this.result(id);
  },

  "cronologia/score/log"(id, type, msg) {
    return this.result(id, home.scoreLog(msg.before, msg.limit, msg.from, msg.to));
  },

  "cronologia/score/restore"(id, type, msg) {
    home.restorePoints(String(msg.key || ""));
    return this.result(id);
  },

  "cronologia/score/prizes"(id, type, msg) {
    store.setPrizes(String(msg.period || ""), msg.shared, msg.per);
    home.changed();
    return this.result(id);
  },

  "cronologia/score/reward"(id, type, msg) {
    store.setReward(String(msg.period || ""), msg.text);
    home.changed();
    return this.result(id);
  },

  "cronologia/score/delivered"(id, type, msg) {
    store.setDelivered(String(msg.period || ""), !!msg.delivered);
    home.changed();
    return this.result(id);
  },
};

/** As tarefas do ResolvIA. */
export const taskRoutes = {
  async "cronologia/todo/add"(id, type, msg) {
    if (!resolviaOn()) return this.error(id, "resolvia_off", "A integração com o ResolvIA está desligada em Mais › Configurações › Integrações.");
    const t = msg.task || {};
    const added = await allItems.add(String(msg.entity_id || ""), { summary: t.summary, date: t.date, time: t.time, description: t.description });
    // the room and the equipment (InventarIA in the ResolvIA): the ResolvIA keeps them, by the task name
    const okId = (v) => v && /^[A-Za-z0-9_-]{1,64}$/.test(String(v));
    // several items (ResolvIA 2.31): the ResolvIA takes the room from them
    const equips = (Array.isArray(t.equips) ? t.equips : [t.equip]).filter(okId).map(String).slice(0, PLENTY);
    // several rooms (without items): a list (ResolvIA 2.39.2)
    const rooms = [...new Set((Array.isArray(t.rooms) ? t.rooms : [t.room]).filter(okId).map(String))].slice(0, PLENTY);
    // prazo: the deadline of a list without dates, kept by the ResolvIA (2.59.0+)
    if (rooms.length || equips.length || added.prazo) {
      const event_data = { entity_id: String(msg.entity_id || ""), tarefa: String(t.summary || "").trim(), origem: "CronologIA" };
      if (rooms.length) event_data.comodo = rooms.length === 1 ? rooms[0] : rooms;
      if (equips.length) event_data.equipamento = equips.length === 1 ? equips[0] : equips;
      if (added.prazo) event_data.prazo = added.prazo;
      await home.paraResolvia("resolvia_comodo", event_data);
    }
    return this.result(id);
  },

  // Mais › Configurações › Integrações › Trazer uma lista do ResolvIA: preview, then create the routines
  "cronologia/todo/bring_preview"(id, type, msg) {
    return this.result(id, home.bringPreview(String(msg.entity_id || "")));
  },

  async "cronologia/todo/bring"(id, type, msg) {
    if (!resolviaOn()) return this.error(id, "resolvia_off", "A integração com o ResolvIA está desligada em Mais › Configurações › Integrações.");
    return this.result(id, await home.bring({ entity_id: String(msg.entity_id || ""), calendar: String(msg.calendar || ""), uids: msg.uids, remove: msg.remove !== false }));
  },

  async "cronologia/todo/set"(id, type, msg) {
    if (!resolviaOn()) return this.error(id, "resolvia_off", "A integração com o ResolvIA está desligada em Mais › Configurações › Integrações.");
    await allItems.setDone(msg.entity_id, msg.uid, !!msg.done);
    const summary = allItems.summaryOf(msg.entity_id, msg.uid);
    const points = allItems.pointsOf(msg.entity_id, summary);
    const who = String(msg.who || home.personOfUser(this.user.id, this.user.name) || "");
    return this.result(id, points ? home.todoPoints(msg.entity_id, msg.uid, summary, points, !!msg.done, who) : null);
  },
};
