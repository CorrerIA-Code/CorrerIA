// Os documentos que vencem (services/document-rules.js, services/document-notices.js): o que se guarda, os textos, o que o Agora mostra, a viagem, o
// aviso no celular e a faxina das fotos. Com o relógio parado. Tudo inventado.
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Files } from "../rootfs/app/data/attached-files.js";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { findDoc, noticesOf, ofTrip, validDay, inOrder, cleanDocs, docName, newIdFor, pendingItems, docsSummary, situation, saidKind, kindsOf } from "../rootfs/app/services/document-rules.js";

const H = "2026-12-26";
const nbsp = (t) => t.replaceAll("\u00a0", " ");
const doc = (id, t, due, name) => ({ id, t, ...(name ? { nome: name } : {}), vence: due });

describe("services/document-rules.js", () => {
  it("o que se guarda: o tipo, o nome só onde cabe, a validade que existe; o resto sai", () => {
    const goodItems = [doc("dpass", "passaporte", "2031-03-10"), doc("dseg1", "seguro", "2027-02-01", "Seguro do carro"), doc("drg01", "identidade", "")];
    assert.deepEqual(cleanDocs([...goodItems, { ...goodItems[0], vence: "2030-01-01" }]), goodItems, "sem repetir o id");
    assert.deepEqual(cleanDocs([{ ...goodItems[0], nome: "X", numero: "123" }]), [goodItems[0]], "nem o número, nem um nome no passaporte");
    assert.deepEqual(cleanDocs([null, doc("X", "passaporte", H), doc("dabcd", "cpf", H), doc("dabcd", "outro", H), doc("dabcd", "visto", "2027-02-30"), { id: "dabcd", t: "visto" }]), []);
    assert.deepEqual(cleanDocs("x"), []);
    assert.equal(cleanDocs(Array.from({ length: 40 }, (_, i) => doc(`d${1000 + i}`, "identidade", ""))).length, 40);
    assert.match(newIdFor(), /^d[a-z0-9]{4,12}$/);
    assert.ok(validDay("2028-02-29") && !validDay("2027-02-29") && !validDay("amanhã") && !validDay(null));
    assert.deepEqual(kindsOf(true), ["passaporte", "seguro", "outro"]);
    assert.ok(kindsOf(false).includes("habilitacao"));
  });
  it("os textos: venceu, hoje, amanhã, em dias e pela data", () => {
    const t = (v) => { const s = situation(doc("dx", "visto", v), H); return [nbsp(s.texto), s.cor]; };
    assert.deepEqual([t("2026-12-20"), t(H), t("2026-12-27"), t("2027-01-25"), t("2027-01-26"), t("2027-03-27"), t("")], [
      ["venceu em 20/12/2026", "late"], ["vence hoje", "perto"], ["vence amanhã", "perto"], ["vence em 30 dias", "perto"], ["vence em 31 dias", ""], ["vence em 27/03/2027", ""], ["não vence", ""],
    ]);
  });
  it("a linha da pessoa e a ordem", () => {
    const [p, c, s, i] = [doc("dpass", "passaporte", "2027-01-05"), doc("dcnh1", "habilitacao", "2031-03-10"), doc("dseg1", "seguro", "2026-12-20", "Seguro do carro"), doc("drg01", "identidade", "")];
    assert.deepEqual(inOrder([i, c, s, p]).map(docName), ["Seguro do carro", "Passaporte", "Habilitação", "Identidade"]);
    assert.equal(docsSummary([], H), "Nenhum documento");
    assert.equal(docsSummary(undefined, H), "Nenhum documento");
    assert.equal(docsSummary([c], H), "Habilitação vence em 10/03/2031");
    assert.equal(docsSummary([c, i], H), "2 documentos");
    assert.equal(nbsp(docsSummary([c, p], H)), "Passaporte vence em 10 dias");
    assert.equal(docsSummary([c, p, s], H), "Seguro do carro venceu em 20/12/2026 e mais 1");
  });
  it("o Agora: o que venceu ou vence em até 30 dias, o mais urgente primeiro", () => {
    const people = { Ana: { docs: [doc("da001", "passaporte", "2027-01-20"), doc("da002", "habilitacao", "2030-01-01"), doc("da003", "identidade", "")] }, Beto: { docs: [doc("db001", "visto", "2026-12-01")] }, Carla: {}, Mimi: { pet: true, docs: [doc("dm001", "seguro", "2027-02-20")] } };
    assert.deepEqual(pendingItems(people, H).map((x) => [x.quem, x.docs.map((d) => d.id)]), [["Beto", ["db001"]], ["Ana", ["da001"]]]);
    assert.deepEqual(pendingItems(null, H), []);
  });
  it("a viagem: só o passaporte e o visto, com um voo marcado de hoje em diante, até a volta", () => {
    const people = { Ana: { docs: [doc("da001", "passaporte", "2027-01-05"), doc("da002", "habilitacao", "2027-01-01"), doc("da003", "visto", "2027-01-18", "Visto")] }, Beto: { docs: [doc("db001", "passaporte", "2026-12-01"), doc("db002", "visto", "")] }, Carla: { docs: [doc("dc001", "passaporte", "2027-01-20")] } };
    const src = (flights, back) => ofTrip(people, flights.map((data) => ({ data })), back, H).map((x) => `${x.quem} ${x.d.id} ${x.texto}`);
    assert.deepEqual(src([], "2027-01-20"), [], "sem voo, nada");
    assert.deepEqual(src(["2026-12-01"], ""), [], "o voo que já foi, não");
    assert.deepEqual(src(["2027-01-10", "2027-01-19"], ""), ["Ana da001 vence em 05/01/2027, antes do voo de 10/01", "Ana da003 vence em 18/01/2027, antes do voo de 19/01", "Beto db001 venceu em 01/12/2026"]);
    assert.deepEqual(src(["2027-01-02"], "2027-01-06"), ["Ana da001 vence em 05/01/2027, antes da volta", "Beto db001 venceu em 01/12/2026"]);
  });
  it("na Conversa: o tipo como se fala, e o documento pelo nome", () => {
    assert.deepEqual(["CNH", "Carteira de motorista", "RG", "Passaporte", "seguro", "boleto"].map(saidKind), ["habilitacao", "habilitacao", "identidade", "passaporte", "seguro", ""]);
    const docs = [doc("ds001", "seguro", "", "Seguro do carro"), doc("ds002", "seguro", "", "Seguro da casa"), doc("dp001", "passaporte", "")];
    assert.equal(findDoc(docs, "ds002").nome, "Seguro da casa");
    assert.equal(findDoc(docs, "carro").id, "ds001");
    assert.equal(findDoc(docs, "passaporte").id, "dp001");
    assert.equal(findDoc(docs, "seguro"), null, "dois: não adivinha");
    assert.equal(findDoc(docs, ""), null);
    assert.equal(findDoc(undefined, "x"), null);
  });
  it("os avisos do dia: 90, 30 e no dia, com dois dias de folga", () => {
    const src = (due) => noticesOf({ Ana: { docs: [doc("da001", "passaporte", due)] } }, H).map((x) => x.marco);
    assert.deepEqual([src("2027-03-26"), src("2027-03-24"), src("2027-03-23"), src("2027-03-27"), src("2027-01-25"), src(H), src("2026-12-24"), src("2026-12-23"), src("")], [[90], [90], [], [], [30], [0], [0], [], []]);
  });
});

describe("services/document-notices.js", () => {
  let dir;
  beforeEach(() => {
    mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: at(2026, 12, 26, 11, 0).getTime() });
    dir = tmpDir("cronologia-documentos-");
  });
  afterEach(() => {
    mock.timers.reset();
    fs.rmSync(dir, { recursive: true, force: true });
  });
  function home(docs, options = { on: true, avisar: true }) {
    const store = new Store(dir, makeLog());
    store.anexos = new Files({ dir: path.join(dir, "anexos"), log: makeLog() });
    store.setApp({ documentos: options, people: { Ana: { docs } } });
    const sent = [];
    const ha = { ready: true, fora: false, send: async (msg) => (sent.push(msg), ha.fora && msg.domain === "notify" ? Promise.reject(new Error("sem rede")) : null), subscribe: () => ({ unsubscribe() {} }), on() {} };
    const home = new Home({ ha, store, log: makeLog(), rest: "http://ha/api", token: "", calState: () => new Map(), calReg: () => ({}), gerencia: { state: {} }, odisseia: { state: {} }, todos: { state: { lists: [] }, items: () => [] }, onChange: () => {} });
    home.persons.set("person.ana", { id: "person.ana", name: "Ana", trackers: ["device_tracker.cel_ana"] });
    home.targets = new Set(["mobile_app_cel_ana"]);
    home.rebuild();
    return { store, home, ha, em: (d, h) => (mock.timers.setTime(at(2026, 12, d, h, 0).getTime()), home.documentos.tick()), avisos: () => sent.filter((x) => x.domain === "notify").map((x) => [x.service, x.service_data.title, nbsp(x.service_data.message)]) };
  }
  it("30 dias antes, uma vez, no celular da pessoa; de madrugada não", async () => {
    const c = home([doc("dpass", "passaporte", "2027-01-25"), doc("dcnh1", "habilitacao", "2026-12-26")]);
    await c.em(26, 8);
    await c.em(26, 21);
    assert.deepEqual(c.avisos(), []);
    await c.em(26, 11);
    assert.deepEqual(c.avisos(), [
      ["mobile_app_cel_ana", "CronologIA · 🪪 Passaporte de Ana", "Vence em 30 dias, em 25/01/2027."],
      ["mobile_app_cel_ana", "CronologIA · 🪪 Habilitação de Ana", "Vence hoje."],
    ]);
    await c.em(26, 15);
    await c.em(28, 11);
    c.store.prune();
    await c.em(30, 11);
    assert.equal(c.avisos().length, 2, "não repete");
  });
  it("o que não chegou em nenhum celular sai de novo", async () => {
    const c = home([doc("dpass", "passaporte", "2027-01-25")]);
    c.ha.fora = true;
    await c.em(26, 11);
    c.ha.fora = false;
    mock.timers.tick(60000);
    await c.home.documentos.tick();
    mock.timers.tick(60000);
    await c.home.documentos.tick();
    assert.equal(c.avisos().length, 2, "a que falhou e a que chegou");
  });
  it("seis meses antes, no fim da tarde: os dias e a hora que a casa escolheu", async () => {
    const c = home([doc("dpass", "passaporte", "2027-06-24"), doc("dcnh1", "habilitacao", "2027-01-25")], { on: true, avisar: true, hora: "18:00", antes: [0, 180] });
    assert.deepEqual(c.store.data.app.documentos.antes, [180, 0]);
    await c.em(26, 11);
    assert.deepEqual(c.avisos(), []);
    await c.em(26, 18);
    assert.deepEqual(c.avisos().map((a) => a[1]), ["CronologIA · 🪪 Passaporte de Ana"], "os 30 dias da habilitação não foram pedidos");
  });
  it("sem a chave do aviso, ou desligado, nada no celular; renovado, o aviso é o da validade nova", async () => {
    const c = home([doc("dpass", "passaporte", "2027-01-25")], { on: true, avisar: false });
    await c.em(26, 11);
    c.store.setApp({ documentos: null });
    await c.em(26, 11);
    assert.equal(c.store.data.app.documentos, undefined);
    assert.deepEqual(c.avisos(), []);
    c.store.setApp({ documentos: { on: true, avisar: true }, people: { Ana: { docs: [doc("dpass", "passaporte", "2036-01-25")] } } });
    await c.em(26, 11);
    assert.deepEqual(c.avisos(), []);
  });
  it("a foto: guardada e no backup; a do documento apagado sai um dia depois, e o Desfazer a traz de volta", async () => {
    const c = home([doc("dpass", "passaporte", "2031-01-25")]);
    const a = c.store.anexos;
    const photo = Buffer.concat([Buffer.from("%PDF-1.4 inventado"), Buffer.alloc(20)]);
    a.adicionar("documento|dpass", { tipo: "documento", nome: "p.pdf", buf: photo });
    a.adicionar("calendar.casa|u1", { tipo: "conta", nome: "b.pdf", buf: photo });
    assert.throws(() => a.adicionar("documento|../x", { tipo: "documento", nome: "p.pdf", buf: photo }), /Item inválido/);
    assert.equal(a.toZip().filter((f) => /\.pdf$/.test(f.name)).length, 2);
    const docs = c.store.data.app.people.Ana.docs;
    a.varrer({ vistas: {}, lidos: (cal) => cal.startsWith("calendar."), now: Date.now() + 90 * 86400000 });
    assert.equal(a.lista("documento|dpass").length, 1, "a faxina dos calendários não mexe nela");
    c.store.setApp({ people: { Ana: { docs: [] } } });
    await c.em(26, 11);
    c.store.setApp({ people: { Ana: { docs } } });
    await c.em(27, 12);
    assert.equal(a.lista("documento|dpass").length, 1, "voltou a tempo");
    c.store.setApp({ people: null });
    await c.em(27, 13);
    await c.em(28, 12);
    assert.equal(a.lista("documento|dpass").length, 1);
    await c.em(28, 14);
    assert.equal(a.lista("documento|dpass").length, 0);
    assert.equal(a.lista("calendar.casa|u1").length, 1, "só as dos documentos");
  });
});
