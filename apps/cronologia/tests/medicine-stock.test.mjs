// «Quanto resta do remédio», no servidor: o que se grava, o Tomei que tira, o Desfazer e o Pular que devolvem, o nome que muda, a lista de compras
// do EconomIA (um de mentira) e a ferramenta do CorrerIA. A casa é inventada.
import { at, stashes, kept, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { itemList } from "../rootfs/app/ai/definitions.js";
import { Tools } from "../rootfs/app/ai/tools.js";
import { Shopping, DOES_NOT_SHARE, IS_VALID } from "../rootfs/app/integrations/shopping-list.js";
import { occurrenceKey } from "../rootfs/app/services/kinds.js";
import { medKey } from "../rootfs/app/ai/medicine-info.js";

const CAL = "calendar.casa";
const NOW = at(2026, 11, 2, 14, 0).getTime();
const CALCIUM = medKey("Cálcio", "Ana");
let dir;
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: NOW });
  dir = tmpDir("cronologia-estoque-");
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});

const p2 = (n) => String(n).padStart(2, "0");
/** As doses de um remédio, uma por dia desde hoje. */
const doses = (uid, h, n, { nome: name = "Cálcio", quem: who = "Ana", dose = "1 comprimido", desde: since = 0 } = {}) =>
  Array.from({ length: n }, (_, i) => {
    const d = at(2026, 11, 2 + since + i);
    const day = `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
    return { uid, summary: name, start: `${day}T${p2(h)}:00:00-03:00`, end: `${day}T${p2(h)}:15:00-03:00`, rrule: "FREQ=DAILY", recurrence_id: `${day.replace(/-/g, "")}T${p2(h)}0000`, description: `#remédio\n${dose ? `Dose: ${dose}\n` : ""}Quem toma: ${who}` };
  });
const keyOf = (raw) => occurrenceKey(CAL, raw);

function home(events) {
  const store = new Store(dir, makeLog());
  const ha = { ready: true, send: async () => null, subscribe: () => ({ unsubscribe() {} }), on: () => {} };
  const calStates = new Map([[CAL, { state: "off", attributes: { friendly_name: "Casa", supported_features: 7 } }]]);
  const home = new Home({ ha, store, log: makeLog(), rest: "http://ha/api", token: "", calState: () => calStates, gerencia: { state: { ligado: false } }, todos: null, onChange: () => {} });
  home.tracked.set(CAL, { sub: null, poll: null, events, day: "2026-11-02" });
  const rows = () => {
    home.rebuild();
    return home.index.estoque;
  };
  const f = new Tools({ store, home, gerencia: { state: { ligado: false, contas: [] } }, calStates: () => calStates, fetchEvents: async () => events, createEvent: async () => {}, updateEvent: async () => {}, deleteEvent: async () => {}, log: makeLog() });
  const asks = async (name, args = {}) => (await f.callFn(name, args, { pessoa: { id: "person.ana", nome: "Ana" }, cliente: "Claude" }, new Date())).texto;
  const refusal = (args, re) => assert.rejects(asks("remedio_em_casa", args), (err) => (assert.equal(err.status, 400, err.message), assert.match(err.message, re), true));
  return { store, home, linhas: rows, pede: asks, recusa: refusal };
}

describe("o que se grava", () => {
  it("grava, muda, tira, e o arquivo aberto de novo confere campo a campo", () => {
    const store = new Store(dir, makeLog());
    assert.equal(store.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: "30", sai: "2" }).tem, 30);
    assert.equal(store.setStock(medKey("Zinco"), { nome: "Zinco", tem: 0 }).tem, 0, "zero vale: acabou");
    assert.throws(() => store.setStock("sem barra", { nome: "A", tem: 1 }), /remédio inválido/);
    assert.throws(() => store.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: "muitos" }), /só o número/);
    store.flush();
    const j = kept(dir);
    j.estoque["a|b|c"] = { nome: "x", tem: 1 };
    j.estoque[medKey("Ferro")] = { nome: "Ferro", tem: "xx" };
    stashes(dir, "dados", j);
    const another = new Store(dir, makeLog());
    assert.deepEqual(Object.keys(another.allStock()).sort(), [CALCIUM, medKey("Zinco")].sort());
    assert.equal(another.setStock(CALCIUM, null), null);
    assert.equal(CALCIUM in another.allStock(), false);
    assert.equal(another.takeStock(CALCIUM, 1), null);
    assert.equal(another.sumStock(CALCIUM, 1), null);
  });
  it("no máximo 200: sai o que está há mais tempo sem mexer", () => {
    const store = new Store(dir, makeLog());
    for (let i = 0; i < 202; i++) {
      mock.timers.setTime(NOW + i * 1000);
      store.setStock(medKey(`Remédio ${i}`), { nome: `Remédio ${i}`, tem: 1 });
    }
    const names = Object.keys(store.allStock());
    assert.equal(names.length, 200);
    assert.ok(!names.includes(medKey("Remédio 1")) && names.includes(medKey("Remédio 2")) && names.includes(medKey("Remédio 201")));
  });
});

describe("o Tomei tira, o Desfazer e o Pular devolvem", () => {
  it("sem o número preenchido, nada aparece e nada muda", async () => {
    const evs = doses("manha", 8, 10);
    const { store, home: house, linhas: rows } = home(evs);
    assert.deepEqual(rows(), []);
    assert.equal(house.index.compras, false);
    await house.check(keyOf(evs[0]), true, "Ana", "remedio");
    assert.equal("tirou" in store.data.checks[keyOf(evs[0])], false);
    assert.deepEqual(store.allStock(), {});
  });
  it("os horários do mesmo remédio dividem a caixa; a dose marcada de novo não tira outra vez", async () => {
    const [morningTime, nightTime] = [doses("manha", 8, 30), doses("noite", 20, 30)];
    const { store, home: house, linhas: rows } = home([...morningTime, ...nightTime]);
    store.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: 10 });
    assert.deepEqual(rows().map((e) => [e.nome, e.quem, e.tem, e.dias, e.acaba, e.uns]), [["Cálcio", "Ana", 10, 5, true, "comprimidos"]]);
    const [k1, k2] = [keyOf(morningTime[0]), keyOf(nightTime[0])];
    await house.check(k1, true, "Ana", "remedio");
    assert.equal(rows()[0].tem, 9);
    assert.deepEqual(store.data.checks[k1].tirou, { chave: CALCIUM, n: 1 });
    await house.check(k1, true, "Beto", "remedio");
    assert.equal(rows()[0].tem, 9, "outra pessoa marcou a mesma dose");
    await house.check(k2, true, "Ana", "remedio");
    assert.equal(rows()[0].tem, 8);
    await house.check(k1, false, "Ana", "remedio");
    assert.equal(rows()[0].tem, 9, "o Desfazer devolve");
    // o Pular de uma tomada devolve; pular de novo, ou desfazer o Pular, não mexe
    await house.skip(k2, "Ana");
    assert.equal(rows()[0].tem, 10);
    await house.skip(k2, "Ana");
    await house.check(k2, false, "Ana", "remedio");
    assert.equal(rows()[0].tem, 10);
    // a pulada que a pessoa tomou depois tira
    await house.skip(k2, "Ana");
    await house.check(k2, true, "Ana", "remedio");
    assert.equal(rows()[0].tem, 9);
  });
  it("não passa de zero, e o Desfazer devolve só o que saiu; a que já estava tomada antes de contar não devolve nada", async () => {
    const evs = doses("manha", 8, 10, { dose: "2 comprimidos" });
    const { store, home: house, linhas: rows } = home(evs);
    const k = keyOf(evs[0]);
    await house.check(k, true, "Ana", "remedio");
    store.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: 1 });
    await house.check(k, false, "Ana", "remedio");
    assert.equal(rows()[0].tem, 1);
    await house.check(k, true, "Ana", "remedio");
    assert.deepEqual([rows()[0].tem, store.data.checks[k].tirou.n], [0, 1]);
    await house.check(k, false, "Ana", "remedio");
    assert.equal(rows()[0].tem, 1);
    // sem nada em casa, o Tomei não tira, e o Desfazer não inventa
    store.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: 0 });
    await house.check(k, true, "Ana", "remedio");
    await house.check(k, false, "Ana", "remedio");
    assert.equal(rows()[0].tem, 0);
  });
  it("a dose sem quantidade tira o que a pessoa escreveu; parar de contar com uma dose marcada não quebra o Desfazer", async () => {
    const evs = doses("manha", 8, 10, { dose: "50 mg" });
    const { store, home: house, linhas: rows } = home(evs);
    store.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: 10, sai: 2 });
    await house.check(keyOf(evs[0]), true, "Ana", "remedio");
    assert.deepEqual(rows().map((e) => [e.tem, e.sai, e.dias]), [[8, 2, 5]]);
    store.setStock(CALCIUM, null);
    await house.check(keyOf(evs[0]), false, "Ana", "remedio");
    assert.deepEqual(store.allStock(), {});
  });
});

describe("o remédio que muda de nome ou de pessoa", () => {
  const newItem = (summary, who) => ({ summary, description: `#remédio\nDose: 1 comprimido\nQuem toma: ${who}` });
  it("o que há em casa vai junto, e a dose já marcada devolve para o nome novo", async () => {
    const evs = doses("manha", 8, 10);
    const { store, home: house } = home(evs);
    store.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: 10 });
    const k = keyOf(evs[0]);
    await house.check(k, true, "Ana", "remedio");
    const to = medKey("Cálcio D", "Beto");
    house.medicineChanged(evs[0], newItem("Cálcio D", "Beto"), "manha");
    assert.deepEqual(Object.entries(store.allStock()).map(([c, e]) => [c, e.nome, e.quem, e.tem]), [[to, "Cálcio D", "Beto", 9]]);
    await house.check(k, false, "Ana", "remedio");
    assert.equal(store.allStock()[to].tem, 10);
  });
  it("fica com o de antes quando outro horário ainda tem esse nome; e nada muda no que não é remédio ou não é contado", () => {
    const evs = [...doses("manha", 8, 10), ...doses("noite", 20, 10)];
    const { store, home: house } = home(evs);
    house.medicineChanged(evs[0], newItem("Cálcio D", "Ana"), "manha");
    assert.deepEqual(store.allStock(), {});
    store.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: 10 });
    house.medicineChanged(evs[0], newItem("Cálcio D", "Ana"), "manha");
    house.medicineChanged(evs[0], newItem("CALCIO", "ana"), "manha");
    house.medicineChanged(evs[0], { summary: "Cálcio", description: "#rotina" }, "manha");
    house.medicineChanged(null, newItem("Cálcio D", "Ana"), "manha");
    assert.deepEqual(Object.keys(store.allStock()), [CALCIUM]);
    // o nome novo já tem a caixa dele: fica a dele
    const { store: s2 } = home([]);
    s2.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: 10 });
    s2.setStock(medKey("Cálcio D", "Ana"), { nome: "Cálcio D", quem: "Ana", tem: 3 });
    s2.changeStock(CALCIUM, medKey("Cálcio D", "Ana"), "Cálcio D", "Ana");
    assert.deepEqual(Object.values(s2.allStock()).map((e) => e.tem), [3]);
    s2.changeStock("nada|x", CALCIUM, "", "");
    assert.equal(Object.keys(s2.allStock()).length, 1);
  });
});

// ------------------------------------------------------------------ a lista de compras

/** Um EconomIA de mentira: a lista dele, os pedidos que chegaram e, se pedido, uma resposta errada. */
async function economia({ de: src = ["InventarIA", "CronologIA"], url = null } = {}) {
  const e = { na: new Set(), pedidos: [], erro: null };
  const srv = http.createServer((req, res) => {
    let body = "";
    req.on("data", (c) => (body += c));
    req.on("end", () => {
      const b = body ? JSON.parse(body) : null;
      e.pedidos.push([req.method, req.headers["x-app"], req.headers.authorization, decodeURIComponent(req.url), b]);
      const send = (st, o) => (res.writeHead(st, { "content-type": "application/json" }), res.end(typeof o === "string" ? o : JSON.stringify(o)));
      if (e.erro) return send(...e.erro);
      const name = b ? b.nome : new URL(req.url, "http://x").searchParams.get("nome");
      if (b && b.acao === "lista") e.na.add(name);
      if (b && b.acao === "tirar_lista") e.na.delete(name);
      return send(200, { versao: "1.151.0", nome: name, na_lista: e.na.has(name), ...(b ? { texto: b.acao === "lista" ? `${name} na lista Semanal.` : `${name} saiu da lista.` } : {}) });
    });
  });
  await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
  e.fecha = () => new Promise((ok) => (srv.closeAllConnections(), srv.close(ok)));
  fs.mkdirSync(path.join(dir, "economia"), { recursive: true });
  e.arquivo = (more = {}) => fs.writeFileSync(path.join(dir, "economia", "integracao.json"), JSON.stringify({ app: "economia", url: url || `http://127.0.0.1:${srv.address().port}/`, ip_url: `http://127.0.0.1:${srv.address().port}`, chave: "k".repeat(40), compras: "/api/integracao/compras", compras_de: src, ...more }));
  e.arquivo();
  return e;
}

describe("a lista de compras do EconomIA", () => {
  beforeEach(() => mock.timers.reset()); // o fetch espera de verdade
  it("só com o EconomIA que aceita pedidos daqui", async () => {
    const c = new Shopping({ shareDir: dir, log: makeLog() });
    assert.equal(c.info(), null, "sem o EconomIA");
    await assert.rejects(c.pedir("GET", "?nome=x"), { code: "economia_off", message: DOES_NOT_SHARE });
    const e = await economia();
    try {
      assert.ok(c.info());
      for (const more of [{ compras_de: ["InventarIA"] }, { compras_de: undefined }, { chave: "" }, { compras: "http://fora" }, { url: "", ip_url: "" }]) {
        e.arquivo(more);
        assert.equal(c.info(), null, JSON.stringify(more));
      }
    } finally {
      await e.fecha();
    }
  });
  it("1.232.4: o Desfazer do Tirar pede o item como era; o Desfazer do Pôr só tira", async () => {
    const e = await economia();
    const c = new Shopping({ shareDir: dir, log: makeLog() });
    try {
      await c.muda("Cálcio", false, true);
      await c.muda("Cálcio", true, true);
      assert.deepEqual(e.pedidos.map((p) => p[4]), [{ nome: "Cálcio", acao: "tirar_lista" }, { nome: "Cálcio", acao: "lista", desfazer: true }]);
    } finally {
      await e.fecha();
    }
  });
  it("põe, sabe que está, tira; vai só o nome do remédio, com o nome deste app", async () => {
    const e = await economia();
    let changed = 0;
    const c = new Shopping({ shareDir: dir, log: makeLog(), onChange: () => changed++ });
    try {
      assert.deepEqual(await c.muda("Cálcio", true), { na_lista: true, texto: "Cálcio na lista Semanal." });
      assert.equal(c.naLista("calcio"), true);
      assert.deepEqual(e.pedidos[0], ["POST", "CronologIA", `Bearer ${"k".repeat(40)}`, "/api/integracao/compras", { nome: "Cálcio", acao: "lista" }]);
      assert.deepEqual(await c.muda("Cálcio", false), { na_lista: false, texto: "Cálcio saiu da lista." });
      assert.deepEqual([c.naLista("Cálcio"), changed], [false, 2]);
    } finally {
      await e.fecha();
    }
  });
  it("olha: pergunta uma vez, de novo só depois de 10 minutos, e avisa quando muda por lá", async (t) => {
    const e = await economia();
    let changed = 0;
    const c = new Shopping({ shareDir: dir, log: makeLog(), onChange: () => changed++ });
    try {
      e.na.add("Zinco");
      await Promise.all([c.olha(["Cálcio", "Zinco", "Zinco"]), c.olha(["Cálcio"])]);
      assert.deepEqual([e.pedidos.length, c.naLista("Zinco"), c.naLista("Cálcio"), changed], [2, true, false, 1]);
      await c.olha(["Cálcio", "Zinco"]);
      assert.equal(e.pedidos.length, 2, "sabe há pouco");
      e.na.delete("Zinco"); // comprado por lá
      const now = Date.now();
      t.mock.method(Date, "now", () => now + IS_VALID + 1);
      await c.olha(["Zinco"]);
      assert.deepEqual([e.pedidos.length, c.naLista("Zinco"), changed], [3, false, 2]);
    } finally {
      await e.fecha();
    }
  });
  it("sem resposta: fica o que sabia, e o registro diz uma vez; o outro endereço é tentado", async (t) => {
    const e = await economia({ url: "http://127.0.0.1:9" });
    const log = makeLog();
    const c = new Shopping({ shareDir: dir, log });
    try {
      await c.muda("Cálcio", true);
      assert.equal(c.naLista("Cálcio"), true, "pelo ip_url");
      e.erro = [500, "quebrou"];
      const now = Date.now();
      let more = IS_VALID + 1;
      t.mock.method(Date, "now", () => now + more);
      await c.olha(["Cálcio"]);
      more += IS_VALID + 1;
      await c.olha(["Cálcio"]);
      assert.equal(c.naLista("Cálcio"), true);
      assert.deepEqual(log.lines.map(([n, m]) => [n, m]), [["warn", "EconomIA: O EconomIA não aceitou o pedido. Atualize o EconomIA."]]);
      e.erro = [400, { erro: "Mande nome." }];
      await assert.rejects(c.muda("x", true), { code: "economia_error", message: "Mande nome." });
      e.erro = [401, { erro: "não" }];
      await assert.rejects(c.muda("x", true), { code: "economia_off" });
    } finally {
      await e.fecha();
    }
    await assert.rejects(c.muda("Cálcio", true), { code: "economia_error", message: "O EconomIA não respondeu." });
  });
  it("no índice: o que está na lista de lá, para a tela", async () => {
    const e = await economia();
    e.na.add("Cálcio");
    const { store, home: house, linhas: rows } = home(doses("m", 8, 10));
    store.setStock(CALCIUM, { nome: "Cálcio", quem: "Ana", tem: 90 });
    house.compras = new Shopping({ shareDir: dir, log: makeLog(), onChange: () => house.rebuild() });
    try {
      rows();
      await house.compras.busy;
      assert.deepEqual([house.index.compras, house.index.estoque.map((x) => [x.nome, x.na_lista])], [true, [["Cálcio", true]]]);
    } finally {
      await e.fecha();
    }
  });
});

describe("a ferramenta remedio_em_casa", () => {
  it("está na lista, e grava", () => {
    const t = itemList().find((x) => x.nome === "remedio_em_casa");
    assert.equal(t.grava, true);
    assert.deepEqual(t.entrada.required, ["remedio"]);
  });
  it("diz, grava, soma, muda quanto sai e para de contar", async () => {
    const { store, pede: asks, recusa: refusal } = home([...doses("manha", 8, 30, { desde: 1 }), ...doses("fe", 9, 30, { nome: "Ferro", dose: "50 mg", desde: 1 })]);
    assert.equal(await asks("remedio_em_casa", { remedio: "calcio" }), "Cálcio (Ana): o CronologIA não conta quanto há em casa. Mande tem com o número.");
    await refusal({ remedio: "Cálcio", comprei: 30 }, /Mande tem com quantos há agora, já com a compra/);
    assert.equal(await asks("remedio_em_casa", { remedio: "Cálcio", tem: 4 }), "Gravado. Cálcio (Ana): 4 comprimidos, acaba em 5 dias.");
    assert.equal(await asks("remedio_em_casa", { remedio: "Cálcio", comprei: 30 }), "Somado. Cálcio (Ana): 34 comprimidos, dá para todas as doses.");
    assert.equal(await asks("remedio_em_casa", { remedio: "Ferro", tem: 6, sai: 2 }), "Gravado. Ferro (Ana): 6, acaba em 4 dias.");
    assert.equal(await asks("remedio_em_casa", { remedio: "Ferro", sai: 3 }), "Gravado. Ferro (Ana): 6, acaba em 3 dias.");
    assert.equal(store.allStock()[medKey("Ferro", "Ana")].sai, 3);
    await refusal({ remedio: "Cálcio", tem: -1 }, /de 0 a 99999/);
    await refusal({ remedio: "Cálcio", sai: 0 }, /mais que 0/);
    await refusal({ remedio: "Cálcio", comprei: 0 }, /mais que 0/);
    await refusal({ remedio: "Zinco" }, /Não achei o remédio Zinco/);
    await refusal({ remedio: " " }, /Falta o nome do remédio/);
    await refusal({ remedio: "Cálcio", na_lista: true }, /não está disponível/);
    assert.equal(await asks("remedio_em_casa", { remedio: "Cálcio", parar: true }), "Cálcio (Ana): o CronologIA não conta mais quanto resta.");
    assert.equal(CALCIUM in store.allStock(), false);
  });
  it("1.232.4: com o EconomIA fechado, diz o que gravou e o que não mudou (com o erro sozinho, a compra era somada de novo)", async () => {
    const { store, home: house, pede: asks } = home(doses("manha", 8, 30, { desde: 1 }));
    await asks("remedio_em_casa", { remedio: "Cálcio", tem: 3 });
    const silenced = () => Promise.reject(Object.assign(new Error("O EconomIA não respondeu."), { code: "economia_error" }));
    house.compras = { info: () => ({}), naLista: () => true, olha: async () => {}, muda: silenced };
    assert.match(await asks("remedio_em_casa", { remedio: "Cálcio", comprei: 30, na_lista: false }), /^Somado\. A lista de compras não mudou: O EconomIA não respondeu\. Cálcio \(Ana\): 33 comprimidos/);
    assert.equal(store.allStock()[CALCIUM].tem, 33);
    await assert.rejects(asks("remedio_em_casa", { remedio: "Cálcio", na_lista: false }), { code: "economia_error" }, "nothing recorded: the error alone, as before");
    house.compras = null;
    assert.match(await asks("remedio_em_casa", { remedio: "Cálcio", tem: 40, na_lista: true }), /^Gravado\. A lista de compras não mudou: A lista de compras do EconomIA não está disponível\. /);
  });
  it("o mesmo nome para duas pessoas pede quem toma; e o que resta sai no resumo, nos cadastros e no Agora do CorrerIA", async () => {
    const { store, home: house, pede: asks, recusa: refusal } = home([...doses("a", 20, 30), ...doses("b", 20, 30, { quem: "Beto" })]);
    await refusal({ remedio: "cálcio", tem: 3 }, /Mais de um remédio com esse nome: Cálcio \(Ana\), Cálcio \(Beto\)/);
    assert.equal(await asks("remedio_em_casa", { remedio: "Cálcio", quem: "beto", tem: 3 }), "Gravado. Cálcio (Beto): 3 comprimidos, acaba em 3 dias.");
    const summary = JSON.parse(await asks("resumo"));
    assert.deepEqual(summary.remedios_hoje.map((m) => [m.quem, m.em_casa]), [["Ana", undefined], ["Beto", "3 comprimidos, acaba em 3 dias"]]);
    const cad = JSON.parse(await asks("cadastros"));
    assert.deepEqual(cad.cadastrados.filter((c) => c.em_casa).map((c) => [c.nome, c.quem, c.em_casa]), [["Cálcio", "Beto", "3 comprimidos, acaba em 3 dias"]]);
    const rows = async () => JSON.parse(await asks("agora")).linhas.filter((l) => /acab/.test(l.detalhe || ""));
    assert.deepEqual(await rows(), [{ texto: "Cálcio", detalhe: "acaba em 3 dias · Beto", tom: "hoje", tipo: "remedio" }]);
    store.setStock(medKey("Cálcio", "Beto"), { nome: "Cálcio", quem: "Beto", tem: 0 });
    assert.deepEqual((await rows()).map((l) => [l.detalhe, l.tom]), [["acabou · Beto", "atrasado"]]);
    // na lista de compras: nada a fazer, sai do Agora de lá
    house.compras = { info: () => ({}), naLista: () => true, olha: async () => {}, muda: async (name, by) => ({ na_lista: by, texto: "" }) };
    assert.deepEqual(await rows(), []);
    assert.equal(await asks("remedio_em_casa", { remedio: "Cálcio", quem: "Beto", na_lista: true }), "Na lista de compras do EconomIA. Cálcio (Beto): 0 comprimidos, acabou, na lista de compras.");
    assert.match(await asks("remedio_em_casa", { remedio: "Cálcio", quem: "Beto", na_lista: false }), /^Tirado da lista de compras\. /);
  });
});
