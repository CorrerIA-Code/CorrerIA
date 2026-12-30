// Estatísticas de Gráficos, dados do Relatório e gerador de PDF do CronologIA.
import { parseKind, occurrenceKey, foldText, namesOf, periodPassed, afterStuck, thousands } from "../services/kinds.js";
import { historyCharts, daysSummary, matched, sumOfDays, sumDays, markDay, fromAnotherTime, cameBack, offDay, MARK_DAYS } from "../data/history.js";
import { accountOf, restOf, summaryCards, weekLetters, doseWeeks, topDates, dayState, forgottenDays, oneMany, reportCards, NO_CARDS } from "./report-texts.js";
import { nameColors } from "../helpers/colors.js";
import { saysWho, saysWhoDoes } from "../services/take-turns.js";
import { Pdf, wrap, textWidth } from "../shared/pdf.js";

const DAY_MS = 86400000;
const pad = (n) => String(n).padStart(2, "0");

const WHOLE_MONTH = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];

export const PALETTE_HEX = {
  vermelho: "#FF5A4F", coral: "#FF8A65", laranja: "#FFA23E", ouro: "#F2C14E", verde: "#8BD45F", menta: "#4ED3A6",
  turquesa: "#3CCBDA", azul: "#62B5FF", indigo: "#8F9BFF", lilas: "#B99BFF", rosa: "#FF77A9", grafite: "#9CA3AF",
};

const ymdOf = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const brOf = (ymd) => (/^\d{4}-\d{2}-\d{2}$/.test(ymd || "") ? `${ymd.slice(8, 10)}/${ymd.slice(5, 7)}/${ymd.slice(0, 4)}` : String(ymd || ""));
const parseYmd = (s) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(s || ""));
  return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
};
const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const okHex = (c, fb = "#62B5FF") => (/^#[0-9a-f]{6}$/i.test(c || "") ? c : fb);
// Os ícones da tela no PDF (Lucide, o desenho por dentro do <svg>).
export const IC = {
  weight: '<circle cx="12" cy="5" r="3"/><path d="M6.5 8a2 2 0 0 0-1.905 1.46L2.1 18.5A2 2 0 0 0 4 21h16a2 2 0 0 0 1.925-2.54L19.4 9.5A2 2 0 0 0 17.48 8Z"/>',
  activity: '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>',
  thermometer: '<path d="M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0Z"/>',
  "calendar-days": '<path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M8 13h.01"/><path d="M12 13h.01"/><path d="M16 13h.01"/><path d="M8 17h.01"/><path d="M12 17h.01"/><path d="M16 17h.01"/>',
  "calendar-range": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M16 2v3"/><path d="M3 9h18"/><path d="M8 2v3"/><path d="M17 13h-6"/><path d="M13 17H7"/><path d="M7 13h.01"/><path d="M17 17h.01"/>',
  repeat: '<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/>',
  "door-open": '<path d="M11 20H2"/><path d="M11 4.562v16.157a1 1 0 0 0 1.242.97L19 20V5.562a2 2 0 0 0-1.515-1.94l-4-1A2 2 0 0 0 11 4.561z"/><path d="M11 4H8a2 2 0 0 0-2 2v14"/><path d="M14 12h.01"/><path d="M22 20h-3"/>',
  pill: '<path d="m10.5 20.5 10-10a4.95 4.95 0 1 0-7-7l-10 10a4.95 4.95 0 1 0 7 7Z"/><path d="m8.5 8.5 7 7"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="M16 3.128a4 4 0 0 1 0 7.744"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/>',
  "spray-can": '<path d="M3 3h.01"/><path d="M7 5h.01"/><path d="M11 7h.01"/><path d="M3 7h.01"/><path d="M7 9h.01"/><path d="M3 11h.01"/><rect width="4" height="4" x="15" y="5"/><path d="m19 9 2 2v10c0 .6-.4 1-1 1h-6c-.6 0-1-.4-1-1V11l2-2"/><path d="m13 14 8-2"/><path d="m13 19 8-2"/>',
  "chart-column": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
  trophy: '<path d="M10 14.66V17a1 1 0 0 1-1 1 2 2 0 0 0-2 2v2"/><path d="M14 14.66V17a1 1 0 0 0 1 1 2 2 0 0 1 2 2v2"/><path d="M17.916 10H19.5A2.5 2.5 0 0 0 22 7.5V5a1 1 0 0 0-1-1h-3"/><path d="M4 22h16"/><path d="M6 9a6 6 0 0 0 12 0V3a1 1 0 0 0-1-1H7a1 1 0 0 0-1 1z"/><path d="M6.084 10H4.5A2.5 2.5 0 0 1 2 7.5V5a1 1 0 0 1 1-1h3"/>',
};
// A cor do app clarinha, o fundo do quadrado do ícone (como na tela).
export const mixWhite = (hex, k) => {
  const c = okHex(hex);
  return "#" + [1, 3, 5].map((i) => Math.round(255 - (255 - parseInt(c.slice(i, i + 2), 16)) * k).toString(16).padStart(2, "0")).join("");
};
const cleanTxt = (s) => String(s || "").replace(/(?![©®™])\p{Extended_Pictographic}|[\u{FE0F}\u{200D}\u{20E3}\u{1F3FB}-\u{1F3FF}]/gu, "").replace(/\s+/g, " ").trim();

/** Resolve o período pedido em datas [startYmd, endYmd] inclusivas e rótulo legível. semana: o dia em que ela começa. */
export function rangeFromKey(dateRange = "30d", now = new Date(), { inicio: start = "", fim: end = "", semana: week = 1 } = {}) {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  let s = addDays(today, -29);
  let e = today;
  let label = "Últimos 30 dias";
  if (dateRange === "7d") {
    s = addDays(today, -6);
    label = "Últimos 7 dias";
  } else if (dateRange === "semana") {
    const off = (today.getDay() - week + 7) % 7;
    s = addDays(today, -off);
    e = addDays(s, 6);
    label = "Esta semana";
  } else if (dateRange === "mes") {
    s = new Date(today.getFullYear(), today.getMonth(), 1);
    e = new Date(today.getFullYear(), today.getMonth() + 1, 0);
    label = `${WHOLE_MONTH[today.getMonth()]} de ${today.getFullYear()}`;
  } else if (dateRange === "mes-passado") {
    s = new Date(today.getFullYear(), today.getMonth() - 1, 1);
    e = new Date(today.getFullYear(), today.getMonth(), 0);
    label = `${WHOLE_MONTH[s.getMonth()]} de ${s.getFullYear()}`;
  } else if (dateRange === "90d") {
    s = addDays(today, -89);
    label = "Últimos 3 meses";
  } else if (dateRange === "ano") {
    s = addDays(today, -364);
    label = "Último ano";
  } else if (dateRange === "outro") {
    const ds = parseYmd(start);
    const src = parseYmd(end);
    if (ds && src && ds <= src) {
      // a revisão: até um ano (como o «Último ano»); mais que isso, o ano que acaba no fim escolhido
      s = Math.round((src - ds) / DAY_MS) > 365 ? addDays(src, -365) : ds;
      e = src;
      label = `${brOf(ymdOf(s))} a ${brOf(ymdOf(e))}`;
    }
  }
  const endExcl = addDays(e, 1);
  const days = Math.max(1, Math.round((endExcl - s) / DAY_MS));
  return {
    periodo: dateRange,
    startYmd: ymdOf(s),
    endYmd: ymdOf(e),
    startIso: `${ymdOf(s)}T00:00:00`,
    endIso: `${ymdOf(endExcl)}T00:00:00`,
    dias: days,
    label,
  };
}

function timeLabel(ev) {
  if (ev.all_day || /^\d{4}-\d{2}-\d{2}$/.test(String(ev.start || ""))) return "Dia inteiro";
  const m = /T(\d{2}:\d{2})/.exec(String(ev.start || ""));
  return m ? m[1] : "";
}

/** O raio do CorrerIA (o do Sobre), num quadro de 24. */
const RADIUS = [[13, 2], [3, 14], [12, 14], [11, 22], [21, 10], [12, 10]];

/** O quadrado de cantos redondos inclinado (o fundo do raio), em pontos para o pdf.path. */
function tiltedSquare(cx, cy, s, r, degrees) {
  const a = (degrees * Math.PI) / 180;
  const h = s / 2 - r;
  const pts = [];
  for (const [ox, oy, ini] of [[h, h, 0], [-h, h, 90], [-h, -h, 180], [h, -h, 270]]) {
    for (let k = 0; k <= 6; k++) {
      const t = ((ini + k * 15) * Math.PI) / 180;
      pts.push([ox + r * Math.cos(t), oy + r * Math.sin(t)]);
    }
  }
  return pts.map(([x, y]) => [cx + x * Math.cos(a) - y * Math.sin(a), cy + x * Math.sin(a) + y * Math.cos(a)]);
}

/** When an event ends, in ms (an all-day one: the midnight of its end day, local time). */
function endMs(ev) {
  const end = String(ev.end || ev.start || "");
  if (/^\d{4}-\d{2}-\d{2}$/.test(end)) {
    const d = parseYmd(end);
    // sem o fim, o dia todo vai até a meia-noite seguinte
    return d.getTime() + (ev.end ? 0 : 86400000);
  }
  const t = Date.parse(end);
  return Number.isFinite(t) ? t : Infinity;
}

/** «até o dia 31», «até 05/01» ou, com o período acabando hoje, «hoje»: até quando vai o que falta dele. */
const untilWhen = (end, today) => (end <= today ? "hoje" : end.slice(0, 7) === today.slice(0, 7) ? `até o dia ${Number(end.slice(8, 10))}` : `até ${brOf(end).slice(0, 5)}`);
const isYmd = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s || "");
const pctOf = (n, src) => (src ? Math.round((n / src) * 100) : null);

/**
 * 1.221.0 (o relatório do mês contava como não feito o que ainda não chegou): a dose, a rotina ou a manutenção sem marcação
 * já venceu? A de outro dia, quando o dia passou; a dose de hoje, com a hora e a tolerância dela passadas (late, o
 * «atrasado» do Agora); a rotina de hoje, com o período do dia dela passado (o número vermelho do Agora).
 */
function isExpired(ev, parsed, { agora: now, hoje: today, late }) {
  const ymd = String(ev.start).slice(0, 10);
  if (ymd !== today) return ymd < today;
  if (parsed.kind === "remedio") return /T/.test(String(ev.start)) && now >= Date.parse(ev.start) + late * 60000;
  return parsed.kind === "rotina" && !!parsed.period && periodPassed(parsed.period, new Date(now));
}

/**
 * Calcula todos os dados para Gráficos e Relatório do CronologIA (a tela, o Relatório e o PDF usam os mesmos).
 *
 * As porcentagens contam até agora, e o que falta do período vem à parte (porVir; periodo.ate diz até quando); a pulada não conta em nada, como no
 * Agora, nem a rotina num dia que não conta (offDay: ferias e feriados); a rotina que volta depois de feita e a manutenção contam pela marcação
 * delas (o evento já mudou de data); e as marcações ficam 120 dias: antes delas (o corte), as rotinas e os remédios do Resumo vêm do histórico, e
 * cada linha conta do corte em diante (periodo.listas). As notas dizem desde quando o Resumo conta e o calendário que não respondeu (semResposta: as
 * marcações dele não contam sozinhas). late: com quantos minutos a dose fica atrasada (o settings.atraso); ocultos: os calendários que o relatório
 * não lê (saem também dos gráficos do histórico); pessoas: [{name, cor}], a cor de cada uma; semana: o dia em que ela começa.
 */
export function cronologiaReportData({
  calendars = [],
  checks = {},
  score = null,
  scoreOn = false,
  startYmd,
  endYmd,
  dias: days = 30,
  calId = "",
  agora: now = Date.now(),
  historico: historyLog = null,
  hoje: today = "",
  ix = null,
  late = 30,
  ocultos: hiddenItems = [],
  pessoas: peopleList = [],
  semana: week = 1,
  ferias: vacation = null,
  feriados: holidays = true,
  espera: waits = () => null, // Os dias do aparelho que diz a hora de uma rotina (integrations/devices.js)
}) {
  const scopedCals = calId ? calendars.filter((c) => c.entity_id === calId) : calendars;
  const readSet = scopedCals.filter((c) => !c.semResposta);
  const day0 = today || ymdOf(new Date(now));
  const cutoff = sumDays(day0, 1 - MARK_DAYS);
  const inPeriod = (d) => isYmd(d) && (!startYmd || d >= startYmd) && (!endYmd || d <= endYmd);

  // Sem Por calendário, Por dia da semana e Por período do dia, que só contavam; os gráficos que dizem se vai bem ou mal vêm do histórico
  // (data/history.js). Sem Por tipo e Por cômodo, que também só contavam (no lugar, as Rotinas atrasadas por cômodo: lateByRoom)
  let eventsTotal = 0;
  const medMap = new Map();
  const labelMap = new Map();
  // Um compromisso por nome e calendário, com quantas vezes ele já aconteceu (o fim antes de agora) e quantas ainda vêm no período
  const compMap = new Map();
  let heldEvents = 0;

  let total = 0;
  const labelText = { feitos: 0, de: 0, porVir: 0 }; // as rotinas e as manutenções
  const med = { feitos: 0, de: 0, porVir: 0 }; // as doses
  // A rotina que reveza diz de quem é a vez agora
  const whoMakes = (cal, ev, k) => saysWhoDoes(ix && ix.vezes, cal, ev, k);
  const labelRow = (kind, name, who, rooms) => {
    const rKey = `${kind}|${foldText(name)}`;
    if (!labelMap.has(rKey)) labelMap.set(rKey, { nome: name || "Rotina", tipo: kind, quem: who || "", feitos: 0, de: 0, porVir: 0, comodos: new Set() });
    const row = labelMap.get(rKey);
    for (const c of rooms) row.comodos.add(c);
    return row;
  };
  const account = (done, counting, ...rows) => {
    for (const x of rows) {
      if (!counting) x.porVir += 1;
      else x.de += 1;
      if (done) x.feitos += 1;
    }
  };

  // A cópia antiga de uma rotina que ficou no calendário não é uma vez que faltou fazer
  const backups = new Set((ix && ix.copias) || []);
  const sights = new Set();
  for (const cal of scopedCals) {
    const hex = okHex(PALETTE_HEX[cal.color] || cal.color, "#62B5FF");
    const calTitle = cal.name || cal.entity_id;

    for (const ev of cal.events || []) {
      const ymd = String(ev.start || "").slice(0, 10);
      if (!inPeriod(ymd)) continue;

      const parsed = parseKind(ev.description);
      const kind = parsed ? parsed.kind : "evento";
      const key = occurrenceKey(cal.entity_id, ev);
      const another = fromAnotherTime(key, checks[key], ymd);
      const chk = another ? null : checks[key];
      if (!chk && (backups.has(key) || (another && afterStuck(ev, parsed)))) continue;

      total += 1;

      if (kind === "evento") {
        eventsTotal += 1;
        const doneEv = endMs(ev) <= now;
        if (doneEv) heldEvents += 1;
        const cKey = `${cal.entity_id}|${foldText(ev.summary)}`;
        if (!compMap.has(cKey)) {
          compMap.set(cKey, { nome: ev.summary || "(Sem título)", calendario: calTitle, cor: hex, local: ev.location || "", realizados: 0, total: 0, primeiro: ymd, ultimo: ymd, hora: timeLabel(ev) });
        }
        const cRow = compMap.get(cKey);
        cRow.total += 1;
        if (doneEv) cRow.realizados += 1;
        if (ymd < cRow.primeiro) [cRow.primeiro, cRow.hora] = [ymd, timeLabel(ev)];
        if (ymd > cRow.ultimo) cRow.ultimo = ymd;
        if (!cRow.local && ev.location) cRow.local = ev.location;
        continue;
      }
      if (kind !== "remedio" && kind !== "rotina" && kind !== "manutencao") continue;

      if (!another) sights.add(key);
      if ((chk && chk.skipped) || (!chk && offDay(parsed, ymd, { ferias: vacation, feriados: holidays, dias: waits(ev) })) || ymd < cutoff) continue;
      const done = !!chk;
      const counting = done || isExpired(ev, parsed, { agora: now, hoje: day0, late });

      if (kind === "remedio") {
        const mKey = `${foldText(ev.summary)}|${foldText(parsed.who)}|${foldText(parsed.dose)}`;
        if (!medMap.has(mKey)) {
          medMap.set(mKey, { nome: ev.summary || "Remédio", quem: parsed.who || calTitle, dose: parsed.dose || "", feitos: 0, de: 0, porVir: 0, horarios: new Set() });
        }
        const mRow = medMap.get(mKey);
        account(done, counting, med, mRow);
        const tl = timeLabel(ev);
        if (tl && tl !== "Dia inteiro") mRow.horarios.add(tl);
      } else account(done, counting, labelText, labelRow(kind, ev.summary, whoMakes(cal.entity_id, ev, parsed), namesOf(parsed.rooms, parsed.room)));
    }
  }

  // O que mudou de data ao ficar pronto (a rotina que volta depois de feita, a manutenção) conta pela marcação, uma vez: no dia em que vencia ou, se
  // ele é de antes do período, no dia em que foi feito
  const fromHere = new Set(readSet.map((c) => c.entity_id));
  const doneElsewhere = (kind, cal, uid, name) => {
    // (o próprio evento; o recriado noutro calendário, pelo nome)
    const l = ((ix && ix.catalog) || []).filter((x) => x.kind === kind && x.cal === cal);
    const c = l.find((x) => x.uid === uid) || l.find((x) => foldText(x.summary) === foldText(name)) || {};
    total += 1;
    account(true, true, labelText, labelRow(kind, name, saysWho(c), namesOf(c.rooms, c.room)));
  };
  const alreadyCounted = new Set();
  for (const [key, chk] of Object.entries(checks)) {
    const m = chk && chk.moved;
    if (!m || chk.skipped || (chk.kind !== "rotina" && chk.kind !== "manutencao") || !fromHere.has(m.cal)) continue;
    alreadyCounted.add(`${m.cal}|${m.uid}|${m.day}`).add(`${m.cal}|${foldText(m.summary)}|${m.day}`);
    const wasDue = markDay(key, chk);
    const day = inPeriod(wasDue) ? wasDue : m.day;
    if (sights.has(key) || cameBack(chk, sights) || !inPeriod(day) || day < cutoff) continue;
    doneElsewhere(chk.kind, m.cal, m.uid, m.summary);
  }
  // a manutenção feita antes da 1.221.0 não tem marcação: contam os dias do «Feito em» dela
  for (const m of (ix && ix.maint) || []) {
    if (!fromHere.has(m.cal) || m.repeating) continue;
    for (const d of m.history || []) {
      if (!inPeriod(d) || d < cutoff || d > day0 || alreadyCounted.has(`${m.cal}|${m.uid}|${d}`) || alreadyCounted.has(`${m.cal}|${foldText(m.summary)}|${d}`)) continue;
      doneElsewhere("manutencao", m.cal, m.uid, m.summary);
    }
  }

  // Os dias de antes das marcações, pelo histórico
  const outside = new Set(hiddenItems);
  let since = "";
  if (isYmd(startYmd) && startYmd < cutoff) {
    const eve = sumDays(cutoff, -1);
    const before = historyLog ? sumOfDays(historyLog, { de: startYmd, ate: endYmd < eve ? endYmd : eve, cal: calId, fora: outside }) : { e: 0, f: 0, d: { t: 0, a: 0, p: 0 }, desde: "" };
    labelText.de += before.e;
    labelText.feitos += before.f;
    med.de += before.d.t + before.d.a + before.d.p;
    med.feitos += before.d.t + before.d.a;
    const first = before.desde || cutoff;
    if (first > startYmd) since = first;
  }
  const noBrands = !!since && since > endYmd; // nenhum dia do período tem marcação nem histórico
  const mutedList = scopedCals.filter((c) => c.semResposta).map((c) => c.name || c.entity_id);
  const notesList = [
    noBrands ? "O CronologIA não tem as marcas das rotinas e dos remédios desse período." : since ? `Rotinas e remédios contam desde ${brOf(since)}: antes disso, o CronologIA não tem as marcas.` : "",
    mutedList.length ? `${mutedList.join(", ")}: ${mutedList.length === 1 ? "o calendário não respondeu e ficou de fora" : "os calendários não responderam e ficaram de fora"}.` : "",
  ].filter(Boolean);
  const allLists = isYmd(startYmd) && startYmd < cutoff && !(endYmd < cutoff) ? brOf(cutoff) : "";

  const appointments = [...compMap.values()]
    .map((c) => ({
      nome: c.nome,
      calendario: c.calendario,
      cor: c.cor,
      local: c.local,
      realizados: c.realizados,
      total: c.total,
      porVir: c.total - c.realizados,
      pct: pctOf(c.realizados, c.realizados),
      // uma vez: o dia e a hora; mais vezes: de quando a quando
      quando: c.total === 1 ? `${brOf(c.primeiro).slice(0, 5)} · ${c.hora}` : `de ${brOf(c.primeiro).slice(0, 5)} a ${brOf(c.ultimo).slice(0, 5)}`,
      primeiro: c.primeiro,
    }))
    .sort((a, b) => b.total - a.total || a.primeiro.localeCompare(b.primeiro) || a.nome.localeCompare(b.nome, "pt-BR"));

  // o que só vem mais para a frente no período fica no fim
  const medicines = [...medMap.values()]
    .map((m) => ({
      nome: m.nome,
      quem: m.quem,
      dose: m.dose,
      tomadas: m.feitos,
      previstas: m.de,
      porVir: m.porVir,
      pct: pctOf(m.feitos, m.de),
      horarios: [...m.horarios].sort(),
    }))
    .sort((a, b) => (a.pct ?? 101) - (b.pct ?? 101) || b.previstas - a.previstas || a.nome.localeCompare(b.nome, "pt-BR"));

  const routineList = [...labelMap.values()]
    .map((r) => ({
      nome: r.nome,
      tipo: r.tipo,
      quem: r.quem,
      feitas: r.feitos,
      previstas: r.de,
      porVir: r.porVir,
      pct: pctOf(r.feitos, r.de),
      comodos: [...r.comodos],
    }))
    .sort((a, b) => b.previstas - a.previstas || b.porVir - a.porVir || a.nome.localeCompare(b.nome, "pt-BR"));

  // Recompensas / pontos no período: o dia (na hora da casa) e quem, como o placar guarda (o addPoints do store.js: at, who)
  const pointsByPerson = new Map();
  const demeritsMap = new Map();
  let pointsTotal = 0;
  let demeritsTotal = 0;
  if (scoreOn && score && Array.isArray(score.entries)) {
    for (const e of score.entries) {
      if (!inPeriod(ymdOf(new Date(e.at)))) continue;
      const pts = Number(e.points) || 0;
      const who = e.who || "Sem nome";
      pointsByPerson.set(who, (pointsByPerson.get(who) || 0) + pts);
      pointsTotal += pts;
      if (pts < 0) {
        demeritsTotal += 1;
        const title = e.title || "Demérito";
        demeritsMap.set(title, (demeritsMap.get(title) || 0) + 1);
      }
    }
  }
  const pointList = [...pointsByPerson.entries()].map(([name, pts]) => ({ nome: name, pontos: pts })).sort((a, b) => b.pontos - a.pontos || a.nome.localeCompare(b.nome, "pt-BR"));
  const pointsSentence = sentenceOfPoints(pointList);
  const demeritEntries = [...demeritsMap.entries()].map(([name, times]) => ({ nome: name, vezes: times })).sort((a, b) => b.vezes - a.vezes).slice(0, 6);

  // os gráficos do histórico, com os dias do período acertados pelas marcações de agora (a rotina de ontem marcada hoje)
  let charts = {};
  if (historyLog) {
    const src = startYmd > cutoff ? startYmd : cutoff;
    const yesterday = sumDays(day0, -1);
    const h = matched(historyLog, daysSummary({ calendars: readSet, checks, desde: src, ate: endYmd < yesterday ? endYmd : yesterday, late, ferias: vacation, feriados: holidays, copias: [...backups], espera: waits }));
    charts = historyCharts(h, { inicio: startYmd, fim: endYmd, cal: calId, hoje: day0, fora: outside });
  }
  // FA-X09: a cor de cada pessoa, a mesma de Mais › Família
  const withColor = [...(charts.quemFaz ? charts.quemFaz.pessoas : []), ...pointList];
  const colors = nameColors([...new Set(withColor.map((p) => p.nome))], peopleList);
  for (const p of withColor) p.cor = colors.get(p.nome);

  return {
    periodo: { startYmd, endYmd, startBr: brOf(startYmd), endBr: brOf(endYmd), dias: days, semana: week, ate: isYmd(endYmd) ? untilWhen(endYmd, day0) : "", listas: allLists },
    notas: notesList,
    resumo: {
      total,
      mediaDia: Math.round((total / Math.max(1, days)) * 10) / 10,
      eventos: eventsTotal,
      eventosRealizados: heldEvents,
      eventosPorVir: eventsTotal - heldEvents,
      eventosPct: pctOf(heldEvents, heldEvents),
      rotinasTotal: labelText.de,
      rotinasFeitas: labelText.feitos,
      rotinasPorVir: labelText.porVir,
      rotinasPct: pctOf(labelText.feitos, labelText.de),
      remediosTotal: med.de,
      remediosTomados: med.feitos,
      remediosPorVir: med.porVir,
      remediosPct: pctOf(med.feitos, med.de),
      semMarcas: noBrands,
      pontosTotal: pointsTotal,
      demeritosTotal: demeritsTotal,
    },
    atrasadas: ix ? lateByRoom(ix, { cals: scopedCals.map((c) => c.entity_id), agora: now }) : null,
    remedios: medicines,
    rotinas: routineList,
    compromissos: appointments.slice(0, 120),
    compromissosTotal: eventsTotal,
    pontos: pointList,
    pontosFrase: pointsSentence,
    demeritos: demeritEntries,
    ...charts,
  };
}

/** Os cômodos de uma rotina ou manutenção do índice. A rotina que volta N dias depois não traz: valem os da descrição. */
export function roomsOfKind(x) {
  const k = parseKind(x.description) || {};
  return namesOf(x.rooms && x.rooms.length ? x.rooms : k.rooms, x.room || k.room);
}

/** As rotinas atrasadas (de ontem, de dias ou do período que já passou) e as manutenções vencidas. O dia da diarista também usa. */
export function homeLate(ix, current = Date.now()) {
  const now = new Date(current);
  return [
    ...(ix.routines || []).filter((r) => !r.done && (!!r.yesterday || r.late > 0 || (!!r.period && periodPassed(r.period, now)))),
    ...(ix.maint || []).filter((m) => m.state === "vencida"),
  ];
}

/**
 * Rotinas atrasadas por cômodo, no lugar do Por cômodo, que só contava. Do índice de agora (ix), dos calendários do relatório (cals): as rotinas
 * atrasadas (de ontem, de dias ou do período que já passou: o anel vermelho do Agora, o routineLate) e as manutenções vencidas, por cômodo (a de
 * dois cômodos conta nos dois; sem cômodo, no fim), com a frase que diz por onde começar. Nas férias, a casa descansa. null: nenhuma rotina ou
 * manutenção desses calendários tem cômodo (sem cômodos, o gráfico não aparece, como o Agrupar por Cômodo de Mais › Rotinas).
 */
export function lateByRoom(ix, { cals = null, agora: now = Date.now() } = {}) {
  const fromHere = (x) => (x.kind === "rotina" || x.kind === "manutencao") && (!cals || cals.includes(x.cal));
  if (!(ix.catalog || []).some((c) => fromHere(c) && namesOf(c.rooms, c.room).length)) return null;
  if (ix.away) return { frase: "Férias: as rotinas da casa estão paradas.", sinal: "neutro", comodos: [], total: 0 };
  const late = homeLate(ix, now).filter(fromHere);
  const by = new Map();
  for (const x of late) {
    const names = roomsOfKind(x);
    for (const name of names.length ? names : [""]) {
      if (!by.has(name)) by.set(name, { nome: name || "Sem cômodo", sem: !name, rotinas: 0, manutencoes: 0, total: 0 });
      const c = by.get(name);
      c[x.kind === "manutencao" ? "manutencoes" : "rotinas"] += 1;
      c.total += 1;
    }
  }
  const rooms = [...by.values()].sort((a, b) => a.sem - b.sem || b.total - a.total || a.nome.localeCompare(b.nome, "pt-BR")).slice(0, 8);
  const n = late.length;
  const lateOnes = (k) => `${k} ${k === 1 ? "atrasada" : "atrasadas"}`;
  const top = rooms[0];
  let sentence;
  if (!n) sentence = { frase: "Nenhuma rotina ou manutenção atrasada.", sinal: "bom" };
  else if (top.sem) sentence = { frase: `${lateOnes(n)}, nenhuma com cômodo: veja no Agora.`, sinal: "ruim" };
  else sentence = { frase: `${top.nome}: ${top.total === n ? lateOnes(n) : `${top.total} de ${lateOnes(n)}`}. Comece por lá, no Agora.`, sinal: "ruim" };
  return { ...sentence, comodos: rooms, total: n };
}

/** A frase dos Pontos por pessoa: quem está na frente, a disputa apertada, ou quem ficou negativo. */
export function sentenceOfPoints(pointList) {
  if (!pointList.length) return { frase: "Ninguém fez pontos no período.", sinal: "neutro" };
  const neg = pointList.filter((p) => p.pontos < 0);
  if (neg.length) return { frase: `${neg[0].nome} ficou negativo (${thousands(neg[0].pontos)}): os deméritos pesaram mais que o feito.`, sinal: "ruim" };
  if (pointList.length === 1) return { frase: `Só ${pointList[0].nome} fez pontos: ${thousands(pointList[0].pontos)}.`, sinal: "neutro" };
  const [a, b] = pointList;
  if (a.pontos - b.pontos <= Math.max(5, Math.round(a.pontos * 0.1))) return { frase: `Disputa apertada: ${a.nome} com ${thousands(a.pontos)} e ${b.nome} com ${thousands(b.pontos)}.`, sinal: "bom" };
  return { frase: `${a.nome} está na frente, com ${thousands(a.pontos)} pontos; ${b.nome} tem ${thousands(b.pontos)}.`, sinal: "neutro" };
}

/** O dia e a hora em que o PDF saiu: «26/12/2026 às 15:04». */
export const whenLeft = (now) => `${brOf(ymdOf(now))} às ${pad(now.getHours())}:${pad(now.getMinutes())}`;

/** O cabeçalho dos PDFs daqui (o Relatório e, 1.236.0, a folha do médico): 74 de altura, e o texto começa 90 abaixo do y. */
export function pdfHeader(pdf, { M, W, y, cor: color, titulo: title, meta }) {
  // O cabeçalho dos apps (o do ResolvIA): a faixa na cor do app, Cronolog**IA** · agenda da família, o título e, embaixo, o período, a contagem e
  // quando
  pdf.rect(M, y, W, 74, { fill: "#F7F8FA", stroke: "#E2E6EC", width: 0.8, r: 10 });
  pdf.rect(M, y, 6, 74, { fill: color, r: 3 });
  // O ícone do app no alto, como no ResolvIA
  const u = 44 / 32;
  const P = (px, py) => [M + 16 + px * u, y + 15 + py * u];
  pdf.path([P(8, 6), P(24, 6), P(29, 11), P(29, 23.5), P(22.5, 30), P(8, 30), P(3, 25), P(3, 11)], { fill: color, close: true });
  pdf.path([P(22.5, 30), P(22.5, 25.4), P(24.4, 23.5), P(29, 23.5)], { fill: "#a9b0ba", close: true });
  for (const py of [15.2, 19.8, 24.4]) for (const px of [6.6, 11.6, 16.6, 21.6]) if (py < 24 || px < 20) pdf.rect(...P(px, py), 3.6 * u, 3.2 * u, { fill: px === 16.6 && py === 19.8 ? "#10262b" : "#ffffff" });
  for (const px of [11, 21]) pdf.line(...P(px, 2.8), ...P(px, 9.2), { color: "#151922", width: 2.2 * u, cap: 1 });
  const tx0 = M + 72;
  const wm = textWidth("Cronolog", 12, true);
  pdf.begin("P");
  pdf.text(tx0, y + 18, "Cronolog", { size: 12, bold: true, color: "#151922" });
  pdf.text(tx0 + wm, y + 18, "IA", { size: 12, bold: true, color: color });
  pdf.text(tx0 + wm + textWidth("IA", 12, true), y + 18, "  ·  agenda da família", { size: 9.5, color: "#667085" });
  pdf.end();
  pdf.text(tx0, y + 42, cleanTxt(title), { size: 19, bold: true, color: "#151922", tag: "H1" });
  pdf.text(tx0, y + 60, cleanTxt(meta.join(" · ")), { size: 9.5, color: "#667085" });
}

/** O pé de cada página dos PDFs daqui. */
export function pdfFooter(pdf, { M, W, cor: color }) {
  // No pé de cada página, a marca CorrerIA Code como no Sobre (o raio no quadrado inclinado na cor do app, Correr**IA** Code, DESENVOLVIMENTO DE
  // SOFTWARES), no meio, e o número da página à direita, com mais de uma; o mesmo pé do ResolvIA
  const totalPags = pdf.pages.length;
  const what = "DESENVOLVIMENTO DE SOFTWARES";
  const nomeW = textWidth("CorrerIA Code", 10.5, true);
  const blockW = 16 + 8 + Math.max(nomeW, textWidth(what, 6, true, 0.9));
  pdf.pages.forEach((pg, idx) => {
    pdf.ops = pg;
    pdf.begin(null); // o pé é enfeite: o leitor de tela pula
    const fy = pdf.H - 34;
    pdf.line(M, fy - 16, M + W, fy - 16, { color: "#E2E6EC", width: 0.6 });
    const bx = pdf.W / 2 - blockW / 2;
    pdf.path(tiltedSquare(bx + 8, fy + 1, 16, 4, -8), { fill: color, close: true });
    const ang = (-8 * Math.PI) / 180;
    pdf.path(
      RADIUS.map(([zx, zy]) => [(zx - 12) * 0.46, (zy - 12) * 0.46]).map(([zx, zy]) => [bx + 8 + zx * Math.cos(ang) - zy * Math.sin(ang), fy + 1 + zx * Math.sin(ang) + zy * Math.cos(ang)]),
      { fill: "#1a1210", close: true },
    );
    const tx = bx + 24;
    pdf.text(tx, fy, "Correr", { size: 10.5, bold: true, color: "#151922" });
    pdf.text(tx + textWidth("Correr", 10.5, true), fy, "IA", { size: 10.5, bold: true, color: color });
    pdf.text(tx + textWidth("CorrerIA", 10.5, true), fy, " Code", { size: 10.5, bold: true, color: "#151922" });
    pdf.text(tx, fy + 9, what, { size: 6, bold: true, color: "#667085", spacing: 0.9 });
    if (totalPags > 1) pdf.text(M + W, fy + 4, `página ${idx + 1} de ${totalPags}`, { size: 8, color: "#667085", align: "right" });
    pdf.end();
  });
}

/**
 * Gera o PDF A4 do relatório do CronologIA (zero dependências, usando pdf.js). cartoes: os ids dos que aparecem, na ordem da Ordem dos cartões da
 * tela (cartoesDoRelatorio).
 */
export function cronologiaReportPdf(rep, { periodLabel = "", calLabel = "", accent = "#62B5FF", now = new Date(), cartoes: cardList = reportCards() } = {}) {
  const color = okHex(accent, "#62B5FF");
  const pdf = new Pdf({ title: "Relatório CronologIA", producer: "CronologIA" });
  const M = 42;
  const W = 595.28 - 2 * M;
  const BOTTOM = 780; // O pé de cada página com a marca CorrerIA Code
  let y = M;

  const newPage = () => {
    pdf.addPage();
    y = M;
    pdf.artifact(() => pdf.text(M, y + 10, "Relatório · CronologIA", { size: 9, color: "#667085" }));
    y += 26;
  };
  const fits = (h) => {
    if (y + h > BOTTOM) newPage();
  };

  const meta = [periodLabel || `${rep.periodo.startBr} a ${rep.periodo.endBr}`, calLabel, oneMany(rep.resumo.total, "registro", "registros"), whenLeft(now)].filter(Boolean);
  pdfHeader(pdf, { M, W, y, cor: color, titulo: "Relatório", meta });
  y += 90;

  const r = rep.resumo;
  const light = mixWhite(color, 0.16);
  const note = (text) => {
    const rows = wrap(cleanTxt(text), W, 9.5, false);
    fits(rows.length * 13 + 7);
    pdf.tag("P", () => rows.forEach((l, i) => pdf.text(M, y + 4 + i * 13, l, { size: 9.5, color: "#667085" })));
    y += rows.length * 13 + 7;
  };
  // o que vale para o período inteiro: o calendário que não respondeu, desde quando conta e que não há nada nele
  const notesList = () => {
    (rep.notas || []).forEach(note);
    if (r.total) return;
    fits(22);
    pdf.text(M, y + 4, "Nada registrado nesse período.", { size: 10, color: "#667085" });
    y += 22;
  };

  // corpo: a altura do que vem logo depois da frase (uma linha ou o gráfico): o título nunca fica sozinho no pé da página
  const section = (title, ic, body = 25) => {
    fits(72 + body);
    y += 4;
    pdf.iconBox(M, y, 18, IC[ic], { color: color, fill: light });
    pdf.text(M + 25, y + 13, cleanTxt(title), { size: 12.5, bold: true, color: "#151922", tag: "H2" });
    pdf.line(M, y + 23, M + W, y + 23, { color: "#E2E6EC", width: 0.7 });
    y += 33;
  };

  // As barras de uma lista ({nome, sub, total, valor, cor}; o sub em cinza depois do nome): as pessoas, cada uma na cor dela, e as Rotinas atrasadas
  // por cômodo
  const bars = (itemList) => {
    const mx = Math.max(1, ...itemList.map((x) => x.total));
    pdf.begin("L");
    for (const item of itemList) {
      fits(24);
      pdf.begin("LI").begin("LBody");
      pdf.text(M, y + 9, cleanTxt(item.nome), { size: 9.5, bold: true, color: "#151922" });
      if (item.sub) pdf.text(M + textWidth(cleanTxt(item.nome), 9.5, true) + 8, y + 9, cleanTxt(item.sub), { size: 8.5, color: "#667085" });
      pdf.text(M + W, y + 9, item.valor || String(item.total), { size: 9.5, bold: true, color: "#151922", align: "right" });
      pdf.rect(M, y + 13, W, 5, { fill: "#EEF1F6", r: 2.5 });
      if (item.total) pdf.rect(M, y + 13, Math.max(4, Math.round((item.total / mx) * W)), 5, { fill: item.cor, r: 2.5 });
      pdf.end().end();
      y += 24;
    }
    pdf.end();
  };

  // A frase de cada gráfico (o ponto na cor do sinal), e os três do histórico, iguais aos da tela
  const SIGNAL_COLOR = { bom: "#2E9D6F", ruim: "#E5484D", neutro: "#98A2B3" };
  const sentence = (x) => {
    if (!x || !x.frase) return;
    const rows = wrap(cleanTxt(x.frase), W - 14, 9.5, false);
    fits(rows.length * 13 + 6);
    pdf.rect(M, y + 3, 7, 7, { fill: SIGNAL_COLOR[x.sinal] || SIGNAL_COLOR.neutro, r: 3.5 });
    pdf.tag("P", () => rows.forEach((l, i) => pdf.text(M + 14, y + 10 + i * 13, l, { size: 9.5, color: "#151922" })));
    y += rows.length * 13 + 8;
  };
  const manualLabel = (x) => [x.rotinas ? `${x.rotinas} ${x.rotinas === 1 ? "rotina" : "rotinas"}` : "", x.manutencoes ? `${x.manutencoes} ${x.manutencoes === 1 ? "manutenção" : "manutenções"}` : ""].filter(Boolean).join(" · ");
  // uma linha das três listas: o nome e a conta (até agora; o que falta do período vai embaixo, com os detalhes)
  const rowOf = (name, details, account, accountColor = "#151922") => {
    fits(26);
    const short = wrap(cleanTxt(name), W - textWidth(account, 9, true) - 12, 9.5, true)[0];
    pdf.begin("LI").begin("LBody");
    pdf.text(M, y + 9, short, { size: 9.5, bold: true, color: "#151922" });
    pdf.text(M + W, y + 9, account, { size: 9, bold: true, color: accountColor, align: "right" });
    const sub = details.filter(Boolean).join(" · ");
    if (sub) pdf.text(M, y + 19, wrap(cleanTxt(sub), W, 8, false)[0], { size: 8, color: "#667085" });
    pdf.end().end();
    y += sub ? 25 : 16;
  };
  const { ate: until, listas: allLists } = rep.periodo;
  const sinceWhen = () => {
    if (!allLists) return;
    pdf.text(M, y + 4, `Desde ${allLists}.`, { size: 8.5, color: "#667085" });
    y += 14;
  };

  // Cada cartão da tela, com o id dela; false: não há o que mostrar no período
  const card = {
    // os mesmos quatro da tela (summaryCards), com a conta e o que falta do período em duas linhas; o primeiro do PDF, sem título
    resumo() {
      if (cardList[0] !== "resumo") section("Resumo", "chart-column", 92);
      const kw = (W - 24) / 4;
      summaryCards(r, rep.periodo).forEach((c, i) => {
        const x = M + i * (kw + 8);
        pdf.rect(x, y, kw, 76, { fill: "#FFFFFF", stroke: "#E2E6EC", width: 0.7, r: 8 });
        pdf.iconBox(x + 10, y + 9, 17, IC[c.ic], { color: color, fill: light });
        pdf.begin("P");
        pdf.text(x + 33, y + 21, c.nome, { size: 8.5, color: "#667085" });
        pdf.text(x + 10, y + 46, c.valor, { size: 16, bold: true, color: "#151922" });
        c.linhas.forEach((l, k) => pdf.text(x + 10, y + 58 + k * 10, cleanTxt(l), { size: 8, color: "#667085" }));
        pdf.end();
      });
      y += 92;
      notesList();
      return true;
    },
    quem() {
      if (!rep.quemFaz) return false;
      const q = rep.quemFaz;
      section("Quem faz o quê", "users");
      sentence(q);
      if (!q.ainda && q.pessoas.length) {
        bars(q.pessoas.map((p) => ({ nome: p.nome, sub: manualLabel(p), total: p.total, valor: p.pct != null ? `${p.total} (${p.pct}%)` : "", cor: PALETTE_HEX[p.cor] })));
        if (q.serie.length > 1) {
          fits(96);
          const total = (b) => Object.values(b.valores).reduce((s, n) => s + n, 0);
          const mxc = Math.max(1, ...q.serie.map(total));
          const cw = W / q.serie.length;
          const H = 64;
          pdf.begin("Figure", { alt: `Quem fez, ao longo do período: ${q.serie.map((b) => `${b.rotulo}, ${q.pessoas.filter((p) => b.valores[p.nome]).map((p) => `${p.nome} ${b.valores[p.nome]}`).join(" e ") || "nada"}`).join("; ")}` });
          q.serie.forEach((b, i) => {
            const x = M + i * cw + cw * 0.2;
            let base = y + 12 + H;
            for (const p of q.pessoas) {
              const v = b.valores[p.nome] || 0;
              if (!v) continue;
              const hh = (v / mxc) * H;
              pdf.rect(x, base - hh, cw * 0.6, hh, { fill: PALETTE_HEX[p.cor] });
              base -= hh;
            }
            if (total(b)) pdf.text(x + cw * 0.3, base - 3, String(total(b)), { size: 7.5, bold: true, color: "#151922", align: "center" });
            pdf.text(x + cw * 0.3, y + 12 + H + 11, b.rotulo, { size: 7, color: "#667085", align: "center" });
          });
          pdf.end();
          y += H + 30;
        }
      }
      y += 6;
      return true;
    },
    doses() {
      if (!rep.doses || !(rep.doses.total || rep.doses.ainda)) return false;
      const d = rep.doses;
      section("Doses de remédio", "pill", d.ainda ? 0 : 172);
      sentence(d);
      if (!d.ainda) {
        // Os dias da semana à esquerda (na ordem da opção Semana), as datas em cima, um traço na esquecida e, embaixo, que dias foram
        const weekList = doseWeeks(d.dias, rep.periodo.semana);
        const x0 = M + 12;
        const side = Math.min(14, (W - 12 - (weekList.length - 1) * 2) / weekList.length);
        const step = side + 2;
        fits(7 * step + 60);
        const COLOR = { ok: "#4ED3A6", atraso: "#FFA23E", esquecida: "#FF5A4F", nada: "#EEF1F6", sem: "#F7F8FA" };
        const square = (x, yy, s, est) => {
          pdf.rect(x, yy, s, s, { fill: COLOR[est], r: 2 });
          if (est === "esquecida") pdf.line(x + s * 0.22, yy + s / 2, x + s * 0.78, yy + s / 2, { color: "#FFFFFF", width: s * 0.16 });
        };
        const ofDay = (est) => d.dias.filter((c) => dayState(c) === est).length;
        pdf.begin("Figure", { alt: `Um quadrado por dia: ${oneMany(ofDay("ok"), "dia", "dias")} no horário, ${ofDay("atraso")} com atraso e ${ofDay("esquecida")} com dose esquecida` });
        topDates(weekList).forEach((t, i) => {
          if (t) pdf.text(i ? x0 + i * step + side : x0, y + 6, t, { size: 7.5, color: "#667085", align: i ? "right" : "left" });
        });
        y += 11;
        weekLetters(rep.periodo.semana).forEach((l, i) => pdf.text(M + 4, y + i * step + side / 2 + 2.4, l, { size: Math.min(7, side), color: "#667085", align: "center" }));
        weekList.forEach((s, i) => s.forEach((c, k) => c && square(x0 + i * step, y + k * step, side, dayState(c))));
        pdf.end();
        y += 7 * step + 8;
        let lx = M;
        for (const [k, t] of [["ok", "No horário"], ["atraso", "Com atraso"], ["esquecida", "Esquecida"]]) {
          square(lx, y, 8, k);
          pdf.text(lx + 12, y + 7, t, { size: 8.5, color: "#667085" });
          lx += 12 + textWidth(t, 8.5, false) + 16;
        }
        y += 18;
        const whichOnes = forgottenDays(d.dias);
        if (whichOnes) for (const l of wrap(whichOnes, W, 9, false)) {
          fits(13);
          pdf.text(M, y + 6, l, { size: 9, color: "#667085" });
          y += 13;
        }
      }
      y += 6;
      return true;
    },
    mensal() {
      if (!rep.mensal) return false;
      const m = rep.mensal;
      section("Feito × esperado por mês", "chart-column", m.ainda ? 0 : 110);
      sentence(m);
      if (!m.ainda && m.meses.length) {
        fits(110);
        const cw = W / m.meses.length;
        const H = 64;
        const part = (name, pct) => (pct == null ? "" : `${name} ${pct}%`);
        pdf.begin("Figure", { alt: `Por mês: ${m.meses.map((x) => `${x.rotulo}, ${[part("feito", x.pct), part("remédios", x.dosesPct)].filter(Boolean).join(" e ") || "nada esperado"}`).join("; ")}` });
        m.meses.forEach((x, i) => {
          const x0 = M + i * cw + cw * 0.18;
          const bw = cw * 0.3;
          pdf.rect(x0, y + 14, bw, H, { fill: "#EEF1F6", r: 2 });
          pdf.rect(x0 + bw + 2, y + 14, bw, H, { fill: "#EEF1F6", r: 2 });
          if (x.pct) pdf.rect(x0, y + 14 + H - (x.pct / 100) * H, bw, (x.pct / 100) * H, { fill: color, r: 2 });
          if (x.dosesPct) pdf.rect(x0 + bw + 2, y + 14 + H - (x.dosesPct / 100) * H, bw, (x.dosesPct / 100) * H, { fill: "#4ED3A6", r: 2 });
          pdf.text(x0 + bw + 1, y + 9, x.pct == null ? "-" : `${x.pct}%`, { size: 7.5, bold: true, color: "#151922", align: "center" });
          pdf.text(x0 + bw + 1, y + 14 + H + 11, x.rotulo, { size: 7.5, color: "#667085", align: "center" });
        });
        pdf.end();
        y += H + 32;
        let lx = M;
        for (const [c, t] of [[color, "Rotinas e manutenções"], ["#4ED3A6", "Remédios tomados"]]) {
          pdf.rect(lx, y, 8, 8, { fill: c, r: 2 });
          pdf.text(lx + 12, y + 7, t, { size: 8.5, color: "#667085" });
          lx += 12 + textWidth(t, 8.5, false) + 16;
        }
        y += 18;
      }
      y += 6;
      return true;
    },
    pontos() {
      if (!rep.pontos.length) return false;
      section("Pontos por pessoa", "trophy");
      sentence(rep.pontosFrase);
      bars(rep.pontos.map((p) => ({ nome: p.nome, total: Math.max(0, p.pontos), valor: `${thousands(p.pontos)} ${Math.abs(p.pontos) === 1 ? "ponto" : "pontos"}`, cor: PALETTE_HEX[p.cor] })));
      y += 6;
      return true;
    },
    // Rotinas atrasadas por cômodo, no lugar do Por tipo (só contava): a frase e as barras em vermelho, iguais à tela
    atrasadas() {
      if (!rep.atrasadas) return false;
      section("Rotinas atrasadas por cômodo", "door-open");
      sentence(rep.atrasadas);
      bars(rep.atrasadas.comodos.map((c) => ({ nome: c.nome, sub: manualLabel(c), total: c.total, cor: "#E5484D" })));
      y += 6;
      return true;
    },
    eventos() {
      if (!rep.compromissos.length) return false;
      // Como as rotinas, quantas vezes já aconteceu
      section("Compromissos", "calendar-days");
      pdf.begin("L");
      for (const c of rep.compromissos) rowOf(c.nome, [c.calendario, c.quando, c.local, restOf(c.realizados, c.porVir, until)], accountOf(c.realizados, c.realizados, c.pct, c.porVir, "realizados"), c.pct == null ? "#667085" : "#151922");
      pdf.end();
      y += 6;
      return true;
    },
    rotinas() {
      if (!rep.rotinas.length) return false;
      section("Rotinas e manutenções", "repeat");
      sinceWhen();
      pdf.begin("L");
      for (const rt of rep.rotinas.slice(0, 30)) rowOf(rt.nome, [rt.tipo === "manutencao" ? "Manutenção" : "Rotina", rt.quem, rt.comodos.join(", "), restOf(rt.previstas, rt.porVir, until)], accountOf(rt.feitas, rt.previstas, rt.pct, rt.porVir), rt.pct == null ? "#667085" : "#151922");
      pdf.end();
      y += 6;
      return true;
    },
    remedios() {
      if (!rep.remedios.length) return false;
      section("Remédios", "pill");
      sinceWhen();
      pdf.begin("L");
      for (const m of rep.remedios) rowOf(m.nome, [m.quem, m.dose, m.horarios.join(", "), restOf(m.previstas, m.porVir, until)], accountOf(m.tomadas, m.previstas, m.pct, m.porVir, "tomadas"), m.pct == null ? "#667085" : m.pct >= 80 ? "#2E7D32" : "#C62828");
      pdf.end();
      y += 6;
      return true;
    },
  };
  if (!cardList.includes("resumo")) notesList();
  if (!cardList.filter((id) => card[id]()).length && r.total) note(NO_CARDS);

  pdfFooter(pdf, { M, W, cor: color });
  return pdf.build();
}
