// CronologIA: o que sai no OdisseIA na agenda, só para ler. O arquivo é o share/odisseia/integracao.json; tudo aqui é inventado (Ana e Beto).
import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { Odisseia, cleanLeaves } from "../rootfs/app/integrations/odisseia.js";
import { Store } from "../rootfs/app/data/store.js";

const EP = { id: "t0000a001", tipo: "serie", titulo: "Mar Alto", episodio: "T1 E6", dia: "2026-11-24", quem: ["Ana"] };
const MOVIE = { id: "t0000b001", tipo: "filme", titulo: "Rio Lua", episodio: "", dia: "2026-11-25", quem: [] };

describe("1.228.0: o que sai no OdisseIA", () => {
  let dir, on, times, app, says;
  const writes = (x) => fs.writeFileSync(path.join(dir, "odisseia", "integracao.json"), typeof x === "string" ? x : JSON.stringify(x));
  const file = (theyLeave, more = {}) => ({ app: "odisseia", nome: "OdisseIA", versao: "0.86.0", painel: "/app/a1b2c3d4_odisseia/", gravado_em: "2026-11-24T10:00:00-03:00", saem: theyLeave, ...more });

  beforeEach(() => {
    dir = fs.mkdtempSync(path.join(os.tmpdir(), "cr-odisseia-"));
    fs.mkdirSync(path.join(dir, "odisseia"));
    on = true;
    times = 0;
    says = [];
    app = new Odisseia({ shareDir: dir, log: { info: (t) => says.push(t) }, onChange: () => times++, enabled: () => on });
  });
  afterEach(() => {
    clearInterval(app.timer);
    fs.rmSync(dir, { recursive: true, force: true });
  });

  it("cada item só com os campos conhecidos", () => {
    assert.deepEqual(cleanLeaves({ ...EP, titulo: "  Mar Alto ", extra: 1 }), EP);
    assert.deepEqual(cleanLeaves({ ...MOVIE, episodio: null, quem: ["Ana", 3, "", " Beto "] }), { ...MOVIE, quem: ["Ana", "Beto"] });
    assert.deepEqual(cleanLeaves({ ...MOVIE, quem: "Ana" }).quem, []);
    assert.equal(cleanLeaves({ ...EP, titulo: "x".repeat(300) }).titulo.length, 160);
    for (const x of [null, "x", { ...EP, dia: "24/11/2026" }, { ...EP, dia: "2026-13-01" }, { ...EP, tipo: "livro" }, { ...EP, id: "" }, { ...EP, titulo: " " }]) assert.equal(cleanLeaves(x), null);
  });

  it("ligado, lê o arquivo e só avisa a tela quando algo muda", () => {
    writes(file([EP, { ...EP, tipo: "livro" }, MOVIE]));
    app.refresh();
    assert.deepEqual(app.state, { ligado: true, encontrado: true, versao: "0.86.0", painel: "/app/a1b2c3d4_odisseia/", saem: [EP, MOVIE] });
    assert.deepEqual(says, ["OdisseIA 0.86.0: 2 na agenda"]);
    writes(file([EP, MOVIE], { gravado_em: "2026-11-24T10:15:00-03:00" }));
    app.refresh();
    assert.equal(times, 1, "gravado de novo, igual: nada");
    writes(file([MOVIE], { painel: "https://exemplo.com/" }));
    app.refresh();
    assert.deepEqual([times, app.state.saem, app.state.painel], [2, [MOVIE], null], "um endereço de fora não vira botão");
    writes(file(Array.from({ length: 300 }, (_, i) => ({ ...MOVIE, id: `t${i}` }))));
    app.refresh();
    assert.equal(app.state.saem.length, 200);
  });

  it("desligado ou sem o OdisseIA, nada na agenda", () => {
    app.refresh();
    assert.deepEqual([app.state.ligado, app.state.encontrado, says], [true, false, ["OdisseIA não encontrado"]]);
    for (const x of ["{ quebrado", { app: "memoria", saem: [] }, { app: "odisseia" }]) {
      writes(x);
      app.refresh();
      assert.equal(app.state.encontrado, false);
    }
    on = false;
    writes(file([EP]));
    app.refresh();
    assert.deepEqual(app.state, { ligado: false, encontrado: true, versao: null, painel: null, saem: [] });
    on = true;
    app.start(20);
    assert.equal(app.state.saem.length, 1);
  });

  it("de minuto em minuto, lê de novo", async () => {
    app.start(15);
    writes(file([EP]));
    for (let i = 0; i < 200 && !app.state.saem.length; i++) await new Promise((r) => setTimeout(r, 10));
    assert.deepEqual(app.state.saem, [EP]);
  });

  it("a chave das Configurações, desligada de início", () => {
    const store = new Store(dir, { info() {}, warn() {}, error() {} });
    assert.equal(store.data.app.odisseia_on, undefined);
    store.setApp({ odisseia_on: 1 });
    assert.equal(store.data.app.odisseia_on, true);
    store.setApp({ odisseia_on: false });
    assert.equal(store.data.app.odisseia_on, undefined);
  });
});
