// integrations/inventaria.js: os cômodos e os equipamentos do InventarIA nos casos de borda (fora o inventaria.test.mjs): o app
// sem as opções passadas, o Usar bens sem os equipamentos (só os itens da área Bens), o Usar bens desligado (a área e os
// itens dela somem), a resposta sem a lista dos itens e a leitura de 10 em 10 minutos.
import { describe, it, mock, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Inventaria } from "../rootfs/app/integrations/inventaria.js";
import { tmpDir, fakeLog } from "./_helpers.mjs";

const ROOMS = [{ id: "sala", nome: "Sala" }, { id: "bens", nome: "Bens", tipo: "bens" }];
const ITEMS = [{ id: "sofa", nome: "Sofá", comodo: "sala" }, { id: "carro", nome: "Carro", comodo: "bens" }];

function folder(withFile = true) {
  const dir = tmpDir("resolvia-inv-");
  if (withFile) {
    fs.mkdirSync(path.join(dir, "inventario"), { recursive: true });
    fs.writeFileSync(path.join(dir, "inventario", "integracao.json"), JSON.stringify({ url: "http://inventario.teste", chave: "k" }));
  }
  return dir;
}

let routeList;
let requests;
const fetchOf = globalThis.fetch;
beforeEach(() => {
  requests = [];
  routeList = { "/api/integracao/comodos": { comodos: ROOMS }, "/api/integracao/itens": { itens: ITEMS } };
  globalThis.fetch = async (url) => {
    const route = new URL(url).pathname;
    requests.push(route);
    return { ok: true, status: 200, json: async () => routeList[route] };
  };
});
afterEach(() => {
  globalThis.fetch = fetchOf;
});

describe("InventarIA: os casos de borda", () => {
  it("sem as opções do app: cômodos e equipamentos desligados, só diz que achou o InventarIA", async () => {
    const i = new Inventaria({ shareDir: folder(), log: fakeLog() });
    const s = await i.refresh();
    assert.deepEqual([s.encontrado, s.comodos, s.itens], [true, [], []]);
    assert.deepEqual(requests, [], "desligado, nada é pedido ao InventarIA");
  });

  it("Usar bens sem os equipamentos: só os itens da área Bens; sem a área, nenhum", async () => {
    const i = new Inventaria({ shareDir: folder(), log: fakeLog(), enabled: () => true, items: () => true, soBens: () => true });
    let s = await i.refresh();
    assert.deepEqual(s.itens.map((x) => x.nome), ["Carro"]);
    assert.equal(s.bens, true);
    routeList["/api/integracao/comodos"] = { comodos: [ROOMS[0]] };
    s = await i.refresh();
    assert.deepEqual([s.itens, s.bens], [[], undefined], "o InventarIA sem a área Bens");
  });

  it("Usar bens desligado: a área Bens e os itens dela ficam fora de tudo", async () => {
    const i = new Inventaria({ shareDir: folder(), log: fakeLog(), enabled: () => true, items: () => true, bens: () => false });
    const s = await i.refresh();
    assert.deepEqual(s.comodos.map((c) => c.nome), ["Sala"]);
    assert.deepEqual(s.itens.map((x) => x.nome), ["Sofá"]);
    assert.equal(s.bens, true, "o InventarIA tem a área: a chave do Usar bens fica livre");
  });

  it("a resposta sem a lista dos itens: nenhum; o erro dos itens antes de ler algum: nenhum", async () => {
    routeList["/api/integracao/itens"] = { versao: "1.15.0" };
    const i = new Inventaria({ shareDir: folder(), log: fakeLog(), enabled: () => true, items: () => true });
    assert.deepEqual((await i.refresh()).itens, []);
    globalThis.fetch = async (url) => {
      const route = new URL(url).pathname;
      if (route === "/api/integracao/itens") return { ok: false, status: 500, json: async () => ({ error: "Falhou lá" }) };
      return { ok: true, status: 200, json: async () => routeList[route] };
    };
    i.state.itens = undefined;
    const s = await i.refresh();
    assert.deepEqual([s.itens, s.erro], [[], "Falhou lá"]);
  });

  it("start: lê na hora e de novo a cada 10 minutos", async () => {
    mock.timers.enable({ apis: ["setInterval"] });
    const i = new Inventaria({ shareDir: folder(), log: fakeLog(), enabled: () => true });
    try {
      i.start();
      await i.busy;
      assert.deepEqual(requests, ["/api/integracao/comodos"]);
      mock.timers.tick(10 * 60 * 1000);
      await i.busy;
      assert.deepEqual(requests, ["/api/integracao/comodos", "/api/integracao/comodos"]);
    } finally {
      clearInterval(i.timer);
      mock.timers.reset();
    }
  });

  it("start: uma leitura que falha não derruba o app, nem a de 10 minutos depois", async () => {
    mock.timers.enable({ apis: ["setInterval"] });
    let times = 0;
    const i = new Inventaria({ shareDir: folder(), log: fakeLog(), enabled: () => {
      times++;
      throw new Error("as opções não leram");
    } });
    try {
      assert.doesNotThrow(() => i.start());
      await new Promise((r) => setImmediate(r));
      mock.timers.tick(10 * 60 * 1000);
      await new Promise((r) => setImmediate(r));
      assert.equal(times, 2);
      assert.equal(i.busy, null);
    } finally {
      clearInterval(i.timer);
      mock.timers.reset();
    }
  });
});
