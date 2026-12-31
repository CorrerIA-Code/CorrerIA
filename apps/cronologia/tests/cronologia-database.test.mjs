// O banco SQLite do CronologIA (data/tables.js, data/store.js e o Baixar banco de dados do servidor): o que vai para ele, as visões que o Excel e o Power BI
// leem e a casa que volta quando ele estraga. O módulo em si está no database.test.mjs. Uma casa inventada (Ana e Beto).
import { at, bankOf, kept, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Store } from "../rootfs/app/data/store.js";
import { untouched } from "../rootfs/app/data/tables.js";
import { Database } from "../rootfs/app/shared/database.js";
import { Deleted } from "../rootfs/app/data/deleted.js";
import { History } from "../rootfs/app/data/history.js";
import { Flights } from "../rootfs/app/integrations/flights.js";
import { AiUsage } from "../rootfs/app/shared/usage.js";
import { listVersions } from "../rootfs/app/data/data.js";
import { startStack, waitFor } from "./integration/harness.mjs";

const { DatabaseSync } = process.getBuiltinModule("node:sqlite");
const DAY = 86400000;
const HOME = "calendar.casa";
const REM = "calendar.remedios";
// perto de hoje: o que é velho sai sozinho quando o app abre (store.js, prune)
const base = new Date();
const d = (n, h = 10, m = 0) => new Date(base.getFullYear(), base.getMonth(), base.getDate() + n, h, m);
const two = (n) => String(n).padStart(2, "0");
const day = (n) => `${d(n).getFullYear()}-${two(d(n).getMonth() + 1)}-${two(d(n).getDate())}`;
const WATER_PLANTS = `${HOME}|u1|${day(-2)}T08:00:00-03:00`;
const DOSE = `${REM}|u2|${day(-1).replaceAll("-", "")}T080000`;
const ACCOUNT = `${HOME}|conta|de|luz|${day(-1)}`; // um id de evento com barras
/** Uma casa com um pouco de tudo o que o CronologIA guarda, nos arquivos de antes. */
function files(dir = tmpDir("cronologia-banco-")) {
  const docs = {
    cronologia: {
      version: 1,
      calendars: { [HOME]: { name: "Casa da Ana", color: "menta" }, "calendar.velho": { hidden: true } },
      app: {
        accent: "rosa",
        people: {
          Ana: { nasc: "1990-03-02", vac: { "fa:1": "2001-05-06", gripe: ["sim", "2026-04-10"], "hb:1": "nao" }, vacx: [{ id: "x1", nome: "Alergia", datas: ["2026-01-02"] }], docs: [{ id: "d1234", t: "passaporte", vence: "2031-02-03" }, { id: "d1235", t: "seguro", nome: "Seguro do carro", vence: "" }], alergias: ["leite", "ovo"], alergia_outra: "Kiwi" },
          Rex: { pet: true, care: "Ana" },
        },
      },
      checks: {
        [WATER_PLANTS]: { at: d(-2, 9).toISOString(), by: "Ana", kind: "rotina" },
        [DOSE]: { at: d(-1, 8, 5).toISOString(), by: "Beto", kind: "remedio", tirou: { chave: "calcio|ana", n: 1 } },
        [ACCOUNT]: { at: d(-1, 11).toISOString(), by: "", kind: "conta", skipped: true, frac: 0.5 },
        [`${HOME}|u4|${day(0)}`]: { at: d(-1, 12).toISOString(), by: "Beto", kind: "manutencao", moved: { cal: HOME, uid: "u4", start: day(0), end: day(1), day: day(-1), summary: "Limpar o filtro" } },
      },
      abertas: { [`${HOME}|u10|${day(-90)}`]: 1 },
      parts: { [`${HOME}|u1`]: { done: 0.5, list: [{ frac: 0.5, entry: WATER_PLANTS, by: "Ana", points: 3, at: d(-2, 9).toISOString() }] } },
      sent: { [DOSE]: { targets: ["mobile_app_ana"], on: d(-1, 8).toISOString() } },
      mirror: { [`rot|${HOME}|u1`]: { list: "todo.casa", uid: "t1", type: "rotina", written: { summary: "Regar as plantas", dueKey: `${day(1)} 08:00`, points: 5 } } },
      ids: { reg1: "todo.casa" },
      kind_cals: [HOME],
      longe: { [HOME]: { dias: [day(200)], varrido: day(0) } },
      trocas: [],
      caminho: [],
      away_cal: { splits: [], moved: [] },
      med_info: { "calcio|ana": { resumo: "Para os ossos.", como_tomar: ["Com comida", "À noite"], efeitos_colaterais: [], cuidados: [], interacoes: ["Leite"], confere: true, aviso_dose: "", nome: "Cálcio", quem: "Ana", perfil: "mulher", em: d(-9).toISOString() } },
      estoque: { "calcio|ana": { nome: "Cálcio", quem: "Ana", tem: 29, sai: 1, em: d(-1, 8).toISOString() } },
      vez: { [`${HOME}|u5`]: { nome: "Beto", i: 1, rotina: "Lavar a louça", em: d(-1).toISOString() } },
      avisar: { [`${HOME}|u6`]: { min: 60, em: d(-1).toISOString() } },
      sair: { [`${HOME}|u6`]: { min: 15, em: d(-1).toISOString() } },
      etiquetas: { "tag-1": { chave: `rotina|${HOME}|u1`, nome: "Regar as plantas" } },
      aparelhos: {},
      preparos: { modelos: {}, feitos: { [`${HOME}|u7`]: { nome: "Festa do Beto", data: day(9), modelo: "festa", lista: "todo.casa", em: d(-1).toISOString(), tarefas: [{ nome: "Encomendar o bolo", dias: 7, prazo: day(2), feita: true }, { nome: "Convidar", dias: 5, prazo: day(4) }] } } },
      contagens: { [`${HOME}|u7`]: { nome: "Festa do Beto", data: day(9), figura: "festa" } },
      folhas: { [`${HOME}|u1`]: { id: "pg1", titulo: "Como regar" } },
      malas: { fora: { de: day(3), ate: day(8), reserva: 2, na: { "calcio|Ana": 7 } } },
      faxina: { guia: "", contas: {} },
      medidas: { Ana: [{ id: "m1", t: "peso", v: 62.4, em: d(-3).toISOString() }, { id: "m2", t: "pressao", v: 120, w: 80, em: d(-2).toISOString(), de: "cel" }] },
      medidas_cel: {},
      carros: [{ id: "c1", nome: "Carro da Ana", sensor: "", por_mes: 900, leituras: [{ em: day(-40), km: 41000 }, { em: day(-3), km: 42150 }] }],
      carros_dia: { [`${HOME}|u8`]: day(30) },
      carros_saidos: [],
      gente: ["Ana", "Beto"],
      score: {
        entries: [{ key: WATER_PLANTS, at: d(-2, 9).toISOString(), who: "Ana", points: 5, title: "Regar as plantas", kind: "rotina" }],
        history: [{ key: day(-20), start: day(-20), end: day(-13), totals: { Ana: 40, Beto: 25 }, winner: "Ana", reward: "Pizza", delivered: true }],
        rewards: {},
        prizes: {},
        current: { key: day(-6), start: day(-6), end: day(1) },
        log: [{ id: 1, at: d(-2, 9).toISOString(), type: "ganhou", key: WATER_PLANTS, who: "Ana", points: 5, title: "Regar as plantas", kind: "rotina", by: "Beto", via: "ResolvIA" }],
        log_seq: 1,
        mesadas: [],
        mesada_ate: null,
      },
      uma_vez: day(-7),
    },
    apagados: { versao: 1, itens: [{ id: "a1", em: Date.now() - DAY, nome: "Casa da Ana", cal: HOME, uid: "u9", series: [{ summary: "Dentista", start: `${day(5)}T15:00:00-03:00`, end: `${day(5)}T16:00:00-03:00`, location: "Clínica", description: "Levar o cartão" }] }] },
    historico: { versao: 1, desde: "2026-11-01", fechado: "2026-12-19", dias: { "2026-12-19": { [HOME]: { e: 4, f: 3, pes: { Ana: { r: 2, m: 1 } }, d: { t: 0, a: 0, p: 0, min: 0 } }, [REM]: { e: 0, f: 0, pes: {}, d: { t: 2, a: 1, p: 1, min: 45 } } } }, meses: { "2026-12": { [HOME]: { e: 40, f: 30, pes: { Ana: { r: 20, m: 10 } }, d: { t: 0, a: 0, p: 0, min: 0 } } } } },
    voos: { voos: [{ id: "v1", codigo: "LA3021", data: "2026-12-30", nota: "Ida", status: { situacao: "scheduled", situacao_txt: "Programado", origem: "GRU", destino: "GIG", partida_prev: "2026-12-30 14:00", partida_est: "2026-12-30 14:20", partida_real: "", chegada_prev: "2026-12-30 15:00", chegada_est: "", chegada_real: "", atraso_min: 20 }, avisado: {} }], cota: { mes: "2026-12", usadas: 3, limite: 1000 } },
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
const spoils = (dir, sql) => {
  const c = new DatabaseSync(path.join(dir, "cronologia.db"));
  c.exec(sql);
  c.close();
};
const bad = (dir) => fs.readdirSync(dir).filter((f) => /^cronologia\.db\.ruim-\d{8}-\d{6}$/.test(f));
const wasSaying = (log, how) => log.lines.filter(([c]) => c === how).map(([, text]) => text);
const opens = (dir, log = makeLog()) => {
  const s = new Store(dir, log);
  clearTimeout(s.timer);
  return s;
};
const home = { calState: () => new Map(), features: () => 7 };
const VERSIONS = (dir) => path.join(dir, "versoes");
const withVersion = (dir, name, data) => {
  fs.mkdirSync(VERSIONS(dir), { recursive: true });
  fs.writeFileSync(path.join(VERSIONS(dir), `cronologia-${name}.json`), JSON.stringify(data));
};
const garbage = (dir) => fs.writeFileSync(path.join(dir, "cronologia.db"), "não é um banco".repeat(20));

describe("os dados do CronologIA no banco", () => {
  it("tudo passa na primeira abertura, igual, e os arquivos ficam em antes-do-sqlite", () => {
    const { dir, docs } = files();
    const log = makeLog();
    const s = opens(dir, log);
    for (const [n, x] of Object.entries(docs)) assert.equal(JSON.stringify(kept(dir, n === "cronologia" ? "dados" : n)), JSON.stringify(x), n);
    assert.deepEqual(fs.readdirSync(dir).sort(), ["antes-do-sqlite", "cronologia.db"]);
    assert.deepEqual(fs.readdirSync(path.join(dir, "antes-do-sqlite")).sort(), Object.keys(docs).map((n) => `${n}.json`).sort());
    assert.deepEqual(log.lines.map(([how]) => how), ["info"]);
    assert.deepEqual(s.data, docs.cronologia, "o app abre com tudo");
    assert.equal(s.nova, undefined);
    assert.equal(new Deleted({ dir, banco: s.banco, log, home: home }).lista().length, 1);
    assert.equal(new History({ banco: s.banco, log }).ler().fechado, "2026-12-19");
    assert.equal(new Flights({ dir, banco: s.banco, log }).listItems()[0].codigo, "LA3021");
    // gravar a mesma casa não mexe em linha nenhuma; uma marcação a mais, só na dela
    s.flush({ version: false });
    s.setCheck(`${HOME}|u1|${day(-1)}T08:00:00-03:00`, { by: "Ana", kind: "rotina" });
    clearTimeout(s.timer);
    assert.equal(s.banco.gravar("dados", s.data), 1);
  });

  it("as visões abrem com nomes de gente e batem com os dados", () => {
    const { dir } = files();
    opens(dir);
    const v = overviews(path.join(dir, "cronologia.db"));
    assert.deepEqual(Object.keys(v).sort(), [
      "v_apagados", "v_calendarios", "v_carros", "v_carros_km", "v_contagens", "v_dias", "v_dias_das_pessoas", "v_documentos", "v_extrato", "v_extrato_antigo", "v_feitas_em_parte", "v_levadas_ao_resolvia", "v_malas", "v_marcacoes", "v_marcacoes_antigas", "v_medidas", "v_meses", "v_pessoas",
      "v_placares", "v_pontos", "v_preparativos", "v_remedios_em_casa", "v_revezam", "v_sobre_os_remedios", "v_uso_ia", "v_uso_ia_pedidos", "v_vacinas", "v_voos",
    ]);
    assert.deepEqual(v.v_calendarios, [{ id: HOME, nome: "Casa da Ana", cor: "menta", escondido: 0 }, { id: "calendar.velho", nome: null, cor: null, escondido: 1 }]);
    assert.deepEqual(v.v_marcacoes, [
      { marcado_em: `${day(-2)} 09:00:00`, o_que: "Regar as plantas", calendario: "Casa da Ana", para_quando: `${day(-2)} 08:00`, tipo: "rotina", quem: "Ana", pulada: 0, quanto: 1 },
      { marcado_em: `${day(-1)} 08:05:00`, o_que: "calcio", calendario: REM, para_quando: `${day(-1)} 08:00`, tipo: "remedio", quem: "Beto", pulada: 0, quanto: 1 },
      { marcado_em: `${day(-1)} 11:00:00`, o_que: null, calendario: "Casa da Ana", para_quando: day(-1), tipo: "conta", quem: "", pulada: 1, quanto: 0.5 },
      { marcado_em: `${day(-1)} 12:00:00`, o_que: "Limpar o filtro", calendario: "Casa da Ana", para_quando: day(0), tipo: "manutencao", quem: "Beto", pulada: 0, quanto: 1 },
    ]);
    assert.deepEqual(v.v_feitas_em_parte, [{ o_que: "Regar as plantas", quanto: 0.5, quem: "Ana", pontos: 3, feita_em: `${day(-2)} 09:00:00` }]);
    assert.deepEqual(v.v_pontos, [{ quando: `${day(-2)} 09:00:00`, quem: "Ana", pontos: 5, o_que: "Regar as plantas", tipo: "rotina" }]);
    assert.deepEqual(v.v_extrato, [{ quando: `${day(-2)} 09:00:00`, o_que_houve: "ganhou", quem: "Ana", pontos: 5, o_que: "Regar as plantas", de_quem_era: null, anotado_por: "Beto", por_onde: "ResolvIA" }]);
    assert.deepEqual(v.v_placares, [
      { de: day(-20), ate: day(-13), pessoa: "Ana", pontos: 40, venceu: 1, premio: "Pizza", entregue: 1 },
      { de: day(-20), ate: day(-13), pessoa: "Beto", pontos: 25, venceu: 0, premio: "Pizza", entregue: 1 },
    ]);
    assert.deepEqual(v.v_remedios_em_casa, [{ remedio: "Cálcio", pessoa: "Ana", tem: 29, sai_por_dose: 1, contado_em: `${day(-1)} 08:00:00` }]);
    assert.deepEqual([v.v_sobre_os_remedios[0].para_que_serve, v.v_sobre_os_remedios[0].como_tomar, v.v_sobre_os_remedios[0].cuidados, v.v_sobre_os_remedios[0].nao_misturar], ["Para os ossos.", "Com comida\nÀ noite", null, "Leite"]);
    assert.deepEqual(v.v_medidas, [
      { pessoa: "Ana", quando: `${day(-3)} 10:00:00`, tipo: "peso", valor: 62.4, minima: null, do_celular: 0 },
      { pessoa: "Ana", quando: `${day(-2)} 10:00:00`, tipo: "pressao", valor: 120, minima: 80, do_celular: 1 },
    ]);
    assert.deepEqual(v.v_pessoas, [
      { nome: "Ana", pet: 0, nascimento: "1990-03-02", quem_cuida: null, alergias: "leite, ovo", outras_alergias: "Kiwi" },
      { nome: "Rex", pet: 1, nascimento: null, quem_cuida: "Ana", alergias: null, outras_alergias: null },
    ]);
    assert.deepEqual(v.v_vacinas.map((x) => [x.pessoa, x.vacina, x.quando]), [["Ana", "Alergia", "2026-01-02"], ["Ana", "Febre amarela, 1ª dose", "2001-05-06"], ["Ana", "Gripe", "2026-04-10"], ["Ana", "Gripe", "tomada, sem o dia"], ["Ana", "Hepatite B, 1ª dose", "não precisa"]]);
    assert.deepEqual(v.v_documentos, [{ pessoa: "Ana", documento: "Seguro do carro", vence: null }, { pessoa: "Ana", documento: "Passaporte", vence: "2031-02-03" }]);
    assert.deepEqual(v.v_carros, [{ carro: "Carro da Ana", km_por_mes: 900, km: 42150, lido_em: day(-3) }]);
    assert.deepEqual(v.v_carros_km.map((x) => x.km), [41000, 42150]);
    assert.deepEqual(v.v_contagens, [{ compromisso: "Festa do Beto", dia: day(9), calendario: "Casa da Ana" }]);
    assert.deepEqual(v.v_revezam, [{ rotina: "Lavar a louça", de_quem_e_a_vez: "Beto", desde: `${day(-1)} 10:00:00` }]);
    assert.deepEqual(v.v_preparativos, [{ compromisso: "Festa do Beto", dia: day(9), tarefa: "Encomendar o bolo", prazo: day(2), feita: 1 }, { compromisso: "Festa do Beto", dia: day(9), tarefa: "Convidar", prazo: day(4), feita: 0 }]);
    assert.deepEqual(v.v_malas, [{ saida: day(3), volta: day(8), remedio: "calcio", pessoa: "Ana", na_mala: 7 }]);
    assert.deepEqual(v.v_levadas_ao_resolvia, [{ tarefa: "Regar as plantas", tipo: "rotina", prazo: `${day(1)} 08:00`, lista: "todo.casa" }]);
    assert.deepEqual(v.v_dias, [
      { dia: "2026-12-19", calendario: "Casa da Ana", esperadas: 4, feitas: 3, doses_na_hora: 0, doses_atrasadas: 0, minutos_de_atraso: 0, doses_sem_marcar: 0 },
      { dia: "2026-12-19", calendario: REM, esperadas: 0, feitas: 0, doses_na_hora: 2, doses_atrasadas: 1, minutos_de_atraso: 45, doses_sem_marcar: 1 },
    ]);
    assert.deepEqual(v.v_dias_das_pessoas, [{ dia: "2026-12-19", calendario: "Casa da Ana", pessoa: "Ana", rotinas: 2, manutencoes: 1 }]);
    assert.deepEqual([v.v_meses[0].mes, v.v_meses[0].feitas], ["2026-12", 30]);
    assert.deepEqual([v.v_apagados[0].calendario, v.v_apagados[0].evento, v.v_apagados[0].comeca, v.v_apagados[0].local], ["Casa da Ana", "Dentista", `${day(5)} 15:00`, "Clínica"]);
    assert.deepEqual(v.v_voos, [{ voo: "LA3021", dia: "2026-12-30", observacao: "Ida", situacao: "Programado", de: "GRU", para: "GIG", partida: "2026-12-30 14:20", chegada: "2026-12-30 15:00", atraso_minutos: 20 }]);
    assert.deepEqual(v.v_uso_ia, [{ dia: "2026-12-19", pedidos: 3, tokens: 1200, segundos: 4.5, erros: 1, sem_limite: 0, custo_dolar: 0.0123 }]);
    assert.deepEqual([v.v_uso_ia_pedidos[0].quando, v.v_uso_ia_pedidos[0].pedido], ["2026-12-19 10:00:00", "conversa"]);
  });

  it("o Uso da IA também fica no banco, e o que não se lê não é gravado por cima", () => {
    const { dir } = files();
    const s = opens(dir);
    const newItem = (log) => new AiUsage({ dir, sensor: "sensor.x", label: "CronologIA", log, banco: s.banco });
    const u = newItem(makeLog());
    u.record({ kind: "fotos", entity: "ai_task.casa", input: 400, result: "ok" });
    assert.deepEqual([u.read().ultimas.length, fs.existsSync(path.join(dir, "uso_ia.json"))], [2, false]);
    spoils(dir, "UPDATE uso_ia_dias SET dados = '{'");
    const log = makeLog();
    newItem(log).record({ kind: "fotos" });
    assert.match(wasSaying(log, "warn")[0], /^Uso da IA: o banco estragou/);
  });

  it("a casa em que ninguém mexeu, e a em que alguém mexeu", () => {
    const { dir, docs } = files();
    const s = opens(tmpDir());
    s.setApp({ alerts: { meds: false, late: 30, caregivers: [] }, de_antes: "ver" }); // como o server.js abre uma casa nova
    clearTimeout(s.timer);
    assert.equal(untouched(s.data), true);
    const { abertas: leftOpen, sent, mirror, ids, kind_cals: kindCals, longe: far, gente: folks, uma_vez: oneTime } = docs.cronologia;
    assert.equal(untouched({ ...s.data, abertas: leftOpen, sent, mirror, ids, kind_cals: kindCals, longe: far, gente: folks, uma_vez: oneTime }), true, "o que o app anota sozinho");
    for (const k of ["calendars", "checks", "parts", "med_info", "estoque", "vez", "avisar", "sair", "etiquetas", "preparos", "contagens", "folhas", "malas", "medidas", "carros", "score"]) assert.equal(untouched({ ...s.data, [k]: docs.cronologia[k] }), false, k);
    for (const app of [{ accent: "rosa" }, { alerts: { meds: true } }, { alerts: { meds: false, late: 60 } }, { alerts: { meds: false, late: 30, caregivers: ["Ana"] } }, { people: { Ana: {} , Beto: { pet: true } } }]) assert.equal(untouched({ ...s.data, app }), false, JSON.stringify(app));
    assert.equal(untouched(opens(dir).data), false);
    assert.equal(untouched({}), true);
  });
});

describe("o banco que não abre", () => {
  it("volta sozinho à versão mais nova que abre, com o ruim guardado ao lado e o resto da cópia do dia", () => {
    const { dir, docs } = files();
    opens(dir).dailyBackup();
    const stale = at(2026, 12, 20, 10);
    fs.utimesSync(path.join(dir, "cronologia-copia.db"), stale, stale);
    const one = { ...docs.cronologia, app: { accent: "verde" } };
    withVersion(dir, "20261221-100000-auto", one);
    withVersion(dir, "20261225-100000-ficou-de-fora", { ...one, app: { accent: "azul" } });
    garbage(dir);
    const log = makeLog();
    const s = opens(dir, log);
    assert.equal(s.data.app.accent, "verde", "a que ficou de fora é de outra linha do tempo: não serve");
    assert.match(wasSaying(log, "warn")[0], /^Não consegui ler .*cronologia\.db: .*Ele ficou guardado em cronologia\.db\.ruim-\d{8}-\d{6}\. Abri a versão anterior cronologia-20261221-100000-auto\.json\.$/);
    assert.equal(fs.readFileSync(path.join(dir, bad(dir)[0]), "utf8"), "não é um banco".repeat(20));
    assert.deepEqual([kept(dir).app, kept(dir, "historico"), kept(dir, "voos"), kept(dir, "uso_ia")], [one.app, docs.historico, docs.voos, docs.uso_ia]);
    assert.deepEqual([s.banco.conferir(), s.nova], ["", undefined]);
  });

  it("sem nenhuma outra, a que ficou de fora serve", () => {
    const { dir, docs } = files();
    opens(dir);
    withVersion(dir, "20261225-100000-ficou-de-fora", { ...docs.cronologia, app: { accent: "azul" } });
    garbage(dir);
    assert.equal(opens(dir).data.app.accent, "azul");
  });

  it("a cópia do dia mais nova que as versões vale mais; sem nenhuma das duas, nada é gravado por cima", () => {
    const { dir, docs } = files();
    const s = opens(dir);
    s.setApp({ accent: "azul" });
    s.flush({ version: false });
    s.dailyBackup();
    withVersion(dir, "20261221-100000-auto", docs.cronologia);
    garbage(dir);
    const back = opens(dir);
    assert.equal(back.data.app.accent, "azul");
    assert.ok(Date.now() - Date.parse(back.arquivo.voltou) < 60000, "a hora da cópia");
    const blank = files().dir;
    opens(blank);
    garbage(blank);
    const v = opens(blank);
    v.setApp({ accent: "azul" });
    v.flush();
    assert.deepEqual([v.arquivo.naoAbriu, v.nova, fs.readFileSync(path.join(blank, "cronologia.db"), "utf8")], [true, undefined, "não é um banco".repeat(20)]);
    v.dailyBackup();
    assert.equal(fs.existsSync(path.join(blank, "cronologia-copia.db")), false);
    v.replaceAll(docs.cronologia, "antes-de-restaurar");
    assert.deepEqual([kept(blank).app.accent, bad(blank).length, v.arquivo.falha], ["rosa", 1, ""]);
  });

  it("com um pedaço estragado que ainda deixa ler as marcações, o banco é refeito com elas ao abrir, sem voltar no tempo", () => {
    const { dir, docs } = files();
    opens(dir);
    spoils(dir, "UPDATE meses SET dados = '{'");
    const log = makeLog();
    const s = opens(dir, log);
    assert.match(wasSaying(log, "warn")[0], /cronologia\.db: o banco estragou .*Faço outro banco com os dados de agora\.$/);
    assert.deepEqual([s.arquivo.voltou, bad(dir).length, kept(dir).checks, kept(dir, "voos")], ["", 1, docs.cronologia.checks, docs.voos]);
    assert.deepEqual([bankOf(dir).lerSe("historico"), s.banco.conferir()], [{}, ""], "só o pedaço estragado recomeça");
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
    assert.match(wasSaying(log, "warn").at(-1), /^Não consegui conferir o banco: EIO/);
  });

  it("estraga com o app aberto: é refeito com o que está na memória, e nada se perde", () => {
    const { dir } = files();
    const log = makeLog();
    const s = opens(dir, log);
    const a = new Deleted({ dir, banco: s.banco, log, home: home });
    const h = new History({ banco: s.banco, log });
    const v = new Flights({ dir, banco: s.banco, log });
    h.ler();
    v.adicionar({ codigo: "G31234", data: "2026-12-31" });
    a.saiu({ cal: HOME, uid: "u10", series: [{ summary: "Podar", start: day(1), end: day(2) }] });
    s.setApp({ accent: "azul" });
    garbage(dir);
    s.flush({ version: false });
    clearTimeout(s.timer);
    assert.deepEqual([s.arquivo.falha, bad(dir).length, kept(dir).app.accent], ["", 1, "azul"]);
    assert.deepEqual([kept(dir, "apagados").itens.length, kept(dir, "historico").fechado, kept(dir, "voos").voos.length], [2, "2026-12-19", 2]);
    // sumiu, e a hora da cópia do dia chega
    fs.rmSync(path.join(dir, "cronologia.db"));
    s.dailyBackup();
    clearTimeout(s.timer);
    assert.equal(kept(dir).app.accent, "azul");
    assert.match(wasSaying(log, "warn").at(-1), /o banco sumiu/);
    // e a cópia que não deu certo só avisa
    s.banco.dailyBackup = () => {
      throw new Error("ENOSPC: sem espaço");
    };
    s.dailyBackup();
    assert.match(wasSaying(log, "warn").at(-1), /cópia do dia do banco: ENOSPC/);
  });

  it("os anexos de um apagado que só estava no banco que estragou esperam 30 dias", () => {
    const { dir } = files();
    const s = opens(dir);
    s.dailyBackup();
    const a = new Deleted({ dir, banco: s.banco, log: makeLog(), home: home });
    const id = a.saiu({ cal: HOME, uid: "u10", series: [{ summary: "Podar", start: day(1), end: day(2) }] });
    fs.mkdirSync(path.join(dir, "apagados", id), { recursive: true });
    garbage(dir);
    const back = opens(dir);
    let time = Date.now();
    const b = new Deleted({ dir, banco: back.banco, log: makeLog(), home: home, agora: () => time });
    b.limpa();
    assert.deepEqual([b.itens.map((x) => x.id), fs.readdirSync(path.join(dir, "apagados"))], [["a1"], [id]]);
    time += 31 * DAY;
    b.limpa();
    assert.deepEqual([b.itens, fs.readdirSync(path.join(dir, "apagados"))], [[], []]);
  });

  it("ocupado por outro programa ao abrir: o banco está bom, e nada fica no lugar dele", () => {
    const { dir, docs } = files();
    opens(dir);
    withVersion(dir, "20261221-100000-auto", docs.cronologia);
    const other = new DatabaseSync(path.join(dir, "cronologia.db"));
    other.exec("BEGIN EXCLUSIVE");
    Database.espera = 1;
    const s = opens(dir);
    s.flush();
    Database.espera = 5000;
    other.exec("ROLLBACK");
    other.close();
    assert.deepEqual([s.arquivo.naoAbriu, bad(dir), kept(dir).app.accent], [true, [], "rosa"]);
    assert.equal(opens(dir).arquivo.naoAbriu, false, "ao reiniciar, tudo está lá");
  });

  it("a luz que faltou entre tirar o ruim e gravar o bom não faz uma casa nova", () => {
    const dir = tmpDir();
    withVersion(dir, "20261221-100000-auto", files().docs.cronologia);
    fs.writeFileSync(path.join(dir, "voltou.json"), JSON.stringify({ em: at(2026, 12, 21).toISOString() }));
    const s = opens(dir);
    assert.deepEqual([s.nova, s.data.app.accent, kept(dir).app.accent], [undefined, "rosa", "rosa"]);
  });

  it("a cópia de antes: sem nada guardado, segue; com o banco que não responde, é do que está na memória; sem espaço, nada é trocado", () => {
    const s = opens(tmpDir());
    assert.equal(s.previousBackup("antes-de-importar"), "");
    const { dir } = files();
    const log = makeLog();
    const t = opens(dir, log);
    const { ler: read } = t.banco;
    t.banco.ler = () => {
      throw Object.assign(new Error("EIO: de mentira"), { code: "EIO" });
    };
    assert.equal(t.version("auto", true), null);
    assert.equal(wasSaying(log, "warn").at(-1), "Não consegui guardar uma versão: EIO: de mentira");
    const name = t.previousBackup("antes-de-importar");
    assert.match(name, /^cronologia-\d{8}-\d{6}-antes-de-importar\.json$/);
    assert.equal(JSON.parse(fs.readFileSync(path.join(VERSIONS(dir), name), "utf8")).app.accent, "rosa");
    t.banco.ler = read;
    fs.rmSync(VERSIONS(dir), { recursive: true });
    fs.writeFileSync(VERSIONS(dir), "um arquivo no lugar da pasta");
    assert.throws(() => t.replaceAll({ app: {}, calendars: {} }, "antes-de-importar"), { code: "no_copy" });
    assert.deepEqual([t.data.app.accent, kept(dir).app.accent], ["rosa", "rosa"]);
  });

  it("uma versão antiga do app usada no meio: vale a que tem os dados, e a outra fica nas Versões anteriores", () => {
    const { dir, docs } = files();
    opens(dir);
    const after = new Date(Date.now() + DAY);
    const put = (x) => {
      fs.writeFileSync(path.join(dir, "cronologia.json"), JSON.stringify(x));
      fs.utimesSync(path.join(dir, "cronologia.json"), after, after);
    };
    // a casa nova que a versão antiga abriu, sem ninguém mexer (só o que o app anota sozinho): some sem virar versão
    put({ version: 1, calendars: {}, app: { alerts: { meds: false, late: 30, caregivers: [] }, de_antes: "tinha" }, checks: {}, kind_cals: [HOME], ids: { reg1: "todo.casa" }, uma_vez: day(0), gente: ["Ana"], score: { entries: [], history: [], rewards: {}, prizes: {}, current: null, log: [], log_seq: 0, mesadas: [], mesada_ate: null } });
    assert.equal(opens(dir).data.app.accent, "rosa");
    assert.deepEqual(listVersions(VERSIONS(dir)), []);
    // e a que foi restaurada e usada lá: vale ela
    put({ ...docs.cronologia, app: { accent: "ouro" } });
    assert.equal(opens(dir).data.app.accent, "ouro");
    const [v, ...more] = listVersions(VERSIONS(dir));
    assert.deepEqual([v.reason, more.length, v.calendars], ["ficou-de-fora", 0, 2]);
    // outra vez no mesmo segundo: as duas ficam
    put({ ...docs.cronologia, app: { accent: "lilas" } });
    opens(dir);
    assert.deepEqual(listVersions(VERSIONS(dir)).map((x) => x.reason), ["ficou-de-fora", "ficou-de-fora"]);
  });

  it("a que ficou de fora e não coube: fica no lugar até reiniciar, e nada se perde", () => {
    const { dir, docs } = files();
    opens(dir);
    fs.writeFileSync(path.join(dir, "cronologia.json"), JSON.stringify({ ...docs.cronologia, app: { accent: "ouro" } }));
    const after = new Date(Date.now() + DAY);
    fs.utimesSync(path.join(dir, "cronologia.json"), after, after);
    fs.writeFileSync(VERSIONS(dir), "um arquivo no lugar da pasta");
    const log = makeLog();
    assert.equal(opens(dir, log).data.app.accent, "rosa");
    assert.match(wasSaying(log, "warn")[0], /ficou no lugar até reiniciar/);
    fs.rmSync(VERSIONS(dir));
    const { renameSync } = fs;
    fs.renameSync = (src, to) => {
      if (String(to).endsWith("-ficou-de-fora.json")) throw Object.assign(new Error("ENOSPC"), { code: "ENOSPC" });
      return renameSync(src, to);
    };
    try {
      assert.equal(opens(dir).data.app.accent, "rosa");
    } finally {
      fs.renameSync = renameSync;
    }
    assert.deepEqual(fs.readdirSync(VERSIONS(dir)), [], "nem pela metade");
    assert.equal(opens(dir).data.app.accent, "ouro");
    assert.equal(listVersions(VERSIONS(dir)).length, 1);
  });
});

describe("Baixar banco de dados, no servidor", () => {
  const grab = (s, uid) => fetch(`${s.url}/api/export/banco`, { headers: uid ? { "x-remote-user-id": uid } : {} });

  it("só quem administra, com o que acabou de mudar; o texto cortado no meio de um emoji não atrapalha", { timeout: 60000 }, async () => {
    const s = await startStack();
    try {
      const c = await s.client();
      const no = await grab(s, "u-aurora");
      assert.deepEqual([no.status, await no.json()], [403, { error: "Só quem administra baixa o banco de dados.", code: "unauthorized" }]);
      await c.call("cronologia/prefs/set_calendar", { entity_id: HOME, prefs: { name: "Casa \ud83d" } });
      const r = await grab(s, "u-davi");
      assert.deepEqual([r.status, r.headers.get("content-type")], [200, "application/vnd.sqlite3"]);
      assert.match(r.headers.get("content-disposition"), /filename="cronologia-\d{4}-\d\d-\d\d\.db"/);
      const file = path.join(tmpDir(), "cronologia.db");
      fs.writeFileSync(file, Buffer.from(await r.arrayBuffer()));
      assert.match(look(file, "SELECT * FROM v_calendarios")[0].nome, /^Casa /);
      for (const f of ["json", "csv", "zip"]) assert.equal((await fetch(`${s.url}/api/export/${f}`)).status, 200, f);
      await s.reabrirApp();
      assert.ok(fs.existsSync(path.join(s.dirs.data, "cronologia-copia.db")), "ao abrir de novo, a cópia do dia");
      assert.equal(s.guardado().calendars[HOME].name, "Casa \ud83d");
    } finally {
      await s.stop();
    }
  });

  it("os dados que não passaram para o banco: o app abre com os arquivos de antes, e a aba Dados sabe", { timeout: 60000 }, async () => {
    const folder = tmpDir();
    files(folder);
    fs.mkdirSync(path.join(folder, "cronologia.db.montando", "x"), { recursive: true });
    const s = await startStack({ env: { DATA_DIR: folder } });
    try {
      const ws = new WebSocket(`${s.url.replace("http", "ws")}/ws`);
      const heard = [];
      ws.onmessage = (m) => heard.push(JSON.parse(m.data));
      const notice = await waitFor(() => heard.find((m) => m.type === "dados"), { what: "o aviso" });
      assert.deepEqual(notice, { type: "dados", voltou: "", nao_abriu: false, falha: "", sem_banco: true });
      ws.close();
      const c = await s.client();
      await c.call("cronologia/prefs/set_calendar", { entity_id: HOME, prefs: { name: "Nos arquivos" } });
      await waitFor(() => JSON.parse(fs.readFileSync(path.join(folder, "cronologia.json"), "utf8")).calendars[HOME].name === "Nos arquivos", { what: "gravado no arquivo de antes" });
      assert.equal((await grab(s, "u-davi")).status, 200);
      assert.equal(fs.existsSync(path.join(folder, "cronologia.db")), false);
    } finally {
      await s.stop();
    }
  });
});
