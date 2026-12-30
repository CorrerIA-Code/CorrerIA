// MemorIA 1.119.0: procurar por palavras (Folhas, a barra lateral, a busca rápida e o memoria_buscar do CorrerIA): «ração rex»
// acha «Ração do Rex», e a folha com a frase como foi escrita vem antes. As regras (achou e whereFound, helpers/writing.js) valem na
// tela e nas ferramentas; o que a tela marca em cada resultado é o marcas (frontend/src/helpers/util.js). Dados inventados.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { didFind, whereFound } from "../rootfs/app/helpers/writing.js";
import { callTool } from "../rootfs/app/ai/tools.js";
import { Store } from "../rootfs/app/data/store.js";
import { foldKeepLength, brands } from "../frontend/src/helpers/util.js";
import { tmpDir } from "./_helpers.mjs";

/** Os pedaços marcados do texto. */
const marked = (text, q) => brands(text, q).map(([src, until]) => text.slice(src, until));

describe("achou: a folha tem o que se procura", () => {
  it("todas as palavras, em qualquer lugar e ordem, sem acento nem maiúscula; a frase inteira vale mais", () => {
    assert.equal(didFind("☐ Ração do Rex\n☐ Sabão", "ração rex"), 1);
    assert.equal(didFind("☐ Ração do Rex\n☐ Sabão", "REX racao"), 1, "noutra ordem");
    assert.equal(didFind("Ração\nPassear com o Rex", "ração rex"), 1, "em linhas diferentes");
    assert.equal(didFind("Comprar ração  Rex", " Ração   rex "), 2, "a frase, com os espaços juntos");
    assert.equal(didFind("Bolo da vó", "bolo"), 2, "uma palavra só");
    assert.equal(didFind("Ração do Rex", "ração gato"), 0, "falta uma");
  });

  it("sem nada para procurar, nada", () => {
    for (const [text, q] of [["Bolo", ""], ["Bolo", "   "], ["", "bolo"], [null, "bolo"], ["Bolo", null]]) assert.equal(didFind(text, q), 0, JSON.stringify([text, q]));
  });
});

describe("ondeAchou: o trecho que aparece embaixo do título", () => {
  const rest = "Comprar cenoura e ovos. Receita para domingo, com cobertura.";
  it("a frase; sem ela, a palavra que o título não tem; senão, a mais comprida", () => {
    assert.equal(whereFound(rest, "receita para domingo"), rest.indexOf("Receita"));
    assert.equal(whereFound(rest, "cenoura domingo", "Bolo de cenoura"), rest.indexOf("domingo"), "a cenoura já está no título");
    assert.equal(whereFound(rest, "e domingo"), rest.indexOf("domingo"), "não na letra «e» de Comprar cenoura");
    assert.equal(whereFound(rest, "farinha"), -1);
    assert.equal(whereFound(rest, ""), -1);
  });
});

describe("marcas: o que fica marcado no resultado", () => {
  it("a frase inteira onde ela está; sem ela, cada palavra", () => {
    assert.deepEqual(marked("Ração do Rex", "racao rex"), ["Ração", "Rex"]);
    assert.deepEqual(marked("Bolo de cenoura e bolo de fubá", "bolo de"), ["Bolo de", "bolo de"]);
    assert.deepEqual(marked("Bolo", "pão"), []);
    assert.deepEqual(marked("Bolo", ""), []);
  });

  it("uma palavra de até duas letras só marca sozinha", () => {
    assert.deepEqual(marked("A cidade da vó, com bolo de lá", "bolo vó de"), ["vó", "bolo", "de"]);
  });

  it("duas palavras no mesmo lugar: uma marca só", () => {
    assert.deepEqual(marked("Bolinhos", "bolinho linhos"), ["Bolinhos"]);
  });

  it("um emoji antes não empurra a marca", () => {
    assert.equal(foldKeepLength("🛒 Pão").length, "🛒 Pão".length);
    assert.deepEqual(marked("🛒🐶 Ração do Rex", "ração"), ["Ração"]);
    assert.deepEqual(marked("🛒🐶 Ração do Rex", "rex ração"), ["Ração", "Rex"]);
  });
});

describe("memoria_buscar", () => {
  it("acha as folhas com todas as palavras, a da frase primeiro, mesmo a mais antiga", () => {
    const dir = tmpDir("memoria-procurar-");
    const day = (n) => new Date(2026, 10, n, 9).getTime();
    const pg = (id, text, n) => ({ id, block: "mercado0001", text, times: [], created: day(n), updated: day(n) });
    fs.writeFileSync(
      path.join(dir, "memoria.json"),
      JSON.stringify({
        version: 1,
        blocks: [{ id: "mercado0001", name: "Mercado", color: "verde", paper: "pautado", periods: [], times: [], order: 0, created: day(1), updated: day(1) }],
        pages: [pg("pg000000001", "Lista\nração rex, a de 10 kg", 1), pg("pg000000002", "☐ Ração do Rex\n☐ Sabão", 2), pg("pg000000003", "Ração do gato", 3), pg("pg000000004", "Rex\nVacina na sexta; levar ração", 4)],
      }),
    );
    const store = new Store(dir, { info() {}, warn() {}, error() {} });
    const r = JSON.parse(callTool("buscar", { texto: "ração rex" }, { store, now: new Date(2026, 10, 8, 10) }).texto);
    assert.deepEqual(r.folhas.map((f) => f.id), ["pg000000001", "pg000000004", "pg000000002"]);
    assert.equal(r.encontradas, 3);
  });
});
