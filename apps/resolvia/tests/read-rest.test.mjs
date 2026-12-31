// ResolvIA: a mensagem comprida que a IA não leu até o fim. A revisão diz que faltou, e o Ler o resto junta o que vier, sem repetir. Tarefas inventadas.
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { click, text } from "./_lit.mjs";
import { dashboard } from "./_panel.mjs";
import { AddScreen } from "../frontend/src/screens/add.js";

class Panel extends AddScreen(dashboard().constructor) {}

function screen(answers) {
  const t = new Panel();
  t.asked = [];
  t._aiInfo = () => ({ ready: true, images: true });
  t.hass = {
    states: { "todo.casa": { state: "0", attributes: { friendly_name: "Casa", supported_features: 127 } } },
    entities: {},
    devices: {},
    resolvia: {
      extract: async (m) => {
        t.asked.push(m.text);
        t.photos = [...(t.photos || []), (m.images || []).length];
        const r = answers.shift();
        if (r instanceof Error) throw r;
        return { provider: "Claude", ...r };
      },
    },
    callWS: async () => ({ lists: {}, app: {} }),
  };
  t._items.set("todo.casa", []);
  t._openImport("todo.casa", "text");
  t._form.text = "leite\npão\ncafé";
  return t;
}
const waits = () => new Promise((r) => setTimeout(r, 5));
const names = (t) => t._form.items.map((i) => i.text);

describe("Ler o resto", () => {
  it("diz que faltou, lê o fim e junta sem repetir; sem mais nada, o botão sai", async () => {
    const t = screen([{ items: ["Leite"], resto: "pão\ncafé" }, { items: ["Leite", "Pão", "Café"] }]);
    t._readText();
    await waits();
    assert.deepEqual([t._form.step, names(t)], ["review", ["Leite"]]);
    assert.match(text(t._renderImportSheet()), /A IA parou no meio: falta ler o fim da mensagem\.\s*Ler o resto/);
    click(t._renderImportSheet(), "Ler o resto");
    assert.equal(t._form.step, "loading");
    await waits();
    assert.deepEqual([t.asked, names(t)], [["leite\npão\ncafé", "pão\ncafé"], ["Leite", "Pão", "Café"]]);
    assert.doesNotMatch(text(t._renderImportSheet()), /Ler o resto|parou no meio/);
  });

  it("o fim sem nada para adicionar, e a IA que não responde: separa por linhas, e nada se perde", async () => {
    const t = screen([{ items: ["Leite"], resto: "tchau" }, { items: [] }]);
    t._readText();
    await waits();
    await t._readRest();
    assert.deepEqual([names(t), t._form.rest, t._form.step], [["Leite"], null, "review"]);
    const o = screen([{ items: ["Leite"], resto: "pão\ncafé" }, new Error("x")]);
    o._readText();
    await waits();
    await o._readRest();
    assert.deepEqual([names(o), o._form.rest], [["Leite", "Pão", "Café"], null]);
    assert.match(o._form.note, /A IA não respondeu, então separei por linhas/);
  });

  it("o Cancelar no meio: a revisão ainda diz que falta o fim da mensagem, e o botão continua", async () => {
    let late;
    const t = screen([{ items: ["Leite"], resto: "pão\ncafé" }, new Promise((ok) => (late = ok)), { items: ["Pão"] }]);
    t._readText();
    await waits();
    click(t._renderImportSheet(), "Ler o resto");
    click(t._renderImportSheet(), "Cancelar");
    late({ items: ["Tarde"] });
    await waits();
    assert.deepEqual([t._form.step, names(t), t._form.rest.text], ["review", ["Leite"], "pão\ncafé"]);
    assert.match(text(t._renderImportSheet()), /A IA parou no meio: falta ler o fim da mensagem\.\s*Ler o resto/);
    await t._readRest();
    assert.deepEqual([names(t), t._form.rest], [["Leite", "Pão"], null]);
  });

  it("as fotos que faltaram vão de novo, só elas; e a leitura que falha não perde quais são", async () => {
    const t = screen([{ items: ["Leite"], fotos_resto: 7 }, new Error("x"), { items: ["Pão"] }]);
    t._form.text = "";
    t._runExtract({ images: Array.from({ length: 13 }, () => ({ data: "x", mime: "image/jpeg" })) });
    await waits();
    assert.match(text(t._renderImportSheet()), /A IA parou no meio: faltam ler 7 fotos\.\s*Ler o resto/);
    await t._readRest();
    assert.deepEqual([names(t), t._form.rest.images.length, t._form.step], [["Leite"], 7, "review"]);
    assert.match(text(t._renderImportSheet()), /Ler o resto/);
    await t._readRest();
    assert.deepEqual([names(t), t._form.rest, t.photos], [["Leite", "Pão"], null, [13, 7, 7]]);
  });
});
