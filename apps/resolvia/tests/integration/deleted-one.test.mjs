// O que o app guarda pelo nome da tarefa (pontos, cômodo, equipamento, quem faz, fotos) sai quando ela é apagada pelo app e não sobra outra com esse
// nome: a nova nascia com a foto e o «Loja X» da velha. Concluir e limpar os Concluídos não tiram nada, e a que se repete continua com o que é dela.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Stack, waitFor, items } from "./_harness.mjs";

const HOME = "todo.casa";
const svc = (service, service_data, entity_id = HOME) => ({ domain: "todo", service, service_data, target: { entity_id } });
const JPG = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(300, 9), Buffer.from([0xff, 0xd9])]);
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

/** O que o app guarda de uma tarefa (a chave é o nome dela, sem acento). */
async function kept(c, id, key) {
  const [pts, rooms, ext, photos] = await Promise.all([c.call("resolvia/points/get"), c.call("resolvia/rooms/get"), c.call("resolvia/external/get"), c.call("resolvia/photos/get")]);
  const src = (m) => ((m || {})[id] || {})[key];
  return { pontos: src(pts.points), comodo: src(rooms.map), equipamento: src(rooms.emap), quem: src(ext.ext), fotos: src(photos.photos) };
}
const NOTHING = { pontos: undefined, comodo: undefined, equipamento: undefined, quem: undefined, fotos: undefined };

describe("2.175.0: a tarefa apagada leva o que era dela", () => {
  let stack;
  let c;
  const photo = async (name = "") => (await (await fetch(`${stack.appUrl}/api/photo`, { method: "POST", body: JPG, headers: { "content-type": "image/jpeg", ...(name ? { "x-nome": encodeURIComponent(name) } : {}) } })).json()).file;
  const finds = async (summary, id = HOME) => (await items(c, id)).filter((i) => i.summary === summary);
  /** Uma tarefa nova com tudo o que o app guarda. */
  const newOne = async (summary, id = HOME) => {
    await c.call("call_service", svc("add_item", { item: summary }, id));
    const file = await photo("recibo.jpg");
    await c.call("resolvia/points/set", { entity_id: id, summary, points: 5 });
    await c.call("resolvia/rooms/set", { entity_id: id, summary, room: "sala" });
    await c.call("resolvia/equips/set", { entity_id: id, summary, equip: "tv_1" });
    await c.call("resolvia/external/set", { entity_id: id, summary, value: "Loja X" });
    await c.call("resolvia/photos/set", { entity_id: id, summary, photos: [file] });
    return { file, uid: (await finds(summary, id))[0].uid };
  };
  const EVERYTHING = (file) => ({ pontos: 5, comodo: "sala", equipamento: "tv_1", quem: "Loja X", fotos: [file] });

  before(async () => {
    stack = await new Stack().start();
    c = await stack.client({ "x-remote-user-id": "user-ana", "x-remote-user-display-name": "Ana Souza" });
    await c.call("resolvia/prefs/set_app", { prefs: { points_on: true, rooms_on: true, equips_on: true, correria_on: true } });
  });
  after(() => stack && stack.stop());

  it("apagada: nada dela fica para a próxima com o mesmo nome, e as telas abertas ficam sabendo", async () => {
    const { file, uid } = await newOne("Comprar presente");
    assert.deepEqual(await kept(c, HOME, "comprar presente"), EVERYTHING(file));
    const data = await c.subscribe("resolvia/data/subscribe");
    await c.call("call_service", svc("remove_item", { item: [uid] }));
    await waitFor(async () => (await kept(c, HOME, "comprar presente")).fotos === undefined, { what: "o que era dela sai" });
    assert.deepEqual(await kept(c, HOME, "comprar presente"), NOTHING);
    await waitFor(() => data.events.length > 0, { what: "as telas leem de novo" });
    await c.call("call_service", svc("add_item", { item: "Comprar presente" }));
    assert.deepEqual(await kept(c, HOME, "comprar presente"), NOTHING, "a nova nasce sem nada");
    // o arquivo fica para o Desfazer e para uma versão anterior (a limpeza do começo o leva depois), com o nome que tinha
    assert.ok(fs.existsSync(path.join(stack.dirs.data, "fotos", file)));
    const back = await c.call("resolvia/photos/set", { entity_id: HOME, summary: "Comprar presente", photos: [file] });
    assert.equal(back.info[file].nome, "recibo.jpg");
    await c.call("call_service", svc("remove_item", { item: [(await finds("Comprar presente"))[0].uid] }));
  });

  it("com outra de mesmo nome na lista, tudo fica com ela; a última leva", async () => {
    const { file, uid } = await newOne("Ligar para a mãe");
    await c.call("call_service", svc("add_item", { item: "Ligar para a Mãe" }));
    await c.call("call_service", svc("remove_item", { item: [uid] }));
    await waitFor(async () => (await finds("Ligar para a mãe")).length === 0, { what: "a primeira some" });
    await pause(200);
    assert.deepEqual(await kept(c, HOME, "ligar para a mae"), EVERYTHING(file));
    await c.call("call_service", svc("remove_item", { item: [(await finds("Ligar para a Mãe"))[0].uid] }));
    await waitFor(async () => (await kept(c, HOME, "ligar para a mae")).pontos === undefined, { what: "a última leva tudo" });
  });

  it("concluir e limpar os Concluídos não tiram nada: a que se escreve de novo toda semana continua valendo os pontos", async () => {
    const { file, uid } = await newOne("Lavar a louça");
    await c.call("call_service", svc("update_item", { item: uid, status: "completed" }));
    await c.call("call_service", svc("remove_completed_items", {}));
    await waitFor(async () => (await finds("Lavar a louça")).length === 0, { what: "a lista limpa" });
    await pause(200);
    assert.deepEqual(await kept(c, HOME, "lavar a louca"), EVERYTHING(file));
  });

  it("concluída e que se repete, apagada na tela: sai com a repetição", async () => {
    const { file, uid } = await newOne("Regar as plantas");
    await c.call("resolvia/recurring/set", { entity_id: HOME, uid, summary: "Regar as plantas", days: 3 });
    await c.call("call_service", svc("update_item", { item: uid, status: "completed" }));
    await stack.app.waitLine(/"Regar as plantas" concluído, volta em/);
    await c.call("call_service", svc("remove_item", { item: [uid] }));
    await waitFor(async () => (await finds("Regar as plantas")).length === 0, { what: "fora da lista" });
    await pause(200);
    assert.deepEqual(await kept(c, HOME, "regar as plantas"), EVERYTHING(file), "com a repetição, ela ainda volta");
    await c.call("resolvia/recurring/set", { entity_id: HOME, uid, summary: "Regar as plantas", days: null });
    await waitFor(async () => (await kept(c, HOME, "regar as plantas")).pontos === undefined, { what: "sem a repetição, sai tudo" });
  });

  it("a lista que não deixa apagar: nada sai, nem quando a tarefa some por outro caminho", async () => {
    const FIXED = "todo.sem_apagar";
    await stack.addList({ entity_id: FIXED, name: "Sem apagar", features: 5 });
    const { file, uid } = await newOne("Trocar a vela", FIXED);
    await assert.rejects(c.call("call_service", svc("remove_item", { item: [uid] }, FIXED)));
    await stack.addList({ entity_id: FIXED, name: "Sem apagar", features: 5, items: ["Outra"] }); // a tarefa some do lado de lá
    await waitFor(async () => (await finds("Outra", FIXED)).length === 1, { what: "a lista mudou" });
    await pause(200);
    assert.deepEqual(await kept(c, FIXED, "trocar a vela"), EVERYTHING(file));
  });

  it("a ferramenta do CorrerIA que apaga e a que move: a apagada não deixa nada, a movida leva tudo", async () => {
    const conn = () => JSON.parse(fs.readFileSync(path.join(stack.dirs.share, "resolvia", "correria.json"), "utf8"));
    await waitFor(() => conn().chave, { what: "correria.json" });
    const tool = async (name, arguments_) => {
      const res = await fetch(`${stack.appUrl}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${conn().chave}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: name, argumentos: arguments_, pessoa: { id: "person.ana", nome: "Ana" }, cliente: "Claude" }) });
      const body = await res.json();
      assert.equal(res.status, 200, JSON.stringify(body));
      return body.texto;
    };
    const SHOP = "todo.notas_da_assistente_to_do_list";
    const { file } = await newOne("Consertar a porta");
    await tool("editar_tarefa", { id: "Consertar a porta", lista: HOME, mover_para: SHOP });
    await pause(200);
    assert.deepEqual(await kept(c, SHOP, "consertar a porta"), EVERYTHING(file), "movida: vai tudo");
    assert.deepEqual(await kept(c, HOME, "consertar a porta"), NOTHING);
    assert.match(await tool("apagar_tarefa", { id: "Consertar a porta", lista: SHOP }), /^Apagada: /);
    await waitFor(async () => (await kept(c, SHOP, "consertar a porta")).fotos === undefined, { what: "apagada pela ferramenta" });
    assert.deepEqual(await kept(c, SHOP, "consertar a porta"), NOTHING);
  });

  it("levadas para o CronologIA (resolvia_esquecer): as fotos também saem", async () => {
    await newOne("Trocar o filtro");
    await stack.fire("resolvia_esquecer", { entity_id: HOME, tarefas: ["Trocar o filtro"], uids: [], origem: "CronologIA" });
    await waitFor(async () => (await kept(c, HOME, "trocar o filtro")).pontos === undefined, { what: "esquecida" });
    assert.deepEqual(await kept(c, HOME, "trocar o filtro"), NOTHING);
  });

  it("a foto da apagada espera 30 dias no disco, também a tirada há meses: uma versão anterior pode querer ela de volta", async () => {
    const { file, uid } = await newOne("Pagar o encanador");
    const full = path.join(stack.dirs.data, "fotos", file);
    const stale = new Date(Date.now() - 90 * 86400000);
    fs.utimesSync(full, stale, stale);
    await c.call("call_service", svc("remove_item", { item: [uid] }));
    await waitFor(async () => (await kept(c, HOME, "pagar o encanador")).fotos === undefined, { what: "a foto sai da tarefa" });
    await stack.restartApp();
    c = await stack.client({ "x-remote-user-id": "user-ana", "x-remote-user-display-name": "Ana Souza" });
    assert.ok(fs.existsSync(full), "o arquivo continua lá depois de reiniciar");
  });

  it("de volta depois de o app reiniciar, o anexo tem o nome e o dia que tinha", async () => {
    const { file, uid } = await newOne("Trocar o botijão");
    const was = (await c.call("resolvia/photos/get")).info[file];
    assert.equal(was.nome, "recibo.jpg");
    await c.call("call_service", svc("remove_item", { item: [uid] }));
    await waitFor(async () => (await kept(c, HOME, "trocar o botijao")).fotos === undefined, { what: "a foto sai da tarefa" });
    await stack.restartApp();
    c = await stack.client({ "x-remote-user-id": "user-ana", "x-remote-user-display-name": "Ana Souza" });
    const [x] = await c.call("resolvia/apagados/list");
    await c.call("call_service", svc("add_item", { item: x.item.summary }));
    await c.call("resolvia/photos/set", { entity_id: HOME, summary: x.item.summary, photos: x.tinha.photos });
    const now = (await c.call("resolvia/photos/get")).info[file];
    assert.deepEqual([now.nome, now.em], [was.nome, was.em]);
  });
});

describe("2.175.0: a que volta sozinha numa lista que não edita continua com o que é dela", () => {
  let stack;
  before(async () => {
    stack = await new Stack({ appEnv: { RESOLVIA_DAY_MS: "250" } }).start();
  });
  after(() => stack && stack.stop());

  it("a volta apaga a feita e cria outra com o mesmo nome: os pontos ficam", async () => {
    const ITEM_LIST = "todo.sem_editar";
    await stack.addList({ entity_id: ITEM_LIST, name: "Sem editar", features: 3, items: ["Dar o remédio"] });
    const c = await stack.client();
    await waitFor(async () => (await items(c, ITEM_LIST)).length === 1, { what: "a lista nova" });
    const [it0] = await items(c, ITEM_LIST);
    await c.call("resolvia/points/set", { entity_id: ITEM_LIST, summary: "Dar o remédio", points: 7 });
    await c.call("resolvia/recurring/set", { entity_id: ITEM_LIST, uid: it0.uid, summary: "Dar o remédio", days: 1 });
    await fetch(`${stack.haUrl}/dev/item`, { method: "POST", body: JSON.stringify({ entity_id: ITEM_LIST, uid: it0.uid, status: "completed" }) });
    await stack.app.waitLine(/De volta: "Dar o remédio"/);
    const [it1] = await waitFor(async () => { const x = await items(c, ITEM_LIST); return x.length === 1 && x[0].uid !== it0.uid && x; }, { what: "a nova" });
    assert.equal(it1.status, "needs_action");
    await pause(200);
    assert.equal((await c.call("resolvia/points/get")).points[ITEM_LIST]["dar o remedio"], 7);
  });
});
