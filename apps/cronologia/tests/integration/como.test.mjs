// Integração, Como se faz, contra o Home Assistant simulado e um MemorIA de mentira: a folha entra com a rotina nova, segue o evento que muda de
// dia, de calendário e de uid (o Google), a parte nova da série, o apagado que volta e as férias; as ferramentas do CorrerIA; e o que o InventarIA
// usa (o carro no cadastros, o tirar_carro e o apagar pelo id do cadastros). Tudo inventado.
import { startStack, freePort, waitFor, day } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const CASA = "calendar.casa";
const GOOGLE = "calendar.familia"; // só cria e apaga
const F = (id, titulo, bloco = "Casa") => ({ id, titulo, bloco, bloco_id: "b1", cor: "lilas" });
const FOLHAS = [F("f1", "Limpar o filtro"), F("f2", "Regar as plantas"), F("f3", "Dar o remédio", "Bichos")];
const g = (id) => ({ id, titulo: FOLHAS.find((x) => x.id === id).titulo });
const ROTINA = "#rotina\nQuem faz: Davi\nPontos: 5";
let stack;
let c;
let h;
let memoria;
let ligada = true;
const pedidos = [];

/** Um por evento, com a primeira vez dele. */
const doNome = async (nome, cal = CASA) => [...new Map((await stack.events(cal, 0, 20)).filter((e) => e.summary === nome).reverse().map((e) => [e.uid, e])).values()];
const um = (nome, cal) => waitFor(async () => { const l = await doNome(nome, cal); return l.length === 1 && l[0]; }, { what: `um só: ${nome}`, timeout: 20000 });
const cria = (entity_id, event, mais = {}) => c.call("calendar/event/create", { entity_id, event, ...mais });
const muda = (entity_id, e, event, mais = {}) => c.call("calendar/event/update", { entity_id, uid: e.uid, antes: e, event: { summary: e.summary, start: e.start, end: e.end, ...(e.rrule ? { rrule: e.rrule } : {}), description: e.description, ...event }, ...mais });
const daFolha = (cal, uid, id, oque) => h.wait((x) => ((x.folhas || {})[`${cal}|${uid}`] || {}).id === id, oque);
const guardadas = () => stack.guardado().folhas;

before(async () => {
  const porta = await freePort();
  memoria = http.createServer((req, res) => {
    pedidos.push([req.url, req.headers.authorization, req.headers["x-app"]]);
    res.writeHead(ligada ? 200 : 500, { "content-type": "application/json" });
    res.end(JSON.stringify(ligada ? { versao: "1.140.0", folhas: FOLHAS } : {}));
  });
  await new Promise((r) => memoria.listen(porta, "127.0.0.1", r));
  const info = { app: "memoria", nome: "MemorIA", url: `http://127.0.0.1:${porta}`, ip_url: null, chave: "segredo", versao: "1.140.0", agora: "/api/integracao/agora", folhas: "/api/integracao/folhas", abre_folha: "/folha/", painel: "/app/a1b2c3d4_memoria" };
  const carros = [{ id: "ana", nome: "Carro da Ana", sensor: "", por_mes: 1000, leituras: [{ em: day(-40), km: 40000 }] }];
  stack = await startStack({ fakeEnv: { FAKE_EXTRA_CALENDARS: "1" }, share: { "memoria/integracao.json": info }, data: { app: { carros_on: true }, carros } });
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
    assert.equal(pedidos.length, 0, "sem pedir a lista, o MemorIA não é chamado");
    await c.call("cronologia/prefs/set_app", { prefs: { folhas_on: true } });
    ligada = false;
    assert.equal((await c.call("cronologia/folhas/get", { lista: true })).erro, "O MemorIA não respondeu. Confira se ele está ligado.");
    ligada = true;
    const r = await c.call("cronologia/folhas/get", { lista: true });
    assert.deepEqual([r.erro, r.folhas], ["", FOLHAS.map(({ id, titulo, bloco }) => ({ id, titulo, bloco }))]);
    assert.deepEqual(pedidos.at(-1), ["/api/integracao/folhas", "Bearer segredo", "CronologIA"]);
  });
  it("a rotina nova já com a folha; o compromisso comum não tem", async () => {
    await cria(CASA, { summary: "Regar a varanda", start: day(0), end: day(1), rrule: "FREQ=DAILY", description: ROTINA }, { folha: g("f2") });
    await cria(CASA, { summary: "Festa do Beto", start: day(1), end: day(2) }, { folha: g("f2") });
    const e = await um("Regar a varanda");
    await daFolha(CASA, e.uid, "f2", "a folha da rotina");
    const festa = await um("Festa do Beto");
    for (const uid of [festa.uid, "nada"]) await assert.rejects(c.call("cronologia/folhas/guarda", { entity_id: CASA, uid, folha: g("f1") }), { code: "not_found" });
    assert.deepEqual(Object.values(h.latest.folhas), [g("f2")]);
  });
  it("só a folha: troca e tira sem mexer na agenda", async () => {
    const e = await um("Regar a varanda");
    const guarda = (folha) => c.call("cronologia/folhas/guarda", { entity_id: CASA, uid: e.uid, folha });
    await guarda(g("f1"));
    await daFolha(CASA, e.uid, "f1", "trocada");
    await guarda(null);
    await h.wait((x) => !Object.keys(x.folhas).length, "tirada");
    await guarda(g("f2"));
    assert.equal((await um("Regar a varanda")).uid, e.uid);
  });
  it("com outra mudança junto, e a parte nova da série leva a folha", async () => {
    const e = await um("Regar a varanda");
    await muda(CASA, e, { description: `${ROTINA}\nCômodo: Varanda` }, { folha: g("f1") });
    await daFolha(CASA, e.uid, "f1", "mudou junto");
    const vezes = async (nome) => (await stack.events(CASA, 0, 16)).filter((x) => x.summary === nome);
    const depois = (await vezes("Regar a varanda"))[5];
    await muda(CASA, depois, { summary: "Regar a varanda e a sala" }, { recurrence_id: depois.recurrence_id, recurrence_range: "THISANDFUTURE" });
    const nova = await um("Regar a varanda e a sala");
    await daFolha(CASA, nova.uid, "f1", "a parte nova");
    assert.equal(h.latest.folhas[`${CASA}|${e.uid}`].id, "f1", "e a de antes fica");
    // deste dia em diante, outra folha: a de antes não muda
    const mais = (await vezes("Regar a varanda e a sala"))[3];
    await muda(CASA, mais, { summary: "Regar tudo" }, { recurrence_id: mais.recurrence_id, recurrence_range: "THISANDFUTURE", folha: g("f2") });
    await daFolha(CASA, (await um("Regar tudo")).uid, "f2", "a outra");
    assert.equal(h.latest.folhas[`${CASA}|${e.uid}`].id, "f1");
  });
  it("no calendário do Google, mudar troca o uid, e a folha segue; mudar de calendário também", async () => {
    await cria(GOOGLE, { summary: "Limpar o ar", start: day(2), end: day(3), description: "#manutencao\nA cada: 6 meses\nAvisar: 7 dias antes" }, { folha: g("f1") });
    const a = await um("Limpar o ar", GOOGLE);
    await daFolha(GOOGLE, a.uid, "f1", "a manutenção");
    await muda(GOOGLE, a, { start: day(4), end: day(5) });
    const b = await waitFor(async () => { const e = await um("Limpar o ar", GOOGLE); return e.uid !== a.uid && e; }, { what: "o uid novo", timeout: 20000 });
    await daFolha(GOOGLE, b.uid, "f1", "seguiu o uid");
    assert.ok(!h.latest.folhas[`${GOOGLE}|${a.uid}`]);
    await muda(GOOGLE, b, {}, { para: CASA });
    const d = await um("Limpar o ar");
    await daFolha(CASA, d.uid, "f1", "seguiu o calendário");
    assert.ok(!h.latest.folhas[`${GOOGLE}|${b.uid}`]);
  });
  it("o apagado leva a folha, e volta com ela", async () => {
    const e = await um("Limpar o ar");
    const { apagado } = await c.call("calendar/event/delete", { entity_id: CASA, uid: e.uid });
    await h.wait((x) => !x.folhas[`${CASA}|${e.uid}`], "saiu");
    await c.call("cronologia/apagados/voltar", { ids: [apagado] });
    await daFolha(CASA, (await um("Limpar o ar")).uid, "f1", "voltou com a folha");
  });
  it("as férias refazem a rotina no Google: a parte da volta leva a folha", async () => {
    await cria(GOOGLE, { summary: "Varrer o quintal", start: day(0), end: day(1), rrule: "FREQ=DAILY", description: ROTINA }, { folha: g("f2") });
    const e = await um("Varrer o quintal", GOOGLE);
    await daFolha(GOOGLE, e.uid, "f2", "antes das férias");
    await c.call("cronologia/prefs/set_app", { prefs: { away: { from: day(2), to: day(6) } } });
    const volta = await waitFor(async () => (await doNome("Varrer o quintal", GOOGLE)).find((x) => x.uid !== e.uid), { what: "a parte da volta", timeout: 20000 });
    await daFolha(GOOGLE, volta.uid, "f2", "a folha da volta");
    await c.call("cronologia/prefs/set_app", { prefs: { away: null } });
    await waitFor(async () => (await stack.events(GOOGLE, 0, 12)).filter((x) => x.summary === "Varrer o quintal").some((x) => x.start.slice(0, 10) === day(4)), { what: "sem as férias", timeout: 20000 });
    for (const x of await doNome("Varrer o quintal", GOOGLE)) await daFolha(GOOGLE, x.uid, "f2", "sem as férias, a folha");
  });
  it("desligado, some da tela e continua guardado, também depois de reabrir o app", async () => {
    const antes = Object.keys(h.latest.folhas).length;
    await c.call("cronologia/prefs/set_app", { prefs: { folhas_on: false } });
    await h.wait((x) => !Object.keys(x.folhas).length, "sumiu");
    await stack.reabrirApp();
    c = await stack.client();
    h = await stack.home(c);
    assert.ok(antes >= 3 && Object.keys(guardadas()).length >= antes, `${antes}`);
    await c.call("cronologia/prefs/set_app", { prefs: { folhas_on: true } });
    await h.wait((x) => Object.keys(x.folhas).length >= antes, "de volta");
  });
});

describe("pelo CorrerIA", () => {
  let chave;
  const url = () => `${stack.url}/api/integracao/ferramentas`;
  const tool = async (nome, argumentos = {}) => {
    const res = await fetch(url(), { method: "POST", headers: { authorization: `Bearer ${chave}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome, argumentos, pessoa: { id: "person.ana", nome: "Ana" }, cliente: "Claude" }) });
    const j = await res.json();
    return j.texto || j.erro || JSON.stringify(j);
  };
  /** Um do cronologia_cadastros, pelo nome. */
  const doCadastro = async (nome) => JSON.parse(await tool("cadastros")).cadastrados.find((x) => x.nome === nome);
  before(async () => {
    await c.call("cronologia/prefs/set_app", { prefs: { correria_on: true } });
    const file = path.join(stack.dirs.share, "cronologia", "correria.json");
    await waitFor(() => fs.existsSync(file), { what: "o correria.json" });
    chave = JSON.parse(fs.readFileSync(file, "utf8")).chave;
  });
  it("cria com a folha pelo título, troca, tira, e diz qual é", async () => {
    assert.match(await tool("criar_compromisso", { titulo: "Dar o vermífugo", tipo: "remedio", data: day(1), inicio: "09:00", quem: "Mimi", como_se_faz: "dar o remédio" }), /Como se faz: Dar o remédio\./);
    const r = await waitFor(async () => { const x = await doCadastro("Dar o vermífugo"); return x && x.como_se_faz && x; }, { what: "no cadastros" });
    assert.equal(r.como_se_faz, "Dar o remédio");
    assert.match(await tool("editar_compromisso", { id: r.id, como_se_faz: "f1" }), /Como se faz: Limpar o filtro\./);
    assert.equal((await doCadastro("Dar o vermífugo")).como_se_faz, "Limpar o filtro");
    assert.match(await tool("editar_compromisso", { id: r.id, como_se_faz: "trocar a lâmpada" }), /não achei a folha/);
    assert.match(await tool("editar_compromisso", { id: r.id, como_se_faz: "" }), /[Ss]em o Como se faz/);
    assert.equal((await doCadastro("Dar o vermífugo")).como_se_faz, undefined);
  });
  it("o id do cadastros apaga a rotina, a manutenção e a conta inteiras, com o caminho de volta", async () => {
    await cria(CASA, { summary: "Calibrar os pneus", start: day(0), end: day(1), rrule: "FREQ=WEEKLY", description: ROTINA });
    await cria(CASA, { summary: "Troca de óleo", start: day(5), end: day(6), description: "#manutencao\nA cada: 1 ano\nAvisar: 7 dias antes\nQuilômetros: 10.000 km\nCarro: Carro da Ana\nFeita com: 40.000 km" });
    await cria(CASA, { summary: "Seguro do carro", start: day(3), end: day(4), rrule: "FREQ=MONTHLY", description: "#conta\nValor: R$ 120,00" });
    for (const [tipo, nome] of [["Rotina da casa", "Calibrar os pneus"], ["Manutenção", "Troca de óleo"], ["Conta a pagar", "Seguro do carro"]]) {
      const item = await waitFor(() => doCadastro(nome), { what: `${nome} no cadastros` });
      assert.deepEqual([item.tipo, item.carro], [tipo, nome === "Troca de óleo" ? "Carro da Ana" : undefined]);
      const apagou = await tool("apagar_compromisso", { id: item.id, escopo: "este_e_proximos" });
      const [, volta] = /Para desfazer: cronologia_trazer_de_volta, id ([^\s.]+)/.exec(apagou) || [];
      assert.ok(volta, `${nome}: ${apagou}`);
      await waitFor(async () => !(await doNome(nome)).length, { what: `${nome} saiu` });
      await tool("trazer_de_volta", { id: volta });
      await um(nome);
    }
  });
  it("o carro vendido sai da lista com o caminho de volta, e volta com as leituras, também depois de reabrir o app", async () => {
    assert.match(await tool("anotar_quilometros", { carro: "Carro da Ana", km: 41000 }), /41\.000/);
    const saiu = await tool("anotar_quilometros", { carro: "Carro da Ana", tirar_carro: true });
    const [, id] = /Para desfazer: cronologia_anotar_quilometros, carro (\S+), voltar_carro true\.$/.exec(saiu) || [];
    assert.ok(id, saiu);
    assert.match(saiu, /A manutenção dele continua na agenda, só pelo tempo: Troca de óleo\./);
    const daAna = (x) => (x.carros || []).find((k) => k.nome === "Carro da Ana" && k.km);
    await h.wait((x) => !daAna(x), "saiu");
    await stack.reabrirApp();
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => x.carros && x.maint.length >= 4, "o CronologIA de novo");
    assert.match(await tool("anotar_quilometros", { carro: id, voltar_carro: true }), /Carro da Ana: de volta na lista, com as leituras\./);
    assert.equal(daAna(await h.wait(daAna, "voltou")).km, 41000);
  });
  it("desligado, o como_se_faz sai das ferramentas, menos do mudar_opcoes", async () => {
    const tem = async () => (await (await fetch(url(), { headers: { authorization: `Bearer ${chave}`, "x-app": "CorrerIA" } })).json()).ferramentas.filter((f) => JSON.stringify(f).includes("como_se_faz")).map((f) => f.nome);
    assert.deepEqual(await tem(), ["criar_compromisso", "editar_compromisso", "mudar_opcoes"]);
    assert.match(await tool("mudar_opcoes", { como_se_faz: false }), /Como se faz desligado/);
    assert.deepEqual(await tem(), ["mudar_opcoes"]);
  });
});
