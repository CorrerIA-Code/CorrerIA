// As medidas guardadas (store.data.medidas) e as que chegam sozinhas, dos sensores que a pessoa escolheu para cada um (o celular, a balança). As
// contas ficam no measure-rules.js; o que serve em cada campo, no health-sensors.js. Dado de saúde: fica na casa; não vai à IA, ao CorrerIA nem ao integracao.json.
import crypto from "node:crypto";
import { PARTE, sensoresParaEscolher, trocaSensor } from "./health-sensors.js";
import { foldText } from "./kinds.js";
import { chaveDe, junta, lerEstado, ultimas } from "./measure-rules.js";
import { medidasDeAntes } from "./old-health-sensors.js";

const ESPERA = 5000; // a máxima e a mínima chegam uma depois da outra
const DE_NOVO = 60 * 60000; // de quanto em quanto tempo os números são lidos de novo
const RECENTE = 60 * 86400000; // no Agora, só a medida dos últimos 60 dias

export class Medidas {
  constructor({ ha, store, log, home, espera = ESPERA }) {
    Object.assign(this, { ha, store, log, home, espera });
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
  de(nome) {
    return this.todas[chaveDe(this.todas, nome)] || [];
  }

  /** Guarda uma, ou troca a do mesmo id; devolve a medida. */
  anota(nome, m, agora = Date.now()) {
    const quem = chaveDe(this.todas, nome);
    const em = m.em === undefined || m.em === null || m.em === "" ? agora : Date.parse(m.em);
    if (!quem) throw new Error("De quem é a medida?");
    if (!Number.isFinite(em) || em > agora + 60000) throw new Error("O dia e a hora não podem ser depois de agora.");
    const id = /^[a-z0-9]{1,16}$/.test(m.id || "") ? m.id : crypto.randomBytes(5).toString("hex");
    const r = junta((this.todas[quem] || []).filter((x) => x.id !== id), { ...m, em }, id);
    if (!r.igual) {
      this.todas[quem] = r.lista;
      this.store.save();
      this.home.changed();
    }
    return r.medida;
  }

  apaga(nome, id) {
    const quem = chaveDe(this.todas, nome);
    const l = this.todas[quem] || [];
    const m = l.find((x) => x.id === id);
    if (!m) throw new Error("Essa medida já não está na lista.");
    if (l.length > 1) this.todas[quem] = l.filter((x) => x !== m);
    else delete this.todas[quem];
    this.store.save();
    this.home.changed();
    return m;
  }

  /** O pedaço do índice da casa: a última de cada tipo, por pessoa; null com a opção desligada. */
  indice(agora = Date.now()) {
    const o = this.opcoes();
    if (!o.on) return null;
    const pessoas = Object.entries(this.todas).map(([quem, l]) => ({ quem, ultimas: ultimas(l).map(({ t, v, w, em }) => ({ t, v, ...(w ? { w } : {}), em, ...(agora - Date.parse(em) < RECENTE ? { recente: true } : {}) })) }));
    return { pessoas, ...(o.celular && this.sumiram ? { sumiram: this.sumiram } : {}) };
  }

  // ---------------------------------------------------------------- os sensores escolhidos

  ligado() {
    const o = this.opcoes();
    return o.on && o.celular;
  }

  /** [{quem, t, parte, id}]: cada campo escolhido. */
  escolhidos() {
    return Object.entries(this.opcoes().sensores || {}).flatMap(([quem, campos]) => Object.entries(campos).map(([campo, id]) => ({ quem, campo, t: PARTE[campo][0], parte: PARTE[campo][1], id })));
  }

  /** De quem é o celular: a pessoa que ele rastreia (Configurações › Pessoas). */
  dono(aparelho) {
    const devs = this.home.trackerDevices;
    const p = [...this.home.persons.values()].find((x) => (x.trackers || []).some((t) => (devs.get(t) || {}).id === aparelho));
    return p ? p.name : "";
  }

  /** Quem já usava: os sensores que eram achados pelo nome ficam escolhidos, com a marca da última medida. Só uma vez. */
  async trazDeAntes() {
    if (this.opcoes().sensores) return;
    if (!this.home.trackerDevices || !this.home.persons.size) return void (this.lido = 0); // na volta seguinte
    const sensores = {};
    const marcas = this.store.data.medidas_cel;
    for (const [aparelho, campos] of medidasDeAntes(await this.ha.send({ type: "config/entity_registry/list" }))) {
      const quem = this.dono(aparelho);
      if (!quem) continue;
      const tem = sensores[quem] || {};
      sensores[quem] = { ...campos, ...(tem.maxima || tem.minima ? { maxima: undefined, minima: undefined } : {}), ...tem }; // as duas pressões são sempre do mesmo aparelho
      for (const [campo, id] of Object.entries(campos)) {
        const era = marcas[`${aparelho}|${PARTE[campo][0]}`];
        if (era) marcas[`${quem}|${id}`] = era;
      }
    }
    this.store.setApp({ medidas: { ...this.opcoes(), sensores } });
    if (this.home.onPrefs) this.home.onPrefs();
  }

  /** Lê os números dos escolhidos; de hora em hora, ao ligar, numa escolha nova e ao voltar a falar com o Home Assistant. */
  async tick(agora = Date.now(), ja = false) {
    if (!this.ligado()) return void (this.lido = 0);
    if (!ja && agora - this.lido < DE_NOVO) return;
    this.lido = agora;
    await this.trazDeAntes();
    const meus = this.escolhidos();
    const ids = new Set(meus.map((x) => x.id));
    const estados = ids.size ? (await this.ha.send({ type: "get_states" })) || [] : [];
    this.estados = new Map(estados.filter((s) => ids.has(s.entity_id)).map((s) => [s.entity_id, s]));
    this.sumiram = meus.filter((x) => !this.estados.has(x.id)).map(({ quem, campo }) => ({ quem, campo }));
    for (const [quem, t] of new Map(meus.map((x) => [`${x.quem}|${x.t}`, [x.quem, x.t]])).values()) this.guarda(quem, t, agora);
    this.home.changed();
  }

  /** Um estado que mudou; diz se era de um destes sensores. */
  estado(id, st) {
    const meus = this.ligado() ? this.escolhidos().filter((x) => x.id === id) : [];
    if (!meus.length) return false;
    this.estados.set(id, st);
    for (const { quem, t } of meus) {
      const k = `${quem}|${t}`;
      clearTimeout(this.esperando.get(k));
      const relogio = setTimeout(() => {
        this.esperando.delete(k);
        this.guarda(quem, t);
      }, this.espera);
      if (relogio.unref) relogio.unref();
      this.esperando.set(k, relogio);
    }
    return true;
  }

  /** Os sensores da casa que servem para as medidas ou para o sono, com a sugestão para cada pessoa. */
  async sensoresPara(grupo) {
    const { persons, trackerDevices, index } = this.home;
    const [states, ents, devs] = await Promise.all(["get_states", "config/entity_registry/list_for_display", "config/device_registry/list"].map((type) => this.ha.send({ type }, 15000)));
    const aparelhos = (nome) => [...persons.values()].filter((p) => foldText(p.name) === foldText(nome)).flatMap((p) => (p.trackers || []).map((t) => ((trackerDevices && trackerDevices.get(t)) || {}).id).filter(Boolean));
    const pessoas = (index.people || []).filter((p) => grupo !== "sono" || !p.pet).map((p) => ({ nome: p.name, rastreadores: aparelhos(p.name) }));
    return sensoresParaEscolher(grupo, { states: states || [], ents, devs: devs || [], pessoas });
  }

  /** O sensor mudou de id no Home Assistant: a escolha e a marca vão junto. */
  trocou(de, para) {
    const sensores = trocaSensor(this.opcoes().sensores, de, para);
    if (!sensores) return;
    const marcas = this.store.data.medidas_cel;
    for (const k of Object.keys(marcas)) if (k.endsWith(`|${de}`)) marcas[k.slice(0, -de.length) + para] = marcas[k];
    this.store.setApp({ medidas: { ...this.opcoes(), sensores } });
    if (this.home.onPrefs) this.home.onPrefs();
  }

  /** A medida de agora dessa pessoa, se é nova: pelo dia que o sensor diz ou, sem ele, pelo número que mudou. */
  guarda(quem, t, agora = Date.now()) {
    const partes = {};
    let id = "";
    for (const x of this.escolhidos()) {
      if (x.quem !== quem || x.t !== t) continue;
      partes[x.parte] = lerEstado(t, this.estados.get(x.id));
      if (x.parte === "v") id = x.id;
    }
    if (!partes.v || (t === "pressao" && !partes.w)) return;
    const { em } = partes.v;
    if (t === "pressao" && em !== partes.w.em) return; // a mínima de uma vez com a máxima de outra
    // a marca fica: quem apagou uma medida do sensor não a recebe de volta
    const marcas = this.store.data.medidas_cel;
    const k = `${quem}|${id}`;
    const chave = em ? new Date(em).toISOString() : [partes.v.n, partes.w && partes.w.n].filter(Boolean).map((n) => Math.round(n * 1000) / 1000).join("/");
    const era = marcas[k];
    if (em ? era >= chave : era === chave) return;
    marcas[k] = chave;
    this.store.save();
    if (!em && !era) return; // o iPhone e a balança não dizem o dia, e a primeira que chega pode ser antiga
    try {
      this.anota(quem, { t, v: partes.v.n, w: partes.w && partes.w.n, em: em ? new Date(Math.min(em, agora)).toISOString() : "", de: "cel" }, agora);
    } catch (err) {
      this.log.warn(`Medida do celular: ${err.message}`);
    }
  }
}
