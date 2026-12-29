// A janela Nova folha (frontend/src/screens/add.js), sem navegador: onde a folha entra, Escrever, Colar, Falar, o que a IA leu e o que aparece quando
// ela falha, o Continuar da folha de hoje, e o Adicionar que cria. Uma casa inventada. As medidas e o visual estão no new_page_check.py.
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, fire, labels } from "./_lit.mjs";
import { com, historico, aparelho } from "./_screen.mjs";

const { AddScreen } = await import("../frontend/src/screens/add.js");
const { CameraMixin } = await import("../frontend/src/components/camera.js");
const { ReceitaMixin } = await import("../frontend/src/screens/recipe.js");
const espera = () => new Promise((ok) => setImmediate(ok));

const CASA = { id: "casa", name: "Casa" };
const TRABALHO = { id: "trab", name: "Trabalho" };
const PRONTA = { ready: true, images: true };

class Caderno extends com(ReceitaMixin, CameraMixin, AddScreen) {
  constructor(respostas = {}, { blocos = [CASA, TRABALHO], ai = PRONTA } = {}) {
    super(respostas);
    this.blocos = blocos;
    this.folhas = [];
    this.foi = [];
    this._ai = ai;
    this.vista = { name: "shelf" };
    const anota = (nome) => (...args) => void this.foi.push([nome, ...args]);
    for (const n of ["_openBlockSheet", "_openCategorySheet", "_openPage", "_queueSave", "_passoEntra", "_pickFiles", "_openAiSettings", "_openGravar", "_outroFolha", "_cursorNo", "_startVoice", "_openCamera", "_janelaCriarFolha", "_criaComFoto"]) this[n] = anota(n);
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
  _temGravar() {
    return false;
  }
  de(nome) {
    return this.foi.filter(([n]) => n === nome).map(([, ...a]) => a);
  }
  get janelaTxt() {
    return text(this._renderNewSheet());
  }
  toca(nome, ev) {
    return click(this._renderNewSheet(), nome, ev);
  }
  escreve(nome, value) {
    fire(this._renderNewSheet(), nome, "input", { target: { value } });
  }
}
const nova = (c = new Caderno(), start) => (c._openNew(start), c);
const desligado = (c, nome) => new RegExp(`<button class="[^"]*" disabled[^>]*>(?:(?!</button>).)*${nome}`, "s").test(render(c._renderNewSheet()).html);
beforeEach(() => historico());

describe("o Adicionar sabe onde está", () => {
  it("em Blocos, um bloco; em Categorias, uma categoria; no resto, uma folha; e o nome do botão diz", () => {
    const c = new Caderno();
    c._addHere({ name: "shelf" });
    c._addHere({ name: "categorias" });
    assert.deepEqual(c.foi, [["_openBlockSheet", null], ["_openCategorySheet", null]]);
    c._addHere({ name: "now" });
    assert.deepEqual(c.sheets, ["new"]);
    assert.deepEqual(["shelf", "categorias", "now"].map((name) => c._addRotulo({ name })), ["Adicionar: novo bloco", "Adicionar: nova categoria", "Adicionar"]);
  });

  it("a folha vai para o bloco aberto; senão, para um de quem usa; sem nenhum bloco, cria um antes", () => {
    const c = new Caderno({}, { blocos: [{ ...TRABALHO, de: "Beto" }, CASA, { id: "velho", name: "Velho", archived: true }] });
    assert.equal(nova(c)._form.target, "casa");
    c._pad = { block: "trab" };
    assert.equal(nova(c)._form.target, "trab");
    c._pad = { block: "velho" };
    assert.equal(nova(c)._form.target, "casa", "o arquivado não recebe folha");
    c._openNew("pick", "trab");
    assert.equal(c._form.target, "trab", "o bloco pedido");
    c.blocos = [{ ...TRABALHO, de: "Beto" }];
    c._pad = null;
    assert.equal(nova(c)._form.target, "trab");
    const vazio = nova(new Caderno({}, { blocos: [] }));
    assert.deepEqual([vazio.sheets, vazio.de("_openBlockSheet")], [[], [[null]]]);
  });

  it("aberta já num jeito: as fotos, a câmera, a mensagem ou o Falar", async () => {
    assert.deepEqual(nova(undefined, "photos").de("_pickFiles"), [["photos"]]);
    assert.equal(nova(undefined, "scan").de("_openCamera").length, 1);
    const t = nova(undefined, "text");
    assert.deepEqual([t._form.step, t.de("_cursorNo")], ["text", [[".sheet textarea"]]]);
    const v = nova(undefined, "voice");
    await espera();
    assert.deepEqual([v._form.step, v.de("_startVoice").length], ["voice", 1]);
  });
});

describe("as opções", () => {
  it("com a IA pronta, todas; cada uma leva ao passo dela", async () => {
    const c = nova();
    c._voice = { ready: true };
    c._app_.receita_on = true;
    c._temGravar = () => true;
    assert.deepEqual(labels(c._renderNewSheet()).map((l) => l.replace(/ (Diga|A consulta|WhatsApp|Cole|Prints|Fotografe).*/, "")), ["Fechar", "Casa", "Trabalho", "Escrever", "Falar", "Gravar conversa", "Colar mensagem", "Receita da internet", "Escolher fotos ou PDF", "Digitalizar com IA"]);
    c.toca("Trabalho");
    assert.equal(c._form.target, "trab");
    c.toca(/^Gravar conversa/);
    assert.deepEqual(c.de("_openGravar"), [["trab"]]);
    c.toca(/^Escolher fotos/);
    c.toca(/^Digitalizar/);
    assert.deepEqual([c.de("_pickFiles"), c.de("_openCamera").length], [[["photos"]], 1]);
    c.toca(/^Falar/);
    await espera();
    assert.deepEqual([c._form.step, c.de("_startVoice").length, c.de("_passoEntra").length], ["voice", 1, 1]);
    assert.match(c.janelaTxt, /^Falar .*“Reunião de sexta: .*Vai para Trabalho \(dá para trocar na revisão\)\./);
    c._form.step = "pick";
    c.toca(/^Colar mensagem/);
    assert.equal(c._form.step, "text");
    c._form.step = "pick";
    c.toca(/^Receita da internet/);
    assert.equal(c._form.step, "receita");
    assert.match(c.janelaTxt, /Receita da internet/);
  });

  it("com um bloco só, o Escrever diz em qual, sem a escolha", () => {
    const c = nova(new Caderno({}, { blocos: [CASA] }));
    assert.match(c.janelaTxt, /Escrever em Casa/);
    assert.doesNotMatch(c.janelaTxt, /No bloco/);
  });

  it("a IA que não lê fotos: as fotos desligadas, o motivo e o Ver IA; com o Usar IA desligado, nem aparecem", () => {
    const c = nova(new Caderno({}, { ai: { ready: true, images: false, reason: "O Ollama não lê fotos." } }));
    assert.ok(desligado(c, "Digitalizar com IA"));
    assert.match(c.janelaTxt, /O Ollama não lê fotos\./);
    c.toca("Ver IA");
    assert.equal(c.de("_openAiSettings").length, 1);
    const semMotivo = nova(new Caderno({}, { ai: { ready: false, images: false } }));
    assert.match(semMotivo.janelaTxt, /Para ler fotos, o Home Assistant precisa de uma integração de IA/);
    const off = nova(new Caderno({}, { ai: { ready: false, images: false, off: true } }));
    assert.doesNotMatch(off.janelaTxt, /Digitalizar|Ver IA|Falar/);
  });
});

describe("Escrever", () => {
  it("abre a folha nova no caderno", () => {
    const c = nova();
    c.toca("Escrever");
    assert.deepEqual([c._sheet, c.de("_openPage")], [null, [["casa", "new"]]]);
  });

  it("na janela aberta por outro app, é um passo dela, com o Adicionar", () => {
    const c = nova();
    c.janela = { tipo: "folha" };
    c.toca("Escrever");
    assert.equal(c._form.step, "escrever");
    assert.ok(desligado(c, "Adicionar"), "vazia, nada a adicionar");
    c.escreve("Texto da folha", "Lista da feira");
    assert.ok(!desligado(c, "Adicionar"));
    c.toca("Adicionar");
    c.toca("Adicionar e abrir outro");
    assert.deepEqual(c.de("_janelaCriarFolha"), [["casa", "Lista da feira", false], ["casa", "Lista da feira", true]]);
  });
});

describe("Continuar a folha de hoje", () => {
  const comFolha = (extra = {}) => {
    const c = new Caderno();
    c.folhas = [{ id: "p1", block: "casa", text: "☐ Leite\n☐ Pão", ...extra }];
    c._escreveu("p1");
    return nova(c);
  };
  it("a última que a pessoa escreveu hoje aparece no alto e abre", () => {
    const c = comFolha();
    c.toca(/^Continuar: Leite Casa$/);
    assert.deepEqual(c.de("_openPage"), [["casa", "p1"]]);
  });

  it("a mais nova primeiro; a vazia, a de um bloco arquivado e a de ontem, não", () => {
    const c = comFolha();
    c.folhas.push({ id: "p2", block: "trab", text: "Reunião" }, { id: "p3", block: "casa", text: "  " });
    for (const id of ["p1", "p2", "p3"]) c._escreveu(id);
    assert.deepEqual(c._escritas.ids, ["p3", "p2", "p1"]);
    assert.match(c.janelaTxt, /Continuar: Reunião Trabalho/);
    c.blocos = [CASA, { ...TRABALHO, archived: true }];
    assert.match(c.janelaTxt, /Continuar: Leite/);
    c._escritas.dia = "2020-01-01";
    assert.doesNotMatch(c.janelaTxt, /Continuar/);
  });

  it("a que já está aberta na tela, não; nem na janela de outro app", () => {
    const c = comFolha();
    c.vista = { name: "now" };
    c._pad = { block: "casa", page: "p1" };
    assert.doesNotMatch(c.janelaTxt, /Continuar/);
    c._pad = null;
    c.janela = {};
    assert.doesNotMatch(c.janelaTxt, /Continuar/);
  });
});

describe("Colar mensagem", () => {
  it("a IA organiza, e a pessoa revisa antes de adicionar", async () => {
    const c = nova(new Caderno({ extract: { text: "Consulta sexta às 10h", provider: "Gemini" } }), "text");
    assert.ok(desligado(c, "Organizar"));
    c.escreve(/^Mensagem|^$/, "oi, a consulta ficou pra sexta 10h");
    const vai = c.toca("Organizar");
    assert.match(c.janelaTxt, /^Organizando… Organizando com IA… Cancelar$/);
    await espera();
    await vai;
    assert.deepEqual(c.pedidos, [["extract", { text: "oi, a consulta ficou pra sexta 10h", images: undefined }]]);
    assert.match(c.janelaTxt, /^Revisar folha Organizado por Gemini\./);
    assert.match(render(c._renderNewSheet()).html, /value="Consulta sexta às 10h" aria-label="Texto da folha"/);
    c.escreve("Texto da folha", "Consulta na sexta");
    c.toca("Adicionar");
    assert.deepEqual([c.folhas[0].text, c.folhas[0].block, c.toasts], ["Consulta na sexta", "casa", ["Folha criada"]]);
    assert.deepEqual(c.de("_openPage"), [["casa", c.folhas[0].id]]);
    assert.deepEqual(c.de("_queueSave"), [[c.folhas[0].id, 0]]);
  });

  it("Como está vira a folha sem a IA; sem IA nenhuma, só o Adicionar, com o aviso", () => {
    const c = nova(new Caderno({ extract: {} }), "text");
    c._setForm({ text: "  Senha do portão: inventada  " });
    c.toca("Como está");
    assert.deepEqual([c.folhas[0].text, c.pedidos], ["Senha do portão: inventada", []]);
    const s = nova(new Caderno({}, { ai: { ready: false } }), "text");
    assert.match(s.janelaTxt, /Sem IA configurada: a mensagem vira uma folha do jeito que está\./);
    s._readText(true);
    assert.equal(s.de("_cursorNo").length, 2, "vazia, volta para o campo");
    s._setForm({ text: "Pagar a luz" });
    s.toca("Adicionar");
    assert.equal(s.folhas[0].text, "Pagar a luz");
  });

  it("a IA que não responde: o texto fica como veio; a que não devolve nada: diz", async () => {
    const c = nova(new Caderno({ extract: new Error("x") }), "text");
    await c._runExtract({ text: " comprar pão " });
    assert.match(c.janelaTxt, /Texto original\. A IA não respondeu, então mantive o texto como veio\./);
    assert.equal(c._form.result, "comprar pão");
    const grande = Object.assign(new Error("A mensagem é grande demais para a IA."), { code: "grande" });
    const g = nova(new Caderno({ extract: grande }), "text");
    await g._runExtract({ text: "a" });
    assert.match(g.janelaTxt, /A mensagem é grande demais para a IA\./);
    const v = nova(new Caderno({ extract: { text: " " } }), "text");
    await v._runExtract({ text: "a" });
    assert.match(v.janelaTxt, /A IA não devolveu nada para essa mensagem\./);
  });

  it("o Colar põe o que foi copiado; sem deixar, diz como", async () => {
    const c = nova(undefined, "text");
    aparelho({ clipboard: { readText: async () => "da área de transferência" } });
    await c.toca("Colar");
    assert.equal(c._form.text, "da área de transferência");
    aparelho({ clipboard: { readText: async () => "" } });
    await c.toca("Colar");
    assert.deepEqual(c.toasts, ["Toque e segure no campo para colar"]);
  });
});

describe("as fotos que a IA leu", () => {
  const FOTO = { mime: "image/jpeg", data: "AA==", url: "blob:1", blob: {} };
  it("só a imagem vai para a IA; as fotos ficam no alto, e a revisão deixa pôr mais", async () => {
    const c = nova(new Caderno({ extract: { text: "Receita de bolo", provider: "Gemini" } }));
    c._setForm({ images: [FOTO, { pdf: true, nome: "conta.pdf" }] });
    await c._runExtract({ images: [FOTO] });
    assert.deepEqual(c.pedidos[0][1].images, [{ data: "AA==", mime: "image/jpeg" }]);
    assert.match(c.janelaTxt, /Lido por Gemini\./);
    assert.match(render(c._renderNewSheet()).html, /<img src="blob:1".*title="conta\.pdf"/s);
    c.toca("Mais fotos");
    c.toca("Digitalizar mais");
    assert.deepEqual([c.de("_pickFiles"), c.de("_openCamera").length], [[["photos"]], 1]);
    await c._runExtract({ images: [FOTO], appending: true });
    assert.equal(c._form.result, "Receita de bolo\n\nReceita de bolo", "o que chega entra embaixo do que já havia");
  });

  it("não achou nada, ou falhou: o porquê, nas opções ou na revisão", async () => {
    for (const [r, diz] of [[{ text: "" }, /Não consegui ler essa foto\. Tente mais de perto e com boa luz\./], [new Error("O Gemini recusou."), /O Gemini recusou\./], [new Error(""), /Algo deu errado/]]) {
      const c = nova(new Caderno({ extract: r }));
      await c._runExtract({ images: [FOTO] });
      assert.equal(c._form.step, "pick");
      assert.match(c.janelaTxt, diz);
      c._setForm({ step: "review", result: "o que já havia" });
      await c._runExtract({ images: [FOTO], appending: true });
      assert.deepEqual([c._form.step, c._form.result], ["review", "o que já havia"]);
      assert.match(c.janelaTxt, diz);
    }
  });

  it("Cancelar enquanto lê: volta, e a resposta que chega depois não aparece", async () => {
    for (const r of [{ text: "tarde" }, new Error("tarde")]) {
      const c = nova(new Caderno({ extract: r }));
      c._setForm({ step: "loading", prevStep: "pick", loadingText: "Lendo a foto com IA…" });
      const vai = c._runExtract({ images: [FOTO] });
      assert.match(c.janelaTxt, /^Lendo… Lendo a foto com IA…/);
      c.toca("Cancelar");
      await vai;
      assert.deepEqual([c._form.step, c._form.result], ["pick", ""]);
    }
  });
});

describe("Falar", () => {
  it("o que foi dito vai para a IA como uma mensagem, e a revisão mostra o que se ouviu", async () => {
    const c = nova(new Caderno({ extract: { text: "Comprar ração", provider: "Gemini" } }), "voice");
    assert.equal(c._falando(), true);
    c._ouviu("lembrar de comprar ração");
    assert.equal(c._form.loadingText, "Organizando com IA…");
    assert.equal(c._passoFalar(), true, "a janela continua pequena");
    await espera();
    assert.match(c.janelaTxt, /^Revisar folha Organizado por Gemini\. lembrar de comprar ração/);
    c._sheet = "gravar";
    assert.equal(c._passoFalar(), true, "o Gravar conversa também é a janela pequena");
  });

  it("o Voltar para o microfone e vai para as opções", () => {
    const c = nova(undefined, "voice");
    let parou = 0;
    c._stopVoice = () => parou++;
    c.toca("Voltar");
    assert.deepEqual([parou, c._form.step], [1, "pick"]);
  });
});

describe("criar a folha", () => {
  it("o bloco apagado em outro aparelho com a janela aberta: vai para o de sempre", () => {
    const c = nova();
    c._setForm({ target: "sumiu" });
    c._createFromText("Oi");
    assert.equal(c.folhas[0].block, "casa");
    c._createFromText("   ");
    assert.equal(c.folhas.length, 1, "vazia, não cria");
  });

  it("Adicionar e abrir outro fica na janela; com a foto da receita, ela vai junto", () => {
    const c = nova();
    c._setForm({ step: "review", result: "Um" });
    c.toca("Adicionar e abrir outro");
    assert.deepEqual([c._sheet, c.de("_outroFolha"), c.toasts], ["new", [["Um"]], []]);
    c._setForm({ step: "review", receita: true, result: "Bolo", foto: { url: "blob:bolo" }, note: "O site não trouxe o modo de preparo.", provider: "Gemini" });
    assert.match(render(c._renderNewSheet()).html, /src="blob:bolo" alt="Foto da receita"/);
    assert.match(c.janelaTxt, /Lido por Gemini\. O site não trouxe o modo de preparo\./);
    assert.doesNotMatch(c.janelaTxt, /Mais fotos/);
    c.toca("Adicionar");
    assert.deepEqual(c.de("_criaComFoto"), [["Bolo", false]]);
  });

  it("o texto repartido em várias folhas: fica o aviso disso", () => {
    const c = nova();
    c._putPage = (p) => c.folhas.push({ ...p, text: "metade" });
    c._createFromText("um texto enorme");
    assert.deepEqual(c.toasts, []);
  });

  it("a seta da revisão volta pelo histórico quando o passo entrou nele", () => {
    const c = nova();
    const h = historico({ rvStep: true });
    const foi = [];
    h.go = (n) => foi.push(n);
    c._passo = true;
    c._setForm({ step: "review", result: "x" });
    c.toca("Voltar");
    h.state = { rvStep: true, rvOver: true };
    c.toca("Voltar");
    assert.deepEqual([foi, c._form.step], [[-1, -2], "review"]);
  });
});
