// As ferramentas que o CorrerIA usa (ai/*-tools.js), no servidor de verdade com as listas de uma casa: o que cada uma muda, o que ela deixa como está, e o
// limite de cada valor. Casa inventada; hoje é domingo, 8 de novembro de 2026.
import { beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { done, open, openServer } from "./_server.mjs";
import { photosOf } from "../rootfs/app/ai/photo-tools.js";
import { toolList } from "../rootfs/app/ai/definitions.js";
import { parseDate, parseTime } from "../rootfs/app/ai/tool-values.js";
import { TEXT } from "../rootfs/app/shared/text-sizes.js";
import { local } from "./_helpers.mjs";

const HOME = "todo.casa"; // aceita tudo
const GOOGLE = "todo.google"; // só o dia do prazo
const DAY = 86400000;
const s = await openServer();
mock.timers.enable({ apis: ["Date"], now: local(2026, 11, 8, 10, 0) }); // depois de abrir: as tabelas que vêm com o módulo são de um dia mais novo
const { context: c, store } = s;
s.wiring.inventaria.refresh = async () => {}; // o InventarIA é o que o teste disser
const ids = (...uids) => uids.map((u) => `${HOME}:${u}`);
const raw = (id, uid) => c.rawItems.get(id).find((i) => i.uid === uid);
const named = (id, summary) => c.rawItems.get(id).find((i) => i.summary === summary);

beforeEach(() => {
  c.stored.zerar();
  Object.assign(store.data, { points: {}, rules: {}, dues: {}, notas: {}, rooms: {}, equips: {}, ext: {}, tempos: {}, quem: {}, folhas: {}, photos: {}, consertos: [] });
  store.data.prefs = { lists: {}, app: { points_on: true, rooms_on: true, equips_on: true, repeat_on: true, tempo_on: true, dividir_on: true, folhas_on: true, owners_on: true, consertos_on: true } };
  Object.assign(s.wiring.inventaria.state, { comodos: [{ id: "coz", nome: "Cozinha" }], itens: [{ id: "gel", nome: "Geladeira", comodo: "coz" }, { id: "ar", nome: "Ar-condicionado", comodo: "coz" }, { id: "ar2", nome: "Ar-condicionado portátil", comodo: "coz" }] });
  s.answers.get_states = [["ana", "Ana"], ["beto", "Beto"]].map(([id, name]) => ({ entity_id: `person.${id}`, state: "home", attributes: { friendly_name: name, user_id: `u-${id}`, device_trackers: [] } }));
  s.live();
  s.list(HOME, "Casa", 127, [open("h1", "Pagar a luz", { due: local(2026, 11, 10, 15, 0).toISOString() }), open("h2", "Podar"), done("h3", "Lavar o carro"), open("h4", "Varrer", { due: "2026-11-08" }), open("h5", "Regar", { due: "2026-11-05" })]);
  s.list(GOOGLE, "Google Tasks", 1 | 2 | 4 | 16 | 64, [open("g1", "Renovar o passaporte", { due: "2026-11-14" }), open("g2", "Vacina", { due: "2026-11-15" })]);
  s.sent.length = 0;
});

describe("os limites de cada valor", () => {
  it("o maior de cada um vale, e o seguinte não", async () => {
    const edit = (more) => s.tool("editar_tarefa", { id: ids("h2")[0], ...more });
    for (const more of [{ minutos: 600 }, { repetir_dias: 365 }, { repetir_dia_mes: 31 }, { repetir_meses: 120 }, { pontos: 1000 }, { notas: "x".repeat(TEXT) }, { texto: "y".repeat(255) }]) await edit(more);
    for (const more of [{ minutos: 601 }, { repetir_dias: 366 }, { repetir_dia_mes: 32 }, { repetir_meses: 121 }, { pontos: 1001 }, { notas: "x".repeat(TEXT + 1) }, { texto: "y".repeat(256) }]) await assert.rejects(edit(more), { status: 400 }, JSON.stringify(more).slice(0, 40));
    assert.match(await s.tool("criar_tarefa", { lista: "Casa", texto: "Anotar", notas: "x".repeat(TEXT) }), /^Criada em Casa: Anotar/);
    assert.equal((await s.tool("tarefas", { na_lista_ha_dias: 3650 })).encontradas, 0);
    await assert.rejects(s.tool("tarefas", { na_lista_ha_dias: 3651 }), { status: 400 });
    await s.tool("mudar_opcoes", { aviso_dias_antes: 30 });
    assert.equal(store.prefs.app.due_alert_days, 30);
    await assert.rejects(s.tool("mudar_opcoes", { aviso_dias_antes: 31 }), { status: 400 });
  });

  it("o que não é número é recusado, e não vira zero", async () => {
    store.setPoints(HOME, "Podar", 10);
    store.putInTasks("tempos", [{ entity_id: HOME, summary: "Podar", valor: 20 }]);
    for (const more of [{ minutos: "dez" }, { pontos: "muitos" }]) await assert.rejects(s.tool("editar_tarefa", { id: ids("h2")[0], ...more }), { status: 400 });
    assert.deepEqual([store.pointsFor(HOME, "Podar"), store.ofTask("tempos", HOME, "Podar")], [10, { m: 20 }]);
  });

  it("o horário vai até 23:59", () => {
    assert.deepEqual(["23h", "23:59", "0:00", "9h30"].map(parseTime), ["23:00", "23:59", "00:00", "09:30"]);
    for (const wrong of ["24:00", "12:60"]) assert.throws(() => parseTime(wrong), /Horário inválido/);
  });

  it("um dia que passou há pouco é o deste ano; há mais de dois meses, o do ano que vem", () => {
    const now = local(2026, 11, 8, 10);
    assert.deepEqual(["20/09", "05/09", "09/11", "01/01"].map((d) => parseDate(d, now)), ["2026-09-20", "2027-09-05", "2026-11-09", "2027-01-01"]);
  });
});

describe("o que a IA manda vazio não muda nada", () => {
  it("horario, de_quem e como_se_faz sem valor deixam o que a tarefa tem", async () => {
    store.putInTasks("quem", [{ entity_id: HOME, summary: "Pagar a luz", valor: "Beto" }]);
    store.putInTasks("folhas", [{ entity_id: HOME, summary: "Pagar a luz", valor: { id: "f1", titulo: "Como pagar" } }]);
    await s.tool("editar_tarefa", { id: ids("h1")[0], pontos: 5, horario: null, de_quem: null, como_se_faz: null });
    await s.tool("editar_tarefa", { id: ids("h1")[0], pontos: 7 });
    assert.deepEqual([raw(HOME, "h1").due, store.ofTask("quem", HOME, "Pagar a luz"), store.ofTask("folhas", HOME, "Pagar a luz").id, store.pointsFor(HOME, "Pagar a luz")], [local(2026, 11, 10, 15, 0).toISOString(), "Beto", "f1", 7]);
  });

  it("numa lista de ids, o que não é um id fica de fora", async () => {
    assert.equal(await s.tool("apagar_tarefas", { ids: ["  ", 5, null, ...ids("h2")] }), "1 tarefa apagada.");
    await assert.rejects(s.tool("dividir_tarefas", { ids: [" ", 7, ...ids("h1")] }), /duas tarefas ou mais/);
  });
});

describe("as tarefas que ela vê", () => {
  const titles = (r) => r.tarefas.map((t) => t.texto);

  it("as pendentes antes das concluídas, e os próximos 7 dias contando hoje", async () => {
    assert.deepEqual(titles(await s.tool("tarefas", { situacao: "todas", lista: "Casa" })), ["Regar", "Varrer", "Pagar a luz", "Podar", "Lavar o carro"]);
    assert.deepEqual(titles(await s.tool("tarefas", { quando: "proximos_7_dias" })), ["Varrer", "Pagar a luz", "Renovar o passaporte"], "dia 14 entra; dia 15, não");
  });

  it("de página em página: quantas vieram e onde continuar; no fim, nada a continuar", async () => {
    const page = async (from, limit) => (({ encontradas, mostrando, proximo }) => [encontradas, mostrando, proximo])(await s.tool("tarefas", { lista: "Casa", a_partir_de: from, limite: limit }));
    assert.deepEqual([await page(1, 2), await page(3, 2), await page(4, 2), await page(1, 4)], [[4, 2, 3], [4, 2, undefined], [4, 1, undefined], [4, 4, undefined]]);
  });

  it("as paradas: desde o dia pedido, inclusive", async () => {
    const now = Date.now();
    c.ages.map = { [HOME]: { h1: now - 29 * DAY, h2: now - 30 * DAY, h4: now - 31 * DAY } };
    assert.deepEqual(titles(await s.tool("tarefas", { na_lista_ha_dias: 30 })), ["Varrer", "Podar"]);
  });

  it("a repetição que ainda espera a tarefa só aparece na pendente com o nome dela", async () => {
    store.data.rules = { r1: { id: "r1", entity_id: HOME, uid: null, match: "Lavar o carro", summary: "Lavar o carro", days: 7 } };
    assert.deepEqual((await s.tool("tarefas", { situacao: "todas", lista: "Casa" })).tarefas.filter((t) => t.repete), []);
  });
});

describe("mudar uma tarefa", () => {
  it("a repetição fixa de uma sem prazo começa no primeiro dia dela, também na lista que só aceita o dia", async () => {
    s.show(GOOGLE, [open("g9", "Pagar o condomínio")]);
    await s.tool("editar_tarefa", { id: `${GOOGLE}:g9`, repetir_dia_mes: 10 });
    assert.equal(raw(GOOGLE, "g9").due, "2026-11-10");
  });

  it("mover leva a pessoa da tarefa, e o dia do prazo cabe na lista que só aceita o dia", async () => {
    store.putInTasks("quem", [{ entity_id: HOME, summary: "Varrer", valor: "Beto" }]);
    const said = await s.tool("editar_tarefa", { id: ids("h4")[0], mover_para: "Google Tasks" });
    assert.doesNotMatch(said, /não aceita/);
    assert.deepEqual([store.ofTask("quem", GOOGLE, "Varrer"), store.ofTask("quem", HOME, "Varrer"), named(GOOGLE, "Varrer").due], ["Beto", null, "2026-11-08"]);
    await s.tool("editar_tarefa", { id: `${GOOGLE}:${named(GOOGLE, "Varrer").uid}`, mover_para: "Casa", de_quem: "Ana" });
    assert.equal(store.ofTask("quem", HOME, "Varrer"), "Ana");
  });

  it("trazida de volta, cada uma como estava: a pendente, pendente, e a concluída, concluída", async () => {
    await s.tool("apagar_tarefas", { ids: ids("h2", "h3") });
    for (const { id } of (await s.tool("apagados")).apagados) await s.tool("trazer_de_volta", { id });
    assert.deepEqual(["Podar", "Lavar o carro"].map((n) => named(HOME, n).status), ["needs_action", "completed"]);
  });

  it("trazida de volta numa lista que demora a mostrar, não vira erro", async () => {
    await s.tool("apagar_tarefas", { ids: ids("h2") });
    s.answers.call_service = {};
    const [{ id }] = (await s.tool("apagados")).apagados;
    assert.equal(await s.tool("trazer_de_volta", { id }), "De volta em Casa: Podar.");
  });

  it("de quem é a lista: o nome da pessoa da casa, ou de todos; e vale sem o Dividir as tarefas", async () => {
    store.data.prefs.app.dividir_on = false;
    assert.equal(await s.tool("editar_lista", { lista: "Casa", de_quem: "ana" }), "Lista Casa: de Ana.");
    assert.equal(store.prefs.lists[HOME].owner, "Ana");
    for (const all of ["todos", ""]) {
      store.setListPrefs(HOME, { owner: "Ana" });
      assert.equal(await s.tool("editar_lista", { lista: "Casa", de_quem: all }), "Lista Casa: de todos.", all);
      assert.deepEqual(store.owners, {});
    }
  });
});

describe("o resumo, o Agora e o Relatório que ela lê", () => {
  it("cada tarefa na parte certa, pela ordem do prazo, com quantas há em cada lista", async () => {
    s.show(HOME, [open("h1", "Pagar a luz", { due: "2026-11-10" }), open("h2", "Podar", { due: "2026-11-09" }), open("h4", "Varrer", { due: "2026-11-08" }), open("h5", "Regar", { due: "2026-11-05" }), open("h6", "Limpar", { due: "2026-11-02" })]);
    const r = await s.tool("resumo");
    const names = (k) => r[k].map((t) => t.texto);
    assert.deepEqual([names("atrasadas"), names("vencem_hoje"), names("proximos_7_dias")], [["Limpar", "Regar"], ["Varrer"], ["Podar", "Pagar a luz", "Renovar o passaporte"]]);
    assert.deepEqual(r.listas.map((l) => [l.nome, l.atrasadas, l.vencem_hoje, l.aceita]), [["Casa", 2, 1, "adicionar, concluir e editar, apagar, prazo, horário, notas"], ["Google Tasks", undefined, undefined, "adicionar, concluir e editar, apagar, prazo, notas"]]);
  });

  it("o Agora: as atrasadas antes, a mais velha primeiro, e depois as de hoje, pela hora", async () => {
    s.show(HOME, [open("h1", "Dentista", { due: local(2026, 11, 8, 15, 0).toISOString() }), open("h2", "Farmácia", { due: local(2026, 11, 8, 11, 0).toISOString() }), open("h4", "Regar", { due: "2026-11-07" }), open("h5", "Limpar", { due: "2026-11-01" })]);
    assert.deepEqual((await s.tool("agora")).linhas.map((l) => l.texto), ["Limpar", "Regar", "Farmácia", "Dentista"]);
  });

  it("o Relatório: só as listas que aparecem e respondem, com os equipamentos pelo nome, e inteiro mesmo com todas no mesmo prazo", async () => {
    s.list("todo.velha", "Velha", 127, [open("v1", "Antiga")]);
    store.setListPrefs("todo.velha", { hidden: true });
    s.state("todo.fora", "Fora", 127, "unavailable");
    store.setEquip(HOME, "Podar", "ar");
    const r = await s.tool("relatorio");
    assert.deepEqual([r.por_lista.map((l) => l.lista), r.por_equipamento], [["Casa", "Google Tasks"], [{ nome: "Ar-condicionado", pendentes: 1 }]]);
    s.show(HOME, [open("h2", "Podar"), open("h6", "Lavar")]);
    const one = await s.tool("relatorio", { lista: "Casa" });
    assert.deepEqual([one.pendentes, one.sem_prazo, one.por_prazo], [2, 2, undefined]);
    for (const id of ["todo.velha", "todo.fora"]) s.lists.setTodoState(id, null);
  });
});

describe("por onde começar, e o que cabe no tempo", () => {
  it("o que cabe: o atrasado, o de hoje e depois o que espera há mais tempo; cada um dito como é", async () => {
    const now = Date.now();
    s.show(HOME, [open("a", "Nova"), open("b", "Velha"), open("c", "Média"), open("e", "Hoje", { due: "2026-11-08" }), open("f", "Ontem", { due: "2026-11-07" })]);
    s.show(GOOGLE, []);
    c.ages.map = { [HOME]: { a: now - DAY, b: now - 40 * DAY, c: now - 10 * DAY } };
    store.putInTasks("tempos", ["Nova", "Velha", "Média", "Hoje", "Ontem"].map((summary) => ({ entity_id: HOME, summary, valor: 10 })));
    const lines = (await s.tool("comece_por_aqui", { minutos: 15 })).split("\n").slice(1);
    assert.deepEqual(lines.map((l) => l.replace(/ \(.*\)/, "")), ["- Ontem: atrasada", "- Hoje: vence hoje", "- Velha", "- Média", "- Nova"]);
  });

  it("sem nenhuma escolha da IA guardada, diz isso", async () => {
    const { suggestion } = await import("../rootfs/app/services/suggest-run.js");
    for (const last of [null, { at: 1 }, { at: 1, picks: [] }]) {
      suggestion.last = last;
      assert.match(await s.tool("comece_por_aqui"), /^A IA ainda não escolheu|^Comece por aqui:/);
    }
  });

  it("o que vai para a IA escolher: o nome do equipamento, e a data de uma lista que só aceita o dia é prazo", async () => {
    store.setEquip(HOME, "Podar", "ar");
    store.setListPrefs(GOOGLE, { dates_info: true });
    c.ages.map = {};
    const sent = Object.fromEntries((await s.wiring.tools.itemsToSuggest(s.wiring.tools.c.on())).map((i) => [i.texto, [i.equipamento, i.prazo, i.dias]]));
    assert.deepEqual([sent.Podar, sent["Pagar a luz"], sent["Renovar o passaporte"]], [["Ar-condicionado", null, null], ["", 2, null], ["", null, null]]);
  });
});

describe("os lugares, os equipamentos e os consertos pelo nome", () => {
  it("o nome inteiro ganha do que só começa igual", async () => {
    for (const [id, name] of [["mercado", "Mercado"], ["mercado_novo", "Mercado novo"]]) s.alerts.where(`zone.${id}`, { state: "0", attributes: { friendly_name: name } });
    await s.tool("editar_tarefa", { id: ids("h2")[0], chegar_em: "mercado", equipamentos: "ar" });
    assert.deepEqual([store.arriveFor(HOME, "Podar"), store.equipsFor(HOME, "Podar")], [["zone.mercado"], ["ar"]]);
    await s.tool("editar_tarefa", { id: ids("h2")[0], equipamentos: "Ar-condicionado (Cozinha)" });
    assert.deepEqual(store.equipsFor(HOME, "Podar"), ["ar"]);
    await assert.rejects(s.tool("editar_tarefa", { id: ids("h2")[0], equipamentos: "condicionado" }), /Mais de um equipamento/);
  });

  it("no último dia, o conserto ainda está na garantia; e os que não couberam são ditos, mesmo um só", async () => {
    const repair = (n, more = {}) => ({ id: `${String(n).padStart(8, "0")}`, nome: `Carla ${n}`, data: "2026-08-10", itens: [], ...more });
    store.data.consertos = [repair(1, { garantia: "2026-11-08" }), repair(2, { garantia: "2026-11-07" })];
    const view = await s.tool("consertos");
    assert.deepEqual(view.consertos.map((x) => [x.nome, x.na_garantia]), [["Carla 1", true], ["Carla 2", false]]);
    store.data.consertos = Array.from({ length: 200 }, (_, n) => repair(n));
    const shown = (await s.tool("consertos")).consertos.length;
    store.data.consertos.length = shown + 1;
    assert.equal((await s.tool("consertos")).mais_antigos_fora_daqui, 1);
  });
});

describe("os arquivos que chegam pela conversa", () => {
  it("só uma foto JPEG de verdade", () => {
    const photo = (first, size = 200) => ({ b64: Buffer.concat([Buffer.from(first), Buffer.alloc(size)]).toString("base64") });
    const ok = (x) => !!photosOf(x)[0].jpg;
    assert.deepEqual([photo([0xff, 0xd8]), photo([0x89, 0x50]), photo([0xff, 0x00]), photo([0x00, 0xd8]), photo([0xff, 0xd8], 10)].map(ok), [true, false, false, false, false]);
  });

  it("a leitura só oferece as listas que aparecem e respondem", async (t) => {
    s.list("todo.velha", "Velha", 127, []);
    store.setListPrefs("todo.velha", { hidden: true });
    s.state("todo.fora", "Fora", 127, "unavailable");
    const read = t.mock.method(s.wiring.tools.c, "ler", async () => ({ items: ["Leite"] }));
    const jpg = { tipo: "image/jpeg", nome: "lista.jpg", b64: Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(200)]).toString("base64") };
    await s.wiring.tools.callFn("ler_arquivo", {}, { anexo: jpg });
    assert.deepEqual(read.mock.calls[0].arguments[0].lists.map((l) => l.name), ["Casa", "Google Tasks"]);
    for (const id of ["todo.velha", "todo.fora"]) s.lists.setTodoState(id, null);
  });
});

describe("as ferramentas que aparecem", () => {
  it("dividir por pontos ou por tempo, só com cada um ligado", () => {
    const by = (on) => toolList({ dividir: true, ...on }).find((t) => t.nome === "dividir_tarefas").entrada.properties.por.enum;
    assert.deepEqual([by({}), by({ points: true }), by({ tempo: true }), by({ points: true, tempo: true })], [["quantidade"], ["quantidade", "pontos"], ["quantidade", "tempo"], ["quantidade", "pontos", "tempo"]]);
  });
});
