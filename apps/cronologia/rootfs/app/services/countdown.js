// «Faltam 12 dias para a praia»: a contagem dos dias de um compromisso, com uma figura, no Agora e na Tela cheia. Fica em store.data.contagens, pela
// chave do compromisso («cal|uid» ou, numa série, «cal|uid|vez»), que segue com ele quando o calendário troca o uid (data/series.js). Mudou de dia
// ou de nome, a contagem muda junto, também quando isso foi com o módulo desligado; saiu da agenda ou passou, ela sai.
import { dayOf } from "../data/series.js";
import { parseKind, ymdOf } from "./kinds.js";
import { betweenDays } from "./preparation-rules.js";
import { foldKeepSpaces } from "../shared/text.js";
import { PLENTY } from "../helpers/plenty.js";

export const MAX_COUNTS = PLENTY;
const GONE_MS = 10 * 60000; // fora do calendário por tanto tempo: saiu mesmo (o Google some por um instante ao abrir)
const OLD_DAYS = 200; // mais velha que o que o índice lê dos calendários: já passou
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

/** A figura que combina com o nome: Praia antes de Viagem («Viagem para a praia»); sem nenhuma, Especial. */
export const suggestsFigure = (name) => {
  const t = foldKeepSpaces(name);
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

/** O que está nos dados, conferido: {"cal|uid" ou "cal|uid|vez": {nome, data, figura, vez?, sumiu?, outro? (há outro compromisso com este nome)}}. */
export function cleanCounts(raw) {
  const out = {};
  for (const [k, c] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {})) {
    if (Object.keys(out).length >= MAX_COUNTS) break;
    if (!/^calendar\.[a-z0-9_]+\|./.test(k) || k.length > 700 || !c || !DAY_RE.test(c.data || "")) continue;
    out[k] = { nome: String(c.nome || "").replace(/\s+/g, " ").trim().slice(0, 200) || "Compromisso", data: c.data, figura: figure(c.figura).id, ...(c.vez === true ? { vez: true } : {}), ...(c.sumiu === true ? { sumiu: true } : {}), ...(c.outro === true ? { outro: true } : {}) };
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
      if (Object.keys(this.todas).length >= MAX_COUNTS) this.tidies();
      if (Object.keys(this.todas).length >= MAX_COUNTS) throw coded("cheio", `Até ${MAX_COUNTS} contagens. Pare uma antes: ${Object.values(this.todas).map((c) => c.nome).join(", ")}.`);
    }
    const name = String(raw.summary || "").replace(/\s+/g, " ").trim().slice(0, 200) || "Compromisso";
    this.todas[k] = { nome: name, data, figura: fig ? figure(fig).id : suggestsFigure(name), ...(raw.recurrence_id ? { vez: true } : {}), ...(this.sameName(k, name).length ? { outro: true } : {}) };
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

  /** As que passaram de um dia saem. */
  tidies(day = this.hoje()) {
    for (const [k, c] of Object.entries(this.todas)) if (c.data < day) delete this.todas[k];
  }

  /** Os outros compromissos do mesmo calendário com este nome, de hoje em diante. */
  sameName(k, name) {
    const [cal, ...rest] = k.split("|");
    const own = `${rest.join("|")}|`;
    const fold = (s) => foldKeepSpaces(String(s || "").replace(/\s+/g, " ").trim());
    return this.home.eventosDe(cal).filter((e) => e.uid && !own.startsWith(`${e.uid}|`) && fold(e.summary) === fold(name) && dayOf(e.start) >= this.hoje() && !parseKind(e.description));
  }

  /**
   * O compromisso que saiu da agenda e voltou noutro dia com outro uid (adiado com o módulo desligado): o único com o nome dele. Com mais de um, um que já
   * estava lá, um que se repete ou um que já tem a contagem dele, não dá para saber: null. O que a pessoa apagou por aqui também não.
   */
  postponed(k, c) {
    const found = c.sumiu || c.outro ? [] : this.sameName(k, c.nome);
    const [e] = found;
    return found.length === 1 && !e.recurrence_id && !e.rrule && !this.todas[keyOf(k.split("|")[0], e.uid)] ? e : null;
  }

  /** O dia da contagem passou, e o compromisso não foi para outro dia. Numa série sem a vez na chave, a próxima vez não é a dela. */
  isOver(c, ev, cal) {
    if (c.data >= this.hoje()) return false;
    return dayOf(ev.start) < this.hoje() || (!c.vez && (!!ev.rrule || this.home.eventosDe(cal).filter((e) => e.uid === ev.uid).length > 1));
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
    this.tidies(ymdOf(new Date(Date.parse(`${this.hoje()}T12:00:00`) - OLD_DAYS * 86400000)));
    for (const [k, c] of Object.entries(this.todas)) {
      const cal = k.split("|")[0];
      this.home.agenda.segue(cal);
      const ev = this.home.preparos.evento(k, c);
      if (ev === undefined) continue;
      if (!ev) {
        if (!this.fora.has(k)) this.fora.set(k, now);
        if (now - this.fora.get(k) < GONE_MS) continue;
        const moved = this.postponed(k, c);
        delete this.todas[k];
        this.fora.delete(k);
        this.saiu.delete(k);
        if (moved) this.todas[keyOf(cal, moved.uid)] = { nome: c.nome, data: dayOf(moved.start), figura: c.figura };
        this.log.info(moved ? `Contar os dias: «${c.nome}» foi para outro dia` : `Contar os dias: «${c.nome}» saiu da agenda`);
        continue;
      }
      if (this.isOver(c, ev, cal)) {
        delete this.todas[k];
        continue;
      }
      if (c.sumiu && !this.fora.has(k) && now - (this.saiu.get(k) || 0) < SHOW_MS) continue;
      this.fora.delete(k);
      this.saiu.delete(k);
      delete c.sumiu;
      Object.assign(c, { data: dayOf(ev.start), nome: String(ev.summary || "").replace(/\s+/g, " ").trim().slice(0, 200) || c.nome });
      if (this.sameName(k, c.nome).length) c.outro = true;
      else delete c.outro;
    }
    if (JSON.stringify(this.todas) !== was) this.store.save();
  }
}
