// Os sensores do CronologIA no Home Assistant (os remédios de hoje, a manutenção vencida, o placar, as férias e as rotinas que faltam).
import { isoWithOffset, ymdOf, cleanAway } from "../services/kinds.js";
import { saysWho } from "../services/take-turns.js";
import { msOf } from "../services/home-values.js";

// what Sensores no Home Assistant creates (and removes when turned off) (férias and the routines still to do today too; the next appointment is in
// integrations/next-sensor.js)
const SENSORS = ["sensor.cronologia_remedios_hoje", "binary_sensor.cronologia_remedio_atrasado", "sensor.cronologia_manutencoes_vencidas", "sensor.cronologia_placar", "binary_sensor.cronologia_ferias", "sensor.cronologia_rotinas_pendentes", "sensor.cronologia_proximo_remedio", "sensor.cronologia_rotinas_atrasadas", "sensor.cronologia_proxima_manutencao"];
const DATE_RANGE = { manha: "Manhã", tarde: "Tarde", noite: "Noite" };

export const HouseSensors = (Base) => class extends Base {
  /** Mais › Configurações › Integrações › Sensores no Home Assistant (off unless turned on). */
  sensorsOn() {
    return this.store.data.app.sensors_on === true;
  }

  /** Off: the sensors go away from Home Assistant (states made by the app; nothing else to clean). */
  async removeSensors() {
    this.sensorsJson = "";
    if (!this.token) return;
    for (const entity of SENSORS) {
      try {
        await fetch(`${this.rest}/states/${entity}`, { method: "DELETE", headers: { authorization: `Bearer ${this.token}` }, signal: AbortSignal.timeout(10000) });
      } catch {
        /* offline: they go with the next restart of Home Assistant */
      }
    }
  }

  /**
   * O Home Assistant que reiniciou esquece os sensores. A cada 5 minutos, o server.js pergunta pelo de remédios; sumido (404), todos vão de novo na
   * hora. true: mandou de novo (e o server.js manda os outros: o próximo compromisso e o Uso da IA).
   */
  async checkSensors() {
    if (!this.index || !this.token || !this.sensorsOn() || !this.sensorsJson) return false;
    try {
      const res = await fetch(`${this.rest}/states/${SENSORS[0]}`, { headers: { authorization: `Bearer ${this.token}` }, signal: AbortSignal.timeout(10000) });
      if (res.status !== 404) return false;
    } catch {
      return false; // fora do ar: a volta seguinte vê
    }
    this.sensorsJson = "";
    this.placarFora = false;
    await this.publishSensors();
    return true;
  }

  async publishSensors() {
    if (!this.index || !this.token || !this.sensorsOn()) return;
    const ix = this.index;
    const pending = ix.meds.filter((m) => !m.taken);
    const late = ix.meds.filter((m) => m.state === "atrasado");
    const next = pending.find((m) => m.state === "depois");
    // O nome «CronologIA: …» (SE-VA3), o histórico longo nos que contam (SE-VA1, state_class) e três novos: o próximo remédio (SE-CR1), as rotinas
    // atrasadas (SE-CR2) e a próxima manutenção (SE-CR3)
    const now = Date.now();
    const nextOne = pending.filter((m) => m.state === "depois" && m.time && Number.isFinite(msOf(m.start))).sort((a, b) => msOf(a.start) - msOf(b.start))[0] || null;
    const ms = nextOne ? msOf(nextOne.start) : 0;
    const desc = (m) => `${m.time ? `${m.time} ` : ""}${m.summary}${m.who ? ` (${m.who})` : ""}`;
    // Modo férias: the house rests, so no maintenance is due (the medicines go on)
    const overdue = ix.away ? [] : ix.maint.filter((m) => m.state === "vencida");
    const soon = ix.away ? [] : ix.maint.filter((m) => m.state === "perto");
    const sensors = {
      "sensor.cronologia_remedios_hoje": {
        state: pending.length,
        attributes: { friendly_name: "CronologIA: remédios a tomar hoje", icon: "mdi:pill", unit_of_measurement: "doses", state_class: "measurement", tomados: ix.meds.filter((m) => m.state === "tomado").length, pulados: ix.meds.filter((m) => m.state === "pulado").length, total: ix.meds.length, atrasados: late.map(desc), proximo: next ? desc(next) : null, pendentes: pending.map(desc) },
      },
      "binary_sensor.cronologia_remedio_atrasado": {
        state: late.length ? "on" : "off",
        attributes: { friendly_name: "CronologIA: remédio atrasado", device_class: "problem", icon: "mdi:pill-off", atrasados: late.map(desc) },
      },
      "sensor.cronologia_manutencoes_vencidas": {
        state: overdue.length,
        attributes: { friendly_name: "CronologIA: manutenções vencidas", icon: "mdi:wrench-clock", unit_of_measurement: "itens", state_class: "measurement", vencidas: overdue.map((m) => `${m.summary} (${m.due})`), proximas: soon.map((m) => `${m.summary} (${m.due})`) },
      },
      "sensor.cronologia_proximo_remedio": {
        state: nextOne ? isoWithOffset(new Date(ms)) : "unknown",
        attributes: { friendly_name: "CronologIA: próximo remédio", icon: "mdi:pill-multiple", device_class: "timestamp", remedio: nextOne ? nextOne.summary : null, dose: nextOne ? nextOne.dose || null : null, quem: nextOne ? nextOne.who || null : null, minutos: nextOne ? Math.max(0, Math.round((ms - now) / 60000)) : null },
      },
    };
    // a próxima que ainda não venceu (as vencidas estão no de manutenções vencidas); no modo férias também, só a data
    const nxt = ix.maint.filter((m) => m.days >= 0).sort((a, b) => a.days - b.days || String(a.summary).localeCompare(String(b.summary), "pt-BR"))[0] || null;
    sensors["sensor.cronologia_proxima_manutencao"] = {
      state: nxt ? nxt.due : "unknown",
      attributes: { friendly_name: "CronologIA: próxima manutenção", icon: "mdi:wrench-outline", device_class: "date", titulo: nxt ? nxt.summary : null, dias: nxt ? nxt.days : null },
    };
    // Férias (on while away: the house in away mode, the alarm on) and the routines still to do today
    const away = cleanAway(this.store.data.app.away);
    const ahead = away && away.to >= ymdOf(new Date()) ? away : null;
    sensors["binary_sensor.cronologia_ferias"] = {
      state: ix.away ? "on" : "off",
      attributes: { friendly_name: "CronologIA: férias", icon: ix.away ? "mdi:beach" : "mdi:home-outline", de: ahead ? ahead.from : null, ate: ahead ? ahead.to : null },
    };
    const chores = ix.routines.filter((r) => r.kind === "rotina");
    const todo = chores.filter((r) => !r.done);
    const descR = (r) => `${r.summary}${r.who ? ` (${saysWho(r)})` : ""}`;
    const inPeriod = (id) => todo.filter((r) => r.period === id).length;
    sensors["sensor.cronologia_rotinas_pendentes"] = {
      state: todo.length,
      attributes: { friendly_name: "CronologIA: rotinas pendentes", icon: "mdi:broom", unit_of_measurement: "rotinas", state_class: "measurement", feitas: chores.length - todo.length, total: chores.length, manha: inPeriod("manha"), tarde: inPeriod("tarde"), noite: inPeriod("noite"), pendentes: todo.map(descR) },
    };
    // as rotinas atrasadas agora: as mesmas do número dos Gráficos (history.js, rotinas_atrasadas)
    const lateOnes = ix.routines.filter((r) => r.late > 0 && !r.done);
    sensors["sensor.cronologia_rotinas_atrasadas"] = {
      state: lateOnes.length,
      attributes: { friendly_name: "CronologIA: rotinas atrasadas", icon: "mdi:clock-alert-outline", unit_of_measurement: "rotinas", state_class: "measurement", itens: lateOnes.map((r) => ({ rotina: r.summary, quem: r.who || null, periodo: DATE_RANGE[r.period] || null })) },
    };
    const sc = ix.score;
    if (sc && sc.enabled) {
      sensors["sensor.cronologia_placar"] = {
        state: sc.leader || (sc.rows.some((r) => r.points > 0) ? "Empate" : "Ninguém"),
        attributes: { friendly_name: "CronologIA: placar", icon: "mdi:trophy", pontos: Object.fromEntries(sc.rows.map((r) => [r.name, r.points])), premio: sc.current.reward || (Object.keys(sc.current.prizes).length ? Object.entries(sc.current.prizes).map(([n, t]) => `${n}: ${t}`).join(" · ") : null), premios: sc.current.prizes, periodo: sc.current.label, termina: sc.current.end },
      };
    }
    // os minutos do próximo remédio mudam a cada vez: vai quando outra coisa mudou, ou a cada 10 minutos
    const json = JSON.stringify(sensors).replace(/"minutos":\d+/, "");
    if (json === this.sensorsJson && Date.now() - this.sensorsAt < 10 * 60000) return;
    this.sensorsJson = json;
    this.sensorsAt = Date.now();
    for (const [entity, body] of Object.entries(sensors)) {
      try {
        const res = await fetch(`${this.rest}/states/${entity}`, {
          method: "POST",
          headers: { authorization: `Bearer ${this.token}`, "content-type": "application/json" },
          body: JSON.stringify(body),
          signal: AbortSignal.timeout(10000),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
      } catch (err) {
        this.sensorsJson = "";
        return this.log.warn(`Sensor ${entity}: ${err.message}`);
      }
    }
    // O Usar recompensas desligado tira o sensor do placar do Home Assistant (antes, ficava parado no último valor); depois dos outros; uma vez por
    // desligada (e na primeira depois de começar)
    if (sensors["sensor.cronologia_placar"]) this.placarFora = false;
    else if (!this.placarFora) {
      this.placarFora = true;
      try {
        await fetch(`${this.rest}/states/sensor.cronologia_placar`, { method: "DELETE", headers: { authorization: `Bearer ${this.token}` }, signal: AbortSignal.timeout(10000) });
      } catch {
        this.placarFora = false; // fora do ar: tenta na próxima
      }
    }
  }
};
