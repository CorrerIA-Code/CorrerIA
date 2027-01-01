// O que a casa fez num ano, para a página do CorrerIA. Sai do contador de cada mês do histórico (data/history.js: 36 meses), sem os calendários
// ocultos. O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n}, mais: [frase]}.
import { ofCalendar, stoppedAt, sumDays, wholeNames } from "../data/history.js";
import { thousands } from "./kinds.js";
import { oneMany } from "../reports/report-texts.js";
import { toIsoDay } from "../shared/dates.js";

const NO_NAME = new Set(["Todos", "Sem nome"]);

/** h: o Historico.ler(); fora: os calendários ocultos (Set). */
export function homeYear({ h, fora: outside = null, ano: year, now = new Date(), parado: silent = "" }) {
  const today = toIsoDay(now);
  const src = `${year}-01-01`;
  const ofYear = Object.keys((h && h.meses) || {}).filter((m) => m.slice(0, 4) === String(year)).sort();
  // antes do primeiro mês guardado não há nada; o desde dos dias só serve no mês em que o histórico começou
  const first = Object.keys((h && h.meses) || {}).sort()[0] || "";
  const start = !first ? today : h.desde && h.desde.slice(0, 7) === first ? h.desde : `${first}-01`;
  const months = {};
  const whole = wholeNames(h || {});
  const peopleList = {};
  const t = { e: 0, f: 0, doses: 0, noHorario: 0 };
  for (const m of ofYear) {
    const r = ofCalendar(h.meses[m], "", outside);
    t.e += r.e;
    t.f += r.f;
    t.doses += r.d.t + r.d.a + r.d.p;
    t.noHorario += r.d.t;
    if (r.f) months[m] = r.f;
    for (const [n, x] of Object.entries(r.pes)) if (!NO_NAME.has(n) && x.r + x.m) peopleList[whole(n)] = (peopleList[whole(n)] || 0) + x.r + x.m;
  }
  const more = [];
  if (t.e) more.push(`A casa fez ${Math.round((t.f / t.e) * 100)}% das rotinas e manutenções que esperava.`);
  if (t.doses) more.push(`${thousands(t.noHorario)} de ${oneMany(t.doses, "dose", "doses")} de remédio no horário.`);
  const asked = today.slice(0, 4) === String(year) ? sumDays(today, -1) : `${year}-12-31`;
  const stop = stoppedAt(h || {}, silent, asked, today);
  if (stop) more.push(stop);
  return {
    app: "cronologia",
    ano: year,
    desde: start > src ? start : src,
    ate: today.slice(0, 4) === String(year) ? today : `${year}-12-31`,
    feito: { n: t.f, um: "rotina feita", muitos: "rotinas feitas" },
    pessoas: peopleList,
    meses: months,
    mais: more,
  };
}
