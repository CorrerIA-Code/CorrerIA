// A chave Só eu vejo do bloco. O filtro (private.js), o armazém, e o servidor de verdade com duas telas (a Ana é u-ana, o Beto é u-beto): o que cada
// um recebe, o que é recusado e o que sai por fora. Uma casa inventada.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { noticeFor, withOthers, fromOutside, concealed, historyFor, hiddenItems, photoConcealed, seenItems } from "../rootfs/app/services/private.js";
import { History } from "../rootfs/app/data/history.js";
import { callTool } from "../rootfs/app/ai/tools.js";
import { itemKey } from "../rootfs/app/services/chart-data.js";
import { normalize, Store } from "../rootfs/app/data/store.js";
import { readZip } from "../rootfs/app/shared/zip.js";
import { home } from "./fixtures/home.mjs";
import { fakeLog, tmpDir } from "./_helpers.mjs";
import { until, close, enable } from "./_server.mjs";

after(close);
const [IDEAS, VACATION, GROCERY, ITEM_LIST] = ["ideias00001", "pg000000005", "mercado0001", "pg000000001"];

/** A casa inventada com o bloco Ideias soltas só da Ana. */
function withJournal(so = "u-ana") {
  const data = home(Date.now());
  Object.assign(data.blocks.find((b) => b.id === IDEAS), { so, owner: "Ana" });
  const at = `${new Date(Date.now() - 36e5).toISOString().slice(0, 10)}T07:00`;
  return { ...data, marks: { [VACATION]: { at, lines: ["Praia"] }, [ITEM_LIST]: { at, lines: ["Café"] } } };
}
function storageBox(data = withJournal()) {
  const s = new Store(tmpDir("memoria-so-"), fakeLog());
  s.replaceAll(data, "teste");
  return s;
}

describe("o que cada login vê", () => {
  it("o dono vê tudo; os outros e quem não é ninguém ficam sem o bloco, as folhas e as marcas dele", () => {
    const d = normalize(withJournal());
    assert.equal(seenItems(d, "u-ana"), d, "sem nada a esconder, os próprios dados");
    for (const uid of ["u-beto", "", undefined]) {
      const v = seenItems(d, uid);
      assert.deepEqual([v.blocks.some((b) => b.id === IDEAS), v.pages.some((p) => p.block === IDEAS), VACATION in v.marks, v.blocks.length, v.pages.length], [false, false, false, 3, 4]);
      assert.equal(v.categories, d.categories);
    }
    assert.deepEqual([...hiddenItems(d, "u-beto")], [IDEAS]);
    assert.deepEqual(seenItems({ blocks: [{ id: "a", so: "u-x" }], pages: [] }).marks, {}, "sem marcas no arquivo");
  });

  it("a folha, o bloco e o apagado com aquele id", () => {
    const s = storageBox();
    for (const id of [IDEAS, VACATION]) assert.deepEqual([concealed(s, id, "u-beto"), concealed(s, id, "u-ana"), concealed(s, id)], [true, false, true]);
    for (const id of [GROCERY, ITEM_LIST, "naoexiste01", "", undefined]) assert.equal(concealed(s, id, "u-beto"), false);
    s.deletePage(VACATION);
    assert.equal(concealed(s, VACATION, "u-beto"), true, "a folha apagada");
    s.deleteBlock(IDEAS);
    assert.deepEqual([IDEAS, VACATION].map((id) => concealed(s, id, "u-beto")), [true, true], "o bloco apagado, e a folha apagada antes dele");
    // apagada antes de a chave ser ligada: vale o bloco de agora
    s.deletePage(ITEM_LIST);
    s.saveBlock({ id: GROCERY, so: "u-ana" });
    assert.deepEqual([concealed(s, ITEM_LIST, "u-beto"), concealed(s, ITEM_LIST, "u-ana")], [true, false]);
    s.deleteBlock(GROCERY);
    assert.deepEqual([concealed(s, ITEM_LIST, "u-beto"), concealed(s, ITEM_LIST, "u-ana")], [true, false], "e, com o bloco também apagado, o de quando ele saiu");
  });

  it("dois blocos apagados, um só da Ana e um de todos, em qualquer ordem: cada folha segue o bloco dela", () => {
    for (const order of [[IDEAS, GROCERY], [GROCERY, IDEAS]]) {
      const s = storageBox();
      s.savePage({ block: IDEAS, text: "Presente do Beto" });
      const of = (block) => [block, ...s.data.pages.filter((p) => p.block === block).map((p) => p.id)];
      const [closed, open] = [of(IDEAS), of(GROCERY)];
      assert.ok(closed.length > 2 && open.length > 2);
      for (const id of order) s.deleteBlock(id);
      for (const uid of ["u-beto", ""]) assert.deepEqual([closed, open].map((ids) => ids.filter((id) => concealed(s, id, uid))), [closed, []]);
      assert.deepEqual([...closed, ...open].filter((id) => concealed(s, id, "u-ana")), []);
    }
  });

  it("os avisos: sai para quem deixou de ver, volta para quem passou a ver, e nada além disso", () => {
    const d = normalize(withJournal());
    const b = d.blocks.find((x) => x.id === IDEAS), p = d.pages.find((x) => x.id === VACATION), m = d.blocks[0];
    const beto = (e, before) => noticeFor(e, d, "u-beto", before);
    const turnedOn = { kind: "block", block: b };
    assert.deepEqual(beto(turnedOn), { kind: "block_deleted", id: IDEAS, pages: [] });
    assert.equal(beto(turnedOn, { so: "u-ana" }), null, "já não via: nem o nome novo chega");
    assert.equal(noticeFor(turnedOn, d, "u-ana", {}), turnedOn);
    assert.equal(beto({ kind: "block_restored", block: b, pages: [p] }), null);
    assert.equal(beto({ kind: "page", page: p }), null);
    assert.deepEqual(beto({ kind: "page", page: p }, { bloco: GROCERY }), { kind: "page_deleted", id: VACATION }, "a folha foi do Mercado para o bloco escondido");
    assert.equal(beto({ kind: "page", page: p }, { bloco: IDEAS }), null);
    assert.equal(beto({ kind: "marks", id: VACATION, marks: null }), null);
    assert.deepEqual(beto({ kind: "category_deleted", id: "x", blocks: [b, m] }).blocks, [m]);
    assert.equal(beto({ kind: "reset", data: d }).data.blocks.length, 3);
    for (const e of [{ kind: "block", block: m }, { kind: "block_restored", block: m, pages: [] }, { kind: "page", page: d.pages[0] }, { kind: "marks", id: ITEM_LIST }, { kind: "settings" }]) assert.equal(beto(e), e);
    // desligou: quem não via recebe o bloco inteiro
    const isOpen = normalize({ ...withJournal(), blocks: withJournal().blocks.map(({ so, ...x }) => x) });
    const back = noticeFor({ kind: "block", block: isOpen.blocks.find((x) => x.id === IDEAS) }, isOpen, "u-beto", { so: "u-ana" });
    assert.deepEqual([back.kind, back.pages.length, Object.keys(back.marks)], ["block_restored", 2, [VACATION]]);
    assert.equal(noticeFor({ kind: "block", block: m }, { blocks: [m], pages: [d.pages[0]] }, "u-beto", { so: "u-ana" }).pages.length, 1, "sem marcas no arquivo");
  });

  it("o histórico dos Gráficos sem o bloco escondido", () => {
    const d = normalize(withJournal());
    const hist = { desde: "2026-11-01", edicoes: [["2026-11-02", IDEAS, "Ana", 3], ["2026-11-02", GROCERY, "Ana", 1]], marcas: [["2026-11-02", IDEAS], ["2026-11-02", GROCERY]], checks: { [itemKey(VACATION, "Praia")]: ["2026-11-02"], [itemKey(ITEM_LIST, "Café")]: ["2026-11-02"] } };
    const v = historyFor(hist, d, "u-beto");
    assert.deepEqual([v.edicoes.map((e) => e[1]), v.marcas.map((e) => e[1]), Object.keys(v.checks)], [[GROCERY], [GROCERY], [itemKey(ITEM_LIST, "Café")]]);
    assert.equal(historyFor(hist, d, "u-ana"), hist);
  });
});

describe("o armazém", () => {
  it("a chave liga, desliga e volta do arquivo; o que não é um login é recusado", () => {
    const s = storageBox(home(Date.now()));
    assert.equal(s.saveBlock({ id: IDEAS, so: "u-ana", nb: true, nb_auto: true }).so, "u-ana");
    assert.deepEqual([s.block(IDEAS).nb, s.block(IDEAS).nb_auto], [undefined, undefined], "não vai para o Gemini Notebook");
    s.saveBlock({ id: IDEAS, nb: true });
    assert.equal(s.block(IDEAS).nb, undefined, "nem ligando depois");
    assert.equal(normalize(JSON.parse(JSON.stringify(s.data))).blocks.find((b) => b.id === IDEAS).so, "u-ana");
    assert.throws(() => s.saveBlock({ id: IDEAS, so: "um login" }), /login inválido/);
    s.saveBlock({ id: IDEAS, so: "" });
    assert.equal("so" in s.block(IDEAS), false);
    assert.equal("so" in normalize({ ...home(), blocks: [{ id: IDEAS, name: "X", so: "<b>" }] }).blocks[0], false);
  });

  it("de fora (o CorrerIA, os sensores), o bloco não existe, nem para gravar", () => {
    const s = storageBox(), f = fromOutside(s);
    assert.deepEqual([f.data.blocks.length, f.block(IDEAS), f.page(VACATION), f.block(GROCERY).name, f.page(ITEM_LIST).id], [3, undefined, undefined, "Mercado", ITEM_LIST]);
    for (const fn of [() => f.savePage({ id: VACATION, text: "x" }), () => f.savePage({ block: IDEAS, text: "x" }), () => f.saveBlock({ id: IDEAS, name: "x" }), () => f.saveMarks(VACATION, "07:00", [0]), () => f.saveCardapio(IDEAS, "2026-11-02", {}), () => f.deletePage(VACATION), () => f.deleteBlock(IDEAS)])
      assert.throws(fn, /bloco não existe/);
    assert.equal(f.savePage({ id: ITEM_LIST, text: "Leite" }).text, "Leite");
    assert.equal(s.page(ITEM_LIST).text, "Leite", "grava no armazém de verdade");
    assert.equal(f.saveCategory({ name: "Escola" }).name, "Escola");
    assert.equal(f.dir, s.dir, "o que não é função passa direto");
  });

  it("trocar tudo não apaga o que é só de outra pessoa; o que é de quem trocou segue o arquivo", () => {
    const s = storageBox();
    const file = { ...home(Date.now()), categories: [], blocks: [{ id: "novo0000001", name: "Novo" }], pages: [{ id: "pgnova00001", block: "novo0000001", text: "oi" }] };
    s.saveBlock({ id: IDEAS, category: "catcasa0001" });
    s.replaceAll(file, "teste", "u-beto");
    assert.deepEqual([s.data.blocks.map((b) => b.name), s.data.pages.length, "category" in s.block(IDEAS), VACATION in s.data.marks], [["Novo", "Ideias soltas"], 3, false, true]);
    s.replaceAll(file, "teste", "u-ana");
    assert.deepEqual(s.data.blocks.map((b) => b.name), ["Novo"]);
    const d = normalize(withJournal());
    assert.equal(withOthers(d, d, "u-beto"), d, "o arquivo já tem o bloco: vale o do arquivo");
    const noMarks = withOthers({ ...d, blocks: [], pages: [], marks: undefined }, { ...d, marks: undefined, blocks: d.blocks.map((b) => (b.id === IDEAS ? { ...b, category: "catcasa0001" } : b)) }, "u-beto");
    assert.deepEqual([noMarks.blocks[0].category, noMarks.marks], ["catcasa0001", {}], "a categoria que o arquivo tem fica");
  });
});

describe("o bloco fechado continua fechado", () => {
  /** O arquivo de quando o Ideias soltas ainda era de todos, com o texto daquele dia. */
  const whenOpen = () => {
    const d = withJournal();
    return { ...d, blocks: d.blocks.map(({ so: _, ...b }) => b), pages: d.pages.map((p) => (p.id === VACATION ? { ...p, text: "Viagem de antes" } : p)) };
  };

  it("restaurar um arquivo de antes: o de outra pessoa fica como está agora, com as folhas escritas depois", () => {
    const s = storageBox();
    const later = s.savePage({ block: IDEAS, text: "Só da Ana" });
    s.savePage({ id: ITEM_LIST, block: IDEAS });
    const before = s.data.pages.filter((p) => p.block === IDEAS).map((p) => [p.id, p.text]);
    s.replaceAll(whenOpen(), "teste", "u-beto");
    assert.deepEqual([s.block(IDEAS).so, s.data.pages.filter((p) => p.block === IDEAS).map((p) => [p.id, p.text])], ["u-ana", before]);
    assert.deepEqual([s.page(later.id).text, s.data.pages.filter((p) => p.id === ITEM_LIST).length], ["Só da Ana", 1], "nada perdido nem repetido");
    assert.equal(JSON.stringify(seenItems(s.data, "u-beto")).includes("Viagem de antes"), false);
    // o de quem restaura volta como no arquivo, e fechado
    s.replaceAll(whenOpen(), "teste", "u-ana");
    assert.deepEqual([s.block(IDEAS).so, s.page(VACATION).text], ["u-ana", "Viagem de antes"]);
    // o que já estava nos apagados também
    s.deleteBlock(IDEAS);
    s.replaceAll(whenOpen(), "teste", "u-beto");
    assert.equal(s.block(IDEAS).so, "u-ana");
  });

  it("apagado quando era de todos, trazido de volta e fechado: um arquivo de antes não o abre", () => {
    const s = storageBox(whenOpen());
    s.deleteBlock(IDEAS);
    s.restaurar(IDEAS);
    s.saveBlock({ id: IDEAS, so: "u-ana" });
    s.replaceAll(whenOpen(), "teste", "u-ana");
    assert.equal(s.block(IDEAS).so, "u-ana");
  });

  it("apagado, os números dele continuam só de quem o via, também depois de sair dos apagados", () => {
    const s = storageBox();
    const h = new History(s.banco, fakeLog());
    s.onLeft = (b) => h.didLeave(b);
    s.onText = (page, before, who) => h.wroteOut(page, before, who);
    s.withAuthor("Ana", () => [s.savePage({ id: VACATION, text: "Viagem\n☐ Praia" }), s.savePage({ id: VACATION, text: "Viagem\n☑ Praia" }), s.savePage({ id: ITEM_LIST, text: "Mercado\n☐ Pão" })]);
    h.didMark(IDEAS);
    s.deleteBlock(IDEAS);
    s.guardados.zerar();
    h.gravar();
    const again = new History(s.banco, fakeLog());
    const sees = (uid) => {
      const v = historyFor(again.estado(), s.data, uid);
      assert.deepEqual(Object.keys(v).sort(), ["checks", "desde", "edicoes", "marcas"], "de quem era não vai para a tela");
      return [v.edicoes.map((e) => e[1]).sort(), v.marcas.length, Object.keys(v.checks).some((k) => k.startsWith(VACATION))];
    };
    assert.deepEqual([sees("u-beto"), sees("u-ana")], [[[GROCERY], 0, false], [[IDEAS, GROCERY].sort(), 1, true]]);
    // aberto a todos antes de ser apagado, os números são de todos
    h.didLeave({ id: IDEAS });
    assert.equal(historyFor(h.estado(), s.data, "u-beto").edicoes.length, 2);
  });

  it("o bloco que um arquivo restaurado não tem também sai da casa: os números dele continuam só da Ana, e os que ficam não mudam", () => {
    const s = storageBox();
    const h = new History(s.banco, fakeLog());
    s.onLeft = (b) => h.didLeave(b);
    s.onText = (page, before, who) => h.wroteOut(page, before, who);
    s.withAuthor("Ana", () => [s.savePage({ id: VACATION, text: "Viagem" }), s.savePage({ id: ITEM_LIST, text: "Mercado" })]);
    const whole = s.data;
    s.replaceAll({ ...whole, blocks: whole.blocks.filter((b) => b.id !== IDEAS) }, "teste", "u-ana");
    assert.equal(s.block(IDEAS), undefined);
    const sees = (uid) => historyFor(h.estado(), s.data, uid).edicoes.map((e) => e[1]).sort();
    assert.deepEqual([sees("u-beto"), sees("u-ana")], [[GROCERY], [IDEAS, GROCERY].sort()]);
  });

  it("a foto só em folhas apagadas ou em versões de antes não abre para os outros; a categoria conta só os blocos que se vê", async () => {
    const s = storageBox(), mark = "[Foto ab12cd3h]";
    assert.equal(photoConcealed(s, mark, "u-beto"), false, "em folha nenhuma: acabou de ser enviada");
    s.savePage({ id: VACATION, text: `Praia ${mark}` });
    s.guardados.folhas.set(VACATION, [{ em: Date.now(), text: `Antes ${mark}` }]);
    s.savePage({ id: VACATION, text: "Praia" });
    assert.deepEqual(["u-beto", "", "u-ana"].map((u) => photoConcealed(s, mark, u)), [true, true, false], "só numa versão de antes");
    s.guardados.folhas.set(VACATION, [{ em: Date.now(), text: "Praia e sol" }, { em: 2, text: `Antes ${mark}` }, { em: 1, text: "Viagem" }]);
    assert.deepEqual(["u-beto", "", "u-ana"].map((u) => photoConcealed(s, mark, u)), [true, true, false], "numa só das versões de antes");
    s.savePage({ id: VACATION, text: `Praia ${mark}` });
    s.deletePage(VACATION);
    assert.deepEqual(["u-beto", "u-ana"].map((u) => photoConcealed(s, mark, u)), [true, false], "só numa folha apagada");
    s.savePage({ id: ITEM_LIST, text: `Bolo ${mark}` });
    assert.equal(photoConcealed(s, mark, "u-beto"), false);

    const school = s.saveCategory({ name: "Escola" }).id;
    s.saveBlock({ id: IDEAS, category: school });
    const out = await callTool("editar_categoria", { categoria: "Escola", apagar: true }, { store: fromOutside(s) });
    assert.equal(out.texto, "A categoria Escola ficou inativa (fora da escolha dos blocos novos).");
    assert.equal(s.block(IDEAS).category, school);
  });
});

describe("no servidor", () => {
  it("a Ana liga: some para o Beto na hora, não volta por lugar nenhum, e ao desligar volta inteiro", async () => {
    const c = await enable({ ...home(Date.now()), app: { correria: true, notebook: true } });
    const [ana, beto, nobody] = [await c.tela("u-ana"), await c.tela("u-beto"), await c.tela()];
    const src = (screen, kind) => screen.avisos.filter((e) => e.kind === kind);
    const users = [(await ana("bootstrap")).user, (await nobody("bootstrap")).user];
    assert.deepEqual(users.map((u) => [u.id, u.login]), [["u-ana", true], ["", false]]);
    const wasSaved = await ana("block/save", { block: { id: IDEAS, so: true, owner: "Beto" } });
    assert.deepEqual([wasSaved.so, wasSaved.owner], ["u-ana", "Ana"], "o servidor põe o login de quem ligou e o bloco fica dela");
    await until(() => src(beto, "block_deleted").length && src(nobody, "block_deleted").length && src(ana, "block").length);
    assert.equal(src(beto, "block").length, 0);

    // a tela dos outros
    for (const t of [beto, nobody]) {
      const { data } = await t("bootstrap");
      assert.equal(JSON.stringify(data).includes("férias"), false);
      assert.equal(data.blocks.length, 3);
    }
    assert.equal((await ana("bootstrap")).data.blocks.length, 4);

    // com o id na mão, nada passa
    const no = (kind, rest) => assert.rejects(beto(kind, rest), /não existe mais/, kind);
    await no("page/save", { page: { id: VACATION, text: "oi" } });
    await no("page/save", { page: { block: IDEAS, text: "oi" } });
    await no("page/save", { page: { id: ITEM_LIST, block: IDEAS } });
    await no("page/delete", { page_id: VACATION });
    await no("block/save", { block: { id: IDEAS, name: "Meu" } });
    await no("block/save", { block: { id: IDEAS, so: false } });
    await no("block/delete", { block_id: IDEAS });
    await assert.rejects(nobody("block/save", { block: { id: GROCERY, so: true } }), /com o seu login/);

    // o que ela escreve não chega a ele
    const before = beto.avisos.length;
    await ana("page/save", { page: { id: VACATION, text: "Viagem de férias\nSerra em julho" } });
    await until(() => src(ana, "page").length);
    await ana("block/save", { block: { id: IDEAS, name: "Diário" } });
    await until(() => src(ana, "block").length > 1);
    assert.equal(beto.avisos.slice(before).filter((e) => /^(page|block)/.test(e.kind)).length, 0);

    // o relatório, o exportar e o ZIP, por login
    const grab = async (route, user) => fetch(c.url + route, { headers: user ? { "x-remote-user-id": user } : {} });
    for (const route of ["/relatorio", "/api/export/json", "/api/export/csv"]) {
      assert.match(await (await grab(route, "u-ana")).text(), /Serra em julho/, route);
      for (const u of ["u-beto", ""]) assert.doesNotMatch(await (await grab(route, u)).text(), /Serra em julho|Diário/, route);
    }
    const zip = async (u) => readZip(Buffer.from(await (await grab("/api/export/zip", u)).arrayBuffer()));
    const isInZip = (z) => JSON.stringify([...(z instanceof Map ? z : Object.entries(z))].map(([n, d]) => [n, Buffer.from(d.data || d).toString("utf8")])).includes("Serra em julho");
    assert.deepEqual([isInZip(await zip("u-ana")), isInZip(await zip("u-beto"))], [true, false]);

    // o CorrerIA, mesmo com a Ana perguntando
    const info = JSON.parse(fs.readFileSync(path.join(c.share, "correria.json"), "utf8"));
    const uses = async (name, arguments_) => (await (await fetch(`${c.url}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${info.chave}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: name, argumentos: arguments_, pessoa: { id: "person.ana", nome: "Ana" } }) })).json());
    assert.doesNotMatch(JSON.stringify([await uses("resumo", {}), await uses("buscar", { texto: "Serra" })]), /Serra em julho|Diário/);
    assert.ok((await uses("ler_bloco", { bloco: IDEAS })).erro);

    // o que foi apagado também é só dela
    await ana("page/delete", { page_id: VACATION });
    assert.deepEqual([(await ana("apagados/list")).length, (await beto("apagados/list")).length], [1, 0]);
    await assert.rejects(beto("apagados/voltar", { item_id: VACATION }), /não existe mais/);
    await ana("apagados/voltar", { item_id: VACATION });

    // desligou: volta para todos, com as folhas
    await ana("block/save", { block: { id: IDEAS, so: false } });
    const back = await until(() => src(beto, "block_restored")[0]);
    assert.deepEqual([back.block.name, back.block.so, back.pages.length], ["Diário", undefined, 2]);
    assert.equal((await beto("bootstrap")).data.blocks.length, 4);

    // pedido pelo CorrerIA, o bloco é de quem pediu: some do Beto e do próprio CorrerIA; quem não é da casa não esconde nada
    const asks = async (pessoa, so_eu_vejo = true) => (await (await fetch(`${c.url}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${info.chave}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: "editar_bloco", argumentos: { bloco: IDEAS, so_eu_vejo }, pessoa }) })).json());
    for (const p of [undefined, { nome: "Carla" }]) assert.match((await asks(p)).erro, /^Não sei qual é o login de quem pede/);
    assert.match((await asks({ id: "person.ana", nome: "Ana" }, false)).erro, /quem ligou desliga na tela/);
    assert.match((await asks({ id: "person.ana", nome: "Ana" })).texto, /^Bloco alterado: Diário · .*Agora só quem pediu vê o bloco/);
    assert.deepEqual([(await beto("bootstrap")).data.blocks.length, (await ana("bootstrap")).data.blocks.find((b) => b.id === IDEAS).so], [3, "u-ana"]);
    assert.ok((await uses("ler_bloco", { bloco: IDEAS })).erro);
    await c.para();
  });

  it("o id de um pedido é um texto: em outro formato, nada é lido nem muda, e o pedido certo segue valendo", async () => {
    const c = await enable(withJournal());
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    const page = { text: "oi" };
    const asked = (wrap) => [
      ["page/save", { page: { ...page, id: wrap(VACATION) } }],
      ["page/save", { page: { ...page, block: wrap(IDEAS) } }],
      ["page/check", { page_id: wrap(VACATION), n: 0, text: "outra" }],
      ["page/versoes", { page_id: wrap(VACATION) }],
      ["page/voltar", { page_id: wrap(VACATION), em: 1 }],
      ["page/foto", { page_id: wrap(VACATION), foto: "x", texto: "y" }],
      ["page/delete", { page_id: wrap(VACATION) }],
      ["marks/save", { page_id: wrap(VACATION), at: "2026-05-12T07:00", lines: ["Praia"] }],
      ["wifi/save", { page_id: wrap(VACATION), wifi: { rede: "Visitas", senha: "1234abcd" } }],
      ["block/save", { block: { id: wrap(IDEAS), name: "Meu" } }],
      ["block/delete", { block_id: wrap(IDEAS) }],
      ["block/restore", { block_id: wrap(IDEAS) }],
      ["cardapio/dia", { block_id: wrap(IDEAS), dia: "2026-05-12", escolha: null }],
      ["cardapio/repetir", { block_id: wrap(IDEAS), de: "2026-05-12" }],
      ["notebook/mandar", { block_id: wrap(IDEAS) }],
      ["gravar/comecar", { block_id: wrap(IDEAS) }],
      ["apagados/voltar", { item_id: wrap(IDEAS) }],
    ];
    const was = JSON.stringify((await ana("bootstrap")).data);
    for (const wrap of [(x) => [x], (x) => [[x]], (x) => ({ 0: x })]) for (const [kind, rest] of asked(wrap)) await assert.rejects(beto(kind, rest), /Recarregue a página/, kind);
    for (const [kind, rest] of asked((x) => x)) await assert.rejects(beto(kind, rest), /não existe mais/, kind);
    assert.equal(JSON.stringify((await ana("bootstrap")).data), was);
    assert.equal((await beto("page/save", { page: { id: ITEM_LIST, text: "Pão" } })).text, "Pão");
    assert.equal((await beto("page/save", { page: { id: null, block: GROCERY, text: "Leite" } })).text, "Leite");
    await c.para();
  });

  it("apagar chega só a quem via", async () => {
    const c = await enable(withJournal());
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    await ana("page/delete", { page_id: VACATION });
    await ana("block/delete", { block_id: IDEAS });
    await ana("page/delete", { page_id: ITEM_LIST }); // o de todos, por último: quando ele chega, os de antes já teriam chegado
    await until(() => beto.avisos.some((e) => e.id === ITEM_LIST));
    assert.deepEqual(beto.avisos.filter((e) => /_deleted$/.test(e.kind)).map((e) => e.id), [ITEM_LIST]);
    await until(() => ana.avisos.filter((e) => /_deleted$/.test(e.kind)).length === 3);
    await c.para();
  });

  it("o Importar de quem administra não apaga o bloco só do Beto, e a foto que só está nele não abre para os outros", async () => {
    const c = await enable(withJournal("u-beto"));
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    const with_ = (u) => ({ headers: { "x-remote-user-id": u } });
    const jpeg = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0, 4, 1, 2, 0xff, 0xc0, 0, 17, 8, 0, 9, 0, 16, 3]), Buffer.alloc(9), Buffer.from([0xff, 0xd9])]);
    const photo = await (await fetch(`${c.url}/api/foto`, { method: "POST", body: jpeg, headers: { "content-type": "image/jpeg", "x-remote-user-id": "u-beto" } })).json();
    const opens = async (u) => (await fetch(`${c.url}/foto/${photo.id}`, with_(u))).status;
    assert.equal(await opens("u-ana"), 200, "ainda em folha nenhuma: quem acabou de mandar precisa ver");
    await beto("page/save", { page: { id: VACATION, text: `Praia [Foto ${photo.id}]` } });
    assert.deepEqual([await opens("u-beto"), await opens("u-ana")], [200, 404]);
    await ana("page/save", { page: { id: ITEM_LIST, text: `Bolo [Foto ${photo.id}]` } });
    assert.equal(await opens("u-ana"), 200, "também numa folha que ele vê");
    await ana("page/save", { page: { id: ITEM_LIST, text: "Bolo" } });
    await beto("page/delete", { page_id: VACATION });
    assert.deepEqual([await opens("u-beto"), await opens("u-ana")], [200, 404], "na folha apagada");

    const file = await (await fetch(`${c.url}/api/export/json`, with_("u-ana"))).text();
    const r = await fetch(`${c.url}/api/import`, { method: "POST", body: file, headers: { "content-type": "application/json", "x-remote-user-id": "u-ana" } });
    assert.deepEqual([r.status, (await r.json()).blocks], [200, 3], "conta só o que ele vê");
    assert.deepEqual([(await beto("bootstrap")).data.blocks.length, (await ana("bootstrap")).data.blocks.length], [4, 3]);
    await c.para();
  });
});
