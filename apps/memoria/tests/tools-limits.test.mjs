// Os limites das ferramentas do CorrerIA: o primeiro e o último número que valem, o campo em branco, o nome que serve a dois, a folha do tamanho
// máximo e o dia da ponta de um período. A casa inventada (Ana e Beto, tests/fixtures/home.mjs), o relógio parado em 8/11/2026, 10h30.
import { test, mock, before, after } from "node:test";
import assert from "node:assert/strict";
import { Store } from "../rootfs/app/data/store.js";
import { callTool, knowsInv, ToolError } from "../rootfs/app/ai/tools.js";
import { home } from "./fixtures/home.mjs";
import { tmpDir, fakeLog, stashes } from "./_helpers.mjs";

const NOW = new Date(2026, 10, 8, 10, 30);
const DAY = 86400000;
before(() => mock.timers.enable({ apis: ["Date"], now: NOW.getTime() }));
after(() => mock.timers.reset());

function house(touches) {
  const dir = tmpDir();
  const data = home(NOW.getTime());
  if (touches) touches(data);
  stashes(dir, "dados", data);
  return new Store(dir, fakeLog());
}
const run = (store, name, args = {}, ctx = {}) => callTool(name, args, { store, now: NOW, ...ctx });
const read = (store, name, args, ctx) => JSON.parse(run(store, name, args, ctx).texto);
const bad = (store, name, args, re, ctx) => assert.throws(() => run(store, name, args, ctx), (err) => err instanceof ToolError && re.test(err.message), JSON.stringify(args).slice(0, 80));
const sheet = (id, block, text, more = {}) => ({ id, block, text, times: [], created: NOW.getTime() - DAY, updated: NOW.getTime() - DAY, ...more });
const block = (id, name, more = {}) => ({ id, name, color: "azul", paper: "pautado", periods: [], times: [], order: 9, created: 1, updated: 1, ...more });
const INV = { rooms: true, equips: true, comodos: [{ id: "c1", nome: "Sala" }], itens: [{ id: "i1", nome: "TV" }], juntados: new Map() };

test("os blocos e as categorias na ordem da pessoa", () => {
  const store = house((d) => {
    d.blocks.reverse();
    d.blocks.push(block("novo", "Novo", { order: 2, created: NOW.getTime() }), block("antigo", "Antigo", { order: 2, created: 5 }));
    d.categories.reverse();
    d.categories.push({ id: "cz", name: "Zebra", color: "azul", order: 1 }, { id: "ca", name: "Água", color: "azul", order: 1 });
  });
  const r = read(store, "resumo", {});
  assert.deepEqual(r.blocos.map((b) => b.nome), ["Mercado", "Reforma da cozinha", "Antigo", "Inglês", "Novo", "Ideias soltas"]);
  assert.deepEqual(r.categorias.map((c) => c.nome), ["Casa", "Água", "Estudos", "Zebra"]);
});

test("o nome inteiro vale mais que um começo, e um começo mais que um pedaço", () => {
  const store = house((d) => d.blocks.push(block("b5", "Mercado da Ana"), block("b6", "As ideias")));
  assert.equal(read(store, "ler_bloco", { bloco: "mercado" }).nome, "Mercado");
  assert.equal(read(store, "ler_bloco", { bloco: "ideias" }).nome, "Ideias soltas");
});

test("o nome que serve a dois não é procurado nos arquivados", () => {
  const store = house((d) => d.blocks.push(block("b5", "Mercado da Ana"), block("b6", "Mercado velho", { archived: 5 })));
  bad(store, "ler_bloco", { bloco: "merc" }, /^Mais de um bloco com esse nome/);
  assert.equal(read(store, "ler_bloco", { bloco: "velho" }).nome, "Mercado velho");
});

test("os cômodos e os equipamentos sem o InventarIA, ou com um nome que não há", () => {
  const store = house();
  for (const args of [{ comodo: "Sala" }, { equipamento: "TV" }]) bad(store, "resumo", args, /InventarIA/);
  for (const args of [{ nome: "Casa", comodos: ["Sala"] }, { nome: "Casa", equipamentos: ["TV"] }]) bad(store, "novo_bloco", args, /InventarIA/);
  bad(store, "resumo", { comodo: "Porão" }, /^Cômodo não encontrado: Porão\. Os cômodos: Sala\.$/, { inv: INV });
  bad(store, "resumo", { equipamento: "Rádio" }, /^Equipamento não encontrado: Rádio\. Veja os nomes no InventarIA/, { inv: INV });
  for (const [inv, args, knows] of [[INV, null, true], [INV, { comodo: "Sala" }, true], [INV, { comodo: "Porão" }, false], [null, { comodo: "Porão" }, true]]) assert.equal(knowsInv(inv, args), knows, JSON.stringify(args));
});

test("um campo em branco é como se não viesse", () => {
  const store = house();
  assert.equal(read(store, "resumo", { comodo: " ", equipamento: " " }).blocos.length, 4);
  assert.equal(read(store, "buscar", { texto: "café", bloco: " ", categoria: " ", de: " ", ate: " " }).encontradas, 1);
  bad(store, "ler_folha", { folha: " " }, /^Diga a folha/);
  bad(store, "ler_folha", { bloco: " " }, /^Diga a folha/);
  run(store, "editar_folha", { folha: "pg000000001", texto: "Outra", mover_para: " " });
  assert.equal(store.page("pg000000001").block, "mercado0001");
});

test("a última folha existe, e a seguinte não", () => {
  const store = house();
  assert.equal(read(store, "ler_folha", { bloco: "Mercado", numero: 2 }).id, "pg000000002");
  bad(store, "ler_folha", { bloco: "Mercado", numero: 3 }, /tem 2 folhas: numero de 1 a 2/);
});

test("quantas folhas a busca devolve: de 1 a 200", () => {
  const store = house();
  for (const limite of [1, 200, "1"]) assert.ok(read(store, "buscar", { texto: "pão", limite }).mostrando >= 1, String(limite));
  for (const limite of [0, 201, "1e1", 1.5, ""]) bad(store, "buscar", { texto: "pão", limite }, /^limite: de 1 a 200/);
});

test("uma folha de 50.000 letras entra inteira; com uma a mais, não", () => {
  const store = house();
  const long = (n) => `${"a".repeat(n - 1)}z`;
  for (const [name, args, page] of [["nova_folha", { bloco: "Mercado" }, null], ["editar_folha", { folha: "pg000000003" }, "pg000000003"]]) {
    bad(store, name, { ...args, texto: long(50_001) }, /grande demais \(50001 letras/);
    const r = run(store, name, { ...args, texto: long(50_000) });
    const saved = store.page(page || r.events.find((e) => e.page).page.id);
    assert.deepEqual([saved.text.length, saved.text.at(-1)], [50_000, "z"], name);
  }
});

test("o trecho achado: do começo, quando ele está perto; e o título de até 120 letras inteiro", () => {
  const store = house((d) => {
    for (const [n, at] of [80, 81].entries()) d.pages.push(sheet(`pg10000000${n}`, "ideias00001", `Título ${n}\n${"b".repeat(at - 1)} jabuticaba ${"c".repeat(200)}`));
    for (const n of [120, 121]) d.pages.push(sheet(`pg20000000${n}`, "ideias00001", `${"t".repeat(n - 9)} graviola`));
  });
  const found = Object.fromEntries(read(store, "buscar", { texto: "jabuticaba" }).folhas.map((f) => [f.titulo, f.trecho[0]]));
  assert.deepEqual(found, { "Título 0": "b", "Título 1": "…" });
  assert.deepEqual(read(store, "buscar", { texto: "graviola" }).folhas.map((f) => [f.titulo.length, f.titulo.endsWith("…")]).sort(), [[120, false], [120, true]].map(([n, cut]) => [n, cut]));
});

test("há quantos dias um bloco está parado", () => {
  const ago = (n) => NOW.getTime() - n * DAY;
  const store = house((d) => {
    d.blocks = [block("b1", "Folha só criada"), block("b2", "Sem folhas, mudado", { updated: ago(6) }), block("b3", "Sem folhas, criado", { updated: 0, created: ago(5) }), block("b4", "Sem data", { updated: 0, created: 0 }), block("b5", "Mexido", { updated: ago(90) })];
    d.pages = [sheet("p1", "b1", "a", { created: ago(7), updated: 0 }), sheet("p5", "b5", "a", { created: ago(50), updated: ago(4) })];
  });
  const idle = (n) => Object.fromEntries(read(store, "resumo", { parados_ha_dias: n }).blocos.map((b) => [b.nome, b.parado_ha_dias]));
  assert.deepEqual(idle(1), { "Folha só criada": 7, "Sem folhas, mudado": 6, "Sem folhas, criado": 5, Mexido: 4 });
  assert.deepEqual(Object.keys(idle(6)), ["Folha só criada", "Sem folhas, mudado"]);
  assert.deepEqual(idle(3650), {});
  for (const n of [0, 3651, 1.5]) bad(store, "resumo", { parados_ha_dias: n }, /^parados_ha_dias vai de 1 a 3650/);
});

test("os arquivados vêm depois dos outros, e a folha sem horário não diz nenhum", () => {
  const store = house((d) => {
    d.blocks[0].archived = 5;
    delete d.pages[2].times;
  });
  const r = read(store, "resumo", { arquivados: true });
  assert.deepEqual(r.blocos.map((b) => b.nome), ["Reforma da cozinha", "Inglês", "Ideias soltas", "Mercado"]);
  const sheets = Object.fromEntries(r.blocos.flatMap((b) => b.ultimas).map((f) => [f.id, f.horarios]));
  assert.deepEqual([sheets.pg000000001, sheets.pg000000002, sheets.pg000000003], [undefined, "09:00", undefined]);
  for (const name of ["Mercado", "Reforma"]) assert.equal("horarios" in read(store, "ler_bloco", { bloco: name }).folhas[0], false, name);
});

test("a busca por dias conta o primeiro e o último inteiros", () => {
  const [start, end] = [new Date(2026, 9, 5).getTime(), new Date(2026, 9, 6).getTime() - 1];
  const far = new Date(2026, 5, 1).getTime();
  const store = house((d) => {
    d.pages = [["cedo", start, far], ["tarde", end, far], ["mudada cedo", far, start], ["mudada tarde", far, end], ["de antes", start - 1, start - 1], ["de depois", end + 1, end + 1]]
      .map(([text, created, updated], i) => sheet(`p${i}`, "mercado0001", text, { created, updated }));
  });
  assert.deepEqual(read(store, "buscar", { de: "2026-10-05", ate: "2026-10-05" }).folhas.map((f) => f.titulo).sort(), ["cedo", "mudada cedo", "mudada tarde", "tarde"]);
  bad(store, "buscar", { de: "2026-10-06", ate: "2026-10-05" }, /vem antes do começo/);
});

test("quanto texto cabe ao ler um bloco", () => {
  const sizes = (...list) => house((d) => (d.pages = list.map((n, i) => sheet(`p${i}`, "mercado0001", "a".repeat(n), { created: 100 + i }))));
  const of = (store) => read(store, "ler_bloco", { bloco: "Mercado" }, { pessoa: "Ana" });
  const two = of(sizes(10_000, 30_000));
  assert.deepEqual([two.com_texto, two.folhas.map((f) => f.n)], [2, [1, 2]]);
  assert.equal(of(sizes(10_001, 30_000)).com_texto, 1);
  for (const [n, cut] of [[40_000, false], [40_001, true]]) assert.equal(/continua: leia com/.test(of(sizes(n)).folhas[0].texto), cut, String(n));
});

test("só a folha lida inteira protege o que a pessoa escreveu depois", () => {
  for (const [sizes, id, warns] of [[[40_000], "p0", true], [[40_001], "p0", false], [[5, 45_000], "p0", false]]) {
    const store = house((d) => (d.pages = sizes.map((n, i) => sheet(`p${i}`, "mercado0001", "a".repeat(n), { created: 100 + i }))));
    read(store, "ler_bloco", { bloco: "Mercado" }, { pessoa: "Ana" });
    store.savePage({ id, text: "o que a Ana escreveu na tela" });
    const edit = () => run(store, "editar_folha", { folha: id, texto: "da IA" }, { pessoa: "Ana" });
    if (warns) assert.throws(edit, ToolError);
    else edit();
    assert.equal(store.page(id).text, warns ? "o que a Ana escreveu na tela" : "da IA", sizes.join());
  }
});

test("o trecho que sai leva a linha só quando é a linha inteira", () => {
  const of = (trocar) => {
    const store = house((d) => (d.pages = [sheet("p1", "mercado0001", "Lista\nPão branco\nOvos")]));
    run(store, "editar_folha", { folha: "p1", trocar });
    return store.page("p1").text;
  };
  assert.deepEqual(["Lista", "Pão branco", "Ovos", "Pão", "branco", "vos"].map(of), ["Pão branco\nOvos", "Lista\nOvos", "Lista\nPão branco", "Lista\n branco\nOvos", "Lista\nPão \nOvos", "Lista\nPão branco\nO"]);
});

test("mudar só o horário não guarda uma versão do texto", () => {
  const store = house();
  run(store, "editar_folha", { folha: "pg000000003", horarios: ["08:00"] });
  assert.deepEqual(store.versoesDaFolha("pg000000003"), []);
  run(store, "editar_folha", { folha: "pg000000003", texto: "Outro" });
  assert.equal(store.versoesDaFolha("pg000000003").length, 1);
});

test("marcar no Agora: pelo número como ele aparece, ou pelo nome inteiro", () => {
  const marks = (linha) => {
    const store = house((d) => (d.pages = [sheet("p1", "mercado0001", "Hoje\n☐ Pão\n☐ Pão integral\n☐ 9 ovos", { times: ["10:00"] })]));
    run(store, "marcar_no_agora", { linha });
    return Object.values(store.data.marks)[0].lines;
  };
  assert.deepEqual([["2", "Pão integral"], ["pão", "Pão"], ["ovos", "9 ovos"]].map(([x]) => marks(x)), [["Pão integral"], ["Pão"], ["9 ovos"]]);
  for (const linha of ["02", "9", "0"]) assert.throws(() => marks(linha), (e) => e instanceof ToolError && /^Linha não encontrada/.test(e.message), linha);
});

test("ligar os cômodos, os equipamentos e os bens", () => {
  const store = house();
  for (const [key, field] of [["usar_comodos", "rooms_on"], ["usar_equipamentos", "equips_on"], ["usar_bens", "bens_on"]]) {
    run(store, "mudar_opcoes", { [key]: true });
    assert.equal(store.data.app[field], true, key);
    run(store, "mudar_opcoes", { [key]: false });
    assert.ok(!store.data.app[field], key);
  }
});

test("a semana do cardápio a repetir se acha pelo primeiro e pelo último dia dela", () => {
  const kept = { "2026-11-02": { txt: "Sopa" } };
  const make = () => house((d) => Object.assign(d.blocks[0], { cardapio: true, menu: { ...kept } }));
  const week = read(make(), "cardapio", {}).blocos[0].semanas_guardadas;
  assert.deepEqual(week, ["2026-11-01 a 2026-11-07"]);
  for (const repetir of ["2026-11-01", "2026-11-07"]) assert.match(run(make(), "mudar_cardapio", { repetir }).texto, /^Repetida a semana de 01\/11\/2026 a 07\/11\/2026: .*Sopa/, repetir);
  for (const repetir of ["2026-10-31", "2026-11-08"]) bad(make(), "mudar_cardapio", { repetir }, /^Nada guardado nessa semana/);
});

test("o ano da casa: de 2000 a 2100", () => {
  const store = house();
  for (const ano of [2000, 2100]) assert.equal(typeof read(store, "indicadores", { ano }), "object");
  for (const ano of [1999, 2101, 2026.5]) bad(store, "indicadores", { ano }, /^ano: use 4 números/);
});
