// MemorIA: as medidas e as cores, sem abrir a tela (com ela aberta, tests/measures_check.py): nenhuma fileira de escolhas com vão no fim, os códigos
// da folha que quase somem, o contraste do texto pequeno, a letra e o relógio das caixas de Hora, o papel e a capa.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { contrast, rgb, themeColors } from "./_theme-colors.mjs";
import { inColumns, CHOICES_CSS, PALETTE } from "../frontend/src/helpers/util.js";
import { cursorCodes, markRuns } from "../rootfs/app/helpers/format.js";
import { annotations, inkOf, reportHtml } from "../rootfs/app/reports/report.js";
import { home } from "./fixtures/home.mjs";

const read = (f) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const noNotes = (s) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const css = read("frontend/src/styles/styles.js");
const app = read("frontend/src/core/memoria-app.js");
/** As regras de um CSS: [seletor, corpo], sem os comentários. */
const ruleList = (s) => [...noNotes(s).matchAll(/([^{}]*)\{([^{}]*)\}/g)].map((m) => [m[1].replace(/\s+/g, " ").trim(), m[2].replace(/\s+/g, " ").trim()]);
const RULES = ruleList(css);
/** Os valores de uma propriedade num seletor, na ordem do CSS. */
const values = (sel, prop) =>
  RULES.filter(([s]) => s.split(",").some((x) => x.trim() === sel))
    .map(([, c]) => new RegExp(`(?:^|; )${prop}: ([^;]+);`).exec(`${c};`))
    .filter(Boolean)
    .map((m) => m[1]);

describe("ME-T28: nenhuma fileira de escolhas termina com vão", () => {
  /** Quantas trilhas ocupa a escolha i de t, pelas regras do inColumns (a grade do navegador, em conta). */
  const occupies = (r, i, t) => {
    let v = 0;
    for (const [sels, body] of r) {
      const span = /grid-column: span (\d+)/.exec(body);
      if (!span) continue;
      for (const s of sels.split(", ")) {
        const m = /:nth-child\((\d+)n \+ (\d+)\):nth-last-child\((\d+)\)$/.exec(s);
        if (!m ? s.endsWith("> .pick") : i >= +m[2] && (i - m[2]) % m[1] === 0 && t - i + 1 === +m[3]) v = +span[1];
      }
    }
    return v;
  };

  it("de 1 a 20 escolhas, em 2 a 6 colunas: cada linha soma a largura toda", () => {
    for (let n = 2; n <= 6; n++) {
      const r = ruleList(inColumns(".x", n));
      const trailList = +/repeat\((\d+), minmax\(0, 1fr\)\)/.exec(r[0][1])[1];
      for (let t = 1; t <= 20; t++) {
        const rows = [0];
        for (let i = 1; i <= t; i++) {
          const v = occupies(r, i, t);
          if (rows.at(-1) + v > trailList) rows.push(0);
          rows[rows.length - 1] += v;
        }
        assert.ok(rows.every((l) => l === trailList), `${t} escolhas em ${n} colunas: ${rows} de ${trailList}`);
        assert.equal(rows.length, Math.ceil(t / n), `${t} escolhas em ${n} colunas: nem uma linha a mais`);
      }
    }
  });

  it("uma largura, uma conta só: as faixas de cada fileira começam do zero e não se somam", () => {
    const bands = [...CHOICES_CSS.matchAll(/@container escolhas \(min-width: ([\d.]+)px\)(?: and \(max-width: ([\d.]+)px\))? \{ (.+?) \{/g)].map((m) => ({ de: +m[1], ate: m[2] ? +m[2] : Infinity, sel: m[3] }));
    const sels = [...new Set(bands.map((f) => f.sel))];
    assert.deepEqual(sels, [".chip-row.grid:not(.periods-pick, .owner-pick, .dur-pick, .two)", ".chip-row.grid.owner-pick", ".chip-row.grid.dur-pick", ".chip-track"]);
    for (const sel of sels) {
      const f = bands.filter((x) => x.sel === sel);
      assert.equal(f[0].de, 0, sel);
      f.forEach((x, k) => k && assert.ok(f[k - 1].ate < x.de && x.de - f[k - 1].ate < 0.05, `${sel}: ${f[k - 1].ate} e ${x.de}`));
      assert.equal(f.at(-1).ate, Infinity, `${sel}: a última vai até o fim`);
    }
  });

  it("a conta entra no CSS depois das regras de base, com o campo e o grupo do Filtros como medida", () => {
    assert.deepEqual(values(".field:has(> .chip-row.grid)", "container"), ["escolhas / inline-size"]);
    for (const s of [".chip-row.who-filter", ".chip-row.cat-filter"]) assert.deepEqual(values(s, "container"), ["escolhas / inline-size"], s);
    const generated = css.indexOf("${unsafeCSS(CHOICES_CSS)}");
    for (const base of [".chip-track {", ".chip-row.grid {", ".chip-row.grid.owner-pick {"]) assert.ok(css.indexOf(base) > 0 && css.indexOf(base) < generated, `${base}: antes, senão ela passa por cima das larguras`);
    assert.doesNotMatch(app, /--c3|--c2|columns\(/);
  });

  it("os horários: 50 px, 8 px entre eles, e o que sobra na última linha a divide", () => {
    assert.deepEqual(values(".time-list", "display"), ["flex"]);
    assert.deepEqual(values(".time-list", "gap"), ["8px"]);
    assert.equal(RULES.filter(([s, c]) => /time-list|time-chip|add-time/.test(s) && /58px/.test(c)).length, 0);
    assert.equal(RULES.filter(([s]) => /\.periods-pick \+ \.time-list/.test(s)).length, 0);
  });

  it("a palavra comprida fica para o no-clipping.js (a letra diminui antes de a palavra quebrar)", () => {
    for (const s of [".chip-track .pick > span:not(.dot)", ".chip-row.grid .pick > span"]) assert.deepEqual(values(s, "overflow-wrap"), [], s);
  });
});

describe("ME-T14: os códigos do negrito, do tamanho e da cor quase somem enquanto o cursor não está neles", () => {
  /** Os códigos à vista com o cursor (ou a seleção de s a e) num lugar da folha. */
  const seenItems = (t, s, e) => [...cursorCodes(t, s, e)].sort((a, b) => a - b).map((i) => markRuns(t)[i].text).join(" ");
  const t = "a **b** c {vermelho:d} e";
  const no = (part, k = 0) => t.indexOf(part) + k;

  it("os da parte do cursor, com a borda dela; e nenhum fora", () => {
    assert.equal(seenItems(t, no("b")), "** **");
    assert.equal(seenItems(t, no("**")), "** **", "antes do primeiro código");
    assert.equal(seenItems(t, no("** c", 2)), "** **", "depois do último");
    assert.equal(seenItems(t, no(" c", 1)), "");
    assert.equal(seenItems(t, 0), "");
    assert.equal(seenItems(t, no("d")), "{vermelho: }");
  });
  it("a seleção que passa por duas partes mostra as duas", () => {
    assert.equal(seenItems(t, no("b"), no("d")), "** ** {vermelho: }");
    assert.equal(seenItems(t, no(" c"), no(" c") + 2), "** **", "encostada na borda");
  });
  it("uma parte dentro de outra: no meio dela, os das duas; fora dela, só os da de fora", () => {
    const d = "**a {azul:b} c** x ++g **h** i++";
    assert.equal(seenItems(d, d.indexOf("b}")), "** {azul: } **");
    assert.equal(seenItems(d, d.indexOf("a ")), "** **");
    assert.equal(seenItems(d, d.indexOf(" x") + 1), "");
    assert.equal(seenItems(d, d.indexOf("g ")), "++ ++");
  });
  it("sem formato, nada; o CSS: quase sumidos, e à vista na parte do cursor", () => {
    assert.equal(cursorCodes("só texto", 3).size, 0);
    assert.equal(cursorCodes("", 0).size, 0);
    assert.ok(+values(".ink-mirror .mk", "opacity")[0] <= 0.15);
    assert.deepEqual(values(".ink-mirror .mk[data-no]", "opacity"), ["1"]);
    assert.deepEqual(values(".ink-mirror .mk[data-no]", "color"), ["var(--ink-soft)"]);
  });
});

describe("ME-T22: o texto pequeno com 4,5:1 ou mais", () => {
  for (const dark of [false, true]) {
    it(`no ${dark ? "escuro" : "claro"}: o aviso sem conexão, a etiqueta de atraso, o erro da importação e a linha marcada`, () => {
      const { color, over } = themeColors(css, dark);
      const [paper, page] = [color("--rv-surface"), color("--rv-bg")];
      const pairs = {
        "o aviso, no fundo": [color("--rv-late-ink"), over("--rv-late-soft", page)],
        "a etiqueta, no cartão": [color("--rv-late-ink"), over("--rv-late-soft", paper)],
        "a data do resultado": [color("--rv-muted"), paper],
        "a frase da linha marcada": [color("--rv-text-2"), paper],
      };
      for (const [name, [a, b]] of Object.entries(pairs)) assert.ok(contrast(a, b) >= 4.5, `${name}: ${contrast(a, b).toFixed(2)}`);
    });
  }
  it("quem usa cada cor", () => {
    for (const s of [".offline", ".imp-error"]) assert.equal(values(s, "color").at(-1), "var(--rv-late-ink)", s);
    assert.deepEqual(values(".row .hint", "color"), ["var(--rv-muted)"], "o bloco e a data, na linha de uma folha");
    assert.deepEqual(values(".block-row.selr.on .hint", "color"), ["var(--rv-text-2)"]);
  });

  it("o IA do nome no Relatório: a tinta da cor do app, no papel claro", () => {
    for (const c of PALETTE) {
      assert.equal(inkOf(c.fill), c.ink, c.label);
      assert.ok(contrast(rgb(inkOf(c.fill)), rgb("#ffffff")) >= 4.5, `${c.label}: ${contrast(rgb(inkOf(c.fill)), rgb("#ffffff")).toFixed(2)}`);
    }
    assert.equal(inkOf("#7755ff"), "#412f8c", "de uma cor de fora, a mesma mais escura");
    assert.equal(inkOf("torta"), inkOf(undefined), "a que não é cor: a de sempre");
    const page = reportHtml(annotations(home(), { now: new Date("2026-09-26T12:00:00") }), { cor: "#B99BFF" });
    assert.match(page, /--at:#6D3FD6/);
    assert.match(page, /\.wm b\{color:var\(--at\)\}/);
  });
});

describe("as medidas do resto (ME-T02, ME-T05, ME-T21, ME-T27)", () => {
  it("a capa: o nome inteiro (1.121.0; antes, até três linhas), e a palavra nunca quebra pelo CSS", () => {
    assert.deepEqual(values(".cover .sticker b", "-webkit-line-clamp"), []);
    assert.deepEqual(values(".cover .sticker b", "overflow-wrap"), []);
    assert.equal(values(".cover", "min-height").at(-1), "0");
  });
  it("os papéis: quatro iguais, de no máximo 120 px", () => {
    assert.deepEqual(values(".papers", "grid-template-columns"), ["repeat(4, minmax(0, 120px))"]);
  });
  it("no Rolar, a linha vermelha antes do texto", () => {
    assert.deepEqual(values(".pad.roll .leaf.pautado::before", "left"), ["12px"]);
  });
  it("as caixas de Hora: a letra do app, e o relógio na dos Períodos do dia", () => {
    assert.ok(values(".tp-box", "font-family").includes("var(--rv-body)"));
    assert.match(app, /window\.__selectSheet\.icon = \(sel\) =>\s*sel\.matches\("\.time-select"\) \? `<svg [^`]*\$\{ICONS\.clock\}<\/svg>` : null;/);
  });
});
