// tests: CronologIA: o botão verde das janelas que criam (o evento, o cadastro, a tarefa e o demérito) diz Adicionar; o das que mudam o que já
// existe, Salvar. O código lido como texto.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const read = (p) => readFileSync(new URL(`../frontend/src/${p}`, import.meta.url), "utf8");
const files = ["cronologia-app.js", "models.js", "tasks.js", "rewards.js"].map((p) => [p, read(p)]);
const src = (p) => files.find(([n]) => n === p)[1];

describe("1.167.1: Adicionar when creating, Salvar when changing", () => {
  it("the event and the kinds: Adicionar in add mode, Salvar when editing", () => {
    assert.match(src("cronologia-app.js"), /f\.mode === "add" \? "Adicionar" : "Salvar"\}<\/button>/);
    assert.match(src("models.js"), /f\.mode === "add" \? \(toGerencia \? "Adicionar no GerencIA" : "Adicionar"\) : "Salvar"\}<\/button>/);
  });
  it("the task and the demerit", () => {
    assert.match(src("tasks.js"), /f\.saving \? "Salvando…" : "Adicionar"\}<\/button>/);
    assert.match(src("rewards.js"), /f\.mode === "edit" \? "Salvar" : "Adicionar"\}<\/button>/);
  });
  it("no green button says Criar …, Cadastrar or Salvar …", () => {
    for (const [name, js] of files) {
      for (const m of js.matchAll(/<button class="btn primary[^"]*"[^\n]*<\/button>/g)) {
        assert.doesNotMatch(m[0], /"Criar(?! backup)|Criar (?!backup|tarefas nas)|Cadastrar|"Salvar [a-z]/, `${name}: ${m[0].slice(-120)}`);
      }
    }
  });
});
