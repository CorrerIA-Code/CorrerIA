// Configurações › Dados, só o que é do MemorIA (frontend/src/screens/data.js): importar um backup ou arquivos de texto, trazer um apagado de volta,
// restaurar, começar do zero e voltar uma folha a uma versão dela; e o que a pessoa lê quando o servidor recusa. Uma casa inventada. O que é igual nos
// três apps está no screen-data.test.mjs.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, click, labels } from "./_lit.mjs";
import { with_ } from "./_screen.mjs";

const { DataScreen } = await import("../frontend/src/screens/data.js");
const AT = new Date(2026, 10, 20, 9, 5).getTime();
const error = (text, code) => Object.assign(new Error(text), { code });

class Tab extends with_(DataScreen) {
  constructor(responses) {
    super(responses);
    this.foi = [];
    this._data = { blocks: [{ id: "casa", name: "Casa" }], pages: [{ id: "p1", block: "casa", text: "agora" }, { id: "p2", block: "casa", text: "x" }], categories: [], app: {} };
    for (const n of ["_go", "_openPage", "_onEvent", "_confirms", "_putSheet", "_restoreText"]) this[n] = (...a) => void this.foi.push([n, ...a]);
    this._openConfirm = (f) => this._openSheet("confirm", f);
    this._openSubSheet = (n, f) => this._openSheet(n, f);
    this._flushSave = async () => {};
  }
  _page(id) {
    return this._data.pages.find((p) => p.id === id);
  }
  de(name) {
    return this.foi.filter(([n]) => n === name).map(([, ...a]) => a);
  }
  /** Confirma a pergunta que está aberta; devolve o que ela dizia. */
  async confirma(button) {
    const question = text(this._renderConfirm());
    await click(this._renderConfirm(), button);
    return question;
  }
}
const file = (name, content = "", type = "") => ({ name, type, arrayBuffer: async () => new TextEncoder().encode(content).buffer });
const chooses = (t, ...files) => t._onImportFile({ target: { files, value: "x" } });

describe("importar um backup", () => {
  it("pergunta com o nome do arquivo, troca tudo e diz quanto veio", async () => {
    const t = new Tab({ importFile: { blocks: 2, pages: 1 } });
    const f = file("casa.zip");
    chooses(t, f);
    assert.match(await t.confirma("Importar"), /^Importar arquivo\? Os blocos e folhas de agora são trocados pelos de “casa\.zip”\. Antes, o MemorIA guarda uma cópia/);
    assert.deepEqual([t.pedidos, t.toasts, t._sheet], [[["importFile", f]], ["Importado: 2 blocos e 1 folha"], null]);
  });

  it("recusado: a frase inteira de quem não administra, ou o que não deu", async () => {
    for (const [e, says] of [[error("Só quem administra importa.", "unauthorized"), "Só quem administra importa."], [error("O arquivo está cortado."), "Não consegui importar. O arquivo está cortado."]]) {
      const t = new Tab({ importFile: e });
      chooses(t, file("casa.json"));
      await t.confirma("Importar");
      assert.deepEqual(t.toasts, [says]);
    }
  });

  it("sem escolher nada, nada; misturado com textos, diz o que pode", () => {
    const t = new Tab({});
    chooses(t);
    chooses(t, file("casa.zip"), file("feira.txt"));
    assert.deepEqual([t.sheets, t.toasts], [[], ["Escolha um backup sozinho ou só arquivos de texto."]]);
  });
});

describe("importar arquivos de texto", () => {
  it("mostra os blocos que vão entrar, traz e leva a eles", async () => {
    const t = new Tab({ importTexts: { blocks: 1, pages: 2 } });
    await chooses(t, file("Feira.md", "## Frutas\nbanana\n\n## Verduras\ncouve"));
    assert.equal(t._sheet, "textos");
    assert.match(text(t._renderTexts()), /^Trazer anotações .*Feira 2 folhas · Frutas, Verduras Cancelar Trazer 1 bloco$/);
    await click(t._renderTexts(), "Trazer 1 bloco");
    assert.deepEqual(t.pedidos, [["importTexts", [{ nome: "Feira.md", texto: "## Frutas\nbanana\n\n## Verduras\ncouve" }]]]);
    assert.deepEqual([t._sheet, t.toasts], [null, ["1 bloco novo, com 2 folhas"]]);
    t.undos[0].run();
    assert.deepEqual(t.de("_go"), [["/blocos"]]);
  });

  it("enquanto traz, o botão diz e não aceita outro toque; a falha deixa a janela aberta", async () => {
    const t = new Tab({ importTexts: error("Sem conexão com o servidor.", "unavailable") });
    await chooses(t, file("feira.txt", "banana", "text/plain"));
    const goes = t._bringsTexts();
    assert.match(text(t._renderTexts()), /Trazendo…$/);
    await t._bringsTexts();
    await goes;
    assert.equal(t.pedidos.length, 1);
    assert.deepEqual([t._sheet, t._form.busy, t.toasts], ["textos", false, ["Sem conexão com o servidor."]]);
    const o = new Tab({ importTexts: error("O disco está cheio.") });
    await chooses(o, file("feira.txt", "banana"));
    await o._bringsTexts();
    assert.deepEqual(o.toasts, ["Não consegui trazer. O disco está cheio."]);
    let didClose = 0;
    o._requestClose = () => didClose++;
    click(o._renderTexts(), "Cancelar");
    assert.equal(didClose, 1);
  });

  it("o que não é texto e o vazio: diz, sem abrir a janela", async () => {
    const t = new Tab({});
    await chooses(t, file("foto.txt", "a\u0000b"));
    await chooses(t, file("vazio.txt", "  \n "));
    assert.deepEqual([t.sheets, t.toasts], [[], ["“foto.txt” não é um arquivo de texto.", "Nenhum texto nesses arquivos."]]);
  });
});

describe("trazer de volta um apagado", () => {
  const SHEET = { id: "f9", tipo: "folha", nome: "Senha do portão", bloco: "Casa", em: AT };
  const BLOCK = { id: "b9", tipo: "bloco", nome: "Viagem", folhas: 2, em: AT };
  const back = { block: { id: "casa", name: "Casa" }, pages: [] };

  it("a folha volta ao bloco dela, e o Ver abre; o bloco volta com as folhas", async () => {
    const t = new Tab({ apagados: [SHEET, BLOCK], voltaApagado: back });
    await t._openDeleted();
    assert.match(text(t._renderDeleted()), /Senha do portão Casa · 20\/11\/2026 às 09:05 .*Viagem Bloco com 2 folhas · 20\/11\/2026/);
    await click(t._renderDeleted(), "Trazer de volta: Senha do portão");
    await click(t._renderDeleted(), "Trazer de volta: Viagem");
    assert.deepEqual(t.toasts, ["Folha de volta ao bloco Casa", "Bloco de volta aos blocos"]);
    assert.deepEqual(t.de("_onEvent")[0], [{ kind: "block_restored", ...back }], "a tela já mostra, sem esperar o servidor");
    t.undos.forEach((u) => u.run());
    assert.deepEqual(t.de("_openPage"), [["casa", "f9"], ["casa", null]]);
    assert.deepEqual(t.pedidos.map(([n]) => n), ["apagados", "voltaApagado", "apagados", "voltaApagado", "apagados"], "a lista vem de novo");
  });

  it("não deu: o porquê, e a lista vem de novo", async () => {
    const t = new Tab({ apagados: [SHEET], voltaApagado: new Error("Essa folha já voltou.") });
    await t._openDeleted();
    await t._bringsBack(SHEET);
    assert.deepEqual([t.toasts, t.pedidos.length], [["Essa folha já voltou."], 3]);
  });
});

describe("restaurar e começar do zero", () => {
  it("cada um pergunta, com a data, e diz quando termina", async () => {
    const t = new Tab({ restoreBackup: { pages: 3 }, restoreVersion: {}, eraseAll: {} });
    t._confirmRestoreBackup({ name: "b.zip", date: AT });
    assert.match(await t.confirma("Restaurar"), /pelos do backup de 20\/11\/2026 às 09:05\./);
    t._confirmRestoreVersion({ name: "v.json", when: AT });
    assert.match(await t.confirma("Restaurar"), /pelos de 20\/11\/2026 às 09:05\./);
    t._confirmErase();
    assert.match(await t.confirma("Apagar tudo"), /Saem 1 bloco e 2 folhas\. Uma cópia fica guardada/);
    assert.deepEqual(t.pedidos, [["restoreBackup", "b.zip"], ["restoreVersion", "v.json"], ["eraseAll"]]);
    assert.deepEqual(t.toasts, ["Backup restaurado: 3 folhas", "Versão restaurada", "Tudo apagado. Uma cópia ficou em Versões anteriores."]);
  });

  it("recusados, o porquê do servidor", async () => {
    const t = new Tab({ restoreBackup: new Error("a"), restoreVersion: new Error("b"), eraseAll: new Error("c") });
    t._confirmRestoreBackup({ name: "b", date: AT });
    await t.confirma("Restaurar");
    t._confirmRestoreVersion({ name: "v", when: AT });
    await t.confirma("Restaurar");
    t._confirmErase();
    await t.confirma("Apagar tudo");
    assert.deepEqual(t.toasts, ["a", "b", "c"]);
  });
});

describe("as versões de uma folha", () => {
  const V = { em: AT, text: "como era" };
  it("voltar a uma guarda, avisa e deixa desfazer", async () => {
    const newOne = { id: "p1", block: "casa", text: "como era" };
    const t = new Tab({ versoesDaFolha: [V], voltarFolha: newOne });
    await t._openSheetVersions("p1");
    assert.deepEqual(labels(t._renderSheetVersions()), ["Fechar", "Voltar a esta"]);
    await click(t._renderSheetVersions(), "Voltar a esta");
    assert.deepEqual(t.pedidos.at(-1), ["voltarFolha", "p1", AT]);
    assert.deepEqual([t.de("_confirms"), t.de("_putSheet"), t.toasts, t._sheet], [[[newOne]], [[newOne]], ["Folha como estava em 20/11/2026 às 09:05"], null]);
    t.undos[0].run();
    assert.deepEqual(t.de("_restoreText"), [["p1", "agora", "como era", "Folha como estava antes"]]);
  });

  it("não deu: diz, e a janela continua", async () => {
    const t = new Tab({ versoesDaFolha: [V], voltarFolha: new Error("Essa versão saiu.") });
    await t._openSheetVersions("p1");
    await t._rollbackVersion("p1", V);
    assert.deepEqual([t.toasts, t._sheet], [["Essa versão saiu."], "folhaversoes"]);
  });
});

describe("a resposta que demora, com outra janela já aberta", () => {
  const writing = (t) => t._openSheet("new", { step: "text", text: "escrevendo outra folha" });
  const stays = (t) => assert.deepEqual([t._sheet, t._form.text], ["new", "escrevendo outra folha"]);
  it("voltar a uma versão e trazer arquivos de texto não fecham a janela em que a pessoa escreve", async () => {
    const t = new Tab({ versoesDaFolha: [{ em: AT, text: "como era" }], voltarFolha: { id: "p1", block: "casa", text: "como era" }, importTexts: { blocks: 1, pages: 1 } });
    await t._openSheetVersions("p1");
    const back = t._rollbackVersion("p1", { em: AT });
    writing(t);
    await back;
    stays(t);
    await chooses(t, file("feira.txt", "banana"));
    const brings = t._bringsTexts();
    writing(t);
    await brings;
    stays(t);
    assert.deepEqual(t.toasts, ["Folha como estava em 20/11/2026 às 09:05", "1 bloco novo, com 1 folha"]);
  });

  it("as versões de uma folha não aparecem na janela de outra", async () => {
    let first;
    const t = new Tab({ versoesDaFolha: (id) => (id === "p1" ? new Promise((ok) => (first = () => ok([{ em: AT, text: "da primeira" }]))) : []) });
    const slow = t._openSheetVersions("p1");
    await new Promise((ok) => setImmediate(ok));
    await t._openSheetVersions("p2");
    first();
    await slow;
    assert.deepEqual([t._form.page, t._form.list], ["p2", []]);
  });
});

describe("o nome e o ícone das janelas (core/labels.js)", () => {
  it("cada título com o ícone dele, e o horário digitado sem os dois pontos", async () => {
    const { sheetIc, typedTime } = await import("../frontend/src/core/labels.js");
    const iconList = { "Nova folha": "plus", "Folha de hoje": "notebook-text", "Alterar 3 blocos": "pencil", "Ajustes do bloco": "sliders-horizontal", "Receita da internet": "chef-hat", Falar: "mic", Backups: "archive", "Outra coisa": "notebook" };
    for (const [title, ic] of Object.entries(iconList)) assert.equal(sheetIc(title), ic, title);
    assert.equal(sheetIc(), "notebook");
    assert.deepEqual(["0710", "7h10", "7", "", "12345", null].map(typedTime), ["07:10", "7:10", "7", "", "12:34", ""]);
  });
});
