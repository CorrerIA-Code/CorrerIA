import test from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { memoriaChartStats, memoryCards, memoryNumbers, memoriaIndicators, reminders7Days, itemsOf, itemKey, histOk, daysBetween, dayLevel, lastWrittenDay, WEEKS } from "../rootfs/app/services/chart-data.js";
import { clockOf, panelOf, cutMarked, nextOf } from "../rootfs/app/integrations/shared-now.js";
import * as U from "../frontend/src/helpers/util.js";
import { toIsoDay } from "../rootfs/app/shared/dates.js";

test("util: cobre cores, texto, datas e imagem", async () => {
  const blue = U.colorById("azul");
  assert.equal(U.hexToRgba("#fff", 0.5), "rgba(255, 255, 255, 0.5)");
  assert.match(U.colorVars(blue, true), /--c:#62B5FF/);
  assert.match(U.colorVars(blue, false), /--ci:#0B67A8/);
  assert.equal(U.foldKeepLength("Café"), "cafe");
  assert.equal(U.plural(1, "item", "itens"), "1 item");
  assert.equal(U.plural(2, "item", "itens"), "2 itens");
  assert.equal(U.clip("curto", 10), "curto");
  assert.equal(U.clip("texto bem grande aqui", 10), "texto bem…");
  const ref = new Date(2026, 11, 8, 10, 30);
  assert.equal(U.ymd(U.fromYmd("2026-12-08")), "2026-12-08");
  assert.match(U.writtenAt(ref.getTime(), ref), /^hoje/);
  assert.match(U.writtenAt(ref.getTime() - 86400000, ref), /^ontem/);
  assert.match(U.writtenAt(new Date(2026, 9, 17, 10, 0).getTime(), ref), /17 out$/);
  assert.match(U.writtenAt(new Date(2025, 9, 17, 10, 0).getTime(), ref), /2025$/);
  assert.equal(U.newId().length, 12);
  assert.equal(U.greeting("Ana Silva", new Date(2026, 11, 8, 9, 0)), "Bom dia, Ana");
  assert.equal(U.greeting("", new Date(2026, 11, 8, 15, 0)), "Boa tarde");
  assert.equal(U.greeting("Beto", new Date(2026, 11, 8, 22, 0)), "Boa noite, Beto");

  // prepareImage (caminho canvas e fallback)
  const prevFR = globalThis.FileReader, prevCIB = globalThis.createImageBitmap, prevDoc = globalThis.document, prevUrl = URL.createObjectURL;
  try {
    globalThis.FileReader = class {
      readAsDataURL(b) {
        if (b && b.fail) return this.onerror && ((this.error = new Error("falhou")), this.onerror());
        this.result = "data:image/jpeg;base64,QUFB";
        this.onload();
      }
    };
    URL.createObjectURL = () => "blob:ok";
    globalThis.createImageBitmap = async () => ({ width: 2000, height: 1000, close() {} });
    globalThis.document = {
      createElement: () => ({ width: 0, height: 0, getContext: () => ({ drawImage() {} }), toBlob: (cb) => cb({}) }),
    };
    const r1 = await U.prepareImage({ type: "image/png" });
    assert.equal(r1.data, "QUFB");
    globalThis.createImageBitmap = async () => { throw new Error("sem decode"); };
    const r2 = await U.prepareImage({ type: "" });
    assert.equal(r2.mime, "image/jpeg");
    await assert.rejects(U.prepareImage({ fail: true }));
  } finally {
    globalThis.FileReader = prevFR;
    globalThis.createImageBitmap = prevCIB;
    if (prevDoc === undefined) delete globalThis.document; else globalThis.document = prevDoc;
    URL.createObjectURL = prevUrl;
  }

  assert.equal(U.greeting("Ana Silva", new Date(2026, 0, 1, 8, 0)), "Bom dia, Ana");
  assert.equal(U.greeting("", new Date(2026, 0, 1, 14, 0)), "Boa tarde");
  assert.equal(U.greeting("Beto", new Date(2026, 0, 1, 21, 0)), "Boa noite, Beto");

  // shared-now.js edge branches (clockOf, panelOf, cutMarked, nextOf)
  const fb = new Date(2026, 5, 1, 10, 0);
  assert.equal(clockOf("25:00", "2026-06-01", fb), fb);
  assert.equal(clockOf("10:00", "2026-02-31", fb), fb);
  assert.equal(clockOf("09:15", "2026-06-02", fb).getDate(), 2);
  assert.equal(panelOf("abc123-memoria"), "/app/abc123_memoria");
  assert.equal(panelOf("localhost"), null);
  assert.equal(cutMarked("linha curta", 50), "linha curta");
  assert.equal(cutMarked("a".repeat(30), 10), null);
  assert.match(cutMarked("linha1\nlinha2\nlinha3", 14), /linha2…$/);
  assert.equal(nextOf("99"), 12);
  assert.equal(nextOf("-5"), 0);
  assert.equal(nextOf("abc"), 2);
});

// Uma casa inventada (Ana e Beto)
const DAY = 86400000;
const NOW = new Date(2026, 11, 8, 12, 0).getTime(); // terça, 08/12/2026
function homeG() {
  const yesterday5h = new Date(2026, 11, 7, 5, 0);
  const at = `2026-12-07T05:00`;
  return {
    periods: { manha: "05:00", tarde: "12:00", noite: "18:00" },
    app: {},
    blocks: [
      { id: "b1", name: "Rotina", owner: "Ana", color: "verde", periods: ["manha"], times: ["19:00"], created: NOW - 100 * DAY, updated: NOW - 2 * DAY },
      { id: "b2", name: "Pães", color: "laranja", periods: [], times: [], created: NOW - 200 * DAY, updated: NOW - 90 * DAY },
      { id: "b3", name: "Antigo", owner: "Beto", color: "azul", periods: [], times: [], archived: NOW - 10 * DAY, created: NOW - 300 * DAY, updated: NOW - 10 * DAY },
      { id: "b4", name: "Diário", owner: "Beto", periods: ["noite"], times: [], created: NOW - 30 * DAY, updated: NOW - 30 * DAY },
      { id: "b5", name: "Novo", periods: [], times: ["08:00"], created: NOW - 3 * DAY, updated: NOW - 3 * DAY },
      { id: "b6", name: "Marcado", color: "rosa", periods: ["manha"], times: [], created: NOW - 60 * DAY, updated: NOW - 60 * DAY },
    ],
    pages: [
      { id: "p1", block: "b1", text: "Plantas\n☑ Regar plantas\n☐ Comprar adubo\n☐  Trocar   filtro", times: [], created: NOW - 50 * DAY, updated: NOW - 40 * DAY },
      { id: "p3", block: "b2", text: "Receita simples de pão caseiro", times: [], created: NOW - 95 * DAY, updated: NOW - 90 * DAY },
      { id: "p4", block: "b3", text: "☐ Esquecido", times: [], created: NOW - 80 * DAY, updated: NOW - 80 * DAY },
      { id: "p5", block: "b4", text: "Ontem", times: [], created: NOW - DAY, updated: NOW - DAY },
      { id: "p6", block: "b6", text: "☐ Item", times: [], created: NOW - 20 * DAY, updated: NOW - 20 * DAY },
    ],
    marks: { p6: { at, lines: ["Item"] }, sumiu: { at, lines: ["x"] }, p5: { at: "ruim" } },
    _ontem: yesterday5h,
  };
}
const histG = () => ({
  desde: "2026-11-01",
  edicoes: [
    ["2026-11-20", "b1", "Ana", 3],
    ["2026-12-01", "b4", "Ana", 1],
    ["2026-12-05", "apagado", "Ana", 1],
    ["2026-12-08", "b4", "Beto", 2],
    ["2026-12-09", "b4", "Beto", 9],
    ["2026-09-01", "b4", "Beto", 1],
    ["2026-12-02", "b4", "", 1],
  ],
  marcas: [["2026-12-06", "b5"]],
  checks: { [itemKey("p1", "Comprar adubo")]: ["2026-10-01"], velho: ["2025-01-01", "2025-01-03"] },
});

test("1.104.0: os itens das caixas e a chave sem o texto", () => {
  assert.deepEqual(itemsOf("Título\n☐ Um\n  ☑   Dois  feito\n[x] Três\n[ ] \n☐"), [
    { texto: "Um", feito: false },
    { texto: "Dois feito", feito: true },
    { texto: "Três", feito: true },
  ]);
  assert.deepEqual(itemsOf(null), []);
  const k = itemKey("p1", "Comprar adubo");
  assert.match(k, /^p1:[0-9a-z]+$/);
  assert.equal(k, itemKey("p1", "Comprar adubo"), "a mesma chave sempre");
  assert.notEqual(k, itemKey("p1", "Comprar adubo!"));
  assert.notEqual(k, itemKey("p2", "Comprar adubo"));
  assert.doesNotMatch(k, /adubo/);
  assert.equal(itemKey("p1", ""), `p1:${(0x811c9dc5).toString(36)}`);
  assert.equal(daysBetween("2026-03-07", "2026-03-09"), 2);
  assert.equal(toIsoDay(NOW), "2026-12-08");
  assert.deepEqual(histOk({ edicoes: [["d"], "x"], marcas: "x", checks: [] }), { desde: "", edicoes: [["d"]], marcas: [], checks: [] });
  assert.deepEqual(histOk(null), { desde: "", edicoes: [], marcas: [], checks: {} });
});

test("1.104.0: parados, hábito, abrem sem escrita, checklists, ritmo e quem escreve", () => {
  const data = homeG();
  const st = memoriaChartStats(data, { now: NOW, hist: histG() });
  // 1. parados: o ranking por dias sem escrever; 🔴 só mais de 60
  assert.deepEqual(st.parados.map((p) => [p.nome, p.dias]), [["Pães", 90], ["Rotina", 40]]);
  assert.equal(st.resumo.parados, 1);
  // 2. hábito: o registro (hoje) e as datas das folhas; 16 semanas de domingo a sábado, o futuro vazio
  assert.equal(st.habito.ultimoDia, "2026-12-08");
  assert.equal(st.habito.diasSemEscrever, 0);
  assert.equal(st.habito.semanas.length, WEEKS);
  assert.ok(st.habito.semanas.every((c) => c.length === 7));
  assert.equal(st.habito.semanas[0][0].dia, "2026-08-23", "começa num domingo");
  assert.deepEqual(st.habito.semanas[15].slice(3), [null, null, null, null], "quarta a sábado ainda não vieram");
  assert.equal(st.habito.semanas[15][2].n, 2, "hoje: 2 folhas do registro");
  assert.equal(st.habito.semanas[14][6].n, 1, "sábado, 05/12: um bloco que saiu também conta");
  assert.equal(st.habito.semana, 2 + 1 + 1 + 1, "7 dias: hoje, 05/12, 02/12 e ontem (a folha)");
  assert.equal(st.habito.porMes["2026-11"], 3 + 1, "20/11 (3 do registro) e 18/11 (a folha do Marcado)");
  // 3. abrem sozinhos sem escrita: a Rotina (escrita em 20/11 pelo registro, duas vezes por dia: de 21/11 a 07/12 e a
  // manhã de hoje); o Marcado foi usado ontem no Agora; o Novo é novo; o Diário escreveu ontem
  assert.deepEqual(st.semEscrita.map((b) => b.nome), ["Rotina"]);
  assert.deepEqual([st.semEscrita[0].porDia, st.semEscrita[0].vezes, st.semEscrita[0].dias], [2, 35, 17]);
  assert.equal(st.resumo.abremSemEscrita, 1);
  // 4. checklists: desde o registro; sem ele, desde a última mudança da folha; o arquivado fica de fora
  assert.deepEqual(st.abertos.map((x) => [x.texto, x.dias]), [["Comprar adubo", 68], ["Trocar filtro", 40], ["Item", 20]]);
  assert.equal(st.resumo.itensVelhos, 2);
  // 5. ritmo: as folhas novas nos últimos 6 meses
  assert.deepEqual(st.ritmo.map((m) => m.label), ["jul", "ago", "set", "out", "nov", "dez"]);
  assert.deepEqual(st.ritmo.map((m) => m.folhas), [0, 0, 1, 1, 1, 1]);
  // 6. quem escreve: 8 semanas, só pelo registro (sem o dia de amanhã nem os de antes)
  assert.equal(st.juntando, false);
  assert.deepEqual(st.pessoas.map((p) => [p.nome, p.semanas, p.ultimas4, p.antes4]), [
    ["Ana", [0, 0, 0, 0, 0, 3, 1, 1], 5, 0],
    ["Beto", [0, 0, 0, 0, 0, 0, 0, 2], 2, 0],
  ]);
});

test("1.104.0: os filtros (de quem é, os arquivados, a escolha do Relatório) e sem histórico", () => {
  const data = homeG();
  const ana = memoriaChartStats(data, { now: NOW, who: "Ana", hist: histG() });
  assert.deepEqual(ana.parados.map((p) => p.nome), ["Rotina"]);
  assert.deepEqual(ana.pessoas.map((p) => [p.nome, p.ultimas4]), [["Ana", 3]], "o bloco que saiu não entra com filtro");
  const home = memoriaChartStats(data, { now: NOW, who: "__casa__", hist: histG() });
  assert.deepEqual(home.parados.map((p) => p.nome), ["Pães"]);
  const file = memoriaChartStats(data, { now: NOW, includeArchived: true, hist: histG() });
  assert.ok(file.abertos.some((x) => x.texto === "Esquecido"));
  assert.equal(file.resumo.arquivados, 1);
  assert.ok(!file.parados.some((p) => p.nome === "Antigo"), "arquivado não é parado");
  const one = memoriaChartStats(data, { now: NOW, blocos: new Set(["b2"]), includeArchived: true, hist: histG() });
  assert.deepEqual([one.resumo.blocos, one.parados.length, one.abertos.length], [1, 1, 0]);
  const noOwner = memoriaChartStats(data, { now: NOW, ownersOn: false, who: "Ana", hist: histG() });
  assert.equal(noOwner.resumo.blocos, 5, "sem Controle por pessoa, o filtro não vale");
  assert.deepEqual(noOwner.pessoas, []);
  // sem histórico: só as datas das folhas, e o Quem escreve ainda junta dados
  const without = memoriaChartStats(data, { now: NOW });
  assert.equal(without.habito.ultimoDia, "2026-12-07");
  assert.equal(without.habito.diasSemEscrever, 1);
  assert.equal(without.juntando, true);
  assert.deepEqual(without.semEscrita.map((b) => b.nome), ["Rotina"], "a marca de ontem no Agora ainda vale (data.marks)");
  delete data.marks;
  assert.deepEqual(memoriaChartStats(data, { now: NOW }).semEscrita.map((b) => b.nome), ["Rotina", "Marcado"]);
  const empty = memoriaChartStats({});
  assert.deepEqual([empty.resumo.blocos, empty.habito.diasSemEscrever, empty.parados.length], [0, null, 0]);
  assert.equal(lastWrittenDay({}, null), "");
  assert.equal(lastWrittenDay(homeG(), histG()), "2026-12-09");
  assert.equal(lastWrittenDay(homeG(), null), "2026-12-07");
});

test("1.104.0: o que cada gráfico diz e os números do alto", () => {
  const st = memoriaChartStats(homeG(), { now: NOW, hist: histG() });
  const c = memoryCards(st);
  // Sem o Abrem sozinhos, sem escrita
  assert.deepEqual(c.map((x) => x.id), ["parados", "habito", "checklists", "ritmo", "pessoas"]);
  const by = Object.fromEntries(c.map((x) => [x.id, x]));
  assert.deepEqual([by.parados.sinal, by.parados.sub], ["ruim", "1 bloco parado há mais de 60 dias"]);
  assert.deepEqual(by.parados.linhas.map((l) => [l.nome, l.texto, l.ruim]), [["Pães", "90 dias", true], ["Rotina", "40 dias", false]]);
  assert.deepEqual([by.habito.sinal, by.habito.tipo], ["bom", "calendario"]);
  assert.match(by.habito.sub, /^Escrito hoje · \d+ dias com escrita em 16 semanas$/);
  assert.deepEqual(by.checklists.linhas.map((l) => [l.nome, l.detalhe, l.ruim, l.folha]), [["Comprar adubo", "Rotina", true, "p1"], ["Trocar filtro", "Rotina", true, "p1"], ["Item", "Marcado", false, "p6"]]);
  assert.equal(by.ritmo.tipo, "colunas");
  assert.deepEqual(by.pessoas.linhas.map((l) => [l.nome, l.texto, l.detalhe]), [["Ana", "5", "antes, 0"], ["Beto", "2", "antes, 0"]]);
  assert.deepEqual([by.pessoas.sinal, by.pessoas.sub], ["bom", "7 folhas nas últimas 4 semanas (antes, 0)"], "1.107.0: mais que antes");
  assert.deepEqual(memoryCards(st, { ownersOn: false }).map((x) => x.id), ["parados", "habito", "checklists", "ritmo"]);
  // o diário parado: 14 dias sem escrever
  const stopped = memoriaChartStats(homeG(), { now: NOW + 20 * DAY, hist: histG() });
  const h = memoryCards(stopped).find((x) => x.id === "habito");
  assert.deepEqual([h.sinal, h.sub], ["ruim", "Diário parado: nada escrito há 19 dias (desde 09/12)"]);
  const one = memoryCards(memoriaChartStats(homeG(), { now: NOW + 5 * DAY, hist: histG() })).find((x) => x.id === "habito");
  assert.match(one.sub, /^Última escrita há 4 dias · /);
  const nothingVal = memoryCards(memoriaChartStats({ blocks: [{ id: "x", name: "X" }], pages: [] }, { now: NOW }));
  assert.deepEqual(nothingVal.map((x) => x.sinal), ["bom", "neutro", "bom", "neutro", "neutro"]);
  assert.equal(nothingVal[1].sub, "Nenhuma folha escrita");
  assert.equal(nothingVal[4].vazio, "O gráfico aparece com 2 semanas de histórico.");
  assert.equal(nothingVal[4].sub, "");
  // muitas linhas: as 8 primeiras e «e mais»
  const many = { blocks: Array.from({ length: 10 }, (_, i) => ({ id: `m${i}`, name: `Caderno ${i}`, created: NOW - (40 + i) * DAY, updated: NOW - (40 + i) * DAY })), pages: [] };
  const cm = memoryCards(memoriaChartStats(many, { now: NOW }))[0];
  assert.deepEqual([cm.linhas.length, cm.mais], [8, 2]);
  // os números
  assert.deepEqual(memoryNumbers(st).map((n) => [n.id, n.valor, n.ruim]), [["parados", "1", true], ["sem_escrever", "0 dias", false], ["itens", "2", true]]);
  assert.equal(st.resumo.abremSemEscrita, 1, "a conta fica: o indicador abrem_sem_escrita do CorrerIA");
  assert.deepEqual(memoryNumbers(stopped).find((n) => n.id === "sem_escrever"), { id: "sem_escrever", titulo: "Sem escrever", ic: "pen-line", valor: "19 dias", nota: "diário parado", ruim: true });
  assert.deepEqual(memoryNumbers(memoriaChartStats({}, { now: NOW })).find((n) => n.id === "sem_escrever").valor, "—");
  assert.equal(dayLevel(0), 0);
  assert.deepEqual([1, 2, 3, 4, 5, 9].map(dayLevel), [1, 2, 3, 3, 4, 4]);
});

test("1.104.0: o ritmo de escrita compara o mês passado com a média dos 4 de antes", () => {
  const homePace = (byMonth) => ({
    blocks: [{ id: "r", name: "R", created: NOW - 400 * DAY }],
    pages: byMonth.flatMap((n, i) => Array.from({ length: n }, (_, k) => ({ id: `r${i}x${k}`, block: "r", text: "a", created: new Date(2026, 6 + i, 10).getTime(), updated: new Date(2026, 6 + i, 10).getTime() }))),
  });
  const signal = (byMonth) => memoryCards(memoriaChartStats(homePace(byMonth), { now: NOW })).find((x) => x.id === "ritmo");
  assert.deepEqual([signal([4, 4, 4, 4, 5, 0]).sinal, signal([4, 4, 4, 4, 5, 0]).sub], ["bom", "nov: na média ou acima (4 por mês)"]);
  assert.deepEqual([signal([4, 4, 4, 3, 1, 0]).sinal, signal([4, 4, 4, 3, 1, 0]).sub], ["ruim", "nov: menos da metade da média (3,8 por mês)"]);
  assert.equal(signal([4, 4, 4, 4, 3, 0]).sinal, "neutro");
  assert.deepEqual([signal([1, 0, 0, 0, 0, 0]).sinal, signal([1, 0, 0, 0, 0, 0]).sub], ["neutro", "Folhas novas por mês"]);
});

test("1.104.0: os indicadores do CorrerIA: os mesmos números, pequenos e sem o texto das folhas", () => {
  const data = homeG();
  const ind = memoriaIndicators(data, histG(), { now: NOW });
  assert.equal(ind.app, "memoria");
  assert.equal(ind.em, "2026-12-08");
  assert.deepEqual(ind.itens.map((i) => [i.id, i.valor, i.sinal]), [
    ["blocos_parados_60d", 1, "ruim"],
    ["dias_sem_escrever", 0, "bom"],
    ["checklists_abertos_30d", 2, "ruim"],
    ["abrem_sem_escrita", 1, "ruim"],
    ["edicoes_semana", 5, "bom"],
    ["lembretes_7_dias", 32, "neutro"],
  ]);
  for (const i of ind.itens) assert.ok(i.titulo && i.unidade && i.detalhe, i.id);
  assert.equal(ind.itens.at(-1).detalhe, "5 por dia; a seguir: Diário às 18:00, Rotina às 19:00, Marcado amanhã às 05:00");
  assert.match(ind.itens[1].detalhe, /^última escrita em 0\d\/12\/2026; /, "1.129.10: a data como nas telas");
  assert.equal(ind.graficos, undefined);
  assert.equal(ind.mensal.at(-1).mes, "2026-12");
  assert.deepEqual(ind.mensal.find((m) => m.mes === "2026-11"), { mes: "2026-11", edicoes: 4, folhas_novas: 1, checks_feitos: 0 });
  assert.equal(ind.mensal[0].mes, "2026-09", "começa no primeiro mês com escrita");
  assert.equal(ind.mensal.find((m) => m.mes === "2026-10").checks_feitos, undefined, "antes do registro, sem checks_feitos");
  assert.ok(ind.mensal.length <= 12);
  assert.deepEqual(ind.pessoas, { Ana: { edicoes_semana: 1, edicoes_4_semanas: 5 }, Beto: { edicoes_semana: 2, edicoes_4_semanas: 2 } });
  const g = memoriaIndicators(data, histG(), { now: NOW, graficos: true });
  assert.deepEqual(g.graficos.map((x) => x.id), ["parados", "habito", "checklists", "ritmo", "pessoas"]);
  for (const x of g.graficos) {
    assert.ok(x.titulo && x.pergunta && x.sinal && x.nota, x.id);
    assert.ok(Array.isArray(x.serie) && x.serie.length <= 24, x.id);
  }
  assert.deepEqual(g.graficos[0].serie, [90, 40]);
  assert.equal(g.graficos[1].serie.length, 16);
  const txt = JSON.stringify(g);
  assert.ok(txt.length < 6000, `pequeno (${txt.length})`);
  // Os nomes dos blocos só nos próximos lembretes (nunca o texto das folhas)
  const noReminders = JSON.stringify({ ...g, itens: g.itens.filter((i) => i.id !== "lembretes_7_dias") });
  assert.doesNotMatch(noReminders, /adubo|Plantas|Pães|Rotina|caseiro/, "nada do texto das folhas nem dos nomes dos blocos");
  assert.doesNotMatch(txt, /adubo|Plantas|caseiro|Ontem|Esquecido/, "nada do texto das folhas");
  // sem Controle por pessoa: sem pessoas; o feito pelo registro conta no mês
  const h = histG();
  h.checks.x = ["2026-11-02", "2026-12-03"];
  const without = memoriaIndicators({ ...data, app: { owners_off: true } }, h, { now: NOW, graficos: true });
  assert.equal(without.pessoas, undefined);
  assert.equal(without.mensal.at(-1).checks_feitos, 1);
  assert.deepEqual(without.graficos.map((x) => x.id), ["parados", "habito", "checklists", "ritmo"]);
  // uma casa vazia
  const blank = memoriaIndicators({}, null, { now: NOW, graficos: true });
  assert.deepEqual(blank.itens.find((i) => i.id === "dias_sem_escrever"), { id: "dias_sem_escrever", titulo: "Dias sem escrever", valor: 0, unidade: "dias", sinal: "neutro", detalhe: "nenhuma folha escrita" });
  assert.equal(blank.mensal.length, 1);
  assert.equal(blank.graficos.find((x) => x.id === "pessoas").nota, "O gráfico aparece com 2 semanas de histórico.");
  const less = memoriaIndicators(data, { ...histG(), edicoes: [["2026-11-28", "b4", "Ana", 9]] }, { now: NOW });
  assert.equal(less.itens.find((i) => i.id === "edicoes_semana").sinal, "ruim");
  const isEqual = memoriaIndicators({ blocks: [], pages: [] }, null, { now: NOW });
  assert.equal(isEqual.itens.find((i) => i.id === "edicoes_semana").sinal, "neutro");
  assert.deepEqual(isEqual.itens.find((i) => i.id === "lembretes_7_dias"), { id: "lembretes_7_dias", titulo: "Lembretes nos próximos 7 dias", valor: 0, unidade: "lembretes", sinal: "neutro", detalhe: "nada abre sozinho" });
});

// 1.107.0 (mais dados para o CorrerIA: o indicadores não tinha nada do que vem)
test("1.107.0: lembretes_7_dias: o resto de hoje e os 6 dias seguintes, e os próximos blocos uma vez cada", () => {
  const data = homeG();
  // 05:00 Rotina e Marcado (manhã), 08:00 Novo, 18:00 Diário (noite), 19:00 Rotina; o Pães não abre, o Antigo está arquivado
  assert.deepEqual(reminders7Days(data, NOW), {
    valor: 2 + 6 * 5,
    porDia: 5,
    proximos: [{ bloco: "Diário", hora: "18:00", amanha: false }, { bloco: "Rotina", hora: "19:00", amanha: false }, { bloco: "Marcado", hora: "05:00", amanha: true }],
  });
  // às 23:30, hoje não tem mais nada: os próximos são de amanhã, a Rotina uma vez só
  const nightTime = reminders7Days(data, new Date(2026, 11, 8, 23, 30).getTime());
  assert.equal(nightTime.valor, 30);
  assert.deepEqual(nightTime.proximos.map((p) => [p.bloco, p.hora, p.amanha]), [["Rotina", "05:00", true], ["Marcado", "05:00", true], ["Novo", "08:00", true]]);
  // a folha com horário no minuto do bloco abre no lugar dele (como no lembretes_hoje), e o bloco sem nome
  data.pages.push({ id: "p7", block: "b4", text: "Segredo da folha", times: ["18:00"], created: NOW, updated: NOW });
  data.blocks.find((b) => b.id === "b4").name = "  ";
  const withSheet = reminders7Days(data, NOW);
  assert.deepEqual([withSheet.valor, withSheet.proximos[0].bloco], [32, "(sem nome)"]);
  assert.doesNotMatch(JSON.stringify(memoriaIndicators(data, null, { now: NOW })), /Segredo/, "nada do texto das folhas");
  assert.deepEqual(reminders7Days({}, NOW), { valor: 0, porDia: 0, proximos: [] });
});

test("1.107.0: Quem escreve diz bom ou ruim: a escrita caiu, uma pessoa só escreveu, abaixo de antes", () => {
  const home = (owners = ["Ana", "Beto"]) => ({ blocks: owners.map((o, i) => ({ id: `q${i}`, name: `Q${i}`, owner: o, created: NOW - 90 * DAY })), pages: [] });
  const day = (n) => toIsoDay(NOW - n * DAY);
  // as 4 semanas de antes: de 28 a 55 dias atrás; as últimas 4: de 0 a 27
  const who = (editions, data = home(), opts = {}) => memoryCards(memoriaChartStats(data, { now: NOW, hist: { desde: day(70), edicoes: editions }, ...opts })).find((c) => c.id === "pessoas");
  const fell = who([[day(40), "q0", "Ana", 6], [day(35), "q1", "Beto", 4], [day(3), "q0", "Ana", 2], [day(2), "q1", "Beto", 2]]);
  assert.deepEqual([fell.sinal, fell.sub], ["ruim", "A escrita caiu: 4 folhas nas últimas 4 semanas (antes, 10)"]);
  assert.deepEqual(fell.linhas.map((l) => [l.nome, l.ruim]), [["Ana", true], ["Beto", false]], "Ana: 2 de 6; Beto: 2 de 4");
  const so = who([[day(40), "q0", "Ana", 2], [day(3), "q0", "Ana", 3]]);
  assert.deepEqual([so.sinal, so.sub], ["ruim", "Só Ana escreveu nas últimas 4 semanas"], "Beto tem bloco e não escreveu");
  const onItsOwn = who([[day(40), "q0", "Ana", 2], [day(3), "q0", "Ana", 3]], home(["Ana", "ana "]));
  assert.deepEqual([onItsOwn.sinal, onItsOwn.sub], ["bom", "3 folhas nas últimas 4 semanas (antes, 2)"], "uma pessoa só na casa (o nome sem acento nem espaço)");
  const below = who([[day(40), "q0", "Ana", 3], [day(30), "q1", "Beto", 2], [day(3), "q0", "Ana", 2], [day(2), "q1", "Beto", 1]]);
  assert.deepEqual([below.sinal, below.sub], ["neutro", "Abaixo das 4 semanas de antes: 3 folhas nas últimas 4 semanas (antes, 5)"]);
  const little = who([[day(40), "q0", "Ana", 3]]);
  assert.deepEqual([little.sinal, little.linhas.map((l) => [l.texto, l.ruim])], ["neutro", [["0", false]]], "com menos de uma folha por semana antes, não é queda");
  const nobody = who([[day(1), "q0", "", 3]]);
  assert.deepEqual([nobody.sinal, nobody.sub, nobody.vazio], ["neutro", "", "Ninguém escreveu nas últimas 8 semanas."]);
  const merging = memoryCards(memoriaChartStats(home(), { now: NOW, hist: { desde: day(5), edicoes: [[day(1), "q0", "Ana", 9]] } })).find((c) => c.id === "pessoas");
  assert.deepEqual([merging.sinal, merging.sub, merging.linhas], ["neutro", "", []], "sem histórico bastante, só a frase");
  assert.equal(memoriaChartStats(home(), { now: NOW, ownersOn: false }).pessoasCasa, 0);
});

test("MemorIA registra a rota /graficos na barra lateral e no Mais", () => {
  const src = fs.readFileSync(path.join(process.cwd(), "frontend/src/core/memoria-app.js"), "utf8");
  assert.match(src, /const IN_SIDEBAR = \["\/graficos", "\/relatorio"\]/);
  assert.match(src, /if \(p === "\/graficos"\) return \{ name: "graficos" \}/);
  assert.match(src, /item\("graficos", "\/graficos", "Gráficos", "chart-column"\)/);
});

test("1.98.0: os Gráficos com o mesmo respiro em cima e embaixo, e os cartões de uma linha com a altura do maior", () => {
  const css = fs.readFileSync(path.join(import.meta.dirname, "../frontend/src/screens/charts.js"), "utf8");
  const ruleDef = (sel) => (css.match(new RegExp(`\\n\\s*${sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")} \\{([^}]*)\\}`)) || [])[1] || "";
  assert.match(ruleDef(".chart-grid > .panel"), /padding-bottom: 22px/, "22 px embaixo: os 6 do cartão e os 16 do título, como em cima");
  assert.match(ruleDef(".chart-grid > .panel.folded"), /align-self: start;\s*padding-bottom: 6px/, "fechado, só o título");
  assert.match(ruleDef(".chart-grid"), /gap: 18px;\s*align-items: stretch/, "o vão de 18 px e a altura do maior da linha");
  // No computador, como os .g-grid do ResolvIA
  assert.match(css, /@media \(min-width: 1000px\) \{\s*\.chart-grid \{\s*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);\s*gap: 20px 24px;\s*\}/);
  assert.match(css, /\.chart-kpis \{\s*grid-template-columns: repeat\(var\(--k, 4\), minmax\(0, 1fr\)\);/, "os números numa linha, quantos forem");
});
