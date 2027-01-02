// O PDF do Relatório (reports/report.js), medido: nada sai da folha, nenhum texto cai em cima de outro, cada coisa fica no cartão dela, e as barras, as
// colunas e a linha têm o tamanho do número que mostram. Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { pendingIssues, reportPdf } from "../rootfs/app/reports/report.js";
import { Pdf, textWidth } from "../rootfs/app/shared/pdf.js";
import { trends } from "../rootfs/app/services/trends.js";
import { DAY } from "../rootfs/app/data/history.js";
import { toIsoDay } from "../rootfs/app/shared/dates.js";
import { local } from "./_helpers.mjs";

const NOW = local(2026, 11, 7, 17, 0).getTime();
const day = (ago) => toIsoDay(NOW - ago * DAY);
const SHEET = { left: 40, right: 595.28 - 40, top: 40, bottom: 841.89 - 64 }; // dentro das margens, e acima do rodapé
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
  watch("rect", (x, y, w, h, style = {}) => ({ ...style, x, y, r: x + w, b: y + h, w, h }));
  watch("iconBox", (x, y, side) => ({ x, y, r: x + side, b: y + side }));
  watch("path", (points, style = {}) => ({ ...style, ...around(points), points }));
  watch("line", (x1, y1, x2, y2, style = {}) => ({ ...style, ...around([[x1, y1], [x2, y2]]) }));
  reportPdf(rep, options);
  return out;
}

const ROOMS = ["Cozinha com a copa e a mesa do café", "Sala de estar com a varanda do lado da rua", "Quarto", "Banheiro do corredor, em frente ao quarto", "Garagem", "Lavanderia", "Escritório", "Jardim dos fundos", "Despensa"];
const CHARTS = ["atrasadas-tempo", "semanas", "idades", "listas", "rooms", "equips", "prazos", "pessoas", "repetidas", "quem"];
/** Uma casa com de tudo: nomes compridos, três listas, prazos, pontos, cômodos, serviços externos e o histórico. */
function fullHouse() {
  const lists = [["casa", "Casa", "Ana"], ["jardim", "O jardim da frente, o dos fundos e a horta que a vizinha ajuda a regar", ""], ["mercado", "Mercado", "Beto"], ["vazia", "Vazia", ""]].map(([id, name, owner], k) => ({ id: `todo.${id}`, name, owner, hidden: false, due: k !== 2, color: ["#FF5A4F", "#8BD45F", "", "#62B5FF"][k] }));
  const many = (n, prefix) => Array.from({ length: n }, (_, k) => ({ uid: `${prefix}${k}`, status: "needs_action", summary: k % 5 ? `${prefix} ${k}` : `${prefix} ${k}: conferir tudo o que ficou para trás na semana passada e anotar o que ainda falta comprar para terminar de uma vez`, due: k % 4 === 3 ? undefined : day(k % 4 ? -k : k + 1) }));
  const items = new Map([["todo.casa", many(40, "Tarefa")], ["todo.jardim", many(9, "Canteiro")], ["todo.mercado", many(5, "Compra")], ["todo.vazia", []]]);
  const extra = (id, i) => {
    const k = Number(/\d+/.exec(i.uid)[0]);
    if (id !== "todo.casa") return {};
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

/** Tudo na folha, nenhum texto em cima de outro, e o que toca um cartão fica inteiro nele. Devolve o desenho, sem o rodapé, e os cartões. */
function measured(all) {
  const body = all.filter((p) => p.y < SHEET.bottom); // abaixo disso, o rodapé
  for (const p of body) assert.ok(p.x >= SHEET.left - 0.6 && p.r <= SHEET.right + 0.6 && p.y >= SHEET.top - 0.6 && p.b <= SHEET.bottom + 0.6, `fora da folha: ${where(p)}`);
  const texts = body.filter((p) => p.kind === "text");
  texts.forEach((a, k) => texts.slice(k + 1).forEach((b) => assert.ok(!touches(a, b, 0.3), `um em cima do outro: ${where(a)} e ${where(b)}`)));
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

  for (const [what, options] of [["sozinho", (id) => ({ ocultos: [...CHARTS.filter((x) => x !== id), "resumo"] })], ["com o resumo", (id) => ({ ocultos: CHARTS.filter((x) => x !== id), ordem: [id, "resumo"] })]])
    it(`cada gráfico ${what}: o cartão é do tamanho do que há nele`, (t) => {
      const rep = fullHouse();
      for (const id of CHARTS) {
        t.mock.restoreAll();
        const { body, cards } = measured(drawn(t, rep, { itens: false, ...options(id) }));
        assert.equal(cards.length, what === "sozinho" ? 2 : 6, id);
        for (const p of body) assert.ok(cards.includes(p) || cards.some((c) => c.page === p.page && fits(p, c)), `${id}, solto na folha: ${where(p)}`);
        const chart = cards[1];
        const last = Math.max(...body.filter((p) => p !== chart && touches(p, chart)).map((p) => p.b));
        assert.ok(chart.b - last <= 16, `${id}: sobra um vazio no fim do cartão (${(chart.b - last).toFixed(1)})`);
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
    const line = all.find((p) => p.kind === "path" && p.round && p.width === 1.8);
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
