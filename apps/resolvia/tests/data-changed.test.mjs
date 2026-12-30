// tests: ResolvIA: uma ferramenta do CorrerIA que grava (as opções, os pontos, o cômodo, as fotos) avisa as telas abertas pelo
// resolvia/data/subscribe, e a tela lê de novo o que guarda, uma vez, 300 ms depois do último aviso (antes, só ao abrir o app).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
const body = (name) => {
  const m = new RegExp(String.raw`\n  ${name}\(\) \{([\s\S]*?)\n  \}`).exec(src);
  assert.ok(m, name);
  return new Function(m[1]);
};

describe("2.148.14: a tela aberta lê de novo quando o CorrerIA grava", () => {
  it("assina o resolvia/data/subscribe e lê tudo uma vez, 300 ms depois do último aviso", (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    const sign = body("_subscribeData");
    const haveChanged = body("_dataWasUpdated");
    const readSet = [];
    let notifies;
    let request;
    const app = {
      hass: {
        connection: {
          subscribeMessage: (f, m) => {
            notifies = f;
            request = m;
            return Promise.resolve(() => {});
          },
        },
      },
      _dataWasUpdated() {
        return haveChanged.call(this);
      },
      _loadPrefs: () => readSet.push("prefs"),
      _loadPoints: () => readSet.push("pontos"),
      _loadRooms: () => readSet.push("cômodos"),
      _loadExternal: () => readSet.push("quem faz"),
      _loadSteps: () => readSet.push("passos"),
      _loadFromTask: () => readSet.push("tempos"),
      _loadSheets: () => readSet.push("folhas"),
      _loadArrive: () => readSet.push("lugares"),
      _loadRepairs: () => readSet.push("consertos"),
      _loadPhotos: () => readSet.push("fotos"),
    };
    sign.call(app);
    assert.deepEqual(request, { type: "resolvia/data/subscribe" });
    assert.ok(app._dataUnsub instanceof Promise);
    notifies({ ferramenta: "editar_lista" });
    t.mock.timers.tick(200);
    notifies({ ferramenta: "mudar_opcoes" });
    t.mock.timers.tick(299);
    assert.deepEqual(readSet, [], "ainda chegando avisos: espera");
    t.mock.timers.tick(1);
    assert.deepEqual(readSet, ["prefs", "pontos", "cômodos", "quem faz", "passos", "tempos", "folhas", "lugares", "consertos", "fotos"], "uma vez só");
  });

  it("sem a conexão, nada; o servidor que não conhece o pedido dá null", async () => {
    const sign = body("_subscribeData");
    const without = {};
    sign.call(without);
    assert.equal(without._dataUnsub, undefined);
    const stale = { hass: { connection: { subscribeMessage: () => Promise.reject(new Error("unknown_command")) } } };
    sign.call(stale);
    assert.equal(await stale._dataUnsub, null);
  });

  it("o painel assina junto com as repetições e desfaz ao sair", () => {
    assert.match(src, /if \(!this\._dataUnsub && this\.isConnected\) this\._subscribeData\(\);/);
    assert.match(src, /if \(this\._dataUnsub\) this\._dataUnsub\.then\(\(f\) => f && f\(\)\)\.catch\(\(\) => \{\}\);/);
    assert.match(src, /clearTimeout\(this\._dadosTimer\);\n  \}/);
  });
});
