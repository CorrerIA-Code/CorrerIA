// MemorIA 1.129.4: a lista de uma janela de Dados que não veio diz o porquê, com o Tentar de novo na mesma janela. Antes, sem
// resposta, o Ver backups dizia que a pasta não deixa gravar, e as outras três mostravam a mensagem crua, sem saída.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, text } from "./_lit.mjs";

const { html } = await import("../frontend/vendor/lit-all.min.js");
const { DataScreen } = await import("../frontend/src/screens/data.js");

const error = (text, code) => Object.assign(new Error(text), { code });

/** A tela, com o que o servidor responde a cada pedido: um erro ou a lista. */
function screen(responses) {
  const answers = async () => {
    const r = responses.shift();
    if (r instanceof Error) throw r;
    return r;
  };
  const t = Object.assign(new (DataScreen(class {}))(), {
    _backups: null,
    _openSheet: (name, form) => ((t._sheet = name), (t._form = form)),
    _openSubSheet: (name, form) => t._openSheet(name, form),
    _setForm: (m) => (t._form = { ...t._form, ...m }),
    _flushSave: async () => {},
    _dateTime: (d) => d,
    _sheetHead: (title) => html`<h3>${title}</h3>`,
    requestUpdate() {},
    api: { backups: answers, versions: answers, apagados: answers, versoesDaFolha: answers },
  });
  return t;
}
const occasion = () => new Promise((r) => setImmediate(r));

const DIALOGS = [
  ["Backups", "_openBackups", "_renderBackups", { available: true, backups: [] }, "Nenhum backup. Toque em Criar backup."],
  ["Versões anteriores", "_openVersions", "_renderVersions", [], "Nenhuma versão anterior."],
  ["Apagados", "_openDeleted", "_renderDeleted", [], "Nada apagado nos últimos 30 dias."],
  ["Versões desta folha", "_openSheetVersions", "_renderSheetVersions", [], "Nenhuma versão desta folha."],
];

describe("a lista de Dados que não veio", () => {
  for (const [title, opens, draws, blank, nothingVal] of DIALOGS)
    it(`${title}: o porquê, e o Tentar de novo lê outra vez na mesma janela`, async () => {
      const t = screen([error("Failed", "disconnected"), error("Falhou"), blank]);
      await t[opens]("p1");
      assert.equal(text(t[draws]()), `${title} Sem conexão com o Home Assistant. Tentar de novo`);
      click(t[draws](), "Tentar de novo");
      assert.match(text(t[draws]()), /Carregando…/);
      await occasion();
      assert.equal(text(t[draws]()), `${title} O MemorIA não respondeu. Tentar de novo`);
      click(t[draws](), "Tentar de novo");
      await occasion();
      assert.ok(text(t[draws]()).startsWith(`${title} ${nothingVal}`), text(t[draws]()));
    });

  it("o motivo que o servidor deu fica, sem trocar pela frase da família", async () => {
    const t = screen([error("A folha foi apagada em outro aparelho", "gone")]);
    await t._openSheetVersions("p1");
    assert.equal(text(t._renderSheetVersions()), "Versões desta folha A folha foi apagada em outro aparelho Tentar de novo");
  });

  it("a pasta que não deixa gravar continua com o aviso dela, sem o Tentar de novo", async () => {
    const t = screen([{ available: false, backups: [] }]);
    await t._openBackups();
    assert.match(text(t._renderBackups()), /^Backups O MemorIA não consegue gravar na pasta do Home Assistant onde ficam os backups\. /);
    assert.doesNotMatch(text(t._renderBackups()), /Tentar de novo/);
  });

  it("a janela fechada antes da resposta não muda a que abriu depois", async () => {
    const t = screen([[], error("Falhou")]);
    const p = t._openDeleted();
    t._openSheet("outra", { nome: "x" });
    await p;
    assert.deepEqual(t._form, { nome: "x" });
    const q = t._openVersions();
    t._openSheet("outra", { nome: "x" });
    await q;
    assert.deepEqual(t._form, { nome: "x" });
  });
});
