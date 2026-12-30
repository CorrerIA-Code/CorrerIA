import test from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { cleanBlock } from "../rootfs/app/integrations/memoria.js";

const root = path.resolve(import.meta.dirname, "..");
const cardSrc = fs.readFileSync(path.join(root, "frontend/src/screens/now/memoria-card.js"), "utf8");

test("cleanBloco higieniza um bloco do MemorIA", () => {
  assert.equal(cleanBlock(null), null);
  assert.equal(cleanBlock({ bloco: "Sem id" }), null);
  const b = cleanBlock({
    bloco_id: "b1",
    bloco: "  Receitas  ",
    cor: "verde",
    folha_id: "p1",
    titulo: "Jantar",
    texto: "Sopa de legumes",
    texto_formatado: "**Jantar**\nSopa",
    papel: "quadriculado",
    letra: "normal",
  });
  assert.deepEqual(b, {
    bloco_id: "b1",
    bloco: "Receitas",
    cor: "verde",
    folha_id: "p1",
    titulo: "Jantar",
    texto: "Sopa de legumes",
    texto_formatado: "**Jantar**\nSopa",
    papel: "quadriculado",
    letra: "normal",
  });
});

test("Tela cheia tem seletor de blocos no título e volta automática por inatividade", () => {
  assert.match(cardSrc, /_memoToggleBlocks\(\)/);
  assert.match(cardSrc, /_memoChooseBlock\(b\)/);
  assert.match(cardSrc, /_memoArmReturn\(\)/);
  assert.match(cardSrc, /class="memo-name memo-name-btn"/);
  assert.match(cardSrc, /class="memo-picker"/);
  assert.match(cardSrc, /Voltar para o horário/);
});
