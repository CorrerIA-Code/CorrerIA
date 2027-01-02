// Os limites do que o MemorIA guarda: o que entra de um arquivo estragado, as datas que não podem ser, a cor antiga, o texto do tamanho máximo e o
// Importar. O relógio é parado em 26/12/2026, 9h. Casa inventada (Ana).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { tmpDir, fakeLog, stashes, kept } from "./_helpers.mjs";

const HOME = tmpDir();
Object.assign(process.env, { DATA_DIR: path.join(HOME, "data"), SHARE_DIR: path.join(HOME, "share", "memoria"), MEMORIA_DEV: "1" });
for (const d of [process.env.DATA_DIR, process.env.SHARE_DIR]) fs.mkdirSync(d, { recursive: true });
const { Store, normalize } = await import("../rootfs/app/data/store.js");
const W = await import("../rootfs/app/services/wiring.js");
const I = await import("../rootfs/app/integrations/inventory-screen.js");
const { handleImport } = await import("../rootfs/app/routes/data.js");

const NOW = new Date(2026, 11, 26, 9).getTime();
const DAY = 86400000;
const AT = "2026-12-25T09:00";
const block = (more = {}) => ({ id: "bloco001", name: "Casa", color: "azul", created: NOW - DAY, updated: NOW - DAY, periods: [], times: [], ...more });
const sheet = (more = {}) => ({ id: "folha001", block: "bloco001", text: "Feira", created: NOW - DAY, updated: NOW - DAY, times: [], ...more });
const stopped = (name, fn) => it(name, async (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: NOW });
  await fn(t);
});
/** Uma casa guardada (ou nova, sem os dados). */
const opens = (data) => {
  const dir = tmpDir();
  if (data) stashes(dir, "dados", data);
  return new Store(dir, fakeLog());
};

describe("um arquivo importado", () => {
  const brings = (more = {}) => normalize({ blocks: [block()], pages: [sheet()], ...more });

  stopped("só vale com os blocos e as folhas", () => {
    for (const bad of [null, "x", 5, {}, { blocks: [] }, { pages: [] }, { blocks: {}, pages: [] }]) assert.throws(() => normalize(bad), (e) => e.code === "invalid_format", JSON.stringify(bad));
  });

  stopped("uma data que não pode ser vira a de agora", () => {
    for (const [given, kept] of [[NOW - 5, NOW - 5], [0, NOW], [-5, NOW], ["123", NOW], [Infinity, NOW], [undefined, NOW]]) assert.equal(brings({ pages: [sheet({ created: given })] }).pages[0].created, kept, String(given));
    for (const [given, kept] of [[NOW - 5, NOW - 5], [true, NOW], [-5, undefined], [0, undefined], ["123", undefined], [Infinity, undefined]]) assert.equal(brings({ blocks: [block({ archived: given })] }).blocks[0].archived, kept, String(given));
  });

  stopped("a folha que não serve fica de fora, e o id que não serve é trocado", () => {
    const pages = [null, "x", 7, sheet(), sheet({ block: "outro" }), sheet(), sheet({ id: 12345678 }), sheet({ id: "com espaço" })];
    const ids = brings({ pages }).pages.map((p) => p.id);
    assert.deepEqual([ids.length, ids[0], new Set(ids).size], [4, "folha001", 4]);
    assert.ok(ids.slice(1).every((id) => typeof id === "string" && /^[a-z0-9]{6,}$/i.test(id) && id !== "12345678"), ids.join(" "));
  });

  stopped("o marcado no Agora vale por três dias, só nas folhas que existem", () => {
    const kept = (m, id = "folha001") => brings({ marks: { [id]: m } }).marks;
    const good = { at: AT, lines: ["Pão"] };
    assert.deepEqual(kept(good), { folha001: good });
    for (const bad of [null, { at: "ontem", lines: ["Pão"] }, { at: AT, lines: "Pão" }, { at: AT, lines: [] }, { at: "2026-12-23T09:00", lines: ["Pão"] }]) assert.deepEqual(kept(bad), {}, JSON.stringify(bad));
    assert.deepEqual(Object.keys(kept({ at: "2026-12-23T09:01", lines: ["Pão"] })), ["folha001"], "falta um minuto para os três dias");
    assert.deepEqual(kept(good, "outra"), {});
  });

  stopped("as escolhas: sem elas, ou com uma data que não pode ser", () => {
    for (const app of [null, "x", undefined]) assert.equal(brings({ app }).app.fotos_ia, undefined);
    for (const [given, kept] of [[NOW, NOW], [0, undefined], [-5, undefined], ["5", undefined], [Infinity, undefined]]) assert.equal(brings({ app: { fotos_ia: given } }).app.fotos_ia, kept, String(given));
  });
});

describe("a casa que abre", () => {
  const home = (more = {}) => ({ version: 1, blocks: [block()], pages: [sheet()], categories: [], app: {}, periods: {}, ...more });

  stopped("nada para mudar, nada para gravar", () => {
    const s = opens(home());
    assert.ok(!s.timer, "a cor já é da paleta de hoje");
    assert.equal(s.data.blocks[0].color, "azul");
  });

  stopped("só a cor que não existe mais é trocada", () => {
    const { color: _c, ...colorless } = block();
    const s = opens(home({ blocks: [block({ color: "framboesa" }), { ...colorless, id: "bloco002" }] }));
    assert.notEqual(s.data.blocks[0].color, "framboesa");
    assert.equal("color" in s.data.blocks[1], false, "a sem cor continua sem");
    assert.ok(s.timer, "a troca é gravada");
    clearTimeout(s.timer);
  });

  stopped("um bloco estragado no meio dos outros não impede a casa de abrir", () => {
    const s = opens(home({ categories: [null, { id: "cat00001", name: "Mercado", color: "azul" }] }));
    assert.equal(s.data.blocks.length, 1);
    assert.ok(!s.timer);
  });

  stopped("a versão que abriu no lugar da que não abre é gravada já arrumada", () => {
    const dir = tmpDir();
    stashes(dir, "dados", home());
    const s = new Store(dir, fakeLog());
    s.version("teste", true);
    const file = path.join(s.versionsDir, fs.readdirSync(s.versionsDir)[0]);
    fs.writeFileSync(file, JSON.stringify(home({ blocks: [block({ color: "framboesa" })], app: { sensor_ia: true } })));
    for (const n of fs.readdirSync(dir)) if (n.startsWith("memoria.db")) fs.rmSync(path.join(dir, n));
    fs.writeFileSync(path.join(dir, "memoria.json"), "{cortado");
    const again = new Store(dir, fakeLog());
    assert.equal(again.data.blocks[0].name, "Casa");
    const now = kept(dir);
    assert.deepEqual([now.blocks[0].color, "sensor_ia" in now.app], [again.data.blocks[0].color, false]);
    assert.notEqual(now.blocks[0].color, "framboesa");
  });

  stopped("o que uma versão precisa ter para abrir", () => {
    const s = opens(home());
    for (const [d, serves] of [[{ blocks: [], pages: [] }, true], [{ blocks: [] }, false], [{ pages: [] }, false], [null, false]]) assert.equal(s._serve(d), serves, JSON.stringify(d));
  });

  stopped("a ordem de uma categoria é um número", () => {
    const s = opens(home());
    const c = s.saveCategory({ name: "Mercado", order: 3 });
    const id = (c.category || c).id;
    for (const [given, kept] of [["x", 3], [1.5, 3], [7, 7]]) {
      s.saveCategory({ id, order: given });
      assert.equal(s.category(id).order, kept, String(given));
    }
    clearTimeout(s.timer);
  });

  stopped("as escolhas que não vieram ficam como estavam", () => {
    const s = opens(home());
    const before = JSON.stringify([s.data.periods, s.data.app]);
    s.saveSettings({ periods: null, app: null });
    assert.equal(JSON.stringify([s.data.periods, s.data.app]), before);
    for (const [given, kept] of [[5, 5], [2, undefined], [99, undefined], [0, undefined]]) assert.equal(s.saveSettings({ app: { gravar_horas: given } }).app.gravar_horas, kept, String(given));
    clearTimeout(s.timer);
  });

  stopped("a hora em que uma folha nova nasceu", () => {
    const s = opens(home());
    for (const [given, kept] of [[NOW - 7, NOW - 7], [NOW + 1, NOW], [0, NOW], [-1, NOW], [NaN, NOW]]) {
      const r = s.savePage({ block: "bloco001", text: `Folha ${given}`, created: given });
      const p = r.page || r;
      assert.ok(p.created >= kept && p.created < kept + 10, `${given}: ${p.created}`); // as do mesmo instante ficam em ordem, um milésimo depois da outra
    }
    clearTimeout(s.timer);
  });

  stopped("duas pessoas na mesma folha: o texto junto pode ter até 50.000 letras", () => {
    for (const [extra, fits] of [[0, true], [1, false]]) {
      const before = `a\n${"m".repeat(49_994)}\nz`;
      const s = opens(home({ pages: [sheet({ text: before })] }));
      const seen = s.page("folha001").updated;
      s.savePage({ id: "folha001", text: `${before}!`, base: seen, antes: before });
      const mine = () => s.savePage({ id: "folha001", text: `aa${"a".repeat(extra)}${before.slice(1)}`, base: seen, antes: before });
      if (fits) {
        mine();
        assert.equal(s.page("folha001").text.length, 50_000);
      } else assert.throws(mine, (e) => e.code === "conflict");
      clearTimeout(s.timer);
    }
  });

  stopped("os textos importados ficam na ordem do arquivo, sem uma data do futuro", () => {
    const s = opens(home());
    const head = (n, date) => `## Folha ${n} · ${date}`;
    const text = ["# Mercado", head(1, "25/12/2026 08:00"), "Pão", "---", head(2, "26/12/2026 09:00"), "Leite", "---", head(3, "27/12/2026 08:00"), "Ovos"].join("\n");
    const [{ pages }] = s.bringTexts([{ nome: "mercado.md", texto: text }]);
    assert.deepEqual(pages.map((p) => p.text), ["Pão", "Leite", "Ovos"]);
    assert.deepEqual(pages.map((p) => p.created), [new Date(2026, 11, 25, 8).getTime(), NOW, NOW + 1]);
    clearTimeout(s.timer);
  });
});

describe("os itens do InventarIA", () => {
  it("o que foi juntado lá responde pelo que ficou", () => {
    const [before, state] = [W.inventaria.juntados, W.inventaria.state];
    const house = { blocks: [{ id: "b1", equips: ["velho", "outro", "novo"] }, { id: "b2" }] };
    try {
      assert.equal(I.screenData(house), house, "nada juntado: a casa como está");
      W.inventaria.juntados = new Map([["velho", "novo"]]);
      I.leuInventaria();
      assert.deepEqual(I.screenData(house).blocks.map((b) => b.equips), [["novo", "outro"], undefined]);
      for (const odd of [null, {}, { blocks: 5 }]) assert.equal(I.screenData(odd), odd);
      for (const [given, rooms, items] of [[{}, [], []], [{ comodos: [1], itens: [2] }, [1], [2]]]) {
        W.inventaria.state = given;
        const c = I.invCtx();
        assert.deepEqual([c.comodos, c.itens], [rooms, items]);
      }
    } finally {
      W.inventaria.state = state;
      W.inventaria.juntados = before;
      I.leuInventaria();
    }
  });
});

describe("o Importar", () => {
  /** Manda os pedaços de um arquivo: {status, code, error, lines: o que foi para o registro}. */
  const sends = async (chunks, headers = {}) => {
    const req = { on() {}, resume() {}, destroy() {}, headers, async *[Symbol.asyncIterator]() { yield* chunks; } };
    const res = { writeHead: (code) => ((res.code = code), res), setHeader() {}, end: (b) => ((res.body = JSON.parse(String(b))), res) };
    const lines = [];
    const said = { log: console.log, warn: console.warn };
    Object.assign(console, { log: (m) => lines.push(String(m)), warn: (m) => lines.push(String(m)) });
    try {
      await handleImport(req, res);
    } finally {
      Object.assign(console, said);
    }
    return { status: res.code, ...res.body, lines };
  };

  it("o arquivo de até 500 MB", async () => {
    const mega = 1024 * 1024;
    const over = await sends([{ length: 500 * mega + 1 }]);
    assert.deepEqual([over.status, /passa de 500 MB/.test(over.error)], [413, true]);
    assert.equal((await sends([{ length: 500 * mega }])).status, 400, "no limite, ele é lido (e este não é um arquivo de verdade)");
  });

  it("o que não serve diz o porquê, e o que entrou fica no registro com o nome", async () => {
    const json = (x) => [Buffer.from(JSON.stringify(x))];
    const bad = await sends(json({ a: 1 }));
    assert.deepEqual([bad.status, bad.code, bad.error], [400, "invalid_format", "Esse arquivo não parece um backup do MemorIA."]);
    const good = { blocks: [block()], pages: [sheet()], app: {} };
    for (const [headers, name] of [[{ "x-file-name": "casa%20da%20Ana.json" }, "casa da Ana.json"], [{}, "arquivo"]]) {
      const r = await sends(json(good), headers);
      assert.equal(r.status, 200, r.error);
      assert.ok(r.lines.some((l) => l.includes(`importado de ${name}`)), r.lines.join("\n"));
    }
  });
});
