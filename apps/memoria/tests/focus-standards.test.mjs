// MemorIA 1.73.0, três padrões da família:
// - «O contorno do foco só com o teclado» (, com o print
//   de uma linha de categoria e do Adicionar link das Opções da folha): o keyboard-keys.js marca o jeito da última mexida no
//   data-focus (do <html> e do host do app); o CSS só desenha o contorno com o teclado, e nas linhas por dentro.
// - «Passar o mouse não pinta nada»: nenhum :hover
//   do CSS da tela pinta, fora as linhas da barra lateral (e a barra de baixo da Tela cheia, que aparece com o mouse).
// - «O relatório é uma tela do app»: o /relatorio é uma tela,
//   com a parte que o servidor faz (relatorio?parte=1) no <rel-corpo>.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";
import { annotations, reportHtml } from "../rootfs/app/reports/report.js";
import { ReportBody, partData } from "../frontend/src/shared/report-screen.js";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
const SRC = readdirSync(new URL("../frontend/src/", import.meta.url)).filter((f) => f.endsWith(".js"));

/** Cada regra com :hover de um texto de CSS: [seletor, [propriedades]]. */
function hovers(css) {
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
const CAN = new Set(["cursor", "text-decoration", "text-decoration-line", "text-underline-offset", "opacity"]);
// a barra lateral (o fundo claro) e a barra de baixo da Tela cheia, que sobe com o mouse (aparece, não pinta)
const STAYS = /^(\.side-link:hover, \.side-list:hover|:host\(\[full\]\) nav:hover, :host\(\[full\]\) nav:focus-within)$/;

test("1.73.0: o keyboard-keys.js marca o jeito da última mexida (o teclado ou o ponteiro)", () => {
  const t = read("frontend/src/shared/keyboard-keys.js");
  assert.ok(t.includes('window.addEventListener("pointerdown", () => markFocus("ponteiro"), true);'));
  assert.ok(t.includes('if (e.key === "Tab" || (/^(Arrow|Page)|^(Home|End)$/.test(e.key) && !isWriting(active()))) markFocus("teclado");'));
  assert.ok(t.includes("for (const el of [document.documentElement, r && r.host])"));
});

test("1.73.0: o contorno do foco só com o teclado, na cor do app, por dentro nas linhas (a categoria, o Adicionar link)", () => {
  const css = read("frontend/src/styles/styles.js");
  assert.match(css, /:focus-visible \{\s*outline: 2px solid var\(--rv-accent-ink\);\s*outline-offset: 2px;\s*\}/);
  assert.match(css, /:host\(:not\(\[data-focus="teclado"\]\)\) :focus-visible,\s*:host\(:not\(\[data-focus="teclado"\]\)\) \.switch input:focus-visible \+ \.track \{\s*outline: none !important;\s*\}/);
  assert.match(css, /\.more-row:focus-visible,\s*\.cat-row:focus-visible,\s*\.side-link:focus-visible,\s*\.side-list:focus-visible,\s*\.row:focus-visible,\s*\.menu-row:focus-visible,[^{]*\{\s*outline-offset: -2px;/);
  const ss = read("frontend/src/shared/select-sheet.js");
  assert.ok(ss.includes('html[data-focus="teclado"] .ss-opt:focus-visible{background:var(--ss-soft2)}'));
});

test("1.73.0: passar o mouse não pinta nada (fora a barra lateral)", () => {
  for (const f of SRC) {
    for (const [sel, props] of hovers(read(`frontend/src/${f}`))) {
      if (sel.startsWith("@media") || STAYS.test(sel)) continue;
      assert.deepEqual(props.filter((p) => !CAN.has(p)), [], `${f}: ${sel}`);
    }
  }
});

test("1.73.0: o relatório é uma tela do app (o /relatorio, a barra lateral, o ‹ Mais; 1.86.2: o alto de toda tela)", () => {
  const p = read("frontend/src/core/memoria-app.js");
  assert.ok(p.includes('if (p === "/relatorio") return { name: "relatorio" };'));
  assert.ok(p.includes('const IN_MORE = ["categorias", "graficos", "relatorio", "config", "sobre"];'));
  assert.ok(p.includes('${item("relatorio", "/relatorio", "Relatório", "clipboard-list")}'));
  assert.ok(p.includes('<rel-corpo class="rep-body" .html=${this._repHtml || ""}></rel-corpo>'));
  assert.ok(!p.includes("location.href = this.api.reportUrl"), "sem sair do app");
  const screen = p.slice(p.indexOf("  _renderReport() {"), p.indexOf("\n  }\n", p.indexOf("  _renderReport() {")));
  // O alto de toda tela, com o título; o ‹ Mais só sem a barra lateral
  assert.ok(screen.includes('const head = this._renderHead("Relatório", null, !this._sideOn());'));
  assert.equal(screen.split("${head}").length, 3, "o mesmo alto com e sem folhas (1.119.0)");
  assert.ok(screen.indexOf("Baixar PDF") < screen.indexOf("<rel-corpo"), "o Baixar PDF em cima");
});

test("1.73.0: a parte do relatório, sem a página em volta, com as escolhas e os emojis que faltam", () => {
  const data = {
    blocks: [{ id: "b1", name: "Diário da Ana", order: 0, created: 1, category: "c1" }, { id: "b2", name: "Antigo", order: 1, created: 2, archived: true }],
    pages: [{ id: "p1", block: "b1", text: "Regar as plantas 🌱", created: Date.UTC(2026, 11, 1), order: 0 }],
    categories: [{ id: "c1", name: "Casa", order: 0 }],
    settings: { app: {} },
  };
  const rep = annotations(data, { now: Date.UTC(2026, 11, 1, 12) });
  const part = reportHtml(rep, { tema: "escuro", cor: "#3b82f6", parte: true, faltam: ["🌱"] });
  assert.ok(part.startsWith("<style>:host{display:block;--a:#3b82f6;--bg:var(--ha-bg-dark"));
  assert.ok(!/<html|<body|class="meter-bar"|Voltar|@font-face|<script/.test(part), "só a parte: o app desenha o alto, as escolhas e o Baixar PDF");
  for (const chunk of ['<header class="header">', "anotações", "Regar as plantas", '<footer class="brand-mark">']) assert.ok(part.includes(chunk), chunk);
  assert.ok(!part.includes("<h1"), "1.119.0: o título é o da tela, uma vez só");
  const d = partData(part);
  assert.deepEqual(d.faltam, ["🌱"]);
  assert.deepEqual(d.escolhas.categorias, [{ id: "c1", nome: "Casa" }]);
  assert.deepEqual(d.escolhas.blocos.map((b) => [b.id, b.arquivado]), [["b1", false], ["b2", true]]);
  assert.match(d.escolhas.pdf, /^anotacoes-2026-12-0\d\.pdf$/);
  // a página do servidor continua igual
  const page = reportHtml(rep, { tema: "claro" });
  assert.ok(page.startsWith("<!doctype html>") && page.includes('<div class="meter-bar">') && page.includes(".header{display:flex;gap:14px;"));
});

test("1.73.0: o <rel-corpo> põe a parte num Shadow DOM só dela", () => {
  const shadowEl = { innerHTML: "" };
  const el = Object.create(ReportBody.prototype);
  el.attachShadow = () => (el.shadowRoot = shadowEl);
  el.html = "<p>oi</p>";
  assert.equal(shadowEl.innerHTML, "<p>oi</p>");
});
