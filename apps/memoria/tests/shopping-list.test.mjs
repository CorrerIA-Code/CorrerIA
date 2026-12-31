// MemorIA: os ingredientes de uma folha vão para a lista de compras do EconomIA. O nome tirado da linha (services/ingredients.js), o pedido ao
// EconomIA (integrations/shopping-list.js), a ferramenta do CorrerIA, a janela (frontend/src/screens/shopping-list.js) e o servidor de verdade com um EconomIA
// inventado.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import http from "node:http";
import path from "node:path";
import { click, text } from "./_lit.mjs";
import { tmpDir } from "./_helpers.mjs";
import { close, enable } from "./_server.mjs";
import { home } from "./fixtures/home.mjs";
import { Store } from "../rootfs/app/data/store.js";
import { Shopping, NOT_ACCEPTED } from "../rootfs/app/integrations/shopping-list.js";
import { callTool, listTools, putOnList, featuresOf, ToolError } from "../rootfs/app/ai/tools.js";
import { withWhatHas, daysAgo, sheetItems, purchaseName } from "../rootfs/app/services/ingredients.js";

const { html } = await import("../frontend/vendor/lit-all.min.js");
const { ShoppingMixin } = await import("../frontend/src/screens/shopping-list.js");
const TODAY = new Date(2026, 10, 8, 10, 30);
const servers = [];
after(async () => {
  for (const s of servers) s.close();
  await close();
});

/** Um EconomIA inventado: a lista (nomes), os comprados ({nome: dia}) e o que recebeu. */
async function economia(share, { lista: itemList = ["Ovos"], comprados: bought = {}, de: src = ["MemorIA"], status = 0, corpo: body = null } = {}) {
  const e = { lista: new Set(itemList), pedidos: [], status, corpo: body };
  const srv = http.createServer((req, res) => {
    let b = "";
    req.on("data", (d) => (b += d));
    req.on("end", () => {
      const j = JSON.parse(b);
      e.pedidos.push({ app: req.headers["x-app"], chave: req.headers.authorization, url: req.url, ...j });
      const says = (st, x) => (res.writeHead(st, { "content-type": "application/json" }), res.end(typeof x === "string" ? x : JSON.stringify(x)));
      if (e.status) return says(e.status, e.corpo ?? { erro: "Mande nomes, de 1 a 100." });
      if (j.acao === "saber_varios") return says(200, { itens: j.nomes.map((name) => ({ nome: name, item: name, na_lista: e.lista.has(name), ultima: bought[name] || "" })) });
      if (j.acao === "tirar_varios") return says(200, { tirados: j.nomes.filter((n) => e.lista.delete(n)) });
      const newOnes = j.nomes.filter((n) => !e.lista.has(n));
      for (const n of newOnes) e.lista.add(n);
      return says(200, { postos: newOnes, novos: newOnes, lista: "Semanal" });
    });
  });
  await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
  servers.push(srv);
  e.url = `http://127.0.0.1:${srv.address().port}`;
  e.arquivo = (change = {}) => {
    fs.mkdirSync(path.join(share, "economia"), { recursive: true });
    fs.writeFileSync(path.join(share, "economia", "integracao.json"), JSON.stringify({ app: "economia", chave: "chave-de-teste", url: e.url, compras: "/api/integracao/compras", compras_de: src, ...change }));
  };
  e.arquivo();
  return e;
}

describe("o nome do que se compra", () => {
  for (const [row, name] of [
    ["2 xícaras (chá) de leite morno", "Leite"], ["3 ovos", "Ovos"], ["500g carne moída", "Carne moída"], ["100ml de leite de coco", "Leite de coco"], ["½ xícara de açúcar", "Açúcar"],
    ["1 e 1/2 xícara de farinha de trigo", "Farinha de trigo"], ["2 colheres (sopa) cheias de manteiga derretida", "Manteiga"], ["Sal e pimenta a gosto", "Sal e pimenta"], ["óleo para fritar", "Óleo"],
    ["1 dente de alho amassado", "Alho"], ["Pão de alho", "Pão de alho"], ["Cebola, picada", "Cebola"], ["1 pacote de macarrão (500 g)", "Macarrão"], ["2 a 3 tomates", "Tomates"], ["2x leite integral", "Leite integral"],
    ["1 1/2 xícara de leite", "Leite"], ["2 1/2 xícaras (chá) de farinha de trigo", "Farinha de trigo"], ["1 + 1/2 copo de óleo", "Óleo"], ["1 kg e 200 g de carne moída", "Carne moída"],
    ["1 litro e meio de leite", "Leite"], ["1 colher e meia (sopa) de fermento", "Fermento"], ["2 x 200 g de creme de leite", "Creme de leite"], ["1 pacote de arroz e feijão", "Arroz e feijão"],
    ["1 gelatina", "Gelatina"], ["Uva", "Uva"], ["1 g", "1 g"], ["folhas de louro", "Louro"], ["queijo ralado", "Queijo ralado"], ["[Leite](https://exemplo.com.br)", "Leite"], ["", ""],
  ]) it(`${row || "nada"} → ${name || "nada"}`, () => assert.equal(purchaseName(row), name));
});

describe("os itens da folha", () => {
  const names = (t) => sheetItems(t).map((i) => i.nome);
  it("com caixas, só elas: a marcada e a água vêm desmarcadas, e o nome repetido entra uma vez", () => {
    assert.deepEqual(sheetItems("Bolo\n☐ 3 ovos\n☑ Sal\n[ ] água\n[x] Fermento\nMisture 200 g de farinha\n☐ 2 ovos\n☐ "), [
      { linha: "3 ovos", nome: "Ovos", on: true }, { linha: "Sal", nome: "Sal", on: false }, { linha: "água", nome: "Água", on: false }, { linha: "Fermento", nome: "Fermento", on: false },
    ]);
  });
  it("sem caixas: embaixo de Ingredientes, até o preparo ou a linha em branco", () => {
    assert.deepEqual(names("Bolo de fubá\n\nINGREDIENTES (massa):\n\nPara a massa:\n3 ovos\n2 xícaras de açúcar\nModo de preparo\nmexa"), ["Ovos", "Açúcar"]);
    assert.deepEqual(names("Ingredientes\nfubá\n1. Misture tudo\n2. Asse"), ["Fubá"]);
    assert.deepEqual(names("Ingredientes\nfubá\nleite\n\nServe 8 pessoas"), ["Fubá", "Leite"]);
  });
  it("os ingredientes em partes, ou com uma linha em branco entre eles, vêm todos", () => {
    assert.deepEqual(names("Bolo\n\nIngredientes\nMassa:\n- 3 ovos\n- fubá\n\nCobertura:\n- 1 lata de leite condensado\nchocolate\n\nModo de preparo\nMisture"), ["Ovos", "Fubá", "Leite condensado", "Chocolate"]);
    assert.deepEqual(names("**Ingredientes**\n3 ovos\n\nRecheio\n200 g de queijo\npresunto\n\nPreparo\n1. Misture"), ["Ovos", "Queijo", "Presunto"]);
    assert.deepEqual(names("Ingredientes\n\n3 ovos\n\n1 xícara de leite\n\n40 minutos de forno\n\n2 fatias"), ["Ovos", "Leite"]);
    assert.deepEqual(names("Ingredientes\n3 ovos\n\nDicas:\n2 formas pequenas"), ["Ovos"]);
    for (const t of ["Montagem:\nAbra a massa.\nRecheie e asse.", "Para servir:\nEspere esfriar.", "Instruções:\nMisture tudo.", "Finalização\nLeve ao forno."]) assert.deepEqual(names(`Ingredientes\n3 ovos\n\n${t}`), ["Ovos"], t);
  });
  it("sem Ingredientes: as linhas com traço; sem elas, as que têm medida", () => {
    assert.deepEqual(sheetItems("Mercado\n- leite\n• pão"), [{ linha: "leite", nome: "Leite", on: true }, { linha: "pão", nome: "Pão", on: true }]);
    assert.deepEqual(names("Panqueca\n3 ovos\n200 g de farinha\n1. Misture tudo"), ["Ovos", "Farinha"]);
  });
  it("uma folha que não é de comprar não tem itens", () => {
    for (const t of ["", null, "Reunião das 10h\n\nPauta:\n1. Cronograma\n2. Orçamento", "10/11 reunião\n12 anos do Davi", "Ligar para a Carla"]) assert.deepEqual(sheetItems(t), []);
  });
  it("a lista comprida vai inteira", () => assert.equal(sheetItems(Array.from({ length: 80 }, (_, i) => `☐ Item ${"abcdefghij"[i % 10]}${"abcdefgh"[Math.floor(i / 10)]}`).join("\n")).length, 79));
});

describe("o que o EconomIA já tem", () => {
  it("na lista ou comprado há até 7 dias: desmarcado, e diz por quê", () => {
    const items = ["Leite", "Ovos", "Café", "Sal", "Arroz", "Uva"].map((name) => ({ linha: name, nome: name, on: true }));
    const knows = [
      { nome: "Leite", item: "Leite integral 1 L", na_lista: true, ultima: "2026-11-07" }, { nome: "ovos", item: "Ovos", na_lista: false, ultima: "2026-11-08" }, { nome: "Café", item: "", na_lista: false, ultima: "2026-11-07" },
      { nome: "Sal", item: "Sal grosso", na_lista: false, ultima: "2026-11-01" }, { nome: "Arroz", item: "Arroz", na_lista: false, ultima: "2026-10-31" }, null,
    ];
    assert.deepEqual(withWhatHas(items, knows, TODAY).map((i) => [i.nome, i.on, i.diz]), [
      ["Leite", false, "já está na lista: Leite integral 1 L"], ["Ovos", false, "comprado hoje"], ["Café", false, "comprado ontem"], ["Sal", false, "comprado há 7 dias: Sal grosso"], ["Arroz", true, undefined], ["Uva", true, undefined],
    ]);
    assert.deepEqual(withWhatHas(items, null, TODAY), items);
  });
  it("os dias, só de um dia que já foi", () => assert.deepEqual([daysAgo("2026-11-08", TODAY), daysAgo("2026-10-31", TODAY), daysAgo("2026-11-09", TODAY), daysAgo("", TODAY), daysAgo(undefined)], [0, 8, null, null, null]));
});

describe("o pedido ao EconomIA", () => {
  it("sem o arquivo, ou sem o MemorIA nele: não há para quem pedir", async () => {
    const share = tmpDir("memoria-share-");
    const c = new Shopping({ shareDir: share });
    assert.equal(c.info(), null);
    await assert.rejects(c.saber(["Leite"]), { code: "economia_off", message: NOT_ACCEPTED });
    const e = await economia(share, { de: ["InventarIA"] });
    assert.equal(c.info(), null, "o EconomIA não ligou as Receitas do MemorIA");
    e.arquivo({ compras_de: ["MemorIA"], compras: "https://exemplo.com.br/x" });
    assert.equal(c.info(), null, "só um caminho dele");
  });
  it("vai com a chave e o nome do app, só com os nomes; um endereço que não responde passa para o outro", async () => {
    const share = tmpDir("memoria-share-");
    const e = await economia(share, { comprados: { Café: "2026-11-07" } });
    e.arquivo({ url: "http://127.0.0.1:9", ip_url: `${e.url}/` });
    const c = new Shopping({ shareDir: share });
    assert.deepEqual(await c.saber([" Leite ", "Café", "Ovos", "Leite", "", "x", null]), {
      itens: [{ nome: "Leite", item: "Leite", na_lista: false, ultima: "" }, { nome: "Café", item: "Café", na_lista: false, ultima: "2026-11-07" }, { nome: "Ovos", item: "Ovos", na_lista: true, ultima: "" }],
    });
    assert.deepEqual(e.pedidos, [{ app: "MemorIA", chave: "Bearer chave-de-teste", url: "/api/integracao/compras", acao: "saber_varios", nomes: ["Leite", "Café", "Ovos"] }]);
    assert.deepEqual(await c.por(["Leite", "Ovos"]), { postos: ["Leite"], novos: ["Leite"], lista: "Semanal" });
    assert.deepEqual(await c.tirar(["Leite"]), { tirados: ["Leite"] });
    assert.deepEqual(await c.saber([]), { itens: [] });
    assert.equal(e.pedidos.length, 3, "sem nomes, nem pergunta");
  });
  it("a recusa, o erro dele e o silêncio, cada um com a sua frase", async () => {
    const share = tmpDir("memoria-share-");
    const e = await economia(share, { status: 401 });
    const c = new Shopping({ shareDir: share, prazo: 500 });
    await assert.rejects(c.por(["Leite"]), { code: "economia_off", message: NOT_ACCEPTED });
    e.status = 400;
    await assert.rejects(c.por(["Leite"]), { code: "economia_error", message: "Mande nomes, de 1 a 100." });
    for (const [st, body] of [[404, "<html>"], [200, "não é JSON"], [500, { erro: "x" }]]) {
      Object.assign(e, { status: st, corpo: body });
      await assert.rejects(c.por(["Leite"]), { message: "O EconomIA não aceitou o pedido. Atualize o EconomIA." });
    }
    Object.assign(e, { status: 200, corpo: { itens: "x", postos: [1, "Leite"], lista: 3 } });
    assert.deepEqual(await c.saber(["Leite"]), { itens: [] });
    assert.deepEqual(await c.por(["Leite"]), { postos: ["Leite"], novos: [], lista: "" });
    e.arquivo({ url: "http://127.0.0.1:9" });
    await assert.rejects(c.por(["Leite"]), { code: "economia_error", message: /^O EconomIA não respondeu\./ });
  });
});

describe("pelo CorrerIA: por_na_lista", () => {
  const newOne = (text) => {
    const dir = tmpDir("memoria-compras-");
    fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify(home(TODAY.getTime())));
    const store = new Store(dir, { info() {}, warn() {}, error() {} });
    const p = store.savePage({ block: "mercado0001", text: text });
    return [store, p.id];
  };
  const purchases = (knows = [], r = { postos: ["Leite"], novos: ["Leite"], lista: "" }) => {
    const c = { pedidos: [], saber: async () => ({ itens: knows }), por: async (n) => (c.pedidos.push(n), { ...r, postos: r.postos || n }) };
    return c;
  };
  const bad = (p, re) => assert.rejects(p, (err) => err instanceof ToolError && re.test(err.message));

  it("só aparece com o EconomIA aceitando; chamada assim mesmo, diz onde ligar", async () => {
    const has = (on) => listTools(featuresOf({}, on)).ferramentas.some((f) => f.nome === "por_na_lista");
    assert.deepEqual([has({}), has({ compras: true })], [false, true]);
    const [store, id] = newOne("☐ Leite");
    await bad(putOnList(store, { folha: id }, null), /Receitas do MemorIA/);
    assert.throws(() => callTool("por_na_lista", { folha: id }, { store }), /Receitas do MemorIA/);
  });
  it("sem itens, vão os que faltam, e a resposta diz o que ficou de fora", async () => {
    const [store, id] = newOne("☐ 1 litro de leite\n☐ Ovos\n☑ Sal");
    let c = purchases([{ nome: "Ovos", item: "Ovos", na_lista: true }], { lista: "Semanal", novos: [] });
    assert.equal(await putOnList(store, { folha: id }, c), "Na lista de compras Semanal do EconomIA: Leite. Ficaram de fora: Ovos (já está na lista).");
    assert.deepEqual(c.pedidos, [["Leite"]]);
    c = purchases([{ nome: "Ovos", item: "Ovos", na_lista: true }, { nome: "Leite", item: "Leite", na_lista: true }]);
    assert.match(await putOnList(store, { folha: id }, c), /^Nada a pôr na lista de compras\. Ficaram de fora: Leite/);
    assert.deepEqual(c.pedidos, []);
  });
  it("com itens, só os ditos", async () => {
    const [store, id] = newOne("Bolo da vó");
    const c = purchases([], { postos: [], novos: [] });
    assert.equal(await putOnList(store, { folha: id, itens: ["Fubá", " "] }, c), "Já estavam na lista de compras: Fubá.");
    assert.deepEqual(c.pedidos, [["Fubá"]]);
    assert.equal(await putOnList(store, { folha: id, itens: "Leite" }, purchases()), "Na lista de compras do EconomIA: Leite.");
    await bad(putOnList(store, { folha: id }, c), /Não achei ingredientes nesta folha/);
    await bad(putOnList(store, { folha: id, quais: 1 }, c), /quais/);
    await bad(putOnList(store, null, c), /folha/i);
  });
  it("o EconomIA que falha vira uma resposta; um erro do programa, não", async () => {
    const [store, id] = newOne("☐ Leite");
    const failure = (err) => ({ ...purchases(), saber: async () => Promise.reject(err) });
    await bad(putOnList(store, { folha: id }, failure(Object.assign(new Error("O EconomIA não respondeu."), { code: "economia_error" }))), /não respondeu/);
    await assert.rejects(putOnList(store, { folha: id }, failure(new TypeError("x"))), TypeError);
  });
});

describe("a janela", () => {
  const open = (o = {}) => {
    const t = Object.assign(new (ShoppingMixin(class {}))(), {
      _compras: true, avisos: [], _page: (id) => (id === "f1" ? { id, text: "☐ 2 litros de leite\n☐ Ovos" } : null),
      _openSubSheet(s, f) { t._sheet = s; t._form = f; }, _closeSheet() { t._sheet = null; }, _sheetBack() { t._sheet = null; }, _setForm(f) { t._form = { ...t._form, ...f }; },
      _showToast(text, action) { t.avisos.push(action ? `${text} [${action.label}]` : text); t.acao = action; }, _haptic() {}, _sheetHead: (name) => html`<h3>${name}</h3>`, _whyNotCame: () => "Sem conexão. Tente de novo.",
      api: { comprasSaber: async (n) => ({ itens: n.map((name) => ({ nome: name, item: name, na_lista: name === "Ovos" })) }), comprasPor: async (n) => ({ postos: n, novos: n, lista: "" }), comprasTirar: async (n) => ((t.tirou = n), {}) },
      ...o,
    });
    return t;
  };
  it("a linha do ⋯ só com o EconomIA aceitando e itens na folha", () => {
    const t = open();
    assert.deepEqual([t._hasShopping({ text: "☐ Leite" }), t._hasShopping({ text: "Oi" })], [true, false]);
    t._compras = false;
    assert.equal(t._hasShopping({ text: "☐ Leite" }), false);
  });
  it("carrega, marca, põe e desfaz", async () => {
    const t = open();
    const isReading = t._openShoppingList("f1");
    assert.match(text(t._renderShopping()), /Carregando…/);
    t._putOnList(); // ainda lendo: nada
    await isReading;
    assert.match(text(t._renderShopping()), /2 litros de leite .*Já está na lista.* Pôr 1 item$/);
    t._purchaseChanges(1, { on: true });
    assert.match(text(t._renderShopping()), /Pôr 2 itens$/);
    await t._putOnList();
    assert.deepEqual([t._sheet, t.avisos], [null, ["2 itens postos na lista de compras [Desfazer]"]]);
    await t.acao.run();
    assert.deepEqual([t.tirou, t.avisos.at(-1)], [["Leite", "Ovos"], "Itens fora da lista de compras"]);
    await t._removeFromList(["Leite"]);
    assert.equal(t.avisos.at(-1), "Item fora da lista de compras");
    t.api.comprasTirar = async () => Promise.reject(new Error("x"));
    await t._removeFromList(["Leite"]);
    assert.equal(t.avisos.at(-1), "Sem conexão. Tente de novo.");
    t._openShoppingList("outra");
    assert.equal(t._sheet, null, "a folha que saiu fecha a janela");
  });
  it("o EconomIA que demora a responder não fecha a janela que a pessoa abriu depois", async () => {
    const t = open();
    await t._openShoppingList("f1");
    const goes = t._putOnList();
    t._openSubSheet("new", { step: "text", text: "escrevendo outra folha" });
    await goes;
    assert.deepEqual([t._sheet, t._form.text, t.avisos], ["new", "escrevendo outra folha", ["1 item posto na lista de compras [Desfazer]"]]);
  });
  it("os avisos: nada marcado, já estavam, a lista pelo nome", async () => {
    const t = open();
    await t._openShoppingList("f1");
    t._purchaseChanges(0, { on: false });
    assert.match(text(t._renderShopping()), /Pôr na lista$/);
    await t._putOnList();
    assert.deepEqual(t.avisos, ["Marque pelo menos um item."]);
    t._purchaseChanges(0, { on: true });
    t.api.comprasPor = async () => ({ postos: [], novos: [], lista: "Semanal" });
    await t._putOnList();
    assert.equal(t.avisos.at(-1), "O item já estava na lista Semanal");
    await t._openShoppingList("f1");
    t._purchaseChanges(1, { on: true });
    await t._putOnList();
    assert.equal(t.avisos.at(-1), "Os itens já estavam na lista Semanal");
    await t._openShoppingList("f1");
    t.api.comprasPor = async () => ({ postos: ["Leite"], novos: [], lista: "" });
    await t._putOnList();
    assert.equal(t.avisos.at(-1), "1 item posto na lista de compras");
  });
  it("o EconomIA que não responde: o motivo e o Tentar de novo; ao pôr, a janela fica", async () => {
    const t = open();
    const { comprasSaber: purchasesKnow } = t.api;
    const silences = async () => Promise.reject(Object.assign(new Error("O EconomIA não respondeu."), { code: "economia_error" }));
    t.api.comprasSaber = silences;
    await t._openShoppingList("f1");
    assert.match(text(t._renderShopping()), /O EconomIA não respondeu\. Tentar de novo$/);
    t.api.comprasSaber = purchasesKnow;
    click(t._renderShopping(), "Tentar de novo");
    await new Promise((r) => setTimeout(r, 5));
    assert.equal(t._form.itens.length, 2);
    t.api.comprasPor = silences;
    await t._putOnList();
    assert.deepEqual([t._sheet, t._form.busy, t.avisos.at(-1)], ["compras", false, "O EconomIA não respondeu."]);
    // a janela fechada antes da resposta: nada volta a abrir
    for (const api of [purchasesKnow, silences]) {
      t.api.comprasSaber = api;
      const p = t._openShoppingList("f1");
      t._closeSheet();
      const before = t._form;
      await p;
      assert.equal(t._form, before);
    }
  });
});

describe("no servidor de verdade", () => {
  it("o EconomIA liga e desliga; a tela pergunta, põe e desfaz; o CorrerIA usa a ferramenta", async () => {
    const dir = tmpDir("memoria-serv-");
    const share = path.join(dir, "share");
    const c = await enable(home(Date.now()), { dir, env: { MEMORIA_NB_OLHAR_MS: "60" } });
    const ana = await c.tela("u-ana");
    assert.equal((await ana("bootstrap")).compras, false);
    await assert.rejects(ana("compras/saber", { nomes: ["Leite"] }), { code: "economia_off" });
    const e = await economia(share);
    const until = async (has) => {
      for (const end = Date.now() + 5000; Date.now() < end; await new Promise((r) => setTimeout(r, 20))) if (has()) return true;
      return false;
    };
    const arrived = (on) => until(() => (ana.avisos.filter((x) => x.kind === "compras").at(-1) || {}).on === on);
    assert.ok(await arrived(true), "as telas ouvem");
    assert.equal((await ana("bootstrap")).compras, true);
    assert.deepEqual((await ana("compras/saber", { nomes: ["Ovos", "Leite"] })).itens.map((i) => i.na_lista), [true, false]);
    assert.deepEqual((await ana("compras/por", { nomes: ["Leite"] })).novos, ["Leite"]);
    assert.deepEqual((await ana("compras/tirar", { nomes: ["Leite"] })).tirados, ["Leite"]);
    await ana("settings/save", { app: { correria: true } });
    const info = JSON.parse(fs.readFileSync(path.join(share, "memoria", "correria.json"), "utf8"));
    assert.equal(info.recursos.compras, true);
    const sheet = await ana("page/save", { page: { block: "mercado0001", text: "Bolo\n☐ 3 ovos\n☐ 1 kg de fubá" } });
    const res = await fetch(`${c.url}/api/integracao/ferramentas`, {
      method: "POST", headers: { authorization: `Bearer ${info.chave}`, "x-app": "CorrerIA", "content-type": "application/json" },
      body: JSON.stringify({ nome: "por_na_lista", argumentos: { folha: sheet.id }, pessoa: { id: "person.ana", nome: "Ana" }, cliente: "CorrerIA" }),
    });
    assert.deepEqual([res.status, (await res.json()).texto], [200, "Na lista de compras Semanal do EconomIA: Fubá. Ficaram de fora: Ovos (já está na lista)."]);
    e.arquivo({ compras_de: ["InventarIA"] });
    assert.ok(await arrived(false), "desligado lá, a opção some das telas");
    assert.ok(await until(() => JSON.parse(fs.readFileSync(path.join(share, "memoria", "correria.json"), "utf8")).recursos.compras === false), "e o CorrerIA sabe");
  });
});
