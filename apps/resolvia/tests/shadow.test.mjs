// ResolvIA 2.124.1: na 2.124.0, o `_repLoad` (a tela do Relatório) guardava a chave da última busca em `this._repKey`,
// o mesmo nome do método `_repKey(f)` (a repetição do item). No primeiro desenho, a chave tomava o lugar do método, e
// abrir um item (a Nova tarefa ou o Editar tarefa) parava com «this._repKey is not a function». Este teste confere que
// nenhuma propriedade da tela tem o nome de um método (fora o `this.x = this.x.bind(this)`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";

const DIR = new URL("../frontend/src/", import.meta.url);
// (a ligação com o servidor não é da tela: os avisos dela são propriedades)
const SRC = readdirSync(DIR).filter((f) => f.endsWith(".js") && !/connection|app-hass/.test(f));

test("2.124.1: nenhuma propriedade da tela toma o lugar de um método", () => {
  const methods = new Map();
  const props = new Map();
  for (const f of SRC) {
    const s = readFileSync(new URL(f, DIR), "utf8");
    for (const m of s.matchAll(/^ {2}(?: {2})?(?:async |static )?([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{/gm)) {
      if (m[1] !== "constructor") methods.set(m[1], f);
    }
    for (const m of s.matchAll(/this\.([A-Za-z_$][\w$]*)\s*=(?![=>])\s*(this\.([A-Za-z_$][\w$]*)\.bind\(this\))?/g)) {
      if (m[2] && m[3] === m[1]) continue;
      props.set(m[1], f);
    }
  }
  const bad = [...props.keys()].filter((n) => methods.has(n)).map((n) => `${n} (${props.get(n)} e ${methods.get(n)})`);
  assert.deepEqual(bad, []);
  assert.ok(methods.has("_repKey") && props.has("_repChave"));
});
