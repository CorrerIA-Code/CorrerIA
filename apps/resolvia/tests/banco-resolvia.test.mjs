// O banco SQLite do ResolvIA (data/tabelas.js, data/store.js e o Baixar banco do servidor): o que vai para ele, as visões que o Excel e o Power BI
// leem e a casa que volta quando ele estraga. O módulo em si está no banco.test.mjs. Uma casa inventada (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Store } from "../rootfs/app/data/store.js";
import { bancoDoApp } from "../rootfs/app/data/tabelas.js";
import { Banco } from "../rootfs/app/shared/banco.js";
import { Ages } from "../rootfs/app/data/ages.js";
import { Guardados } from "../rootfs/app/data/guardados.js";
import { Historico } from "../rootfs/app/data/historico.js";
import { AiUsage } from "../rootfs/app/shared/usage.js";
import { listVersions } from "../rootfs/app/data/data.js";
import { Stack, items, waitFor } from "./integration/_harness.mjs";
import { fakeLog, guardado, tmpDir } from "./_helpers.mjs";

const { DatabaseSync } = process.getBuiltinModule("node:sqlite");
const DIA = 86400000;
const T0 = new Date(2026, 11, 20, 10, 0).getTime();
const CASA = "todo.casa";
const COMPRAS = "todo.compras";
const FOTO = "0123456789abcdef.jpg";
/** Uma casa com um pouco de tudo o que o ResolvIA guarda, nos arquivos de antes. */
function arquivos(dir = tmpDir("resolvia-banco-")) {
  const docs = {
    resolvia: {
      version: 1,
      prefs: { lists: { [CASA]: { name: "Casa da Ana", color: "menta", owner: "Ana" }, "todo.velha": { hidden: true } }, app: { accent: "rosa", points_on: true } },
      rules: {
        r1: { id: "r1", entity_id: CASA, summary: "Varrer a sala", description: "Com o rodo", days: 7, created_at: T0 - 30 * DIA, completed_at: T0, reopen_at: T0 + 7 * DIA },
        r2: { id: "r2", entity_id: COMPRAS, summary: "Ração", tipo: "semana", dias: [1, 6], uteis: true, created_at: T0 },
      },
      points: { [CASA]: { "varrer a sala": 5, "trocar o filtro": 10 } },
      rooms: { [CASA]: { "varrer a sala": "sala", "trocar o filtro": ["sala", "quarto"] } },
      equips: { [CASA]: { "trocar o filtro": "ar_1" } },
      ext: { [CASA]: { "trocar o filtro": "Loja do Beto" }, [COMPRAS]: { racao: true } },
      photos: { [CASA]: { "trocar o filtro": [FOTO] } },
      anexos: { [FOTO]: { nome: "nota.jpg", em: T0 } },
      dues: { [COMPRAS]: { racao: "2026-12-24T18:00:00" } },
      notas: { [COMPRAS]: { racao: "A do saco azul" } },
      passos: { [CASA]: { "trocar o filtro": [{ t: "Desligar", f: 1 }, { t: "Lavar" }] } },
      chegar: { [COMPRAS]: { racao: ["zone.mercado"] } },
      consertos: [{ id: "c1", nome: "Carla", fone: "11 5550-0000", valor: 120.5, data: "2026-12-10", garantia: "2027-03-10", oque: "Gás do ar", itens: ["ar_1"], gasto: "", em: T0 }],
      tempos: { [CASA]: { "varrer a sala": { m: 20, ia: true } } },
      depois: { [CASA]: { "varrer a sala": "2026-12-19" } },
      quem: { [CASA]: { "varrer a sala": "Beto" } },
      nao_faz: { [CASA]: { "varrer a sala": ["Davi", "Ana"] } },
      folhas: { [CASA]: { "trocar o filtro": { id: "pg1", titulo: "Como trocar o filtro" } } },
      dues_feitas: { [COMPRAS]: { u9: "2026-12-18" } },
      alerts: { prazos: "2026-12-20" },
      ids: { reg1: CASA },
    },
    apagados: { versao: 1, itens: [{ id: "a1", em: Date.now() - DIA, lista: CASA, nome: "Casa da Ana", item: { summary: "Pintar o muro", due: "2026-12-30", description: "Branco", status: "needs_action" }, tinha: { points: 3 } }] },
    historico_dias: { versao: 1, inicio: "2026-12-01", dias: { "2026-12-19": { l: { [CASA]: { p: 4, a: 1, h: 2, c: 1, f: 3, rc: { sala: 2 } } }, q: { Ana: { p: 4, a: 1, f: 3 } } } } },
    historico_itens: { versao: 1, vistos: { [CASA]: { u1: 0, u2: 1 } }, feitas: [{ em: T0, l: CASA, u: "u2", q: "Ana", r: "r1", n: "Varrer a sala", ok: true }, { em: T0 + 1000, l: COMPRAS, u: "u3" }] },
    idades: { versao: 1, inicio: T0 - 40 * DIA, itens: { [CASA]: { u1: T0 - 40 * DIA } } },
    uso_ia: { dias: { "2026-12-19": { chamadas: 3, tokens: 1200, segundos: 4.5, erros: 1, cota: 0, custo_usd: 0.0123 } }, ultimas: [{ quando: "2026-12-19T13:00:00.000Z", tipo: "conversa", ia: "correria.claude", resultado: "ok", segundos: 2, tokens: 900, imagens: 0, custo_usd: 0.01 }] },
  };
  for (const [n, x] of Object.entries(docs)) fs.writeFileSync(path.join(dir, `${n}.json`), JSON.stringify(x));
  return { dir, docs };
}
/** O que um programa de banco de dados mostra. */
const olha = (arq, sql) => {
  const c = new DatabaseSync(arq, { readOnly: true });
  try {
    return c.prepare(sql).all().map((r) => ({ ...r }));
  } finally {
    c.close();
  }
};
const visoes = (arq) => Object.fromEntries(olha(arq, "SELECT name FROM sqlite_master WHERE type = 'view'").map(({ name }) => [name, olha(arq, `SELECT * FROM ${name}`)]));
const baixado = (bytes) => {
  const f = path.join(tmpDir("resolvia-baixado-"), "resolvia.db");
  fs.writeFileSync(f, bytes);
  return f;
};
const estraga = (dir, sql) => {
  const c = new DatabaseSync(path.join(dir, "resolvia.db"));
  c.exec(sql);
  c.close();
};
const ruins = (dir) => fs.readdirSync(dir).filter((f) => /^resolvia\.db\.ruim-\d{8}-\d{6}$/.test(f));
const abre = (dir, log = fakeLog()) => {
  const s = new Store(dir, log);
  clearTimeout(s.timer);
  return s;
};

describe("os dados do ResolvIA no banco", () => {
  it("tudo passa na primeira abertura, igual, e os arquivos ficam em antes-do-sqlite", () => {
    const { dir, docs } = arquivos();
    const log = fakeLog();
    const s = abre(dir, log);
    const b = bancoDoApp(dir, fakeLog());
    for (const [n, d] of Object.entries(docs)) assert.equal(JSON.stringify(b.ler(n === "resolvia" ? "dados" : n)), JSON.stringify(d), n);
    assert.deepEqual(fs.readdirSync(dir).sort(), ["antes-do-sqlite", "resolvia.db"]);
    assert.deepEqual(fs.readdirSync(path.join(dir, "antes-do-sqlite")).sort(), Object.keys(docs).map((n) => `${n}.json`).sort());
    assert.deepEqual([log.of("warn"), log.of("error"), log.of("info").length], [[], [], 1]);
    assert.deepEqual([s.points, s.consertos.length], [docs.resolvia.points, 1]);
    assert.equal(new Guardados(s.banco, log).itens.length, 1);
    assert.deepEqual(new Ages({ banco: s.banco, log }).all(), docs.idades.itens);
    assert.equal(new Historico({ banco: s.banco, log, now: () => T0 }).feitas.length, 2);
    // gravar a mesma casa não mexe em linha nenhuma; um ponto a mais, só na da lista dele
    s.flush({ version: false });
    s.setPoints(CASA, "Varrer a sala", 8);
    clearTimeout(s.timer);
    assert.equal(s.banco.gravar("dados", s.data), 1);
  });

  it("as visões abrem com nomes de gente e batem com os dados", () => {
    const { dir } = arquivos();
    abre(dir);
    const v = visoes(path.join(dir, "resolvia.db"));
    assert.deepEqual(Object.keys(v).sort(), ["v_anexos", "v_apagados", "v_concluidas", "v_consertos", "v_dias", "v_dias_das_pessoas", "v_listas", "v_pendentes_desde", "v_repeticoes", "v_tarefas", "v_uso_ia", "v_uso_ia_pedidos"]);
    assert.deepEqual(v.v_listas, [
      { id: CASA, nome: "Casa da Ana", de_quem: "Ana", cor: "menta", escondida: 0, datas_so_informam: 0 },
      { id: "todo.velha", nome: "todo.velha", de_quem: null, cor: null, escondida: 1, datas_so_informam: 0 },
    ]);
    const vazia = { prazo: null, pontos: null, comodos: null, equipamentos: null, quem_faz: null, quem_nao_faz: null, servico_externo: null, minutos: null, deixada_para_depois: null, lugares: null, folha_do_memoria: null, observacoes: null, passos: null, anexos: null };
    assert.deepEqual(v.v_tarefas, [
      { lista: "Casa da Ana", tarefa: "trocar o filtro", ...vazia, pontos: 10, comodos: "sala, quarto", equipamentos: "ar_1", servico_externo: "Loja do Beto", folha_do_memoria: "Como trocar o filtro", passos: "[x] Desligar\n[ ] Lavar", anexos: 1 },
      { lista: "Casa da Ana", tarefa: "varrer a sala", ...vazia, pontos: 5, comodos: "sala", quem_faz: "Beto", quem_nao_faz: "Davi, Ana", minutos: 20, deixada_para_depois: "2026-12-19" },
      { lista: COMPRAS, tarefa: "racao", ...vazia, prazo: "2026-12-24 18:00:00", servico_externo: "sim", lugares: "zone.mercado", observacoes: "A do saco azul" },
    ]);
    const [varrer, racao] = v.v_repeticoes;
    assert.deepEqual([varrer.lista, varrer.tarefa, varrer.a_cada_dias, varrer.concluida_em, varrer.volta_em, varrer.so_dias_uteis], ["Casa da Ana", "Varrer a sala", 7, "2026-12-20 10:00:00", "2026-12-27 10:00:00", 0]);
    assert.deepEqual([racao.tipo, racao.dias_da_semana, racao.so_dias_uteis], ["semana", "seg, sáb", 1]);
    assert.deepEqual(v.v_consertos, [{ data: "2026-12-10", quem: "Carla", telefone: "11 5550-0000", o_que: "Gás do ar", valor: 120.5, garantia_ate: "2027-03-10", equipamentos: "ar_1" }]);
    assert.deepEqual(v.v_anexos, [{ lista: "Casa da Ana", tarefa: "trocar o filtro", arquivo: FOTO, nome: "nota.jpg", anexado_em: "2026-12-20 10:00:00" }]);
    assert.deepEqual([v.v_apagados[0].lista, v.v_apagados[0].tarefa, v.v_apagados[0].prazo, v.v_apagados[0].observacoes], ["Casa da Ana", "Pintar o muro", "2026-12-30", "Branco"]);
    assert.deepEqual(v.v_concluidas, [{ quando: "2026-12-20 10:00:00", lista: "Casa da Ana", quem: "Ana", repeticao: "Varrer a sala", no_prazo: 1 }, { quando: "2026-12-20 10:00:01", lista: COMPRAS, quem: null, repeticao: null, no_prazo: null }]);
    assert.deepEqual(v.v_dias, [{ dia: "2026-12-19", lista: "Casa da Ana", pendentes: 4, atrasadas: 1, para_hoje: 2, criadas: 1, concluidas: 3 }]);
    assert.deepEqual(v.v_dias_das_pessoas, [{ dia: "2026-12-19", pessoa: "Ana", pendentes: 4, atrasadas: 1, concluidas: 3 }]);
    assert.deepEqual(v.v_pendentes_desde, [{ lista: "Casa da Ana", id_no_home_assistant: "u1", desde: "2026-11-10 10:00:00" }]);
    assert.deepEqual(v.v_uso_ia, [{ dia: "2026-12-19", pedidos: 3, tokens: 1200, segundos: 4.5, erros: 1, sem_limite: 0, custo_dolar: 0.0123 }]);
    assert.deepEqual([v.v_uso_ia_pedidos[0].pedido, v.v_uso_ia_pedidos[0].custo_dolar], ["conversa", 0.01]);
  });

  it("o Uso da IA também fica no banco, e o que não se lê não é gravado por cima", () => {
    const { dir } = arquivos();
    const s = abre(dir);
    const novo = (log) => new AiUsage({ dir, sensor: "sensor.x", label: "ResolvIA", log, banco: s.banco });
    const u = novo(fakeLog());
    u.record({ kind: "fotos", entity: "ai_task.casa", input: 400, result: "ok" });
    assert.deepEqual([u.read().ultimas.length, fs.existsSync(path.join(dir, "uso_ia.json"))], [2, false]);
    estraga(dir, "UPDATE uso_ia_dias SET dados = '{'");
    const log = fakeLog();
    novo(log).record({ kind: "fotos" });
    assert.match(log.of("warn")[0], /^Uso da IA: o banco estragou/);
  });
});

describe("o banco que não abre", () => {
  const VERSAO = (d) => path.join(d, "versoes");
  const comVersao = (dir, nome, dados) => {
    fs.mkdirSync(VERSAO(dir), { recursive: true });
    fs.writeFileSync(path.join(VERSAO(dir), `resolvia-${nome}.json`), JSON.stringify(dados));
  };
  const lixo = (dir) => fs.writeFileSync(path.join(dir, "resolvia.db"), "não é um banco".repeat(20));

  it("volta sozinho à versão mais nova que abre, com o ruim guardado ao lado e o resto da cópia do dia", () => {
    const { dir, docs } = arquivos();
    abre(dir).copiaDoDia();
    const velho = new Date(T0);
    fs.utimesSync(path.join(dir, "resolvia-copia.db"), velho, velho);
    const um = { ...docs.resolvia, points: { [CASA]: { "varrer a sala": 7 } } };
    comVersao(dir, "20261221-100000000-auto", um);
    comVersao(dir, "20261225-100000000-ficou-de-fora", { ...um, points: {} });
    lixo(dir);
    const log = fakeLog();
    const s = abre(dir, log);
    assert.equal(s.points[CASA]["varrer a sala"], 7, "a que ficou de fora é de outra linha do tempo: não serve");
    assert.match(log.of("warn")[0], /^Não consegui ler .*resolvia\.db: .*Ele ficou guardado em resolvia\.db\.ruim-\d{8}-\d{6}\. Abri a versão anterior resolvia-20261221-100000000-auto\.json\.$/);
    assert.equal(fs.readFileSync(path.join(dir, ruins(dir)[0]), "utf8"), "não é um banco".repeat(20));
    assert.deepEqual([guardado(dir).points, guardado(dir, "historico_itens"), guardado(dir, "uso_ia")], [um.points, docs.historico_itens, docs.uso_ia]);
    assert.equal(s.banco.conferir(), "");
  });

  it("a cópia do dia mais nova que as versões vale mais; sem nenhuma das duas, nada é gravado por cima", () => {
    const { dir, docs } = arquivos();
    const s = abre(dir);
    s.setPoints(CASA, "Só na cópia", 9);
    s.flush({ version: false });
    s.copiaDoDia();
    comVersao(dir, "20261221-100000000-auto", docs.resolvia);
    lixo(dir);
    const volta = abre(dir);
    assert.equal(volta.points[CASA]["so na copia"], 9);
    assert.ok(Date.now() - Date.parse(volta.arquivo.voltou) < 60000, "a hora da cópia");
    const vazia = arquivos().dir;
    abre(vazia);
    lixo(vazia);
    const v = abre(vazia);
    v.setPoints(CASA, "Ana", 1);
    v.flush();
    assert.deepEqual([v.arquivo.naoAbriu, v.timer, fs.readFileSync(path.join(vazia, "resolvia.db"), "utf8")], [true, null, "não é um banco".repeat(20)]);
    v.copiaDoDia();
    assert.equal(fs.existsSync(path.join(vazia, "resolvia-copia.db")), false);
    v.replaceAll(docs.resolvia, "antes-de-restaurar");
    assert.deepEqual([guardado(vazia).points, ruins(vazia).length, v.arquivo.falha], [docs.resolvia.points, 1, ""]);
  });

  it("com um pedaço estragado que ainda deixa ler as tarefas, o banco é refeito com elas ao abrir, sem voltar no tempo", () => {
    const { dir, docs } = arquivos();
    abre(dir);
    estraga(dir, "UPDATE dias SET dados = '{'");
    const log = fakeLog();
    const s = abre(dir, log);
    assert.match(log.of("warn")[0], /resolvia\.db: o banco estragou .*Faço outro banco com os dados de agora\.$/);
    assert.deepEqual([s.arquivo.voltou, ruins(dir).length, guardado(dir).points, guardado(dir, "historico_itens")], ["", 1, docs.resolvia.points, docs.historico_itens]);
    assert.deepEqual([bancoDoApp(dir, fakeLog()).lerSe("historico_dias"), s.banco.conferir()], [{}, ""], "só o pedaço estragado recomeça");
    // o cartão que falha na hora de conferir só avisa
    const { conferir } = Banco.prototype;
    Banco.prototype.conferir = () => {
      throw new Error("EIO: de mentira");
    };
    try {
      abre(dir, log);
    } finally {
      Banco.prototype.conferir = conferir;
    }
    assert.match(log.of("warn").at(-1), /^Não consegui conferir o banco: EIO/);
  });

  it("estraga com o app aberto: é refeito com o que está na memória, e nada se perde", () => {
    const { dir } = arquivos();
    const log = fakeLog();
    const s = abre(dir, log);
    const g = new Guardados(s.banco, log);
    const h = new Historico({ banco: s.banco, log, now: () => T0 });
    const a = new Ages({ banco: s.banco, log });
    a.track(CASA, [{ uid: "u1", status: "needs_action" }, { uid: "novo", status: "needs_action" }], T0);
    s.setPoints(CASA, "Depois", 4);
    lixo(dir);
    s.flush({ version: false });
    for (const x of [a, h, s]) clearTimeout(x.timer);
    assert.deepEqual([s.arquivo.falha, ruins(dir).length, guardado(dir).points[CASA].depois], ["", 1, 4]);
    assert.deepEqual([guardado(dir, "apagados").itens.length, g.itens.length, guardado(dir, "historico_itens").feitas.length, guardado(dir, "idades").itens[CASA].novo], [1, 1, 2, T0]);
    // sumiu, e a hora da cópia do dia chega
    fs.rmSync(path.join(dir, "resolvia.db"));
    s.copiaDoDia();
    clearTimeout(s.timer);
    assert.equal(guardado(dir).points[CASA].depois, 4);
    assert.match(log.of("warn").at(-1), /o banco sumiu/);
    // e a cópia que não deu certo só avisa
    s.banco.copiaDoDia = () => {
      throw new Error("ENOSPC: sem espaço");
    };
    s.copiaDoDia();
    assert.match(log.of("warn").at(-1), /cópia do dia do banco: ENOSPC/);
  });

  it("estraga com o disco cheio: o ruim espera no lugar, a tela diz, e tudo entra quando houver espaço", () => {
    const { dir } = arquivos();
    const s = abre(dir);
    s.setPoints(CASA, "Depois", 4);
    estraga(dir, "UPDATE pontos SET dados = '{'; DROP TABLE comodos");
    const copiar = fs.copyFileSync;
    fs.copyFileSync = () => {
      throw Object.assign(new Error("ENOSPC"), { code: "ENOSPC" });
    };
    try {
      s.flush({ version: false });
      clearTimeout(s.timer);
      assert.deepEqual([s.arquivo.falha, fs.existsSync(path.join(dir, "resolvia.db")), ruins(dir)], ["cheio", true, []]);
    } finally {
      fs.copyFileSync = copiar;
    }
    s.flush({ version: false });
    assert.deepEqual([s.arquivo.falha, ruins(dir).length, guardado(dir).points[CASA].depois], ["", 1, 4]);
  });

  it("ocupado por outro programa ao abrir: o banco está bom, e nada fica no lugar dele", () => {
    const { dir, docs } = arquivos();
    abre(dir);
    comVersao(dir, "20261221-100000000-auto", docs.resolvia);
    const outro = new DatabaseSync(path.join(dir, "resolvia.db"));
    outro.exec("BEGIN EXCLUSIVE");
    Banco.espera = 1;
    const s = abre(dir);
    s.flush();
    Banco.espera = 5000;
    outro.exec("ROLLBACK");
    outro.close();
    assert.deepEqual([s.arquivo.naoAbriu, ruins(dir), guardado(dir).points], [true, [], docs.resolvia.points]);
    assert.equal(abre(dir).arquivo.naoAbriu, false, "ao reiniciar, tudo está lá");
  });

  it("a luz que faltou entre tirar o ruim e gravar o bom não faz uma casa nova", () => {
    const dir = tmpDir("resolvia-banco-");
    comVersao(dir, "20261221-100000000-auto", arquivos().docs.resolvia);
    fs.writeFileSync(path.join(dir, "voltou.json"), JSON.stringify({ em: new Date(T0).toISOString() }));
    const s = abre(dir);
    assert.deepEqual([s.points[CASA]["varrer a sala"], guardado(dir).consertos.length], [5, 1]);
  });

  it("uma versão antiga do app usada no meio: vale a que tem os dados, e a outra fica nas Versões anteriores", () => {
    const { dir, docs } = arquivos();
    abre(dir);
    // a casa nova que a versão antiga abriu, sem ninguém mexer (só o que o app anota sozinho): some sem virar versão
    const nova = { version: 1, prefs: { lists: {}, app: {} }, rules: {}, points: {}, consertos: [], ids: { reg1: CASA }, alerts: { prazos: "2026-12-21" }, owners_adopted: true };
    const depois = new Date(Date.now() + DIA);
    const poe = (d) => {
      fs.writeFileSync(path.join(dir, "resolvia.json"), JSON.stringify(d));
      fs.utimesSync(path.join(dir, "resolvia.json"), depois, depois);
    };
    poe(nova);
    assert.deepEqual(abre(dir).points, docs.resolvia.points);
    assert.deepEqual(listVersions(VERSAO(dir)), []);
    // e a que foi restaurada e usada lá: vale ela
    poe({ ...docs.resolvia, points: { [CASA]: { "varrer a sala": 50 } } });
    assert.equal(abre(dir).points[CASA]["varrer a sala"], 50);
    const [v, ...mais] = listVersions(VERSAO(dir));
    assert.deepEqual([v.reason, mais.length], ["ficou-de-fora", 0]);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(VERSAO(dir), v.name), "utf8")).points, docs.resolvia.points);
  });
});

describe("Baixar banco, no servidor", () => {
  const pega = (s, uid) => fetch(`${s.appUrl}/api/export/banco`, { headers: uid ? { "x-remote-user-id": uid } : {} });

  it("só quem administra, com o que acabou de mudar; o texto cortado no meio de um emoji não atrapalha", { timeout: 60000 }, async () => {
    const s = await new Stack().start();
    try {
      const c = await s.client({ "x-remote-user-id": "u-ana" });
      const nao = await pega(s, "u-beto");
      assert.deepEqual([nao.status, await nao.json()], [403, { error: "Só quem administra baixa o banco de dados.", code: "unauthorized" }]);
      const [tarefa] = await items(c, CASA);
      await c.call("resolvia/points/set", { entity_id: CASA, summary: tarefa.summary, points: 33 });
      await c.call("resolvia/external/set", { entity_id: CASA, summary: tarefa.summary, value: "Loja \ud83d" });
      const r = await pega(s, "u-ana");
      assert.deepEqual([r.status, r.headers.get("content-type")], [200, "application/vnd.sqlite3"]);
      assert.match(r.headers.get("content-disposition"), /filename="resolvia-\d{4}-\d\d-\d\d\.db"/);
      const arq = baixado(Buffer.from(await r.arrayBuffer()));
      const [linha] = olha(arq, "SELECT * FROM v_tarefas WHERE pontos = 33");
      assert.match(linha.servico_externo, /^Loja /);
      assert.deepEqual(fs.readdirSync(s.dirs.data).filter((f) => f.endsWith(".db")).sort(), ["resolvia.db"], "a casa nova ainda não tem a cópia do dia");
      for (const f of ["json", "csv", "zip"]) assert.equal((await fetch(`${s.appUrl}/api/export/${f}`)).status, 200, f);
      await s.restartApp();
      assert.ok(fs.existsSync(path.join(s.dirs.data, "resolvia-copia.db")), "ao abrir de novo, a cópia do dia");
      assert.equal(s.guardado().ext[CASA][Object.keys(s.guardado().ext[CASA])[0]], "Loja \ud83d");
    } finally {
      await s.stop();
    }
  });

  it("os dados que não passaram para o banco: o app abre com os arquivos de antes, e a aba Dados sabe", { timeout: 60000 }, async () => {
    const s = new Stack();
    try {
      arquivos(s.dirs.data);
      fs.mkdirSync(path.join(s.dirs.data, "resolvia.db.montando", "x"), { recursive: true });
      await s.start();
      const ws = new WebSocket(`${s.appUrl.replace("http", "ws")}/ws`);
      const ouviu = [];
      ws.onmessage = (m) => ouviu.push(JSON.parse(m.data));
      const aviso = await waitFor(() => ouviu.find((m) => m.type === "dados"), { what: "o aviso" });
      assert.deepEqual(aviso, { type: "dados", voltou: "", nao_abriu: false, falha: "", sem_banco: true });
      ws.close();
      const c = await s.client({ "x-remote-user-id": "u-ana" });
      await c.call("resolvia/points/set", { entity_id: CASA, summary: "Nos arquivos", points: 7 });
      await waitFor(() => JSON.parse(fs.readFileSync(path.join(s.dirs.data, "resolvia.json"), "utf8")).points[CASA]["nos arquivos"] === 7, { what: "gravado no arquivo de antes" });
      assert.equal((await pega(s, "u-ana")).status, 200);
      assert.equal(fs.existsSync(path.join(s.dirs.data, "resolvia.db")), false);
    } finally {
      await s.stop();
    }
  });
});
