// ai/tools.js, as ferramentas do CorrerIA: os casos de borda do que a IA pede e do que ela lê de volta (o
// Alterar de várias, o Comece por aqui, as opções, as fotos, as repetições, as listas, o arquivo lido, o relatório e a
// tarefa vista), fora o que o tools.test.mjs já confere. Listas em memória, com o Store e o Recurring de verdade.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { ToolError } from "../rootfs/app/ai/tool-values.js";
import { Tools } from "../rootfs/app/ai/tools.js";
import { Store } from "../rootfs/app/data/store.js";
import { Recurring } from "../rootfs/app/services/recurring.js";
import { Scoreboard } from "../rootfs/app/integrations/scoreboard.js";
import { Inventaria } from "../rootfs/app/integrations/inventaria.js";
import { tmpDir, fakeLog, local } from "./_helpers.mjs";

const F = { CREATE: 1, DELETE: 2, UPDATE: 4, DUE_DATE: 16, DUE_DATETIME: 32, DESCRIPTION: 64 };
const EVERY = 127;
const NOW = local(2026, 11, 8, 10, 0); // um domingo
const EVERYTHING = { due: true, notes: true, repeat: true, points: true, rooms: true, equips: true, ext: true };
const NOTHING = { due: false, repeat: false, points: false, rooms: false, equips: false, ext: false };
const t_ = (summary, extra = {}) => ({ summary, status: "needs_action", ...extra });

const allLists = () => [
  { id: "todo.casa", name: "Casa", features: EVERY, items: [t_("Regar as plantas", { uid: "c1", due: "2026-11-10" }), t_("Trocar a lâmpada", { uid: "c2" }), t_("Varrer", { uid: "c3", status: "completed" })] },
  { id: "todo.mercado", name: "Mercado", features: F.CREATE | F.DELETE | F.UPDATE, items: [t_("Leite", { uid: "m1" })] },
];

function build({ on = EVERYTHING, lists = allLists(), extras = {} } = {}) {
  const dir = tmpDir();
  const log = fakeLog();
  const store = new Store(path.join(dir, "data"), log);
  const share = path.join(dir, "share");
  const inventaria = new Inventaria({ shareDir: share, log });
  inventaria.state = { encontrado: true, comodos: [{ id: "sala", nome: "Sala" }], itens: [{ id: "lustre", nome: "Lustre", comodo: "sala" }] };
  const byId = new Map(lists.map((l) => [l.id, l]));
  const recurring = new Recurring({ ha: { ready: true, send: async () => ({}) }, store, log, states: new Map(), now: () => NOW.getTime() });
  const calls = [];
  let seq = 1;
  const ctx = {
    lists: async () => lists.map(({ items, ...l }) => ({ hidden: false, owner: "", unavailable: false, ...l, due: on.due && !!(l.features & (F.DUE_DATE | F.DUE_DATETIME)) })),
    items: async (id) => structuredClone(byId.get(id).items),
    call: async (service, data, entityId) => {
      calls.push({ service, data, entityId });
      const l = byId.get(entityId);
      if (service === "add_item") l.items.push({ uid: `n${seq++}`, summary: data.item, status: "needs_action", due: data.due_date });
      else if (service === "update_item") {
        const item = l.items.find((i) => i.uid === data.item || i.summary === data.item);
        if (data.rename) item.summary = data.rename;
        if (data.status) item.status = data.status;
        if ("due_date" in data) item.due = data.due_date || undefined;
      } else if (service === "remove_item") l.items = l.items.filter((i) => !data.item.includes(i.uid));
      return {};
    },
    store,
    recurring,
    placar: new Scoreboard({ shareDir: share }),
    inventaria,
    on: () => on,
    userOf: async () => null,
    pointsPlan: () => ({ points: 0 }),
    pointsDone: async () => ({ points: 0 }),
    roomsFromEquips: () => {},
    changed: () => {},
    now: () => NOW.getTime(),
    ...extras,
  };
  const tools = new Tools(ctx);
  const run = (name, a, o) => tools.callFn(name, a, o);
  const failure = (name, a, re, o) =>
    assert.rejects(run(name, a, o), (e) => {
      assert.ok(e instanceof ToolError, `${e.constructor.name}: ${e.message}`);
      assert.match(e.message, re);
      return true;
    });
  return { tools, run, falha: failure, store, recurring, calls, byId, ctx, log };
}

describe("ferramentas: alterar_tarefas (o Alterar de várias)", () => {
  it("sem a lista dos ids diz o que falta; uma alterada fala no singular; as que não deram vêm no fim", async () => {
    const { run, falha: failure } = build();
    await failure("alterar_tarefas", { ids: "todo.casa:c1", pontos: 5 }, /^ids: a lista dos ids/);
    await failure("alterar_tarefas", { ids: [" ", 7], pontos: 5 }, /^ids: a lista dos ids/, "nenhum id de verdade");
    assert.equal(await run("alterar_tarefas", { ids: ["todo.casa:c1", "todo.casa:c1"], pontos: 5 }), "1 tarefa alterada.");
    const r = await run("alterar_tarefas", { ids: ["todo.casa:c1", "todo.casa:sumiu", "todo.casa:c2"], externo: "Eletricista" });
    assert.match(r, /^2 tarefas alteradas\. Não deu em 1: todo\.casa:sumiu: Tarefa não encontrada/);
  });

  it("um erro do Home Assistant (não da ferramenta) para tudo e chega como está", async () => {
    const { run, ctx } = build();
    ctx.call = async () => {
      throw new Error("o Home Assistant caiu");
    };
    await assert.rejects(run("alterar_tarefas", { ids: ["todo.casa:c1"], prazo: "2026-11-20" }), /o Home Assistant caiu/);
  });
});

describe("ferramentas: apagar_tarefas (o Apagar de várias)", () => {
  it("um erro do Home Assistant (não da ferramenta) para tudo e chega como está", async () => {
    const { run, ctx } = build();
    ctx.call = async () => {
      throw new Error("o Home Assistant caiu");
    };
    await assert.rejects(run("apagar_tarefas", { ids: ["todo.casa:c1"] }), /o Home Assistant caiu/);
  });
});

describe("ferramentas: comece_por_aqui", () => {
  it("sem o Comece por aqui no app: a IA ainda não escolheu; a escolha que não é de uma lista some; sem o motivo, só a tarefa", async () => {
    const noStart = build();
    assert.match(await noStart.run("comece_por_aqui", {}), /^A IA ainda não escolheu por onde começar/);
    const { run } = build({ extras: { suggest: () => ({ at: local(2026, 11, 3, 9, 0).getTime(), picks: [{ key: "" }, { key: "todo.sumiu|x" }, { key: "todo.casa|c2" }] }) } });
    assert.equal(await run("comece_por_aqui", {}), "Comece por aqui (escolhidas pela IA em 03/11):\n- Trocar a lâmpada (Casa; id todo.casa:c2)");
  });

  it("de novo: as pendentes das listas ativas com o que cada opção liga (nada ligado: só o básico)", async () => {
    const lists = allLists();
    lists[0].items.push(t_("   ", { uid: "c4" }), t_("Sem uid"));
    lists.push({ id: "todo.avisos", name: "Avisos", features: F.UPDATE, items: [t_("Sensor fora do ar", { uid: "a1", due: "2026-10-29" })] });
    const requests = [];
    const { run, store } = build({ on: NOTHING, lists, extras: { runSuggest: async (items) => requests.push(items), suggest: () => null } });
    store.setPoints("todo.casa", "Regar as plantas", 10);
    await run("comece_por_aqui", { de_novo: true });
    const [items] = requests;
    assert.deepEqual(items.map((i) => i.texto), ["Regar as plantas", "Trocar a lâmpada", "Leite", "Sensor fora do ar"], "a concluída, a sem nome e a sem uid ficam fora");
    // O Controlar prazos desligado: a data (daqui a 2 dias) não diz nada; antes ia como «há 0 dias»
    assert.deepEqual(items[0], { key: "todo.casa|c1", lista: "Casa", texto: "Regar as plantas", dias: null, pontos: 0, repete: 0, comodo: "", equipamento: "", externo: "", prazo: null });
    assert.deepEqual([items[3].dias, items[3].prazo], [10, null], "na lista que não aceita prazo, a data diz desde quando");
  });

  it("de novo, tudo ligado: o cômodo, o equipamento que saiu do InventarIA, o serviço externo só como sim, os pontos, e todas as tarefas", async () => {
    const lists = [{ id: "todo.muitas", name: "Muitas", features: EVERY, items: Array.from({ length: 160 }, (_, n) => t_(`Tarefa ${n + 1}`, { uid: `t${n}` })) }];
    const requests = [];
    const { run, store, recurring } = build({ lists, extras: { runSuggest: async (items) => requests.push(items), suggest: () => null } });
    recurring.setRule({ entity_id: "todo.muitas", uid: "t1", summary: "Tarefa 2", days: 14 });
    store.setRoom("todo.muitas", "Tarefa 1", ["sala"]);
    store.setEquip("todo.muitas", "Tarefa 1", ["lustre", "sumiu"]);
    store.setExternal("todo.muitas", "Tarefa 1", true);
    await run("comece_por_aqui", { de_novo: true });
    const [items] = requests;
    assert.equal(items.length, 160);
    assert.deepEqual([items[0].comodo, items[0].equipamento, items[0].externo, items[0].pontos, items[0].dias], ["Sala", "Lustre", "sim", 0, null]);
    assert.deepEqual([items[1].texto, items[1].repete], ["Tarefa 2", 14], "a repetição diz de quantos em quantos dias");
  });
});

describe("ferramentas: opcoes e mudar_opcoes", () => {
  it("sem as preferências nem as pessoas no app: o padrão; o aviso para uma pessoa que saiu mostra o id", async () => {
    assert.deepEqual(JSON.parse(await build().run("opcoes", {})).aviso_do_que_vence_hoje, { ligado: false, horario: "08:00", dias_antes: 0, para: "todas" });
    const { run } = build({ extras: { prefs: () => ({ due_alert: true, due_alert_people: ["person.ana", "person.saiu"] }), recipients: async () => [{ id: "person.ana", name: "Ana" }] } });
    const o = JSON.parse(await run("opcoes", {}));
    assert.deepEqual(o.aviso_do_que_vence_hoje, { ligado: true, horario: "08:00", dias_antes: 0, para: ["Ana", "person.saiu"] });
    assert.deepEqual(o.pessoas, ["Ana"]);
  });

  it("os serviços externos, as notas e o aviso: ligar e desligar gravam o que a tela grava", async () => {
    const written = [];
    const { run } = build({ extras: { setApp: (p) => written.push(p) } });
    assert.equal(await run("mudar_opcoes", { servicos_externos: false, notas: true, avisar_vencimentos: true }), "Opções mudadas: serviços externos desligado; notas ligado; aviso do que vence hoje ligado.");
    await run("mudar_opcoes", { servicos_externos: true, notas: false });
    assert.deepEqual(written, [{ ext_off: true, notes_off: null, due_alert: true }, { ext_off: null, notes_off: true }]);
  });

  it("todas as opções de uma vez: cada uma grava a sua chave, e a resposta diz cada uma", async () => {
    const written = [];
    const { run } = build({ extras: { setApp: (p) => written.push(p) } });
    const everyOne = { controlar_prazos: true, pontos: true, repeticao: false, comodos: true, equipamentos: true, bens: true, de_quem_e: true, servicos_externos: true, notas: true, concluidos_abertos: true, agrupar_por_dispositivo: false, sensores: true, avisar_vencimentos: false };
    const r = await run("mudar_opcoes", everyOne);
    assert.deepEqual(written, [{ due_off: null, points_on: true, repeat_on: false, rooms_on: true, equips_on: true, bens_on: true, owners_on: true, ext_off: null, notes_off: null, show_done: true, group_by_device: false, sensors_on: true, due_alert: false }]);
    assert.equal(r.split("; ").length, 13);
    assert.match(r, /^Opções mudadas: controlar prazos ligado; pontos ligado; Repetir tarefas desligado; .* aviso do que vence hoje desligado\.$/);
  });

  it("o aviso para alguém que não é da casa, numa casa sem pessoas", async () => {
    const { falha: failure } = build({ extras: { setApp() {} } });
    await failure("mudar_opcoes", { aviso_para: [""] }, /^aviso_para: \(vazio\) não é uma pessoa da casa\. As pessoas: nenhuma\./);
  });
});

describe("ferramentas: tirar_fotos e apagar_repeticoes", () => {
  it("as fotos: uma só diz 1 foto; tirar uma de duas deixa 1", async () => {
    const piecesOfFish = [];
    const { run, falha: failure, store } = build({ extras: { setPhotos: (l, s, f) => (piecesOfFish.push(f), store.setPhotos(l, s, f, null)) } });
    const [a, b] = ["00000000000000a1.jpg", "00000000000000b2.jpg"];
    store.setPhotos("todo.casa", "Regar as plantas", [a], null);
    await failure("tirar_fotos", { id: "todo.casa:c1", quais: [2] }, /tem 1 foto: a 2 não existe/);
    store.setPhotos("todo.casa", "Regar as plantas", [a, b], null);
    assert.equal(await run("tirar_fotos", { id: "todo.casa:c1", quais: [1] }), "1 foto tirada de Regar as plantas (Casa); fica 1.");
    assert.deepEqual(piecesOfFish, [[b]]);
    const c = "00000000000000c3.jpg";
    store.setPhotos("todo.casa", "Regar as plantas", [a, b, c], null);
    assert.equal(await run("tirar_fotos", { id: "todo.casa:c1", quais: [3] }), "1 foto tirada de Regar as plantas (Casa); ficam 2.");
    assert.equal(await run("tirar_fotos", { id: "todo.casa:c1", todas: true }), "2 fotos tiradas de Regar as plantas (Casa).");
  });

  it("as repetições: uma, no singular; nenhuma, diz que não havia", async () => {
    let n = 1;
    const { run } = build({ extras: { clearRules: () => n-- } });
    assert.equal(await run("apagar_repeticoes", {}), "1 repetição apagada: as tarefas ficam, só não voltam mais sozinhas.");
    assert.equal(await run("apagar_repeticoes", {}), "Não havia repetições.");
  });
});

describe("ferramentas: nova_lista e editar_lista", () => {
  it("sem como criar no Home Assistant, diz onde criar; criada sem o id de volta nem quem avisar", async () => {
    await build().falha("nova_lista", { nome: "Jardim" }, /^Não dá para criar a lista daqui: crie no Home Assistant/);
    const { run } = build({ extras: { createList: async () => null, changed: undefined } });
    assert.equal(await run("nova_lista", { nome: "Jardim" }), "Lista criada: Jardim.");
  });

  it("a nova_lista confere quem pede, como a tela", async () => {
    const made = [];
    const asked = [];
    const { run, falha: failure } = build({ extras: { createList: async (n) => (made.push(n), "todo.jardim"), adminsOnly: async (who, action) => (asked.push([who && who.id, action]), who && who.id === "person.ana" ? null : { message: "Só quem administra cria listas." }) } });
    await failure("nova_lista", { nome: "Jardim" }, /^Só quem administra cria listas\.$/);
    assert.deepEqual([made, asked], [[], [[null, "listas"]]]);
    assert.match(await run("nova_lista", { nome: "Jardim" }, { pessoa: { id: "person.ana" } }), /^Lista criada: Jardim\./);
  });

  it("o nome vazio, a cor que não existe e nada para mudar (com e sem o De quem é)", async () => {
    const { falha: failure } = build();
    await failure("editar_lista", { lista: "Casa", nome: "  " }, /^O nome ficou vazio\./);
    await failure("editar_lista", { lista: "Casa", cor: "bege" }, /^cor: vermelho, coral/);
    await failure("editar_lista", { lista: "Casa" }, /^Diga o que muda: nome, cor ou ativa\.$/);
    await build({ on: { ...EVERYTHING, owners: true } }).falha("editar_lista", { lista: "Casa" }, /^Diga o que muda: nome, cor, de_quem ou ativa\.$/);
  });

  it("muda o nome e avisa a CronologIA só quando o app sabe avisar", async () => {
    const { run, store } = build({ extras: { changed: undefined } });
    assert.equal(await run("editar_lista", { lista: "Casa", nome: "Casa de praia" }), "Lista Casa: nome Casa de praia.");
    assert.equal(store.prefs.lists["todo.casa"].name, "Casa de praia");
  });
});

describe("ferramentas: ler_arquivo", () => {
  const photo = { tipo: "image/jpeg", b64: "data:image/jpeg;base64,/9j/AA==" };
  it("um item só, com a IA que leu; sem a lista sugerida", async () => {
    const { run } = build({ extras: { ler: async () => ({ items: ["Comprar pilhas"], provider: "IA de teste" }) } });
    const r = await run("ler_arquivo", {}, { anexo: photo });
    assert.match(r, /^No arquivo \(lido pela IA do ResolvIA, IA de teste\) há 1 item:\n- Comprar pilhas\nNada foi criado\./);
  });
  it("a leitura sem resposta: nenhuma tarefa", async () => {
    const { run } = build({ extras: { ler: async () => null } });
    assert.match(await run("ler_arquivo", {}, { anexo: photo }), /^A IA do ResolvIA leu o arquivo e não achou nenhuma tarefa/);
  });
  it("vários itens, cada um com a lista sugerida quando ela existe; sem o nome da IA", async () => {
    const { run } = build({ extras: { ler: async () => ({ items: ["Leite", "Pilhas"], lists: ["todo.mercado", "todo.sumiu"] }) } });
    assert.match(await run("ler_arquivo", {}, { anexo: photo }), /^No arquivo \(lido pela IA do ResolvIA\) há 2 itens:\n- Leite \(lista sugerida: Mercado\)\n- Pilhas\n/);
  });
  it("o anexo que não é um arquivo: falta o arquivo", async () => {
    const { falha: failure } = build({ extras: { ler: async () => null } });
    await failure("ler_arquivo", {}, /^Falta o arquivo/, { anexo: "foto.jpg" });
  });
});

describe("ferramentas: o relatório e as repetições lidas", () => {
  it("com equipamentos e quem faz: os grupos por equipamento e por quem faz", async () => {
    const { run, store } = build();
    store.setEquip("todo.casa", "Trocar a lâmpada", ["lustre", "sumiu"]);
    store.setExternal("todo.casa", "Trocar a lâmpada", "Eletricista");
    const r = JSON.parse(await run("relatorio", {}));
    assert.deepEqual(r.por_equipamento, [{ nome: "Lustre", pendentes: 1 }], "o equipamento que saiu do InventarIA não conta");
    assert.deepEqual(r.quem_faz, [{ nome: "Nós mesmos", pendentes: 2 }, { nome: "Serviço externo", pendentes: 1, quem: "Eletricista" }]);
  });

  it("a busca nas repetições; a concluída que volta com o prazo seguinte", async () => {
    const { run, recurring } = build();
    recurring.setRule({ entity_id: "todo.casa", uid: "c3", summary: "Varrer", tipo: "semana", dias: [1] });
    recurring.setRule({ entity_id: "todo.casa", uid: "c1", summary: "Regar as plantas", days: 3 });
    const ruleDef = Object.values(recurring.rules).find((r) => r.uid === "c3");
    ruleDef.reopen_at = local(2026, 11, 9).getTime();
    ruleDef.next_due = "2026-11-09";
    const found = JSON.parse(await run("repeticoes", { busca: "varrer" }));
    assert.equal(found.total, 1);
    assert.equal(found.repeticoes[0].situacao, "concluída, volta em 2026-11-09 com o prazo 2026-11-09");
    const sight = JSON.parse(await run("tarefas", { lista: "Casa", situacao: "concluidas" }));
    const v = sight.tarefas.find((x) => x.texto === "Varrer");
    assert.deepEqual([v.volta_em, v.proximo_prazo], ["2026-11-09", "2026-11-09"]);
  });

  it("repetir_dia_mes: fora de 1 a 31 diz o que vale; 0 ao editar tira a repetição", async () => {
    const { run, falha: failure, recurring } = build();
    await failure("criar_tarefa", { lista: "Casa", texto: "Pagar o condomínio", repetir_dia_mes: 0 }, /^repetir_dia_mes: de 1 a 31\./);
    await run("criar_tarefa", { lista: "Casa", texto: "Pagar o condomínio", repetir_dia_mes: 10 });
    assert.equal(Object.values(recurring.rules).length, 1);
    await failure("editar_tarefa", { lista: "Casa", id: "Pagar o condomínio", repetir_dia_mes: 32 }, /^repetir_dia_mes: de 0 a 31\./);
    await run("editar_tarefa", { lista: "Casa", id: "Pagar o condomínio", repetir_dia_mes: 0 });
    assert.equal(Object.values(recurring.rules).length, 0);
  });

  it("concluir uma de dia fixo com prazo: volta para o próximo dia dela depois do prazo", async () => {
    const { run, recurring } = build();
    recurring.setRule({ entity_id: "todo.casa", uid: "c1", summary: "Regar as plantas", tipo: "semana", dias: [3] });
    const r = await run("concluir_tarefa", { id: "todo.casa:c1" });
    assert.match(r, /Repete toda quarta: volta sozinha para 2026-11-11\./);
    recurring.setRule({ entity_id: "todo.casa", uid: "c2", summary: "Trocar a lâmpada", tipo: "mes", dia: 20 });
    assert.match(await run("concluir_tarefa", { id: "todo.casa:c2" }), /Repete todo dia 20: volta sozinha para 2026-11-20\./, "sem prazo: o próximo dia dela depois de hoje");
  });
});
