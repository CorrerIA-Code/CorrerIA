// gerencia.js: the bills of the GerencIA app, through its integration file and API
// (fetch replaced by a fake; the file lives in a temp share folder).
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, mock, afterEach, beforeEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { Gerencia } from "../rootfs/app/integrations/gerencia.js";

let share;
beforeEach(() => {
  share = tmpDir("cronologia-share-");
});
afterEach(() => {
  mock.restoreAll();
  mock.timers.reset();
  fs.rmSync(share, { recursive: true, force: true });
});
const writeInfo = (info) => {
  fs.mkdirSync(path.join(share, "gerencia"), { recursive: true });
  fs.writeFileSync(path.join(share, "gerencia", "integracao.json"), JSON.stringify(info));
};
const make = (enabled = true) => {
  let changes = 0;
  const g = new Gerencia({ shareDir: share, log: makeLog(), onChange: () => changes++, enabled: () => enabled });
  return { g, changes: () => changes };
};
const reply = (status, body) => ({ ok: status >= 200 && status < 300, status, json: async () => body });
/** How the fetch of Node fails when it does not even connect. */
const noConnection = (code) => Object.assign(new TypeError("fetch failed"), { cause: Object.assign(new Error(code), { code }) });
const notices = (g) => g.log.lines.filter((l) => l[0] === "warn").map((l) => l[1]);

describe("Gerencia", () => {
  it("info: only a file with url and key", () => {
    const { g } = make();
    assert.equal(g.info(), null);
    writeInfo({ url: "http://gerencia:8099" });
    assert.equal(g.info(), null);
    writeInfo({ url: "http://gerencia:8099", chave: "k" });
    assert.deepEqual(g.info(), { url: "http://gerencia:8099", chave: "k" });
  });
  it("refresh reads 2 months back and 4 ahead with the key; tells the screens only on a change", async () => {
    mock.timers.enable({ apis: ["Date"], now: at(2026, 11, 2, 14).getTime() });
    writeInfo({ url: "http://gerencia:8099", chave: "segredo" });
    const f = mock.method(globalThis, "fetch", async () => reply(200, { contas: [{ id: "c1", descricao: "Luz", valor: 231.4 }], categorias: ["Casa"], versao: "3.1.0" }));
    const { g, changes } = make();
    await g.refresh();
    const [url, opts] = f.mock.calls[0].arguments;
    assert.equal(url, "http://gerencia:8099/api/integracao/contas?de=2026-09-01&ate=2027-03-06");
    assert.equal(opts.method, "GET");
    assert.equal(opts.headers.authorization, "Bearer segredo");
    assert.equal(opts.headers["x-app"], "CronologIA");
    assert.equal(g.state.ligado, true);
    assert.equal(g.state.contas.length, 1);
    assert.equal(g.state.versao, "3.1.0");
    assert.equal(g.state.erro, null);
    assert.equal(changes(), 1);
    mock.timers.tick(60000);
    await g.refresh();
    assert.equal(changes(), 1, "same bills: no change (the time does not count)");
  });
  it("1.79.0: the alerts of the GerencIA and its address in Home Assistant come with the bills (an older one: none)", async () => {
    writeInfo({ url: "http://gerencia:8099", chave: "k" });
    const notices = [{ id: "inv:vence", tipo: "vence", titulo: "Vence hoje", texto: "CDB Azul", dias: 0, caminho: "/agora" }];
    let body = { contas: [], avisos: notices, painel: "/app/a1b2c3d4_gerencia" };
    mock.method(globalThis, "fetch", async () => reply(200, body));
    const { g, changes } = make();
    await g.refresh();
    assert.deepEqual([g.state.avisos, g.state.painel], [notices, "/app/a1b2c3d4_gerencia"]);
    body = { contas: [], avisos: "x", painel: "javascript:alert(1)" };
    await g.refresh();
    assert.deepEqual([g.state.avisos, g.state.painel], [[], null], "only a list, and only an address of an app");
    assert.equal(changes(), 2, "the alerts changing is a change");
  });
  it("1.219.0: as repetições que o GerencIA aceita (o «meses» do Outro); um de antes não diz: nenhuma", async () => {
    writeInfo({ url: "http://gerencia:8099", chave: "k" });
    let body = { contas: [], repete: ["nao", "mensal", "anual", "meses", 3, null] };
    mock.method(globalThis, "fetch", async () => reply(200, body));
    const { g } = make();
    await g.refresh();
    assert.deepEqual(g.state.repete, ["nao", "mensal", "anual", "meses"]);
    for (const repeats of [undefined, "meses"]) {
      body = { contas: [], repete: repeats };
      await g.refresh();
      assert.deepEqual(g.state.repete, []);
    }
  });
  it("1.231.0: o último dia do mês e o último dia útil, só com o GerencIA que diz que sabe os dois", async () => {
    writeInfo({ url: "http://gerencia:8099", chave: "k" });
    let body = { contas: [], no_mes: ["ultimo_dia_util", "ultimo_dia", "primeiro"] };
    mock.method(globalThis, "fetch", async () => reply(200, body));
    const { g } = make();
    await g.refresh();
    assert.deepEqual(g.state.no_mes, ["ultimo_dia", "ultimo_dia_util"]);
    for (const inMonth of [undefined, "ultimo_dia", ["ultimo_dia"]]) {
      body = { contas: [], no_mes: inMonth };
      await g.refresh();
      assert.equal("no_mes" in g.state, false, JSON.stringify(inMonth));
    }
  });
  it("tries the second address when the first does not answer; not when it answered with an error", async () => {
    writeInfo({ url: "http://gerencia:8099", ip_url: "http://172.30.33.5:8099", chave: "k" });
    let calls = [];
    mock.method(globalThis, "fetch", async (url) => {
      calls.push(url);
      if (url.startsWith("http://gerencia")) throw new Error("ENOTFOUND");
      return reply(200, { contas: [] });
    });
    const { g } = make();
    await g.refresh();
    assert.equal(calls.length, 2);
    assert.equal(g.state.ligado, true);
    assert.equal(g.state.erro, null);
    mock.restoreAll();
    calls = [];
    mock.method(globalThis, "fetch", async (url) => {
      calls.push(url);
      return reply(401, { erro: "Chave inválida" });
    });
    await assert.rejects(g.request("GET", "/x"), { code: "gerencia_off", message: "Chave inválida" });
    assert.equal(calls.length, 1);
  });
  it("an error keeps the last bills and says what happened (logged once)", async () => {
    writeInfo({ url: "http://g", chave: "k" });
    mock.method(globalThis, "fetch", async () => reply(500, {}));
    const { g } = make();
    g.state.contas = [{ id: "velha" }];
    await g.refresh();
    await g.refresh();
    assert.equal(g.state.erro, "O GerencIA respondeu 500");
    assert.deepEqual(g.state.contas, [{ id: "velha" }]);
    assert.equal(g.log.lines.filter((l) => l[0] === "warn").length, 1);
  });
  it("1.232.4: closed, both addresses are tried and the person reads which app and what to do; the reason stays in the log", async () => {
    writeInfo({ url: "http://gerencia:8099", ip_url: "http://172.30.33.5:8099", chave: "k" });
    const f = mock.method(globalThis, "fetch", async (url) => {
      throw noConnection(url.startsWith("http://gerencia") ? "ENOTFOUND" : "ECONNREFUSED");
    });
    const { g } = make();
    const sentence = "O GerencIA não respondeu. Confira se ele está ligado.";
    await g.refresh();
    assert.equal(g.state.erro, sentence);
    await assert.rejects(g.act("pagar", { id: "c1" }), { code: "gerencia_error", message: sentence });
    assert.equal(f.mock.callCount(), 4, "nothing was done there: the write tries the other address too");
    assert.deepEqual(notices(g), [`GerencIA: ${sentence} (ECONNREFUSED)`, "GerencIA: pagar sem resposta (ECONNREFUSED)"]);
  });
  it("1.232.4: a write that got there and was slow, or was cut in the middle, is not sent again by the other address", async () => {
    const requests = [];
    const srv = http.createServer((req) => {
      requests.push(`${req.method} ${req.url.split("?")[0]}`);
      req.resume();
      req.on("end", () => req.socket.destroy()); // it took the order and hung up
    });
    await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
    const url = `http://127.0.0.1:${srv.address().port}`;
    writeInfo({ url, ip_url: url, chave: "k" });
    const { g } = make();
    const sentence = "O GerencIA não respondeu a tempo. Confira lá se foi feito antes de pedir de novo.";
    try {
      await assert.rejects(g.act("nova", { nome: "Internet", valor: 77 }), { code: "gerencia_error", message: sentence });
      assert.deepEqual(requests, ["POST /api/integracao/nova"]);
      await g.refresh();
      assert.deepEqual(requests.slice(1), ["GET /api/integracao/contas", "GET /api/integracao/contas"], "a read does nothing there: both addresses");
    } finally {
      srv.close();
    }
    mock.timers.enable({ apis: ["setTimeout"] });
    let done = false; // it was done there: the reading 5 s later shows it
    const f = mock.method(globalThis, "fetch", async () => {
      if (done) return reply(200, { contas: [{ id: "nova" }] });
      done = true;
      throw new DOMException("The operation was aborted due to timeout", "TimeoutError");
    });
    const { g: another } = make();
    await assert.rejects(another.act("nova", { nome: "Internet", valor: 77 }), { code: "gerencia_error", message: sentence });
    assert.equal(f.mock.callCount(), 1);
    mock.timers.tick(5000);
    await another.busy;
    assert.deepEqual([f.mock.callCount(), another.state.contas], [2, [{ id: "nova" }]]);
  });
  it("no answer (the apps open together after a power cut): again in 5, 15 and 30 s, then every minute; an answer stops it", async () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    writeInfo({ url: "http://g", chave: "k" });
    let outside = true;
    const f = mock.method(globalThis, "fetch", async () => {
      if (outside) throw new Error("fetch failed");
      return reply(200, { contas: [{ id: "c1" }] });
    });
    const { g } = make();
    const after = async (ms) => {
      mock.timers.tick(ms);
      await g.busy;
      return f.mock.callCount();
    };
    await g.refresh();
    assert.deepEqual([await after(4999), await after(1), await after(15000), await after(30000), await after(59999), await after(1)], [1, 2, 3, 4, 4, 5]);
    outside = false;
    await g.refresh();
    assert.deepEqual([g.state.erro, g.state.contas.length], [null, 1]);
    outside = true;
    await g.refresh();
    assert.equal(await after(5000), 8, "a new fall: the count starts again");
    outside = false;
    assert.equal(await after(15000), 9);
    assert.equal(await after(600000), 9, "it answered: nothing more is asked");
    assert.equal(g.state.erro, null);
  });
  it("a screen that opens meanwhile asks too, without using up the tries", async () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    writeInfo({ url: "http://g", chave: "k" });
    let outside = true;
    const f = mock.method(globalThis, "fetch", async () => {
      if (outside) throw new Error("fetch failed");
      return reply(200, { contas: [{ id: "c1" }] });
    });
    const { g } = make();
    await g.refresh();
    await g.refresh();
    await g.refresh();
    assert.equal(f.mock.callCount(), 3);
    mock.timers.tick(5000);
    await g.busy;
    assert.equal(f.mock.callCount(), 4, "the one of 5 s");
    outside = false;
    mock.timers.tick(15000);
    await g.busy;
    assert.deepEqual([f.mock.callCount(), g.state.contas.length], [5, 1], "the one of 15 s, not of 30");
  });
  it("an answer with an error is not asked again soon", async () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    writeInfo({ url: "http://g", chave: "k" });
    const f = mock.method(globalThis, "fetch", async () => reply(500, {}));
    const { g } = make();
    await g.refresh();
    mock.timers.tick(60000);
    await g.busy;
    assert.equal(f.mock.callCount(), 1);
  });
  it("turned off here: nothing is read; desligado and encontrado tell the screen why", async () => {
    writeInfo({ url: "http://g", chave: "k" });
    const f = mock.method(globalThis, "fetch", async () => reply(200, {}));
    const { g } = make(false);
    await g.refresh();
    assert.equal(f.mock.callCount(), 0);
    assert.deepEqual(g.state, { ligado: false, desligado: true, encontrado: true, contas: [], categorias: [], erro: null, versao: null, at: null });
    await assert.rejects(g.request("GET", "/x"), { code: "gerencia_off" });
  });
  it("not installed: not connected, and requests say so", async () => {
    const { g } = make();
    await g.refresh();
    assert.equal(g.state.ligado, false);
    await assert.rejects(g.act("pagar", { id: "c1" }), { code: "no_gerencia" });
  });
  it("act posts the action and reads the bills again", async () => {
    writeInfo({ url: "http://g", chave: "k" });
    const f = mock.method(globalThis, "fetch", async (url) => reply(200, url.includes("/pagar") ? { ok: true } : { contas: [] }));
    const { g } = make();
    assert.deepEqual(await g.act("pagar", { id: "c1", valor: 10 }), { ok: true });
    const [url, opts] = f.mock.calls[0].arguments;
    assert.equal(url, "http://g/api/integracao/pagar");
    assert.equal(opts.method, "POST");
    assert.equal(opts.body, JSON.stringify({ id: "c1", valor: 10 }));
    assert.equal(opts.headers["content-type"], "application/json");
    assert.match(f.mock.calls[1].arguments[0], /\/api\/integracao\/contas\?/);
  });
  it("two refreshes at once share one request", async () => {
    writeInfo({ url: "http://g", chave: "k" });
    const f = mock.method(globalThis, "fetch", async () => reply(200, { contas: [] }));
    const { g } = make();
    await Promise.all([g.refresh(), g.refresh()]);
    assert.equal(f.mock.callCount(), 1);
  });
});

describe("Gerencia: the clock and the default", () => {
  it("start: at once, then every minute while someone has the app open, every 10 minutes otherwise", async () => {
    mock.timers.enable({ apis: ["setInterval", "Date"], now: at(2026, 11, 2, 14).getTime() });
    const { g } = make();
    let readItems = 0;
    g.refresh = async () => {
      readItems++;
      if (readItems === 2) throw new Error("sem resposta"); // a failure waits for the next turn
    };
    let isOpen = true;
    g.start(() => isOpen);
    assert.equal(readItems, 1, "at once");
    mock.timers.tick(45000);
    assert.equal(readItems, 1);
    mock.timers.tick(15000);
    assert.equal(readItems, 2, "a minute later, with the app open");
    isOpen = false;
    mock.timers.tick(5 * 60000);
    assert.equal(readItems, 2, "closed: every 10 minutes");
    mock.timers.tick(5 * 60000);
    assert.equal(readItems, 3);
    clearInterval(g.timer);
  });

  it("without the switch (enabled), the integration counts as on: the requests go", async () => {
    writeInfo({ url: "http://gerencia:8099", chave: "k" });
    const g = new Gerencia({ shareDir: share, log: makeLog(), onChange: () => {} });
    const requests = [];
    mock.method(globalThis, "fetch", async (url) => (requests.push(url), reply(200, { ok: true })));
    assert.deepEqual(await g.request("GET", "/api/integracao/contas"), { ok: true });
    assert.deepEqual(requests, ["http://gerencia:8099/api/integracao/contas"]);
  });

  it("an answer that is not JSON counts as empty; the error says the status", async () => {
    writeInfo({ url: "http://gerencia:8099", chave: "k" });
    const { g } = make();
    mock.method(globalThis, "fetch", async () => ({ ok: false, status: 500, json: async () => { throw new Error("html"); } }));
    await assert.rejects(g.request("GET", "/x"), /O GerencIA respondeu 500/);
  });
});
