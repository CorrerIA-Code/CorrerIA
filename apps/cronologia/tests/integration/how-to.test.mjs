// Integração, Como se faz, contra o Home Assistant simulado e um MemorIA de mentira: a folha entra com a rotina nova, segue o evento que muda de
// dia, de calendário e de uid (o Google), a parte nova da série, o apagado que volta e as férias; as ferramentas do CorrerIA; e o que o InventarIA
// usa (o carro no cadastros, o tirar_carro e o apagar pelo id do cadastros). Tudo inventado.
import { startStack, freePort, waitFor, day } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const HOME = "calendar.casa";
const GOOGLE = "calendar.familia"; // só cria e apaga
const F = (id, title, block = "Casa") => ({ id, titulo: title, bloco: block, bloco_id: "b1", cor: "lilas" });
const SHEETS = [F("f1", "Limpar o filtro"), F("f2", "Regar as plantas"), F("f3", "Dar o remédio", "Bichos")];
const g = (id) => ({ id, titulo: SHEETS.find((x) => x.id === id).titulo });
const ROUTINE = "#rotina\nQuem faz: Davi\nPontos: 5";
let stack;
let c;
let h;
let memoria;
let isEnabled = true;
const requests = [];

/** Um por evento, com a primeira vez dele. */
const ofName = async (name, cal = HOME) => [...new Map((await stack.events(cal, 0, 20)).filter((e) => e.summary === name).reverse().map((e) => [e.uid, e])).values()];
const one = (name, cal) => waitFor(async () => { const l = await ofName(name, cal); return l.length === 1 && l[0]; }, { what: `um só: ${name}`, timeout: 20000 });
const creates = (entity_id, event, more = {}) => c.call("calendar/event/create", { entity_id, event, ...more });
const change = (entity_id, e, event, more = {}) => c.call("calendar/event/update", { entity_id, uid: e.uid, antes: e, event: { summary: e.summary, start: e.start, end: e.end, ...(e.rrule ? { rrule: e.rrule } : {}), description: e.description, ...event }, ...more });
const fromSheet = (cal, uid, id, what) => h.wait((x) => ((x.folhas || {})[`${cal}|${uid}`] || {}).id === id, what);
const storedList = () => stack.guardado().folhas;

before(async () => {
  const port = await freePort();
  memoria = http.createServer((req, res) => {
    requests.push([req.url, req.headers.authorization, req.headers["x-app"]]);
    res.writeHead(isEnabled ? 200 : 500, { "content-type": "application/json" });
    res.end(JSON.stringify(isEnabled ? { versao: "1.140.0", folhas: SHEETS } : {}));
  });
  await new Promise((r) => memoria.listen(port, "127.0.0.1", r));
  const info = { app: "memoria", nome: "MemorIA", url: `http://127.0.0.1:${port}`, ip_url: null, chave: "segredo", versao: "1.140.0", agora: "/api/integracao/agora", folhas: "/api/integracao/folhas", abre_folha: "/folha/", painel: "/app/a1b2c3d4_memoria" };
  const cars = [{ id: "ana", nome: "Carro da Ana", sensor: "", por_mes: 1000, leituras: [{ em: day(-40), km: 40000 }] }];
  stack = await startStack({ fakeEnv: { FAKE_EXTRA_CALENDARS: "1" }, share: { "memoria/integracao.json": info }, data: { app: { carros_on: true }, carros: cars } });
  c = await stack.client();
  h = await stack.home(c);
  await h.wait((x) => x.maint.length >= 4, "a casa de mentira");
});
after(async () => {
  if (stack) await stack.stop();
  if (memoria) (memoria.closeAllConnections(), memoria.close());
});

describe("Como se faz, na agenda", () => {
  it("desligado, nada na tela; ligado, a lista do MemorIA, com o caminho que abre", async () => {
    assert.deepEqual(h.latest.folhas, {});
    assert.deepEqual(await c.call("cronologia/folhas/get", {}), { tem: true, abre: "/app/a1b2c3d4_memoria/folha/", erro: "" });
    assert.equal(requests.length, 0, "sem pedir a lista, o MemorIA não é chamado");
    await c.call("cronologia/prefs/set_app", { prefs: { folhas_on: true } });
    isEnabled = false;
    assert.equal((await c.call("cronologia/folhas/get", { lista: true })).erro, "O MemorIA não respondeu. Confira se ele está ligado.");
    isEnabled = true;
    const r = await c.call("cronologia/folhas/get", { lista: true });
    assert.deepEqual([r.erro, r.folhas], ["", SHEETS.map(({ id, titulo: title, bloco: block }) => ({ id, titulo: title, bloco: block }))]);
    assert.deepEqual(requests.at(-1), ["/api/integracao/folhas", "Bearer segredo", "CronologIA"]);
  });
  it("a rotina nova já com a folha; o compromisso comum não tem", async () => {
    await creates(HOME, { summary: "Regar a varanda", start: day(0), end: day(1), rrule: "FREQ=DAILY", description: ROUTINE }, { folha: g("f2") });
    await creates(HOME, { summary: "Festa do Beto", start: day(1), end: day(2) }, { folha: g("f2") });
    const e = await one("Regar a varanda");
    await fromSheet(HOME, e.uid, "f2", "a folha da rotina");
    const party = await one("Festa do Beto");
    for (const uid of [party.uid, "nada"]) await assert.rejects(c.call("cronologia/folhas/guarda", { entity_id: HOME, uid, folha: g("f1") }), { code: "not_found" });
    assert.deepEqual(Object.values(h.latest.folhas), [g("f2")]);
  });
  it("só a folha: troca e tira sem mexer na agenda", async () => {
    const e = await one("Regar a varanda");
    const stashes = (sheet) => c.call("cronologia/folhas/guarda", { entity_id: HOME, uid: e.uid, folha: sheet });
    await stashes(g("f1"));
    await fromSheet(HOME, e.uid, "f1", "trocada");
    await stashes(null);
    await h.wait((x) => !Object.keys(x.folhas).length, "tirada");
    await stashes(g("f2"));
    assert.equal((await one("Regar a varanda")).uid, e.uid);
  });
  it("com outra mudança junto, e a parte nova da série leva a folha", async () => {
    const e = await one("Regar a varanda");
    await change(HOME, e, { description: `${ROUTINE}\nCômodo: Varanda` }, { folha: g("f1") });
    await fromSheet(HOME, e.uid, "f1", "mudou junto");
    const times = async (name) => (await stack.events(HOME, 0, 16)).filter((x) => x.summary === name);
    const after = (await times("Regar a varanda"))[5];
    await change(HOME, after, { summary: "Regar a varanda e a sala" }, { recurrence_id: after.recurrence_id, recurrence_range: "THISANDFUTURE" });
    const newOne = await one("Regar a varanda e a sala");
    await fromSheet(HOME, newOne.uid, "f1", "a parte nova");
    assert.equal(h.latest.folhas[`${HOME}|${e.uid}`].id, "f1", "e a de antes fica");
    // deste dia em diante, outra folha: a de antes não muda
    const more = (await times("Regar a varanda e a sala"))[3];
    await change(HOME, more, { summary: "Regar tudo" }, { recurrence_id: more.recurrence_id, recurrence_range: "THISANDFUTURE", folha: g("f2") });
    await fromSheet(HOME, (await one("Regar tudo")).uid, "f2", "a outra");
    assert.equal(h.latest.folhas[`${HOME}|${e.uid}`].id, "f1");
  });
  it("no calendário do Google, mudar troca o uid, e a folha segue; mudar de calendário também", async () => {
    await creates(GOOGLE, { summary: "Limpar o ar", start: day(2), end: day(3), description: "#manutencao\nA cada: 6 meses\nAvisar: 7 dias antes" }, { folha: g("f1") });
    const a = await one("Limpar o ar", GOOGLE);
    await fromSheet(GOOGLE, a.uid, "f1", "a manutenção");
    await change(GOOGLE, a, { start: day(4), end: day(5) });
    const b = await waitFor(async () => { const e = await one("Limpar o ar", GOOGLE); return e.uid !== a.uid && e; }, { what: "o uid novo", timeout: 20000 });
    await fromSheet(GOOGLE, b.uid, "f1", "seguiu o uid");
    assert.ok(!h.latest.folhas[`${GOOGLE}|${a.uid}`]);
    await change(GOOGLE, b, {}, { para: HOME });
    const d = await one("Limpar o ar");
    await fromSheet(HOME, d.uid, "f1", "seguiu o calendário");
    assert.ok(!h.latest.folhas[`${GOOGLE}|${b.uid}`]);
  });
  it("o apagado leva a folha, e volta com ela", async () => {
    const e = await one("Limpar o ar");
    const { apagado: deleted } = await c.call("calendar/event/delete", { entity_id: HOME, uid: e.uid });
    await h.wait((x) => !x.folhas[`${HOME}|${e.uid}`], "saiu");
    await c.call("cronologia/apagados/voltar", { ids: [deleted] });
    await fromSheet(HOME, (await one("Limpar o ar")).uid, "f1", "voltou com a folha");
  });
  it("as férias refazem a rotina no Google: a parte da volta leva a folha", async () => {
    await creates(GOOGLE, { summary: "Varrer o quintal", start: day(0), end: day(1), rrule: "FREQ=DAILY", description: ROUTINE }, { folha: g("f2") });
    const e = await one("Varrer o quintal", GOOGLE);
    await fromSheet(GOOGLE, e.uid, "f2", "antes das férias");
    await c.call("cronologia/prefs/set_app", { prefs: { away: { from: day(2), to: day(6) } } });
    const back = await waitFor(async () => (await ofName("Varrer o quintal", GOOGLE)).find((x) => x.uid !== e.uid), { what: "a parte da volta", timeout: 20000 });
    await fromSheet(GOOGLE, back.uid, "f2", "a folha da volta");
    await c.call("cronologia/prefs/set_app", { prefs: { away: null } });
    await waitFor(async () => (await stack.events(GOOGLE, 0, 12)).filter((x) => x.summary === "Varrer o quintal").some((x) => x.start.slice(0, 10) === day(4)), { what: "sem as férias", timeout: 20000 });
    for (const x of await ofName("Varrer o quintal", GOOGLE)) await fromSheet(GOOGLE, x.uid, "f2", "sem as férias, a folha");
  });
  it("desligado, some da tela e continua guardado, também depois de reabrir o app", async () => {
    const before = Object.keys(h.latest.folhas).length;
    await c.call("cronologia/prefs/set_app", { prefs: { folhas_on: false } });
    await h.wait((x) => !Object.keys(x.folhas).length, "sumiu");
    await stack.reabrirApp();
    c = await stack.client();
    h = await stack.home(c);
    assert.ok(before >= 3 && Object.keys(storedList()).length >= before, `${before}`);
    await c.call("cronologia/prefs/set_app", { prefs: { folhas_on: true } });
    await h.wait((x) => Object.keys(x.folhas).length >= before, "de volta");
  });
});

describe("pelo CorrerIA", () => {
  let key;
  const url = () => `${stack.url}/api/integracao/ferramentas`;
  const tool = async (name, arguments_ = {}) => {
    const res = await fetch(url(), { method: "POST", headers: { authorization: `Bearer ${key}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: name, argumentos: arguments_, pessoa: { id: "person.ana", nome: "Ana" }, cliente: "Claude" }) });
    const j = await res.json();
    return j.texto || j.erro || JSON.stringify(j);
  };
  /** Um do cronologia_cadastros, pelo nome. */
  const ofRecord = async (name) => JSON.parse(await tool("cadastros")).cadastrados.find((x) => x.nome === name);
  before(async () => {
    await c.call("cronologia/prefs/set_app", { prefs: { correria_on: true } });
    const file = path.join(stack.dirs.share, "cronologia", "correria.json");
    await waitFor(() => fs.existsSync(file), { what: "o correria.json" });
    key = JSON.parse(fs.readFileSync(file, "utf8")).chave;
  });
  it("cria com a folha pelo título, troca, tira, e diz qual é", async () => {
    assert.match(await tool("criar_compromisso", { titulo: "Dar o vermífugo", tipo: "remedio", data: day(1), inicio: "09:00", quem: "Mimi", como_se_faz: "dar o remédio" }), /Como se faz: Dar o remédio\./);
    const r = await waitFor(async () => { const x = await ofRecord("Dar o vermífugo"); return x && x.como_se_faz && x; }, { what: "no cadastros" });
    assert.equal(r.como_se_faz, "Dar o remédio");
    assert.match(await tool("editar_compromisso", { id: r.id, como_se_faz: "f1" }), /Como se faz: Limpar o filtro\./);
    assert.equal((await ofRecord("Dar o vermífugo")).como_se_faz, "Limpar o filtro");
    assert.match(await tool("editar_compromisso", { id: r.id, como_se_faz: "trocar a lâmpada" }), /não achei a folha/);
    assert.match(await tool("editar_compromisso", { id: r.id, como_se_faz: "" }), /[Ss]em o Como se faz/);
    assert.equal((await ofRecord("Dar o vermífugo")).como_se_faz, undefined);
  });
  it("o id do cadastros apaga a rotina, a manutenção e a conta inteiras, com o caminho de volta", async () => {
    await creates(HOME, { summary: "Calibrar os pneus", start: day(0), end: day(1), rrule: "FREQ=WEEKLY", description: ROUTINE });
    await creates(HOME, { summary: "Troca de óleo", start: day(5), end: day(6), description: "#manutencao\nA cada: 1 ano\nAvisar: 7 dias antes\nQuilômetros: 10.000 km\nCarro: Carro da Ana\nFeita com: 40.000 km" });
    await creates(HOME, { summary: "Seguro do carro", start: day(3), end: day(4), rrule: "FREQ=MONTHLY", description: "#conta\nValor: R$ 120,00" });
    for (const [kind, name] of [["Rotina da casa", "Calibrar os pneus"], ["Manutenção", "Troca de óleo"], ["Conta a pagar", "Seguro do carro"]]) {
      const item = await waitFor(() => ofRecord(name), { what: `${name} no cadastros` });
      assert.deepEqual([item.tipo, item.carro], [kind, name === "Troca de óleo" ? "Carro da Ana" : undefined]);
      const didDelete = await tool("apagar_compromisso", { id: item.id, escopo: "este_e_proximos" });
      const [, back] = /Para desfazer: cronologia_trazer_de_volta, id ([^\s.]+)/.exec(didDelete) || [];
      assert.ok(back, `${name}: ${didDelete}`);
      await waitFor(async () => !(await ofName(name)).length, { what: `${name} saiu` });
      await tool("trazer_de_volta", { id: back });
      await one(name);
    }
  });
  it("o carro vendido sai da lista com o caminho de volta, e volta com as leituras, também depois de reabrir o app", async () => {
    assert.match(await tool("anotar_quilometros", { carro: "Carro da Ana", km: 41000 }), /41\.000/);
    const hasLeft = await tool("anotar_quilometros", { carro: "Carro da Ana", tirar_carro: true });
    const [, id] = /Para desfazer: cronologia_anotar_quilometros, carro (\S+), voltar_carro true\.$/.exec(hasLeft) || [];
    assert.ok(id, hasLeft);
    assert.match(hasLeft, /A manutenção dele continua na agenda, só pelo tempo: Troca de óleo\./);
    const ofAna = (x) => (x.carros || []).find((k) => k.nome === "Carro da Ana" && k.km);
    await h.wait((x) => !ofAna(x), "saiu");
    await stack.reabrirApp();
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => x.carros && x.maint.length >= 4, "o CronologIA de novo");
    assert.match(await tool("anotar_quilometros", { carro: id, voltar_carro: true }), /Carro da Ana: de volta na lista, com as leituras\./);
    assert.equal(ofAna(await h.wait(ofAna, "voltou")).km, 41000);
  });
  it("desligado, o como_se_faz sai das ferramentas, menos do mudar_opcoes", async () => {
    const has = async () => (await (await fetch(url(), { headers: { authorization: `Bearer ${key}`, "x-app": "CorrerIA" } })).json()).ferramentas.filter((f) => JSON.stringify(f).includes("como_se_faz")).map((f) => f.nome);
    assert.deepEqual(await has(), ["criar_compromisso", "editar_compromisso", "mudar_opcoes"]);
    assert.match(await tool("mudar_opcoes", { como_se_faz: false }), /Como se faz desligado/);
    assert.deepEqual(await has(), ["mudar_opcoes"]);
  });
});
