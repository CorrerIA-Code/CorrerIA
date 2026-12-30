import { html, svg, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import {
  everyLabel, foldText, namesOf, periodInfo, periodOfHour, periodRank, periodPassed, EVERY_LIMIT, ruleEach, rruleOf,
} from "../../../../rootfs/app/services/kinds.js";
import { monthEnd } from "../../../../rootfs/app/helpers/recurrence.js";
import { saysWho } from "../../../../rootfs/app/services/take-turns.js";
import { band, isValid } from "../now/other-number.js";
import { ymd, fromYmd, startOfDay, addDays, dayDiff, dayLabel, dateShort, freqOf } from "../../helpers/util.js";

export const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.calendar)}</svg>`;

export const KIND_UI = {
  "": { label: "Compromisso", icon: "calendar" },
  evento: { label: "Compromisso", icon: "calendar", verb: "Feito", done: "feito" },
  tarefa: { label: "Tarefa", icon: "list-checks", verb: "Concluir", done: "concluída" },
  remedio: { label: "Remédio", icon: "pill", verb: "Tomei", done: "tomado" },
  conta: { label: "Conta", icon: "receipt", verb: "Paguei", done: "paga" },
  rotina: { label: "Rotina", icon: "spray-can", verb: "Feito", done: "feito" },
  manutencao: { label: "Manutenção", icon: "wrench", verb: "Feito", done: "feita" },
};

// O que sai no OdisseIA (só para ler): o nome e o ícone de cada tipo
export const EXIT_UI = { serie: ["tv", "Episódio"], filme: ["clapperboard", "Estreia do filme"], jogo: ["gamepad-2", "Lançamento do jogo"] };
/** «Brasileirão · Jogando agora» de um jogo do time. */
export const footballInfo = (m) => [m.campeonato, { adiado: "Adiado", agora: "Jogando agora", acabou: "Fim de jogo" }[m.situacao] || (m.hora ? "" : "Sem horário")].filter(Boolean).join(" · ");
/** O que aparece na agenda só para ver: o que sai no OdisseIA e os jogos do time. */
export const isShowOnly = (e) => !!(e.odisseia || e.football);
export const leaveName = (x) => `${EXIT_UI[x.tipo][1]}${x.episodio ? ` ${x.episodio}` : ""}`;

// The plural of each type (Alterar 3 rotinas, Apagar 2 manutenções)
export const KIND_PLURAL = { remedio: "remédios", conta: "contas", rotina: "rotinas", manutencao: "manutenções" };

const WD_CODES = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];
export const initial = (name) => (name || "?").trim().charAt(0).toUpperCase();
export const lateLabel = (min) => (min < 60 ? `${min} min` : `${Math.floor(min / 60)} h${min % 60 ? ` ${min % 60} min` : ""}`);

export function dueLabel(due, now, paid) {
  const d = dayDiff(fromYmd(due), now);
  if (paid) return "paga";
  if (d < -1) return `venceu há ${d * -1} dias`;
  if (d === -1) return "venceu ontem";
  if (d === 0) return "vence hoje";
  if (d === 1) return "vence amanhã";
  return `vence em ${d} dias`;
}

/** O dia em que vou pagar a conta do GerencIA, ao lado do vencimento («pagar hoje», «pagar amanhã», «pagar sex»). */
export function payTxt(plan, now) {
  if (!plan) return "";
  const d = dayDiff(fromYmd(plan), now);
  return d <= 0 ? "pagar hoje" : d === 1 ? "pagar amanhã" : `pagar ${dayLabel(fromYmd(plan), now, { long: false, cap: false })}`;
}

/**
 * The button of a dose: "Tomei" only for whoever takes it (me, on their own app); for someone else or a pet,
 * "Tomado", and in the sheet (long) "Aurora tomou".
 */
export function doseVerb(who, me, long = false) {
  if (who && me && foldText(who) === foldText(me)) return "Tomei";
  return long && who ? `${who} tomou` : "Tomado";
}

/** O nome do botão de uma dose para o leitor de tela: "Tomei: Magnésio" ou, de outra pessoa, "Tomado: Magnésio, Mimi". */
export const doseName = (verb, { summary, who }) => (verb === "Tomado" && who ? `${verb}: ${summary}, ${who}` : `${verb}: ${summary}`);

/** Where a maintenance is done, as words: its equipments ("Ar-condicionado, Geladeira") or its rooms. */
export function placeText(m) {
  const equips = namesOf(m.equips, m.equip);
  return equips.length ? equips.join(", ") : namesOf(m.rooms, m.room).join(", ");
}

export function maintLabel(m, now) {
  if (m.days < -1) return `venceu há ${-m.days} dias`;
  if (m.days === -1) return "venceu ontem";
  if (m.days === 0) return "é hoje";
  if (m.days === 1) return "amanhã";
  if (m.days <= 60) return `em ${m.days} dias`;
  return `em ${dateShort(fromYmd(m.due), now)}`;
}

/** rrule -> how the form shows it. */
/** Second line of a routine that comes back N days after done ("atrasada há 2 dias · volta 2 dias depois"). */
export function afterSub(r, now) {
  if (r.done && r.done.part) return partSub(r);
  if (r.done) return `${r.done.skipped ? "pulada" : `feito${r.done.frac ? ` ${Math.round(r.done.frac * 100)}%` : ""} por ${r.done.by || "alguém"}`} · volta ${r.next ? dayLabel(fromYmd(r.next), now, { long: false, cap: false }) : `em ${everyLabel(r.after)}`}`;
  const per = periodInfo(r.period);
  const when = r.late > 0 ? (r.late === 1 ? "venceu ontem" : `atrasada há ${r.late} dias`) : r.time || (per ? per.when : "hoje");
  return [when, r.part ? partLeftText(r) : "", saysWho(r), `volta ${everyLabel(r.after)} depois`].filter(Boolean).join(" · ");
}

/** Feito em parte: the points still to get of a routine (all of them, when nothing was done). */
export const partLeft = (r) => Math.max(0, (r.points || 0) - ((r.part && r.part.points) || 0));

/** The points a done routine gave: a part (its share), the rest (what was left) or all. */
export const donePoints = (r) => (r.done && r.done.part ? Math.round((r.points || 0) * r.done.part.frac) : r.done && r.done.frac ? Math.round((r.points || 0) * r.done.frac) : r.done && r.done.parts ? Math.max(0, (r.points || 0) - r.done.parts.list.reduce((a, p) => a + p.points, 0)) : r.points || 0);

/** Feito em parte: what is left ("falta 50%"). */
const partLeftText = (r) => `falta ${Math.round((1 - r.part.done) * 100)}%`;

/** Done in part today: "50% feito por Ana · o resto amanhã" (all that was done so far). */
function partSub(r) {
  const pct = Math.round(((r.part && r.part.done) || r.done.part.frac) * 100);
  return `${pct}% feito${r.done.by ? ` por ${r.done.by}` : ""} · o resto amanhã`;
}

/** Second line of a routine in today's lists ("de manhã · Davi", "ficou de ontem", "atrasada há 3 dias", "feito por Ana"). */
export function routineSub(r, now) {
  if (r.after) return afterSub(r, now);
  if (r.done && r.done.part) return partSub(r);
  const per = periodInfo(r.period);
  return [r.yesterday ? "ficou de ontem" : r.late > 0 ? `atrasada há ${r.late} dias` : r.time || (per && !r.done ? per.when : ""), !r.done && r.part ? partLeftText(r) : "", r.done ? (r.done.skipped ? "pulada" : `feito${r.done.frac ? ` ${Math.round(r.done.frac * 100)}%` : ""}${r.done.by ? ` por ${r.done.by}` : ""}`) : saysWho(r)].filter(Boolean).join(" · ") || "hoje";
}

/** The part of the day of a routine: the one chosen, or the one of its time. */
export const periodOf = (r) => r.period || (r.time ? periodOfHour(Number(String(r.time).slice(0, 2))) : "");

/** Late: from an earlier day, or its part of the day has passed (the morning one, in the afternoon). */
/** Progress ring (0..1): o anel dos Remédios de hoje; também no `_panelHead` com o `anel`. */
export const ring = (p, tone, label = null, inner = null) => {
  const r = 15;
  const c = 2 * Math.PI * r;
  const v = Math.max(0, Math.min(1, p || 0));
  return html`<span class="ring2 ${tone}">
    <svg class="rg" viewBox="0 0 36 36" aria-hidden="true">
      <circle class="r-bg" cx="18" cy="18" r=${r}></circle>
      ${v > 0 ? svg`<circle class="r-fg" cx="18" cy="18" r=${r} stroke-dasharray=${`${(v * c).toFixed(2)} ${c.toFixed(2)}`}></circle>` : nothing}
    </svg>
    ${label != null ? html`<b class=${String(label).length > 5 ? "longo" : ""}>${label}</b>` : inner || nothing}
  </span>`;
};
/** O anel de um cartão que conta: «3/5», verde com tudo feito, vermelho com algo atrasado. */
export const ringOf = (done, total, overdue = false) => ring(total ? done / total : 1, overdue ? "bad" : done >= total ? "ok" : "acc", `${done}/${total}`);
export const routineLate = (r, now) => !r.done && (!!r.yesterday || r.late > 0 || (!!r.period && periodPassed(r.period, now)));
/**
 * Remédios atrasados + contas a pagar (vencidas, de hoje ou marcadas para pagar hoje) + rotinas atrasadas (e manutenções vencidas, fora das férias).
 * E o remédio que acaba em 5 dias ou menos, até entrar na lista de compras.
 */
export function nowAttention({ meds = [], acabando: runningOut = [], bills = [], routines = [], maint = [], vacinas: vaccines = [], documentos: documents = [], preparos: preps = [], away = false, now = new Date() } = {}) {
  const today = ymd(startOfDay(now));
  const rem = meds.filter((m) => !m.taken && m.state === "atrasado").length;
  const accounts = bills.filter((b) => !b.paid && (b.overdue || b.due <= today || b.plan === today)).length;
  const labelText = away ? 0 : routines.filter((r) => !r.done && routineLate(r, now)).length;
  const man = away ? 0 : maint.filter((m) => m.state === "vencida").length;
  const vac = vaccines.filter((x) => x.doses[0].quando <= today).length; // Uma por pessoa com dose no dia ou que já passou
  const docs = documents.reduce((n, x) => n + x.docs.length, 0); // Os vencidos e os que vencem em até 30 dias
  return rem + runningOut.filter((e) => !e.na_lista).length + accounts + labelText + man + vac + docs + preps.length; // A pergunta das tarefas
}
/** How late, to sort the late ones: 2 from an earlier day (left from yesterday too), 1 only the part of the day. */
export const routineLateRank = (r, now) => (!routineLate(r, now) ? 0 : r.yesterday || r.late > 0 ? 2 : 1);

/**
 * Today's list in the order of the day: what is for the part of the day we are in first, then what
 * was for earlier (still to do), what is for any time, and what is for later (keeps the order otherwise).
 */
export const byPeriod = (list, now, of = periodOf) =>
  list
    .map((r, i) => [periodRank(of(r), now), i, r])
    .sort((a, b) => a[0] - b[0] || a[1] - b[1])
    .map((x) => x[2]);

// O tempo que a pessoa escreve, conferido ao salvar
export const eachCorrect = (e, max, whatItIs) => {
  if (!isValid(e, max)) throw new Error(`${whatItIs}: ${band(e, max).toLowerCase()}`);
  return { n: Number(e.n), unit: e.unit };
};
export const unitFreq = (unit) => freqOf(rruleOf({ n: 1, unit }));
export const ruleDays = (byday) => (byday.length ? `;BYDAY=${byday.toSorted().map((d) => WD_CODES[d]).join(",")}` : "");
/** O que a janela diz da repetição: igual ao de quando abriu, a regra da agenda fica como estava. */
export const fromRepeat = (f) => JSON.stringify([f.freq, f.interval, f.intervalU, f.byday, f.dur, f.until, f.days, f.repeat, f.cada, f.date, f.allDay, f.noMes]);
// o Avisar de novo se não tomar: as prontas e o Outro (de 1 minuto a 12 horas)
export const LATE_READY = [[0, "Não"], [15, "15 min"], [30, "30 min"], [60, "1 hora"]];
export const LATE_MAX = { minutos: 720, horas: 12 };
export const inHours = (min) => (min >= 60 && min % 60 === 0 ? { n: min / 60, unit: "horas" } : { n: min, unit: "minutos" });
// a conta que vai para o GerencIA se repete em meses inteiros (1 ano são 12)
export const EACH_ACCOUNT = { meses: EVERY_LIMIT.meses, anos: EVERY_LIMIT.anos };
// a manutenção aceita o que o services/kinds.js lê do calendário (até três algarismos)
export const EVERY_MAX = { dias: 999, semanas: 999, meses: 999, anos: 99 };
// o Mostrar na tela inicial da manutenção, em dias antes da data
export const WARN_READY = [1, 3, 7, 15, 30];
export const WARN_MAX = { dias: 365 };

export function rruleToForm(rrule, start) {
  const p = Object.fromEntries(String(rrule || "").replace(/^RRULE:/, "").split(";").filter(Boolean).map((x) => x.split("=")));
  const out = { freq: "uma", byday: [start.getDay()], interval: 3, intervalU: "dias", dur: "sempre", until: ymd(addDays(start, 30)), days: 7, noMes: monthEnd(rrule) || "dia" };
  // O «a cada N» de qualquer unidade (antes, o de 2 semanas ou de 3 meses se perdia ao editar)
  const { n, unit } = ruleEach(rrule) || {};
  const each = { freq: "intervalo", interval: n, intervalU: unit };
  if (unit === "dias") Object.assign(out, n === 1 ? { freq: "diario" } : n === 2 ? { freq: "alternado" } : each);
  else if (unit === "semanas") Object.assign(out, n === 1 ? { freq: "semana" } : each, { byday: p.BYDAY ? p.BYDAY.split(",").map((c) => WD_CODES.indexOf(c.slice(-2))).filter((x) => x >= 0) : [start.getDay()] });
  else if (unit === "meses") Object.assign(out, n === 1 ? { freq: "mensal" } : each);
  else if (unit === "anos") Object.assign(out, each);
  const u = /^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})(Z?))?/.exec(p.UNTIL || "");
  if (u) {
    const d = u[7] ? new Date(Date.UTC(+u[1], +u[2] - 1, +u[3], +u[4], +u[5], +u[6])) : new Date(+u[1], +u[2] - 1, +u[3]);
    Object.assign(out, { dur: "ate", until: ymd(d) });
  }
  return out;
}

// Os três exemplos da lista vazia das Rotinas, um de cada tipo; o Adicionar abre com isto, para conferir e salvar
export const SAMPLES = [
  { kind: "rotina", title: "Tirar o lixo", freq: "semana", byday: [1, 3, 5] },
  { kind: "manutencao", title: "Trocar o filtro", every: { n: 6, unit: "meses" } },
  { kind: "remedio", title: "Vitamina D", freq: "diario", times: ["08:00"] },
];
