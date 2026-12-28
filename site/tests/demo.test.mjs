/* A demonstração (site/demo/montar.py) leva cada arquivo que a página em volta pede: um esquecido, e nenhum app abre nela. */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const ler = (f) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8");

test("a montagem copia tudo o que a casca importa", () => {
  const copia = ler("demo/montar.py").match(/for nome in \(("aplicativo\.js"[^)]*)\)/)[1].match(/[\w.-]+/g);
  const falta = [], vistos = new Set(), fila = ["casca.js"];
  while (fila.length) {
    const f = fila.pop();
    if (vistos.has(f) || f === "enderecos.js") continue; // o enderecos.js vem do lib, à parte
    vistos.add(f);
    if (!copia.includes(f)) falta.push(f);
    for (const [, de] of ler(`app/www/${f}`).matchAll(/from "\.\/([\w.-]+)"/g)) fila.push(de);
  }
  assert.ok(vistos.size >= 4, [...vistos].join(" "));
  assert.deepEqual(falta, []);
});
