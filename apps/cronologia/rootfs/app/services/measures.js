// As medidas guardadas (store.data.medidas) e as que chegam sozinhas, dos sensores que a pessoa escolheu para cada um (o celular, a balança). As
// contas ficam no measure-rules.js; o que serve em cada campo, no health-sensors.js. Dado de saúde: fica na casa; não vai à IA, ao CorrerIA nem ao integracao.json.
import crypto from "node:crypto";
import { PART, sensoresParaEscolher, trocaSensor } from "./health-sensors.js";
import { foldText } from "./kinds.js";
import { keyOf, merge, readState, latest } from "./measure-rules.js";
import { medidasDeAntes } from "./old-health-sensors.js";

const WAITING = 5000; // a máxima e a mínima chegam uma depois da outra
const AGAIN = 60 * 60000; // de quanto em quanto tempo os números são lidos de novo
const RECENT = 60 * 86400000; // no Agora, só a medida dos últimos 60 dias

export class Measurements {
  constructor({ ha, store, log, home, espera: waits = WAITING }) {
    Object.assign(this, { ha, store, log, home, espera: waits });
    this.estados = new Map(); // só os dos sensores escolhidos
    this.sumiram = null; // os escolhidos que o Home Assistant não tem mais; null antes da primeira leitura
    this.lido = 0;
    this.esperando = new Map(); // "pessoa|tipo" -> o relógio
  }

  opcoes() {
    return this.store.data.app.medidas || { on: false, celular: false };
  }

  get todas() {
    return this.store.data.medidas;
  }

  /** As de uma pessoa, da mais antiga para a mais nova. */
  de(name) {
    return this.todas[keyOf(this.todas, name)] || [];
  }

  /** Guarda uma, ou troca a do mesmo id; devolve a medida. */
  notesDown(name, m, now = Date.now()) {
    const who = keyOf(this.todas, name);
    const at = m.em === undefined || m.em === null || m.em === "" ? now : Date.parse(m.em);
    if (!who) throw new Error("De quem é a medida?");
    if (!Number.isFinite(at) || at > now + 60000) throw new Error("O dia e a hora não podem ser depois de agora.");
    const id = /^[a-z0-9]{1,16}$/.test(m.id || "") ? m.id : crypto.randomBytes(5).toString("hex");
    const r = merge((this.todas[who] || []).filter((x) => x.id !== id), { ...m, em: at }, id);
    if (!r.igual) {
      this.todas[who] = r.lista;
      this.store.save();
      this.home.changed();
    }
    return r.medida;
  }

  apaga(name, id) {
    const who = keyOf(this.todas, name);
    const l = this.todas[who] || [];
    const m = l.find((x) => x.id === id);
    if (!m) throw new Error("Essa medida já não está na lista.");
    if (l.length > 1) this.todas[who] = l.filter((x) => x !== m);
    else delete this.todas[who];
    this.store.save();
    this.home.changed();
    return m;
  }

  /** O pedaço do índice da casa: a última de cada tipo, por pessoa; null com a opção desligada. */
  indice(now = Date.now()) {
    const o = this.opcoes();
    if (!o.on) return null;
    const peopleList = Object.entries(this.todas).map(([who, l]) => ({ quem: who, ultimas: latest(l).map(({ t, v, w, em: at }) => ({ t, v, ...(w ? { w } : {}), em: at, ...(now - Date.parse(at) < RECENT ? { recente: true } : {}) })) }));
    return { pessoas: peopleList, ...(o.celular && this.sumiram ? { sumiram: this.sumiram } : {}) };
  }

  // ---------------------------------------------------------------- os sensores escolhidos

  ligado() {
    const o = this.opcoes();
    return o.on && o.celular;
  }

  /** [{quem, t, parte, id}]: cada campo escolhido. */
  chosen() {
    return Object.entries(this.opcoes().sensores || {}).flatMap(([who, fields]) => Object.entries(fields).map(([field, id]) => ({ quem: who, campo: field, t: PART[field][0], parte: PART[field][1], id })));
  }

  /** De quem é o celular: a pessoa que ele rastreia (Configurações › Pessoas). */
  dono(device) {
    const devs = this.home.trackerDevices;
    const p = [...this.home.persons.values()].find((x) => (x.trackers || []).some((t) => (devs.get(t) || {}).id === device));
    return p ? p.name : "";
  }

  /** Quem já usava: os sensores que eram achados pelo nome ficam escolhidos, com a marca da última medida. Só uma vez. */
  async trazDeAntes() {
    if (this.opcoes().sensores) return;
    if (!this.home.trackerDevices || !this.home.persons.size) return void (this.lido = 0); // na volta seguinte
    const sensorList = {};
    const brands = this.store.data.medidas_cel;
    for (const [device, fields] of medidasDeAntes(await this.ha.send({ type: "config/entity_registry/list" }))) {
      const who = this.dono(device);
      if (!who) continue;
      const has = sensorList[who] || {};
      sensorList[who] = { ...fields, ...(has.maxima || has.minima ? { maxima: undefined, minima: undefined } : {}), ...has }; // as duas pressões são sempre do mesmo aparelho
      for (const [field, id] of Object.entries(fields)) {
        const was = brands[`${device}|${PART[field][0]}`];
        if (was) brands[`${who}|${id}`] = was;
      }
    }
    this.store.setApp({ medidas: { ...this.opcoes(), sensores: sensorList } });
    if (this.home.onPrefs) this.home.onPrefs();
  }

  /** Lê os números dos escolhidos; de hora em hora, ao ligar, numa escolha nova e ao voltar a falar com o Home Assistant. */
  async tick(now = Date.now(), already = false) {
    if (!this.ligado()) return void (this.lido = 0);
    if (!already && now - this.lido < AGAIN) return;
    this.lido = now;
    await this.trazDeAntes();
    const mineList = this.chosen();
    const ids = new Set(mineList.map((x) => x.id));
    const states = ids.size ? (await this.ha.send({ type: "get_states" })) || [] : [];
    this.estados = new Map(states.filter((s) => ids.has(s.entity_id)).map((s) => [s.entity_id, s]));
    this.sumiram = mineList.filter((x) => !this.estados.has(x.id)).map(({ quem: who, campo: field }) => ({ quem: who, campo: field }));
    for (const [who, t] of new Map(mineList.map((x) => [`${x.quem}|${x.t}`, [x.quem, x.t]])).values()) this.guarda(who, t, now);
    this.home.changed();
  }

  /** Um estado que mudou; diz se era de um destes sensores. */
  estado(id, st) {
    const mineList = this.ligado() ? this.chosen().filter((x) => x.id === id) : [];
    if (!mineList.length) return false;
    this.estados.set(id, st);
    for (const { quem: who, t } of mineList) {
      const k = `${who}|${t}`;
      clearTimeout(this.esperando.get(k));
      const clock = setTimeout(() => {
        this.esperando.delete(k);
        this.guarda(who, t);
      }, this.espera);
      if (clock.unref) clock.unref();
      this.esperando.set(k, clock);
    }
    return true;
  }

  /** Os sensores da casa que servem para as medidas ou para o sono, com a sugestão para cada pessoa. */
  async sensoresPara(group) {
    const { persons, trackerDevices, index } = this.home;
    const [states, ents, devs] = await Promise.all(["get_states", "config/entity_registry/list_for_display", "config/device_registry/list"].map((type) => this.ha.send({ type }, 15000)));
    const devices = (name) => [...persons.values()].filter((p) => foldText(p.name) === foldText(name)).flatMap((p) => (p.trackers || []).map((t) => ((trackerDevices && trackerDevices.get(t)) || {}).id).filter(Boolean));
    const peopleList = (index.people || []).filter((p) => group !== "sono" || !p.pet).map((p) => ({ nome: p.name, rastreadores: devices(p.name) }));
    return sensoresParaEscolher(group, { states: states || [], ents, devs: devs || [], pessoas: peopleList });
  }

  /** O sensor mudou de id no Home Assistant: a escolha e a marca vão junto. */
  trocou(src, to) {
    const sensorList = trocaSensor(this.opcoes().sensores, src, to);
    if (!sensorList) return;
    const brands = this.store.data.medidas_cel;
    for (const k of Object.keys(brands)) if (k.endsWith(`|${src}`)) brands[k.slice(0, -src.length) + to] = brands[k];
    this.store.setApp({ medidas: { ...this.opcoes(), sensores: sensorList } });
    if (this.home.onPrefs) this.home.onPrefs();
  }

  /** A medida de agora dessa pessoa, se é nova: pelo dia que o sensor diz ou, sem ele, pelo número que mudou. */
  guarda(who, t, now = Date.now()) {
    const parts = {};
    let id = "";
    for (const x of this.chosen()) {
      if (x.quem !== who || x.t !== t) continue;
      parts[x.parte] = readState(t, this.estados.get(x.id));
      if (x.parte === "v") id = x.id;
    }
    if (!parts.v || (t === "pressao" && !parts.w)) return;
    const { em: at } = parts.v;
    if (t === "pressao" && at !== parts.w.em) return; // a mínima de uma vez com a máxima de outra
    // a marca fica: quem apagou uma medida do sensor não a recebe de volta
    const brands = this.store.data.medidas_cel;
    const k = `${who}|${id}`;
    const key = at ? new Date(at).toISOString() : [parts.v.n, parts.w && parts.w.n].filter(Boolean).map((n) => Math.round(n * 1000) / 1000).join("/");
    const was = brands[k];
    if (at ? was >= key : was === key) return;
    brands[k] = key;
    this.store.save();
    if (!at && !was) return; // o iPhone e a balança não dizem o dia, e a primeira que chega pode ser antiga
    try {
      this.notesDown(who, { t, v: parts.v.n, w: parts.w && parts.w.n, em: at ? new Date(Math.min(at, now)).toISOString() : "", de: "cel" }, now);
    } catch (err) {
      this.log.warn(`Medida do celular: ${err.message}`);
    }
  }
}
