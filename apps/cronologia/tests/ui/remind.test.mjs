// tests/ui: a janela Lembrar alguém da ficha (frontend/src/screens/routines/remind.js): quem dá para lembrar, o que vai ao servidor e o que a pessoa
// lê quando não foi. Uma casa inventada. O aviso no celular está no tests/integration/health.test.mjs.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, click, labels, fakeApi, hostOf } from "../_lit.mjs";
import { RememberMixin } from "../../frontend/src/screens/routines/remind.js";
import { PALETTE, NO_CONNECTION } from "../../frontend/src/helpers/util.js";

const ANA = { id: "person.ana", name: "Ana", phone: true, me: true };
const BETO = { id: "person.beto", name: "Beto", phone: true };

class Screen extends hostOf(RememberMixin) {
  _openSubSheet(name, form) {
    this._openSheet(name, form);
  }
  _requestClose() {
    this._closeSheet();
  }
  _pColor() {
    return PALETTE[0];
  }
}
/** Com a janela aberta pelo botão da ficha, e as pessoas já lidas. */
async function opened(remember, folks = [ANA, BETO]) {
  const t = new Screen(fakeApi({ lembrar: remember, lembrarPessoas: folks }));
  click(t._rememberButton({ key: "casa|r1|20261228", summary: "Regar as plantas" }), "Lembrar alguém");
  assert.match(text(t._renderRemember()), /Regar as plantas Procurando as pessoas da casa…$/);
  await new Promise((ok) => setImmediate(ok));
  return t;
}

describe("Lembrar alguém", () => {
  it("um toque manda a quem se escolheu e fecha; para si mesmo, diz «seu celular»", async () => {
    const t = await opened({});
    await click(t._renderRemember(), "B Beto");
    assert.deepEqual(t.api.calls.at(-1), ["lembrar", "casa|r1|20261228", "person.beto"]);
    assert.deepEqual([t.toasts, t._sheet], [["O lembrete foi para o celular de Beto."], null]);
    const me = await opened({});
    await click(me._renderRemember(), "A Ana");
    assert.deepEqual(me.toasts, ["O lembrete foi para o seu celular."]);
  });

  it("dois toques mandam um só; não foi: o porquê na janela, sem fechar", async () => {
    const t = await opened(new Error("Beto recebeu este lembrete às 10:05."));
    const goes = t._remember(BETO);
    await t._remember(ANA);
    await goes;
    assert.equal(t.api.calls.filter(([n]) => n === "lembrar").length, 1);
    assert.match(text(t._renderRemember()), /Beto recebeu este lembrete às 10:05\.$/);
    assert.equal(t._sheet, "lembrar");
    const network = await opened(new TypeError("Failed to fetch"));
    await network._remember(BETO);
    assert.ok(text(network._renderRemember()).endsWith(NO_CONNECTION));
  });

  it("sem resposta, o Tentar de novo; quem não tem celular fica de fora, com o que fazer", async () => {
    const t = await opened({}, new Error("x"));
    assert.match(text(t._renderRemember()), /Não consegui ver as pessoas da casa\. Tentar de novo$/);
    t.api = fakeApi({ lembrarPessoas: [ANA, { ...BETO, phone: false }] });
    await click(t._renderRemember(), "Tentar de novo");
    assert.deepEqual(labels(t._renderRemember()), ["Fechar", "A Ana"]);
    assert.match(text(t._renderRemember()), /Sem celular para Beto: ligue o celular à pessoa no Home Assistant\.$/);
    t._comCelular = [{ ...BETO, phone: false }];
    assert.match(text(t._renderRemember()), /Ninguém da casa tem o celular ligado/);
    t._comCelular = [];
    assert.match(text(t._renderRemember()), /Nenhuma pessoa da casa no Home Assistant\.$/);
  });
});
