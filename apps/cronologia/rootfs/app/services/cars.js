// Os carros da casa (store.data.carros): as leituras do painel, digitadas ou do sensor de quilômetros do Home Assistant, e as manutenções que mudam
// de dia quando o carro anda mais ou menos. As contas ficam em car-rules.js.
import { newIdFor } from "./document-rules.js";
import { findCar, withReading, odometers, readingAge, kmFromState, kmOnDay, cleanCars, cleanLeft, MAX_CARS, whereToPut, byTime, nextTime, pace, lastReading, STALE_ITEM } from "./car-rules.js";
import { eachLabel, foldText, movedTo, ymdOf } from "./kinds.js";
import { NAME } from "../shared/text-sizes.js";

const F_UPDATE = 4; // o calendário deixa mudar um evento
const AGAIN = 60 * 60000;
const WAITING = 60000; // o calendário leva um instante para contar que o evento mudou

export class Cars {
  constructor({ ha, store, log, home }) {
    Object.assign(this, { ha, store, log, home });
    this.lido = 0;
    this.movi = new Map(); // o dia de antes de cada uma que o app acabou de mudar: {era, em}
    this.antes = new Map(); // o posto de antes de cada Feito, para o Desfazer dele
    this.fila = Promise.resolve();
  }

  ligado() {
    return this.store.data.app.carros_on === true;
  }

  get todos() {
    return this.store.data.carros;
  }

  de(id) {
    const c = this.todos.find((x) => x.id === id);
    if (!c) throw new Error("Esse carro já não está na lista.");
    return c;
  }

  guarda(itemList) {
    this.store.data.carros = cleanCars(itemList);
    this.store.save();
    this.home.changed();
  }

  // ---------------------------------------------------------------- o cadastro

  /** Um carro novo ou mudado: {id?, nome, sensor, por_mes, km?}; km: o do painel hoje. Devolve o carro. */
  async salva(v, now = Date.now()) {
    const name = String((v && v.nome) || "").replace(/[\s;:]+/g, " ").trim().slice(0, NAME);
    if (!name) throw new Error("Escreva o nome do carro.");
    const was = v.id ? this.de(v.id) : null;
    const isEqual = findCar(this.todos.map((c) => ({ nome: c.nome, id: c.id })), name);
    if (isEqual && isEqual.id !== v.id) throw new Error(`Já existe um carro com o nome ${isEqual.nome}.`);
    if (!was && this.todos.length >= MAX_CARS) throw new Error(`Cabem até ${MAX_CARS} carros.`);
    const c = { id: was ? was.id : newIdFor(), leituras: [], ...was, nome: name, sensor: String(v.sensor || ""), por_mes: v.por_mes || (was && was.por_mes) };
    // quem já se chamou assim deixa o nome para este; e este guarda o de antes, que está escrito nas manutenções
    if (was && foldText(was.nome) !== foldText(name)) c.antes = [was.nome, ...(was.antes || [])];
    if (v.km !== undefined && v.km !== "" && v.km !== null) c.leituras = withReading(c, { em: ymdOf(new Date(now)), km: v.km }, ymdOf(new Date(now)));
    this.guarda(was ? this.todos.map((x) => (x.id === c.id ? c : x)) : [...this.todos, c]);
    if (c.sensor) await this.tick(now, true).catch((err) => this.log.warn(`Quilômetros do carro: ${err.message}`));
    await this.fixes(now);
    return this.de(c.id);
  }

  /** Os que saíram nos últimos 30 dias, com as leituras: o Desfazer da tela e o do «Vendeu?» do InventarIA. */
  gone(now = Date.now()) {
    return cleanLeft(this.store.data.carros_saidos, now);
  }

  apaga(id, now = Date.now()) {
    const c = this.de(id);
    this.store.data.carros_saidos = cleanLeft([...this.gone(now), { ...c, saiu: new Date(now).toISOString(), pos: this.todos.indexOf(c) }], now);
    this.guarda(this.todos.filter((x) => x !== c));
    return c;
  }

  volta(id, now = Date.now()) {
    const l = this.gone(now);
    const s = l.find((x) => x.id === id);
    if (!s || this.todos.some((x) => x.id === id)) throw new Error("Não dá mais para desfazer.");
    const isEqual = findCar(this.todos, s.nome);
    if (isEqual) throw new Error(`Já existe um carro com o nome ${isEqual.nome}.`);
    if (this.todos.length >= MAX_CARS) throw new Error(`Cabem até ${MAX_CARS} carros.`);
    this.store.data.carros_saidos = l.filter((x) => x !== s);
    this.guarda([...this.todos.slice(0, s.pos), s, ...this.todos.slice(s.pos)]);
    return this.de(id);
  }

  // ---------------------------------------------------------------- as leituras

  /** Uma leitura do painel; devolve {leitura, mudaram: [{nome, dia}]}. */
  async notesDown(id, { km, em: at }, now = Date.now()) {
    const c = this.de(id);
    const today = ymdOf(new Date(now));
    c.leituras = withReading(c, { em: at || today, km }, today);
    this.guarda(this.todos);
    return { leitura: this.de(id).leituras.find((l) => l.em === (at || today)), mudaram: await this.fixes(now) };
  }

  async tira(id, at, now = Date.now()) {
    const c = this.de(id);
    const l = c.leituras.find((x) => x.em === at);
    if (!l) throw new Error("Essa leitura já não está na lista.");
    c.leituras = c.leituras.filter((x) => x !== l);
    this.guarda(this.todos);
    await this.fixes(now);
    return l;
  }

  /** Os sensores do Home Assistant que marcam o total de quilômetros. */
  async sensores() {
    return odometers(await this.ha.send({ type: "get_states" }));
  }

  /** De hora em hora: o número do carro ligado ao Home Assistant (um por dia) e o dia das manutenções. */
  async tick(now = Date.now(), already = false) {
    const outside = this.gone(now);
    if (outside.length !== (this.store.data.carros_saidos || []).length) {
      this.store.data.carros_saidos = outside; // passaram dos 30 dias
      this.store.save();
    }
    if (!this.ligado() || !this.todos.length) return void (this.lido = 0);
    if (!already && now - this.lido < AGAIN) return;
    this.lido = now;
    const with_ = this.todos.filter((c) => c.sensor);
    if (with_.length) {
      const states = new Map(((await this.ha.send({ type: "get_states" })) || []).map((s) => [s.entity_id, s]));
      const today = ymdOf(new Date(now));
      let changed = false;
      for (const c of with_) {
        const km = kmFromState(states.get(c.sensor));
        const was = lastReading(c);
        if (km === null || (was && was.km === km && was.em !== today && readingAge(c, today) < STALE_ITEM) || (was && was.em === today && was.km >= km)) continue;
        try {
          c.leituras = withReading(c, { em: today, km, de: "carro" }, today);
          changed = true;
        } catch (err) {
          this.log.warn(`Quilômetros do carro: o sensor marcou menos que antes (${err.message})`);
        }
      }
      if (changed) this.guarda(this.todos);
    }
    if (!already) await this.fixes(now);
  }

  // ---------------------------------------------------------------- as manutenções

  /** A próxima vez de uma manutenção, pelas duas contas (car-rules.js, nextTime). */
  conta(k, { cal, uid, start }, now = Date.now()) {
    return nextTime(k, this.ligado() ? this.todos : [], { tempo: byTime(k, start, this.store.data.carros_dia[`${cal}|${uid}`]), hoje: ymdOf(new Date(now)) });
  }

  /**
   * A manutenção feita (ou pulada) no dia `feita`: os quilômetros dela e o dia da próxima. km: o do painel, dito na hora; sem ele, a
   * conta do app para esse dia.
   */
  feita(k, km, done, now = Date.now()) {
    if (!k.km) return {};
    const c = findCar(this.todos, k.carro);
    if (!c) return { kmFeita: null }; // o carro saiu da lista: só o tempo conta
    const at = ymdOf(done);
    const today = ymdOf(new Date(now));
    if (this.ligado() && km !== undefined && km !== null && km !== "") {
      c.leituras = withReading(c, { em: at, km }, today);
      this.guarda(this.todos);
    }
    return { kmFeita: kmOnDay(c, at) };
  }

  /** O dia da próxima, depois do Feito: o que o tempo diz ou, antes dele, o dos quilômetros. */
  proxima(k, duration, now = Date.now()) {
    return nextTime(k, this.ligado() ? this.todos : [], { tempo: duration, hoje: ymdOf(new Date(now)) }).dia;
  }

  /** O evento da próxima vez (o maintDone ou o maintSkip), no dia certo. pulada: a última vez não mudou, e o dia pelo tempo fica guardado. */
  leva(cal, raw, k, event, skipped = false, now = Date.now()) {
    if (!k.km || !this.ligado()) return event;
    const duration = event.start.slice(0, 10);
    const day = this.proxima(k, duration, now);
    const key = `${cal}|${raw.uid}`;
    this.antes.set(key, this.store.data.carros_dia[key] || "");
    this.store.data.carros_dia[key] = `${day}${skipped ? `@${duration}` : ""}`;
    this.store.save();
    this.movi.set(key, { era: String(raw.start).slice(0, 10), em: Date.now() });
    const [y, m, d] = day.split("-").map(Number);
    return day === duration ? event : movedTo(raw, new Date(y, m - 1, d), event.description);
  }

  /** O Desfazer do Feito (ou o calendário que não deixou mudar): o posto de antes, com o evento onde estava. */
  undoes(cal, uid) {
    const key = `${cal}|${uid}`;
    if (!this.antes.has(key)) return;
    const was = this.antes.get(key);
    this.antes.delete(key);
    this.movi.delete(key);
    if (was) this.store.data.carros_dia[key] = was;
    else delete this.store.data.carros_dia[key];
    this.store.save();
  }

  /** A manutenção vista pela primeira vez: guarda o dia dela, para depois saber se quem mudou foi a pessoa. */
  saw({ cal, uid, start }) {
    const days = this.store.data.carros_dia;
    if (!this.ligado() || days[`${cal}|${uid}`]) return;
    days[`${cal}|${uid}`] = String(start).slice(0, 10);
    this.store.save();
  }

  /** O calendário ainda conta o dia de antes do que o app acabou de mudar. */
  atrasado(key, start) {
    const m = this.movi.get(key);
    if (m && m.era === String(start).slice(0, 10) && Date.now() - m.em < WAITING) return true;
    this.movi.delete(key);
    return false;
  }

  /** Espera o calendário contar o que mudou, no máximo 3 segundos: a leitura seguinte já parte do dia certo. */
  async _counted() {
    for (let i = 0; i < 30; i++) {
      if (![...this.home.occurrences()].some(({ cal, raw }) => this.atrasado(`${cal}|${raw.uid}`, raw.start))) return;
      await new Promise((ok) => setTimeout(ok, 100));
    }
  }

  /** Uma de cada vez: leva cada manutenção com quilômetros para o dia certo; devolve as que mudaram: [{nome, dia}]. */
  fixes(now = Date.now()) {
    const occasion = this.fila.then(() => this._fixes(now));
    this.fila = occasion.catch(() => {});
    return occasion;
  }

  async _fixes(now) {
    const { home, store } = this;
    if (!this.ligado() || home.quieto || home.trocas.pendente) return [];
    const today = ymdOf(new Date(now));
    const haveChanged = [];
    const gasStations = { ...store.data.carros_dia };
    for (const { cal, raw, k } of [...home.occurrences()]) {
      if (k.kind !== "manutencao" || !k.km || raw.rrule) continue;
      const key = `${cal}|${raw.uid}`;
      if (this.atrasado(key, raw.start)) continue;
      const { dia: day, posto: gasStation } = whereToPut(k, this.todos, raw.start, store.data.carros_dia[key] || "", today);
      gasStations[key] = gasStation;
      if (!day || !(home.features(cal) & F_UPDATE)) continue;
      const [y, m, d] = day.split("-").map(Number);
      try {
        home.lastMove = Date.now();
        const was = String(raw.start).slice(0, 10);
        await home.moveRaw(cal, raw, movedTo(raw, new Date(y, m - 1, d), raw.description || ""));
        this.movi.set(key, { era: was, em: Date.now() });
        home.refreshCalendar(cal);
        haveChanged.push({ nome: raw.summary || "", dia: day });
        this.log.info(`Manutenção pelos quilômetros: ${raw.summary} passou para ${day}`);
      } catch (err) {
        delete gasStations[key];
        this.log.warn(`Manutenção pelos quilômetros: ${raw.summary}: ${err.message}`);
      }
    }
    if (JSON.stringify(gasStations) !== JSON.stringify(store.data.carros_dia)) {
      store.data.carros_dia = gasStations;
      store.save();
    }
    if (haveChanged.length) {
      home.changed();
      await this._counted();
    }
    return haveChanged;
  }

  // ---------------------------------------------------------------- o que sai daqui

  /** O pedaço do índice da casa; null com a opção desligada. pede: a leitura é velha e uma manutenção conta com ela. */
  indice(maint = [], now = Date.now()) {
    if (!this.ligado()) return null;
    const today = ymdOf(new Date(now));
    const usedItems = new Set(maint.map((m) => m.carro && findCar(this.todos, m.carro)).filter(Boolean).map((c) => c.id));
    return this.todos.map((c) => {
      const u = lastReading(c);
      const r = pace(c);
      const age = readingAge(c, today);
      return {
        ...c,
        km: u ? u.km : null,
        em: u ? u.em : null,
        porMes: r.porMes,
        medido: r.medido,
        pede: usedItems.has(c.id) && (age === null || age >= STALE_ITEM),
      };
    });
  }

  /** Para os outros apps (integracao.json): cada carro e as manutenções dele. */
  publicItem(maint = []) {
    if (!this.ligado()) return [];
    return this.todos.map((c) => {
      const u = lastReading(c);
      const dele = maint.filter((m) => m.km && (findCar(this.todos, m.carro) || {}).id === c.id);
      return {
        nome: c.nome,
        nomes: [c.nome, ...(c.antes || [])],
        km: u ? u.km : null,
        em: u ? u.em : null,
        por_mes: pace(c).porMes,
        medido: pace(c).medido,
        manutencoes: dele.map((m) => ({ nome: m.summary, data: m.due, por: m.por || "tempo", cada_km: m.km, limite_km: m.limite ?? null, cada: eachLabel(m) })),
      };
    });
  }
}

