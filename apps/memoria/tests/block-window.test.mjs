// A janela do bloco (frontend/src/screens/edit-block.js), aberta como a pessoa abre, com o caderno do servidor no meio: criar, mudar, arquivar e
// apagar um bloco, e o que se vê quando não deu para salvar. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, controls, fire, labels, text } from "./_lit.mjs";
import { offline, openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const HOUSE = {
  categories: [{ id: "catcasa", name: "Casa" }, { id: "catvelha", name: "Antiga", inactive: true }],
  blocks: [{ id: "treino", name: "Treino", times: ["08:00"] }, { id: "mercado", name: "Mercado" }],
  pages: [{ id: "corrida1", block: "treino", text: "Correr" }, { id: "corrida2", block: "treino", text: "Nadar" }],
};
/** O campo do nome, no alto da janela. */
const nameField = (c) => controls(c.dialog).find((x) => x.tag === "input" && x.on.keydown).on;
const turn = (c, label, checked) => fire(c.dialog, label, "change", { target: { checked } });
const pick = (c, label, value) => fire(c.dialog, label, "change", { target: { value } });
/** Toca em cada escolha, uma depois da outra. */
const taps = (c, ...names) => names.forEach((name) => click(c.dialog, name));
const isOn = (c, name) => controls(c.dialog).some((x) => (x.text === name || x.aria === name) && /\bon\b/.test(x.attrs.split("data-on")[0]));
const saves = async (c, name = "Salvar") => {
  await click(c.dialog, name);
  await settle();
};
const kept = (c, id) => c.server.store.block(id);

describe("um bloco novo", () => {
  it("vai com o nome, a categoria, a cor, a folha e os horários escolhidos, e abre numa folha nova com o cursor nela", async () => {
    const c = await openNotebook(HOUSE, "/blocos");
    c._openBlockSheet(null);
    assert.match(text(c.dialog), /^Novo bloco/);
    assert.ok(!labels(c.dialog).includes("Antiga"), "a categoria inativa não se escolhe");
    assert.ok(!labels(c.dialog).includes("Apagar bloco"));
    nameField(c).input({ target: { value: "  Diário " } });
    taps(c, "Casa", "Verde", "Quadriculado", /^Manhã/, /^Noite/, /^Noite/, "Beto");
    for (const name of ["Casa", "Verde", "Quadriculado", "Beto"]) assert.ok(isOn(c, name), name);
    click(c.dialog, "2 h");
    await saves(c, "Adicionar");
    const block = c.server.store.data.blocks.at(-1);
    assert.deepEqual(
      [block.name, block.category, block.color, block.paper, block.periods, block.dur, block.owner],
      ["Diário", "catcasa", "verde", "quadriculado", ["manha"], 120, "Beto"],
    );
    assert.deepEqual([c._sheet, c._path, c._pad], [null, `/bloco/${block.id}`, { block: block.id, page: "new" }]);
    assert.equal(c.renderRoot.activeElement, c.ink());
  });

  it("sem nome é «Novo bloco»; o Enter salva, e outro Enter com ele salvando não faz dois", async () => {
    const c = await openNotebook(HOUSE, "/blocos");
    c._openBlockSheet(null);
    for (const key of ["a", "Enter", "Enter"]) nameField(c).keydown({ key });
    await settle();
    assert.deepEqual(c.server.store.data.blocks.map((b) => b.name), ["Treino", "Mercado", "Novo bloco"]);
  });

  it("o Adicionar e abrir outro grava e abre a janela limpa, com a mesma categoria, pessoa e folha", async () => {
    const c = await openNotebook(HOUSE, "/blocos");
    c._openBlockSheet(null, { name: "Compras" });
    taps(c, "Casa", "Ana", "Liso");
    await saves(c, "Adicionar e abrir outro");
    assert.equal(c.server.store.data.blocks.at(-1).name, "Compras");
    assert.deepEqual([c._sheet, c._form.name, c._form.category, c._form.owner, c._form.paper, c._hasChanged()], ["block", "", "catcasa", "Ana", "liso", false]);
    assert.deepEqual(c.toasts, ["Adicionado. Pode adicionar o próximo."]);
  });

  it("criado para a Nova folha de um equipamento, noutro módulo, segue para a folha dele em vez de fechar", async () => {
    const c = await openNotebook(HOUSE);
    const state = { depois: "folha" };
    Object.assign(c, { janela: { tipo: "folha" }, _janelaEst: state });
    c._openBlockSheet(null, { name: "Geladeira", equips: ["coz-001"] });
    assert.ok(!labels(c.dialog).includes("Adicionar e abrir outro"));
    await saves(c, "Adicionar");
    const block = c.server.store.data.blocks.at(-1);
    assert.deepEqual([block.name, c.opened, state], ["Geladeira", [["_openNew", "pick", block.id]], { depois: null, trocando: false }]);
  });

  it("de Blocos com uma categoria no Filtros, nasce nela; com o cursor no nome, que não sai do campo em que a pessoa já está", async () => {
    const c = await openNotebook(HOUSE, "/blocos");
    c.shelfCat = "catcasa";
    let focus = 0;
    const sheet = {};
    c.fakes[".sheet input[type=text]"] = { focus: () => focus++, closest: () => sheet };
    c._openBlockSheet(null);
    await settle();
    assert.deepEqual([c._form.category, focus], ["catcasa", 1]);
    c.renderRoot.activeElement = { matches: () => true, closest: () => sheet };
    c._redraw = () => {};
    c._cursorNo(".sheet input[type=text]");
    await settle();
    assert.equal(focus, 1);
  });
});

describe("mudar um bloco", () => {
  it("manda só o que mudou, e o que outra pessoa mudou com a janela aberta fica", async () => {
    const c = await openNotebook(HOUSE, "/bloco/treino");
    c._openBlockSheet(c._block("treino"));
    assert.match(text(c.dialog), /^Ajustes do bloco/);
    c.server.store.saveBlock({ id: "treino", color: "rosa" }); // de outro celular
    nameField(c).input({ target: { value: "Corrida" } });
    click(c.dialog, "Tirar 08:00");
    turn(c, "Cardápio da semana", true);
    pick(c, "Parado depois de", "90");
    await saves(c);
    assert.deepEqual(c.server.sent, [["saveBlock", { name: "Corrida", times: [], cardapio: true, parado: 90, id: "treino" }]]);
    assert.deepEqual([kept(c, "treino").color, c._block("treino").name, c._sheet, c.toasts], ["rosa", "Corrida", null, ["Bloco salvo"]]);
  });

  it("o prazo das receitas aparece com o Cardápio e o InventarIA; o que veio da Conversa continua entre as escolhas", async () => {
    const c = await openNotebook({ ...HOUSE, blocks: [{ id: "mercado", name: "Mercado", cardapio: true, vence: 45, parado: 365 }] });
    c._openBlockSheet(c._block("mercado"));
    assert.ok(!labels(c.dialog, "change").includes("Receitas do que vence em"));
    c._rooms = { encontrado: true };
    assert.match(text(c.dialog), /45 dias.*1 ano.*2 anos/);
    pick(c, "Receitas do que vence em", "7");
    await saves(c);
    assert.deepEqual(c.server.sent, [["saveBlock", { vence: 7, id: "mercado" }]]);
  });

  it("sem conexão, a janela fica aberta com o que foi escrito, e o Salvar de novo grava", async () => {
    const c = await openNotebook(HOUSE);
    c._openBlockSheet(c._block("mercado"));
    click(c.dialog, "Pontilhado");
    c.server.fails = offline();
    await saves(c);
    assert.deepEqual([c._sheet, c._form.paper, c._form.busy, c.toasts], ["block", "pontilhado", false, ["Não consegui salvar o bloco: Sem conexão com o MemorIA"]]);
    c.server.fails = null;
    await saves(c);
    assert.deepEqual([c._sheet, kept(c, "mercado").paper], [null, "pontilhado"]);
  });

  it("o Salvar que a pessoa deixou para trás não diz nada; a resposta que chega com outra janela aberta não mexe nela", async () => {
    const c = await openNotebook(HOUSE);
    c._openBlockSheet(c._block("mercado"));
    c.server.fails = Object.assign(new Error("largado"), { code: "largado" });
    await saves(c);
    assert.deepEqual(c.toasts, []);
    c.server.fails = null;
    c._setForm({ busy: false, name: "Feira" });
    const saving = c._saveBlockSheet();
    c._openCategorySheet(null);
    await saving;
    assert.deepEqual([c._sheet, c._block("mercado").name, c.toasts], ["category", "Feira", []]);
  });
});

describe("arquivar e trazer de volta", () => {
  it("da tela do bloco, ao salvar, volta para Blocos; o Desfazer o traz de volta", async () => {
    const c = await openNotebook(HOUSE, "/bloco/treino");
    c._openBlockSheet(c._block("treino"));
    turn(c, "Arquivar", true);
    await saves(c);
    assert.ok(kept(c, "treino").archived);
    assert.deepEqual([c._path, c.toasts], ["/blocos", ["Bloco arquivado"]]);
    await c.undo();
    assert.equal("archived" in kept(c, "treino"), false);
    assert.equal(c.toasts.at(-1), "Bloco de volta aos blocos");
  });

  it("sem conexão, diz que não deu, e o bloco continua como estava", async () => {
    const c = await openNotebook(HOUSE);
    c.server.fails = offline();
    await c._setArchived(c._block("treino"), true);
    await c._setArchived(c._block("treino"), false);
    assert.deepEqual(c.toasts, ["Não consegui arquivar: Sem conexão com o MemorIA", "Não consegui desarquivar: Sem conexão com o MemorIA"]);
    assert.equal(c._block("treino").archived, undefined);
  });
});

describe("apagar um bloco", () => {
  const asks = async (c, id) => {
    c._openBlockSheet(c._block(id));
    click(c.dialog, "Apagar bloco");
    return text(c.dialog);
  };

  it("pergunta com quantas folhas vão junto; o Desfazer traz o bloco, as folhas, o escrito há pouco e o Wi-Fi", async () => {
    const c = await openNotebook({ ...HOUSE, wifi: { corrida2: { rede: "Visitas", senha: "1234abcd" } } }, "/bloco/treino");
    c.ink().type(" bem devagar");
    assert.match(await asks(c, "treino"), /^Apagar “Treino”\? As 2 folhas deste bloco também serão apagadas\. .*senha/);
    await click(c.dialog, "Apagar bloco");
    await settle();
    assert.deepEqual([kept(c, "treino"), c._block("treino"), c._path, c.toasts], [undefined, undefined, "/blocos", ["Bloco apagado"]]);
    await c.undo();
    assert.deepEqual(c._pagesOf("treino").map((p) => p.text), ["Correr", "Nadar bem devagar"]);
    assert.equal(c.server.store.data.wifi.corrida2.senha, "1234abcd");
    assert.equal(c.toasts.at(-1), "Bloco de volta aos blocos");
  });

  it("o vazio e o de uma folha só têm a pergunta deles; o Cancelar volta para os ajustes com o que foi mudado", async () => {
    const c = await openNotebook({ ...HOUSE, pages: HOUSE.pages.slice(0, 1) }, "/blocos");
    assert.match(await asks(c, "mercado"), /Este bloco está vazio\./);
    c._closeSheet();
    await settle();
    c._openBlockSheet(c._block("treino"));
    click(c.dialog, "Liso");
    click(c.dialog, "Apagar bloco");
    assert.match(text(c.dialog), /A folha deste bloco também será apagada\./);
    click(c.dialog, "Cancelar");
    await settle();
    assert.deepEqual([c._sheet, c._form.paper, c.server.sent], ["block", "liso", []]);
  });

  it("sem conexão, o bloco continua, e o Desfazer que não foi diz", async () => {
    const c = await openNotebook(HOUSE, "/blocos");
    await asks(c, "mercado");
    c.server.fails = offline();
    await click(c.dialog, "Apagar bloco");
    await settle();
    assert.deepEqual([c.toasts, !!c._block("mercado")], [["Não consegui apagar: Sem conexão com o MemorIA"], true]);
    await c._undoDeleteBlock("mercado");
    assert.equal(c.toasts.at(-1), "Não consegui desfazer: Sem conexão com o MemorIA");
  });
});
