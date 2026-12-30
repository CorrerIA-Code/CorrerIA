// Peso, pressão e temperatura: as contas (services/measure-rules.js), o que se guarda e o que vem dos sensores (services/measures.js) e a parte da
// folha do médico.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { chaveDe, confere, doPeriodo, grafico, junta, lerEstado, lerNumero, limpaMarcas, limpaMedidas, quando, texto, ultimas } from "../rootfs/app/services/measure-rules.js";
import { Medidas } from "../rootfs/app/services/measures.js";
import { comecos, dadosDaFolha, folhaPdf, pessoasDaFolha } from "../rootfs/app/reports/doctor-sheet.js";

const AGORA = new Date(2026, 11, 20, 15, 30).getTime();
const DIA = 86400000;
const iso = (dias, h = 8) => new Date(new Date(2026, 11, 20 - dias, h, 0)).toISOString();
const med = (id, t, v, dias, w) => ({ id, t, v, ...(w ? { w } : {}), em: iso(dias) });

describe("medidas: as contas", () => {
  it("confere cada tipo, e a pressão dita «12 por 8»", () => {
    assert.deepEqual(confere({ t: "peso", v: 62.4321 }), { t: "peso", v: 62.432 });
    assert.deepEqual(confere({ t: "temperatura", v: 37.84 }), { t: "temperatura", v: 37.8 });
    assert.deepEqual(confere({ t: "pressao", v: 120, w: 80 }), { t: "pressao", v: 120, w: 80 });
    assert.deepEqual(confere({ t: "pressao", v: 12, w: 8 }), { t: "pressao", v: 120, w: 80 });
    assert.deepEqual(confere({ t: "pressao", v: 13.5, w: 8.5 }), { t: "pressao", v: 135, w: 85 });
    assert.match(confere({ t: "peso", v: 900 }).erro, /Peso: de 0,05 a 500 kg/);
    assert.match(confere({ t: "peso", v: NaN }).erro, /Peso/);
    assert.match(confere({ t: "temperatura", v: 98 }).erro, /Temperatura: de 25 a 45 °C/);
    for (const p of [{ v: 80, w: 120 }, { v: 120 }, { v: 120, w: 5 }, { v: 400, w: 80 }]) assert.match(confere({ t: "pressao", ...p }).erro, /a máxima e a mínima/);
    assert.match(confere({ t: "altura", v: 1 }).erro, /Escolha/);
  });
  it("lê o número escrito e diz a medida", () => {
    assert.deepEqual(["62,4", " 62.4 ", "62"].map(lerNumero), [62.4, 62.4, 62]);
    for (const x of ["", "6,2,4", "abc", undefined]) assert.ok(Number.isNaN(lerNumero(x)));
    assert.deepEqual([texto({ t: "peso", v: 62.4 }), texto({ t: "pressao", v: 120, w: 80 }), texto({ t: "temperatura", v: 38 })], ["62,4\u00a0kg", "120/80", "38\u00a0°C"]);
  });
  it("limpa o arquivo: o que não vale sai, na ordem do dia", () => {
    const bom = { Ana: [med("b", "peso", 62, 1), med("a", "peso", 63, 5), { ...med("c", "pressao", 120, 0, 80), de: "cel" }] };
    assert.deepEqual(limpaMedidas(bom).Ana.map((m) => m.id), ["a", "b", "c"]);
    assert.equal(limpaMedidas(bom).Ana[2].de, "cel");
    assert.deepEqual(limpaMedidas({ Ana: [null, med("a", "peso", 9999, 1), { ...med("b", "peso", 60, 1), em: "ontem" }, med("X!", "peso", 60, 1)], " ": [med("a", "peso", 60, 1)], Beto: 3 }), {});
    assert.equal(limpaMedidas({ Ana: [med("a", "peso", 60, 1), med("a", "peso", 61, 2)] }).Ana.length, 1);
    for (const x of [null, [], "x"]) assert.deepEqual(limpaMedidas(x), {});
    assert.deepEqual(limpaMarcas({ "Ana|sensor.peso": "62.4", b: 3, c: "x".repeat(60), ["k".repeat(300)]: "1" }), { "Ana|sensor.peso": "62.4" });
    assert.deepEqual(limpaMarcas(null), {});
  });
  it("junta: a mesma no mesmo minuto não entra duas vezes", () => {
    const a = junta([], { t: "peso", v: 62, em: AGORA + 5000 }, "a");
    const b = junta(a.lista, { t: "peso", v: 62, em: AGORA + 20000 }, "b");
    assert.deepEqual([b.igual, b.medida.id, b.lista.length], [true, "a", 1]);
    assert.equal(junta(a.lista, { t: "peso", v: 62, em: AGORA - DIA, de: "cel" }, "c").lista[0].de, "cel");
    assert.throws(() => junta([], { t: "peso", v: 0, em: AGORA }, "a"), /Peso/);
  });
  it("as últimas, o período e quando foi", () => {
    const l = [med("a", "peso", 63, 40), med("b", "pressao", 120, 3, 80), med("c", "peso", 62, 2)];
    assert.deepEqual(ultimas(l).map((m) => m.id), ["c", "b"]);
    assert.deepEqual(doPeriodo(l, "peso", 30, AGORA).map((m) => m.id), ["c"]);
    assert.equal(doPeriodo(l, "peso", 0, AGORA).length, 2);
    assert.deepEqual([quando(iso(0), AGORA), quando(iso(1), AGORA), quando(iso(3), AGORA), quando(iso(3), AGORA, true), quando(iso(400), AGORA)], ["hoje às 08:00", "ontem às 08:00", "17/12", "17/12 às 08:00", "15/11/2025"]);
    assert.equal(chaveDe({ "Ana Lua": [] }, "ana lua"), "Ana Lua");
    assert.equal(chaveDe({}, " Beto "), "Beto");
  });
  it("o gráfico: a escala redonda, duas linhas na pressão e o dia em que o remédio começou", () => {
    assert.equal(grafico([med("a", "peso", 62, 1)]), null);
    const g = grafico([med("a", "peso", 63.2, 40), med("b", "peso", 62, 20), med("c", "peso", 61.1, 0)], [{ nome: "Aurorix", desde: "2026-11-30" }, { nome: "Antigo", desde: "2026-01-01" }]);
    assert.deepEqual([g.linhas.length, g.linhas[0][0].x, g.linhas[0][2].x], [1, 0, 1]);
    assert.deepEqual(g.escala.map((e) => e.n), ["61", "62", "63", "64"]);
    assert.deepEqual([g.escala[0].y, g.escala[3].y], [1, 0]);
    assert.deepEqual(g.marcas.map((m) => m.nome), ["Aurorix"]);
    assert.ok(g.marcas[0].x > 0.4 && g.marcas[0].x < 0.6);
    const p = grafico([med("a", "pressao", 120, 1, 80), med("b", "pressao", 130, 0, 85)], [{ nome: "B", desde: "2026-12-19" }, { nome: "A", desde: "2026-12-19" }]);
    assert.equal(p.linhas.length, 2);
    assert.deepEqual(p.marcas.map((m) => m.nome), ["A", "B"]);
    // tudo igual, e no mesmo minuto: uma linha no meio, sem dividir por zero
    const r = grafico([med("a", "temperatura", 37, 0), med("b", "temperatura", 37, 0)]);
    assert.ok(r.linhas[0].every((q) => q.x === 0.5 && Number.isFinite(q.y)));
    assert.ok(r.escala.length >= 2);
  });
});

// ------------------------------------------------------------------ o que vem dos sensores

const ent = (id, unique, extra = {}) => ({ entity_id: `sensor.${id}`, platform: "mobile_app", device_id: "ap1", unique_id: `9f_${unique}`, ...extra });
const est = (id, state, un, date) => ({ entity_id: `sensor.${id}`, state: String(state), attributes: { unit_of_measurement: un, ...(date ? { date } : {}) } });

function casa({ sensores = {}, app = { on: true, celular: true, ...(sensores ? { sensores } : {}) }, ents = [], estados = [], medidas = {}, marcas = {} } = {}) {
  const store = { data: { app: { medidas: app }, medidas, medidas_cel: marcas }, gravou: 0, save: () => store.gravou++, setApp: (p) => Object.assign(store.data.app, p) };
  const home = { mudou: 0, changed: () => home.mudou++, trackerDevices: new Map([["device_tracker.fone", { id: "ap1", mobile: true }]]), persons: new Map([["person.ana", { name: "Ana", trackers: ["device_tracker.fone"] }]]) };
  const ha = { pedidos: 0, send: async (m) => (ha.pedidos++, m.type === "get_states" ? estados : ents) };
  const avisos = [];
  return { m: new Medidas({ ha, store, home, log: { warn: (x) => avisos.push(x) }, espera: 5 }), store, home, ha, avisos, estados };
}

describe("medidas: guardar", () => {
  it("anota, troca pelo id, apaga e volta", () => {
    const { m, store, home } = casa();
    const a = m.anota("Ana", { t: "peso", v: 62.4 }, AGORA);
    assert.equal(a.em, new Date(AGORA).toISOString());
    assert.equal(m.anota("ana", { t: "peso", v: 63, em: iso(1), id: a.id }, AGORA).id, a.id);
    assert.deepEqual(m.de("ANA").map((x) => x.v), [63]);
    assert.deepEqual([store.gravou, home.mudou], [2, 2]);
    m.anota("Ana", { t: "peso", v: 63, em: iso(1) }, AGORA); // igual
    assert.equal(store.gravou, 2);
    const b = m.anota("Ana", { t: "temperatura", v: 38 }, AGORA);
    assert.deepEqual(m.apaga("Ana", a.id), { ...a, v: 63, em: iso(1) });
    assert.deepEqual(m.apaga("Ana", b.id), b);
    assert.deepEqual(m.todas, {});
    assert.deepEqual(m.de("Ana"), []);
    assert.throws(() => m.apaga("Ana", "zz"), /já não está/);
    assert.throws(() => m.anota(" ", { t: "peso", v: 60 }, AGORA), /De quem/);
    assert.throws(() => m.anota("Ana", { t: "peso", v: 60, em: iso(-1) }, AGORA), /depois de agora/);
    assert.throws(() => m.anota("Ana", { t: "peso", v: 60, em: "ontem" }, AGORA), /depois de agora/);
  });
  it("o índice: a última de cada tipo, e nada com a opção desligada", () => {
    const { m, store } = casa({ medidas: { Ana: [med("a", "peso", 63, 90), med("b", "pressao", 120, 1, 80)] } });
    assert.deepEqual(m.indice(AGORA), { pessoas: [{ quem: "Ana", ultimas: [{ t: "pressao", v: 120, w: 80, em: iso(1), recente: true }, { t: "peso", v: 63, em: iso(90) }] }] });
    store.data.app.medidas = { on: true, celular: false };
    assert.ok(!("sumiram" in m.indice(AGORA)));
    store.data.app.medidas = null;
    assert.equal(m.indice(AGORA), null);
  });
});

describe("medidas: dos sensores escolhidos", () => {
  const PESO = { Ana: { peso: "sensor.peso" } };
  it("lê cada unidade", () => {
    assert.deepEqual(lerEstado("peso", est("p", 62400, "g", "2026-12-20T10:00:00Z")), { n: 62.4, em: Date.parse("2026-12-20T10:00:00Z") });
    assert.equal(Math.round(lerEstado("peso", est("p", 137.5, "lb")).n), 62);
    assert.equal(Math.round(lerEstado("peso", est("p", 2200, "oz")).n), 62);
    assert.equal(Math.round(lerEstado("peso", est("p", 10, "st")).n), 64);
    assert.equal(Math.round(lerEstado("temperatura", est("t", 100.4, "°F")).n), 38);
    assert.equal(Math.round(lerEstado("temperatura", est("t", 311.15, "K")).n), 38);
    assert.deepEqual([["kPa", 16], ["cbar", 16], ["bar", 0.16], ["psi", 2.32]].map(([u, n]) => Math.round(lerEstado("pressao", est("p", n, u)).n)), [120, 120, 120, 120]);
    assert.deepEqual(lerEstado("peso", { state: "62" }), { n: 62, em: null });
    for (const x of [null, est("p", "unavailable", "kg"), est("p", "", "kg"), est("p", 62, "metros"), est("p", "abc", "kg")]) assert.equal(lerEstado("peso", x), null);
  });
  it("o Android diz o dia: entra com ele, uma vez só, e a apagada não volta", async () => {
    const c = casa({ sensores: PESO, estados: [est("peso", 62400, "g", iso(2))] });
    await c.m.tick(AGORA);
    assert.deepEqual(c.m.de("Ana").map((x) => [x.v, x.em, x.de]), [[62.4, iso(2), "cel"]]);
    assert.deepEqual(c.m.indice(AGORA).sumiram, []);
    c.m.apaga("Ana", c.m.de("Ana")[0].id);
    await c.m.tick(AGORA + 2 * 3600000);
    assert.deepEqual(c.m.de("Ana"), []);
    await c.m.tick(AGORA + 2 * 3600000 + 1000); // antes de 1 hora, não lê de novo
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
    const c = casa({ sensores: { Ana: { maxima: "sensor.s", minima: "sensor.d" } }, estados: [est("s", 120, "mmHg", iso(2)), est("d", 80, "mmHg", iso(2))] });
    await c.m.tick(AGORA);
    c.m.estado("sensor.s", est("s", 131, "mmHg", iso(1)));
    c.m.guarda("Ana", "pressao", AGORA); // só a máxima chegou
    assert.equal(c.m.de("Ana").length, 1);
    c.m.estado("sensor.d", est("d", 86, "mmHg", iso(1)));
    await new Promise((ok) => setTimeout(ok, 40));
    assert.deepEqual(c.m.de("Ana").map((x) => `${x.v}/${x.w}`), ["120/80", "131/86"]);
  });
  it("sem o dia: a primeira só marca, a que muda entra agora; o mesmo sensor pode ser de um pet", async () => {
    const c = casa({ sensores: { Mimi: { peso: "sensor.balanca" } }, estados: [est("balanca", 4.2, "kg")] });
    await c.m.tick(AGORA);
    assert.deepEqual(c.m.de("Mimi"), []);
    c.m.estados.set("sensor.balanca", est("balanca", 4.4, "kg"));
    c.m.guarda("Mimi", "peso", AGORA);
    c.m.guarda("Mimi", "peso", AGORA + 1000);
    assert.deepEqual(c.m.de("Mimi").map((x) => [x.v, x.em]), [[4.4, new Date(AGORA).toISOString()]]);
  });
  it("desligada ou com número absurdo, nada entra; o sensor que saiu da casa é dito", async () => {
    const off = casa({ app: { on: true, celular: false, sensores: PESO } });
    await off.m.tick(AGORA);
    assert.equal(off.ha.pedidos, 0);
    assert.equal(off.m.estado("sensor.peso", est("peso", 62, "kg")), false);
    const c = casa({ sensores: { Ana: { peso: "sensor.peso", temperatura: "sensor.t" } }, estados: [est("peso", 900, "kg", iso(1))] });
    await c.m.tick(AGORA);
    assert.match(c.avisos[0], /Medida do celular: Peso/);
    assert.deepEqual([c.m.todas, c.m.indice(AGORA).sumiram], [{}, [{ quem: "Ana", campo: "temperatura" }]]);
    const vazio = casa({ sensores: PESO });
    vazio.ha.send = async () => null;
    await vazio.m.tick(AGORA);
    assert.equal(vazio.m.estados.size, 0);
  });
  it("o sensor que mudou de id leva a escolha e a marca", async () => {
    const c = casa({ sensores: PESO, estados: [est("peso", 62, "kg", iso(2))] });
    await c.m.tick(AGORA);
    c.m.trocou("sensor.nada", "sensor.x");
    c.m.trocou("sensor.peso", "sensor.peso_novo");
    assert.deepEqual(c.m.opcoes().sensores, { Ana: { peso: "sensor.peso_novo" } });
    assert.equal(c.store.data.medidas_cel["Ana|sensor.peso_novo"], iso(2));
  });
  it("quem já usava: os sensores achados pelo nome ficam escolhidos, e a última medida não entra de novo", async () => {
    const ents = [ent("peso", "health_connect_weight"), ent("s", "health_connect_systolic_blood_pressure"), ent("d", "health_connect_diastolic_blood_pressure"), ent("p2", "health_body_mass", { device_id: "ap2" })];
    const c = casa({ sensores: null, ents, estados: [est("peso", 62, "kg", iso(2))], marcas: { "ap1|peso": iso(2) } });
    let avisou = 0;
    c.home.onPrefs = () => avisou++;
    c.home.trackerDevices = null;
    await c.m.tick(AGORA);
    assert.equal(c.m.opcoes().sensores, undefined, "sem saber de quem é cada celular, espera");
    c.home.trackerDevices = new Map([["device_tracker.fone", { id: "ap1", mobile: true }]]);
    await c.m.tick(AGORA + 20000);
    assert.deepEqual(c.m.opcoes(), { on: true, celular: true, sensores: { Ana: { peso: "sensor.peso", maxima: "sensor.s", minima: "sensor.d" } } }, "o celular sem dono não entra");
    assert.deepEqual([c.m.de("Ana"), avisou], [[], 1]);
    await c.m.tick(AGORA + 2 * 3600000);
    assert.equal(avisou, 1, "uma vez só");
  });
});

// ------------------------------------------------------------------ a folha do médico

describe("medidas: na folha do médico", () => {
  const nomeDoCal = () => "Casa";
  const dose = (dias, nome = "Aurorix") => ({ cal: "calendar.r", raw: { uid: "r", summary: nome, start: iso(dias) }, k: { kind: "remedio", who: "Ana", dose: "50 mg" }, key: `r|${dias}`, start: new Date(iso(dias)).getTime(), allDay: false });
  const medidas = [med("a", "peso", 63, 25), med("b", "peso", 62, 3), med("c", "temperatura", 38, 1), med("d", "peso", 70, 200)];
  it("quem só tem medida também aparece, e o começo de cada remédio", () => {
    assert.deepEqual(pessoasDaFolha({ ocorrencias: [dose(1)], nomeDoCal, medidas: { ana: medidas, Beto: medidas } }).map((p) => p.nome), ["Ana", "Beto"]);
    const ocorrencias = [dose(8), dose(10), dose(9), dose(-1), dose(-5, "Novo"), dose(-6, "Novo")];
    assert.deepEqual(comecos({ ocorrencias, nomeDoCal, quem: "ana", lido: AGORA - 120 * DIA, hoje: "2026-12-20" }), [{ nome: "Aurorix 50 mg", desde: "2026-12-10" }]);
    assert.deepEqual(comecos({ ocorrencias, nomeDoCal, quem: "Beto", lido: AGORA - 120 * DIA }), []);
  });
  it("os dados e o PDF: com remédio, só com medida, e muitas", () => {
    const base = { checks: {}, nomeDoCal, quem: "Ana", dias: 30, agora: AGORA, lido: AGORA - 120 * DIA };
    const f = dadosDaFolha({ ...base, ocorrencias: [dose(10), dose(9), dose(-1)], medidas });
    assert.deepEqual(f.medidas.map((m) => [m.t, m.lista.length]), [["peso", 2], ["temperatura", 1]]);
    const pdf = folhaPdf(f, { now: new Date(AGORA) });
    assert.ok(pdf.length > 1500);
    const so = dadosDaFolha({ ...base, ocorrencias: [], medidas });
    assert.deepEqual([so.emUso.length, so.parou.length, so.comecos.length], [0, 0, 0]);
    assert.ok(folhaPdf(so).length > 1000);
    const muitas = Array.from({ length: 300 }, (_, i) => ({ id: `m${i}`, t: "pressao", v: 120 + (i % 9), w: 80, em: new Date(AGORA - i * 3600000).toISOString() })).reverse();
    assert.ok(folhaPdf(dadosDaFolha({ ...base, ocorrencias: [], medidas: muitas })).length > 5000);
    assert.deepEqual(dadosDaFolha({ ...base, ocorrencias: [] }).medidas, []);
  });
});
