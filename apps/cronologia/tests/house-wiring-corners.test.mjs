// As peças do servidor ligadas: o que cada opção deixa funcionar, o que a pessoa lê quando algo falha, quem está do outro lado e o que uma peça avisa à outra.
import { afterEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { liveApp } from "./live-app.mjs";

mock.timers.enable({ apis: ["Date"], now: Date.parse("2027-03-10T12:00:00-03:00") });
const app = await liveApp({ share: { "familia/memoria_ia.json": {} } });
const { home, store, context, wiring } = app;
const { say, ha } = context;
const coded = (message, code, more = {}) => Object.assign(new Error(message), code ? { code } : {}, more);
afterEach(() => mock.restoreAll());

describe("O que cada opção deixa funcionar", () => {
  it("as ligações com os outros módulos nascem desligadas, e só o «sim» liga", () => {
    for (const [option, on] of [["resolvia_on", context.resolviaOn], ["gerencia_on", context.gerenciaOn], ["correria_on", context.correriaOn], ["memoria_on", context.memoriaOn], ["odisseia_on", context.odisseiaOn], ["sono_on", () => wiring.nights.enabled()], ["football_on", () => wiring.football.settings().on]]) {
      for (const [v, expected] of [[undefined, false], [false, false], ["true", false], [true, true]]) {
        store.data.app[option] = v;
        assert.equal(on(), expected, `${option}: ${v}`);
      }
      delete store.data.app[option];
    }
  });

  it("os feriados nascem ligados; as vacinas, desligadas", () => {
    for (const [v, expected] of [[undefined, true], [true, true], [false, false]]) {
      store.data.app.feriados = v;
      assert.equal(context.holidaysOn(), expected);
    }
    for (const [v, expected] of [[undefined, false], [{ on: false }, false], [{ on: true }, true]]) {
      store.data.app.vacinas = v;
      assert.equal(context.vaccinesOn(), expected);
    }
    delete store.data.app.feriados;
    delete store.data.app.vacinas;
  });

  it("as tabelas da diarista aparecem só para quem usa o dia dela", () => {
    const phone = () => Object.values(context.tableTitles()).includes("Código de telefone de cada país");
    for (const [v, expected] of [[undefined, false], [{ on: false }, false], [{ on: true }, true]]) {
      store.data.app.diarista = v;
      assert.equal(phone(), expected);
    }
    delete store.data.app.diarista;
  });

  it("o sensor do Uso da IA precisa dos sensores e do Usar IA", () => {
    for (const [sensors_on, ai_off, expected] of [[true, false, true], [true, true, false], [false, false, false], [undefined, undefined, false]]) {
      Object.assign(store.data.app, { sensors_on, ai_off });
      assert.equal(context.usage.enabled(), expected);
    }
    for (const k of ["sensors_on", "ai_off"]) delete store.data.app[k];
  });

  it("a IA e a fala escolhidas pela pessoa; sem escolha, a do Home Assistant", () => {
    const picks = { ai_entity: () => context.ai.selected(), ai_photos: () => context.ai.selectedPhotos(), ai_search: () => context.ai.selectedSearch(), voice_engine: () => context.voice.pick() };
    for (const [option, read] of Object.entries(picks)) {
      delete store.data.app[option];
      assert.equal(read(), "", option);
      store.data.app[option] = "ai_task.casa";
      assert.equal(read(), "ai_task.casa", option);
      delete store.data.app[option];
    }
    store.data.app.football_team = { id: 7 };
    assert.deepEqual(wiring.football.settings().team, { id: 7 });
    delete store.data.app.football_team;
    assert.equal(wiring.football.settings().team, null);
  });
});

describe("Onde a casa guarda e pergunta", () => {
  it("as pastas, o endereço e a chave são os da instalação", () => {
    assert.deepEqual([context.DATA_DIR, context.SHARE_DIR, context.HA_REST, context.TOKEN, context.PORT, context.DEV], [app.dirs.data, app.dirs.share, "http://casa.test/api", "dev", 8099, false]);
    assert.equal(context.MEMORY_FILE, path.join(app.dirs.share, "familia", "memoria_ia.json"));
    assert.ok(fs.existsSync(path.join(app.dirs.data, "cronologia.db")) || store.banco);
  });

  it("quem abriu a tela é o do login; sem login, ninguém", () => {
    process.env.CRONOLOGIA_DEV_USER_ID = "u-inventado"; // só vale no computador de quem desenvolve
    assert.equal(context.accountOf({ "x-remote-user-id": "u-ana" }), "u-ana");
    assert.equal(context.accountOf({}), "");
    delete process.env.CRONOLOGIA_DEV_USER_ID;
  });

  it("os feriados são pedidos ao endereço da tabela, que muda sem versão nova", () => {
    assert.match(context.holidaysApi.address(), /^https:\/\/brasilapi\.com\.br/);
  });
});

describe("O que a pessoa lê quando falha", () => {
  const AWAY = "Sem conexão com o Home Assistant. Tente de novo.";
  const SLOW = "O Home Assistant não respondeu. Espere um pouco e tente de novo.";

  it("sem conexão é uma frase; a demora com a conexão de pé é outra", () => {
    for (const code of ["ha_fora", "disconnected"]) assert.equal(say(coded("x", code)), AWAY);
    assert.equal(say(coded(SLOW, "timeout")), SLOW);
    ha.ready = false;
    assert.equal(say(coded(SLOW, "timeout")), AWAY);
    assert.equal(say(coded("Escolha um dia.", "invalid_format")), "Escolha um dia.", "a frase do módulo não vira falta de conexão");
    ha.ready = true;
  });

  it("o erro do programa, em inglês, vira a frase de sempre e fica no registro; a frase do módulo passa", () => {
    app.log.length = 0;
    const text = say(new TypeError("Cannot read properties of undefined (reading 'x')"));
    assert.doesNotMatch(text, /Cannot read/);
    assert.ok(text.length > 10 && app.log.some((l) => l.includes("Cannot read properties")));
    assert.equal(say(coded("Escolha um dia.", "invalid_format")), "Escolha um dia.");
    assert.equal(say("texto solto"), "texto solto");
  });

  it("o que o Home Assistant recusou, em português; o que não se conhece, uma frase geral", () => {
    for (const [english, portuguese] of [
      ["Event not found", "Esse compromisso já não está no calendário. Feche e tente de novo."],
      ["Calendar entity not found: calendar.x", "O calendário não foi encontrado no Home Assistant. Recarregue e tente de novo."],
      ["Failed to validate: minimum event duration", "O fim precisa ser depois do começo. Acerte e tente de novo."],
      ["something else", "O Home Assistant recusou o pedido. Tente de novo."],
    ]) assert.equal(say(coded(english, "failed", { doHA: true })), portuguese);
  });
});

describe("Uma peça avisa a outra", () => {
  it("os feriados e as tabelas novas refazem o Agora; sem nada novo, não", async () => {
    const changed = mock.method(home, "changed", () => {});
    let found = [];
    const ask = mock.method(context.holidaysApi, "atualizar", async () => found);
    await wiring.fetchHolidays();
    assert.equal(changed.mock.callCount(), 0);
    found = [2027];
    await wiring.fetchHolidays();
    assert.equal(changed.mock.callCount(), 1);
    store.data.app.feriados = false;
    await wiring.fetchHolidays();
    assert.deepEqual([ask.mock.callCount(), changed.mock.callCount()], [2, 1], "desligado, nem pergunta");
    delete store.data.app.feriados;
    let tables = [];
    mock.method(context.tables, "refresh", async () => ({ changed: tables }));
    await wiring.refreshTables();
    assert.equal(changed.mock.callCount(), 1);
    tables = ["holidays"];
    await wiring.refreshTables();
    assert.equal(changed.mock.callCount(), 2);
  });

  it("os sensores do sono escolhidos ficam guardados, e quem tem a tela aberta recebe", () => {
    const before = home.onPrefs;
    for (const told of [null, mock.fn()]) {
      home.onPrefs = told;
      wiring.nights.guardar({ Ana: {} });
      if (told) assert.equal(told.mock.callCount(), 1);
    }
    home.onPrefs = before;
    assert.ok("sono_sensores" in store.data.app);
  });

  it("de que integração é cada calendário, para as férias; o que não está no registro, de nenhuma", async () => {
    app.answers["config/entity_registry/list_for_display"] = () => ({ entities: [{ ei: "calendar.casa", pl: "google" }, { ei: "calendar.remedios" }] });
    app.answers["config/device_registry/list"] = () => [];
    await app.call("cronologia/registry");
    const of = async (cal) => wiring.awayCal.platform(cal);
    assert.deepEqual([await of("calendar.casa"), await of("calendar.remedios"), await of("calendar.outro")], ["google", null, null]);
  });
});
