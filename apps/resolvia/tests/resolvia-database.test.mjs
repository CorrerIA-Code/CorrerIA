// O banco SQLite do ResolvIA (data/tables.js, data/store.js e o Baixar banco de dados do servidor): o que vai para ele, as visões que o Excel e o Power BI
// leem e a casa que volta quando ele estraga. O módulo em si está no database.test.mjs. Uma casa inventada (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Store } from "../rootfs/app/data/store.js";
import { appDatabase } from "../rootfs/app/data/tables.js";
import { Database } from "../rootfs/app/shared/database.js";
import { Ages } from "../rootfs/app/data/ages.js";
import { Stored } from "../rootfs/app/data/deleted.js";
import { History } from "../rootfs/app/data/history.js";
import { AiUsage } from "../rootfs/app/shared/usage.js";
import { listVersions } from "../rootfs/app/data/data.js";
import { Stack, items, waitFor } from "./integration/_harness.mjs";
import { fakeLog, kept, tmpDir } from "./_helpers.mjs";

const { DatabaseSync } = process.getBuiltinModule("node:sqlite");
const DAY = 86400000;
const T0 = new Date(2026, 11, 20, 10, 0).getTime();
const HOME = "todo.casa";
const SHOPPING = "todo.compras";
const PHOTO = "0123456789abcdef.jpg";
/** Uma casa com um pouco de tudo o que o ResolvIA guarda, nos arquivos de antes. */
function files(dir = tmpDir("resolvia-banco-")) {
  const docs = {
    resolvia: {
      version: 1,
      prefs: { lists: { [HOME]: { name: "Casa da Ana", color: "menta", owner: "Ana" }, "todo.velha": { hidden: true } }, app: { accent: "rosa", points_on: true } },
      rules: {
        r1: { id: "r1", entity_id: HOME, summary: "Varrer a sala", description: "Com o rodo", days: 7, created_at: T0 - 30 * DAY, completed_at: T0, reopen_at: T0 + 7 * DAY },
        r2: { id: "r2", entity_id: SHOPPING, summary: "Ração", tipo: "semana", dias: [1, 6], uteis: true, created_at: T0 },
      },
      points: { [HOME]: { "varrer a sala": 5, "trocar o filtro": 10 } },
      rooms: { [HOME]: { "varrer a sala": "sala", "trocar o filtro": ["sala", "quarto"] } },
      equips: { [HOME]: { "trocar o filtro": "ar_1" } },
      ext: { [HOME]: { "trocar o filtro": "Loja do Beto" }, [SHOPPING]: { racao: true } },
      photos: { [HOME]: { "trocar o filtro": [PHOTO] } },
      anexos: { [PHOTO]: { nome: "nota.jpg", em: T0 } },
      dues: { [SHOPPING]: { racao: "2026-12-24T18:00:00" } },
      notas: { [SHOPPING]: { racao: "A do saco azul" } },
      passos: { [HOME]: { "trocar o filtro": [{ t: "Desligar", f: 1 }, { t: "Lavar" }] } },
      chegar: { [SHOPPING]: { racao: ["zone.mercado"] } },
      consertos: [{ id: "c1", nome: "Carla", fone: "11 5550-0000", valor: 120.5, data: "2026-12-10", garantia: "2027-03-10", oque: "Gás do ar", itens: ["ar_1"], gasto: "", em: T0 }],
      tempos: { [HOME]: { "varrer a sala": { m: 20, ia: true } } },
      depois: { [HOME]: { "varrer a sala": "2026-12-19" } },
      quem: { [HOME]: { "varrer a sala": "Beto" } },
      nao_faz: { [HOME]: { "varrer a sala": ["Davi", "Ana"] } },
      folhas: { [HOME]: { "trocar o filtro": { id: "pg1", titulo: "Como trocar o filtro" } } },
      dues_feitas: { [SHOPPING]: { u9: "2026-12-18" } },
      alerts: { prazos: "2026-12-20" },
      ids: { reg1: HOME },
    },
    apagados: { versao: 1, itens: [{ id: "a1", em: Date.now() - DAY, lista: HOME, nome: "Casa da Ana", item: { summary: "Pintar o muro", due: "2026-12-30", description: "Branco", status: "needs_action" }, tinha: { points: 3 } }] },
    historico_dias: { versao: 1, inicio: "2026-12-01", dias: { "2026-12-19": { l: { [HOME]: { p: 4, a: 1, h: 2, c: 1, f: 3, rc: { sala: 2 } } }, q: { Ana: { p: 4, a: 1, f: 3 } } } } },
    historico_itens: { versao: 1, vistos: { [HOME]: { u1: 0, u2: 1 } }, feitas: [{ em: T0, l: HOME, u: "u2", q: "Ana", r: "r1", n: "Varrer a sala", ok: true }, { em: T0 + 1000, l: SHOPPING, u: "u3" }] },
    idades: { versao: 1, inicio: T0 - 40 * DAY, itens: { [HOME]: { u1: T0 - 40 * DAY } } },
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
  const f = path.join(tmpDir("resolvia-baixado-"), "resolvia.db");
  fs.writeFileSync(f, bytes);
  return f;
};
const spoils = (dir, sql) => {
  const c = new DatabaseSync(path.join(dir, "resolvia.db"));
  c.exec(sql);
  c.close();
};
const bad = (dir) => fs.readdirSync(dir).filter((f) => /^resolvia\.db\.ruim-\d{8}-\d{6}$/.test(f));
const opens = (dir, log = fakeLog()) => {
  const s = new Store(dir, log);
  clearTimeout(s.timer);
  return s;
};

describe("os dados do ResolvIA no banco", () => {
  it("tudo passa na primeira abertura, igual, e os arquivos ficam em antes-do-sqlite", () => {
    const { dir, docs } = files();
    const log = fakeLog();
    const s = opens(dir, log);
    const b = appDatabase(dir, fakeLog());
    for (const [n, d] of Object.entries(docs)) assert.equal(JSON.stringify(b.ler(n === "resolvia" ? "dados" : n)), JSON.stringify(d), n);
    assert.deepEqual(fs.readdirSync(dir).sort(), ["antes-do-sqlite", "resolvia.db"]);
    assert.deepEqual(fs.readdirSync(path.join(dir, "antes-do-sqlite")).sort(), Object.keys(docs).map((n) => `${n}.json`).sort());
    assert.deepEqual([log.of("warn"), log.of("error"), log.of("info").length], [[], [], 1]);
    assert.deepEqual([s.points, s.consertos.length], [docs.resolvia.points, 1]);
    assert.equal(new Stored(s.banco, log).itens.length, 1);
    assert.deepEqual(new Ages({ banco: s.banco, log }).all(), docs.idades.itens);
    assert.equal(new History({ banco: s.banco, log, now: () => T0 }).feitas.length, 2);
    // gravar a mesma casa não mexe em linha nenhuma; um ponto a mais, só na da lista dele
    s.flush({ version: false });
    s.setPoints(HOME, "Varrer a sala", 8);
    clearTimeout(s.timer);
    assert.equal(s.banco.gravar("dados", s.data), 1);
  });

  it("as visões abrem com nomes de gente e batem com os dados", () => {
    const { dir } = files();
    opens(dir);
    const v = overviews(path.join(dir, "resolvia.db"));
    assert.deepEqual(Object.keys(v).sort(), ["v_anexos", "v_apagados", "v_concluidas", "v_consertos", "v_dias", "v_dias_das_pessoas", "v_listas", "v_pendentes_desde", "v_repeticoes", "v_tarefas", "v_uso_ia", "v_uso_ia_pedidos"]);
    assert.deepEqual(v.v_listas, [
      { id: HOME, nome: "Casa da Ana", de_quem: "Ana", cor: "menta", escondida: 0, datas_so_informam: 0 },
      { id: "todo.velha", nome: "todo.velha", de_quem: null, cor: null, escondida: 1, datas_so_informam: 0 },
    ]);
    const blank = { prazo: null, pontos: null, comodos: null, equipamentos: null, quem_faz: null, quem_nao_faz: null, servico_externo: null, minutos: null, deixada_para_depois: null, lugares: null, folha_do_memoria: null, observacoes: null, passos: null, anexos: null };
    assert.deepEqual(v.v_tarefas, [
      { lista: "Casa da Ana", tarefa: "trocar o filtro", ...blank, pontos: 10, comodos: "sala, quarto", equipamentos: "ar_1", servico_externo: "Loja do Beto", folha_do_memoria: "Como trocar o filtro", passos: "[x] Desligar\n[ ] Lavar", anexos: 1 },
      { lista: "Casa da Ana", tarefa: "varrer a sala", ...blank, pontos: 5, comodos: "sala", quem_faz: "Beto", quem_nao_faz: "Davi, Ana", minutos: 20, deixada_para_depois: "2026-12-19" },
      { lista: SHOPPING, tarefa: "racao", ...blank, prazo: "2026-12-24 18:00:00", servico_externo: "sim", lugares: "zone.mercado", observacoes: "A do saco azul" },
    ]);
    const [scan, petFood] = v.v_repeticoes;
    assert.deepEqual([scan.lista, scan.tarefa, scan.a_cada_dias, scan.concluida_em, scan.volta_em, scan.so_dias_uteis], ["Casa da Ana", "Varrer a sala", 7, "2026-12-20 10:00:00", "2026-12-27 10:00:00", 0]);
    assert.deepEqual([petFood.tipo, petFood.dias_da_semana, petFood.so_dias_uteis], ["semana", "seg, sáb", 1]);
    assert.deepEqual(v.v_consertos, [{ data: "2026-12-10", quem: "Carla", telefone: "11 5550-0000", o_que: "Gás do ar", valor: 120.5, garantia_ate: "2027-03-10", equipamentos: "ar_1" }]);
    assert.deepEqual(v.v_anexos, [{ lista: "Casa da Ana", tarefa: "trocar o filtro", arquivo: PHOTO, nome: "nota.jpg", anexado_em: "2026-12-20 10:00:00" }]);
    assert.deepEqual([v.v_apagados[0].lista, v.v_apagados[0].tarefa, v.v_apagados[0].prazo, v.v_apagados[0].observacoes], ["Casa da Ana", "Pintar o muro", "2026-12-30", "Branco"]);
    assert.deepEqual(v.v_concluidas, [{ quando: "2026-12-20 10:00:00", lista: "Casa da Ana", quem: "Ana", repeticao: "Varrer a sala", no_prazo: 1 }, { quando: "2026-12-20 10:00:01", lista: SHOPPING, quem: null, repeticao: null, no_prazo: null }]);
    assert.deepEqual(v.v_dias, [{ dia: "2026-12-19", lista: "Casa da Ana", pendentes: 4, atrasadas: 1, para_hoje: 2, criadas: 1, concluidas: 3 }]);
    assert.deepEqual(v.v_dias_das_pessoas, [{ dia: "2026-12-19", pessoa: "Ana", pendentes: 4, atrasadas: 1, concluidas: 3 }]);
    assert.deepEqual(v.v_pendentes_desde, [{ lista: "Casa da Ana", id_no_home_assistant: "u1", desde: "2026-11-10 10:00:00" }]);
    assert.deepEqual(v.v_uso_ia, [{ dia: "2026-12-19", pedidos: 3, tokens: 1200, segundos: 4.5, erros: 1, sem_limite: 0, custo_dolar: 0.0123 }]);
    assert.deepEqual([v.v_uso_ia_pedidos[0].pedido, v.v_uso_ia_pedidos[0].custo_dolar], ["conversa", 0.01]);
  });

  it("o Uso da IA também fica no banco, e o que não se lê não é gravado por cima", () => {
    const { dir } = files();
    const s = opens(dir);
    const newItem = (log) => new AiUsage({ dir, sensor: "sensor.x", label: "ResolvIA", log, banco: s.banco });
    const u = newItem(fakeLog());
    u.record({ kind: "fotos", entity: "ai_task.casa", input: 400, result: "ok" });
    assert.deepEqual([u.read().ultimas.length, fs.existsSync(path.join(dir, "uso_ia.json"))], [2, false]);
    spoils(dir, "UPDATE uso_ia_dias SET dados = '{'");
    const log = fakeLog();
    newItem(log).record({ kind: "fotos" });
    assert.match(log.of("warn")[0], /^Uso da IA: o banco estragou/);
  });
});

describe("o banco que não abre", () => {
  const VERSION = (d) => path.join(d, "versoes");
  const withVersion = (dir, name, data) => {
    fs.mkdirSync(VERSION(dir), { recursive: true });
    fs.writeFileSync(path.join(VERSION(dir), `resolvia-${name}.json`), JSON.stringify(data));
  };
  const garbage = (dir) => fs.writeFileSync(path.join(dir, "resolvia.db"), "não é um banco".repeat(20));

  it("volta sozinho à versão mais nova que abre, com o ruim guardado ao lado e o resto da cópia do dia", () => {
    const { dir, docs } = files();
    opens(dir).dailyBackup();
    const stale = new Date(T0);
    fs.utimesSync(path.join(dir, "resolvia-copia.db"), stale, stale);
    const one = { ...docs.resolvia, points: { [HOME]: { "varrer a sala": 7 } } };
    withVersion(dir, "20261221-100000000-auto", one);
    withVersion(dir, "20261225-100000000-ficou-de-fora", { ...one, points: {} });
    garbage(dir);
    const log = fakeLog();
    const s = opens(dir, log);
    assert.equal(s.points[HOME]["varrer a sala"], 7, "a que ficou de fora é de outra linha do tempo: não serve");
    assert.match(log.of("warn")[0], /^Não consegui ler .*resolvia\.db: .*Ele ficou guardado em resolvia\.db\.ruim-\d{8}-\d{6}\. Abri a versão anterior resolvia-20261221-100000000-auto\.json\.$/);
    assert.equal(fs.readFileSync(path.join(dir, bad(dir)[0]), "utf8"), "não é um banco".repeat(20));
    assert.deepEqual([kept(dir).points, kept(dir, "historico_itens"), kept(dir, "uso_ia")], [one.points, docs.historico_itens, docs.uso_ia]);
    assert.equal(s.banco.conferir(), "");
  });

  it("a cópia do dia mais nova que as versões vale mais; sem nenhuma das duas, nada é gravado por cima", () => {
    const { dir, docs } = files();
    const s = opens(dir);
    s.setPoints(HOME, "Só na cópia", 9);
    s.flush({ version: false });
    s.dailyBackup();
    withVersion(dir, "20261221-100000000-auto", docs.resolvia);
    garbage(dir);
    const back = opens(dir);
    assert.equal(back.points[HOME]["so na copia"], 9);
    assert.ok(Date.now() - Date.parse(back.arquivo.voltou) < 60000, "a hora da cópia");
    const blank = files().dir;
    opens(blank);
    garbage(blank);
    const v = opens(blank);
    v.setPoints(HOME, "Ana", 1);
    v.flush();
    assert.deepEqual([v.arquivo.naoAbriu, v.timer, fs.readFileSync(path.join(blank, "resolvia.db"), "utf8")], [true, null, "não é um banco".repeat(20)]);
    v.dailyBackup();
    assert.equal(fs.existsSync(path.join(blank, "resolvia-copia.db")), false);
    v.replaceAll(docs.resolvia, "antes-de-restaurar");
    assert.deepEqual([kept(blank).points, bad(blank).length, v.arquivo.falha], [docs.resolvia.points, 1, ""]);
  });

  it("com um pedaço estragado que ainda deixa ler as tarefas, o banco é refeito com elas ao abrir, sem voltar no tempo", () => {
    const { dir, docs } = files();
    opens(dir);
    spoils(dir, "UPDATE dias SET dados = '{'");
    const log = fakeLog();
    const s = opens(dir, log);
    assert.match(log.of("warn")[0], /resolvia\.db: o banco estragou .*Faço outro banco com os dados de agora\.$/);
    assert.deepEqual([s.arquivo.voltou, bad(dir).length, kept(dir).points, kept(dir, "historico_itens")], ["", 1, docs.resolvia.points, docs.historico_itens]);
    assert.deepEqual([appDatabase(dir, fakeLog()).lerSe("historico_dias"), s.banco.conferir()], [{}, ""], "só o pedaço estragado recomeça");
    // o cartão que falha na hora de conferir só avisa
    const { conferir: check } = Database.prototype;
    Database.prototype.conferir = () => {
      throw new Error("EIO: de mentira");
    };
    try {
      opens(dir, log);
    } finally {
      Database.prototype.conferir = check;
    }
    assert.match(log.of("warn").at(-1), /^Não consegui conferir o banco: EIO/);
  });

  it("estraga com o app aberto: é refeito com o que está na memória, e nada se perde", () => {
    const { dir } = files();
    const log = fakeLog();
    const s = opens(dir, log);
    const g = new Stored(s.banco, log);
    const h = new History({ banco: s.banco, log, now: () => T0 });
    const a = new Ages({ banco: s.banco, log });
    a.track(HOME, [{ uid: "u1", status: "needs_action" }, { uid: "novo", status: "needs_action" }], T0);
    s.setPoints(HOME, "Depois", 4);
    garbage(dir);
    s.flush({ version: false });
    for (const x of [a, h, s]) clearTimeout(x.timer);
    assert.deepEqual([s.arquivo.falha, bad(dir).length, kept(dir).points[HOME].depois], ["", 1, 4]);
    assert.deepEqual([kept(dir, "apagados").itens.length, g.itens.length, kept(dir, "historico_itens").feitas.length, kept(dir, "idades").itens[HOME].novo], [1, 1, 2, T0]);
    // sumiu, e a hora da cópia do dia chega
    fs.rmSync(path.join(dir, "resolvia.db"));
    s.dailyBackup();
    clearTimeout(s.timer);
    assert.equal(kept(dir).points[HOME].depois, 4);
    assert.match(log.of("warn").at(-1), /o banco sumiu/);
    // e a cópia que não deu certo só avisa
    s.banco.dailyBackup = () => {
      throw new Error("ENOSPC: sem espaço");
    };
    s.dailyBackup();
    assert.match(log.of("warn").at(-1), /cópia do dia do banco: ENOSPC/);
  });

  it("estraga com o disco cheio: o ruim espera no lugar, a tela diz, e tudo entra quando houver espaço", () => {
    const { dir } = files();
    const s = opens(dir);
    s.setPoints(HOME, "Depois", 4);
    spoils(dir, "UPDATE pontos SET dados = '{'; DROP TABLE comodos");
    const copy = fs.copyFileSync;
    fs.copyFileSync = () => {
      throw Object.assign(new Error("ENOSPC"), { code: "ENOSPC" });
    };
    try {
      s.flush({ version: false });
      clearTimeout(s.timer);
      assert.deepEqual([s.arquivo.falha, fs.existsSync(path.join(dir, "resolvia.db")), bad(dir)], ["cheio", true, []]);
    } finally {
      fs.copyFileSync = copy;
    }
    s.flush({ version: false });
    assert.deepEqual([s.arquivo.falha, bad(dir).length, kept(dir).points[HOME].depois], ["", 1, 4]);
  });

  it("ocupado por outro programa ao abrir: o banco está bom, e nada fica no lugar dele", () => {
    const { dir, docs } = files();
    opens(dir);
    withVersion(dir, "20261221-100000000-auto", docs.resolvia);
    const other = new DatabaseSync(path.join(dir, "resolvia.db"));
    other.exec("BEGIN EXCLUSIVE");
    Database.espera = 1;
    const s = opens(dir);
    s.flush();
    Database.espera = 5000;
    other.exec("ROLLBACK");
    other.close();
    assert.deepEqual([s.arquivo.naoAbriu, bad(dir), kept(dir).points], [true, [], docs.resolvia.points]);
    assert.equal(opens(dir).arquivo.naoAbriu, false, "ao reiniciar, tudo está lá");
  });

  it("a luz que faltou entre tirar o ruim e gravar o bom não faz uma casa nova", () => {
    const dir = tmpDir("resolvia-banco-");
    withVersion(dir, "20261221-100000000-auto", files().docs.resolvia);
    fs.writeFileSync(path.join(dir, "voltou.json"), JSON.stringify({ em: new Date(T0).toISOString() }));
    const s = opens(dir);
    assert.deepEqual([s.points[HOME]["varrer a sala"], kept(dir).consertos.length], [5, 1]);
  });

  it("uma versão antiga do app usada no meio: vale a que tem os dados, e a outra fica nas Versões anteriores", () => {
    const { dir, docs } = files();
    opens(dir);
    // a casa nova que a versão antiga abriu, sem ninguém mexer (só o que o app anota sozinho): some sem virar versão
    const newOne = { version: 1, prefs: { lists: {}, app: {} }, rules: {}, points: {}, consertos: [], ids: { reg1: HOME }, alerts: { prazos: "2026-12-21" }, owners_adopted: true };
    const after = new Date(Date.now() + DAY);
    const put = (d) => {
      fs.writeFileSync(path.join(dir, "resolvia.json"), JSON.stringify(d));
      fs.utimesSync(path.join(dir, "resolvia.json"), after, after);
    };
    put(newOne);
    assert.deepEqual(opens(dir).points, docs.resolvia.points);
    assert.deepEqual(listVersions(VERSION(dir)), []);
    // e a que foi restaurada e usada lá: vale ela
    put({ ...docs.resolvia, points: { [HOME]: { "varrer a sala": 50 } } });
    assert.equal(opens(dir).points[HOME]["varrer a sala"], 50);
    const [v, ...more] = listVersions(VERSION(dir));
    assert.deepEqual([v.reason, more.length], ["ficou-de-fora", 0]);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(VERSION(dir), v.name), "utf8")).points, docs.resolvia.points);
  });
});

describe("Baixar banco de dados, no servidor", () => {
  const grab = (s, uid) => fetch(`${s.appUrl}/api/export/banco`, { headers: uid ? { "x-remote-user-id": uid } : {} });

  it("só quem administra, com o que acabou de mudar; o texto cortado no meio de um emoji não atrapalha", { timeout: 60000 }, async () => {
    const s = await new Stack().start();
    try {
      const c = await s.client({ "x-remote-user-id": "u-ana" });
      const no = await grab(s, "u-beto");
      assert.deepEqual([no.status, await no.json()], [403, { error: "Só quem administra baixa o banco de dados.", code: "unauthorized" }]);
      const [task] = await items(c, HOME);
      await c.call("resolvia/points/set", { entity_id: HOME, summary: task.summary, points: 33 });
      await c.call("resolvia/external/set", { entity_id: HOME, summary: task.summary, value: "Loja \ud83d" });
      const r = await grab(s, "u-ana");
      assert.deepEqual([r.status, r.headers.get("content-type")], [200, "application/vnd.sqlite3"]);
      assert.match(r.headers.get("content-disposition"), /filename="resolvia-\d{4}-\d\d-\d\d\.db"/);
      const file = downloaded(Buffer.from(await r.arrayBuffer()));
      const [row] = look(file, "SELECT * FROM v_tarefas WHERE pontos = 33");
      assert.match(row.servico_externo, /^Loja /);
      assert.deepEqual(fs.readdirSync(s.dirs.data).filter((f) => f.endsWith(".db")).sort(), ["resolvia.db"], "a casa nova ainda não tem a cópia do dia");
      for (const f of ["json", "csv", "zip"]) assert.equal((await fetch(`${s.appUrl}/api/export/${f}`)).status, 200, f);
      await s.restartApp();
      assert.ok(fs.existsSync(path.join(s.dirs.data, "resolvia-copia.db")), "ao abrir de novo, a cópia do dia");
      assert.equal(s.guardado().ext[HOME][Object.keys(s.guardado().ext[HOME])[0]], "Loja \ud83d");
    } finally {
      await s.stop();
    }
  });

  it("os dados que não passaram para o banco: o app abre com os arquivos de antes, e a aba Dados sabe", { timeout: 60000 }, async () => {
    const s = new Stack();
    try {
      files(s.dirs.data);
      fs.mkdirSync(path.join(s.dirs.data, "resolvia.db.montando", "x"), { recursive: true });
      await s.start();
      const ws = new WebSocket(`${s.appUrl.replace("http", "ws")}/ws`);
      const heard = [];
      ws.onmessage = (m) => heard.push(JSON.parse(m.data));
      const notice = await waitFor(() => heard.find((m) => m.type === "dados"), { what: "o aviso" });
      assert.deepEqual(notice, { type: "dados", voltou: "", nao_abriu: false, falha: "", sem_banco: true });
      ws.close();
      const c = await s.client({ "x-remote-user-id": "u-ana" });
      await c.call("resolvia/points/set", { entity_id: HOME, summary: "Nos arquivos", points: 7 });
      await waitFor(() => JSON.parse(fs.readFileSync(path.join(s.dirs.data, "resolvia.json"), "utf8")).points[HOME]["nos arquivos"] === 7, { what: "gravado no arquivo de antes" });
      assert.equal((await grab(s, "u-ana")).status, 200);
      assert.equal(fs.existsSync(path.join(s.dirs.data, "resolvia.db")), false);
    } finally {
      await s.stop();
    }
  });
});
