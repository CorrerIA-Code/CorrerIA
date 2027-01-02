// Os sensores sugeridos para cada pessoa, a escolha antiga do sono, a janela aberta no meio de uma troca e cada endereço com o método dele.
import { afterEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { liveApp } from "./live-app.mjs";

mock.timers.enable({ apis: ["Date"], now: Date.parse("2027-03-10T12:00:00-03:00") });
const app = await liveApp();
const { home, store, context, http } = app;
const CASA = "calendar.casa";
afterEach(() => mock.restoreAll());

describe("Os sensores da casa para as medidas e o sono", () => {
  const sensor = (id, unit, state) => ({ entity_id: `sensor.${id}`, state: String(state), attributes: { friendly_name: id, unit_of_measurement: unit, ...(unit === "h" ? { device_class: "duration" } : {}) } });
  const person = (name, tracker) => [`person.${name.toLowerCase()}`, { id: `person.${name.toLowerCase()}`, name, trackers: tracker ? [tracker] : undefined, phones: [] }];

  it("o do aparelho que a pessoa carrega é sugerido a ela, e só a ela; o pet não entra no sono", async () => {
    app.answers.get_states = () => [sensor("balanca_a", "kg", 62), sensor("sono_a", "h", 7), sensor("sono_rex", "h", 9), sensor("balanca_b", "kg", 80)];
    app.answers["config/entity_registry/list_for_display"] = () => ({ entities: [["balanca_a", "d1"], ["sono_a", "d1"], ["balanca_b", "d2"], ["sono_rex", "d3"]].map(([id, di]) => ({ ei: `sensor.${id}`, di, en: id })) });
    app.answers["config/device_registry/list"] = () => [{ id: "d1", name: "Relógio" }, { id: "d2", name: "Celular" }, { id: "d3", name: "Coleira do Rex" }];
    home.persons = new Map([person("Ana", "device_tracker.a"), person("Beto", "device_tracker.b"), person("Davi"), person("Rex")]);
    home.trackerDevices = new Map([["device_tracker.a", { id: "d1" }], ["device_tracker.b", { id: "d2" }]]);
    const { index } = home;
    home.index = { ...index, people: [{ name: "Ana" }, { name: "Beto" }, { name: "Davi" }, { name: "Rex", pet: true }] };
    const list = (grupo) => app.call("cronologia/sensores/lista", { grupo }).then((r) => r.sugestoes);
    assert.deepEqual(await list("medidas"), { Ana: { peso: "sensor.balanca_a" }, Beto: { peso: "sensor.balanca_b" } });
    assert.deepEqual(await list("sono"), { Ana: { dormiu: "sensor.sono_a" } });
    home.trackerDevices = null; // antes da primeira leitura das pessoas
    assert.deepEqual(await list("medidas"), {});
    home.index = { ...index, people: undefined };
    assert.deepEqual(await list("medidas"), {});
    home.index = index;
  });
});

describe("A escolha antiga do sono", () => {
  it("fica o aparelho de cada pessoa, ou o «nenhum» dela; o resto não entra", () => {
    const keep = (sono_de) => (store.setApp({ sono_de }), store.data.app.sono_de);
    assert.deepEqual(keep({ " Ana ": "aparelho-1", Beto: false, "": "aparelho-2", Davi: true, Aurora: "com espaço", Rex: 7 }), { Ana: "aparelho-1", Beto: false });
    for (const none of [null, "texto", 7, {}, { "": false }]) assert.ok(!keep(none), JSON.stringify(none));
  });
});

describe("A janela aberta no meio de uma troca", () => {
  it("o evento que está trocando de lugar não é dado a ninguém; os outros, sim", async () => {
    store.data.trocas = [{ cal: CASA, uid: "u1" }];
    mock.method(home.trocas, "inCurrent", async (o, then) => then(o)); // a troca continua andando depois da espera
    const where = (entity_id, uid) => app.call("cronologia/event/atual", { entity_id, uid });
    await assert.rejects(where(CASA, "u1"), { code: "ha_error" });
    assert.equal((await where(CASA, "u2")).uid, "u2");
    assert.equal((await where("calendar.remedios", "u1")).uid, "u1");
    store.data.trocas = [];
  });
});

describe("Cada endereço com o método dele", () => {
  it("o que só recebe não responde a uma visita, e um endereço parecido não é dos anexos", async () => {
    const spies = [mock.method(context.ai, "chat", async () => ({})), mock.method(context.ai, "extract", async () => ({})), mock.method(context.voice, "text", async () => ({}))];
    for (const address of ["/api/extract", "/api/chat", "/api/voice", "/api/import"]) assert.equal((await http("GET", address)).status, 404, address);
    for (const address of ["/api/export/ics", "/api/export/json", "/api/relatorio", "/api/relatorio.pdf", "/api/folha-medica", "/api/folha-medica.pdf"]) assert.equal((await http("POST", address, { body: "{}" })).status, 404, address);
    assert.deepEqual(spies.map((s) => s.mock.callCount()), [0, 0, 0]);
    assert.equal((await http("POST", "/api/extract", { body: "{" })).status, 400);
    assert.equal((await http("POST", "/api/import", { body: "{" })).status, 503, "sem saber quem administra, ninguém importa");
    assert.equal((await http("GET", "/api/anexosx")).body.toString().includes("anexos"), false);
    assert.deepEqual((await http("GET", "/api/anexos?chave=calendar.casa%7Cu9")).json, { anexos: [], notebook: false, receitas: false });
  });
});
