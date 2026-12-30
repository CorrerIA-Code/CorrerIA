import { describe, it, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Inventaria } from "../rootfs/app/integrations/inventaria.js";
import { tmpDir } from "./_helpers.mjs";

const origFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = origFetch; mock.timers.reset(); });

function mkShare(cfg) {
  const dir = tmpDir("mem-inv-");
  if (cfg !== null) {
    fs.mkdirSync(path.join(dir, "inventario"), { recursive: true });
    fs.writeFileSync(path.join(dir, "inventario", "integracao.json"), typeof cfg === "string" ? cfg : JSON.stringify(cfg));
  }
  return dir;
}

const log = { warn() {}, info() {}, error() {} };

describe("integrations/inventaria.js", () => {
  it("carrega cômodos e equipamentos filtrando área Bens conforme flags", async () => {
    const dir = mkShare({ url: "http://inv.local:8099", ip_url: "http://127.0.0.1:8099", chave: "tok" });
    globalThis.fetch = async (u) => {
      if (u.endsWith("/comodos")) {
        return { ok: true, status: 200, async json() { return { versao: "1.168.0", comodos: [{ id: "sala", nome: "Sala", itens: 2 }, { id: "bens", nome: "Bens", tipo: "bens", itens: 1 }, { id: "bad!" }] }; } };
      }
      return { ok: true, status: 200, async json() { return { itens: [{ id: "i1", nome: "TV", comodo: "sala", zona: "Casa" }, { id: "i2", nome: "Carro", comodo: "bens" }, { id: "x" }] }; } };
    };
    let changed = 0;
    const inv = new Inventaria({ shareDir: dir, log, enabled: () => true, items: () => true, bens: () => false, onChange: () => changed++ });
    const st = await inv.refresh();
    assert.equal(st.encontrado, true);
    assert.equal(st.bens, true);
    assert.equal(st.comodos.length, 1);
    assert.equal(st.itens.length, 1);
    assert.equal(inv.nameOf("sala"), "Sala");
    assert.equal(inv.nameOf("outro"), null);
    assert.equal(inv.itemLabel({ nome: "TV", comodo: "sala" }), "TV (Sala)");
    assert.equal(inv.itemLabel({ nome: "Chave", comodo: "x" }), "Chave");
    assert.ok(changed >= 1);

    const invAssetsOnly = new Inventaria({ shareDir: dir, log, enabled: () => true, items: () => true, bens: () => true, soBens: () => true });
    const st2 = await invAssetsOnly.refresh();
    assert.equal(st2.comodos.length, 2);
    assert.deepEqual(st2.itens.map((x) => x.id), ["i2"]);
  });

  it("1.129.7: quem foi juntado com outro item lá, e só quem não existe mais", async () => {
    const dir = mkShare({ url: "http://inv.local:8099", chave: "tok" });
    const items = [{ id: "tv", nome: "TV", comodo: "sala", juntados: ["tv-velha", "radio", "a b", 7] }, { id: "radio", nome: "Rádio", juntados: "x" }, { id: "som", nome: "Som", juntados: ["caixa"] }];
    globalThis.fetch = async (u) => ({ ok: true, status: 200, async json() { return u.endsWith("/comodos") ? { comodos: [] } : { itens: items }; } });
    const inv = new Inventaria({ shareDir: dir, log, enabled: () => true, items: () => true });
    assert.deepEqual([...inv.juntados], []);
    const st = await inv.refresh();
    assert.deepEqual([...inv.juntados], [["tv-velha", "tv"], ["caixa", "som"]]);
    assert.deepEqual([st.itens[0], "juntados" in st], [{ id: "tv", nome: "TV", comodo: "sala", zona: "" }, false], "a tela não precisa saber");
    items.length = 0;
    await inv.refresh();
    assert.deepEqual([...inv.juntados], []);
  });

  it("1.113.0: a cor de cada cômodo (um id da paleta de 12); outra coisa fica fora", async () => {
    const dir = mkShare({ url: "http://inv.local:8099", chave: "tok" });
    globalThis.fetch = async (u) => ({ ok: true, status: 200, async json() { return u.endsWith("/comodos") ? { comodos: [{ id: "cozinha", nome: "Cozinha", cor: "laranja" }, { id: "quarto", nome: "Quarto", cor: "#FF0000" }, { id: "escritorio", nome: "Escritório" }] } : { itens: [] }; } });
    const st = await new Inventaria({ shareDir: dir, log, enabled: () => true, items: () => false }).refresh();
    assert.deepEqual(st.comodos, [{ id: "cozinha", nome: "Cozinha", itens: 0, cor: "laranja" }, { id: "quarto", nome: "Quarto", itens: 0 }, { id: "escritorio", nome: "Escritório", itens: 0 }]);
  });

  it("trata ausência de arquivo, fallback ip_url, erro 404 nos itens e erro geral", async () => {
    const dirEmpty = mkShare(null);
    const inv0 = new Inventaria({ shareDir: dirEmpty, log, enabled: () => true });
    assert.equal((await inv0.refresh()).encontrado, false);
    await assert.rejects(() => inv0.request("/api/integracao/comodos"), { code: "no_inventaria" });

    const dir = mkShare({ url: "http://fail.local", ip_url: "http://ok.local", chave: "tok" });
    let calls = 0;
    globalThis.fetch = async (u) => {
      calls++;
      if (new URL(u).hostname === "fail.local") throw new Error("network");
      if (u.endsWith("/comodos")) return { ok: true, status: 200, async json() { return { comodos: [{ id: "coz", nome: "Cozinha" }] }; } };
      return { ok: false, status: 404, async json() { return {}; } };
    };
    const inv = new Inventaria({ shareDir: dir, log, enabled: () => true, items: () => true });
    const st = await inv.refresh();
    assert.ok(calls >= 2);
    assert.match(st.erro, /atualize o InventarIA/);

    globalThis.fetch = async () => ({ ok: false, status: 500, async json() { return { error: "falha interna" }; } });
    const stErr = await inv.refresh();
    assert.equal(stErr.erro, "falha interna");
  });
});

describe("1.116.1: o InventarIA que liga depois do MemorIA", () => {
  it("sem resposta: pergunta de novo em 5, 15 e 30 segundos; os cômodos chegam e para", async () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    const dir = mkShare({ url: "http://inv.local:8099", chave: "tok" });
    let requests = 0;
    let outside = true;
    globalThis.fetch = async () => {
      requests++;
      if (outside) throw new Error("fetch failed");
      return { ok: true, status: 200, async json() { return { comodos: [{ id: "sala", nome: "Sala" }] }; } };
    };
    let changed = 0;
    const inv = new Inventaria({ shareDir: dir, log, enabled: () => true, onChange: () => changed++ });
    const after = async (ms) => {
      mock.timers.tick(ms);
      await inv.busy;
      return requests;
    };
    await inv.refresh();
    assert.deepEqual([inv.state.erro, inv.state.comodos.length], ["O InventarIA não respondeu. Espere um pouco e tente de novo.", 0]);
    assert.deepEqual([await after(4999), await after(1), await after(15000)], [1, 2, 3]);
    outside = false;
    assert.equal(await after(30000), 4);
    assert.deepEqual([inv.state.erro, inv.state.comodos.length, changed], [null, 1, 2]);
    assert.equal(await after(600000), 4);
  });
  it("os equipamentos sem resposta contam; uma resposta com erro, não", async () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    const dir = mkShare({ url: "http://inv.local:8099", chave: "tok" });
    let requests = 0;
    let items = () => { throw new Error("fetch failed"); };
    globalThis.fetch = async (u) => {
      requests++;
      return u.endsWith("/itens") ? items() : { ok: true, status: 200, async json() { return { comodos: [{ id: "sala", nome: "Sala" }] }; } };
    };
    const inv = new Inventaria({ shareDir: dir, log, enabled: () => true, items: () => true });
    await inv.refresh();
    items = () => ({ ok: false, status: 500, async json() { return {}; } });
    mock.timers.tick(5000);
    await inv.busy;
    assert.equal(requests, 4, "os cômodos e os equipamentos, duas vezes");
    mock.timers.tick(600000);
    await inv.busy;
    assert.equal(requests, 4);
  });
});
