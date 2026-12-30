// O servidor aberto com o arquivo dos dados que não abre (nenhuma versão boa). As listas vêm do Home Assistant e os nomes, os prazos e o que fica de
// fora são do app: o Relatório e o PDF mostravam os números de outra casa como se fossem verdade. Agora dizem o que houve, o retrato do dia dos
// Gráficos não é gravado com esses números, e importar traz tudo.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "../_source.mjs";
import path from "node:path";
import { Stack, waitFor } from "./_harness.mjs";
import { DID_NOT_OPEN } from "../../rootfs/app/shared/data-notice.js";

const HOME = "todo.casa";
const BAD = '{"cortado": [1, 2';

describe("os dados não abriram", () => {
  let stack;
  let c;
  const grab = (url) => fetch(`${stack.appUrl}${url}`);
  const todays = async () => {
    const t = await c.call("resolvia/historico/get", { ids: [HOME] });
    return t.hojeTem;
  };

  before(async () => {
    stack = new Stack();
    fs.writeFileSync(path.join(stack.dirs.data, "resolvia.json"), BAD);
    await stack.start();
    c = await stack.client({ "x-remote-user-id": "u-ana" });
  });
  after(() => stack && stack.stop());

  it("o Relatório e o PDF dizem o que houve, sem número nenhum", async () => {
    for (const url of ["/relatorio", "/relatorio?parte=1", "/relatorio.pdf", `/relatorio.pdf?lista=${HOME}`]) {
      const r = await grab(url);
      assert.deepEqual([r.status, r.headers.get("content-type"), await r.text()], [502, "text/plain; charset=utf-8", DID_NOT_OPEN], url);
    }
    assert.equal(DID_NOT_OPEN, "Os dados não abriram. Restaure um backup ou importe um arquivo.");
  });

  it("o dia de hoje não entra nos Gráficos com os números de uma casa sem os prazos dela", async () => {
    assert.equal(await todays(), null);
    assert.equal(fs.readFileSync(path.join(stack.dirs.data, "resolvia.json"), "utf8"), BAD, "e nada é gravado por cima");
  });

  it("importar traz os dados: o Relatório, o PDF e o dia de hoje voltam", async () => {
    const good = { app_name: "ResolvIA", prefs: { app: {}, lists: { [HOME]: { name: "Minha Casa" } } }, rules: {}, lists: [] };
    const r = await fetch(`${stack.appUrl}/api/import`, { method: "POST", body: JSON.stringify(good), headers: { "x-file-name": "casa.json", "x-remote-user-id": "u-ana" } });
    assert.equal(r.status, 200, await r.text());
    assert.match(await (await grab("/relatorio")).text(), /Minha Casa/);
    const pdf = await grab("/relatorio.pdf");
    assert.deepEqual([pdf.status, pdf.headers.get("content-type")], [200, "application/pdf"]);
    const today = await waitFor(todays, { what: "o retrato de hoje" });
    assert.ok(today.p > 0, JSON.stringify(today));
  });
});
