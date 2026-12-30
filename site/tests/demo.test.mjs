/* A demonstração (site/demo/build.py) leva cada arquivo que a página em volta pede: um esquecido, e nenhum app abre nela. */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const read = (f) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8");

test("a montagem copia tudo o que a casca importa", () => {
  const backup = read("demo/build.py").match(/for \w+ in \(("android-app\.js"[^)]*)\)/)[1].match(/[\w.-]+/g);
  const missing = [], seenItems = new Set(), queue = ["shell.js"];
  while (queue.length) {
    const f = queue.pop();
    if (seenItems.has(f) || f === "addresses.js") continue; // o addresses.js vem do lib, à parte
    seenItems.add(f);
    if (!backup.includes(f)) missing.push(f);
    for (const [, src] of read(`app/www/${f}`).matchAll(/from "\.\/([\w.-]+)"/g)) queue.push(src);
  }
  assert.ok(seenItems.size >= 4, [...seenItems].join(" "));
  assert.deepEqual(missing, []);
});
