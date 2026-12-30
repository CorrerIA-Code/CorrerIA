// A revisão completa, na tela (frontend/src): a fila da conexão (api.js) não manda depois o que a tela já ouviu como
// falha; o Novo bloco salvando não salva duas vezes; o Enter de quem ainda compõe a palavra no teclado não salva; a
// folha que outro aparelho só mudou de horário não vira conflito; Marcar no Agora manda só a linha que mudou.
// Uma casa inventada (Ana e Beto). O api.js roda com uma WebSocket, um fetch e uma janela de mentira.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import "./_lit.mjs"; // o api.js traz o access.js, que é da tela
import { fold, enterKey, failedMsg } from "../frontend/src/helpers/util.js";
import { checkOf } from "../rootfs/app/helpers/writing.js";
import { ownerName } from "../rootfs/app/services/schedule.js";

const appSrc = readFileSync(new URL("../frontend/src/core/memoria-app.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");

/** Um método da classe da tela (`  nome(args) {` até o `  }` dele), num objeto, para chamar com um `this` de mentira. */
function method(head) {
  const i = appSrc.indexOf(`\n  ${head} {\n`);
  assert.ok(i > 0, head);
  const end = appSrc.indexOf("\n  }\n", i);
  const body = appSrc.slice(i + 1, end + 4);
  return new Function("fold", "checkOf", "ownerName", "failedMsg", `return ({${body}});`)(fold, checkOf, ownerName, failedMsg);
}

// ---------- api.js: a WebSocket e a página de mentira

class FakeWs {
  static todas = [];
  constructor(url) {
    this.url = url;
    this.enviadas = [];
    FakeWs.todas.push(this);
  }
  send(t) {
    this.enviadas.push(JSON.parse(t));
  }
  resposta(id, result, error) {
    this.onmessage({ data: JSON.stringify(error ? { type: "result", id, success: false, error } : { type: "result", id, success: true, result }) });
  }
}

const kinds = (ws) => ws.enviadas.map((m) => m.type);
let A; // o módulo api.js
const responses = [];
const requests = [];

before(async () => {
  globalThis.window = globalThis;
  globalThis.location = { href: "http://casa.local:8123/api/hassio_ingress/abc/", protocol: "http:" };
  globalThis.WebSocket = FakeWs;
  globalThis.document = { documentElement: { getAttribute: () => globalThis.temaDaPagina ?? null } };
  globalThis.matchMedia = () => ({ matches: true });
  globalThis.fetch = async (url, op) => {
    requests.push({ url: String(url), op });
    const r = responses.shift();
    if (r instanceof Error) throw r;
    return { ok: r.status < 400, status: r.status, json: async () => (r.body === undefined ? Promise.reject(new Error("não é JSON")) : r.body) };
  };
  A = await import("../frontend/src/api/api.js");
});

after(() => {
  delete globalThis.parent;
});

describe("revisão: api.js, a fila enquanto a conexão não abre", () => {
  it("o que a tela já ouviu como «Sem conexão» não vai quando a conexão volta (antes: o Apagar bloco ia minutos depois)", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    FakeWs.todas.length = 0;
    const api = new A.Api();
    const ws1 = FakeWs.todas[0];
    assert.equal(ws1.url, "ws://casa.local:8123/api/hassio_ingress/abc/ws");
    const delete_ = api.deleteBlock("ideias00001");
    const save = api.savePage({ id: "pg000000001", text: "Feira da Ana" });
    const release = { type: "memoria/x", id: 999 }; // sem ninguém esperando (nada a recusar): continua na fila
    api.conn._send(release);
    assert.equal(api.conn.queue.length, 3);
    ws1.onclose(); // não abriu: cai
    await assert.rejects(delete_, { code: "disconnected", message: "Sem conexão com o Home Assistant. Tente de novo." });
    await assert.rejects(save, { code: "disconnected" });
    assert.deepEqual(api.conn.queue.map((q) => q.id), [999]);
    t.mock.timers.tick(1000);
    const ws2 = FakeWs.todas[1];
    ws2.onopen();
    assert.deepEqual(kinds(ws2), ["memoria/x"], "nem o Apagar bloco nem a folha");
    assert.deepEqual(api.conn.queue, []);
    // e o que vai depois de aberta, vai já
    const after = api.deleteBlock("ideias00001");
    assert.deepEqual(ws2.enviadas.at(-1), { type: "memoria/block/delete", block_id: "ideias00001", id: ws2.enviadas.at(-1).id });
    ws2.resposta(ws2.enviadas.at(-1).id, { ok: true });
    assert.deepEqual(await after, { ok: true });
  });

  it("a fila que espera a conexão abrir vai inteira, na ordem; caindo de novo, espera mais (até 15 s)", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    FakeWs.todas.length = 0;
    const status = [];
    const api = new A.Api();
    api.onStatus((up) => status.push(up));
    let laps = 0;
    api.onReconnect(() => laps++);
    const one = api.bootstrap();
    const two = api.people();
    const ws1 = FakeWs.todas[0];
    ws1.onopen();
    assert.deepEqual(kinds(ws1), ["memoria/bootstrap", "memoria/people"]);
    ws1.resposta(ws1.enviadas[0].id, { data: 1 });
    ws1.resposta(ws1.enviadas[1].id, null, { message: "Não deu", code: "x", page: { id: "pg1" } });
    assert.deepEqual(await one, { data: 1 });
    await assert.rejects(two, (e) => e.message === "Não deu" && e.code === "x" && e.page.id === "pg1");
    ws1.onmessage({ data: "não é json" });
    ws1.onmessage({ data: JSON.stringify({ type: "result", id: 12345, success: true }) }); // ninguém espera
    ws1.resposta(77, null, {}); // sem a mensagem
    assert.deepEqual([status, laps], [[true], 0]);
    ws1.onclose();
    assert.deepEqual(status, [true, false]);
    for (const [i, waits] of [1000, 2000, 4000, 8000, 15000].entries()) {
      t.mock.timers.tick(waits - 1);
      assert.equal(FakeWs.todas.length, 1 + i, `esperando ${waits}`);
      t.mock.timers.tick(1);
      assert.equal(FakeWs.todas.length, 2 + i);
      FakeWs.todas.at(-1).onclose(); // não abre
    }
    t.mock.timers.tick(15000);
    FakeWs.todas.at(-1).onopen();
    assert.deepEqual([status.at(-1), laps], [true, 1], "voltou: a tela lê de novo");
  });

  it("1.120.0: sem a conexão, um pedido espera a volta por 5 s (esperava até 15), a tela ouve que não foi, e ele não vai depois", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    FakeWs.todas.length = 0;
    const api = new A.Api();
    const status = [];
    api.onStatus((up) => status.push(up));
    FakeWs.todas[0].onopen();
    FakeWs.todas[0].onclose();
    for (const waits of [1000, 2000, 4000, 8000]) {
      t.mock.timers.tick(waits);
      FakeWs.todas.at(-1).onclose(); // a casa fora do ar: não abre
    }
    // a próxima tentativa seria daqui a 15 s: com alguém esperando, ela vem em 1 s
    const n = FakeWs.todas.length;
    let heard = null;
    const delete_ = api.deleteBlock("ideias00001").catch((e) => (heard = e));
    const save = assert.rejects(api.savePage({ id: "pg000000001", text: "Feira da Ana" }), { code: "disconnected" });
    t.mock.timers.tick(999);
    assert.equal(FakeWs.todas.length, n);
    t.mock.timers.tick(1);
    assert.equal(FakeWs.todas.length, n + 1);
    // e esta fica sem abrir nem falhar (o endereço que não responde)
    t.mock.timers.tick(3999);
    await Promise.resolve();
    assert.equal(heard, null, "4,999 s");
    t.mock.timers.tick(1);
    await delete_;
    await save;
    assert.deepEqual([heard.code, heard.message], ["disconnected", "Sem conexão com o Home Assistant. Tente de novo."]);
    FakeWs.todas.at(-1).onopen();
    assert.deepEqual(kinds(FakeWs.todas.at(-1)), [], "nem o Apagar bloco nem a folha");
    assert.deepEqual(status, [true, false, true]);
  });

  it("1.121.0: a janela fechou sem salvar com o Salvar ainda na fila: ele não vai quando a conexão abre, e o resto vai", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    FakeWs.todas.length = 0;
    const api = new A.Api();
    FakeWs.todas[0].onopen();
    FakeWs.todas[0].onclose();
    const block = assert.rejects(api.saveBlock({ name: "Feira de sábado" }), { code: "largado" });
    const category = assert.rejects(api.saveCategory({ name: "Compras" }), { code: "largado" });
    const sheet = api.savePage({ id: "pg000000001", text: "Feira da Ana" });
    t.mock.timers.tick(1000); // a tentativa que demora a abrir
    api.largaSalvar();
    await block;
    await category;
    const other = api.saveBlock({ name: "Feira de domingo" });
    t.mock.timers.tick(3000);
    const ws = FakeWs.todas[1];
    ws.onopen();
    assert.deepEqual(ws.enviadas.map((m) => [m.type, (m.block || m.page).name || m.page.id]), [["memoria/page/save", "pg000000001"], ["memoria/block/save", "Feira de domingo"]]);
    api.largaSalvar(); // o que já foi não volta
    t.mock.timers.tick(10000); // nem os 5 s dos que saíram fazem nada
    ws.resposta(ws.enviadas[0].id, 1);
    ws.resposta(ws.enviadas[1].id, 2);
    assert.deepEqual([await sheet, await other], [1, 2]);
  });

  it("1.121.0: é o fechar da janela do bloco ou da categoria que larga; uma confirmação aberta por cima, não", () => {
    const m = method("willUpdate(changed)");
    const dropped = (before, extra = {}) => {
      let n = 0;
      m.willUpdate.call({ _cache: {}, api: { largaSalvar: () => n++ }, ...extra }, new Map([["_sheet", before]]));
      return n;
    };
    assert.deepEqual([dropped("block"), dropped("category"), dropped("chat"), dropped(null)], [1, 1, 0, 0]);
    assert.equal(dropped("block", { _parentSheet: { sheet: "block" } }), 0, "a janela continua embaixo da pergunta");
    m.willUpdate.call({ _cache: {}, api: {} }, new Map([["_sheet", "block"]])); // a prévia, sem conexão nenhuma
  });

  it("1.120.0: a conexão que volta a tempo leva o que esperava, e a resposta não tem os 5 s", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    FakeWs.todas.length = 0;
    const api = new A.Api();
    // antes da primeira conexão, o bootstrap espera o quanto for: a tela diz que está abrindo
    const isOpening = api.bootstrap();
    t.mock.timers.tick(60000);
    const ws1 = FakeWs.todas[0];
    ws1.onopen();
    ws1.resposta(ws1.enviadas[0].id, { data: 1 });
    assert.deepEqual(await isOpening, { data: 1 });
    ws1.onclose();
    const save = api.savePage({ id: "pg000000001", text: "Feira da Ana" });
    t.mock.timers.tick(1000);
    const ws2 = FakeWs.todas[1];
    ws2.onopen();
    assert.deepEqual(kinds(ws2), ["memoria/page/save"]);
    t.mock.timers.tick(20000); // o servidor demora
    ws2.resposta(ws2.enviadas[0].id, { ok: true });
    assert.deepEqual(await save, { ok: true });
    assert.equal(FakeWs.todas.length, 2);
  });

  it("o app sem o Home Assistant: a tela ouve depois de 3 s (uma queda curta não se nota) e na hora quando ele volta", (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    FakeWs.todas.length = 0;
    const api = new A.Api();
    const ha = [];
    api.onHa((up) => ha.push(up));
    const says = (ws, up) => ws.onmessage({ data: JSON.stringify({ type: "ha", up }) });
    const ws1 = FakeWs.todas[0];
    ws1.onopen();
    says(ws1, false);
    t.mock.timers.tick(2999);
    says(ws1, true);
    t.mock.timers.tick(10000);
    assert.deepEqual(ha, []);
    says(ws1, false);
    t.mock.timers.tick(3000);
    assert.deepEqual(ha, [false]);
    // o app caiu junto: voltou sem ele, nada novo; voltou com ele, a tela ouve um segundo depois
    ws1.onclose();
    t.mock.timers.tick(1000);
    const ws2 = FakeWs.todas[1];
    ws2.onopen();
    says(ws2, false);
    t.mock.timers.tick(5000);
    assert.deepEqual(ha, [false]);
    ws2.onclose();
    t.mock.timers.tick(1000);
    FakeWs.todas[2].onopen();
    t.mock.timers.tick(1000);
    assert.deepEqual(ha, [false, true]);
  });

  it("1.141.0: quem perde o acesso, com a tela aberta ou na ligação que não abre: a página recarrega e traz só o aviso", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    FakeWs.todas.length = 0;
    let times = 0;
    globalThis.location.reload = () => times++;
    new A.Api();
    const ws1 = FakeWs.todas[0];
    ws1.onopen();
    ws1.onmessage({ data: JSON.stringify({ type: "sem_acesso" }) });
    assert.equal(times, 1);
    requests.length = 0;
    ws1.onclose();
    assert.deepEqual(requests, [], "estava aberta: a volta dela é que diz");
    t.mock.timers.tick(1000);
    responses.push({ status: 403, body: { error: "x", codigo: "sem_acesso" } });
    FakeWs.todas[1].onclose();
    await new Promise((r) => setImmediate(r));
    assert.ok(requests[0].url.endsWith("/api/acesso"));
    assert.equal(times, 2);
  });

  it("o que houve com o arquivo dos dados (não abriu, o disco cheio): a tela ouve, e cada conexão começa sem recado", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    FakeWs.todas.length = 0;
    const api = new A.Api();
    const heard = [];
    api.onDados((d) => heard.push(d));
    const ws1 = FakeWs.todas[0];
    ws1.onopen();
    const messageLeft = { voltou: "2026-12-23T01:10:00.000Z", nao_abriu: false, falha: "" };
    ws1.onmessage({ data: JSON.stringify({ type: "dados", ...messageLeft }) });
    ws1.onmessage({ data: JSON.stringify({ type: "dados", ...messageLeft, sem_banco: true }) });
    const noResponse = assert.rejects(api.dadosEntendi()); // a conexão cai antes da resposta
    assert.equal(ws1.enviadas.at(-1).type, "memoria/dados/entendi");
    ws1.onclose();
    t.mock.timers.tick(1000);
    FakeWs.todas[1].onopen();
    assert.deepEqual(heard, [null, messageLeft, { ...messageLeft, sem_banco: true }, null]);
    await noResponse;
  });

  it("as inscrições: começam ao abrir, recebem os eventos, voltam depois de cair e saem", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    FakeWs.todas.length = 0;
    const api = new A.Api();
    const ws1 = FakeWs.todas[0];
    const events = [];
    const ready = api.subscribe((ev) => events.push(ev));
    ws1.onopen();
    const sub = ws1.enviadas[0];
    assert.equal(sub.type, "memoria/subscribe");
    ws1.resposta(sub.id, null);
    const leave = await ready;
    ws1.onmessage({ data: JSON.stringify({ type: "event", id: sub.id, event: { kind: "page" } }) });
    ws1.onmessage({ data: JSON.stringify({ type: "event", id: 4242, event: { kind: "outra" } }) });
    assert.deepEqual(events, [{ kind: "page" }]);
    // caiu: a inscrição não é recusada, volta sozinha
    ws1.onclose();
    t.mock.timers.tick(1000);
    const ws2 = FakeWs.todas[1];
    ws2.onopen();
    const sub2 = ws2.enviadas[0];
    assert.equal(sub2.type, "memoria/subscribe");
    ws2.resposta(sub2.id, null);
    ws2.onmessage({ data: JSON.stringify({ type: "event", id: sub2.id, event: { kind: "marks" } }) });
    assert.deepEqual(events, [{ kind: "page" }, { kind: "marks" }]);
    await leave();
    assert.deepEqual(ws2.enviadas.at(-1), { type: "unsubscribe_events", subscription: sub2.id, id: ws2.enviadas.at(-1).id });
    ws2.resposta(ws2.enviadas.at(-1).id, null, { message: "já saiu" });
    // uma inscrição recusada pelo servidor
    const refused = api.subscribe(() => {});
    const sub3 = ws2.enviadas.at(-1);
    ws2.resposta(sub3.id, null, { message: "não pode", code: "unauthorized" });
    await assert.rejects(refused, /não pode/);
    // sair com a conexão fechada: nada vai
    const wednesday = api.subscribe(() => {});
    ws2.resposta(ws2.enviadas.at(-1).id, null);
    const leave4 = await wednesday;
    ws2.onclose();
    const n = ws2.enviadas.length;
    await leave4();
    assert.equal(ws2.enviadas.length, n);
    // inscrita antes de abrir: começa ao abrir; sai antes de ter id
    t.mock.timers.tick(2000);
    const ws3 = FakeWs.todas[2];
    const early = api.conn.subscribeMessage(() => {}, { type: "memoria/subscribe" });
    ws3.onopen();
    ws3.resposta(ws3.enviadas.at(-1).id, null);
    await (await early)();
  });

  it("cada pedido da tela vai com o tipo e os campos dele", async () => {
    FakeWs.todas.length = 0;
    const api = new A.Api();
    const ws = FakeWs.todas[0];
    ws.onopen();
    const calls = [
      [() => api.memoriaIa("add", { texto: "O café é o azul" }), { type: "memoria/memoria_ia/add", texto: "O café é o azul" }],
      [() => api.memoriaIa("get"), { type: "memoria/memoria_ia/get" }],
      [() => api.savePage({ id: "p" }), { type: "memoria/page/save", page: { id: "p" } }],
      [() => api.deletePage("p"), { type: "memoria/page/delete", page_id: "p" }],
      [() => api.checkLine("p", 2, "Carvão", true), { type: "memoria/page/check", page_id: "p", n: 2, text: "Carvão", done: true }],
      [() => api.saveBlock({ name: "Ana" }), { type: "memoria/block/save", block: { name: "Ana" } }],
      [() => api.deleteBlock("b"), { type: "memoria/block/delete", block_id: "b" }],
      [() => api.restoreBlock("b"), { type: "memoria/block/restore", block_id: "b" }],
      [() => api.apagados(), { type: "memoria/apagados/list" }],
      [() => api.voltaApagado("p"), { type: "memoria/apagados/voltar", item_id: "p" }],
      [() => api.versoesDaFolha("p"), { type: "memoria/page/versoes", page_id: "p" }],
      [() => api.voltarFolha("p", 5), { type: "memoria/page/voltar", page_id: "p", em: 5 }],
      [() => api.markLine("p", "2026-11-08T09:00", "Carvão", false), { type: "memoria/marks/save", page_id: "p", at: "2026-11-08T09:00", line: "Carvão", marked: false }],
      [() => api.rooms(), { type: "memoria/rooms/get" }],
      [() => api.rooms(true), { type: "memoria/rooms/refresh" }],
      [() => api.saveCategory({ name: "Casa" }), { type: "memoria/category/save", category: { name: "Casa" } }],
      [() => api.deleteCategory("c"), { type: "memoria/category/delete", category_id: "c" }],
      [() => api.aiStatus(), { type: "memoria/ai/status" }],
      [() => api.aiUsage(), { type: "memoria/usage" }],
      [() => api.voiceStatus(), { type: "memoria/voice/status" }],
      [() => api.voiceStatus(true), { type: "memoria/voice/status", fresh: true }],
      [() => api.chat([{ role: "user", text: "oi" }], {}), { type: "memoria/ai/chat", messages: [{ role: "user", text: "oi" }], context: {} }],
      [() => api.saveSettings({ app: { hand: true } }), { type: "memoria/settings/save", app: { hand: true } }],
      [() => api.versions(), { type: "memoria/versions/list" }],
      [() => api.restoreVersion("v1"), { type: "memoria/versions/restore", name: "v1" }],
      [() => api.backups(), { type: "memoria/backups/list" }],
      [() => api.createBackup(), { type: "memoria/backups/create" }],
      [() => api.restoreBackup("b1"), { type: "memoria/backups/restore", name: "b1" }],
      [() => api.eraseAll(), { type: "memoria/data/erase" }],
    ];
    for (const [callsIt, awaited] of calls) {
      const p = callsIt();
      const { id, ...msg } = ws.enviadas.at(-1);
      assert.deepEqual(msg, awaited);
      ws.resposta(id, "ok");
      assert.equal(await p, "ok");
    }
    assert.equal(api.reportUrl("categoria=c&tema=claro"), "http://casa.local:8123/api/hassio_ingress/abc/relatorio?categoria=c&tema=claro");
    assert.equal(api.exportUrl("csv"), "http://casa.local:8123/api/hassio_ingress/abc/api/export/csv");
  });

  it("os pedidos por HTTP: a resposta, o erro com o porquê e a resposta que não é JSON", async () => {
    FakeWs.todas.length = 0;
    const api = new A.Api();
    const pcm = new Int16Array([1, 2, 3, 4]).subarray(1, 3);
    responses.push({ status: 200, body: { text: "Feira da Ana" } }, { status: 503, body: { error: "Sem fala para texto", code: "no_stt" } }, { status: 500 });
    assert.deepEqual(await api.voiceText(pcm), { text: "Feira da Ana" });
    assert.equal(requests.at(-1).op.body.byteLength, 4, "só o pedaço do áudio");
    await assert.rejects(api.voiceText(pcm), { message: "Sem fala para texto", code: "no_stt" });
    // Sem o porquê do servidor, a frase da família (antes, «Erro 500»)
    const NO_APP = { message: "O MemorIA não respondeu. Espere um pouco e tente de novo." };
    await assert.rejects(api.voiceText(pcm), NO_APP);
    const photo = [{ data: "eA==", mime: "image/png" }];
    responses.push({ status: 200, body: { reply: "oi" } }, { status: 400, body: { error: "Um dos arquivos não abriu.", code: "invalid_format" } }, { status: 502 });
    assert.deepEqual(await api.chat([], {}, photo), { reply: "oi" });
    assert.equal(requests.at(-1).url, "http://casa.local:8123/api/hassio_ingress/abc/api/chat");
    await assert.rejects(api.chat([], {}, photo), { code: "invalid_format" });
    await assert.rejects(api.chat([], {}, photo), NO_APP);
    responses.push({ status: 200, body: { ok: true } }, { status: 400, body: { error: "Arquivo inválido" } }, { status: 413 });
    assert.deepEqual(await api.importFile({ name: "memória.zip" }), { ok: true });
    assert.equal(requests.at(-1).op.headers["x-file-name"], "mem%C3%B3ria.zip");
    await assert.rejects(api.importFile({}), { message: "Arquivo inválido" });
    await assert.rejects(api.importFile({ name: "x" }), { message: "O arquivo é grande demais. Escolha um menor.", code: "too_big" });
    responses.push({ status: 200, body: { text: "lido" } }, { status: 400, body: { error: "Use uma foto", code: "invalid_format" } }, { status: 502 });
    assert.deepEqual(await api.extract({ text: "Reunião" }), { text: "lido" });
    await assert.rejects(api.extract({ images: photo }), { code: "invalid_format" });
    await assert.rejects(api.extract({}), NO_APP);
    // a sessão do Home Assistant que expirou, e a rede que caiu (o texto do navegador nunca vai para a tela)
    // Também com o 403 e com a página de entrar no lugar da resposta (antes, um «importado» sem nada)
    responses.push({ status: 401 }, { status: 403 }, { status: 200 }, new TypeError("Failed to fetch"));
    for (let i = 0; i < 3; i++) await assert.rejects(api.importFile({ name: "x" }), { message: "A sessão do Home Assistant expirou. Recarregue a página.", code: "sessao" });
    await assert.rejects(api.voiceText(pcm), { message: "Sem conexão com o Home Assistant. Tente de novo.", code: "disconnected" });
  });

  it("o Home Assistant em volta: o tema, a vibração e abrir um caminho", () => {
    delete globalThis.parent;
    globalThis.parent = globalThis; // fora do Home Assistant
    assert.equal(A.parentHass(), null);
    globalThis.temaDaPagina = "light";
    assert.equal(A.detectDark(), false, "a prévia diz o tema");
    globalThis.temaDaPagina = null;
    assert.equal(A.detectDark(), true, "o sistema (o matchMedia de mentira diz escuro)");
    let isOpen = null;
    globalThis.open = (p, target) => (isOpen = [p, target]);
    const outside = A.appEnv();
    assert.equal(outside.topbar, true);
    outside.haptic("light");
    outside.openInHA("/config");
    assert.deepEqual(isOpen, ["/config", "_top"]);
    // dentro do Home Assistant (a mesma origem)
    const notices = [];
    const parent = {
      document: { querySelector: () => ({ hass: { themes: { darkMode: false } } }) },
      CustomEvent: class {
        constructor(kind, o) {
          this.tipo = kind;
          this.detail = o.detail;
        }
      },
      dispatchEvent: (e) => notices.push([e.tipo, e.detail]),
      history: { pushState: (s, t, p) => notices.push(["push", p]) },
    };
    globalThis.parent = parent;
    assert.deepEqual(A.parentHass(), { themes: { darkMode: false } });
    assert.equal(A.detectDark(), false);
    const inside = A.appEnv();
    assert.equal(inside.topbar, false);
    inside.haptic("success");
    inside.openInHA("/memoria/agora");
    assert.deepEqual(notices, [["haptic", "success"], ["push", "/memoria/agora"], ["location-changed", { replace: false }]]);
    // Na janela de cadastro do CorrerIA, o Home Assistant é a janela de cima (a de fora é a do CorrerIA)
    notices.length = 0;
    globalThis.top = parent;
    globalThis.parent = { document: { querySelector: () => null }, dispatchEvent: () => notices.push("no CorrerIA"), history: { pushState: () => notices.push("no CorrerIA") } };
    const inCorreria = A.appEnv();
    inCorreria.haptic("light");
    inCorreria.openInHA("/config");
    assert.deepEqual(notices, [["haptic", "light"], ["push", "/config"], ["location-changed", { replace: false }]]);
    delete globalThis.top;
    // outra origem: nada quebra, e o caminho abre por cima
    globalThis.parent = {
      get document() {
        throw new Error("outra origem");
      },
      dispatchEvent() {
        throw new Error("outra origem");
      },
    };
    assert.equal(A.parentHass(), null);
    globalThis.temaDaPagina = "dark";
    assert.equal(A.detectDark(), true);
    inside.haptic("light");
    inside.openInHA("/config");
    assert.deepEqual(isOpen, ["/config", "_top"]);
    globalThis.parent = { document: { querySelector: () => null } };
    assert.equal(A.parentHass(), null);
    globalThis.parent = { document: null };
    A.appEnv().openInHA("/x");
    assert.deepEqual(isOpen, ["/x", "_top"]);
  });

  it("1.120.0: quem administra: a pessoa da página em volta ou, dentro do CorrerIA, da de cima; sem saber, sim", () => {
    const ha = (user) => ({ document: { querySelector: () => ({ hass: { themes: { darkMode: true }, user } }) } });
    const noHA = { document: { querySelector: () => null } }; // a tela do CorrerIA
    const far = {
      get document() {
        throw new Error("outra origem");
      },
    };
    const says = (parent, top) => {
      Object.assign(globalThis, { parent, top });
      return A.manages();
    };
    assert.equal(says(ha({ name: "Ana", is_admin: true })), true);
    assert.equal(says(ha({ name: "Beto", is_admin: false })), false);
    assert.equal(says(noHA, ha({ name: "Beto", is_admin: false })), false, "numa janela do CorrerIA");
    assert.equal(A.detectDark(), true, "e o claro ou escuro dele");
    assert.equal(says(far, ha({ is_admin: false })), false);
    for (const [who, parent, top] of [
      ["fora do Home Assistant", globalThis, globalThis],
      ["o Home Assistant que ainda não disse quem é", ha(undefined)],
      ["sem o is_admin", ha({ name: "Ana" })],
      ["outra origem", far, far],
      ["só o CorrerIA", noHA, noHA],
    ])
      assert.equal(says(parent, top), true, who);
    delete globalThis.top;
    globalThis.parent = globalThis;
  });
});

// ---------- memoria-app.js

describe("revisão: o Enter de quem ainda compõe a palavra (o teclado do celular, o japonês) não salva", () => {
  it("enterKey: só o Enter de verdade", () => {
    assert.equal(enterKey({ key: "Enter" }), true);
    assert.equal(enterKey({ key: "Enter", isComposing: true }), false);
    assert.equal(enterKey({ key: "Enter", keyCode: 229 }), false);
    assert.equal(enterKey({ key: "a" }), false);
  });
  it("todo ouvinte de Enter da tela passa pelo enterKey", () => {
    assert.doesNotMatch(appSrc, /e\.key\s*[!=]==\s*"Enter"/);
    assert.ok((appSrc.match(/enterKey\(e\)/g) || []).length >= 8); // Sem o campo da categoria nova na janela do bloco
  });
});

describe("revisão: o Novo bloco salvando não salva duas vezes", () => {
  const fakeHome = (saveBlock) => {
    const spokenList = [];
    const app = {
      _form: { name: "Remédios da Ana", color: "azul", paper: "pautado", periods: [], times: ["08:00"], dur: 0, category: "", owner: "" },
      _sheet: "block",
      janela: false,
      _setForm(x) {
        this._form = { ...this._form, ...x };
      },
      _block: () => null,
      _roomsOn: () => false,
      _equipsOn: () => false,
      _invRooms: () => [],
      _invItems: () => [],
      _cats: () => [],
      api: { saveBlock },
      _dialogSaved() {},
      async _closeSheet() {
        this._sheet = null;
      },
      _onEvent() {},
      _haptic() {},
      _openPage: (id) => spokenList.push(`abriu ${id}`),
      _showToast: (m) => spokenList.push(m),
    };
    return { app, ditos: spokenList };
  };

  it("o segundo toque (o Enter, o F4) enquanto o primeiro salva não cria outro bloco; o botão fica inativo", async () => {
    const m = method("async _saveBlockSheet(extra = {}, other = false)");
    let release;
    const blocks = [];
    const { app, ditos: spokenList } = fakeHome(async (b) => {
      blocks.push(b);
      await new Promise((r) => (release = r));
      return { ...b, id: "remedios001" };
    });
    const one = m._saveBlockSheet.call(app);
    const two = m._saveBlockSheet.call(app);
    assert.equal(app._form.busy, true);
    await two;
    release();
    await one;
    assert.equal(blocks.length, 1);
    assert.deepEqual(spokenList, ["abriu remedios001"]);
    assert.match(appSrc, /<button class="btn primary" \?disabled=\$\{f\.busy\} @click=\$\{\(\) => this\._saveBlockSheet\(\)\}>/);
  });

  it("deu erro: o botão volta, e dá para tentar de novo", async () => {
    const m = method("async _saveBlockSheet(extra = {}, other = false)");
    let failure = true;
    const { app, ditos: spokenList } = fakeHome(async (b) => {
      if (failure) throw new Error("Sem conexão com o Home Assistant. Tente de novo.");
      return { ...b, id: "remedios001" };
    });
    await m._saveBlockSheet.call(app);
    assert.equal(app._form.busy, false);
    assert.deepEqual(spokenList, ["Não consegui salvar o bloco: Sem conexão com o Home Assistant. Tente de novo."]);
    failure = false;
    await m._saveBlockSheet.call(app);
    assert.equal(spokenList.at(-1), "abriu remedios001");
    // a janela fechou enquanto salvava: o erro não mexe no formulário de outra janela
    const { app: another } = fakeHome(async () => {
      another._sheet = "category";
      throw new Error("x");
    });
    await m._saveBlockSheet.call(another);
    assert.equal(another._form.busy, true);
  });
});

describe("1.119.0: os ajustes do mesmo bloco em dois aparelhos", () => {
  const block = { id: "receitas001", name: "Receitas", color: "azul", paper: "pautado", periods: ["noite"], times: [], owner: "Ana", nb: true };
  const save = async (changed, now = block, extra) => {
    const sent = [];
    const { app } = { app: {
      _form: { id: block.id, de: block, name: "Receitas", color: "azul", paper: "pautado", periods: ["noite"], times: [], dur: 0, category: "", owner: "Ana", archived: false, nb: true, nbAuto: false, rooms: [], equips: [], ...changed },
      _sheet: "block",
      _setForm(x) { this._form = { ...this._form, ...x }; },
      _block: () => now, _roomsOn: () => true, _equipsOn: () => true, _invRooms: () => [1], _invItems: () => [1], _cats: () => [],
      api: { saveBlock: async (b) => (sent.push(b), { ...now, ...b }) },
      _dialogSaved() {}, async _closeSheet() {}, _onEvent() {}, _haptic() {}, _afterArchive() {}, _nbSend() {}, _showToast() {},
    } };
    await method("async _saveBlockSheet(extra = {}, other = false)")._saveBlockSheet.call(app, extra);
    return sent[0];
  };

  it("vai só o que mudou desde que a janela abriu: a cor que o Beto trocou no meio, no outro aparelho, fica", async () => {
    assert.deepEqual(await save({ name: "Receitas da Ana" }, { ...block, color: "verde", owner: "" }), { id: "receitas001", name: "Receitas da Ana" });
    assert.deepEqual(await save({ periods: [], owner: "", rooms: ["r1"] }), { id: "receitas001", periods: [], owner: "", rooms: ["r1"] }, "o que foi esvaziado vai");
    assert.deepEqual(await save({}), { id: "receitas001" }, "nada mudou");
  });

  it("arquivado ou com o Gemini Notebook desligado no outro aparelho: Salvar aqui não desfaz", async () => {
    assert.deepEqual(await save({ color: "rosa" }, { ...block, archived: 5, nb: undefined }), { id: "receitas001", color: "rosa" });
    assert.deepEqual(await save({ archived: true, nb: false }), { id: "receitas001", archived: true, nb: false });
    assert.deepEqual(await save({ nbAuto: true }), { id: "receitas001", nb_auto: true });
  });
});

describe("1.102.0: Adicionar e abrir outro, no Novo bloco", () => {
  it("cria o bloco e a janela fica, limpa, com a mesma categoria, de quem é e o papel; a folha do bloco não abre", async () => {
    const m = method("async _saveBlockSheet(extra = {}, other = false)");
    const spokenList = [], openItems = [];
    const app = {
      _form: { name: "Receitas da Ana", color: "azul", paper: "quadriculado", periods: [], times: [], dur: 0, category: "c1", owner: "Ana" },
      _sheet: "block",
      janela: false,
      _setForm(x) { this._form = { ...this._form, ...x }; },
      _block: () => null, _roomsOn: () => false, _equipsOn: () => false, _invRooms: () => [], _invItems: () => [], _cats: () => [],
      api: { saveBlock: async (b) => ({ ...b, id: "receitas001" }) },
      _dialogSaved: () => spokenList.push("janelaSalvou"),
      async _closeSheet() { spokenList.push("fechou"); },
      _onEvent: (e) => spokenList.push(`novo ${e.block.id}`),
      _haptic() {},
      _openPage: (id) => spokenList.push(`abriu ${id}`),
      _openBlockSheet(b) { openItems.push(b); this._form = { name: "", color: "verde", paper: "pautado", category: "", owner: "" }; },
      _openedOther: method("_openedOther(name)")._openedOther,
      _dialogAdded: (n) => spokenList.push(`adicionado ${n}`),
      _storeOpened: () => spokenList.push("guarda"),
      updateComplete: Promise.resolve(),
      renderRoot: { querySelector: () => ({ scrollTop: 40 }) },
      _showToast: (msg) => spokenList.push(msg),
    };
    await m._saveBlockSheet.call(app, {}, true);
    assert.deepEqual(openItems, [null]);
    assert.deepEqual([app._form.name, app._form.category, app._form.owner, app._form.paper, app._form.color], ["", "c1", "Ana", "quadriculado", "verde"]);
    assert.deepEqual(spokenList, ["novo receitas001", "adicionado Receitas da Ana", "guarda", "Adicionado. Pode adicionar o próximo."]);
  });

  it("o botão só no bloco novo (1.103.0: também na janela de outro app, menos na que segue para a folha), com contorno, antes do Adicionar", () => {
    assert.match(appSrc, /\$\{f\.id \|\| \(this\._janelaEst && this\._janelaEst\.depois === "folha"\)\n\s+\? nothing\n\s+: html`<button class="btn outline other" \?disabled=\$\{f\.busy\} @click=\$\{\(\) => this\._saveBlockSheet\(\{\}, true\)\}>\$\{icon\("plus"\)\}Adicionar e abrir outro<\/button>`\}\n\s+<button class="btn primary"/);
  });
});

describe("revisão: escrevendo, a folha que outro aparelho mudou", () => {
  const screen = (text) => {
    const app = {
      _data: { pages: [] },
      _dropped: new Set(),
      _base: new Map([["pg000000002", 100]]),
      _sujas: new Set(["pg000000002"]),
      postas: [],
      _page: () => ({ id: "pg000000002", text: text, times: [], updated: 100 }),
      _isDirty(id) {
        return this._sujas.has(id);
      },
      _putPage(p) {
        this.postas.push(p);
      },
      // A base e o texto de onde o próximo salvar parte; a folha de lá, na tela
      _confirms(p) {
        this._base.set(p.id, p.updated);
      },
      _putSheet(p) {
        this._putPage(p);
      },
      _tick() {},
    };
    return app;
  };

  it("só os horários (o texto igual): a base passa a ser a do servidor, e o próximo salvar não é conflito", () => {
    const m = method("_onEvent(ev)");
    const app = screen("Churrasco do Beto");
    m._onEvent.call(app, { kind: "page", page: { id: "pg000000002", text: "Churrasco do Beto", times: ["09:00"], updated: 200 } });
    assert.equal(app._base.get("pg000000002"), 200);
    assert.deepEqual(app.postas, [{ id: "pg000000002", text: "Churrasco do Beto", times: ["09:00"], updated: 200 }]);
  });

  it("o texto mudou lá: fica o daqui, com os horários de lá, e a base de antes (o salvar junta os dois: save.test.mjs)", () => {
    const m = method("_onEvent(ev)");
    const app = screen("Churrasco do Beto e da Ana");
    m._onEvent.call(app, { kind: "page", page: { id: "pg000000002", text: "Churrasco", times: ["10:00"], block: "ideias00001", updated: 300 } });
    assert.equal(app._base.get("pg000000002"), 100);
    assert.deepEqual(app.postas, [{ id: "pg000000002", text: "Churrasco do Beto e da Ana", times: ["10:00"], block: "ideias00001", updated: 300 }]);
    // sem escrever: a de lá, inteira
    app._sujas.clear();
    m._onEvent.call(app, { kind: "page", page: { id: "pg000000002", text: "Churrasco", updated: 400 } });
    assert.equal(app._base.get("pg000000002"), 400);
    assert.equal(app.postas.at(-1).text, "Churrasco");
  });
});

describe("revisão: Marcar no Agora manda só a linha que mudou", () => {
  const sheet = { id: "pg000000002", text: "Churrasco do Beto\n☐ Carvão\n[ ] Sal   grosso\nsem caixa" };
  const screen = (markLine) => {
    const spokenList = [];
    const app = {
      _data: { marks: { pg000000002: { at: "2026-11-08T09:00", lines: ["Carvão"] } } },
      _occ: () => "2026-11-08T09:00",
      _marksOf(id) {
        const m = this._data.marks[id];
        return new Set(m ? m.lines : []);
      },
      _haptic() {},
      _showToast: (m) => spokenList.push(m),
      api: { markLine },
    };
    return { app, ditos: spokenList };
  };

  it("marcar e desmarcar: a linha e se marcou; a tela já mostra antes da resposta", async () => {
    const m = method("async _markLine(page, n)");
    const sent = [];
    const { app } = screen(async (...a) => sent.push(a));
    await m._markLine.call(app, sheet, 2);
    assert.deepEqual(app._data.marks.pg000000002.lines, ["Carvão", "Sal grosso"]);
    await m._markLine.call(app, sheet, 1);
    await m._markLine.call(app, sheet, 2);
    assert.equal(app._data.marks.pg000000002, undefined, "nenhuma marcada");
    assert.deepEqual(sent, [
      ["pg000000002", "2026-11-08T09:00", "Sal grosso", true],
      ["pg000000002", "2026-11-08T09:00", "Carvão", false],
      ["pg000000002", "2026-11-08T09:00", "Sal grosso", false],
    ]);
    await m._markLine.call(app, sheet, 3); // a linha sem caixa
    await m._markLine.call(app, sheet, 9); // nem existe
    assert.equal(sent.length, 3);
    assert.doesNotMatch(appSrc, /this\.api\.saveMarks\(/, "a tela não manda mais o conjunto inteiro");
  });

  it("deu erro: as marcas voltam como estavam, e a tela diz", async () => {
    const m = method("async _markLine(page, n)");
    const { app, ditos: spokenList } = screen(async () => {
      throw new Error("Sem conexão com o Home Assistant. Tente de novo.");
    });
    await m._markLine.call(app, sheet, 2);
    assert.deepEqual(app._data.marks.pg000000002.lines, ["Carvão"]);
    assert.deepEqual(spokenList, ["Não consegui marcar: Sem conexão com o Home Assistant. Tente de novo."]);
  });
});

describe("1.103.0: Adicionar e abrir outro também na Nova categoria, no Adicionar link e na janela de outro app", () => {
  const base = (spokenList, openItems) => ({
    _form: { id: null, name: "Estudos", color: "azul", inactive: false },
    _sheet: "category",
    janela: false,
    _setForm(x) { this._form = { ...this._form, ...x }; },
    _refuse: (c) => spokenList.push(`recusou ${c}`),
    api: { saveCategory: async (c) => ({ ...c, id: "cat9" }) },
    _putCategory: (c) => spokenList.push(`categoria ${c.id}`),
    _dialogSaved: (n) => spokenList.push(`salvo ${n}`),
    _closeSheet: () => spokenList.push("fechou"),
    _openCategorySheet(c) { openItems.push(c); this._form = { id: null, name: "", color: "verde", inactive: false }; },
    _openedOther: method("_openedOther(name)")._openedOther,
    _dialogAdded: (n) => spokenList.push(`adicionado ${n}`),
    _storeOpened: () => spokenList.push("guarda"),
    _haptic() {},
    updateComplete: Promise.resolve(),
    renderRoot: { querySelector: () => ({ scrollTop: 40 }) },
    _showToast: (msg) => spokenList.push(msg),
  });

  it("a Nova categoria grava e a janela fica, limpa, com a próxima cor livre", async () => {
    const m = method("async _saveCategorySheet(other = false)");
    const spokenList = [], openItems = [];
    const app = base(spokenList, openItems);
    await m._saveCategorySheet.call(app, true);
    assert.deepEqual(openItems, [null]);
    assert.deepEqual([app._form.name, app._form.color], ["", "verde"]);
    assert.deepEqual(spokenList, ["categoria cat9", "adicionado Estudos", "guarda", "Adicionado. Pode adicionar o próximo."]);
  });

  it("o Adicionar de sempre fecha a janela; o nome vazio é recusado e nada grava", async () => {
    const m = method("async _saveCategorySheet(other = false)");
    let spokenList = [], openItems = [];
    await m._saveCategorySheet.call(base(spokenList, openItems));
    assert.deepEqual(spokenList, ["categoria cat9", "salvo Estudos", "fechou", "Categoria criada"]);
    spokenList = [];
    const empty = base(spokenList, openItems);
    empty._form.name = "  ";
    await m._saveCategorySheet.call(empty, true);
    assert.deepEqual(spokenList, ["recusou name"]);
  });

  it("os botões: na categoria nova e no Adicionar link, com contorno, antes do Adicionar verde", () => {
    assert.match(appSrc, /\$\{f\.id \? nothing : html`<button class="btn outline other" \?disabled=\$\{f\.busy\} @click=\$\{\(\) => this\._saveCategorySheet\(true\)\}>\$\{icon\("plus"\)\}Adicionar e abrir outro<\/button>`\}\n\s+<button class="btn primary"/);
    // Sempre ligados; sem o link, a janela diz o que falta (o _refuse)
    assert.match(appSrc, /<button class="btn outline other" @click=\$\{\(\) => this\._addLink\(true\)\}>\$\{icon\("plus"\)\}Adicionar e abrir outro<\/button>\n\s+<button class="btn primary"/);
    assert.match(appSrc, /if \(other\) \{\n[^\n]*\n\s+this\._setForm\(\{ url: "", name: "", error: "" \}\);\n\s+return this\._openedOther\(""\);/);
  });

  it("na janela de outro app, cada um gravado avisa adicionado (a janela fica); fora dela, nada", () => {
    assert.match(appSrc, /_dialogAdded\(name\) \{\n\s+if \(!this\.janela\) return;\n\s+notify\(\{ novo: "adicionado", tipo: this\.janela\.tipo,/);
  });
});

describe("1.119.0: a Nova folha não perde o texto", () => {
  const newOne = (form) => {
    const created = [];
    const a = { _sheet: "new", _stores: {}, _form: { target: "b1", step: "text", text: "", images: [], result: "", ...form }, _createFromText: (x) => created.push(x), criadas: created };
    for (const name of ["_newText()", "_saveNew()"]) Object.assign(a, method(name));
    const changed = method("_hasChanged()");
    Object.setPrototypeOf(changed, { _hasChanged: () => "a conta das outras janelas" });
    return Object.assign(a, { _hasChanged: changed._hasChanged });
  };

  it("o texto colado ou corrigido conta como mudança (a pergunta ao fechar); o bloco escolhido e as fotos, não", () => {
    assert.equal(newOne({})._hasChanged(), false);
    assert.equal(newOne({ step: "pick", target: "b2", images: [{ data: "AQ==" }], provider: "IA", note: "x" })._hasChanged(), false);
    assert.equal(newOne({ text: "  \n" })._hasChanged(), false);
    for (const f of [{ text: "Reunião" }, { step: "pick", text: "Reunião" }, { step: "loading", text: "Reunião" }, { step: "review", result: "Lista" }, { step: "escrever", result: "Lista" }]) assert.equal(newOne(f)._hasChanged(), true, JSON.stringify(f));
    const another = newOne({});
    another._sheet = "block";
    assert.equal(another._hasChanged(), "a conta das outras janelas");
    assert.match(appSrc, /pagemenu: "_savePageMenu", new: "_saveNew", wifi: "_saveWifiCfg" \}\[sheet\]/);
  });

  it("o Salvar da pergunta cria a folha com o texto do passo: o corrigido ou, sem ele, o colado; a leitura no meio não vale mais", () => {
    for (const [f, text] of [[{ text: "Colado", result: "Corrigido" }, "Corrigido"], [{ text: "Colado", step: "loading" }, "Colado"]]) {
      const a = newOne(f);
      a._importToken = 7;
      a._saveNew();
      assert.deepEqual([a.criadas, a._importToken], [[text], 0]);
    }
    // colar outra mensagem não deixa para trás o que a IA fez da de antes
    assert.match(appSrc, /this\._setForm\(\{ text: e\.target\.value, result: "", error: null \}\)/);
    assert.match(appSrc, /this\._setForm\(\{ text: t, result: "", error: null \}\)/);
  });

  it("a mensagem que não coube na IA (ou a IA que não respondeu) fica inteira na revisão, com o motivo", async () => {
    const long = "Reunião sexta 10h\n".repeat(2000);
    for (const [err, note] of [
      [Object.assign(new Error("Mensagem grande demais para a IA. Ela fica como veio."), { code: "grande" }), "Mensagem grande demais para a IA. Ela fica como veio."],
      [new Error("timeout"), "A IA não respondeu, então mantive o texto como veio."],
    ]) {
      const a = newOne({ text: long });
      Object.assign(a, { _setForm: (x) => Object.assign(a._form, x), api: { extract: async () => { throw err; } } }, method("async _runExtract({ text, images, appending = false })"));
      await a._runExtract({ text: long });
      assert.deepEqual([a._form.step, a._form.result, a._form.note, a._form.provider], ["review", long.trim(), note, "local"]);
    }
  });

  it("a mensagem é organizada, e as fotos, lidas: a linha de quem fez diz a palavra certa", () => {
    assert.match(appSrc, /const hasRead = \(f\.images && f\.images\.length\) \|\| f\.receita \? "Lido" : "Organizado";/);
    assert.match(appSrc, /f\.provider === "local" \? "Texto original\." : f\.provider \? `\$\{hasRead\} por \$\{f\.provider\}\.` : ""/);
  });
});

describe("1.103.3: Adicionar e abrir outro também no Escrever e no Revisar folha", () => {
  const withSheet = (head) => {
    const i = appSrc.indexOf(`\n  ${head} {\n`);
    assert.ok(i > 0, head);
    const end = appSrc.indexOf("\n  }\n", i);
    const body = appSrc.slice(i + 1, end + 4);
    const firstLine = (t) => String(t).split("\n")[0];
    return new Function("firstLine", "linksToText", "newId", "history", `return ({${body}});`)(firstLine, (t) => t, () => "pg000000009", { state: null });
  };
  const app = (step, spokenList) => ({
    _form: { target: "b1", step, text: "x", result: "Lista da Ana\nleite", images: [{}], provider: "ia", busy: false },
    janela: false,
    _block: () => ({ id: "b1" }),
    _setForm(x) { this._form = { ...this._form, ...x }; },
    _putPage(p) {
      this.folha = p;
      spokenList.push(`folha ${p.text.split("\n")[0]}`);
    },
    _page() {
      return this.folha;
    },
    _queueSave: () => spokenList.push("salvar"),
    _releaseImages: () => spokenList.push("soltou"),
    _openedOther: (n) => spokenList.push(`outro ${n}`),
    _closeSheet: () => spokenList.push("fechou"),
    _openPage: () => spokenList.push("abriu a folha"),
    _haptic() {},
    _showToast: (m) => spokenList.push(m),
  });

  it("o Escrever grava a folha e continua no Escrever, limpo, no mesmo bloco; a janela não fecha", () => {
    const spokenList = [], a = app("escrever", spokenList);
    Object.assign(a, withSheet("_otherSheet(text)"));
    withSheet("_createFromText(text, other = false)")._createFromText.call(a, a._form.result, true);
    assert.deepEqual(spokenList, ["folha Lista da Ana", "salvar", "soltou", "outro Lista da Ana"]);
    assert.equal(a._form.step, "escrever");
    assert.equal(a._form.result, "");
    assert.equal(a._form.target, "b1");
    assert.deepEqual(a._form.images, []);
  });

  it("o Revisar folha (o que a IA leu) grava e volta às opções, limpo; sem o outro, fecha e abre a folha como antes", () => {
    const spokenList = [], a = app("review", spokenList);
    Object.assign(a, withSheet("_otherSheet(text)"));
    withSheet("_createFromText(text, other = false)")._createFromText.call(a, a._form.result, true);
    assert.equal(a._form.step, "pick");
    assert.equal(a._form.provider, null);
    const d2 = [], b = app("review", d2);
    withSheet("_createFromText(text, other = false)")._createFromText.call(b, b._form.result);
    assert.deepEqual(d2, ["folha Lista da Ana", "salvar", "fechou", "abriu a folha", "Folha criada"]);
  });

  it("1.119.0: o texto repartido em várias folhas: fica o aviso disso, e não o Folha criada; o bloco apagado no meio: vai para o de sempre", () => {
    const spokenList = [], a = app("review", spokenList);
    a._queueSave = function () {
      this.folha = { ...this.folha, text: "Lista da Ana" };
      spokenList.push("ficou em 2 folhas");
    };
    a._block = () => undefined;
    a._defaultTarget = () => "b2";
    a._openPage = (b) => spokenList.push(`abriu ${b}`);
    withSheet("_createFromText(text, other = false)")._createFromText.call(a, a._form.result);
    assert.deepEqual([spokenList, a.folha.block], [["folha Lista da Ana", "ficou em 2 folhas", "fechou", "abriu b2"], "b2"]);
    // sem bloco nenhum, a janela fica com o texto
    a._defaultTarget = () => null;
    spokenList.length = 0;
    withSheet("_createFromText(text, other = false)")._createFromText.call(a, a._form.result);
    assert.deepEqual(spokenList, []);
  });

  it("na janela de outro app, a folha gravada pelo outro avisa adicionado e a janela fica", () => {
    assert.match(appSrc, /async _dialogCreateSheet\(target, text, other = false\) \{[\s\S]*?if \(other\) return this\._otherSheet\(text\.trim\(\)\);\n\s+this\._haptic\("success"\);\n\s+this\._dialogSaved/);
    assert.match(appSrc, /_otherSheet\(text\) \{[\s\S]*?this\._openedOther\(firstLine\(linksToText\(text\)\) \|\| "Folha"\);/);
  });

  it("os dois pés com o Adicionar e abrir outro, com contorno, antes do Adicionar", () => {
    const n = appSrc.match(/<button class="btn outline other" \?disabled=\$\{!\(f\.result \|\| ""\)\.trim\(\)( \|\| f\.busy)?\} @click=\$\{\(\) => this\._createFromText\(f\.result, true\)\}>\$\{icon\("plus"\)\}Adicionar e abrir outro<\/button>\n\s+<button class="btn primary"/g) || [];
    assert.equal(n.length, 2);
  });
});
