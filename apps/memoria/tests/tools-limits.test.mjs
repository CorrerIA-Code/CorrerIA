// As ferramentas do CorrerIA (ai/tools.js), nos cantos: o nome que é o começo de outro, o campo que veio vazio, o primeiro e o último dia de um período, a
// folha do tamanho do limite e o trecho que é uma linha inteira. Uma casa inventada, às 10:30 de domingo, 20/12/2026.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { ToolError, callTool, knowsInv } from "../rootfs/app/ai/tools.js";
import { MAX_TEXT, Store } from "../rootfs/app/data/store.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

const NOW = new Date(2026, 11, 20, 10, 30);
const ago = (n, h = 10, min = 30, s = 0, ms = 0) => new Date(2026, 11, 20 - n, h, min, s, ms).getTime();
const block = (id, name, order, extra = {}) => ({ id, name, color: "azul", paper: "pautado", periods: [], times: [], order, created: ago(90), updated: ago(90), ...extra });
const page = (id, b, text, extra = {}) => ({ id, block: b, text, times: [], created: ago(60), updated: ago(60), ...extra });

let store;
beforeEach(() => {
  store = new Store(tmpDir("memoria-ferr-"), fakeLog());
  store.data = { version: 1, periods: { manha: "05:00", tarde: "12:00", noite: "18:00" }, app: {}, categories: [], blocks: [], pages: [], marks: {}, wifi: {} };
});
const puts = (blocks, pages = [], rest = {}) => void Object.assign(store.data, { blocks, pages, ...rest });
const run = (name, args = {}, ctx = {}) => callTool(name, args, { store, now: NOW, ...ctx });
const asks = (name, args, ctx) => JSON.parse(run(name, args, ctx).texto);
/** O recado de uma ferramenta que recusou; outro erro qualquer é uma falha do teste. */
const refusal = (fn) => {
  try {
    fn();
  } catch (err) {
    assert.ok(err instanceof ToolError, err.stack);
    return err.message;
  }
  return null;
};
const inv = { rooms: true, equips: true, comodos: [{ id: "sala", nome: "Sala" }, { id: "coz", nome: "Cozinha" }], itens: [{ id: "tv", nome: "TV", comodo: "sala" }] };

describe("achar pelo nome", () => {
  it("o nome inteiro ganha de um que só começa igual, e o começo ganha do que tem a palavra no meio", () => {
    puts([block("b1", "Mercado do Beto", 0), block("b2", "Mercado", 1), block("b3", "Itens da reforma", 2), block("b4", "Reforma da cozinha", 3)]);
    assert.deepEqual(["mercado", "refor", "itens", "do beto"].map((b) => asks("ler_bloco", { bloco: b }).id), ["b2", "b4", "b3", "b1"]);
  });

  it("dois blocos com o nome parecido: a resposta diz quais são, mesmo havendo arquivados", () => {
    puts([block("b1", "Mercado do Beto", 0), block("b2", "Mercado da Ana", 1), block("b3", "Viagem", 2, { archived: ago(5) })]);
    assert.equal(refusal(() => run("ler_bloco", { bloco: "mercado" })), "Mais de um bloco com esse nome: Mercado do Beto (b1), Mercado da Ana (b2). Use o id.");
    assert.equal(asks("ler_bloco", { bloco: "viagem" }).id, "b3", "o arquivado, quando só ele serve");
  });

  it("o número da folha vai de 1 à última", () => {
    puts([block("b1", "Mercado", 0)], [page("p1", "b1", "Um"), page("p2", "b1", "Dois", { created: ago(50) })]);
    const reads = (args) => asks("ler_folha", args).titulo;
    assert.deepEqual([reads({ bloco: "b1", numero: 1 }), reads({ bloco: "b1", numero: 2 }), reads({ bloco: "b1", numero: -1 }), reads({ bloco: "b1", numero: " 2 " })], ["Um", "Dois", "Dois", "Dois"]);
    for (const numero of [0, 3, -2, 1.5, "dois"]) assert.equal(refusal(() => reads({ bloco: "b1", numero })), "O bloco Mercado tem 2 folhas: numero de 1 a 2 (-1 é a última).", String(numero));
  });

  it("um campo que veio vazio é como se não tivesse vindo", () => {
    puts([block("b1", "Mercado", 0)], [page("p1", "b1", "Café")]);
    assert.equal(asks("ler_folha", { folha: "", bloco: "b1", numero: 1 }).id, "p1");
    assert.equal(refusal(() => run("ler_folha", { folha: " ", bloco: "" })), "Diga a folha: o id (folha) ou o bloco e o número (numero).");
    assert.equal(asks("resumo", { comodo: "", equipamento: " " }).blocos.length, 1);
    assert.equal(asks("buscar", { texto: "", bloco: "", categoria: "", de: "", ate: "" }).encontradas, 1);
    assert.match(run("editar_folha", { folha: "p1", texto: "Chá", mover_para: "" }).texto, /^Alterada \(o texto\)/);
  });
});

describe("o InventarIA", () => {
  const off = (kind) => `${kind} do InventarIA está desligado em Mais › Configurações › Integrações › InventarIA.`;

  it("sem ele, pedir um cômodo ou um equipamento diz o que está desligado", () => {
    puts([block("b1", "Mercado", 0)]);
    for (const none of [null, { rooms: false, equips: false }]) {
      assert.equal(refusal(() => run("resumo", { comodo: "Sala" }, { inv: none })), off("Cômodos"));
      assert.equal(refusal(() => run("resumo", { equipamento: "TV" }, { inv: none })), off("Equipamentos"));
      assert.equal(refusal(() => run("editar_bloco", { bloco: "b1", comodos: ["Sala"] }, { inv: none })), off("Cômodos"));
      assert.equal(refusal(() => run("editar_bloco", { bloco: "b1", equipamentos: [] }, { inv: none })), off("Equipamentos"));
    }
  });

  it("um cômodo que não existe: a resposta traz os que existem; um equipamento, onde procurar", () => {
    puts([block("b1", "Mercado", 0)]);
    assert.equal(refusal(() => run("resumo", { comodo: "Porão" }, { inv })), "Cômodo não encontrado: Porão. Os cômodos: Sala, Cozinha.");
    assert.equal(refusal(() => run("resumo", { equipamento: "Geladeira" }, { inv })), "Equipamento não encontrado: Geladeira. Veja os nomes no InventarIA (inventario_buscar_itens).");
  });

  it("só vale ler o InventarIA de novo quando o que se pediu não está na última leitura", () => {
    assert.deepEqual([knowsInv(inv, null), knowsInv(inv, { comodo: "Sala", equipamentos: ["TV"] }), knowsInv(inv, { comodo: "Porão" }), knowsInv(inv, { equipamentos: ["TV", "Rádio"] })], [true, true, false, false]);
    assert.deepEqual([knowsInv(null, { comodo: "Porão" }), knowsInv({ ...inv, equips: false }, { equipamento: "Rádio" })], [true, true], "desligado, não há o que ler");
  });
});

describe("o resumo", () => {
  it("os blocos e as categorias saem na ordem da casa, com os arquivados no fim; no empate, o bloco mais antigo e a categoria pelo nome", () => {
    const cat = (id, name, order) => ({ id, name, color: "azul", order, created: 1, updated: 1 });
    puts([block("b1", "Viagem", 3), block("b2", "Festa", 1, { created: ago(10) }), block("b3", "Mercado", 1, { created: ago(20) }), block("b4", "Antigo", 0, { archived: ago(1) }), block("b5", "Ideias", 2)], [], { categories: [cat("c1", "Trabalho", 2), cat("c2", "Estudos", 1), cat("c3", "Casa", 1)] });
    const r = asks("resumo", { arquivados: true });
    assert.deepEqual(r.blocos.map((b) => b.nome), ["Mercado", "Festa", "Ideias", "Viagem", "Antigo"]);
    assert.deepEqual(r.categorias.map((c) => c.nome), ["Casa", "Estudos", "Trabalho"]);
  });

  it("o título de 120 letras vai inteiro; um a mais, com reticências; sem horário na folha, nada se diz dele", () => {
    puts([block("b1", "Mercado", 0)], [page("p1", "b1", "x".repeat(120)), page("p2", "b1", "y".repeat(121), { created: ago(50), times: ["07:00"] })]);
    const [a, b] = asks("resumo").blocos[0].ultimas;
    assert.deepEqual([a.titulo, "horarios" in a, b.titulo, b.horarios], ["x".repeat(120), false, `${"y".repeat(119)}…`, "07:00"]);
    assert.equal("horarios" in asks("ler_bloco", { bloco: "b1" }).folhas[0], false);
  });

  it("parados há N dias: conta a última mudança de uma folha, ou a do próprio bloco sem folhas, e entra no dia exato", () => {
    puts([block("b1", "Mercado", 0), block("b2", "Vazio", 1, { updated: ago(8) }), block("b3", "Ideias", 2)], [page("p1", "b1", "Café", { updated: ago(3) }), page("p2", "b3", "Praia", { updated: ago(20) })]);
    const idle = (n) => asks("resumo", { parados_ha_dias: n }).blocos.map((b) => [b.nome, b.parado_ha_dias]);
    assert.deepEqual([idle(3), idle(4), idle(8), idle(9), idle(20), idle(21)], [[["Mercado", 3], ["Vazio", 8], ["Ideias", 20]], [["Vazio", 8], ["Ideias", 20]], [["Vazio", 8], ["Ideias", 20]], [["Ideias", 20]], [["Ideias", 20]], []]);
  });

  it("os limites de cada número são aceitos, e o que passa deles não", () => {
    puts([block("b1", "Mercado", 0)], [page("p1", "b1", "Café")]);
    for (const n of [1, 3650]) assert.ok(asks("resumo", { parados_ha_dias: n }));
    for (const n of [0, 3651, 1.5]) assert.equal(refusal(() => run("resumo", { parados_ha_dias: n })), "parados_ha_dias vai de 1 a 3650 (dias).");
    for (const n of [1, 200]) assert.equal(asks("buscar", { limite: n }).encontradas, 1);
    for (const n of [0, 201]) assert.equal(refusal(() => run("buscar", { limite: n })), "limite: de 1 a 200.");
    for (const n of [2000, 2100]) assert.equal(asks("indicadores", { ano: n }).ano, n);
    for (const n of [1999, 2101, "2026"]) assert.equal(refusal(() => run("indicadores", { ano: n })), "ano: use 4 números, como 2026.");
  });
});

it("buscar num período: do primeiro instante do primeiro dia ao último do último, pela escrita ou pela mudança", () => {
  const [first, last] = [new Date(2026, 11, 10).getTime(), new Date(2026, 11, 10, 23, 59, 59, 999).getTime()];
  const at = (id, created, updated) => page(id, "b1", id, { created, updated });
  puts([block("b1", "Mercado", 0)], [at("escrita no começo", first, ago(1)), at("escrita no fim", last, ago(1)), at("mudada no começo", ago(60), first), at("mudada no fim", ago(60), last), at("antes", ago(60), first - 1), at("depois", last + 1, ago(1)), at("em volta", ago(60), ago(1))]);
  assert.deepEqual(asks("buscar", { de: "2026-12-10", ate: "2026-12-10" }).folhas.map((f) => f.titulo).sort(), ["escrita no começo", "escrita no fim", "mudada no começo", "mudada no fim"]);
});

describe("ler um bloco grande", () => {
  it("cabem 40 mil letras, com a última; as folhas que não cabem vão só com o título, e cada uma tem o seu número", () => {
    const sheet = (id, n, day) => page(id, "b1", id.padEnd(n, "x"), { created: ago(day) });
    puts([block("b1", "Diário", 0)], [sheet("p1", 10, 30), sheet("p2", 20000, 20), sheet("p3", 20000, 10)]);
    const r = asks("ler_bloco", { bloco: "b1" });
    assert.deepEqual([r.com_texto, r.folhas.map((f) => [f.n, f.id, (f.texto || "").length])], [2, [[1, "p1", 0], [2, "p2", 20000], [3, "p3", 20000]]]);
  });

  it("a folha de 40 mil letras vai inteira, e quem a leu assim não passa por cima do que foi escrito depois", () => {
    puts([block("b1", "Diário", 0)], [page("p1", "b1", "x".repeat(40000))]);
    const text = asks("ler_bloco", { bloco: "b1" }, { pessoa: "Ana" }).folhas[0].texto;
    assert.equal(text, "x".repeat(40000));
    store.savePage({ id: "p1", text: `${text}\ndo Beto` });
    assert.match(refusal(() => run("editar_folha", { folha: "p1", texto: "da Ana" }, { pessoa: "Ana" })), /^A folha mudou depois que você leu/);
    assert.equal(store.page("p1").text, `${text}\ndo Beto`);
  });
});

describe("escrever", () => {
  it("uma folha do tamanho do limite é gravada inteira; uma letra a mais é recusada, e nada muda", () => {
    puts([block("b1", "Diário", 0)], [page("p1", "b1", "Café")]);
    const too = `A folha ficaria grande demais (${MAX_TEXT + 1} letras; o máximo é ${MAX_TEXT}). Crie outra folha.`;
    const [fits, over] = ["x".repeat(MAX_TEXT), "x".repeat(MAX_TEXT + 1)];
    run("nova_folha", { bloco: "b1", texto: fits });
    assert.equal(store.data.pages.at(-1).text, fits);
    assert.equal(refusal(() => run("nova_folha", { bloco: "b1", texto: over })), too);
    assert.equal(refusal(() => run("editar_folha", { folha: "p1", texto: over })), too);
    assert.equal(store.page("p1").text, "Café");
    run("editar_folha", { folha: "p1", texto: fits });
    assert.deepEqual([store.page("p1").text, store.data.pages.length], [fits, 2]);
  });

  it("apagar um trecho: a linha inteira leva a quebra dela; um pedaço de linha, não", () => {
    puts([block("b1", "Mercado", 0)], [page("p1", "b1", "")]);
    const without = (text, piece) => {
      store.data.pages = [page("p1", "b1", text)];
      run("editar_folha", { folha: "p1", trocar: piece, por: "" });
      return store.page("p1").text;
    };
    const list = "Pão de forma\nLeite\nOvos";
    assert.deepEqual([without(list, "Pão de forma"), without(list, "Leite"), without(list, "Ovos")], ["Leite\nOvos", "Pão de forma\nOvos", "Pão de forma\nLeite"]);
    assert.deepEqual([without(list, "Pão "), without(list, " de forma"), without(list, "ite"), without("Um só texto", " só")], ["de forma\nLeite\nOvos", "Pão\nLeite\nOvos", "Pão de forma\nLe\nOvos", "Um texto"]);
  });

  it("mudar só o horário de uma folha não guarda uma versão do texto, que é o mesmo; trocar o texto guarda", () => {
    puts([block("b1", "Mercado", 0)], [page("p1", "b1", "Café", { updated: NOW.getTime() })]);
    run("editar_folha", { folha: "p1", horarios: ["07:00"] });
    assert.equal(store.guardados.folhas.has("p1"), false);
    run("editar_folha", { folha: "p1", texto: "Chá" });
    assert.deepEqual(store.versoesDaFolha("p1").map((v) => v.text), ["Café"]);
  });

  it("marcar no Agora: o nome inteiro da linha ganha de outro que o contém", () => {
    puts([block("b1", "Mercado", 0, { times: ["08:00"] })], [page("p1", "b1", "☐ Leite de coco\n☐ Leite\n☐ Pão")]);
    assert.match(run("marcar_no_agora", { linha: "leite" }).texto, /^Marcada no Agora: Leite \(/);
    assert.match(run("marcar_no_agora", { linha: "coco" }).texto, /^Marcada no Agora: Leite de coco \(/);
    assert.match(run("marcar_no_agora", { linha: "3" }).texto, /^Marcada no Agora: Pão \(.* 3 de 3 marcadas\.$/);
  });

  it("ligar os cômodos e os equipamentos do InventarIA liga mesmo, e desligar tira", () => {
    run("mudar_opcoes", { usar_comodos: true, usar_equipamentos: true, usar_bens: true });
    assert.deepEqual([store.data.app.rooms_on, store.data.app.equips_on, store.data.app.bens_on], [true, true, true]);
    run("mudar_opcoes", { usar_comodos: false, usar_equipamentos: false });
    assert.deepEqual(store.data.app, { bens_on: true });
  });

  it("repetir uma semana do cardápio: vale qualquer dia dela, do primeiro ao último", () => {
    for (const dia of ["2026-12-13", "2026-12-19"]) {
      puts([block("b1", "Jantar", 0, { cardapio: true, menu: { "2026-12-15": { txt: "Pizza" } } })]);
      assert.equal(run("mudar_cardapio", { repetir: dia }).texto, "Repetida a semana de 13/12/2026 a 19/12/2026: 22/12/2026: Pizza.", dia);
      assert.deepEqual(store.block("b1").menu["2026-12-22"], { txt: "Pizza" });
    }
    assert.match(refusal(() => run("mudar_cardapio", { repetir: "2026-12-12" })), /^Nada guardado nessa semana\./);
  });
});
