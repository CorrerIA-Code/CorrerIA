// O aparelho que marca a rotina: o robô terminou, e ela aparece feita (Marcar sozinha); a lavadora terminou, e a rotina de estender a roupa aparece,
// com o aviso no celular (Lembrar depois). A escolha é do item, como a Etiqueta de encostar (integrations/touch-tags.js): fica pelo nome e por quem
// faz. O que cada aparelho sabe dizer está em services/device-rules.js.
import crypto from "node:crypto";
import { ymdOf } from "../services/kinds.js";
import { tagOfThe } from "../services/touch-tag.js";
import { IS_QUIET, RAN, homeDevices, estadosQueTeve, cleanChoice, pointOf } from "../services/device-rules.js";
import { asActor } from "../helpers/actor.js";
import { PLENTY } from "../helpers/plenty.js";

const MAX = PLENTY;
const DAYS = 130; // os dias em que a hora chegou, para o histórico e o relatório
const HISTORIA = 30 * 24 * 3600000; // o Home Assistant guarda 10 dias, de início
const IS_VALID = 24 * 3600000; // o app fechou com o aparelho trabalhando: na volta, ainda conta
// quem segue o mesmo sensor pelo mesmo fim anda junto
const groupOf = (v) => JSON.stringify([v.id, v.faz, v.estados || [], v.ligado || 0]);
const hashOf = (key) => crypto.createHash("sha1").update(`aparelho|${key}`).digest("hex").slice(0, 10);

/** O que volta do disco, conferido: {chave do item: {id, faz, modo, aparelho, nome, dias, desde?}}. */
export function cleanDevices(raw) {
  const out = {};
  for (const [key, v] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(-MAX)) {
    const e = cleanChoice(v);
    if (!e || !/^rotina\|[^|]+\|/.test(key) || key.length > 200) continue;
    out[key] = { ...e, nome: String(v.nome || "").slice(0, 200), dias: (Array.isArray(v.dias) ? v.dias : []).filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d)).slice(-DAYS), ...(Number.isFinite(Date.parse(v.desde)) ? { desde: v.desde } : {}) };
  }
  return out;
}

export class Devices {
  constructor({ ha, store, log, home }) {
    Object.assign(this, { ha, store, log, home });
    this.andando = new Map(); // o groupOf da escolha -> {ponto, desde, ate, relogio}
  }

  get todos() {
    return this.store.data.aparelhos;
  }

  /** Para a tela: {chave do item: {id, faz, modo, aparelho, estados?, ligado?, dias (só no Lembrar depois)}}. */
  indice() {
    return Object.fromEntries(Object.entries(this.todos).map(([key, { id, faz: does, modo: mode, aparelho: device, estados: states, ligado: onFrom, dias: days }]) => [key, { id, faz: does, modo: mode, aparelho: device, ...(states ? { estados: states } : {}), ...(onFrom ? { ligado: onFrom } : {}), ...(mode === "lembra" ? { dias: days } : {}) }]));
  }

  /** Lembrar depois: os dias em que a hora chegou; null na rotina que não espera nenhum aparelho. */
  dias(ev) {
    const v = this.todos[tagOfThe(ev)];
    return v && v.modo === "lembra" ? v.dias : null;
  }

  /** Os aparelhos para escolher; comPalavras: os que dizem o estado com palavras que a tabela não reconhece. */
  async lista(comPalavras = false) {
    const [states, ents, devs, areas] = await Promise.all(["get_states", "config/entity_registry/list_for_display", "config/device_registry/list", "config/area_registry/list"].map((type) => this.ha.send({ type }, 15000)));
    return homeDevices({ states: states || [], ents, devs: devs || [], areas: areas || [], comPalavras });
  }

  /** Os estados que um sensor já teve: o de agora, os do histórico e os que ele mesmo lista. */
  async estados(id) {
    if (!/^sensor\.[a-z0-9_]{1,200}$/.test(id)) return [];
    const [states, story] = await Promise.all([
      this.ha.send({ type: "get_states" }, 15000),
      this.ha.send({ type: "history/history_during_period", start_time: new Date(Date.now() - HISTORIA).toISOString(), entity_ids: [id], minimal_response: true, no_attributes: true }, 15000).catch((err) => (this.log.warn(`Histórico do aparelho: ${err.message}`), null)),
    ]);
    return estadosQueTeve((states || []).find((s) => s.entity_id === id), (story || {})[id]);
  }

  /** escolha: {id, faz, modo, aparelho}; null tira. */
  guarda(ev, choice) {
    const key = tagOfThe(ev);
    if (!key.startsWith("rotina|")) return;
    const v = cleanChoice(choice);
    const was = this.todos[key];
    delete this.todos[key];
    if (v) this.todos[key] = { ...v, nome: String(ev.summary || "").slice(0, 200), dias: was ? was.dias : [] };
    for (const c of Object.keys(this.todos).slice(0, -MAX)) delete this.todos[c];
    this.store.save();
    this.home.changed();
    this.ler();
  }

  /** O nome ou quem faz mudou: o aparelho vai junto. */
  mudou(was, ev, uid) {
    const [src, to] = [tagOfThe(was), tagOfThe(ev)];
    const v = src && to && src !== to && this.todos[src];
    if (!v) return;
    const today = new Date().setHours(0, 0, 0, 0);
    for (const o of this.home.occurrences()) if (o.start >= today && o.raw.uid !== uid && tagOfThe(o.raw) === src) return;
    delete this.todos[src];
    this.todos[to] = { ...v, nome: String(ev.summary || "").slice(0, 200) };
    this.store.save();
    this.home.changed();
  }

  /** A entidade mudou de id no Home Assistant. */
  trocou(src, to) {
    const mineList = Object.values(this.todos).filter((v) => v.id === src);
    for (const v of mineList) v.id = to;
    if (mineList.length) this.store.save();
  }

  // ------------------------------------------------------------------ em que ponto está cada um

  /** Os estados de agora: ao falar com o Home Assistant e numa escolha nova. */
  async ler() {
    const iWant = new Set(Object.values(this.todos).map((v) => v.id));
    for (const [k, a] of this.andando) if (!iWant.has(JSON.parse(k)[0])) clearTimeout(a.relogio), this.andando.delete(k);
    if (!iWant.size) return;
    const states = await this.ha.send({ type: "get_states" }, 15000).catch((err) => (this.log.warn(`Aparelhos: ${err.message}`), null));
    for (const st of states || []) if (iWant.has(st.entity_id)) this.estado(st.entity_id, st, true);
  }

  /** Um estado que mudou. primeira: o lido agora, sem saber o de antes. */
  estado(id, st, first = false, now = Date.now()) {
    const groups = new Map(Object.values(this.todos).filter((v) => v.id === id).map((v) => [groupOf(v), v]));
    for (const [k, v] of groups) this.advances(k, v, st, first, now);
    return groups.size > 0;
  }

  advances(k, { faz: does, estados: states, ligado: onFrom }, st, first, now) {
    const point = pointOf(st, does, states, onFrom);
    if (!point) return;
    const mineList = Object.values(this.todos).filter((v) => groupOf(v) === k);
    let a = this.andando.get(k);
    if (!a) {
      // o app fechou com ele trabalhando: conta desde lá
      const since = Math.max(0, ...mineList.map((v) => Date.parse(v.desde) || 0));
      this.andando.set(k, (a = { ponto: "", desde: since && now - since < IS_VALID ? since : 0, ate: 0, relogio: null }));
    }
    const was = a.ponto;
    a.ponto = point;
    if (point === "vai") {
      clearTimeout(a.relogio);
      a.relogio = null;
      if (!a.desde) {
        a.desde = now;
        this.notesDown(mineList, does, now);
      }
      return;
    }
    if (!a.desde) return;
    if (was === "vai" || !a.ate) a.ate = now;
    if (point === "fim") return this.fim(k, a, does, now);
    if (!a.relogio) {
      a.relogio = setTimeout(() => this.fim(k, a, does, Date.now()), IS_QUIET);
      if (a.relogio.unref) a.relogio.unref();
    }
  }

  /** Só o que termina leva tempo: o começo vai para o disco, e o app fechado no meio não perde o fim. */
  notesDown(mineList, does, since) {
    if (does !== "terminou") return;
    for (const v of mineList) {
      if (since) v.desde = new Date(since).toISOString();
      else delete v.desde;
    }
    if (mineList.length) this.store.save();
  }

  fim(k, a, does, now) {
    const lasted = a.ate - a.desde;
    clearTimeout(a.relogio);
    Object.assign(a, { desde: 0, ate: 0, relogio: null });
    const mineList = Object.entries(this.todos).filter(([, v]) => groupOf(v) === k);
    this.notesDown(mineList.map(([, v]) => v), does, 0);
    if (does === "terminou" && lasted < RAN) return null;
    return Promise.all(mineList.map(([key, v]) => (v.modo === "marca" ? this.marca(key, v) : this.lembra(key, v, now)).catch((err) => this.log.warn(`${v.aparelho}, «${v.nome}»: ${err.message}`))));
  }

  // ------------------------------------------------------------------ o que acontece

  /** As de hoje deste item que falta fazer; a de hoje antes da que ficou de ontem. */
  toDo(key) {
    const keys = new Set([...this.home.occurrences()].filter((o) => tagOfThe(o.raw) === key).map((o) => `${o.cal}|${o.raw.uid}`));
    return ((this.home.index && this.home.index.routines) || []).filter((r) => !r.done && !this.store.data.checks[r.key] && keys.has(`${r.cal}|${r.uid}`)).sort((a, b) => Number(!!a.yesterday || !!a.late) - Number(!!b.yesterday || !!b.late));
  }

  async marca(key, v) {
    const [r] = this.toDo(key);
    if (!r) return this.log.info(`${v.aparelho} ${v.faz}: «${v.nome}» não tem nada por fazer hoje`);
    await asActor({ by: v.aparelho, via: "Automação" }, () => this.home.check(r.key, true, v.aparelho, "rotina", ""));
    this.log.info(`${v.aparelho} ${v.faz}: «${r.summary}» marcada`);
  }

  async lembra(key, v, now) {
    const today = ymdOf(new Date(now));
    if (!v.dias.includes(today)) v.dias = [...v.dias, today].slice(-DAYS);
    this.store.save();
    this.home.rebuild();
    const [r] = this.toDo(key);
    if (!r) return this.log.info(`${v.aparelho} ${v.faz}: «${v.nome}» não é de hoje, ou já foi feita`);
    const phones = r.who ? this.home.phonesOf(r.who) : this.home.agenda.todos();
    await this.home.agenda.envia(phones, `🔔 ${r.summary}`, `${v.aparelho} ${v.faz}.`, `cronologia-aparelho-${hashOf(key)}`, { channel: "Rotinas", group: "cronologia-rotinas", actions: [{ action: `CRONOLOGIA_FEITO_${hashOf(key)}`, title: "Feito" }] });
  }

  /** O Feito do aviso: em nome de quem tocou. */
  async tocou(data, userId = "") {
    const m = /^CRONOLOGIA_FEITO_([a-f0-9]{10})$/.exec((data && data.action) || "");
    const key = m && Object.keys(this.todos).find((c) => hashOf(c) === m[1]);
    if (!key) return null;
    const who = this.home.whoTouched(String(data.device_id || ""), String(userId || ""));
    const [r] = this.toDo(key);
    if (!r) return null;
    const by = who || r.who || "";
    await asActor({ by: this.home.participant(by) || by, via: "" }, () => this.home.check(r.key, true, `${by || "Celular"} (celular)`, "rotina", by));
    this.log.info(`Feito pelo celular: ${r.summary}${by ? `, por ${by}` : ""}`);
    return r.key;
  }
}
