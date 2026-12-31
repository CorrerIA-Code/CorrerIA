// Lembrar alguém (shared/remind.js): o aviso no celular da pessoa, os botões dele e o limite de um por hora.
import "./_lit.mjs";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { describe, it } from "node:test";
import { Remember, ONE_HOUR, markOf } from "../rootfs/app/shared/remind.js";
import { makeLog as fakeLog, tmpDir } from "./helpers.mjs";

const BETO = { id: "person.beto", name: "Beto", user_id: "u-beto", phones: ["mobile_app_celular_do_beto", "mobile_app_tablet"] };
const GARBAGE = "todo.casa:u1";

function home({ dir = tmpDir("rv-lembrar-"), conclui: completes = null, url = () => "/app/x/lista/todo.casa" } = {}) {
  const wasDone = [];
  const s = { dir, foi: wasDone, t: new Date(2026, 11, 26, 10, 5).getTime(), itens: { [GARBAGE]: { nome: "Tirar o lixo", mais: "Vence hoje" } }, feitos: [], fora: new Set(), log: fakeLog() };
  s.ha = { ready: true, send: async (m) => { if (s.fora.has(m.service)) throw new Error("sem sinal"); wasDone.push(m); } };
  s.novo = () =>
    new Remember({
      app: "ResolvIA", ha: s.ha, dir, icone: "mdi:check", url, log: s.log, agora: () => s.t, acabou: "Já foi.",
      acha: (k) => (k in s.itens ? s.itens[k] : null),
      conclui: completes || (async (k, p) => { s.feitos.push([k, p.name]); s.itens[k] = null; }),
    });
  s.l = s.novo();
  s.botao = (which, k = GARBAGE) => s.l.chegou({ action: `RESOLVIA_LEMBRETE_${which}_${markOf(k)}` });
  return s;
}

describe("Lembrar alguém", () => {
  it("o aviso: quem lembrou, o item, o prazo e os dois botões, em cada celular da pessoa", async () => {
    const s = home();
    assert.deepEqual(await s.l.manda(GARBAGE, BETO, { de: "Ana" }), { nome: "Tirar o lixo", para: "Beto" });
    assert.deepEqual(s.foi.map((m) => [m.domain, m.service]), [["notify", "mobile_app_celular_do_beto"], ["notify", "mobile_app_tablet"]]);
    const { title, message, data } = s.foi[0].service_data;
    assert.equal(title, "ResolvIA · 🔔 Ana lembrou");
    assert.equal(message, "Tirar o lixo\nVence hoje");
    assert.deepEqual(data.actions, [
      { action: `RESOLVIA_LEMBRETE_FEITO_${markOf(GARBAGE)}`, title: "Concluir" },
      { action: `RESOLVIA_LEMBRETE_DEPOIS_${markOf(GARBAGE)}`, title: "Mais tarde (1 h)" },
    ]);
    assert.equal(data.url, "/app/x/lista/todo.casa");
    assert.equal(data.notification_icon, "mdi:check");
  });
  it("sem o nome de quem lembrou e fora do Home Assistant: o aviso sem link", async () => {
    const s = home({ url: undefined });
    s.itens[GARBAGE].mais = "";
    await s.l.manda(GARBAGE, BETO);
    assert.equal(s.foi[0].service_data.title, "ResolvIA · 🔔 Lembrete");
    assert.equal(s.foi[0].service_data.message, "Tirar o lixo");
    await s.l.manda("todo.casa:u2", BETO).then(() => assert.fail("era para recusar"), (e) => assert.equal(e.message, "Já foi."));
  });
  it("um por tarefa a cada hora, também com dois toques seguidos; outra tarefa vai na hora", async () => {
    const s = home();
    s.itens["todo.casa:u2"] = { nome: "Regar as plantas", mais: "" };
    const two = await Promise.allSettled([s.l.manda(GARBAGE, BETO, { de: "Ana" }), s.l.manda(GARBAGE, BETO, { de: "Ana" })]);
    assert.deepEqual(two.map((r) => r.status), ["fulfilled", "rejected"]);
    assert.equal(two[1].reason.message, "Beto recebeu este lembrete às 10:05. Outro, só depois das 11:05.");
    assert.equal(two[1].reason.code, "wait");
    await s.l.manda("todo.casa:u2", BETO, { de: "Ana" });
    s.t += ONE_HOUR;
    await s.l.manda(GARBAGE, BETO, { de: "Ana" });
    assert.equal(s.foi.length, 6);
  });
  it("sem celular, ou o Home Assistant não entregou: diz o que houve, e o lembrete não conta", async () => {
    const s = home();
    await assert.rejects(s.l.manda(GARBAGE, { ...BETO, name: "Carla", phones: [] }), { code: "no_phone", message: "Carla não tem celular ligado." });
    s.fora = new Set(BETO.phones);
    await assert.rejects(s.l.manda(GARBAGE, BETO), { code: "send_failed" });
    s.fora.clear();
    await s.l.manda(GARBAGE, BETO);
    s.t += ONE_HOUR;
    s.fora = new Set(BETO.phones);
    await assert.rejects(s.l.manda(GARBAGE, BETO), { code: "send_failed" });
    assert.equal(s.l.mapa[GARBAGE].em, s.t - ONE_HOUR, "o lembrete de antes continua valendo");
  });
  it("Concluir: por quem recebeu, e o aviso sai de todos os celulares dela", async () => {
    const s = home();
    await s.l.manda(GARBAGE, BETO, { de: "Ana" });
    s.foi.length = 0;
    assert.equal(await s.botao("FEITO"), true);
    assert.deepEqual(s.feitos, [[GARBAGE, "Beto"]]);
    assert.deepEqual(s.foi.map((m) => [m.service, m.service_data.message, m.service_data.data.tag]), BETO.phones.map((p) => [p, "clear_notification", `resolvia-lembrete-${markOf(GARBAGE)}`]));
    assert.equal(await s.botao("FEITO"), true, "tocado de novo, nada acontece");
    assert.equal(s.feitos.length, 1);
  });
  it("Concluir de um item já feito só tira o aviso; o que falhou avisa e continua pendente", async () => {
    const s = home();
    await s.l.manda(GARBAGE, BETO);
    s.itens[GARBAGE] = null;
    await s.botao("FEITO");
    assert.deepEqual([s.feitos, s.l.mapa], [[], {}]);
    const f = home({ conclui: async () => { throw new Error("lista fora"); } });
    await f.l.manda(GARBAGE, BETO);
    f.foi.length = 0;
    await f.botao("FEITO");
    assert.equal(f.foi[0].service_data.title, "ResolvIA · Não consegui concluir");
    assert.equal(f.foi[0].service_data.message, "Tirar o lixo continua pendente. Abra o ResolvIA para concluir.");
    assert.ok(f.l.mapa[GARBAGE]);
  });
  it("Mais tarde: volta em uma hora, uma vez, também com o app reaberto; feita a tarefa antes, não volta", async () => {
    const s = home();
    await s.l.manda(GARBAGE, BETO, { de: "Ana" });
    s.t += 10 * 60000;
    await s.botao("DEPOIS");
    s.foi.length = 0;
    s.l = s.novo();
    s.t += ONE_HOUR - 1000;
    await s.l.tick();
    assert.equal(s.foi.length, 0);
    s.t += 1000;
    await s.l.tick();
    await s.l.tick();
    assert.deepEqual(s.foi.map((m) => m.service_data.title), ["ResolvIA · 🔔 Ana lembrou", "ResolvIA · 🔔 Ana lembrou"]);
    await s.botao("DEPOIS");
    s.itens[GARBAGE] = null;
    s.foi.length = 0;
    await s.l.tick();
    assert.deepEqual(s.foi.map((m) => m.service_data.message), ["clear_notification", "clear_notification"]);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(s.dir, "lembretes.json"), "utf8")), {});
  });
  it("o Mais tarde que nenhum celular recebeu sai de novo, de minuto em minuto, por meia hora", async () => {
    const s = home();
    await s.l.manda(GARBAGE, BETO, { de: "Ana" });
    await s.botao("DEPOIS");
    s.foi.length = 0;
    s.fora = new Set(BETO.phones); // o Home Assistant reiniciando
    s.t += ONE_HOUR;
    await s.l.tick();
    s.t += 60000;
    s.fora = new Set([BETO.phones[1]]);
    s.l = s.novo();
    await s.l.tick();
    assert.deepEqual(s.foi.map((m) => m.service), [BETO.phones[0]], "um celular recebeu: foi");
    s.fora = new Set(BETO.phones);
    await s.botao("DEPOIS");
    s.t += ONE_HOUR;
    await s.l.tick();
    s.t += 30 * 60000;
    await s.l.tick();
    s.fora = new Set();
    s.t += 60000;
    await s.l.tick();
    assert.equal(s.foi.length, 1, "depois de meia hora, desiste");
  });
  it("a lista que não chegou espera; sem conexão, nada; um aviso de mais de 7 dias sai", async () => {
    const s = home();
    await s.l.manda(GARBAGE, BETO);
    s.itens[GARBAGE] = undefined;
    await s.l.tick();
    assert.ok(s.l.mapa[GARBAGE]);
    s.itens[GARBAGE] = null;
    s.ha.ready = false;
    await s.l.tick();
    assert.ok(s.l.mapa[GARBAGE]);
    s.ha.ready = true;
    s.itens[GARBAGE] = { nome: "Tirar o lixo", mais: "" };
    s.t += 8 * 24 * ONE_HOUR;
    await s.l.tick();
    assert.deepEqual(s.l.mapa, {});
  });
  it("o botão de outro app, um evento qualquer e um lembrete já esquecido", async () => {
    const s = home();
    assert.equal(await s.l.chegou({ action: `CRONOLOGIA_LEMBRETE_FEITO_${markOf(GARBAGE)}` }), false);
    assert.equal(await s.l.chegou(null), false);
    assert.equal(await s.botao("FEITO"), true);
    assert.deepEqual(s.feitos, []);
  });
  it("Começar do zero esquece; o arquivo cortado e o que não se grava não param o app", async () => {
    const s = home();
    await s.l.manda(GARBAGE, BETO);
    s.l.zerar();
    assert.deepEqual(s.novo().mapa, {});
    fs.writeFileSync(path.join(s.dir, "lembretes.json"), "{cortado");
    assert.deepEqual(s.novo().mapa, {});
    s.l.arquivo = path.join(s.dir, "nao", "existe.json");
    await s.l.manda(GARBAGE, BETO);
    assert.equal(s.foi.length, 4);
  });
});
