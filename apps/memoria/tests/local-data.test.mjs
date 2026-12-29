// Configurações › Dados, só o que é do MemorIA (frontend/src/screens/data.js): importar um backup ou arquivos de texto, trazer um apagado de volta,
// restaurar, começar do zero e voltar uma folha a uma versão dela; e o que a pessoa lê quando o servidor recusa. Uma casa inventada. O que é igual nos
// três apps está no screen-data.test.mjs.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, click, labels } from "./_lit.mjs";
import { com } from "./_screen.mjs";

const { DataScreen } = await import("../frontend/src/screens/data.js");
const EM = new Date(2026, 10, 20, 9, 5).getTime();
const erro = (texto, code) => Object.assign(new Error(texto), { code });

class Aba extends com(DataScreen) {
  constructor(respostas) {
    super(respostas);
    this.foi = [];
    this._data = { blocks: [{ id: "casa", name: "Casa" }], pages: [{ id: "p1", block: "casa", text: "agora" }, { id: "p2", block: "casa", text: "x" }], categories: [], app: {} };
    for (const n of ["_go", "_openPage", "_onEvent", "_confirma", "_poeFolha", "_voltaTexto"]) this[n] = (...a) => void this.foi.push([n, ...a]);
    this._openConfirm = (f) => this._openSheet("confirm", f);
    this._openSubSheet = (n, f) => this._openSheet(n, f);
    this._flushSave = async () => {};
  }
  _page(id) {
    return this._data.pages.find((p) => p.id === id);
  }
  de(nome) {
    return this.foi.filter(([n]) => n === nome).map(([, ...a]) => a);
  }
  /** Confirma a pergunta que está aberta; devolve o que ela dizia. */
  async confirma(botao) {
    const pergunta = text(this._renderConfirm());
    await click(this._renderConfirm(), botao);
    return pergunta;
  }
}
const arquivo = (name, conteudo = "", type = "") => ({ name, type, arrayBuffer: async () => new TextEncoder().encode(conteudo).buffer });
const escolhe = (t, ...files) => t._onImportFile({ target: { files, value: "x" } });

describe("importar um backup", () => {
  it("pergunta com o nome do arquivo, troca tudo e diz quanto veio", async () => {
    const t = new Aba({ importFile: { blocks: 2, pages: 1 } });
    const f = arquivo("casa.zip");
    escolhe(t, f);
    assert.match(await t.confirma("Importar"), /^Importar arquivo\? Os blocos e folhas de agora são trocados pelos de “casa\.zip”\. Antes, o MemorIA guarda uma cópia/);
    assert.deepEqual([t.pedidos, t.toasts, t._sheet], [[["importFile", f]], ["Importado: 2 blocos e 1 folha"], null]);
  });

  it("recusado: a frase inteira de quem não administra, ou o que não deu", async () => {
    for (const [e, diz] of [[erro("Só quem administra importa.", "unauthorized"), "Só quem administra importa."], [erro("O arquivo está cortado."), "Não consegui importar. O arquivo está cortado."]]) {
      const t = new Aba({ importFile: e });
      escolhe(t, arquivo("casa.json"));
      await t.confirma("Importar");
      assert.deepEqual(t.toasts, [diz]);
    }
  });

  it("sem escolher nada, nada; misturado com textos, diz o que pode", () => {
    const t = new Aba({});
    escolhe(t);
    escolhe(t, arquivo("casa.zip"), arquivo("feira.txt"));
    assert.deepEqual([t.sheets, t.toasts], [[], ["Escolha um backup sozinho ou só arquivos de texto."]]);
  });
});

describe("importar arquivos de texto", () => {
  it("mostra os blocos que vão entrar, traz e leva a eles", async () => {
    const t = new Aba({ importTexts: { blocks: 1, pages: 2 } });
    await escolhe(t, arquivo("Feira.md", "## Frutas\nbanana\n\n## Verduras\ncouve"));
    assert.equal(t._sheet, "textos");
    assert.match(text(t._renderTextos()), /^Trazer anotações .*Feira 2 folhas · Frutas, Verduras Cancelar Trazer 1 bloco$/);
    await click(t._renderTextos(), "Trazer 1 bloco");
    assert.deepEqual(t.pedidos, [["importTexts", [{ nome: "Feira.md", texto: "## Frutas\nbanana\n\n## Verduras\ncouve" }]]]);
    assert.deepEqual([t._sheet, t.toasts], [null, ["1 bloco novo, com 2 folhas"]]);
    t.undos[0].run();
    assert.deepEqual(t.de("_go"), [["/blocos"]]);
  });

  it("enquanto traz, o botão diz e não aceita outro toque; a falha deixa a janela aberta", async () => {
    const t = new Aba({ importTexts: erro("Passou de 500 blocos.", "limite") });
    await escolhe(t, arquivo("feira.txt", "banana", "text/plain"));
    const vai = t._trazTextos();
    assert.match(text(t._renderTextos()), /Trazendo…$/);
    await t._trazTextos();
    await vai;
    assert.equal(t.pedidos.length, 1);
    assert.deepEqual([t._sheet, t._form.busy, t.toasts], ["textos", false, ["Passou de 500 blocos."]]);
    const o = new Aba({ importTexts: erro("O disco está cheio.") });
    await escolhe(o, arquivo("feira.txt", "banana"));
    await o._trazTextos();
    assert.deepEqual(o.toasts, ["Não consegui trazer. O disco está cheio."]);
    let fechou = 0;
    o._fechar = () => fechou++;
    click(o._renderTextos(), "Cancelar");
    assert.equal(fechou, 1);
  });

  it("o que não é texto e o vazio: diz, sem abrir a janela", async () => {
    const t = new Aba({});
    await escolhe(t, arquivo("foto.txt", "a\u0000b"));
    await escolhe(t, arquivo("vazio.txt", "  \n "));
    assert.deepEqual([t.sheets, t.toasts], [[], ["“foto.txt” não é um arquivo de texto.", "Nenhum texto nesses arquivos."]]);
  });
});

describe("trazer de volta um apagado", () => {
  const FOLHA = { id: "f9", tipo: "folha", nome: "Senha do portão", bloco: "Casa", em: EM };
  const BLOCO = { id: "b9", tipo: "bloco", nome: "Viagem", folhas: 2, em: EM };
  const volta = { block: { id: "casa", name: "Casa" }, pages: [] };

  it("a folha volta ao bloco dela, e o Ver abre; o bloco volta com as folhas", async () => {
    const t = new Aba({ apagados: [FOLHA, BLOCO], voltaApagado: volta });
    await t._openApagados();
    assert.match(text(t._renderApagados()), /Senha do portão Casa · 20\/11\/2026 às 09:05 .*Viagem Bloco com 2 folhas · 20\/11\/2026/);
    await click(t._renderApagados(), "Trazer de volta: Senha do portão");
    await click(t._renderApagados(), "Trazer de volta: Viagem");
    assert.deepEqual(t.toasts, ["Folha de volta ao bloco Casa", "Bloco de volta aos blocos"]);
    assert.deepEqual(t.de("_onEvent")[0], [{ kind: "block_restored", ...volta }], "a tela já mostra, sem esperar o servidor");
    t.undos.forEach((u) => u.run());
    assert.deepEqual(t.de("_openPage"), [["casa", "f9"], ["casa", null]]);
    assert.deepEqual(t.pedidos.map(([n]) => n), ["apagados", "voltaApagado", "apagados", "voltaApagado", "apagados"], "a lista vem de novo");
  });

  it("não deu: o porquê, e a lista vem de novo", async () => {
    const t = new Aba({ apagados: [FOLHA], voltaApagado: new Error("Essa folha já voltou.") });
    await t._openApagados();
    await t._trazDeVolta(FOLHA);
    assert.deepEqual([t.toasts, t.pedidos.length], [["Essa folha já voltou."], 3]);
  });
});

describe("restaurar e começar do zero", () => {
  it("cada um pergunta, com a data, e diz quando termina", async () => {
    const t = new Aba({ restoreBackup: { pages: 3 }, restoreVersion: {}, eraseAll: {} });
    t._confirmRestoreBackup({ name: "b.zip", date: EM });
    assert.match(await t.confirma("Restaurar"), /pelos do backup de 20\/11\/2026 às 09:05\./);
    t._confirmRestoreVersion({ name: "v.json", when: EM });
    assert.match(await t.confirma("Restaurar"), /pelos de 20\/11\/2026 às 09:05\./);
    t._confirmErase();
    assert.match(await t.confirma("Apagar tudo"), /Saem 1 bloco e 2 folhas\. Uma cópia fica guardada/);
    assert.deepEqual(t.pedidos, [["restoreBackup", "b.zip"], ["restoreVersion", "v.json"], ["eraseAll"]]);
    assert.deepEqual(t.toasts, ["Backup restaurado: 3 folhas", "Versão restaurada", "Tudo apagado. Uma cópia ficou em Versões anteriores."]);
  });

  it("recusados, o porquê do servidor", async () => {
    const t = new Aba({ restoreBackup: new Error("a"), restoreVersion: new Error("b"), eraseAll: new Error("c") });
    t._confirmRestoreBackup({ name: "b", date: EM });
    await t.confirma("Restaurar");
    t._confirmRestoreVersion({ name: "v", when: EM });
    await t.confirma("Restaurar");
    t._confirmErase();
    await t.confirma("Apagar tudo");
    assert.deepEqual(t.toasts, ["a", "b", "c"]);
  });
});

describe("as versões de uma folha", () => {
  const V = { em: EM, text: "como era" };
  it("voltar a uma guarda, avisa e deixa desfazer", async () => {
    const nova = { id: "p1", block: "casa", text: "como era" };
    const t = new Aba({ versoesDaFolha: [V], voltarFolha: nova });
    await t._openVersoesDaFolha("p1");
    assert.deepEqual(labels(t._renderVersoesDaFolha()), ["Fechar", "Voltar a esta"]);
    await click(t._renderVersoesDaFolha(), "Voltar a esta");
    assert.deepEqual(t.pedidos.at(-1), ["voltarFolha", "p1", EM]);
    assert.deepEqual([t.de("_confirma"), t.de("_poeFolha"), t.toasts, t._sheet], [[[nova]], [[nova]], ["Folha como estava em 20/11/2026 às 09:05"], null]);
    t.undos[0].run();
    assert.deepEqual(t.de("_voltaTexto"), [["p1", "agora", "como era", "Folha como estava antes"]]);
  });

  it("não deu: diz, e a janela continua", async () => {
    const t = new Aba({ versoesDaFolha: [V], voltarFolha: new Error("Essa versão saiu.") });
    await t._openVersoesDaFolha("p1");
    await t._voltaVersao("p1", V);
    assert.deepEqual([t.toasts, t._sheet], [["Essa versão saiu."], "folhaversoes"]);
  });
});

describe("o nome e o ícone das janelas (core/labels.js)", () => {
  it("cada título com o ícone dele, e o horário digitado sem os dois pontos", async () => {
    const { sheetIc, typedTime } = await import("../frontend/src/core/labels.js");
    const icones = { "Nova folha": "plus", "Folha de hoje": "notebook-text", "Alterar 3 blocos": "pencil", "Ajustes do bloco": "sliders-horizontal", "Receita da internet": "chef-hat", Falar: "mic", Backups: "archive", "Outra coisa": "notebook" };
    for (const [titulo, ic] of Object.entries(icones)) assert.equal(sheetIc(titulo), ic, titulo);
    assert.equal(sheetIc(), "notebook");
    assert.deepEqual(["0710", "7h10", "7", "", "12345", null].map(typedTime), ["07:10", "7:10", "7", "", "12:34", ""]);
  });
});
