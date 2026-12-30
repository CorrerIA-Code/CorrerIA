// «Faltam 12 dias para a praia»: a contagem dos dias de um compromisso, com uma figura, no Agora e na Tela cheia. Fica em store.data.contagens, pela
// chave do compromisso («cal|uid» ou, numa série, «cal|uid|vez»), que segue com ele quando o calendário troca o uid (data/series.js). Mudou de dia
// ou de nome, a contagem muda junto; saiu da agenda ou passou, ela sai.
import { dayOf } from "../data/series.js";
import { parseKind, ymdOf } from "./kinds.js";
import { betweenDays } from "./preparation-rules.js";

export const MAX_COUNTS = 3; // mais que isso, ninguém olha
const GONE_MS = 10 * 60000; // fora do calendário por tanto tempo: saiu mesmo (o Google some por um instante ao abrir)
const SHOW_MS = 2 * 60000; // o que o app apagou ainda pode aparecer no calendário por este tempo
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;
const coded = (code, message) => Object.assign(new Error(message), { code });

/** As figuras, na ordem da janela; re: a que o nome do compromisso sugere. */
export const FIGURES = [
  { id: "praia", nome: "Praia", ic: "tree-palm", re: /praia|litoral|piscina|parque aquatico/ },
  { id: "viagem", nome: "Viagem", ic: "plane", re: /viage|viaja|voo|ferias|passagem|cruzeiro/ },
  { id: "aniversario", nome: "Aniversário", ic: "cake", re: /aniversario|\bniver\b|\d+ anos/ },
  { id: "festa", nome: "Festa", ic: "party-popper", re: /festa|formatura|reveillon|ano novo|carnaval|cha de/ },
  { id: "natal", nome: "Natal", ic: "tree-pine", re: /natal|papai noel/ },
  { id: "presente", nome: "Presente", ic: "gift", re: /presente|dia das|dia dos|amigo secreto/ },
  { id: "show", nome: "Show", ic: "music", re: /\bshow\b|festival|concerto|teatro/ },
  { id: "jogo", nome: "Jogo", ic: "trophy", re: /jogo|campeonato|torneio|\bfinal\b|corrida|\bcopa\b/ },
  { id: "passeio", nome: "Passeio", ic: "tent", re: /passeio|acampa|camping|trilha|sitio|parque/ },
  { id: "escola", nome: "Escola", ic: "graduation-cap", re: /\baulas?\b|escola|\bprova|vestibular|\benem\b|matricula/ },
  { id: "bebe", nome: "Bebê", ic: "baby", re: /\bbebe|\bparto\b|nascimento/ },
  { id: "especial", nome: "Especial", ic: "heart", re: null },
];
const noAccent = (t) => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

/** A figura que combina com o nome: Praia antes de Viagem («Viagem para a praia»); sem nenhuma, Especial. */
export const suggestsFigure = (name) => {
  const t = noAccent(name);
  return (FIGURES.find((f) => f.re && f.re.test(t)) || FIGURES[FIGURES.length - 1]).id;
};
export const figure = (id) => FIGURES.find((f) => f.id === id) || FIGURES[FIGURES.length - 1];

/** «É hoje!», «Falta 1 dia», «Faltam 12 dias»; o dia que passou não tem frase. */
export const missingText = (data, today) => {
  const n = betweenDays(today, data);
  return n < 0 ? "" : n === 0 ? "É hoje!" : n === 1 ? "Falta 1 dia" : `Faltam ${n} dias`;
};

/** A chave de um compromisso (a da tela e a do servidor). */
export const keyOf = (cal, uid, occasion) => `${cal}|${uid}${occasion ? `|${occasion}` : ""}`;

/** O que está nos dados, conferido: {"cal|uid" ou "cal|uid|vez": {nome, data, figura, vez?, sumiu?}}. */
export function cleanCounts(raw) {
  const out = {};
  for (const [k, c] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {})) {
    if (Object.keys(out).length >= MAX_COUNTS) break;
    if (!/^calendar\.[a-z0-9_]+\|./.test(k) || k.length > 700 || !c || !DAY_RE.test(c.data || "")) continue;
    out[k] = { nome: String(c.nome || "").replace(/\s+/g, " ").trim().slice(0, 200) || "Compromisso", data: c.data, figura: figure(c.figura).id, ...(c.vez === true ? { vez: true } : {}), ...(c.sumiu === true ? { sumiu: true } : {}) };
  }
  return out;
}

export class Countdowns {
  /** home: os calendários lidos, e o achar de um compromisso pela chave (services/preparations.js). */
  constructor({ store, log, home }) {
    Object.assign(this, { store, log, home });
    this.fora = new Map(); // chave -> desde quando o compromisso não aparece no calendário
    this.saiu = new Map(); // chave -> quando o app o apagou
  }

  get todas() {
    return this.store.data.contagens;
  }

  hoje() {
    return ymdOf(new Date());
  }

  ligado() {
    return this.store.data.app.contagem_on === true;
  }

  /** Para a tela, da mais perto para a mais longe: [{chave, cal, nome, data, figura}]. */
  indice() {
    if (!this.ligado()) return [];
    const today = this.hoje();
    return Object.entries(this.todas)
      .filter(([, c]) => !c.sumiu && c.data >= today)
      .map(([key, c]) => ({ chave: key, cal: key.split("|")[0], nome: c.nome, data: c.data, figura: c.figura }))
      .sort((a, b) => (a.data < b.data ? -1 : a.data > b.data ? 1 : a.nome.localeCompare(b.nome, "pt-BR")));
  }

  /** Conta os dias deste compromisso (o mesmo de novo: só troca a figura). Devolve a chave. */
  put(raw, { cal, fig = "" }) {
    if (!this.ligado()) throw coded("contagem_off", "Ligue o Contar os dias em Mais › Configurações › Opções › Adicionar.");
    if (!raw || !raw.uid || Number.isNaN(Date.parse(raw.start))) throw coded("not_found", "Não achei na agenda. Feche e abra de novo.");
    if (parseKind(raw.description)) throw coded("invalid_format", "O Contar os dias é só dos compromissos.");
    const data = dayOf(raw.start);
    if (data < this.hoje()) throw coded("passou", "Este compromisso já passou.");
    const k = keyOf(cal, raw.uid, raw.recurrence_id);
    if (!this.todas[k]) {
      this.tidies();
      if (Object.keys(this.todas).length >= MAX_COUNTS) throw coded("cheio", `Até ${MAX_COUNTS} contagens. Pare uma antes: ${Object.values(this.todas).map((c) => c.nome).join(", ")}.`);
    }
    const name = String(raw.summary || "").replace(/\s+/g, " ").trim().slice(0, 200) || "Compromisso";
    this.todas[k] = { nome: name, data, figura: fig ? figure(fig).id : suggestsFigure(name), ...(raw.recurrence_id ? { vez: true } : {}) };
    this.fora.delete(k);
    this.home.agenda.segue(cal);
    this.mudou();
    return k;
  }

  tira(k) {
    if (!this.todas[k]) throw coded("not_found", "Esta contagem já saiu.");
    delete this.todas[k];
    this.mudou();
  }

  mudou() {
    this.store.save();
    this.home.changed();
  }

  /** As que passaram saem. */
  tidies() {
    const today = this.hoje();
    let wasDone = false;
    for (const [k, c] of Object.entries(this.todas)) if (c.data < today) wasDone = delete this.todas[k];
    return wasDone;
  }

  /** Apagado pelo app: sai da tela na hora (e volta, se a pessoa desfizer). */
  apagou(cal, uid, { recurrence_id: recurrenceId = "", recurrence_range: recurrenceRange } = {}) {
    for (const [k, c] of Object.entries(this.todas)) {
      if (k !== `${cal}|${uid}` && !k.startsWith(`${cal}|${uid}|`)) continue;
      const occasion = c.vez ? k.slice(`${cal}|${uid}|`.length) : "";
      if (recurrenceId && c.vez && occasion !== recurrenceId && !(recurrenceRange === "THISANDFUTURE" && occasion > recurrenceId)) continue;
      c.sumiu = true;
      this.saiu.set(k, Date.now());
    }
  }

  /** O compromisso mudou de dia ou de nome, saiu da agenda ou voltou (a cada vez que o índice é refeito). */
  sync(now = Date.now()) {
    if (!Object.keys(this.todas).length || this.home.quieto || !this.ligado()) return;
    const was = JSON.stringify(this.todas);
    this.tidies();
    for (const [k, c] of Object.entries(this.todas)) {
      this.home.agenda.segue(k.split("|")[0]);
      const ev = this.home.preparos.evento(k, c);
      if (ev === undefined) continue;
      if (!ev) {
        if (!this.fora.has(k)) this.fora.set(k, now);
        if (now - this.fora.get(k) < GONE_MS) continue;
        delete this.todas[k];
        this.fora.delete(k);
        this.saiu.delete(k);
        this.log.info(`Contar os dias: «${c.nome}» saiu da agenda`);
        continue;
      }
      if (c.sumiu && !this.fora.has(k) && now - (this.saiu.get(k) || 0) < SHOW_MS) continue;
      this.fora.delete(k);
      this.saiu.delete(k);
      delete c.sumiu;
      Object.assign(c, { data: dayOf(ev.start), nome: String(ev.summary || "").replace(/\s+/g, " ").trim().slice(0, 200) || c.nome });
    }
    if (JSON.stringify(this.todas) !== was) this.store.save();
  }
}
