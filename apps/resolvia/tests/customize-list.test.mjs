// O Personalizar de uma lista (frontend/src/screens/edit-list.js e core/save.js), sem navegador: duas pessoas mudando a
// mesma lista ao mesmo tempo. Listas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import "./_lit.mjs";
import { dashboard } from "./_panel.mjs";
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
