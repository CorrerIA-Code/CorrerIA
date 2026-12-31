// «Como se faz»: a folha do MemorIA que explica uma tarefa. O leitor (shared/how-to-pages.js), o que se guarda, as ferramentas do CorrerIA e a tela
// (how-to.js). E o Trazer de volta e o equipamento do filtro, pelas ferramentas. O MemorIA é um servidor de mentira; folhas, tarefas e pessoas
// inventadas.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { text, click, fire, controls } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { screenOf } from "./_panel.mjs";
import { Sheets, sheetOk } from "../rootfs/app/shared/how-to-pages.js";
import * as byTask from "../rootfs/app/services/per-task.js";
import { Tools } from "../rootfs/app/ai/tools.js";
import { Store } from "../rootfs/app/data/store.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

const SHEETS = [
  { id: "limpar1", titulo: "Limpar o filtro do ar", bloco: "Casa", bloco_id: "b1", cor: "azul", fotos: 3 },
  { id: "jardim1", titulo: "Podar a roseira", bloco: "Jardim", bloco_id: "b2", cor: "verde" },
  { id: "limpar2", titulo: "Limpar o filtro da piscina", bloco: "Jardim", bloco_id: "b2", cor: "verde" },
];
const servers = [];
after(() => servers.forEach((s) => (s.closeAllConnections(), s.close())));

/** Um MemorIA de mentira: responde às folhas a quem traz a chave. */
async function memoria({ folhas: sheets = SHEETS, status = 200, corpo: body = null } = {}) {
  const requests = [];
  const s = http.createServer((req, res) => {
    requests.push({ url: req.url, chave: req.headers.authorization, app: req.headers["x-app"] });
    res.writeHead(req.headers.authorization === "Bearer inventada" ? status : 401, { "content-type": "application/json" });
    res.end(body ?? JSON.stringify({ versao: "1.140.0", folhas: sheets }));
  });
  await new Promise((r) => s.listen(0, "127.0.0.1", r));
  servers.push(s);
  return { url: `http://127.0.0.1:${s.address().port}`, pedidos: requests };
}
function share(j) {
  const root = tmpDir("folhas");
  if (j) {
    fs.mkdirSync(path.join(root, "memoria"), { recursive: true });
    fs.writeFileSync(path.join(root, "memoria", "integracao.json"), typeof j === "string" ? j : JSON.stringify(j));
  }
  return root;
}
const CONNECTION = { chave: "inventada", versao: "1.140.0", folhas: "/api/integracao/folhas", painel: "/app/a1b2c3d4_memoria", abre_folha: "/folha/" };

describe("o leitor das folhas do MemorIA", () => {
  it("sem o MemorIA, ou com um de antes da 1.140.0, não há o que escolher", async () => {
    for (const j of [null, "{", { ...CONNECTION, url: "http://x.exemplo", folhas: undefined }, { ...CONNECTION, url: "" }]) {
      const f = new Sheets({ shareRoot: share(j), app: "ResolvIA", log: fakeLog() });
      assert.deepEqual(f.estado(), { tem: false, abre: null });
      await assert.rejects(f.lista(), { code: "sem_memoria", message: /1\.140\.0/ });
    }
  });

  it("a lista vem com a chave, limpa, e vale por 20 segundos; o caminho abre a folha dentro do Home Assistant", async () => {
    const m = await memoria({ folhas: [...SHEETS, { id: "../x", titulo: "fora" }, null, { id: "sem", titulo: "" }] });
    let time = 1000;
    const f = new Sheets({ shareRoot: share({ ...CONNECTION, url: `${m.url}/` }), app: "ResolvIA", log: fakeLog(), agora: () => time });
    assert.deepEqual(f.estado(), { tem: true, abre: "/app/a1b2c3d4_memoria/folha/" });
    assert.deepEqual((await f.lista()).map((x) => `${x.id}|${x.titulo}|${x.bloco}`), ["limpar1|Limpar o filtro do ar|Casa", "jardim1|Podar a roseira|Jardim", "limpar2|Limpar o filtro da piscina|Jardim", "sem|Folha|"]);
    await f.lista();
    assert.deepEqual(m.pedidos, [{ url: "/api/integracao/folhas", chave: "Bearer inventada", app: "ResolvIA" }]);
    time += 20001;
    await f.lista();
    assert.equal(m.pedidos.length, 2);
    // o painel que não é o de um app do Home Assistant não vira link
    for (const dashboard of [null, "https://fora.exemplo/app/x", "/app/../x"]) assert.equal(new Sheets({ shareRoot: share({ ...CONNECTION, url: m.url, painel: dashboard }), app: "ResolvIA", log: fakeLog() }).estado().abre, null);
  });

  it("um endereço que não responde passa para o outro; nenhum: diz o que fazer, sem a chave no registro", async () => {
    const m = await memoria();
    const f = new Sheets({ shareRoot: share({ ...CONNECTION, url: "http://127.0.0.1:9", ip_url: m.url }), app: "ResolvIA", log: fakeLog() });
    assert.equal((await f.lista()).length, 3);
    for (const bad of [await memoria({ status: 500 }), await memoria({ corpo: "oi" }), await memoria({ corpo: '{"folhas":1}' })]) {
      const log = fakeLog();
      await assert.rejects(new Sheets({ shareRoot: share({ ...CONNECTION, url: bad.url }), app: "ResolvIA", log }).lista(), { code: "memoria", message: "O MemorIA não respondeu. Confira se ele está ligado." });
      assert.doesNotMatch(JSON.stringify(log), /inventada/);
    }
  });

  it("acha pelo id, pelo título inteiro ou por um pedaço; de duas, pede o id", async () => {
    const m = await memoria();
    const f = new Sheets({ shareRoot: share({ ...CONNECTION, url: m.url }), app: "ResolvIA", log: fakeLog() });
    assert.equal(await f.acha("  "), null);
    assert.deepEqual(await f.acha("limpar2"), { id: "limpar2", titulo: "Limpar o filtro da piscina" });
    assert.deepEqual(await f.acha("PODAR a roseira"), { id: "jardim1", titulo: "Podar a roseira" });
    assert.deepEqual(await f.acha("roseira"), { id: "jardim1", titulo: "Podar a roseira" });
    await assert.rejects(f.acha("limpar o filtro"), /mais de uma folha.*Casa \(id limpar1\); .*Jardim \(id limpar2\)/);
    await assert.rejects(f.acha("trocar o gás"), /não achei a folha "trocar o gás"/);
  });

  it("o que se guarda é só o id e o título, igual dos dois lados", () => {
    for (const ok of [sheetOk, byTask.sheetOk]) {
      assert.deepEqual(ok({ id: "a-1_B", titulo: "  Trocar   o gás ", bloco: "x", texto: "segredo" }), { id: "a-1_B", titulo: "Trocar o gás" });
      assert.deepEqual(ok({ id: "a" }), { id: "a", titulo: "Folha" });
      assert.equal(ok({ id: "a", titulo: "x".repeat(300) }).titulo.length, 200);
      for (const bad of [null, "a", {}, { id: 3 }, { id: "a/b" }, { id: "x".repeat(65) }]) assert.equal(ok(bad), null);
    }
  });
});

// ------------------------------------------------------------ as ferramentas

const ALL_LISTS = () => [
  { id: "todo.casa", name: "Casa", features: 127, items: [{ uid: "c1", summary: "Limpar o ar", status: "needs_action" }, { uid: "c2", summary: "Lavar o quintal", status: "needs_action" }] },
  { id: "todo.jardim", name: "Jardim", features: 127, items: [] },
];
function tools({ folha: sheet = true, equips = true, apagados: deleted = [], listas: allLists = ALL_LISTS() } = {}) {
  const store = new Store(path.join(tmpDir("rv195"), "data"), fakeLog());
  const calls = [];
  const ruleList = [];
  let n = 1;
  const src = (id) => allLists.find((l) => l.id === id);
  const c = {
    lists: async () => allLists.map(({ items, ...l }) => ({ hidden: false, owner: "", unavailable: false, due: true, ...l })),
    items: async (id) => structuredClone(src(id).items),
    call: async (s, d, id, more) => {
      calls.push(more ? [s, d, id, more] : [s, d, id]);
      const l = src(id);
      if (s === "add_item") l.items.push({ uid: `n${n++}`, summary: d.item, status: "needs_action", due: d.due_date || d.due_datetime });
      if (s === "remove_item") l.items = l.items.filter((i) => !d.item.includes(i.uid));
      if (s === "update_item") Object.assign(l.items.find((i) => i.uid === d.item), d.rename ? { summary: d.rename } : {}, d.status ? { status: d.status } : {});
    },
    store,
    recurring: { ruleOf: () => null, setRule: (r) => ruleList.push(r), removeFor() {}, touched() {}, list: () => [] },
    placar: { read: () => null, mirrored: () => null, participant: () => null },
    inventaria: { state: { comodos: [], itens: [{ id: "ar1", nome: "Ar da sala", comodo: "" }] }, nameOf: () => "", itemLabel: (i) => i.nome, refresh: async () => {} },
    roomsFromEquips() {},
    changed() {},
    on: () => ({ due: true, repeat: true, points: false, rooms: false, equips, ext: true, tempo: true, dividir: true, folha: sheet }),
    folha: async (v) => {
      if (!v) return null;
      if (v === "xis") throw new Error('não achei a folha "xis" no MemorIA.');
      return { id: "limpar1", titulo: "Limpar o filtro do ar" };
    },
    apagados: () => deleted,
    guardado: (id, name) => (name === "Limpar o ar" ? { id: "abc123" } : null),
    now: () => Date.parse("2026-11-02T09:00:00-03:00"),
  };
  const t = new Tools(c);
  const run = (name, a = {}) => t.callFn(name, a);
  return { t, run, ler: async (...a) => JSON.parse(await run(...a)), store, calls, listas: allLists, regras: ruleList, apagados: deleted };
}

describe("pelo CorrerIA: como se faz", () => {
  it("cria, muda, mostra e tira a folha; mudar o nome ou a lista leva a folha junto", async () => {
    const s = tools();
    const r = await s.run("criar_tarefa", { lista: "Casa", texto: "Trocar o filtro", como_se_faz: "filtro do ar" });
    assert.match(r, /como se faz: Limpar o filtro do ar/);
    assert.deepEqual(s.store.ofTask("folhas", "todo.casa", "Trocar o filtro"), { id: "limpar1", titulo: "Limpar o filtro do ar" });
    assert.equal((await s.ler("tarefas", { busca: "trocar" })).tarefas[0].como_se_faz, "Limpar o filtro do ar");
    await s.run("editar_tarefa", { id: "Trocar o filtro", texto: "Trocar os filtros" });
    assert.ok(s.store.ofTask("folhas", "todo.casa", "Trocar os filtros"));
    await s.run("editar_tarefa", { id: "Trocar os filtros", mover_para: "Jardim" });
    assert.ok(s.store.ofTask("folhas", "todo.jardim", "Trocar os filtros"));
    assert.equal(s.store.ofTask("folhas", "todo.casa", "Trocar os filtros"), null);
    await s.run("editar_tarefa", { id: "Trocar os filtros", como_se_faz: "" });
    assert.equal(s.store.ofTask("folhas", "todo.jardim", "Trocar os filtros"), null);
    await assert.rejects(s.run("editar_tarefa", { id: "Limpar o ar", como_se_faz: "xis" }), /como_se_faz: não achei a folha "xis"/);
  });

  it("com a chave desligada, o argumento não existe, e quem manda assim mesmo é avisado", async () => {
    const s = tools({ folha: false });
    const props = (name) => s.t.lista().find((x) => x.nome === name).entrada.properties;
    assert.ok(!("como_se_faz" in props("criar_tarefa")) && !("como_se_faz" in props("editar_tarefa")));
    assert.ok("como_se_faz" in tools().t.lista().find((x) => x.nome === "criar_tarefa").entrada.properties);
    await assert.rejects(s.run("editar_tarefa", { id: "Limpar o ar", como_se_faz: "filtro" }), /como_se_faz|Como se faz está desligado/);
    s.store.putInTasks("folhas", [{ entity_id: "todo.casa", summary: "Limpar o ar", valor: SHEETS[0] }]);
    assert.equal((await s.ler("tarefas")).tarefas.find((x) => x.tarefa === "Limpar o ar" || x.texto === "Limpar o ar").como_se_faz, undefined);
  });
});

describe("pelo CorrerIA: o que é de um equipamento, e o Trazer de volta", () => {
  it("só as de um equipamento, pelo nome ou pelo id, também o que já saiu do InventarIA", async () => {
    const s = tools();
    s.store.setEquip("todo.casa", "Limpar o ar", ["ar1"]);
    s.store.setEquip("todo.casa", "Lavar o quintal", ["vendido9"]);
    assert.equal((await s.ler("tarefas", { equipamento: "ar da sala" })).encontradas, 1);
    assert.equal((await s.ler("tarefas", { equipamento: "ar1" })).encontradas, 1);
    assert.equal((await s.ler("tarefas", { equipamento: "vendido9" })).encontradas, 1);
    await assert.rejects(s.run("tarefas", { equipamento: "Trator" }), /Trator/);
    await assert.rejects(tools({ equips: false }).run("tarefas", { equipamento: "ar1" }), /Usar equipamentos está desligado/);
  });

  it("apagar diz como desfazer; trazer de volta põe a tarefa, a repetição e o resto", async () => {
    const s = tools();
    assert.match(await s.run("apagar_tarefa", { id: "Limpar o ar" }), /Apagada: Limpar o ar \(Casa\)\. Para desfazer: resolvia_trazer_de_volta, id abc123\.$/);
    assert.doesNotMatch(await s.run("apagar_tarefa", { id: "Lavar o quintal" }), /desfazer/);
    assert.equal(await s.run("apagados"), "Nenhuma tarefa apagada.");
    s.apagados.push(
      { id: "abc123", em: Date.parse("2026-11-01T10:00:00-03:00"), lista: "todo.casa", nome: "Casa", item: { summary: "Limpar o ar", description: "Com pano", due: "2026-11-20", status: "completed" }, tinha: { points: 0, rooms: [], equips: ["ar1"], ext: "Técnico", passos: [{ t: "Desligar", f: false }], tempo: { m: 20 }, dono: "Ana", nao: ["Beto"], folha: SHEETS[0], chegar: [], photos: [], regra: { repeat_days: 30 } } },
      { id: "sumiu", em: 0, lista: "todo.nada", nome: "Antiga", item: { summary: "X", status: "needs_action" }, tinha: {} },
      { id: "simples", em: Date.parse("2026-11-01T10:00:00-03:00"), lista: "todo.jardim", nome: "Jardim", item: { summary: "Regar", status: "needs_action" }, tinha: {} },
    );
    const l = await s.ler("apagados");
    assert.deepEqual(l.apagados[0], { id: "abc123", tarefa: "Limpar o ar", lista: "Casa", apagada_em: "2026-11-01", prazo: "2026-11-20" });
    assert.match(await s.run("trazer_de_volta", { id: "abc123" }), /^De volta em Casa: Limpar o ar\. id: todo\.casa:n1$/);
    const add = s.calls.find((c) => c[0] === "add_item");
    assert.deepEqual([add[1].item, add[1].due_date, add[1].description], ["Limpar o ar", "2026-11-20", "Com pano"]);
    assert.deepEqual(add.at(-1), { volta: "abc123" }, "só ela sai dos Apagados");
    assert.deepEqual(s.regras, [{ entity_id: "todo.casa", uid: "n1", summary: "Limpar o ar", repeat_days: 30 }]);
    const g = (field) => s.store.ofTask(field, "todo.casa", "Limpar o ar");
    assert.deepEqual([g("folhas").id, g("quem"), g("tempos").m, s.store.equipsFor("todo.casa", "Limpar o ar"), s.store.externalFor("todo.casa", "Limpar o ar")], ["limpar1", "Ana", 20, ["ar1"], "Técnico"]);
    assert.deepEqual(g("nao_faz"), ["Beto"], "quem não faz também volta");
    assert.equal(s.listas[0].items.at(-1).status, "completed", "a que estava feita volta feita");
    assert.match(await s.run("trazer_de_volta", { id: "simples" }), /^De volta em Jardim: Regar/);
    await assert.rejects(s.run("trazer_de_volta", { id: "sumiu" }), /A lista Antiga não existe mais/);
    await assert.rejects(s.run("trazer_de_volta", { id: "zzz" }), /Não está nos Apagados/);
  });
});

// ------------------------------------------------------------ a tela

const screen = (app = { folhas_on: true }, sheets = { tem: true, abre: "/app/a1b2c3d4_memoria/folha/" }) => {
  const p = screenOf({ "todo.casa": { nome: "Casa", itens: [{ summary: "Limpar o ar" }, { summary: "Lavar o quintal" }] } }, { app });
  Object.assign(p, { _folhas: sheets, _sheetsKind: "resolvia/folhas/get", foi: [], _openHAPath: (x) => p.foi.push(x), salvou: [], _saveAppPrefs: (m) => p.salvou.push(m), pedidos2: [] });
  p._daTarefa = { folhas: { "todo.casa": { "limpar o ar": { id: "limpar1", titulo: "Limpar o filtro do ar" } } } };
  p._setForm = (m) => (p._form = { ...p._form, ...m });
  return p;
};

describe("a tela: Como se faz", () => {
  it("o botão abre a folha no MemorIA, sem abrir a tarefa; sem a chave, a folha ou o MemorIA, nada", () => {
    const p = screen();
    const sheet = p._stored("folhas", "todo.casa", "Limpar o ar");
    const ev = { parou: 0, stopPropagation: () => ev.parou++ };
    const b = controls(p._renderHow(sheet))[0];
    b.on.click(ev);
    b.on.keydown(ev);
    assert.deepEqual([p.foi, ev.parou, b.aria], [["/app/a1b2c3d4_memoria/folha/limpar1"], 2, "Como se faz: Limpar o filtro do ar"]);
    assert.match(b.attrs, /tag how-to/);
    for (const q of [screen({}), screen(undefined, { tem: true, abre: null }), screen(undefined, null)]) assert.equal(text(q._renderHow(sheet)), "");
    assert.equal(text(p._renderHow(null)), "");
  });

  it("na linha da tarefa e na janela Passos", () => {
    const p = screen();
    const l = p._list("todo.casa");
    assert.match(text(p._renderItem(l, p.item("todo.casa", "Limpar o ar"), {})), /Como se faz/);
    assert.doesNotMatch(text(p._renderItem(l, p.item("todo.casa", "Lavar o quintal"), {})), /Como se faz/);
    p._form = { listId: "todo.casa", key: "todo.casa-0", nome: "Limpar o ar" };
    assert.match(text(p._renderSteps()), /Como se faz/);
  });

  it("o campo: lê a lista ao abrir, procura, escolhe e tira", async () => {
    const p = screen({ folhas_on: true }, { tem: true, abre: "/x/folha/" });
    const manyList = [...SHEETS, ...Array.from({ length: 6 }, (_, i) => ({ id: `f${i}`, titulo: `Receita ${i}`, bloco: "Cozinha" }))];
    p.hass = { ...p.hass, callWS: async (m) => (p.pedidos2.push(m), { tem: true, abre: "/x/folha/", erro: "", folhas: manyList }) };
    p._form = {};
    assert.match(text(p._renderSheetField(p._form)), /Lendo as folhas…/);
    p._renderSheetField(p._form); // outro desenho, enquanto lê, não pede de novo
    await new Promise((r) => setTimeout(r, 5));
    assert.deepEqual(p.pedidos2, [{ type: "resolvia/folhas/get", lista: true }]);
    let v = p._renderSheetField(p._form);
    assert.match(text(v), /Limpar o filtro do ar\s*Casa/);
    assert.match(text(v), /Ver mais \(3\)/);
    click(v, /Ver mais/);
    assert.match(text(p._renderSheetField(p._form)), /Receita 5/);
    fire(p._renderSheetField(p._form), "Procurar folha", "input", { target: { value: "jardim filtro" } });
    v = p._renderSheetField(p._form);
    assert.match(text(v), /Limpar o filtro da piscina/);
    assert.doesNotMatch(text(v), /Podar/);
    click(v, /Limpar o filtro da piscina/);
    assert.deepEqual([p._form.folha, p._form.folhaQ], [{ id: "limpar2", titulo: "Limpar o filtro da piscina" }, ""]);
    v = p._renderSheetField(p._form);
    assert.match(text(v), /Limpar o filtro da piscina\s*Folha do MemorIA/);
    click(v, "Tirar Limpar o filtro da piscina");
    assert.equal(p._form.folha, null);
    p._setForm({ folhaQ: "zzz" });
    assert.match(text(p._renderSheetField(p._form)), /Nada com esse nome/);
    assert.equal(text(screen({})._renderSheetField({})), "", "desligado, sem o campo");
  });

  it("a folha escrita agora no MemorIA aparece na janela seguinte, sem recarregar a tela", async () => {
    const p = screen();
    let sheets = [];
    p.hass = { ...p.hass, callWS: async (m) => ({ tem: true, abre: "/x/folha/", erro: "", ...(m.lista ? { folhas: sheets } : {}) }) };
    Object.assign(p, { _loadPoints: () => {}, _openSheet: (k, f) => (p._form = f) });
    const settled = () => new Promise((r) => setTimeout(r, 5));
    const l = p._list("todo.casa");
    for (const open of [() => p._openEdit(l, p.item("todo.casa", "Lavar o quintal")), () => p._openAdd("todo.casa")]) {
      sheets = [];
      p._folhas = { tem: true, abre: "/x/folha/" };
      open();
      p._renderSheetField(p._form);
      await settled();
      assert.match(text(p._renderSheetField(p._form)), /Nenhuma folha no MemorIA\. Escreva lá/);
      sheets = SHEETS;
      open();
      await settled();
      assert.match(text(p._renderSheetField(p._form)), /Podar a roseira\s*Jardim/);
    }
  });

  it("quem não abre o MemorIA (Quem abre este módulo) não vê o botão nem as folhas de lá; a escolhida fica no campo", () => {
    const p = screen({ folhas_on: true }, { tem: true, abre: null, fechado: true });
    assert.equal(text(p._renderSheetField({})), "");
    assert.deepEqual(p.pedidos2, []);
    assert.match(text(p._renderSheetField({ folha: { id: "a", titulo: "A folha" } })), /A folha/);
  });

  it("sem resposta: diz, e o Tentar de novo pede outra vez; sem nenhuma folha, ensina", async () => {
    const p = screen();
    let occasion = 0;
    p.hass = { ...p.hass, callWS: async () => (occasion++ ? { tem: true, erro: "", folhas: [] } : Promise.reject(new Error("caiu"))) };
    p._form = {};
    p._renderSheetField(p._form);
    await new Promise((r) => setTimeout(r, 5));
    const v = p._renderSheetField(p._form);
    assert.match(text(v), /O MemorIA não respondeu/);
    click(v, /Tentar de novo/);
    await new Promise((r) => setTimeout(r, 5));
    assert.match(text(p._renderSheetField(p._form)), /Nenhuma folha no MemorIA/);
    p._sheetsKind = "";
    await p._loadSheets(true); // fora do app, nada
    assert.equal(occasion, 2);
  });

  it("a chave: liga e desliga; sem o MemorIA certo, presa e com o motivo", () => {
    const p = screen({});
    let v = p._renderSheetsSwitch("Escolha a folha.");
    assert.match(text(v), /Escolha a folha\./);
    fire(v, "Como se faz", "change", { target: { checked: true } });
    fire(v, "Como se faz", "change", { target: { checked: false } });
    assert.deepEqual(p.salvou, [{ folhas_on: true }, { folhas_on: null }]);
    v = screen({}, { tem: false })._renderSheetsSwitch("Escolha a folha.");
    assert.match(text(v), /1\.140\.0 ou mais novo/);
    assert.match(controls(v)[0].attrs, /disabled/);
  });

  it("salvar: grava só o que mudou, e o nome novo leva a folha", async () => {
    const p = screen();
    const trips = [];
    p._storesInTasks = async (...a) => trips.push(a);
    const f = { id: "a", titulo: "A" };
    await p._saveTaskSheet("todo.casa", "X", { folha: f, folhaOrig: f });
    await p._saveTaskSheet("todo.casa", "X", { folha: null, folhaOrig: null }, "Y");
    assert.deepEqual(trips, []);
    await p._saveTaskSheet("todo.casa", "X", { folha: f, folhaOrig: null });
    await p._saveTaskSheet("todo.casa", "X", { folha: f, folhaOrig: f }, "Y");
    assert.deepEqual(trips, [["folhas", [{ entity_id: "todo.casa", summary: "X", valor: f }], "a folha"], ["folhas", [{ entity_id: "todo.casa", summary: "X", valor: f, previous_summary: "Y" }], "a folha"]]);
  });
});
