// frontend/src/shared/acesso.js (igual nos três apps em Lit): o cartão Quem abre este app, das Opções. Só quem administra vê; a escolha
// aparece no toque, com o Desfazer; e a tela de quem perde o acesso vira a página do aviso. Casa inventada.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { Host, click, controls, render, text } from "./_lit.mjs";

const { ACESSO_RELER_MS, AcessoMixin, acessoStyles, conferirAcesso, pedirAcesso } = await import("../frontend/src/shared/acesso.js");

const CASA = () => ({
  administra: true,
  todos: true,
  logins: [["u-ana", "Ana", true], ["u-beto", "Beto", false], ["u-tablet", "Tablet da sala", false]].map(([id, nome, admin]) => ({ id, nome, admin, pode: admin })),
});
const cede = () => new Promise((r) => setImmediate(r));

class Tela extends AcessoMixin(Host, "App") {
  constructor(casa = CASA()) {
    super();
    Object.assign(this, { casa, dela: true, pedidos: [], falha: null });
  }
  _administra() {
    return this.dela;
  }
  async _acessoCall(corpo) {
    this.pedidos.push(corpo);
    if (this.falha) throw this.falha;
    if (corpo) {
      if ("todos" in corpo) this.casa.todos = corpo.todos;
      if (corpo.quem) this.casa.logins.forEach((u) => (u.pode = u.admin || corpo.quem.includes(u.id)));
    }
    return structuredClone(this.casa);
  }
  async aberta() {
    this._renderAcesso();
    await cede();
    return this;
  }
}
const marcados = (t) => controls(t._renderAcesso()).filter((c) => /aria-pressed="true"/.test(c.attrs)).map((c) => c.text);

describe("Quem abre este módulo: o cartão", () => {
  it("só quem administra vê", async () => {
    const t = new Tela();
    t.dela = false;
    assert.equal(text(t._renderAcesso()), "");
    assert.deepEqual(t.pedidos, []);
    assert.equal(text((await new Tela({ administra: false }).aberta())._renderAcesso()), "", "o servidor é quem sabe");
  });

  it("espera, mostra e lê de novo só depois de meio minuto", async () => {
    const t = new Tela();
    assert.match(text(t._renderAcesso()), /Quem abre este módulo Procurando os logins da casa…/);
    await cede();
    assert.deepEqual(controls(t._renderAcesso()).map((c) => c.text), ["Todos da casa", "Só alguns"]);
    assert.deepEqual(marcados(t), ["Todos da casa"]);
    assert.ok(!text(t._renderAcesso()).includes("Quem pode abrir"));
    assert.equal(t.pedidos.length, 1);
    t._acessoLoad(t._acessoAt + ACESSO_RELER_MS);
    assert.equal(t.pedidos.length, 2);
  });

  it("a escolha aparece no toque, grava e tem o Desfazer; quem administra fica marcado e travado", async () => {
    const t = await new Tela().aberta();
    const indo = click(t._renderAcesso(), "Só alguns");
    assert.deepEqual(marcados(t), ["Só alguns", "Ana"], "antes da resposta");
    await indo;
    assert.match(text(t._renderAcesso()), /Quem pode abrir Ana Beto Tablet da sala Quem administra sempre abre\. Os outros veem só um aviso, sem nenhum dado\.$/);
    const ana = controls(t._renderAcesso()).find((c) => c.text === "Ana");
    assert.match(ana.attrs, /disabled/);
    await click(t._renderAcesso(), "Beto");
    assert.deepEqual(marcados(t), ["Só alguns", "Ana", "Beto"]);
    await click(t._renderAcesso(), "Tablet da sala");
    await click(t._renderAcesso(), "Beto");
    await click(t._renderAcesso(), "Só alguns"); // já estava
    assert.deepEqual(t.pedidos.slice(1), [{ todos: false }, { quem: ["u-beto"] }, { quem: ["u-beto", "u-tablet"] }, { quem: ["u-tablet"] }]);
    assert.deepEqual(t.toasts, ["Só quem você escolher abre o App", "Beto abre o App", "Tablet da sala abre o App", "Beto não abre mais o App"]);
    assert.equal(t.undos.at(-1).label, "Desfazer");
    await t.undos.at(-1).run();
    assert.deepEqual(t.pedidos.at(-1), { todos: false, quem: ["u-beto", "u-tablet"] });
    assert.deepEqual([t.toasts.at(-1), t.undos.at(-1)], ["Desfeito", null]);
    await click(t._renderAcesso(), "Todos da casa");
    assert.equal(t.toasts.at(-1), "Todos da casa abrem o App");
  });

  it("dois toques seguidos: os pedidos vão em fila, e a tela fica com o último", async () => {
    const t = await new Tela({ ...CASA(), todos: false }).aberta();
    const [a, b] = [click(t._renderAcesso(), "Beto"), click(t._renderAcesso(), "Tablet da sala")];
    assert.deepEqual(marcados(t), ["Só alguns", "Ana", "Beto", "Tablet da sala"]);
    await a;
    assert.deepEqual(marcados(t), ["Só alguns", "Ana", "Beto", "Tablet da sala"], "a resposta do primeiro não desmarca o segundo");
    await b;
    assert.deepEqual(marcados(t), ["Só alguns", "Ana", "Beto", "Tablet da sala"]);
  });

  it("o que não deu: a frase, e a tela volta ao que era", async () => {
    const t = await new Tela().aberta();
    t.falha = Object.assign(new Error("Só quem administra escolhe quem abre o módulo."), { status: 403 });
    await click(t._renderAcesso(), "Só alguns");
    assert.deepEqual([t.toasts, t.undos], [[t.falha.message], [null]]);
    assert.deepEqual(marcados(t), ["Todos da casa"]);
  });

  it("os logins que não vieram: o motivo e o Tentar de novo", async () => {
    const t = new Tela();
    t.falha = new TypeError("Failed to fetch");
    await t.aberta();
    const lido = text(t._renderAcesso());
    assert.ok(lido.startsWith("Quem abre este módulo ") && lido.endsWith(" Tentar de novo") && !lido.includes("fetch"), lido);
    t.falha = null;
    await click(t._renderAcesso(), "Tentar de novo");
    assert.deepEqual(marcados(t), ["Todos da casa"]);
  });

  it("as regras de estilo ficam só no cartão", () => {
    for (const l of acessoStyles.trim().split("\n")) assert.match(l.trim(), /^(@media \([^{]*\{ )?#quem-abre /);
    assert.match(render(new Tela()._renderAcesso()).html, /id="quem-abre"/);
  });
});

describe("Quem abre este módulo: os pedidos da tela", () => {
  let pedidos, resposta, recarregou;
  beforeEach(() => {
    pedidos = [];
    recarregou = 0;
    globalThis.location = { href: "http://casa.local:8123/api/hassio_ingress/abc/", reload: () => recarregou++ };
    globalThis.fetch = async (url, op) => (pedidos.push([String(url), op.method || "GET", op.body]), resposta);
  });
  const vem = (status, d) => (resposta = { ok: status < 400, status, json: async () => (d === undefined ? JSON.parse("<") : d) });

  it("lê e muda no mesmo endereço, dentro do Ingress", async () => {
    vem(200, { administra: true });
    assert.deepEqual(await pedirAcesso(), { administra: true });
    await pedirAcesso({ todos: false });
    const url = "http://casa.local:8123/api/hassio_ingress/abc/api/acesso";
    assert.deepEqual(pedidos, [[url, "GET", undefined], [url, "POST", '{"todos":false}']]);
    vem(503, { error: "Espere um pouco." });
    await assert.rejects(pedirAcesso(), (e) => e.message === "Espere um pouco." && e.status === 503);
    vem(502);
    await assert.rejects(pedirAcesso(), (e) => e.message === "" && e.status === 502);
  });

  it("a ligação que não abre: só a recusa do app recarrega a página", async () => {
    for (const [status, d, vezes] of [[200, { administra: false }, 0], [503, { error: "x", codigo: "sem_acesso" }, 0], [403, { error: "x" }, 0], [403, { error: "x", codigo: "sem_acesso" }, 1]]) {
      vem(status, d);
      await conferirAcesso();
      assert.equal(recarregou, vezes, JSON.stringify([status, d]));
    }
  });
});
