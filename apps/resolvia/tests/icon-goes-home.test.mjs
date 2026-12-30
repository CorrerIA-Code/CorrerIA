// tests: ResolvIA 2.130.0, o ícone do app leva ao início.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
const src = read("frontend/src/core/resolvia-panel.js");

describe("2.130.0: the icon of the app goes to the Agora", () => {
  it("the top and the sidebar draw the icon and the name as the button, never as plain text", () => {
    assert.match(src, /<p class="eyebrow">\$\{this\._brand\("brand"\)\}/);
    assert.match(src, /\$\{this\._brand\("side-brand", this\._ladoCurto\)\}/);
    assert.doesNotMatch(src, /<span class="brand">\$\{appIcon\(\)\}/);
    assert.doesNotMatch(src, /<div class="side-brand">/);
  });
  it("the button: out of the Tab, named for the screen reader, and the tap is the tab of the Agora", () => {
    const m = /_brand\(cls, so = false\) \{\s*return html`([^`]*)`/.exec(src);
    assert.ok(m, "the _brand");
    assert.match(m[1], /^<button type="button" class="\$\{cls\} brand-mark" tabindex="-1" aria-label="\$\{APP\.nome\}: ir para o Agora"/);
    assert.match(m[1], /@click=\$\{\(\) => this\._goTab\(""\)\}/);
    assert.match(read("frontend/src/styles/styles.js"), /button\.brand-mark \{\s*background: none;\s*border: 0;\s*cursor: pointer;/);
  });
});
