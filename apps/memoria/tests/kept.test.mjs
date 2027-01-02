// Os Apagados dos últimos 30 dias, as Versões desta folha e o Criar backup sozinho. Uma casa inventada (Ana e Beto).
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { DELETED_ONES, SHEETS, Stored } from "../rootfs/app/data/kept.js";
import { Store } from "../rootfs/app/data/store.js";
import { appDatabase, untouched } from "../rootfs/app/data/tables.js";
import { Backups } from "../rootfs/app/data/data.js";
import { home } from "./fixtures/home.mjs";
import { fakeLog, kept, tmpDir } from "./_helpers.mjs";
import { until, close, enable } from "./_server.mjs";

after(close);
const HOUR = 3600000;
const DAY = 24 * HOUR;
const T0 = new Date(2026, 11, 25, 9, 0).getTime();

/** A casa inventada num Store, com o relógio dos guardados na mão. */
function opens(dir = tmpDir(), data = home(Date.now())) {
  if (data) fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify(data));
  const log = fakeLog();
  const store = new Store(dir, log);
  const time = { anda: 0 };
  store.guardados.agora = () => Date.now() + time.anda;
  return { dir, log, store, hora: time, lista: () => store.guardados.lista(store.data) };
}
const says = (fn) => {
  try {
    fn();
  } catch (err) {
    return [err.code, err.message];
  }
  return null;
};

describe("Apagados", () => {
  it("a folha e o bloco voltam como estavam, com os horários e o que estava marcado, também depois de reabrir o app", () => {
    const { dir, store, lista: itemList } = opens();
    const block = store.saveBlock({ name: "Festa da Ana", color: "rosa", periods: ["noite"] });
    const sheet = store.savePage({ block: block.id, text: "☐ Bolo [da padaria](https://exemplo.com.br)\n☐ Velas", times: ["18:00"], dur: 60 });
    const another = store.savePage({ block: block.id, text: "Convidados" });
    store.saveMarks(sheet.id, "2026-12-25T18:00", ["Velas"]);
    const before = structuredClone([block, sheet, another]);
    store.deletePage(sheet.id);
    store.deleteBlock(block.id);
    assert.deepEqual(itemList().map(({ em: at, ...x }) => x), [
      { id: block.id, tipo: "bloco", nome: "Festa da Ana", bloco: "Festa da Ana", folhas: 1 },
      { id: sheet.id, tipo: "folha", nome: "☐ Bolo da padaria", bloco: "Festa da Ana", folhas: 1 },
    ]);
    store.flush();
    const s2 = opens(dir, null).store;
    assert.deepEqual(says(() => s2.restaurar(sheet.id)), ["invalid_format", "O bloco “Festa da Ana” também foi apagado. Traga o bloco de volta antes."]);
    assert.deepEqual(s2.restaurar(block.id), { block: before[0], pages: [before[2]], marks: {} });
    const back = s2.restaurar(sheet.id);
    assert.deepEqual([back.block.id, back.pages, back.marks], [block.id, [before[1]], { [sheet.id]: { at: "2026-12-25T18:00", lines: ["Velas"] } }]);
    assert.deepEqual(s2.data.marks[sheet.id].lines, ["Velas"]);
    assert.deepEqual(s2.guardados.lista(s2.data), []);
    assert.match(says(() => s2.restaurar(sheet.id))[1], /^Não dá mais para trazer de volta\. /);
    s2.flush();
    assert.deepEqual(s2.guardados.itens, [], "o que voltou sai do arquivo");
  });

  it("a folha em branco não entra; a de um bloco que saiu de vez traz o bloco; 30 dias depois, nada", () => {
    const { store, hora: time, lista: itemList } = opens();
    const block = store.saveBlock({ name: "Viagem", color: "azul", category: store.saveCategory({ name: "Passeios" }).id });
    const white = store.savePage({ block: block.id, text: " " });
    const schedule = store.savePage({ block: block.id, text: "", times: ["07:00"] });
    const packing = store.savePage({ block: block.id, text: "Mala" });
    store.deletePage(white.id);
    store.deletePage(schedule.id);
    assert.deepEqual(itemList().map((x) => x.nome), ["Folha em branco"], "sem texto, mas com o horário");
    store.deleteBlock(block.id);
    assert.equal(store.deletePage("naoexiste1"), false);
    time.anda = 10 * DAY;
    store.guardados.itens = store.guardados.itens.filter((x) => x.tipo === "folha"); // o bloco saiu da lista (o limite dela)
    store.data.categories = [];
    const back = store.restaurar(schedule.id);
    assert.deepEqual([back.block.name, back.block.color, back.block.id, "category" in back.block, back.pages[0].times], ["Viagem", "azul", block.id, false, ["07:00"]]);
    assert.equal(store.page(packing.id), undefined);
    store.deletePage(schedule.id);
    time.anda = 41 * DAY;
    assert.deepEqual(itemList(), []);
    store.flush();
    store.flush();
    assert.equal(store.banco.ler(DELETED_ONES).itens.length, 0);
  });

  it("o bloco apagado que volta por uma versão mais antiga deixa nos Apagados as folhas que ela não tinha, e cada uma volta para ele", () => {
    const { store, lista: itemList } = opens();
    const block = store.saveBlock({ name: "Receitas" });
    const old = store.savePage({ block: block.id, text: "Pão" });
    const version = structuredClone(store.data);
    const later = store.savePage({ block: block.id, text: "Bolo", times: ["16:00"] });
    store.savePage({ block: block.id, text: " " });
    store.deleteBlock(block.id);
    store.flush();
    store.replaceAll(version, "antes-de-restaurar");
    store.flush();
    assert.ok(store.block(block.id) && store.page(old.id) && !store.page(later.id));
    assert.deepEqual(itemList().map((x) => [x.tipo, x.nome, x.bloco]), [["folha", "Bolo", "Receitas"]]);
    const back = store.restaurar(later.id);
    assert.deepEqual([back.pages[0].text, back.pages[0].times, store.page(later.id).block], ["Bolo", ["16:00"], block.id]);
    store.flush();
    assert.deepEqual([itemList(), store.guardados.itens], [[], []]);
  });

  it("o bloco que voltou por uma versão mais antiga e foi apagado de novo: a folha que ela não tinha continua nos Apagados", () => {
    for (const another of [true, false]) {
      const { store, lista: itemList } = opens();
      const block = store.saveBlock({ name: "Receitas" });
      store.savePage({ block: block.id, text: "Pão" });
      const version = structuredClone(store.data);
      const later = store.savePage({ block: block.id, text: "Bolo" });
      if (another) store.deletePage(store.savePage({ block: store.data.blocks[0].id, text: "Recado" }).id);
      store.deleteBlock(block.id);
      store.replaceAll(version, "antes-de-restaurar");
      store.deleteBlock(block.id);
      assert.deepEqual(itemList().map((x) => [x.tipo, x.nome]), [["bloco", "Receitas"], ["folha", "Bolo"], ...(another ? [["folha", "Recado"]] : [])]);
      store.restaurar(block.id);
      assert.equal(store.restaurar(later.id).pages[0].text, "Bolo");
      assert.deepEqual(store.data.pages.filter((p) => p.block === block.id).map((p) => p.text), ["Pão", "Bolo"]);
    }
  });

  it("uma casa cheia: a folha e o bloco apagados voltam", () => {
    const { store } = opens();
    const block = store.saveBlock({ name: "Festa" });
    const sheet = store.savePage({ block: block.id, text: "Bolo" });
    store.deletePage(sheet.id);
    const manyList = Array.from({ length: 20000 - store.data.pages.length }, (_, i) => ({ id: `cheia${i}`, block: block.id, text: "x", times: [], created: 1, updated: 1 }));
    store.data.pages.push(...manyList);
    assert.equal(store.restaurar(sheet.id).pages[0].text, "Bolo");
    store.data.pages = store.data.pages.filter((p) => !p.id.startsWith("cheia"));
    store.deleteBlock(block.id);
    while (store.data.blocks.length < 200) store.saveBlock({ name: "Cheio" });
    assert.equal(store.restaurar(block.id).block.name, "Festa");
  });

  it("importar e restaurar não mexem na lista; o Começar do zero a esvazia", () => {
    const { store, lista: itemList } = opens();
    const id = store.data.pages[0].id;
    store.deletePage(id);
    store.replaceAll({ ...store.data, pages: [] }, "antes-de-importar");
    assert.equal(itemList().length, 1);
    store.erase();
    assert.deepEqual([itemList(), store.guardados.folhas.size, store.guardados.sujos.size], [[], 0, 0]);
  });

  it("a lista guarda todos os do prazo da casa, quantos forem e do tamanho que forem; o mais novo vem primeiro", () => {
    const g = new Stored(appDatabase(tmpDir(), fakeLog()), fakeLog(), { agora: () => T0 });
    const block = { id: "b00001", name: "Mercado" };
    const deletes = (id, text) => g.didDelete("folha", block, [{ id, text }]);
    for (let i = 0; i < 1000; i++) deletes(`p${i}`, "x");
    assert.deepEqual([g.itens.length, g.itens[0].folhas[0].id], [1000, "p999"]);
    g.options = () => ({ apagados_dias: 90 });
    g.agora = () => T0 + 60 * DAY;
    assert.equal(g.fora({ blocks: [], pages: [] }).length, 1000, "com 90 dias, os de dois meses atrás ficam");
    g.options = () => ({ apagados_dias: 0 });
    g.agora = () => T0 + 9000 * DAY;
    assert.equal(g.fora({ blocks: [], pages: [] }).length, 1000, "com o Sempre, nenhum sai");
    g.options = () => ({});
    assert.equal(g.fora({ blocks: [], pages: [] }).length, 0);
    g.agora = () => T0;
    deletes("grande", "x".repeat(6e6));
    assert.deepEqual([g.itens.length, g.itens[0].folhas[0].id], [1001, "grande"]);
    g.didDelete("folha", undefined, [{ id: "p1", text: "x" }]);
    assert.equal(g.itens.length, 1001, "sem o bloco, não entra");
  });

  it("um arquivo que não abre ou com itens estranhos recomeça só no que está ruim; não gravar vai para o log", () => {
    const dir = tmpDir();
    fs.writeFileSync(path.join(dir, `${DELETED_ONES}.json`), "{não é json");
    fs.writeFileSync(path.join(dir, `${SHEETS}.json`), JSON.stringify({ folhas: { p1: [{ em: 5, text: "boa" }, { em: "x" }], p2: "nada", p3: [null] } }));
    const log = fakeLog();
    const bank = appDatabase(dir, log);
    const g = new Stored(bank, log);
    assert.match(JSON.stringify(log.lines), /o apagados\.json não abriu .* em antes-do-sqlite/);
    assert.deepEqual([g.itens, [...g.folhas]], [[], [["p1", [{ em: 5, text: "boa" }]]]]);
    bank.gravar(DELETED_ONES, { itens: [null, { em: 1 }, { em: 1, tipo: "folha", bloco: { id: "b" }, folhas: [] }] });
    bank.gravar(SHEETS, { folhas: 3 });
    const g2 = new Stored(bank, log);
    assert.deepEqual([g2.itens, g2.folhas.size], [[], 0]);
    g2.zerar();
    assert.equal(g2.sujos.size, 0, "nada a apagar");
    const { gravar: write } = bank;
    bank.gravar = () => {
      throw new Error("ENOSPC");
    };
    g2.didDelete("folha", { id: "b1", name: "Mercado" }, [{ id: "p1", text: "Pão" }]);
    g2.willChange({ id: "p1", text: "Pão", updated: 1 }, true);
    g2.gravar();
    assert.match(JSON.stringify(log.lines.at(-1)), /Não consegui gravar/);
    assert.equal(g2.sujos.size, 2, "fica para a próxima");
    bank.gravar = write;
    g2.gravar();
    assert.deepEqual([g2.sujos.size, bank.ler(DELETED_ONES).itens.map((x) => x.id), Object.keys(bank.ler(SHEETS).folhas)], [0, ["p1"], ["p1"]]);
  });

  it("o que o cartão não deixou ler ao abrir nunca é gravado por cima: junta antes; e o banco refeito recebe o que está na memória", () => {
    const dir = tmpDir();
    const before = new Stored(appDatabase(dir, fakeLog()), fakeLog());
    const deletes = (g, id) => g.didDelete("folha", { id: "b1", name: "Mercado" }, [{ id, text: `Folha ${id}` }]);
    deletes(before, "velha1");
    before.willChange({ id: "velha1", text: "Antes", updated: 1 }, true);
    before.gravar();
    const log = fakeLog();
    const bank = appDatabase(dir, log);
    const { ler: read } = bank;
    bank.ler = () => {
      throw Object.assign(new Error("EIO: de mentira"), { code: "EIO" });
    };
    const g = new Stored(bank, log);
    assert.equal(log.of("warn").filter((m) => /Não consegui ler .*Tento de novo antes de gravar/.test(m)).length, 2);
    deletes(g, "nova1");
    g.gravar();
    assert.deepEqual([g.sujos.size, g.faltaLer.size], [1, 2]);
    assert.deepEqual(kept(dir, DELETED_ONES).itens.map((x) => x.id), ["velha1"], "nada por cima");
    bank.ler = read;
    g.gravar();
    assert.deepEqual(kept(dir, DELETED_ONES).itens.map((x) => x.id), ["nova1", "velha1"]);
    assert.deepEqual([[...g.faltaLer], kept(dir, SHEETS).folhas], [[SHEETS], { velha1: [{ em: 1, text: "Antes" }] }]);
    bank.gravar(DELETED_ONES, {});
    bank.dailyBackup();
    fs.writeFileSync(bank.arquivo, "não é um banco");
    bank.repor("dados", { blocks: [], pages: [] });
    assert.deepEqual([kept(dir, DELETED_ONES).itens.length, g.faltaLer.size, g.folhas.size], [2, 0, 1]);
    // o Começar do zero vale também para o que não se leu
    bank.ler = () => {
      throw new Error("EIO");
    };
    const z = new Stored(bank, log);
    z.zerar();
    z.gravar();
    bank.ler = read;
    assert.deepEqual([kept(dir, DELETED_ONES).itens, kept(dir, SHEETS).folhas], [[], {}]);
  });
});

describe("Versões desta folha", () => {
  it("o texto de antes fica guardado quando a folha muda depois de uma hora parada; voltar guarda o de agora", () => {
    const { store, hora: time } = opens();
    const p = store.savePage({ block: store.data.blocks[0].id, text: "Bolo\nFarinha\nOvos\nFermento" });
    const change = (text, waits) => {
      time.anda += waits;
      store.savePage({ id: p.id, text }).updated = Date.now() + time.anda;
    };
    change("Bolo\nFarinha\nOvos\nFermento\nCanela", 10 * 60000);
    assert.deepEqual(store.versoesDaFolha(p.id), [], "ninguém parou de escrever");
    store.savePage({ id: p.id, times: ["08:00"] });
    change("Bolo", 2 * HOUR);
    change("Bolo\nFarinha", 60000);
    const [v, ...more] = store.versoesDaFolha(p.id);
    assert.deepEqual([v.text, more], ["Bolo\nFarinha\nOvos\nFermento\nCanela", []]);
    const back = store.voltarFolha(p.id, v.em);
    assert.deepEqual([back.text, back.times], ["Bolo\nFarinha\nOvos\nFermento\nCanela", ["08:00"]], "só o texto");
    assert.deepEqual(store.versoesDaFolha(p.id).map((x) => x.text), ["Bolo\nFarinha"], "o de agora ficou guardado, e a igual à folha não aparece");
    assert.equal(says(() => store.voltarFolha(p.id, 123))[0], "not_found");
    assert.equal(says(() => store.versoesDaFolha("naoexiste1"))[0], "gone");
  });

  it("ficam todas, a repetida uma vez só; a folha em branco não vira versão", () => {
    let t = T0;
    const g = new Stored(appDatabase(tmpDir(), fakeLog()), fakeLog(), { agora: () => t });
    const page = { id: "p1", text: "0", updated: T0 };
    for (let i = 1; i <= 7; i++) {
      t += 2 * HOUR;
      g.willChange(page);
      Object.assign(page, { text: String(i), updated: t });
    }
    assert.deepEqual(g.versoes(page).map((v) => v.text), ["6", "5", "4", "3", "2", "1", "0"]);
    Object.assign(page, { text: "4", updated: t + 1 });
    g.willChange(page, true);
    assert.deepEqual(g.versoes({ id: "p1", text: "agora" }).map((v) => v.text), ["4", "6", "5", "3", "2", "1", "0"]);
    g.willChange({ id: "p2", text: " \n", updated: 1 }, true);
    assert.equal(g.folhas.has("p2"), false);
  });

  it("as compridas também ficam; as de uma folha que não existe mais saem 30 dias depois de ela sumir, e não pela idade do texto", () => {
    const bank = appDatabase(tmpDir(), fakeLog());
    let g = new Stored(bank, fakeLog(), { agora: () => T0 });
    const halfHour = "x".repeat(3e6);
    g.willChange({ id: "p1", text: halfHour, updated: 1000 }, true);
    g.willChange({ id: "p2", text: "pequena", updated: 500 }, true);
    g.willChange({ id: "p1", text: `${halfHour}y`, updated: 2000 }, true);
    assert.deepEqual([...g.folhas].map(([id, l]) => [id, l.map((v) => v.em)]), [["p1", [2000, 1000]], ["p2", [500]]]);
    g.willChange({ id: "p3", text: "de ontem", updated: T0 - DAY }, true);
    g.limpa({ blocks: [], pages: [{ id: "p1" }] });
    assert.deepEqual([...g.folhas.keys()], ["p1", "p2", "p3"], "o texto é antigo, mas a folha sumiu hoje (um Restaurar errado, que ainda se desfaz)");
    g.gravar();
    g = new Stored(bank, fakeLog(), { agora: () => T0 + 30 * DAY }); // e o app reinicia no meio
    g.limpa({ blocks: [], pages: [{ id: "p3" }] });
    assert.deepEqual([...g.folhas.keys()], ["p1", "p3"], "a p2 fez 30 dias; a p1 sumiu agora; a p3 voltou");
    g.agora = () => T0 + 60 * DAY;
    g.limpa({ blocks: [], pages: [] });
    assert.deepEqual([[...g.folhas.keys()], [...g.sumiram.keys()]], [["p3"], ["p3"]]);
    // a que saiu pelos Apagados conta do dia em que foi apagada
    g.didDelete("folha", { id: "b1", name: "Casa" }, [{ id: "p4", text: "receita", times: [] }]);
    g.willChange({ id: "p4", text: "receita de antes", updated: 900 }, true);
    g.limpa({ blocks: [], pages: [] });
    g.agora = () => T0 + 91 * DAY;
    g.limpa({ blocks: [], pages: [] });
    assert.deepEqual([g.itens.length, g.folhas.size], [0, 0]);
  });
});

describe("no servidor", () => {
  it("apagar, trazer de volta e voltar a folha aparecem na tela dos outros", async () => {
    const data = home(Date.now());
    const s = await enable(data);
    const [ana, beto] = [await s.tela("u-ana"), await s.tela("u-beto")];
    await beto("bootstrap"); // a tela abre: o servidor já sabe quem é quem
    const p = data.pages[0];
    await ana("page/delete", { page_id: p.id });
    const [x] = await beto("apagados/list");
    assert.deepEqual([x.id, x.tipo, x.bloco], [p.id, "folha", data.blocks.find((b) => b.id === p.block).name]);
    const back = await beto("apagados/voltar", { item_id: p.id });
    assert.equal(back.pages[0].text, p.text);
    const notice = await until(() => ana.avisos.find((e) => e.kind === "block_restored"));
    assert.deepEqual([notice.block.id, notice.pages.map((y) => y.id)], [p.block, [p.id]]);
    assert.deepEqual(await beto("apagados/list"), []);
    await assert.rejects(beto("apagados/voltar", { item_id: p.id }), /Não dá mais para trazer de volta/);
    // a folha escrita ontem muda hoje: a versão de ontem volta
    const stale = data.pages.find((y) => y.text.trim() && Date.now() - y.updated > HOUR);
    await ana("page/save", { page: { id: stale.id, text: "Sobrou só isto" } });
    const [v] = await ana("page/versoes", { page_id: stale.id });
    assert.equal(v.text, stale.text);
    const src = await beto("page/voltar", { page_id: stale.id, em: v.em });
    assert.equal(src.text, stale.text);
    await until(() => ana.avisos.some((e) => e.kind === "page" && e.page.id === stale.id && e.page.text === stale.text && e.quem === "Beto"));
    await assert.rejects(ana("page/voltar", { page_id: stale.id, em: 1 }), { code: "not_found" });
  });

  it("1.129.0, Criar backup sozinho: ligado de início; desligado, nada; ao ligar, um backup; ao abrir, outro quando o último fez 7 dias", async () => {
    const s = await enable({ ...home(Date.now()), app: { backup_auto: false } }, { env: { MEMORIA_BACKUP_MS: "20" } });
    const ana = await s.tela("u-ana");
    const zips = () => (fs.existsSync(s.share) ? fs.readdirSync(s.share).filter((f) => f.endsWith(".zip")) : []);
    assert.equal((await ana("settings/save", { app: { backup_auto: false } })).app.backup_auto, false);
    await new Promise((r) => setTimeout(r, 60));
    assert.equal(zips().length, 0, "desligado: nem ao abrir, nem ao gravar");
    assert.equal((await ana("settings/save", { app: { backup_auto: null } })).app.backup_auto, undefined, "ligado: nada guardado");
    await until(() => zips().length === 1);
    await ana("settings/save", { app: { backup_auto: null } });
    assert.equal(zips().length, 1, "o último é de agora");
    await until(() => !("backup_auto" in kept(s.dir).app));
    const stale = (Date.now() - 7 * DAY - 60000) / 1000;
    fs.utimesSync(path.join(s.share, zips()[0]), stale, stale);
    await s.para();
    await enable(null, { dir: s.dir, env: { MEMORIA_BACKUP_MS: "20" } });
    await until(() => zips().length === 2);
  });

  it("1.129.2, Criar backup sozinho: com menos de 2 GB livres, espera e a lista diz; o botão cria", async () => {
    const s = await enable(home(Date.now()), { env: { MEMORIA_BACKUP_MS: "20", MEMORIA_LIVRE: "1999999999" } });
    const ana = await s.tela("u-ana");
    const zips = () => (fs.existsSync(s.share) ? fs.readdirSync(s.share).filter((f) => f.endsWith(".zip")) : []);
    await ana("settings/save", { app: { backup_auto: null } });
    await new Promise((r) => setTimeout(r, 60));
    assert.equal(zips().length, 0, "nem ao abrir, nem ao ligar");
    assert.equal((await ana("backups/list")).sem_espaco, true);
    await ana("backups/create");
    assert.equal(zips().length, 1);
  });
});

describe("a pasta share", () => {
  it("falta um backup sem nenhum ou com o último de mais de 7 dias; sem a pasta, não falta nada a fazer", async () => {
    const dir = path.join(tmpDir(), "memoria");
    const b = new Backups({ dir });
    assert.equal(b.falta(), true);
    await b.create(home(Date.now()), "1.0.0");
    assert.equal(b.falta(), false);
    assert.equal(b.falta(Date.now() + 8 * DAY), true);
    fs.writeFileSync(path.join(dir, "arquivo"), "");
    assert.equal(new Backups({ dir: path.join(dir, "arquivo") }).falta(), false);
  });

  it("1.129.2: menos de 2 GB livres é pouco espaço; sem resposta do sistema, vale que há", () => {
    const dir = path.join(tmpDir(), "memoria");
    const with_ = (free) => new Backups({ dir, livre: free });
    assert.equal(with_(() => 2e9 - 1).noSpace(), true);
    assert.equal(with_(() => 2e9 - 1).list().sem_espaco, true);
    assert.equal(with_(() => 2e9).noSpace(), false);
    assert.equal("sem_espaco" in with_(() => 2e9).list(), false);
    assert.equal(with_(() => { throw new Error("ENOSYS"); }).noSpace(), false);
    assert.equal(new Backups({ dir: path.join(dir, "nao-existe") }).noSpace(), false);
    new Backups({ dir }).list();
    assert.equal(typeof new Backups({ dir }).livre(dir), "number", "o espaço livre de verdade");
  });

  it("um backup de antes, restaurado, não muda o Criar backup sozinho", () => {
    const { store } = opens();
    const restores = (app) => {
      store.replaceAll({ ...home(Date.now()), app }, "antes-de-restaurar");
      return store.data.app.backup_auto;
    };
    assert.equal(restores({ backup_auto: false }), undefined, "ligado aqui: fica ligado");
    store.saveSettings({ app: { backup_auto: false } });
    assert.equal(restores({}), false, "desligado aqui: fica desligado");
    store.saveSettings({ app: { backup_auto: true } });
    assert.equal(store.data.app.backup_auto, undefined, "guarda só o desligado");
  });

  it("1.129.0: a casa vazia e a que só tem os blocos de exemplo, sem ninguém ter mexido, não viram backup", () => {
    const newOne = opens(tmpDir(), null).store; // sem arquivo nenhum: o app começa com os dois blocos de exemplo
    assert.equal(newOne.data.blocks.length, 2);
    assert.equal(untouched(newOne.data), true);
    const [b] = newOne.data.blocks;
    newOne.savePage({ block: b.id, text: "Feira" });
    assert.equal(untouched(newOne.data), false);
    assert.equal(untouched({ blocks: [], pages: [] }), true);
    assert.equal(untouched(home(Date.now())), false);
  });
});
