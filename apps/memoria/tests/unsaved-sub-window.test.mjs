// «Salvar as mudanças?» nas janelas que abrem de dentro de outra: o Adicionar link (do ⋯ da folha) e o dia do Cardápio da semana. Com as telas de
// verdade e o histórico do navegador. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, controls, fire, text } from "./_lit.mjs";
import { openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const DAY = "2026-05-12";
const HOUSE = {
  blocks: [{ id: "receitas01", name: "Receitas", periods: ["manha"], cardapio: true }],
  pages: [{ id: "bolofuba01", block: "receitas01", text: "Bolo de fubá" }],
};
/** Escreve no campo. O nome do Outro está no <label> em volta, que o fire não lê: ele é o único campo do dia. */
const type = (c, label, value) => {
  const event = { target: { value } };
  if (label !== "Outro") return fire(c.dialog, label, "input", event);
  const [field, ...others] = controls(c.dialog).filter((x) => x.on.input);
  assert.equal(others.length, 0);
  return field.on.input(event);
};
const asks = (c) => /Salvar as mudanças\?/.test(text(c._renderLeave()));
const answer = async (c, name) => {
  await click(c._renderLeave(), name);
  await settle();
};
const back = async () => {
  history.back();
  await settle();
  await settle(); // o history.forward da pergunta também chega
};

/** O Adicionar link aberto pelo ⋯ da folha. */
async function openLink() {
  const c = await openNotebook(HOUSE, "/bloco/receitas01");
  c._setPad({ block: "receitas01", page: "bolofuba01" });
  await c.redraws();
  c._openPageMenu();
  await click(c.dialog, /^Adicionar link/);
  await settle();
  return c;
}
/** O dia de hoje aberto pela semana. */
async function openDay() {
  const c = await openNotebook(HOUSE, "/bloco/receitas01");
  c._openSheet("cardapio", { bloco: "receitas01" });
  await click(c.dialog, /^Hoje/);
  await settle();
  return c;
}
const windows = [
  { name: "Adicionar link", open: openLink, label: "Link", value: "exemplo.com.br/bolo", under: "pagemenu", field: "url" },
  { name: "Cardápio › Outro", open: openDay, label: "Outro", value: "Sobras", under: "cardapio", field: "txt" },
];

for (const w of windows) {
  describe(w.name, () => {
    it("sem nada escrito, o X volta direto para a janela de baixo", async () => {
      const c = await w.open();
      const own = c._sheet;
      c._sheetBack();
      await settle();
      assert.deepEqual([c._sheet, asks(c)], [w.under, false]);
      assert.notEqual(own, w.under);
    });

    it("com algo escrito, o X pergunta; Descartar volta para a de baixo, que não pergunta", async () => {
      const c = await w.open();
      const own = c._sheet;
      type(c, w.label, w.value);
      c._sheetBack();
      await settle();
      assert.deepEqual([c._sheet, c._form[w.field], asks(c)], [own, w.value, true]);
      await answer(c, "Descartar");
      assert.deepEqual([c._sheet, asks(c), c._hasChanged()], [w.under, false, false]);
      c._sheetBack();
      await settle();
      assert.equal(c._sheet, null);
    });

    it("o Voltar do celular também pergunta, e de novo volta sem salvar", async () => {
      const c = await w.open();
      const own = c._sheet;
      type(c, w.label, w.value);
      await back();
      assert.deepEqual([c._sheet, c._form[w.field], asks(c), history.state.rvSub], [own, w.value, true, true]);
      await back();
      assert.deepEqual([c._sheet, asks(c), !!history.state.rvSub, history.state.rvSheet], [w.under, false, false, true]);
    });
  });
}

describe("o Salvar da pergunta", () => {
  it("Adicionar link: põe o link na folha; um endereço que não abre fica na janela, com o motivo", async () => {
    const c = await openLink();
    type(c, "Link", "isto não é um link");
    c._sheetBack();
    await answer(c, "Salvar");
    assert.equal(c._sheet, "link");
    assert.match(text(c.dialog), /Esse link não abre/);
    type(c, "Link", "exemplo.com.br/bolo");
    c._sheetBack();
    await answer(c, "Salvar");
    assert.deepEqual([c._sheet, c.toasts.at(-1)], [null, "Link adicionado"]);
    assert.match(c._page("bolofuba01").text, /exemplo\.com\.br\/bolo$/);
  });

  it("Cardápio › Outro: guarda o dia e volta para a semana; sem conexão, o texto fica na janela", async () => {
    const c = await openDay();
    c._whyNotCame = () => "Sem conexão. Tente de novo.";
    type(c, "Outro", "Sobras");
    c.server.fails = new Error("x");
    c._sheetBack();
    await answer(c, "Salvar");
    assert.deepEqual([c._sheet, c._form.txt, c.toasts.at(-1)], ["cardapiodia", "Sobras", "Sem conexão. Tente de novo."]);
    c.server.fails = null;
    await click(c.dialog, "Salvar");
    await settle();
    assert.deepEqual([c._sheet, c.server.store.block("receitas01").menu[DAY], asks(c)], ["cardapio", { txt: "Sobras" }, false]);
  });

  it("procurar uma receita no dia não conta como mudança", async () => {
    const c = await openDay();
    c._setForm({ sheetQ: "bolo" });
    c._sheetBack();
    await settle();
    assert.equal(c._sheet, "cardapio");
    assert.ok(controls(c.dialog).length > 0);
  });
});
