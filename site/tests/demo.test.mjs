/* A demonstração (site/demo/build.py) leva cada arquivo que a página em volta pede: um esquecido, e nenhum app abre nela. */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";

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

/** A Conversa da demonstração, com o mínimo da casa gravada. */
function demoTalk() {
  const house = { air: {}, leitor: {}, telegram: { people: [] }, quadro: { modelos: [] } };
  const kept = { "api/estado": house, "api/conversa": { mensagens: [] }, "api/conversas": { conversas: [] }, "api/assuntos": { itens: [] } };
  const D = { guardado: (route) => kept[route], copia: (v) => JSON.parse(JSON.stringify(v)), grava: {}, le: {} };
  runInNewContext(read("demo/correria.js"), { window: { DEMONSTRACAO: D }, setTimeout: (go) => go(), URLSearchParams, encodeURIComponent });
  return async (text) => (await D.grava["api/conversa"]({ texto: text })).mensagens.at(-1).texto.replace(/\s/g, " ");
}

test("o valor escrito com o ponto do milhar é lido certo", async () => {
  const says = demoTalk();
  for (const [text, value] of [["lança 1.250 de aluguel", "R$ 1.250,00 de aluguel"], ["gastei 1.250,90 no mercado", "R$ 1.250,90 de mercado"], ["paguei 45,90 de padaria", "R$ 45,90 de padaria"], ["lança 45.90 de padaria", "R$ 45,90 de padaria"], ["lança 1250 de aluguel", "R$ 1.250,00 de aluguel"]]) {
    const answer = await says(text);
    assert.ok(answer.includes(`Lançar ${value} hoje`), `${text}: ${answer}`);
  }
});
