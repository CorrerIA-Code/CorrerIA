// Integração, 1.222.0: o Restaurar não perde nada em silêncio: a cópia de antes leva os anexos; sem ela no disco, nada muda; e as
// manutenções de longe que o calendário não mostrou são ditas.
import { startStack, day, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const HOME = "calendar.casa";
const PDF = Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(200)]);

describe("1.222.0: o Restaurar e a cópia de antes", () => {
  let stack;
  let c;
  let h;
  before(async () => {
    stack = await startStack();
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => x.bills.length >= 1 && x.maint.length >= 1, "a casa de mentira");
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  const keyOf = (name) => `${HOME}|${[...h.latest.bills, ...h.latest.maint].find((x) => x.summary === name).uid}`;
  const [lightPower, filterSel] = ["Conta de luz", "Trocar o filtro de água"];
  const attach = async (name, kind, file) => {
    const r = await fetch(`${stack.url}/api/anexos?${new URLSearchParams({ chave: keyOf(name), tipo: kind, titulo: name })}`, { method: "POST", body: PDF, headers: { "x-file-name": file } });
    assert.equal(r.status, 200);
  };
  const doItem = async (name) => (await (await fetch(`${stack.url}/api/anexos?${new URLSearchParams({ chave: keyOf(name) })}`)).json()).anexos.map((a) => a.nome).sort();
  const attachments = async () => [await doItem(lightPower), await doItem(filterSel)];
  const versions = path.join("versoes");
  const backups = () => fs.readdirSync(path.join(stack.dirs.data, versions)).filter((f) => /antes-/.test(f)).sort();
  /** O nome de uma cópia vai até o segundo. */
  const otherSecond = () => new Promise((r) => setTimeout(r, 1100));
  const doImport = async (buf) => {
    const r = await fetch(`${stack.url}/api/import`, { method: "POST", body: buf, headers: { "x-file-name": "casa.zip" } });
    return { status: r.status, ...(await r.json()) };
  };

  it("o anexo posto depois do backup sai com o Restaurar, e volta pela cópia de antes; ela leva os arquivos quando sai da lista", async () => {
    await attach(lightPower, "conta", "boleto.pdf");
    const { name } = await c.call("cronologia/backups/create");
    await attach(filterSel, "manutencao", "garantia.pdf");
    await c.call("cronologia/backups/restore", { name });
    assert.deepEqual(await attachments(), [["boleto.pdf"], []], "o backup manda");
    const { name: first } = (await c.call("cronologia/versions/list")).find((x) => x.reason === "antes-de-restaurar");
    await otherSecond();
    await c.call("cronologia/versions/restore", { name: first });
    assert.deepEqual(await attachments(), [["boleto.pdf"], ["garantia.pdf"]]);
    // a mais antiga das três, restaurada, é a que a cópia nova tira da lista: os anexos dela entram antes
    await attach(lightPower, "conta", "agosto.pdf");
    await otherSecond();
    await doImport(fs.readFileSync(path.join(stack.dirs.share, "cronologia", name)));
    assert.deepEqual(await attachments(), [["boleto.pdf"], []]);
    assert.deepEqual([backups().length, backups()[0]], [6, first.replace("json", "anexos")]);
    await otherSecond();
    await c.call("cronologia/versions/restore", { name: first });
    assert.deepEqual(await attachments(), [["boleto.pdf"], ["garantia.pdf"]]);
    assert.equal(backups().some((f) => f.startsWith(first.slice(0, 26))), false);
    assert.equal(backups().filter((f) => f.endsWith(".anexos")).length, backups().filter((f) => f.endsWith(".json")).length);
  });

  it("sem conseguir gravar a cópia de antes (o disco cheio), o Restaurar, o Importar e o Começar do zero param, e dizem", async () => {
    const zip = Buffer.from(await (await fetch(`${stack.url}/api/export/zip`)).arrayBuffer());
    const { name } = await c.call("cronologia/backups/create");
    await c.call("calendar/event/create", { entity_id: HOME, event: { summary: "Regar a horta", start: day(0), end: day(1), description: "#rotina\nQuem faz: Davi" } });
    const vegGarden = (await h.wait((x) => x.routines.some((r) => r.summary === "Regar a horta"), "a rotina")).routines.find((r) => r.summary === "Regar a horta");
    await c.call("cronologia/check/set", { key: vegGarden.key, done: true, kind: "rotina", who: "Davi" });
    await attach(filterSel, "manutencao", "manual.pdf");
    const home = async () => ({ checks: JSON.parse(await (await fetch(`${stack.url}/api/export/json`)).text()).checks, eventos: (await stack.events(HOME, -30, 60)).map((e) => `${e.uid} ${e.start}`), anexos: await attachments() });
    const before = await home();
    assert.ok(before.checks[vegGarden.key]);
    const dir = path.join(stack.dirs.data, versions);
    await waitFor(() => { try { fs.rmSync(dir, { recursive: true, force: true }); fs.writeFileSync(dir, "x"); return true; } catch { return false; } }, { what: "a pasta que não grava" });
    const sentence = "Não consegui guardar a cópia de antes. Confira se há espaço livre e tente de novo.";
    await assert.rejects(c.call("cronologia/backups/restore", { name }), { code: "no_copy", message: sentence });
    await assert.rejects(c.call("cronologia/data/reset"), { code: "no_copy", message: sentence });
    const r = await doImport(zip);
    assert.deepEqual([r.status, r.error], [400, sentence]);
    assert.deepEqual(await home(), before);
    assert.equal(fs.existsSync(path.join(stack.dirs.data, "anexos.novos")), false);
    fs.rmSync(dir);
    await c.call("cronologia/backups/restore", { name });
    assert.equal((await home()).checks[vegGarden.key], undefined);
  });
});

describe("1.222.0: o que mudou no Google depois do backup, com outro uid", () => {
  let stack;
  after(async () => {
    if (stack) await stack.stop();
  });
  it("é o mesmo evento: o de antes não volta em dobro, também de outro calendário, e o Paguei e o boleto do backup vão para ele", async () => {
    stack = await startStack({ fakeEnv: { FAKE_NO_UPDATE: HOME } });
    const c = await stack.client();
    const h = await stack.home(c);
    const MEDICINE_LIST = "calendar.remedios";
    const account = (summary, n) => ({ summary, start: day(n), end: day(n + 1), description: "#conta\nValor: 90,00" });
    const creates = (event) => c.call("calendar/event/create", { entity_id: HOME, event });
    await creates(account("Água", 1));
    await creates(account("Internet", 2));
    await creates({ summary: "Varrer a varanda", start: day(1), end: day(2), rrule: "FREQ=DAILY", description: "#rotina\nQuem faz: Beto\nPontos: 5" });
    await h.wait((x) => x.bills.some((b) => b.summary === "Internet"), "as contas");
    const water = h.latest.bills.find((b) => b.summary === "Água");
    await c.call("cronologia/check/set", { key: water.key, done: true, kind: "conta" });
    const r = await fetch(`${stack.url}/api/anexos?${new URLSearchParams({ chave: `${HOME}|${water.uid}`, tipo: "conta", titulo: "Água" })}`, { method: "POST", body: PDF, headers: { "x-file-name": "agua.pdf" } });
    assert.equal(r.status, 200);
    const { name } = await c.call("cronologia/backups/create");
    const change = async (name, more, to) => {
      const { uid, start, end, rrule, description } = (await stack.events(HOME, 0, 5)).find((e) => e.summary === name);
      await c.call("calendar/event/update", { entity_id: HOME, uid, event: { summary: name, start, end, rrule, description, ...more }, ...(to ? { para: to } : {}) });
    };
    await change("Água", { summary: "Água e esgoto", start: day(3), end: day(4) });
    await change("Varrer a varanda", { summary: "Varrer a varanda e a área" });
    await change("Internet", {}, MEDICINE_LIST);
    const names = async (id) => [...new Map((await stack.events(id, 0, 6)).filter((e) => /Água|Internet|Varrer/.test(e.summary)).map((e) => [e.uid, e.summary])).values()].sort();
    const now = [["Varrer a varanda e a área", "Água e esgoto"], ["Internet"]];
    assert.deepEqual([await names(HOME), await names(MEDICINE_LIST)], now);
    for (const occasion of ["o Restaurar", "de novo"]) {
      const v = await c.call("cronologia/backups/restore", { name });
      assert.deepEqual([await names(HOME), await names(MEDICINE_LIST), v.events, v.faltou, v.parecidos], [...now, 0, [], []], occasion);
    }
    await h.wait((x) => x.bills.some((b) => b.summary === "Água e esgoto" && b.paid), "paga, como no backup");
    const newOne = h.latest.bills.find((b) => b.summary === "Água e esgoto");
    const { anexos: attachments } = await (await fetch(`${stack.url}/api/anexos?${new URLSearchParams({ chave: `${HOME}|${newOne.uid}` })}`)).json();
    assert.deepEqual(attachments.map((a) => a.nome), ["agua.pdf"]);
    // o que a pessoa apagou depois disso volta
    await c.call("calendar/event/delete", { entity_id: HOME, uid: newOne.uid });
    assert.equal((await c.call("cronologia/backups/restore", { name })).events, 1);
    assert.deepEqual(await names(HOME), ["Varrer a varanda e a área", "Água"]);
  });
});

describe("1.222.0: as manutenções de longe que o calendário não mostrou", () => {
  let stack;
  let c;
  before(async () => {
    stack = await startStack();
    c = await stack.client();
    await (await stack.home(c)).wait((x) => x.maint.length >= 4, "a casa de mentira");
  });
  after(async () => {
    if (stack) await stack.stop();
  });
  const fromHere = (years) => `${+day(0).slice(0, 4) + years}-06-10`;
  it("o backup diz que saiu sem elas; o Restaurar não cria outra; com o calendário de volta, tudo certo", async () => {
    await stack.fromOutside("calendar/event/create", { entity_id: HOME, event: { summary: "Trocar extintor", dtstart: fromHere(4), dtend: fromHere(4).replace("10", "11"), description: "#manutenção\nA cada: 5 anos" } });
    const la = async () => {
      const days = new URLSearchParams({ start: `${fromHere(4)}T00:00:00-03:00`, end: `${fromHere(4).slice(0, 8)}12T00:00:00-03:00` });
      return (await (await fetch(`${stack.ha}/api/calendars/${HOME}?${days}`, { headers: { authorization: "Bearer dev" } })).json()).filter((e) => e.summary === "Trocar extintor").length;
    };
    const ofExtinguisher = (d) => d.events.flatMap((x) => x.events).filter((e) => e.summary === "Trocar extintor").length;
    const exports = async () => JSON.parse(await (await fetch(`${stack.url}/api/export/json`)).text());
    await stack.falhas({ longe: [HOME] });
    const without = await c.call("cronologia/backups/create");
    assert.deepEqual(without.fora, ["as manutenções de Casa para daqui a mais de um ano"]);
    const data = await exports();
    assert.deepEqual([data.calendarios_fora, ofExtinguisher(data)], [without.fora, 0]);
    assert.ok(data.events.some((x) => x.entity_id === HOME && x.events.length > 3), "as de perto foram");
    await stack.falhas({});
    const with_ = await c.call("cronologia/backups/create");
    assert.deepEqual([with_.fora, ofExtinguisher(await exports())], [[], 1]);
    // o app aberto de novo, ainda sem saber delas, e o calendário de novo sem mostrar
    await stack.reabrirApp((d) => { delete d.longe; });
    c = await stack.client();
    await (await stack.home(c)).wait((x) => x.maint.length >= 4, "a casa de mentira");
    await stack.falhas({ longe: [HOME] });
    const r = await c.call("cronologia/backups/restore", { name: with_.name });
    assert.deepEqual(r.faltou.map((x) => [x.nome, x.motivo]), [["Casa", "sem_resposta"]]);
    await stack.falhas({});
    assert.equal(await la(), 1);
    const bom = await c.call("cronologia/backups/restore", { name: with_.name });
    assert.deepEqual([bom.events, bom.faltou, await la()], [0, [], 1]);
  });

  it("os sensores ligados depois do backup saem do Home Assistant com o Restaurar, como na tela", async () => {
    const there = async (id) => (await stack.state(id)).status === 200;
    const ids = ["sensor.cronologia_remedios_hoje", "sensor.cronologia_proximo"];
    const { name } = await c.call("cronologia/backups/create");
    await c.call("cronologia/prefs/set_app", { prefs: { sensors_on: true } });
    for (const id of ids) await waitFor(() => there(id), { what: id });
    await c.call("cronologia/backups/restore", { name });
    for (const id of ids) await waitFor(async () => !(await there(id)), { what: `${id} fora` });
  });

  it("o backup com os sensores ligados e o Usar IA desligado tira só o sensor da IA", async () => {
    const there = async (id) => (await stack.state(id)).status === 200;
    const [agenda, ia] = ["sensor.cronologia_remedios_hoje", "sensor.cronologia_ia_hoje"];
    await c.call("cronologia/prefs/set_app", { prefs: { sensors_on: true, ai_off: true } });
    const { name } = await c.call("cronologia/backups/create");
    await c.call("cronologia/prefs/set_app", { prefs: { ai_off: null } });
    for (const id of [agenda, ia]) await waitFor(() => there(id), { what: id });
    await c.call("cronologia/backups/restore", { name });
    await waitFor(async () => !(await there(ia)), { what: "o da IA fora" });
    assert.equal(await there(agenda), true);
    await c.call("cronologia/prefs/set_app", { prefs: { sensors_on: null, ai_off: null } });
  });
});
