// Os anexos pela tela: guardar no item certo (também no que acabou de ser criado), até seis, abrir, apagar, a leitura pela IA, o Gemini Notebook e a faxina.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { liveApp } from "./live-app.mjs";

const NOON = Date.parse("2027-03-10T12:00:00-03:00");
mock.timers.enable({ apis: ["Date"], now: NOON });
const app = await liveApp();
const { home, store, context, model, http } = app;
const { files } = context;
const { findKey, scanAttachments } = await import("../rootfs/app/services/attachments.js");
const CASA = "calendar.casa";
const MEDS = "calendar.remedios";
const args = (s) => s.mock.calls.map((c) => c.arguments);
const pdf = (text = "a") => Buffer.from(`%PDF-1.4 ${text.padEnd(20, ".")}`);
const query = (o) => new URLSearchParams(o).toString();
const send = (o, { body = pdf(), name = "nota.pdf" } = {}) => http("POST", `/api/anexos?${query(o)}`, { body, headers: name == null ? {} : { "x-file-name": name } });
const MAINT = { summary: "Trocar o filtro", start: "2027-03-20", end: "2027-03-21", description: "#manutencao" };
const MED = (summary, hour, who = "Ana") => ({ summary, start: `2027-03-11T${hour}:00`, end: `2027-03-11T${hour}:15`, rrule: "FREQ=DAILY", description: `#remedio\nQuem toma: ${who}` });
beforeEach(() => {
  for (const id of app.cals) ((model.calendars[id].events = []), app.sync(id));
  fs.rmSync(path.join(app.dirs.data, "anexos"), { recursive: true, force: true });
  fs.rmSync(path.join(app.dirs.share, "correria"), { recursive: true, force: true });
  app.log.length = 0;
});
afterEach(() => mock.restoreAll());

describe("Guardar e abrir um anexo", () => {
  it("o arquivo fica no item, com o nome, o rótulo e o dia; abre, baixa e sai", async () => {
    const key = `${CASA}|${app.put(CASA, MAINT)}`;
    const r = await send({ chave: key, tipo: "manutencao", rotulo: "nota", dia: "2027-03-20", titulo: "Trocar o filtro" }, { name: encodeURIComponent('nota da "água".pdf') });
    assert.deepEqual([r.status, r.json.chave], [200, key]);
    const { hash, id } = r.json.anexo;
    assert.deepEqual(r.json.anexo, { hash, id, nome: "nota da água.pdf", mime: "application/pdf", tamanho: pdf().length, em: new Date(NOON).toISOString(), rotulo: "nota", dia: "2027-03-20" });
    const list = (await http("GET", `/api/anexos?${query({ chave: key })}`)).json;
    assert.deepEqual(list, { anexos: [r.json.anexo], notebook: false, receitas: false });
    const opened = await http("GET", `/api/anexos/${hash}/${id}`);
    assert.deepEqual([opened.status, opened.headers["Content-Type"], opened.body.equals(pdf())], [200, "application/pdf", true]);
    assert.equal(opened.headers["Content-Disposition"], `attachment; filename="nota da _gua.pdf"; filename*=UTF-8''nota%20da%20%C3%A1gua.pdf`);
    for (const method of ["PUT", "POST"]) assert.equal((await http(method, `/api/anexos/${hash}/${id}`)).status, 405);
    assert.equal(files.lista(key).length, 1, "só o DELETE apaga");
    assert.deepEqual((await http("DELETE", `/api/anexos/${hash}/${id}`)).json, { ok: true });
    assert.equal(files.lista(key).length, 0);
    assert.equal((await http("GET", `/api/anexos/${hash}/${id}`)).status, 404);
  });

  it("o item que trocou de número no Google: a janela aberta ainda abre e apaga o anexo pelo endereço de antes", async () => {
    model.calendars[CASA].features = 3;
    app.calendars.setCalState(CASA, { entity_id: CASA, state: "off", attributes: { supported_features: 3 } });
    const uid = app.put(CASA, MAINT);
    const { hash, id } = (await send({ chave: `${CASA}|${uid}`, tipo: "manutencao" })).json.anexo;
    await app.call("calendar/event/update", { entity_id: CASA, uid, event: { ...MAINT, summary: "Trocar o filtro da cozinha" } });
    const now = model.calendars[CASA].events[0].uid;
    assert.notEqual(now, uid);
    assert.equal(files.lista(`${CASA}|${now}`).length, 1);
    assert.equal((await http("GET", `/api/anexos/${hash}/${id}`)).status, 200);
    assert.equal((await http("GET", `/api/anexos?${query({ chave: `${CASA}|${uid}` })}`)).json.anexos.length, 1);
    assert.equal((await http("DELETE", `/api/anexos/${hash}/${id}`)).status, 200);
    assert.equal(files.lista(`${CASA}|${now}`).length, 0);
    model.calendars[CASA].features = 7;
    app.calendars.setCalState(CASA, { entity_id: CASA, state: "off", attributes: { supported_features: 7 } });
  });

  it("até seis por item: o sétimo não entra", async () => {
    const key = `${CASA}|${app.put(CASA, MAINT)}`;
    for (let i = 1; i <= 6; i++) assert.equal((await send({ chave: key, tipo: "manutencao" }, { body: pdf(`n${i}`) })).status, 200, `o ${i}º`);
    const r = await send({ chave: key, tipo: "manutencao" }, { body: pdf("n7") });
    assert.deepEqual([r.status, r.json], [400, { error: "Até 6 anexos por item: apague um antes.", code: "limit" }]);
  });

  it("num remédio, a receita de um horário aparece em todos, a mais nova primeiro, e os seis são do remédio inteiro", async () => {
    const [morning, night] = [MED("Losartana", "08:00"), MED("Losartana", "20:00")].map((e) => `${MEDS}|${app.put(MEDS, e)}`);
    for (let i = 0; i < 6; i++) {
      mock.timers.setTime(NOON + i * 60000);
      await send({ chave: i % 2 ? night : morning, tipo: "remedio", rotulo: "receita" }, { body: pdf(`r${i}`), name: `r${i}.pdf` });
    }
    mock.timers.setTime(NOON);
    for (const key of [morning, night]) assert.deepEqual((await http("GET", `/api/anexos?${query({ chave: key })}`)).json.anexos.map((a) => a.nome), ["r5.pdf", "r4.pdf", "r3.pdf", "r2.pdf", "r1.pdf", "r0.pdf"]);
    assert.equal((await send({ chave: night, tipo: "remedio" })).status, 400);
  });

  it("o que não é um arquivo que serve, o grande demais e um endereço que não existe", async () => {
    const key = `${CASA}|${app.put(CASA, MAINT)}`;
    const other = await send({ chave: key, tipo: "manutencao" }, { body: Buffer.from("texto qualquer, comprido") });
    assert.ok(other.status === 400 && other.json.error && other.json.code);
    const big = await send({ chave: key, tipo: "manutencao" }, { body: Buffer.concat([pdf(), Buffer.alloc(15 * 1024 * 1024)]) });
    assert.deepEqual([big.status, big.json], [413, { error: "Arquivo grande demais: até 15 MB.", code: "too_big" }]);
    for (const address of ["/api/anexos/abc", "/api/anexos/0123456789abcdef", "/api/anexos/0123456789abcdef/0123456789ab/outro"]) assert.equal((await http("GET", address)).status, 404);
    assert.equal((await http("DELETE", `/api/anexos?${query({ chave: key })}`)).status, 405);
    const noName = await send({ chave: key, tipo: "manutencao" }, { name: null });
    assert.equal(noName.json.anexo.nome, "arquivo.pdf");
    assert.equal((await send({ chave: key, tipo: "manutencao" }, { name: "%E0%A4%A" })).json.anexo.nome, "arquivo.pdf");
  });

  it("o envio que cai no meio não vira anexo, e a falha sem código é «failed»", async () => {
    const key = `${CASA}|${app.put(CASA, MAINT)}`;
    mock.method(files, "adicionar", () => {
      throw new Error("o disco encheu");
    });
    const r = await send({ chave: key, tipo: "manutencao" });
    assert.deepEqual([r.status, r.json.code], [502, "failed"]);
    assert.ok(app.log.some((l) => l.includes("Anexos: o disco encheu")), "a falha do módulo vai para o registro");
    app.log.length = 0;
    await http("GET", "/api/anexos/0123456789abcdef/0123456789ab");
    assert.deepEqual(app.log.filter((l) => l.includes("Anexos:")), [], "o que não existe não é falha");
  });
});

describe("O item que acabou de ser criado", () => {
  /** O relógio das tentativas: não espera, e anota quanto esperaria. */
  const fast = () => {
    const waits = [];
    const real = globalThis.setTimeout;
    mock.method(globalThis, "setTimeout", (fn, ms, ...rest) => (ms % 300 === 0 && ms <= 1800 ? (waits.push(ms), real(fn, 0)) : real(fn, ms, ...rest)));
    return waits;
  };
  /** Uma troca só por teste: duas em cima uma da outra não voltam ao de verdade. */
  const bring = (events) => {
    if (!home.fetchRange.mock) mock.method(home, "fetchRange");
    home.fetchRange.mock.resetCalls();
    home.fetchRange.mock.mockImplementation(typeof events === "function" ? events : async () => events);
    return home.fetchRange;
  };
  const ev = (uid, more = {}) => ({ uid, summary: "Conta de luz", start: "2027-03-20", description: "#conta", ...more });

  it("é achado pelo calendário, o título e o começo, no dia ou no minuto", async () => {
    fast();
    bring([ev("outro-dia", { start: "2027-03-21" }), ev("outro-nome", { summary: "Conta de água" }), ev("", {}), ev("certo"), ev("depois")]);
    assert.equal(await findKey(CASA, "Conta de luz", "2027-03-20"), `${CASA}|certo`);
    bring([ev("certo", { start: "2027-03-20T10:00:00-03:00" })]);
    // a hora que veio sem o fuso, a mesma no de Londres e até quase um minuto depois
    for (const start of ["2027-03-20", "2027-03-20T13:00:00Z", "2027-03-20T10:00:59.999-03:00"]) assert.equal(await findKey(CASA, "Conta de luz", start), `${CASA}|certo`, start);
    await assert.rejects(findKey(CASA, "Conta de luz", "2027-03-20T10:01:00-03:00"), { code: "not_found" });
  });

  it("procura de 2 dias antes a 2 dias depois", async () => {
    const read = bring([ev("certo")]);
    await findKey(CASA, "Conta de luz", "2027-03-20");
    assert.deepEqual(args(read), [[CASA, "2027-03-18T15:00:00.000Z", "2027-03-22T15:00:00.000Z"]]); // do meio-dia de São Paulo
  });

  it("entre dois iguais, o que tem a mesma descrição; sem nenhum com ela, na última vez, o primeiro", async () => {
    const waits = fast();
    bring([ev("da-ana", { description: "#remedio\r\nQuem toma: Ana \n" }), ev("do-beto", { description: "#remedio\nQuem toma: Beto" })]);
    assert.equal(await findKey(CASA, "Conta de luz", "2027-03-20", "#remedio\nQuem toma: Beto"), `${CASA}|do-beto`);
    assert.equal(await findKey(CASA, "Conta de luz", "2027-03-20", "#remedio\nQuem toma: Ana"), `${CASA}|da-ana`);
    assert.deepEqual(waits, []);
    assert.equal(await findKey(CASA, "Conta de luz", "2027-03-20", "#remedio\nQuem toma: Davi"), `${CASA}|da-ana`);
    assert.deepEqual(waits, [300, 600, 900, 1200]);
    bring([ev("sem", { description: null })]);
    assert.equal(await findKey(CASA, "Conta de luz", "2027-03-20", ""), `${CASA}|sem`);
  });

  it("o calendário demora a mostrar: tenta cinco vezes, cada vez esperando mais", async () => {
    const waits = fast();
    let n = 0;
    bring(async () => {
      if (++n === 2) throw new Error("fora");
      return n === 3 ? [ev("certo")] : [];
    });
    assert.equal(await findKey(CASA, "Conta de luz", "2027-03-20"), `${CASA}|certo`);
    assert.deepEqual([n, waits.splice(0)], [3, [300, 600]]);
    const read = bring([]);
    await assert.rejects(findKey(CASA, "Conta de luz", "2027-03-20"), { code: "not_found", message: "Não achei o item no calendário: abra-o e anexe de novo." });
    assert.deepEqual([read.mock.callCount(), waits], [5, [300, 600, 900, 1200, 1500]]);
  });

  it("sem calendário, título ou começo, nem procura", async () => {
    const read = bring([ev("certo")]);
    for (const a of [["light.sala", "Conta de luz", "2027-03-20"], [CASA, "", "2027-03-20"], [CASA, "Conta de luz", ""], [CASA, "Conta de luz", null], [CASA, "Conta de luz", "amanhã"]]) await assert.rejects(findKey(...a), { code: "invalid_format", message: "Item inválido." });
    assert.equal(read.mock.callCount(), 0);
    assert.equal((await send({ cal: CASA, tipo: "conta" })).status, 400);
  });

  it("pela tela, o anexo escolhido antes do Salvar vai para ele", async () => {
    const uid = app.put(CASA, { summary: "Conta de luz", start: "2027-03-20", end: "2027-03-21", description: "#conta\nValor: 187,40" });
    assert.equal((await send({ cal: CASA, titulo: "Conta de luz", inicio: "2027-03-20", tipo: "conta", rotulo: "boleto" })).json.chave, `${CASA}|${uid}`);
  });
});

describe("A leitura pela IA e o Gemini Notebook", () => {
  const notebook = (o) => app.write({ "correria/notebook/estado.json": o });
  const attach = async (cal, event, tipo) => {
    const key = `${cal}|${app.put(cal, event)}`;
    const { json } = await send({ chave: key, tipo, titulo: event.summary });
    return { key, at: `/api/anexos/${json.anexo.hash}/${json.anexo.id}`, slug: `${json.anexo.hash}-${json.anexo.id}` };
  };

  it("a IA lê o arquivo e devolve sugestões; desligada, não lê", async () => {
    const { at } = await attach(CASA, MAINT, "manutencao");
    const read = mock.method(context.ai, "extract", async () => ({ item: { title: "Filtro" }, provider: "ai_task.casa" }));
    assert.deepEqual((await http("POST", `${at}/ler`)).json, { item: { title: "Filtro" }, tipo: "manutencao", provider: "ai_task.casa" });
    assert.deepEqual(args(read), [[{ images: [{ data: pdf().toString("base64"), mime: "application/pdf" }], tipo: "manutencao", kind: "anexo" }]]);
    read.mock.mockImplementation(async () => ({ item: null }));
    assert.deepEqual((await http("POST", `${at}/ler`)).json, { item: null, tipo: "manutencao", provider: null });
    store.setApp({ ai_off: true });
    assert.deepEqual([(await http("POST", `${at}/ler`)).status, read.mock.callCount()], [409, 2]);
    store.setApp({ ai_off: false });
    for (const method of ["GET", "DELETE"]) assert.equal((await http(method, `${at}/ler`)).status, 405);
    for (const [code, status] of [["no_ai", 409], ["no_vision", 409], ["gone", 409], ["unavailable", 409], ["no_media", 409], ["bad_kind", 400], ["outro", 502]]) {
      read.mock.mockImplementation(async () => Promise.reject(Object.assign(new Error("não deu"), { code })));
      assert.equal((await http("POST", `${at}/ler`)).status, status, code);
    }
  });

  it("a foto de um documento não vai para a IA nem para o Notebook", async () => {
    notebook({ conectado: true });
    const r = await send({ chave: "documento|dabc123", tipo: "documento" });
    const at = `/api/anexos/${r.json.anexo.hash}/${r.json.anexo.id}`;
    const read = mock.method(context.ai, "extract", async () => ({}));
    for (const action of ["ler", "notebook"]) assert.deepEqual([(await http("POST", `${at}/${action}`)).status, (await http("POST", `${at}/${action}`)).json.code], [403, "so_aqui"]);
    assert.equal(read.mock.callCount(), 0);
    assert.equal((await http("GET", at)).status, 200);
  });

  it("o Notebook: só ligado no CorrerIA, e a receita só quando a casa deixa", async () => {
    const bill = await attach(CASA, MAINT, "manutencao");
    assert.equal((await http("POST", `${bill.at}/notebook`)).json.code, "notebook_off");
    notebook({ conectado: true });
    for (const method of ["GET", "DELETE"]) assert.equal((await http(method, `${bill.at}/notebook`)).status, 405);
    const inbox = path.join(app.dirs.share, "cronologia", "notebook", "entrada");
    assert.ok(!fs.existsSync(path.join(inbox, `${bill.slug}.pdf`)));
    assert.deepEqual((await http("POST", `${bill.at}/notebook`)).json, { slug: bill.slug, notebook: { estado: "na_fila" } });
    assert.equal(JSON.parse(fs.readFileSync(path.join(inbox, `${bill.slug}.json`), "utf8")).titulo, "Trocar o filtro · nota.pdf");
    const recipe = await attach(MEDS, MED("Losartana", "08:00"), "remedio");
    const r = await http("POST", `${recipe.at}/notebook`);
    assert.equal(r.status, 403);
    assert.ok(!fs.existsSync(path.join(inbox, `${recipe.slug}.pdf`)));
    store.setApp({ notebook_receitas: true });
    assert.equal((await http("POST", `${recipe.at}/notebook`)).status, 200);
    store.setApp({ notebook_receitas: false });
  });

  it("a lista diz como está cada um no Notebook: na fila, ou o que o CorrerIA contou", async () => {
    const a = await attach(CASA, MAINT, "manutencao");
    const state = async () => (await http("GET", `/api/anexos?${query({ chave: a.key })}`)).json.anexos[0].notebook;
    notebook({ conectado: true, ultimo: {} });
    assert.equal(await state(), undefined);
    for (const [told, shown] of [
      [{ estado: "erro", em: "2027-03-09", motivo: "m".repeat(300) }, { estado: "erro", em: "2027-03-09", motivo: "m".repeat(200) }],
      [{ estado: "enviado" }, { estado: "enviado", em: "" }],
      [{}, { estado: "", em: "" }],
      ["enviado", undefined],
      [7, undefined],
    ]) {
      notebook({ conectado: true, ultimo: { [`cronologia/${a.slug}`]: told } });
      assert.deepEqual(await state(), shown, JSON.stringify(told));
    }
    await http("POST", `${a.at}/notebook`);
    assert.deepEqual(await state(), { estado: "na_fila" });
  });
});

describe("A faxina dos anexos", () => {
  it("diz o último dia e o nome de cada item, desde 190 dias atrás, e só confia no calendário lido inteiro", () => {
    const sweep = mock.method(files, "varrer", () => 0);
    const occ = (uid, start, kind, cal = CASA, summary = "Filtro") => ({ cal, k: { kind }, raw: { uid, summary, start } });
    mock.method(home, "occurrences", () => [
      occ("u1", "2027-03-01", "manutencao"),
      occ("u1", "2027-03-20T10:00:00", "manutencao"),
      occ("u1", "2027-03-10", "manutencao"),
      occ("", "2027-03-02", "conta", CASA, "Luz"),
      occ("u2", "2027-03-02", "remedio", MEDS, null),
      occ("u3", "2027-03-02", "rotina"),
    ]);
    const known = { [CASA]: [true, true], [MEDS]: [true, false], "calendar.outro": [false, true] };
    mock.method(home, "leu", (cal) => known[cal][0]);
    mock.method(home.longe, "sabe", (cal) => known[cal][1]);
    scanAttachments();
    const [{ vistas, lidos, desde }] = args(sweep)[0];
    assert.deepEqual(vistas, {
      [`${CASA}|u1`]: { dia: "2027-03-20", tipo: "manutencao", titulo: "Filtro" },
      [`${CASA}|Luz`]: { dia: "2027-03-02", tipo: "conta", titulo: "Luz" },
      [`${MEDS}|u2`]: { dia: "2027-03-02", tipo: "remedio", titulo: "" },
    });
    // 190 dias antes de 10 de março de 2027: 69 do ano, 31, 30, 31 de outubro a dezembro, e mais 29: o 1º de setembro
    assert.equal(desde, "2026-09-01");
    assert.deepEqual(Object.keys(known).map((cal) => !!lidos(cal)), [true, false, false]);
  });
});
