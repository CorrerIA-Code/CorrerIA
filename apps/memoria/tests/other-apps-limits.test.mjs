// O que vem dos outros apps e o que vai para eles, nos cantos: o que está para vencer no InventarIA (integrations/expiring.js), o item juntado a outro
// (inventory-screen.js), o bloco que vai ao Gemini Notebook e o endereço da tela (notebook-screen.js), as janelas da CronologIA e do ResolvIA
// (app-windows.js) e a página lida pelo CorrerIA (rendered-page.js). Sem rede e sem abrir porta; uma casa inventada.
import { before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { expiringIn, freeDay, isThisOne, useBefore } from "../rootfs/app/integrations/expiring.js";
import { appsDialogs } from "../rootfs/app/integrations/app-windows.js";
import { renderedPage } from "../rootfs/app/integrations/rendered-page.js";
import { featuresOf } from "../rootfs/app/ai/tools.js";
import { home } from "./fixtures/home.mjs";
import { tmpDir } from "./_helpers.mjs";
import { openPieces, openScreen } from "./_pieces.mjs";

const TODAY = new Date(2026, 11, 20, 10);

describe("o que está para vencer", () => {
  it("o ingrediente é o produto quando começa igual: milho não é creme de milho", () => {
    assert.deepEqual([isThisOne("Milho", "Creme de milho"), isThisOne("Milho", "Farinha milho fina"), isThisOne("Milho", "Lata de milho"), isThisOne("De", "Milho")], [false, false, true, false]);
  });

  it("contam os de hoje até daqui a um ano, com o último dia; o que vence antes primeiro, e no mesmo dia pelo nome", () => {
    const item = (nome, validade) => ({ nome, validade });
    const list = [item("Milho", "2026-12-25"), item("Iogurte", "2026-12-20"), item("Arroz", "2026-12-25"), item("Mel", "2027-12-20"), item("Sal", "2027-12-21"), item("Leite", "2026-12-19"), item("Café", "2026-12-25")];
    assert.deepEqual(expiringIn(list, TODAY).map((x) => x.nome), ["Iogurte", "Arroz", "Café", "Milho", "Mel"]);
  });

  it("cada bloco olha até o prazo dele, com o último dia, e a partir de hoje", () => {
    const blocks = [{ id: "doces000001", name: "Doces", vence: 30 }, { id: "jantar00001", name: "Jantar" }];
    const pages = blocks.map((b) => ({ id: `p${b.id}`, block: b.id, text: `Bolo de ${b.name}\n- 2 ovos\n- 1 xícara de leite` }));
    const uses = (block, vence) => useBefore({ blocks, pages }, block, pages.filter((p) => p.block === block.id), [{ nome: "Ovos", tambem: [], vence }], TODAY).length;
    assert.deepEqual(["2026-12-19", "2026-12-20", "2027-01-03", "2027-01-04", "2027-01-19", "2027-01-20"].map((d) => [uses(blocks[0], d), uses(blocks[1], d)]), [[0, 0], [1, 1], [1, 1], [1, 0], [1, 0], [0, 0]]);
  });

  it("o dia livre pode ser o próprio dia em que vence", () => {
    const menu = Object.fromEntries(["2026-12-20", "2026-12-21"].map((d) => [d, { txt: "Pizza" }]));
    const day = (due) => (freeDay({ pages: [] }, { menu }, due, TODAY) || {}).dia;
    assert.deepEqual([day("2026-12-21"), day("2026-12-22"), day("2026-12-30")], [undefined, "2026-12-22", "2026-12-22"]);
  });
});

it("as janelas da CronologIA e do ResolvIA só abrem por um endereço do próprio Home Assistant, e de um app que aceita o nome, o dia e a hora", () => {
  const root = tmpDir("memoria-janelas-");
  const puts = (app, data) => (fs.mkdirSync(path.join(root, app), { recursive: true }), fs.writeFileSync(path.join(root, app, "integracao.json"), JSON.stringify(data)));
  const ok = { tela: "/api/hassio_ingress/abc", janela_com: ["nome", "data", "hora"] };
  puts("cronologia", ok);
  assert.deepEqual(appsDialogs(root), { cronologia: "/api/hassio_ingress/abc", resolvia: "" });
  for (const bad of [{ ...ok, tela: "https://exemplo.com.br" }, { ...ok, tela: undefined }, { ...ok, janela_com: ["nome", "data"] }, { tela: ok.tela }]) {
    puts("cronologia", bad);
    assert.equal(appsDialogs(root).cronologia, "", JSON.stringify(bad));
  }
});

it("a página lida pelo CorrerIA só vale se vier um texto; senão, a pessoa ouve que não deu", async () => {
  const file = path.join(tmpDir("memoria-leitor-"), "central.json");
  fs.writeFileSync(file, JSON.stringify({ url: "http://correria.exemplo:8099", chave: "chave-inventada", gerar: { rota: "/api/central/gerar" }, pagina: { rota: "/api/central/pagina" } }));
  const asks = (answer) => renderedPage({ enabled: () => true, centralFile: file, _askFor: async () => answer }, "https://exemplo.com.br/bolo");
  for (const bad of [null, undefined, {}, { html: 5 }, { html: "" }]) await assert.rejects(asks(bad), (e) => e.code === "navegador" && /^Não deu para ler a resposta do Leitor de página/.test(e.message), JSON.stringify(bad));
  assert.deepEqual(await asks({ html: "<p>Bolo</p>", url: "javascript:alert(1)" }), { url: "https://exemplo.com.br/bolo", html: "<p>Bolo</p>" });
});

describe("com a casa aberta", () => {
  let p;
  let screens;
  let inv;
  const TV = "tv-da-sala";
  before(async () => {
    p = await openPieces();
    screens = await import("../rootfs/app/integrations/notebook-screen.js");
    inv = await import("../rootfs/app/integrations/inventory-screen.js");
    p.store.replaceAll(home(Date.now()), "teste");
  });

  it("sem nada escolhido ainda, a casa tem as categorias e o controle por pessoa, e nada do que nasce desligado", () => {
    for (const none of [null, undefined, {}]) {
      const on = featuresOf(none);
      assert.deepEqual([on.categorias, on.responsaveis, on.ia, on.comodos, on.equipamentos, on.bens, on.notebook], [true, true, true, false, false, false, false], String(none));
    }
  });

  it("o bloco que vai ao Gemini Notebook leva a categoria só com o Usar categorias ligado", () => {
    const was = p.notebook.conectado;
    p.notebook.conectado = () => true;
    try {
      const sent = (app) => {
        p.store.data.app = { correria: true, ...app };
        const { slugs } = screens.sendToNotebook(p.store.block("mercado0001"));
        return fs.readFileSync(path.join(p.share, "notebook", "entrada", `${slugs[0]}.md`), "utf8").split("\n").slice(0, 3);
      };
      assert.deepEqual(sent({}), ["# Mercado", "", "Categoria: Casa"]);
      assert.equal(sent({ cats_off: true }).join("|").includes("Categoria"), false);
    } finally {
      p.notebook.conectado = was;
      p.store.data.app = {};
    }
  });

  it("o endereço da tela mudou: o InventarIA só recebe o novo com o Usar equipamentos ligado", () => {
    const was = p.integration.publish;
    let times = 0;
    p.integration.publish = () => void times++;
    const opens = (token) => ((times = 0), screens.noteScreen({ headers: { "x-ingress-path": `/api/hassio_ingress/${token}` } }), times);
    try {
      assert.equal(opens("aaa"), 0);
      p.store.data.app = { equips_on: true };
      assert.deepEqual([opens("bbb"), opens("bbb")], [1, 0]);
    } finally {
      p.integration.publish = was;
      p.store.data.app = {};
    }
  });

  it("antes de o InventarIA ser lido, as ferramentas têm listas vazias, e não nada", () => {
    const { state } = p.inventaria;
    const was = { ...state };
    for (const k of Object.keys(state)) delete state[k];
    try {
      const c = inv.invCtx();
      assert.deepEqual([c.comodos, c.itens, c.rooms, c.equips], [[], [], false, false]);
    } finally {
      Object.assign(state, was);
    }
  });

  it("um item juntado a outro no InventarIA: o bloco mostra o que ficou, os outros itens continuam iguais, e os avisos sem blocos passam", async () => {
    const ana = await openScreen(p, "u-ana");
    const was = p.inventaria.juntados;
    p.inventaria.juntados = new Map([["tv-antiga", TV]]);
    inv.leuInventaria();
    try {
      const block = p.store.saveBlock({ id: "reforma0001", equips: ["tv-antiga", "geladeira"] });
      p.broadcast({ kind: "block", block });
      assert.deepEqual(ana.news("block").at(-1).block.equips, [TV, "geladeira"]);
      assert.deepEqual(p.store.block("reforma0001").equips, ["tv-antiga", "geladeira"], "aqui fica o de antes");
      assert.deepEqual((await ana("bootstrap")).data.blocks.find((b) => b.id === "reforma0001").equips, [TV, "geladeira"]);
      await ana("page/save", { page: { id: "pg000000001", text: "Pão" } });
      assert.equal(ana.news("page").at(-1).page.text, "Pão");
    } finally {
      p.inventaria.juntados = was;
      inv.leuInventaria();
    }
  });
});
