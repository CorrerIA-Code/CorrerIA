// As medidas guardadas (store.data.medidas) e as que vêm do celular, pelos sensores de saúde do app Home Assistant. As contas ficam no
// medidas-regras.js. Dado de saúde: fica na casa; não vai à IA, ao CorrerIA nem ao integracao.json.
import crypto from "node:crypto";
import { chaveDe, junta, lerEstado, sensoresDoCelular, ultimas } from "./medidas-regras.js";

const ESPERA = 5000; // a máxima e a mínima chegam uma depois da outra
const DE_NOVO = 60 * 60000; // de quanto em quanto tempo o registro é lido
const RECENTE = 60 * 86400000; // no Agora, só a medida dos últimos 60 dias

export class Medidas {
  constructor({ ha, store, log, home, espera = ESPERA }) {
    Object.assign(this, { ha, store, log, home, espera });
    this.sensores = new Map(); // entity_id -> {aparelho, t, parte}
    this.estados = new Map();
    this.lido = 0;
    this.esperando = new Map(); // "aparelho|tipo" -> o relógio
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
    return { pessoas, ...(o.celular ? { sensores: new Set([...this.sensores].filter(([id, s]) => this.dono(s.aparelho) && this.numero(id)).map(([, s]) => s.aparelho)).size } : {}) };
  }

  // ---------------------------------------------------------------- o celular

  ligado() {
    const o = this.opcoes();
    return o.on && o.celular;
  }

  /** De quem é o celular: a pessoa que ele rastreia (Configurações › Pessoas). */
  dono(aparelho) {
    const devs = this.home.trackerDevices;
    if (!devs) return "";
    const p = [...this.home.persons.values()].find((x) => (x.trackers || []).some((t) => (devs.get(t) || {}).id === aparelho));
    return p ? p.name : "";
  }

  numero(id) {
    const s = this.sensores.get(id);
    return s ? lerEstado(s.t, this.estados.get(id)) : null;
  }

  /** Acha os sensores e lê os números; de hora em hora, ao ligar e ao voltar a falar com o Home Assistant. */
  async tick(agora = Date.now(), ja = false) {
    if (!this.ligado()) return void (this.lido = 0);
    if (!ja && agora - this.lido < DE_NOVO) return;
    this.lido = agora;
    const [ents, estados] = await Promise.all([this.ha.send({ type: "config/entity_registry/list" }), this.ha.send({ type: "get_states" })]);
    this.sensores = sensoresDoCelular(ents);
    this.estados = new Map((estados || []).filter((s) => this.sensores.has(s.entity_id)).map((s) => [s.entity_id, s]));
    for (const { aparelho, t } of this.sensores.values()) this.guarda(aparelho, t, agora);
    this.home.changed();
  }

  /** Um estado que mudou; diz se era de um destes sensores. */
  estado(id, st) {
    const s = this.sensores.get(id);
    if (!s || !this.ligado()) return false;
    this.estados.set(id, st);
    const k = `${s.aparelho}|${s.t}`;
    clearTimeout(this.esperando.get(k));
    const relogio = setTimeout(() => {
      this.esperando.delete(k);
      this.guarda(s.aparelho, s.t);
    }, this.espera);
    if (relogio.unref) relogio.unref();
    this.esperando.set(k, relogio);
    return true;
  }

  /** A medida de agora desse celular, se é nova: pelo dia que o celular diz ou, sem ele, pelo número que mudou. */
  guarda(aparelho, t, agora = Date.now()) {
    const quem = this.dono(aparelho);
    const partes = {};
    for (const [id, s] of this.sensores) if (s.aparelho === aparelho && s.t === t) partes[s.parte] = this.numero(id);
    if (!quem || !partes.v || (t === "pressao" && !partes.w)) return;
    const { em } = partes.v;
    if (t === "pressao" && em !== partes.w.em) return; // a mínima de uma vez com a máxima de outra
    // a marca fica: quem apagou uma medida do celular não a recebe de volta
    const marcas = this.store.data.medidas_cel;
    const k = `${aparelho}|${t}`;
    const chave = em ? new Date(em).toISOString() : [partes.v.n, partes.w && partes.w.n].filter(Boolean).map((n) => Math.round(n * 1000) / 1000).join("/");
    const era = marcas[k];
    if (em ? era >= chave : era === chave) return;
    marcas[k] = chave;
    this.store.save();
    if (!em && !era) return; // o iPhone não diz o dia, e a primeira que chega pode ser antiga
    try {
      this.anota(quem, { t, v: partes.v.n, w: partes.w && partes.w.n, em: em ? new Date(Math.min(em, agora)).toISOString() : "", de: "cel" }, agora);
    } catch (err) {
      this.log.warn(`Medida do celular: ${err.message}`);
    }
  }
}
