// O banco SQLite do CronologIA (data/tables.js, data/store.js e o Baixar banco do servidor): o que vai para ele, as visões que o Excel e o Power BI
// leem e a casa que volta quando ele estraga. O módulo em si está no database.test.mjs. Uma casa inventada (Ana e Beto).
import { at, bancoDe, guardado, makeLog, tmpDir } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Store } from "../rootfs/app/data/store.js";
import { intocada } from "../rootfs/app/data/tables.js";
import { Banco } from "../rootfs/app/shared/database.js";
import { Apagados } from "../rootfs/app/data/deleted.js";
import { Historico } from "../rootfs/app/data/history.js";
import { Voos } from "../rootfs/app/integrations/flights.js";
import { AiUsage } from "../rootfs/app/shared/usage.js";
import { listVersions } from "../rootfs/app/data/data.js";
import { startStack, waitFor } from "./integration/harness.mjs";

const { DatabaseSync } = process.getBuiltinModule("node:sqlite");
const DIA = 86400000;
const CASA = "calendar.casa";
const REM = "calendar.remedios";
// perto de hoje: o que é velho sai sozinho quando o app abre (store.js, prune)
const base = new Date();
const d = (n, h = 10, m = 0) => new Date(base.getFullYear(), base.getMonth(), base.getDate() + n, h, m);
const dois = (n) => String(n).padStart(2, "0");
const dia = (n) => `${d(n).getFullYear()}-${dois(d(n).getMonth() + 1)}-${dois(d(n).getDate())}`;
const REGAR = `${CASA}|u1|${dia(-2)}T08:00:00-03:00`;
const DOSE = `${REM}|u2|${dia(-1).replaceAll("-", "")}T080000`;
const CONTA = `${CASA}|conta|de|luz|${dia(-1)}`; // um id de evento com barras
/** Uma casa com um pouco de tudo o que o CronologIA guarda, nos arquivos de antes. */
function arquivos(dir = tmpDir("cronologia-banco-")) {
  const docs = {
    cronologia: {
      version: 1,
      calendars: { [CASA]: { name: "Casa da Ana", color: "menta" }, "calendar.velho": { hidden: true } },
      app: {
        accent: "rosa",
        people: {
          Ana: { nasc: "1990-03-02", vac: { "fa:1": "2001-05-06", gripe: ["sim", "2026-04-10"], "hb:1": "nao" }, vacx: [{ id: "x1", nome: "Alergia", datas: ["2026-01-02"] }], docs: [{ id: "d1234", t: "passaporte", vence: "2031-02-03" }, { id: "d1235", t: "seguro", nome: "Seguro do carro", vence: "" }], alergias: ["leite", "ovo"], alergia_outra: "Kiwi" },
          Rex: { pet: true, care: "Ana" },
        },
      },
      checks: {
        [REGAR]: { at: d(-2, 9).toISOString(), by: "Ana", kind: "rotina" },
        [DOSE]: { at: d(-1, 8, 5).toISOString(), by: "Beto", kind: "remedio", tirou: { chave: "calcio|ana", n: 1 } },
        [CONTA]: { at: d(-1, 11).toISOString(), by: "", kind: "conta", skipped: true, frac: 0.5 },
        [`${CASA}|u4|${dia(0)}`]: { at: d(-1, 12).toISOString(), by: "Beto", kind: "manutencao", moved: { cal: CASA, uid: "u4", start: dia(0), end: dia(1), day: dia(-1), summary: "Limpar o filtro" } },
      },
      parts: { [`${CASA}|u1`]: { done: 0.5, list: [{ frac: 0.5, entry: REGAR, by: "Ana", points: 3, at: d(-2, 9).toISOString() }] } },
      sent: { [DOSE]: { targets: ["mobile_app_ana"], on: d(-1, 8).toISOString() } },
      mirror: { [`rot|${CASA}|u1`]: { list: "todo.casa", uid: "t1", type: "rotina", written: { summary: "Regar as plantas", dueKey: `${dia(1)} 08:00`, points: 5 } } },
      ids: { reg1: "todo.casa" },
      kind_cals: [CASA],
      longe: { [CASA]: { dias: [dia(200)], varrido: dia(0) } },
      trocas: [],
      caminho: [],
      away_cal: { splits: [], moved: [] },
      med_info: { "calcio|ana": { resumo: "Para os ossos.", como_tomar: ["Com comida", "À noite"], efeitos_colaterais: [], cuidados: [], interacoes: ["Leite"], confere: true, aviso_dose: "", nome: "Cálcio", quem: "Ana", perfil: "mulher", em: d(-9).toISOString() } },
      estoque: { "calcio|ana": { nome: "Cálcio", quem: "Ana", tem: 29, sai: 1, em: d(-1, 8).toISOString() } },
      vez: { [`${CASA}|u5`]: { nome: "Beto", i: 1, rotina: "Lavar a louça", em: d(-1).toISOString() } },
      avisar: { [`${CASA}|u6`]: { min: 60, em: d(-1).toISOString() } },
      sair: { [`${CASA}|u6`]: { min: 15, em: d(-1).toISOString() } },
      etiquetas: { "tag-1": { chave: `rotina|${CASA}|u1`, nome: "Regar as plantas" } },
      aparelhos: {},
      preparos: { modelos: {}, feitos: { [`${CASA}|u7`]: { nome: "Festa do Beto", data: dia(9), modelo: "festa", lista: "todo.casa", em: d(-1).toISOString(), tarefas: [{ nome: "Encomendar o bolo", dias: 7, prazo: dia(2), feita: true }, { nome: "Convidar", dias: 5, prazo: dia(4) }] } } },
      contagens: { [`${CASA}|u7`]: { nome: "Festa do Beto", data: dia(9), figura: "festa" } },
      folhas: { [`${CASA}|u1`]: { id: "pg1", titulo: "Como regar" } },
      malas: { fora: { de: dia(3), ate: dia(8), reserva: 2, na: { "calcio|Ana": 7 } } },
      faxina: { guia: "", contas: {} },
      medidas: { Ana: [{ id: "m1", t: "peso", v: 62.4, em: d(-3).toISOString() }, { id: "m2", t: "pressao", v: 120, w: 80, em: d(-2).toISOString(), de: "cel" }] },
      medidas_cel: {},
      carros: [{ id: "c1", nome: "Carro da Ana", sensor: "", por_mes: 900, leituras: [{ em: dia(-40), km: 41000 }, { em: dia(-3), km: 42150 }] }],
      carros_dia: { [`${CASA}|u8`]: dia(30) },
      carros_saidos: [],
      gente: ["Ana", "Beto"],
      score: {
        entries: [{ key: REGAR, at: d(-2, 9).toISOString(), who: "Ana", points: 5, title: "Regar as plantas", kind: "rotina" }],
        history: [{ key: dia(-20), start: dia(-20), end: dia(-13), totals: { Ana: 40, Beto: 25 }, winner: "Ana", reward: "Pizza", delivered: true }],
        rewards: {},
        prizes: {},
        current: { key: dia(-6), start: dia(-6), end: dia(1) },
        log: [{ id: 1, at: d(-2, 9).toISOString(), type: "ganhou", key: REGAR, who: "Ana", points: 5, title: "Regar as plantas", kind: "rotina", by: "Beto", via: "ResolvIA" }],
        log_seq: 1,
        mesadas: [],
        mesada_ate: null,
      },
      uma_vez: dia(-7),
    },
    apagados: { versao: 1, itens: [{ id: "a1", em: Date.now() - DIA, nome: "Casa da Ana", cal: CASA, uid: "u9", series: [{ summary: "Dentista", start: `${dia(5)}T15:00:00-03:00`, end: `${dia(5)}T16:00:00-03:00`, location: "Clínica", description: "Levar o cartão" }] }] },
    historico: { versao: 1, desde: "2026-11-01", fechado: "2026-12-19", dias: { "2026-12-19": { [CASA]: { e: 4, f: 3, pes: { Ana: { r: 2, m: 1 } }, d: { t: 0, a: 0, p: 0, min: 0 } }, [REM]: { e: 0, f: 0, pes: {}, d: { t: 2, a: 1, p: 1, min: 45 } } } }, meses: { "2026-12": { [CASA]: { e: 40, f: 30, pes: { Ana: { r: 20, m: 10 } }, d: { t: 0, a: 0, p: 0, min: 0 } } } } },
    voos: { voos: [{ id: "v1", codigo: "LA3021", data: "2026-12-30", nota: "Ida", status: { situacao: "scheduled", situacao_txt: "Programado", origem: "GRU", destino: "GIG", partida_prev: "2026-12-30 14:00", partida_est: "2026-12-30 14:20", partida_real: "", chegada_prev: "2026-12-30 15:00", chegada_est: "", chegada_real: "", atraso_min: 20 }, avisado: {} }], cota: { mes: "2026-12", usadas: 3, limite: 1000 } },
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
const estraga = (dir, sql) => {
  const c = new DatabaseSync(path.join(dir, "cronologia.db"));
  c.exec(sql);
  c.close();
};
const ruins = (dir) => fs.readdirSync(dir).filter((f) => /^cronologia\.db\.ruim-\d{8}-\d{6}$/.test(f));
const dizia = (log, como) => log.lines.filter(([c]) => c === como).map(([, texto]) => texto);
const abre = (dir, log = makeLog()) => {
  const s = new Store(dir, log);
  clearTimeout(s.timer);
  return s;
};
const casa = { calState: () => new Map(), features: () => 7 };
const VERSOES = (dir) => path.join(dir, "versoes");
const comVersao = (dir, nome, dados) => {
  fs.mkdirSync(VERSOES(dir), { recursive: true });
  fs.writeFileSync(path.join(VERSOES(dir), `cronologia-${nome}.json`), JSON.stringify(dados));
};
const lixo = (dir) => fs.writeFileSync(path.join(dir, "cronologia.db"), "não é um banco".repeat(20));

describe("os dados do CronologIA no banco", () => {
  it("tudo passa na primeira abertura, igual, e os arquivos ficam em antes-do-sqlite", () => {
    const { dir, docs } = arquivos();
    const log = makeLog();
    const s = abre(dir, log);
    for (const [n, x] of Object.entries(docs)) assert.equal(JSON.stringify(guardado(dir, n === "cronologia" ? "dados" : n)), JSON.stringify(x), n);
    assert.deepEqual(fs.readdirSync(dir).sort(), ["antes-do-sqlite", "cronologia.db"]);
    assert.deepEqual(fs.readdirSync(path.join(dir, "antes-do-sqlite")).sort(), Object.keys(docs).map((n) => `${n}.json`).sort());
    assert.deepEqual(log.lines.map(([como]) => como), ["info"]);
    assert.deepEqual(s.data, docs.cronologia, "o app abre com tudo");
    assert.equal(s.nova, undefined);
    assert.equal(new Apagados({ dir, banco: s.banco, log, home: casa }).lista().length, 1);
    assert.equal(new Historico({ banco: s.banco, log }).ler().fechado, "2026-12-19");
    assert.equal(new Voos({ dir, banco: s.banco, log }).listar()[0].codigo, "LA3021");
    // gravar a mesma casa não mexe em linha nenhuma; uma marcação a mais, só na dela
    s.flush({ version: false });
    s.setCheck(`${CASA}|u1|${dia(-1)}T08:00:00-03:00`, { by: "Ana", kind: "rotina" });
    clearTimeout(s.timer);
    assert.equal(s.banco.gravar("dados", s.data), 1);
  });

  it("as visões abrem com nomes de gente e batem com os dados", () => {
    const { dir } = arquivos();
    abre(dir);
    const v = visoes(path.join(dir, "cronologia.db"));
    assert.deepEqual(Object.keys(v).sort(), [
      "v_apagados", "v_calendarios", "v_carros", "v_carros_km", "v_contagens", "v_dias", "v_dias_das_pessoas", "v_documentos", "v_extrato", "v_feitas_em_parte", "v_levadas_ao_resolvia", "v_malas", "v_marcacoes", "v_medidas", "v_meses", "v_pessoas",
      "v_placares", "v_pontos", "v_preparativos", "v_remedios_em_casa", "v_revezam", "v_sobre_os_remedios", "v_uso_ia", "v_uso_ia_pedidos", "v_vacinas", "v_voos",
    ]);
    assert.deepEqual(v.v_calendarios, [{ id: CASA, nome: "Casa da Ana", cor: "menta", escondido: 0 }, { id: "calendar.velho", nome: null, cor: null, escondido: 1 }]);
    assert.deepEqual(v.v_marcacoes, [
      { marcado_em: `${dia(-2)} 09:00:00`, o_que: "Regar as plantas", calendario: "Casa da Ana", para_quando: `${dia(-2)} 08:00`, tipo: "rotina", quem: "Ana", pulada: 0, quanto: 1 },
      { marcado_em: `${dia(-1)} 08:05:00`, o_que: "calcio", calendario: REM, para_quando: `${dia(-1)} 08:00`, tipo: "remedio", quem: "Beto", pulada: 0, quanto: 1 },
      { marcado_em: `${dia(-1)} 11:00:00`, o_que: null, calendario: "Casa da Ana", para_quando: dia(-1), tipo: "conta", quem: "", pulada: 1, quanto: 0.5 },
      { marcado_em: `${dia(-1)} 12:00:00`, o_que: "Limpar o filtro", calendario: "Casa da Ana", para_quando: dia(0), tipo: "manutencao", quem: "Beto", pulada: 0, quanto: 1 },
    ]);
    assert.deepEqual(v.v_feitas_em_parte, [{ o_que: "Regar as plantas", quanto: 0.5, quem: "Ana", pontos: 3, feita_em: `${dia(-2)} 09:00:00` }]);
    assert.deepEqual(v.v_pontos, [{ quando: `${dia(-2)} 09:00:00`, quem: "Ana", pontos: 5, o_que: "Regar as plantas", tipo: "rotina" }]);
    assert.deepEqual(v.v_extrato, [{ quando: `${dia(-2)} 09:00:00`, o_que_houve: "ganhou", quem: "Ana", pontos: 5, o_que: "Regar as plantas", de_quem_era: null, anotado_por: "Beto", por_onde: "ResolvIA" }]);
    assert.deepEqual(v.v_placares, [
      { de: dia(-20), ate: dia(-13), pessoa: "Ana", pontos: 40, venceu: 1, premio: "Pizza", entregue: 1 },
      { de: dia(-20), ate: dia(-13), pessoa: "Beto", pontos: 25, venceu: 0, premio: "Pizza", entregue: 1 },
    ]);
    assert.deepEqual(v.v_remedios_em_casa, [{ remedio: "Cálcio", pessoa: "Ana", tem: 29, sai_por_dose: 1, contado_em: `${dia(-1)} 08:00:00` }]);
    assert.deepEqual([v.v_sobre_os_remedios[0].para_que_serve, v.v_sobre_os_remedios[0].como_tomar, v.v_sobre_os_remedios[0].cuidados, v.v_sobre_os_remedios[0].nao_misturar], ["Para os ossos.", "Com comida\nÀ noite", null, "Leite"]);
    assert.deepEqual(v.v_medidas, [
      { pessoa: "Ana", quando: `${dia(-3)} 10:00:00`, tipo: "peso", valor: 62.4, minima: null, do_celular: 0 },
      { pessoa: "Ana", quando: `${dia(-2)} 10:00:00`, tipo: "pressao", valor: 120, minima: 80, do_celular: 1 },
    ]);
    assert.deepEqual(v.v_pessoas, [
      { nome: "Ana", pet: 0, nascimento: "1990-03-02", quem_cuida: null, alergias: "leite, ovo", outras_alergias: "Kiwi" },
      { nome: "Rex", pet: 1, nascimento: null, quem_cuida: "Ana", alergias: null, outras_alergias: null },
    ]);
    assert.deepEqual(v.v_vacinas.map((x) => [x.pessoa, x.vacina, x.quando]), [["Ana", "Alergia", "2026-01-02"], ["Ana", "Febre amarela, 1ª dose", "2001-05-06"], ["Ana", "Gripe", "2026-04-10"], ["Ana", "Gripe", "tomada, sem o dia"], ["Ana", "Hepatite B, 1ª dose", "não precisa"]]);
    assert.deepEqual(v.v_documentos, [{ pessoa: "Ana", documento: "Seguro do carro", vence: null }, { pessoa: "Ana", documento: "Passaporte", vence: "2031-02-03" }]);
    assert.deepEqual(v.v_carros, [{ carro: "Carro da Ana", km_por_mes: 900, km: 42150, lido_em: dia(-3) }]);
    assert.deepEqual(v.v_carros_km.map((x) => x.km), [41000, 42150]);
    assert.deepEqual(v.v_contagens, [{ compromisso: "Festa do Beto", dia: dia(9), calendario: "Casa da Ana" }]);
    assert.deepEqual(v.v_revezam, [{ rotina: "Lavar a louça", de_quem_e_a_vez: "Beto", desde: `${dia(-1)} 10:00:00` }]);
    assert.deepEqual(v.v_preparativos, [{ compromisso: "Festa do Beto", dia: dia(9), tarefa: "Encomendar o bolo", prazo: dia(2), feita: 1 }, { compromisso: "Festa do Beto", dia: dia(9), tarefa: "Convidar", prazo: dia(4), feita: 0 }]);
    assert.deepEqual(v.v_malas, [{ saida: dia(3), volta: dia(8), remedio: "calcio", pessoa: "Ana", na_mala: 7 }]);
    assert.deepEqual(v.v_levadas_ao_resolvia, [{ tarefa: "Regar as plantas", tipo: "rotina", prazo: `${dia(1)} 08:00`, lista: "todo.casa" }]);
    assert.deepEqual(v.v_dias, [
      { dia: "2026-12-19", calendario: "Casa da Ana", esperadas: 4, feitas: 3, doses_na_hora: 0, doses_atrasadas: 0, minutos_de_atraso: 0, doses_sem_marcar: 0 },
      { dia: "2026-12-19", calendario: REM, esperadas: 0, feitas: 0, doses_na_hora: 2, doses_atrasadas: 1, minutos_de_atraso: 45, doses_sem_marcar: 1 },
    ]);
    assert.deepEqual(v.v_dias_das_pessoas, [{ dia: "2026-12-19", calendario: "Casa da Ana", pessoa: "Ana", rotinas: 2, manutencoes: 1 }]);
    assert.deepEqual([v.v_meses[0].mes, v.v_meses[0].feitas], ["2026-12", 30]);
    assert.deepEqual([v.v_apagados[0].calendario, v.v_apagados[0].evento, v.v_apagados[0].comeca, v.v_apagados[0].local], ["Casa da Ana", "Dentista", `${dia(5)} 15:00`, "Clínica"]);
    assert.deepEqual(v.v_voos, [{ voo: "LA3021", dia: "2026-12-30", observacao: "Ida", situacao: "Programado", de: "GRU", para: "GIG", partida: "2026-12-30 14:20", chegada: "2026-12-30 15:00", atraso_minutos: 20 }]);
    assert.deepEqual(v.v_uso_ia, [{ dia: "2026-12-19", pedidos: 3, tokens: 1200, segundos: 4.5, erros: 1, sem_limite: 0, custo_dolar: 0.0123 }]);
    assert.deepEqual([v.v_uso_ia_pedidos[0].quando, v.v_uso_ia_pedidos[0].pedido], ["2026-12-19 10:00:00", "conversa"]);
  });

  it("o Uso da IA também fica no banco, e o que não se lê não é gravado por cima", () => {
    const { dir } = arquivos();
    const s = abre(dir);
    const novo = (log) => new AiUsage({ dir, sensor: "sensor.x", label: "CronologIA", log, banco: s.banco });
    const u = novo(makeLog());
    u.record({ kind: "fotos", entity: "ai_task.casa", input: 400, result: "ok" });
    assert.deepEqual([u.read().ultimas.length, fs.existsSync(path.join(dir, "uso_ia.json"))], [2, false]);
    estraga(dir, "UPDATE uso_ia_dias SET dados = '{'");
    const log = makeLog();
    novo(log).record({ kind: "fotos" });
    assert.match(dizia(log, "warn")[0], /^Uso da IA: o banco estragou/);
  });

  it("a casa em que ninguém mexeu, e a em que alguém mexeu", () => {
    const { dir, docs } = arquivos();
    const s = abre(tmpDir());
    s.setApp({ alerts: { meds: false, late: 30, caregivers: [] }, de_antes: "ver" }); // como o server.js abre uma casa nova
    clearTimeout(s.timer);
    assert.equal(intocada(s.data), true);
    const { sent, mirror, ids, kind_cals, longe, gente, uma_vez } = docs.cronologia;
    assert.equal(intocada({ ...s.data, sent, mirror, ids, kind_cals, longe, gente, uma_vez }), true, "o que o app anota sozinho");
    for (const k of ["calendars", "checks", "parts", "med_info", "estoque", "vez", "avisar", "sair", "etiquetas", "preparos", "contagens", "folhas", "malas", "medidas", "carros", "score"]) assert.equal(intocada({ ...s.data, [k]: docs.cronologia[k] }), false, k);
    for (const app of [{ accent: "rosa" }, { alerts: { meds: true } }, { alerts: { meds: false, late: 60 } }, { alerts: { meds: false, late: 30, caregivers: ["Ana"] } }, { people: { Ana: {} , Beto: { pet: true } } }]) assert.equal(intocada({ ...s.data, app }), false, JSON.stringify(app));
    assert.equal(intocada(abre(dir).data), false);
    assert.equal(intocada({}), true);
  });
});

describe("o banco que não abre", () => {
  it("volta sozinho à versão mais nova que abre, com o ruim guardado ao lado e o resto da cópia do dia", () => {
    const { dir, docs } = arquivos();
    abre(dir).copiaDoDia();
    const velho = at(2026, 12, 20, 10);
    fs.utimesSync(path.join(dir, "cronologia-copia.db"), velho, velho);
    const um = { ...docs.cronologia, app: { accent: "verde" } };
    comVersao(dir, "20261221-100000-auto", um);
    comVersao(dir, "20261225-100000-ficou-de-fora", { ...um, app: { accent: "azul" } });
    lixo(dir);
    const log = makeLog();
    const s = abre(dir, log);
    assert.equal(s.data.app.accent, "verde", "a que ficou de fora é de outra linha do tempo: não serve");
    assert.match(dizia(log, "warn")[0], /^Não consegui ler .*cronologia\.db: .*Ele ficou guardado em cronologia\.db\.ruim-\d{8}-\d{6}\. Abri a versão anterior cronologia-20261221-100000-auto\.json\.$/);
    assert.equal(fs.readFileSync(path.join(dir, ruins(dir)[0]), "utf8"), "não é um banco".repeat(20));
    assert.deepEqual([guardado(dir).app, guardado(dir, "historico"), guardado(dir, "voos"), guardado(dir, "uso_ia")], [um.app, docs.historico, docs.voos, docs.uso_ia]);
    assert.deepEqual([s.banco.conferir(), s.nova], ["", undefined]);
  });

  it("sem nenhuma outra, a que ficou de fora serve", () => {
    const { dir, docs } = arquivos();
    abre(dir);
    comVersao(dir, "20261225-100000-ficou-de-fora", { ...docs.cronologia, app: { accent: "azul" } });
    lixo(dir);
    assert.equal(abre(dir).data.app.accent, "azul");
  });

  it("a cópia do dia mais nova que as versões vale mais; sem nenhuma das duas, nada é gravado por cima", () => {
    const { dir, docs } = arquivos();
    const s = abre(dir);
    s.setApp({ accent: "azul" });
    s.flush({ version: false });
    s.copiaDoDia();
    comVersao(dir, "20261221-100000-auto", docs.cronologia);
    lixo(dir);
    const volta = abre(dir);
    assert.equal(volta.data.app.accent, "azul");
    assert.ok(Date.now() - Date.parse(volta.arquivo.voltou) < 60000, "a hora da cópia");
    const vazia = arquivos().dir;
    abre(vazia);
    lixo(vazia);
    const v = abre(vazia);
    v.setApp({ accent: "azul" });
    v.flush();
    assert.deepEqual([v.arquivo.naoAbriu, v.nova, fs.readFileSync(path.join(vazia, "cronologia.db"), "utf8")], [true, undefined, "não é um banco".repeat(20)]);
    v.copiaDoDia();
    assert.equal(fs.existsSync(path.join(vazia, "cronologia-copia.db")), false);
    v.replaceAll(docs.cronologia, "antes-de-restaurar");
    assert.deepEqual([guardado(vazia).app.accent, ruins(vazia).length, v.arquivo.falha], ["rosa", 1, ""]);
  });

  it("com um pedaço estragado que ainda deixa ler as marcações, o banco é refeito com elas ao abrir, sem voltar no tempo", () => {
    const { dir, docs } = arquivos();
    abre(dir);
    estraga(dir, "UPDATE meses SET dados = '{'");
    const log = makeLog();
    const s = abre(dir, log);
    assert.match(dizia(log, "warn")[0], /cronologia\.db: o banco estragou .*Faço outro banco com os dados de agora\.$/);
    assert.deepEqual([s.arquivo.voltou, ruins(dir).length, guardado(dir).checks, guardado(dir, "voos")], ["", 1, docs.cronologia.checks, docs.voos]);
    assert.deepEqual([bancoDe(dir).lerSe("historico"), s.banco.conferir()], [{}, ""], "só o pedaço estragado recomeça");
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
    assert.match(dizia(log, "warn").at(-1), /^Não consegui conferir o banco: EIO/);
  });

  it("estraga com o app aberto: é refeito com o que está na memória, e nada se perde", () => {
    const { dir } = arquivos();
    const log = makeLog();
    const s = abre(dir, log);
    const a = new Apagados({ dir, banco: s.banco, log, home: casa });
    const h = new Historico({ banco: s.banco, log });
    const v = new Voos({ dir, banco: s.banco, log });
    h.ler();
    v.adicionar({ codigo: "G31234", data: "2026-12-31" });
    a.saiu({ cal: CASA, uid: "u10", series: [{ summary: "Podar", start: dia(1), end: dia(2) }] });
    s.setApp({ accent: "azul" });
    lixo(dir);
    s.flush({ version: false });
    clearTimeout(s.timer);
    assert.deepEqual([s.arquivo.falha, ruins(dir).length, guardado(dir).app.accent], ["", 1, "azul"]);
    assert.deepEqual([guardado(dir, "apagados").itens.length, guardado(dir, "historico").fechado, guardado(dir, "voos").voos.length], [2, "2026-12-19", 2]);
    // sumiu, e a hora da cópia do dia chega
    fs.rmSync(path.join(dir, "cronologia.db"));
    s.copiaDoDia();
    clearTimeout(s.timer);
    assert.equal(guardado(dir).app.accent, "azul");
    assert.match(dizia(log, "warn").at(-1), /o banco sumiu/);
    // e a cópia que não deu certo só avisa
    s.banco.copiaDoDia = () => {
      throw new Error("ENOSPC: sem espaço");
    };
    s.copiaDoDia();
    assert.match(dizia(log, "warn").at(-1), /cópia do dia do banco: ENOSPC/);
  });

  it("os anexos de um apagado que só estava no banco que estragou esperam 30 dias", () => {
    const { dir } = arquivos();
    const s = abre(dir);
    s.copiaDoDia();
    const a = new Apagados({ dir, banco: s.banco, log: makeLog(), home: casa });
    const id = a.saiu({ cal: CASA, uid: "u10", series: [{ summary: "Podar", start: dia(1), end: dia(2) }] });
    fs.mkdirSync(path.join(dir, "apagados", id), { recursive: true });
    lixo(dir);
    const volta = abre(dir);
    let hora = Date.now();
    const b = new Apagados({ dir, banco: volta.banco, log: makeLog(), home: casa, agora: () => hora });
    b.limpa();
    assert.deepEqual([b.itens.map((x) => x.id), fs.readdirSync(path.join(dir, "apagados"))], [["a1"], [id]]);
    hora += 31 * DIA;
    b.limpa();
    assert.deepEqual([b.itens, fs.readdirSync(path.join(dir, "apagados"))], [[], []]);
  });

  it("ocupado por outro programa ao abrir: o banco está bom, e nada fica no lugar dele", () => {
    const { dir, docs } = arquivos();
    abre(dir);
    comVersao(dir, "20261221-100000-auto", docs.cronologia);
    const outro = new DatabaseSync(path.join(dir, "cronologia.db"));
    outro.exec("BEGIN EXCLUSIVE");
    Banco.espera = 1;
    const s = abre(dir);
    s.flush();
    Banco.espera = 5000;
    outro.exec("ROLLBACK");
    outro.close();
    assert.deepEqual([s.arquivo.naoAbriu, ruins(dir), guardado(dir).app.accent], [true, [], "rosa"]);
    assert.equal(abre(dir).arquivo.naoAbriu, false, "ao reiniciar, tudo está lá");
  });

  it("a luz que faltou entre tirar o ruim e gravar o bom não faz uma casa nova", () => {
    const dir = tmpDir();
    comVersao(dir, "20261221-100000-auto", arquivos().docs.cronologia);
    fs.writeFileSync(path.join(dir, "voltou.json"), JSON.stringify({ em: at(2026, 12, 21).toISOString() }));
    const s = abre(dir);
    assert.deepEqual([s.nova, s.data.app.accent, guardado(dir).app.accent], [undefined, "rosa", "rosa"]);
  });

  it("a cópia de antes: sem nada guardado, segue; com o banco que não responde, é do que está na memória; sem espaço, nada é trocado", () => {
    const s = abre(tmpDir());
    assert.equal(s.copiaDeAntes("antes-de-importar"), "");
    const { dir } = arquivos();
    const log = makeLog();
    const t = abre(dir, log);
    const { ler } = t.banco;
    t.banco.ler = () => {
      throw Object.assign(new Error("EIO: de mentira"), { code: "EIO" });
    };
    assert.equal(t.version("auto", true), null);
    assert.equal(dizia(log, "warn").at(-1), "Não consegui guardar uma versão: EIO: de mentira");
    const nome = t.copiaDeAntes("antes-de-importar");
    assert.match(nome, /^cronologia-\d{8}-\d{6}-antes-de-importar\.json$/);
    assert.equal(JSON.parse(fs.readFileSync(path.join(VERSOES(dir), nome), "utf8")).app.accent, "rosa");
    t.banco.ler = ler;
    fs.rmSync(VERSOES(dir), { recursive: true });
    fs.writeFileSync(VERSOES(dir), "um arquivo no lugar da pasta");
    assert.throws(() => t.replaceAll({ app: {}, calendars: {} }, "antes-de-importar"), { code: "no_copy" });
    assert.deepEqual([t.data.app.accent, guardado(dir).app.accent], ["rosa", "rosa"]);
  });

  it("uma versão antiga do app usada no meio: vale a que tem os dados, e a outra fica nas Versões anteriores", () => {
    const { dir, docs } = arquivos();
    abre(dir);
    const depois = new Date(Date.now() + DIA);
    const poe = (x) => {
      fs.writeFileSync(path.join(dir, "cronologia.json"), JSON.stringify(x));
      fs.utimesSync(path.join(dir, "cronologia.json"), depois, depois);
    };
    // a casa nova que a versão antiga abriu, sem ninguém mexer (só o que o app anota sozinho): some sem virar versão
    poe({ version: 1, calendars: {}, app: { alerts: { meds: false, late: 30, caregivers: [] }, de_antes: "tinha" }, checks: {}, kind_cals: [CASA], ids: { reg1: "todo.casa" }, uma_vez: dia(0), gente: ["Ana"], score: { entries: [], history: [], rewards: {}, prizes: {}, current: null, log: [], log_seq: 0, mesadas: [], mesada_ate: null } });
    assert.equal(abre(dir).data.app.accent, "rosa");
    assert.deepEqual(listVersions(VERSOES(dir)), []);
    // e a que foi restaurada e usada lá: vale ela
    poe({ ...docs.cronologia, app: { accent: "ouro" } });
    assert.equal(abre(dir).data.app.accent, "ouro");
    const [v, ...mais] = listVersions(VERSOES(dir));
    assert.deepEqual([v.reason, mais.length, v.calendars], ["ficou-de-fora", 0, 2]);
    // outra vez no mesmo segundo: as duas ficam
    poe({ ...docs.cronologia, app: { accent: "lilas" } });
    abre(dir);
    assert.deepEqual(listVersions(VERSOES(dir)).map((x) => x.reason), ["ficou-de-fora", "ficou-de-fora"]);
  });

  it("a que ficou de fora e não coube: fica no lugar até reiniciar, e nada se perde", () => {
    const { dir, docs } = arquivos();
    abre(dir);
    fs.writeFileSync(path.join(dir, "cronologia.json"), JSON.stringify({ ...docs.cronologia, app: { accent: "ouro" } }));
    const depois = new Date(Date.now() + DIA);
    fs.utimesSync(path.join(dir, "cronologia.json"), depois, depois);
    fs.writeFileSync(VERSOES(dir), "um arquivo no lugar da pasta");
    const log = makeLog();
    assert.equal(abre(dir, log).data.app.accent, "rosa");
    assert.match(dizia(log, "warn")[0], /ficou no lugar até reiniciar/);
    fs.rmSync(VERSOES(dir));
    const { renameSync } = fs;
    fs.renameSync = (de, para) => {
      if (String(para).endsWith("-ficou-de-fora.json")) throw Object.assign(new Error("ENOSPC"), { code: "ENOSPC" });
      return renameSync(de, para);
    };
    try {
      assert.equal(abre(dir).data.app.accent, "rosa");
    } finally {
      fs.renameSync = renameSync;
    }
    assert.deepEqual(fs.readdirSync(VERSOES(dir)), [], "nem pela metade");
    assert.equal(abre(dir).data.app.accent, "ouro");
    assert.equal(listVersions(VERSOES(dir)).length, 1);
  });
});

describe("Baixar banco, no servidor", () => {
  const pega = (s, uid) => fetch(`${s.url}/api/export/banco`, { headers: uid ? { "x-remote-user-id": uid } : {} });

  it("só quem administra, com o que acabou de mudar; o texto cortado no meio de um emoji não atrapalha", { timeout: 60000 }, async () => {
    const s = await startStack();
    try {
      const c = await s.client();
      const nao = await pega(s, "u-aurora");
      assert.deepEqual([nao.status, await nao.json()], [403, { error: "Só quem administra baixa o banco de dados.", code: "unauthorized" }]);
      await c.call("cronologia/prefs/set_calendar", { entity_id: CASA, prefs: { name: "Casa \ud83d" } });
      const r = await pega(s, "u-davi");
      assert.deepEqual([r.status, r.headers.get("content-type")], [200, "application/vnd.sqlite3"]);
      assert.match(r.headers.get("content-disposition"), /filename="cronologia-\d{4}-\d\d-\d\d\.db"/);
      const arq = path.join(tmpDir(), "cronologia.db");
      fs.writeFileSync(arq, Buffer.from(await r.arrayBuffer()));
      assert.match(olha(arq, "SELECT * FROM v_calendarios")[0].nome, /^Casa /);
      for (const f of ["json", "csv", "zip"]) assert.equal((await fetch(`${s.url}/api/export/${f}`)).status, 200, f);
      await s.reabrirApp();
      assert.ok(fs.existsSync(path.join(s.dirs.data, "cronologia-copia.db")), "ao abrir de novo, a cópia do dia");
      assert.equal(s.guardado().calendars[CASA].name, "Casa \ud83d");
    } finally {
      await s.stop();
    }
  });

  it("os dados que não passaram para o banco: o app abre com os arquivos de antes, e a aba Dados sabe", { timeout: 60000 }, async () => {
    const pasta = tmpDir();
    arquivos(pasta);
    fs.mkdirSync(path.join(pasta, "cronologia.db.montando", "x"), { recursive: true });
    const s = await startStack({ env: { DATA_DIR: pasta } });
    try {
      const ws = new WebSocket(`${s.url.replace("http", "ws")}/ws`);
      const ouviu = [];
      ws.onmessage = (m) => ouviu.push(JSON.parse(m.data));
      const aviso = await waitFor(() => ouviu.find((m) => m.type === "dados"), { what: "o aviso" });
      assert.deepEqual(aviso, { type: "dados", voltou: "", nao_abriu: false, falha: "", sem_banco: true });
      ws.close();
      const c = await s.client();
      await c.call("cronologia/prefs/set_calendar", { entity_id: CASA, prefs: { name: "Nos arquivos" } });
      await waitFor(() => JSON.parse(fs.readFileSync(path.join(pasta, "cronologia.json"), "utf8")).calendars[CASA].name === "Nos arquivos", { what: "gravado no arquivo de antes" });
      assert.equal((await pega(s, "u-davi")).status, 200);
      assert.equal(fs.existsSync(path.join(pasta, "cronologia.db")), false);
    } finally {
      await s.stop();
    }
  });
});
