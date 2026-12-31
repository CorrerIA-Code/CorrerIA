// A janela Nova folha (frontend/src/screens/add.js), sem navegador: onde a folha entra, Escrever, Colar, Falar, o que a IA leu e o que aparece quando
// ela falha, o Continuar da folha de hoje, e o Adicionar que cria. Uma casa inventada. As medidas e o visual estão no new_page_check.py.
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, fire, labels } from "./_lit.mjs";
import { with_, historyLog, device } from "./_screen.mjs";

const { AddScreen } = await import("../frontend/src/screens/add.js");
const { CameraMixin } = await import("../frontend/src/components/camera.js");
const { RecipeMixin } = await import("../frontend/src/screens/recipe.js");
const waits = () => new Promise((ok) => setImmediate(ok));

const HOME = { id: "casa", name: "Casa" };
const WORK = { id: "trab", name: "Trabalho" };
const READY_ONE = { ready: true, images: true };

class Notebook extends with_(RecipeMixin, CameraMixin, AddScreen) {
  constructor(responses = {}, { blocos: blocks = [HOME, WORK], ai = READY_ONE } = {}) {
    super(responses);
    this.blocos = blocks;
    this.folhas = [];
    this.foi = [];
    this._ai = ai;
    this.vista = { name: "shelf" };
    const notesDown = (name) => (...args) => void this.foi.push([name, ...args]);
    for (const n of ["_openBlockSheet", "_openCategorySheet", "_openPage", "_queueSave", "_stepEnter", "_pickFiles", "_goAiSettings", "_openRecord", "_otherSheet", "_cursorNo", "_startVoice", "_openCamera", "_dialogCreateSheet", "_createsWithPhoto"]) this[n] = notesDown(n);
  }
  _aiEff() {
    return this._ai;
  }
  _blocks() {
    return this.blocos.filter((b) => !b.archived);
  }
  _block(id) {
    return this.blocos.find((b) => b.id === id);
  }
  _mine(b) {
    return b.de !== "Beto";
  }
  _page(id) {
    return this.folhas.find((p) => p.id === id);
  }
  _putPage(p) {
    this.folhas.push(p);
  }
  _view() {
    return this.vista;
  }
  _cv() {
    return "";
  }
  _hasSave() {
    return false;
  }
  de(name) {
    return this.foi.filter(([n]) => n === name).map(([, ...a]) => a);
  }
  get dialogTxt() {
    return text(this._renderNewSheet());
  }
  plays(name, ev) {
    return click(this._renderNewSheet(), name, ev);
  }
  escreve(name, value) {
    fire(this._renderNewSheet(), name, "input", { target: { value } });
  }
}
const newOne = (c = new Notebook(), start) => (c._openNew(start), c);
const disabled = (c, name) => new RegExp(`<button class="[^"]*" disabled[^>]*>(?:(?!</button>).)*${name}`, "s").test(render(c._renderNewSheet()).html);
beforeEach(() => historyLog());

describe("o Adicionar sabe onde está", () => {
  it("em Blocos, um bloco; em Categorias, uma categoria; no resto, uma folha; e o nome do botão diz", () => {
    const c = new Notebook();
    c._addHere({ name: "shelf" });
    c._addHere({ name: "categorias" });
    assert.deepEqual(c.foi, [["_openBlockSheet", null], ["_openCategorySheet", null]]);
    c._addHere({ name: "now" });
    assert.deepEqual(c.sheets, ["new"]);
    assert.deepEqual(["shelf", "categorias", "now"].map((name) => c._addButtonLabel({ name })), ["Adicionar: novo bloco", "Adicionar: nova categoria", "Adicionar"]);
  });

  it("a folha vai para o bloco aberto; senão, para um de quem usa; sem nenhum bloco, cria um antes", () => {
    const c = new Notebook({}, { blocos: [{ ...WORK, de: "Beto" }, HOME, { id: "velho", name: "Velho", archived: true }] });
    assert.equal(newOne(c)._form.target, "casa");
    c._pad = { block: "trab" };
    assert.equal(newOne(c)._form.target, "trab");
    c._pad = { block: "velho" };
    assert.equal(newOne(c)._form.target, "casa", "o arquivado não recebe folha");
    c._openNew("pick", "trab");
    assert.equal(c._form.target, "trab", "o bloco pedido");
    c.blocos = [{ ...WORK, de: "Beto" }];
    c._pad = null;
    assert.equal(newOne(c)._form.target, "trab");
    const empty = newOne(new Notebook({}, { blocos: [] }));
    assert.deepEqual([empty.sheets, empty.de("_openBlockSheet")], [[], [[null]]]);
  });

  it("aberta já num jeito: as fotos, a câmera, a mensagem ou o Falar", async () => {
    assert.deepEqual(newOne(undefined, "photos").de("_pickFiles"), [["photos"]]);
    assert.equal(newOne(undefined, "scan").de("_openCamera").length, 1);
    const t = newOne(undefined, "text");
    assert.deepEqual([t._form.step, t.de("_cursorNo")], ["text", [[".sheet textarea"]]]);
    const v = newOne(undefined, "voice");
    await waits();
    assert.deepEqual([v._form.step, v.de("_startVoice").length], ["voice", 1]);
  });
});

describe("as opções", () => {
  it("com a IA pronta, todas; cada uma leva ao passo dela", async () => {
    const c = newOne();
    c._voice = { ready: true };
    c._app_.receita_on = true;
    c._hasSave = () => true;
    assert.deepEqual(labels(c._renderNewSheet()).map((l) => l.replace(/ (Diga|A consulta|WhatsApp|Cole|Prints|Fotografe).*/, "")), ["Fechar", "Casa", "Trabalho", "Escrever", "Falar", "Gravar conversa", "Colar mensagem", "Receita da internet", "Escolher fotos ou PDF", "Digitalizar com IA"]);
    c.plays("Trabalho");
    assert.equal(c._form.target, "trab");
    c.plays(/^Gravar conversa/);
    assert.deepEqual(c.de("_openRecord"), [["trab"]]);
    c.plays(/^Escolher fotos/);
    c.plays(/^Digitalizar/);
    assert.deepEqual([c.de("_pickFiles"), c.de("_openCamera").length], [[["photos"]], 1]);
    c.plays(/^Falar/);
    await waits();
    assert.deepEqual([c._form.step, c.de("_startVoice").length, c.de("_stepEnter").length], ["voice", 1, 1]);
    assert.match(c.dialogTxt, /^Falar .*“Reunião de sexta: .*Vai para Trabalho \(dá para trocar na revisão\)\./);
    c._form.step = "pick";
    c.plays(/^Colar mensagem/);
    assert.equal(c._form.step, "text");
    c._form.step = "pick";
    c.plays(/^Receita da internet/);
    assert.equal(c._form.step, "receita");
    assert.match(c.dialogTxt, /Receita da internet/);
  });

  it("com um bloco só, o Escrever diz em qual, sem a escolha", () => {
    const c = newOne(new Notebook({}, { blocos: [HOME] }));
    assert.match(c.dialogTxt, /Escrever em Casa/);
    assert.doesNotMatch(c.dialogTxt, /No bloco/);
  });

  it("a IA que não lê fotos: as fotos desligadas, o motivo e o Ver IA; com o Usar IA desligado, nem aparecem", () => {
    const c = newOne(new Notebook({}, { ai: { ready: true, images: false, reason: "O Ollama não lê fotos." } }));
    assert.ok(disabled(c, "Digitalizar com IA"));
    assert.match(c.dialogTxt, /O Ollama não lê fotos\./);
    c.plays("Ver IA");
    assert.equal(c.de("_goAiSettings").length, 1);
    const noReason = newOne(new Notebook({}, { ai: { ready: false, images: false } }));
    assert.match(noReason.dialogTxt, /Para ler fotos, escolha uma IA que entenda imagens em Mais › Configurações › Integrações\./);
    const off = newOne(new Notebook({}, { ai: { ready: false, images: false, off: true } }));
    assert.doesNotMatch(off.dialogTxt, /Digitalizar|Ver IA|Falar/);
  });
});

describe("Escrever", () => {
  it("abre a folha nova no caderno", () => {
    const c = newOne();
    c.plays("Escrever");
    assert.deepEqual([c._sheet, c.de("_openPage")], [null, [["casa", "new"]]]);
  });

  it("na janela aberta por outro app, é um passo dela, com o Adicionar", () => {
    const c = newOne();
    c.janela = { tipo: "folha" };
    c.plays("Escrever");
    assert.equal(c._form.step, "escrever");
    assert.ok(disabled(c, "Adicionar"), "vazia, nada a adicionar");
    c.escreve("Texto da folha", "Lista da feira");
    assert.ok(!disabled(c, "Adicionar"));
    c.plays("Adicionar");
    c.plays("Adicionar e abrir outro");
    assert.deepEqual(c.de("_dialogCreateSheet"), [["casa", "Lista da feira", false], ["casa", "Lista da feira", true]]);
  });
});

describe("Continuar a folha de hoje", () => {
  const withSheet = (extra = {}) => {
    const c = new Notebook();
    c.folhas = [{ id: "p1", block: "casa", text: "☐ Leite\n☐ Pão", ...extra }];
    c._wrote("p1");
    return newOne(c);
  };
  it("a última que a pessoa escreveu hoje aparece no alto e abre", () => {
    const c = withSheet();
    c.plays(/^Continuar: Leite Casa$/);
    assert.deepEqual(c.de("_openPage"), [["casa", "p1"]]);
  });

  it("a mais nova primeiro; a vazia, a de um bloco arquivado e a de ontem, não", () => {
    const c = withSheet();
    c.folhas.push({ id: "p2", block: "trab", text: "Reunião" }, { id: "p3", block: "casa", text: "  " });
    for (const id of ["p1", "p2", "p3"]) c._wrote(id);
    assert.deepEqual(c._escritas.ids, ["p3", "p2", "p1"]);
    assert.match(c.dialogTxt, /Continuar: Reunião Trabalho/);
    c.blocos = [HOME, { ...WORK, archived: true }];
    assert.match(c.dialogTxt, /Continuar: Leite/);
    c._escritas.dia = "2020-01-01";
    assert.doesNotMatch(c.dialogTxt, /Continuar/);
  });

  it("a que já está aberta na tela, não; nem na janela de outro app", () => {
    const c = withSheet();
    c.vista = { name: "now" };
    c._pad = { block: "casa", page: "p1" };
    assert.doesNotMatch(c.dialogTxt, /Continuar/);
    c._pad = null;
    c.janela = {};
    assert.doesNotMatch(c.dialogTxt, /Continuar/);
  });
});

describe("Colar mensagem", () => {
  it("a IA organiza, e a pessoa revisa antes de adicionar", async () => {
    const c = newOne(new Notebook({ extract: { text: "Consulta sexta às 10h", provider: "Gemini" } }), "text");
    assert.ok(disabled(c, "Organizar"));
    c.escreve(/^Mensagem|^$/, "oi, a consulta ficou pra sexta 10h");
    const goes = c.plays("Organizar");
    assert.match(c.dialogTxt, /^Organizando… Organizando com IA… Cancelar$/);
    await waits();
    await goes;
    assert.deepEqual(c.pedidos, [["extract", { text: "oi, a consulta ficou pra sexta 10h", images: undefined }]]);
    assert.match(c.dialogTxt, /^Revisar folha Organizado por Gemini\./);
    assert.match(render(c._renderNewSheet()).html, /value="Consulta sexta às 10h" aria-label="Texto da folha"/);
    c.escreve("Texto da folha", "Consulta na sexta");
    c.plays("Adicionar");
    assert.deepEqual([c.folhas[0].text, c.folhas[0].block, c.toasts], ["Consulta na sexta", "casa", ["Folha criada"]]);
    assert.deepEqual(c.de("_openPage"), [["casa", c.folhas[0].id]]);
    assert.deepEqual(c.de("_queueSave"), [[c.folhas[0].id, 0]]);
  });

  it("Como está vira a folha sem a IA; sem IA nenhuma, só o Adicionar, com o aviso", () => {
    const c = newOne(new Notebook({ extract: {} }), "text");
    c._setForm({ text: "  Senha do portão: inventada  " });
    c.plays("Como está");
    assert.deepEqual([c.folhas[0].text, c.pedidos], ["Senha do portão: inventada", []]);
    const s = newOne(new Notebook({}, { ai: { ready: false } }), "text");
    assert.match(s.dialogTxt, /Sem IA configurada: a mensagem vira uma folha do jeito que está\./);
    s._readText(true);
    assert.equal(s.de("_cursorNo").length, 2, "vazia, volta para o campo");
    s._setForm({ text: "Pagar a luz" });
    s.plays("Adicionar");
    assert.equal(s.folhas[0].text, "Pagar a luz");
  });

  it("a IA que não responde: o texto fica como veio; a que não devolve nada: diz", async () => {
    const c = newOne(new Notebook({ extract: new Error("x") }), "text");
    await c._runExtract({ text: " comprar pão " });
    assert.match(c.dialogTxt, /Texto original\. A IA não respondeu, então mantive o texto como veio\./);
    assert.equal(c._form.result, "comprar pão");
    const v = newOne(new Notebook({ extract: { text: " " } }), "text");
    await v._runExtract({ text: "a" });
    assert.match(v.dialogTxt, /A IA não devolveu nada para essa mensagem\./);
  });

  it("o Colar põe o que foi copiado; sem deixar, diz como", async () => {
    const c = newOne(undefined, "text");
    device({ clipboard: { readText: async () => "da área de transferência" } });
    await c.plays("Colar");
    assert.equal(c._form.text, "da área de transferência");
    device({ clipboard: { readText: async () => "" } });
    await c.plays("Colar");
    assert.deepEqual(c.toasts, ["Toque e segure no campo para colar"]);
  });
});

describe("as fotos que a IA leu", () => {
  const PHOTO = { mime: "image/jpeg", data: "AA==", url: "blob:1", blob: {} };
  it("só a imagem vai para a IA; as fotos ficam no alto, e a revisão deixa pôr mais", async () => {
    const c = newOne(new Notebook({ extract: { text: "Receita de bolo", provider: "Gemini" } }));
    c._setForm({ images: [PHOTO, { pdf: true, nome: "conta.pdf" }] });
    await c._runExtract({ images: [PHOTO] });
    assert.deepEqual(c.pedidos[0][1].images, [{ data: "AA==", mime: "image/jpeg" }]);
    assert.match(c.dialogTxt, /Lido por Gemini\./);
    assert.match(render(c._renderNewSheet()).html, /<img src="blob:1".*title="conta\.pdf"/s);
    c.plays("Mais fotos");
    c.plays("Digitalizar mais");
    assert.deepEqual([c.de("_pickFiles"), c.de("_openCamera").length], [[["photos"]], 1]);
    await c._runExtract({ images: [PHOTO], appending: true });
    assert.equal(c._form.result, "Receita de bolo\n\nReceita de bolo", "o que chega entra embaixo do que já havia");
  });

  it("não achou nada, ou falhou: o porquê, nas opções ou na revisão", async () => {
    for (const [r, says] of [[{ text: "" }, /Não consegui ler essa foto\. Tente mais de perto e com boa luz\./], [new Error("O Gemini recusou."), /O Gemini recusou\./], [new Error(""), /Algo deu errado/]]) {
      const c = newOne(new Notebook({ extract: r }));
      await c._runExtract({ images: [PHOTO] });
      assert.equal(c._form.step, "pick");
      assert.match(c.dialogTxt, says);
      c._setForm({ step: "review", result: "o que já havia" });
      await c._runExtract({ images: [PHOTO], appending: true });
      assert.deepEqual([c._form.step, c._form.result], ["review", "o que já havia"]);
      assert.match(c.dialogTxt, says);
    }
  });

  it("Cancelar o Ler o resto: a revisão ainda diz que falta o fim da mensagem, e o botão continua; sem nada na resposta também", async () => {
    let answer = { text: "Pão", resto: "e pagar o condomínio", provider: "Gemini" };
    const c = newOne(new Notebook({ extract: () => answer }));
    await c._runExtract({ text: "Comprar pão e pagar o condomínio" });
    const missing = /A IA parou no meio: falta ler o fim da mensagem\./;
    assert.match(c.dialogTxt, missing);
    let late;
    answer = new Promise((ok) => (late = ok));
    const goes = c.plays("Ler o resto");
    assert.match(c.dialogTxt, /Lendo o resto…/);
    c.plays("Cancelar");
    late({ text: "tarde" });
    await goes;
    assert.deepEqual([c._form.step, c._form.result, c._form.rest.text], ["review", "Pão", "e pagar o condomínio"]);
    assert.match(c.dialogTxt, missing);
    answer = { text: "" };
    await c.plays("Ler o resto");
    assert.equal(c._form.rest.text, "e pagar o condomínio");
    answer = { text: "Pagar o condomínio" };
    await c.plays("Ler o resto");
    assert.deepEqual([c._form.result, c._form.rest], ["Pão\n\nPagar o condomínio", null]);
    // um Cancelar depois, de mais fotos, não traz de volta o que já foi lido
    c._setForm({ step: "loading", prevStep: "review" });
    c.plays("Cancelar");
    assert.deepEqual([c._form.step, c._form.rest], ["review", null]);
  });

  it("Cancelar enquanto lê: volta, e a resposta que chega depois não aparece", async () => {
    for (const r of [{ text: "tarde" }, new Error("tarde")]) {
      const c = newOne(new Notebook({ extract: r }));
      c._setForm({ step: "loading", prevStep: "pick", loadingText: "Lendo a foto com IA…" });
      const goes = c._runExtract({ images: [PHOTO] });
      assert.match(c.dialogTxt, /^Lendo… Lendo a foto com IA…/);
      c.plays("Cancelar");
      await goes;
      assert.deepEqual([c._form.step, c._form.result], ["pick", ""]);
    }
  });
});

describe("Falar", () => {
  it("o que foi dito vai para a IA como uma mensagem, e a revisão mostra o que se ouviu", async () => {
    const c = newOne(new Notebook({ extract: { text: "Comprar ração", provider: "Gemini" } }), "voice");
    assert.equal(c._speaking(), true);
    c._heard("lembrar de comprar ração");
    assert.equal(c._form.loadingText, "Organizando com IA…");
    assert.equal(c._stepSpeak(), true, "a janela continua pequena");
    await waits();
    assert.match(c.dialogTxt, /^Revisar folha Organizado por Gemini\. lembrar de comprar ração/);
    c._sheet = "gravar";
    assert.equal(c._stepSpeak(), true, "o Gravar conversa também é a janela pequena");
  });

  it("o Voltar para o microfone e vai para as opções", () => {
    const c = newOne(undefined, "voice");
    let hasStopped = 0;
    c._stopVoice = () => hasStopped++;
    c.plays("Voltar");
    assert.deepEqual([hasStopped, c._form.step], [1, "pick"]);
  });
});

describe("criar a folha", () => {
  it("o bloco apagado em outro aparelho com a janela aberta: vai para o de sempre", () => {
    const c = newOne();
    c._setForm({ target: "sumiu" });
    c._createFromText("Oi");
    assert.equal(c.folhas[0].block, "casa");
    c._createFromText("   ");
    assert.equal(c.folhas.length, 1, "vazia, não cria");
  });

  it("Adicionar e abrir outro fica na janela; com a foto da receita, ela vai junto", () => {
    const c = newOne();
    c._setForm({ step: "review", result: "Um" });
    c.plays("Adicionar e abrir outro");
    assert.deepEqual([c._sheet, c.de("_otherSheet"), c.toasts], ["new", [["Um"]], []]);
    c._setForm({ step: "review", receita: true, result: "Bolo", foto: { url: "blob:bolo" }, note: "O site não trouxe o modo de preparo.", provider: "Gemini" });
    assert.match(render(c._renderNewSheet()).html, /src="blob:bolo" alt="Foto da receita"/);
    assert.match(c.dialogTxt, /Lido por Gemini\. O site não trouxe o modo de preparo\./);
    assert.doesNotMatch(c.dialogTxt, /Mais fotos/);
    c.plays("Adicionar");
    assert.deepEqual(c.de("_createsWithPhoto"), [["Bolo", false]]);
  });

  it("quem volta da receita e traz a folha de outro jeito não leva a foto dela junto", async (t) => {
    const loose = [];
    const before = URL.revokeObjectURL;
    URL.revokeObjectURL = (u) => loose.push(u);
    t.after(() => (URL.revokeObjectURL = before));
    const recipe = { step: "review", receita: true, result: "Bolo de fubá", foto: { url: "blob:bolo" }, provider: null };
    const ways = {
      "Como está": async (c) => (c._setForm({ step: "text" }), c.escreve("", "Reunião às 15h"), await c.plays("Como está")),
      Organizar: async (c) => (c._setForm({ step: "text" }), c.escreve("", "Reunião às 15h"), c.plays("Organizar"), await waits(), c.plays("Adicionar")),
      Falar: async (c) => (c._heard("Reunião às 15h"), await waits(), c.plays("Adicionar")),
      fotos: async (c) => (await c._runExtract({ images: [{ mime: "image/jpeg", data: "AA==" }] }), assert.match(c.dialogTxt, /Mais fotos/), c.plays("Adicionar")),
    };
    for (const [name, brings] of Object.entries(ways)) {
      const c = newOne(new Notebook({ extract: { text: "Reunião às 15h", provider: "Gemini" } }));
      c._setForm(recipe);
      c.plays("Voltar");
      assert.equal(c._form.step, "pick");
      await brings(c);
      assert.deepEqual([c.folhas.map((p) => p.text), c.de("_createsWithPhoto"), loose.pop()], [["Reunião às 15h"], [], "blob:bolo"], name);
    }
  });

  it("o texto repartido em várias folhas: fica o aviso disso", () => {
    const c = newOne();
    c._putPage = (p) => c.folhas.push({ ...p, text: "metade" });
    c._createFromText("um texto enorme");
    assert.deepEqual(c.toasts, []);
  });

  it("a seta da revisão volta pelo histórico quando o passo entrou nele", () => {
    const c = newOne();
    const h = historyLog({ rvStep: true });
    const wasDone = [];
    h.go = (n) => wasDone.push(n);
    c._step = true;
    c._setForm({ step: "review", result: "x" });
    c.plays("Voltar");
    h.state = { rvStep: true, rvOver: true };
    c.plays("Voltar");
    assert.deepEqual([wasDone, c._form.step], [[-1, -2], "review"]);
  });
});
