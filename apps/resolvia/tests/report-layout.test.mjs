// O PDF do Relatório (reports/report.js), medido: nada sai da folha, nenhum texto cai em cima de outro, cada coisa fica no cartão dela, e as barras, as
// colunas e a linha têm o tamanho do número que mostram. Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { charts, NO_CARDS, pendingIssues, reportPdf } from "../rootfs/app/reports/report.js";
import { Pdf, textWidth } from "../rootfs/app/shared/pdf.js";
import { trends } from "../rootfs/app/services/trends.js";
import { DAY } from "../rootfs/app/data/history.js";
import { toIsoDay } from "../rootfs/app/shared/dates.js";
import { local } from "./_helpers.mjs";

const NOW = local(2026, 11, 7, 17, 0).getTime();
const day = (ago) => toIsoDay(NOW - ago * DAY);
const SHEET = { left: 40, right: 595.28 - 40, top: 40, bottom: 841.89 - 64 }; // dentro das margens, e acima do rodapé
const FOOT = 841.89 - 50; // a linha em cima do rodapé
const GREEN = "#1a7f37";
const RED = "#d92d20";

/** O desenho do PDF, peça por peça, na página em que caiu, com o y contado do alto: [{page, kind, x, y, r, b, text?…}]. */
function drawn(t, rep, options) {
  const out = [];
  let inside = 0; // um desenho feito com outros (o quadro do ícone) conta uma vez só
  const watch = (name, piece) => {
    const real = Pdf.prototype[name];
    t.mock.method(Pdf.prototype, name, function (...args) {
      if (!inside) out.push({ page: this.pages.length, kind: name, ...piece(...args) });
      inside++;
      try {
        return real.apply(this, args);
      } finally {
        inside--;
      }
    });
  };
  const around = (points) => ({ x: Math.min(...points.map((p) => p[0])), r: Math.max(...points.map((p) => p[0])), y: Math.min(...points.map((p) => p[1])), b: Math.max(...points.map((p) => p[1])) });
  watch("text", (x, y, text, { size = 11, bold = false, align = "left", color, tag } = {}) => {
    const w = textWidth(String(text), size, bold);
    const left = align === "right" ? x - w : align === "center" ? x - w / 2 : x;
    return { x: left, r: left + w, y: y - size * 0.72, b: y + size * 0.2, base: y, text: String(text), size, color, tag };
  });
  watch("rect", (x, y, w, h, style = {}) => ({ ...style, corner: style.r, x, y, r: x + w, b: y + h, w, h }));
  watch("iconBox", (x, y, side) => ({ x, y, r: x + side, b: y + side }));
  watch("path", (points, style = {}) => ({ ...style, ...around(points), points }));
  watch("line", (x1, y1, x2, y2, style = {}) => ({ ...style, ...around([[x1, y1], [x2, y2]]) }));
  reportPdf(rep, options);
  return out.slice(0, out.findIndex((p) => p.kind === "line" && Math.abs(p.y - FOOT) < 0.01)); // o rodapé vem por último, igual em toda página
}

const ROOMS = ["Cozinha com a copa e a mesa do café, ab cd ab cd ab cd ab cd ab cd ab cd", "Sala de estar com a varanda do lado da rua", "Quarto", "Banheiro do corredor, em frente ao quarto", "Garagem", "Lavanderia", "Escritório", "Jardim dos fundos", "Despensa"];
const CHARTS = ["atrasadas-tempo", "semanas", "idades", "listas", "rooms", "equips", "prazos", "pessoas", "repetidas", "quem"];
const FULL = "ab cd ".repeat(20).trim(); // palavras curtas: cada linha enche até o fim
/** Uma casa com de tudo: nomes compridos, três listas, prazos, pontos, cômodos, serviços externos e o histórico. */
function fullHouse() {
  const lists = [["casa", "Casa", "Ana"], ["jardim", `O jardim da frente e o dos fundos ${FULL}`, ""], ["mercado", "Mercado", "Beto"], ["vazia", "Vazia", ""]].map(([id, name, owner], k) => ({ id: `todo.${id}`, name, owner, hidden: false, due: k !== 2, color: ["#FF5A4F", "#8BD45F", "", "#62B5FF"][k] }));
  const many = (n, prefix) => Array.from({ length: n }, (_, k) => ({ uid: `${prefix}${k}`, status: "needs_action", summary: k % 5 ? `${prefix} ${k}` : `${prefix} ${k}: conferir tudo o que ficou para trás na semana passada e anotar o que ainda falta comprar para terminar de uma vez`, due: k % 4 === 3 ? undefined : day(k % 4 ? -k : k + 1) }));
  const items = new Map([["todo.casa", many(40, "Tarefa")], ["todo.jardim", many(9, "Canteiro")], ["todo.mercado", many(5, "Compra")], ["todo.vazia", []]]);
  const extra = (id, i) => {
    const k = Number(/\d+/.exec(i.uid)[0]);
    if (id !== "todo.casa") return {};
    if (k === 7) return { rooms: ROOMS, roomIds: ROOMS.map((_, n) => `r${n}`), external: FULL };
    return { ...(k % 2 ? { rooms: [ROOMS[k % 9]], roomIds: [`r${k % 9}`] } : {}), ...(k % 7 ? {} : { equips: ["Geladeira"], equipIds: ["g"] }), ...(k % 6 ? {} : { external: "Eletricista" }), ...(k % 3 ? {} : { points: 10, repeat: 7 }) };
  };
  const rep = pendingIssues({ lists, items, now: NOW, extra });
  const places = (n) => Object.fromEntries(ROOMS.map((_, k) => [`r${k}`, n + k]));
  const days = Object.fromEntries(Array.from({ length: 60 }, (_, ago) => [day(59 - ago), { l: { "todo.casa": { p: 40, a: 5 + (ago % 9), h: 1, c: 3 + (ago % 4), f: 2 + (ago % 5), rc: places(ago === 59 ? 14 : 2) } }, q: {} }]));
  const doneList = ["Ana", "Beto", "Davi"].flatMap((q, p) => Array.from({ length: 4 + p * 3 }, (_, k) => ({ em: NOW - k * DAY, l: "todo.casa", u: `${q}${k}`, q, r: `r${p}`, n: `Regar o canteiro ${p + 1}`, ok: k % 3 !== 0 })));
  rep.tend = trends({ hist: { inicio: day(59), dias: days, feitas: doneList }, idades: { "todo.casa": Object.fromEntries(Array.from({ length: 40 }, (_, k) => [`Tarefa${k}`, NOW - k * 2 * DAY])) }, idadesInicio: NOW - 50 * DAY, ids: lists.map((l) => l.id), now: NOW });
  return rep;
}

const fits = (p, box, slack = 0.6) => p.x >= box.x - slack && p.r <= box.r + slack && p.y >= box.y - slack && p.b <= box.b + slack;
const touches = (a, b, slack = 0) => a.page === b.page && a.x < b.r - slack && b.x < a.r - slack && a.y < b.b - slack && b.y < a.b - slack;
const where = (p) => `página ${p.page}, ${p.kind} ${p.text || ""} (${[p.x, p.y, p.r, p.b].map((n) => n.toFixed(1)).join(", ")})`;

/** Tudo na folha, nenhum texto em cima de outro, e o que toca um cartão fica inteiro nele. Devolve o desenho e os cartões. */
function measured(all) {
  const body = all;
  for (const p of body) assert.ok(p.x >= SHEET.left - 0.6 && p.r <= SHEET.right + 0.6 && p.y >= SHEET.top - 0.6 && p.b <= SHEET.bottom + 0.6, `fora da folha: ${where(p)}`);
  const texts = body.filter((p) => p.kind === "text");
  texts.forEach((a, k) => texts.slice(k + 1).forEach((b) => assert.ok(!touches(a, b, 0.3), `um em cima do outro: ${where(a)} e ${where(b)}`)));
  texts.slice(1).forEach((b, k) => assert.ok(!(texts[k].page === b.page && texts[k].size === b.size && texts[k].color === b.color && Math.abs(texts[k].x - b.x) < 0.01) || b.base > texts[k].base, `a linha de baixo em cima: ${where(b)}`));
  for (const bar of body.filter((p) => p.kind === "rect" && !p.stroke && p.h <= 7)) for (const p of texts) assert.ok(!touches(p, bar, 0.3), `a barra em cima do texto: ${where(p)} e ${where(bar)}`);
  for (const ground of body.filter((p) => p.kind === "rect" && p.corner === 5)) { // o fundo da frase do sinal
    const phrase = texts.filter((p) => p.size === 9.5 && p.page === ground.page && p.x >= ground.x - 12 && p.x < ground.r && p.base > ground.y && p.base < ground.y + 60);
    assert.ok(ground.h > 0 && phrase.length && phrase.every((p) => fits(p, ground)), `a frase fora do fundo dela: ${where(ground)}`);
  }
  const cards = body.filter((p) => p.kind === "rect" && p.stroke && p.h > 20);
  cards.forEach((a, k) => cards.slice(k + 1).forEach((b) => assert.ok(!touches(a, b), `dois cartões juntos: ${where(a)} e ${where(b)}`)));
  for (const c of cards) for (const p of body) if (p !== c && touches(p, c)) assert.ok(fits(p, c), `fora do cartão: ${where(p)} em ${where(c)}`);
  return { body, cards };
}

describe("o PDF do Relatório, medido", () => {
  for (const [what, make] of [["a casa cheia", fullHouse], ["a casa nova, ainda sem histórico", () => {
    const rep = pendingIssues({ lists: [{ id: "todo.casa", name: "Casa", hidden: false, due: true }], items: new Map([["todo.casa", [{ uid: "a", summary: "Varrer", status: "needs_action", due: day(0) }]]]), now: NOW });
    rep.tend = trends({ hist: null, ids: ["todo.casa"], now: NOW });
    return rep;
  }]])
    it(`${what}: tudo na folha, nada em cima de outro texto, e cada coisa no seu cartão`, (t) => {
      const { cards } = measured(drawn(t, make()));
      assert.ok(cards.length >= 6, "os números, os gráficos e o alto têm cada um o seu cartão");
    });

  /** Só estes gráficos, e cada coisa dentro de algum cartão. Devolve os cartões dos gráficos. */
  const only = (t, rep, ids, more = {}) => {
    t.mock.restoreAll();
    const { body, cards } = measured(drawn(t, rep, { itens: false, ocultos: [...CHARTS, "resumo"].filter((x) => !ids.includes(x)), ...more }));
    for (const p of body) assert.ok(cards.includes(p) || cards.some((c) => c.page === p.page && fits(p, c)), `${ids}, solto na folha: ${where(p)}`);
    return { body, cards: cards.slice(1) };
  };

  it("cada gráfico, sozinho ou com outro ao lado: o cartão é do tamanho do que há no maior", (t) => {
    const rep = fullHouse();
    for (const ids of [...CHARTS.map((id) => [id]), ...CHARTS.slice(1).map((id, k) => [CHARTS[k], id]), ["listas", "rooms"], ["rooms", "pessoas"]]) {
      const { body, cards } = only(t, rep, ids);
      assert.equal(cards.length, ids.length, ids.join());
      const last = Math.max(...body.filter((p) => !cards.includes(p) && cards.some((c) => touches(p, c))).map((p) => p.b));
      assert.ok(cards[0].b - last <= 16, `${ids}: sobra um vazio no fim do cartão (${(cards[0].b - last).toFixed(1)})`);
    }
  });

  it("os números de cima, depois de um gráfico, e um gráfico que ainda espera o histórico", (t) => {
    const rep = fullHouse();
    for (const id of CHARTS) assert.equal(only(t, rep, [id, "resumo"], { ordem: [id, "resumo"] }).cards.length, 5, id);
    for (const k of ["atrasadas", "semanas"]) rep.tend[k].pronto = false;
    const { body, cards } = only(t, rep, CHARTS.slice(0, 2));
    assert.equal(body.filter((p) => p.kind === "text" && p.size === 10 && cards.some((c) => fits(p, c))).map((p) => p.text).join(" "), "O gráfico aparece com 1 semana de histórico. O gráfico aparece com 2 semanas de histórico.");
  });

  it("no alto, o nome do módulo inteiro", (t) => {
    const { body } = only(t, fullHouse(), ["quem"]);
    const [first, second] = ["Resolv", "IA"].map((text) => body.find((p) => p.text === text));
    assert.ok(Math.abs(second.x - first.r) < 0.01 && second.base === first.base);
  });

  it("sem nenhum cartão, ou sem nenhuma lista, a frase vem embaixo do alto da folha", (t) => {
    const rep = fullHouse();
    for (const [which, options, phrase] of [[rep, { itens: false, ocultos: [...CHARTS, "resumo"] }, NO_CARDS], [pendingIssues({ now: NOW }), {}, "Nenhuma lista marcada."]]) {
      t.mock.restoreAll();
      const { body, cards } = measured(drawn(t, which, options));
      const text = body.find((p) => p.text === phrase);
      assert.ok(text && text.y > cards[0].b, phrase);
    }
  });

  it("a lista sem nada pendente diz isso uma vez, entre o nome dela e a lista seguinte", (t) => {
    const lists = ["Casa", "Mercado"].map((name) => ({ id: `todo.${name.toLowerCase()}`, name, hidden: false, due: true }));
    const rep = pendingIssues({ lists, items: new Map([["todo.casa", []], ["todo.mercado", [{ uid: "a", summary: "Leite", status: "needs_action" }]]]), now: NOW });
    const { body } = measured(drawn(t, rep, { ocultos: [...CHARTS, "resumo"] }));
    const [home, shop] = lists.map((l) => body.find((p) => p.text === l.name && p.size === 14));
    const [phrase, ...more] = body.filter((p) => p.text === "Nada pendente nesta lista.");
    const line = body.find((p) => p.kind === "line" && p.page === home.page && p.y > home.base); // a que fecha o nome da lista
    assert.deepEqual([more.length, phrase.page, shop.page], [0, home.page, home.page]);
    assert.ok(phrase.y > line.b && phrase.b < shop.y, `${where(home)}; ${where(line)}; ${where(phrase)}; ${where(shop)}`);
  });

  it("com muitas listas, de nome curto e comprido, nenhuma começa nem acaba fora da folha", (t) => {
    const lists = Array.from({ length: 70 }, (_, k) => ({ id: `todo.l${k}`, name: `${k} ${FULL.slice(0, (k * 7) % 120)}`, owner: k % 3 ? "" : "Ana", hidden: false, due: true }));
    const items = new Map(lists.map((l, k) => [l.id, Array.from({ length: (k * 5) % 7 }, (_, n) => ({ uid: `${k}-${n}`, status: "needs_action", due: n % 2 ? day(-n) : undefined, summary: `${n} ${FULL.slice(0, (n * k * 11) % 120)}` }))]));
    const rep = pendingIssues({ lists, items, now: NOW, extra: (_, i) => ({ rooms: i.uid.endsWith("3") ? ROOMS : [], points: 10 }) });
    measured(drawn(t, rep));
  });

  it("a barra repartida vai de ponta a ponta, e cada parte tem o tamanho do número dela", (t) => {
    const rep = fullHouse();
    for (const [id, key] of [["prazos", "due"], ["quem", "who"]]) {
      const { body, cards } = only(t, rep, [id]);
      const parts = body.filter((p) => p.kind === "rect" && p.h === 7);
      const numbers = charts(rep)[key].rows.map((r) => r.n);
      const [width, sum] = [cards[0].w - 24, numbers.reduce((a, b) => a + b)];
      assert.ok(Math.abs(parts.at(-1).r - parts[0].x - width) < 0.01, `${id}: ${parts.at(-1).r - parts[0].x} de ${width}`);
      parts.forEach((p, k) => assert.ok(Math.abs(p.w / width - numbers[k] / sum) < 0.02, `${id}: ${numbers[k]} de ${sum}`));
    }
  });

  it("as barras de um gráfico têm o tamanho do número de cada linha", (t) => {
    const all = drawn(t, fullHouse(), { itens: false });
    const bars = all.filter((p) => p.kind === "rect" && Math.abs(p.h - 4) < 0.01);
    const tracks = bars.filter((p) => p.fill === "#eef1f4");
    assert.ok(tracks.length > 15);
    for (const track of tracks) {
      const mine = bars.filter((p) => p !== track && p.page === track.page && Math.abs(p.y - track.y) < 0.01 && p.x >= track.x - 0.01 && p.x < track.r);
      assert.ok(mine.length, `sem barra: ${where(track)}`);
      for (const p of mine) assert.ok(p.r <= track.r + 0.01, `a barra passa do fim: ${where(p)}`);
    }
    const rowOf = (name) => {
      const title = all.find((p) => p.kind === "text" && p.text === name && p.size === 10);
      const track = tracks.filter((p) => p.page === title.page && Math.abs(p.x - title.x) < 0.01 && p.y > title.base).sort((a, b) => a.y - b.y)[0];
      return bars.filter((p) => p !== track && p.page === track.page && Math.abs(p.y - track.y) < 0.01 && p.x >= track.x - 0.01 && p.x < track.r).map((p) => [p.fill, Math.round(((p.r - p.x) / (track.r - track.x)) * 100)]);
    };
    // Ana 4, Beto 7 e Davi 10 concluídos: a maior enche a barra
    assert.deepEqual(["Davi", "Beto", "Ana"].map((n) => rowOf(n).map((x) => x[1])), [[100], [70], [40]]);
    // as repetidas: 1 a cada 3 atrasada (Davi: 4 de 10; Beto: 3 de 7; Ana: 2 de 4), em dia no verde e depois o vermelho
    assert.deepEqual(["Regar o canteiro 3", "Regar o canteiro 2", "Regar o canteiro 1"].map(rowOf), [[[GREEN, 60], [RED, 40]], [[GREEN, 57], [RED, 43]], [[GREEN, 50], [RED, 50]]]);
  });

  it("as cores dizem o mesmo que as palavras: em vermelho o atrasado e o que piorou, e cada lista na cor dela", (t) => {
    const rep = fullHouse();
    rep.tend.atrasadas.sinal = "ruim";
    rep.tend.semanas.sinal = "bom";
    const all = drawn(t, rep, { itens: false });
    const texts = all.filter((p) => p.kind === "text");
    assert.deepEqual(texts.filter((p) => p.size === 9.5).slice(0, 1).map((p) => p.color), ["#b42318"]);
    assert.ok(texts.some((p) => p.size === 9.5 && p.color === "#166c2f"));
    const under = texts.filter((p) => p.size === 8.5);
    assert.ok(under.some((p) => p.color === RED) && under.some((p) => p.color !== RED));
    for (const p of under) assert.equal(p.color === RED, /\d+ atrasad/.test(p.text) && !/em dia/.test(p.text), where(p));
    const barOf = (name) => {
      const title = texts.find((p) => p.text === name && p.size === 10);
      return all.filter((p) => p.kind === "rect" && p.h === 4 && p.page === title.page && Math.abs(p.x - title.x) < 0.01 && p.y > title.base)[1].fill;
    };
    assert.deepEqual(["Atrasados", "Próximos 7 dias", "Casa", "Mercado"].map(barOf), [RED, "#7b8590", "#FF5A4F", "#ff8a65"], "a lista sem cor, na do módulo");
    const split = (title) => all.filter((p) => p.kind === "rect" && p.h === 7 && p.page === title.page && p.x >= title.x - 30 && p.x < title.x + 240 && p.y > title.base && p.y < title.base + 60)[0].fill;
    assert.deepEqual(["Por prazo", "Por lista"].map((name) => split(texts.find((p) => p.text === name))), [RED, "#FF5A4F"]);
  });

  it("as colunas e a linha têm a altura do número, e a de cima é a maior", (t) => {
    const rep = fullHouse();
    Object.assign(rep.tend.semanas, { serie: [{ de: "2026-10-25", ate: "2026-10-31", criadas: 20, feitas: 10 }, { de: "2026-11-01", ate: "2026-11-07", criadas: 5, feitas: 0 }] });
    Object.assign(rep.tend.atrasadas, { serie: [["2026-10-31", 0], ["2026-11-01", 4], ["2026-11-02", 2]].map(([dia, n]) => ({ dia, n })) });
    const all = drawn(t, rep, { itens: false });
    const columns = all.filter((p) => p.kind === "rect" && p.r - p.x <= 10.01 && p.h > 8.5 && [GREEN, "#aab3bd"].includes(p.fill) && !p.stroke);
    assert.deepEqual(columns.map((p) => [p.fill, Math.round(p.h)]), [["#aab3bd", 96], [GREEN, 48], ["#aab3bd", 24]]);
    assert.equal(new Set(columns.map((p) => p.b.toFixed(2))).size, 1, "todas no mesmo chão");
    for (const [k, label] of ["25/10", "1/11"].entries()) {
      const name = all.find((p) => p.kind === "text" && p.text === label && p.size === 7.5);
      const [first] = columns.filter((_, n) => (n < 2 ? 0 : 1) === k);
      assert.ok(Math.abs((name.x + name.r) / 2 - first.r - 1) < 0.01, `a semana embaixo da coluna dela: ${where(name)}`);
    }
    const floor = columns[0].b;
    const under = all.filter((p) => p.kind === "text" && p.size === 7.5 && ["25/10", "1/11"].includes(p.text));
    assert.ok(under.length === 2 && under.every((p) => p.y > floor && p.b < floor + 16), "as semanas embaixo do chão");
    for (const label of ["Criados 25", "Concluídos 10"]) {
      const text = all.find((p) => p.text === label);
      assert.ok(all.some((p) => p.kind === "rect" && p.h === 8 && p.w === 8 && text.x - p.r > 2 && text.x - p.r < 6 && p.y < text.base && p.b > text.y), `o quadradinho ao lado de ${label}`);
    }
    const line = all.find((p) => p.kind === "path" && p.round && p.width === 1.8);
    for (const label of ["31/10", "Hoje"]) assert.ok(all.some((p) => p.text === label && p.size === 8 && p.y > line.b), `${label} embaixo da linha`);
    const [x0, , x2] = line.points.map((p) => p[0]);
    const [low, high, middle] = line.points.map((p) => p[1]);
    assert.ok(Math.abs(line.points[1][0] - (x0 + x2) / 2) < 0.01, "um dia no meio de dois");
    assert.ok(high < middle && middle < low && Math.abs(middle - (high + low) / 2) < 0.01, "o dobro do número, o dobro da altura");
    assert.ok(Math.abs(low - high - 74) < 0.01);
    const color = (sinal) => {
      t.mock.restoreAll();
      rep.tend.atrasadas.sinal = sinal;
      return drawn(t, rep, { itens: false }).find((p) => p.kind === "path" && p.round && p.width === 1.8).stroke;
    };
    assert.deepEqual(["ruim", "bom"].map(color), [RED, GREEN], "crescendo em vermelho, diminuindo em verde");
  });
});
