// A folha comprida (dezenas de milhares de letras) não trava a tela. O GitHub reprovou a 1.119.0 porque o caderno levava segundos para desenhar 70
// mil letras e o aviso de baixo sumia antes de aparecer; no celular, uma lista de mil caixas levava mais de 5 s para abrir. Aqui nada depende do
// relógio: conta-se quantas linhas a tela desenha, mede e copia. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { newPage } from "./_page.mjs";

newPage(); // o Lit procura o document quando carrega
const { html, nothing } = await import("../frontend/vendor/lit-all.min.js");
const { inTime } = await import("../frontend/src/helpers/util.js");
const read = (f) => readFileSync(new URL(`../frontend/src/${f}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const app = read("memoria-app.js");
const LEFT_ROWS = Number(/const LEFT_ROWS = (\d+);/.exec(app)?.[1]);

/** Um método da classe da tela, num objeto, para chamar com um `this` de mentira. */
function method(head, extra = {}) {
  const i = app.indexOf(`\n  ${head} {\n`);
  assert.ok(i > 0, head);
  const body = app.slice(i + 1, app.indexOf("\n  }\n", i) + 4);
  const inside = { html, nothing, LEFT_ROWS, ...extra };
  return new Function(...Object.keys(inside), `return ({${body}});`)(...Object.values(inside));
}
/** Quantos pedaços de tela com a classe `ln` (uma linha medida) o modelo tem. */
const measuredRows = (v) => {
  if (Array.isArray(v)) return v.reduce((n, x) => n + measuredRows(x), 0);
  if (!v || !v.strings) return 0;
  return (v.strings.join("").includes('class="ln"') ? 1 : 0) + measuredRows([...v.values]);
};

const sheet = (n) => ({ id: "comprida001", text: Array.from({ length: n }, (_, i) => `linha ${i} da conversa`).join("\n") });

describe("1.120.0: a folha comprida no caderno aberto em duas páginas", () => {
  it("só as primeiras linhas se medem: o que a página da esquerda pode mostrar, e não a folha inteira a cada letra", () => {
    const m = method("_renderMeasure(page, hand, viewing)");
    const screen = { _inkParts: (l) => l, _wifiCard: () => nothing };
    assert.ok(LEFT_ROWS >= 140 && LEFT_ROWS <= 400, `o bastante para uma TV de 4 mil linhas de altura, com 32 px cada (${LEFT_ROWS})`);
    assert.equal(measuredRows(m._renderMeasure.call(screen, sheet(3000), true, false)), LEFT_ROWS);
    assert.equal(measuredRows(m._renderMeasure.call(screen, sheet(3000), true, true)), LEFT_ROWS, "lendo, também");
    assert.equal(measuredRows(m._renderMeasure.call(screen, sheet(12), true, false)), 12);
    assert.equal(measuredRows(m._renderMeasure.call(screen, null, true, false)), 1, "a folha nova");
  });

  it("o primeiro palpite não põe a folha inteira na página da esquerda, e nada se perde", () => {
    const m = method("_splitOf(page, viewing)");
    const p = sheet(3000);
    const s = m._splitOf.call({ _split: null }, p, false);
    assert.equal(s.left.split("\n").length, LEFT_ROWS);
    assert.equal(`${s.left}\n${s.right}`, p.text);
    // já medida: a divisão dela, também ao trocar de ler para escrever
    const measurement = m._splitOf.call({ _split: { key: "comprida001|v", L: 18 } }, p, false);
    assert.deepEqual([measurement.L, measurement.left.split("\n").length, `${measurement.left}\n${measurement.right}` === p.text], [18, 18, true]);
    // a folha curta fica inteira na esquerda até ser medida
    assert.deepEqual(m._splitOf.call({ _split: null }, sheet(12), false).right, null);
  });
});

describe("1.120.0: a altura da folha na tela do bloco", () => {
  /** A tela de mentira: a folha aberta em duas páginas vai de 32 em 32 px (--page-h no styles.js); o resto do bloco tem 214 px. */
  const scene = (topEdge) => {
    const wrote = [];
    const style = { v: "", getPropertyValue: () => style.v, setProperty: (_k, v) => ((style.v = v), wrote.push(v)), removeProperty: () => ((style.v = ""), wrote.push("")) };
    const tallSheet = () => 48 + Math.floor(((parseFloat(style.v) || 980) - 48) / 32) * 32;
    const leaf = { get offsetHeight() { return tallSheet(); } }; // prettier-ignore
    const sec = { get offsetHeight() { return tallSheet() + 214; } }; // prettier-ignore
    const pad = { style, closest: () => sec, querySelector: () => leaf };
    const main = { clientHeight: topEdge, querySelector: () => pad };
    const m = method("_fitPad()", { getComputedStyle: () => ({ paddingTop: "24px", paddingBottom: "24px" }) });
    const screen = { renderRoot: { querySelector: () => main }, _view: () => ({ name: "block" }), _fullOn: () => false, _roll: () => false, ...m };
    return { gravou: wrote, tela: screen, sobra: () => topEdge - 48 - sec.offsetHeight };
  };

  it("em nenhuma altura a tela rola, e a folha usa o que cabe", () => {
    for (let topEdge = 560; topEdge <= 1300; topEdge++) {
      const { tela: screen, sobra: leftover } = scene(topEdge);
      screen._fitPad();
      assert.ok(leftover() >= 0 && leftover() <= 33, `${topEdge} px: sobram ${leftover()}`);
    }
  });

  it("escrever numa folha não mexe na altura dela: gravar outra vez fazia o navegador refazer a folha inteira, a cada letra", () => {
    const { gravou: wrote, tela: screen } = scene(844);
    screen._fitPad();
    for (let i = 0; i < 20; i++) screen._fitPad();
    assert.equal(wrote.length, 1);
    screen._fullOn = () => true; // na Tela cheia, a altura é a do CSS
    screen._fitPad();
    screen._fitPad();
    assert.deepEqual(wrote.slice(1), [""]);
  });
});

describe("1.120.0: achar o cursor", () => {
  const field = (over = {}) => ({ value: sheet(3000).text, scrollTop: 0, clientHeight: 500, clientWidth: 300, scrollHeight: 96044, ...over });
  const scene = () => {
    const backups = [];
    const document = {
      createElement: (tag) => {
        const el = { tag, style: {}, offsetTop: 40000, appendChild() {}, remove() {} };
        if (tag === "div") backups.push(el);
        return el;
      },
    };
    const screen = { renderRoot: { appendChild() {} }, ...method("_scrollToCaret(ta, at)"), ...method("_caretY(ta, at)", { document, getComputedStyle: () => ({ paddingBottom: "40px", lineHeight: "32px" }) }) };
    return { copias: backups, rola: (ta, at) => (screen._scrollToCaret(ta, at), ta.scrollTop) };
  };

  it("no fim da folha, sem copiar o texto dela (a cópia custava tanto quanto a folha, a cada Enter)", () => {
    const { copias: backups, rola: scrolls } = scene();
    const ta = field();
    assert.ok(scrolls(ta, ta.value.length) >= 96044 - 40 - 32 - 500 / 3 - 1, "o fim à vista");
    assert.equal(backups.length, 0);
    const isShort = field({ value: "Leite", scrollHeight: 500 });
    assert.equal(scrolls(isShort, 5), 0, "numa folha curta, nada rola");
  });

  it("no meio, a cópia de sempre diz a altura", () => {
    const { copias: backups, rola: scrolls } = scene();
    const ta = field();
    assert.equal(Math.round(scrolls(ta, 20000)), Math.round(40000 - 500 / 3));
    assert.equal(backups.length, 1);
    assert.equal(backups[0].textContent.length, 20000);
  });
});

describe("1.120.0: o editor escondido atrás da folha", () => {
  it("não quebra linha: com 1 px de largura, cada letra ia para uma linha", () => {
    const css = read("styles.js");
    const i = css.indexOf("textarea.ink.behind {");
    const ruleDef = css.slice(i, css.indexOf("\n  }", i));
    assert.match(ruleDef, /width: 1px;/);
    assert.match(ruleDef, /white-space: pre;/);
    assert.match(ruleDef, /overflow-wrap: normal;/);
  });
});

describe("1.120.0: o aviso de baixo", () => {
  it("o tempo só corre com a tela respondendo: travada a desenhar, ele não some antes de aparecer", (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    let end = 0;
    inTime(2600, () => end++);
    for (let i = 0; i < 12; i++) t.mock.timers.tick(200);
    assert.equal(end, 0, "2,4 s: à vista");
    t.mock.timers.tick(200);
    assert.equal(end, 1, "2,6 s: some");
    // a tela presa: o relógio anda 8 s de uma vez, e só um passo (200 ms) conta
    const waits = [];
    const stashes = globalThis.setTimeout;
    globalThis.setTimeout = (fn, ms) => (waits.push({ fn, ms }), waits.length);
    try {
      inTime(3700, () => end++);
      let steps = 0;
      while (waits.length) {
        const { fn, ms } = waits.shift();
        assert.ok(ms <= 200, `um passo de ${ms} ms`);
        steps += ms;
        fn();
      }
      assert.deepEqual([steps, end], [3700, 2]);
    } finally {
      globalThis.setTimeout = stashes;
    }
  });

  it("dá para tirar antes da hora, e o aviso novo recomeça a conta", (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    let end = 0;
    const strip = inTime(1000, () => end++);
    t.mock.timers.tick(600);
    strip();
    t.mock.timers.tick(5000);
    assert.equal(end, 0);
    const m = method("_showToast(text, action = null)", { inTime, noticeTime: () => 1000 });
    const screen = {};
    m._showToast.call(screen, "Folha criada");
    for (let i = 0; i < 4; i++) t.mock.timers.tick(200);
    m._showToast.call(screen, "Folha apagada");
    for (let i = 0; i < 4; i++) t.mock.timers.tick(200);
    assert.equal(screen._toast.text, "Folha apagada", "a conta do primeiro não tira o segundo");
    t.mock.timers.tick(200);
    assert.equal(screen._toast, null);
  });
});
