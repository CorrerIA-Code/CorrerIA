// Os limites da tela aberta e das opções: o que cada opção gravada põe a andar (e o que ela não pode pôr), quando o backup sai sozinho, o nome do dono no
// Só eu vejo, o Wi-Fi da folha que muda de bloco e o parar de acompanhar. O servidor não sobe: as peças abrem aqui, numa pasta vazia, com a Ana e o Beto.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { tmpDir } from "./_helpers.mjs";

const HOME = tmpDir();
Object.assign(process.env, { DATA_DIR: path.join(HOME, "data"), SHARE_DIR: path.join(HOME, "share", "memoria"), MEMORIA_DEV: "1" });
for (const d of [process.env.DATA_DIR, process.env.SHARE_DIR]) fs.mkdirSync(d, { recursive: true });
const { store, ha, voice, usage, sensor, backups, watchers } = await import("../rootfs/app/services/context.js");
const { lookAt, correria } = await import("../rootfs/app/services/wiring.js");
const { applySettings, autoBackup } = await import("../rootfs/app/services/settings.js");
const { Session } = await import("../rootfs/app/routes/session.js");

const person = (id, name, login) => ({ entity_id: `person.${id}`, attributes: { friendly_name: name, user_id: login } });
ha.sendNow = async () => [person("ana", "Ana Lume", "login-ana"), person("beto", "Beto Lume", "login-beto")];

/** O que as opções puseram a andar, na ordem: «voz», «backup», «fotos»… */
let started = [];
const spy = (target, name, label) => (target[name] = (...args) => (started.push(label(...args)), Promise.resolve()));
spy(voice, "forget", () => "voz");
spy(backups, "falta", () => "backup");
spy(lookAt, "logo", () => "fotos");
spy(usage, "publish", () => "uso");
spy(usage, "remove", () => "sem uso");
spy(sensor, "publish", () => "agora");
spy(sensor, "remove", () => "sem agora");
spy(correria, "publish", () => "correria");
const changed = (app) => {
  started = [];
  applySettings({ app });
  return started;
};

describe("o que cada opção põe a andar", () => {
  beforeEach(() => {
    store.data.app = {};
    store.saveBlock({ name: "Casa", color: "azul" }); // uma casa em que alguém mexeu
    backups.falta = () => (started.push("backup"), false);
  });

  it("gravar só os períodos, ou uma opção sem nada a fazer, não põe nada a andar", () => {
    store.data.app = { fotos_ia: 1 };
    assert.deepEqual(changed(undefined), []);
    assert.deepEqual(changed({ hand: false }), []);
  });

  it("a voz e o backup, cada um com a sua opção", () => {
    assert.deepEqual(changed({ voice_engine: "" }), ["voz"]);
    assert.deepEqual(changed({ backup_auto: true }), ["backup"]);
  });

  it("qualquer uma das opções de foto com IA faz o app olhar as fotos", () => {
    for (const option of [{ ai_entity: "" }, { ai_photos: "" }, { ai_off: false }]) {
      store.data.app = { fotos_ia: 1 };
      assert.deepEqual(changed(option), ["fotos"], JSON.stringify(option));
    }
    store.data.app = {};
    assert.deepEqual(changed({ fotos_ia: true }), ["fotos"]);
  });

  it("com as fotos desligadas, nenhuma opção faz o app olhar as fotos", () => {
    for (const option of [{ ai_entity: "" }, { ai_photos: "" }, { ai_off: false }]) assert.deepEqual(changed(option), [], JSON.stringify(option));
  });

  it("os sensores entram e saem só quando a opção muda", () => {
    const on = usage.enabled;
    let counts = true;
    usage.enabled = () => counts && store.data.app.sensor !== false;
    try {
      assert.deepEqual(changed({ sensor: false }), ["sem uso", "sem agora"]);
      assert.deepEqual(changed({ sensor: false }), []);
      assert.deepEqual(changed({ sensor: true }), ["uso", "agora"]);
      counts = false;
      assert.deepEqual(changed({ sensor: false }), ["sem agora"]);
    } finally {
      usage.enabled = on;
    }
  });

  it("o CorrerIA recebe o cartão novo quando é ligado ou quando o que há aqui muda", () => {
    assert.deepEqual(changed({ correria: true }), ["correria"]);
    assert.deepEqual(changed({ hand: false }), []);
    assert.deepEqual(changed({ cats_off: true }), ["correria"]);
    assert.deepEqual(changed({ correria: false }), ["correria"]);
    assert.deepEqual(changed({ cats_off: false }), []);
  });
});

describe("o backup sozinho", () => {
  it("não sai da casa vazia, da que não abriu nem com ele desligado", async () => {
    const tried = async () => {
      started = [];
      await autoBackup();
      return started.length;
    };
    backups.falta = () => (started.push("backup"), false);
    const { blocks, pages } = store.data;
    try {
      Object.assign(store.data, { app: {}, blocks: [{ id: "b1", name: "Casa", created: 1, updated: 2 }], pages: [] });
      assert.equal(await tried(), 1);
      store.data.app = { backup_auto: false };
      assert.equal(await tried(), 0);
      Object.assign(store.data, { app: {}, blocks: [] });
      assert.equal(await tried(), 0);
      store.data.blocks = [{ id: "b1", name: "Casa", created: 1, updated: 2 }];
      Object.defineProperty(store.arquivo, "naoAbriu", { value: true, configurable: true, writable: true });
      assert.equal(await tried(), 0);
    } finally {
      store.arquivo.naoAbriu = false;
      Object.assign(store.data, { blocks, pages });
    }
  });
});

describe("a tela aberta", () => {
  /** Uma tela da Ana: ask(mensagem) devolve a resposta; events, o que ela recebeu sem pedir. */
  const screen = (login = "login-ana") => {
    const sent = [];
    const ws = { on() {}, send: (text) => sent.push(JSON.parse(text)) };
    const session = new Session(ws, login ? { "x-remote-user-id": login, "x-remote-user-name": "ana" } : {});
    return {
      session,
      events: () => sent.filter((m) => m.type === "event").map((m) => m.event),
      ask: async (msg) => (await session.onMessage(JSON.stringify(msg)), sent.find((m) => m.type === "result" && m.id === msg.id)),
    };
  };

  it("a tela sabe o login e a pessoa de quem abriu", async () => {
    const { result } = await screen().ask({ id: 1, type: "memoria/bootstrap" });
    assert.deepEqual([result.user.id, result.user.login, result.user.person], ["login-ana", true, "Ana Lume"]);
    const noLogin = (await screen("").ask({ id: 1, type: "memoria/bootstrap" })).result;
    assert.deepEqual([noLogin.user.id, noLogin.user.login], ["", false]);
  });

  it("o Só eu vejo leva o nome de quem ligou, e mudar outra coisa do bloco não o tira", async () => {
    const ana = screen();
    await ana.ask({ id: 1, type: "memoria/people" });
    assert.deepEqual(ana.session.mineOnly({ name: "Diário", so: true }, null), { name: "Diário", so: "login-ana", owner: "Ana Lume" });
    assert.deepEqual(ana.session.mineOnly({ color: "azul", owner: "Beto Lume" }, { so: "login-ana" }), { color: "azul", owner: "Ana Lume" });
    assert.deepEqual(ana.session.mineOnly({ so: false, owner: "Beto Lume" }, { so: "login-ana" }), { so: "", owner: "Beto Lume" });
    for (const nothing of [null, undefined, "bloco"]) assert.equal(ana.session.mineOnly(nothing, null), nothing);
  });

  it("o Wi-Fi vai às telas só quando a folha dele muda de bloco", async () => {
    const ana = screen();
    await ana.ask({ id: 5, type: "memoria/subscribe" });
    const [from, to] = ["Casa", "Visitas"].map((name) => store.saveBlock({ name, color: "azul" }).id);
    const wifi = { rede: "Casa", senha: "12345678" };
    const [withWifi, without] = ["Senha da rede", "Recado"].map((text) => store.savePage({ block: from, text }).id);
    store.data.wifi[withWifi] = wifi;
    const sentWifi = (id, change) => {
      const before = ana.events().length;
      ana.session.saveSheet(9, id, () => store.savePage({ id, ...change }));
      return ana.events().slice(before).filter((e) => e.kind === "wifi");
    };
    try {
      assert.deepEqual(sentWifi(withWifi, { text: "Senha da rede da casa" }), []);
      assert.deepEqual(sentWifi(without, { block: to }), []);
      assert.deepEqual(sentWifi(withWifi, { block: to }), [{ kind: "wifi", id: withWifi, wifi }]);
    } finally {
      ana.session.dispose();
    }
  });

  it("parar de acompanhar uma coisa não para as outras nem as das outras telas", async () => {
    const [ana, beto] = [screen(), screen("login-beto")];
    for (const id of [1, 2]) await ana.ask({ id, type: "memoria/subscribe" });
    await beto.ask({ id: 1, type: "memoria/subscribe" });
    await ana.ask({ id: 3, type: "unsubscribe_events", subscription: 1 });
    assert.deepEqual([...watchers].map((w) => [w.session.user.id, w.id]), [["login-ana", 2], ["login-beto", 1]]);
  });
});
