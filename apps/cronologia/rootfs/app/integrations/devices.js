// O aparelho que marca a rotina: o robô terminou, e ela aparece feita (Marcar sozinha); a lavadora terminou, e a rotina de estender a roupa aparece,
// com o aviso no celular (Lembrar depois). A escolha é do item, como a Etiqueta de encostar (integrations/touch-tags.js): fica pelo nome e por quem
// faz. O que cada aparelho sabe dizer está em services/device-rules.js.
import crypto from "node:crypto";
import { ymdOf } from "../services/kinds.js";
import { etiquetaDo } from "../services/touch-tag.js";
import { QUIETO, RODOU, aparelhosDaCasa, estadosQueTeve, limpaEscolha, pontoDe } from "../services/device-rules.js";
import { asActor } from "../helpers/actor.js";

const MAX = 200;
const DIAS = 130; // os dias em que a hora chegou, para o histórico e o relatório
const HISTORIA = 30 * 24 * 3600000; // o Home Assistant guarda 10 dias, de início
const VALE = 24 * 3600000; // o app fechou com o aparelho trabalhando: na volta, ainda conta
// quem segue o mesmo sensor pelo mesmo fim anda junto
const grupoDe = (v) => JSON.stringify([v.id, v.faz, v.estados || []]);
const hashDe = (chave) => crypto.createHash("sha1").update(`aparelho|${chave}`).digest("hex").slice(0, 10);

/** O que volta do disco, conferido: {chave do item: {id, faz, modo, aparelho, nome, dias, desde?}}. */
export function limpaAparelhos(raw) {
  const out = {};
  for (const [chave, v] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(-MAX)) {
    const e = limpaEscolha(v);
    if (!e || !/^rotina\|[^|]+\|/.test(chave) || chave.length > 200) continue;
    out[chave] = { ...e, nome: String(v.nome || "").slice(0, 200), dias: (Array.isArray(v.dias) ? v.dias : []).filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d)).slice(-DIAS), ...(Number.isFinite(Date.parse(v.desde)) ? { desde: v.desde } : {}) };
  }
  return out;
}

export class Aparelhos {
  constructor({ ha, store, log, home }) {
    Object.assign(this, { ha, store, log, home });
    this.andando = new Map(); // o grupoDe da escolha -> {ponto, desde, ate, relogio}
  }

  get todos() {
    return this.store.data.aparelhos;
  }

  /** Para a tela: {chave do item: {id, faz, modo, aparelho, estados?, dias (só no Lembrar depois)}}. */
  indice() {
    return Object.fromEntries(Object.entries(this.todos).map(([chave, { id, faz, modo, aparelho, estados, dias }]) => [chave, { id, faz, modo, aparelho, ...(estados ? { estados } : {}), ...(modo === "lembra" ? { dias } : {}) }]));
  }

  /** Lembrar depois: os dias em que a hora chegou; null na rotina que não espera nenhum aparelho. */
  dias(ev) {
    const v = this.todos[etiquetaDo(ev)];
    return v && v.modo === "lembra" ? v.dias : null;
  }

  /** Os aparelhos para escolher; comPalavras: os que dizem o estado com palavras que a tabela não reconhece. */
  async lista(comPalavras = false) {
    const [states, ents, devs, areas] = await Promise.all(["get_states", "config/entity_registry/list_for_display", "config/device_registry/list", "config/area_registry/list"].map((type) => this.ha.send({ type }, 15000)));
    return aparelhosDaCasa({ states: states || [], ents, devs: devs || [], areas: areas || [], comPalavras });
  }

  /** Os estados que um sensor já teve: o de agora, os do histórico e os que ele mesmo lista. */
  async estados(id) {
    if (!/^sensor\.[a-z0-9_]{1,200}$/.test(id)) return [];
    const [states, historia] = await Promise.all([
      this.ha.send({ type: "get_states" }, 15000),
      this.ha.send({ type: "history/history_during_period", start_time: new Date(Date.now() - HISTORIA).toISOString(), entity_ids: [id], minimal_response: true, no_attributes: true }, 15000).catch((err) => (this.log.warn(`Histórico do aparelho: ${err.message}`), null)),
    ]);
    return estadosQueTeve((states || []).find((s) => s.entity_id === id), (historia || {})[id]);
  }

  /** escolha: {id, faz, modo, aparelho}; null tira. */
  guarda(ev, escolha) {
    const chave = etiquetaDo(ev);
    if (!chave.startsWith("rotina|")) return;
    const v = limpaEscolha(escolha);
    const era = this.todos[chave];
    delete this.todos[chave];
    if (v) this.todos[chave] = { ...v, nome: String(ev.summary || "").slice(0, 200), dias: era ? era.dias : [] };
    for (const c of Object.keys(this.todos).slice(0, -MAX)) delete this.todos[c];
    this.store.save();
    this.home.changed();
    this.ler();
  }

  /** O nome ou quem faz mudou: o aparelho vai junto. */
  mudou(era, ev, uid) {
    const [de, para] = [etiquetaDo(era), etiquetaDo(ev)];
    const v = de && para && de !== para && this.todos[de];
    if (!v) return;
    const hoje = new Date().setHours(0, 0, 0, 0);
    for (const o of this.home.occurrences()) if (o.start >= hoje && o.raw.uid !== uid && etiquetaDo(o.raw) === de) return;
    delete this.todos[de];
    this.todos[para] = { ...v, nome: String(ev.summary || "").slice(0, 200) };
    this.store.save();
    this.home.changed();
  }

  /** A entidade mudou de id no Home Assistant. */
  trocou(de, para) {
    const meus = Object.values(this.todos).filter((v) => v.id === de);
    for (const v of meus) v.id = para;
    if (meus.length) this.store.save();
  }

  // ------------------------------------------------------------------ em que ponto está cada um

  /** Os estados de agora: ao falar com o Home Assistant e numa escolha nova. */
  async ler() {
    const quero = new Set(Object.values(this.todos).map((v) => v.id));
    for (const [k, a] of this.andando) if (!quero.has(JSON.parse(k)[0])) clearTimeout(a.relogio), this.andando.delete(k);
    if (!quero.size) return;
    const states = await this.ha.send({ type: "get_states" }, 15000).catch((err) => (this.log.warn(`Aparelhos: ${err.message}`), null));
    for (const st of states || []) if (quero.has(st.entity_id)) this.estado(st.entity_id, st, true);
  }

  /** Um estado que mudou. primeira: o lido agora, sem saber o de antes. */
  estado(id, st, primeira = false, agora = Date.now()) {
    const grupos = new Map(Object.values(this.todos).filter((v) => v.id === id).map((v) => [grupoDe(v), v]));
    for (const [k, v] of grupos) this.anda(k, v, st, primeira, agora);
    return grupos.size > 0;
  }

  anda(k, { faz, estados }, st, primeira, agora) {
    const ponto = pontoDe(st, faz, estados);
    if (!ponto) return;
    const meus = Object.values(this.todos).filter((v) => grupoDe(v) === k);
    let a = this.andando.get(k);
    if (!a) {
      // o app fechou com ele trabalhando: conta desde lá
      const desde = Math.max(0, ...meus.map((v) => Date.parse(v.desde) || 0));
      this.andando.set(k, (a = { ponto: "", desde: desde && agora - desde < VALE ? desde : 0, ate: 0, relogio: null }));
    }
    const era = a.ponto;
    a.ponto = ponto;
    if (ponto === "vai") {
      clearTimeout(a.relogio);
      a.relogio = null;
      if (!a.desde) {
        a.desde = agora;
        this.anota(meus, faz, agora);
      }
      return;
    }
    if (!a.desde) return;
    if (era === "vai" || !a.ate) a.ate = agora;
    if (ponto === "fim") return this.fim(k, a, faz, agora);
    if (!a.relogio) {
      a.relogio = setTimeout(() => this.fim(k, a, faz, Date.now()), QUIETO);
      if (a.relogio.unref) a.relogio.unref();
    }
  }

  /** Só o que termina leva tempo: o começo vai para o disco, e o app fechado no meio não perde o fim. */
  anota(meus, faz, desde) {
    if (faz !== "terminou") return;
    for (const v of meus) {
      if (desde) v.desde = new Date(desde).toISOString();
      else delete v.desde;
    }
    if (meus.length) this.store.save();
  }

  fim(k, a, faz, agora) {
    const durou = a.ate - a.desde;
    clearTimeout(a.relogio);
    Object.assign(a, { desde: 0, ate: 0, relogio: null });
    const meus = Object.entries(this.todos).filter(([, v]) => grupoDe(v) === k);
    this.anota(meus.map(([, v]) => v), faz, 0);
    if (faz === "terminou" && durou < RODOU) return null;
    return Promise.all(meus.map(([chave, v]) => (v.modo === "marca" ? this.marca(chave, v) : this.lembra(chave, v, agora)).catch((err) => this.log.warn(`${v.aparelho}, «${v.nome}»: ${err.message}`))));
  }

  // ------------------------------------------------------------------ o que acontece

  /** As de hoje deste item que falta fazer; a de hoje antes da que ficou de ontem. */
  porFazer(chave) {
    const chaves = new Set([...this.home.occurrences()].filter((o) => etiquetaDo(o.raw) === chave).map((o) => `${o.cal}|${o.raw.uid}`));
    return ((this.home.index && this.home.index.routines) || []).filter((r) => !r.done && !this.store.data.checks[r.key] && chaves.has(`${r.cal}|${r.uid}`)).sort((a, b) => Number(!!a.yesterday || !!a.late) - Number(!!b.yesterday || !!b.late));
  }

  async marca(chave, v) {
    const [r] = this.porFazer(chave);
    if (!r) return this.log.info(`${v.aparelho} ${v.faz}: «${v.nome}» não tem nada por fazer hoje`);
    await asActor({ by: v.aparelho, via: "Automação" }, () => this.home.check(r.key, true, v.aparelho, "rotina", ""));
    this.log.info(`${v.aparelho} ${v.faz}: «${r.summary}» marcada`);
  }

  async lembra(chave, v, agora) {
    const hoje = ymdOf(new Date(agora));
    if (!v.dias.includes(hoje)) v.dias = [...v.dias, hoje].slice(-DIAS);
    this.store.save();
    this.home.rebuild();
    const [r] = this.porFazer(chave);
    if (!r) return this.log.info(`${v.aparelho} ${v.faz}: «${v.nome}» não é de hoje, ou já foi feita`);
    const celulares = r.who ? this.home.phonesOf(r.who) : this.home.agenda.todos();
    await this.home.agenda.envia(celulares, `🔔 ${r.summary}`, `${v.aparelho} ${v.faz}.`, `cronologia-aparelho-${hashDe(chave)}`, { channel: "Rotinas", group: "cronologia-rotinas", actions: [{ action: `CRONOLOGIA_FEITO_${hashDe(chave)}`, title: "Feito" }] });
  }

  /** O Feito do aviso: em nome de quem tocou. */
  async tocou(data, userId = "") {
    const m = /^CRONOLOGIA_FEITO_([a-f0-9]{10})$/.exec((data && data.action) || "");
    const chave = m && Object.keys(this.todos).find((c) => hashDe(c) === m[1]);
    if (!chave) return null;
    const quem = this.home.quemEncostou(String(data.device_id || ""), String(userId || ""));
    const [r] = this.porFazer(chave);
    if (!r) return null;
    const por = quem || r.who || "";
    await asActor({ by: this.home.participant(por) || por, via: "" }, () => this.home.check(r.key, true, `${por || "Celular"} (celular)`, "rotina", por));
    this.log.info(`Feito pelo celular: ${r.summary}${por ? `, por ${por}` : ""}`);
    return r.key;
  }
}
