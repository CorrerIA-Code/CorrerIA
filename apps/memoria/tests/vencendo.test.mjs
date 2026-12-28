// O Usar antes de vencer do Cardápio da semana: os nomes que batem, o que entra na lista, o dia livre, a leitura do InventarIA, a tela e a
// ferramenta. Tudo inventado.
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { after, before, describe, it } from "node:test";
import { click, text } from "./_lit.mjs";
import { ate, fechar, ligar } from "./_servidor.mjs";
import { tmpDir } from "./_helpers.mjs";
import { casa } from "./fixtures/home.mjs";
import { mudaMenu, ymdDe } from "../rootfs/app/services/cardapio.js";
import { callTool } from "../rootfs/app/ai/ferramentas.js";
import { Inventario } from "../rootfs/app/integrations/inventario.js";
import { diaLivre, eEste, quando, usarAntes, vencendoIn } from "../rootfs/app/integrations/vencendo.js";

const { html } = await import("../frontend/vendor/lit-all.min.js");
const { CardapioMixin } = await import("../frontend/src/screens/cardapio.js");

const HOJE = new Date(2026, 11, 26, 10); // sábado
const FOLHAS = [
  { id: "estrogo001", block: "receitas01", created: 1, text: "Estrogonofe\n☐ 500 g de peito de frango\n☐ 1 caixa de creme de leite\n☐ 2 colheres de molho de tomate" },
  { id: "bolofub001", block: "receitas01", created: 2, text: "Bolo de fubá\n☐ 2 ovos\n☐ 1 xícara de leite\n☐ 1 xícara de fubá" },
  { id: "recado0001", block: "receitas01", created: 3, text: "Recado sem ingrediente" },
];
const dados = (menu) => ({ app: {}, settings: { app: {} }, categories: [], blocks: [{ id: "receitas01", name: "Receitas", cardapio: true, ...(menu ? { menu } : {}) }], pages: structuredClone(FOLHAS) });
const CREME = { nome: "Creme de leite Lume 200 g", tambem: [], vence: "2026-12-28" };

describe("os nomes que batem", () => {
  it("a marca, o tamanho, o plural, a embalagem e o corte não atrapalham", () => {
    for (const [i, p] of [["Creme de leite", "Creme de leite Lume 200 g"], ["Leite", "Leite integral Aurora"], ["Ovos", "Ovo caipira"], ["Limões", "Limão taiti"], ["Frango", "Peito de frango Lume"],
      ["Peito de frango", "Frango a passarinho"], ["Milho", "Lata de milho"], ["Carne moída", "Carne moída de patinho"], ["Pães de forma", "Pão de forma Lume"], ["Nozes", "Noz pecã"], ["Atum", "Atuns Lume"]]) {
      assert.equal(eEste(i, p), true, `${i} × ${p}`);
    }
  });
  it("o parecido que é outro produto não entra", () => {
    for (const [i, p] of [["Leite", "Creme de leite"], ["Leite", "Leite condensado Lume"], ["Leite", "Leite em pó"], ["Leite", "Leite de coco"], ["Óleo", "Óleo de massagem"], ["Creme de leite", "Creme de massagem"],
      ["Batata", "Batata palha"], ["Farinha de trigo", "Farinha de mandioca"], ["Tomate", "Molho de tomate"], ["", "Leite"], ["de", "Leite"]]) {
      assert.equal(eEste(i, p), false, `${i} × ${p}`);
    }
  });
});

describe("as contas", () => {
  it("o que o InventarIA contou: de hoje a 14 dias, o que vence antes primeiro; sem validade, vencido ou estragado, fora", () => {
    const l = vencendoIn([{ nome: "Leite", validade: "2027-01-09" }, { nome: "Iogurte", validade: "2027-01-10" }, { nome: "Queijo", validade: "2026-12-25" }, { nome: "Atum" }, null, { nome: 3, validade: "2026-12-27" },
      { nome: " Ovos ", validade: "2026-12-26", tambem: ["Ovo caipira", 4] }, { nome: "Creme", validade: "2026-12-26", tambem: "x" }, { nome: "Fubá", validade: "2026-13-01" }], HOJE);
    assert.deepEqual(l, [{ nome: "Creme", tambem: [], vence: "2026-12-26" }, { nome: "Ovos", tambem: ["Ovo caipira"], vence: "2026-12-26" }, { nome: "Leite", tambem: [], vence: "2027-01-09" }]);
    assert.deepEqual(vencendoIn("x", HOJE), []);
  });
  it("só o que tem receita no bloco; também pelos outros nomes de lá", () => {
    const d = dados();
    const l = usarAntes(d, d.blocks[0], d.pages, [CREME, { nome: "Pasta térmica", tambem: [], vence: "2026-12-28" }, { nome: "Caixinha da vaca", tambem: ["Leite"], vence: "2027-01-05" }], HOJE);
    assert.deepEqual(l, [{ page: "estrogo001", nome: "Estrogonofe", vence: "2026-12-28", usa: [{ nome: CREME.nome, vence: "2026-12-28" }] }, { page: "bolofub001", nome: "Bolo de fubá", vence: "2027-01-05", usa: [{ nome: "Caixinha da vaca", vence: "2027-01-05" }] }]);
    assert.deepEqual(usarAntes(d, d.blocks[0], d.pages, [{ ...CREME, vence: "2026-12-25" }], HOJE), [], "lido ontem, venceu");
  });
  it("com a receita já na semana, até o dia em que vence, sai; depois desse dia, continua", () => {
    const com = (dia) => { const d = dados({ [dia]: { page: "estrogo001" } }); return usarAntes(d, d.blocks[0], d.pages, [CREME], HOJE).length; };
    assert.deepEqual([com("2026-12-28"), com("2026-12-29")], [0, 1]);
  });
  it("a receita que usa mais coisa vem antes, no mesmo dia; até 8 receitas, com 4 produtos em cada uma", () => {
    const d = dados();
    d.pages = Array.from({ length: 10 }, (_, i) => ({ id: `receita00${i}`, block: "receitas01", text: `Receita ${i}\n☐ 1 lata de milho${i === 7 ? "\n☐ 2 ovos\n☐ 1 xícara de leite\n☐ 1 xícara de fubá\n☐ 1 lata de atum" : ""}` }));
    const l = usarAntes(d, d.blocks[0], d.pages, ["Milho", "Ovos", "Leite", "Fubá", "Atum"].map((nome) => ({ nome, tambem: [], vence: "2026-12-30" })), HOJE);
    assert.deepEqual([l.length, l[0].nome, l[0].usa.length, l[1].nome], [8, "Receita 7", 4, "Receita 0"]);
  });
  it("o primeiro dia livre até vencer, e a data por extenso", () => {
    const d = dados({ "2026-12-26": { txt: "Pizza" } });
    assert.deepEqual(diaLivre(d, d.blocks[0], "2026-12-28", HOJE), { dia: "2026-12-27", nome: "Amanhã" });
    assert.equal(diaLivre(d, d.blocks[0], "2026-12-26", HOJE), null);
    assert.deepEqual(["2026-12-26", "2026-12-27", "2026-12-31", "2027-01-05"].map((x) => quando(x, HOJE)), ["hoje", "amanhã", "quinta, 31/12", "05/01"]);
  });
});

describe("a leitura do InventarIA", () => {
  let srv, share, estado, pedidos;
  before(async () => {
    share = fs.mkdtempSync(path.join(os.tmpdir(), "mem-vence-"));
    fs.mkdirSync(path.join(share, "inventario"));
    srv = http.createServer((req, res) => {
      pedidos.push([req.url, req.headers["x-app"]]);
      res.writeHead(estado.codigo, { "content-type": "application/json" });
      res.end(JSON.stringify(estado.corpo));
    });
    await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
  });
  after(() => { srv.close(); fs.rmSync(share, { recursive: true, force: true }); });
  const novo = (avisos = []) => new Inventario({ shareDir: share, log: { warn: (x) => avisos.push(x) } });

  it("sem o InventarIA, nada; com ele, a lista, guardada por um minuto; um erro não some com a janela", async () => {
    pedidos = [];
    assert.deepEqual(await novo().consumiveis(), []);
    fs.writeFileSync(path.join(share, "inventario", "integracao.json"), JSON.stringify({ url: `http://127.0.0.1:${srv.address().port}`, chave: "inventada" }));
    estado = { codigo: 200, corpo: { consumiveis: [{ nome: "Leite" }] } };
    const i = novo();
    assert.deepEqual([await i.consumiveis(), await i.consumiveis()], [[{ nome: "Leite" }], [{ nome: "Leite" }]]);
    assert.deepEqual(pedidos, [["/api/integracao/consumiveis", "MemorIA"]]);
    estado = { codigo: 200, corpo: {} };
    assert.deepEqual(await novo().consumiveis(), []);
    estado = { codigo: 500, corpo: { error: "Falhou" } };
    const avisos = [];
    assert.deepEqual(await novo(avisos).consumiveis(), []);
    assert.match(avisos[0], /os consumíveis não vieram: Falhou/);
  });
});

describe("a tela", () => {
  const abrir = (menu, o = {}) => {
    const d = dados(menu);
    const t = Object.assign(new (CardapioMixin(class {}))(), {
      _data: d, _now: HOJE.getTime(), avisos: [], _block: (id) => d.blocks.find((b) => b.id === id), _pagesOf: () => d.pages, _haptic() {},
      _openSheet(s, f) { t._sheet = s; t._form = f; }, _setForm(f) { t._form = { ...t._form, ...f }; }, _sheetHead: (nome) => html`<h3>${nome}</h3>`, _porqueNaoVeio: () => "Sem conexão. Tente de novo.",
      _showToast(x, acao) { t.avisos.push(acao ? `${x} [${acao.label}]` : x); t.acao = acao; }, _onEvent: (ev) => (d.blocks[0] = ev.block),
      api: { cardapioVencendo: async () => ({ itens: [CREME, { nome: "Leite Aurora", tambem: [], vence: "2027-01-05" }] }), cardapioDia: async (id, dia, x) => ({ ...d.blocks[0], menu: mudaMenu(d.blocks[0].menu, dia, x, HOJE) }) }, ...o,
    });
    return t;
  };
  it("mostra a receita e o que vence; o toque põe no primeiro dia livre, e o Desfazer tira", async () => {
    const t = abrir({ "2026-12-26": { txt: "Pizza" } });
    await t._openCardapio("receitas01");
    assert.match(text(t._renderCardapio()), /Usar antes de vencer.*Estrogonofe.*Creme de leite Lume 200 g vence segunda, 28\/12.*Bolo de fubá.*Leite Aurora vence em 05\/01/s);
    await click(t._renderCardapio(), "Estrogonofe Creme de leite Lume 200 g vence segunda, 28/12");
    assert.deepEqual([t._data.blocks[0].menu["2026-12-27"], t.avisos, t._form.busy], [{ page: "estrogo001" }, ["Amanhã: Estrogonofe [Desfazer]"], false]);
    assert.doesNotMatch(text(t._renderUsarAntes(t._data.blocks[0])), /Estrogonofe/);
    await t.acao.run();
    assert.equal(t._data.blocks[0].menu["2026-12-27"], undefined);
    t.api.cardapioDia = async () => Promise.reject(new Error("x"));
    await t.acao.run();
    await t._usaAntes(t._data.blocks[0], { page: "estrogo001", nome: "Estrogonofe", vence: "2026-12-28" });
    assert.deepEqual(t.avisos.slice(1), ["Sem conexão. Tente de novo.", "Sem conexão. Tente de novo."]);
  });
  it("sem dia livre, diz o que fazer; fechada no meio, não mexe na janela de outro", async () => {
    const t = abrir({ "2026-12-26": { txt: "Pizza" }, "2026-12-27": { txt: "Sobras" }, "2026-12-28": { txt: "Sopa" } });
    await t._usaAntes(t._data.blocks[0], { page: "estrogo001", nome: "Estrogonofe", vence: "2026-12-28" });
    assert.deepEqual(t.avisos, ["Nenhum dia livre até vencer. Toque num dia para trocar."]);
    await t._usaAntes(t._data.blocks[0], { page: "estrogo001", nome: "Estrogonofe", vence: "2026-12-30" });
    assert.equal(t._form.busy, true, "outra janela: não é daqui");
  });
  it("sem nada para vencer, ou sem o servidor, a janela de sempre", async () => {
    const t = abrir(undefined, { api: { cardapioVencendo: async () => Promise.reject(new Error("x")) } });
    assert.doesNotMatch(text(t._renderUsarAntes(t._data.blocks[0])), /Usar/);
    await t._openCardapio("receitas01");
    assert.deepEqual(t._vencendo, []);
    assert.doesNotMatch(text(t._renderCardapio()), /Usar antes/);
  });
});

it("a ferramenta cardapio traz o usar_antes_de_vencer, só quando há", () => {
  const store = { data: dados() };
  const pede = (vencendo) => JSON.parse(callTool("cardapio", {}, { store, now: HOJE, vencendo }).texto).blocos[0].usar_antes_de_vencer;
  assert.deepEqual(pede([CREME]), [{ folha: "estrogo001", nome: "Estrogonofe", usa: [{ produto: CREME.nome, vence: "2026-12-28" }] }]);
  assert.equal(pede([]), undefined);
  assert.equal(pede(undefined), undefined);
});

it("no servidor de verdade: a tela e o CorrerIA recebem o que vence", async () => {
  const dir = tmpDir("memoria-serv-");
  const dia = ymdDe(new Date(Date.now() + 2 * 86400000));
  const inv = http.createServer((req, res) => res.end(JSON.stringify({ consumiveis: [{ nome: "Creme de leite Lume", validade: dia }] })));
  await new Promise((ok) => inv.listen(0, "127.0.0.1", ok));
  try {
    fs.mkdirSync(path.join(dir, "share", "inventario"), { recursive: true });
    fs.writeFileSync(path.join(dir, "share", "inventario", "integracao.json"), JSON.stringify({ url: `http://127.0.0.1:${inv.address().port}`, chave: "inventada" }));
    const c = await ligar(casa(Date.now()), { dir });
    const ana = await c.tela("u-ana");
    assert.deepEqual(await ana("cardapio/vencendo"), { itens: [{ nome: "Creme de leite Lume", tambem: [], vence: dia }] });
    await ana("settings/save", { app: { correria: true } });
    await ana("block/save", { block: { id: "mercado0001", cardapio: true } });
    await ana("page/save", { page: { block: "mercado0001", text: "Estrogonofe\n☐ 1 caixa de creme de leite" } });
    const arq = path.join(dir, "share", "memoria", "correria.json");
    assert.ok(await ate(() => fs.existsSync(arq)));
    const { chave } = JSON.parse(fs.readFileSync(arq, "utf8"));
    const r = await fetch(`${c.url}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${chave}`, "content-type": "application/json" }, body: JSON.stringify({ nome: "cardapio", argumentos: {} }) });
    const bloco = JSON.parse((await r.json()).texto).blocos.find((b) => b.id === "mercado0001");
    assert.deepEqual(bloco.usar_antes_de_vencer.map((x) => [x.nome, x.usa]), [["Estrogonofe", [{ produto: "Creme de leite Lume", vence: dia }]]]);
  } finally {
    inv.close();
    fechar();
  }
});
