// O que cada opção das Configurações liga no servidor (services/context.js, wiring.js e house.js): sem dizer nada, cada uma como nasce. Casa inventada.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { open, openServer } from "./_server.mjs";
import { flushPromises } from "./_helpers.mjs";

const HOME = "todo.casa";
const s = await openServer();
const { context: c, store, house, wiring } = s;
const set = (prefs) => (store.data.prefs.app = { ...prefs });
const settle = async () => {
  for (let k = 0; k < 4; k++) await flushPromises();
};
beforeEach(() => {
  set({});
  store.data.rules = {};
});
/** O que a função diz sem a opção, com ela ligada e com ela desligada. */
const says = (fn, name) => [{}, { [name]: true }, { [name]: false }].map((prefs) => (set(prefs), fn()));

describe("as opções que nascem desligadas e as que nascem ligadas", () => {
  it("cômodos, equipamentos, bens, de quem é, tempo, dividir: só quando a pessoa liga", () => {
    for (const [name, fn] of Object.entries({ rooms_on: c.roomsOn, equips_on: c.equipsOn, bens_on: c.assetsOn, owners_on: c.ownersOn, tempo_on: c.isTimeOn, dividir_on: c.splitOnMark })) assert.deepEqual(says(fn, name), [false, true, false], name);
  });

  it("os itens do InventarIA nas tarefas, com os equipamentos ou com os bens; só com os bens, só eles", () => {
    const seen = [{}, { equips_on: true }, { bens_on: true }, { equips_on: true, bens_on: true }].map((prefs) => (set(prefs), [c.itemsOn(), wiring.inventaria.soBens()]));
    assert.deepEqual(seen, [[false, false], [true, false], [true, true], [true, false]]);
  });

  it("a repetição: sem dizer, com alguma tarefa que se repete", () => {
    assert.deepEqual(says(c.repeatOn, "repeat_on"), [false, true, false]);
    store.data.rules = { r1: { id: "r1", entity_id: HOME, uid: "a", summary: "Regar", days: 2 } };
    assert.deepEqual(says(c.repeatOn, "repeat_on"), [true, true, false]);
  });

  it("de quem é uma lista", () => {
    const owners = () => [{ owner: "Ana" }, {}, undefined].map(c.ownerOf);
    assert.deepEqual(says(owners, "owners_on"), [["", "", ""], ["Ana", "", ""], ["", "", ""]]);
  });

  it("o que as ferramentas do CorrerIA sabem de cada opção", () => {
    const on = (key) => () => wiring.tools.c.on()[key];
    const off = [true, false, true];
    assert.deepEqual([says(on("due"), "due_off"), says(on("notes"), "notes_off"), says(on("ext"), "ext_off"), says(on("ia"), "ai_off")], [off, off, off, off]);
  });

  it("os recursos que o CorrerIA lê, e a tela de onde ele abre a tarefa nova", () => {
    const written = (prefs) => {
      set({ correria_on: true, ...prefs });
      c.correria.publish();
      return JSON.parse(fs.readFileSync(path.join(s.dirs.share, "resolvia", "correria.json"), "utf8"));
    };
    const born = { prazos: true, pontos: false, responsaveis: false, externos: true, ia: true, anexos: true };
    const first = written({});
    assert.deepEqual([first.recursos, "tela" in first], [born, false]);
    assert.deepEqual(written({ due_off: true, points_on: true, owners_on: true, ext_off: true, ai_off: true }).recursos, { prazos: false, pontos: true, responsaveis: true, externos: false, ia: false, anexos: true });
    fs.writeFileSync(path.join(s.dirs.data, "tela.txt"), "/api/hassio_ingress/abc");
    assert.equal(written({}).tela, "/api/hassio_ingress/abc");
  });
});

describe("a IA e os sensores", () => {
  it("a IA escolhida para as fotos, e quem faz de fora só com os Serviços externos", () => {
    set({ ai_photos: "ai_task.fotos" });
    assert.equal(c.ai.selectedPhotos(), "ai_task.fotos");
    assert.deepEqual(says(() => c.ai.external(), "ext_off"), [true, false, true]);
  });

  it("o sensor da IA pede os sensores e a IA ligados", () => {
    const enabled = [{}, { sensors_on: true }, { sensors_on: true, ai_off: true }, { ai_off: false }].map((prefs) => (set(prefs), c.usage.enabled()));
    assert.deepEqual(enabled, [false, true, false, false]);
  });

  it("os das tarefas seguem o Controlar prazos e o De quem é", () => {
    const { taskSensors } = wiring;
    assert.deepEqual([says(() => taskSensors.enabled(), "sensors_on"), says(() => taskSensors.dueOn(), "due_off"), says(() => taskSensors.ownersOn(), "owners_on")], [[false, true, false], [true, false, true], [false, true, false]]);
  });
});

describe("o que vem de fora, só com o que usa ligado", () => {
  it("os feriados: com prazos, a repetição ligada e alguma tarefa só em dia útil", async (t) => {
    const asked = t.mock.method(c.holidaysApi, "atualizar", async () => {});
    const asks = async (prefs, ...rules) => {
      set(prefs);
      store.data.rules = Object.fromEntries(rules.map((uteis, k) => [`r${k}`, { id: `r${k}`, entity_id: HOME, days: 2, uteis }]));
      const before = asked.mock.callCount();
      await c.fetchHolidays();
      return asked.mock.callCount() - before;
    };
    assert.deepEqual([await asks({}), await asks({}, false), await asks({}, false, true), await asks({ due_off: true }, true), await asks({ repeat_on: false }, true)], [0, 0, 1, 0, 0]);
  });

  it("o endereço dos feriados é o da tabela", () => {
    const { BRASILAPI_URL: before } = process.env;
    delete process.env.BRASILAPI_URL;
    assert.match(String(c.holidaysApi.address()), /^https:\/\/brasilapi\.com\.br\//);
    process.env.BRASILAPI_URL = before;
  });

  it("as tabelas: com a IA, com os sensores ou com algo que as usa", async (t) => {
    const asked = t.mock.method(c.tables, "refresh", async () => {});
    const asks = async (prefs) => {
      set(prefs);
      const before = asked.mock.callCount();
      await c.refreshTables();
      return asked.mock.callCount() - before;
    };
    assert.deepEqual([await asks({ ai_off: true }), await asks({}), await asks({ ai_off: true, sensors_on: true }), await asks({ ai_off: true, consertos_on: true })], [0, 1, 1, 1]);
  });
});

describe("mudar uma opção", () => {
  const spies = (t) => {
    const calls = [];
    s.list(HOME, "Casa", 127, [open("a", "Varrer")]); // com alguma lista lida, o backup sozinho já pode sair
    const spy = (who, name, label) => t.mock.method(who, name, async () => void calls.push(label));
    spy(wiring.taskSensors, "publish", "sensores");
    spy(wiring.taskSensors, "remove", "sensores saem");
    spy(wiring.taskSensors, "schedule", "sensores daqui a pouco");
    spy(c.usage, "publish", "sensor da IA");
    spy(c.usage, "remove", "sensor da IA sai");
    spy(wiring.inventaria, "refresh", "InventarIA");
    t.mock.method(c.backups, "falta", () => (calls.push("backup"), false));
    return async (prefs) => {
      calls.length = 0;
      house.applyApp(prefs);
      await settle();
      return calls.splice(0).sort();
    };
  };

  it("os sensores entram e saem na hora, com o da IA", async (t) => {
    const after = spies(t);
    assert.deepEqual(await after({ sensors_on: true }), ["sensor da IA", "sensores"]);
    assert.deepEqual(await after({ ai_off: true }), ["sensor da IA sai"]);
    assert.deepEqual(await after({ sensors_on: false }), ["sensor da IA sai", "sensores saem"]);
    assert.deepEqual(await after({ due_off: true }), ["sensores daqui a pouco"]);
    assert.deepEqual(await after({ owners_on: true }), ["sensores daqui a pouco"]);
    assert.deepEqual(await after({ accent: "azul" }), []);
  });

  it("qualquer uma das três do InventarIA lê a casa de novo", async (t) => {
    const after = spies(t);
    for (const name of ["rooms_on", "equips_on", "bens_on"]) assert.deepEqual(await after({ [name]: true }), ["InventarIA"], name);
  });

  it("ligar o backup sozinho já olha se falta um; desligar, não", async (t) => {
    const after = spies(t);
    assert.deepEqual([await after({ backup_auto: false }), await after({ backup_auto: true })], [[], ["backup"]]);
  });

  it("os outros módulos ficam sabendo dos prazos e dos pontos na hora", async () => {
    s.list(HOME, "Casa", 127, [open("a", "Varrer")]);
    store.setPoints(HOME, "Varrer", 10);
    const told = () => [s.published().prazos, s.published().pontos];
    house.applyApp({ points_on: true });
    assert.deepEqual(told(), [true, { [HOME]: { varrer: 10 } }]);
    house.applyApp({ due_off: true });
    assert.deepEqual(told(), [false, { [HOME]: { varrer: 10 } }]);
  });
});

describe("quem concluiu, pelo CorrerIA", () => {
  it("o nome da pessoa no Home Assistant; sem conta ou sem dizer quem, o que o CorrerIA disse", async (t) => {
    const told = t.mock.method(c.historyLog, "quem", () => {});
    s.answers.get_states = [{ entity_id: "person.ana", state: "home", attributes: { user_id: "u-ana", friendly_name: "Ana" } }];
    s.snapshots.rememberPerson(s.answers.get_states[0]);
    for (const person of [{ id: "person.ana" }, { id: "person.visita" }, null]) await wiring.tools.c.quemFez(HOME, "a", "Ana do zap", person);
    assert.deepEqual(told.mock.calls.map((x) => x.arguments[2]), ["Ana", "Ana do zap", "Ana do zap"]);
  });

  it("o que os Apagados guardam de uma tarefa é o da lista e o do nome dela", () => {
    const item = (lista, summary) => ({ id: `${lista} ${summary}`, em: 1, lista, item: { summary }, tinha: {} });
    c.stored.itens = [item("todo.jardim", "Regar"), item(HOME, "Podar"), item(HOME, "Regar")];
    assert.equal(wiring.tools.c.guardado(HOME, "regar").id, `${HOME} Regar`);
    assert.equal(wiring.tools.c.guardado("todo.mercado", "Regar"), null);
  });
});
