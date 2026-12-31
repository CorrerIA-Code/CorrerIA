// O que é igual nos três apps em Lit (ResolvIA, CronologIA e MemorIA). O mesmo arquivo nos três.
import { describe, it, mock, afterEach } from "node:test";
import assert from "node:assert/strict";
import fs, { APP_NAME, partsOf } from "./_source.mjs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { newPage, draw, buttonsOf } from "./_page.mjs";
import { freePort } from "./_free-port.mjs";

const ROOT = new URL("../", import.meta.url);
const APP = APP_NAME;
const read = (f) => fs.readFileSync(new URL(f, ROOT), "utf8").replace(/\r\n/g, "\n");
const lib = (f) => import(new URL(partsOf(`rootfs/app/${f}`)[0], ROOT).href);
const css = read("frontend/src/styles/styles.js");
/** O que vai dentro da primeira regra que começa com o seletor. */
const ruleDef = (selector, src = css) => {
  const i = src.indexOf(`\n  ${selector} {`);
  assert.ok(i >= 0, selector);
  return src.slice(i, src.indexOf("}", i));
};

it("o aviso de baixo mostra a frase inteira: o fim dela, que diz o que fazer, não é cortado", () => {
  assert.doesNotMatch(ruleDef(".toast span"), /line-clamp|overflow: hidden|text-overflow|max-height/);
});

describe("a porta dos servidores de teste", () => {
  it("fica fora da faixa que o sistema dá às ligações, e a ocupada não vale", async () => {
    for (const port of await Promise.all(Array.from({ length: 20 }, freePort))) assert.ok(port >= 20_000 && port < 32_000, String(port));
    const busy = await freePort();
    const server = http.createServer();
    await new Promise((ok) => server.listen(busy, "0.0.0.0", ok));
    const next = [busy, busy, 31_999].map((p) => (p - 20_000) / 12_000 + 1e-9); // sorteia duas vezes a ocupada
    const random = mock.method(Math, "random", () => next.shift());
    assert.equal(await freePort(), 31_999);
    random.mock.restore();
    await new Promise((ok) => server.close(ok));
  });
});

describe("o nome de quem abriu a tela", () => {
  it("chega com o acento, como o Ingress manda (UTF-8)", async () => {
    const { userName } = await lib("shared/session.js");
    assert.equal(typeof userName, "function");
    const sent = (name) => Buffer.from(name, "utf8");
    const server = http.createServer((req, res) => res.end(JSON.stringify(userName(req.headers)))).listen(0, "127.0.0.1");
    await new Promise((ok) => server.once("listening", ok));
    const ask = (headers) => new Promise((ok, no) => {
      const { port } = server.address();
      const req = http.request({ port, host: "127.0.0.1", headers }, (res) => { let t = ""; res.on("data", (c) => { t += c; }); res.on("end", () => ok(JSON.parse(t))); });
      req.on("error", no); req.end();
    });
    try {
      assert.equal(await ask({ "X-Remote-User-Display-Name": sent("José Conceição").toString("latin1") }), "José Conceição");
      assert.equal(await ask({ "X-Remote-User-Name": "ana" }), "ana", "sem o nome, o login");
      assert.equal(await ask({ "X-Remote-User-Display-Name": Buffer.from("José", "latin1").toString("latin1") }), "José", "o que já veio em latin-1 fica como está");
      assert.equal(await ask({}), "");
      assert.equal(userName({ "x-remote-user-display-name": "Zoë 😀" }), "Zoë 😀");
    } finally {
      server.close();
    }
  });
  it("a sessão da tela lê o nome por ali", () => {
    assert.match(read("rootfs/app/routes/session.js"), /userName\(headers\)/);
    assert.doesNotMatch(read("rootfs/app/routes/session.js"), /headers\["x-remote-user-(?:display-)?name"\]/);
  });
});

describe("o número do aviso na barra, claro e escuro", () => {
  const lightPower = (hex) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const contrast = (a, b) => {
    const [x, y] = [lightPower(a), lightPower(b)].sort((m, n) => n - m);
    return (x + 0.05) / (y + 0.05);
  };
  const sixItems = (hex) => (hex.length === 4 ? `#${[...hex.slice(1)].map((c) => c + c).join("")}` : hex);
  it("a letra se lê sobre o coral nos dois temas (4,5:1)", () => {
    const pairs = [...css.matchAll(/--rv-late: (#[0-9a-f]{6});[^\n]*\n\s*--rv-on-late: (#[0-9a-f]{3,6});/g)].map((m) => [m[1], sixItems(m[2])]);
    assert.equal(pairs.length, 2, "um no claro e um no escuro");
    for (const [background, letter] of pairs) assert.ok(contrast(background, letter) >= 4.5, `${letter} sobre ${background}: ${contrast(background, letter).toFixed(2)}`);
  });
  it("a barra de baixo, a barra lateral e o microfone ligado usam essa letra", () => {
    for (const s of [".tab .badge", ".side-badge"]) assert.match(ruleDef(s), /color: var\(--rv-on-late\);/, s);
    assert.match(read("frontend/src/shared/chat.js"), /\.chat-mic\.on \{ background: var\(--rv-late\); color: var\(--rv-on-late\); \}/);
  });
});

describe("a janela de confirmar", () => {
  it("o Cancelar e o Apagar têm metade da largura cada um", () => {
    assert.match(ruleDef(".confirm-text + .sheet-actions > .btn"), /flex: 1 1 0;\s+min-width: 0;\s+padding-inline: 10px;/);
  });
});

describe("a barra lateral", () => {
  it("um nome comprido não passa da barra (no ResolvIA e no MemorIA, as listas e os blocos)", () => {
    if (css.includes("\n  .side-lists {")) assert.match(ruleDef(".side-lists"), /grid-template-columns: minmax\(0, 1fr\);/);
    else assert.equal(APP, "cronologia");
  });
});

describe("o alto das listas, na primeira vez", () => {
  it("o Filtros e o Agrupar por: fechados no celular, abertos no computador; depois, como a pessoa deixou", async () => {
    const p = newPage();
    const { closedTop } = await import("../frontend/src/shared/search.js");
    p.win.midias.push("(min-width: 1000px)");
    assert.deepEqual([null, undefined, true, false].map(closedTop), [false, false, true, false], "no computador");
    newPage({ celular: true });
    assert.deepEqual([null, undefined, true, false].map(closedTop), [true, true, true, false], "no celular");
  });
});

describe("as Configurações em linhas de dois, no computador", () => {
  it("um cartão só à vista (a busca que deixou um) usa a largura toda; os de dentro de uma caixa contam um a um", async () => {
    const p = newPage();
    const { SearchMixin } = await import("../frontend/src/shared/search.js");
    const t = new (SearchMixin(class {}))();
    t._cfgPairs(); // antes do primeiro desenho
    t.renderRoot = p.doc.body;
    t._cfgPairs();
    p.quadros(); // uma tela sem as linhas de dois
    const grid = p.html('<div class="cfg-pairs"><div class="panel" id="a"></div><div class="cfg-together"><div class="panel" id="b"></div><div class="panel" id="c" hidden></div></div></div>');
    const account = () => (t._cfgPairs(), t._cfgPairs(), p.quadros(), grid.classList.contains("mosaic-one"));
    assert.equal(account(), false);
    p.doc.querySelector("#a").hidden = true;
    assert.equal(account(), true);
    p.doc.querySelector("#c").hidden = false;
    assert.equal(account(), false);
  });
});

describe("a cor em botões com o nome", () => {
  it("uma escolha entre várias, com o nome do campo; tocar escolhe", async () => {
    newPage();
    const { colorPicker } = await import("../frontend/src/shared/look.js");
    const palette = [{ id: "rosa", label: "Rosa", fill: "#ff77a9" }, { id: "azul", label: "Azul", fill: "#62b5ff" }];
    const chosenList = [];
    const v = (o = {}) => colorPicker({ palette, value: "azul", onPick: (id) => chosenList.push(id), ...o });
    assert.match(draw(v()).html, /role="radiogroup" aria-label="Cor do módulo"/);
    assert.match(draw(v({ rotulo: "Cor" })).html, /role="radiogroup" aria-label="Cor"/);
    assert.deepEqual([...draw(v()).html.matchAll(/class="tsw (on)?" role="radio" aria-checked="(true|false)" style="--a:(#\w+)"/g)].map((m) => m.slice(1)), [[undefined, "false", "#ff77a9"], ["on", "true", "#62b5ff"]]);
    const bs = buttonsOf(v());
    assert.deepEqual(bs.map((b) => b.texto), ["Rosa", "Azul"]);
    bs[0].fn();
    assert.deepEqual(chosenList, ["rosa"]);
  });
  it("nenhuma janela usa as bolinhas de antes", () => {
    for (const f of fs.readdirSync(new URL("frontend/src/", ROOT)).filter((x) => x.endsWith(".js"))) assert.doesNotMatch(read(`frontend/src/${f}`), /class="swatches/, f);
  });
});

describe("a entrada da tela", () => {
  it("carrega o componente do app: sem ele, a página abre vazia", () => {
    const [inputData, screen] = { resolvia: ["app-main", "resolvia-panel"], cronologia: ["main", "cronologia-app"], memoria: ["main", "memoria-app"] }[APP];
    assert.match(read(`frontend/src/${inputData}.js`), new RegExp(`^import "\\./core/${screen}\\.js";`, "m"));
    assert.match(read("frontend/preview/preview.js"), new RegExp(`^import "\\.\\./src/core/${screen}\\.js";`, "m"), "e a prévia também");
    assert.match(read(`frontend/src/core/${screen}.js`), new RegExp(`customElements\\.define\\("${screen}"`));
  });
});

describe("os ícones dos botões", () => {
  it("nenhum CSS esconde o ícone por falta de lugar (quem decide, medindo, é o no-clipping.js): só as abas das Configurações", () => {
    const theyHide = [];
    for (const f of fs.readdirSync(new URL("frontend/src/", ROOT)).filter((n) => n.endsWith(".js")))
      for (const [, sel] of read(`frontend/src/${f}`).matchAll(/([^{}]+)\{\s*display:\s*none;?\s*\}/g)) {
        const s = sel.replace(/\/\*[\s\S]*?\*\//g, "").trim();
        if (/(^|[\s>])(\.i|svg)(\s*,|$)/.test(s)) theyHide.push(s);
      }
    assert.deepEqual(theyHide, [".more-tabs .i"]);
  });
});

describe("o Selecionar, igual nos três", () => {
  const search = read("frontend/src/shared/search.js");
  it("a marca é o círculo de 26 px; a marcada, cheia na cor do app", () => {
    assert.match(ruleDef(".sel-mark", search), /width: 26px; height: 26px; border-radius: 50%; border: 2px solid/);
    assert.match(ruleDef(".sel-mark.on", search), /background: var\(--rv-accent\)/);
  });
  it("a barra dos botões tem fundo e encosta embaixo: a lista não aparece através dela", () => {
    const bar = ruleDef(".sel-bar", search);
    assert.match(bar, /position: sticky;/);
    assert.match(bar, /bottom: 0;/);
    assert.match(bar, /background: var\(--rv-bg\);/);
    assert.match(ruleDef(".sel-bar .btn.outline", search), /background: var\(--rv-surface\)/);
  });
  it("nenhuma outra folha de estilo muda o tamanho da marca nem o lugar da barra", () => {
    const theyChange = [];
    for (const f of fs.readdirSync(new URL("frontend/src/", ROOT)).filter((x) => x.endsWith(".js") && !x.endsWith("search.js")))
      for (const [, sel, body] of read(`frontend/src/${f}`).matchAll(/\n *([^\n{}]*\.sel-(?:mark|bar)[^\n{}]*) \{([^{}]*)\}/g))
        if (/(^|[\s;])(width|height|border-radius|position|bottom)\s*:/.test(body)) theyChange.push(`${f}: ${sel.trim()}`);
    assert.deepEqual(theyChange, []);
  });
});

describe("o que não carregou", () => {
  it("sem rede, a frase do Home Assistant; com o app parado, a dele; nunca o texto do navegador, em inglês", async () => {
    newPage();
    const { didNotCome } = await import("../frontend/src/shared/search.js");
    assert.equal(didNotCome(new TypeError("Failed to fetch"), "MemorIA"), "Sem conexão com o Home Assistant.");
    assert.equal(didNotCome(Object.assign(new Error("Sem conexão com o MemorIA"), { code: "disconnected" }), "MemorIA"), "Sem conexão com o Home Assistant.");
    assert.equal(didNotCome(new Error("502"), "MemorIA"), "O MemorIA não respondeu.");
  });

  it("o Tentar de novo fica embaixo da frase e chama quem carrega", async () => {
    newPage();
    const { again } = await import("../frontend/src/shared/search.js");
    let times = 0;
    const v = again("Sem conexão com o Home Assistant.", () => times++);
    assert.match(draw(v).html, /<div class="panel did-not-come" role="status"><p>Sem conexão com o Home Assistant\.<\/p><button type="button" class="btn outline"/);
    const [b, ...more] = buttonsOf(v, "click");
    assert.equal(b.texto, "Tentar de novo");
    assert.equal(more.length, 0);
    b.fn();
    assert.equal(times, 1);
  });
});

describe("a instalação", () => {
  it("o Home Assistant religa o app quando ele trava", () => {
    assert.match(read("config.yaml"), /\nwatchdog: "tcp:\/\/\[HOST\]:\[PORT:8099\]"/);
  });
});

describe("um campo que a ferramenta não tem", () => {
  it("a frase diz quais valem; com tudo certo, nada", async () => {
    const { unknownArgument } = await lib("correria.js");
    assert.equal(unknownArgument({ nome: "Pão" }, ["nome", "cor"]), "");
    assert.equal(unknownArgument({}, []), "");
    assert.equal(unknownArgument({ nome: "Pão", valor: 3, prazo: "hoje" }, ["nome", "cor"]), "Argumento desconhecido: prazo, valor. Valem: nome, cor.");
    assert.equal(unknownArgument({ x: 1 }, []), "Argumento desconhecido: x. Valem: nenhum.");
  });
  it("o campo de uma opção desligada não é desconhecido, e não entra nos que valem", async () => {
    const { unknownArgument } = await lib("correria.js");
    assert.equal(unknownArgument({ comodo: "Sala" }, ["nome", "comodo"], ["nome"]), "");
    assert.equal(unknownArgument({ x: 1 }, ["nome", "comodo"], ["nome"]), "Argumento desconhecido: x. Valem: nome.");
  });
});

describe("Falar pelo Gemini e pelo ChatGPT do CorrerIA", () => {
  const PCM = Buffer.alloc(32000, 7); // um segundo
  const HA = [{ entity_id: "stt.casa", state: "unknown", attributes: { friendly_name: "Voz da casa" } }];
  /** Um CorrerIA de mentira (um servidor HTTP local, sem rede), o central.json dele e o Falar deste app. */
  async function scene(t, { ligado: isEnabled = true, motores: engines = HA, escolha: choice = "correria.gemini" } = {}) {
    const [{ Correria }, { Voice }] = [await lib("correria.js"), await lib("voice.js")];
    const c = { pedidos: [], usos: [], ligado: isEnabled, escolha: choice, responde: [200, { texto: " Comprar leite amanhã. ", modelo: "gemini-de-mentira", uso: { entrada: 50, saida: 8, custo_usd: 0.0001 } }] };
    const srv = http.createServer((req, res) => {
      const parts = [];
      req.on("data", (p) => parts.push(p));
      req.on("end", () => {
        c.pedidos.push({ rota: req.url, app: req.headers["x-app"], corpo: JSON.parse(Buffer.concat(parts).toString("utf8")) });
        res.writeHead(c.responde[0], { "content-type": "application/json" }).end(JSON.stringify(c.responde[1]));
      });
    });
    await new Promise((r) => srv.listen(0, "127.0.0.1", r));
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "falar-"));
    t.after(async () => {
      await new Promise((r) => (srv.closeAllConnections(), srv.close(r)));
      fs.rmSync(dir, { recursive: true, force: true });
    });
    c.central = (more) => fs.writeFileSync(path.join(dir, "central.json"), JSON.stringify({ versao: 1, url: `http://127.0.0.1:${srv.address().port}`, ip_url: null, ...more }));
    c.central({ transcrever: { id: "correria.gemini", nome: "Gemini (pelo CorrerIA)", modelo: "gemini-de-mentira", rota: "/api/central/transcrever" } });
    const log = { info() {}, warn() {}, error() {} };
    const correria = new Correria({ about: { app: APP, nome: "App", assunto: "teste" }, dir: path.join(dir, APP), dataDir: path.join(dir, "data"), port: 1, version: "1", log, enabled: () => c.ligado, central: path.join(dir, "central.json") });
    const ha = { send: async (m) => (m.type === "get_states" ? engines : { pipelines: [] }) };
    c.voz = new Voice({ ha, rest: "http://127.0.0.1:9", token: "x", log, pick: () => c.escolha });
    c.voz.central = correria.toSpeak({ record: (u) => c.usos.push(u) });
    return c;
  }

  it("mais um motor da lista, no fim, só para quem escolhe; sem fala para texto no Home Assistant, serve também", async (t) => {
    const c = await scene(t, { escolha: "" });
    let st = await c.voz.status();
    assert.deepEqual([st.auto.engine, st.options.map((o) => o.name), st.missing], ["stt.casa", ["Voz da casa", "Gemini (pelo CorrerIA)"], false]);
    c.escolha = "correria.gemini";
    st = await c.voz.status();
    assert.deepEqual([st.ready, st.name, st.chosen, st.missing], [true, "Gemini (pelo CorrerIA)", true, false]);
    const noEngine = await scene(t, { motores: [], escolha: "" });
    st = await noEngine.voz.status();
    assert.deepEqual([st.ready, st.auto, st.options.map((o) => o.id)], [false, null, ["correria.gemini"]]);
    noEngine.escolha = "correria.gemini";
    assert.equal((await noEngine.voz.status()).ready, true);
  });

  it("o que foi dito volta como texto, e o pedido entra no Uso da IA com o custo", async (t) => {
    const c = await scene(t);
    assert.deepEqual(await c.voz.text(PCM), { text: "Comprar leite amanhã.", engine: "correria.gemini", name: "Gemini (pelo CorrerIA)" });
    assert.deepEqual(c.pedidos, [{ rota: "/api/central/transcrever", app: APP, corpo: { audio: PCM.toString("base64") } }]);
    const [{ seconds, ...u }] = c.usos;
    assert.ok(seconds >= 0);
    assert.deepEqual(u, { kind: "voz", entity: "correria.gemini", result: "ok", uso: { entrada: 50, saida: 8, custo_usd: 0.0001 } });
    await assert.rejects(c.voz.text(Buffer.alloc(100)), /Não ouvi nada/);
    assert.equal(c.pedidos.length, 1, "sem som, nada vai para o Google");
  });

  it("o que não deu, dito em palavras: nada entendido, o limite do dia, a chave recusada, sem resposta", async (t) => {
    const c = await scene(t);
    const says = async (status, body) => {
      c.responde = [status, body];
      return c.voz.text(PCM).then(() => "", (err) => err.message);
    };
    assert.equal(await says(200, { texto: "  " }), "Não entendi. Tente de novo, mais perto do microfone.");
    assert.equal(await says(429, { erro: "O limite de 100 pedidos por dia deste módulo acabou.", espera: 3600 }), "O limite do dia no CorrerIA acabou. Tente de novo em 1 h.");
    assert.equal(await says(403, {}), "O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA.");
    assert.equal(await says(503, {}), "O Gemini pelo CorrerIA não respondeu. Tente de novo.");
    assert.equal(await says(200, { data: 1 }), "Não deu para ler a resposta da IA. Tente de novo.");
    assert.deepEqual(c.usos.map((u) => u.result), ["ok", "cota", "erro", "erro", "formato"]);
  });

  it("sem a chave do Gemini lá, ou com o CorrerIA desligado aqui, volta o automático e a tela avisa", async (t) => {
    const c = await scene(t);
    c.central({ gerar: { rota: "/api/central/gerar" }, ia: [{ id: "correria.claude", nome: "Claude (pelo CorrerIA)" }] });
    let st = await c.voz.status();
    assert.deepEqual([st.ready, st.name, st.missing, st.options.length], [true, "Voz da casa", true, 1]);
    c.central({ transcrever: { rota: "/api/central/transcrever" } });
    assert.equal((await c.voz.status()).name, "Gemini pelo CorrerIA", "sem o nome lá, o de sempre");
    c.ligado = false;
    st = await c.voz.status();
    assert.deepEqual([st.name, st.missing], ["Voz da casa", true]);
    await assert.rejects(c.voz.central.texto("correria.gemini", PCM), /^Error: O Gemini pelo CorrerIA não está mais disponível/);
    assert.equal(c.pedidos.length, 0);
  });

  it("o ChatGPT (CorrerIA 1.195.0): mais um motor, e o pedido diz qual das duas; com só uma chave lá, só ela aparece", async (t) => {
    const c = await scene(t, { escolha: "correria.chatgpt" });
    const speeches = (...ia) => ({ transcrever: { id: "correria.gemini", nome: "Gemini (pelo CorrerIA)", rota: "/api/central/transcrever" }, falas: { rota: "/api/central/transcrever", ia } });
    const [G, C] = [{ id: "correria.gemini", nome: "Gemini (pelo CorrerIA)" }, { id: "correria.chatgpt", nome: "ChatGPT (pelo CorrerIA)" }];
    assert.equal((await c.voz.status()).missing, true, "o CorrerIA de antes só tem o Gemini");
    c.central(speeches(G, C, { id: "correria.claude", nome: "Claude" }, null));
    const st = await c.voz.status();
    assert.deepEqual([st.ready, st.name, st.options.map((o) => o.name)], [true, "ChatGPT (pelo CorrerIA)", ["Voz da casa", "Gemini (pelo CorrerIA)", "ChatGPT (pelo CorrerIA)"]]);
    assert.deepEqual(await c.voz.text(PCM), { text: "Comprar leite amanhã.", engine: "correria.chatgpt", name: "ChatGPT (pelo CorrerIA)" });
    assert.deepEqual(c.pedidos.pop().corpo, { audio: PCM.toString("base64"), ia: "correria.chatgpt" });
    assert.deepEqual([c.usos[0].kind, c.usos[0].entity, c.usos[0].result], ["voz", "correria.chatgpt", "ok"]);
    c.escolha = "correria.gemini";
    await c.voz.text(PCM);
    assert.equal(c.pedidos.pop().corpo.ia, "correria.gemini");
    c.escolha = "correria.chatgpt";
    c.responde = [503, {}];
    await assert.rejects(c.voz.text(PCM), /^Error: O ChatGPT pelo CorrerIA não respondeu\. Tente de novo\.$/);
    c.central({ falas: { rota: "/api/central/transcrever", ia: [{ id: "correria.chatgpt" }] } });
    assert.deepEqual((await c.voz.status()).options.slice(1), [{ id: "correria.chatgpt", name: "ChatGPT pelo CorrerIA", notice: "O áudio vai para a OpenAI." }], "um CorrerIA antigo não manda a frase: vale a que veio com o módulo");
    for (const [notice, shown] of [["O áudio vai para outro lugar.", true], ["<b>o áudio</b> vai para lá", false], [3, false], ["x".repeat(300), false]]) {
      c.central({ falas: { rota: "/api/central/transcrever", ia: [{ id: "correria.chatgpt", aviso: notice }] } });
      assert.equal((await c.voz.status()).options[1].notice, shown ? notice : "O áudio vai para a OpenAI.");
    }
    c.central(speeches(G));
    assert.deepEqual([(await c.voz.status()).missing, (await c.voz.status()).name], [true, "Voz da casa"], "sem a chave da OpenAI lá");
    await assert.rejects(c.voz.central.texto("correria.chatgpt", PCM), /^Error: O ChatGPT pelo CorrerIA não está mais disponível/);
    c.central({ falas: { rota: "/api/central/transcrever", ia: "x" } });
    assert.equal((await c.voz.status()).options.length, 1);
  });
});

describe("perguntar de novo a outro app que não respondeu", () => {
  afterEach(() => mock.timers.reset());
  it("em 5, 15 e 30 segundos, e depois de minuto em minuto; uma resposta zera a conta", async () => {
    const { again } = await lib("retry.js");
    mock.timers.enable({ apis: ["setTimeout"] });
    let readItems = 0;
    const notifies = again(() => {
      readItems++;
      notifies(true);
    });
    notifies(true);
    notifies(true); // uma tela que abre no meio: não gasta outra vez
    for (const [ms, n] of [[4999, 0], [1, 1], [15000, 2], [30000, 3], [59999, 3], [1, 4], [60000, 5]]) {
      mock.timers.tick(ms);
      assert.equal(readItems, n, `${ms} ms`);
    }
    notifies(false);
    notifies(true);
    mock.timers.tick(5000);
    assert.equal(readItems, 6, "caiu outra vez: a conta recomeça");
    notifies(false);
    mock.timers.tick(600000);
    assert.equal(readItems, 6, "respondeu: nada mais a perguntar");
  });
  it("a leitura que uma ferramenta pede espera a resposta até 8 segundos, e uma que falha não barra nada", async () => {
    const { readNow } = await lib("retry.js");
    mock.timers.enable({ apis: ["setTimeout"] });
    let hasRead = 0;
    await readNow({ refresh: async () => hasRead++ });
    await readNow({ refresh: () => Promise.reject(new Error("fora")) });
    assert.equal(hasRead, 1);
    let passed = false;
    const waits = readNow({ refresh: () => new Promise(() => {}) }).then(() => (passed = true));
    mock.timers.tick(7999);
    await Promise.resolve();
    assert.equal(passed, false);
    mock.timers.tick(1);
    await waits;
    assert.equal(passed, true);
  });
});

describe("o desenho do ícone", () => {
  it("com a classe a mais; sem o nome, o de sempre do app, e nunca um vazio", async () => {
    newPage();
    const { icon } = await import("../frontend/src/helpers/icon.js");
    const { ICONS } = await import("../frontend/src/helpers/icons.js");
    const spare = { cronologia: "calendar", memoria: "notebook", resolvia: "list-checks" }[APP];
    const drawing = (view) => view.values[1].values[0];
    assert.match(draw(icon("x", "ic-big")).html, /^<svg class="i ic-big" /);
    assert.equal(drawing(icon("x")), ICONS.x);
    assert.equal(drawing(icon("não existe")), ICONS[spare]);
  });
});

it("a cor cheia do app só pinta ícone: numa letra, no tema claro, ela some no branco (a de ler é a --rv-accent-ink)", () => {
  const folder = new URL("frontend/src/", ROOT);
  const all = fs.readdirSync(folder, { recursive: true }).map(String).filter((f) => f.endsWith(".js"));
  const wrong = [];
  for (const f of all)
    for (const [, selector, body] of read(`frontend/src/${f.replaceAll("\\", "/")}`).replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{};`]+)\{([^{};]*(?:;[^{};]*)*)\}/g))
      if (/(^|[;\s])color: var\(--rv-accent\)/.test(body) && !/(\.i|-ic|\.toast button)$/.test(selector.trim())) wrong.push(`${f}: ${selector.trim()}`); // o aviso é escuro nos dois temas
  assert.deepEqual(wrong, []);
});
