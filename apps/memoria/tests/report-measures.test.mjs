// O Relatório em PDF (reports/report.js) medido no próprio arquivo: nada passa das margens nem cai em cima de outra coisa, cada gráfico fica dentro do
// cartão dele, a barra tem o tamanho do número, e a folha comprida continua na outra página sem perder uma linha. Uma casa inventada (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { annotations, countText, emojisOf, inkOf, lineRuns, mixWhite, pdfName, reportHtml, reportPdf, sheetParts, wrapRuns } from "../rootfs/app/reports/report.js";
import { textWidth } from "../rootfs/app/shared/pdf.js";

const [WIDTH, HEIGHT, M] = [595.28, 841.89, 40]; // a folha A4 e a margem, em pontos
const FOOT = HEIGHT - 64; // daqui para baixo é o pé
const NOW = new Date(2026, 11, 20, 10, 30).getTime();
const DAY = 86400000;
const ago = (n) => NOW - n * DAY;

/** O que há em cada página: os textos, as formas (o retângulo em volta de cada uma) e as fotos, com o alto da página em zero. */
function read(buffer) {
  return [...buffer.toString("latin1").matchAll(/\nstream\n([^]*?)\nendstream/g)].map((m) => m[1]).filter((s) => / Tf /.test(s)).map((s) => {
    const texts = [...s.matchAll(/BT \/F(\d) ([\d.]+) Tf ([\d. ]+) rg (?:[\d.]+ Tc )?([\d.-]+) ([\d.-]+) Td \(((?:[^()\\]|\\.)*)\) Tj/g)].map((m) => {
      const text = m[6].replace(/\\([0-7]{3})|\\(.)/g, (_, octal, c) => (octal ? String.fromCharCode(parseInt(octal, 8)) : c));
      const [size, bold] = [Number(m[2]), m[1] === "2"];
      return { text, size, bold, color: m[3], x: Number(m[4]), y: HEIGHT - Number(m[5]), w: textWidth(text, size, bold) };
    });
    const shapes = [];
    const photos = [];
    for (const [, body] of s.matchAll(/(?:^|\n)q ([^\n]*) Q/g)) {
      const picture = /^([\d.]+) 0 0 ([\d.]+) ([\d.-]+) ([\d.-]+) cm \/Jp/.exec(body);
      if (picture) {
        const [w, h, x, y] = picture.slice(1).map(Number);
        photos.push({ x, w, h, top: HEIGHT - y - h });
      }
      if (/ cm /.test(body)) continue; // um ícone
      const points = [];
      for (const [, numbers, op] of body.matchAll(/((?:-?[\d.]+ )+)(m|l|c|re)\b/g)) {
        const v = numbers.trim().split(" ").map(Number);
        if (op === "re") points.push([v.at(-4), v.at(-3)], [v.at(-4) + v.at(-2), v.at(-3) + v.at(-1)]);
        else if (op === "c") points.push(v.slice(-2));
        else points.push(v.slice(-2));
      }
      if (!points.length) continue;
      const [xs, ys] = [points.map((p) => p[0]), points.map((p) => p[1])];
      const [x, bottom] = [Math.min(...xs), Math.min(...ys)];
      const fill = /^ *([\d.]+ [\d.]+ [\d.]+) rg/.exec(body);
      shapes.push({ x, w: Math.max(...xs) - x, h: Math.max(...ys) - bottom, top: HEIGHT - Math.max(...ys), fill: fill ? fill[1] : "" });
    }
    return { texts, shapes, photos };
  });
}
const rgb = (hex) => [1, 3, 5].map((i) => Number((parseInt(hex.slice(i, i + 2), 16) / 255).toFixed(3))).join(" ");
const body = (page) => page.texts.filter((t) => t.y < FOOT + 1);
const near = (a, b, why, by = 0.6) => assert.ok(Math.abs(a - b) <= by, `${why}: ${a} e ${b}`);

/** Nada passa das margens, e nenhum texto cai em cima de outro. */
function tidy(pages) {
  pages.forEach((page, n) => {
    const texts = body(page);
    for (const t of texts) assert.ok(t.x >= M - 0.6 && t.x + t.w <= WIDTH - M + 0.6 && t.y > M, `página ${n + 1}: «${t.text}» em ${t.x}, ${t.y}`);
    for (const p of page.photos) assert.ok(p.x >= M - 0.6 && p.x + p.w <= WIDTH - M + 0.6 && p.top + p.h <= FOOT + 0.6, `página ${n + 1}: uma foto em ${JSON.stringify(p)}`);
    texts.forEach((a, i) => {
      for (const b of texts.slice(i + 1)) {
        const apart = a.x + a.w <= b.x + 0.6 || b.x + b.w <= a.x + 0.6 || Math.abs(a.y - b.y) >= Math.min(a.size, b.size) * 0.75;
        assert.ok(apart, `página ${n + 1}: «${a.text}» em cima de «${b.text}»`);
      }
    });
  });
}

const block = (id, name, order, extra = {}) => ({ id, name, color: "azul", periods: [], times: [], order, created: ago(200), updated: ago(200), ...extra });
const sheet = (id, b, text, when, extra = {}) => ({ id, block: b, text, times: [], created: when, updated: when, ...extra });
const house = (blocks, pages, app = {}) => ({ periods: { manha: "05:00", tarde: "12:00", noite: "18:00" }, app, categories: [], blocks, pages });
const report = (data, opts = {}) => annotations(data, { now: NOW, ...opts });

/** Uma casa com todos os gráficos: 11 blocos parados, itens velhos, seis meses de folhas e duas pessoas. */
function full() {
  const idle = Array.from({ length: 11 }, (_, i) => block(`parado${i}`, `Caderno número ${i + 1} da casa da praia`, i + 1));
  const pages = idle.map((b, i) => sheet(`v${i}`, b.id, `☐ Item velho ${i + 1} que ninguém marcou`, ago(35 + i * 9)));
  for (const [n, howMany] of [[0, 1], [1, 3], [3, 5], [8, 2], [16, 1]]) for (let k = 0; k < howMany; k++) pages.push(sheet(`n${n}x${k}`, "diario", `Dia ${n}, folha ${k}`, ago(n)));
  const hist = { desde: "2026-09-01", edicoes: [["2026-12-18", "diario", "Ana", 6], ["2026-12-10", "diario", "Beto", 3], ["2026-11-10", "diario", "Beto", 9]], marcas: [], checks: {} };
  return report(house([block("diario", "Diário", 0), ...idle], pages), { hist });
}

describe("os gráficos no PDF", () => {
  const rep = full();
  const pages = read(reportPdf(rep));
  const all = pages.flatMap((p, n) => p.texts.map((t) => ({ ...t, n })));
  /** O cartão de um título: {n (a página), x, top, w, h, texts, shapes}. */
  const card = (title) => {
    const t = all.find((x) => x.text === title);
    const box = pages[t.n].shapes.filter((s) => !s.fill && s.h > 40 && t.x >= s.x && t.x + t.w <= s.x + s.w && t.y > s.top && t.y < s.top + s.h)[0];
    assert.ok(box, `o cartão de ${title}`);
    const has = (s) => s.x >= box.x - 0.1 && s.x < box.x + box.w && s.top >= box.top && s.top < box.top + box.h;
    return { ...box, n: t.n, texts: pages[t.n].texts.filter((x) => x.x >= box.x && x.x < box.x + box.w && x.y > box.top && x.y < box.top + box.h), shapes: pages[t.n].shapes.filter((s) => s.fill && has(s)) };
  };

  it("nada passa das margens nem cai em cima de outra coisa", () => tidy(pages));

  it("os números ficam lado a lado, do mesmo tamanho, na largura toda, e cada um no seu cartão", () => {
    const cards = rep.numeros.map((n) => card(n.titulo));
    for (const [i, c] of cards.entries()) {
      near(c.w, (WIDTH - 2 * M - 20) / 3, "a largura");
      near(c.x, M + i * (c.w + 10), "o lugar");
      assert.equal(c.top, cards[0].top);
      assert.deepEqual(c.texts.map((t) => t.text), [rep.numeros[i].titulo, rep.numeros[i].valor, rep.numeros[i].nota]);
    }
  });

  it("os cartões vão de dois em dois, com a mesma altura, e tudo de cada um está dentro dele", () => {
    const cards = rep.cartoes.map((c) => ({ ...card(c.titulo), c }));
    for (let i = 0; i < cards.length; i += 2) {
      const [a, b] = cards.slice(i, i + 2);
      near(a.x, M, "a esquerda");
      near(a.w, (WIDTH - 2 * M - 12) / 2, "a largura");
      if (!b) continue;
      assert.deepEqual([b.n, b.top, b.h], [a.n, a.top, a.h]);
      near(b.x + b.w, WIDTH - M, "a direita");
    }
    for (const c of cards) {
      for (const t of c.texts) assert.ok(t.x + t.w <= c.x + c.w - 11.4, `${c.c.titulo}: «${t.text}» passa do cartão`);
      for (const s of c.shapes) assert.ok(s.x >= c.x + 11.4 && s.x + s.w <= c.x + c.w - 11.4 && s.top + s.h <= c.top + c.h - 3, `${c.c.titulo}: ${JSON.stringify(s)}`);
      assert.ok(Math.max(...c.texts.map((t) => t.y)) <= c.top + c.h - 2, `${c.c.titulo}: o último texto`);
    }
  });

  it("cada linha tem a barra do tamanho do número dela, e a linha de baixo diz quantos faltam", () => {
    for (const id of ["parados", "checklists", "pessoas"]) {
      const data = rep.cartoes.find((c) => c.id === id);
      const c = card(data.titulo);
      const bars = c.shapes.filter((s) => Math.abs(s.h - 4) < 0.1);
      const track = c.w - 24;
      const max = Math.max(...data.linhas.map((l) => l.valor));
      assert.equal(bars.length, data.linhas.length * 2, data.titulo);
      data.linhas.forEach((l, i) => {
        const [back, front] = bars.slice(i * 2, i * 2 + 2);
        near(back.w, track, `${l.nome}: o fundo`);
        near(front.w, (track * Math.round((l.valor / max) * 100)) / 100, `${l.nome}: a barra`, 0.1);
        assert.deepEqual([front.x, front.top], [back.x, back.top]);
        const value = c.texts.find((t) => t.text === l.texto && t.size === 11 && t.y < back.top && t.y > back.top - 20);
        near(value.x + value.w, c.x + c.w - 12, `${l.nome}: o número à direita`);
      });
      assert.equal(c.texts.some((t) => t.text === `e mais ${data.mais}`), !!data.mais, data.titulo);
    }
    assert.ok(rep.cartoes.find((c) => c.id === "parados").mais > 0, "a casa tem mais de 8 parados");
  });

  it("o calendário tem um quadrado por dia, de domingo em cima, sem um em cima do outro, e a cor é a de quantas folhas", () => {
    const data = rep.cartoes.find((c) => c.id === "habito");
    const c = card(data.titulo);
    const cells = c.shapes.filter((s) => Math.abs(s.w - 9.5) < 0.1 && Math.abs(s.h - 9.5) < 0.1);
    const days = data.semanas.flatMap((col, w) => col.map((d, k) => d && { ...d, w, k })).filter(Boolean);
    assert.equal(cells.length, days.length);
    const tones = [mixWhite("#141a22", 0.08), mixWhite("#B99BFF", 0.3), mixWhite("#B99BFF", 0.55), mixWhite("#B99BFF", 0.8), "#B99BFF"].map(rgb);
    days.forEach((d, i) => {
      near(cells[i].x, cells[0].x + d.w * 11.5, "a semana");
      near(cells[i].top, cells[0].top + d.k * 11.5, "o dia da semana");
      assert.equal(cells[i].fill, tones[[0, 1, 2, 3, 3][d.n] ?? 4], `${d.dia}: ${d.n}`);
    });
    assert.equal(new Set(cells.map((s) => s.fill)).size, 5, "os cinco tons aparecem");
  });

  it("as colunas do ritmo: uma por mês, a mais alta cheia, as outras na proporção, todas de pé na mesma linha", () => {
    const data = rep.cartoes.find((c) => c.id === "ritmo");
    const c = card(data.titulo);
    const tracks = c.shapes.filter((s) => Math.abs(s.w - 18) < 0.1 && Math.abs(s.h - 56) < 0.1 && s.fill === rgb(mixWhite("#141a22", 0.08)));
    const bars = c.shapes.filter((s) => Math.abs(s.w - 18) < 0.1 && s.fill === rgb("#B99BFF"));
    const max = Math.max(...data.colunas.map((m) => m.n));
    assert.equal(tracks.length, 6);
    assert.equal(bars.length, data.colunas.filter((m) => m.n).length);
    let k = 0;
    data.colunas.forEach((m, i) => {
      const center = c.x + 12 + ((c.w - 24) / 6) * (i + 0.5);
      near(tracks[i].x + 9, center, m.label);
      const label = c.texts.find((t) => t.text === m.label);
      near(label.x + label.w / 2, center, `o nome de ${m.label}`);
      assert.ok(label.y > tracks[i].top + 56, "o nome embaixo da coluna");
      if (!m.n) return;
      const bar = bars[k++];
      near(bar.h, Math.max(4, (56 * m.n) / max), `a altura de ${m.label}`, 0.1);
      near(bar.top + bar.h, tracks[i].top + 56, "o pé da coluna", 0.1);
      const number = c.texts.find((t) => t.text === String(m.n) && Math.abs(t.x + t.w / 2 - center) < 1);
      assert.ok(number.y < tracks[i].top, `o número de ${m.label} em cima da coluna`);
    });
  });
});

describe("as folhas no PDF", () => {
  const rows = (n, text = (i) => `linha ${i} da lista`) => Array.from({ length: n }, (_, i) => text(i + 1));

  it("uma folha comprida continua nas outras páginas, com o nome do bloco no alto, sem perder nem repetir uma linha", () => {
    for (const shift of [0, 1, 2, 3, 4, 5]) {
      const text = ["Lista grande", ...rows(shift, () => ""), ...rows(130)].join("\n");
      const pages = read(reportPdf(report(house([block("b1", "Mercado", 0)], [sheet("p1", "b1", `x\n${"\n".repeat(shift)}`, ago(2)), sheet("p2", "b1", text, ago(1))]), { ordem: ["blocos"] })));
      tidy(pages);
      assert.ok(pages.length >= 3);
      assert.deepEqual(pages.flatMap((p) => body(p).map((t) => t.text)).filter((t) => /^linha \d+ da lista$/.test(t)), rows(130));
      for (const p of pages.slice(1)) assert.ok(p.texts.some((t) => t.text === "Mercado (continuação)"), "o alto da página");
      for (const p of pages.slice(0, -1)) assert.ok(Math.max(...body(p).map((t) => t.y)) > FOOT - 40, "a página vai até o fim");
    }
  });

  it("um parágrafo só, que é o título, também passa de página inteiro", () => {
    const words = Array.from({ length: 1500 }, (_, i) => `palavra${i}`);
    const pages = read(reportPdf(report(house([block("b1", "Diário", 0)], [sheet("p1", "b1", words.join(" "), ago(1))]), { ordem: ["blocos"] })));
    tidy(pages);
    assert.deepEqual(pages.flatMap((p) => body(p).map((t) => t.text)).join(" ").match(/palavra\d+/g), words);
  });

  it("muitos blocos: cada um começa inteiro, com o nome, a linha e a primeira folha na mesma página", () => {
    for (let n = 14; n <= 22; n++) {
      const blocks = Array.from({ length: n }, (_, i) => block(`b${i}`, `Bloco ${i + 1}`, i));
      const pages = read(reportPdf(report(house(blocks, blocks.filter((_, i) => i % 3).map((b, i) => sheet(`p${i}`, b.id, `Título de ${b.name}`, ago(i + 1)))), { ordem: ["blocos"] })));
      tidy(pages);
      const where = (text) => pages.findIndex((p) => p.texts.some((t) => t.text === text));
      blocks.forEach((b, i) => assert.equal(where(b.name), i % 3 ? where(`Título de ${b.name}`) : where(b.name), b.name));
      const empty = pages.flatMap((p) => p.texts.filter((t) => t.text === "Nenhuma folha escrita neste bloco.")).length;
      assert.equal(empty, blocks.filter((_, i) => i % 3 === 0).length);
    }
  });

  it("o nome comprido de um bloco vai inteiro, em linhas, com o que é dele embaixo", () => {
    const name = "Reforma da cozinha, do banheiro e da área de serviço da casa da praia, com o pedreiro e a arquiteta";
    const pages = read(reportPdf(report(house([block("b1", name, 0, { owner: "Ana", periods: ["manha", "tarde"], times: ["09:30", "20:15"] }), block("b2", "Curto", 1, { owner: "Ana" })], [sheet("p1", "b1", "Azulejo", ago(1))]), { ordem: ["blocos"] })));
    tidy(pages);
    const texts = body(pages[0]);
    const rowsOf = texts.filter((t) => t.size === 14);
    assert.equal(rowsOf.slice(0, -1).map((t) => t.text).join(" "), name);
    assert.ok(rowsOf.length > 2);
    const meta = texts.filter((t) => t.size === 9 && t.y > rowsOf[0].y);
    assert.match(meta.map((t) => t.text).join(" "), /^de Ana · 1 folha · abre de manhã \(05:00\), à tarde \(12:00\), às 09:30 e às 20:15/);
    assert.ok(meta[0].y > rowsOf.at(-2).y && meta[0].y < texts.find((t) => t.text === "Azulejo").y);
    const short = rowsOf.at(-1);
    const beside = texts.find((t) => t.text === "de Ana · 0 folhas");
    assert.equal(beside.y, short.y, "o curto fica com o que é dele ao lado");
    near(beside.x + beside.w, WIDTH - M, "à direita");
  });

  it("as fotos de uma linha vão até três lado a lado, da mesma altura, sem passar da margem nem perder a forma", () => {
    const ids = ["ab12cd3h", "ef45gh6v", "ij78kl9q", "mn01op2h"];
    const shapes = { h: { w: 1600, h: 900 }, v: { w: 900, h: 1600 }, q: { w: 1000, h: 1000 } };
    const photo = (id) => ({ ...shapes[id.at(-1)], cores: 3, data: Buffer.from("foto") });
    for (const [list, lines] of [[ids, [3, 1]], [ids.slice(0, 2), [2]], [ids.slice(1, 2), [1]], [[ids[0], ids[3], ids[0]], [3]]]) {
      for (const before of [0, 30, 34, 38, 42]) {
        const text = ["Praia", ...rows(before), list.map((id) => `[Foto ${id}]`).join(" "), "depois das fotos"].join("\n");
        const pages = read(reportPdf(report(house([block("b1", "Viagem", 0)], [sheet("p1", "b1", text, ago(1))]), { ordem: ["blocos"] }), { foto: photo }));
        tidy(pages);
        const got = pages.flatMap((p, n) => p.photos.map((f) => ({ ...f, n })));
        assert.equal(got.length, list.length);
        let k = 0;
        for (const howMany of lines) {
          const line = got.slice(k, k + howMany);
          line.forEach((f, i) => {
            const { w, h } = shapes[list[k + i].at(-1)];
            near(f.w / f.h, w / h, "a forma", 0.02);
            assert.deepEqual([f.n, f.top, f.h], [line[0].n, line[0].top, line[0].h]);
            if (i) near(f.x, line[i - 1].x + line[i - 1].w + 8, "o espaço entre elas");
            else near(f.x, M, "a primeira");
          });
          const wide = line.reduce((n, f) => n + f.w, 0) + 8 * (howMany - 1);
          assert.ok(line[0].h <= 230.1 && (Math.abs(line[0].h - 230) < 0.1 || Math.abs(wide - (WIDTH - 2 * M)) < 0.6), "a maior altura que cabe");
          k += howMany;
        }
        const last = got.at(-1);
        const next = body(pages.at(-1)).find((t) => t.text === "depois das fotos");
        if (last.n === pages.length - 1) assert.ok(next.y - 8 > last.top + last.h, "o texto de baixo não sobe na foto");
      }
    }
  });

  it("os números e os cartões que não cabem no resto da página vão para a outra", () => {
    for (let n = 26; n <= 46; n += 2) {
      const data = house([block("b1", "Diário", 0)], [sheet("p1", "b1", ["Lista", ...rows(n)].join("\n"), ago(1))]);
      const pages = read(reportPdf(report(data, { ordem: ["blocos", "resumo", "parados", "habito", "checklists"] })));
      tidy(pages);
      for (const p of pages) for (const s of p.shapes) if (!s.fill && s.h > 40 && s.w < WIDTH - 2 * M - 1) assert.ok(s.top + s.h <= FOOT + 0.6, `${n} linhas: um cartão passa do pé`);
    }
  });
});

describe("uma linha da folha no PDF", () => {
  const SIZE = 10.5;
  const wraps = (text, width) => wrapRuns(lineRuns(text), width, SIZE);
  const end = (line) => Math.max(...line.map((r) => r.x + textWidth(r.text, r.size, r.bold)));

  it("quebra só entre palavras, nunca passa da largura, e a que cabe certinho fica", () => {
    const text = "Comprar **farinha de trigo** para o ++bolo da Ana++ e {azul:leite} para o café do Beto";
    const plain = "Comprar farinha de trigo para o bolo da Ana e leite para o café do Beto";
    for (const width of [60, 90, 133, 200, 400]) {
      const lines = wraps(text, width);
      for (const l of lines) {
        assert.ok(end(l) <= width + 0.01, `${width}: ${end(l)}`);
        l.forEach((r, i) => i && assert.ok(r.x >= l[i - 1].x + textWidth(l[i - 1].text, l[i - 1].size, l[i - 1].bold) - 0.01, "um pedaço em cima do outro"));
      }
      assert.equal(lines.map((l) => l.map((r) => r.text.trim()).join(" ").replace(/\s+/g, " ")).join(" "), plain, String(width));
    }
    const exact = textWidth("Leite e café", SIZE, false);
    assert.deepEqual([wraps("Leite e café", exact).length, wraps("Leite e café", exact - 0.1).length], [1, 2]);
  });

  it("o pedaço em negrito começa depois do espaço, e o grudado numa palavra fica grudado", () => {
    const [[a, b, c]] = wraps("Leite **sem** lactose", 400);
    near(b.x, textWidth("Leite ", SIZE, false), "depois do espaço", 1);
    assert.ok(c.x > b.x + textWidth("sem", SIZE, true) + 1);
    assert.equal(a.text, "Leite");
    const [[d, e]] = wraps("re**comprar**", 400);
    near(e.x, textWidth("re", SIZE, false), "grudado", 0.01);
    assert.deepEqual([d.text, e.text, e.bold], ["re", "comprar", true]);
  });

  it("uma palavra maior que a linha é cortada em pedaços que cabem, sem perder uma letra", () => {
    const long = "x".repeat(300);
    const lines = wraps(`antes ${long} depois`, 120);
    for (const l of lines) assert.ok(end(l) <= 120.01);
    assert.equal(lines.flat().map((r) => r.text).join("").replace(/\s/g, ""), `antes${long}depois`);
  });
});

describe("o que entra no relatório", () => {
  const cat = (id, name, order) => ({ id, name, color: "azul", order });

  it("as categorias, os blocos e as folhas vão na ordem da casa, com os arquivados no fim; no empate, pelo nome ou pela idade", () => {
    const data = house([block("b1", "Viagem", 3), block("b2", "Festa", 1, { created: ago(10) }), block("b3", "Mercado", 1, { created: ago(20) }), block("b4", "Antigo", 0, { archived: ago(1) })], [sheet("p3", "b1", "Três", ago(1)), sheet("p1", "b1", "Um", ago(9)), sheet("p2", "b1", "Dois", ago(5))]);
    data.categories = [cat("c1", "Trabalho", 2), cat("c2", "Estudos", 1), cat("c3", "Casa", 1)];
    const rep = report(data);
    assert.deepEqual(rep.categories.map((c) => c.name), ["Casa", "Estudos", "Trabalho"]);
    assert.deepEqual(rep.blocks.map((b) => b.name), ["Mercado", "Festa", "Viagem", "Antigo"]);
    assert.deepEqual(rep.sections.map((s) => s.name), ["Mercado", "Festa", "Viagem"]);
    assert.deepEqual(rep.sections[2].pages.map((p) => [p.n, p.title]), [[1, "Um"], [2, "Dois"], [3, "Três"]]);
    assert.equal(countText(rep), "3 blocos · 3 folhas");
  });

  it("os blocos de uma categoria, os sem nenhuma, e uma categoria que não existe", () => {
    const data = house([block("b1", "Viagem", 0, { category: "c1" }), block("b2", "Festa", 1)], []);
    data.categories = [cat("c1", "Casa", 0)];
    const names = (categoria) => report(data, { categoria }).sections.map((s) => s.name);
    assert.deepEqual([names("c1"), names("sem"), names(""), names("outra")], [["Viagem"], ["Festa"], ["Viagem", "Festa"], ["Viagem", "Festa"]]);
    const all = { ...data, blocks: [data.blocks[0]] };
    assert.equal(report(all, { categoria: "sem" }).cat, "", "nenhum bloco sem categoria");
    assert.equal(report({ ...data, categories: [] }, { categoria: "sem" }).cat, "", "nenhuma categoria na casa");
    assert.deepEqual([report(data).hasNone, report(all).hasNone], [true, false]);
  });

  it("o título de uma folha é a primeira linha com texto; as linhas vazias das pontas saem, e as do meio ficam", () => {
    assert.deepEqual(sheetParts("\n\nFeira\n\n\nBanana\n\nMaçã\n\n"), { title: "Feira", body: ["Banana", "", "Maçã"] });
    assert.deepEqual(sheetParts("Feira"), { title: "Feira", body: [] });
    assert.deepEqual(sheetParts("\n [Foto ab12cd3h]\nFeira [Foto ef45gh6v]\nBanana"), { title: "Feira", body: [" [Foto ab12cd3h]", "[Foto ef45gh6v]", "Banana"] });
    assert.deepEqual([sheetParts("[Foto ab12cd3h]").title, sheetParts(" \n").title], ["Foto", ""]);
  });

  it("os emojis do relatório são os dos nomes e das folhas, cada um uma vez, até 300", () => {
    const many = Array.from({ length: 310 }, (_, i) => String.fromCodePoint(0x1f300 + i)).filter((c) => /\p{Extended_Pictographic}/u.test(c));
    assert.deepEqual(emojisOf(report(house([block("b1", "Festa 🎂", 0)], [sheet("p1", "b1", "Bolo 🎂\nvela 🕯", ago(1))]))), ["🎂", "🕯"]);
    const got = emojisOf(report(house([block("b1", "Festa", 0)], [sheet("p1", "b1", `Bolo\n${many.join(" ")}\n${many.map((c) => `${c}\u{1F3FD}`).join(" ")}`, ago(1))])));
    assert.equal(got.length, 300);
  });

  it("o nome do arquivo diz o bloco ou a categoria e o dia; a cor da letra escurece a que não é da paleta", () => {
    const data = house([block("b1", "Reunião de pais & mestres", 0)], [sheet("p1", "b1", "x", ago(1))]);
    assert.deepEqual([pdfName(report(data)), pdfName(report(data, { bloco: "b1" }))], ["anotacoes-2026-12-20.pdf", "anotacoes-reuniao-de-pais-mestres-2026-12-20.pdf"]);
    assert.deepEqual([inkOf("#B99BFF"), inkOf("#64c800"), inkOf("azul")], ["#6D3FD6", "#376e00", "#6D3FD6"]); // 0x64 × 0,55 = 55; 0xc8 × 0,55 = 110
    assert.deepEqual([mixWhite("#000000", 1), mixWhite("#000000", 0), mixWhite("#000000", 0.2)], ["#000000", "#ffffff", "#cccccc"]);
  });

  it("na página, a barra e a coluna têm o tamanho do número, e a folha sem nada diz que está vazia", () => {
    const html = reportHtml(full());
    const widths = [.../<section class="g" data-g="parados">([^]*?)<\/section>/.exec(html)[1].matchAll(/width:(\d+)%/g)].map((m) => Number(m[1]));
    const idle = full().cartoes.find((c) => c.id === "parados").linhas.map((l) => l.valor);
    assert.deepEqual(widths, idle.map((n) => Math.max(1, Math.round((n / Math.max(...idle)) * 100))));
    const heights = [.../<section class="g" data-g="ritmo">([^]*?)<\/section>/.exec(html)[1].matchAll(/height:(\d+)%/g)].map((m) => Number(m[1]));
    const pace = full().cartoes.find((c) => c.id === "ritmo").colunas.map((m) => m.n);
    assert.deepEqual(heights, pace.map((n) => (n ? Math.max(8, Math.round((n / Math.max(...pace)) * 100)) : 0)));
  });
});
