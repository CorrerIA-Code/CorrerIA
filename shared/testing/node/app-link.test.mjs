// O arquivo de ligação de outro módulo (shared/app-link.js).
import { afterEach, beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readLink } from "../rootfs/app/shared/app-link.js";

describe("the connection file of another module", () => {
  let folder, file;
  beforeEach(() => {
    folder = fs.mkdtempSync(path.join(os.tmpdir(), "link-"));
    file = path.join(folder, "integracao.json");
  });
  afterEach(() => fs.rmSync(folder, { recursive: true, force: true }));
  const write = (data) => fs.writeFileSync(file, typeof data === "string" ? data : JSON.stringify(data));

  it("is read when it has the address and the key", () => {
    write({ url: "http://exemplo:8099", chave: "inventada", versao: "1.0.0" });
    assert.equal(readLink(file).versao, "1.0.0");
  });

  it("is null without the file, broken, or without what is needed", () => {
    assert.equal(readLink(file), null);
    for (const bad of ["{", "null", "[]", { url: "http://exemplo:8099" }, { chave: "inventada" }]) {
      write(bad);
      assert.equal(readLink(file), null, JSON.stringify(bad));
    }
  });

  it("who reads says what it needs", () => {
    write({ app: "odisseia", saem: [] });
    assert.deepEqual(readLink(file, (j) => Array.isArray(j.saem)), { app: "odisseia", saem: [] });
    assert.equal(readLink(file, (j) => j.lista.length), null, "o que falta não derruba");
  });
});
