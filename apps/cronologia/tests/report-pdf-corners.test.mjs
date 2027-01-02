// O desenho do PDF do Relatório: nenhum texto em cima do outro nem fora da página, cada coisa dentro da caixa dela, e cada barra do tamanho do número.
import { afterEach, beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { Pdf, textWidth } from "../rootfs/app/shared/pdf.js";
import { cronologiaReportPdf } from "../rootfs/app/reports/report.js";

const LEFT = 42;
const RIGHT = 595.28 - 42; // a folha A4 menos a margem
const WIDTH = RIGHT - LEFT; // 511,28
const BOTTOM = 780; // daqui para baixo é o pé da página
const COLORS = { a: "#62B5FF", ok: "#4ED3A6", late: "#FFA23E", missed: "#FF5A4F", track: "#EEF1F6", red: "#E5484D" };
const ORIGINAL = {};
let marks, page, depth, outside;

/** Cada coisa desenhada, com a página e a caixa dela: {op, page, x, y, w, h, …}. */
beforeEach(() => {
  [marks, page, depth, outside] = [[], 1, 0, 0];
  const P = Pdf.prototype;
  const wrapped = (name, note) => {
    ORIGINAL[name] = P[name];
    P[name] = function (...args) {
      if (!depth) note(...args);
      depth += 1;
      try {
        return ORIGINAL[name].apply(this, args);
      } finally {
        depth -= 1;
      }
    };
  };
  const add = (o) => marks.push({ page, outside: outside > 0, ...o });
  wrapped("text", (x, y, text, { size = 11, bold = false, align = "left" } = {}) => {
    const w = textWidth(String(text), size, bold);
    add({ op: "text", text: String(text), size, bold, align, base: y, at: x, x: align === "right" ? x - w : align === "center" ? x - w / 2 : x, y: y - size * 0.72, w, h: size * 0.92 });
  });
  wrapped("rect", (x, y, w, h, { fill } = {}) => add({ op: "rect", x, y, w, h, fill }));
  wrapped("line", (x1, y1, x2, y2, { width } = {}) => add({ op: "line", width, x: x1, y: y1, w: x2 - x1, h: y2 - y1 }));
  wrapped("iconBox", (x, y, side, _svg, { fill } = {}) => add({ op: "icon", x, y, w: side, h: side, fill }));
  ORIGINAL.begin = P.begin;
  P.begin = function (role, options = {}) {
    if (options.alt) marks.push({ op: "alt", text: options.alt, page, outside: true, x: 0, y: 0, w: 0, h: 0 });
    return ORIGINAL.begin.call(this, role, options);
  };
  wrapped("path", (points) => add({ op: "path", points }));
  ORIGINAL.addPage = P.addPage;
  P.addPage = function (...args) {
    if (marks.length) page += 1;
    return ORIGINAL.addPage.apply(this, args);
  };
  ORIGINAL.artifact = P.artifact;
  P.artifact = function (run) {
    outside += 1;
    try {
      return ORIGINAL.artifact.call(this, run);
    } finally {
      outside -= 1;
    }
  };
});
afterEach(() => Object.assign(Pdf.prototype, ORIGINAL));

const report = (more = {}) => ({
  periodo: { startYmd: "2026-11-01", endYmd: "2026-11-30", startBr: "01/11/2026", endBr: "30/11/2026", dias: 30, semana: 1, ate: "até o dia 30", listas: "" },
  notas: [], resumo: { total: 40, mediaDia: 1.3, eventos: 4, eventosRealizados: 3, eventosPorVir: 1, eventosPct: 100, rotinasTotal: 20, rotinasFeitas: 15, rotinasPorVir: 6, rotinasPct: 75, remediosTotal: 10, remediosTomados: 9, remediosPorVir: 2, remediosPct: 90, pontosTotal: 0, demeritosTotal: 0 },
  atrasadas: null, remedios: [], rotinas: [], compromissos: [], pontos: [], pontosFrase: { frase: "", sinal: "bom" }, demeritos: [], ...more,
});
const draw = (rep, cartoes, more = {}) => {
  cronologiaReportPdf(rep, { accent: COLORS.a, now: new Date(2026, 10, 2, 9, 5), ...(cartoes ? { cartoes } : {}), ...more });
  return marks;
};
const texts = () => marks.filter((m) => m.op === "text");
const body = () => marks.filter((m) => !m.outside && m.y < BOTTOM);
const said = (t) => texts().find((m) => m.text === t) || assert.fail(`não achei «${t}» em ${texts().map((m) => m.text).join(" / ")}`);
const alt = () => marks.find((m) => m.op === "alt").text;
const near = (a, b, why = "", slack = 0.6) => assert.ok(Math.abs(a - b) <= slack, `${why}: ${a} e ${b}`);
const inside = (a, b) => a.x >= b.x && a.x + a.w <= b.x + b.w + 0.1 && a.y >= b.y && a.y + a.h <= b.y + b.h;
const touches = (a, b) => a.page === b.page && a.x < b.x + b.w - 0.1 && b.x < a.x + a.w - 0.1 && a.y < b.y + b.h - 0.1 && b.y < a.y + a.h - 0.1;

/** O que vale em toda página: dentro da margem, um texto fora do outro e fora das barras, e nada no pé. */
function tidy() {
  const list = body();
  for (const m of list) {
    if (m.op === "path") continue;
    assert.ok(m.x >= LEFT - 0.1 && m.x + m.w <= RIGHT + 0.1, `fora da margem: ${m.text || m.op} ${m.x} a ${m.x + m.w}`);
    assert.ok(m.y >= LEFT - 0.1 && m.y + m.h <= BOTTOM + 1, `fora da altura: ${m.text || m.op} ${m.y}`);
  }
  const words = list.filter((m) => m.op === "text");
  const bars = list.filter((m) => m.op === "rect" && m.h < 70); // (as de 74 e 76 são as caixas, com texto dentro)
  const icons = list.filter((m) => m.op === "icon");
  const lines = list.filter((m) => m.op === "line" && m.w > 100); // (o traço da esquecida fica dentro do quadrado)
  words.forEach((a, i) => {
    for (const b of words.slice(i + 1)) assert.ok(!touches(a, b), `«${a.text}» em cima de «${b.text}»`);
    for (const b of [...bars, ...icons, ...lines.map((l) => ({ ...l, h: 0.5 }))]) assert.ok(!touches(a, b), `«${a.text}» em cima de ${b.op} (${b.x}, ${b.y})`);
  });
  for (const b of bars) for (const o of [...icons, ...lines]) assert.ok(!touches(b, { ...o, h: Math.max(o.h, 0.5) }), `${b.op} em cima de ${o.op}`);
  // e sem buraco: numa página, entre uma linha e a seguinte nunca sobra um quarto de página
  for (const p of new Set(list.map((m) => m.page))) {
    const tops = list.filter((m) => m.page === p && m.op !== "path").sort((a, b) => a.y - b.y);
    let end = tops[0].y;
    for (const m of tops) {
      assert.ok(m.y - end < 60, `buraco de ${m.y - end} antes de ${m.text || m.op}`);
      end = Math.max(end, m.y + m.h);
    }
  }
}

describe("O cabeçalho", () => {
  it("a faixa de ponta a ponta, com o ícone, o nome, o título e o período dentro dela", () => {
    draw(report());
    const band = marks.find((m) => m.op === "rect" && m.h === 74);
    assert.deepEqual([band.x, band.y], [LEFT, LEFT]);
    near(band.w, WIDTH);
    const [name, ia, family] = ["Cronolog", "IA", "  ·  agenda da família"].map(said);
    assert.equal(name.base, ia.base);
    assert.equal(name.base, family.base);
    near(ia.x, name.x + name.w, "o IA encosta no Cronolog");
    near(family.x, ia.x + ia.w, "e o resto no IA");
    const [title, meta] = [said("Relatório"), texts().find((m) => m.text.includes("01/11/2026 a 30/11/2026"))];
    assert.equal(meta.text, "01/11/2026 a 30/11/2026 · 40 registros · 02/11/2026 às 09:05");
    for (const t of [name, title, meta]) assert.ok(inside(t, band), t.text);
    assert.ok(name.base < title.base - 15 && title.base < meta.base - 12, "um embaixo do outro");
    assert.deepEqual([name.x, title.x, meta.x].map((x) => x === name.x), [true, true, true]);
    tidy();
  });

  it("o período escolhido vai no lugar das datas", () => {
    draw(report(), null, { periodLabel: "Últimos 30 dias", calLabel: "Casa" });
    assert.ok(texts().some((m) => m.text.startsWith("Últimos 30 dias · Casa · 40 registros")));
  });

  it("o ícone: a folha com as onze janelas, a do meio escura, dentro da faixa e à esquerda do nome", () => {
    draw(report());
    const name = said("Cronolog");
    const [sheet, fold] = marks.filter((m) => m.op === "path");
    const xs = sheet.points.map((p) => p[0]), ys = sheet.points.map((p) => p[1]);
    // o desenho de 32 vira 44: vai de 3 a 29 e de 6 a 30, a partir de (58, 57)
    near(Math.min(...xs), 58 + 3 * 1.375, "esquerda");
    near(Math.max(...xs), 58 + 29 * 1.375, "direita");
    near(Math.min(...ys), 57 + 6 * 1.375, "em cima");
    near(Math.max(...ys), 57 + 30 * 1.375, "embaixo");
    assert.ok(Math.max(...xs) < name.x);
    for (const [x, y] of fold.points) assert.ok(x <= Math.max(...xs) && y <= Math.max(...ys));
    const windows = marks.filter((m) => m.op === "rect" && ["#ffffff", "#10262b"].includes(m.fill) && m.h < 6);
    assert.equal(windows.length, 11);
    for (const w of windows) {
      near(w.w, 4.95, "largura da janela");
      near(w.h, 4.4, "altura da janela");
      assert.ok(w.x > Math.min(...xs) && w.x + w.w < Math.max(...xs) && w.y > Math.min(...ys) && w.y + w.h < Math.max(...ys));
    }
    const dark = windows.filter((w) => w.fill === "#10262b");
    assert.equal(dark.length, 1);
    near(dark[0].x, 58 + 16.6 * 1.375, "a escura é a terceira");
    near(dark[0].y, 57 + 19.8 * 1.375, "da segunda fila");
  });
});

describe("O Resumo", () => {
  it("quatro caixas iguais lado a lado, de ponta a ponta, cada uma com o que é dela dentro", () => {
    draw(report(), ["resumo"]);
    const boxes = marks.filter((m) => m.op === "rect" && m.h === 76);
    assert.equal(boxes.length, 4);
    assert.equal(boxes[0].x, LEFT);
    near(boxes[3].x + boxes[3].w, RIGHT);
    boxes.forEach((b, i) => i && near(b.x - (boxes[i - 1].x + boxes[i - 1].w), 8, "o vão"));
    const band = marks.find((m) => m.h === 74 && m.op === "rect");
    assert.ok(boxes[0].y >= band.y + band.h + 10 && boxes[0].y <= band.y + band.h + 20);
    for (const [name, value, line] of [["Tudo na agenda", "40", "1,3 por dia"], ["Compromissos", "100%", "3 de 3 realizados"], ["Rotinas", "75%", "15 de 20 feitas"], ["Remédios", "90%", "9 de 10 tomados"]].map((l) => l.map(said))) {
      const box = boxes.find((b) => inside(name, b));
      assert.ok(box && inside(value, box) && inside(line, box));
      assert.ok(name.base < value.base - 15 && value.base < line.base - 8);
      assert.equal(value.x, line.x);
    }
    assert.equal(marks.filter((m) => m.op === "icon" && boxes.some((b) => inside(m, b))).length, 4);
    assert.ok(!texts().some((m) => m.text === "Resumo"), "o primeiro cartão não tem título");
    tidy();
  });

  it("fora do começo, com o título; o ícone clareado a 16%", () => {
    draw(report({ demeritos: [{ nome: "Toalha", vezes: 1 }] }), ["demeritos", "resumo"]);
    const title = said("Resumo");
    const icon = marks.filter((m) => m.op === "icon").find((m) => Math.abs(m.y + m.h / 2 - (title.y + title.h / 2)) < 6);
    assert.ok(icon.x === LEFT && title.x > icon.x + icon.w);
    assert.equal(icon.fill.toLowerCase(), "#e6f3ff");
    const rule = marks.find((m) => m.op === "line" && m.y > title.base && m.y < title.base + 15);
    assert.equal(rule.x, LEFT);
    near(rule.w, WIDTH);
    assert.equal(rule.h, 0, "a linha do título é reta");
    tidy();
  });

  it("os recados, e o período sem nada", () => {
    const long = "O calendário da escola não respondeu e ficou de fora, e por isso as contas de tudo o que é dele não entram neste relatório até que ele volte a responder ao CronologIA. ".repeat(3);
    draw(report({ notas: [long, "Rotinas e remédios contam desde 10/11/2026."], resumo: { ...report().resumo, total: 0 } }), ["resumo"]);
    const rows = texts().filter((m) => m.size === 9.5 && m.base > 200 && m.x === LEFT);
    assert.ok(rows.length >= 4);
    rows.slice(1, 3).forEach((r, i) => near(r.base - rows[i].base, 13, "as linhas de um recado", 1));
    assert.ok(said("Nada registrado nesse período.").base > rows.at(-1).base + 8);
    tidy();
  });
});

describe("As barras", () => {
  const bars = (fill) => marks.filter((m) => m.op === "rect" && m.fill === fill && m.h === 5);
  it("cada uma do tamanho do número; a menor ainda se vê, e a de zero não existe", () => {
    draw(report({ demeritos: [{ nome: "Toalha", vezes: 200 }, { nome: "Sapato", vezes: 100 }, { nome: "Copo", vezes: 1 }, { nome: "Nada", vezes: 0 }] }), ["demeritos"]);
    const tracks = bars(COLORS.track), filled = bars(COLORS.red);
    assert.equal(tracks.length, 4);
    for (const t of tracks) near(t.w, WIDTH, "o trilho");
    assert.equal(filled.length, 3);
    near(filled[0].w, WIDTH, "a maior");
    near(filled[1].w, WIDTH / 2, "a metade");
    near(filled[2].w, 4, "a menor");
    filled.forEach((b, i) => assert.deepEqual([b.x, b.y], [tracks[i].x, tracks[i].y]));
    ["Toalha", "Sapato", "Copo"].forEach((n, i) => {
      const gap = tracks[i].y - said(n).base;
      assert.ok(gap > 0 && gap < 8, "a barra fica logo abaixo do nome");
    });
    const value = said("200 vezes");
    near(value.x + value.w, RIGHT, "a conta encosta na direita");
    assert.equal(value.base, said("Toalha").base);
    tidy();
  });

  it("uma vez só ocupa a barra toda, e o nome comprido continua embaixo, sem passar por cima da conta", () => {
    const long = `${"Deixou a toalha molhada em cima da cama do quarto de visitas ".repeat(3)}ontem`;
    draw(report({ demeritos: [{ nome: long, vezes: 1 }, { nome: "Copo", vezes: 1 }] }), ["demeritos"]);
    const filled = bars(COLORS.red);
    near(filled[0].w, WIDTH);
    const rows = texts().filter((m) => m.size === 9.5 && m.bold && m.x === LEFT);
    assert.ok(rows.length >= 3);
    const value = said("1 vez");
    assert.ok(rows[0].x + rows[0].w <= value.x - 8);
    near(rows[1].base - rows[0].base, 12, "a linha de baixo", 1.1);
    assert.ok(filled[0].y > rows.at(-2).base && filled[0].y < rows.at(-1).y, "a barra vem depois do nome inteiro");
    tidy();
  });

  it("os pontos: o negativo não tem barra, e o singular", () => {
    draw(report({ pontos: [{ nome: "Ana", pontos: 1, cor: "azul" }, { nome: "Beto", pontos: -1, cor: "verde" }, { nome: "Davi", pontos: -3, cor: "rosa" }], pontosFrase: { frase: "Davi ficou negativo.", sinal: "ruim" } }), ["pontos"]);
    assert.deepEqual(["1 ponto", "-1 ponto", "-3 pontos"].map((t) => !!texts().find((m) => m.text.replace("−", "-") === t)), [true, true, true]);
    assert.equal(marks.filter((m) => m.op === "rect" && m.h === 5 && m.fill !== COLORS.track).length, 1);
    const [sentence, dot] = [said("Davi ficou negativo."), marks.find((m) => m.op === "rect" && m.h === 7)];
    assert.equal(dot.fill, COLORS.red, "o sinal ruim é vermelho");
    assert.ok(dot.x === LEFT && dot.x + dot.w < sentence.x && dot.y > sentence.y - 4 && dot.y + dot.h < sentence.base + 4, "o ponto fica ao lado da frase");
    tidy();
  });

  it("as atrasadas: quantas rotinas e manutenções, em cinza, logo depois do nome do cômodo", () => {
    const long = "Comece pela cozinha, que é onde mais coisas esperam, e depois siga para o quarto e para a garagem, que têm uma cada, antes que passem mais dias sem ninguém olhar para elas, no Agora.";
    draw(report({ atrasadas: { frase: long, sinal: "ruim", total: 5, comodos: [{ nome: "Cozinha", rotinas: 2, manutencoes: 1, total: 3 }, { nome: "Quarto", rotinas: 1, manutencoes: 0, total: 1 }, { nome: "Garagem", rotinas: 0, manutencoes: 2, total: 2 }] } }), ["atrasadas"]);
    for (const [room, sub] of [["Cozinha", "2 rotinas · 1 manutenção"], ["Quarto", "1 rotina"], ["Garagem", "2 manutenções"]]) {
      const [a, b] = [said(room), said(sub)];
      assert.equal(a.base, b.base);
      assert.ok(b.x - (a.x + a.w) > 4 && b.x - (a.x + a.w) < 14);
    }
    const sentence = texts().filter((m) => m.size === 9.5 && !m.bold && m.base > 130 && m.x > LEFT);
    assert.equal(sentence.length, 2, "a frase comprida vai para a linha de baixo");
    near(sentence[1].base - sentence[0].base, 13, "a linha da frase", 1);
    near(bars(COLORS.red)[1].w, WIDTH / 3, "um de três", 1);
    tidy();
  });
});

describe("Os gráficos", () => {
  const people = (values) => ({ frase: "Ana fez mais.", sinal: "neutro", pessoas: [{ nome: "Ana", rotinas: 6, manutencoes: 0, total: 6, pct: 75, cor: "azul" }, { nome: "Beto", rotinas: 2, manutencoes: 0, total: 2, pct: null, cor: "verde" }], serie: values.map((v, i) => ({ rotulo: `s${i + 1}`, valores: v })) });
  it("quem faz: a coluna mais alta tem a altura toda, e as outras na proporção, uma cor em cima da outra", () => {
    draw(report({ quemFaz: people([{ Ana: 4, Beto: 4 }, { Ana: 2, Beto: 0 }, {}]) }), ["quem"]);
    assert.ok(said("6 (75%)") && said("2"));
    const columns = marks.filter((m) => m.op === "rect" && m.y > said("s1").y - 100 && m.y + m.h < said("s1").y && m.h > 8);
    assert.equal(columns.length, 3);
    const [a, b, c] = columns;
    near(a.h, 32, "metade de 64");
    near(b.h, 32, "a outra metade");
    near(c.h, 16, "um quarto");
    near(b.y + b.h, a.y, "Beto em cima da Ana");
    near(a.y + a.h, c.y + c.h, "o mesmo chão");
    assert.equal(a.x, b.x);
    const third = WIDTH / 3;
    near(c.x - a.x, third, "uma coluna por semana");
    near(a.w, third * 0.6, "a largura");
    near(a.x + a.w / 2, LEFT + third / 2, "no meio do pedaço dela");
    for (const [label, column] of [["s1", b], ["s2", c]]) {
      const l = said(label);
      near(l.x + l.w / 2, column.x + column.w / 2, "o rótulo embaixo, no meio");
      assert.ok(l.y > a.y + a.h && l.y < a.y + a.h + 12);
    }
    const eight = said("8");
    near(eight.x + eight.w / 2, b.x + b.w / 2);
    assert.ok(eight.base < b.y && eight.base > b.y - 8, "a soma em cima da coluna");
    assert.ok(!texts().some((m) => m.text === "0"));
    assert.equal(alt(), "Quem fez, ao longo do período: s1, Ana 4 e Beto 4; s2, Ana 2; s3, nada");
    tidy();
  });

  it("um pedaço só não tem gráfico; e a coluna de um não passa do alto", () => {
    draw(report({ quemFaz: people([{ Ana: 6, Beto: 2 }]) }), ["quem"]);
    assert.ok(!texts().some((m) => m.text === "s1"));
    marks.length = 0;
    draw(report({ quemFaz: people([{ Ana: 6, Beto: 2 }, { Ana: 1 }]) }), ["quem"]);
    assert.ok(said("s1") && said("s2"), "com dois já tem");
  });

  const MONTHS = [{ rotulo: "set", pct: 100, dosesPct: 50 }, { rotulo: "out", pct: 25, dosesPct: null }, { rotulo: "nov", pct: null, dosesPct: 1 }];
  it("por mês: duas colunas de 64, cheias até a porcentagem, a partir do chão", () => {
    draw(report({ mensal: { frase: "Setembro foi o melhor.", sinal: "bom", meses: MONTHS } }), ["mensal"]);
    const tracks = marks.filter((m) => m.op === "rect" && m.fill === COLORS.track);
    assert.equal(tracks.length, 6);
    const floor = tracks[0].y + 64;
    for (const t of tracks) assert.deepEqual([t.h, t.y], [64, tracks[0].y]);
    const full = (fill) => marks.filter((m) => m.op === "rect" && m.fill === fill && m.y + m.h < floor + 1 && m.x + m.w > LEFT + 8 && m.h !== 8 && m.w > 20);
    const routines = full(COLORS.a), doses = full(COLORS.ok);
    assert.deepEqual(routines.map((m) => m.h), [64, 16]);
    assert.deepEqual(doses.map((m) => Math.round(m.h * 100) / 100), [32, 0.64]);
    for (const m of [...routines, ...doses]) near(m.y + m.h, floor, "o chão");
    assert.deepEqual(routines.map((m) => m.x), [tracks[0].x, tracks[2].x]);
    assert.deepEqual(doses.map((m) => m.x), [tracks[1].x, tracks[5].x]);
    for (const m of [...routines, ...doses]) assert.equal(m.w, tracks[0].w);
    assert.equal(alt(), "Por mês: set, feito 100% e remédios 50%; out, feito 25%; nov, remédios 1%");
    const third = WIDTH / 3;
    MONTHS.forEach((x, i) => {
      const [one, two] = [tracks[i * 2], tracks[i * 2 + 1]];
      assert.ok(one.x >= LEFT + i * third && two.x + two.w <= LEFT + (i + 1) * third, "cada mês no pedaço dele");
      near(two.x - (one.x + one.w), 2, "o vão entre as duas", 1);
      const middle = (one.x + two.x + two.w) / 2;
      const [label, value] = [said(x.rotulo), texts().filter((m) => m.text === (x.pct == null ? "-" : `${x.pct}%`)).at(-1)];
      near(label.x + label.w / 2, middle, "o mês no meio", 1);
      near(value.x + value.w / 2, middle, "a porcentagem no meio", 1);
      assert.ok(value.base < one.y && value.base > one.y - 10 && label.y > floor && label.y < floor + 12);
    });
    tidy();
  });
  it("a legenda: o quadrado ao lado de cada nome, um depois do outro", () => {
    draw(report({ mensal: { frase: "Bom.", sinal: "bom", meses: MONTHS } }), ["mensal"]);
    const keys = marks.filter((m) => m.op === "rect" && m.h === 8 && m.w === 8);
    const names = ["Rotinas e manutenções", "Remédios tomados"].map(said);
    assert.deepEqual(keys.map((k) => k.fill), [COLORS.a, COLORS.ok]);
    keys.forEach((k, i) => {
      assert.ok(names[i].x - (k.x + k.w) > 2 && names[i].x - (k.x + k.w) < 7);
      assert.ok(k.y < names[i].base && k.y + k.h > names[i].base - 3);
    });
    assert.ok(keys[1].x - (names[0].x + names[0].w) > 10 && keys[1].x - (names[0].x + names[0].w) < 24);
    tidy();
  });

  /** De 2 de novembro (segunda) em diante, um dia por letra: o no horário, a atrasada, e esquecida, n nenhuma, s sem registro. */
  const days = (codes, src = new Date(2026, 10, 2)) => [...codes].map((c, i) => {
    const d = new Date(src.getFullYear(), src.getMonth(), src.getDate() + i);
    const pad = (n) => String(n).padStart(2, "0");
    return { dia: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`, t: c === "o" ? 1 : 0, a: c === "a" ? 1 : 0, p: c === "e" ? 1 : 0, sem: c === "s" };
  });
  const doses = (list, more = {}) => report({ doses: { frase: "Quase todas.", sinal: "bom", total: 20, dias: list, ...more } });
  it("as doses: um quadrado por dia, uma coluna por semana, e um traço na esquecida", () => {
    draw(doses(days("oaensoo" + "ooooooo" + "oooooeo")), ["doses"]);
    const squares = marks.filter((m) => m.op === "rect" && m.w === 14 && m.h === 14);
    assert.equal(squares.length, 21);
    const columns = [...new Set(squares.map((s) => s.x))], rows = [...new Set(squares.map((s) => s.y))];
    assert.deepEqual([columns.length, rows.length], [3, 7]);
    columns.forEach((x, i) => near(x, columns[0] + i * 16, "a coluna"));
    rows.forEach((y, i) => near(y, rows[0] + i * 16, "a linha"));
    assert.deepEqual(squares.slice(0, 5).map((s) => s.fill), [COLORS.ok, COLORS.late, COLORS.missed, "#EEF1F6", "#F7F8FA"]);
    const dashes = marks.filter((m) => m.op === "line" && m.w > 2 && m.w < 12);
    assert.equal(dashes.length, 3, "duas esquecidas e a da legenda");
    for (const [d, s] of [[dashes[0], squares[2]], [dashes[1], squares[19]]]) {
      near(d.x + d.w / 2, s.x + 7, "o traço no meio");
      near(d.y, s.y + 7, "na metade da altura");
      assert.equal(d.h, 0);
      assert.ok(d.w > 6 && d.w < 10);
      near(d.width, 14 * 0.16, "a grossura");
    }
    const letters = texts().filter((m) => m.size === 7 && m.align === "center");
    assert.equal(letters.length, 7);
    letters.forEach((l, i) => {
      assert.ok(l.x >= LEFT && l.x + l.w <= columns[0], "a letra fica antes dos quadrados");
      assert.ok(l.y > rows[i] && l.base < rows[i] + 14, "na altura da linha dela");
    });
    const [first, last] = [said("02/11"), said("22/11")];
    near(first.x, columns[0], "a primeira data começa na primeira semana");
    near(last.x + last.w, columns[2] + 14, "a última acaba na última");
    assert.ok(first.base < rows[0] && first.base > rows[0] - 10);
    const legend = ["No horário", "Com atraso", "Esquecida"].map(said);
    legend.forEach((t, i) => i && assert.ok(t.x > legend[i - 1].x + legend[i - 1].w + 15 && t.x < legend[i - 1].x + legend[i - 1].w + 40));
    const keys = marks.filter((m) => m.op === "rect" && m.w === 8 && m.h === 8);
    assert.deepEqual(keys.map((k) => k.fill), [COLORS.ok, COLORS.late, COLORS.missed]);
    keys.forEach((k, i) => assert.ok(legend[i].x - (k.x + 8) > 2 && legend[i].x - (k.x + 8) < 7 && k.y + 8 > legend[i].base - 3 && k.y < legend[i].base));
    assert.equal(alt(), "Um quadrado por dia: 16 dias no horário, 1 com atraso e 2 com dose esquecida");
    assert.ok(legend[0].y > rows[6] + 14);
    assert.ok(said("Esquecidas em 04/11 e 21/11.").base > legend[0].base + 8);
    tidy();
  });
  it("um ano de doses cabe na largura, e as esquecidas em mais de uma linha", () => {
    draw(doses(days("oooeooo".repeat(53))), ["doses"]);
    const squares = marks.filter((m) => m.op === "rect" && m.y > 160 && m.w < 14 && m.w === m.h && m.w !== 8 && m.w !== 7);
    assert.equal(squares.length, 371);
    const end = Math.max(...squares.map((s) => s.x + s.w));
    near(end, RIGHT, "até a margem");
    const columns = [...new Set(squares.map((s) => s.x))].sort((a, b) => a - b);
    near(columns[1] - columns[0] - squares[0].w, 2, "o vão");
    assert.ok(texts().filter((m) => m.size === 9 && m.x === LEFT).length >= 2);
    tidy();
  });
  it("o remédio que ainda não tem conta: só a frase", () => {
    draw(report({ doses: { frase: "Ainda não há dias fechados.", sinal: "neutro", ainda: true, total: 0, dias: [] } }), ["doses"]);
    assert.ok(said("Ainda não há dias fechados."));
    assert.ok(!texts().some((m) => m.text === "No horário"));
    marks.length = 0;
    draw(report({ doses: { frase: "x", total: 0, dias: [] } }), ["doses"]);
    assert.ok(!texts().some((m) => m.text === "Doses de remédio"));
  });
});

describe("As listas e as páginas", () => {
  const routine = (i, more = {}) => ({ nome: `Rotina ${i}`, tipo: "rotina", quem: "Ana", feitas: 1, previstas: 2, porVir: 1, pct: 50, comodos: ["Sala", "Quarto"], ...more });
  it("quarenta rotinas: seguem na outra página, com o nome do Relatório em cima, sem cair no pé nem ficar uma em cima da outra", () => {
    draw(report({ rotinas: Array.from({ length: 40 }, (_, i) => routine(i + 1)), periodo: { ...report().periodo, listas: "10/11/2026" } }), ["resumo", "rotinas"]);
    assert.equal(page, 2);
    const names = texts().filter((m) => /^Rotina \d+$/.test(m.text));
    assert.equal(names.length, 40);
    assert.deepEqual(names.map((m) => m.text), Array.from({ length: 40 }, (_, i) => `Rotina ${i + 1}`));
    for (const p of [1, 2]) {
      const list = names.filter((m) => m.page === p);
      list.slice(1).forEach((m, i) => near(m.base - list[i].base, 25, "a distância entre duas", 1));
    }
    assert.ok(names.filter((m) => m.page === 1).at(-1).base > BOTTOM - 45, "a primeira página vai até o fim");
    const top = marks.find((m) => m.page === 2 && m.text === "Relatório · CronologIA");
    assert.ok(top.outside && top.y >= LEFT && top.x === LEFT);
    assert.ok(names.find((m) => m.page === 2).y > top.base + 4);
    assert.ok(names.find((m) => m.page === 2).y < top.base + 40);
    const since = said("Desde 10/11/2026.");
    assert.ok(since.base > said("Rotinas e manutenções").base && since.base < names[0].y);
    tidy();
  });

  it("o título nunca fica sozinho no pé: com pouco espaço, vai para a outra página com a primeira linha", () => {
    for (const n of [18, 19, 20, 21, 22, 23]) {
      [marks.length, page] = [0, 1];
      draw(report({ rotinas: Array.from({ length: n }, (_, i) => routine(i + 1)), remedios: [{ nome: "Cálcio", quem: "Ana", dose: "1 comprimido", tomadas: 3, previstas: 4, porVir: 0, pct: 75, horarios: ["08:00", "20:00"] }] }), ["resumo", "rotinas", "remedios"]);
      const title = texts().filter((m) => m.text === "Remédios").at(-1);
      assert.equal(title.page, said("Cálcio").page, `${n} rotinas`);
      tidy();
    }
  });

  it("a linha: o nome e a conta na mesma altura, os detalhes embaixo; sem detalhe, a seguinte sobe", () => {
    const long = "Passar o aspirador em todos os quartos, no corredor, na sala e na varanda de trás da casa, e depois limpar os rodapés com um pano úmido";
    draw(report({ compromissos: [{ nome: long, calendario: "Casa", quando: "05/11 · 08:30", local: "Rua de exemplo, ".repeat(12), realizados: 1, total: 1, porVir: 0, pct: 100 }, { nome: "Aula", calendario: "", quando: "", local: "", realizados: 2, total: 2, porVir: 0, pct: 100 }, { nome: "Cinema", calendario: "Ana", quando: "", local: "", realizados: 0, total: 1, porVir: 1, pct: null }] }), ["eventos"]);
    const names = texts().filter((m) => m.size === 9.5 && m.bold && m.x === LEFT);
    assert.equal(names.length, 3, "o nome comprido fica em uma linha");
    const accounts = texts().filter((m) => m.size === 9 && m.align === "right");
    accounts.forEach((a, i) => {
      assert.equal(a.base, names[i].base);
      near(a.x + a.w, RIGHT);
      assert.ok(names[i].x + names[i].w < a.x - 8);
    });
    const details = texts().filter((m) => m.size === 8 && m.base > names[0].base);
    assert.ok(details[0].base > names[0].base && details[0].base < names[1].y);
    near(names[1].base - names[0].base, 25, "com detalhe", 1);
    near(names[2].base - names[1].base, 16, "sem detalhe", 1);
    tidy();
  });

  it("a conta fica verde a partir de 80%, e cinza sem conta; sem cartão nenhum, diz que estão todos escondidos", () => {
    const fills = [];
    const original = Pdf.prototype.text;
    Pdf.prototype.text = function (x, y, text, o = {}) {
      if (o.size === 9 && o.align === "right") fills.push(o.color);
      return original.call(this, x, y, text, o);
    };
    try {
      draw(report({ remedios: [80, 79, null].map((pct, i) => ({ nome: `R${i}`, quem: "", dose: "", tomadas: pct || 0, previstas: pct === null ? 0 : 100, porVir: 1, pct, horarios: [] })) }), ["remedios"]);
    } finally {
      Pdf.prototype.text = original;
    }
    assert.equal(fills.length, 3);
    assert.equal(fills[0], "#2E7D32");
    assert.notEqual(fills[1], fills[0]);
    assert.equal(fills[2], "#667085");
    const extra = (total, cartoes) => {
      marks.length = 0;
      draw(report({ resumo: { ...report().resumo, total } }), cartoes);
      return texts().filter((m) => !m.outside && m.base > 130 && m.size === 9.5).length;
    };
    assert.deepEqual([extra(40, ["pontos"]), extra(0, ["pontos"]), extra(40, ["resumo"])], [1, 0, 0]);
  });

  it("o que tem mais de uma linha nunca é cortado no pé, onde quer que comece", () => {
    const long = "Comece pela cozinha, que é onde mais coisas esperam, e depois siga para o quarto e para a garagem, que têm uma cada, antes que passem mais dias sem ninguém olhar para elas, no Agora. ".repeat(4);
    const bare = (i) => routine(i, { quem: "", comodos: [], porVir: 0 });
    for (let extra = 0; extra < 25; extra++) {
      [marks.length, page] = [0, 1];
      const sized = Array.from({ length: 14 }, (_, i) => ({ nome: `C ${i}`, calendario: i < extra % 14 ? "Casa" : "", quando: "", local: "", realizados: 1, total: 1, porVir: 0, pct: 100 }));
      draw(report({
        compromissos: [...sized, ...sized.slice(0, 6 + Math.floor(extra / 5))], demeritos: [{ nome: long, vezes: 3 }, { nome: long, vezes: 2 }, { nome: long, vezes: 1 }], rotinas: [bare(1)],
        atrasadas: { frase: long, sinal: "ruim", total: 1, comodos: [{ nome: "Sala", rotinas: 1, manutencoes: 0, total: 1 }] }, notas: [long, long, long],
      }), ["eventos", "demeritos", "atrasadas", "resumo", "rotinas"]);
      tidy();
      [marks.length, page] = [0, 1];
      draw(report({ compromissos: [...sized, ...sized.slice(0, 4 + Math.floor(extra / 5))], notas: [long, long, long, long, long, long] }), ["eventos", "resumo"]);
      tidy();
    }
  });

  it("tudo junto: todos os cartões, sem nada em cima de nada", () => {
    const meses = [{ rotulo: "out", pct: 80, dosesPct: 90 }, { rotulo: "nov", pct: 60, dosesPct: 70 }];
    for (let extra = 0; extra < 12; extra++) {
      [marks.length, page] = [0, 1];
      draw(report({
        rotinas: Array.from({ length: 3 + extra }, (_, i) => routine(i + 1)), demeritos: [{ nome: "Toalha", vezes: 2 }], pontos: [{ nome: "Ana", pontos: 10, cor: "azul" }], pontosFrase: { frase: "Só Ana fez pontos.", sinal: "neutro" },
        mensal: { frase: "Outubro foi melhor.", sinal: "ruim", meses }, doses: { frase: "Quase todas.", sinal: "bom", total: 9, dias: [{ dia: "2026-11-02", t: 1, a: 0, p: 1 }, { dia: "2026-11-03", t: 1, a: 0, p: 0 }] },
        quemFaz: { frase: "Ana fez tudo.", sinal: "neutro", pessoas: [{ nome: "Ana", rotinas: 6, manutencoes: 0, total: 6, pct: 100, cor: "azul" }], serie: [{ rotulo: "s1", valores: { Ana: 4 } }, { rotulo: "s2", valores: { Ana: 2 } }] },
        atrasadas: { frase: "Sala: 1 atrasada.", sinal: "ruim", total: 1, comodos: [{ nome: "Sala", rotinas: 1, manutencoes: 0, total: 1 }] },
        remedios: [{ nome: "Cálcio", quem: "Ana", dose: "", tomadas: 3, previstas: 4, porVir: 0, pct: 75, horarios: ["08:00"] }],
      }), ["rotinas", "quem", "doses", "mensal", "demeritos", "pontos", "atrasadas", "remedios", "resumo"]);
      tidy();
    }
  });
});
