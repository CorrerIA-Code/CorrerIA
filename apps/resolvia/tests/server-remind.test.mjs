// O Lembrar alguém de ponta a ponta (routes/settings.js, services/alerts.js e o Concluir de ai/task-tools.js): a pessoa pede na tela, o aviso chega no celular
// de quem ela escolheu, e o Concluir dele volta. O relógio é de mentira: a última noite do ano. Casa inventada.
import { after, before, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { open, openServer } from "./_server.mjs";
import { local } from "./_helpers.mjs";

const HOME = "todo.casa";
mock.timers.enable({ apis: ["Date"], now: local(2026, 12, 31, 22, 0) }); // antes de abrir o servidor: as peças guardam o relógio que acham
after(() => mock.timers.reset());

const s = await openServer({ whole: true });
const person = (id, name) => ({ entity_id: `person.${id}`, state: "home", attributes: { friendly_name: name, user_id: `u-${id}`, device_trackers: [`device_tracker.celular_${id}`] } });
const pending = () => s.context.rawItems.get(HOME).filter((i) => i.status !== "completed").map((i) => i.uid);
const notices = () => s.sent.filter((m) => m.domain === "notify" && m.service_data.message !== "clear_notification").map((m) => [m.service, m.service_data.title, m.service_data.message]);
const points = () => s.sent.filter((m) => m.type === "fire_event" && m.event_type === "cronologia_pontos").map(({ event_data: d }) => [d.acao, d.quem, d.pontos, d.titulo]);

before(async () => {
  s.answers.get_states = [person("ana", "Ana"), person("beto", "Beto"), person("davi", "Davi")];
  s.answers.get_services = { notify: Object.fromEntries(["ana", "beto", "davi"].map((id) => [`mobile_app_celular_${id}`, {}])) };
  await s.lists.loadStates(); // as pessoas ficam conhecidas
  s.live();
});
beforeEach(() => {
  s.alerts.remember.zerar();
  s.list(HOME, "Casa", 127, [open("lixo", "Tirar o lixo"), open("filtro", "Trocar o filtro", { due: "2027-01-01" })]);
  s.sent.length = 0;
});

describe("o Lembrar alguém da tela", () => {
  const asks = async (who, data) => {
    const screen = await s.screen(who);
    try {
      return await screen.ask("resolvia/lembrar", { entity_id: HOME, ...data });
    } finally {
      screen.close();
    }
  };

  it("só quem foi escolhido recebe, com o nome de quem pediu na casa, e não o do login", async () => {
    assert.deepEqual(await asks({ id: "u-ana", name: "ana_login" }, { uid: "filtro", para: "person.beto" }), { nome: "Trocar o filtro", para: "Beto" });
    assert.deepEqual(notices(), [["mobile_app_celular_beto", "ResolvIA · 🔔 Ana lembrou", "Trocar o filtro\nVence amanhã"]]);
  });

  it("quem entrou com um login que não é de ninguém da casa assina com o nome dele", async () => {
    await asks({ id: "u-visita", name: "Aurora" }, { uid: "lixo", para: "person.davi" });
    assert.deepEqual(notices(), [["mobile_app_celular_davi", "ResolvIA · 🔔 Aurora lembrou", "Tirar o lixo"]]);
  });

  it("quem não está no Home Assistant, ou ninguém escolhido: a tela diz, e nenhum celular toca", async () => {
    for (const para of ["person.aurora", undefined]) await assert.rejects(asks({}, { uid: "lixo", para }), { code: "not_a_person", message: "Essa pessoa não está no Home Assistant." });
    assert.deepEqual(notices(), []);
  });

  it("o prazo dito como a pessoa fala, também na virada do ano", async () => {
    const dues = { ontem: "2026-12-30", hoje: "2026-12-31", amanha: "2027-01-01", depois: "2027-01-02", antes: "2026-12-29", hora: "2026-12-31T23:30:00" };
    s.list(HOME, "Casa", 127, Object.entries(dues).map(([uid, due]) => open(uid, "Dentista", { due })));
    for (const uid of Object.keys(dues)) await asks({}, { uid, para: "person.beto" });
    assert.deepEqual(notices().map((n) => n[2].split("\n")[1]), ["Venceu ontem", "Vence hoje", "Vence amanhã", "Vence 02/01", "Venceu 29/12", "Vence hoje às 23:30"]);
  });
});

describe("o Concluir do lembrete no celular", () => {
  /** A pessoa recebe o lembrete do filtro, que vale 10 pontos, e toca em Concluir. */
  const gets = async (id) => {
    await s.alerts.rememberFor(`${HOME}:filtro`, `person.${id}`, "Beto");
    const [{ service_data: d }] = s.sent.filter((m) => m.domain === "notify");
    const { action } = d.data.actions.find((a) => a.title === "Concluir");
    s.sent.length = 0;
    return () => Promise.all(s.fire("mobile_app_notification_action", { action }));
  };
  const whoDid = () => s.context.historyLog.feitas.filter((f) => f.u === "filtro").map((f) => f.q);

  before(() => {
    s.store.data.prefs.app.points_on = true;
    s.writeShare("cronologia/integracao.json", { app: "cronologia", gravado_em: new Date().toISOString(), placar: { ativo: true, participantes: ["Ana", "Beto"], usuarios: { "u-ana": "Ana", "u-beto": "Beto" } } });
    s.context.scoreboard.cache = null;
  });
  beforeEach(() => {
    s.context.historyLog.feitas.length = 0;
    s.store.setPoints(HOME, "Trocar o filtro", 10);
  });

  it("quem está no placar ganha os pontos", async () => {
    const tap = await gets("ana");
    await tap();
    assert.deepEqual([pending(), points(), whoDid(), notices()], [["lixo"], [["somar", "Ana", 10, "Trocar o filtro"]], ["Ana"], []]);
  });

  it("quem está fora do placar conclui do mesmo jeito, sem pontos para ninguém", async () => {
    const tap = await gets("davi");
    await tap();
    assert.deepEqual([pending(), points(), whoDid(), notices()], [["lixo"], [], ["Davi"], []]);
  });

  it("o Home Assistant falhou: a tarefa fica, a pessoa fica sabendo, e o segundo toque ainda dá os pontos", async (t) => {
    const works = s.answers.call_service;
    t.after(() => (s.answers.call_service = works));
    let fails = 1;
    s.answers.call_service = (m) => {
      if (m.service === "update_item" && fails-- > 0) throw new Error("sem resposta");
      return works(m);
    };
    const tap = await gets("ana");
    await tap();
    assert.deepEqual([pending(), points(), s.calls("update_item").length], [["lixo", "filtro"], [], 1], "não conclui por trás, sem os pontos dela");
    assert.deepEqual(notices(), [["mobile_app_celular_ana", "ResolvIA · Não consegui concluir", "Trocar o filtro continua pendente. Abra o ResolvIA para concluir."]]);
    await tap();
    assert.deepEqual([pending(), points()], [["lixo"], [["somar", "Ana", 10, "Trocar o filtro"]]]);
  });
});
