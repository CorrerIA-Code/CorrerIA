// Repetir tarefas, nas Opções: desligar só pausa, e as repetições continuam guardadas; apagar todas é um botão à parte, com a pergunta.
import { it } from "node:test";
import assert from "node:assert/strict";
import { fakeHass, hostOf, render } from "./_lit.mjs";
import { SettingsScreen } from "../frontend/src/screens/settings.js";
import { colorById } from "../frontend/src/helpers/util.js";

const Panel = hostOf(SettingsScreen);

function screen(on, more = {}) {
  const p = new Panel(fakeHass({ "resolvia/recurring/clear": {} })), did = [];
  Object.assign(p, {
    _rules: [{ uid: "1", entity_id: "todo.casa", summary: "Regar a horta", days: 3 }, { uid: "2", entity_id: "todo.casa", summary: "Trocar o filtro", days: 90 }],
    _rulesOk: true,
    _repeatOn: () => on,
    _secHead: () => "",
    _searchField: () => "",
    _matches: () => true,
    _returnOf: () => "volta em 3 dias",
    _list: () => ({ id: "todo.casa", name: "Casa", color: colorById("grafite") }),
    _openSheet: (_kind, data) => did.push(["pergunta", data]),
    _closeSheet() {},
    _haptic() {},
    _showToast: (t) => did.push(["aviso", t]),
    _saveAppPrefs: (m) => did.push(["opção", m]),
    ...more,
  });
  return [p, did];
}

it("desligar e ligar só muda a opção", () => {
  const [p, did] = screen(true);
  const { html, fns } = render(p._renderRulesPanels());
  const change = fns[/data-on-change="(\d+)"/.exec(html)[1]];
  change({ target: { checked: false } });
  change({ target: { checked: true } });
  assert.deepEqual(did, [["opção", { repeat_on: false }], ["opção", { repeat_on: true }]]);
});

it("pausada, a tela diz que volta ao ligar e deixa apagar", () => {
  const { html } = render(screen(false)[0]._renderRulesPanels());
  assert.match(html, /Pausadas: voltam a repetir quando você ligar de novo\./);
  assert.match(html, /Apagar 2 repetições/);
  assert.match(html, /· pausada/);
  assert.doesNotMatch(render(screen(true)[0]._renderRulesPanels()).html, /[Pp]ausada|Apagar 2/);
});

it("apagar pergunta antes, e o aviso diz quantas", async () => {
  const [p, did] = screen(false);
  p._confirmClearRules();
  const [[kind, dialog]] = did;
  assert.deepEqual([kind, dialog.title, dialog.label], ["pergunta", "Apagar as repetições?", "Apagar 2 repetições"]);
  await dialog.run();
  assert.deepEqual(did.slice(1), [["aviso", "2 repetições apagadas"]], "a opção não muda");
});

it("sem resposta, diz que não apagou", async () => {
  const [p, did] = screen(false, { hass: { callWS: () => Promise.reject(new Error("fora do ar")) } });
  p._confirmClearRules();
  await did[0][1].run();
  assert.match(did[1][1], /^Não consegui apagar as repetições\./);
});
