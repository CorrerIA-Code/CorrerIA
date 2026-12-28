import { temTudo } from "../../shared/busca.js";
import { html, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { PERIODS, periodInfo, periodOfHour, periodPassed, foldText } from "../../../../rootfs/app/services/kinds.js";
import { atSameStart } from "../../core/events.js";
import { plural, hm, ymd, fromYmd, startOfDay, addDays, dayDiff, dateShort, WEEKDAYS_SHORT } from "../../helpers/util.js";

export const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.calendar)}</svg>`;
const LONG = 12 * 3600000;
// The place of the Conversa of the CorrerIA (it draws it over this, in its own page; _tellChatSlot)
export const CHAT_SLOT = html`<div class="pn-chat-slot" id="lugar-conversa" aria-hidden="true"></div>`;
export const KIND_IC = { evento: "calendar", remedio: "pill", rotina: "spray-can", tarefa: "list-checks", manutencao: "wrench", conta: "receipt", anotacao: "notebook-pen", demerito: "thumbs-down" };

/**
 * The sizes of the Tela cheia set by the dividers, on this device: {three: [fr, fr, fr], two: [fr, fr], esquerda: px, meio: px} (the widths of the
 * columns, with and without the sheet; the height of the block at the bottom of each column). A key with null goes back to the size of always.
 */
export const PN_TAM_KEY = "cronologia-painel-tamanhos";
/** The id of the card of a block: #quadro (the left one of before), #quadro-meio, or #quadro-<block>. */
export const pnQuadroId = (bloco) => (bloco === "meio" ? "quadro-meio" : bloco === "esquerda" ? "quadro" : `quadro-${bloco}`);
export function pnTamanhos() {
  try {
    const v = JSON.parse(localStorage.getItem(PN_TAM_KEY) || "{}");
    return v && typeof v === "object" && !Array.isArray(v) ? v : {};
  } catch {
    return {};
  }
}
export function pnGuardar(chave, valor) {
  const t = pnTamanhos();
  const ok = Array.isArray(valor) ? valor.length && valor.every((n) => Number.isFinite(n) && n > 0) : Number.isFinite(valor) && valor > 0;
  if (ok) t[chave] = valor;
  else delete t[chave];
  try {
    localStorage.setItem(PN_TAM_KEY, JSON.stringify(t));
  } catch {
    /* sem o aparelho: vale até recarregar */
  }
  return t;
}

/**
 * O left (px) da lista dos achados da Tela cheia, dentro do campo (com 1 px de borda): junto da borda esquerda dele; sem lugar à direita, junto da
 * borda direita; numa tela estreita, a `margem` px da borda da tela.
 */
export function achadosEsquerda(campo, lista, tela, margem = 16) {
  let x = campo.left;
  if (x + lista > tela - margem) x = Math.max(margem, campo.right - lista);
  return Math.round(x - campo.left) - 1;
}

/**
 * 1.127.0 (the owner: "no modo Full screen na parte de tarefas uma opção para pesquisa rápida de alguma tarefa, pois pode
 * ser que ela esteja para período futuro"): the search of Tarefas do dia, over what the screen already has: the models
 * (rotinas, manutenções, remédios and contas, with the next date of each; a medicine once, at its first time) and the
 * tasks of the ResolvIA (not done). By the name, without accents. {lista: [{kind, ref, when, time, late}], total} or null
 * (less than 2 letters).
 */
export const BUSCA_MAX = 12;
export function buscaTarefas(ix, q, max = BUSCA_MAX) {
  const f = foldText(String(q || "")).trim();
  if (f.length < 2) return null;
  const out = [];
  const meds = new Map();
  for (const c of (ix && ix.catalog) || []) {
    if (!temTudo(c.summary, f)) continue;
    const it = { kind: c.kind, ref: c, when: c.next || "", time: c.time || "", late: !!c.late };
    if (c.kind === "remedio") {
      const id = `${c.cal}|${foldText(c.summary)}|${foldText(c.who)}|${foldText(c.dose)}`;
      const m = meds.get(id);
      if (m && (m.when < it.when || (m.when === it.when && m.time <= it.time))) continue;
      if (m) out.splice(out.indexOf(m), 1);
      meds.set(id, it);
    }
    out.push(it);
  }
  for (const t of (ix && ix.todos && ix.todos.items) || []) {
    if (t.done || !temTudo(t.summary, f)) continue;
    out.push({ kind: "tarefa", ref: t, when: t.undated || !t.due ? "" : String(t.due).slice(0, 10), time: t.allDay || !t.due ? "" : hm(new Date(t.due)), late: !!t.overdue });
  }
  out.sort((a, b) => (a.when || "9999").localeCompare(b.when || "9999") || a.time.localeCompare(b.time) || a.ref.summary.localeCompare(b.ref.summary, "pt-BR"));
  return { lista: out.slice(0, max), total: out.length };
}

/** When a found one is: "atrasada", "hoje às 18:00", "amanhã", "qui, 3 dez", "sem data". */
export function quandoBusca(x, now) {
  if (!x.when) return "sem data";
  const d = dayDiff(fromYmd(x.when), now);
  const at = x.time ? ` às ${x.time}` : "";
  if (x.late || d < 0) return d === -1 ? "venceu ontem" : d < 0 ? `venceu há ${-d} dias` : `venceu${at || " hoje"}`;
  if (d === 0) return `hoje${at}`;
  if (d === 1) return `amanhã${at}`;
  const day = fromYmd(x.when);
  return `${WEEKDAYS_SHORT[day.getDay()]}, ${dateShort(day, now)}${at}`;
}
/**
 * The search of the top of the panel, over everything the panel shows and what is to come: the appointments (A seguir, Depois and the next days, the
 * next one of each: a weekly one once), and what buscaTarefas finds (rotinas, remédios, manutenções, contas, the tasks of the ResolvIA), plus the
 * bills of the GerencIA not paid and (the owner: "pode considerar do memoria") the sheets of the MemorIA this app already has (their title, block
 * and text). And the deméritos of Pontos e deméritos (ix.demeritos: [{id, title, points}], only with the scoreboard on and out of the vacation, as
 * their card), by the name. ix: {catalog, todos, events, gerencia, memo: the trechos, demeritos}. Grouped by kind, in BUSCA_GRUPOS order, the
 * nearest first, up to porGrupo in each: {grupos: [{kind, nome, lista, total}], total}, or null (less than 2 letters).
 */
export const BUSCA_GRUPOS = [
  ["evento", "Compromissos"],
  ["remedio", "Remédios"],
  ["rotina", "Rotinas"],
  ["manutencao", "Manutenções"],
  ["conta", "Contas"],
  ["tarefa", "Tarefas"],
  ["anotacao", "Anotações"],
  ["demerito", "Deméritos"],
];
export const BUSCA_POR_GRUPO = 5;
/** How far ahead the search of the top looks for appointments (days). */
export const BUSCA_DIAS = 90;
export function buscaPainel(ix, q, now = new Date(), porGrupo = BUSCA_POR_GRUPO) {
  const base = buscaTarefas(ix, q, Infinity);
  if (!base) return null;
  const f = foldText(String(q || "")).trim();
  const out = base.lista.slice();
  const today = startOfDay(now);
  const prox = new Map();
  for (const e of (ix && ix.events) || []) {
    // only the appointments (the models, the tasks and the bills come from the catalog), from now on
    if (e.kind || e.todo || e.gerencia || e.odisseia || e.movedDone || e.afterDue || e.awayBack || !(e.end > now)) continue;
    if (!temTudo(`${e.summary || ""} ${e.location || ""}`, f)) continue;
    const id = `${e.cal}|${e.uid || e.summary}`;
    const old = prox.get(id);
    if (old && old.ref.start <= e.start) continue;
    const dia = e.start < today ? today : startOfDay(e.start);
    const it = { kind: "evento", ref: e, when: ymd(dia), time: e.allDay || e.start < today ? "" : hm(e.start), agora: e.start <= now };
    if (old) out.splice(out.indexOf(old), 1);
    prox.set(id, it);
    out.push(it);
  }
  for (const c of (ix && ix.gerencia && ix.gerencia.contas) || []) {
    if (c.pago || !temTudo(c.descricao, f)) continue;
    out.push({ kind: "conta", ref: { summary: c.descricao, key: `gerencia|${c.id}`, value: c.valor }, gerencia: c, when: c.vencimento || "", time: "", late: !!c.atrasada });
  }
  // the sheets of the MemorIA (now and the next times, today or tomorrow): the line of the text where it is
  for (const t of (ix && ix.memo) || []) {
    if (!t || !temTudo(`${t.titulo || ""} ${t.bloco || ""} ${t.texto || ""}`, f)) continue;
    const nome = String(t.titulo || t.bloco || "Folha");
    const linha = String(t.texto || "").split("\n").map(semMarcas).find((l) => l && temTudo(l, f) && foldText(l) !== foldText(nome)) || "";
    out.push({ kind: "anotacao", ref: { summary: nome, key: `memo|${t.bloco_id}|${t.inicio}|${t.amanha ? 1 : 0}`, bloco: t.bloco || "", linha, cor: t.cor, trecho: t }, when: ymd(t.amanha ? addDays(today, 1) : today), time: String(t.inicio || ""), agora: !!t.agora });
  }
  for (const d of (ix && ix.demeritos) || []) {
    if (!d || !d.id || !temTudo(d.title, f)) continue;
    out.push({ kind: "demerito", ref: { summary: String(d.title), key: `demerito|${d.id}`, points: Number(d.points) || 0, d }, when: "", time: "" });
  }
  const ordem = (a, b) => Number(!!b.agora) - Number(!!a.agora) || (a.when || "9999").localeCompare(b.when || "9999") || a.time.localeCompare(b.time) || String(a.ref.summary).localeCompare(String(b.ref.summary), "pt-BR");
  const grupos = BUSCA_GRUPOS.map(([kind, nome]) => {
    const todos = out.filter((x) => x.kind === kind).sort(ordem);
    return { kind, nome, lista: todos.slice(0, porGrupo), total: todos.length };
  }).filter((g) => g.total);
  return { grupos, total: out.length };
}

/** A line of a sheet of the MemorIA as it is read: without the box of the checklist and the marks of the format. */
const semMarcas = (l) =>
  String(l || "")
    .replace(/^\s*(☐|☑|\[ \]|\[[xX]\])\s*/, "")
    .replace(/\*\*|\+\+/g, "")
    .replace(/\{[a-z]+:([^{}\n]+)\}/g, "$1")
    .trim();

/** When a found one of the top is: an appointment going on now says until when; the rest, as quandoBusca. */
export function quandoPainel(x, now) {
  // a demérito has no day: what it takes
  if (x.kind === "demerito") return `−${x.ref.points}`;
  // a sheet of the MemorIA: the one of now (until when it holds), or the time it starts, today or tomorrow
  if (x.kind === "anotacao") {
    const t = x.ref.trecho || {};
    if (x.agora) return t.fim ? `agora, até ${t.fim}` : "agora";
    return quandoBusca(x, now);
  }
  if (x.kind === "evento" && x.agora) {
    const e = x.ref;
    if (!e.allDay && e.end - e.start < LONG) return `agora, até ${hm(e.end)}`;
    const last = startOfDay(new Date(e.end - 1));
    return dayDiff(last, now) >= 1 ? `até ${dateShort(last, now)}` : "hoje";
  }
  if (x.kind === "conta" && x.when) {
    const d = dayDiff(fromYmd(x.when), now);
    if (x.late || d < 0) return d === -1 ? "venceu ontem" : d < 0 ? `venceu há ${-d} dias` : "venceu";
    return d === 0 ? "vence hoje" : d === 1 ? "vence amanhã" : `vence ${quandoBusca(x, now)}`;
  }
  return quandoBusca(x, now);
}
const KIND_NAME = { evento: ["compromisso", "compromissos"], remedio: ["remédio", "remédios"], rotina: ["rotina", "rotinas"], tarefa: ["tarefa", "tarefas"], manutencao: ["manutenção", "manutenções"] };
// where each part of the day ends (the night: midnight, or 05:00 in the small hours)
const PERIOD_END = { manha: 12, tarde: 18, noite: 24 };

const atTime = (day, hhmm) => {
  const [h, m] = String(hhmm).split(":").map(Number);
  const d = new Date(day);
  d.setHours(h, m || 0, 0, 0);
  return d;
};

/**
 * What the panel shows, from the lists of the Agora (pure, for the tests). Each item: {kind, at (its time, or null),
 * ref (the event, dose, routine, task or maintenance)}.
 * - current: what is happening now (an appointment going on, a dose whose time came);
 * - next: A seguir, the first time ahead today and everything at that same minute; later: the rest of today (Depois);
 *   soon: tomorrow before noon (Amanhã cedo, appointments and tasks with a time);
 * - late: Atrasadas (a dose late, a routine of yesterday or of a part of the day that is over, a task or a maintenance
 *   past its date); groups: what has no time today, by part of the day (manha, tarde, noite) or any time (dia);
 * - contas: the bills not paid, late or due in the next 3 days; allDay: the appointments of the whole day.
 */
export function painelPlan({ events = [], meds = [], routines = [], maint = [], todos = [], bills = [], now = new Date(), isDone = () => false } = {}) {
  const today = startOfDay(now);
  const tomorrow = addDays(today, 1);
  const noon = atTime(tomorrow, "12:00");
  const current = [];
  const timed = [];
  const soon = [];
  const late = [];
  const allDay = [];
  const groups = { manha: [], tarde: [], noite: [], dia: [] };
  for (const e of events) {
    if (e.kind || e.todo || isDone(e)) continue;
    if (e.allDay || e.end - e.start >= LONG) {
      if (e.start < tomorrow && e.end > today) allDay.push(e);
    } else if (e.start >= tomorrow) {
      if (e.start < noon) soon.push({ kind: "evento", at: e.start, ref: e });
    } else if (e.end > now) (e.start <= now ? current : timed).push({ kind: "evento", at: e.start, ref: e });
  }
  for (const m of meds) {
    if (m.taken || m.state === "tomado" || m.state === "pulado") continue;
    if (m.state === "atrasado") late.push({ kind: "remedio", at: m.allDay ? null : new Date(m.start), ref: m });
    else if (m.allDay || !m.time) groups.dia.push({ kind: "remedio", at: null, ref: m });
    else {
      const t = new Date(m.start);
      (t <= now ? current : timed).push({ kind: "remedio", at: t, ref: m });
    }
  }
  for (const r of routines) {
    if (r.done) continue;
    const per = r.period || (r.time ? periodOfHour(Number(String(r.time).slice(0, 2))) : "");
    if (r.late > 0 || r.yesterday || (per && periodPassed(per, now))) {
      late.push({ kind: "rotina", at: null, ref: r });
      continue;
    }
    const t = r.time ? atTime(today, r.time) : null;
    if (t && t > now) timed.push({ kind: "rotina", at: t, ref: r });
    else groups[per || "dia"].push({ kind: "rotina", at: null, ref: r });
  }
  for (const t of todos) {
    if (t.done || t.undated) continue;
    const due = t.allDay ? null : new Date(t.due);
    if (t.overdue) late.push({ kind: "tarefa", at: due, ref: t });
    else if (t.days === 0) {
      if (!due) groups.dia.push({ kind: "tarefa", at: null, ref: t });
      else (due > now ? timed : late).push({ kind: "tarefa", at: due, ref: t });
    } else if (t.days === 1 && due && due < noon) soon.push({ kind: "tarefa", at: due, ref: t });
  }
  for (const m of maint) {
    if (m.days < 0 || m.state === "vencida") late.push({ kind: "manutencao", at: null, ref: m });
    else if (m.days === 0) groups.dia.push({ kind: "manutencao", at: null, ref: m });
  }
  const byAt = (a, b) => a.at - b.at;
  timed.sort(byAt);
  current.sort((a, b) => (b.kind === "remedio") - (a.kind === "remedio") || byAt(a, b)); // O remédio da hora primeiro: nunca é ele que não cabe
  soon.sort(byAt);
  // the late ones with a time first, the oldest first; then the others as they came
  late.sort((a, b) => (a.at ? 0 : 1) - (b.at ? 0 : 1) || (a.at && b.at ? a.at - b.at : 0));
  const next = atSameStart(timed, (x) => x.at);
  // A conta com o dia em que vou pagar (o Hoje e o Amanhã da ficha) aparece nesse dia, não antes
  const hojeYmd = ymd(today);
  const contas = bills.filter((b) => !b.paid && (b.plan ? b.plan <= hojeYmd : b.overdue || dayDiff(fromYmd(b.due), today) <= 3));
  return { current, next, later: timed.slice(next.length), soon: soon.slice(0, 3), late, groups, contas, allDay };
}

/** How the parts of the day go on the panel: the one of now first (until when, and how long is left), then the next. */
export function periodsAhead(now = new Date()) {
  const h = now.getHours();
  const cur = periodOfHour(h);
  const ids = PERIODS.map((p) => p.id);
  const order = h < 5 ? ["noite"] : ids.slice(ids.indexOf(cur));
  return order.map((id) => {
    const p = periodInfo(id);
    const end = h < 5 ? 5 : PERIOD_END[id];
    const endAt = new Date(now);
    endAt.setHours(end, 0, 0, 0);
    const pad = (n) => `${String(n).padStart(2, "0")}:00`;
    return { id, label: p.label, icon: p.icon, now: id === cur, end: pad(end), left: id === cur ? endAt - now : 0, span: `${pad(p.from)} às ${pad(end)}` };
  });
}

/** "2 compromissos", "1 remédio", "3 itens": what is at a time, in words. */
export function whatAt(list) {
  const kinds = [...new Set(list.map((x) => x.kind))];
  if (kinds.length === 1) {
    const [one, many] = KIND_NAME[kinds[0]];
    return plural(list.length, one, many);
  }
  return plural(list.length, "item", "itens");
}
