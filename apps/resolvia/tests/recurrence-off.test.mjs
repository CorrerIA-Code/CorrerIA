// Apagar as repetições e desligar a opção: o aviso só diz «repetição desligada» quando o servidor guardou.
import { it } from "node:test";
import assert from "node:assert/strict";
import { fakeHass, hostOf } from "./_lit.mjs";
import { SettingsScreen } from "../frontend/src/screens/settings.js";

const Panel = hostOf(SettingsScreen);

async function desligar(guardou, turnOff = true) {
  const p = new Panel(fakeHass({ "resolvia/recurring/clear": {} }));
  const avisos = [], pedidos = [];
  let janela;
  Object.assign(p, {
    _rules: [{ uid: "1" }, { uid: "2" }],
    _openSheet: (_tipo, dados) => (janela = dados),
    _closeSheet() {},
    _haptic() {},
    _showToast: (t) => avisos.push(t),
    _saveAppPrefs: async (m) => (pedidos.push(m), guardou),
  });
  p._confirmClearRules(turnOff);
  await janela.run();
  return { avisos, pedidos };
}

it("guardou: o aviso diz as duas coisas", async () => {
  assert.deepEqual(await desligar(true), { avisos: ["2 repetições apagadas · repetição desligada"], pedidos: [{ repeat_on: false }] });
});

it("não guardou: só diz o que apagou", async () => {
  assert.deepEqual((await desligar(false)).avisos, ["2 repetições apagadas"]);
});

it("só apagar não mexe na opção", async () => {
  assert.deepEqual(await desligar(true, false), { avisos: ["2 repetições apagadas"], pedidos: [] });
});
