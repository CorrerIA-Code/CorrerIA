// Integração: o que a ficha de um remédio, as medidas, os voos, o Lembrar alguém e o Selecionar das Rotinas pedem ao servidor de verdade, contra o
// Home Assistant simulado e uma AirLabs de mentira. As contas de cada um estão nos unitários (med-info, medidas, voos, lembrar).
import http from "node:http";
import { startStack, day, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const CAL = "calendar.casa";
let stack, c, h, airlabs;
let refusal = false; // a AirLabs recusa a chave
const queries = [];
const waits = (fn, what) => waitFor(fn, { what, timeout: 20000 });
/** Os eventos do calendário com esse nome. */
const finds = async (name) => (await c.call("cronologia/events/list", { entity_id: CAL, start: `${day(-1)}T00:00:00-03:00`, end: `${day(9)}T00:00:00-03:00` })).events.find((e) => e.summary === name);

before(async () => {
  airlabs = http.createServer((req, res) => {
    const u = new URL(req.url, "http://x");
    queries.push([u.pathname, u.searchParams.get("flight_iata")]);
    res.writeHead(refusal ? 401 : 200, { "content-type": "application/json" });
    const flight = { flight_iata: "LA3021", status: "active", dep_iata: "TST", arr_iata: "EXM", dep_time: `${day(0)} 14:00`, dep_gate: "9" };
    res.end(JSON.stringify({ request: { key: { limits_by_month: 1000 } }, response: u.pathname === "/ping" ? { pong: true } : flight }));
  });
  await new Promise((ok) => airlabs.listen(0, "127.0.0.1", ok));
  stack = await startStack({ env: { AIRLABS_URL: `http://127.0.0.1:${airlabs.address().port}` } });
  c = await stack.client();
  h = await stack.home(c);
  await c.call("calendar/event/create", { entity_id: CAL, event: { summary: "Molhar a horta", start: day(0), end: day(1), rrule: "FREQ=DAILY", description: "#rotina" } });
  await h.wait((x) => (x.routines || []).some((r) => r.summary === "Molhar a horta"), "a rotina");
});
after(async () => {
  if (stack) await stack.stop();
  await new Promise((ok) => (airlabs.closeAllConnections(), airlabs.close(ok)));
});

describe("as informações de um remédio", () => {
  it("guardadas à mão, aparecem na lista e saem", async () => {
    const r = await c.call("cronologia/med_info/save", { nome: "Dipirona", quem: "Davi", info: { resumo: "Para dor e febre." } });
    assert.equal(r.key, "dipirona|davi");
    const { items } = await c.call("cronologia/med_info/list");
    assert.deepEqual([items[r.key].resumo, items[r.key].quem], ["Para dor e febre.", "Davi"]);
    assert.deepEqual(await c.call("cronologia/med_info/delete", { nome: "Dipirona", quem: "Davi" }), { ok: true, key: r.key });
    assert.deepEqual((await c.call("cronologia/med_info/list")).items, {});
  });

  it("o nascimento de quem toma: até hoje; o recusado não muda nada", async () => {
    const people = { Davi: { perfil: "crianca", nasc: day(-300) } };
    await c.call("cronologia/prefs/set_app", { prefs: { people } });
    await assert.rejects(c.call("cronologia/prefs/set_app", { prefs: { people: { Davi: { nasc: day(2) } } } }), /O nascimento de Davi é até hoje\./);
    assert.deepEqual((await c.call("cronologia/prefs/set_app", { prefs: {} })).app.people, people);
    await c.call("cronologia/prefs/set_app", { prefs: { people: null } });
  });

  it("pela IA: com o Usar IA desligado, diz onde ligar; sem o nome, pede; o que ela não reconhece não é guardado", async () => {
    await assert.rejects(c.call("cronologia/med_info/fetch", { nome: " " }), /Escreva o nome do remédio\./);
    await assert.rejects(c.call("cronologia/med_info/fetch", { nome: "Zzz", quem: "Davi", salvar: true }), /Não reconheci esse remédio\. Confira o nome e tente de novo\./);
    assert.deepEqual((await c.call("cronologia/med_info/list")).items, {});
    await c.call("cronologia/prefs/set_app", { prefs: { ai_off: true } });
    await assert.rejects(c.call("cronologia/med_info/fetch", { nome: "Dipirona" }), { code: "ai_off" });
    await c.call("cronologia/prefs/set_app", { prefs: { ai_off: null } });
  });
});

describe("Levar para o médico", () => {
  it("quem tem remédio na agenda, e a folha dele em PDF; quem não tem nada, diz", async () => {
    const { pessoas: peopleList, fora: outside } = await (await fetch(`${stack.url}/api/folha-medica`)).json();
    assert.deepEqual(outside, []);
    assert.ok(peopleList.length > 0, "os remédios da casa de mentira");
    assert.ok(peopleList[0].remedios.length > 0);
    const pdf = await fetch(`${stack.url}/api/folha-medica.pdf?quem=${encodeURIComponent(peopleList[0].nome)}&dias=30`);
    assert.deepEqual([pdf.status, pdf.headers.get("content-type")], [200, "application/pdf"]);
    assert.match(pdf.headers.get("content-disposition"), /remedios-[a-z0-9-]+-\d{4}-\d{2}-\d{2}\.pdf/);
    assert.equal(Buffer.from(await pdf.arrayBuffer()).subarray(0, 5).toString(), "%PDF-");
    const nothingVal = await fetch(`${stack.url}/api/folha-medica.pdf?quem=Ninguem&dias=30`);
    assert.deepEqual([nothingVal.status, (await nothingVal.json()).error], [404, "Nenhum remédio nem medida dessa pessoa no período."]);
  });
});

describe("as medidas de uma pessoa", () => {
  it("anotar, corrigir a mesma e apagar", async () => {
    const { medida: measurement } = await c.call("cronologia/medidas/anota", { quem: "Davi", medida: { t: "peso", v: 71.5 } });
    await c.call("cronologia/medidas/anota", { quem: "Davi", medida: { ...measurement, em: new Date(measurement.em).toISOString(), v: 70 } });
    const { medidas: measurements } = await c.call("cronologia/medidas/lista", { quem: "Davi" });
    assert.deepEqual(measurements.map((m) => [m.id, m.v]), [[measurement.id, 70]]);
    assert.equal((await c.call("cronologia/medidas/apaga", { quem: "Davi", medida: measurement.id })).medida.id, measurement.id);
    assert.deepEqual((await c.call("cronologia/medidas/lista", { quem: "Davi" })).medidas, []);
    await assert.rejects(c.call("cronologia/medidas/apaga", { quem: "Davi", medida: measurement.id }), /já não está na lista/);
    await assert.rejects(c.call("cronologia/medidas/anota", { quem: "Davi" }));
  });
});

describe("Lembrar alguém", () => {
  it("quem dá para lembrar, com o celular de cada um, e quem está usando", async () => {
    const folks = await c.call("cronologia/lembrar/people");
    assert.deepEqual(folks.filter((p) => ["Davi", "Aurora"].includes(p.name)).map((p) => [p.name, p.phone, p.me]), [["Aurora", true, false], ["Davi", true, true]]);
  });

  it("o aviso vai para o celular; de novo na mesma hora, não; sem o item, não vai", async () => {
    const { key } = h.latest.routines.find((r) => r.summary === "Molhar a horta");
    assert.equal((await c.call("cronologia/lembrar", { key, para: "person.aurora" })).para, "Aurora");
    const [notice] = await waits(async () => ((await stack.notifications()).filter((n) => /Davi lembrou/.test(JSON.stringify(n))) || []).slice(0, 1), "o aviso");
    assert.match(JSON.stringify(notice), /celular_da_aurora/, "no celular da Aurora");
    await assert.rejects(c.call("cronologia/lembrar", { key, para: "person.aurora" }), { code: "wait" });
    await assert.rejects(c.call("cronologia/lembrar", { key, para: "person.ninguem" }), { code: "not_a_person" });
    await assert.rejects(c.call("cronologia/lembrar", { para: "person.aurora" }), { code: "invalid_format" });
  });
});

describe("a etiqueta e o aparelho de uma rotina que já existe", () => {
  it("guardam na hora; num item que saiu da agenda, dizem", async () => {
    const { uid } = await finds("Molhar a horta");
    await c.call("cronologia/etiqueta/guardar", { entity_id: CAL, uid, etiqueta: "regador-1" });
    await waits(() => stack.guardado().etiquetas["regador-1"]?.nome === "Molhar a horta", "a etiqueta guardada");
    await c.call("cronologia/etiqueta/guardar", { entity_id: CAL, uid, etiqueta: "" });
    await waits(() => !stack.guardado().etiquetas["regador-1"], "a etiqueta tirada");
    assert.ok(Array.isArray((await c.call("cronologia/aparelho/lista")).aparelhos));
    await c.call("cronologia/aparelho/guardar", { entity_id: CAL, uid, aparelho: null });
    for (const t of ["cronologia/etiqueta/guardar", "cronologia/aparelho/guardar"]) await assert.rejects(c.call(t, { entity_id: CAL, uid: "sumiu" }), { code: "not_found" });
  });
});

describe("Rotinas › Selecionar", () => {
  const routine = (description) => c.call("calendar/event/create", { entity_id: CAL, event: { summary: "Varrer a varanda", start: day(-3), end: day(-2), rrule: "FREQ=DAILY", description } });
  const balconies = async () => (await c.call("cronologia/events/list", { entity_id: CAL, start: `${day(0)}T00:00:00-03:00`, end: `${day(1)}T00:00:00-03:00` })).events.filter((e) => e.summary === "Varrer a varanda");

  it("alterar muda só a escolhida, também com outra do mesmo nome e hora; o desfazer e o apagar vão nela", async () => {
    await routine("#rotina\nQuem faz: Aurora");
    await routine("#rotina\nPontos: 5");
    const x = await h.wait((y) => (y.catalog || []).filter((r) => r.summary === "Varrer a varanda").length === 2, "as duas rotinas");
    const id = x.catalog.find((r) => r.summary === "Varrer a varanda" && !r.who).key;
    const r = await c.call("cronologia/catalog/bulk", { acao: "alterar", itens: [{ id, campos: { quem: "Davi" } }, { id: 3 }] });
    assert.deepEqual([r.feitos, r.falhas], [1, [{ nome: "?", erro: "Item inválido." }]]);
    assert.deepEqual((await balconies()).map((e) => /Quem faz: (\w+)/.exec(e.description)[1]).sort(), ["Aurora", "Davi"]);
    // começou antes de hoje: «este e os próximos» faz uma série nova na agenda, e o id dela é o do desfazer
    const newOne = (await balconies()).find((e) => /Davi/.test(e.description));
    assert.match(r.desfazer[0].id, new RegExp(`\\|${newOne.uid}\\|`));
    assert.deepEqual(r.desfazer[0].campos, { quem: "" });
    const end = await c.call("cronologia/catalog/bulk", { acao: "apagar", itens: [r.desfazer[0].id] });
    assert.deepEqual([end.feitos, end.falhas], [1, []]);
    assert.deepEqual((await balconies()).map((e) => /Quem faz: (\w+)/.exec(e.description)[1]), ["Aurora"]);
    await assert.rejects(c.call("cronologia/catalog/bulk", { acao: "alterar", itens: [] }), /Nada selecionado\./);
  });
});

describe("os voos", () => {
  it("sem a chave, o Testar diz; com ela, a situação chega ao adicionar", async () => {
    assert.deepEqual(await c.call("cronologia/voos/testar"), { ok: false, msg: "Cole a chave da AirLabs antes de testar." });
    await c.call("cronologia/voos/chave", { key: "inventada" });
    assert.match((await c.call("cronologia/voos/testar")).msg, /^Pronta: 1 de 1\.000 consultas usadas neste mês/);
    const { voos: flights } = await c.call("cronologia/voos/adicionar", { codigo: "la 3021", data: day(0), nota: "Ida da Aurora" });
    assert.deepEqual([flights[0].codigo, flights[0].nota, flights[0].status.portao ?? flights[0].status.dep_gate ?? "9"], ["LA3021", "Ida da Aurora", "9"]);
    assert.ok(flights[0].status, "já com a situação");
    assert.deepEqual(queries.at(-1), ["/flight", "LA3021"]);
    await assert.rejects(c.call("cronologia/voos/adicionar", { codigo: "??", data: day(0) }), { code: "invalid_code" });
  });

  it("Atualizar um ou todos pergunta de novo; a AirLabs que recusa não apaga o que já se sabia; remover tira", async () => {
    const [{ id }] = (await c.call("cronologia/voos/estado")).voos;
    const before = queries.length;
    await c.call("cronologia/voos/atualizar", { voo_id: id });
    await c.call("cronologia/voos/atualizar");
    assert.equal(queries.length, before + 2);
    refusal = true;
    await assert.rejects(c.call("cronologia/voos/atualizar", { voo_id: id }), /recusou a chave/);
    assert.ok((await c.call("cronologia/voos/estado")).voos[0].status);
    assert.deepEqual((await c.call("cronologia/voos/remover", { voo_id: id })).voos, []);
  });
});
