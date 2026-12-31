// Os trechos do MemorIA (o app de anotações da mesma família) no Agora: o que vale agora (o cartão mostra só essa
// folha; os próximos dizem quando perguntar de novo), de quem está olhando. O MemorIA deixa em
// /share/memoria/integracao.json o endereço dele na rede interna dos apps, uma chave e o endereço dele no Home
// Assistant (painel); aqui só lemos esse arquivo e chamamos GET /api/integracao/agora?usuario=&pessoa=&hora=&dia=
// (o MemorIA acha a pessoa pelo usuário do Home Assistant; hora e dia são o relógio do celular de quem olha, 1.62.0,
// para mostrar o mesmo que o Agora do MemorIA mesmo em outro fuso).
import path from "node:path";
import { readLink } from "../shared/app-link.js";
import { NAME } from "../shared/text-sizes.js";

const coded = (code, message) => Object.assign(new Error(message), { code });
const PAGE = 200_000; // uma folha inteira: só um defeito passa disso
const str = (v, max) => (typeof v === "string" ? v : "").slice(0, max);
const KINDS = new Set(["trecho", "periodo", "horario"]);
const PAPER_ROLES = new Set(["pautado", "quadriculado", "pontilhado", "liso"]);
const HM = /^([01]\d|2[0-3]):[0-5]\d$/;
const DAY = /^\d{4}-\d{2}-\d{2}$/;

/** One trecho of the answer, only the known fields, with sizes and types checked (it is another app's data). */
export function cleanSnippet(t) {
  if (!t || typeof t !== "object" || !HM.test(t.inicio || "")) return null;
  const out = {
    inicio: t.inicio,
    agora: t.agora === true,
    ontem: t.ontem === true,
    amanha: t.amanha === true,
    bloco: str(t.bloco, NAME).trim() || "Bloco",
    bloco_id: str(t.bloco_id, 64),
    cor: /^[a-z]{2,20}$/.test(t.cor || "") ? t.cor : "",
    folha_id: typeof t.folha_id === "string" ? t.folha_id.slice(0, 64) : null,
    titulo: str(t.titulo, NAME).trim(),
    texto: str(t.texto, PAGE),
    tipo: KINDS.has(t.tipo) ? t.tipo : "trecho",
    // MemorIA 1.15.1: the paper of the block and Letra de mão, to draw the sheet the same way
    papel: PAPER_ROLES.has(t.papel) ? t.papel : "pautado",
    letra: t.letra === "normal" ? "normal" : "mao",
    outros: Number.isInteger(t.outros) && t.outros > 0 ? Math.min(t.outros, 99) : 0,
  };
  // MemorIA 1.32.0: the text with the marks of the bold, the bigger and the colors (**x**, ++x++, {cor:x}); too long, none
  // (cutting it could split a mark): the plain texto
  if (typeof t.texto_formatado === "string" && t.texto_formatado.trim() && t.texto_formatado.length <= PAGE) out.texto_formatado = t.texto_formatado;
  if (out.tipo === "periodo") out.periodo = str(t.periodo, 30).trim();
  // MemorIA 1.14.0: until when the one of now holds (its Fica no Agora)
  if (out.agora && HM.test(t.fim || "")) out.fim = t.fim;
  return out;
}

/** Um bloco do MemorIA para o seletor da Tela cheia (mesmo sem horário marcado). */
export function cleanBlock(b) {
  if (!b || typeof b !== "object" || !str(b.bloco_id, 64)) return null;
  const out = {
    bloco_id: str(b.bloco_id, 64),
    bloco: str(b.bloco, NAME).trim() || "Bloco",
    cor: /^[a-z]{2,20}$/.test(b.cor || "") ? b.cor : "",
    folha_id: typeof b.folha_id === "string" ? b.folha_id.slice(0, 64) : null,
    titulo: str(b.titulo, NAME).trim(),
    texto: str(b.texto, PAGE),
    papel: PAPER_ROLES.has(b.papel) ? b.papel : "pautado",
    letra: b.letra === "normal" ? "normal" : "mao",
  };
  if (typeof b.texto_formatado === "string" && b.texto_formatado.trim() && b.texto_formatado.length <= PAGE) out.texto_formatado = b.texto_formatado;
  return out;
}

/** The MemorIA app in Home Assistant (/app/<slug>): anything else is not a link we open. */
const cleanPanel = (p) => (typeof p === "string" && /^\/app\/[a-z0-9_]{1,64}$/.test(p) ? p : null);

/** When the trecho of now changes: the start of the next one (today or tomorrow) or, sooner, the end of the one of now. */
export function nextChange(excerpts, now = new Date()) {
  const when = (hhmm, tomorrow) => {
    const [h, m] = hhmm.split(":").map(Number);
    const at = new Date(now.getFullYear(), now.getMonth(), now.getDate(), h, m);
    if (tomorrow || at.getTime() <= now.getTime()) at.setDate(at.getDate() + 1);
    return at.getTime();
  };
  const next = excerpts.find((t) => !t.agora);
  const cur = excerpts.find((t) => t.agora);
  const times = [...(next ? [when(next.inicio, next.amanha)] : []), ...(cur && cur.fim ? [when(cur.fim, false)] : [])];
  return times.length ? Math.min(...times) : Infinity;
}

export class MemoriaLink {
  /** enabled(): Mais › Configurações › Integrações › MemorIA › Trechos no Agora (off by default). ttl: the cache per person. */
  constructor({ shareDir, log, enabled = () => false, ttl = 55000 }) {
    this.file = path.join(shareDir, "memoria", "integracao.json");
    this.log = log;
    this.enabled = enabled;
    this.ttl = ttl;
    this.cache = new Map(); // usuario|pessoa -> {until, out}
    this.busy = new Map(); // usuario|pessoa -> promise
    this.lastLog = "";
  }

  /** The connection file, or null when the MemorIA is not installed (or is older than 1.13.0). */
  info() {
    return readLink(this.file);
  }

  async request(info, route) {
    const urls = [info.url, info.ip_url].filter(Boolean);
    let reason = ""; // o erro do programa: só no registro
    for (const base of urls) {
      try {
        const res = await fetch(`${String(base).replace(/\/+$/, "")}${route}`, {
          headers: { authorization: `Bearer ${info.chave}`, "x-app": "CronologIA" },
          signal: AbortSignal.timeout(12000),
        });
        const out = await res.json().catch(() => ({}));
        if (!res.ok) throw Object.assign(new Error(res.status === 401 ? "O MemorIA recusou a chave." : out.erro || `O MemorIA respondeu ${res.status}`), { code: "memoria_error", http: true });
        return out;
      } catch (err) {
        if (err.http) throw err; // it answered: no point trying the other address
        reason = (err.cause && err.cause.code) || err.message;
      }
    }
    throw Object.assign(coded("memoria_error", "O MemorIA não respondeu. Confira se ele está ligado."), { motivo: reason });
  }

  /**
   * The trechos of now for the person of a screen: {ligado, encontrado, erro, versao, painel, pessoa, trechos}.
   * Off or not installed: nothing is asked. A person's answer is kept until the next start time (at most ttl).
   */
  async agora({ usuario: user = "", pessoa: person = "", hora: time = "", dia: day = "", proximos: upcoming = 0 } = {}, { fresh = false } = {}) {
    if (!this.enabled()) return { ligado: false, encontrado: !!this.info(), erro: null, trechos: [] };
    const info = this.info();
    if (!info) {
      this.cache.clear();
      return { ligado: true, encontrado: false, erro: null, trechos: [] };
    }
    // the clock of the phone (hora, dia): one answer per minute of it; without it, the server's (until the next change)
    const clock = HM.test(time) && DAY.test(day) ? `${day} ${time}` : "";
    // The Tela cheia asks for more times ahead (it steps through them; a MemorIA before 1.33.0 sends 2)
    const more = Number.isInteger(upcoming) && upcoming > 2 ? Math.min(upcoming, 12) : 0;
    const key = `${user}|${person}|${clock}|${more}`;
    const hit = this.cache.get(key);
    if (!fresh && hit && Date.now() < hit.until) return hit.out;
    if (this.busy.has(key)) return this.busy.get(key);
    const run = (async () => {
      const q = new URLSearchParams();
      if (user) q.set("usuario", user);
      if (person) q.set("pessoa", person);
      if (clock) (q.set("hora", time), q.set("dia", day));
      if (more) (q.set("proximos", String(more)), q.set("blocos", "1"));
      const route = /^\/api\/integracao\/[a-z]+$/.test(info.agora || "") ? info.agora : "/api/integracao/agora";
      let out;
      try {
        const res = await this.request(info, `${route}${q.toString() ? `?${q}` : ""}`);
        const excerpts = (Array.isArray(res.trechos) ? res.trechos : []).map(cleanSnippet).filter(Boolean).slice(0, 1 + (more || 2));
        const blocks = (Array.isArray(res.blocos) ? res.blocos : []).map(cleanBlock).filter(Boolean);
        out = { ligado: true, encontrado: true, erro: null, versao: str(res.versao, 20) || null, painel: cleanPanel(info.painel), pessoa: str(res.pessoa, 80), trechos: excerpts, ...(blocks.length ? { blocos: blocks } : {}) };
        if (this.lastLog !== "ok") this.log.info(`MemorIA ${out.versao || ""} conectado`);
        this.lastLog = "ok";
      } catch (err) {
        out = { ligado: true, encontrado: true, erro: err.message, versao: null, painel: null, pessoa: "", trechos: [] };
        if (this.lastLog !== err.message) this.log.warn(`MemorIA: ${err.message}${err.motivo ? ` (${err.motivo})` : ""}`);
        this.lastLog = err.message;
      }
      for (const [k, v] of this.cache) if (Date.now() >= v.until) this.cache.delete(k);
      this.cache.set(key, { until: clock ? Date.now() + this.ttl : Math.min(Date.now() + this.ttl, nextChange(out.trechos)), out });
      return out;
    })().finally(() => this.busy.delete(key));
    this.busy.set(key, run);
    return run;
  }

  /** Turned off (or on) in Configurações: the next ask starts fresh. */
  forget() {
    this.cache.clear();
    this.lastLog = "";
  }
}
