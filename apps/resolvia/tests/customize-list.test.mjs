// O Personalizar de uma lista (frontend/src/screens/edit-list.js e core/save.js), sem navegador: duas pessoas mudando a
// mesma lista ao mesmo tempo, e a janela, com o que ela mostra, grava e diz quando não dá certo. Listas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, click, fire, labels, controls } from "./_lit.mjs";
import { dashboard } from "./_panel.mjs";
import { openHouse, noNetwork, refusal, chosen, ALL, PLAIN } from "./_house.mjs";
import { NO_CONNECTION } from "../frontend/src/helpers/util.js";
import { EditList } from "../frontend/src/screens/edit-list.js";

const HOME = "todo.casa";

/** Uma tela da casa; prefs é o que o servidor guarda, o mesmo para todas. */
function screen(prefs, sent = []) {
  const p = new (class extends EditList(dashboard().constructor) {})();
  p.hass = {
    states: { [HOME]: { entity_id: HOME, state: "0", attributes: { friendly_name: "Casa", supported_features: 127 } } },
    entities: {},
    devices: {},
    resolvia: {},
    callWS: async ({ type, entity_id: id, prefs: change }) => {
      if (type !== "resolvia/prefs/set_list") return {};
      sent.push(change);
      const l = { ...prefs.lists[id], ...change };
      prefs.lists[id] = Object.fromEntries(Object.entries(l).filter(([, v]) => v !== null));
      return structuredClone(prefs);
    },
  };
  Object.assign(p, { _prefs: structuredClone(prefs), _prefsRemote: true, _people: ["Ana", "Beto"] });
  p._setItems(HOME, []);
  return p;
}

describe("o Personalizar de uma lista", () => {
  it("manda só o que mudou: o nome que outra pessoa trocou com a janela aberta fica, e o ícone escolhido entra", async () => {
    const prefs = { lists: { [HOME]: { name: "Tarefas da casa", color: "azul" } }, app: {} };
    const sent = [];
    const p = screen(prefs, sent);
    p._openCustomize(p._list(HOME));
    prefs.lists[HOME].name = "Casa da praia"; // de outro celular
    p._setForm({ icon: "house" });
    await p._saveCustomize();
    assert.deepEqual([sent, prefs.lists[HOME], p._sheet], [[{ icon: "house" }], { name: "Casa da praia", color: "azul", icon: "house" }, null]);
    // sem mudar nada, só fecha; o Padrão limpa o que havia
    p._openCustomize(p._list(HOME));
    await p._saveCustomize();
    assert.equal(sent.length, 1);
    p._openCustomize(p._list(HOME));
    p._setForm({ name: "", color: null, icon: null });
    await p._saveCustomize();
    assert.deepEqual(sent[1], { name: null, color: null, icon: null });
  });
});

/** A janela aberta na lista da casa; o Nome é o único campo de texto dela. */
function customizing(house = {}) {
  const p = openHouse(house);
  p._openCustomize(p._list(HOME));
  return p;
}
const types = (p, value) => fire(p.window, "", "input", { target: { value } });
const turns = (p, label, checked) => fire(p.window, label, "change", { target: { checked } });
const wasSent = (p) => p.pedidos.filter(([kind]) => kind === "resolvia/prefs/set_list").length;

describe("a janela Personalizar", () => {
  it("abre com a lista como está, e o Salvar guarda o nome, a cor, o ícone, de quem é e as opções", async () => {
    const p = customizing({ prefs: { [HOME]: { color: "azul", owner: "Ana" } }, app: { owners_on: true } });
    assert.match(text(p.window), /^Personalizar .*Nome .*Cor .*Ícone .*De quem é Todos Ana Beto Opções Mostrar a lista .*Controlar prazos/);
    assert.deepEqual(chosen(p.window), ["Azul", "Casa", "Ana"]);
    types(p, "  Nossa casa ");
    click(p.window, "Verde");
    click(p.window, "Estrela");
    click(p.window, "Beto");
    turns(p, "Mostrar a lista", false);
    turns(p, "Controlar prazos", false);
    assert.deepEqual(chosen(p.window), ["Verde", "Estrela", "Beto"]);
    await click(p.window, "Salvar");
    assert.deepEqual(p.saved.prefs.lists[HOME], { name: "Nossa casa", color: "verde", icon: "star", owner: "Beto", hidden: true, dates_info: true });
    const list = p._list(HOME);
    assert.deepEqual([p._sheet, list.name, list.color.id, list.icon, list.owner, list.hidden, list.datesInfo], [null, "Nossa casa", "verde", "star", "Beto", true, true]);
    assert.ok(!p._visible().includes(list), "a lista sai do Agora, das Tarefas e da barra");
  });

  it("Sem cor e Sem ícone valem como escolha; o Padrão volta tudo ao que o app escolhe", async () => {
    const p = customizing({ prefs: { [HOME]: { name: "Nossa casa", hidden: true, owner: "Ana" } }, app: { owners_on: true } });
    const [autoColor] = chosen(p.window);
    click(p.window, "Sem cor");
    click(p.window, "Sem ícone");
    assert.deepEqual(chosen(p.window), ["Sem cor", "Sem ícone", "Ana"]);
    await click(p.window, "Salvar");
    assert.deepEqual(p.saved.prefs.lists[HOME], { name: "Nossa casa", hidden: true, owner: "Ana", color: "sem", icon: "sem" });
    assert.deepEqual([p._list(HOME).color.none, p._list(HOME).icon], [true, null]);
    p._openCustomize(p._list(HOME));
    click(p.window, "Padrão");
    assert.deepEqual(chosen(p.window), [autoColor, "Casa", "Todos"]);
    await click(p.window, "Salvar");
    assert.deepEqual([p.saved.prefs.lists[HOME], p._list(HOME).name], [{}, "Casa"]);
  });

  it("o servidor recusa, ou não há conexão: a janela fica com o que foi escolhido e o motivo; o outro toque guarda", async () => {
    for (const [falls, reason] of [[refusal("resolvia/prefs/set_list", "O disco está cheio."), "O disco está cheio."], [noNetwork("resolvia/prefs/set_list"), NO_CONNECTION]]) {
      const p = customizing({ prefs: { [HOME]: { color: "azul" } } });
      types(p, "Nossa casa");
      p.recusa = falls;
      await click(p.window, "Salvar");
      assert.ok(text(p.window).includes(reason), text(p.window));
      assert.deepEqual([p._sheet, p._form.name, p._list(HOME).name, p.saved.prefs.lists[HOME]], ["customize", "Nossa casa", "Casa", { color: "azul" }]);
      p.recusa = null;
      await click(p.window, "Salvar");
      assert.deepEqual([p._sheet, p.saved.prefs.lists[HOME]], [null, { name: "Nossa casa", color: "azul" }]);
    }
  });

  it("o X sem mudar nada só fecha; com mudança, pergunta, e o Descartar não grava", () => {
    const p = customizing();
    click(p.window, "Fechar");
    assert.equal(p._sheet, null);
    p._openCustomize(p._list(HOME));
    click(p.window, "Rosa");
    click(p.window, "Fechar");
    assert.deepEqual([p._sheet, text(p._renderLeave())], ["customize", "Salvar as mudanças? Você mudou e não salvou. Descartar Salvar"]);
    click(p._renderLeave(), "Descartar");
    assert.deepEqual([p._sheet, wasSent(p), p.saved.prefs.lists], [null, 0, {}]);
  });

  it("o Enter não quebra a linha do nome; o Shift com Enter e o que ainda se compõe no teclado, sim", () => {
    const p = customizing();
    const press = (ev) => {
      let blocked = false;
      fire(p.window, "", "keydown", { key: "Enter", ...ev, preventDefault: () => (blocked = true) });
      return blocked;
    };
    assert.deepEqual([press({}), press({ shiftKey: true }), press({ isComposing: true }), press({ keyCode: 229 }), press({ key: "a" })], [true, false, false, false, false]);
    assert.equal(p._sheet, "customize");
  });

  it("os prazos: a lista que não aceita diz de onde vem a data; sem data, ou com os prazos desligados, nada", () => {
    const only = (list, app) => text(customizing({ lists: { [HOME]: { nome: "Casa", ...list } }, app }).window);
    const [dated, undated] = [[{ summary: "Trocar o filtro", due: "2026-09-20" }], [{ summary: "Trocar o filtro" }]];
    assert.match(only({ faz: PLAIN, itens: dated }), /Esta lista não aceita prazo\. A data que aparece veio de fora/);
    assert.doesNotMatch(only({ faz: PLAIN, itens: undated }), /prazo/i);
    assert.doesNotMatch(only({ faz: ALL, itens: dated }, { due_off: true }), /prazo/i);
  });

  it("De quem é: quem saiu da casa continua na escolha; sem ninguém ou com a opção desligada, o campo não aparece", async () => {
    const who = (p) => controls(p.window).filter((c) => /role="radio"/.test(c.attrs) && !/tsw/.test(c.attrs)).map((c) => c.text);
    const p = customizing({ prefs: { [HOME]: { owner: "Caio" } }, app: { owners_on: true } });
    assert.deepEqual([who(p), chosen(p.window).at(-1)], [["Todos", "Ana", "Beto", "Caio"], "Caio"]);
    click(p.window, "Todos");
    await click(p.window, "Salvar");
    assert.deepEqual([p.saved.prefs.lists[HOME], p._list(HOME).owner], [{}, null]);
    // as pessoas ainda não lidas são pedidas ao abrir
    p._people = [];
    p._openCustomize(p._list(HOME));
    assert.deepEqual(who(p), []);
    let loads = 0;
    Object.assign(p, { _people: undefined, _loadPeople: () => loads++ });
    p._openCustomize(p._list(HOME));
    assert.deepEqual([loads, who(p), who(customizing())], [1, [], []]);
  });

  it("a lista apagada com a janela aberta: nada para mostrar, e nenhum erro", () => {
    const p = customizing();
    delete p.hass.states[HOME];
    assert.deepEqual(labels(p.window), []);
  });
});
