// Quando é o programa que falha, a tela diz a frase do app, e não a mensagem dele, em inglês (shared/failure-text.js, igual no CronologIA e no MemorIA).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import { programFailure, FAILED_MSG, DISK_FULL } from "../rootfs/app/shared/failure-text.js";

const errorOf = (fn) => {
  try {
    fn();
  } catch (e) {
    return e;
  }
  return null;
};

describe("a falha do programa", () => {
  it("o erro do programa e o do sistema viram a frase do app", () => {
    for (const fn of [() => JSON.parse("null").nome, () => JSON.parse("{"), () => new Array(-1), () => fs.readFileSync("nao/existe/aqui.json")]) {
      const e = errorOf(fn);
      assert.ok(e, "falhou mesmo");
      assert.equal(programFailure(e), FAILED_MSG, e.message);
    }
    assert.equal(programFailure(undefined), FAILED_MSG);
  });

  it("sem espaço no disco, diz que nada foi salvo", () => {
    assert.equal(programFailure(Object.assign(new Error("ENOSPC: no space left on device, write"), { code: "ENOSPC", syscall: "write" })), DISK_FULL);
  });

  it("a frase que já é do app fica como está", () => {
    assert.equal(programFailure(Object.assign(new Error("Esse bloco não existe mais."), { code: "not_found" })), "");
    assert.equal(programFailure(new Error("O Home Assistant não respondeu.")), "");
  });

  it("nenhuma resposta do servidor leva a mensagem do erro sem passar pelo dizer", () => {
    const srv = fs.readFileSync(new URL("../rootfs/app/server.js", import.meta.url), "utf8");
    const looseItems = srv.split("\n").filter((l) => /(sendJson|this\.error)\(.*err\.message/.test(l) && !/programFailure|err\.status === 40|instanceof (UnknownTool|ToolError)/.test(l));
    assert.deepEqual(looseItems, []);
  });
});
