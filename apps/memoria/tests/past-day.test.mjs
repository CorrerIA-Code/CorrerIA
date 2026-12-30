import test from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const appSrc = fs.readFileSync(path.join(root, "frontend/src/core/memoria-app.js"), "utf8");
const cssSrc = fs.readFileSync(path.join(root, "frontend/src/styles/styles.js"), "utf8");

test("Seu dia marca horários passados mesmo sem horário ativo (cur === null)", () => {
  const sec = appSrc.slice(appSrc.indexOf("const dayShut ="), appSrc.indexOf("\n  }\n", appSrc.indexOf("const dayShut =")));
  assert.match(sec, /const\s*\{\s*min,\s*cur\s*\}\s*=\s*this\._slot\(\)/);
  assert.match(sec, /const\s+isCur\s*=\s*!!cur\s*&&\s*cur\.min\s*===\s*g\.min/);
  assert.match(sec, /const\s+passed\s*=\s*!isCur\s*&&\s*g\.min\s*<\s*min/);
});

test("Janelas têm divisória fina separando campos fixos de campos dobráveis", () => {
  assert.match(cssSrc, /\.sheet\s+\.field:not\(\.foldable\):has\(\+\s*\.field\.foldable\)/);
  assert.match(cssSrc, /\.sheet\s+\.field\.foldable\s*\+\s*\.field:not\(\.foldable\)/);
});
