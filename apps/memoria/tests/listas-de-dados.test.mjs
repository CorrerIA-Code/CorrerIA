// MemorIA 1.129.4: a lista de uma janela de Dados que não veio diz o porquê, com o Tentar de novo na mesma janela. Antes, sem
// resposta, o Ver backups dizia que a pasta não deixa gravar, e as outras três mostravam a mensagem crua, sem saída.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, text } from "./_lit.mjs";

const { html } = await import("../frontend/vendor/lit-all.min.js");
const { DataScreen } = await import("../frontend/src/screens/data.js");

const erro = (texto, code) => Object.assign(new Error(texto), { code });

/** A tela, com o que o servidor responde a cada pedido: um erro ou a lista. */
function tela(respostas) {
  const responde = async () => {
    const r = respostas.shift();
    if (r instanceof Error) throw r;
    return r;
  };
  const t = Object.assign(new (DataScreen(class {}))(), {
    _backups: null,
    _openSheet: (nome, form) => ((t._sheet = nome), (t._form = form)),
    _openSubSheet: (nome, form) => t._openSheet(nome, form),
    _setForm: (m) => (t._form = { ...t._form, ...m }),
    _flushSave: async () => {},
    _dateTime: (d) => d,
    _sheetHead: (titulo) => html`<h3>${titulo}</h3>`,
    requestUpdate() {},
    api: { backups: responde, versions: responde, apagados: responde, versoesDaFolha: responde },
  });
  return t;
}
const vez = () => new Promise((r) => setImmediate(r));

const JANELAS = [
  ["Backups", "_openBackups", "_renderBackups", { available: true, backups: [] }, "Nenhum backup. Toque em Criar backup."],
  ["Versões anteriores", "_openVersions", "_renderVersions", [], "Nenhuma versão anterior."],
  ["Apagados", "_openApagados", "_renderApagados", [], "Nada apagado nos últimos 30 dias."],
  ["Versões desta folha", "_openVersoesDaFolha", "_renderVersoesDaFolha", [], "Nenhuma versão desta folha."],
];

describe("a lista de Dados que não veio", () => {
  for (const [titulo, abre, desenha, vazia, nada] of JANELAS)
    it(`${titulo}: o porquê, e o Tentar de novo lê outra vez na mesma janela`, async () => {
      const t = tela([erro("Failed", "disconnected"), erro("Falhou"), vazia]);
      await t[abre]("p1");
      assert.equal(text(t[desenha]()), `${titulo} Sem conexão com o Home Assistant. Tentar de novo`);
      click(t[desenha](), "Tentar de novo");
      assert.match(text(t[desenha]()), /Carregando…/);
      await vez();
      assert.equal(text(t[desenha]()), `${titulo} O MemorIA não respondeu. Tentar de novo`);
      click(t[desenha](), "Tentar de novo");
      await vez();
      assert.ok(text(t[desenha]()).startsWith(`${titulo} ${nada}`), text(t[desenha]()));
    });

  it("o motivo que o servidor deu fica, sem trocar pela frase da família", async () => {
    const t = tela([erro("A folha foi apagada em outro aparelho", "gone")]);
    await t._openVersoesDaFolha("p1");
    assert.equal(text(t._renderVersoesDaFolha()), "Versões desta folha A folha foi apagada em outro aparelho Tentar de novo");
  });

  it("a pasta que não deixa gravar continua com o aviso dela, sem o Tentar de novo", async () => {
    const t = tela([{ available: false, backups: [] }]);
    await t._openBackups();
    assert.match(text(t._renderBackups()), /^Backups O MemorIA não consegue gravar na pasta do Home Assistant onde ficam os backups\. /);
    assert.doesNotMatch(text(t._renderBackups()), /Tentar de novo/);
  });

  it("a janela fechada antes da resposta não muda a que abriu depois", async () => {
    const t = tela([[], erro("Falhou")]);
    const p = t._openApagados();
    t._openSheet("outra", { nome: "x" });
    await p;
    assert.deepEqual(t._form, { nome: "x" });
    const q = t._openVersions();
    t._openSheet("outra", { nome: "x" });
    await q;
    assert.deepEqual(t._form, { nome: "x" });
  });
});
