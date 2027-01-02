// As peças do servidor que só se viam com ele ligado (services/people.js, settings.js e wiring.js, routes/session.js), aqui sem abrir porta nenhuma: a
// casa numa pasta nova, o Home Assistant de mentira que responde quem são as pessoas, e telas que só guardam o que recebem. Uma casa inventada.
import { before, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { home } from "./fixtures/home.mjs";
import { flushPromises, tmpDir } from "./_helpers.mjs";

const DIR = tmpDir("memoria-pecas-");
const SHARE = path.join(DIR, "share", "memoria");
for (const k of ["SUPERVISOR_TOKEN", "HA_TOKEN", "MEMORIA_DEV_USER_ID"]) delete process.env[k];
Object.assign(process.env, { MEMORIA_DEV: "1", DATA_DIR: DIR, SHARE_DIR: SHARE, MEMORIA_LIVRE: "9000000000000", MEMORIA_URL_INTERNA: "http://memoria.exemplo:8099" });

const [IDEAS, GROCERY, LIST, VACATION] = ["ideias00001", "mercado0001", "pg000000001", "pg000000005"];
let pieces;
let asked = 0;
before(async () => {
  const load = (f) => import(`../rootfs/app/${f}.js`);
  const [context, wiring, people, settings, session] = [await load("services/context"), await load("services/wiring"), await load("services/people"), await load("services/settings"), await load("routes/session")];
  pieces = { ...context, ...wiring, ...settings, ...session, people };
  const person = (id, name, user) => ({ entity_id: `person.${id}`, attributes: { friendly_name: name, user_id: user } });
  context.ha.sendNow = async () => (asked++, [person("beto", "Beto", "u-beto"), person("ana", "Ana", "u-ana"), { entity_id: "light.sala", attributes: {} }]);
  context.ha.ready = true;
  context.sensor.changed = () => {};
});
beforeEach(() => pieces && pieces.store.replaceAll(home(Date.now()), "teste"));

/** Uma tela aberta por este login: asks(tipo, resto) devolve a resposta; asks.news são os avisos que chegaram. */
async function screen(user) {
  const listeners = {};
  const got = [];
  const ws = { on: (kind, fn) => void (listeners[kind] = fn), send: (text) => void got.push(JSON.parse(text)) };
  const session = new pieces.Session(ws, user ? { "x-remote-user-id": user, "x-remote-user-name": user } : {});
  let n = 0;
  const asks = async (kind, rest = {}) => {
    const id = ++n;
    await session.onMessage(JSON.stringify({ id, type: kind.includes("_") ? kind : `memoria/${kind}`, ...rest }));
    const answer = got.find((m) => m.id === id && m.type === "result");
    return answer.success ? answer.result : answer.error;
  };
  asks.id = () => n;
  asks.news = (kind) => got.filter((m) => m.type === "event" && m.event.kind === kind).map((m) => m.event);
  await asks("subscribe");
  return asks;
}

describe("as pessoas da casa", () => {
  it("antes da primeira leitura, quem escreve é o nome do login", () => {
    assert.equal(pieces.people.whoWrites({ id: "u-ana", name: "ana.login" }), "ana.login");
    assert.equal(pieces.people.whoWrites({ id: "", name: "" }), "");
  });

  it("a lista vale por um minuto; depois, ou com a tela pedindo de novo, o Home Assistant é perguntado outra vez", async () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 11, 20, 10).getTime() });
    try {
      const count = async (fresh) => {
        const was = asked;
        assert.deepEqual((await pieces.people.peopleSafe(fresh)).map((p) => p.name), ["Ana", "Beto"]);
        return asked - was;
      };
      assert.equal(await count(), 1, "a primeira vez");
      mock.timers.tick(59000);
      assert.equal(await count(), 0, "59 segundos depois");
      assert.equal(await count(true), 1, "pedida de novo");
      mock.timers.tick(61000);
      assert.equal(await count(), 1, "mais de um minuto depois");
      mock.timers.tick(61000);
      pieces.ha.ready = false;
      assert.equal(await count(), 0, "sem o Home Assistant, a última lista");
    } finally {
      pieces.ha.ready = true;
      mock.timers.reset();
    }
  });

  it("cada login é a pessoa dele; um login que não é de ninguém da casa fica com o próprio nome", async () => {
    await pieces.people.peopleSafe(true);
    const who = async (id, name) => [(await pieces.people.peopleFor({ id, name })).person, pieces.people.whoWrites({ id, name })];
    assert.deepEqual(await who("u-ana", "ana.login"), ["Ana", "Ana"]);
    assert.deepEqual(await who("u-beto", "beto.login"), ["Beto", "Beto"]);
    assert.deepEqual(await who("u-tablet", "Tablet da sala"), ["", "Tablet da sala"]);
    assert.deepEqual(await who("", ""), ["", ""]);
  });

  it("o caminho para outro app só vai para quem abre esse app", () => {
    fs.mkdirSync(path.join(DIR, "share", "cronologia"), { recursive: true });
    fs.writeFileSync(path.join(DIR, "share", "cronologia", "acesso.json"), JSON.stringify({ todos: false, quem: [] }));
    const notice = { kind: "gravacoes", janelas: { cronologia: "/api/hassio_ingress/abc", resolvia: "/api/hassio_ingress/def" } };
    assert.deepEqual(pieces.people.ofPerson(notice, "u-beto").janelas, { cronologia: "", resolvia: "/api/hassio_ingress/def" });
    assert.deepEqual(pieces.people.ofPerson({ kind: "page" }, "u-beto"), { kind: "page" });
  });
});

describe("as opções", () => {
  it("mudar só os períodos do dia não mexe no resto nem falha", () => {
    const was = structuredClone(pieces.store.data.app);
    const r = pieces.applySettings({ periods: { manha: "06:00" } });
    assert.deepEqual([r.periods, r.app], [{ manha: "06:00", tarde: "12:00", noite: "18:00" }, was]);
  });

  it("as fotos são olhadas quando se liga o Procurar nas fotos ou muda a IA, e não numa opção qualquer", () => {
    const calls = [];
    const was = pieces.lookAt.logo;
    pieces.lookAt.logo = (ms) => calls.push(ms);
    const looked = (app) => {
      calls.length = 0;
      pieces.applySettings({ app });
      return calls.length;
    };
    try {
      assert.equal(looked({ ai_off: true }), 0, "com o Procurar nas fotos desligado, a IA não olha nenhuma");
      assert.equal(looked({ ai_off: false }), 0);
      assert.equal(looked({ fotos_ia: true }), 1);
      assert.equal(looked({ hand: false }), 0);
      for (const app of [{ ai_off: false }, { ai_entity: "correria.gemini" }, { ai_photos: "correria.gemini" }]) assert.equal(looked(app), 1, JSON.stringify(app));
      calls.length = 0;
      pieces.applySettings({ periods: { manha: "05:00" } });
      assert.equal(calls.length, 0, "só os períodos");
    } finally {
      pieces.lookAt.logo = was;
      pieces.applySettings({ app: { fotos_ia: false, ai_entity: "", ai_photos: "" } });
    }
  });

  it("as fotos só vão para a IA com o Procurar nas fotos e o Usar IA ligados", () => {
    const { store, lookAt } = pieces;
    for (const [app, yes] of [[{}, false], [{ ai_off: true }, false], [{ fotos_ia: 1700000000000, ai_off: true }, false], [{ fotos_ia: 1700000000000 }, true]]) {
      store.data.app = app;
      assert.deepEqual(lookAt.chave(), yes ? { desde: 1700000000000, ate: undefined } : null, JSON.stringify(app));
    }
  });

  it("a gravação para sozinha em 2 horas, ou nas que a casa escolheu", () => {
    const { store, recordings } = pieces;
    assert.equal(recordings.segundos(), 2 * 3600);
    store.saveSettings({ app: { gravar_horas: 5 } });
    assert.equal(recordings.segundos(), 5 * 3600);
  });

  it("o CorrerIA recebe o arquivo com o endereço desta casa só com a opção ligada, e de novo quando as categorias mudam", () => {
    const file = path.join(SHARE, "correria.json");
    const read = () => JSON.parse(fs.readFileSync(file, "utf8"));
    let times = 0;
    const was = pieces.correria.publish;
    pieces.correria.publish = function () {
      times++;
      return was.call(this);
    };
    try {
      pieces.applySettings({ app: { cats_off: true } });
      assert.deepEqual([times, fs.existsSync(file)], [0, false], "desligado, nada é escrito");
      pieces.applySettings({ app: { correria: true } });
      assert.equal(times, 1);
      assert.deepEqual([read().url, read().novos.map((x) => x.tipo)], ["http://memoria.exemplo:8099", ["folha", "bloco"]]);
      pieces.applySettings({ app: { hand: true } });
      assert.equal(times, 1, "a letra de mão não muda nada no arquivo");
      pieces.applySettings({ app: { cats_off: false } });
      assert.deepEqual([times, read().novos.map((x) => x.tipo)], [2, ["folha", "bloco", "categoria"]]);
    } finally {
      pieces.applySettings({ app: { correria: false } });
      pieces.correria.publish = was;
    }
    assert.equal(fs.existsSync(file), false);
  });

  it("o backup sozinho: a casa de exemplo, sem ninguém ter mexido, e a vazia não viram backup; a que tem folhas, sim", async () => {
    const { store, autoBackup, backups } = pieces;
    const zips = () => backups.list().backups.length;
    const now = Date.now();
    const sample = { id: "diario00001", name: "Diário", created: now, updated: now };
    for (const data of [{ blocks: [], pages: [] }, { blocks: [sample], pages: [{ id: "folha000001", block: sample.id, text: "Bem-vindo", created: now, updated: now }] }]) {
      store.replaceAll(data, "teste");
      await autoBackup();
      assert.equal(zips(), 0);
    }
    store.replaceAll(home(now), "teste");
    await autoBackup();
    assert.equal(zips(), 1);
  });
});

describe("a tela de cada um", () => {
  it("o bloco Só eu vejo é sempre de quem ligou, também ao mudar outra coisa nele", async () => {
    await pieces.people.peopleSafe(true);
    const ana = await screen("u-ana");
    assert.equal((await ana("block/save", { block: { id: IDEAS, so: true, owner: "Beto" } })).owner, "Ana");
    const renamed = await ana("block/save", { block: { id: IDEAS, name: "Diário", owner: "Beto" } });
    assert.deepEqual([renamed.name, renamed.so, renamed.owner], ["Diário", "u-ana", "Ana"]);
    const everyones = await ana("block/save", { block: { id: GROCERY, name: "Feira", owner: "Beto" } });
    assert.deepEqual([everyones.so, everyones.owner], [undefined, "Beto"], "o de todos fica de quem a pessoa disse");
  });

  it("um pedido de gravar sem o bloco é recusado com o recado, e a casa fica como estava", async () => {
    const ana = await screen("u-ana");
    const was = structuredClone(pieces.store.data.blocks);
    for (const block of [undefined, null, "texto"]) assert.deepEqual(await ana("block/save", { block }), { code: "invalid_format", message: "bloco inválido" });
    assert.deepEqual(pieces.store.data.blocks, was);
  });

  it("a folha com o Wi-Fi da visita que sai do bloco fechado leva o Wi-Fi para as outras telas; mudar só o texto, não", async () => {
    const { store } = pieces;
    store.saveBlock({ id: IDEAS, so: "u-ana" });
    store.saveWifi(VACATION, { rede: "Visitas", senha: "praia-2027" });
    const [ana, beto] = [await screen("u-ana"), await screen("u-beto")];
    await ana("page/save", { page: { id: VACATION, text: "Serra em julho" } });
    await ana("page/save", { page: { id: LIST, block: "reforma0001" } });
    assert.deepEqual([ana.news("wifi"), beto.news("wifi")], [[], []], "sem mudar de bloco, ou sem Wi-Fi na folha, nenhum aviso do Wi-Fi");
    await ana("page/save", { page: { id: VACATION, block: GROCERY } });
    for (const t of [ana, beto]) assert.deepEqual(t.news("wifi"), [{ kind: "wifi", id: VACATION, wifi: { rede: "Visitas", senha: "praia-2027" } }]);
  });

  it("deixar de acompanhar vale só para aquela tela: as outras continuam recebendo o que muda", async () => {
    const [ana, beto] = [await screen("u-ana"), await screen("u-beto")];
    await ana("unsubscribe_events", { subscription: 99 }); // um que ela não tem
    await ana("page/save", { page: { id: LIST, text: "Pão" } });
    assert.deepEqual([ana.news("page").length, beto.news("page").length], [1, 1]);
    await ana("unsubscribe_events", { subscription: 1 });
    await beto("page/save", { page: { id: LIST, text: "Pão e leite" } });
    await flushPromises();
    assert.deepEqual([ana.news("page").length, beto.news("page").length], [1, 2]);
  });
});
