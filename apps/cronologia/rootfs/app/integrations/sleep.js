// «A noite»: quanto cada pessoa dormiu, pelos sensores que ela escolheu (services/health-sensors.js): o relógio, a pulseira, o celular. Nada aqui
// sabe o nome de um sensor.
import { IN_MINUTES, trocaSensor } from "../services/health-sensors.js";
import { sonoDeAntes } from "../services/old-health-sensors.js";

const DURATIONS = ["dormiu", "profundo", "leve", "rem", "acordado", "cama"];
const BODY = ["batimentos", "variacao", "oxigenio", "respiracao"];

const two = (n) => String(n).padStart(2, "0");
const hhmm = (d) => `${two(d.getHours())}:${two(d.getMinutes())}`;
const sameDay = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
const data = (v) => {
  const d = v ? new Date(v) : null;
  return d && !Number.isNaN(d.getTime()) ? d : null;
};

/**
 * A noite que acabou hoje, ou null: {dormiu, inicio, fim, profundo, leve, rem, acordado, cama (minutos), batimentos, variacao, oxigenio,
 * respiracao}, só com o que há. sensores: {campo: entity_id}; estado(entity_id) → o estado do Home Assistant. A noite de ontem (hoje não chegou
 * nada), a soneca da tarde e um sensor sem valor não são noite.
 */
export function tonight(sensorList, state, now = new Date()) {
  const read = (field) => {
    const s = sensorList[field] && state(sensorList[field]);
    return s && !["", "unknown", "unavailable"].includes(String(s.state ?? "")) ? s : null;
  };
  const number = (s) => (s && Number.isFinite(Number(s.state)) && Number(s.state) >= 0 ? Number(s.state) : null);
  const minutesCount = (field) => {
    const s = read(field);
    const n = number(s);
    const times = IN_MINUTES[(s && s.attributes && s.attributes.unit_of_measurement) || "min"];
    return n === null || !times ? null : Math.round(n * times);
  };
  // sem o sensor da hora, o próprio «quanto dormiu» às vezes a diz (o Conexão Saúde do Android)
  const total = read("dormiu");
  const doTotal = (total && total.attributes) || {};
  const end = data((read("fim") || {}).state) || data(doTotal.endTime);
  const start = data((read("inicio") || {}).state) || data(doTotal.startTime);
  const arrived = end || (sensorList.fim ? null : data(total && total.last_changed));
  if (!arrived || !sameDay(arrived, now) || arrived > now) return null;
  if (start && ((end && start >= end) || (sameDay(start, now) && start.getHours() >= 12))) return null;
  const out = {};
  for (const field of DURATIONS) {
    const n = minutesCount(field);
    if (n !== null) out[field] = n;
  }
  // sem o total: a soma das fases ou, sem elas, o tempo entre as duas horas, sem o acordado
  if (!out.dormiu) {
    const phases = (out.profundo || 0) + (out.leve || 0) + (out.rem || 0);
    out.dormiu = phases || (start && end ? Math.round((end - start) / 60000) - (out.acordado || 0) : 0);
  }
  if (!(out.dormiu > 0)) return null;
  if (start) out.inicio = hhmm(start);
  if (end) out.fim = hhmm(end);
  for (const field of BODY) {
    const n = number(read(field));
    if (n) out[field] = Math.round(n * 10) / 10;
  }
  return out;
}

const isEqual = (t) =>
  String(t || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .trim();

/**
 * A noite de cada pessoa ao vivo. Desligada (de início), não guarda número de ninguém. O sono fica na casa: não vai à IA, ao CorrerIA nem ao
 * integracao.json.
 */
export class SleepNights {
  /** enabled(): a chave do Sono; escolhas(): {pessoa: {campo: entity_id}}, ou undefined antes da primeira escolha; antes(): a escolha da versão de
   *  antes; guardar(escolhas). */
  constructor({ ha, log, onChange, enabled = () => false, escolhas: choices = () => ({}), antes: before = () => ({}), guardar: stash = () => {} }) {
    Object.assign(this, { ha, log, onChange, enabled, escolhas: choices, antes: before, guardar: stash });
    this.reg = null; // os registros, só até a mudança da versão de antes
    this.estados = new Map();
    this.leu = false;
    this.lendo = null;
  }

  iWant() {
    return new Set(Object.values(this.escolhas() || {}).flatMap((v) => Object.values(v)));
  }

  /** O registro acabou de ser lido. */
  registro(ents, devs) {
    this.reg = this.escolhas() ? null : [ents, devs];
  }

  /** Quem já usava: os sensores que eram achados pelo nome ficam escolhidos, uma vez só. */
  trazDeAntes(peopleList) {
    if (!this.reg || !this.enabled() || this.escolhas() || !peopleList.length) return;
    const names = peopleList.filter((p) => !p.pet).map((p) => p.name);
    this.guardar(sonoDeAntes(...this.reg, names, this.antes()));
    this.reg = null;
    this.ler();
  }

  /** Os números de agora: ao ligar, numa escolha nova e ao voltar a falar com o Home Assistant. */
  ler() {
    if (!this.enabled()) this.estados.clear();
    if (!this.enabled() || !this.iWant().size) return Promise.resolve();
    this.lendo ||= this.ha
      .send({ type: "get_states" })
      .then((allItems) => {
        this.estados.clear();
        for (const st of allItems || []) this.estado(st.entity_id, st, false);
        this.leu = true;
        this.onChange();
      })
      .catch((err) => this.log.warn(`Sono: ${err.message}`))
      .finally(() => (this.lendo = null));
    return this.lendo;
  }

  /** Um estado que mudou; diz se era de um destes sensores. */
  estado(id, st, notifies = true) {
    if (!this.enabled() || !this.iWant().has(id)) return false;
    if (st) this.estados.set(id, st);
    else this.estados.delete(id);
    if (notifies) this.onChange();
    return true;
  }

  /** O sensor mudou de id no Home Assistant: a escolha vai junto. */
  trocou(src, to) {
    const newList = trocaSensor(this.escolhas(), src, to);
    if (newList) this.guardar(newList);
  }

  /** O pedaço do índice da casa: pessoas são as de Mais › Família ({name, pet}); pet não tem noite. sumiram: os escolhidos que não existem mais. */
  index(peopleList, now = new Date()) {
    if (!this.enabled()) return { ligado: false };
    this.trazDeAntes(peopleList);
    const spoken = new Map(Object.entries(this.escolhas() || {}).map(([n, v]) => [isEqual(n), v]));
    const theirOnes = peopleList.filter((p) => !p.pet).flatMap((p) => (spoken.has(isEqual(p.name)) ? [{ quem: p.name, sensores: spoken.get(isEqual(p.name)) }] : []));
    return {
      ligado: true,
      noites: theirOnes.flatMap(({ quem: who, sensores: sensorList }) => {
        const n = tonight(sensorList, (id) => this.estados.get(id), now);
        return n ? [{ quem: who, ...n }] : [];
      }),
      ...(this.leu ? { sumiram: theirOnes.flatMap(({ quem: who, sensores: sensorList }) => Object.entries(sensorList).flatMap(([field, id]) => (this.estados.has(id) ? [] : [{ quem: who, campo: field }]))) } : {}),
    };
  }
}
