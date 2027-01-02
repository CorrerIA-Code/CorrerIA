// A casa que já usava o ResolvIA abre o módulo pela primeira vez depois de ele mudar de repositório (receive.js, server.js e services/context.js): os dados
// chegam pela pasta share, e as listas que já tinham dono continuam com ele. Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import * as moved from "../rootfs/app/shared/moved-app.js";
import { oldApp } from "./_old-app.mjs";
import { tmpDir } from "./_helpers.mjs";
import { openServer } from "./_server.mjs";

const HOME = "todo.casa";
const s = await openServer({
  whole: true,
  env: { HA_REST_URL: "" }, // como na casa de verdade: só nos testes ela tem um valor
  before({ share }) {
    const old = tmpDir("resolvia-antigo-");
    fs.writeFileSync(path.join(old, "resolvia.json"), JSON.stringify({ version: 1, prefs: { lists: { [HOME]: { name: "Nossa casa", owner: "Ana" } }, app: { accent: "azul" } }, points: { [HOME]: { varrer: 10 } } }));
    fs.writeFileSync(path.join(old, "sugestao_ia.json"), JSON.stringify({ at: 1000, picks: [{ key: `${HOME}|h1`, motivo: "Parada há um mês" }, { motivo: "sem a tarefa" }], provider: "Gemini" }));
    oldApp(moved).prepare(old, path.join(share, "resolvia"), "resolvia", "2.0.0");
  },
});

describe("a primeira vez depois da mudança", () => {
  it("os dados de antes chegam, e a cópia da pasta share sai", () => {
    assert.deepEqual([s.store.prefs.lists, s.store.prefs.app.accent, s.store.pointsFor(HOME, "Varrer")], [{ [HOME]: { name: "Nossa casa", owner: "Ana" } }, "azul", 10]);
    assert.equal(fs.existsSync(path.join(s.dirs.share, "resolvia", moved.FOLDER)), false);
  });

  it("a última escolha da IA no Comece por aqui continua, com quem escolheu", async () => {
    const { suggestion } = await import("../rootfs/app/services/suggest-run.js");
    assert.deepEqual(suggestion.last, { at: 1000, picks: [{ key: `${HOME}|h1`, motivo: "Parada há um mês" }], provider: "Gemini" });
  });

  it("com uma lista que já tinha dono, o De quem é abre ligado", () => {
    assert.equal(s.store.prefs.app.owners_on, true);
    assert.equal(s.context.ownerOf(s.store.prefs.lists[HOME]), "Ana");
  });

  it("sem outro endereço dito, fala com o Home Assistant em que está instalado", () => {
    assert.equal(s.context.HA_REST, "http://supervisor/core/api");
  });
});
