// A semana que passou fecha sem aviso ao restaurar, o código que a IA manda não aparece e o PDF tem o nome do app nas outras páginas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { tmpDir, makeLog } from "./helpers.mjs";

describe("1.222.0: a conferência", () => {
  it("rollover(true) fecha o período passado sem avisar o celular", async () => {
    const store = new Store(tmpDir(), makeLog());
    store.data.app.score = { enabled: true, participants: ["Davi", "Ana"], period: "semana", notify: true };
    store.data.score.current = { key: "2020-01-06", start: "2020-01-06", end: "2020-01-13" };
    const avisos = [];
    const home = new Home({ ha: { send: async (m) => (avisos.push(m), null), subscribe: () => ({ unsubscribe() {} }), on() {} }, store, log: makeLog(), calState: () => new Map(), calReg: () => null, gerencia: { state: { ligado: false } }, onChange() {} });
    await home.rollover(true);
    assert.equal(store.data.score.history[0].start, "2020-01-06");
    assert.notEqual(store.data.score.current.key, "2020-01-06");
    assert.deepEqual(avisos, []);
  });
  it("a resposta que é código fica vazia (e a IA diz que não respondeu); o PDF tem o nome nas outras páginas", () => {
    const fonte = fs.readFileSync(new URL("../rootfs/app/ai/ai.js", import.meta.url), "utf8");
    const re = /const reply = replyOf\(out\)\.replace\((\/.*\/), ""\);/.exec(fonte);
    const corta = new RegExp(re[1].slice(1, -1));
    for (const t of ['{"a":1', "[1, 2]", "```json\n{}\n```"]) assert.equal(t.replace(corta, ""), "");
    assert.equal("Feito, marquei.".replace(corta, ""), "Feito, marquei.");
    assert.match(fs.readFileSync(new URL("../rootfs/app/reports/relatorio.js", import.meta.url), "utf8"), /"Relatório · CronologIA", \{ size: 9/);
  });
});
