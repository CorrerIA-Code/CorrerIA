// A folha do médico (Rotinas › Remédios › Levar para o médico): de uma pessoa, os remédios em uso com a dose e os horários, quanto tomou no período
// e, à parte, os que parou. A conta é a do Relatório (reports/report.js). Dado de saúde: só sai pela tela, na mão de quem pede; não é ferramenta
// do CorrerIA.
import { Pdf, wrap, textWidth } from "../shared/pdf.js";
import { foldText, occurrenceKey, parseKind, ymdOf } from "../services/kinds.js";
import { msFrom } from "../data/series.js";
import { WHICH_ONES, KINDS, ofPeriod, chart, text } from "../services/measure-rules.js";
import { IC, pdfHeader, pdfFooter, whenLeft, cronologiaReportData, mixWhite } from "./report.js";

export const SHEET_DAYS = 365; // até onde a janela procura quem toma remédio, e o que cada um começou
export const MAX_SHEET_DAYS = 3650;
const DAY = 86400000;
const NOTE_ROWS = 40; // as observações de um remédio: cabem numa página
const pad = (n) => String(n).padStart(2, "0");
const br = (ymd) => `${ymd.slice(8, 10)}/${ymd.slice(5, 7)}/${ymd.slice(0, 4)}`;
const cleaned = (s) => String(s || "").replace(/(?![©®™])\p{Extended_Pictographic}|[\u{FE0F}\u{200D}]/gu, "").replace(/\s+/g, " ").trim();
const keyOf = (name, dose) => `${foldText(name)}|${foldText(dose)}`;
const timeOf = (o) => {
  const d = new Date(o.start);
  return o.allDay ? "" : `${pad(d.getHours())}:${pad(d.getMinutes())}`;
};

/** Quem toma: a pessoa do remédio ou, sem ela, o nome do calendário (como no Relatório). */
const whoseIs = (o, nameOfCal) => o.k.who || nameOfCal(o.cal);

/** As doses de um calendário lido: a ocorrência como a do home.occurrences(). */
export const dosesOf = (cal, events) =>
  events.flatMap((raw) => {
    const k = parseKind(raw.description);
    return k && k.kind === "remedio" ? [{ cal, raw, k, key: occurrenceKey(cal, raw), start: msFrom(raw.start), allDay: /^\d{4}-\d{2}-\d{2}$/.test(raw.start) }] : [];
  });

/** As pessoas (e os pets) que têm remédio no calendário ou medida anotada: [{nome, itens}]; itens: os "cal|uid" dos remédios, a chave dos Anexos. */
export function sheetPeople({ ocorrencias: instances, nomeDoCal: nameOfCal, medidas: measurements = {} }) {
  const by = new Map();
  for (const o of instances) {
    const name = whoseIs(o, nameOfCal);
    const p = by.get(foldText(name)) || { nome: name, itens: new Set() };
    by.set(foldText(name), p);
    p.itens.add(`${o.cal}|${o.raw.uid || o.raw.summary}`);
  }
  for (const name of Object.keys(measurements)) if (!by.has(foldText(name))) by.set(foldText(name), { nome: name, itens: new Set() });
  return [...by.values()].map((p) => ({ nome: p.nome, itens: [...p.itens] })).sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
}

/** O dia em que começou; "" quando o primeiro que o app leu pode não ser o primeiro (o começo ficou antes da janela lida). */
function started(starts, readData) {
  const gap = Math.max(...starts.slice(1).map((s, i) => s - starts[i]), 0);
  return starts.length > 1 && starts[0] - readData > gap + DAY ? ymdOf(new Date(starts[0])) : "";
}

/** Os remédios de uma pessoa que começaram na janela lida, para o gráfico das medidas: [{nome, desde}]. */
export function beginnings({ ocorrencias: instances, nomeDoCal: nameOfCal, quem: who, lido: readData, hoje: today = ymdOf(new Date()) }) {
  const by = new Map();
  for (const o of instances) {
    if (foldText(whoseIs(o, nameOfCal)) !== foldText(who)) continue;
    const c = keyOf(o.raw.summary, o.k.dose);
    const m = by.get(c) || { nome: cleaned([o.raw.summary, o.k.dose].filter(Boolean).join(" ")), starts: [] };
    by.set(c, m);
    m.starts.push(o.start);
  }
  return [...by.values()].map((m) => ({ nome: m.nome, desde: started(m.starts.sort((a, b) => a - b), readData) })).filter((m) => m.desde && m.desde <= today);
}

/**
 * Os dados da folha: ocorrencias, as do dosesOf, de lido (ms) em diante; dias, até MAX_SHEET_DAYS; marcasDesde, o primeiro dia com todas as marcas guardadas; repete(rrule), a repetição em
 * palavras. O mesmo nome com outra dose é outra linha: a de antes fica nos que parou.
 */
export function sheetData({ ocorrencias: instances, checks, nomeDoCal: nameOfCal, quem: who, dias: days = 30, late = 30, agora: now = Date.now(), lido: readData = now - SHEET_DAYS * DAY, repete: repeats = () => "", fora: outside = [], medidas: measurements = [], marcasDesde: marksSince = "" }) {
  const n = Math.min(MAX_SHEET_DAYS, Math.max(1, Math.round(Number(days)) || 30));
  const today = ymdOf(new Date(now));
  const src = ymdOf(new Date(new Date(now).setDate(new Date(now).getDate() - n + 1)));
  const its = [...instances].filter((o) => foldText(whoseIs(o, nameOfCal)) === foldText(who));
  const cals = new Map();
  for (const o of its) {
    if (!cals.has(o.cal)) cals.set(o.cal, []);
    cals.get(o.cal).push(o.raw);
  }
  const rep = cronologiaReportData({ calendars: [...cals].map(([id, events]) => ({ entity_id: id, name: nameOfCal(id), events })), checks, startYmd: src < marksSince ? marksSince : src, endYmd: today, agora: now, late, marcasDesde: marksSince });
  const account = new Map();
  for (const m of rep.remedios) {
    const x = account.get(keyOf(m.nome, m.dose)) || { tomadas: 0, previstas: 0 };
    account.set(keyOf(m.nome, m.dose), { tomadas: x.tomadas + m.tomadas, previstas: x.previstas + m.previstas });
  }

  const uses = new Map();
  for (const o of its.sort((a, b) => a.start - b.start)) {
    const c = keyOf(o.raw.summary, o.k.dose);
    const m = uses.get(c) || { nome: cleaned(o.raw.summary) || "Remédio", dose: cleaned(o.k.dose), horarios: new Set(), repete: new Set(), notas: "", starts: [], vem: false };
    uses.set(c, m);
    m.starts.push(o.start);
    // o de hoje em diante diz como toma agora
    if (ymdOf(new Date(o.start)) < today) continue;
    m.vem = true;
    if (timeOf(o)) m.horarios.add(timeOf(o));
    m.repete.add(repeats(o.raw.rrule));
    m.notas = cleaned(o.k.notes) || m.notas;
  }
  const row = ([c, m]) => {
    const x = account.get(c) || { tomadas: 0, previstas: 0 };
    return { nome: m.nome, dose: m.dose, horarios: [...m.horarios].sort(), repete: [...m.repete].filter(Boolean), notas: m.notas, desde: started(m.starts, readData), tomadas: x.tomadas, previstas: x.previstas, pct: x.previstas ? Math.round((x.tomadas / x.previstas) * 100) : null };
  };
  const byName = (a, b) => a.nome.localeCompare(b.nome, "pt-BR") || a.dose.localeCompare(b.dose, "pt-BR");
  return {
    quem: who, de: src, ate: today, dias: n, fora: outside, contaDesde: src < marksSince ? marksSince : "",
    medidas: WHICH_ONES.map((t) => ({ t, lista: ofPeriod(measurements, t, n, now) })).filter((m) => m.lista.length),
    comecos: beginnings({ ocorrencias: instances, nomeDoCal: nameOfCal, quem: who, lido: readData, hoje: today }),
    emUso: [...uses].filter(([, m]) => m.vem).map(row).sort(byName),
    parou: [...uses].filter(([c, m]) => !m.vem && (account.has(c) || m.starts.some((s) => ymdOf(new Date(s)) >= src))).map(row).sort(byName),
  };
}

export function pdfSheet(sheet, { accent = "#62B5FF", now = new Date() } = {}) {
  const color = /^#[0-9a-f]{6}$/i.test(accent) ? accent : "#62B5FF";
  const so = sheet.medidas.length > 0 && !sheet.emUso.length && !sheet.parou.length; // só medidas
  const title = so ? `Medidas de ${sheet.quem}` : sheet.medidas.length ? `Saúde de ${sheet.quem}` : `Remédios de ${sheet.quem}`;
  const pdf = new Pdf({ title: cleaned(title), producer: "CronologIA" });
  const M = 42;
  const W = 595.28 - 2 * M;
  let y = M;
  const fits = (h) => {
    if (y + h <= 780) return;
    pdf.addPage();
    pdf.artifact(() => pdf.text(M, M + 10, cleaned(title), { size: 9, color: "#667085" }));
    y = M + 26;
  };
  pdfHeader(pdf, { M, W, y, cor: color, titulo: title, meta: [`${br(sheet.de)} a ${br(sheet.ate)}`, whenLeft(now)] });
  y += 90;
  const section = (title, topEdge = 80, ic = IC.pill) => {
    fits(topEdge);
    y += 4;
    pdf.iconBox(M, y, 18, ic, { color: color, fill: mixWhite(color, 0.16) });
    pdf.text(M + 25, y + 13, title, { size: 12.5, bold: true, color: "#151922", tag: "H2" });
    pdf.line(M, y + 23, M + W, y + 23, { color: "#E2E6EC", width: 0.7 });
    y += 35;
  };
  const medicine = (m) => {
    const doses = m.previstas ? `${m.tomadas} de ${m.previstas} doses (${m.pct}%)` : "";
    const names = wrap(cleaned([m.nome, m.dose].filter(Boolean).join(" · ")), W - textWidth(doses, 10, true) - 14, 11, true);
    const take = [m.horarios.join(", "), m.repete.join("; "), m.desde ? `${m.desde > sheet.ate ? "começa em" : "desde"} ${br(m.desde)}` : ""].filter(Boolean).join(" · ");
    const notes = m.notas ? wrap(m.notas, W, 9.5, false) : [];
    if (notes.length > NOTE_ROWS) notes.splice(NOTE_ROWS - 1, Infinity, "(O resto está no CronologIA.)");
    const low = [...wrap(cleaned(take), W, 9.5, false), ...notes];
    fits(names.length * 14 + low.length * 13 + 12);
    pdf.begin("L").begin("LI").begin("LBody");
    names.forEach((l, i) => pdf.text(M, y + 9 + i * 14, l, { size: 11, bold: true, color: "#151922" }));
    if (doses) pdf.text(M + W, y + 9, doses, { size: 10, bold: true, color: m.pct >= 80 ? "#2E7D32" : "#C62828", align: "right" });
    y += names.length * 14;
    low.forEach((l, i) => pdf.text(M, y + 9 + i * 13, l, { size: 9.5, color: "#475467" }));
    pdf.end().end().end();
    y += low.length * 13 + 12;
  };
  const empty = (text) => {
    pdf.text(M, y + 4, text, { size: 10, color: "#667085" });
    y += 24;
  };
  // o calendário que não respondeu: a folha diz o que falta nela
  if (sheet.fora.length) {
    const rows = wrap(cleaned(`Falta o que está em ${sheet.fora.join(", ")}: o calendário não respondeu.`), W, 10, true);
    pdf.tag("P", () => rows.forEach((l, i) => pdf.text(M, y + 6 + i * 13, l, { size: 10, bold: true, color: "#C2410C" })));
    y += rows.length * 13 + 8;
  }
  if (!so && sheet.contaDesde) {
    const rows = wrap(`As doses contam desde ${br(sheet.contaDesde)}: antes disso, o CronologIA não tem as marcas.`, W, 9.5, false);
    pdf.tag("P", () => rows.forEach((l, i) => pdf.text(M, y + 6 + i * 13, l, { size: 9.5, color: "#667085" })));
    y += rows.length * 13 + 8;
  }
  if (!so) {
    section("Em uso");
    if (sheet.emUso.length) sheet.emUso.forEach(medicine);
    else empty("Nenhum remédio em uso.");
  }
  if (sheet.parou.length) {
    section("Parou no período");
    sheet.parou.forEach(medicine);
  }
  if (!so) {
    fits(20);
    pdf.text(M, y + 8, "Doses tomadas: as marcadas no CronologIA no período.", { size: 8.5, color: "#667085" });
    y += 22;
  }
  // Cada medida com o gráfico (com duas ou mais) e os números, do mais novo para o mais antigo
  for (const { t, lista: itemList } of sheet.medidas) {
    const g = chart(itemList, sheet.comecos);
    section(`${KINDS[t].nome} (${KINDS[t].un})`, g ? 210 : 80, IC[KINDS[t].icone]);
    if (g) {
      const [x0, wid, topEdge] = [M + 34, W - 40, 92];
      // os números estão logo abaixo, um por um
      pdf.begin("Figure", { alt: `Gráfico: ${KINDS[t].nome}, ${itemList.length} medidas, de ${br(ymdOf(new Date(g.de)))} a ${br(ymdOf(new Date(g.ate)))}` });
      for (const e of g.escala) {
        pdf.line(x0, y + e.y * topEdge, x0 + wid, y + e.y * topEdge, { color: "#E2E6EC", width: 0.6 });
        pdf.text(x0 - 6, y + e.y * topEdge + 3, e.n, { size: 8.5, color: "#667085", align: "right" });
      }
      for (const m of g.marcas) pdf.line(x0 + m.x * wid, y - 3, x0 + m.x * wid, y + topEdge, { color: "#98A2B3", width: 1 });
      g.linhas.forEach((l) => {
        pdf.path(l.map((p) => [x0 + p.x * wid, y + p.y * topEdge]), { stroke: color, width: 1.6, round: true });
        for (const p of l) pdf.rect(x0 + p.x * wid - 1.8, y + p.y * topEdge - 1.8, 3.6, 3.6, { fill: color, r: 1.8 });
      });
      y += topEdge + 13;
      pdf.text(x0, y, br(ymdOf(new Date(g.de))), { size: 8.5, color: "#667085" });
      pdf.text(x0 + wid, y, br(ymdOf(new Date(g.ate))), { size: 8.5, color: "#667085", align: "right" });
      pdf.end();
      y += 14;
      for (const m of g.marcas) {
        fits(14);
        pdf.text(x0, y, cleaned(`Linha cinza em ${br(m.dia)}: começou ${m.nome}`).slice(0, 110), { size: 9, color: "#475467" });
        y += 13;
      }
      y += 6;
    }
    const cells = [...itemList].reverse().map((m) => {
      const d = new Date(m.em);
      return `${br(ymdOf(d))} ${pad(d.getHours())}:${pad(d.getMinutes())}   ${text(m)}`;
    });
    for (let i = 0; i < cells.length; i += 3) {
      fits(15);
      cells.slice(i, i + 3).forEach((c, j) => pdf.text(M + (j * W) / 3, y + 6, c, { size: 9.5, color: "#151922" }));
      y += 15;
    }
    y += 8;
  }
  pdfFooter(pdf, { M, W, cor: color });
  return pdf.build();
}
