// O que a tela, o CorrerIA e o Relatório pedem ao servidor (routes/), no servidor inteiro: cada endereço com quem responde por ele, o que só aceita o que
// vale, e o que se guarda de quem pediu. Casa inventada.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { open, openServer } from "./_server.mjs";

const HOME = "todo.casa"; // aceita tudo
const GOOGLE = "todo.google"; // prazo, sem notas
const BOARD = "todo.quadro"; // notas, sem prazo
const s = await openServer({ whole: true });
const { buildReport } = await import("../rootfs/app/routes/report.js");
const { attachmentInfo } = await import("../rootfs/app/routes/photos.js");
const { context: c, store } = s;
const inventory = s.wiring.inventaria.state;

beforeEach(() => {
  store.data.prefs = { lists: {}, app: {} };
  Object.assign(store.data, { points: {}, rules: {}, dues: {}, notas: {}, rooms: {}, equips: {}, ext: {}, photos: {}, anexos: {} });
  c.stored.zerar();
  s.list(HOME, "Casa", 127, [open("h1", "Trocar o filtro", { due: "2026-01-05" }), open("h2", "Podar")]);
  s.list(GOOGLE, "Google", 1 | 2 | 4 | 16, []);
  s.list(BOARD, "Quadro", 1 | 2 | 4 | 64, []);
  s.sent.length = 0;
});

describe("os endereços", () => {
  it("cada um com quem responde por ele, e só do jeito certo", async () => {
    const page = async (where, options) => ((r) => [r.status, r.type.split(";")[0]])(await s.web(where, options));
    assert.deepEqual(await page("/relatorio"), [200, "text/html"]);
    assert.deepEqual(await page("/relatorio.pdf?lista=todo.casa"), [200, "application/pdf"]);
    for (const where of ["/api/import", "/api/extract", "/api/chat", "/nada.js"]) assert.equal((await page(where))[0], 404, where);
    assert.equal((await page("/relatorio", { method: "POST" }))[0], 404);
    assert.ok(!(await s.web("/")).body.includes("<title>Relatório"), "a tela é a tela");
  });

  it("a IA desligada responde que está desligada, na leitura e na conversa", async () => {
    store.data.prefs.app.ai_off = true;
    const asks = (where) => s.web(where, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text: "Comprar leite", messages: [] }) });
    for (const where of ["/api/extract", "/api/chat"]) assert.deepEqual(((r) => [r.status, r.body.code])(await asks(where)), [409, "ai_off"], where);
  });

  it("o tema do Relatório é o da tela; sem ele, o do aparelho", async () => {
    const theme = async (q) => (/<html lang="pt-BR"([^>]*)>/.exec((await s.web(`/relatorio?${q}`)).body) || [])[1].trim();
    assert.deepEqual([await theme("tema=escuro"), await theme("tema=claro"), await theme(""), await theme("tema=outro")], ['data-theme="dark"', 'data-theme="light"', "", ""]);
  });
});

describe("Importar", () => {
  it("o .zip que não é um .zip diz isso, pelo nome que o arquivo tinha", async () => {
    s.answers["config/auth/list"] = [{ id: "u-ana", is_owner: true, is_active: true, group_ids: ["system-admin"] }];
    const says = async (name) => (await s.web("/api/import", { method: "POST", headers: { "x-remote-user-id": "u-ana", ...(name ? { "x-file-name": encodeURIComponent(name) } : {}) }, body: "cortado" })).body;
    assert.deepEqual(await says("cópia de dezembro.zip"), { error: "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez.", code: "invalid_format" });
    for (const name of ["lista.json", ""]) assert.match((await says(name)).error, /^Este arquivo não é um backup do ResolvIA/, name);
  });
});

describe("os anexos", () => {
  const PDF = Buffer.from(`%PDF-1.4\n${"x".repeat(200)}`);
  it("o arquivo que chega diz o dia em que veio, e o que o navegador só confere não é baixado", async () => {
    const before = Date.now();
    const { status, body } = await s.web("/api/photo", { method: "POST", headers: { "x-nome": "boleto.pdf" }, body: PDF });
    assert.deepEqual([status, body.nome, body.tipo, body.tam, body.em >= before], [200, "boleto.pdf", "PDF", PDF.length, true]);
    fs.utimesSync(path.join(c.PHOTO_DIR, body.file), new Date(5000), new Date(5000));
    assert.equal(attachmentInfo(body.file).em, body.em, "o dia em que veio, e não o do disco");
    store.data.anexos = {};
    assert.equal(attachmentInfo(body.file).em, 5000, "sem o dia guardado, o do disco");
    const head = await s.web(`/api/photo/${body.file}`, { method: "HEAD" });
    assert.deepEqual([head.status, head.type, Number(head.headers["content-length"]), head.body], [200, "application/pdf", PDF.length, ""]);
  });

  it("o arquivo que não se guardou diz por quê, com o código que a tela lê", async (t) => {
    const big = await s.web("/api/photo", { method: "POST", headers: { "content-length": String(16 * 1024 * 1024) }, body: Buffer.alloc(16 * 1024 * 1024) });
    assert.deepEqual([big.status, big.body.code], [413, "too_big"]);
    t.mock.method(fs, "writeFileSync", () => {
      throw new Error("sem nome");
    });
    const failed = await s.web("/api/photo", { method: "POST", body: PDF });
    assert.deepEqual([failed.status, failed.body.code], [400, "failed"]);
  });
});

describe("o que o CorrerIA pede", () => {
  const ask = async (body, headers = {}) => s.web("/api/integracao/ferramentas", { method: "POST", headers: { authorization: `Bearer ${JSON.parse(fs.readFileSync(path.join(s.dirs.share, "resolvia", "correria.json"), "utf8")).chave}`, "x-app": "CorrerIA", ...headers }, body: JSON.stringify(body) });

  it("a ferramenta recebe a pessoa e os anexos só quando são o que dizem ser", async (t) => {
    s.house.applyApp({ correria_on: true });
    const got = [];
    t.mock.method(s.wiring.tools, "callFn", async (name, args, { pessoa, anexo, anexos }) => (got.push([pessoa, anexo, anexos]), "ok"));
    const ana = { id: "person.ana", nome: "Ana" };
    const photo = { nome: "foto.jpg", dados: "x" };
    await ask({ nome: "resumo", pessoa: ana, anexo: photo, anexos: [photo, null, "x", 5] });
    await ask({ nome: "resumo", pessoa: "Ana", anexo: "foto.jpg", anexos: "foto.jpg" });
    assert.deepEqual(got, [[ana, photo, [photo]], [null, null, null]]);
  });

  it("o último uso é o que alguém pediu, e não o Agora nem os gráficos que ele lê sozinho", async (t) => {
    s.house.applyApp({ correria_on: true });
    t.mock.method(s.wiring.tools, "callFn", async () => "ok");
    for (const name of ["resumo", "agora", "indicadores"]) assert.equal((await ask({ nome: name, cliente: "WhatsApp" })).status, 200);
    assert.deepEqual([c.correria.last.nome, c.correria.last.cliente], ["resumo", "WhatsApp"]);
  });
});

describe("o que a tela pede", () => {
  const service = (screen, name, service_data, more = {}) => screen.ask("call_service", { domain: "todo", service: name, service_data, target: { entity_id: HOME }, ...more });

  it("quem abriu e o fuso da casa", async () => {
    const ana = await s.screen({ name: "José" });
    const first = await ana.ask("resolvia/bootstrap");
    assert.deepEqual([first.user, first.time_zone], [{ id: "u-ana", name: "José" }, process.env.TZ]);
  });

  it("só os serviços das listas de tarefas", async () => {
    const ana = await s.screen();
    for (const wrong of [{ domain: "light" }, { service: "reload" }, { target: {} }, { target: { entity_id: [HOME, "light.sala"] } }]) await assert.rejects(service(ana, "add_item", { item: "Varrer" }, wrong), { code: "unauthorized" }, JSON.stringify(wrong));
    assert.deepEqual(s.sent, []);
  });

  it("quem conclui fica na conclusão: o nome no Home Assistant ou, sem ele, o da conta; só ao concluir", async (t) => {
    const told = t.mock.method(c.historyLog, "quem", () => {});
    s.snapshots.rememberPerson({ entity_id: "person.beto", attributes: { user_id: "u-beto", friendly_name: "Beto" } });
    const [beto, guest] = [await s.screen({ id: "u-beto", name: "beto123" }), await s.screen({ id: "u-visita", name: "Visita" })];
    await service(beto, "update_item", { item: "h1", status: "completed" });
    await service(guest, "update_item", { item: "h2", status: "completed" });
    await service(beto, "update_item", { item: "h1", status: "needs_action" });
    await service(beto, "update_item", { item: "h1", rename: "Trocar o filtro do ar" });
    await service(beto, "add_item", { item: "Lavar", status: "completed" });
    assert.deepEqual(told.mock.calls.map((x) => x.arguments), [[HOME, "h1", "Beto"], [HOME, "h2", "Visita"]]);
  });

  it("o Trazer de volta diz qual das apagadas volta", async () => {
    const ana = await s.screen();
    for (const due of ["2027-01-10", "2027-01-20"]) {
      s.show(HOME, [open("h1", "Ligar", { due })]);
      await service(ana, "remove_item", { item: ["h1"] });
      s.show(HOME, [open("h9", "Podar")]);
    }
    const old = c.stored.itens.find((x) => x.item.due === "2027-01-10");
    await service(ana, "add_item", { item: "Ligar", due_date: "2027-01-20" }, { volta: old.id });
    assert.deepEqual(c.stored.itens.map((x) => x.item.due), ["2027-01-20"], "a que a pessoa escolheu, mesmo com outra do mesmo prazo");
  });

  it("as tarefas da lista que não guarda o prazo, ou só não guarda as notas, chegam completas", async () => {
    const ana = await s.screen();
    store.setNote(GOOGLE, "Ração", "A do gato");
    store.setDue(BOARD, "Ração", "2027-01-20");
    for (const id of [GOOGLE, BOARD, HOME]) await ana.ask("todo/item/subscribe", { entity_id: id });
    ana.heard.length = 0;
    for (const id of [GOOGLE, BOARD, HOME]) s.show(id, [open("r1", "Ração")]);
    const last = (n) => ana.heard.filter((m) => m.event.items && m.id === n).at(-1).event.items.map((i) => [i.due, i.description]);
    assert.deepEqual([last(1), last(2), last(3)], [[[undefined, "A do gato"]], [["2027-01-20", undefined]], [[undefined, undefined]]]);
  });

  it("a repetição só em dia útil traz os feriados; as outras, não", async (t) => {
    const asked = t.mock.method(c.holidaysApi, "atualizar", async () => {});
    const ana = await s.screen();
    const repeat = (more) => ana.ask("resolvia/recurring/set", { entity_id: HOME, uid: "h1", summary: "Trocar o filtro", days: 2, ...more });
    await repeat({});
    assert.equal(asked.mock.callCount(), 0);
    await repeat({ uteis: true });
    assert.equal(asked.mock.callCount(), 1);
    await repeat({ uteis: undefined, days: 3 });
    assert.equal(asked.mock.callCount(), 1, "mudar os dias não pede de novo");
  });

  it("os pontos: a tarefa e a pessoa têm de existir", async (t) => {
    t.mock.method(c.scoreboard, "participant", (name) => (name === "Ana" ? "Ana" : null));
    const ana = await s.screen();
    for (const wrong of [{ entity_id: "light.sala", uid: "h1" }, { entity_id: HOME, uid: 5 }, { entity_id: HOME, uid: "" }]) await assert.rejects(ana.ask("resolvia/points/done", { done: true, ...wrong }), { code: "invalid_format" });
    for (const wrong of [{ quem: "Carla", key: `resolvia|${HOME}|h1|2026-12-10` }, { quem: "Ana", key: "outra coisa" }]) await assert.rejects(ana.ask("resolvia/points/reassign", wrong), { code: "invalid_format", message: "Essa pessoa não está no placar." });
    assert.deepEqual(await ana.ask("resolvia/points/reassign", { quem: "Ana", key: `resolvia|${HOME}|h1|2026-12-10` }), { who: "Ana" });
  });

  it("o aviso do dia mostra quem tem celular; a lista nova vai com a cor escolhida, ou sem nenhuma", async (t) => {
    s.answers.get_states = [{ entity_id: "person.ana", state: "home", attributes: { friendly_name: "Ana", user_id: "u-ana", device_trackers: ["device_tracker.celular_da_ana"] } }, { entity_id: "person.davi", state: "home", attributes: { friendly_name: "Davi", user_id: null, device_trackers: [] } }];
    s.answers.get_services = { notify: { mobile_app_celular_da_ana: {} } };
    s.answers["config/auth/list"] = [{ id: "u-ana", is_owner: true, is_active: true, group_ids: ["system-admin"] }];
    const ana = await s.screen();
    assert.deepEqual(await ana.ask("resolvia/due_alert/people"), [{ id: "person.ana", name: "Ana", phone: true, me: true }, { id: "person.davi", name: "Davi", phone: false, me: false }]);
    const made = t.mock.method(s.wiring.tools, "newList", async () => "ok");
    for (const color of ["menta", "", undefined, 5]) await ana.ask("resolvia/lists/create", { name: "Viagem", color });
    assert.deepEqual(made.mock.calls.map((x) => x.arguments[0]), [{ nome: "Viagem", cor: "menta" }, { nome: "Viagem" }, { nome: "Viagem" }, { nome: "Viagem" }]);
  });

  it("a lembrança guardada na Memória da IA diz de quem é", async () => {
    const ana = await s.screen({ name: "Ana" });
    await ana.ask("resolvia/memoria_ia/add", { texto: "A Aurora é alérgica a amendoim" });
    assert.match(fs.readFileSync(c.MEMORY_FILE, "utf8"), /"Ana"/);
  });
});

describe("o que entra no Relatório", () => {
  const rows = async (prefs = {}) => {
    store.data.prefs.app = prefs;
    const rep = await buildReport("");
    return rep.sections.find((x) => x.id === HOME).rows;
  };

  it("as listas pela ordem do nome, as ocultas fora, e o prazo só onde ele vale", async () => {
    s.list("todo.zelo", "Aniversários", 127, [open("z1", "Festa", { due: "2026-01-05" })]);
    store.setListPrefs("todo.zelo", { dates_info: true, color: "menta" });
    store.setListPrefs(GOOGLE, { hidden: true });
    const rep = await buildReport("");
    assert.deepEqual(rep.lists.map((l) => [l.name, l.hidden, l.due]), [["Aniversários", false, false], ["Casa", false, true], ["Quadro", false, true], ["Google", true, true]]);
    assert.deepEqual([rep.late, rep.undated, rep.lists[0].color], [1, 2, "#4ED3A6"]);
    store.data.prefs.app.due_off = true;
    assert.deepEqual((await buildReport("")).lists.map((l) => l.due), [false, false, false, false]);
    s.lists.setTodoState("todo.zelo", null);
  });

  it("a repetição de cada tarefa, pela tarefa ou pelo nome, e só com a repetição ligada", async () => {
    const rule = (id, uid, match, days) => [id, { id, entity_id: HOME, uid, match, summary: "x", days }];
    store.data.rules = Object.fromEntries([rule("r1", "h1", null, 7), rule("r2", null, "Podar", 3)]);
    const tags = async (prefs) => Object.fromEntries((await rows(prefs)).map((r) => [r.title, r.tags]));
    const both = { "Trocar o filtro": ["repete toda semana"], Podar: ["repete a cada 3 dias"] };
    assert.deepEqual([await tags({}), await tags({ repeat_on: true }), await tags({ repeat_on: false })], [both, both, { "Trocar o filtro": [], Podar: [] }]);
    store.data.rules = Object.fromEntries([rule("r1", "outra", null, 7), rule("r2", null, "Varrer", 3)]);
    assert.deepEqual(await tags({}), { "Trocar o filtro": [], Podar: [] });
  });

  it("quem faz de fora e os equipamentos, com o nome de cada um", async () => {
    Object.assign(inventory, { itens: [{ id: "gel", nome: "Geladeira", comodo: "coz" }, { id: "ar", nome: "Ar-condicionado", comodo: "coz" }] });
    store.setExternal(HOME, "Trocar o filtro", "Eletricista");
    store.setEquip(HOME, "Trocar o filtro", ["ar", "sumiu"]);
    const task = async (prefs) => ((r) => [r.external, r.equips])((await rows(prefs)).find((r) => r.title === "Trocar o filtro"));
    assert.deepEqual([await task({}), await task({ ext_off: true, equips_on: true }), await task({ bens_on: true })], [["Eletricista", []], [null, ["Ar-condicionado"]], ["Eletricista", ["Ar-condicionado"]]]);
    const only = async (prefs) => ((store.data.prefs.app = prefs), (await buildReport("")).soBens);
    assert.deepEqual([await only({ equips_on: true }), await only({ bens_on: true }), await only({ bens_on: true, equips_on: true })], [false, true, false]);
  });
});
