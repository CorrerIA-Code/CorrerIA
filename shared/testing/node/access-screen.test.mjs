// frontend/src/shared/access.js (igual nos três apps em Lit): o cartão Quem abre este app, das Opções. Só quem administra vê; a escolha
// aparece no toque, com o Desfazer; e a tela de quem perde o acesso vira a página do aviso. Casa inventada.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { Host, click, controls, render, text } from "./_lit.mjs";

const { ACCESS_RELOAD_MS, AccessMixin, accessStyles, checkAccess, requestAccess } = await import("../frontend/src/shared/access.js");

const HOME = () => ({
  administra: true,
  todos: true,
  logins: [["u-ana", "Ana", true], ["u-beto", "Beto", false], ["u-tablet", "Tablet da sala", false]].map(([id, name, admin]) => ({ id, nome: name, admin, pode: admin })),
});
const yields = () => new Promise((r) => setImmediate(r));

class Screen extends AccessMixin(Host, "App") {
  constructor(home = HOME()) {
    super();
    Object.assign(this, { casa: home, dela: true, pedidos: [], falha: null });
  }
  _manages() {
    return this.dela;
  }
  async _accessCall(body) {
    this.pedidos.push(body);
    if (this.falha) throw this.falha;
    if (body) {
      if ("todos" in body) this.casa.todos = body.todos;
      if (body.quem) this.casa.logins.forEach((u) => (u.pode = u.admin || body.quem.includes(u.id)));
    }
    return structuredClone(this.casa);
  }
  async aberta() {
    this._renderAccess();
    await yields();
    return this;
  }
}
const markedItems = (t) => controls(t._renderAccess()).filter((c) => /aria-pressed="true"/.test(c.attrs)).map((c) => c.text);

describe("Quem abre este módulo: o cartão", () => {
  it("só quem administra vê", async () => {
    const t = new Screen();
    t.dela = false;
    assert.equal(text(t._renderAccess()), "");
    assert.deepEqual(t.pedidos, []);
    assert.equal(text((await new Screen({ administra: false }).aberta())._renderAccess()), "", "o servidor é quem sabe");
  });

  it("espera, mostra e lê de novo só depois de meio minuto", async () => {
    const t = new Screen();
    assert.match(text(t._renderAccess()), /Quem abre este módulo Procurando os logins da casa…/);
    await yields();
    assert.deepEqual(controls(t._renderAccess()).map((c) => c.text), ["Todos da casa", "Só alguns"]);
    assert.deepEqual(markedItems(t), ["Todos da casa"]);
    assert.ok(!text(t._renderAccess()).includes("Quem pode abrir"));
    assert.equal(t.pedidos.length, 1);
    t._accessLoad(t._acessoAt + ACCESS_RELOAD_MS);
    assert.equal(t.pedidos.length, 2);
  });

  it("a escolha aparece no toque, grava e tem o Desfazer; quem administra fica marcado e travado", async () => {
    const t = await new Screen().aberta();
    const isGoing = click(t._renderAccess(), "Só alguns");
    assert.deepEqual(markedItems(t), ["Só alguns", "Ana"], "antes da resposta");
    await isGoing;
    assert.match(text(t._renderAccess()), /Quem pode abrir Ana Beto Tablet da sala Quem administra sempre abre\. Os outros veem só um aviso, sem nenhum dado\.$/);
    const ana = controls(t._renderAccess()).find((c) => c.text === "Ana");
    assert.match(ana.attrs, /disabled/);
    await click(t._renderAccess(), "Beto");
    assert.deepEqual(markedItems(t), ["Só alguns", "Ana", "Beto"]);
    await click(t._renderAccess(), "Tablet da sala");
    await click(t._renderAccess(), "Beto");
    await click(t._renderAccess(), "Só alguns"); // já estava
    assert.deepEqual(t.pedidos.slice(1), [{ todos: false }, { quem: ["u-beto"] }, { quem: ["u-beto", "u-tablet"] }, { quem: ["u-tablet"] }]);
    assert.deepEqual(t.toasts, ["Só quem você escolher abre o App", "Beto abre o App", "Tablet da sala abre o App", "Beto não abre mais o App"]);
    assert.equal(t.undos.at(-1).label, "Desfazer");
    await t.undos.at(-1).run();
    assert.deepEqual(t.pedidos.at(-1), { todos: false, quem: ["u-beto", "u-tablet"] });
    assert.deepEqual([t.toasts.at(-1), t.undos.at(-1)], ["Desfeito", null]);
    await click(t._renderAccess(), "Todos da casa");
    assert.equal(t.toasts.at(-1), "Todos da casa abrem o App");
  });

  it("dois toques seguidos: os pedidos vão em fila, e a tela fica com o último", async () => {
    const t = await new Screen({ ...HOME(), todos: false }).aberta();
    const [a, b] = [click(t._renderAccess(), "Beto"), click(t._renderAccess(), "Tablet da sala")];
    assert.deepEqual(markedItems(t), ["Só alguns", "Ana", "Beto", "Tablet da sala"]);
    await a;
    assert.deepEqual(markedItems(t), ["Só alguns", "Ana", "Beto", "Tablet da sala"], "a resposta do primeiro não desmarca o segundo");
    await b;
    assert.deepEqual(markedItems(t), ["Só alguns", "Ana", "Beto", "Tablet da sala"]);
  });

  it("o que não deu: a frase, e a tela volta ao que era", async () => {
    const t = await new Screen().aberta();
    t.falha = Object.assign(new Error("Só quem administra escolhe quem abre o módulo."), { status: 403 });
    await click(t._renderAccess(), "Só alguns");
    assert.deepEqual([t.toasts, t.undos], [[t.falha.message], [null]]);
    assert.deepEqual(markedItems(t), ["Todos da casa"]);
  });

  it("dois toques seguidos que não deram: a tela volta ao que está gravado", async () => {
    const t = await new Screen({ ...HOME(), todos: false }).aberta();
    t.falha = new Error("O Home Assistant não respondeu.");
    await Promise.all([click(t._renderAccess(), "Beto"), click(t._renderAccess(), "Tablet da sala")]);
    assert.deepEqual(markedItems(t), ["Só alguns", "Ana"]);
    t.falha = null;
    await click(t._renderAccess(), "Beto");
    assert.deepEqual(markedItems(t), ["Só alguns", "Ana", "Beto"]);
  });

  it("os logins que não vieram: o motivo e o Tentar de novo", async () => {
    const t = new Screen();
    t.falha = new TypeError("Failed to fetch");
    await t.aberta();
    const readData = text(t._renderAccess());
    assert.ok(readData.startsWith("Quem abre este módulo ") && readData.endsWith(" Tentar de novo") && !readData.includes("fetch"), readData);
    t.falha = null;
    await click(t._renderAccess(), "Tentar de novo");
    assert.deepEqual(markedItems(t), ["Todos da casa"]);
  });

  it("as regras de estilo ficam só no cartão", () => {
    for (const l of accessStyles.trim().split("\n")) assert.match(l.trim(), /^(@media \([^{]*\{ )?#quem-abre /);
    assert.match(render(new Screen()._renderAccess()).html, /id="quem-abre"/);
  });
});

describe("Quem abre este módulo: os pedidos da tela", () => {
  let requests, response, reloaded;
  beforeEach(() => {
    requests = [];
    reloaded = 0;
    globalThis.location = { href: "http://casa.local:8123/api/hassio_ingress/abc/", reload: () => reloaded++ };
    globalThis.fetch = async (url, op) => (requests.push([String(url), op.method || "GET", op.body]), response);
  });
  const comes = (status, d) => (response = { ok: status < 400, status, json: async () => (d === undefined ? JSON.parse("<") : d) });

  it("lê e muda no mesmo endereço, dentro do Ingress", async () => {
    comes(200, { administra: true });
    assert.deepEqual(await requestAccess(), { administra: true });
    await requestAccess({ todos: false });
    const url = "http://casa.local:8123/api/hassio_ingress/abc/api/acesso";
    assert.deepEqual(requests, [[url, "GET", undefined], [url, "POST", '{"todos":false}']]);
    comes(503, { error: "Espere um pouco." });
    await assert.rejects(requestAccess(), (e) => e.message === "Espere um pouco." && e.status === 503);
    comes(502);
    await assert.rejects(requestAccess(), (e) => e.message === "" && e.status === 502);
  });

  it("a ligação que não abre: só a recusa do app recarrega a página", async () => {
    for (const [status, d, times] of [[200, { administra: false }, 0], [503, { error: "x", codigo: "sem_acesso" }, 0], [403, { error: "x" }, 0], [403, { error: "x", codigo: "sem_acesso" }, 1]]) {
      comes(status, d);
      await checkAccess();
      assert.equal(reloaded, times, JSON.stringify([status, d]));
    }
  });
});
