// tests/ui: O Copiar código do boleto e do Pix nas Contas a pagar e na ficha da conta: só o que o GerencIA manda e falta pagar; o aviso do que não
// bate; sem a área de transferência, o campo escondido. Códigos, nomes e valores inventados.
import { at } from "../helpers.mjs";
import "../_lit.mjs";
import { describe, it, afterEach } from "node:test";
import assert from "node:assert/strict";
import { text, render, fakeApi, hostOf } from "../_lit.mjs";
import { CarMixin } from "../../frontend/src/screens/family/car-ui.js";
import { HowMixin } from "../../frontend/src/screens/routines/how-to-ui.js";
import { ModelsMixin } from "../../frontend/src/screens/routines/models.js";
import { RewardsMixin } from "../../frontend/src/screens/score/rewards.js";

const CODE_ID = "0019" + "1".repeat(43);
const account = (more) => ({ id: "l1", tipo: "conta", descricao: "Curso de violão", valor: 120, vencimento: "2026-11-12", pago: false, categoria: "Lazer", conta: "", ...more });
class App extends hostOf(ModelsMixin, RewardsMixin, CarMixin, HowMixin) {
  constructor(c) {
    super(fakeApi());
    this._home = { meds: [], routines: [], bills: [], maint: [], checks: {}, people: [], caregivers: [], gerencia: { ligado: true, contas: [c] }, score: null };
    this._app_ = {};
    this._now = at(2026, 11, 11, 9).getTime();
    this._form = { b: { id: c.id, source: "gerencia", c } };
    this.avisos = [];
  }
  _showToast(t) { this.avisos.push(t); }
  _profileHead(_ic, title) { return title; }
}
const stashes = { navigator: Object.getOwnPropertyDescriptor(globalThis, "navigator"), window: globalThis.window, document: globalThis.document };
afterEach(() => {
  if (stashes.navigator) Object.defineProperty(globalThis, "navigator", stashes.navigator);
  globalThis.window = stashes.window;
  globalThis.document = stashes.document;
});
const by = (name, value) => Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });

describe("Copiar código do boleto", () => {
  it("shows the button and the warning only for what is still to pay and has a code", () => {
    const app = new App(account({ codigo: CODE_ID, codigo_aviso: "Confira antes de pagar: o código é de R$ 123,45." }));
    assert.match(text(app._renderBillSheet()), /Confira antes de pagar: o código é de R\$ 123,45\.[\s\S]*Copiar código/);
    assert.match(render(app._renderCode(app._form.b.c, "bill-code")).html, /bill-code/);
    const correct = text(new App(account({ codigo: CODE_ID }))._renderBillSheet());
    assert.match(correct, /Copiar código/);
    assert.doesNotMatch(correct, /Confira/);
    for (const c of [account(), account({ codigo: CODE_ID, pago: true })]) assert.doesNotMatch(text(new App(c)._renderBillSheet()), /Copiar código/);
  });

  it("copies with the clipboard and, over http, with a hidden field", async () => {
    const app = new App(account({ codigo: CODE_ID }));
    const didCopy = [];
    by("window", { isSecureContext: true });
    by("navigator", { clipboard: { writeText: async (t) => didCopy.push(t) } });
    await app._copyCode(CODE_ID);
    let inside = 0;
    let goes = true;
    by("window", { isSecureContext: false });
    by("document", {
      createElement: () => ({ style: {}, select() { didCopy.push(this.value); }, remove() { inside -= 1; } }),
      body: { append() { inside += 1; } },
      execCommand: () => goes,
    });
    await app._copyCode(CODE_ID);
    assert.deepEqual([didCopy, inside], [[CODE_ID, CODE_ID], 0]);
    goes = false;
    await app._copyCode(CODE_ID);
    assert.deepEqual(app.avisos, ["Código copiado. Cole no app do banco.", "Código copiado. Cole no app do banco.", "Não consegui copiar. Copie o código na conta, no GerencIA."]);
  });
});
