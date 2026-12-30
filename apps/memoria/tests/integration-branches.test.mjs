// Os cantos do homeBlocks (o seletor de blocos da Tela cheia da CronologIA) e do itemAnnotations (a ficha de um item
// do InventarIA): sem dados, sem nome, sem ordem, sem cor, papel que não existe, a letra normal, folha sem texto, texto
// comprido e só as marcas. Pessoas e blocos inventados.
import { test } from "node:test";
import assert from "node:assert/strict";
import { homeBlocks, itemAnnotations, MAX_TEXT_OUT } from "../rootfs/app/integrations/shared-now.js";

test("blocosDaCasa sem dados: nenhum bloco", () => {
  assert.deepEqual(homeBlocks(null), []);
  assert.deepEqual(homeBlocks({}), []);
  assert.deepEqual(homeBlocks({ blocks: [] }, { person: "Ana" }), []);
});

test("blocosDaCasa: os sem ordem no fim, por nome; sem cor, lilás; papel que não existe, pautado; a letra normal", () => {
  const data = {
    app: { hand: false },
    blocks: [{ id: "z" }, { id: "c", name: "Caderno C" }, { id: "a", name: "Caderno A" }, { id: "o", name: "Zebra", order: 0, paper: "papiro", color: "azul" }],
    pages: [{ id: "f1", block: "a", created: 1 }],
  };
  const out = homeBlocks(data);
  assert.deepEqual(out.map((b) => b.bloco_id), ["o", "z", "a", "c"]);
  assert.deepEqual(out.map((b) => [b.cor, b.papel, b.letra]), [["azul", "pautado", "normal"], ["lilas", "pautado", "normal"], ["lilas", "pautado", "normal"], ["lilas", "pautado", "normal"]]);
  const a = out.find((b) => b.bloco_id === "a");
  assert.deepEqual([a.folha_id, a.titulo, a.texto, "texto_formatado" in a], ["f1", "", "", false], "a folha sem texto");
  assert.equal(out.find((b) => b.bloco_id === "c").folha_id, null, "sem folha");
  assert.equal(homeBlocks({ blocks: [{ id: "x", name: "X" }] })[0].letra, "mao", "sem o app: a letra de mão");
});

test("blocosDaCasa: «De quem é» desligado mostra os de todos; até MAX_BLOCOS_OUT", () => {
  const data = { app: { owners_off: true }, blocks: [{ id: "b1", name: "Da Ana", owner: "Ana" }, { id: "b2", name: "Do Beto", owner: "Beto" }] };
  assert.deepEqual(homeBlocks(data, { person: "Ana" }).map((b) => b.bloco_id), ["b1", "b2"]);
  const many = { blocks: Array.from({ length: 300 }, (_, i) => ({ id: `b${i}`, name: `Bloco ${String(i).padStart(3, "0")}` })) };
  assert.equal(homeBlocks(many).length, 300);
});

test("blocosDaCasa: o texto vai inteiro; numa casa com letras demais, os últimos blocos vão cortados, com reticências", () => {
  const row = "Ana anotou mais uma linha da lista de compras.";
  const longText = Array.from({ length: 60 }, () => row).join("\n");
  const data = { blocks: [{ id: "b", name: "Compras" }], pages: [{ id: "p", block: "b", created: 1, text: `**Lista**\n${longText}` }] };
  assert.equal(homeBlocks(data)[0].texto, `Lista\n${longText}`, "inteiro");
  const huge = Array.from({ length: 41 }, (_, i) => ({ id: `h${i}`, name: `A${String(i).padStart(2, "0")}` }));
  const heavy = (last) => homeBlocks({ blocks: [...huge, { id: "b", name: "Z" }], pages: [...huge.map((x) => ({ id: `p${x.id}`, block: x.id, created: 1, text: "x".repeat(50000) })), { id: "p", block: "b", created: 1, text: last }] }).at(-1);
  const b = heavy(`**Lista**\n${longText}`);
  assert.equal(b.texto.length, MAX_TEXT_OUT);
  assert.ok(b.texto.endsWith("…"));
  assert.ok(b.texto_formatado.startsWith("**Lista**") && b.texto_formatado.endsWith("…"));
  // uma linha só, comprida e com marca: não dá para cortar no fim de uma linha, e o formatado não vai
  const single = heavy(`**${"x".repeat(MAX_TEXT_OUT + 10)}**`);
  assert.equal("texto_formatado" in single, false);
});

test("anotacoesDoItem: sem folhas, sem nome, sem cor, sem data; o trecho comprido cortado; a letra normal", () => {
  const rest = Array.from({ length: 30 }, (_, i) => `palavra${i}`).join(" ");
  const data = {
    app: { hand: false },
    blocks: [
      { id: "b1", equips: ["furadeira"] },
      { id: "b2", name: "Manual", equips: ["furadeira"], paper: "liso", updated: "não é número" },
      { id: "b3", name: "Outro item", equips: "furadeira" },
    ],
    pages: [{ id: "p1", block: "b2", text: `Como usar\n${rest}`, updated: 5 }, { id: "p2", block: "b2", updated: 3 }],
  };
  const out = itemAnnotations(data, "furadeira");
  assert.deepEqual(out.map((x) => x.bloco_id).sort(), ["b1", "b2"], "equips que não é lista não conta");
  const b1 = out.find((x) => x.bloco_id === "b1");
  assert.deepEqual([b1.bloco, b1.cor, b1.folhas, "folha_id" in b1, "titulo" in b1, b1.letra], ["", "lilas", 0, false, false, "normal"]);
  assert.ok(!Number.isNaN(Date.parse(b1.atualizada)), "sem data: agora");
  const b2 = out.find((x) => x.bloco_id === "b2");
  assert.deepEqual([b2.folha_id, b2.titulo, b2.papel, b2.folhas], ["p1", "Como usar", "liso", 2]);
  assert.equal(b2.trecho.length, 140);
  assert.ok(b2.trecho.endsWith("…"));
  assert.deepEqual(itemAnnotations({}, "furadeira"), [], "sem blocos");
  const noText = itemAnnotations({ blocks: [{ id: "b", name: "B", equips: ["x"] }], pages: [{ id: "p", block: "b", updated: 1 }] }, "x")[0];
  assert.deepEqual([noText.folha_id, "titulo" in noText, "trecho" in noText, "texto" in noText], ["p", false, false, false]);
});
