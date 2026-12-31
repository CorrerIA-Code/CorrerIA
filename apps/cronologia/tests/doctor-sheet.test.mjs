// A folha do médico (reports/doctor-sheet.js): quem tem remédio, os em uso, as doses tomadas, o que parou e o PDF. Tudo inventado.
import { at, isoLocal, ymd } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { buildDescription, occurrenceKey } from "../rootfs/app/services/kinds.js";
import { repeatText } from "../rootfs/app/ai/tool-values.js";
import { MAX_SHEET_DAYS, dosesOf, sheetPeople, sheetData, pdfSheet } from "../rootfs/app/reports/doctor-sheet.js";
import { problems } from "./_pdf.mjs";

const NOW = at(2026, 11, 20, 14, 0).getTime(); // sexta
const HOME = "calendar.casa";
const DAVI = "calendar.davi";
const nameOfCal = (c) => ({ [HOME]: "Casa", [DAVI]: "Davi" })[c];
const day = (n) => new Date(new Date(NOW).setDate(20 + n));
/** Um remédio por dia, de n1 a n2 dias contados de hoje. */
const series = (uid, summary, meta, h, n1, n2, extra = {}) => {
  const out = [];
  for (let n = n1; n <= n2; n++) {
    const d = day(n);
    const s = new Date(d.getFullYear(), d.getMonth(), d.getDate(), h);
    out.push({ uid, summary, description: buildDescription({ kind: "remedio", alert: true, ...meta }), start: isoLocal(s), end: isoLocal(new Date(+s + 900000)), rrule: "FREQ=DAILY", recurrence_id: `${uid}-${ymd(s)}`, ...extra });
  }
  return out;
};
const WAS_READ = +day(-121);
const home = () => {
  const davi = [
    ...series("los8", "Lecitina 💊", { dose: "50 mg", who: "Davi", notes: "Em jejum" }, 8, -121, 30),
    ...series("los20", "Lecitina 💊", { dose: "50 mg", who: "Davi" }, 20, -121, 30),
    ...series("amox", "Amoxicilina", { dose: "500 mg", who: "Davi" }, 8, -10, -4),
    ...series("ferro", "Ferro", { dose: "1 comprimido", who: "Davi" }, 12, 1, 30),
    ...series("vit", "Vitamina D", { dose: "1 gota", who: "Davi" }, 9, -5, 30),
    { uid: "dent", summary: "Dentista", start: isoLocal(day(1)), end: isoLocal(day(1)) },
  ];
  const loose = series("dip", "Dipirona", { dose: "20 gotas" }, 10, 0, 2);
  const checks = {};
  for (const ev of davi) if (["amox", "vit"].includes(ev.uid) && Date.parse(ev.start) < NOW) checks[occurrenceKey(HOME, ev)] = { at: ev.start, by: "Davi", title: ev.summary };
  for (const ev of davi) if (ev.uid === "los8" && Date.parse(ev.start) >= +day(-10) && Date.parse(ev.start) < NOW) checks[occurrenceKey(HOME, ev)] = { at: ev.start, by: "Davi" };
  return { ocorrencias: [...dosesOf(HOME, davi), ...dosesOf(DAVI, loose)], checks };
};
const sheet = (extra = {}) => sheetData({ ...home(), nomeDoCal: nameOfCal, quem: "Davi", dias: 30, agora: NOW, lido: WAS_READ, repete: repeatText, ...extra });
const row = (l, name) => l.find((m) => m.nome === name);
const texts = (pdf) => [...pdf.toString("latin1").matchAll(/\(((?:\\[\s\S]|[^\\)])*)\) Tj/g)].map((m) => m[1].replace(/\\(\d{3}|[\s\S])/g, (_, x) => (x.length === 3 ? String.fromCharCode(parseInt(x, 8)) : x)));

describe("de quem é a folha", () => {
  it("só os remédios; sem pessoa no remédio, a do calendário; e os itens dos Anexos", () => {
    const { ocorrencias: instances } = home();
    assert.ok(instances.every((o) => o.k.kind === "remedio"));
    const [davi, ...rest] = sheetPeople({ ocorrencias: instances, nomeDoCal: nameOfCal });
    assert.deepEqual([davi.nome, rest.length], ["Davi", 0]);
    assert.deepEqual(davi.itens.sort(), [`${HOME}|amox`, `${HOME}|ferro`, `${HOME}|los20`, `${HOME}|los8`, `${HOME}|vit`, `${DAVI}|dip`]);
    assert.deepEqual(sheetPeople({ ocorrencias: [], nomeDoCal: nameOfCal }), []);
  });
});

describe("os remédios da folha", () => {
  it("em uso: uma linha por remédio, com os horários, a repetição, a nota e as doses do período", () => {
    const f = sheet();
    assert.deepEqual([f.de, f.ate, f.dias, f.fora], ["2026-10-22", "2026-11-20", 30, []]);
    assert.deepEqual(f.emUso.map((m) => m.nome), ["Dipirona", "Ferro", "Lecitina", "Vitamina D"]);
    const los = row(f.emUso, "Lecitina");
    assert.deepEqual([los.dose, los.horarios, los.notas], ["50 mg", ["08:00", "20:00"], "Em jejum"]);
    assert.deepEqual(los.repete, [repeatText("FREQ=DAILY")]);
    // 30 da manhã e 29 da noite (a de hoje às 20h ainda não era para tomar); 10 marcadas
    assert.deepEqual([los.tomadas, los.previstas, los.pct], [10, 59, 17]);
  });
  it("desde quando: só quando o app viu começar", () => {
    const f = sheet();
    assert.equal(row(f.emUso, "Vitamina D").desde, "2026-11-15");
    assert.equal(row(f.emUso, "Lecitina").desde, "", "já tomava antes do que o app leu");
  });
  it("o que parou no período fica à parte; antes do período, não aparece", () => {
    const [amox, ...rest] = sheet().parou;
    assert.deepEqual([amox.nome, amox.tomadas, amox.previstas, amox.pct, rest.length], ["Amoxicilina", 7, 7, 100, 0]);
    assert.deepEqual(sheet({ dias: 2 }).parou, []);
  });
  it("a dose que mudou: a nova em uso, a de antes no que parou", () => {
    const instances = dosesOf(HOME, [...series("a", "Lecitina", { dose: "25 mg", who: "Davi" }, 8, -20, -6), ...series("b", "Lecitina", { dose: "50 mg", who: "Davi" }, 8, -5, 5)]);
    const f = sheet({ ocorrencias: instances, checks: {} });
    assert.deepEqual([f.emUso.map((m) => m.dose), f.parou.map((m) => m.dose)], [["50 mg"], ["25 mg"]]);
  });
  it("além de 4 meses: conta por todas as marcas guardadas e, antes delas, diz desde quando", () => {
    const dose = (n1, n2, uid, name) => series(uid, name, { dose: "50 mg", who: "Davi" }, 8, n1, n2);
    const evs = [...dose(-364, 5, "lec", "Lecitina"), ...dose(-300, -250, "amox", "Amoxicilina")];
    const checks = Object.fromEntries(evs.filter((e) => Date.parse(e.start) < NOW).map((e) => [occurrenceKey(HOME, e), { at: e.start, by: "Ana" }]));
    const year = (more) => sheet({ ocorrencias: dosesOf(HOME, evs), checks, dias: 365, lido: +day(-366), ...more });
    const all = year({ marcasDesde: "2025-01-01" });
    assert.deepEqual([row(all.emUso, "Lecitina").tomadas, row(all.emUso, "Lecitina").previstas, row(all.parou, "Amoxicilina").tomadas, all.contaDesde], [365, 365, 51, ""]);
    const since = year({ marcasDesde: "2026-07-24" });
    assert.deepEqual([row(since.emUso, "Lecitina").previstas, since.contaDesde], [120, "2026-07-24"], "sem as marcas, o dia não conta como dose esquecida");
    assert.deepEqual([since.parou.map((m) => m.nome), since.parou[0].previstas], [["Amoxicilina"], 0], "o que parou antes delas aparece, sem a conta");
    assert.ok(texts(pdfSheet(since)).some((t) => t.includes("As doses contam desde 24/07/2026")));
    assert.ok(!texts(pdfSheet(all)).some((t) => t.includes("contam desde")));
  });
  it("o período: de 1 dia a 10 anos", () => {
    assert.deepEqual([sheet({ dias: 9999 }).dias, sheet({ dias: "x" }).dias, sheet({ dias: -3 }).dias, sheet({ dias: "60" }).dias], [MAX_SHEET_DAYS, 30, 1, 60]);
    assert.equal(sheet({ dias: 1 }).de, "2026-11-20");
    const blank = sheet({ quem: "Ninguém" });
    assert.deepEqual([blank.emUso, blank.parou], [[], []]);
  });
});

describe("o PDF", () => {
  it("o nome, o período, os remédios sem emoji e as doses", () => {
    const pdf = pdfSheet(sheet(), { accent: "#62B5FF", now: new Date(NOW) });
    assert.deepEqual(problems(pdf), [], "marcada para o leitor de tela");
    assert.equal(pdf.subarray(0, 5).toString(), "%PDF-");
    const t = texts(pdf);
    for (const x of ["Remédios de Davi", "Em uso", "Lecitina · 50 mg", "10 de 59 doses (17%)", "Em jejum", "Parou no período", "Amoxicilina · 500 mg", "7 de 7 doses (100%)", "Doses tomadas: as marcadas no CronologIA no período."]) assert.ok(t.includes(x), x);
    assert.ok(t.some((x) => x.includes("22/10/2026 a 20/11/2026")), "o período");
    assert.ok(t.some((x) => x.includes("desde 15/11/2026")));
    assert.ok(t.some((x) => x.includes("começa em 21/11/2026")), "o que ainda não começou");
  });
  it("o calendário que não respondeu é dito; ninguém em uso também; muitos remédios passam para outra página", () => {
    const t = texts(pdfSheet({ ...sheet({ quem: "Ninguém" }), fora: ["Casa"] }, { accent: "azul" }));
    assert.ok(t.includes("Falta o que está em Casa: o calendário não respondeu."));
    assert.ok(t.includes("Nenhum remédio em uso."));
    const m = { nome: "Remédio com um nome bem comprido para caber em mais de uma linha da folha, com a marca e o laboratório", dose: "1 comprimido", horarios: ["08:00"], repete: [], notas: "", desde: "", tomadas: 0, previstas: 0, pct: null };
    // as observações inteiras: paravam na terceira linha, sem dizer; as que não cabem numa página dizem
    const noteOf = (n) => texts(pdfSheet({ ...sheet(), emUso: [{ ...m, notas: Array.from({ length: n }, (_, i) => `Cuidado ${i}, com água e longe do leite.`).join(" ") }] })).join(" ");
    assert.match(noteOf(20), /Cuidado 19, com água/);
    assert.match(noteOf(300), /\(O resto está no CronologIA\.\)/);
    const many = pdfSheet({ ...sheet(), emUso: Array.from({ length: 40 }, () => m) });
    assert.ok((many.toString("latin1").match(/\/Type \/Page\b/g) || []).length > 1);
  });
  it("1.244.0: as medidas na folha: com remédio é Saúde, sem remédio é Medidas; a linha cinza é o começo do remédio", () => {
    const day = (n) => new Date(NOW - n * 86400000).toISOString();
    const measurements = [{ id: "a", t: "peso", v: 64, em: day(20) }, { id: "b", t: "peso", v: 62.4, em: day(1) }, { id: "c", t: "pressao", v: 130, w: 85, em: day(2) }, { id: "d", t: "temperatura", v: 38, em: day(400) }];
    const f = sheet({ medidas: measurements });
    assert.deepEqual(f.medidas.map((m) => [m.t, m.lista.length]), [["peso", 2], ["pressao", 1]], "a de fora do período não entra");
    assert.ok(f.comecos.some((c) => c.nome.startsWith("Vitamina D") && c.desde === "2026-11-15"));
    const t = texts(pdfSheet(f, { accent: "azul" })).map((x) => x.replaceAll("\u00a0", " "));
    for (const x of ["Saúde de Davi", "Em uso", "Peso (kg)", "Pressão (mmHg)"]) assert.ok(t.includes(x), x);
    assert.ok(t.some((x) => x.includes("62,4 kg")) && t.some((x) => x.includes("130/85")));
    assert.ok(t.some((x) => /Linha cinza em 15\/11\/2026: começou Vitamina D/.test(x)));
    const so = texts(pdfSheet(sheet({ quem: "Carla", medidas: measurements })));
    assert.ok(so.includes("Medidas de Carla") && !so.includes("Em uso"));
    const peopleList = sheetPeople({ ocorrencias: [], nomeDoCal: () => "", medidas: { Carla: measurements } });
    assert.deepEqual(peopleList.map((p) => [p.nome, [...p.itens]]), [["Carla", []]]);
  });
});
