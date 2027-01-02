// O desenho do Relatório em PDF (reports/report.js), ponto a ponto: o ícone do app, os cartões dos números e dos gráficos, o nome dos blocos, a linha
// entre as folhas e o que não cabe no fim da página. As contas do que se espera estão aqui, à parte do programa. Uma casa inventada (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { annotations, lineRuns, reportHtml, reportPdf, sectionMeta, wrapRuns } from "../rootfs/app/reports/report.js";
import { textWidth } from "../rootfs/app/shared/pdf.js";

const [WIDTH, HEIGHT, M] = [595.28, 841.89, 40]; // a folha A4 e a margem, em pontos
const RIGHT = WIDTH - M;
const FOOT = HEIGHT - 64; // daqui para baixo é o pé
const NOW = new Date(2026, 11, 20, 10, 30).getTime();
const ago = (n) => NOW - n * 86400000;
const COLOR = "#B99BFF"; // a cor do MemorIA
const LATE = "#d92d20"; // o vermelho do que está ruim
const MUTED = "#5b6573";

const rgb = (hex) => [1, 3, 5].map((i) => Number((parseInt(hex.slice(i, i + 2), 16) / 255).toFixed(3))).join(" ");
const near = (a, b, why, by = 0.05) => assert.ok(Math.abs(a - b) <= by, `${why}: ${a} e ${b}`);

/** Cada página em listas: os textos, as linhas, as formas (com os pontos), os ícones e as fotos; o alto da página é o zero. */
function read(buffer) {
  const streams = [...buffer.toString("latin1").matchAll(/\nstream\n([^]*?)\nendstream/g)].map((m) => m[1]).filter((s) => / Tf /.test(s));
  return streams.map((s) => {
    const page = { texts: [], lines: [], shapes: [], icons: [], photos: [] };
    for (const m of s.matchAll(/BT \/F(\d) ([\d.]+) Tf ([\d. ]+) rg (?:[\d.]+ Tc )?([\d.-]+) ([\d.-]+) Td \(((?:[^()\\]|\\.)*)\) Tj/g)) {
      const text = m[6].replace(/\\([0-7]{3})|\\(.)/g, (_, octal, c) => (octal ? String.fromCharCode(parseInt(octal, 8)) : c));
      const [size, bold] = [Number(m[2]), m[1] === "2"];
      page.texts.push({ text, size, bold, color: m[3], x: Number(m[4]), y: HEIGHT - Number(m[5]), w: textWidth(text, size, bold) });
    }
    for (const [, body] of s.matchAll(/(?:^|\n)q ([^\n]*) Q/g)) {
      const placed = /^([\d.]+) 0 0 (-?[\d.]+) ([\d.-]+) ([\d.-]+) cm/.exec(body);
      if (placed) {
        const [w, h, x, y] = placed.slice(1).map(Number);
        if (/ cm \/Jp/.test(body)) page.photos.push({ x, w, h, top: HEIGHT - y - h });
        else page.icons.push({ x, top: HEIGHT - y, size: w * 24, color: / cm ([\d.]+ [\d.]+ [\d.]+) RG/.exec(body)[1] });
        continue;
      }
      const points = [];
      for (const [, numbers, op] of body.matchAll(/((?:-?[\d.]+ )+)(m|l|c|re)\b/g)) {
        const v = numbers.trim().split(" ").map(Number);
        if (op === "re") points.push([v.at(-4), HEIGHT - v.at(-3)], [v.at(-4) + v.at(-2), HEIGHT - v.at(-3) - v.at(-1)]);
        else points.push([v.at(-2), HEIGHT - v.at(-1)]);
      }
      if (!points.length) continue;
      const [xs, ys] = [points.map((p) => p[0]), points.map((p) => p[1])];
      const [x, top] = [Math.min(...xs), Math.min(...ys)];
      const shape = { x, top, w: Math.max(...xs) - x, h: Math.max(...ys) - top, points };
      const [fill, stroke] = [/(?:^| )([\d.]+ [\d.]+ [\d.]+) rg/.exec(body), /(?:^| )([\d.]+ [\d.]+ [\d.]+) RG ([\d.]+) w/.exec(body)];
      Object.assign(shape, { fill: fill ? fill[1] : "", stroke: stroke ? stroke[1] : "", width: stroke ? Number(stroke[2]) : 0 });
      (points.length === 2 && / l S$/.test(body) ? page.lines : page.shapes).push(shape);
    }
    return page;
  });
}

const block = (id, name, order, extra = {}) => ({ id, name, color: "azul", periods: [], times: [], order, created: ago(200), updated: ago(200), ...extra });
const sheet = (id, b, text, when, extra = {}) => ({ id, block: b, text, times: [], created: when, updated: when, ...extra });
const house = (blocks, pages, more = {}) => ({ periods: { manha: "05:00", tarde: "12:00", noite: "18:00" }, app: {}, categories: [], blocks, pages, ...more });
const report = (data, opts = {}) => annotations(data, { now: NOW, ...opts });
const onlyBlocks = (blocks, pages) => read(reportPdf(report(house(blocks, pages), { ordem: ["blocos"] })));
const rows = (n, text) => Array.from({ length: n }, (_, i) => text(i + 1));
const SIMPLE = report(house([block("b1", "Diário", 0)], [sheet("p1", "b1", "Feira", ago(1))]));

/** As linhas em que um texto cabe, palavra por palavra (só texto sem palavra maior que a linha). */
function fitted(text, width, size, bold = false) {
  const out = [""];
  for (const word of text.split(" ")) {
    const next = out.at(-1) ? `${out.at(-1)} ${word}` : word;
    if (textWidth(next, size, bold) <= width) out[out.length - 1] = next;
    else out.push(word);
  }
  return out;
}

describe("o alto do PDF", () => {
  const page = read(reportPdf(SIMPLE))[0];

  it("o ícone do app: o caderno com o canto dobrado, as linhas, as argolas e o relógio, no lugar e do tamanho de cada um", () => {
    // o desenho tem 32 de lado e ocupa 52 pontos, a 18 do canto do cartão
    const u = 52 / 32;
    const at = (x, y) => [M + 18 + x * u, M + 18 + y * u];
    const notebook = page.shapes.find((s) => s.fill === rgb(COLOR) && s.w > 30 && s.w < 50);
    [[notebook.x, at(6, 3)[0]], [notebook.top, at(6, 3)[1]], [notebook.w, 23 * u], [notebook.h, 27 * u]].forEach(([a, b], i) => near(a, b, `o caderno (${i})`));
    const flat = notebook.points.map((p) => p[0]).filter((x) => x > notebook.x + 0.1 && x < notebook.x + notebook.w - 0.1);
    near(Math.min(...flat), notebook.x + 4 * u, "o canto redondo");
    const flap = page.shapes.find((s) => s.fill === rgb("#c9c9c9"));
    near(flap.x + flap.w, at(29, 0)[0], "a dobra");
    near(flap.top + flap.h, at(0, 30)[1], "a dobra embaixo");

    const written = page.lines.filter((l) => l.stroke === rgb("#1a1210"));
    assert.deepEqual(written.map((l) => l.w).map((w) => Math.round(w / u)), [11, 8, 4]);
    written.forEach((l, i) => {
      near(l.x, at(12, 0)[0], "a linha escrita");
      near(l.top, at(0, [10, 14.5, 19][i])[1], "a altura dela");
      near(l.width, 2.2 * u, "a grossura dela", 0.001);
    });
    const rings = page.lines.filter((l) => l.stroke === rgb("#141a22") && l.x < notebook.x);
    assert.equal(rings.length, 4);
    rings.forEach((l, i) => {
      near(l.x, at(3.2, 0)[0], "a argola");
      near(l.x + l.w, at(9, 0)[0], "o fim dela");
      near(l.top, at(0, 8 + 5 * i)[1], "a altura da argola");
      near(l.width, 2.1 * u, "a grossura da argola", 0.001);
    });

    const clock = page.shapes.find((s) => s.fill === rgb("#1a1210"));
    const [cx, cy] = at(21, 20);
    assert.equal(clock.points.length, 20);
    clock.points.forEach(([x, y], i) => {
      near(Math.hypot(x - cx, y - cy), 4.2 * u, "o raio do relógio");
      const [nx, ny] = clock.points[(i + 1) % 20];
      near(Math.hypot(nx - x, ny - y), 2 * 4.2 * u * Math.sin(Math.PI / 20), "a volta inteira, em partes iguais");
    });
    const hands = page.shapes.find((s) => s.stroke === rgb(COLOR) && s.points.length === 3);
    near(hands.width, 1.3 * u, "os ponteiros", 0.001);
    near(hands.x, cx, "o meio do relógio");
  });

  it("MemorIA sai numa palavra só, e o primeiro cartão vem logo abaixo do alto", () => {
    const [memor, ia, about] = ["Memor", "IA", "· anotações"].map((t) => page.texts.find((x) => x.text === t));
    near(ia.x, memor.x + memor.w, "o IA encostado no Memor", 0.02);
    assert.deepEqual([ia.y, about.y], [memor.y, memor.y]);
    near(about.x, ia.x + ia.w + 6, "o resto", 0.02);
    const numbers = page.shapes.filter((s) => Math.abs(s.h - 70) < 0.1);
    assert.equal(numbers.length, 3);
    for (const c of numbers) near(c.top, M + 88 + 14, "o cartão do número");
  });

  it("sem nenhum bloco, a frase fica embaixo do alto, na margem", () => {
    const [only] = read(reportPdf(report(house([], []))));
    const text = only.texts.find((t) => t.text === "O relatório aparece quando houver folhas escritas.");
    assert.deepEqual([text.x, text.size, text.color], [M, 11, rgb(MUTED)]);
    near(text.y, M + 88 + 14 + 10, "a altura da frase");
  });
});

describe("os cartões do PDF", () => {
  const LONG = "Duas pessoas escreveram em quase todos os blocos da casa nestas últimas semanas, e mais ainda no fim de semana da festa";
  /** O PDF com um cartão só, e tudo o que ficou dentro dele. */
  const drawn = (chart) => {
    const c = { id: "parados", titulo: "Um cartão", ic: "archive", sinal: "bom", sub: "", vazio: "", linhas: [], mais: 0, ...chart };
    const [page] = read(reportPdf({ ...SIMPLE, cartoes: [c], ordem: ["parados"] }));
    const box = page.shapes.find((s) => !s.fill && s.stroke === rgb("#e3e7ec") && s.top > 130);
    const inside = (list) => list.filter((s) => s !== box && s.x >= box.x && s.x < box.x + box.w && s.top >= box.top && s.top < box.top + box.h);
    const texts = page.texts.filter((t) => t.x >= box.x && t.x < box.x + box.w && t.y > box.top && t.y < FOOT).map((t) => ({ ...t, down: t.y - box.top }));
    return { box, texts, shapes: inside(page.shapes), icons: inside(page.icons) };
  };
  const room = (c) => c.box.top + c.box.h - Math.max(...c.texts.map((t) => t.y), ...c.shapes.map((s) => s.top + s.h));
  const line = (nome, valor, extra = {}) => ({ nome, valor, texto: `${valor} dias`, ...extra });

  it("o cartão tem o tamanho do que há nele: sobra uma beirada embaixo, nem apertada nem vazia", () => {
    const week = [0, 1, 2, 3, 4, 5, 6].map((n) => ({ dia: `2026-12-${13 + n}`, n }));
    const months = ["jul", "ago", "set", "out", "nov", "dez"].map((label, n) => ({ label, n }));
    const kinds = {
      "três linhas": { linhas: [line("Diário", 9), line("Viagem", 6), line("Festa", 3)] },
      "uma linha e mais alguns": { linhas: [line("Diário", 9)], mais: 4 },
      "vazio, numa linha": { vazio: "Nenhum item aberto." },
      "vazio, em duas": { vazio: LONG.slice(0, 80) },
      "o calendário": { tipo: "calendario", semanas: [week, week] },
      "as colunas": { tipo: "colunas", colunas: months },
    };
    for (const [name, chart] of Object.entries(kinds)) {
      for (const sub of ["", "Tudo em dia", LONG]) {
        const c = drawn({ ...chart, sub });
        const left = room(c);
        assert.ok(left >= 9.9 && left <= 16.6, `${name}, com «${sub.slice(0, 12)}»: sobram ${left}`);
      }
    }
  });

  it("o título com o ícone ao lado, a linha de baixo em até duas linhas, e o ruim em vermelho e em negrito", () => {
    for (const sinal of ["bom", "ruim"]) {
      const c = drawn({ sub: LONG, sinal, linhas: [line("Diário", 9)] });
      const title = c.texts.find((t) => t.text === "Um cartão");
      near(title.down, 20, "o título");
      const square = c.shapes.find((s) => Math.abs(s.w - 17) < 0.1);
      near(square.top - c.box.top, 7, "o quadrado do ícone");
      near(c.icons[0].top, square.top + 17 * 0.2, "o ícone no meio do quadrado");
      assert.ok(square.x + square.w < title.x);
      const bad = sinal === "ruim";
      const under = c.texts.filter((t) => t.size === 8.5);
      assert.deepEqual(under.map((t) => t.text), fitted(LONG, c.box.w - 24, 8.5, bad).slice(0, 2));
      assert.deepEqual(under.map((t) => [t.bold, t.color]), [[bad, rgb(bad ? LATE : MUTED)], [bad, rgb(bad ? LATE : MUTED)]]);
      near(under[0].down, 38, "a primeira linha de baixo");
      near(under[1].down, 49, "a segunda");
    }
  });

  it("o gráfico vazio diz por quê, em até duas linhas inteiras, uma embaixo da outra", () => {
    const c = drawn({ vazio: LONG });
    const text = c.texts.filter((t) => t.size === 9.5);
    assert.deepEqual(text.map((t) => t.text), fitted(LONG, c.box.w - 24, 9.5).slice(0, 2));
    near(text[0].down, 40, "a primeira");
    near(text[1].down, 52, "a segunda");
  });

  it("o nome comprido de uma linha para antes do número, e o que é dela cabe no resto", () => {
    const c = drawn({ linhas: [line("Diário", 9, { detalhe: "de Ana" }), line(LONG, 6), line("Viagem", 3, { detalhe: LONG })] });
    const width = c.box.w - 24 - textWidth("9 dias", 11, true) - 8;
    const names = c.texts.filter((t) => t.size === 10);
    assert.deepEqual(names.map((t) => t.text), ["Diário", fitted(LONG, width, 10)[0], "Viagem"]);
    const details = c.texts.filter((t) => t.size === 8);
    assert.deepEqual(details.map((t) => t.text), ["de Ana", fitted(LONG, width - textWidth("Viagem", 10) - 6, 8)[0]]);
    near(details[0].x, names[0].x + names[0].w + 6, "ao lado do nome");
    assert.deepEqual(names.map((t) => Math.round(t.down)), [40, 66, 92]);
  });

  it("quantos faltam fica embaixo da última barra", () => {
    const c = drawn({ linhas: [line("Diário", 9), line("Viagem", 6)], mais: 4 });
    const more = c.texts.find((t) => t.text === "e mais 4");
    near(more.y - Math.max(...c.shapes.map((s) => s.top + s.h)), 16, "a distância da barra");
  });

  it("depois dos gráficos, em número par ou ímpar, vem o bloco, logo abaixo deles", () => {
    for (const howMany of [1, 2, 3, 4]) {
      const ids = ["parados", "habito", "checklists", "ritmo"].slice(0, howMany);
      const cartoes = ids.map((id) => ({ id, titulo: `Cartão ${id}`, ic: "archive", sinal: "bom", sub: "", vazio: "", linhas: [line("Diário", 9)], mais: 0 }));
      const [page] = read(reportPdf({ ...SIMPLE, cartoes, ordem: [...ids, "blocos"] }));
      const cards = page.shapes.filter((s) => !s.fill && s.stroke === rgb("#e3e7ec") && s.top > 130);
      assert.equal(cards.length, howMany);
      const name = page.texts.find((t) => t.text === "Diário" && t.size === 14);
      near(name.y - Math.max(...cards.map((c) => c.top + c.h)), 12 + 6 + 14, `${howMany} gráficos`);
    }
  });

  it("o calendário começa embaixo do título", () => {
    const week = [0, 1, 2, 3, 4, 5, 6].map((n) => ({ dia: `2026-12-${13 + n}`, n }));
    const c = drawn({ tipo: "calendario", semanas: [week] });
    const cells = c.shapes.filter((s) => Math.abs(s.w - 9.5) < 0.1);
    assert.equal(cells.length, 7);
    near(cells[0].top - c.box.top, 34, "o primeiro quadrado");
  });

  it("o cartão do número: o ícone no canto, o que é ruim em vermelho, e a nota comprida para na beirada", () => {
    const numbers = [
      { ic: "archive", titulo: "Blocos parados", valor: "12", nota: LONG, ruim: true },
      { ic: "archive", titulo: "Itens", valor: "3", nota: "em dia" },
    ];
    const [page] = read(reportPdf({ ...SIMPLE, numeros: numbers, ordem: ["resumo"] }));
    const cards = page.shapes.filter((s) => !s.fill && Math.abs(s.h - 70) < 0.1);
    assert.equal(cards.length, 2);
    cards.forEach((card, i) => {
      near(card.w, (RIGHT - M - 10) / 2, "a largura");
      const square = page.shapes.find((s) => Math.abs(s.w - 17) < 0.1 && s.x > card.x && s.x < card.x + card.w);
      near(square.x - card.x, 10, "o ícone da beirada");
      near(square.top - card.top, 9, "o ícone do alto");
      const icon = page.icons.find((x) => x.x > square.x && x.x < square.x + 17);
      near(icon.size, 17 * 0.6, "o tamanho do ícone", 0.1);
      assert.equal(icon.color, rgb(i ? COLOR : LATE));
      const note = page.texts.find((t) => t.size === 8 && t.x > card.x && t.x < card.x + card.w);
      assert.equal(note.text, i ? "em dia" : fitted(LONG, card.w - 20, 8)[0]);
      assert.equal(page.texts.find((t) => t.text === numbers[i].valor).color, rgb(i ? "#141a22" : LATE));
    });
  });
});

describe("os blocos e as folhas no PDF", () => {
  const FULL = "Reforma da cozinha, do banheiro e da área de serviço da casa da praia, com o pedreiro e a arquiteta";
  const ruler = (page, top = 0) => page.lines.filter((l) => Math.abs(l.width - 1.5) < 0.01 && l.top > top);

  it("o nome do bloco, o que é dele e a linha da cor, de margem a margem, com a folha embaixo", () => {
    const busy = { owner: "Ana", periods: ["manha", "tarde", "noite"], times: ["06:15", "07:30", "08:45", "09:30", "10:45", "13:30", "15:45", "20:15", "21:30", "22:45"] };
    for (const [name, extra] of [["Curto", {}], [FULL, {}], [FULL, busy], ["Curto", busy], [`${FULL} e a vizinha de cima, que também vai trocar os canos`, busy]]) {
      const b = block("b1", name, 0, { color: "verde", ...extra });
      const [page] = onlyBlocks([b], [sheet("p1", "b1", "Azulejo", ago(1))]);
      const width = RIGHT - M - 26;
      const meta = sectionMeta(report(house([b], [sheet("p1", "b1", "Azulejo", ago(1))])).sections[0]);
      const title = page.texts.filter((t) => t.size === 14);
      const about = page.texts.filter((t) => t.size === 9 && t.y > 142 && t.y < FOOT);
      const together = textWidth(name, 14, true) + 16 + textWidth(meta, 9) <= width;
      const top = M + 88 + 14;
      assert.deepEqual(title.map((t) => t.text), fitted(name, width, 14, true), name);
      title.forEach((t, i) => near(t.y, top + 14 + 17 * i, "a linha do nome"));
      assert.deepEqual(about.map((t) => t.text), together ? [meta] : fitted(meta, width, 9), name);
      about.forEach((t, i) => near(t.y, together ? top + 14 : top + 10 + 17 * title.length + 11 * i, "a linha do que é dele"));
      const square = page.shapes.find((s) => Math.abs(s.w - 19) < 0.1);
      near(square.x, M, "o caderninho");
      near(square.top, top + 1, "o caderninho no alto");
      const [rule, ...others] = ruler(page, top);
      assert.equal(others.length, 0);
      near(rule.x, M, "a linha");
      near(rule.w, RIGHT - M, "a linha vai até a margem");
      near(rule.h, 0, "a linha é reta");
      near(rule.top, together ? top + 21 : top + 21 + 17 * (title.length - 1) + 2 + 11 * about.length, "a linha embaixo de tudo");
      near(page.texts.find((t) => t.text.startsWith("Folha 1")).y, rule.top + 19, "a folha embaixo da linha");
    }
  });

  it("o que é do bloco fica ao lado do nome só quando os dois cabem, com uma folga no meio", () => {
    let [beside, under] = [0, 0];
    for (let n = 30; n < 75; n++) {
      const name = "Plantas ".repeat(12).slice(0, n).trim();
      const [page] = onlyBlocks([block("b1", name, 0)], [sheet("p1", "b1", "Azulejo", ago(1))]);
      const title = page.texts.find((t) => t.size === 14);
      const meta = page.texts.find((t) => t.text === "1 folha" && t.size === 9);
      const fits = title.x + textWidth(name, 14, true) + 16 + meta.w <= RIGHT;
      assert.equal(meta.y === title.y, fits, `«${name}»`);
      if (fits) assert.ok(meta.x - title.x - title.w >= 15.9);
      fits ? beside++ : under++;
    }
    assert.ok(beside > 5 && under > 5, "os dois casos aparecem");
  });

  it("entre uma folha e outra há uma linha, de margem a margem, e depois da última nenhuma", () => {
    for (const n of [1, 2, 4]) {
      const [page] = onlyBlocks([block("b1", "Diário", 0)], rows(n, (i) => sheet(`p${i}`, "b1", `Título ${i}\num texto`, ago(9 - i))));
      const between = page.lines.filter((l) => l.width === 0.8 && l.top > 142 && l.top < FOOT - 1);
      assert.equal(between.length, n - 1);
      between.forEach((l, i) => {
        near(l.x, M, "a linha");
        near(l.w, RIGHT - M, "a linha até a margem");
        const [above, below] = [page.texts.filter((t) => t.text === "um texto")[i], page.texts.find((t) => t.text.startsWith(`Folha ${i + 2}`))];
        assert.ok(above.y + 4 < l.top && l.top < below.y - 8, "no meio das duas");
      });
    }
  });

  it("as linhas da folha têm a mesma distância; a maior ganha mais 3 em cima, e a linha vazia é um respiro", () => {
    const text = "Título\numa\nduas\n++grande++\ndepois\n\nnormal\n++++\noutra";
    const [page] = onlyBlocks([block("b1", "Diário", 0)], [sheet("p1", "b1", text, ago(1))]);
    const at = (t) => page.texts.find((x) => x.text === t).y;
    const title = at("Título");
    near(title - page.texts.find((t) => t.text.startsWith("Folha 1")).y, 15, "o título embaixo do dia");
    near(at("uma") - title, 15, "a primeira linha");
    near(at("duas") - at("uma"), 14, "a linha");
    near(at("grande") - at("duas"), 17, "a maior");
    near(at("depois") - at("grande"), 14, "a depois da maior");
    near(at("normal") - at("depois"), 22, "com uma linha vazia no meio");
    for (const t of ["Título", "uma", "duas", "grande", "depois", "normal"]) near(page.texts.find((x) => x.text === t).x, M, `«${t}» na margem`);
    const wide = onlyBlocks([block("b1", "Diário", 0)], [sheet("p1", "b1", "++Título grande++\numa", ago(1))])[0];
    const line = (t) => wide.texts.find((x) => x.text === t).y;
    near(line("Título grande") - wide.texts.find((t) => t.text.startsWith("Folha 1")).y, 18, "o título maior");
    near(line("uma") - line("Título grande"), 15, "a linha depois do título maior");
  });

  it("toda linha de um texto comprido começa na margem, com um espaço entre as palavras", () => {
    const text = rows(60, (i) => (i % 4 ? `palavra${i}` : `**forte${i}**`)).join(" ");
    const lines = wrapRuns(lineRuns(text), 300, 10.5);
    assert.ok(lines.length > 5);
    for (const ln of lines) {
      assert.equal(ln[0].x, 0);
      ln.forEach((r, i) => i && near(r.x - ln[i - 1].x - textWidth(ln[i - 1].text, 10.5, ln[i - 1].bold), textWidth(" ", 10.5, r.bold), "o espaço", 0.01));
    }
  });

  it("o negrito no meio de uma palavra não abre um espaço nela", () => {
    const [ln] = wrapRuns(lineRuns("o casa**mento** da Ana"), 300, 10.5);
    assert.deepEqual(ln.map((r) => r.text), ["o casa", "mento", "da Ana"]);
    near(ln[1].x, textWidth("o casa", 10.5), "encostado", 0.01);
    // «casamento» cabe justo: sem espaço nenhum no meio, não há por que mudar de linha
    const width = textWidth("casa", 10.5) + textWidth("mento", 10.5, true) + 1;
    assert.equal(wrapRuns(lineRuns("casa**mento**"), width, 10.5).length, 1);
  });

  it("as fotos ficam logo abaixo da linha de texto, e nunca entram no pé da página", () => {
    const foto = () => ({ w: 1000, h: 500, cores: 3, data: Buffer.from("foto") });
    const data = (lines) => report(house([block("b1", "Viagem", 0)], [sheet("p1", "b1", lines.join("\n"), ago(1))]), { ordem: ["blocos"] });
    const draw = (lines) => read(reportPdf(data(lines), { foto }));
    const [page] = draw(["Praia", "antes", "[Foto ab12cd3h]", "depois"]);
    const y = (t) => page.texts.find((x) => x.text === t).y;
    near(page.photos[0].top - y("antes"), 9, "embaixo do texto");
    near(page.photos[0].h, 230, "a altura");
    near(y("depois") - page.photos[0].top - 230, 17, "o texto embaixo da foto");
    let [together, next] = [0, 0];
    for (let texts = 22; texts <= 30; texts++) {
      for (let blank = 0; blank < 4; blank++) {
        const pages = draw(["Praia", "antes", ...rows(blank, () => ""), ...rows(texts, (i) => `linha ${i}`), "[Foto ab12cd3h]"]);
        const n = pages.findIndex((p) => p.photos.length);
        const [f] = pages[n].photos;
        assert.ok(f.top + f.h <= FOOT - 5.9, `${texts} linhas e ${blank} vazias: a foto acaba em ${f.top + f.h}`);
        if (n) {
          const last = Math.max(...pages[0].texts.filter((t) => /^linha \d+$/.test(t.text)).map((t) => t.y)) + 3;
          assert.ok(last + 230 + 12 > FOOT - 0.1, `${texts} linhas e ${blank} vazias: cabia na página de antes`);
          next++;
        } else together++;
      }
    }
    assert.ok(together && next, "os dois casos aparecem");
  });

  it("a folha que começa no fim da página leva o dia e o título inteiro para a outra, e só quando não cabem", () => {
    const title = "Anotações da reunião de pais e mestres da escola da Ana, com o que ficou combinado para a festa do fim do ano, quem leva o bolo, a hora de chegar e o dia de desmontar tudo depois";
    const size = fitted(title, RIGHT - M, 11.5, true).length;
    assert.ok(size >= 2);
    let [together, next] = [0, 0];
    for (let texts = 32; texts <= 42; texts++) {
      for (let blank = 0; blank < 4; blank++) {
        const first = ["Praia", "antes", ...rows(blank, () => ""), ...rows(texts, (i) => `linha ${i}`)].join("\n");
        const pages = onlyBlocks([block("b1", "Diário", 0)], [sheet("p1", "b1", first, ago(2)), sheet("p2", "b1", title, ago(1))]);
        const n = pages.findIndex((p) => p.texts.some((t) => t.text.startsWith("Folha 2")));
        const shown = pages[n].texts.filter((t) => t.size === 11.5 && title.includes(t.text));
        assert.equal(shown.length, size, `${texts} linhas e ${blank} vazias: o título todo junto`);
        assert.ok(shown.at(-1).y + 4 + 14 <= FOOT + 0.1, "sobra lugar para a primeira linha dela");
        if (n) {
          const last = Math.max(...pages[0].texts.filter((t) => /^linha \d+$/.test(t.text)).map((t) => t.y)) + 3;
          assert.ok(last + 16 + 16 + 15 * size + 14 > FOOT - 0.1, `${texts} linhas e ${blank} vazias: cabia na página de antes`);
          assert.ok(pages[n].texts.some((t) => t.text === "Diário (continuação)"));
          next++;
        } else together++;
      }
    }
    assert.ok(together && next, "os dois casos aparecem");
  });

  it("o nome comprido de um bloco, o que é dele e a linha da cor saem na mesma página, sem entrar no pé", () => {
    const name = `${FULL} e a vizinha de cima, que também vai trocar os canos`;
    const size = fitted(name, RIGHT - M - 26, 14, true).length;
    let [together, next] = [0, 0];
    for (let texts = 26; texts <= 42; texts++) {
      for (let blank = 0; blank < 4; blank++) {
        const first = ["Praia", "antes", ...rows(blank, () => ""), ...rows(texts, (i) => `linha ${i}`)].join("\n");
        const pages = onlyBlocks([block("b1", "Diário", 0), block("b2", name, 1)], [sheet("p1", "b1", first, ago(2)), sheet("p2", "b2", "Azulejo", ago(1))]);
        const begins = (t) => t.size === 14 && t.text === fitted(name, RIGHT - M - 26, 14, true)[0];
        const n = pages.findIndex((p) => p.texts.some(begins));
        const top = pages[n].texts.find(begins).y;
        assert.equal(pages[n].texts.filter((t) => t.size === 14 && t.y >= top).length, size, `${texts} linhas e ${blank} vazias`);
        const [rule] = ruler(pages[n], top);
        assert.ok(rule && rule.top < FOOT, `${texts} linhas e ${blank} vazias: a linha da cor`);
        n ? next++ : together++;
      }
    }
    assert.ok(together && next, "os dois casos aparecem");
  });
});

describe("o que entra no relatório", () => {
  it("as folhas na ordem em que nasceram, e as da mesma hora sempre na mesma ordem", () => {
    const pages = [sheet("pa", "b1", "terceira", ago(1)), sheet("pz", "b1", "primeira", ago(3)), sheet("pd", "b1", "segunda B", ago(2)), sheet("pc", "b1", "segunda A", ago(2))];
    const order = ["primeira", "segunda A", "segunda B", "terceira"];
    for (const list of [pages, [...pages].reverse()]) assert.deepEqual(report(house([block("b1", "Diário", 0)], list)).sections[0].pages.map((p) => p.title), order);
  });

  it("os arquivados vão para o fim da escolha do alto, e cada grupo na ordem dele", () => {
    const blocks = [block("v1", "Velho 1", 0, { archived: ago(5) }), block("n2", "Novo 2", 3), block("v2", "Velho 2", 1, { archived: ago(9) }), block("n1", "Novo 1", 2), block("v3", "Velho 3", 4, { archived: ago(1) })];
    for (const list of [blocks, [...blocks].reverse()]) assert.deepEqual(report(house(list, [])).blocks.map((b) => b.name), ["Novo 1", "Novo 2", "Velho 1", "Velho 2", "Velho 3"]);
  });

  it("uma cor que não existe mais na paleta não deixa a categoria nem a barra sem cor", () => {
    const categories = [{ id: "c1", name: "Casa", color: "verde", order: 0 }, { id: "c2", name: "Festa", color: "cor-antiga", order: 1 }, { id: "c3", name: "Roupa", color: "grafite", order: 2 }];
    const rep = report(house([1, 2, 3].map((n) => block(`b${n}`, `Bloco ${n}`, n, { category: `c${n}` })), [], { categories }));
    const [green, old, gray] = rep.sections.map((s) => s.categoryColor);
    assert.match(green, /^#[0-9a-f]{6}$/i);
    assert.equal(old, gray, "a que não existe fica grafite");
    assert.notEqual(green, gray);
  });

  const bars = (html) => [...html.matchAll(/<span class="bar"><i style="width:(\d+)%;background:([^"]+)"/g)].map((m) => [Number(m[1]), m[2]]);
  it("na página, a barra de zero não aparece, e a cor dela é a do bloco", () => {
    const linhas = [["azul", 8], ["verde", 4], ["cor-antiga", 0]].map(([cor, valor]) => ({ nome: cor, cor, valor, texto: `${valor}` }));
    const colors = (names) => report(house(names.map((color, i) => block(`b${i}`, "x", i, { color })), [])).sections.map((s) => s.color);
    const [blue, green, old] = colors(["azul", "verde", "cor-antiga"]);
    const rep = { ...SIMPLE, cartoes: [{ id: "parados", titulo: "Um cartão", ic: "archive", sinal: "bom", sub: "", linhas, mais: 0 }], ordem: ["parados"] };
    assert.deepEqual(bars(reportHtml(rep)), [[100, blue], [50, green], [0, old]]);
  });

  it("dentro do app, as letras coloridas são as do tema, e a escolha do alto é a de quem abriu", () => {
    const categories = [{ id: "c1", name: "Casa", color: "verde", order: 0 }];
    const data = house([block("b1", "Diário", 0, { category: "c1" })], [sheet("p1", "b1", "Feira", ago(1))], { categories });
    const read = (opts, look = {}) => {
      const html = reportHtml(report(data, opts), { parte: true, ...look });
      return { choices: JSON.parse(/data-escolhas="([^"]*)"/.exec(html)[1].replaceAll("&quot;", '"')), ink: [...html.matchAll(/\.fc-(\w+)\{color:(#[0-9a-f]+)\}/gi)].map((m) => m[2]) };
    };
    const chosen = ({ choices: c }) => [c.categoria, c.bloco];
    assert.deepEqual(chosen(read({})), ["", ""]);
    assert.deepEqual(chosen(read({ categoria: "c1", bloco: "b1" })), ["c1", "b1"]);
    const light = (hex) => [1, 3, 5].reduce((n, i) => n + parseInt(hex.slice(i, i + 2), 16), 0);
    const [day, night] = [read({}, { tema: "claro" }).ink, read({}, { tema: "escuro" }).ink];
    assert.ok(day.length > 3 && day.length === night.length);
    day.forEach((c, i) => assert.ok(light(c) < light(night[i]), `${c} no claro, ${night[i]} no escuro`));
  });
});
