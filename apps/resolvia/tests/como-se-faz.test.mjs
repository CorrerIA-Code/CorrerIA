// «Como se faz»: a folha do MemorIA que explica uma tarefa. O leitor (shared/folhas.js), o que se guarda, as ferramentas do CorrerIA e a tela
// (como-se-faz.js). E o Trazer de volta e o equipamento do filtro, pelas ferramentas. O MemorIA é um servidor de mentira; folhas, tarefas e pessoas
// inventadas.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { text, click, fire, controls } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { telaDe } from "./_painel.mjs";
import { Folhas, folhaOk } from "../rootfs/app/shared/folhas.js";
import * as porTarefa from "../rootfs/app/services/por-tarefa.js";
import { Ferramentas } from "../rootfs/app/ai/ferramentas.js";
import { Store } from "../rootfs/app/data/store.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

const FOLHAS = [
  { id: "limpar1", titulo: "Limpar o filtro do ar", bloco: "Casa", bloco_id: "b1", cor: "azul", fotos: 3 },
  { id: "jardim1", titulo: "Podar a roseira", bloco: "Jardim", bloco_id: "b2", cor: "verde" },
  { id: "limpar2", titulo: "Limpar o filtro da piscina", bloco: "Jardim", bloco_id: "b2", cor: "verde" },
];
const servidores = [];
after(() => servidores.forEach((s) => (s.closeAllConnections(), s.close())));

/** Um MemorIA de mentira: responde às folhas a quem traz a chave. */
async function memoria({ folhas = FOLHAS, status = 200, corpo = null } = {}) {
  const pedidos = [];
  const s = http.createServer((req, res) => {
    pedidos.push({ url: req.url, chave: req.headers.authorization, app: req.headers["x-app"] });
    res.writeHead(req.headers.authorization === "Bearer inventada" ? status : 401, { "content-type": "application/json" });
    res.end(corpo ?? JSON.stringify({ versao: "1.140.0", folhas }));
  });
  await new Promise((r) => s.listen(0, "127.0.0.1", r));
  servidores.push(s);
  return { url: `http://127.0.0.1:${s.address().port}`, pedidos };
}
function share(j) {
  const raiz = tmpDir("folhas");
  if (j) {
    fs.mkdirSync(path.join(raiz, "memoria"), { recursive: true });
    fs.writeFileSync(path.join(raiz, "memoria", "integracao.json"), typeof j === "string" ? j : JSON.stringify(j));
  }
  return raiz;
}
const LIGACAO = { chave: "inventada", versao: "1.140.0", folhas: "/api/integracao/folhas", painel: "/app/a1b2c3d4_memoria", abre_folha: "/folha/" };

describe("o leitor das folhas do MemorIA", () => {
  it("sem o MemorIA, ou com um de antes da 1.140.0, não há o que escolher", async () => {
    for (const j of [null, "{", { ...LIGACAO, url: "http://x.exemplo", folhas: undefined }, { ...LIGACAO, url: "" }]) {
      const f = new Folhas({ shareRoot: share(j), app: "ResolvIA", log: fakeLog() });
      assert.deepEqual(f.estado(), { tem: false, abre: null });
      await assert.rejects(f.lista(), { code: "sem_memoria", message: /1\.140\.0/ });
    }
  });

  it("a lista vem com a chave, limpa, e vale por 20 segundos; o caminho abre a folha dentro do Home Assistant", async () => {
    const m = await memoria({ folhas: [...FOLHAS, { id: "../x", titulo: "fora" }, null, { id: "sem", titulo: "" }] });
    let hora = 1000;
    const f = new Folhas({ shareRoot: share({ ...LIGACAO, url: `${m.url}/` }), app: "ResolvIA", log: fakeLog(), agora: () => hora });
    assert.deepEqual(f.estado(), { tem: true, abre: "/app/a1b2c3d4_memoria/folha/" });
    assert.deepEqual((await f.lista()).map((x) => `${x.id}|${x.titulo}|${x.bloco}`), ["limpar1|Limpar o filtro do ar|Casa", "jardim1|Podar a roseira|Jardim", "limpar2|Limpar o filtro da piscina|Jardim", "sem|Folha|"]);
    await f.lista();
    assert.deepEqual(m.pedidos, [{ url: "/api/integracao/folhas", chave: "Bearer inventada", app: "ResolvIA" }]);
    hora += 20001;
    await f.lista();
    assert.equal(m.pedidos.length, 2);
    // o painel que não é o de um app do Home Assistant não vira link
    for (const painel of [null, "https://fora.exemplo/app/x", "/app/../x"]) assert.equal(new Folhas({ shareRoot: share({ ...LIGACAO, url: m.url, painel }), app: "ResolvIA", log: fakeLog() }).estado().abre, null);
  });

  it("um endereço que não responde passa para o outro; nenhum: diz o que fazer, sem a chave no registro", async () => {
    const m = await memoria();
    const f = new Folhas({ shareRoot: share({ ...LIGACAO, url: "http://127.0.0.1:9", ip_url: m.url }), app: "ResolvIA", log: fakeLog() });
    assert.equal((await f.lista()).length, 3);
    for (const ruim of [await memoria({ status: 500 }), await memoria({ corpo: "oi" }), await memoria({ corpo: '{"folhas":1}' })]) {
      const log = fakeLog();
      await assert.rejects(new Folhas({ shareRoot: share({ ...LIGACAO, url: ruim.url }), app: "ResolvIA", log }).lista(), { code: "memoria", message: "O MemorIA não respondeu. Confira se ele está ligado." });
      assert.doesNotMatch(JSON.stringify(log), /inventada/);
    }
  });

  it("acha pelo id, pelo título inteiro ou por um pedaço; de duas, pede o id", async () => {
    const m = await memoria();
    const f = new Folhas({ shareRoot: share({ ...LIGACAO, url: m.url }), app: "ResolvIA", log: fakeLog() });
    assert.equal(await f.acha("  "), null);
    assert.deepEqual(await f.acha("limpar2"), { id: "limpar2", titulo: "Limpar o filtro da piscina" });
    assert.deepEqual(await f.acha("PODAR a roseira"), { id: "jardim1", titulo: "Podar a roseira" });
    assert.deepEqual(await f.acha("roseira"), { id: "jardim1", titulo: "Podar a roseira" });
    await assert.rejects(f.acha("limpar o filtro"), /mais de uma folha.*Casa \(id limpar1\); .*Jardim \(id limpar2\)/);
    await assert.rejects(f.acha("trocar o gás"), /não achei a folha "trocar o gás"/);
  });

  it("o que se guarda é só o id e o título, igual dos dois lados", () => {
    for (const ok of [folhaOk, porTarefa.folhaOk]) {
      assert.deepEqual(ok({ id: "a-1_B", titulo: "  Trocar   o gás ", bloco: "x", texto: "segredo" }), { id: "a-1_B", titulo: "Trocar o gás" });
      assert.deepEqual(ok({ id: "a" }), { id: "a", titulo: "Folha" });
      assert.equal(ok({ id: "a", titulo: "x".repeat(300) }).titulo.length, 120);
      for (const ruim of [null, "a", {}, { id: 3 }, { id: "a/b" }, { id: "x".repeat(65) }]) assert.equal(ok(ruim), null);
    }
  });
});

// ------------------------------------------------------------ as ferramentas

const LISTAS = () => [
  { id: "todo.casa", name: "Casa", features: 127, items: [{ uid: "c1", summary: "Limpar o ar", status: "needs_action" }, { uid: "c2", summary: "Lavar o quintal", status: "needs_action" }] },
  { id: "todo.jardim", name: "Jardim", features: 127, items: [] },
];
function ferramentas({ folha = true, equips = true, apagados = [], listas = LISTAS() } = {}) {
  const store = new Store(path.join(tmpDir("rv195"), "data"), fakeLog());
  const calls = [];
  const regras = [];
  let n = 1;
  const de = (id) => listas.find((l) => l.id === id);
  const c = {
    lists: async () => listas.map(({ items, ...l }) => ({ hidden: false, owner: "", unavailable: false, due: true, ...l })),
    items: async (id) => structuredClone(de(id).items),
    call: async (s, d, id) => {
      calls.push([s, d, id]);
      const l = de(id);
      if (s === "add_item") l.items.push({ uid: `n${n++}`, summary: d.item, status: "needs_action", due: d.due_date || d.due_datetime });
      if (s === "remove_item") l.items = l.items.filter((i) => !d.item.includes(i.uid));
      if (s === "update_item") Object.assign(l.items.find((i) => i.uid === d.item), d.rename ? { summary: d.rename } : {}, d.status ? { status: d.status } : {});
    },
    store,
    recurring: { ruleOf: () => null, setRule: (r) => regras.push(r), removeFor() {}, touched() {}, list: () => [] },
    placar: { read: () => null, mirrored: () => null, participant: () => null },
    inventaria: { state: { comodos: [], itens: [{ id: "ar1", nome: "Ar da sala", comodo: "" }] }, nameOf: () => "", itemLabel: (i) => i.nome, refresh: async () => {} },
    roomsFromEquips() {},
    changed() {},
    on: () => ({ due: true, repeat: true, points: false, rooms: false, equips, ext: true, tempo: true, dividir: true, folha }),
    folha: async (v) => {
      if (!v) return null;
      if (v === "xis") throw new Error('não achei a folha "xis" no MemorIA.');
      return { id: "limpar1", titulo: "Limpar o filtro do ar" };
    },
    apagados: () => apagados,
    guardado: (id, nome) => (nome === "Limpar o ar" ? { id: "abc123" } : null),
    now: () => Date.parse("2026-11-02T09:00:00-03:00"),
  };
  const t = new Ferramentas(c);
  const run = (nome, a = {}) => t.chamar(nome, a);
  return { t, run, ler: async (...a) => JSON.parse(await run(...a)), store, calls, listas, regras, apagados };
}

describe("pelo CorrerIA: como se faz", () => {
  it("cria, muda, mostra e tira a folha; mudar o nome ou a lista leva a folha junto", async () => {
    const s = ferramentas();
    const r = await s.run("criar_tarefa", { lista: "Casa", texto: "Trocar o filtro", como_se_faz: "filtro do ar" });
    assert.match(r, /como se faz: Limpar o filtro do ar/);
    assert.deepEqual(s.store.daTarefa("folhas", "todo.casa", "Trocar o filtro"), { id: "limpar1", titulo: "Limpar o filtro do ar" });
    assert.equal((await s.ler("tarefas", { busca: "trocar" })).tarefas[0].como_se_faz, "Limpar o filtro do ar");
    await s.run("editar_tarefa", { id: "Trocar o filtro", texto: "Trocar os filtros" });
    assert.ok(s.store.daTarefa("folhas", "todo.casa", "Trocar os filtros"));
    await s.run("editar_tarefa", { id: "Trocar os filtros", mover_para: "Jardim" });
    assert.ok(s.store.daTarefa("folhas", "todo.jardim", "Trocar os filtros"));
    assert.equal(s.store.daTarefa("folhas", "todo.casa", "Trocar os filtros"), null);
    await s.run("editar_tarefa", { id: "Trocar os filtros", como_se_faz: "" });
    assert.equal(s.store.daTarefa("folhas", "todo.jardim", "Trocar os filtros"), null);
    await assert.rejects(s.run("editar_tarefa", { id: "Limpar o ar", como_se_faz: "xis" }), /como_se_faz: não achei a folha "xis"/);
  });

  it("com a chave desligada, o argumento não existe, e quem manda assim mesmo é avisado", async () => {
    const s = ferramentas({ folha: false });
    const props = (nome) => s.t.lista().find((x) => x.nome === nome).entrada.properties;
    assert.ok(!("como_se_faz" in props("criar_tarefa")) && !("como_se_faz" in props("editar_tarefa")));
    assert.ok("como_se_faz" in ferramentas().t.lista().find((x) => x.nome === "criar_tarefa").entrada.properties);
    await assert.rejects(s.run("editar_tarefa", { id: "Limpar o ar", como_se_faz: "filtro" }), /como_se_faz|Como se faz está desligado/);
    s.store.poeNasTarefas("folhas", [{ entity_id: "todo.casa", summary: "Limpar o ar", valor: FOLHAS[0] }]);
    assert.equal((await s.ler("tarefas")).tarefas.find((x) => x.tarefa === "Limpar o ar" || x.texto === "Limpar o ar").como_se_faz, undefined);
  });
});

describe("pelo CorrerIA: o que é de um equipamento, e o Trazer de volta", () => {
  it("só as de um equipamento, pelo nome ou pelo id, também o que já saiu do InventarIA", async () => {
    const s = ferramentas();
    s.store.setEquip("todo.casa", "Limpar o ar", ["ar1"]);
    s.store.setEquip("todo.casa", "Lavar o quintal", ["vendido9"]);
    assert.equal((await s.ler("tarefas", { equipamento: "ar da sala" })).encontradas, 1);
    assert.equal((await s.ler("tarefas", { equipamento: "ar1" })).encontradas, 1);
    assert.equal((await s.ler("tarefas", { equipamento: "vendido9" })).encontradas, 1);
    await assert.rejects(s.run("tarefas", { equipamento: "Trator" }), /Trator/);
    await assert.rejects(ferramentas({ equips: false }).run("tarefas", { equipamento: "ar1" }), /Usar equipamentos está desligado/);
  });

  it("apagar diz como desfazer; trazer de volta põe a tarefa, a repetição e o resto", async () => {
    const s = ferramentas();
    assert.match(await s.run("apagar_tarefa", { id: "Limpar o ar" }), /Apagada: Limpar o ar \(Casa\)\. Para desfazer: resolvia_trazer_de_volta, id abc123\.$/);
    assert.doesNotMatch(await s.run("apagar_tarefa", { id: "Lavar o quintal" }), /desfazer/);
    assert.equal(await s.run("apagados"), "Nenhuma tarefa apagada nos últimos 30 dias.");
    s.apagados.push(
      { id: "abc123", em: Date.parse("2026-11-01T10:00:00-03:00"), lista: "todo.casa", nome: "Casa", item: { summary: "Limpar o ar", description: "Com pano", due: "2026-11-20", status: "completed" }, tinha: { points: 0, rooms: [], equips: ["ar1"], ext: "Técnico", passos: [{ t: "Desligar", f: false }], tempo: { m: 20 }, dono: "Ana", folha: FOLHAS[0], chegar: [], photos: [], regra: { repeat_days: 30 } } },
      { id: "sumiu", em: 0, lista: "todo.nada", nome: "Antiga", item: { summary: "X", status: "needs_action" }, tinha: {} },
      { id: "simples", em: Date.parse("2026-11-01T10:00:00-03:00"), lista: "todo.jardim", nome: "Jardim", item: { summary: "Regar", status: "needs_action" }, tinha: {} },
    );
    const l = await s.ler("apagados");
    assert.deepEqual(l.apagados[0], { id: "abc123", tarefa: "Limpar o ar", lista: "Casa", apagada_em: "2026-11-01", prazo: "2026-11-20" });
    assert.match(await s.run("trazer_de_volta", { id: "abc123" }), /^De volta em Casa: Limpar o ar\. id: todo\.casa:n1$/);
    const add = s.calls.find((c) => c[0] === "add_item");
    assert.deepEqual([add[1].item, add[1].due_date, add[1].description], ["Limpar o ar", "2026-11-20", "Com pano"]);
    assert.deepEqual(s.regras, [{ entity_id: "todo.casa", uid: "n1", summary: "Limpar o ar", repeat_days: 30 }]);
    const g = (campo) => s.store.daTarefa(campo, "todo.casa", "Limpar o ar");
    assert.deepEqual([g("folhas").id, g("quem"), g("tempos").m, s.store.equipsFor("todo.casa", "Limpar o ar"), s.store.externalFor("todo.casa", "Limpar o ar")], ["limpar1", "Ana", 20, ["ar1"], "Técnico"]);
    assert.equal(s.listas[0].items.at(-1).status, "completed", "a que estava feita volta feita");
    assert.match(await s.run("trazer_de_volta", { id: "simples" }), /^De volta em Jardim: Regar/);
    await assert.rejects(s.run("trazer_de_volta", { id: "sumiu" }), /A lista Antiga não existe mais/);
    await assert.rejects(s.run("trazer_de_volta", { id: "zzz" }), /Não está nos Apagados/);
  });
});

// ------------------------------------------------------------ a tela

const tela = (app = { folhas_on: true }, folhas = { tem: true, abre: "/app/a1b2c3d4_memoria/folha/" }) => {
  const p = telaDe({ "todo.casa": { nome: "Casa", itens: [{ summary: "Limpar o ar" }, { summary: "Lavar o quintal" }] } }, { app });
  Object.assign(p, { _folhas: folhas, _folhasTipo: "resolvia/folhas/get", foi: [], _abreNoHA: (x) => p.foi.push(x), salvou: [], _saveAppPrefs: (m) => p.salvou.push(m), pedidos2: [] });
  p._daTarefa = { folhas: { "todo.casa": { "limpar o ar": { id: "limpar1", titulo: "Limpar o filtro do ar" } } } };
  p._setForm = (m) => (p._form = { ...p._form, ...m });
  return p;
};

describe("a tela: Como se faz", () => {
  it("o botão abre a folha no MemorIA, sem abrir a tarefa; sem a chave, a folha ou o MemorIA, nada", () => {
    const p = tela();
    const folha = p._guardado("folhas", "todo.casa", "Limpar o ar");
    const ev = { parou: 0, stopPropagation: () => ev.parou++ };
    const b = controls(p._renderComo(folha))[0];
    b.on.click(ev);
    b.on.keydown(ev);
    assert.deepEqual([p.foi, ev.parou, b.aria], [["/app/a1b2c3d4_memoria/folha/limpar1"], 2, "Como se faz: Limpar o filtro do ar"]);
    assert.match(b.attrs, /tag como/);
    for (const q of [tela({}), tela(undefined, { tem: true, abre: null }), tela(undefined, null)]) assert.equal(text(q._renderComo(folha)), "");
    assert.equal(text(p._renderComo(null)), "");
  });

  it("na linha da tarefa e na janela Passos", () => {
    const p = tela();
    const l = p._list("todo.casa");
    assert.match(text(p._renderItem(l, p.item("todo.casa", "Limpar o ar"), {})), /Como se faz/);
    assert.doesNotMatch(text(p._renderItem(l, p.item("todo.casa", "Lavar o quintal"), {})), /Como se faz/);
    p._form = { listId: "todo.casa", key: "todo.casa-0", nome: "Limpar o ar" };
    assert.match(text(p._renderPassos()), /Como se faz/);
  });

  it("o campo: lê a lista ao abrir, procura, escolhe e tira", async () => {
    const p = tela({ folhas_on: true }, { tem: true, abre: "/x/folha/" });
    const muitas = [...FOLHAS, ...Array.from({ length: 6 }, (_, i) => ({ id: `f${i}`, titulo: `Receita ${i}`, bloco: "Cozinha" }))];
    p.hass = { ...p.hass, callWS: async (m) => (p.pedidos2.push(m), { tem: true, abre: "/x/folha/", erro: "", folhas: muitas }) };
    p._form = {};
    assert.match(text(p._renderFolhaField(p._form)), /Lendo as folhas…/);
    p._renderFolhaField(p._form); // outro desenho, enquanto lê, não pede de novo
    await new Promise((r) => setTimeout(r, 5));
    assert.deepEqual(p.pedidos2, [{ type: "resolvia/folhas/get", lista: true }]);
    let v = p._renderFolhaField(p._form);
    assert.match(text(v), /Limpar o filtro do ar\s*Casa/);
    assert.match(text(v), /Ver mais \(3\)/);
    click(v, /Ver mais/);
    assert.match(text(p._renderFolhaField(p._form)), /Receita 5/);
    fire(p._renderFolhaField(p._form), "Procurar folha", "input", { target: { value: "jardim filtro" } });
    v = p._renderFolhaField(p._form);
    assert.match(text(v), /Limpar o filtro da piscina/);
    assert.doesNotMatch(text(v), /Podar/);
    click(v, /Limpar o filtro da piscina/);
    assert.deepEqual([p._form.folha, p._form.folhaQ], [{ id: "limpar2", titulo: "Limpar o filtro da piscina" }, ""]);
    v = p._renderFolhaField(p._form);
    assert.match(text(v), /Limpar o filtro da piscina\s*Folha do MemorIA/);
    click(v, "Tirar Limpar o filtro da piscina");
    assert.equal(p._form.folha, null);
    p._setForm({ folhaQ: "zzz" });
    assert.match(text(p._renderFolhaField(p._form)), /Nada com esse nome/);
    assert.equal(text(tela({})._renderFolhaField({})), "", "desligado, sem o campo");
  });

  it("quem não abre o MemorIA (Quem abre este módulo) não vê o botão nem as folhas de lá; a escolhida fica no campo", () => {
    const p = tela({ folhas_on: true }, { tem: true, abre: null, fechado: true });
    assert.equal(text(p._renderFolhaField({})), "");
    assert.deepEqual(p.pedidos2, []);
    assert.match(text(p._renderFolhaField({ folha: { id: "a", titulo: "A folha" } })), /A folha/);
  });

  it("sem resposta: diz, e o Tentar de novo pede outra vez; sem nenhuma folha, ensina", async () => {
    const p = tela();
    let vez = 0;
    p.hass = { ...p.hass, callWS: async () => (vez++ ? { tem: true, erro: "", folhas: [] } : Promise.reject(new Error("caiu"))) };
    p._form = {};
    p._renderFolhaField(p._form);
    await new Promise((r) => setTimeout(r, 5));
    const v = p._renderFolhaField(p._form);
    assert.match(text(v), /O MemorIA não respondeu/);
    click(v, /Tentar de novo/);
    await new Promise((r) => setTimeout(r, 5));
    assert.match(text(p._renderFolhaField(p._form)), /Nenhuma folha no MemorIA/);
    p._folhasTipo = "";
    await p._loadFolhas(true); // fora do app, nada
    assert.equal(vez, 2);
  });

  it("a chave: liga e desliga; sem o MemorIA certo, presa e com o motivo", () => {
    const p = tela({});
    let v = p._renderFolhasSwitch("Escolha a folha.");
    assert.match(text(v), /Escolha a folha\./);
    fire(v, "Como se faz", "change", { target: { checked: true } });
    fire(v, "Como se faz", "change", { target: { checked: false } });
    assert.deepEqual(p.salvou, [{ folhas_on: true }, { folhas_on: null }]);
    v = tela({}, { tem: false })._renderFolhasSwitch("Escolha a folha.");
    assert.match(text(v), /1\.140\.0 ou mais novo/);
    assert.match(controls(v)[0].attrs, /disabled/);
  });

  it("salvar: grava só o que mudou, e o nome novo leva a folha", async () => {
    const p = tela();
    const idas = [];
    p._guardaNasTarefas = async (...a) => idas.push(a);
    const f = { id: "a", titulo: "A" };
    await p._saveTaskFolha("todo.casa", "X", { folha: f, folhaOrig: f });
    await p._saveTaskFolha("todo.casa", "X", { folha: null, folhaOrig: null }, "Y");
    assert.deepEqual(idas, []);
    await p._saveTaskFolha("todo.casa", "X", { folha: f, folhaOrig: null });
    await p._saveTaskFolha("todo.casa", "X", { folha: f, folhaOrig: f }, "Y");
    assert.deepEqual(idas, [["folhas", [{ entity_id: "todo.casa", summary: "X", valor: f }], "a folha"], ["folhas", [{ entity_id: "todo.casa", summary: "X", valor: f, previous_summary: "Y" }], "a folha"]]);
  });
});
