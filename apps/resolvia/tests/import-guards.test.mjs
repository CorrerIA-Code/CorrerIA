// data/data.js e data/store.js: o arquivo que não é o que diz ser, o que não abre e a IA que não existe não entram na casa.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { fileKind, parseImport } from "../rootfs/app/data/data.js";
import { normalize, Store } from "../rootfs/app/data/store.js";
import { untouched } from "../rootfs/app/data/tables.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

describe("o tipo de um anexo, pelos primeiros bytes", () => {
  const JPG = [0xff, 0xd8, 0xff, 0xe0];
  const PNG = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
  const kind = (bytes) => fileKind(Buffer.from([...bytes, 1, 2, 3, 4, 5, 6, 7, 8]));

  it("um byte diferente, em qualquer lugar da marca, já não é foto", () => {
    assert.deepEqual([kind(JPG), kind(PNG)], ["jpg", "png"]);
    for (const at of [0, 1]) assert.equal(kind(JPG.with(at, 0)), null, `JPG, byte ${at}`);
    for (const at of PNG.keys()) assert.equal(kind(PNG.with(at, 0)), null, `PNG, byte ${at}`);
  });
});

describe("Importar um arquivo", () => {
  it("o erro do disco segue com o nome dele: a tela não mostra a frase do sistema como se fosse do arquivo", () => {
    assert.throws(() => parseImport(path.join(tmpDir(), "sumiu.json")), { code: "ENOENT" });
  });

  it("o .zip cortado no meio diz o que houve, como um arquivo que não serve", () => {
    assert.throws(() => parseImport(Buffer.from("PK\u0003\u0004cortado")), { code: "invalid_format", message: "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez." });
  });
});

describe("a IA das fotos", () => {
  it("a que não é uma IA não fica guardada; a que é, fica", (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    const store = new Store(tmpDir(), fakeLog());
    store.setAppPrefs({ ai_photos: "light.sala" });
    assert.deepEqual(store.prefs.app, {});
    store.setAppPrefs({ ai_photos: "correria.gemini" });
    assert.deepEqual(store.prefs.app, { ai_photos: "correria.gemini" });
  });
});

describe("a casa em que ninguém mexeu", () => {
  it("é a que só tem o que o módulo anota sozinho: uma opção, uma lista com nome ou uma tarefa com pontos já é uma casa de verdade", () => {
    const house = (raw = {}) => untouched({ ...normalize(raw), ids: { r1: "todo.casa" }, alerts: { prazos: "2026-11-08" }, owners_adopted: true });
    assert.equal(house(), true);
    assert.equal(untouched({ version: 1 }), true);
    for (const raw of [{ prefs: { app: { accent: "azul" } } }, { prefs: { lists: { "todo.casa": { name: "Nossa casa" } } } }, { points: { "todo.casa": { varrer: 10 } } }, { consertos: [{ nome: "Carla", data: "2026-10-10" }] }]) assert.equal(house(raw), false, JSON.stringify(raw));
  });
});
