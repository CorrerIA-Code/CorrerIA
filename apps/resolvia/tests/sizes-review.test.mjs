// ResolvIA 2.177.0: o que os outros apps acharam e o que faltava da revisão, sem abrir a tela (com ela aberta, tests/e2e): a
// letra clara demais, o cursor que chega atrasado e as medidas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";
import { PALETTE, colorVars } from "../frontend/src/helpers/util.js";

const read = (f) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const noNotes = (s) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const SOURCES = readdirSync(new URL("../frontend/src/", import.meta.url)).filter((f) => f.endsWith(".js"));
/** As regras de um CSS: [seletor, corpo], sem os comentários. */
const ruleList = (s) => [...noNotes(s).matchAll(/([^{}]*)\{([^{}]*)\}/g)].map((m) => [m[1].replace(/\s+/g, " ").trim(), m[2].replace(/\s+/g, " ").trim()]);
/** O nome de quem diz: o CSS do app, em partes, é um só. */
const nameOf = (f) => (f.includes("/styles/") ? "styles.js" : f.split("/").at(-1));
const CSS = read("frontend/src/styles/styles.js");
const RULES = ruleList(CSS);
/** O valor de uma propriedade num seletor (a última regra que diz é a que vale). */
const value = (sel, prop) => {
  const r = RULES.filter(([s]) => s.split(",").some((x) => x.trim() === sel)).map(([, c]) => new RegExp(`(?:^|; )${prop}: ([^;]+);`).exec(`${c};`)).filter(Boolean);
  return r.length ? r.at(-1)[1] : undefined;
};

describe("2.177.0: nenhuma letra clara demais", () => {
  const color = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const mix = (a, b, k) => a.map((x, i) => x * k + b[i] * (1 - k));
  const lightPower = (c) => c.map((x) => ((x /= 255) <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)).reduce((s, x, i) => s + x * [0.2126, 0.7152, 0.0722][i], 0);
  const contrast = (a, b) => (Math.max(lightPower(a), lightPower(b)) + 0.05) / (Math.min(lightPower(a), lightPower(b)) + 0.05);

  it("o cinza mais claro (--rv-faint, 2,6:1) fica só nos ícones: o Procurar e a Nova tarefa vazios usam o que se lê", () => {
    let iconList = 0;
    for (const f of SOURCES)
      for (const [sel, body] of ruleList(read(`frontend/src/${f}`)))
        if (/(?:^|; ?)color: ?var\(--rv-faint\)/.test(body)) {
          iconList++;
          assert.match(sel, /(\.i|\.grip|\.icon-btn\.mini)$/, `${f}: ${sel}`);
        }
    assert.equal(iconList, 3);
  });

  it("as 12 cores das listas, na etiqueta e no texto: 4,5:1 nos dois temas", () => {
    for (const [darkTone, role] of [[false, "#ffffff"], [true, "#1c1c1c"]])
      for (const c of PALETTE) {
        const v = colorVars(c, darkTone);
        const ink = color(/--ci:(#\w{6})/.exec(v)[1]);
        const [r, g, b, a] = /--cs:rgba\((.+?)\)/.exec(v)[1].split(",").map(Number);
        const x = contrast(ink, mix([r, g, b], color(role), a));
        assert.ok(x >= 4.5, `${c.label}, ${darkTone ? "escuro" : "claro"}: ${x.toFixed(2)}`);
      }
  });
});

describe("2.177.0: o cursor não chega atrasado", () => {
  /** O que está entre os parênteses que abrem em i. */
  const inside = (s, i) => {
    let n = 0;
    for (let k = i; k < s.length; k++) {
      if (s[k] === "(") n++;
      else if (s[k] === ")" && !--n) return s.slice(i + 1, k);
    }
    return "";
  };
  it("nenhum relógio põe o cursor num campo: a pessoa já podia estar em outro, e o que ela digita iria para lá", () => {
    let clocks = 0;
    for (const f of SOURCES) {
      const s = read(`frontend/src/${f}`);
      for (const m of s.matchAll(/(?:setTimeout|requestAnimationFrame)\(/g)) {
        clocks++;
        const body = inside(s, m.index + m[0].length - 1);
        // a janela das opções de uma caixa: o cursor vai para a opção escolhida, e escrever já procura
        if (/\.focus\(/.test(body)) assert.equal(f, "shared/select-sheet.js", `${f}: ${body.slice(0, 120)}`);
      }
    }
    assert.ok(clocks > 20, `${clocks}`);
    // o campo da tela e o da janela (accessibility.js) esperam elas chegarem, e olham antes se a pessoa já está em outro lugar
    const common = read("frontend/src/shared/accessibility.js");
    assert.match(common, /const field = isFree\(now\) && isComputer\(\) \? screenField\(\) : null;/);
    assert.match(common, /const first = isBusy \|\| !isComputer\(\) \? null : windowField\(top\);/);
    // as janelas põem o cursor assim que ficam prontas, sem relógio
    assert.match(read("frontend/src/core/resolvia-panel.js"), /this\.updateComplete\.then\(\(\) => \{\s*const ta = this\.renderRoot\.querySelector\("\.sheet textarea"\);\s*if \(ta\) ta\.focus\(/);
  });
});

describe("2.177.0 (RE-T26): 44 px de toque", () => {
  const px = (v) => parseFloat(v);
  /** A largura que se toca: a caixa, por dentro da borda, mais o que o ::after passa dela dos dois lados. */
  const tap = (sel, border = "0") => px(value(sel, "width")) - 2 * px(border) - 2 * px(value(`${sel}::after`, "inset"));

  it("o círculo de concluir, a alça de arrastar e os botões pequenos das linhas", () => {
    assert.ok(tap(".check", value(".check", "border")) >= 44, `${tap(".check", value(".check", "border"))}: eram 39,6`);
    assert.equal(tap(".imp-row .check", value(".imp-row .check", "border-width")), 44, "o do Revisar a lista");
    assert.equal(tap(".grip"), 44);
    assert.equal(tap(".icon-btn.mini"), 44);
    for (const s of [".grip", ".icon-btn.mini", ".check"]) assert.equal(value(s, "position"), "relative", `${s}: o ::after conta dele`);
  });

  it("Revisar a lista: o círculo do Selecionar, e as etiquetas com 8 px a mais em cima e embaixo", () => {
    const brand = Object.fromEntries(ruleList(read("frontend/src/shared/search.js")).filter(([s]) => s === ".sel-mark").flatMap(([, c]) => c.split("; ").map((x) => x.replace(/;$/, "").split(": "))));
    assert.deepEqual([value(".imp-row .check", "width"), value(".imp-row .check", "border-radius")], [brand.width, brand["border-radius"]], "escolher é o mesmo desenho em toda tela");
    assert.equal(px(value(".imp-dest", "min-height")) + 16, 44);
    assert.equal(value(".imp-dest select", "inset"), "-8px 0");
    assert.equal(value(".imp-dest select", "height"), "calc(100% + 16px)", "a janela das opções acha a caixa pelo tamanho dela");
    assert.deepEqual([value(".imp-dest::before", "inset"), value(".imp-dest::before", "content")], ["-8px 0", '""'], "antes da caixa: ela é a que fica por cima");
    // a fileira passa por cima do respiro de baixo do texto: ali o toque é da etiqueta, e o teclado não abre
    assert.deepEqual([value(".imp-chips", "position"), value(".imp-chips", "margin-top"), value(".imp-chips", "padding")], ["relative", "-8px", "8px 0 0 36px"]);
    assert.deepEqual([value(".imp-chips", "pointer-events"), value(".imp-chips > *", "pointer-events")], ["none", "auto"], "e o vazio dela não tira o toque do círculo nem do X");
  });
});

describe("2.177.0 (RE-T32, RE-T33, RE-T34 e RE-T38): o que estava fora do lugar", () => {
  it("o mesmo vão e a mesma borda: os cartões do Agora, os Gráficos, o Atalho e o link no nome", () => {
    assert.equal(value(".now-cards", "padding"), "0", "na linha da busca e do Resumo");
    assert.equal(value(".it-text .lnk", "margin"), "-1px 0", "o link não aumenta a linha do nome");
    assert.equal(value(".shortcut .field", "margin-bottom"), "12px", "o Copiar a 18 px da borda");
    assert.equal(RULES.find(([s]) => s === ".fact-row")[1].match(/padding: ([^;]+);/)[1], "9px 0", "no computador, o ícone de cada linha do Resumo embaixo do ícone do título");
    const g = ruleList(read("frontend/src/screens/charts.js")).filter(([s]) => s === ".g-grid").map(([, c]) => c).join(" ");
    assert.match(g, /gap: 18px;/);
    assert.match(g, /margin-bottom: 18px;/);
    assert.match(g, /align-items: stretch;/);
    assert.doesNotMatch(CSS, /fold-over/, "a sobra do Buscar antigo");
  });

  it("o balanço das linhas só no título da tela e no da janela: num cartão, ele quebrava com espaço livre", () => {
    const who = RULES.filter(([, c]) => /text-wrap: balance/.test(c)).flatMap(([s]) => s.split(", "));
    assert.ok(who.includes("h1") && who.includes("h3.display"), `${who}`);
    assert.deepEqual(who.filter((s) => /^h\d$/.test(s)), ["h1"], "o h2 e o h3 dos cartões, não");
  });

  it("no computador, a pergunta e as caixas de escolha no mesmo meio das janelas: ao lado da barra", () => {
    const broad = noNotes(CSS).split("@media (min-width: 1000px) {").slice(1).join("");
    assert.match(broad, /\.root:not\(\.window\) \.leave-backdrop \{\s*padding-left: calc\(var\(--rv-side-w\) \+ 20px\);/);
    const page = noNotes(read("rootfs/app/www/index.html"));
    const m = /@media \(min-width: 1000px\) \{\s*html:not\(\[data-window\]\) \.ss-wrap \{ padding-left: (\d+px); \}/.exec(page);
    assert.ok(m, "as caixas de escolha abrem fora do app: o estilo é o da página");
    assert.equal(m[1], /--rv-nav-h: \d+px;\s*--rv-side-w: (\d+px);/.exec(CSS)[1], "a mesma largura da barra");
  });

  it("a foto grande cabe inteira, em pé também, e o aviso do lugar dela se lê no escuro", () => {
    assert.match(CSS, /\.photo-view img \{[^}]*max-height: calc\(100vh - 24px\);\s*max-height: calc\(100dvh - 24px\);/, "e o navegador antigo com o 100vh");
    assert.equal(value(".photo-missing", "color"), "#fff");
  });
});

describe("2.177.0: o conserto no arquivo certo, o que é igual nos três apps", () => {
  it("o cartão do que não chegou, com 18 px dos quatro lados; dentro de uma janela, sem outra moldura", () => {
    const r = ruleList(/searchStyles = (?:css)?`([\s\S]*?)`/.exec(read("frontend/src/shared/search.js"))[1]).filter(([s]) => /did-not-come/.test(s));
    const says = (sel) => r.filter(([s]) => s === sel).map(([, c]) => c).join(" ");
    assert.match(says(".panel.did-not-come"), /padding-bottom: 18px;/);
    assert.match(says(".panel.did-not-come > p:first-child"), /margin-top: 12px;/, "com os 6 px do cartão, 18");
    assert.match(says(".sheet .panel.did-not-come"), /background: none; border: 0; padding: 0;/);
    assert.doesNotMatch(CSS, /\.did-not-come/, "e não por fora dele");
  });
});

describe("2.177.0: o nome principal de uma linha sai inteiro", () => {
  it("«…» e limite de linhas só no texto de apoio, nas etiquetas, no valor de um campo e nos botões (o no-clipping.js cuida deles)", () => {
    const cuts = [];
    for (const f of [...SOURCES.map((x) => `frontend/src/${x}`), "rootfs/app/reports/report.js"])
      for (const [sel, body] of ruleList(read(f))) if (/text-overflow: ?ellipsis|line-clamp: ?\d/.test(body)) cuts.push(`${nameOf(f)} ${sel.split(" ").slice(-2).join(" ")}`);
    assert.deepEqual(cuts.sort(), [
      "search.js .search-line input",
      "chat.js .chat-file-n",
      "chat.js .chat-input textarea::placeholder",
      "equip-picker.js .eq-tx small",
      "ai-memory.js .mem-ai textarea::placeholder",
      "report.js .meter-bar select",
      "select-sheet.js .ss-head b",
      "styles.js .attachment-name",
      "styles.js .data-item span",
      "styles.js .filters-label .filters-val",
      "styles.js .it-desc",
      "styles.js .lnk span",
      "styles.js .row .hint",
      "styles.js .select",
      "styles.js .toast span",
      "styles.js .topbar .title",
      "styles.js > .flabel[data-val]::before",
      "styles.js > .tag",
      "styles.js > span",
      "styles.js > span",
    ].sort());
  });

  it("o valor ao lado (os pontos, a contagem, os botões do título) desce quando a palavra mais comprida do nome não cabe com ele", () => {
    for (const sel of [".item", ".grp-t", ".detail-head"]) assert.equal(value(sel, "flex-wrap"), "wrap", sel);
    for (const sel of [".it-body", ".grp-t > b", ".grp-t > h2", ".detail-head .dh-text"]) assert.equal(value(sel, "flex-basis"), "min-content", sel);
    for (const sel of [".it-text", ".grp-t > b", ".detail-head h1", ".sl-name", ".lnk span"]) assert.equal(value(sel, "overflow-wrap"), "break-word", sel);
    assert.equal(value(".filters .pick", "padding-left"), "10px", "«Equipamentos» inteiro nos Filtros, em 360 px");
  });
});

describe("2.177.0 (FA-V06): nenhuma letra com menos de 12 px", () => {
  it("fora a marca do rodapé e as datas embaixo das colunas do Relatório", () => {
    const tiny = [];
    for (const f of [...SOURCES.map((x) => `frontend/src/${x}`), "rootfs/app/reports/report.js", "rootfs/app/shared/pdf.js", "rootfs/app/www/index.html"])
      for (const [sel, body] of ruleList(read(f)))
        for (const m of body.matchAll(/(?:font-size: ?|font: ?(?:\d+ )?)([\d.]+)px/g)) if (+m[1] < 12) tiny.push(`${nameOf(f)} ${sel.split(" ").slice(-2).join(" ")}`);
    assert.deepEqual(tiny.sort(), ["report.js .brand-mark small", "report.js .col small"]);
  });
});
