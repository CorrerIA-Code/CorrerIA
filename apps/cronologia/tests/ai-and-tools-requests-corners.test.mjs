// Os pedidos por HTTP da IA (a Conversa com arquivo, a leitura e o Falar), do toque na etiqueta e das ferramentas do CorrerIA; e o histórico dos Gráficos.
import { afterEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { Readable } from "node:stream";
import { liveApp } from "./live-app.mjs";

const NOON = Date.parse("2027-03-10T12:00:00-03:00");
mock.timers.enable({ apis: ["Date"], now: NOON });
const app = await liveApp();
const { home, store, context, wiring, calendars, http } = app;
const CASA = "calendar.casa";
const { handleTools } = await import("../rootfs/app/routes/tools.js");
const { closeHistory, historyStopped, indicatorsNow } = await import("../rootfs/app/services/month-history.js");
const { rememberFor, remember, nextSensor } = await import("../rootfs/app/services/alerts.js");
const { howCounts } = await import("../rootfs/app/services/swap-data.js");
const { occurrenceKey } = await import("../rootfs/app/services/kinds.js");
const args = (s) => s.mock.calls.map((c) => c.arguments);
const failing = (code, message = "não deu") => async () => Promise.reject(Object.assign(new Error(message), code ? { code } : {}));
afterEach(() => mock.restoreAll());

describe("A Conversa com arquivo e a leitura", () => {
  const POSTS = { "/api/chat": ["chat", { messages: [1], context: { tela: "agora" }, files: [{ nome: "a.pdf" }] }], "/api/extract": ["extract", { text: "Dentista dia 20", images: [], tipo: "remedio" }] };

  it("o que a tela manda chega à IA, e a resposta volta", async () => {
    const chat = mock.method(context.ai, "chat", async () => ({ reply: "Oi" }));
    const extract = mock.method(context.ai, "extract", async () => ({ events: [1, 2], provider: "ai_task.casa" }));
    assert.deepEqual((await http("POST", "/api/chat", { body: POSTS["/api/chat"][1] })).json, { reply: "Oi" });
    const [said, , files] = args(chat)[0];
    assert.deepEqual([said, files], [{ messages: [1], context: { tela: "agora" } }, [{ nome: "a.pdf" }]]);
    assert.equal((await http("POST", "/api/extract", { body: POSTS["/api/extract"][1] })).json.provider, "ai_task.casa");
    await http("POST", "/api/extract", { body: { text: "Dentista", tipo: "" } });
    assert.deepEqual(args(extract), [[{ text: "Dentista dia 20", images: [], tipo: "remedio" }], [{ text: "Dentista", images: undefined, tipo: undefined }]]);
  });

  it("cada falha com o número e o código dela", async () => {
    const setup = ["no_ai", "no_vision", "gone", "unavailable", "no_media"].map((code) => [code, 409]);
    for (const [address, [method, body]] of Object.entries(POSTS)) {
      for (const [code, status] of [...setup, [address === "/api/chat" ? "invalid_format" : "bad_kind", 400], ["outro", 502], ["", 502]]) {
        mock.method(context.ai, method, failing(code));
        const r = await http("POST", address, { body });
        assert.deepEqual([r.status, r.json], [status, { error: "não deu", code: code || "failed" }], `${address} ${code}`);
      }
    }
  });

  it("o que não é um pedido, ou com o Usar IA desligado, não chega à IA", async () => {
    const all = ["chat", "extract"].map((m) => mock.method(context.ai, m, async () => ({})));
    for (const address of Object.keys(POSTS)) assert.deepEqual([(await http("POST", address, { body: "{" })).status, (await http("POST", address, { body: "{" })).json.error], [400, "JSON inválido"]);
    store.setApp({ ai_off: true });
    for (const [address, [, body]] of Object.entries(POSTS)) assert.deepEqual([(await http("POST", address, { body })).status, (await http("POST", address, { body })).json.code], [409, "ai_off"]);
    store.setApp({ ai_off: false });
    assert.deepEqual(all.map((s) => s.mock.callCount()), [0, 0]);
  });
});

describe("Falar", () => {
  const speak = (body = Buffer.alloc(3200)) => http("POST", "/api/voice", { body });

  it("o áudio chega inteiro, e o texto volta; cada falha com o número dela", async () => {
    const text = mock.method(context.voice, "text", async () => ({ text: "regar as plantas", engine: "stt.casa" }));
    assert.deepEqual((await speak()).json, { text: "regar as plantas", engine: "stt.casa" });
    assert.equal(args(text)[0][0].length, 3200);
    for (const [code, status] of [["too_big", 413], ["no_stt", 409], ["invalid_format", 422], ["not_understood", 422], ["outro", 502], ["", 502]]) {
      mock.method(context.voice, "text", failing(code));
      const r = await speak();
      assert.deepEqual([r.status, r.json.code], [status, code || "failed"]);
    }
  });

  it("cinco minutos e um pouco de fala passam; com o Usar IA desligado, nada sai", async () => {
    const text = mock.method(context.voice, "text", async () => ({ text: "", engine: "stt.casa" }));
    // 305 segundos a 16 mil amostras de 2 bytes, e mais 1024 do que a tela põe em volta
    const most = 305 * 16000 * 2 + 1024;
    assert.equal((await speak(Buffer.alloc(most))).status, 200);
    assert.equal((await speak(Buffer.alloc(most + 1))).status, 413);
    store.setApp({ ai_off: true });
    assert.equal((await speak()).status, 409);
    store.setApp({ ai_off: false });
    assert.equal(text.mock.callCount(), 1);
  });
});

describe("O toque na etiqueta, pelo aplicativo do celular", () => {
  const CODE = "abcdefghijklmnopqrstuv"; // 22 letras
  const TOUCH = "toque-0123456789";
  const touch = (body, method = "POST") => http(method, "/api/etiqueta/toque", { body });

  it("o toque de até 90 dias atrás vale, no instante em que foi dado", async () => {
    const answer = mock.method(home.etiquetas, "fromApp", async () => ({ known: true, title: "Regar", message: "Feito!" }));
    const days90 = 7776000000; // 90 dias de 86.400 segundos, em milésimos
    for (const age of [undefined, 0, 60000, days90]) assert.deepEqual((await touch({ codigo: CODE, toque: TOUCH, idade_ms: age })).json, { conhece: true, titulo: "Regar", frase: "Feito!" });
    assert.deepEqual(args(answer).map(([x]) => [x.tag, x.id, x.who, NOON - x.at, x.now]), [0, 0, 60000, days90].map((age) => [CODE, TOUCH, "u", age, NOON].map((v) => (v === "u" ? args(answer)[0][0].who : v))));
    for (const age of [days90 + 1, -1, "agora", null]) assert.equal((await touch({ codigo: CODE, toque: TOUCH, idade_ms: age })).status, 400, String(age));
    assert.equal(answer.mock.callCount(), 4);
  });

  it("o que não é de uma etiqueta do CorrerIA é recusado", async () => {
    const answer = mock.method(home.etiquetas, "fromApp", async () => ({ known: false }));
    for (const body of ["{", "null", '"texto"', "3", {}, { codigo: CODE }, { toque: TOUCH }, { codigo: `${CODE}x`, toque: TOUCH }, { codigo: CODE, toque: "curto" }, { codigo: [CODE], toque: TOUCH }, { codigo: CODE, toque: [TOUCH] }]) {
      const r = await touch(body);
      assert.deepEqual([r.status, r.json], [400, { erro: "Esta etiqueta não é do CorrerIA." }], JSON.stringify(body));
    }
    assert.equal((await touch(null, "GET")).status, 405);
    assert.equal(answer.mock.callCount(), 0);
  });

  it("a que ninguém conhece, a repetida e a que espera a agenda abrir", async () => {
    const say = async (r) => (mock.method(home.etiquetas, "fromApp", async () => r), touch({ codigo: CODE, toque: TOUCH }));
    assert.deepEqual((await say({ known: false })).json, { conhece: false });
    assert.deepEqual((await say({ known: true, repeated: true })).json, { conhece: true, repetido: true });
    assert.equal((await say({ retry: true })).status, 503);
  });
});

describe("As ferramentas, pela rede dos módulos", () => {
  const ask = (method, body, headers = {}) =>
    new Promise((resolve) => {
      const raw = body == null ? [] : [Buffer.from(typeof body === "string" ? body : JSON.stringify(body))];
      const req = Object.assign(Readable.from(raw), { method, headers });
      const res = { req, writeHead: (status) => ((res.status = status), res), end: (out) => resolve([res.status, JSON.parse(String(out))]) };
      handleTools(req, res);
    });
  const allow = (v) => mock.method(wiring.correria, "authorized", () => v);

  it("sem a chave, nada é dito nem feito", async () => {
    allow(false);
    const tool = mock.method(wiring.tools, "callFn", async () => ({ texto: "" }));
    for (const method of ["GET", "POST"]) assert.equal((await ask(method, method === "POST" ? { nome: "resumo" } : null))[0], 401);
    assert.equal(tool.mock.callCount(), 0);
  });

  it("a lista, e uma ferramenta com quem pediu e as fotos", async () => {
    allow(true);
    const used = mock.method(wiring.correria, "used", () => {});
    const tool = mock.method(wiring.tools, "callFn", async () => ({ texto: "Pronto", outro: 1 }));
    const [status, list] = await ask("GET");
    assert.deepEqual([status, Object.keys(list), list.ferramentas.length > 20], [200, ["versao", "instrucoes", "ferramentas"], true]);
    assert.equal((await ask("PUT"))[0], 405);
    const photo = { nome: "a.jpg" };
    assert.deepEqual(await ask("POST", { nome: "ler_arquivo", argumentos: { a: 1 }, pessoa: { nome: "Ana" }, cliente: "whatsapp", anexo: photo, anexos: [photo] }), [200, { texto: "Pronto" }]);
    await ask("POST", { nome: "agora", cliente: "painel", anexo: "x", anexos: "x" });
    await ask("POST", "");
    assert.deepEqual(args(tool), [
      ["ler_arquivo", { a: 1 }, { pessoa: { nome: "Ana" }, cliente: "whatsapp", anexo: photo, anexos: [photo] }],
      ["agora", undefined, { pessoa: undefined, cliente: "painel", anexo: null, anexos: null }],
      ["", undefined, { pessoa: undefined, cliente: undefined, anexo: null, anexos: null }],
    ]);
    // o Agora é perguntado de minuto em minuto: não conta como uso
    assert.deepEqual(args(used), [["whatsapp", "ler_arquivo"], [undefined, ""]]);
  });

  it("um arquivo de até 15 MB cabe no pedido: 22 MB passam, e um byte a mais não", async () => {
    allow(true);
    mock.method(wiring.correria, "used", () => {});
    mock.method(wiring.tools, "callFn", async () => ({ texto: "Pronto" }));
    const most = 22 * 1048576;
    assert.equal((await ask("POST", "{}".padEnd(most)))[0], 200);
    assert.deepEqual(await ask("POST", "{}".padEnd(most + 1)), [413, { erro: "Pedido grande demais." }]);
  });

  it("o pedido que não é um objeto, e cada falha com a frase dela", async () => {
    allow(true);
    for (const body of ["{", "[]", "null", "3"]) assert.deepEqual(await ask("POST", body), [400, { erro: "JSON inválido." }], body);
    for (const [status, message, out] of [[400, "Diga o dia.", [400, "Diga o dia."]], [404, "Não há essa ferramenta.", [404, "Não há essa ferramenta."]], [500, "a agenda não abriu", [500, "Não deu certo: a agenda não abriu"]]]) {
      mock.method(wiring.tools, "callFn", async () => Promise.reject(Object.assign(new Error(message), { status })));
      const [code, { erro }] = await ask("POST", { nome: "resumo" });
      assert.deepEqual([code, erro], out);
    }
    mock.method(wiring.tools, "callFn", async () => null.texto);
    const [code, { erro }] = await ask("POST", { nome: "resumo" });
    assert.equal(code, 500);
    assert.doesNotMatch(erro, /Não deu certo: |Cannot read/, "o erro do programa vira a frase de sempre");
  });
});

describe("Lembrar alguém", () => {
  it("o lembrete vai para os celulares da pessoa dita, com o nome de quem pediu", async () => {
    const send = mock.method(remember, "manda", async () => ({ nome: "Varrer", para: "Beto" }));
    const beto = { id: "person.beto", name: "Beto", user_id: "u-beto", trackers: [], phones: [] };
    mock.method(home, "loadPeople", async () => {
      home.persons = new Map([["person.beto", beto]]);
    });
    mock.method(home, "phonesOfPerson", () => ["notify.celular_do_beto"]);
    await app.screen({ id: "u-ana", name: "Ana" }).call("cronologia/lembrar", { key: "k", para: "person.beto" });
    assert.deepEqual(args(send), [["k", { ...beto, phones: ["notify.celular_do_beto"] }, { de: "Ana" }]]);
    await assert.rejects(rememberFor("k", "", "Ana"), { code: "not_a_person" });
    await assert.rejects(app.call("cronologia/lembrar", { key: "k" }), { code: "not_a_person" });
  });
});

describe("O próximo compromisso num sensor", () => {
  it("só com os sensores ligados, e sabendo o que já foi feito", () => {
    for (const v of [true, false]) (store.setApp({ sensors_on: v }), assert.equal(nextSensor.enabled(), v));
    store.data.checks = { k: { kind: "rotina" } };
    assert.deepEqual(nextSensor.checks(), { k: { kind: "rotina" } });
    store.data.checks = {};
  });
});

describe("O histórico dos Gráficos", () => {
  const closed = () => Object.keys(context.historyLog.ler().dias || {}).sort();

  it("fecha os dias até ontem, com o que foi feito; um calendário sem resposta segura todos, e os Gráficos dizem qual", async () => {
    store.setCalendar("calendar.remedios", { name: "Remédios" });
    app.put(CASA, { summary: "Varrer", start: "2027-03-08T10:00:00", end: "2027-03-08T11:00:00", rrule: "FREQ=DAILY", description: "#rotina" });
    app.put(CASA, { summary: "Regar", start: "2027-03-09T18:00:00", end: "2027-03-09T18:10:00", description: "#rotina" });
    // no dia 8 o Beto varreu; no dia 9 ninguém; e o Regar do dia 9 é uma cópia antiga, que não conta como esquecida
    const occasion = (name, day) => app.model.occurrences(CASA, NOON - 9 * 864e5, NOON).find((e) => e.summary === name && e.start.startsWith(day));
    const key = (e) => occurrenceKey(CASA, e);
    store.setCheck(key(occasion("Varrer", "2027-03-08")), { kind: "rotina", by: "Beto", at: "2027-03-08T14:00:00.000Z" });
    home.index = { ...home.index, copias: [key(occasion("Regar", "2027-03-09"))] };
    app.site = (url) => (url.pathname.endsWith("/calendars/calendar.remedios") ? app.json({}, 500) : null);
    await closeHistory();
    assert.deepEqual([closed(), historyStopped()], [[], "o calendário Remédios não respondeu"]);
    app.site = null;
    app.requests.length = 0;
    await closeHistory();
    assert.equal(historyStopped(), "");
    assert.equal(closed().at(-1), "2027-03-09");
    const counted = ["2027-03-08", "2027-03-09"].map((d) => context.historyLog.ler().dias[d][CASA]).map((v) => [v.e, v.f, Object.keys(v.pes)]);
    assert.deepEqual(counted, [[1, 1, ["Beto"]], [1, 0, []]], "uma vez em cada dia: a do Beto feita, a de ontem por fazer");
    // lê desde o primeiro dia que ainda tem as marcações (120 dias com o de hoje: 10 de março, 28, 31, 31 e 20 de novembro), até o fim de ontem
    const asked = app.requests.filter((r) => r.url.pathname.endsWith(`/calendars/${CASA}`)).map((r) => ["start", "end"].map((k) => r.url.searchParams.get(k).slice(0, 10)));
    assert.deepEqual(asked, [["2026-11-11", "2027-03-10"]]);
    app.log.length = app.requests.length = 0;
    await closeHistory();
    assert.deepEqual([app.requests.length, app.log], [0, []], "sem dia que falte, nada é lido nem dito");
  });

  it("sem calendário nenhum, não fecha os dias como se ninguém tivesse feito nada", async () => {
    const fresh = await import("../rootfs/app/services/month-history.js?sem-calendario"); // como numa casa que acabou de abrir
    mock.timers.setTime(NOON + 3 * 86400000);
    const states = [...context.calStates];
    context.calStates.clear();
    const before = closed();
    await fresh.closeHistory();
    assert.deepEqual(closed(), before);
    for (const [id, st] of states) calendars.setCalState(id, st);
    mock.timers.setTime(NOON);
  });

  it("os indicadores: os pontos só com o placar ligado, e o ano sem os calendários escondidos", async () => {
    store.setApp({ score: { enabled: true, participants: ["Ana"] } });
    store.data.score.entries = [{ at: "2027-03-09T12:00:00.000Z", who: "Ana", points: 7, title: "Varrer", key: "k" }];
    const text = () => JSON.stringify(indicatorsNow());
    const on = text();
    store.setApp({ score: { enabled: false, participants: ["Ana"] } });
    const off = text();
    assert.notEqual(on, off);
    assert.match(on, /Ponto/i);
    const { index } = home;
    home.index = null;
    assert.ok(indicatorsNow());
    home.index = index;
    const all = JSON.stringify(indicatorsNow({ ano: 2027 }));
    store.setCalendar(CASA, { name: "Nossa agenda" });
    assert.equal(JSON.stringify(indicatorsNow({ ano: 2027 })), all, "um nome não esconde o calendário");
    store.setCalendar(CASA, { hidden: true });
    assert.notEqual(JSON.stringify(indicatorsNow({ ano: 2027 })), all);
    store.setCalendar(CASA, { hidden: false });
  });

  it("os feriados contam, a não ser que a casa os desligue", () => {
    for (const v of [true, false]) {
      store.setApp({ feriados: v });
      assert.equal(howCounts().feriados, v);
    }
    delete store.data.app.feriados;
    assert.equal(howCounts().feriados, true);
  });
});
