// Sensores no Home Assistant, for dashboards and automations, with Mais › Configurações › Integrações ›
// Sensores on (the same switch of sensor.resolvia_ia_hoje):
// - sensor.resolvia_atrasados: how many tasks are late, the tasks in the attributes (the Alexa says it when you get home);
// - sensor.resolvia_vence_hoje: how many are due today, with the time of each;
// - binary_sensor.resolvia_compras: on while a shopping list has something to buy, the items in the attributes (at the
//   zone of the market, the list on the phone).
// - sensor.resolvia_paradas: how many pending tasks have been on their list for longer than the Parada depois de
//   of the house (the Paradas of the Gráficos), the oldest first.
// The same lists as the screens: the hidden ones and the ones whose dates are only information stay out; with
// Controlar prazos off, nothing is late or due. Published when the items change (once a second at most) and every 15
// minutes (the day turns); nothing is sent when nothing changed. 2.164.0: the counts with state_class measurement (the long history of Home Assistant); with De quem é on, quem in each
// task and por_pessoa in the late ones (SE-RE1); every 5 minutes, one of them gone (Home Assistant restarted) sends them
// all again (SE-VA2, check()).
import { dueParts } from "../services/due-alert.js";
import { datesInfo } from "../data/store.js";
import { STALE_DAYS } from "../services/per-task.js";
import { foldTrim } from "../shared/text.js";
import { toIsoDay } from "../shared/dates.js";
import { fitList } from "../shared/sensor-lists.js";

const DAY = 86400000;
export const SENSOR_IDS = ["sensor.resolvia_atrasados", "sensor.resolvia_vence_hoje", "sensor.resolvia_paradas", "binary_sensor.resolvia_compras"];
const GONE = "apagado";
const SHOP_RE = /shopping|compra|mercado|supermerc|feira/;

/** A shopping list: the icon chosen in Personalizar, or the name (the same rule of the screen). */
export function isShopping(id, l) {
  const icon = l && l.prefs && l.prefs.icon;
  // Sem ícone ("sem", 2.70.0) goes by the name
  return icon && icon !== "sem" ? icon === "shopping-cart" : SHOP_RE.test(foldTrim(`${(l && l.name) || ""} ${id}`));
}

/**
 * What the sensors say. lists: Map entity_id -> {name, features, prefs}; items: Map entity_id -> items (with the
 * deadlines of the app); dueOn: Controlar prazos; ownersOn: De quem é (prefs.owner of each list); idades: when each
 * pending item was first seen ({todo.x: {uid: ms}}, data/ages.js), for the paradas (without it, no sensor of paradas);
 * limits: the table with how much Home Assistant keeps (without it, the lists go whole).
 */
export function sensorStates(lists, items, { now = new Date(), dueOn = true, ownersOn = false, idades: ages = null, parada: staleDays = STALE_DAYS, limits = null } = {}) {
  const fit = (attributes, key) => (limits ? fitList(attributes, key, limits) : attributes);
  const today = toIsoDay(now);
  const late = [];
  const due = [];
  const stale = [];
  const shop = [];
  const shopLists = new Set();
  for (const [id, l] of lists) {
    if (!l || (l.prefs && l.prefs.hidden)) continue;
    const pending = (items.get(id) || []).filter((i) => i && i.status !== "completed" && i.summary);
    // SE-RE1: whose the list is (a list of everyone: null)
    const who = ownersOn ? (l.prefs && typeof l.prefs.owner === "string" && l.prefs.owner.trim()) || null : undefined;
    const src = (t) => (ownersOn ? { ...t, quem: who } : t);
    if (ages) {
      for (const i of pending) {
        const seen = i.uid && (ages[id] || {})[i.uid];
        if (Number.isFinite(seen) && Math.floor((now.getTime() - seen) / DAY) > staleDays) stale.push([seen, src({ tarefa: String(i.summary).trim(), lista: l.name, desde: toIsoDay(new Date(seen)) })]);
      }
    }
    if (isShopping(id, l)) {
      for (const i of pending) {
        shop.push({ item: String(i.summary).trim(), lista: l.name });
        shopLists.add(l.name);
      }
    }
    if (!dueOn || datesInfo(l.prefs, l.features)) continue;
    for (const i of pending) {
      const p = dueParts(i.due);
      if (!p) continue;
      const t = { tarefa: String(i.summary).trim(), lista: l.name };
      if (p.day < today) late.push(src({ ...t, prazo: p.day }));
      else if (p.day === today) due.push(src({ ...t, horario: p.time || null }));
    }
  }
  late.sort((a, b) => a.prazo.localeCompare(b.prazo) || a.tarefa.localeCompare(b.tarefa, "pt-BR"));
  due.sort((a, b) => (a.horario || "99").localeCompare(b.horario || "99") || a.tarefa.localeCompare(b.tarefa, "pt-BR"));
  stale.sort((a, b) => a[0] - b[0] || a[1].tarefa.localeCompare(b[1].tarefa, "pt-BR"));
  const shopping = {
    "binary_sensor.resolvia_compras": {
      state: shop.length ? "on" : "off",
      attributes: fit({ friendly_name: "ResolvIA: compras", icon: shop.length ? "mdi:cart" : "mdi:cart-outline", quantidade: shop.length, listas: [...shopLists], itens: shop }, "itens"),
    },
  };
  // As paradas, as dos Gráficos, da mais velha para a mais nova
  const stops = ages
    ? {
        "sensor.resolvia_paradas": {
          state: stale.length,
          attributes: fit({ friendly_name: "ResolvIA: paradas", icon: "mdi:timer-sand", unit_of_measurement: "tarefas", state_class: "measurement", itens: stale.map(([, t]) => t) }, "itens"),
        },
      }
    : {};
  // Sem o Controlar prazos, os sensores de prazo saem do Home Assistant (não ficam em 0)
  if (!dueOn) return { ...stops, ...shopping };
  // SE-RE1: com o De quem é, quantas atrasadas de cada um (as das listas de todos ficam de fora)
  const byPerson = {};
  for (const t of late) if (t.quem) byPerson[t.quem] = (byPerson[t.quem] || 0) + 1;
  return {
    "sensor.resolvia_atrasados": {
      state: late.length,
      attributes: fit({ friendly_name: "ResolvIA: atrasados", icon: "mdi:alert-circle-outline", unit_of_measurement: "tarefas", state_class: "measurement", tarefas: late, ...(ownersOn ? { por_pessoa: byPerson } : {}) }, "tarefas"),
    },
    "sensor.resolvia_vence_hoje": {
      state: due.length,
      attributes: fit({ friendly_name: "ResolvIA: vence hoje", icon: "mdi:calendar-today", unit_of_measurement: "tarefas", state_class: "measurement", tarefas: due }, "tarefas"),
    },
    ...stops,
    ...shopping,
  };
}

export class TaskSensors {
  /** {rest, token, log, enabled: () => bool, lists: () => Map, items: Map, dueOn: () => bool, ownersOn: () => bool, idades: () => object, parada: () => dias, limits: () => table} */
  constructor({ rest, token, log, enabled, lists, items, dueOn, ownersOn = () => false, idades: ages = () => null, parada: staleDays = () => STALE_DAYS, limits = () => null }) {
    Object.assign(this, { rest, token, log, enabled, lists, items, dueOn, ownersOn, idades: ages, parada: staleDays, limits });
    this.last = {};
    this.timer = null;
    this.warned = false;
  }

  /** After a change of the items: once a second at most. */
  schedule() {
    if (this.timer || !this.enabled()) return;
    this.timer = setTimeout(() => {
      this.timer = null;
      this.publish().catch(() => {});
    }, 1000);
  }

  async publish(now = new Date()) {
    if (!this.rest || !this.token || !this.enabled()) return;
    const states = sensorStates(this.lists(), this.items, { now, dueOn: this.dueOn(), ownersOn: this.ownersOn(), idades: this.idades(), parada: this.parada(), limits: this.limits() });
    // O que saiu (o Controlar prazos desligado) é apagado do Home Assistant, uma vez
    for (const id of SENSOR_IDS) {
      if (id in states || this.last[id] === GONE) continue;
      try {
        const res = await fetch(`${this.rest}/states/${id}`, { method: "DELETE", headers: { authorization: `Bearer ${this.token}` }, signal: AbortSignal.timeout(10000) });
        if (res.ok || res.status === 404) this.last[id] = GONE;
      } catch {
        /* offline: tries again next time */
      }
    }
    for (const [id, body] of Object.entries(states)) {
      const sig = JSON.stringify(body);
      if (this.last[id] === sig) continue;
      try {
        const res = await fetch(`${this.rest}/states/${id}`, {
          method: "POST",
          headers: { authorization: `Bearer ${this.token}`, "content-type": "application/json" },
          body: sig,
          signal: AbortSignal.timeout(10000),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        this.last[id] = sig;
        this.warned = false;
      } catch (err) {
        if (!this.warned) this.log.warn(`Sensor ${id}: ${err.message}`);
        this.warned = true;
      }
    }
  }

  /**
   * 2.164.0 (sensores.md, SE-VA2, como o CorrerIA 1.138.0): a cada 5 minutos, o primeiro sensor mandado é conferido; o
   * Home Assistant que reiniciou não o tem mais (404), e todos vão de novo na hora, sem esperar os 15 minutos. true: mandou.
   */
  async check() {
    if (!this.rest || !this.token || !this.enabled()) return false;
    const id = Object.keys(this.last).filter((k) => this.last[k] !== GONE).sort()[0];
    if (!id) return false;
    try {
      const res = await fetch(`${this.rest}/states/${id}`, { headers: { authorization: `Bearer ${this.token}` }, signal: AbortSignal.timeout(10000) });
      if (res.status !== 404) return false;
    } catch {
      return false; // fora do ar: a volta seguinte vê
    }
    for (const k of Object.keys(this.last)) if (this.last[k] !== GONE) delete this.last[k];
    await this.publish();
    return true;
  }

  /** Sensores off: they go away from Home Assistant. */
  async remove() {
    this.last = {};
    if (!this.rest || !this.token) return;
    for (const id of SENSOR_IDS) {
      try {
        await fetch(`${this.rest}/states/${id}`, { method: "DELETE", headers: { authorization: `Bearer ${this.token}` }, signal: AbortSignal.timeout(10000) });
      } catch {
        /* offline: it goes with the next restart of Home Assistant */
      }
    }
  }
}
