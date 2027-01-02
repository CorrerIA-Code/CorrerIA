// O que entra na casa por um arquivo e o que se grava nela (data/store.js), nos cantos: o registro pela metade, o bloco e a folha com o mesmo id, a
// marca velha do Agora, o número fora da faixa. Uma casa inventada (Ana e Beto), com o relógio parado.
import { after, before, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { MAX_TEXT, Store, normalize } from "../rootfs/app/data/store.js";
import { home } from "./fixtures/home.mjs";
import { fakeLog, stashes, tmpDir } from "./_helpers.mjs";

const NOW = new Date(2026, 11, 20, 10, 0).getTime();
const HOUR = 3600000;
const DAY = 24 * HOUR;
before(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
after(() => mock.timers.reset());

/** Um arquivo com um bloco e as folhas pedidas. */
const file = (pages = [], extra = {}) => ({ blocks: [{ id: "mercado0001", name: "Mercado" }], pages, ...extra });
const page = (id, extra = {}) => ({ id, block: "mercado0001", text: "Café", created: NOW - DAY, updated: NOW - DAY, ...extra });
const refuses = (fn) => {
  try {
    fn();
  } catch (err) {
    return [err.code, err.message];
  }
  return null;
};
const opens = (data = home(NOW)) => {
  const store = new Store(tmpDir("memoria-canto-"), fakeLog());
  store.replaceAll(data, "teste");
  return store;
};

describe("um arquivo importado", () => {
  it("sem os blocos ou sem as folhas não é um backup, e nada é trocado", () => {
    for (const raw of [null, "texto", {}, { pages: [] }, { blocks: [] }, { blocks: {}, pages: [] }, { blocks: [], pages: {} }]) assert.deepEqual(refuses(() => normalize(raw)), ["invalid_format", "Esse arquivo não parece um backup do MemorIA."], JSON.stringify(raw));
  });

  it("a folha vazia no arquivo, ou de um bloco que não veio, fica de fora; as outras entram", () => {
    const data = normalize(file([null, 7, "texto", page("outra000001", { block: "sumiu000001" }), page("feira000001")]));
    assert.deepEqual(data.pages.map((p) => p.id), ["feira000001"]);
  });

  it("duas folhas com o mesmo id, ou com um id que não serve, entram todas, cada uma com o seu", () => {
    const data = normalize(file([page("feira000001", { text: "primeira" }), page("feira000001", { text: "segunda" }), page("a b", { text: "terceira" }), page(123456789, { text: "quarta" })]));
    assert.deepEqual(data.pages.map((p) => p.text), ["primeira", "segunda", "terceira", "quarta"]);
    assert.equal(data.pages[0].id, "feira000001");
    const ids = data.pages.map((p) => p.id);
    assert.equal(new Set(ids).size, 4);
    for (const id of ids) assert.match(id, /^[a-z0-9]{6,32}$/);
  });

  it("a hora escrita como texto não vale: a folha fica com a de agora, em número", () => {
    const data = normalize(file([page("feira000001", { created: "1700000000000", updated: "1700000000000" })]));
    assert.deepEqual([data.pages[0].created, data.pages[0].updated], [NOW, NOW]);
  });

  it("só fica arquivado o bloco com a hora em que foi arquivado (ou com a marca de um arquivo antigo)", () => {
    const archived = (v) => normalize({ blocks: [{ id: "mercado0001", name: "Mercado", archived: v }], pages: [] }).blocks[0].archived;
    for (const no of [-5, 0, "1700000000000", "sim", false, null]) assert.equal(archived(no), undefined, String(no));
    assert.equal(archived(NOW - DAY), NOW - DAY);
    assert.equal(archived(true), NOW);
  });

  it("as opções vazias ou com um valor que não serve ficam como as de início", () => {
    for (const app of [null, "texto", {}, { fotos_ia: "ontem", fotos_ate: -5 }, { fotos_ia: "5", fotos_ate: 0 }]) assert.deepEqual(normalize(file([], { app })).app, {}, JSON.stringify(app));
    assert.deepEqual(normalize(file([], { app: { fotos_ia: NOW, fotos_ate: NOW - DAY } })).app, { fotos_ia: NOW, fotos_ate: NOW - DAY });
  });

  it("as marcas do Agora: a pela metade sai, e a de mais de 3 dias também", () => {
    const at = (ms) => {
      const d = new Date(ms);
      const two = (n) => String(n).padStart(2, "0");
      return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}T${two(d.getHours())}:${two(d.getMinutes())}`;
    };
    const lines = ["Café"];
    const pages = ["nula00000001", "semhora00001", "semlista0001", "recente00001", "velha0000001"].map((id) => page(id));
    const marks = { nula00000001: null, semhora00001: { at: "2026-12-20", lines }, semlista0001: { at: at(NOW), lines: "Café" }, recente00001: { at: at(NOW - 3 * DAY + HOUR), lines }, velha0000001: { at: at(NOW - 3 * DAY - HOUR), lines } };
    assert.deepEqual(normalize(file(pages, { marks })).marks, { recente00001: { at: "2026-12-17T11:00", lines } });
  });
});

describe("abrir de novo", () => {
  it("a casa que já está como deve não é gravada outra vez; a com uma cor de antes é, uma vez", () => {
    const dir = tmpDir("memoria-abre-");
    const data = { ...normalize(home(NOW)), blocks: [{ id: "semcor00001", name: "Sem cor", periods: [], times: [], created: NOW, updated: NOW }, ...normalize(home(NOW)).blocks] };
    stashes(dir, "dados", data);
    const first = new Store(dir, fakeLog());
    assert.equal(first.timer || null, null, "nada a gravar");
    assert.equal("color" in first.block("semcor00001"), false);
    data.blocks[1].color = "framboesa";
    stashes(dir, "dados", data);
    const second = new Store(dir, fakeLog());
    assert.equal(second.data.blocks[1].color, "rosa");
    assert.ok(second.timer, "a cor nova vai para o banco");
    second.flush();
    assert.equal(new Store(dir, fakeLog()).timer || null, null);
  });

  it("uma versão sem as folhas ou sem os blocos não serve para abrir a casa", () => {
    const store = opens();
    assert.deepEqual([null, { blocks: [] }, { pages: [] }, { blocks: [], pages: [] }].map((d) => store._serve(d)), [false, false, false, true]);
  });
});

describe("gravar", () => {
  it("a ordem de uma categoria só muda com um número inteiro", () => {
    const store = opens();
    const { id, order } = store.data.categories[1];
    assert.equal(store.saveCategory({ id, order: "primeira" }).order, order);
    assert.equal(store.saveCategory({ id, order: 7 }).order, 7);
  });

  it("um pedido de opções vazio não muda nada", () => {
    const store = opens();
    const was = structuredClone([store.data.periods, store.data.app]);
    for (const none of [{}, { periods: null, app: null }, { periods: "06:00", app: "texto" }]) store.saveSettings(none);
    assert.deepEqual([store.data.periods, store.data.app], was);
  });

  it("o Parar sozinha depois de: só de 1 a 24 horas, e o de início não fica guardado", () => {
    const store = opens();
    const hours = (gravar_horas) => store.saveSettings({ app: { gravar_horas } }).app.gravar_horas;
    assert.deepEqual([99, 0, "3", 2, 1, 24].map(hours), [undefined, undefined, undefined, undefined, 1, 24]);
  });

  it("o que os dois escreveram se junta até o tamanho de uma folha; uma letra a mais é um conflito", () => {
    for (const [extra, result] of [[0, null], [1, ["conflict", "Esta folha mudou em outro aparelho"]]]) {
      const store = opens();
      const before = `começo\n${"a".repeat(MAX_TEXT - 30)}\nfim`;
      const p = store.savePage({ block: "mercado0001", text: before });
      const base = p.updated;
      store.savePage({ id: p.id, text: `${before} do Beto` });
      const room = MAX_TEXT - `${before} do Beto`.length;
      const ana = `${"A".repeat(room + extra)}${before}`.replace(/^(A*)começo/, "começo$1");
      assert.deepEqual(refuses(() => store.savePage({ id: p.id, text: ana, antes: before, base })), result);
      assert.equal(store.page(p.id).text.length, extra ? MAX_TEXT - room : MAX_TEXT);
    }
  });

  it("textos importados sem data entram com a hora de agora, na ordem do arquivo; uma data que ainda não chegou não vale", () => {
    const store = opens();
    const text = ["# Diário", "", "## Folha 1 · 10/12/2026 08:00", "", "de antes", "", "---", "", "## Folha 2 · 10/12/2030 08:00", "", "do futuro"].join("\n");
    const [diary, loose] = store.bringTexts([{ nome: "diario.md", texto: text }, { nome: "ideias.md", texto: "# Ideias\n\n## Praia\n\n## Serra" }]);
    assert.equal(diary.pages[0].created, new Date(2026, 11, 10, 8).getTime());
    for (const p of [diary.pages[1], ...loose.pages]) assert.ok(p.created > NOW - 1000 && p.created <= NOW, `${p.text}: ${p.created - NOW}`);
    assert.deepEqual(loose.pages.map((p) => p.text), ["Praia", "Serra"]);
    assert.ok(loose.pages[0].created < loose.pages[1].created);
  });
});
