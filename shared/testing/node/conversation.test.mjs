// A Conversa na tela (shared/lit/conversation.js): abrir, mandar, o que a IA propõe, os arquivos do clipe e da câmera e o que volta para a caixa quando
// não deu. O microfone: conversation-mic.test.mjs. O mesmo teste nos três apps.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, text } from "./_lit.mjs";
import { attached, browser, open, Panel, pdf, send, settle, type } from "./_conversation.mjs";

describe("abrir a Conversa", () => {
  it("o botão só aparece com a IA ligada; aberta no computador, o cursor vai para a caixa", async () => {
    const p = new Panel();
    let focus = 0;
    p.campos[".chat-input textarea"] = { focus: () => focus++ };
    click(p._renderChatBtn(), "Conversar com a IA");
    await settle();
    assert.deepEqual([p._sheet, focus], ["chat", 1]);
    p._app_.ai_off = true;
    assert.equal(text(p._renderChatBtn()), "");
  });

  it("o F3 de novo e o × fecham; com outra janela aberta, a tecla não é dela", async () => {
    const p = await open();
    let stopped = 0;
    const press = (more) => browser.listeners.keydown({ key: "F3", preventDefault: () => stopped++, stopPropagation() {}, ...more });
    press({ ctrlKey: true });
    assert.equal(p._sheet, "chat");
    press();
    assert.deepEqual([p._sheet, stopped], [null, 1]);
    press();
    assert.equal(stopped, 1);
    p._openChat();
    click(p.view, "Fechar");
    assert.equal(p._sheet, null);
  });

  it("as conversas novas aparecem: a lista rola até a última mensagem, uma vez por mensagem", async () => {
    const p = await open();
    const log = (p.campos[".chat-log"] = { scrollTop: 0, scrollHeight: 900 });
    p._chatAfterRender();
    assert.equal(log.scrollTop, 900);
    log.scrollTop = 10;
    p._chatAfterRender();
    assert.equal(log.scrollTop, 10, "quem subiu para ler não é levado de volta");
  });

  it("os modelos do Editar perguntas são os que ainda não estão à mão", async () => {
    assert.deepEqual((await open())._chatModels(), ["Quem faz o quê?"]);
  });
});

describe("mandar e receber", () => {
  it("a mensagem e a tela vão para a IA, a resposta e o que ela propõe aparecem, e a caixa fica livre", async () => {
    const p = await open({ reply: "Posso criar.", actions: [{ tipo: "criar", nome: "Pão" }, { tipo: "criar", nome: "Leite" }] });
    await send(p, "Põe pão e leite");
    assert.deepEqual([p.sent.messages, p.sent.context, p._chatState().draft, p._chatState().busy], [[{ role: "user", text: "Põe pão e leite" }], { tela: "Agora" }, "", false]);
    assert.match(text(p.view), /Põe pão e leite Posso criar\. Criar Pão .*Criar Leite .*Fazer todas \(2\)/);
    click(p.view, "Fazer todas (2)");
    await settle();
    assert.deepEqual(p.done, [[1, 0], [1, 1]]);
    assert.match(text(p.view), /Criar Pão Feito Criar Leite Feito/);
    await p._chatDoAll(1);
    await p._chatDoAll(9);
    assert.equal(p.done.length, 2, "as feitas não se fazem de novo");
    await send(p, "Obrigada");
    assert.equal(p.sent.messages.length, 3, "a conversa toda vai junto");
  });

  it("o «Como faço para…?» vira um botão que abre a tela, e o Fazer todas não o aperta; sem frase, vai o que foi proposto", async () => {
    globalThis.abreCaminho = { sabe: () => true };
    const p = await open({ actions: [{ tipo: "criar", nome: "Pão" }], caminhos: [["Mais", "Sobre"]] });
    await send(p, "Onde vejo a versão?");
    assert.match(text(p.view), /Criar Pão .*Sobre Mais/);
    await p._chatDoAll(1);
    assert.deepEqual(p.done, [[1, 0]]);
    await send(p, "Obrigada");
    assert.equal(p.sent.messages[1].text, "Criar Pão; Sobre");
    delete globalThis.abreCaminho;
  });

  it("a conversa fica guardada na aba, e a Nova conversa a limpa", async () => {
    await send(await open(), "Oi");
    const again = await open();
    assert.match(text(again.view), /Oi Certo\./);
    click(again.view, "Nova conversa");
    assert.doesNotMatch(text(again.view), /Certo/);
    assert.deepEqual(new Panel()._chatState().messages, []);
  });

  it("com a IA pensando, outro toque não manda de novo; sem resposta, diz por quê e deixa tentar", async () => {
    let answers;
    const p = await open(() => new Promise((ok, fail) => (answers = fail)));
    await send(p, "Oi");
    p._chatSend("Oi");
    assert.equal(p._chatState().messages.length, 1);
    answers(new Error("A IA está sem saldo."));
    await settle();
    assert.match(text(p.view), /A IA está sem saldo\./);
    assert.equal(p._chatState().busy, false);
  });

  it("uma pergunta pronta vai num toque, e o que estava escrito continua na caixa", async () => {
    const p = await open();
    type(p, "comprar pão");
    click(p.view, "O que vence hoje?");
    await settle();
    assert.deepEqual([p.sent.messages.at(-1).text, p._chatState().draft], ["O que vence hoje?", "comprar pão"]);
  });
});

describe("os arquivos", () => {
  it("o clipe abre o seletor, e o arquivo escolhido vai com a mensagem; na conversa fica só o nome", async () => {
    const p = await open();
    p._chatAttach("arquivo");
    assert.deepEqual([browser.picker.accept, browser.picker.multiple], ["image/*,application/pdf", true]);
    browser.picker.files = [];
    browser.picker.change();
    assert.deepEqual([attached(p), browser.picker.removed], [[], true], "desistiu de escolher");
    p._chatAttach("arquivo");
    browser.picker.files = [pdf("conta.pdf"), pdf("nota.pdf")];
    browser.picker.change();
    await settle();
    assert.match(text(p.view), /conta\.pdf.*nota\.pdf/);
    click(p.view, "Tirar nota.pdf");
    await send(p, "Quanto é?");
    assert.deepEqual(p.sent.files, [{ data: "conta.pdf", mime: "application/pdf", nome: "conta.pdf" }]);
    assert.deepEqual([attached(p), p._chatState().messages[0].anexos], [[], ["conta.pdf"]]);
    await send(p, "E a outra?");
    assert.deepEqual([p.sent.files, p.sent.messages[0].anexos], [[], ["conta.pdf"]]);
  });

  it("a galeria só mostra fotos; no app do Home Assistant do Android, uma de cada vez; a câmera é a do app", async () => {
    const p = await open();
    p.android = true;
    p._chatAttach("fotos");
    assert.deepEqual([browser.picker.accept, browser.picker.multiple], ["image/*", false]);
    p._chatAttach("camera");
    assert.deepEqual(p.camera, { chat: true });
    p._sheet = null;
    p._chatAddShots([{ data: "A", url: "blob:1" }, { data: "B", mime: "image/webp", url: "blob:2" }]);
    assert.deepEqual([p._sheet, attached(p)], ["chat", ["Foto 1.jpg", "Foto 2.jpg"]]);
    URL.revokeObjectURL = (url) => p.done.push(url);
    await send(p, "O que é isto?");
    assert.deepEqual([p.sent.files.map((f) => f.mime), p.done], [["image/jpeg", "image/webp"], ["blob:1", "blob:2"]]);
  });

  it("colado com o Ctrl+V, entra como o do clipe; com a Conversa fechada ou ouvindo, não", async () => {
    const p = await open();
    const paste = () => browser.listeners.paste({ clipboardData: { files: [pdf("colado.pdf")] }, preventDefault() {} });
    p._setChat({ rec: "on" });
    paste();
    p._setChat({ rec: null });
    browser.listeners.paste({ clipboardData: { files: [] } });
    await settle();
    assert.deepEqual(attached(p), []);
    paste();
    await settle();
    assert.deepEqual(attached(p), ["colado.pdf"]);
  });

  it("sem resposta, a mensagem com o arquivo volta inteira para a caixa, com o que se escreveu enquanto isso", async () => {
    let fails;
    const p = await open(() => new Promise((ok, no) => (fails = () => no(new Error("Sem conexão")))));
    await p._chatAddFiles([pdf("conta.pdf")]);
    await send(p, "Quanto é?");
    type(p, "e quando vence?");
    fails();
    await settle();
    assert.deepEqual([p._chatState().draft, attached(p), p._chatState().messages], ["Quanto é?\ne quando vence?", ["conta.pdf"], []]);
    p._chatSend("O que vence hoje?", true);
    await settle();
    fails();
    await settle();
    assert.equal(p._chatState().draft, "Quanto é?\ne quando vence?", "a pergunta pronta não entra no que está escrito");
  });
});
