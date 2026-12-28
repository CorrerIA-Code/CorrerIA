// tests/ui: a janela Lembrar alguém da ficha (frontend/src/screens/routines/lembrar.js): quem dá para lembrar, o que vai ao servidor e o que a pessoa
// lê quando não foi. Uma casa inventada. O aviso no celular está no tests/integration/saude.test.mjs.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, click, labels, fakeApi, hostOf } from "../_lit.mjs";
import { LembrarMixin } from "../../frontend/src/screens/routines/lembrar.js";
import { PALETTE, SEM_CONEXAO } from "../../frontend/src/helpers/util.js";

const ANA = { id: "person.ana", name: "Ana", phone: true, me: true };
const BETO = { id: "person.beto", name: "Beto", phone: true };

class Tela extends hostOf(LembrarMixin) {
  _openSubSheet(nome, form) {
    this._openSheet(nome, form);
  }
  _fechar() {
    this._closeSheet();
  }
  _pColor() {
    return PALETTE[0];
  }
}
/** Com a janela aberta pelo botão da ficha, e as pessoas já lidas. */
async function aberta(lembrar, gente = [ANA, BETO]) {
  const t = new Tela(fakeApi({ lembrar, lembrarPessoas: gente }));
  click(t._botaoLembrar({ key: "casa|r1|20261228", summary: "Regar as plantas" }), "Lembrar alguém");
  assert.match(text(t._renderLembrar()), /Regar as plantas Procurando as pessoas da casa…$/);
  await new Promise((ok) => setImmediate(ok));
  return t;
}

describe("Lembrar alguém", () => {
  it("um toque manda a quem se escolheu e fecha; para si mesmo, diz «seu celular»", async () => {
    const t = await aberta({});
    await click(t._renderLembrar(), "B Beto");
    assert.deepEqual(t.api.calls.at(-1), ["lembrar", "casa|r1|20261228", "person.beto"]);
    assert.deepEqual([t.toasts, t._sheet], [["O lembrete foi para o celular de Beto."], null]);
    const eu = await aberta({});
    await click(eu._renderLembrar(), "A Ana");
    assert.deepEqual(eu.toasts, ["O lembrete foi para o seu celular."]);
  });

  it("dois toques mandam um só; não foi: o porquê na janela, sem fechar", async () => {
    const t = await aberta(new Error("Beto recebeu este lembrete às 10:05."));
    const vai = t._lembra(BETO);
    await t._lembra(ANA);
    await vai;
    assert.equal(t.api.calls.filter(([n]) => n === "lembrar").length, 1);
    assert.match(text(t._renderLembrar()), /Beto recebeu este lembrete às 10:05\.$/);
    assert.equal(t._sheet, "lembrar");
    const rede = await aberta(new TypeError("Failed to fetch"));
    await rede._lembra(BETO);
    assert.ok(text(rede._renderLembrar()).endsWith(SEM_CONEXAO));
  });

  it("sem resposta, o Tentar de novo; quem não tem celular fica de fora, com o que fazer", async () => {
    const t = await aberta({}, new Error("x"));
    assert.match(text(t._renderLembrar()), /Não consegui ver as pessoas da casa\. Tentar de novo$/);
    t.api = fakeApi({ lembrarPessoas: [ANA, { ...BETO, phone: false }] });
    await click(t._renderLembrar(), "Tentar de novo");
    assert.deepEqual(labels(t._renderLembrar()), ["Fechar", "A Ana"]);
    assert.match(text(t._renderLembrar()), /Sem celular para Beto: ligue o celular à pessoa no Home Assistant\.$/);
    t._comCelular = [{ ...BETO, phone: false }];
    assert.match(text(t._renderLembrar()), /Ninguém da casa tem o celular ligado/);
    t._comCelular = [];
    assert.match(text(t._renderLembrar()), /Nenhuma pessoa da casa no Home Assistant\.$/);
  });
});
