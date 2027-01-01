// CronologIA: o histórico dos gráficos que importam (data/history.js): o dia fechado (as rotinas e manutenções esperadas e feitas, quem fez, as
// doses no horário, atrasadas e esquecidas), o contador do mês, o arquivo (600, trocado de uma vez, podado), os gráficos com a frase de boa ou má
// notícia, a ferramenta indicadores e o PDF. Uma casa inventada (Ana, Beto).
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { History, daysSummary, historyCharts, matched, indicators, keyDay, silentCalendars, sumDays } from "../rootfs/app/data/history.js";
import { cronologiaReportData, cronologiaReportPdf, sentenceOfPoints } from "../rootfs/app/reports/report.js";
import { isoWithOffset, occurrenceKey } from "../rootfs/app/services/kinds.js";
import { homeYear } from "../rootfs/app/services/year.js";
import { bankOf, stashes, kept, makeLog, tmpDir } from "./helpers.mjs";
import { problems } from "./_pdf.mjs";

const TODAY = "2026-12-13";
const routine = (uid, start, extra = {}) => ({ uid, summary: "Regar as plantas", start, end: start, description: "#rotina\nQuem faz: Ana", ...extra });
// Os pontos como o store.js guarda (o exemplo de antes, com date e by, escondia que eles nunca apareciam)
const point = (day, who, points) => ({ key: `x|${day}|${who}`, at: new Date(`${day}T12:00:00`).toISOString(), who, points, title: "Lavar", kind: "rotina" });
const medicine = (uid, start) => ({ uid, summary: "Cálcio", start, end: start, description: "#remédio\nDose: 1 comprimido\nQuem toma: Ana" });

let dir;
beforeEach(() => {
  dir = tmpDir("cronologia-historico-");
});

describe("o dia fechado", () => {
  it("rotinas e manutenções esperadas e feitas, com quem fez; as doses no horário, atrasadas e esquecidas; o Pular não conta", () => {
    const calendars = [
      {
        entity_id: "calendar.casa",
        events: [
          routine("r1", "2026-12-10", { recurrence_id: "20261210" }),
          routine("r1", "2026-12-11", { recurrence_id: "20261211" }),
          routine("r1", "2026-12-12", { recurrence_id: "20261212" }),
          routine("r1", "2026-12-20", { recurrence_id: "20261220" }), // fora do período
          { uid: "jantar", summary: "Jantar", start: "2026-12-10T20:00:00-03:00", end: "2026-12-10T21:00:00-03:00" }, // compromisso: não conta
          { uid: "luz", summary: "Conta de luz", start: "2026-12-10", end: "2026-12-11", description: "#conta\nValor: R$ 10,00" },
          { uid: "x", summary: "Sem data", start: "amanhã" },
        ],
      },
      {
        entity_id: "calendar.remedios",
        events: [
          medicine("m1", "2026-12-10T08:00:00-03:00"),
          medicine("m2", "2026-12-10T20:00:00-03:00"),
          medicine("m3", "2026-12-11T08:00:00-03:00"),
          medicine("m4", "2026-12-11T20:00:00-03:00"),
          medicine("m5", "2026-12-12"),
        ],
      },
    ];
    const checks = {
      "calendar.casa|r1|20261210": { at: "2026-12-10T09:00:00-03:00", by: "Ana", kind: "rotina" },
      "calendar.casa|r1|20261211": { at: "2026-12-11T09:00:00-03:00", by: "Beto", kind: "rotina", skipped: true },
      // a manutenção que voltou depois de feita: o evento já foi para a próxima data
      "calendar.casa|filtro|2026-12-11": { at: "2026-12-11T10:00:00-03:00", by: "Beto", kind: "manutencao", moved: { day: "2027-06-11" } },
      "calendar.casa|filtro2|20261212T080000": { at: "2026-12-12T10:00:00-03:00", by: "", kind: "manutencao" },
      "calendar.casa|velha|2026-11-01": { at: "2026-11-01T10:00:00-03:00", by: "Ana", kind: "rotina" }, // fora do período
      "calendar.outro|r9|2026-12-11": { at: "2026-12-11T10:00:00-03:00", by: "Ana", kind: "rotina" }, // calendário que não foi lido
      "calendar.casa|luz|2026-12-10": { at: "2026-12-10T10:00:00-03:00", by: "Ana", kind: "conta" },
      "calendar.remedios|m1|2026-12-10T08:00:00-03:00": { at: "2026-12-10T08:20:00-03:00", by: "Ana", kind: "remedio" },
      "calendar.remedios|m2|2026-12-10T20:00:00-03:00": { at: "2026-12-10T21:30:00-03:00", by: "Ana", kind: "remedio" },
      "calendar.remedios|m4|2026-12-11T20:00:00-03:00": { at: "2026-12-11T20:00:00-03:00", by: "Ana", kind: "remedio", skipped: true },
      "calendar.remedios|m5|2026-12-12": { at: "2026-12-12T23:00:00-03:00", by: "Ana", kind: "remedio" },
    };
    const d = daysSummary({ calendars, checks, desde: "2026-12-10", ate: "2026-12-12", late: 30 });
    assert.deepEqual(Object.keys(d).sort(), ["2026-12-10", "2026-12-11", "2026-12-12"]);
    assert.deepEqual(d["2026-12-10"]["calendar.casa"], { e: 1, f: 1, pes: { Ana: { r: 1, m: 0 } }, d: { t: 0, a: 0, p: 0, min: 0 } });
    assert.deepEqual(d["2026-12-10"]["calendar.remedios"].d, { t: 1, a: 1, p: 0, min: 90 });
    assert.deepEqual(d["2026-12-11"]["calendar.casa"], { e: 1, f: 1, pes: { Beto: { r: 0, m: 1 } }, d: { t: 0, a: 0, p: 0, min: 0 } }, "a pulada não conta; a que voltou, sim");
    assert.deepEqual(d["2026-12-11"]["calendar.remedios"].d, { t: 0, a: 0, p: 1, min: 0 }, "a esquecida; a pulada não conta");
    assert.deepEqual(d["2026-12-12"]["calendar.casa"], { e: 2, f: 1, pes: { "Sem nome": { r: 0, m: 1 } }, d: { t: 0, a: 0, p: 0, min: 0 } });
    assert.deepEqual(d["2026-12-12"]["calendar.remedios"].d, { t: 1, a: 0, p: 0, min: 0 }, "o remédio do dia todo: sem atraso");
  });

  it("1.220.1: a cópia antiga que ficou no calendário não é uma vez que faltou; marcada, conta", () => {
    const calendars = [{ entity_id: "calendar.casa", events: [routine("velha", "2026-12-10"), routine("nova", "2026-12-10")] }];
    const days = (checks, backups) => daysSummary({ calendars, checks, desde: "2026-12-10", ate: "2026-12-10", copias: backups })["2026-12-10"]["calendar.casa"];
    assert.deepEqual([days({}, undefined).e, days({}, ["calendar.casa|velha|2026-12-10"]).e], [2, 1]);
    const done = days({ "calendar.casa|velha|2026-12-10": { at: "2026-12-10T10:00:00-03:00", by: "Ana", kind: "rotina" } }, ["calendar.casa|velha|2026-12-10"]);
    assert.deepEqual([done.e, done.f], [2, 1]);
    const rep = (ix) => cronologiaReportData({ calendars, checks: {}, startYmd: "2026-12-10", endYmd: "2026-12-10", hoje: TODAY, ix }).resumo.rotinasTotal;
    assert.deepEqual([rep(null), rep({ copias: ["calendar.casa|velha|2026-12-10"] })], [2, 1], "nem no Relatório");
  });

  it("a dose até 30 minutos depois é no horário; a marcada depois da meia-noite atrasa só até ela; e o primeiro dia do período conta", () => {
    const at = (day, h, m = 0) => isoWithOffset(new Date(+day.slice(0, 4), +day.slice(5, 7) - 1, +day.slice(8), h, m));
    const dose = (uid, day, h, m) => medicine(uid, at(day, h, m));
    const events = [dose("a", "2026-12-10", 8, 0), dose("b", "2026-12-10", 9, 0), dose("c", "2026-12-10", 22, 0), dose("d", "2026-12-10", 23, 50)];
    const calendars = [{ entity_id: "calendar.remedios", events }, { entity_id: "calendar.casa", events: [] }];
    const taken = [at("2026-12-10", 8, 30), at("2026-12-10", 9, 31), at("2026-12-11", 7, 0), at("2026-12-11", 1, 0)];
    const checks = Object.fromEntries(events.map((e, i) => [occurrenceKey("calendar.remedios", e), { at: taken[i], by: "Ana", kind: "remedio" }]));
    checks["calendar.casa|filtro|2026-12-10"] = { at: at("2026-12-10", 10), by: "Beto", kind: "manutencao" };
    checks["calendar.casa|filtro|2026-12-09"] = { at: at("2026-12-09", 10), by: "Beto", kind: "manutencao" };
    const d = daysSummary({ calendars, checks, desde: "2026-12-10", ate: "2026-12-10", late: 30 });
    // 31 minutos, 2 horas até a meia-noite, e a das 23:50, que só tem 10: conta como a menor atrasada, 31
    assert.deepEqual(d["2026-12-10"]["calendar.remedios"].d, { t: 1, a: 3, p: 0, min: 31 + 120 + 31 });
    assert.deepEqual([Object.keys(d), d["2026-12-10"]["calendar.casa"].f], [["2026-12-10"], 1]);
  });

  it("o que foi marcado depois acerta o dia fechado e o mês, só para mais", () => {
    const rec = (e, f, pes, t, a, p, min) => ({ e, f, pes, d: { t, a, p, min } });
    const [day, cal] = ["2026-12-10", "calendar.casa"];
    const h = { versao: 1, desde: day, fechado: day, dias: { [day]: { [cal]: rec(3, 1, { Ana: { r: 1, m: 0 } }, 1, 1, 2, 40) } }, meses: { "2026-12": { [cal]: rec(30, 10, { Ana: { r: 8, m: 2 } }, 20, 5, 4, 200) } } };
    const now = matched(h, { [day]: { [cal]: rec(2, 2, { Ana: { r: 1, m: 0 }, Beto: { r: 0, m: 1 } }, 2, 1, 0, 45) } });
    // três das quatro doses foram tomadas: falta uma; e o esperado não diminui
    assert.deepEqual(now.dias[day][cal], rec(3, 2, { Ana: { r: 1, m: 0 }, Beto: { r: 0, m: 1 } }, 2, 1, 1, 45));
    assert.deepEqual(now.meses["2026-12"][cal], rec(30, 11, { Ana: { r: 8, m: 2 }, Beto: { r: 0, m: 1 } }, 21, 5, 3, 205));
    assert.equal(matched(h, { [day]: { [cal]: rec(1, 0, {}, 1, 0, 0, 0) }, "2026-12-11": { [cal]: rec(1, 1, {}, 0, 0, 0, 0) } }), h, "com menos do que já estava, ou de um dia que não fechou, fica como está");
  });

  it("o dia de uma marcação pela chave", () => {
    assert.equal(keyDay("calendar.casa|u|2026-12-20"), "2026-12-20");
    assert.equal(keyDay("calendar.casa|u|2026-12-20T08:00:00-03:00"), "2026-12-20");
    assert.equal(keyDay("calendar.casa|u|20261220T080000"), "2026-12-20");
    assert.equal(keyDay("calendar.casa|u|qualquer"), "");
    assert.equal(keyDay(undefined), "");
  });
});

describe("o arquivo do histórico", () => {
  const day = (e, f, pes = {}, d = {}) => ({ "calendar.casa": { e, f, pes, d: { t: 0, a: 0, p: 0, min: 0, ...d } } });

  it("na primeira vez, os 90 dias de antes; depois, só o que falta; os meses somam; 600", () => {
    const h = new History({ banco: bankOf(dir) });
    assert.deepEqual(h.falta(TODAY), [sumDays(TODAY, -90), "2026-12-12"]);
    h.fechar({ "2026-12-11": day(2, 1, { Ana: { r: 1, m: 0 } }), "2026-12-12": day(3, 3, { Ana: { r: 1, m: 0 }, Beto: { r: 1, m: 1 } }, { t: 2, p: 1 }) }, "2026-11-30", "2026-12-12");
    assert.equal(h.falta(TODAY), null, "em dia");
    assert.deepEqual(h.falta("2026-12-15"), ["2026-12-13", "2026-12-14"]);
    assert.deepEqual(h.falta("2027-06-01"), [sumDays("2027-06-01", -90), "2027-05-31"], "parado muito tempo: só os 90 dias (as marcações ficam 120)");
    if (process.platform !== "win32") assert.equal(fs.statSync(path.join(dir, "cronologia.db")).mode & 0o777, 0o600);
    const readData = new History({ banco: bankOf(dir) }).ler();
    assert.equal(readData.desde, "2026-11-30");
    assert.equal(readData.fechado, "2026-12-12");
    assert.deepEqual(readData.dias["2026-12-01"], {}, "o dia sem nada fica, vazio: fechado");
    assert.deepEqual(readData.meses["2026-12"]["calendar.casa"], { e: 5, f: 4, pes: { Ana: { r: 2, m: 0 }, Beto: { r: 1, m: 1 } }, d: { t: 2, a: 0, p: 1, min: 0 } });
    // fechar de novo o mesmo dia não soma duas vezes
    h.fechar({ "2026-12-12": day(9, 9) }, "2026-12-12", "2026-12-12");
    assert.equal(h.ler().meses["2026-12"]["calendar.casa"].e, 5);
  });

  it("o arquivo estragado ou mexido: só os números que valem", () => {
    const readData = () => new History({ banco: bankOf(dir) }).ler();
    fs.writeFileSync(path.join(dir, "historico.json"), "não é json");
    assert.deepEqual(readData(), { versao: 1, desde: "", fechado: "", dias: {}, meses: {} });
    stashes(dir, "historico", { desde: "ontem", fechado: "2026-12-12", dias: { "2026-12-12": { "calendar.casa": { e: -3, f: 5, pes: { " Ana ": { r: 2, m: "x" }, Beto: null }, d: { t: 1.4, a: "2" } }, "sensor.x": { e: 1 } }, ruim: {}, "2026-12-11": null }, meses: { "2026-12": { "calendar.casa": null }, dez: {}, "2026-11": 3 } });
    const h = readData();
    assert.equal(h.desde, "");
    assert.deepEqual(h.dias, { "2026-12-12": { "calendar.casa": { e: 0, f: 0, pes: { Ana: { r: 2, m: 0 } }, d: { t: 1, a: 0, p: 0, min: 0 } } } });
    assert.deepEqual(h.meses, { "2026-12": { "calendar.casa": { e: 0, f: 0, pes: {}, d: { t: 0, a: 0, p: 0, min: 0 } } } });
    stashes(dir, "historico", { dias: [], meses: 5 });
    assert.deepEqual(readData().dias, {});
  });

  it("o banco não respondeu: os gráficos ficam vazios, e nada é gravado por cima até ler", () => {
    const log = makeLog();
    const bank = bankOf(dir);
    new History({ banco: bank }).fechar({ "2026-12-12": day(3, 3) }, "2026-12-12", "2026-12-12");
    const { lerSe: readIf } = bank;
    bank.lerSe = () => {
      throw new Error("EIO: de mentira");
    };
    const h = new History({ banco: bank, log });
    assert.deepEqual(h.ler().dias, {});
    assert.throws(() => h.falta(TODAY), /EIO/);
    assert.throws(() => h.fechar({}, "2026-12-13", "2026-12-13"), /EIO/);
    assert.throws(() => h.acertar({}), /EIO/);
    bank.lerSe = readIf;
    h.fechar({ "2026-12-13": day(1, 1) }, "2026-12-13", "2026-12-13");
    assert.deepEqual(Object.keys(kept(dir, "historico").dias), ["2026-12-12", "2026-12-13"], "o de antes continua lá");
    assert.deepEqual(log.lines.map((l) => l[1]), ["Não consegui ler o histórico dos gráficos: EIO: de mentira"]);
  });

  it("Começar do zero: sai do banco e da memória; sem conseguir gravar, só o aviso", () => {
    const log = makeLog();
    const bank = bankOf(dir);
    const h = new History({ banco: bank, log });
    h.fechar({ "2026-12-12": day(3, 3) }, "2026-12-12", "2026-12-12");
    h.zerar();
    assert.deepEqual([h.ler().dias, kept(dir, "historico").dias, kept(dir, "historico").fechado], [{}, {}, ""]);
    bank.gravar = () => {
      throw new Error("ENOSPC: de mentira");
    };
    h.zerar();
    assert.deepEqual(log.lines, [["warn", "Não consegui gravar o histórico dos gráficos: ENOSPC: de mentira"]]);
  });

  it("com o prazo de 400 dias, guarda 36 meses; de início, tudo", () => {
    const h = new History({ banco: bankOf(dir), options: () => ({ historico_dias: 400 }) });
    const days = {};
    const start = "2022-01-01";
    const end = sumDays(start, 1300);
    for (let d = start; d <= end; d = sumDays(d, 7)) days[d] = day(1, 1);
    h.fechar(days, start, end);
    const x = h.ler();
    assert.ok(Object.keys(x.dias).length <= 400);
    assert.ok(Object.keys(x.dias).every((d) => d > sumDays(end, -400)));
    assert.equal(x.desde, sumDays(end, -400 + 1));
    assert.equal(Object.keys(x.meses).length, 36);
    assert.equal(Object.keys(x.meses).sort().at(-1), end.slice(0, 7));
    const forever = new History({ banco: bankOf(tmpDir()) });
    forever.fechar(days, start, end);
    assert.deepEqual([Object.keys(forever.ler().dias).length, Object.keys(forever.ler().meses).length, forever.ler().desde], [1301, 43, start], "de início, nada sai");
    const years = new History({ banco: bankOf(tmpDir()), options: () => ({ historico_dias: 1200 }) });
    years.fechar(days, start, end);
    assert.deepEqual([years.ler().desde, Object.keys(years.ler().meses).length], [sumDays(end, -1199), 40], "os meses acompanham o prazo");
  });
});

describe("os gráficos do histórico", () => {
  // um histórico de 60 dias até ontem: Ana e Beto, as doses e dois meses inteiros
  const done = (pes) => Object.values(pes).reduce((s, x) => s + x.r + x.m, 0);
  function home({ pes = { Ana: { r: 2, m: 0 }, Beto: { r: 1, m: 1 } }, esp = 5, d = { t: 3, a: 0, p: 0, min: 0 }, desde: since = sumDays(TODAY, -60), meses: months = null } = {}) {
    const h = { versao: 1, desde: since, fechado: sumDays(TODAY, -1), dias: {}, meses: {} };
    for (let x = since; x < TODAY; x = sumDays(x, 1)) {
      h.dias[x] = { "calendar.casa": { e: esp, f: done(pes), pes, d }, "calendar.pessoal": { e: 1, f: 0, pes: {}, d: { t: 0, a: 0, p: 0, min: 0 } } };
    }
    h.meses = months || {
      "2026-10": { "calendar.casa": { e: 100, f: 70, pes: {}, d: { t: 50, a: 0, p: 10, min: 0 } } },
      "2026-11": { "calendar.casa": { e: 100, f: 85, pes: {}, d: { t: 58, a: 1, p: 1, min: 40 } } },
      "2026-12": { "calendar.casa": { e: 40, f: 20, pes: {}, d: { t: 0, a: 0, p: 0, min: 0 } } },
    };
    return h;
  }

  it("o nome comprido aparece inteiro, e o que um dia antigo guardou com 40 letras soma com ele", () => {
    const long = "Aurora Maria Antonieta de Albuquerque e Vasconcelos";
    const event = routine("u", TODAY);
    const days = daysSummary({ calendars: [{ entity_id: "calendar.casa", events: [event] }], checks: { [occurrenceKey("calendar.casa", event)]: { by: long, at: `${TODAY}T10:00:00Z`, kind: "rotina" } }, desde: TODAY, ate: TODAY });
    assert.deepEqual(Object.keys(days[TODAY]["calendar.casa"].pes), [long]);
    const h = home({ pes: { [long.slice(0, 40)]: { r: 2, m: 0 } } });
    h.dias[sumDays(TODAY, -1)]["calendar.casa"].pes = { [long]: { r: 3, m: 0 } };
    const g = historyCharts(h, { inicio: sumDays(TODAY, -3), fim: TODAY, hoje: TODAY });
    assert.deepEqual(g.quemFaz.pessoas.map((p) => [p.nome, p.total]), [[long, 7]]);
    assert.deepEqual(Object.keys(indicators({ hoje: TODAY, h }).pessoas), [long], "na ferramenta indicadores também");
  });

  it("um calendário que não responde segura os dias: cada gráfico diz até onde conta e por quê, e o mês pela metade não entra na comparação", () => {
    const silent = silentCalendars(["Escola"]);
    const closed = sumDays(TODAY, -20); // 23/11: novembro ficou pela metade
    const h = home();
    h.fechado = closed;
    for (const d of Object.keys(h.dias)) if (d > closed) delete h.dias[d];
    delete h.meses["2026-12"];
    const why = "Conta só até 23/11: o calendário Escola não respondeu. O resto entra quando voltar a responder.";
    const g = historyCharts(h, { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY, parado: silent });
    for (const x of [g.quemFaz, g.doses, g.mensal]) assert.ok(x.frase.endsWith(why), x.frase);
    assert.equal(g.mensal.ainda, true, "só outubro fechou: novembro não é comparado");
    const late = historyCharts(h, { inicio: sumDays(TODAY, -6), fim: TODAY, hoje: TODAY, parado: silent });
    assert.deepEqual([late.quemFaz.frase, late.quemFaz.sinal, late.quemFaz.ainda, late.doses.frase, late.doses.ainda], [why, "neutro", true, why, true], "nenhum dia do período: não é «ninguém fez»");
    const old = historyCharts(h, { inicio: sumDays(closed, -9), fim: closed, hoje: TODAY, parado: silent });
    assert.ok(!/Conta só/.test(old.quemFaz.frase + old.doses.frase), "o período que acabou antes está inteiro");
    const upToDate = historyCharts(home(), { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY, parado: silent });
    assert.ok(![upToDate.quemFaz, upToDate.doses, upToDate.mensal].some((x) => /Conta só/.test(x.frase)), "em dia: nada a dizer");
    assert.equal(historyCharts({ dias: {}, meses: {} }, { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY, parado: silentCalendars(["Escola", "Trabalho"]) }).quemFaz.frase, "Os dias ainda não foram contados: os calendários Escola e Trabalho não responderam.");
    assert.ok(indicators({ hoje: TODAY, h, parado: silent }).itens.find((i) => i.id === "feito_esperado").detalhe.endsWith(why), "a ferramenta diz o mesmo");
    assert.ok(homeYear({ h, ano: 2026, now: new Date(`${TODAY}T12:00:00`), parado: silent }).mais.includes(why), "e o ano da casa");
  });

  it("quem faz o quê: cada pessoa, a parte de cada uma e o período em colunas; a frase", () => {
    const g = historyCharts(home(), { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY });
    assert.equal(g.ate, sumDays(TODAY, -1), "até ontem: hoje não fechou");
    assert.deepEqual(g.quemFaz.pessoas.map((p) => [p.nome, p.rotinas, p.manutencoes, p.total, p.pct]), [["Ana", 58, 0, 58, 50], ["Beto", 29, 29, 58, 50]]);
    assert.equal(g.quemFaz.serie.length, 5, "29 dias: em semanas");
    assert.deepEqual(g.quemFaz.serie.at(-1), { de: sumDays(TODAY, -7), ate: sumDays(TODAY, -1), rotulo: "6/12", valores: { Ana: 14, Beto: 14 } });
    assert.deepEqual([g.quemFaz.frase, g.quemFaz.sinal], ["Bem dividido: Ana fez 50% e Beto, 50%.", "bom"]);
    assert.deepEqual(g.feitas, { e: 174, f: 116, pct: 67 }, "os dois calendários");
    const so = historyCharts(home(), { inicio: sumDays(TODAY, -29), fim: TODAY, cal: "calendar.pessoal", hoje: TODAY });
    assert.deepEqual([so.quemFaz.frase, so.quemFaz.sinal, so.feitas.pct], ["Ninguém marcou rotina ou manutenção feita no período.", "ruim", 0]);
    // pesando para um
    const heavy = historyCharts(home({ pes: { Ana: { r: 8, m: 1 }, Beto: { r: 1, m: 0 }, Todos: { r: 1, m: 0 } } }), { inicio: sumDays(TODAY, -6), fim: sumDays(TODAY, -1), hoje: TODAY });
    assert.deepEqual([heavy.quemFaz.frase, heavy.quemFaz.sinal], ["Ana fez 90% do que foi feito: a casa está pesando para Ana.", "ruim"]);
    assert.equal(heavy.quemFaz.serie.length, 6, "até 14 dias: dia a dia");
    assert.equal(heavy.quemFaz.pessoas.find((p) => p.nome === "Todos").pct, null);
    const one = historyCharts(home({ pes: { Ana: { r: 1, m: 0 }, Todos: { r: 1, m: 0 } } }), { inicio: sumDays(TODAY, -6), fim: TODAY, hoje: TODAY });
    assert.equal(one.quemFaz.frase, "Só Ana marcou feito no período.");
    const nobody = historyCharts(home({ pes: { "Sem nome": { r: 1, m: 0 } } }), { inicio: sumDays(TODAY, -6), fim: TODAY, hoje: TODAY });
    assert.equal(nobody.quemFaz.frase, "Os feitos do período não dizem quem fez.");
    // um ano: em meses
    const year = historyCharts(home({ desde: sumDays(TODAY, -200) }), { inicio: sumDays(TODAY, -364), fim: TODAY, hoje: TODAY });
    assert.deepEqual(year.quemFaz.serie.map((b) => b.rotulo), ["mai", "jun", "jul", "ago", "set", "out", "nov", "dez"], "do começo do histórico, mês a mês");
    assert.deepEqual([year.quemFaz.serie[0].de, year.quemFaz.serie.at(-1).ate], [sumDays(TODAY, -200), sumDays(TODAY, -1)]);
    const short = historyCharts(home(), { inicio: sumDays(TODAY, -364), fim: TODAY, hoje: TODAY });
    assert.equal(short.quemFaz.serie[0].de, sumDays(TODAY, -60), "o período começa onde começa o histórico: em semanas");
    // período no futuro: nada
    const after = historyCharts(home(), { inicio: "2027-01-01", fim: "2027-01-31", hoje: TODAY });
    assert.deepEqual([after.quemFaz.serie, after.doses.dias], [[], []]);
  });

  it("as colunas do período: 14 dias, um a um; de 15 a 100, em semanas que acabam ontem; com mais, em meses", () => {
    const columns = (n) => historyCharts(home({ desde: sumDays(TODAY, -200) }), { inicio: sumDays(TODAY, -n), fim: TODAY, hoje: TODAY }).quemFaz.serie;
    assert.deepEqual([columns(14).length, columns(14)[0].ate], [14, sumDays(TODAY, -14)]);
    assert.deepEqual(columns(15).map((b) => [b.de, b.ate]), [[-15, -15], [-14, -8], [-7, -1]].map((x) => x.map((n) => sumDays(TODAY, n))));
    assert.deepEqual(columns(15).map((b) => b.valores.Ana), [2, 14, 14], "2 por dia");
    assert.deepEqual([columns(100).length, columns(101).map((b) => b.rotulo)], [15, ["set", "out", "nov", "dez"]]);
  });

  it("menos de 2 semanas de histórico: a frase que diz quanto falta, nunca um gráfico vazio", () => {
    const g = historyCharts(home({ desde: sumDays(TODAY, -5) }), { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY });
    assert.equal(g.temDias, 5);
    for (const x of [g.quemFaz, g.doses]) {
      assert.equal(x.ainda, true);
      assert.equal(x.frase, "O gráfico aparece com 2 semanas de histórico. Até agora, 5 dias.");
    }
    const nothingVal = historyCharts({ versao: 1, desde: "", fechado: "", dias: {}, meses: {} }, { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY });
    assert.match(nothingVal.quemFaz.frase, /2 semanas de histórico\.$/);
    assert.equal(nothingVal.mensal.ainda, true);
    assert.deepEqual(nothingVal.doses.dias.slice(0, 1), [{ dia: sumDays(TODAY, -29), t: 0, a: 0, p: 0, sem: true }]);
  });

  it("as doses: o calendário dos dias e a frase (esquecidas, atrasadas, todas no horário, nenhuma)", () => {
    const g = (d) => historyCharts(home({ d }), { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY }).doses;
    const left = g({ t: 2, a: 1, p: 1, min: 45 });
    assert.equal(left.dias.length, 29);
    assert.deepEqual(left.dias[0], { dia: sumDays(TODAY, -29), t: 2, a: 1, p: 1, sem: false });
    assert.deepEqual([left.t, left.a, left.p, left.total, left.media], [58, 29, 29, 116, 45]);
    assert.deepEqual([left.frase, left.sinal], ["29 doses esquecidas e 29 atrasadas de 116: veja em Remédios.", "ruim"]);
    assert.deepEqual([g({ t: 9, a: 0, p: 1, min: 0 }).frase], ["29 doses esquecidas de 290: veja em Remédios."]);
    const atr = g({ t: 3, a: 1, p: 0, min: 50 });
    assert.deepEqual([atr.frase, atr.sinal], ["Nenhuma esquecida, mas 29 doses tomadas com atraso (em média 50 min).", "ruim"]);
    assert.equal(g({ t: 19, a: 1, p: 0, min: 40 }).sinal, "neutro", "até 10% com atraso");
    assert.deepEqual([g({ t: 3, a: 0, p: 0, min: 0 }).frase, g({ t: 3, a: 0, p: 0, min: 0 }).sinal], ["Todas as 87 doses no horário.", "bom"]);
    assert.deepEqual([g({ t: 0, a: 0, p: 0, min: 0 }).frase, g({ t: 0, a: 0, p: 0, min: 0 }).sinal], ["Nenhuma dose de remédio no período.", "neutro"]);
    assert.doesNotThrow(() => historyCharts(home({ desde: sumDays(TODAY, -20), d: { t: 0, a: 0, p: 0, min: 0 } }), { inicio: sumDays(TODAY, -20), fim: TODAY, hoje: TODAY }), "sem dose nenhuma");
    const h1 = home({ d: { t: 0, a: 0, p: 0, min: 0 } });
    h1.dias[sumDays(TODAY, -3)]["calendar.casa"].d = { t: 0, a: 1, p: 1, min: 70 };
    const x = historyCharts(h1, { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY }).doses;
    assert.equal(x.frase, "1 dose esquecida e 1 atrasada de 2: veja em Remédios.");
    h1.dias[sumDays(TODAY, -3)]["calendar.casa"].d = { t: 9, a: 1, p: 0, min: 70 };
    assert.equal(historyCharts(h1, { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY }).doses.frase, "Nenhuma esquecida, mas 1 dose tomada com atraso (em média 70 min).");
  });

  it("as doses de cada mês: as tomadas, no horário ou com atraso, sobre todas", () => {
    const months = historyCharts(home(), { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY }).mensal.meses;
    assert.deepEqual(months.map((m) => [m.mes, m.tomadas, m.doses, m.dosesPct]), [["2026-10", 50, 60, 83], ["2026-11", 59, 60, 98], ["2026-12", 0, 0, null]]);
  });
  it("feito × esperado por mês: os 12 últimos e a frase do último mês inteiro contra o de antes", () => {
    const g = (months) => historyCharts(home({ meses: months }), { inicio: sumDays(TODAY, -29), fim: TODAY, hoje: TODAY }).mensal;
    const m = g(null);
    assert.deepEqual(m.meses.map((x) => [x.rotulo, x.pct, x.dosesPct]), [["out", 70, 83], ["nov", 85, 98], ["dez", 50, null]]);
    assert.deepEqual([m.frase, m.sinal, m.ainda], ["Novembro: 85% do esperado, melhor que outubro (70%).", "bom", false]);
    const worst = g({ "2026-10": { "calendar.casa": { e: 10, f: 9 } }, "2026-11": { "calendar.casa": { e: 10, f: 6 } } });
    assert.deepEqual([worst.frase, worst.sinal], ["Novembro: 60% do esperado, pior que outubro (90%).", "ruim"]);
    const isEqual = g({ "2026-10": { "calendar.casa": { e: 10, f: 9 } }, "2026-11": { "calendar.casa": { e: 10, f: 9 } } });
    assert.deepEqual([isEqual.frase, isEqual.sinal], ["Novembro: 90% do esperado, como outubro (90%).", "bom"]);
    assert.equal(g({ "2026-10": { "calendar.casa": { e: 10, f: 5 } }, "2026-11": { "calendar.casa": { e: 10, f: 5 } } }).sinal, "neutro");
    const one = g({ "2026-11": { "calendar.casa": { e: 10, f: 9 } }, "2026-12": { "calendar.casa": { e: 10, f: 9 } } });
    assert.deepEqual([one.ainda, one.frase], [true, "O gráfico aparece com 2 meses fechados de rotinas ou manutenções."]);
    const many = {};
    for (let i = 1; i <= 15; i++) many[`${2025 + Math.floor((i + 8) / 12)}-${String(((i + 8) % 12) + 1).padStart(2, "0")}`] = { "calendar.casa": { e: 10, f: i % 10 } };
    assert.equal(g(many).meses.length, 12);
  });
});

describe("a ferramenta indicadores", () => {
  const h = {
    versao: 1,
    desde: sumDays(TODAY, -40),
    fechado: sumDays(TODAY, -1),
    dias: {},
    meses: { "2026-11": { "calendar.casa": { e: 100, f: 85, pes: {}, d: { t: 58, a: 1, p: 1, min: 40 } } }, "2026-12": { "calendar.casa": { e: 40, f: 30, pes: {}, d: { t: 20, a: 2, p: 0, min: 0 } } } },
  };
  for (let x = h.desde; x < TODAY; x = sumDays(x, 1)) h.dias[x] = { "calendar.casa": { e: 3, f: 2, pes: { Ana: { r: 1, m: 0 }, Beto: { r: 0, m: 1 } }, d: { t: 2, a: 1, p: x === sumDays(TODAY, -2) ? 1 : 0, min: 40 } } };
  const ix = {
    routines: [{ late: 2 }, { late: 0 }, { late: 3, done: "x" }],
    maint: [{ state: "vencida", days: -2 }, { state: "perto", days: 3, due: sumDays(TODAY, 3), summary: "Trocar o filtro" }, { state: "ok", days: 40, due: sumDays(TODAY, 40), summary: "Dedetização" }],
    bills: [{ paid: false, overdue: true, due: "2026-12-01", value: 50 }, { paid: false, overdue: false, due: "2026-12-20", value: 180.5 }, { paid: false, overdue: false, due: "2027-02-01", value: 9 }, { paid: true, due: "2026-12-15", value: 1 }],
  };

  it("os números com o sinal, o mês e as pessoas; sem o placar, nada de pontos", () => {
    const r = indicators({ hoje: TODAY, h, ix });
    assert.equal(r.app, "cronologia");
    assert.equal(r.em, TODAY);
    const it = Object.fromEntries(r.itens.map((i) => [i.id, i]));
    assert.deepEqual(Object.keys(it), ["feito_esperado", "rotinas_atrasadas", "manutencoes_vencidas", "manutencoes_14_dias", "doses_esquecidas", "doses_atrasadas", "contas_atrasadas", "contas_14_dias"]);
    // A que vence em 14 dias, pelo nome (a vencida já está em manutencoes_vencidas); sem os compromissos (a ferramenta lê na hora), sem o item deles
    assert.deepEqual([it.manutencoes_14_dias.valor, it.manutencoes_14_dias.sinal, it.manutencoes_14_dias.detalhe], [1, "neutro", "Trocar o filtro em 16/12"]);
    assert.deepEqual([it.feito_esperado.valor, it.feito_esperado.sinal, it.feito_esperado.detalhe], [67, "neutro", "60 de 90"]);
    assert.deepEqual([it.rotinas_atrasadas.valor, it.rotinas_atrasadas.sinal], [1, "ruim"]);
    assert.deepEqual([it.manutencoes_vencidas.valor, it.manutencoes_vencidas.sinal], [1, "ruim"]);
    assert.deepEqual([it.doses_esquecidas.valor, it.doses_esquecidas.detalhe], [1, "de 91"]);
    assert.deepEqual([it.doses_atrasadas.valor, it.doses_atrasadas.sinal, it.doses_atrasadas.detalhe], [30, "ruim", "em média 40 min"]);
    assert.deepEqual([it.contas_atrasadas.valor, it.contas_14_dias.valor, it.contas_14_dias.detalhe], [1, 1, "R$ 180,50"]);
    assert.deepEqual(r.mensal, [{ mes: "2026-11", feito_esperado: 85, doses_esquecidas: 1, doses_atrasadas: 1, doses_no_horario: 58 }, { mes: "2026-12", feito_esperado: 75, doses_esquecidas: 0, doses_atrasadas: 2, doses_no_horario: 20 }]);
    assert.deepEqual(r.pessoas, { Ana: { feitas_30_dias: 30 }, Beto: { feitas_30_dias: 30 } });
    assert.equal(r.graficos, undefined);
  });

  it("com graficos: as séries curtas de cada gráfico, com a frase; com o placar, os pontos; pequeno", () => {
    const pointList = cronologiaReportData({ score: { entries: [point("2026-12-10", "Ana", 20), point("2026-12-11", "Beto", 5), point("2026-12-12", "Carla", 3)] }, scoreOn: true, startYmd: sumDays(TODAY, -29), endYmd: TODAY });
    const r = indicators({ hoje: TODAY, h, ix, pontos: pointList, comGraficos: true });
    assert.deepEqual(r.graficos.map((g) => g.id), ["quem_faz", "doses", "feito_esperado", "pontos"]);
    const [who, doses, month, pts] = r.graficos;
    assert.deepEqual(who.serie, [{ nome: "Ana", rotinas: 30, manutencoes: 0 }, { nome: "Beto", rotinas: 0, manutencoes: 30 }]);
    assert.equal(who.frase, "Bem dividido: Ana fez 50% e Beto, 50%.");
    assert.equal(doses.serie.length, 24);
    assert.deepEqual(doses.serie.at(-2), { dia: sumDays(TODAY, -2), no_horario: 2, atrasadas: 1, esquecidas: 1 });
    assert.deepEqual(month.serie, [{ mes: "2026-11", pct: 85, doses_pct: 98 }, { mes: "2026-12", pct: 75, doses_pct: 100 }]);
    assert.equal(month.ainda, "O gráfico aparece com 2 meses fechados de rotinas ou manutenções.");
    assert.deepEqual(pts.serie, [{ nome: "Ana", n: 20 }, { nome: "Beto", n: 5 }, { nome: "Carla", n: 3 }]);
    assert.deepEqual(r.pessoas.Carla, { feitas_30_dias: 0, pontos_30_dias: 3 });
    assert.equal(r.pessoas.Ana.pontos_30_dias, 20);
    assert.ok(JSON.stringify(r).length < 6000, `pequeno (${JSON.stringify(r).length})`);
  });

  it("sem histórico nem índice: o de agora, sem as doses; juntando dados no detalhe", () => {
    const r = indicators({ hoje: TODAY, h: { versao: 1, desde: "", fechado: "", dias: {}, meses: {} }, comGraficos: true });
    assert.deepEqual(r.itens.map((i) => [i.id, i.valor, i.sinal]), [["rotinas_atrasadas", 0, "bom"], ["manutencoes_vencidas", 0, "bom"], ["manutencoes_14_dias", 0, "neutro"], ["contas_atrasadas", 0, "bom"], ["contas_14_dias", 0, "neutro"]]);
    assert.equal(r.itens.find((i) => i.id === "manutencoes_14_dias").detalhe, undefined, "nenhuma: sem detalhe");
    assert.equal(r.pessoas, undefined);
    assert.match(r.graficos[0].ainda, /^O gráfico aparece com 2 semanas/);
    const short = { versao: 1, desde: sumDays(TODAY, -3), fechado: sumDays(TODAY, -1), dias: { [sumDays(TODAY, -1)]: { "calendar.casa": { e: 2, f: 2, pes: {}, d: { t: 1, a: 0, p: 0, min: 0 } } } }, meses: {} };
    const c = indicators({ hoje: TODAY, h: short });
    assert.deepEqual([c.itens[0].sinal, c.itens[0].detalhe], ["bom", "2 de 2 (juntando dados: 3 dias de histórico)"]);
    assert.equal(c.itens.find((i) => i.id === "doses_atrasadas").sinal, "bom");
    assert.equal(c.itens.find((i) => i.id === "doses_atrasadas").detalhe, undefined);
    const bad = { ...short, dias: { [sumDays(TODAY, -1)]: { "calendar.casa": { e: 10, f: 2, pes: {}, d: { t: 0, a: 0, p: 0, min: 0 } } } } };
    assert.equal(indicators({ hoje: TODAY, h: bad }).itens[0].sinal, "ruim");
  });
});

describe("os Pontos por pessoa e o PDF", () => {
  it("a frase dos pontos", () => {
    assert.deepEqual(sentenceOfPoints([]), { frase: "Ninguém fez pontos no período.", sinal: "neutro" });
    assert.deepEqual(sentenceOfPoints([{ nome: "Ana", pontos: 30 }, { nome: "Beto", pontos: -10 }]).sinal, "ruim");
    assert.equal(sentenceOfPoints([{ nome: "Ana", pontos: 30 }, { nome: "Beto", pontos: -10 }]).frase, "Beto ficou negativo (-10): os deméritos pesaram mais que o feito.");
    assert.equal(sentenceOfPoints([{ nome: "Ana", pontos: 30 }]).frase, "Só Ana fez pontos: 30.");
    assert.deepEqual(sentenceOfPoints([{ nome: "Ana", pontos: 100 }, { nome: "Beto", pontos: 92 }]), { frase: "Disputa apertada: Ana com 100 e Beto com 92.", sinal: "bom" });
    assert.deepEqual(sentenceOfPoints([{ nome: "Ana", pontos: 100 }, { nome: "Beto", pontos: 60 }]), { frase: "Ana está na frente, com 100 pontos; Beto tem 60.", sinal: "neutro" });
  });

  it("o relatório leva os do histórico e o PDF desenha os mesmos (e só a frase quando ainda junta dados)", () => {
    const h = { versao: 1, desde: "2026-09-01", fechado: "2026-12-12", dias: {}, meses: { "2026-10": { "calendar.casa": { e: 10, f: 7, pes: {}, d: { t: 9, a: 0, p: 1, min: 0 } } }, "2026-11": { "calendar.casa": { e: 10, f: 9, pes: {}, d: { t: 10, a: 0, p: 0, min: 0 } } } } };
    for (let x = "2026-11-13"; x <= "2026-12-12"; x = sumDays(x, 1)) h.dias[x] = { "calendar.casa": { e: 2, f: 2, pes: { Ana: { r: 1, m: 0 }, Beto: { r: 0, m: 1 } }, d: { t: 1, a: x.endsWith("5") ? 1 : 0, p: x.endsWith("7") ? 1 : 0, min: 35 } } };
    const rep = cronologiaReportData({ calendars: [], score: { entries: [point("2026-12-01", "Ana", 10)] }, scoreOn: true, startYmd: "2026-11-13", endYmd: TODAY, dias: 31, historico: h, hoje: TODAY });
    assert.equal(rep.porCal, undefined);
    assert.equal(rep.porDiaSemana, undefined);
    assert.equal(rep.porPeriodo, undefined);
    assert.equal(rep.quemFaz.pessoas.length, 2);
    assert.equal(rep.doses.dias.length, 30);
    assert.equal(rep.mensal.sinal, "bom");
    assert.equal(rep.pontosFrase.frase, "Só Ana fez pontos: 10.");
    const pdf = cronologiaReportPdf(rep, { periodLabel: "30 dias" });
    assert.deepEqual(problems(pdf), [], "marcado para o leitor de tela");
    assert.equal(pdf.subarray(0, 5).toString(), "%PDF-");
    assert.ok(pdf.includes(Buffer.from("Quem faz o qu")));
    assert.ok(pdf.includes(Buffer.from("Doses de rem")));
    assert.ok(pdf.includes(Buffer.from("Pontos por pessoa")));
    assert.ok(!pdf.includes(Buffer.from("Por calend")));
    // ainda juntando: só as frases
    const early = cronologiaReportData({ calendars: [], startYmd: "2026-12-01", endYmd: TODAY, dias: 13, historico: { versao: 1, desde: "2026-12-10", fechado: "2026-12-12", dias: {}, meses: {} }, hoje: TODAY });
    const p2 = cronologiaReportPdf(early, {});
    assert.ok(p2.includes(Buffer.from("fico aparece com 2 semanas")));
    // sem o histórico (um relatório de antes): sem os gráficos dele
    const before = cronologiaReportData({ calendars: [], startYmd: "2026-12-01", endYmd: TODAY, dias: 13 });
    assert.equal(before.quemFaz, undefined);
    assert.ok(!cronologiaReportPdf(before, {}).includes(Buffer.from("Quem faz")));
  });
});

// Os caminhos que faltavam.
describe("o histórico: os caminhos que faltavam", () => {
  it("o calendário sem eventos e o evento sem início não contam; o mês sem chave e as pessoas que não são lista saem do arquivo", () => {
    const d = daysSummary({ calendars: [{ entity_id: "calendar.vazio" }, { entity_id: "calendar.casa", events: [{ uid: "z", summary: "Sem início", description: "#rotina" }] }], checks: {}, desde: "2026-12-10", ate: "2026-12-10", late: 30 });
    assert.deepEqual(d, {}, "nada no dia (o fechar guarda o dia vazio)");
    stashes(dir, "historico", { desde: "2026-12-01", fechado: "2026-12-10", dias: { "2026-12-10": { "calendar.casa": { e: 1, f: 1, pes: 5 } } }, meses: { "": { "calendar.casa": { e: 1 } }, "2026-12": { "calendar.casa": { e: 1, f: 1, pes: "Ana" } } } });
    const h = new History({ banco: bankOf(dir) }).ler();
    assert.deepEqual(h.dias["2026-12-10"]["calendar.casa"].pes, {});
    assert.deepEqual(Object.keys(h.meses), ["2026-12"]);
  });

  it("o backup leva o histórico, e ele volta: até o dia da cópia vale o dela; dali em diante, o daqui", () => {
    const HOME = "calendar.casa";
    const newOne = () => new History({ banco: bankOf(tmpDir("cronologia-grafico-")), log: makeLog() });
    const day = (n) => ({ [HOME]: { e: n, f: n, pes: { Ana: { r: n, m: 0 } }, d: { t: 1, a: 1, p: 0, min: 5 } } });
    const months = (h) => Object.fromEntries(Object.entries(h.ler().meses).map(([m, c]) => [m, c[HOME].f]));
    const a = newOne();
    assert.equal(a.copia(), null, "sem nada ainda");
    a.fechar({ "2026-11-29": day(1), "2026-12-01": day(2), "2026-12-02": day(3) }, "2026-11-29", "2026-12-02");
    const backup = JSON.parse(JSON.stringify(a.copia()));
    // na instalação nova, volta tudo
    const b = newOne();
    assert.equal(b.restaurar(undefined), false);
    assert.equal(b.restaurar(backup), true);
    assert.deepEqual(b.ler(), a.ler());
    // na mesma casa, a semana depois do backup continua; um dia que aqui estava errado volta ao da cópia
    a.fechar({ "2026-12-03": day(10), "2027-01-01": day(20) }, "2026-12-03", "2027-01-01");
    a.dados.dias["2026-12-01"] = day(99);
    a.dados.meses["2026-10"] = day(7);
    a.restaurar(backup);
    assert.deepEqual([a.ler().dias["2026-12-01"][HOME].f, a.ler().dias["2026-12-03"][HOME].f, a.ler().fechado, a.ler().desde], [2, 10, "2027-01-01", "2026-11-29"]);
    assert.deepEqual(months(a), { "2026-10": 7, "2026-11": 1, "2026-12": 15, "2027-01": 20 }, "dezembro: 2 e 3 da cópia, 10 daqui");
    // o que não deu para ler agora não entra vazio na cópia
    const c = newOne();
    c.banco.lerSe = () => { throw new Error("disco"); };
    assert.equal(c.copia(), null);
  });

  it("um mês que veio vazio não quebra os gráficos", () => {
    const g = historyCharts({ versao: 1, desde: "2026-10-01", fechado: "2026-12-12", dias: {}, meses: { "2026-10": { "calendar.casa": { e: 10, f: 8 } }, "2026-11": null } }, { inicio: "2026-11-14", fim: TODAY, hoje: TODAY });
    assert.deepEqual(g.mensal.meses.map((m) => [m.mes, m.pct]), [["2026-10", 80], ["2026-11", null]]);
  });

  it("indicadores: poucas atrasadas são neutras; a conta sem valor soma zero", () => {
    const h = { versao: 1, desde: sumDays(TODAY, -30), fechado: sumDays(TODAY, -1), dias: {}, meses: {} };
    for (let x = h.desde; x < TODAY; x = sumDays(x, 1)) h.dias[x] = { "calendar.casa": { e: 1, f: 1, pes: {}, d: { t: 10, a: x === sumDays(TODAY, -1) ? 1 : 0, p: 0, min: 35 } } };
    const r = indicators({ hoje: TODAY, h, ix: { bills: [{ paid: false, overdue: false, due: sumDays(TODAY, 3) }, { paid: false, overdue: false, due: sumDays(TODAY, 5), value: "R$ x" }] } });
    const it = Object.fromEntries(r.itens.map((i) => [i.id, i]));
    assert.deepEqual([it.doses_atrasadas.valor, it.doses_atrasadas.sinal], [1, "neutro"]);
    assert.deepEqual([it.contas_14_dias.valor, it.contas_14_dias.detalhe], [2, undefined], "sem valor: sem o total");
  });

  // O que vem logo, para o «vence logo» de lá (os ids em _7_dias e _14_dias), com os próximos pelo nome
  it("indicadores: os compromissos dos 7 dias e as manutenções dos 14, com os próximos pelo nome", () => {
    const h = { versao: 1, desde: "", fechado: "", dias: {}, meses: {} };
    const appointments = [
      { titulo: "Viagem para a praia com a família toda", dia: sumDays(TODAY, -1), hora: "09:00" },
      { titulo: "Dentista", dia: TODAY, hora: "15:00" },
      { titulo: "Natação", dia: sumDays(TODAY, 1), hora: "" },
      { titulo: "", dia: sumDays(TODAY, 3), hora: "20:00" },
      { titulo: "Cinema", dia: sumDays(TODAY, 7), hora: "20:00" },
    ];
    const ix = { maint: [
      { state: "ok", days: 14, due: sumDays(TODAY, 14), summary: "Dedetização" },
      { state: "perto", days: 0, due: TODAY, summary: "Limpar a calha" },
      { state: "ok", days: 15, due: sumDays(TODAY, 15), summary: "Trocar a bateria" },
      { state: "perto", days: 2, due: sumDays(TODAY, 2), summary: "" },
      { state: "perto", days: 1, due: sumDays(TODAY, 1), summary: "Revisar o extintor" },
      { state: "vencida", days: -3, due: sumDays(TODAY, -3), summary: "Limpar o ar" },
    ] };
    const r = indicators({ hoje: TODAY, h, ix, compromissos: appointments });
    const it = Object.fromEntries(r.itens.map((i) => [i.id, i]));
    assert.deepEqual(it.compromissos_7_dias, { id: "compromissos_7_dias", titulo: "Compromissos nos próximos 7 dias", valor: 5, unidade: "compromissos", sinal: "neutro", detalhe: "Viagem para a praia com a famí hoje; Dentista hoje às 15:00; Natação amanhã e mais 2" });
    assert.deepEqual(it.manutencoes_14_dias, { id: "manutencoes_14_dias", titulo: "Manutenções nos próximos 14 dias", valor: 4, unidade: "manutenções", sinal: "neutro", detalhe: "Limpar a calha hoje; Revisar o extintor amanhã; (sem título) em 15/12 e mais 1" });
    assert.equal(r.itens.at(-1).id, "compromissos_7_dias", "depois das contas");
    // os ids que o CorrerIA lê no «vence logo»
    assert.ok(["compromissos_7_dias", "manutencoes_14_dias", "contas_14_dias"].every((id) => /_(7|14)_dias$/.test(id) && it[id]));
    // um compromisso sem nome e um calendário que não respondeu: ditos no detalhe; nenhum, só a falta de resposta
    assert.equal(indicators({ hoje: TODAY, h, compromissos: [appointments[3]], semResposta: ["Trabalho"] }).itens.at(-1).detalhe, "(sem título) em 16/12 às 20:00 · sem resposta: Trabalho");
    const nothingVal = indicators({ hoje: TODAY, h, compromissos: [] }).itens.at(-1);
    assert.deepEqual([nothingVal.valor, nothingVal.detalhe], [0, undefined]);
    assert.equal(indicators({ hoje: TODAY, h, compromissos: [], semResposta: ["Trabalho", "Escola"] }).itens.at(-1).detalhe, "sem resposta: Trabalho, Escola");
  });
});
