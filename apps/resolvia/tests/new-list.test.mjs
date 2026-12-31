// A janela Nova lista (frontend/src/screens/edit-list.js e core/save.js), sem navegador: quem pode criar, o nome que falta, a cor que menos listas usam,
// o Adicionar e abrir outro e o que acontece quando o servidor não responde. Listas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, click, fire, labels, controls } from "./_lit.mjs";
import { openHouse, noNetwork, refusal, chosen, HOME, GARDEN } from "./_house.mjs";
import { NO_CONNECTION } from "../frontend/src/helpers/util.js";

const COLORS = { [HOME]: { color: "vermelho" }, [GARDEN]: { color: "coral" } };
const types = (p, value) => fire(p.window, "", "input", { target: { value } });
const nameField = (p) => controls(p.window).find((c) => c.tag === "textarea").attrs;
const wasSent = (p) => p.pedidos.filter(([kind]) => kind === "resolvia/lists/create").length;
/** A janela aberta pelo botão das listas, por quem administra. */
function creating() {
  const p = openHouse({ prefs: COLORS });
  click(p._renderNewList(), "Nova lista");
  return p;
}

describe("a janela Nova lista", () => {
  it("só quem administra a abre; sem o servidor do app, o botão leva para o Home Assistant", () => {
    const beto = openHouse({ user: { name: "Beto", is_admin: false } });
    assert.deepEqual(labels(beto._renderNewList()), []);
    beto._openNewList();
    assert.equal(beto._sheet, null);
    const ana = openHouse();
    const paths = [];
    Object.assign(ana, { _prefsRemote: false, _openInHA: (path) => paths.push(path) });
    click(ana._renderNewList(), "Nova lista");
    ana._openNewList(); // pelo endereço, também não abre
    assert.deepEqual([ana._sheet, paths], [null, ["/config/integrations/dashboard/add?domain=local_todo"]]);
  });

  it("vem com a cor que menos listas usam; o Adicionar cria a lista com o nome e a cor escolhida", async () => {
    const p = creating();
    assert.match(text(p.window), /^Nova lista Nome Cor /);
    assert.deepEqual(chosen(p.window), ["Laranja"]);
    types(p, " Viagem ");
    click(p.window, "Turquesa");
    assert.deepEqual(chosen(p.window), ["Turquesa"]);
    await click(p.window, "Adicionar");
    const created = p._list("todo.viagem");
    assert.deepEqual([p._sheet, p.toasts, created.name, created.color.id], [null, ["Lista criada: Viagem"], "Viagem", "turquesa"]);
  });

  it("sem o nome, o campo diz o que falta, e nada vai; escrever tira o aviso, e o Enter adiciona", async () => {
    const p = creating();
    await click(p.window, "Adicionar");
    assert.match(text(p.window), /Escreva o nome da lista\./);
    assert.match(nameField(p), /aria-invalid="true"/);
    types(p, "Viagem");
    assert.doesNotMatch(text(p.window), /Escreva o nome/);
    assert.match(nameField(p), /aria-invalid="false"/);
    for (const ev of [{ shiftKey: true }, { isComposing: true }, { keyCode: 229 }]) fire(p.window, "", "keydown", { key: "Enter", ...ev });
    assert.deepEqual([wasSent(p), p._sheet], [0, "lista"], "a linha nova e a letra que ainda se compõe não salvam");
    await fire(p.window, "", "keydown", { key: "Enter" });
    assert.deepEqual([wasSent(p), p._sheet, p.toasts], [1, null, ["Lista criada: Viagem"]]);
  });

  it("Adicionar e abrir outro: a janela fica, limpa, com a próxima cor livre", async () => {
    const p = creating();
    types(p, "Viagem");
    await click(p.window, "Adicionar e abrir outro");
    assert.equal(p._list("todo.viagem").color.id, "laranja");
    assert.deepEqual([p._sheet, p._form.name, chosen(p.window), p.toasts], ["lista", "", ["Ouro"], ["Adicionado. Pode adicionar o próximo."]]);
  });

  it("o servidor recusa, ou não há conexão: a janela fica com o nome e o motivo; o outro toque cria uma lista só", async () => {
    for (const [falls, reason] of [[refusal("resolvia/lists/create", "Já há uma lista com esse nome."), "Já há uma lista com esse nome."], [noNetwork("resolvia/lists/create"), NO_CONNECTION]]) {
      const p = creating();
      types(p, "Viagem");
      p.recusa = falls;
      await click(p.window, "Adicionar");
      assert.ok(text(p.window).includes(reason), text(p.window));
      assert.deepEqual([p._sheet, p._form.name, p._list("todo.viagem"), p.toasts], ["lista", "Viagem", undefined, []]);
      p.recusa = null;
      await click(p.window, "Adicionar");
      assert.deepEqual([p._sheet, p._L.filter((l) => l.name === "Viagem").length], [null, 1]);
    }
  });

  it("o X com o nome escrito pergunta antes; o Descartar não cria nada", () => {
    const p = creating();
    types(p, "Viagem");
    click(p.window, "Fechar");
    assert.equal(p._sheet, "lista");
    click(p._renderLeave(), "Descartar");
    assert.deepEqual([p._sheet, wasSent(p)], [null, 0]);
  });
});
