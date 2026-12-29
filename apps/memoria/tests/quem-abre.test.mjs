// Opções › Quem abre este app, no servidor de verdade: cada pedido da tela, a ligação /ws, os endereços dos outros apps e o caminho para eles. A Ana
// administra; o Beto e o tablet da sala, não. As regras: tests/acesso.test.mjs.
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { marca } from "../rootfs/app/shared/acesso.js";
import { ate, fechar, ligar } from "./_servidor.mjs";

const NAO = { error: "Este módulo não está liberado para você.", codigo: "sem_acesso" };
const pagina = { id: "folha000001", block: "bloco000001", text: "Senha do portão: azul", created: 1, updated: 1 };
const dados = { blocks: [{ id: "bloco000001", name: "Casa", created: 1 }], pages: [pagina] };

describe("Quem abre este módulo, no servidor", () => {
  let c;
  before(async () => (c = await ligar(dados)));
  after(fechar);
  const pega = (rota, quem, mais = {}) => fetch(c.url + rota, { ...mais, headers: { ...mais.headers, "x-remote-user-id": quem } });
  const muda = async (quem, corpo) => {
    const r = await pega("/api/acesso", quem, { method: "POST", body: JSON.stringify(corpo) });
    return [r.status, await r.json()];
  };
  const caiu = (ws) => new Promise((ok) => ws.addEventListener("close", ok));

  it("nasce para a casa toda; fechado, quem não pode não recebe nada, e a tela aberta dele fecha na hora", async () => {
    const tablet = await c.tela("u-tablet").catch((e) => e); // sem pessoa na casa: a tela abre do mesmo jeito
    assert.equal(typeof tablet, "function");
    const beto = await c.tela("u-beto");
    assert.deepEqual(await (await pega("/api/acesso", "u-beto")).json(), { administra: false });
    assert.deepEqual(await muda("u-beto", { todos: false }), [403, { error: "Só quem administra escolhe quem abre o módulo." }]);

    const ouviu = [];
    tablet.ws.addEventListener("message", (m) => ouviu.push(JSON.parse(m.data)));
    const fechou = caiu(tablet.ws);
    const [st, e] = await muda("u-ana", { todos: false, quem: ["u-beto"] });
    assert.deepEqual([st, e.todos, e.logins.map((u) => [u.nome, u.pode])], [200, false, [["Ana", true], ["Beto", true], ["Tablet da sala", false]]]);
    await fechou;
    assert.deepEqual(ouviu.filter((m) => m.type !== "ha"), [{ type: "sem_acesso" }]);

    for (const [rota, mais] of [["/memoria.js"], ["/api/export/json"], ["/relatorio"], ["/api/acesso"], ["/api/import", { method: "POST", body: "{}" }], ["/api/acesso", { method: "POST", body: '{"todos":true}' }]]) {
      const r = await pega(rota, "u-tablet", mais);
      assert.deepEqual([r.status, await r.json()], [403, NAO], rota);
      assert.equal((await pega(rota, "u-que-saiu", mais)).status, 403, rota);
    }
    const r = await pega("/", "u-tablet");
    const t = await r.text();
    assert.deepEqual([r.status, t.includes(NAO.error), t.includes("memoria.js")], [403, true, false]);
    await assert.rejects(() => c.tela("u-tablet"), "a ligação é recusada");
    for (const quem of ["u-ana", "u-beto"]) assert.equal((await pega("/api/export/json", quem)).status, 200, quem);

    const ana = await c.tela("u-ana");
    await ana("page/save", { page: { ...pagina, text: "Senha do portão: verde" } });
    await ate(() => beto.avisos.find((a) => a.kind === "page"));
    assert.equal(ouviu.length, 1, "o tablet não ouve mais nada");
  });

  it("os endereços com chave dos outros apps continuam, e eles sabem quem abre", async () => {
    const j = JSON.parse(fs.readFileSync(path.join(c.share, "integracao.json"), "utf8"));
    const r = await fetch(`${c.url}/api/integracao/folhas`, { headers: { Authorization: `Bearer ${j.chave}`, "x-remote-user-id": "u-tablet" } });
    assert.equal(r.status, 200);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(c.share, "acesso.json"), "utf8")), { versao: 1, todos: false, quem: ["u-ana", "u-beto"].map(marca).sort() });
  });

  it("o caminho para outro app só vai para quem abre esse app", async () => {
    const poe = (app, nome, d) => {
      fs.mkdirSync(path.join(path.dirname(c.share), app), { recursive: true });
      fs.writeFileSync(path.join(path.dirname(c.share), app, nome), JSON.stringify(d));
    };
    for (const app of ["cronologia", "resolvia"]) poe(app, "integracao.json", { app, tela: `/api/hassio_ingress/${app}00000`, janela_com: ["nome", "data", "hora"] });
    poe("cronologia", "acesso.json", { versao: 1, todos: false, quem: [marca("u-ana")] });
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    const janelas = async (t) => Object.entries((await t("bootstrap")).gravar.janelas).filter(([, v]) => v).map(([k]) => k);
    assert.deepEqual([await janelas(ana), await janelas(beto)], [["cronologia", "resolvia"], ["resolvia"]]);
    await ana("settings/save", { app: { tour: true } });
    const dela = await ate(() => ana.avisos.find((a) => a.kind === "gravacoes"));
    const dele = await ate(() => beto.avisos.find((a) => a.kind === "gravacoes"));
    assert.ok(dela.janelas.cronologia && !dele.janelas.cronologia && dele.janelas.resolvia);
  });

  it("com o Home Assistant fora do ar, quem já podia segue entrando", async () => {
    await c.semHa();
    for (const quem of ["u-ana", "u-beto"]) assert.equal((await pega("/api/export/json", quem)).status, 200, quem);
    assert.equal((await pega("/api/export/json", "u-tablet")).status, 403);
    assert.equal(fs.existsSync(path.join(c.dir, "acesso.json")), true);
    assert.ok(!(await (await pega("/api/export/json", "u-ana")).text()).includes("u-beto"), "a escolha não vai no Exportar");
  });
});
