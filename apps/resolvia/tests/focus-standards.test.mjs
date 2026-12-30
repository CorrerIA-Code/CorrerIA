// ResolvIA 2.124.0, três padrões da família:
// - «O contorno do foco só com o teclado»: o keyboard-keys.js
//   marca o jeito da última mexida no data-focus (do <html> e do host do app); o CSS só desenha o contorno com o teclado, e
//   nas linhas de lista por dentro.
// - «Passar o mouse não pinta nada»: nenhum :hover
//   do CSS da tela pinta, fora as linhas da barra lateral.
// - «O relatório é uma tela do app»: o /relatorio é uma tela, com a parte que o servidor faz (relatorio?parte=1) no <rel-corpo>.
import "./_lit.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";
import { pendingIssues, reportHtml } from "../rootfs/app/reports/report.js";
import { ReportBody, nameOfDay, downloadAtTop, partData } from "../frontend/src/shared/report-screen.js";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
const SRC = readdirSync(new URL("../frontend/src/", import.meta.url)).filter((f) => f.endsWith(".js"));

/** Cada regra com :hover de um texto de CSS: [seletor, [propriedades]]. */
export function hovers(css) {
  const out = [];
  for (const m of css.matchAll(/:hover/g)) {
    const i = m.index;
    const a = Math.max(css.lastIndexOf("}", i), css.lastIndexOf("{", i), css.lastIndexOf(";", i), css.lastIndexOf("`", i));
    const b = css.indexOf("{", i);
    const c = css.indexOf("}", b);
    const sel = css.slice(a + 1, b).replace(/\s+/g, " ").trim();
    const props = css.slice(b + 1, c).split(";").filter((p) => p.includes(":")).map((p) => p.split(":")[0].trim());
    out.push([sel, props]);
  }
  return out;
}
// o que um :hover pode fazer: o cursor, o sublinhado de um link e mostrar um botão escondido
const CAN = new Set(["cursor", "text-decoration", "text-decoration-line", "text-underline-offset", "opacity"]);
const LATERAL = /^\.side-link:hover, \.side-list:hover$/;

test("2.124.0: o keyboard-keys.js marca o jeito da última mexida (o teclado ou o ponteiro)", () => {
  const t = read("frontend/src/shared/keyboard-keys.js");
  assert.ok(t.includes('window.addEventListener("pointerdown", () => markFocus("ponteiro"), true);'));
  assert.ok(t.includes('if (e.key === "Tab" || (/^(Arrow|Page)|^(Home|End)$/.test(e.key) && !isWriting(active()))) markFocus("teclado");'));
  assert.ok(t.includes("for (const el of [document.documentElement, r && r.host])"));
});

test("2.124.0: o contorno do foco só com o teclado, na cor do app, por dentro nas linhas", () => {
  const css = read("frontend/src/styles/styles.js");
  assert.match(css, /:focus-visible \{\s*outline: 2px solid var\(--rv-accent-ink\);\s*outline-offset: 2px;\s*\}/);
  assert.match(css, /:host\(:not\(\[data-focus="teclado"\]\)\) :focus-visible,\s*:host\(:not\(\[data-focus="teclado"\]\)\) \.switch input:focus-visible \+ \.track \{\s*outline: none !important;\s*\}/);
  assert.match(css, /\.more-row:focus-visible,\s*\.list-card:focus-visible,\s*\.side-link:focus-visible,\s*\.side-list:focus-visible,[^{]*\{\s*outline-offset: -2px;/);
  const ss = read("frontend/src/shared/select-sheet.js");
  assert.ok(ss.includes('html[data-focus="teclado"] .ss-opt:focus-visible{background:var(--ss-soft2)}'));
  assert.ok(ss.includes('html:not([data-focus="teclado"]) .ss-wrap :focus-visible{outline:none}'));
});

test("2.124.0: passar o mouse não pinta nada (fora a barra lateral)", () => {
  let n = 0;
  for (const f of SRC) {
    for (const [sel, props] of hovers(read(`frontend/src/${f}`))) {
      if (sel.startsWith("@media")) continue;
      n++;
      if (LATERAL.test(sel)) continue;
      assert.deepEqual(props.filter((p) => !CAN.has(p)), [], `${f}: ${sel}`);
    }
  }
  assert.ok(n >= 1, "a barra lateral continua com o fundo claro");
});

test("2.124.0: o relatório é uma tela do app (o /relatorio, a barra lateral, o ‹ Mais)", () => {
  const p = read("frontend/src/core/resolvia-panel.js");
  assert.ok(p.includes('if (p === "/relatorio") return { name: "relatorio" };'));
  assert.ok(p.includes('const IN_MORE = ["listas", "graficos", "relatorio", "consertos", "config", "sobre"];'));
  assert.match(p, /const HA_SCREENS = \/\^\\\/\([^)]*\|relatorio\|/);
  assert.ok(p.includes('${item("relatorio", "/relatorio", "Relatório", "clipboard-list")}'));
  assert.ok(p.includes('<rel-corpo class="rep-body" .html=${this._repHtml || ""}></rel-corpo>'));
  assert.ok(!/location\.href = r\.report/.test(p), "sem sair do app");
  const screen = p.slice(p.indexOf("  _renderReport() {"), p.indexOf("\n  }\n", p.indexOf("  _renderReport() {")));
  // O alto de toda tela, com o título; o ‹ Mais só sem a barra lateral
  assert.ok(screen.includes('${this._renderPageHead("Relatório", null, "lateral")}'));
  assert.ok(p.includes('<button class="uplink ${up === "lateral" ? "in-side" : ""}" @click=${() => this._toMenu()}>${icon("chevron-left")}Mais</button>'));
  assert.ok(screen.indexOf("Baixar PDF") < screen.indexOf("<rel-corpo"), "o Baixar PDF em cima");
});

test("2.124.0: a parte do relatório, sem a página em volta, no tema do app", () => {
  const rep = pendingIssues({ lists: [{ id: "todo.casa", name: "Casa", hidden: false, due: true }], items: new Map([["todo.casa", [{ summary: "Regar as plantas", status: "needs_action", uid: "1" }]]]), now: Date.UTC(2026, 11, 1, 12) });
  const part = reportHtml(rep, { tema: "escuro", cor: "#3b82f6", parte: true });
  assert.ok(part.startsWith("<style>:host{display:block;--a:#3b82f6;--bg:var(--ha-bg-dark"));
  assert.ok(!/<html|<body|class="meter-bar"|Voltar|@font-face/.test(part), "só a parte: o app desenha o alto, as escolhas e o Baixar PDF");
  for (const chunk of ['<header class="header">', "Relatório", 'class="overview"', "Regar as plantas", '<footer class="brand-mark">']) assert.ok(part.includes(chunk), chunk);
  assert.ok(reportHtml(rep, { tema: "claro", parte: true }).includes("--bg:var(--ha-bg-light"));
  // a página do servidor continua igual (o mesmo estilo)
  const page = reportHtml(rep, { tema: "claro" });
  assert.ok(page.startsWith("<!doctype html>") && page.includes('<div class="meter-bar">') && page.includes(".header{display:flex;gap:14px;"));
});

test("2.124.0: o <rel-corpo> põe a parte num Shadow DOM só dela; o nome do PDF com o dia", () => {
  const shadowEl = { innerHTML: "" };
  const el = Object.create(ReportBody.prototype);
  el.attachShadow = () => (el.shadowRoot = shadowEl);
  el.html = "<style>p{color:red}</style><p>oi</p>";
  assert.equal(shadowEl.innerHTML, "<style>p{color:red}</style><p>oi</p>");
  shadowEl.innerHTML = "mexido";
  el.html = "<style>p{color:red}</style><p>oi</p>"; // o mesmo: não desenha de novo
  assert.equal(shadowEl.innerHTML, "mexido");
  assert.equal(el.html, "<style>p{color:red}</style><p>oi</p>");
  assert.equal(nameOfDay("pendencias", new Date(2026, 11, 1)), "pendencias-2026-12-01.pdf");
  assert.equal(downloadAtTop({ currentTarget: null }), false);
});

test("2.124.0: o report-screen.js (igual no MemorIA) lê as escolhas e os emojis que faltam do <main> da parte", () => {
  const d = partData('<style>x</style><main class="report" data-escolhas="{&quot;bloco&quot;:&quot;b1&quot;,&quot;nome&quot;:&quot;Ana &amp; Beto&quot;}" data-faltam="[&quot;😀&quot;]"><p>oi</p></main>');
  assert.deepEqual(d, { escolhas: { bloco: "b1", nome: "Ana & Beto" }, faltam: ["😀"] });
  assert.deepEqual(partData("<main><p>sem dados</p></main>"), { escolhas: null, faltam: [] });
  assert.deepEqual(partData('<main data-escolhas="{quebrado">'), { escolhas: null, faltam: [] });
  assert.deepEqual(partData(null), { escolhas: null, faltam: [] });
});