// Peso, pressão e temperatura: as contas (services/measure-rules.js), o que se guarda e o que vem dos sensores (services/measures.js) e a parte da
// folha do médico.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { keyOf, checks, ofPeriod, chart, merge, readState, readNumber, cleanMarks, cleanMeasures, when, text, latest } from "../rootfs/app/services/measure-rules.js";
import { Measurements } from "../rootfs/app/services/measures.js";
import { beginnings, sheetData, pdfSheet, sheetPeople } from "../rootfs/app/reports/doctor-sheet.js";

const NOW = new Date(2026, 11, 20, 15, 30).getTime();
const DAY = 86400000;
const iso = (days, h = 8) => new Date(new Date(2026, 11, 20 - days, h, 0)).toISOString();
const med = (id, t, v, days, w) => ({ id, t, v, ...(w ? { w } : {}), em: iso(days) });

describe("medidas: as contas", () => {
  it("confere cada tipo, e a pressão dita «12 por 8»", () => {
    assert.deepEqual(checks({ t: "peso", v: 62.4321 }), { t: "peso", v: 62.432 });
    assert.deepEqual(checks({ t: "temperatura", v: 37.84 }), { t: "temperatura", v: 37.8 });
    assert.deepEqual(checks({ t: "pressao", v: 120, w: 80 }), { t: "pressao", v: 120, w: 80 });
    assert.deepEqual(checks({ t: "pressao", v: 12, w: 8 }), { t: "pressao", v: 120, w: 80 });
    assert.deepEqual(checks({ t: "pressao", v: 13.5, w: 8.5 }), { t: "pressao", v: 135, w: 85 });
    assert.match(checks({ t: "peso", v: 900 }).erro, /Peso: de 0,05 a 500 kg/);
    assert.match(checks({ t: "peso", v: NaN }).erro, /Peso/);
    assert.match(checks({ t: "temperatura", v: 98 }).erro, /Temperatura: de 25 a 45 °C/);
    for (const p of [{ v: 80, w: 120 }, { v: 120 }, { v: 120, w: 5 }, { v: 400, w: 80 }]) assert.match(checks({ t: "pressao", ...p }).erro, /a máxima e a mínima/);
    assert.match(checks({ t: "altura", v: 1 }).erro, /Escolha/);
  });
  it("lê o número escrito e diz a medida", () => {
    assert.deepEqual(["62,4", " 62.4 ", "62"].map(readNumber), [62.4, 62.4, 62]);
    for (const x of ["", "6,2,4", "abc", undefined]) assert.ok(Number.isNaN(readNumber(x)));
    assert.deepEqual([text({ t: "peso", v: 62.4 }), text({ t: "pressao", v: 120, w: 80 }), text({ t: "temperatura", v: 38 })], ["62,4\u00a0kg", "120/80", "38\u00a0°C"]);
  });
  it("limpa o arquivo: o que não vale sai, na ordem do dia", () => {
    const bom = { Ana: [med("b", "peso", 62, 1), med("a", "peso", 63, 5), { ...med("c", "pressao", 120, 0, 80), de: "cel" }] };
    assert.deepEqual(cleanMeasures(bom).Ana.map((m) => m.id), ["a", "b", "c"]);
    assert.equal(cleanMeasures(bom).Ana[2].de, "cel");
    assert.deepEqual(cleanMeasures({ Ana: [null, med("a", "peso", 9999, 1), { ...med("b", "peso", 60, 1), em: "ontem" }, med("X!", "peso", 60, 1)], " ": [med("a", "peso", 60, 1)], Beto: 3 }), {});
    assert.equal(cleanMeasures({ Ana: [med("a", "peso", 60, 1), med("a", "peso", 61, 2)] }).Ana.length, 1);
    for (const x of [null, [], "x"]) assert.deepEqual(cleanMeasures(x), {});
    assert.deepEqual(cleanMarks({ "Ana|sensor.peso": "62.4", b: 3, c: "x".repeat(60), ["k".repeat(300)]: "1" }), { "Ana|sensor.peso": "62.4" });
    assert.deepEqual(cleanMarks(null), {});
  });
  it("junta: a mesma no mesmo minuto não entra duas vezes", () => {
    const a = merge([], { t: "peso", v: 62, em: NOW + 5000 }, "a");
    const b = merge(a.lista, { t: "peso", v: 62, em: NOW + 20000 }, "b");
    assert.deepEqual([b.igual, b.medida.id, b.lista.length], [true, "a", 1]);
    assert.equal(merge(a.lista, { t: "peso", v: 62, em: NOW - DAY, de: "cel" }, "c").lista[0].de, "cel");
    assert.throws(() => merge([], { t: "peso", v: 0, em: NOW }, "a"), /Peso/);
  });
  it("as últimas, o período e quando foi", () => {
    const l = [med("a", "peso", 63, 40), med("b", "pressao", 120, 3, 80), med("c", "peso", 62, 2)];
    assert.deepEqual(latest(l).map((m) => m.id), ["c", "b"]);
    assert.deepEqual(ofPeriod(l, "peso", 30, NOW).map((m) => m.id), ["c"]);
    assert.equal(ofPeriod(l, "peso", 0, NOW).length, 2);
    assert.deepEqual([when(iso(0), NOW), when(iso(1), NOW), when(iso(3), NOW), when(iso(3), NOW, true), when(iso(400), NOW)], ["hoje às 08:00", "ontem às 08:00", "17/12", "17/12 às 08:00", "15/11/2025"]);
    assert.equal(keyOf({ "Ana Lua": [] }, "ana lua"), "Ana Lua");
    assert.equal(keyOf({}, " Beto "), "Beto");
    // o nome comprido fica inteiro, como na família; o de antes, com 40 letras, continua sendo achado
    const long = "Maria Aparecida da Conceição dos Santos de Oliveira";
    assert.equal(keyOf({}, long), long);
    assert.equal(keyOf({ [long.slice(0, 40)]: [] }, long), long.slice(0, 40));
  });
  it("o gráfico: a escala redonda, duas linhas na pressão e o dia em que o remédio começou", () => {
    assert.equal(chart([med("a", "peso", 62, 1)]), null);
    const g = chart([med("a", "peso", 63.2, 40), med("b", "peso", 62, 20), med("c", "peso", 61.1, 0)], [{ nome: "Aurorix", desde: "2026-11-30" }, { nome: "Antigo", desde: "2026-01-01" }]);
    assert.deepEqual([g.linhas.length, g.linhas[0][0].x, g.linhas[0][2].x], [1, 0, 1]);
    assert.deepEqual(g.escala.map((e) => e.n), ["61", "62", "63", "64"]);
    assert.deepEqual([g.escala[0].y, g.escala[3].y], [1, 0]);
    assert.deepEqual(g.marcas.map((m) => m.nome), ["Aurorix"]);
    assert.ok(g.marcas[0].x > 0.4 && g.marcas[0].x < 0.6);
    const p = chart([med("a", "pressao", 120, 1, 80), med("b", "pressao", 130, 0, 85)], [{ nome: "B", desde: "2026-12-19" }, { nome: "A", desde: "2026-12-19" }]);
    assert.equal(p.linhas.length, 2);
    assert.deepEqual(p.marcas.map((m) => m.nome), ["A", "B"]);
    // tudo igual, e no mesmo minuto: uma linha no meio, sem dividir por zero
    const r = chart([med("a", "temperatura", 37, 0), med("b", "temperatura", 37, 0)]);
    assert.ok(r.linhas[0].every((q) => q.x === 0.5 && Number.isFinite(q.y)));
    assert.ok(r.escala.length >= 2);
  });
});

// ------------------------------------------------------------------ o que vem dos sensores

const ent = (id, unique, extra = {}) => ({ entity_id: `sensor.${id}`, platform: "mobile_app", device_id: "ap1", unique_id: `9f_${unique}`, ...extra });
const est = (id, state, unit, date) => ({ entity_id: `sensor.${id}`, state: String(state), attributes: { unit_of_measurement: unit, ...(date ? { date } : {}) } });

function home({ sensores: sensorList = {}, app = { on: true, celular: true, ...(sensorList ? { sensores: sensorList } : {}) }, ents = [], estados: states = [], medidas: measurements = {}, marcas: brands = {} } = {}) {
  const store = { data: { app: { medidas: app }, medidas: measurements, medidas_cel: brands }, gravou: 0, save: () => store.gravou++, setApp: (p) => Object.assign(store.data.app, p) };
  const home = { mudou: 0, changed: () => home.mudou++, trackerDevices: new Map([["device_tracker.fone", { id: "ap1", mobile: true }]]), persons: new Map([["person.ana", { name: "Ana", trackers: ["device_tracker.fone"] }]]) };
  const ha = { pedidos: 0, send: async (m) => (ha.pedidos++, m.type === "get_states" ? states : ents) };
  const notices = [];
  return { m: new Measurements({ ha, store, home, log: { warn: (x) => notices.push(x) }, espera: 5 }), store, home, ha, avisos: notices, estados: states };
}

describe("medidas: guardar", () => {
  it("anota, troca pelo id, apaga e volta", () => {
    const { m, store, home: house } = home();
    const a = m.notesDown("Ana", { t: "peso", v: 62.4 }, NOW);
    assert.equal(a.em, new Date(NOW).toISOString());
    assert.equal(m.notesDown("ana", { t: "peso", v: 63, em: iso(1), id: a.id }, NOW).id, a.id);
    assert.deepEqual(m.de("ANA").map((x) => x.v), [63]);
    assert.deepEqual([store.gravou, house.mudou], [2, 2]);
    m.notesDown("Ana", { t: "peso", v: 63, em: iso(1) }, NOW); // igual
    assert.equal(store.gravou, 2);
    const b = m.notesDown("Ana", { t: "temperatura", v: 38 }, NOW);
    assert.deepEqual(m.apaga("Ana", a.id), { ...a, v: 63, em: iso(1) });
    assert.deepEqual(m.apaga("Ana", b.id), b);
    assert.deepEqual(m.todas, {});
    assert.deepEqual(m.de("Ana"), []);
    assert.throws(() => m.apaga("Ana", "zz"), /já não está/);
    assert.throws(() => m.notesDown(" ", { t: "peso", v: 60 }, NOW), /De quem/);
    assert.throws(() => m.notesDown("Ana", { t: "peso", v: 60, em: iso(-1) }, NOW), /depois de agora/);
    assert.throws(() => m.notesDown("Ana", { t: "peso", v: 60, em: "ontem" }, NOW), /depois de agora/);
  });
  it("o índice: a última de cada tipo, e nada com a opção desligada", () => {
    const { m, store } = home({ medidas: { Ana: [med("a", "peso", 63, 90), med("b", "pressao", 120, 1, 80)] } });
    assert.deepEqual(m.indice(NOW), { pessoas: [{ quem: "Ana", ultimas: [{ t: "pressao", v: 120, w: 80, em: iso(1), recente: true }, { t: "peso", v: 63, em: iso(90) }] }] });
    store.data.app.medidas = { on: true, celular: false };
    assert.ok(!("sumiram" in m.indice(NOW)));
    store.data.app.medidas = null;
    assert.equal(m.indice(NOW), null);
  });
});

describe("medidas: dos sensores escolhidos", () => {
  const WEIGHT = { Ana: { peso: "sensor.peso" } };
  it("lê cada unidade", () => {
    assert.deepEqual(readState("peso", est("p", 62400, "g", "2026-12-20T10:00:00Z")), { n: 62.4, em: Date.parse("2026-12-20T10:00:00Z") });
    assert.equal(Math.round(readState("peso", est("p", 137.5, "lb")).n), 62);
    assert.equal(Math.round(readState("peso", est("p", 2200, "oz")).n), 62);
    assert.equal(Math.round(readState("peso", est("p", 10, "st")).n), 64);
    assert.equal(Math.round(readState("temperatura", est("t", 100.4, "°F")).n), 38);
    assert.equal(Math.round(readState("temperatura", est("t", 311.15, "K")).n), 38);
    assert.deepEqual([["kPa", 16], ["cbar", 16], ["bar", 0.16], ["psi", 2.32]].map(([u, n]) => Math.round(readState("pressao", est("p", n, u)).n)), [120, 120, 120, 120]);
    assert.deepEqual(readState("peso", { state: "62" }), { n: 62, em: null });
    for (const x of [null, est("p", "unavailable", "kg"), est("p", "", "kg"), est("p", 62, "metros"), est("p", "abc", "kg")]) assert.equal(readState("peso", x), null);
  });
  it("o Android diz o dia: entra com ele, uma vez só, e a apagada não volta", async () => {
    const c = home({ sensores: WEIGHT, estados: [est("peso", 62400, "g", iso(2))] });
    await c.m.tick(NOW);
    assert.deepEqual(c.m.de("Ana").map((x) => [x.v, x.em, x.de]), [[62.4, iso(2), "cel"]]);
    assert.deepEqual(c.m.indice(NOW).sumiram, []);
    c.m.apaga("Ana", c.m.de("Ana")[0].id);
    await c.m.tick(NOW + 2 * 3600000);
    assert.deepEqual(c.m.de("Ana"), []);
    await c.m.tick(NOW + 2 * 3600000 + 1000); // antes de 1 hora, não lê de novo
    assert.equal(c.ha.pedidos, 2);
    assert.equal(c.m.estado("sensor.outro", est("outro", 62000, "g", iso(1))), false);
    assert.equal(c.m.estado("sensor.peso", est("peso", 62000, "g", iso(1))), true);
    await new Promise((ok) => setTimeout(ok, 40));
    assert.deepEqual(c.m.de("Ana").map((x) => x.v), [62]);
    c.m.estado("sensor.peso", est("peso", 70000, "g", iso(5))); // mais antiga que a última
    await new Promise((ok) => setTimeout(ok, 40));
    assert.equal(c.m.de("Ana").length, 1);
  });
  it("a pressão espera as duas, da mesma vez", async () => {
    const c = home({ sensores: { Ana: { maxima: "sensor.s", minima: "sensor.d" } }, estados: [est("s", 120, "mmHg", iso(2)), est("d", 80, "mmHg", iso(2))] });
    await c.m.tick(NOW);
    c.m.estado("sensor.s", est("s", 131, "mmHg", iso(1)));
    c.m.guarda("Ana", "pressao", NOW); // só a máxima chegou
    assert.equal(c.m.de("Ana").length, 1);
    c.m.estado("sensor.d", est("d", 86, "mmHg", iso(1)));
    await new Promise((ok) => setTimeout(ok, 40));
    assert.deepEqual(c.m.de("Ana").map((x) => `${x.v}/${x.w}`), ["120/80", "131/86"]);
  });
  it("sem o dia: a primeira só marca, a que muda entra agora; o mesmo sensor pode ser de um pet", async () => {
    const c = home({ sensores: { Mimi: { peso: "sensor.balanca" } }, estados: [est("balanca", 4.2, "kg")] });
    await c.m.tick(NOW);
    assert.deepEqual(c.m.de("Mimi"), []);
    c.m.estados.set("sensor.balanca", est("balanca", 4.4, "kg"));
    c.m.guarda("Mimi", "peso", NOW);
    c.m.guarda("Mimi", "peso", NOW + 1000);
    assert.deepEqual(c.m.de("Mimi").map((x) => [x.v, x.em]), [[4.4, new Date(NOW).toISOString()]]);
  });
  it("desligada ou com número absurdo, nada entra; o sensor que saiu da casa é dito", async () => {
    const off = home({ app: { on: true, celular: false, sensores: WEIGHT } });
    await off.m.tick(NOW);
    assert.equal(off.ha.pedidos, 0);
    assert.equal(off.m.estado("sensor.peso", est("peso", 62, "kg")), false);
    const c = home({ sensores: { Ana: { peso: "sensor.peso", temperatura: "sensor.t" } }, estados: [est("peso", 900, "kg", iso(1))] });
    await c.m.tick(NOW);
    assert.match(c.avisos[0], /Medida do celular: Peso/);
    assert.deepEqual([c.m.todas, c.m.indice(NOW).sumiram], [{}, [{ quem: "Ana", campo: "temperatura" }]]);
    const empty = home({ sensores: WEIGHT });
    empty.ha.send = async () => null;
    await empty.m.tick(NOW);
    assert.equal(empty.m.estados.size, 0);
  });
  it("o sensor que mudou de id leva a escolha e a marca", async () => {
    const c = home({ sensores: WEIGHT, estados: [est("peso", 62, "kg", iso(2))] });
    await c.m.tick(NOW);
    c.m.trocou("sensor.nada", "sensor.x");
    c.m.trocou("sensor.peso", "sensor.peso_novo");
    assert.deepEqual(c.m.opcoes().sensores, { Ana: { peso: "sensor.peso_novo" } });
    assert.equal(c.store.data.medidas_cel["Ana|sensor.peso_novo"], iso(2));
  });
  it("quem já usava: os sensores achados pelo nome ficam escolhidos, e a última medida não entra de novo", async () => {
    const ents = [ent("peso", "health_connect_weight"), ent("s", "health_connect_systolic_blood_pressure"), ent("d", "health_connect_diastolic_blood_pressure"), ent("p2", "health_body_mass", { device_id: "ap2" })];
    const c = home({ sensores: null, ents, estados: [est("peso", 62, "kg", iso(2))], marcas: { "ap1|peso": iso(2) } });
    let didNotify = 0;
    c.home.onPrefs = () => didNotify++;
    c.home.trackerDevices = null;
    await c.m.tick(NOW);
    assert.equal(c.m.opcoes().sensores, undefined, "sem saber de quem é cada celular, espera");
    c.home.trackerDevices = new Map([["device_tracker.fone", { id: "ap1", mobile: true }]]);
    await c.m.tick(NOW + 20000);
    assert.deepEqual(c.m.opcoes(), { on: true, celular: true, sensores: { Ana: { peso: "sensor.peso", maxima: "sensor.s", minima: "sensor.d" } } }, "o celular sem dono não entra");
    assert.deepEqual([c.m.de("Ana"), didNotify], [[], 1]);
    await c.m.tick(NOW + 2 * 3600000);
    assert.equal(didNotify, 1, "uma vez só");
  });
});

// ------------------------------------------------------------------ a folha do médico

describe("medidas: na folha do médico", () => {
  const nameOfCal = () => "Casa";
  const dose = (days, name = "Aurorix") => ({ cal: "calendar.r", raw: { uid: "r", summary: name, start: iso(days) }, k: { kind: "remedio", who: "Ana", dose: "50 mg" }, key: `r|${days}`, start: new Date(iso(days)).getTime(), allDay: false });
  const measurements = [med("a", "peso", 63, 25), med("b", "peso", 62, 3), med("c", "temperatura", 38, 1), med("d", "peso", 70, 200)];
  it("quem só tem medida também aparece, e o começo de cada remédio", () => {
    assert.deepEqual(sheetPeople({ ocorrencias: [dose(1)], nomeDoCal: nameOfCal, medidas: { ana: measurements, Beto: measurements } }).map((p) => p.nome), ["Ana", "Beto"]);
    const instances = [dose(8), dose(10), dose(9), dose(-1), dose(-5, "Novo"), dose(-6, "Novo")];
    assert.deepEqual(beginnings({ ocorrencias: instances, nomeDoCal: nameOfCal, quem: "ana", lido: NOW - 120 * DAY, hoje: "2026-12-20" }), [{ nome: "Aurorix 50 mg", desde: "2026-12-10" }]);
    assert.deepEqual(beginnings({ ocorrencias: instances, nomeDoCal: nameOfCal, quem: "Beto", lido: NOW - 120 * DAY }), []);
  });
  it("os dados e o PDF: com remédio, só com medida, e muitas", () => {
    const base = { checks: {}, nomeDoCal: nameOfCal, quem: "Ana", dias: 30, agora: NOW, lido: NOW - 120 * DAY };
    const f = sheetData({ ...base, ocorrencias: [dose(10), dose(9), dose(-1)], medidas: measurements });
    assert.deepEqual(f.medidas.map((m) => [m.t, m.lista.length]), [["peso", 2], ["temperatura", 1]]);
    const pdf = pdfSheet(f, { now: new Date(NOW) });
    assert.ok(pdf.length > 1500);
    const so = sheetData({ ...base, ocorrencias: [], medidas: measurements });
    assert.deepEqual([so.emUso.length, so.parou.length, so.comecos.length], [0, 0, 0]);
    assert.ok(pdfSheet(so).length > 1000);
    const manyList = Array.from({ length: 300 }, (_, i) => ({ id: `m${i}`, t: "pressao", v: 120 + (i % 9), w: 80, em: new Date(NOW - i * 3600000).toISOString() })).reverse();
    assert.ok(pdfSheet(sheetData({ ...base, ocorrencias: [], medidas: manyList })).length > 5000);
    assert.deepEqual(sheetData({ ...base, ocorrencias: [] }).medidas, []);
  });
});
