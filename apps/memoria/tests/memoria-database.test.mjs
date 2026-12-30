// O banco SQLite do MemorIA (data/tables.js, data/store.js e o Baixar banco de dados do servidor): o que vai para ele, as visões que o Excel e o Power BI
// leem, o que não vai junto (a senha do Wi-Fi, os Só eu vejo dos outros) e a casa que volta quando ele estraga. O módulo em si está no
// database.test.mjs. Uma casa inventada (Ana e Beto).
import { describe, it, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Store } from "../rootfs/app/data/store.js";
import { appDatabase } from "../rootfs/app/data/tables.js";
import { Database } from "../rootfs/app/shared/database.js";
import { databaseFor } from "../rootfs/app/services/private.js";
import { History } from "../rootfs/app/data/history.js";
import { AiUsage } from "../rootfs/app/shared/usage.js";
import { itemKey } from "../rootfs/app/services/chart-data.js";
import { listVersions } from "../rootfs/app/data/data.js";
import { until, close, enable } from "./_server.mjs";
import { home } from "./fixtures/home.mjs";
import { fakeLog, kept, tmpDir } from "./_helpers.mjs";

after(close);
const { DatabaseSync } = process.getBuiltinModule("node:sqlite");
const DAY = 86400000;
const T0 = new Date(2026, 11, 20, 10, 0).getTime();
const PASSWORD = "cafe-quente-da-ana";
/** Uma casa com um pouco de tudo o que o MemorIA guarda, nos arquivos de antes. */
function files(dir = tmpDir("memoria-banco-")) {
  const d = home(T0);
  const [grocery, renovation] = d.blocks;
  Object.assign(grocery, { owner: "Ana", dur: 60 });
  Object.assign(renovation, { so: "u-beto", archived: T0 - DAY });
  d.pages[0].text = "Lista da semana\n☐ Café\n☑ Pão";
  const now = Date.now();
  d.marks = { pg000000001: { at: new Date(now - 3600000).toISOString().slice(0, 16), lines: ["Café"] } };
  d.wifi = { pg000000005: { rede: "Casa da Ana", senha: PASSWORD, oculta: false } };
  const secret = { id: "pg0segredo01", block: "blsegredo001", text: "O segredo do Beto", times: [], created: T0, updated: T0 };
  const docs = {
    memoria: d,
    apagados: {
      versao: 1,
      itens: [
        { tipo: "folha", em: now - DAY, bloco: { id: "mercado0001", name: "Mercado" }, folhas: [{ id: "pgapagada001", block: "mercado0001", text: "Feira\nBanana", times: [] }], marcas: {} },
        { tipo: "bloco", em: now - 2 * DAY, bloco: { id: "blsegredo001", name: "Presente", so: "u-beto" }, folhas: [secret, { ...secret, id: "pg0segredo02" }], marcas: {} },
      ],
    },
    folhas_antes: { versao: 1, folhas: { pg000000001: [{ em: T0 - DAY, text: "Lista" }], pg000000003: [{ em: T0, text: "O orçamento do Beto" }], pg0segredo01: [{ em: T0, text: "O rascunho do segredo" }] } },
    historico_edicoes: { versao: 1, desde: "2026-12-01", dias: { "2026-12-19": { "mercado0001|Ana": 2, "reforma0001|Beto": 1 } }, marcas: { "2026-12-19": ["mercado0001", "reforma0001"] }, vistos: { dia: "", lista: [] } },
    historico_checks: { versao: 1, desde: "2026-12-01", itens: { [itemKey("pg000000001", "Pão")]: { b: "mercado0001", d: "2026-12-10", f: "2026-12-19" }, "pg000000003:x": { b: "reforma0001", d: "2026-12-10" } } },
    uso_ia: { dias: { "2026-12-19": { chamadas: 3, tokens: 1200, segundos: 4.5, erros: 1, cota: 0, custo_usd: 0.0123 } }, ultimas: [{ quando: "2026-12-19T13:00:00.000Z", tipo: "conversa", ia: "correria.claude", resultado: "ok", segundos: 2, tokens: 900, imagens: 0, custo_usd: 0.01 }] },
  };
  for (const [n, x] of Object.entries(docs)) fs.writeFileSync(path.join(dir, `${n}.json`), JSON.stringify(x));
  return { dir, docs };
}
/** O que um programa de banco de dados mostra. */
const look = (file, sql) => {
  const c = new DatabaseSync(file, { readOnly: true });
  try {
    return c.prepare(sql).all().map((r) => ({ ...r }));
  } finally {
    c.close();
  }
};
const overviews = (file) => Object.fromEntries(look(file, "SELECT name FROM sqlite_master WHERE type = 'view'").map(({ name }) => [name, look(file, `SELECT * FROM ${name}`)]));
const downloaded = (bytes) => {
  const f = path.join(tmpDir("memoria-baixado-"), "memoria.db");
  fs.writeFileSync(f, bytes);
  return f;
};
const spoils = (dir, sql) => {
  const c = new DatabaseSync(path.join(dir, "memoria.db"));
  c.exec(sql);
  c.close();
};
const bad = (dir) => fs.readdirSync(dir).filter((f) => /^memoria\.db\.ruim-\d{8}-\d{6}$/.test(f));
const opens = (dir, log = fakeLog()) => {
  const s = new Store(dir, log);
  clearTimeout(s.timer);
  return s;
};

describe("os dados do MemorIA no banco", () => {
  it("tudo passa na primeira abertura, igual, e os arquivos ficam em antes-do-sqlite", () => {
    const { dir, docs } = files();
    const log = fakeLog();
    const s = opens(dir, log);
    const b = appDatabase(dir, fakeLog());
    for (const [n, d] of Object.entries(docs)) assert.deepEqual(b.ler(n === "memoria" ? "dados" : n), d, n);
    assert.deepEqual(fs.readdirSync(dir).sort(), ["antes-do-sqlite", "memoria.db"]);
    assert.deepEqual(fs.readdirSync(path.join(dir, "antes-do-sqlite")).sort(), Object.keys(docs).map((n) => `${n}.json`).sort());
    assert.deepEqual([log.of("warn"), log.of("error"), log.of("info").length], [[], [], 1]);
    assert.equal(JSON.stringify(s.data.blocks), JSON.stringify(docs.memoria.blocks));
    assert.equal(s.guardados.itens.length, 2);
  });

  it("as visões abrem com nomes de gente e batem com os dados", () => {
    const { dir, docs } = files();
    opens(dir);
    const v = overviews(path.join(dir, "memoria.db"));
    assert.deepEqual(Object.keys(v).sort(), ["v_apagados", "v_blocos", "v_categorias", "v_escritas", "v_folhas", "v_folhas_antes", "v_folhas_apagadas", "v_itens_de_marcar", "v_marcas_do_agora", "v_usados_no_agora", "v_uso_ia", "v_uso_ia_pedidos"]);
    assert.deepEqual(v.v_blocos.map((x) => [x.nome, x.categoria, x.de_quem, x.so_uma_pessoa_ve, x.arquivado_em]), [
      ["Mercado", "Casa", "Ana", 0, null],
      ["Reforma da cozinha", "Casa", null, 1, "2026-12-19 10:00:00"],
      ["Inglês", "Estudos", null, 0, null],
      ["Ideias soltas", null, null, 0, null],
    ]);
    assert.deepEqual([v.v_blocos[0].periodos, v.v_blocos[0].minutos_no_agora, v.v_blocos[2].horarios], ['["manha"]', 60, '["19:30"]']);
    assert.deepEqual(v.v_folhas.map((x) => x.texto), docs.memoria.pages.map((p) => p.text));
    assert.deepEqual([v.v_folhas[1].bloco, v.v_folhas[1].titulo, v.v_folhas[1].criada_em], ["Mercado", "Churrasco do Beto", "2026-12-19 10:00:00"]);
    assert.deepEqual(v.v_categorias.map((x) => [x.nome, x.cor, x.inativa]), [["Casa", "menta", 0], ["Estudos", "azul", 0]]);
    assert.deepEqual(v.v_marcas_do_agora, [{ bloco: "Mercado", folha: "Lista da semana", horario: docs.memoria.marks.pg000000001.at.replace("T", " "), marcados: '["Café"]' }]);
    assert.deepEqual(v.v_apagados.map((x) => [x.tipo, x.bloco, x.folhas]), [["folha", "Mercado", 1], ["bloco", "Presente", 2]]);
    assert.deepEqual(v.v_folhas_apagadas.map((x) => [x.bloco, x.titulo, x.texto]), [["Mercado", "Feira", "Feira\nBanana"], ["Presente", "O segredo do Beto", "O segredo do Beto"], ["Presente", "O segredo do Beto", "O segredo do Beto"]]);
    assert.deepEqual(v.v_folhas_antes[0], { folha: "Lista da semana", versao_de: "2026-12-19 10:00:00", texto: "Lista" });
    assert.deepEqual(v.v_escritas, [{ dia: "2026-12-19", bloco: "Mercado", pessoa: "Ana", folhas: 2 }, { dia: "2026-12-19", bloco: "Reforma da cozinha", pessoa: "Beto", folhas: 1 }]);
    assert.deepEqual(v.v_usados_no_agora, [{ dia: "2026-12-19", bloco: "Mercado" }, { dia: "2026-12-19", bloco: "Reforma da cozinha" }]);
    assert.deepEqual(v.v_itens_de_marcar[0], { bloco: "Mercado", folha: "Lista da semana", aberto_desde: "2026-12-10", feito_em: "2026-12-19" });
    assert.deepEqual(v.v_uso_ia, [{ dia: "2026-12-19", pedidos: 3, tokens: 1200, segundos: 4.5, erros: 1, sem_limite: 0, custo_dolar: 0.0123 }]);
    const [p] = v.v_uso_ia_pedidos;
    assert.deepEqual([p.pedido, p.ia, p.resultado, p.custo_dolar], ["conversa", "correria.claude", "ok", 0.01]);
    assert.match(p.quando, /^2026-12-19 \d\d:00:00$/);
    assert.ok(!JSON.stringify(v).includes(PASSWORD), "a senha do Wi-Fi não aparece em nenhuma");
  });

  it("escrever numa folha mexe só na linha dela; o uso da IA e o histórico também ficam no banco", () => {
    const { dir } = files();
    const s = opens(dir);
    s.flush({ version: false });
    s.savePage({ id: "pg000000004", text: "Aula 13" });
    clearTimeout(s.timer);
    assert.equal(s.banco.gravar("dados", s.data), 1);
    const u = new AiUsage({ dir, sensor: "sensor.x", label: "MemorIA", log: fakeLog(), banco: s.banco });
    u.record({ kind: "fotos", entity: "ai_task.casa", input: 400, result: "ok" });
    assert.deepEqual([u.read().ultimas.length, u.summary().hoje.tokens, fs.existsSync(path.join(dir, "uso_ia.json"))], [2, 100, false]);
    // o que não se lê não é gravado por cima
    spoils(dir, "UPDATE uso_ia_dias SET dados = '{'");
    const log = fakeLog();
    const u2 = new AiUsage({ dir, sensor: "sensor.x", label: "MemorIA", log, banco: s.banco });
    assert.deepEqual(u2.read(), {});
    u2.record({ kind: "fotos" });
    assert.match(log.of("warn")[0], /^Uso da IA: o banco estragou/);
  });
});

describe("o banco que não abre", () => {
  const VERSION = (d) => path.join(d, "versoes");
  const withVersion = (dir, name, data) => {
    fs.mkdirSync(VERSION(dir), { recursive: true });
    fs.writeFileSync(path.join(VERSION(dir), `memoria-${name}.json`), JSON.stringify(data));
  };
  const garbage = (dir) => fs.writeFileSync(path.join(dir, "memoria.db"), "não é um banco".repeat(20));

  it("volta sozinho à versão mais nova que abre, com o ruim guardado ao lado e o resto da cópia do dia", () => {
    const { dir, docs } = files();
    opens(dir).dailyBackup();
    const stale = new Date(T0);
    fs.utimesSync(path.join(dir, "memoria-copia.db"), stale, stale);
    const one = { ...docs.memoria, app: { accent: "ouro" } };
    withVersion(dir, "20261221-100000-auto", one);
    withVersion(dir, "20261225-100000-ficou-de-fora", { ...one, blocks: [], pages: [] });
    garbage(dir);
    const log = fakeLog();
    const s = opens(dir, log);
    assert.equal(s.data.app.accent, "ouro", "a que ficou de fora é de outra linha do tempo: não serve");
    assert.equal(s.arquivo.voltou, new Date(2026, 11, 21, 10).toISOString());
    assert.match(log.of("warn")[0], /^Não consegui ler .*memoria\.db: .*Ele ficou guardado em memoria\.db\.ruim-\d{8}-\d{6}\. Abri a versão anterior memoria-20261221-100000-auto\.json\.$/);
    assert.equal(fs.readFileSync(path.join(dir, bad(dir)[0]), "utf8"), "não é um banco".repeat(20));
    assert.deepEqual([kept(dir).app.accent, s.guardados.itens.length, kept(dir, "uso_ia")], ["ouro", 2, docs.uso_ia]);
    assert.equal(s.banco.conferir(), "");
  });

  it("a cópia do dia mais nova que as versões vale mais; sem nenhuma das duas, nada é gravado por cima", () => {
    const { dir } = files();
    const s = opens(dir);
    s.saveBlock({ name: "Só na cópia" });
    s.flush({ version: false });
    s.dailyBackup();
    withVersion(dir, "20261221-100000-auto", home(T0));
    garbage(dir);
    const back = opens(dir);
    assert.ok(back.data.blocks.some((b) => b.name === "Só na cópia"));
    assert.ok(Date.now() - Date.parse(back.arquivo.voltou) < 60000, "a hora da cópia");
    const blank = files().dir;
    opens(blank);
    garbage(blank);
    const v = opens(blank);
    v.saveBlock({ name: "Ana" });
    v.flush();
    assert.deepEqual([v.arquivo.naoAbriu, v.timer, fs.readFileSync(path.join(blank, "memoria.db"), "utf8")], [true, null, "não é um banco".repeat(20)]);
    v.dailyBackup();
    assert.equal(fs.existsSync(path.join(blank, "memoria-copia.db")), false);
    v.replaceAll(home(T0), "antes-de-restaurar");
    assert.deepEqual([kept(blank).blocks.length, bad(blank).length, v.arquivo.falha], [4, 1, ""]);
  });

  it("com um pedaço estragado que ainda deixa ler as folhas, o banco é refeito com elas ao abrir, sem voltar no tempo", () => {
    const { dir, docs } = files();
    opens(dir);
    spoils(dir, "UPDATE escritas SET dados = '{'");
    const log = fakeLog();
    const s = opens(dir, log);
    assert.match(log.of("warn")[0], /memoria\.db: o banco estragou .*Faço outro banco com os dados de agora\.$/);
    assert.deepEqual([s.arquivo.voltou, bad(dir).length, kept(dir).pages.length, kept(dir, "historico_checks")], ["", 1, 6, docs.historico_checks]);
    assert.deepEqual([appDatabase(dir, fakeLog()).lerSe("historico_edicoes"), s.banco.conferir()], [{}, ""], "só o pedaço estragado recomeça");
  });

  it("estraga com o app aberto: é refeito com o que está na memória, e nada se perde", () => {
    const { dir } = files();
    const log = fakeLog();
    const s = opens(dir, log);
    const h = new History(s.banco, log);
    h.didMark("ideias00001");
    s.saveBlock({ name: "Depois" });
    garbage(dir);
    s.flush({ version: false });
    assert.deepEqual([s.arquivo.falha, bad(dir).length], ["", 1]);
    assert.ok(kept(dir).blocks.some((b) => b.name === "Depois"));
    assert.equal(kept(dir, "apagados").itens.length, 2, "os apagados que estavam na memória");
    assert.ok(Object.values(kept(dir, "historico_edicoes").marcas).some((l) => l.includes("ideias00001")), "e o histórico");
    // sumiu, e a hora da cópia do dia chega
    fs.rmSync(path.join(dir, "memoria.db"));
    s.dailyBackup();
    clearTimeout(s.timer);
    assert.ok(kept(dir).blocks.some((b) => b.name === "Depois"));
    assert.match(log.of("warn").at(-1), /o banco sumiu/);
    // e a cópia que não deu certo só avisa
    s.banco.dailyBackup = () => {
      throw new Error("ENOSPC: sem espaço");
    };
    s.dailyBackup();
    assert.match(log.of("warn").at(-1), /cópia do dia do banco: ENOSPC/);
    clearTimeout(h.timer);
  });

  it("estraga com o disco cheio: o ruim espera no lugar, a tela diz, e tudo entra quando houver espaço", () => {
    const { dir } = files();
    const s = opens(dir);
    s.saveBlock({ name: "Depois" });
    spoils(dir, "UPDATE blocos SET dados = '{'; DROP TABLE folhas");
    const copy = fs.copyFileSync;
    fs.copyFileSync = () => {
      throw Object.assign(new Error("ENOSPC"), { code: "ENOSPC" });
    };
    try {
      s.flush({ version: false });
      clearTimeout(s.timer);
      assert.deepEqual([s.arquivo.falha, fs.existsSync(path.join(dir, "memoria.db")), bad(dir)], ["cheio", true, []]);
    } finally {
      fs.copyFileSync = copy;
    }
    s.flush({ version: false });
    assert.deepEqual([s.arquivo.falha, bad(dir).length, kept(dir).blocks.at(-1).name], ["", 1, "Depois"]);
  });

  it("ocupado por outro programa ao abrir: o banco está bom, e nada fica no lugar dele", () => {
    const { dir } = files();
    opens(dir);
    withVersion(dir, "20261221-100000-auto", home(T0));
    const other = new DatabaseSync(path.join(dir, "memoria.db"));
    other.exec("BEGIN EXCLUSIVE");
    Database.espera = 1;
    const s = opens(dir);
    s.flush();
    Database.espera = 5000;
    other.exec("ROLLBACK");
    other.close();
    assert.deepEqual([s.arquivo.naoAbriu, bad(dir), kept(dir).blocks.length], [true, [], 4]);
    assert.equal(opens(dir).arquivo.naoAbriu, false, "ao reiniciar, tudo está lá");
  });

  it("a luz que faltou entre tirar o ruim e gravar o bom não faz uma casa nova", () => {
    const { dir } = files();
    withVersion(dir, "20261221-100000-auto", home(T0));
    for (const f of fs.readdirSync(dir)) if (f.endsWith(".json")) fs.rmSync(path.join(dir, f));
    fs.writeFileSync(path.join(dir, "voltou.json"), JSON.stringify({ em: new Date(T0).toISOString() }));
    const s = opens(dir);
    assert.deepEqual([s.data.blocks[0].name, kept(dir).blocks.length], ["Mercado", 4]);
  });

  it("uma versão antiga do app usada no meio: vale a que tem os dados, e a outra fica nas Versões anteriores", () => {
    const { dir, docs } = files();
    opens(dir);
    // a casa nova que a versão antiga abriu, sem ninguém mexer: some sem virar versão
    const newItem = home(T0);
    for (const x of [...newItem.blocks, ...newItem.pages]) Object.assign(x, { created: T0, updated: T0 });
    fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify(newItem));
    assert.equal(opens(dir).data.blocks[0].owner, "Ana");
    assert.deepEqual(listVersions(VERSION(dir)), []);
    // e a que foi importada e usada lá: vale ela
    fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify({ ...docs.memoria, app: { accent: "rosa" } }));
    const after = new Date(Date.now() + DAY);
    fs.utimesSync(path.join(dir, "memoria.json"), after, after);
    assert.equal(opens(dir).data.app.accent, "rosa");
    assert.deepEqual(listVersions(VERSION(dir)).map((v) => [v.reason, v.blocks]), [["ficou-de-fora", 4]]);
  });
});

describe("Baixar banco de dados", () => {
  it("leva o que a pessoa vê: sem os Só eu vejo dos outros, os textos deles e a senha do Wi-Fi", () => {
    const { dir } = files();
    const s = opens(dir);
    const ofIt = (uid) => {
      const bytes = s.banco.baixar(databaseFor(s, uid));
      assert.ok(!bytes.includes(PASSWORD), "a senha, nunca");
      return { bytes, v: overviews(downloaded(bytes)) };
    };
    const ana = ofIt("u-ana");
    for (const text of ["O segredo", "rascunho do segredo", "orçamento do Beto", "Marceneiro", "Reforma"]) assert.ok(!ana.bytes.includes(text), text);
    assert.deepEqual([ana.v.v_blocos.length, ana.v.v_folhas.length, ana.v.v_apagados.length, ana.v.v_folhas_antes.length, ana.v.v_escritas.length, ana.v.v_usados_no_agora.length, ana.v.v_itens_de_marcar.length, ana.v.v_uso_ia.length], [3, 5, 1, 1, 1, 1, 1, 1]);
    const beto = ofIt("u-beto").v;
    assert.deepEqual([beto.v_blocos.length, beto.v_folhas.length, beto.v_apagados.length, beto.v_folhas_antes.length, beto.v_escritas.length, beto.v_itens_de_marcar.length], [4, 6, 2, 3, 2, 2]);
    assert.ok(kept(dir).wifi.pg000000005.senha === PASSWORD, "no banco da casa ela continua");
  });

  it("uma folha com o texto cortado no meio de um emoji: a tela, o Exportar, as Versões anteriores e o Baixar banco de dados abrem", { timeout: 60000 }, async () => {
    const data = home(Date.now());
    const text = "Sofá novo \ud83d";
    data.pages[0].text = text;
    const { id } = data.pages[0];
    const s = await enable(data);
    const ana = await s.tela("u-ana");
    const fromScreen = async () => (await ana("bootstrap")).data.pages.find((p) => p.id === id).text;
    assert.equal(await fromScreen(), text);
    await ana("page/save", { page: { id, text: `${text}\nmais` } });
    assert.equal(await fromScreen(), `${text}\nmais`);
    const lowers = (f) => fetch(`${s.url}/api/export/${f}`, { headers: { "x-remote-user-id": "u-ana" } });
    assert.equal(JSON.parse(await (await lowers("json")).text()).pages.find((p) => p.id === id).text, `${text}\nmais`);
    for (const f of ["csv", "zip"]) assert.equal((await lowers(f)).status, 200, f);
    const file = downloaded(Buffer.from(await (await lowers("banco")).arrayBuffer()));
    assert.ok(look(file, "SELECT titulo FROM v_folhas").some((x) => x.titulo.startsWith("Sofá novo")));
    await ana("data/erase");
    const version = (await ana("versions/list")).find((v) => v.reason === "antes-de-apagar");
    await ana("versions/restore", { name: version.name });
    assert.equal(await fromScreen(), `${text}\nmais`);
    await s.para();
  });

  it("no servidor: só quem administra, com o que acabou de ser escrito; e a aba Dados sabe quando os dados não passaram", { timeout: 60000 }, async () => {
    const s = await enable(home(Date.now()));
    const [ana] = [await s.tela("u-ana"), await s.tela("u-beto")];
    const grab = (uid) => fetch(`${s.url}/api/export/banco`, { headers: uid ? { "x-remote-user-id": uid } : {} });
    const no = await grab("u-beto");
    assert.deepEqual([no.status, await no.json()], [403, { error: "Só quem administra baixa o banco de dados.", code: "unauthorized" }]);
    await ana("block/save", { block: { name: "Agorinha" } });
    const r = await grab("u-ana");
    assert.deepEqual([r.status, r.headers.get("content-type")], [200, "application/vnd.sqlite3"]);
    assert.match(r.headers.get("content-disposition"), /filename="memoria-\d{4}-\d\d-\d\d\.db"/);
    const file = downloaded(Buffer.from(await r.arrayBuffer()));
    assert.ok(look(file, "SELECT nome FROM v_blocos").some((x) => x.nome === "Agorinha"));
    assert.deepEqual(fs.readdirSync(s.dir).filter((f) => f.endsWith(".db")).sort(), ["memoria-copia.db", "memoria.db"]);
    await s.para();
    // uma pasta no lugar do banco que se monta: não passa, e o app abre com os arquivos de antes
    const dir = tmpDir("memoria-serv-");
    fs.mkdirSync(path.join(dir, "memoria.db.montando", "x"), { recursive: true });
    const t = await enable(home(Date.now()), { dir });
    const ws = new WebSocket(`${t.url.replace("http", "ws")}/ws`);
    const heard = [];
    ws.onmessage = (m) => heard.push(JSON.parse(m.data));
    const notice = await until(() => heard.find((m) => m.type === "dados"));
    assert.deepEqual(notice, { type: "dados", voltou: "", nao_abriu: false, falha: "", sem_banco: true });
    ws.close();
    const beto = await t.tela("u-ana");
    await beto("block/save", { block: { name: "Nos arquivos" } });
    await until(() => fs.readFileSync(path.join(dir, "memoria.json"), "utf8").includes("Nos arquivos"));
    assert.equal((await fetch(`${t.url}/api/export/banco`, { headers: { "x-remote-user-id": "u-ana" } })).status, 200);
    await t.para();
  });
});
