// A janela Lembrar alguém (frontend/src/components/remind.js), sem navegador: quando o botão aparece, quem dá para lembrar, o que vai ao servidor e
// o que a pessoa lê quando não foi. Uma casa inventada. O aviso no celular está no remind.test.mjs.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, click, labels } from "./_lit.mjs";
import { with_ } from "./_screen.mjs";

const { RememberMixin } = await import("../frontend/src/components/remind.js");
const { keyOf } = await import("../frontend/src/helpers/util.js");
const ANA = { id: "person.ana", name: "Ana", phone: true, me: true };
const BETO = { id: "person.beto", name: "Beto", phone: true };
const GARBAGE = { uid: "u1", summary: "Tirar o lixo", status: "needs_action" };

class Screen extends with_(RememberMixin) {
  constructor(response, folks = [ANA, BETO]) {
    super({ "resolvia/lembrar": response });
    this.gente = folks;
    this.leituras = 0;
    this._prefsRemote = true;
    this._form = { mode: "edit", listId: "todo.casa", key: keyOf(GARBAGE) };
    this._openSubSheet = (n, f) => this._openSheet(n, f);
    this._requestClose = () => this._closeSheet();
  }
  _list(id) {
    return id === "todo.casa" ? { id, items: [GARBAGE, { ...GARBAGE, uid: "u2", summary: "Varrer", status: "completed" }] } : null;
  }
  _loadAlertPeople() {
    this.leituras++;
    this._alertPeople = this.gente;
  }
  _personColor() {
    return "";
  }
  get botao() {
    return labels(this._rememberButton(this._form));
  }
}
/** Com a janela aberta pelo botão do item. */
const opened = (...a) => {
  const t = new Screen(...a);
  click(t._rememberButton(t._form), "Lembrar alguém");
  return t;
};

describe("o botão, na janela do item", () => {
  it("só num item que ainda falta, e com o servidor do app", () => {
    const t = new Screen();
    assert.deepEqual(t.botao, ["Lembrar alguém"]);
    t._form = { ...t._form, key: keyOf({ uid: "u2", summary: "Varrer" }) };
    assert.deepEqual(t.botao, [], "o já feito");
    t._openRemember();
    assert.deepEqual(t.sheets, [], "concluído em outro aparelho com a janela aberta: não abre");
    t._form = { mode: "add", listId: "todo.casa" };
    assert.deepEqual(t.botao, [], "um item novo");
    t._form = { mode: "edit", listId: "todo.casa", key: keyOf(GARBAGE) };
    t._prefsRemote = false;
    assert.deepEqual(t.botao, []);
  });
});

describe("a janela", () => {
  it("cada pessoa com celular; um toque manda e fecha", async () => {
    const t = opened({});
    assert.match(text(t._renderRemember()), /^Lembrar alguém Tirar o lixo A Ana B Beto$/);
    await click(t._renderRemember(), "B Beto");
    assert.deepEqual(t.pedidos, [["resolvia/lembrar", { entity_id: "todo.casa", uid: "u1", para: "person.beto" }]]);
    assert.deepEqual([t.toasts, t._sheet], [["O lembrete foi para o celular de Beto."], null]);
    const me = opened({});
    await click(me._renderRemember(), "A Ana");
    assert.deepEqual(me.toasts, ["O lembrete foi para o seu celular."]);
  });

  it("dois toques seguidos mandam um só", async () => {
    const t = opened({});
    const goes = t._remember(BETO);
    await t._remember(ANA);
    await goes;
    assert.equal(t.pedidos.length, 1);
  });

  it("não foi: o porquê na própria janela, e dá para tentar de novo", async () => {
    const t = opened(new Error("Beto recebeu este lembrete às 10:05. Outro, só depois das 11:05."));
    await click(t._renderRemember(), "B Beto");
    assert.match(text(t._renderRemember()), /Outro, só depois das 11:05\.$/);
    assert.deepEqual([t._sheet, t._form.indo, t.toasts], ["lembrar", "", []]);
    const f = opened(new Error("tarde"));
    const goes = f._remember(BETO);
    f._closeSheet();
    f._form = null;
    await goes;
    assert.equal(f._form, null, "fechada no meio, nada volta");
  });

  it("procurando; sem resposta, o Tentar de novo; quem não tem celular, e como ligar", () => {
    const t = opened({}, undefined);
    t._alertPeople = undefined;
    assert.match(text(t._renderRemember()), /Procurando as pessoas da casa…$/);
    t._alertPeople = null;
    click(t._renderRemember(), "Tentar de novo");
    assert.equal(t.leituras, 2);
    const s = opened({}, [ANA, { ...BETO, phone: false }]);
    assert.match(text(s._renderRemember()), /Sem celular para Beto: ligue o celular à pessoa no Home Assistant\.$/);
    assert.doesNotMatch(text(s._renderRemember()), /B Beto/);
  });
});
