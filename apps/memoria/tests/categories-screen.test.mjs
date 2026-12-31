// Mais › Categorias e a janela de uma categoria (frontend/src/screens/edit-block.js), com o caderno do servidor no meio: a lista com as ativas e as
// inativas, a busca, criar uma atrás da outra, inativar e apagar. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, controls, fire, labels, render, text } from "./_lit.mjs";
import { offline, openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const HOUSE = {
  categories: [{ id: "catcasa", name: "Casa" }, { id: "cattrab", name: "Trabalho" }, { id: "catvelha", name: "Antiga", inactive: true }, { id: "catlivre", name: "Estudos" }],
  blocks: [
    { id: "treino", name: "Treino", category: "catcasa" },
    { id: "mercado", name: "Mercado", category: "catcasa" },
    { id: "reunioes", name: "Reuniões", category: "cattrab", archived: 5 },
    { id: "viagens", name: "Viagens", category: "catvelha" },
  ],
};
const open = () => openNotebook(HOUSE, "/categorias");
const names = (c) => c._cats().map((x) => x.name);
const typeName = (c, value) => controls(c.dialog).find((x) => x.tag === "input" && x.on.keydown).on.input({ target: { value } });
const tap = async (c, name) => {
  await click(c.dialog, name);
  await settle();
};

describe("a lista de categorias", () => {
  it("diz os blocos de cada uma e quantos arquivados, com as inativas embaixo", async () => {
    const c = await open();
    const page = text(c._renderCategories());
    assert.match(page, /^Categorias .*Ativas 3 categorias Casa 2 blocos: Treino, Mercado Trabalho 1 arquivado Estudos Nenhum bloco Inativas 1 categoria Antiga 1 bloco: Viagens$/);
    click(c._renderCategories(), /^Trabalho/);
    assert.deepEqual([c._sheet, c._form.name], ["category", "Trabalho"]);
  });

  it("a busca deixa só as que combinam, também entre as inativas; sem nenhuma, diz", async () => {
    const c = await open();
    c._search = { cats: "anti" };
    const found = text(c._renderCategories());
    assert.ok(found.includes("Antiga") && !found.includes("Ativas 3") && !found.includes("Trabalho"));
    c._search = { cats: "estud" };
    assert.doesNotMatch(text(c._renderCategories()), /Inativas|Casa/);
    c._search = { cats: "piscina" };
    assert.doesNotMatch(text(c._renderCategories()), /Ativas|Estudos/);
  });

  it("a casa sem categoria vê para que servem, com a Nova categoria; com uma só, não há o que procurar", async () => {
    const c = await openNotebook({}, "/categorias");
    assert.match(text(c._renderCategories()), /Agrupe os blocos Por exemplo Trabalho, Casa e Estudos\./);
    click(c._renderCategories(), "Nova categoria");
    typeName(c, "Escola");
    await tap(c, "Adicionar");
    const page = text(c._renderCategories());
    assert.match(page, /Ativas 1 categoria Escola Nenhum bloco$/);
    assert.deepEqual(labels(c._renderCategories(), "input"), [], "sem o Procurar");
    c._data.categories[0].inactive = true;
    assert.match(text(c._renderCategories()), /Nenhuma categoria ativa\./);
  });
});

describe("uma categoria nova", () => {
  it("pede o nome; criada, a janela fecha, e outra atrás da outra vem com a próxima cor livre", async () => {
    const c = await open();
    c._openCategorySheet(null);
    const colors = [c._form.color];
    await tap(c, "Adicionar");
    assert.match(text(c.dialog), /Escreva o nome\./);
    assert.deepEqual([c._sheet, c.server.sent], ["category", []]);
    typeName(c, " Viagem ");
    assert.doesNotMatch(text(c.dialog), /Escreva o nome\./);
    await tap(c, "Adicionar e abrir outro");
    colors.push(c._form.color);
    assert.deepEqual([c._sheet, c._form.name, c.toasts], ["category", "", ["Adicionado. Pode adicionar o próximo."]]);
    assert.notEqual(colors[0], colors[1]);
    typeName(c, "Escola");
    await tap(c, "Rosa");
    const { keydown } = controls(c.dialog).find((x) => x.tag === "input" && x.on.keydown).on;
    keydown({ key: "Enter" });
    keydown({ key: "Enter" });
    await settle();
    assert.deepEqual([names(c).slice(-2), c._sheet, c.toasts.at(-1)], [["Viagem", "Escola"], null, "Categoria criada"]);
    assert.equal(c.server.store.data.categories.at(-1).color, "rosa");
  });

  it("com um nome que já existe ou sem conexão, a janela fica com o que foi escrito e diz por quê", async () => {
    const c = await open();
    c._openCategorySheet(null);
    typeName(c, "casa");
    await tap(c, "Adicionar");
    assert.deepEqual([c.toasts, c._sheet, c._form.name, c._form.busy], [["Já existe a categoria casa."], "category", "casa", false]);
    typeName(c, "Escola");
    c.server.fails = offline();
    await tap(c, "Adicionar");
    assert.equal(c.toasts.at(-1), "Sem conexão com o MemorIA");
    c.server.fails = Object.assign(new Error("largado"), { code: "largado" });
    await tap(c, "Adicionar");
    assert.equal(c.toasts.length, 2, "a que a pessoa deixou para trás não avisa");
    c.server.fails = null;
    c._setForm({ busy: false });
    const saving = click(c.dialog, "Adicionar");
    c._openBlockSheet(null);
    await saving;
    assert.deepEqual([names(c).at(-1), c._sheet, c.toasts.length], ["Escola", "block", 2], "a resposta que demora não mexe na janela seguinte");
  });
});

describe("inativar e apagar", () => {
  it("a chave Inativa a tira da escolha dos blocos novos, e a lixeira some na que está num bloco", async () => {
    const c = await open();
    c._openCategorySheet(c._cat("catcasa"));
    assert.ok(labels(c.dialog).includes("Apagar categoria"));
    fire(c.dialog, "Inativa", "change", { target: { checked: true } });
    assert.ok(!labels(c.dialog).includes("Apagar categoria"));
    await tap(c, "Salvar");
    assert.deepEqual([c._cat("catcasa").inactive, c.toasts], [true, ["Categoria salva"]]);
    c._openBlockSheet(null);
    assert.ok(!labels(c.dialog).includes("Casa"));
  });

  it("a que está em algum bloco só fica inativa, e os blocos continuam nela", async () => {
    const c = await open();
    for (const [id, question] of [["catcasa", /^Inativar “Casa”\? Está em 2 blocos: vai para Inativas/], ["cattrab", /Está em 1 bloco:/]]) {
      c._openCategorySheet(c._cat(id));
      click(c.dialog, "Apagar categoria");
      assert.match(text(c.dialog), question);
      await tap(c, "Inativar");
      assert.deepEqual([c._cat(id).inactive, c.toasts.at(-1)], [true, "Categoria inativa"]);
    }
    assert.equal(c.server.store.block("treino").category, "catcasa");
  });

  it("a que não está em nenhum sai de vez, também do filtro de Blocos; sem conexão, continua", async () => {
    const c = await open();
    const deletes = async () => {
      c._openCategorySheet(c._cat("catlivre"));
      click(c.dialog, "Apagar categoria");
      assert.match(text(c.dialog), /^Apagar “Estudos”\? Nenhum bloco usa esta categoria\./);
      assert.match(render(c.dialog).html, /btn danger/);
      await tap(c, "Apagar categoria");
    };
    localStorage.setItem("memoria.blocos.categoria", '"catlivre"');
    c.server.fails = offline();
    await deletes();
    assert.deepEqual([c.toasts, names(c).includes("Estudos")], [["Não consegui apagar: Sem conexão com o MemorIA"], true]);
    c.server.fails = null;
    await deletes();
    assert.deepEqual([c.toasts.at(-1), names(c), localStorage.getItem("memoria.blocos.categoria")], ["Categoria apagada", ["Casa", "Trabalho", "Antiga"], '""']);
  });
});
