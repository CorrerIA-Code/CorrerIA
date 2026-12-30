// Apagar as repetições e desligar a opção: o aviso só diz «repetição desligada» quando o servidor guardou.
import { it } from "node:test";
import assert from "node:assert/strict";
import { fakeHass, hostOf } from "./_lit.mjs";
import { SettingsScreen } from "../frontend/src/screens/settings.js";

const Panel = hostOf(SettingsScreen);

async function disable(didStore, turnOff = true) {
  const p = new Panel(fakeHass({ "resolvia/recurring/clear": {} }));
  const notices = [], requests = [];
  let dialog;
  Object.assign(p, {
    _rules: [{ uid: "1" }, { uid: "2" }],
    _openSheet: (_kind, data) => (dialog = data),
    _closeSheet() {},
    _haptic() {},
    _showToast: (t) => notices.push(t),
    _saveAppPrefs: async (m) => (requests.push(m), didStore),
  });
  p._confirmClearRules(turnOff);
  await dialog.run();
  return { avisos: notices, pedidos: requests };
}

it("guardou: o aviso diz as duas coisas", async () => {
  assert.deepEqual(await disable(true), { avisos: ["2 repetições apagadas · repetição desligada"], pedidos: [{ repeat_on: false }] });
});

it("não guardou: só diz o que apagou", async () => {
  assert.deepEqual((await disable(false)).avisos, ["2 repetições apagadas"]);
});

it("só apagar não mexe na opção", async () => {
  assert.deepEqual(await disable(true, false), { avisos: ["2 repetições apagadas"], pedidos: [] });
});
