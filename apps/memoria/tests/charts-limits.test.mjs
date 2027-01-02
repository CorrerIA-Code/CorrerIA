// As contas dos Gráficos, do Relatório e dos indicadores (services/chart-data.js) bem em cima da linha: o bloco que faz 30 dias parado hoje, o diário no
// 14º dia, o item no 7º e no 30º, a sétima vez que um bloco abriu sem ninguém escrever. Os números de cada caso foram contados no calendário. É
// domingo, 20/12/2026, 10:30, numa casa inventada (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { histOk, itemKey, lastWrite, lastWrittenDay, memoriaChartStats, memoriaIndicators, memoryCards, memoryNumbers, reminders7Days } from "../rootfs/app/services/chart-data.js";

const NOW = new Date(2026, 11, 20, 10, 30).getTime();
/** Há n dias, às h:min. */
const ago = (n, h = 10, min = 30) => new Date(2026, 11, 20 - n, h, min).getTime();
const isoAgo = (n) => new Date(ago(n, 12)).toLocaleDateString("sv-SE");
const block = (id, extra = {}) => ({ id, name: id, periods: [], times: [], created: ago(300), updated: ago(300), ...extra });
const page = (id, b, updated, extra = {}) => ({ id, block: b, text: "x", times: [], created: updated, updated, ...extra });
const stats = (data, opts = {}) => memoriaChartStats({ blocks: [], pages: [], ...data }, { now: NOW, ...opts });
const card = (st, id) => memoryCards(st).find((c) => c.id === id);
/** Uma casa em que se escreveu hoje num bloco só. */
const quiet = () => stats({ blocks: [block("Mercado")], pages: [page("p1", "Mercado", ago(0))] });

describe("o registro", () => {
  it("a chave de um item é sempre a mesma: outra conta perderia desde quando cada um está aberto", () => {
    // os valores publicados do FNV-1a de 32 bits
    for (const [text, hash] of [["a", 0xe40c292c], ["foobar", 0xbf9cf968], ["", 0x811c9dc5]]) assert.equal(itemKey("p1", text), `p1:${hash.toString(36)}`);
  });

  it("de um histórico estragado, só o que se lê", () => {
    const good = ["2026-12-01", "b1", "Ana", 1];
    assert.deepEqual(histOk({ desde: "2026-12-01", edicoes: [good, [5, "b1"], null, "2026"], marcas: [["2026-12-01", "b1"], [5], "2026"], checks: "texto" }), { desde: "2026-12-01", edicoes: [good], marcas: [["2026-12-01", "b1"]], checks: {} });
  });
});

describe("os blocos parados", () => {
  it("entram no dia em que fazem 30 dias e ficam vermelhos depois do dobro; do mais parado ao menos, e pelo nome no empate", () => {
    const blocks = ["Viagem", "Festa", "Reforma", "Inglês", "Ideias"].map((n) => block(n, n === "Festa" ? { color: "azul" } : {}));
    const pages = [page("p1", "Viagem", ago(30)), page("p2", "Festa", ago(60)), page("p3", "Reforma", ago(61)), page("p4", "Inglês", ago(29)), page("p5", "Ideias", ago(60))];
    assert.deepEqual(stats({ blocks, pages }).parados, [
      { id: "Reforma", nome: "Reforma", cor: "lilas", dias: 61, ruim: true },
      { id: "Festa", nome: "Festa", cor: "azul", dias: 60, ruim: false },
      { id: "Ideias", nome: "Ideias", cor: "lilas", dias: 60, ruim: false },
      { id: "Viagem", nome: "Viagem", cor: "lilas", dias: 30, ruim: false },
    ]);
  });

  it("a última escrita é a da folha mudada por último; da folha que só tem quando foi criada, essa; sem folhas, a do bloco", () => {
    assert.deepEqual([lastWrite({ updated: 9, created: 8 }, [{ created: 5 }, { created: 1, updated: 3 }]), lastWrite({ updated: 9, created: 8 }, []), lastWrite({ created: 8 }, []), lastWrite({}, [])], [5, 9, 8, 0]);
  });
});

describe("o hábito de escrita", () => {
  it("a semana são os últimos 7 dias, e a de antes, os 7 anteriores", () => {
    const pages = [0, 6, 7, 13, 14].map((n) => page(`p${n}`, "Mercado", ago(n)));
    const h = stats({ blocks: [block("Mercado")], pages }).habito;
    assert.deepEqual([h.semana, h.semanaAntes, h.diasEscritos, h.porMes], [2, 2, 5, { "2026-12": 5 }]);
  });

  it("uma folha sem a hora em que foi criada conta só no dia em que mudou", () => {
    const h = stats({ blocks: [block("Mercado")], pages: [page("p1", "Mercado", ago(3), { created: 0 })] }).habito;
    assert.deepEqual([h.porMes, h.ultimoDia], [{ "2026-12": 1 }, isoAgo(3)]);
  });

  it("o que foi escrito num bloco já apagado conta na casa toda, também com o Controle por pessoa desligado; olhando uma pessoa, não", () => {
    const hist = { desde: isoAgo(40), edicoes: [[isoAgo(1), "apagado", "Ana", 2]] };
    const week = (opts) => stats({ blocks: [block("Mercado")] }, { hist, ...opts }).habito.semana;
    assert.deepEqual([week({}), week({ ownersOn: false, who: "Ana" }), week({ who: "Ana" }), week({ blocos: new Set(["Mercado"]) })], [2, 2, 0, 0]);
  });

  it("o diário está parado no 14º dia sem nada escrito; no 13º, ainda não", () => {
    const at = (n) => {
      const data = { blocks: [block("Mercado")], pages: [page("p1", "Mercado", ago(n))] };
      const st = stats(data);
      const number = memoryNumbers(st)[1];
      return [number.valor, number.nota, number.ruim, card(st, "habito").sinal, card(st, "habito").sub.startsWith("Diário parado"), memoriaIndicators(data, null, { now: NOW }).itens[1].sinal];
    };
    assert.deepEqual(at(14), ["14 dias", "diário parado", true, "ruim", true, "ruim"]);
    assert.deepEqual(at(13), ["13 dias", "desde a última folha", false, "bom", false, "bom"]);
  });

  it("o último dia escrito é o mais novo entre as folhas, mesmo as que só têm quando foram criadas, e o registro", () => {
    assert.equal(lastWrittenDay({ pages: [{ created: ago(5) }, { created: ago(20), updated: ago(9) }] }, null), isoAgo(5));
    assert.equal(lastWrittenDay({ pages: [{ created: ago(5) }] }, { edicoes: [[isoAgo(2), "b", "Ana", 1], [isoAgo(8), "b", "Ana", 1]] }), isoAgo(2));
    assert.equal(lastWrittenDay({ pages: [] }, null), "");
  });
});

describe("os blocos que abrem sozinhos e ninguém escreve", () => {
  const alone = (blocks, pages = [], opts = {}, marks = {}) => stats({ blocks, pages, marks }, opts).semEscrita;
  const born = (id, time, when, extra = {}) => block(id, { times: [time], created: when, updated: when, ...extra });

  it("entram na sétima vez, contada até este minuto e sem a hora em que o bloco nasceu", () => {
    const blocks = [
      born("sete vezes", "10:00", ago(7, 10, 15), { color: "azul" }), // dos dias 14 a 20, às 10:00
      born("abre agora", "10:30", ago(7, 10, 45)), // dos dias 14 a 20; a de hoje é agora
      born("abre daqui a pouco", "11:00", ago(7, 11, 30)), // dos dias 14 a 19
      born("nasceu na hora de abrir", "10:00", ago(6, 10, 0)), // dos dias 15 a 20
    ];
    assert.deepEqual(alone(blocks), [
      { id: "abre agora", nome: "abre agora", cor: "lilas", vezes: 7, dias: 6, porDia: 1 },
      { id: "sete vezes", nome: "sete vezes", cor: "azul", vezes: 7, dias: 7, porDia: 1 },
    ]);
  });

  it("o que mais vezes abriu à toa vem primeiro; a conta para em 400 dias", () => {
    const got = alone([born("dez", "10:00", ago(10, 10, 15)), born("muitas", "10:00", ago(500, 10, 15)), born("vinte", "10:00", ago(20, 10, 15))]);
    assert.deepEqual(got.map((x) => [x.id, x.vezes]), [["muitas", 400], ["vinte", 20], ["dez", 10]]);
  });

  it("um bloco novo com uma folha antiga, trazida de outro, conta desde que nasceu", () => {
    assert.deepEqual(alone([born("novo", "10:00", ago(3))], [page("p1", "novo", ago(40))]), []);
  });

  it("usar o bloco num dia vale até o fim daquele dia: o que abre à meia-noite seguinte já conta", () => {
    const hist = (n) => ({ desde: isoAgo(60), marcas: [[isoAgo(n), "noturno"]] });
    const b = [born("noturno", "00:00", ago(40))];
    assert.deepEqual([alone(b, [], { hist: hist(7) }).map((x) => x.vezes), alone(b, [], { hist: hist(6) })], [[7], []]);
  });

  it("uma marca do Agora que não se lê não atrapalha: o bloco escrito hoje continua fora da lista", () => {
    const pages = [page("p1", "diário", ago(40)), page("p2", "diário", ago(40))];
    const hist = { desde: isoAgo(60), edicoes: [[isoAgo(0), "diário", "Ana", 1]] };
    assert.deepEqual(alone([born("diário", "08:00", ago(40))], pages, { hist }, { p1: { at: "ontem", lines: ["x"] }, p2: null }), []);
  });
});

describe("os itens abertos", () => {
  const list = (...days) => ({ blocks: [block("Mercado", { color: "azul" }), block("Viagem")], pages: days.map((n, i) => page(`p${i}`, i % 2 ? "Viagem" : "Mercado", ago(n), { text: `☐ item de ${n}` })) });

  it("os de 30 dias ou mais são os velhos; entram na lista com 7 dias, do mais antigo ao mais novo", () => {
    const st = stats(list(7, 30, 6, 29));
    assert.deepEqual([st.resumo.itensVelhos, st.abertos.map((x) => [x.dias, x.cor])], [1, [[30, "lilas"], [29, "lilas"], [7, "azul"], [6, "azul"]]]);
    assert.deepEqual(card(st, "checklists").linhas.map((l) => [l.texto, l.ruim]), [["30 dias", true], ["29 dias", false], ["7 dias", false]]);
    assert.deepEqual([memoryNumbers(st)[2].valor, memoryNumbers(st)[2].ruim], ["1", true]);
  });

  it("sem nenhum velho, o cartão fala do mais antigo só se ele tem uma semana", () => {
    assert.equal(card(stats(list(7, 2)), "checklists").sub, "Há mais tempo: 7 dias");
    assert.equal(card(stats(list(6, 2)), "checklists").sub, "Nenhum item aberto há 30 dias");
    assert.deepEqual([memoryNumbers(stats(list(6)))[2].ruim, memoryNumbers(quiet())[0].ruim], [false, false]);
  });

  it("aparecem 8, e a linha de baixo diz quantos faltam", () => {
    const st = stats(list(...Array.from({ length: 11 }, (_, i) => 7 + i), 1, 2));
    assert.deepEqual([card(st, "checklists").linhas.length, card(st, "checklists").mais], [8, 3]);
    assert.equal(card(stats(list(7, 8, 9)), "checklists").mais, 0);
  });

  it("sem a última mudança da folha, o item está aberto desde que ela foi criada", () => {
    assert.equal(stats({ blocks: [block("Mercado")], pages: [page("p1", "Mercado", 0, { created: ago(12), text: "☐ Café" })] }).abertos[0].dias, 12);
  });
});

describe("o ritmo de escrita", () => {
  it("cada folha conta no mês em que foi criada; sem essa data, no mês em que mudou", () => {
    const nov = new Date(2026, 10, 10).getTime();
    const data = { blocks: [block("Mercado")], pages: [page("p1", "Mercado", ago(1), { created: nov }), page("p2", "Mercado", nov, { created: 0 }), page("p3", "Mercado", ago(1))] };
    assert.deepEqual(stats(data).ritmo.map((m) => [m.ym, m.folhas]), [["2026-07", 0], ["2026-08", 0], ["2026-09", 0], ["2026-10", 0], ["2026-11", 2], ["2026-12", 1]]);
    assert.deepEqual(memoriaIndicators(data, null, { now: NOW }).mensal.map((m) => [m.mes, m.folhas_novas]), [["2026-11", 2], ["2026-12", 1]]);
  });

  it("o mês passado com a média dos 4 de antes: na média é bom, menos da metade é ruim, e com menos de uma folha por mês não se diz nada", () => {
    const pace = (before, past) => {
      const c = card({ ...quiet(), ritmo: [...before, past, 0].map((folhas, i) => ({ ym: "", label: ["jul", "ago", "set", "out", "nov", "dez"][i], folhas })) }, "ritmo");
      return [c.sinal, c.sub];
    };
    assert.deepEqual(pace([1, 1, 1, 1], 1), ["bom", "nov: na média ou acima (1 por mês)"]);
    assert.deepEqual(pace([1, 1, 1, 0], 5), ["neutro", "Folhas novas por mês"]);
    assert.deepEqual(pace([4, 4, 4, 4], 2), ["neutro", "nov: abaixo da média (4 por mês)"]);
    assert.deepEqual(pace([5, 5, 5, 5], 2), ["ruim", "nov: menos da metade da média (5 por mês)"]);
  });
});

describe("quem escreve", () => {
  const blocks = [block("Mercado")];
  const wrote = (since, ...edits) => stats({ blocks }, { hist: { desde: isoAgo(since), edicoes: edits.map(([n, who, howMany]) => [isoAgo(n), "Mercado", who, howMany]) } });

  it("são 8 semanas, com a de 55 dias atrás e sem a de 56; quem mais escreveu vem primeiro, e no empate pelo nome", () => {
    const st = wrote(90, [55, "Ana", 3], [56, "Ana", 9], [1, "Ana", 1], [2, "Davi", 4], [3, "Beto", 1]);
    assert.deepEqual(st.pessoas.map((p) => [p.nome, p.ultimas4, p.antes4]), [["Davi", 4, 0], ["Ana", 1, 3], ["Beto", 1, 0]]);
    assert.deepEqual(st.pessoas[1].semanas, [3, 0, 0, 0, 0, 0, 0, 1]);
  });

  it("o cartão aparece com 14 dias de histórico", () => {
    assert.deepEqual([wrote(13).juntando, wrote(14).juntando], [true, false]);
  });

  it("a escrita caiu com menos da metade de 4 folhas ou mais; com 3 antes, não se fala em queda; igual a antes é bom", () => {
    const signal = (before, now) => card(wrote(90, [40, "Ana", before], [40, "Beto", 1], [1, "Ana", now], [1, "Beto", 1]), "pessoas");
    const lines = (c) => c.linhas.find((l) => l.nome === "Ana").ruim;
    assert.deepEqual([lines(signal(4, 1)), lines(signal(4, 2)), lines(signal(3, 1))], [true, false, false]);
    assert.deepEqual([signal(3, 0.5).sinal, signal(5, 5).sinal, signal(5, 4).sinal], ["ruim", "bom", "neutro"]);
  });

  it("sem ninguém no registro, os indicadores não inventam pessoas, e o gráfico diz por quê", () => {
    const data = { blocks, pages: [page("p1", "Mercado", ago(0))] };
    const out = memoriaIndicators(data, { desde: isoAgo(30) }, { now: NOW, graficos: true });
    assert.equal("pessoas" in out, false);
    assert.equal(out.graficos.find((g) => g.id === "pessoas").nota, "Ninguém escreveu nas últimas 8 semanas.");
  });
});

it("os lembretes dos próximos 7 dias: o que abre neste minuto ainda é de hoje", () => {
  const data = { blocks: [block("Agora", { times: ["10:30"] }), block("Passou", { times: ["10:29"] })], pages: [] };
  const r = reminders7Days(data, NOW);
  assert.deepEqual([r.valor, r.porDia, r.proximos], [1 + 6 * 2, 2, [{ bloco: "Agora", hora: "10:30", amanha: false }, { bloco: "Passou", hora: "10:29", amanha: true }]]);
});
