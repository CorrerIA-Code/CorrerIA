// ResolvIA: nenhuma mensagem crua na tela. O erro do navegador e o do programa viram uma frase com o que fazer; a sessão que acabou, o app parado e
// o arquivo grande demais têm a sua; e o que um cartão busca sozinho e não chega tem o Tentar de novo no lugar.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { newPage, textOf, buttonsOf } from "./_page.mjs";

newPage(); // o lit procura o navegador quando carrega
const { why, withWhy, failedMsg, noSentence, didNotSave, NO_CONNECTION, FAILED_MSG } = await import("../frontend/src/helpers/util.js");
const { AiPanels } = await import("../frontend/src/shared/ai-panels.js");
await import("../frontend/src/shared/usage-panel.js");
const { html, nothing } = await import("../frontend/vendor/lit-all.min.js");

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
/** Um método da classe do app, para rodar com um this de mentira. */
const method = (name, uses = {}) => {
  const i = src.search(new RegExp(`\\n  (async )?${name}\\(`));
  assert.ok(i > 0, name);
  const code = src.slice(i + 3, src.indexOf("\n  }\n", i) + 4);
  return new Function(...Object.keys(uses), code.startsWith("async ") ? `return async function ${code.slice(6)}` : `return function ${code}`)(...Object.values(uses));
};
const warn = console.warn;
let log = [];
before(() => (console.warn = (e) => log.push(e)));
after(() => (console.warn = warn));

describe("a frase de um erro", () => {
  const ship = Object.assign(new Error("The requested file could not be read"), { name: "NotReadableError" });
  it("a do servidor vai como veio; a do navegador e a vazia viram a frase, e vão para o registro", () => {
    log = [];
    assert.equal(why(new Error("O disco está cheio.")), "O disco está cheio.");
    assert.equal(why({ message: "Lista cheia.", code: "x" }), "Lista cheia.");
    assert.deepEqual(log, []);
    assert.equal(why(ship, "Essa foto não abriu."), "Essa foto não abriu.");
    assert.equal(why(undefined), FAILED_MSG);
    assert.deepEqual(log, [ship, undefined]);
    assert.equal(why(new TypeError("Failed to fetch")), NO_CONNECTION);
  });
  it("com o que não foi na frente; as que já dizem tudo vão sozinhas; sem um porquê, só o Tente de novo", () => {
    assert.equal(withWhy("Os pontos não foram.", new Error("Os pontos vão de 0 a 1000.")), "Os pontos não foram. Os pontos vão de 0 a 1000.");
    assert.equal(withWhy("Os pontos não foram.", ship), "Os pontos não foram. Tente de novo.");
    assert.equal(withWhy("Os pontos não foram.", new TypeError("x")), `Os pontos não foram. ${NO_CONNECTION}`);
    assert.equal(failedMsg("Não consegui importar.", ship), "Não consegui importar. Tente de novo.");
    assert.equal(failedMsg("Não consegui importar.", Object.assign(new Error(FAILED_MSG), { code: "failed" })), "Não consegui importar. Tente de novo.");
    assert.equal(failedMsg("Não consegui importar.", new TypeError("x")), NO_CONNECTION);
    assert.equal(failedMsg("Não consegui importar.", noSentence({ status: 401 })), "A sessão do Home Assistant expirou. Recarregue a página.");
    assert.equal(failedMsg("Não consegui importar.", noSentence({ status: 502 })), "O ResolvIA não respondeu. Espere um pouco e tente de novo.");
  });
  it("a resposta sem a frase do servidor: a sessão, o arquivo que não passa, o app parado", () => {
    const src = (res) => [noSentence(res).code, noSentence(res).message];
    assert.deepEqual(src({ ok: true, status: 200 }), ["sessao", "A sessão do Home Assistant expirou. Recarregue a página."]);
    assert.deepEqual([401, 403, 413, 500, 502].map((status) => src({ ok: false, status })[0]), ["sessao", "sessao", "too_big", "app_fora", "app_fora"]);
  });
  it("no meio de um salvar, a do navegador também não vai", () => {
    const host = { _salvando: { faltou: [] } };
    didNotSave(host, ship, "um anexo", "não usa");
    assert.deepEqual(host._salvando.faltou, [{ oque: "um anexo", porque: FAILED_MSG, rede: false }]);
  });
});

describe("Avisar o que vence hoje: as pessoas da casa que não chegam", () => {
  it("a frase e o Tentar de novo, que procura outra vez", async () => {
    let requests = 0;
    const responses = [new Error("Request failed"), [{ id: "person.ana", name: "Ana", phone: true, me: true }]];
    const t = {
      _app: (k, d) => (k === "due_alert" ? true : d),
      _alertChosen: () => null,
      _personColor: () => "",
      _prefsRemote: true,
      requestUpdate() {},
      hass: { callWS: async () => { const r = responses[requests++]; if (r instanceof Error) throw r; return r; } },
      _loadAlertPeople: method("_loadAlertPeople"),
      _renderDueAlert: method("_renderDueAlert", { html, nothing, icon: () => nothing, live: (v) => v, timeSlots: (x) => [x] }),
    };
    const sw = () => nothing;
    assert.match(textOf(t._renderDueAlert(sw)), /Procurando as pessoas da casa…/);
    await new Promise((r) => setImmediate(r));
    assert.match(textOf(t._renderDueAlert(sw)), /Quem recebe Não consegui ver as pessoas da casa\. Tentar de novo/);
    assert.equal(requests, 1, "não pede de novo a cada desenho da tela");
    buttonsOf(t._renderDueAlert(sw)).find((b) => b.texto === "Tentar de novo").fn();
    t._renderDueAlert(sw);
    await new Promise((r) => setImmediate(r));
    assert.match(textOf(t._renderDueAlert(sw)), /Quem recebe .*Ana/);
    assert.equal(requests, 2);
  });
});

describe("Uso da IA que não chega", () => {
  const screen = (responses) => {
    const t = Object.assign(new (AiPanels(class {}))(), {
      pedidos: 0,
      requestUpdate() {},
      _ai: { entities: [] },
      _secHead: (ic, title) => html`<h2>${title}</h2>`,
      hass: { resolvia: {}, callWS: async () => { const r = responses[t.pedidos++]; if (r instanceof Error) throw r; return r; } },
    });
    return t;
  };
  const TODAY = { chamadas: 0, erros: 0 };
  it("a frase e o Tentar de novo, que pede outra vez; antes, um Carregando sem fim", async () => {
    const t = screen([new Error("Request failed"), {}]);
    await t._loadUsage();
    assert.equal(textOf(t._renderUsage()), "Uso da IA O ResolvIA não respondeu. Tentar de novo");
    buttonsOf(t._renderUsage()).at(-1).fn();
    assert.equal(t.pedidos, 2);
    assert.match(textOf(t._renderUsage()), /^Uso da IA .*Carregando…/, "enquanto pede");
    await new Promise((r) => setImmediate(r));
    assert.equal(t._usageErro, "");
  });
  it("sem conexão: a frase dela; e o que já tinha chegado continua", async () => {
    const t = screen([new TypeError("Failed to fetch"), { hoje: TODAY }, new Error("x")]);
    await t._loadUsage();
    assert.equal(t._usageErro, "Sem conexão com o Home Assistant.");
    await t._loadUsage();
    await t._loadUsage();
    assert.deepEqual(t._usage, { hoje: TODAY });
  });
});

describe("cada coisa com o seu nome, uma vez só", () => {
  it("2.176.0 (RE-T35): a IA que saiu do Home Assistant tem nome, no cartão da IA e no Uso da IA (era «google ai task»)", () => {
    const request = (ia) => ({ tipo: "conversa", ia, resultado: "ok", segundos: 1, tokens: 10, quando: new Date().toISOString() });
    const t = Object.assign(new (AiPanels(class {}))(), {
      _ai: { entities: [{ id: "ai_task.ollama_ai_task", name: "A de casa" }] },
      _secHead: () => nothing,
      _usage: { hoje: { chamadas: 4 }, semana: {}, mes: {}, dias: [], ultimas: ["ai_task.google_ai_task", "ai_task.ollama_ai_task", "", undefined].map(request) },
    });
    const names = [...textOf(t._renderUsage()).matchAll(/Conversa por chat (.+?) 1 s/g)].map((m) => m[1]);
    assert.deepEqual(names, ["Google AI Task", "A de casa", "padrão do Home Assistant", "padrão do Home Assistant"], "o nome que a pessoa deu vale mais");
    // no cartão da IA, a escolhida que não está mais na lista continua nela, com o nome
    assert.match(src, /selected>\$\{aiLabel\(/);
  });
  it("RE-T35: o «Olá, Ana» no alto das telas, menos no Agora, onde a folha já diz «Bom dia, Ana»", () => {
    const t = { hass: { user: { name: "Ana de Exemplo" } }, _renderBrandRow: (name) => html`<p>${name ? `Olá, ${name}` : "sem o olá"}</p>`, _cardData: () => nothing };
    t._renderPageHead = method("_renderPageHead", { html, nothing, icon: () => nothing, PAGE_IC: {} });
    assert.equal(textOf(t._renderPageHead("Tarefas", null)), "Olá, Ana Tarefas");
    assert.equal(textOf(t._renderPageHead("Agora", null, false, false)), "sem o olá Agora");
    assert.match(readFileSync(new URL("../frontend/src/screens/suggest.js", import.meta.url), "utf8"), /_renderPageHead\("Agora", null, false, false\)/);
  });
  it("2.176.0 (RE-T24): embaixo do campo recusado, o que falta, e só nele", () => {
    const t = { _missing: "summary", _whatIsMissing: method("_whatIsMissing", { html, nothing }) };
    assert.equal(textOf(t._whatIsMissing("summary", "Escreva o nome da tarefa.")), "Escreva o nome da tarefa.");
    assert.equal(t._whatIsMissing("name", "Escreva o nome da lista."), nothing);
    t._missing = "";
    assert.equal(t._whatIsMissing("summary", "Escreva o nome da tarefa."), nothing);
    for (const [field, sentence] of [["summary", 'taskOrItem(target, "Escreva o nome da tarefa.", "Escreva o nome do item.")'], ["name", '"Escreva o nome da lista."']]) {
      assert.ok(src.includes(`aria-describedby="missing-${field}"`) && src.includes(`\${this._whatIsMissing("${field}", ${sentence})}`), field);
    }
  });
});
