// Mais puladas e Esquecidas. Puro (sem módulos do Node): o servidor monta no índice da casa
// (o home.js), a tela mostra os dois cartões no fim de Mais › Rotinas e o CorrerIA lê pela ferramenta rotinas_esquecidas.
//
// Vem do que o app já guarda: as marcas de Feito e de Pular (store.data.checks, 120 dias) e o histórico de feitas da
// rotina que volta N dias depois de feita (as datas na descrição). O Amanhã só muda o dia do evento: não deixa marca.
//   - Mais puladas: as rotinas puladas MIN_SKIPS vezes ou mais nos últimos JANELA dias e em MIN_RATE% ou mais das vezes
//: puladas ÷ (puladas + feitas), só nos
//     dias em que era para ser; a de maior taxa primeiro, depois a mais pulada.
//   - Esquecidas: o tempo desde a última vez feita dividido pela frequência dela, RAZAO ou mais, a pior primeiro. A que
//     nunca foi feita conta da criação (a primeira vez na agenda; na que volta N dias depois de feita, o dia em que ela
//     venceu primeiro menos a frequência).
// O feriado de uma rotina com «Pular feriados» e os dias das férias não contam: nem como pulada, nem como feita na taxa,
// nem como atraso, nem como uma vez esperada.
import { parseKind, occurrenceKey, foldText, ymdOf, UNITS, cleanAway, awayOn, whereOf, afterCopies } from "./kinds.js";
import { holiday } from "../shared/holidays.js";
import { monthEndText } from "../helpers/recurrence.js";

export const DIALOG = 90;
export const MIN_SKIPS = 2;
export const MIN_RATE = 80;
export const RATIO = 2;
// as marcas ficam 120 dias (o KEEP_CHECKS_DAYS do store.js): antes disso, não se sabe se foi feita
export const STORES = 120;

const RE_DAY = /^\d{4}-\d{2}-\d{2}$/;
const dateOf = (s) => {
  const [y, m, d] = String(s).slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
};
const dayOf = (s) => (RE_DAY.test(String(s || "")) ? String(s) : ymdOf(new Date(s)));
const more = (ymd, n) => {
  const d = dateOf(ymd);
  return ymdOf(new Date(d.getFullYear(), d.getMonth(), d.getDate() + n));
};
const between = (src, until) => Math.round((dateOf(until) - dateOf(src)) / 86400000);
const ruleDef = (rrule) => Object.fromEntries(String(rrule || "").replace(/^RRULE:/, "").split(";").filter(Boolean).map((x) => x.split("=")));
const RR = { DAILY: "dias", WEEKLY: "semanas", MONTHLY: "meses", YEARLY: "anos" };
const ONE = { dias: "Todo dia", semanas: "Toda semana", meses: "Todo mês", anos: "Todo ano" };
const WEEK = { SU: "dom", MO: "seg", TU: "ter", WE: "qua", TH: "qui", FR: "sex", SA: "sáb" };

/** De quantos em quantos dias: a regra da agenda (uma semana com 3 dias: 7/3) ou a volta depois de feita. 0: uma vez. */
export function daysOf({ rrule, after }) {
  if (rrule) {
    const p = ruleDef(rrule);
    const u = RR[p.FREQ];
    if (!u) return 0;
    const days = p.FREQ === "WEEKLY" && p.BYDAY ? 7 / p.BYDAY.split(",").length : UNITS[u][0];
    return days * Math.max(1, Number(p.INTERVAL) || 1);
  }
  return after && UNITS[after.unit] && after.n > 0 ? UNITS[after.unit][0] * after.n : 0;
}

/** «A cada 30 dias», «Toda semana (seg, qui)», «Todo mês, no último dia útil», «Todo dia». */
export function freqText({ rrule, after }) {
  let n, u, days = "";
  if (rrule) {
    const p = ruleDef(rrule);
    u = RR[p.FREQ];
    if (!u) return "Repete";
    n = Math.max(1, Number(p.INTERVAL) || 1);
    if (p.FREQ === "WEEKLY" && p.BYDAY) days = ` (${p.BYDAY.split(",").map((d) => WEEK[d] || d).join(", ")})`;
    else if (monthEndText(rrule)) days = `, ${monthEndText(rrule)}`;
  } else if (after && UNITS[after.unit]) ({ n, unit: u } = after);
  else return "";
  return `${n === 1 ? ONE[u] : `A cada ${n} ${UNITS[u][2]}`}${days}`;
}

/** «hoje», «ontem», «há 5 dias», «há 3 semanas», «há 4 meses», «há 1 ano». */
export function agoText(days) {
  if (days <= 0) return "hoje";
  if (days === 1) return "ontem";
  if (days < 14) return `há ${days} dias`;
  if (days < 60) return `há ${Math.floor(days / 7)} semanas`;
  if (days < 365) return `há ${Math.floor(days / 30)} meses`;
  const a = Math.floor(days / 365);
  return `há ${a} ${a === 1 ? "ano" : "anos"}`;
}

/** Quando foi feita pela última vez: «feita há 4 meses», «nunca feita», «não feita há mais de 4 meses» (antes das marcas). */
export const doneText = (x) => (x.feita ? `feita ${agoText(x.dias)}` : x.sem_registro ? `não feita ${agoText(x.dias).replace(/^há /, "há mais de ")}` : "nunca feita");

/** «pulada 18 de 20 vezes (90%) em 90 dias» (nas Mais puladas, sempre 2 vezes ou mais). */
export const skippedText = (x) => `pulada ${x.puladas} de ${x.vezes} vezes (${x.taxa}%) em ${DIALOG} dias`;

/** Uma rotina, fora a hora e a regra: o calendário, o tipo, o nome, quem faz e onde. */
const sameName = ({ cal, raw }, k) => [cal, k.after && !raw.rrule ? "v" : "r", foldText(raw.summary), foldText(k.who || ""), whereOf(k)].join("|");
/** Quando ela é: a hora, a parte do dia e a regra (sem o fim: as férias partem a série em duas, a mesma dos dois lados). */
const whenIs = (raw, k) => [RE_DAY.test(raw.start) ? "" : new Date(raw.start).toTimeString().slice(0, 5), k.period || "", k.after && !raw.rrule ? raw.uid || "" : String(raw.rrule || "").replace(/;?(UNTIL|COUNT)=[^;]*/g, "")].join("|");
/** As que valem hoje, ou daqui para a frente: Map(sameName → os «quando» delas). */
function alive(occurrences, today) {
  const m = new Map();
  for (const o of occurrences) {
    const k = o.k || parseKind(o.raw.description);
    if (!k || k.kind !== "rotina" || (!o.raw.rrule && !k.after) || (o.raw.rrule && dayOf(o.raw.start) < today)) continue;
    const id = sameName(o, k);
    m.set(id, (m.get(id) || new Set()).add(whenIs(o.raw, k)));
  }
  return m;
}
/** O grupo de uma vez: com uma só valendo, as de antes (a hora que mudou) são dela; com duas ou mais, cada uma no seu «quando». */
function groupOf(o, k, otherOnes) {
  const id = sameName(o, k);
  return (otherOnes.get(id) || { size: 0 }).size > 1 ? `${id}|${whenIs(o.raw, k)}` : id;
}

/**
 * As duas listas, das ocorrências dos modelos ([{cal, raw, k?, key?}], como no buildIndex) e das marcas.
 * → {janela, puladas: [...], esquecidas: [...]}, cada uma {cal, uid, nome, quem, freq, a_cada, feita, nunca, sem_registro,
 * desde, dias, razao, feitas, esperadas, puladas, vezes (puladas + feitas na janela, sem os dias que não contam), taxa (% das
 * vezes pulada, para baixo)}.
 */
export function forgottenRoutines({ occurrences = [], checks = {}, away = null, now = Date.now(), feriados: holidays = true, quemFaz: whoMakes = (cal, raw, k) => k.who || "" }) {
  const t = new Date(now);
  const today = ymdOf(t);
  const ini = more(today, -(DIALOG - 1));
  const stashes = more(today, -STORES);
  away = cleanAway(away);
  // os grupos: a mesma rotina no mesmo calendário (as férias partem uma série em duas, com outro uid). A mesma é a do mesmo nome, da mesma pessoa e
  // no mesmo lugar; com outra ao mesmo tempo (a das 8h e a das 20h), cada uma é uma
  const groups = new Map();
  const otherOnes = alive(occurrences, today);
  const backups = afterCopies(occurrences);
  for (const o of occurrences) {
    const { cal, raw } = o;
    const k = o.k || parseKind(raw.description);
    if (!k || k.kind !== "rotina") continue;
    const back = !!k.after && !raw.rrule;
    if (!back && !raw.rrule) continue; // uma vez só
    if (backups.has(raw)) continue;
    const id = groupOf(o, k, otherOnes);
    const day = dayOf(raw.start);
    let g = groups.get(id);
    if (!g) groups.set(id, (g = { cal, volta: back, uids: new Set(), vezes: new Map(), ev: null, k, rrule: raw.rrule || null, primeira: day, proxima: null }));
    g.uids.add(raw.uid || raw.summary || "");
    if (day < g.primeira) g.primeira = day;
    if (back) {
      // duas cópias do mesmo evento: vale a de depois (o afterCopies do buildIndex)
      if (!g.ev || day >= dayOf(g.ev.start)) Object.assign(g, { ev: raw, k });
    } else {
      g.vezes.set(o.key || occurrenceKey(cal, raw), day);
      // a regra e o nome da vez que vem (a série de depois das férias)
      if (day >= today && (!g.proxima || day < g.proxima.dia)) Object.assign(g, { proxima: { dia: day, raw }, k, rrule: raw.rrule });
    }
  }
  // as marcas das rotinas, uma vez só para todas
  const brands = Object.entries(checks || {}).filter(([, c]) => c && (!c.kind || c.kind === "rotina") && Number.isFinite(Date.parse(c.at)));
  const skipped = [];
  const forgotten = [];
  const names = new Map(); // quantas rotinas há com cada nome
  for (const g of groups.values()) {
    const n = `${g.cal}|${foldText((g.volta ? g.ev : (g.proxima || {}).raw || {}).summary || "")}`;
    names.set(n, (names.get(n) || 0) + 1);
  }
  for (const g of groups.values()) {
    const k = g.k;
    const raw = g.volta ? g.ev : g.proxima && g.proxima.raw;
    if (!raw || k.espera) continue; // a série acabou, ou é um aparelho que diz a hora
    const name = raw.summary || "";
    const every = daysOf({ rrule: g.volta ? null : g.rrule, after: k.after });
    if (!every) continue;
    // um dia que não conta: o das férias e, na que pula feriados, o feriado (com Opções › Feriados ligado)
    const outside = (d) => awayOn(away, d) || (holidays && !!k.skipHolidays && !!holiday(d));
    const prefixes = [...g.uids].map((u) => `${g.cal}|${u}|`);
    const nameF = foldText(name);
    // a marca de um evento recriado se acha pelo nome: só quando não há outra rotina com ele, ou quando ela diz de quem e onde é
    const ofName = (m) => foldText(m.summary) === nameF && (names.get(`${g.cal}|${nameF}`) === 1 || (m.onde !== undefined && m.onde === whereOf(k) && foldText(m.who || "") === foldText(k.who || "")));
    const hist = g.volta ? (k.history || []).filter((d) => RE_DAY.test(d) && d <= today) : [];
    const doneDays = new Set(hist);
    const timesDone = new Set();
    // a taxa: as feitas na janela, uma por vez (a que a agenda repete, pela chave da vez; a que volta, pelo dia), sem os dias
    // que não contam, como as puladas
    const doneRate = new Set();
    let jumps = 0;
    // a criação: na que a agenda repete, a primeira vez na agenda; na que volta N dias depois de feita, o dia em que venceu
    // menos a frequência, ou antes, a primeira feita ou pulada (com o histórico cheio, 8 datas, não se sabe: a janela toda)
    let created = g.volta ? [more(dayOf(raw.start), -every), ...hist, ...(hist.length >= 8 ? [ini] : [])].sort()[0] : g.primeira;
    for (const [key, c] of brands) {
      const m = c.moved;
      const myOwn = prefixes.some((p) => key.startsWith(p)) || (!!m && m.cal === g.cal && (g.uids.has(m.uid) || (!m.certo && ofName(m))));
      if (!myOwn) continue;
      const isMarked = ymdOf(new Date(c.at));
      // o dia daquela vez: o da ocorrência (a que a agenda repete) ou o da marca
      const day = g.vezes.get(key) || isMarked;
      if (c.skipped) {
        if (isMarked >= ini && !outside(day)) jumps++;
        // a que volta N dias depois de feita: já existia no dia em que venceu
        if (g.volta && m && m.start) created = [created, more(dayOf(m.start), -every)].sort()[0];
      } else if (g.volta) {
        const d = m && RE_DAY.test(m.day || "") ? m.day : isMarked;
        doneDays.add(d);
        if (d < created) created = d;
      }
      else {
        doneDays.add(isMarked);
        timesDone.add(key);
        if (isMarked >= ini && !outside(day)) doneRate.add(key);
      }
    }
    if (g.volta) for (const d of doneDays) if (d >= ini && d <= today && !outside(d)) doneRate.add(d);
    const done = [...doneDays].sort().pop() || null;
    // nunca feita: conta da criação; na que a agenda repete, só até onde as marcas vão (antes, não se sabe)
    const noRecord = !done && !g.volta && created < stashes;
    const since = done || (noRecord ? stashes : created);
    if (since > today) continue; // ainda não começou
    // os dias desde então que contam (sem as férias e, na que pula, os feriados)
    let workdays = 0;
    for (let d = more(since, 1); d <= today; d = more(d, 1)) if (!outside(d)) workdays++;
    const ratio = Math.round((workdays / every) * 10) / 10;
    // quantas vezes era para ter feito nos últimos JANELA dias, e quantas foi feita
    const beginning = [ini, created].sort().pop();
    let expectedList, doneList;
    if (g.volta) {
      doneList = [...doneDays].filter((d) => d >= beginning).length;
      let days = 0;
      for (let d = beginning; d <= today; d = more(d, 1)) if (!outside(d)) days++;
      expectedList = Math.max(doneList, 1, Math.floor(days / every));
    } else {
      expectedList = 0;
      doneList = 0;
      for (const [key, day] of g.vezes) {
        if (day < beginning || day > today) continue;
        const ok = timesDone.has(key);
        if (ok) doneList++;
        // a de hoje só conta feita; o feriado e as férias, só se feita
        if (ok || (day < today && !outside(day))) expectedList++;
      }
    }
    const x = { cal: g.cal, uid: raw.uid || null, nome: name, quem: whoMakes(g.cal, raw, k), freq: freqText({ rrule: g.volta ? null : g.rrule, after: k.after }), a_cada: Math.round(every * 10) / 10, feita: done, nunca: !done && !noRecord, sem_registro: noRecord, desde: since, dias: between(since, today), razao: ratio, feitas: doneList, esperadas: expectedList, puladas: jumps };
    x.vezes = jumps + doneRate.size;
    x.taxa = x.vezes ? Math.floor((jumps * 100) / x.vezes) : 0;
    // em números inteiros: 80% é pulos × 100 ≥ vezes × 80 (sem o arredondado, 79,6% não passa)
    if (jumps >= MIN_SKIPS && jumps * 100 >= x.vezes * MIN_RATE) skipped.push(x);
    if (ratio >= RATIO) forgotten.push(x);
  }
  const byName = (a, b) => a.nome.localeCompare(b.nome, "pt-BR");
  skipped.sort((a, b) => b.puladas / b.vezes - a.puladas / a.vezes || b.puladas - a.puladas || b.razao - a.razao || byName(a, b));
  forgotten.sort((a, b) => b.razao - a.razao || byName(a, b));
  return { janela: DIALOG, puladas: skipped, esquecidas: forgotten };
}
