// ResolvIA: no computador (o mouse), a rolagem fina, sem as setas, na cor do texto bem clara e sem mudar ao passar o mouse; no celular, a do
// aparelho. Nenhum scrollbar-width: thin fora do @supports: no Chrome 121 ou mais novo, ele passa por cima do::-webkit-scrollbar e as setas voltam.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";

const root = new URL("../", import.meta.url);
const read = (p) => readFileSync(new URL(p, root), "utf8");
const SUPPORTS = /@supports not selector\(::-webkit-scrollbar\)\s*\{\s*\*\s*\{[^}]*\}\s*\}/;

test("2.121.1: a rolagem fina no app e nas páginas", () => {
  for (const file of ["frontend/src/styles/styles.js", "rootfs/app/www/index.html", "frontend/preview/preview.template.html", "rootfs/app/reports/report.js"]) {
    const css = read(file);
    assert.match(css, /@media \(hover: ?hover\) and \(pointer: ?fine\)/, file);
    assert.match(css, /\*::-webkit-scrollbar\s*\{\s*width:\s*10px;\s*height:\s*10px/, file);
    assert.match(css, /\*::-webkit-scrollbar-thumb\s*\{[^}]*color-mix\(in srgb,\s*currentColor 22%/, file);
    assert.match(css, /\*::-webkit-scrollbar-button\s*\{\s*display:\s*none/, file);
    assert.match(css, SUPPORTS, file);
    assert.doesNotMatch(css, /::-webkit-scrollbar-thumb:hover/, file);
  }
});

test("2.121.1: nenhum scrollbar-width fino fora do @supports (o que rola sem barra de propósito fica com o none)", () => {
  const src = readdirSync(new URL("frontend/src/", root)).filter((f) => f.endsWith(".js")).map((f) => `frontend/src/${f}`);
  for (const file of [...src, ...["frontend/src/styles/styles.js", "rootfs/app/www/index.html", "frontend/preview/preview.template.html", "rootfs/app/reports/report.js"]]) {
    const outside = read(file).replace(new RegExp(SUPPORTS.source, "g"), "");
    assert.doesNotMatch(outside, /scrollbar-width:\s*(thin|auto)/, file);
    assert.doesNotMatch(outside, /scrollbar-color:/, file);
  }
});
