// ResolvIA: as medidas e os nomes, sem abrir a tela (com ela aberta, tests/e2e/rv_measures.py): nenhuma fileira de escolhas com vão, o que cabe em
// 320 px, o contraste do texto pequeno, as letras e os ícones da tabela, as fotos da Nova tarefa e um nome só para cada coisa.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";
import { contrast, mix, rgb, themeColors } from "./_theme-colors.mjs";
import { screenOf } from "./_panel.mjs";
import { render } from "./_lit.mjs";
import { inColumns, CHOICES_CSS, PALETTE } from "../frontend/src/helpers/util.js";
import { CHART_CARDS } from "../frontend/src/screens/charts.js";
import { inkOf } from "../rootfs/app/reports/report.js";

const read = (f) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const noNotes = (s) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const css = read("frontend/src/styles/styles.js");
/** As regras de um CSS: [seletor, corpo], sem os comentários. */
const ruleList = (s) => [...noNotes(s).matchAll(/([^{}]*)\{([^{}]*)\}/g)].map((m) => [m[1].replace(/\s+/g, " ").trim(), m[2].replace(/\s+/g, " ").trim()]);
const RULES = ruleList(css);
/** O valor de uma propriedade num seletor (a última regra que diz é a que vale). */
const value = (sel, prop) => {
  const r = RULES.filter(([s]) => s.split(",").some((x) => x.trim() === sel)).map(([, c]) => new RegExp(`(?:^|; )${prop}: ([^;]+);`).exec(`${c};`)).filter(Boolean);
  return r.length ? r.at(-1)[1] : undefined;
};

describe("RE-T21: nenhuma fileira de escolhas termina com vão", () => {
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

  it("uma largura, uma conta só: as faixas não se somam, e a dos pontos começa do zero", () => {
    const bands = [...CHOICES_CSS.matchAll(/@container escolhas \(min-width: ([\d.]+)px\)(?: and \(max-width: ([\d.]+)px\))? \{ (\S+)/g)].map((m) => ({ de: +m[1], ate: m[2] ? +m[2] : Infinity, sel: m[3] }));
    for (const sel of new Set(bands.map((f) => f.sel))) {
      const f = bands.filter((x) => x.sel === sel);
      assert.ok(f.length >= 3, `${sel}: ${f.length} faixas`);
      f.forEach((x, k) => k && assert.ok(f[k - 1].ate < x.de && x.de - f[k - 1].ate < 0.05, `${sel}: ${f[k - 1].ate} e ${x.de}`));
      assert.equal(f.at(-1).ate, Infinity, `${sel}: a última vai até o fim`);
    }
    assert.equal(bands.find((f) => f.sel.includes(".pts-row") && !f.sel.includes(":not")).de, 0);
  });

  it("a conta entra no CSS da tela, depois da regra de base e com o campo como medida", () => {
    assert.match(css, /\.field:has\(> \.chip-row\.grid\) \{\s*container: escolhas \/ inline-size;/);
    const generated = css.indexOf("${unsafeCSS(CHOICES_CSS)}");
    assert.ok(generated > css.indexOf(".chip-row.grid.pts-row {") && css.indexOf(".chip-row.grid.pts-row {") > 0, "a base dos pontos vem antes: depois, ela passaria por cima das larguras");
    // o Mover também é um campo: fora dele, a grade não teria medida
    assert.match(read("frontend/src/core/resolvia-panel.js"), /<div class="field"><div class="chip-row grid">\$\{targets\.map/);
  });
});

describe("RE-T19: o que cabe num celular de 320 px", () => {
  const charts = read("frontend/src/screens/charts.js");
  it("o título do Resumo não termina em «…»: a caixinha é a medida, e na estreita ele vai para baixo do ícone", () => {
    const kpi = ruleList(charts).filter(([s]) => /\.g-kpi/.test(s));
    assert.ok(kpi.some(([, c]) => /container: kpi \/ inline-size/.test(c)));
    assert.match(charts, /@container kpi \(max-width: [\d.]+px\)/);
    for (const [s, c] of kpi) assert.doesNotMatch(c, /text-overflow: ellipsis/, s);
  });
  it("Uso da IA: em 320 px, menos respiro e a letra do dinheiro menor", () => {
    // No arquivo do Uso da IA, igual nos três apps
    assert.match(read("frontend/src/shared/usage-panel.js"), /@media \(max-width: 360px\) \{\s*\.usage-tile \{ padding: 10px 8px; \}\s*\.usage-tile\.money-tile \.v \{ font-size: 17px; \}/);
    assert.doesNotMatch(css, /\.usage-tile/, "e não por fora dele");
  });
});

describe("RE-T25: o texto pequeno com 4,5:1 ou mais", () => {
  for (const dark of [false, true]) {
    it(`no ${dark ? "escuro" : "claro"}: o texto apagado, a etiqueta de hoje, a de atraso e a frase dos gráficos`, () => {
      const theme = themeColors(css, dark);
      const [paper, box, page] = [theme.color("--rv-surface"), theme.color("--rv-surface-2"), theme.color("--rv-bg")];
      const pairs = {
        "apagado no papel": [theme.color("--rv-muted"), paper],
        "apagado no quadro": [theme.color("--rv-muted"), box],
        "apagado no fundo": [theme.color("--rv-muted"), page],
        "hoje, no papel": [theme.color("--rv-today"), theme.over("--rv-today-soft", paper)],
        "hoje, no quadro": [theme.color("--rv-today"), theme.over("--rv-today-soft", box)],
        "atraso, no papel": [theme.color("--rv-late-ink"), theme.over("--rv-late-soft", paper)],
        "a frase boa dos gráficos": [theme.color("--rv-ok"), theme.over("--rv-ok-soft", paper)],
      };
      for (const [name, [a, b]] of Object.entries(pairs)) assert.ok(contrast(a, b) >= 4.5, `${name}: ${contrast(a, b).toFixed(2)}`);
    });
  }

  it("os pontos, no claro, e a cor de cada tema como letra no papel do relatório", () => {
    const white = rgb("#ffffff");
    assert.ok(contrast(rgb(value(".tag.pts", "color")), mix(rgb("#e0a100"), white, 0.18)) >= 4.5);
    for (const { label, fill } of PALETTE) assert.ok(contrast(rgb(inkOf(fill)), white) >= 4.5, `${label}: ${contrast(rgb(inkOf(fill)), white).toFixed(2)}`);
  });

  it("o que foi concluído, o travado e o parado perdem a cor, não a força da letra", () => {
    // a opacidade fica só no que não é para ler agora: o quadrinho com o ícone e o botão desligado
    const weakList = RULES.filter(([s, c]) => /(?:^|; )opacity: 0?\.\d/.test(c) && /\.(done|locked|paused|off|none)\b/.test(s)).map(([s]) => s);
    assert.deepEqual(weakList.filter((s) => !s.split(",").every((x) => / \.tile$|:disabled$/.test(x.trim()))), []);
    assert.equal(value(".item.done .it-text", "color"), "var(--rv-muted)");
  });
});

describe("RE-T27: as letras, os botões e os ícones da tabela", () => {
  const SCALE = new Set([34, 23, 22, 21, 20, 19, 17, 16, 15, 14, 13.5, 13, 12]);
  // de propósito: o número de destaque (com tabular-nums); no relatório, as datas embaixo das colunas e a linha do rodapé
  const THEY_STAY = { "styles.js": [], "charts.js": [".g-kpi > b"], "report.js": [".overview b", ".col small", ".brand-mark small"] };

  for (const [file, f] of [["styles.js", "frontend/src/styles/styles.js"], ["charts.js", "frontend/src/screens/charts.js"], ["report.js", "rootfs/app/reports/report.js"]]) {
    it(`${file}: só os tamanhos da escala`, () => {
      const outside = ruleList(read(f))
        .filter(([, c]) => [...c.matchAll(/(?:font-size: ?|font: ?\d+ )([\d.]+)px/g)].some((m) => !SCALE.has(+m[1])))
        .map(([s]) => s.split("\n").at(-1).trim());
      assert.deepEqual(outside.filter((s) => !THEY_STAY[file].some((x) => s.endsWith(x))), []);
      assert.equal(outside.length, THEY_STAY[file].length, `as que ficam: ${outside}`);
    });
  }

  it("o botão, a escolha e o campo com 50 px; o ícone com 18 no botão e 17 na escolha", () => {
    for (const s of [".btn", ".btn.sm", ".field textarea", ".due-who .dw"]) assert.equal(value(s, "min-height"), "50px", s);
    for (const s of [".btn > .i", ".text-btn > .i"]) assert.deepEqual([value(s, "width"), value(s, "height")], ["18px", "18px"], s);
    assert.deepEqual([value(".pick .i", "width"), value(".pick .i", "height")], ["17px", "17px"]);
    assert.deepEqual([value(".due-who .dw", "border-radius"), value(".due-who .dw", "font-size")], ["12px", "14px"]);
  });
});

describe("RE-T28 e RE-T29: as fotos e os nomes", () => {
  it("Fotos e mensagens e Anexos: um título em cada, e os botões das escolhas", () => {
    const p = screenOf({ "todo.casa": { nome: "Casa", itens: [] } }, { mais: ["_renderImportTiles"] });
    Object.assign(p, { _aiInfo: () => ({ ready: true, images: true, entities: [] }), _camOk: () => true });
    const h = render(p._renderImportTiles({})).html + render(p._renderPhotosField({ mode: "add", photos: [] })).html;
    assert.deepEqual([...h.matchAll(/<span class="flabel">(?:<svg[\s\S]*?<\/svg>)?([^<]+)/g)].map((m) => m[1].trim()), ["Fotos e mensagens", "Anexos"]);
    const bts = [...h.matchAll(/<button[^>]*class="([^"]*)"[^>]*>(?:<svg[\s\S]*?<\/svg>)?\s*<span>([^<]+)/g)].map((m) => [m[1].split(" ")[0], m[2].replace(/\u00a0/g, " ")]);
    assert.deepEqual(bts, [["pick", "Colar mensagem"], ["pick", "Escolher fotos ou PDF"], ["pick", "Digitalizar com IA"], ["pick", "Tirar foto"], ["pick", "Escolher arquivo"]]);
    const hasLeft = /\.imp-tile|\.photo-tiles|\.imp-sub/;
    assert.doesNotMatch(css, hasLeft, "os quadros tracejados saíram do CSS");
    assert.doesNotMatch(read("tools/readme_shots.py"), hasLeft, "e as fotos do README não procuram por eles");
  });

  it("os Gráficos: concluído, atrasado e pendente, sempre do item", () => {
    const names = CHART_CARDS.map((c) => c.name);
    assert.deepEqual(names.filter((n) => /Pendência|Atrasadas|Concluídas|Criadas|Repetidas|Resolvid/i.test(n)), []);
    for (const n of ["Atrasados ao longo do tempo", "Criados × concluídos por semana", "Há quanto tempo estão pendentes", "Concluídos por pessoa", "Repetidos: em dia × atrasados"]) assert.ok(names.includes(n), n);
  });

  it("nos textos da tela e do relatório não sobrou nome velho", () => {
    const STALE = /Pendências?\b|\bpendências\b|\b(?:Atrasadas|Concluídas?|Criadas|Repetidas|Resolvidas?)\b|Agrupar por aparelho|Anexar na tarefa|Resolvido(?::| por)/;
    const noComment = (s) => noNotes(s).replace(/(^|[\s;,{}()])\/\/[^\n]*/g, "$1");
    const fileList = readdirSync(new URL("../frontend/src", import.meta.url)).filter((f) => f.endsWith(".js")).map((f) => `frontend/src/${f}`);
    // o services/trends.js fica de fora: os títulos dele vão às ferramentas do CorrerIA, que conta por eles
    for (const f of [...fileList, "rootfs/app/reports/report.js", "rootfs/app/services/chart-signal.js"]) {
      const leftover = noComment(read(f)).split("\n").filter((l) => STALE.test(l)).map((l) => l.trim().slice(0, 160));
      assert.deepEqual(leftover, [], f);
    }
  });
});
