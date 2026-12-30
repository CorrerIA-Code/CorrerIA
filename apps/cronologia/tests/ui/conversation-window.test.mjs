// Dentro do CorrerIA, com a Conversa aberta (fixada ou não), as janelas no lugar livre à esquerda dela (o _chatSide do wall-panel.js e o CSS da .sheet),
// e os botões da ficha da rotina do mesmo tamanho naquele lugar mais estreito.
import "../_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "../_source.mjs";
import { PanelMixin, CHAT_SLACK } from "../../frontend/src/screens/now/wall-panel.js";

const read = (f) => readFileSync(new URL(`../../frontend/src/${f}`, import.meta.url), "utf8").replace(/\s+/g, " ");

/** O app só com o que o _chatSide usa: os atributos, o style e a folha das Anotações embaixo da Conversa. */
class App extends PanelMixin(class {}) {
  constructor(memos = []) {
    super();
    this.attrs = new Set();
    this.props = new Map();
    this.style = { setProperty: (k, v) => this.props.set(k, v), removeProperty: (k) => this.props.delete(k) };
    this.renderRoot = { querySelectorAll: (q) => (this.perguntou = q, memos.map((left) => ({ getBoundingClientRect: () => ({ left }) }))), querySelector: () => null };
  }
  toggleAttribute(n, on) {
    if (on) this.attrs.add(n);
    else this.attrs.delete(n);
  }
}

describe("1.191.0: as janelas ao lado da Conversa do CorrerIA", () => {
  it("com a Conversa aberta: o chat-lado e o --chat-livre, da borda esquerda dela até a direita da página, com o respiro", () => {
    const a = new App();
    a._chatSide({ left: 1300, width: 600 }, 1920);
    assert.ok(a.attrs.has("chat-lado"));
    assert.equal(a.props.get("--chat-livre"), `${1920 - 1300 + CHAT_SLACK}px`);
    assert.equal(a.perguntou, "#lugar-conversa ~ .full-memo", "a folha das Anotações embaixo dela");
    // a folha embaixo, mais à esquerda: o lugar livre acaba nela
    const b = new App([1250]);
    b._chatSide({ left: 1300, width: 600 }, 1920);
    assert.equal(b.props.get("--chat-livre"), `${1920 - 1250 + CHAT_SLACK}px`);
  });
  it("sem a Conversa (ou sem largura), nada: as janelas como sempre", () => {
    const a = new App();
    a._chatSide({ left: 1300, width: 600 }, 1920);
    a._chatSide(null, 1920);
    assert.ok(!a.attrs.has("chat-lado"));
    assert.equal(a.props.has("--chat-livre"), false);
    a._chatSide({ left: 0, width: 0 });
    assert.ok(!a.attrs.has("chat-lado"));
    // sem a largura dada, a da janela (aqui, a do teste)
    globalThis.innerWidth = 1600;
    a._chatSide({ left: 1000, width: 500 });
    assert.equal(a.props.get("--chat-livre"), `${600 + CHAT_SLACK}px`);
  });
  it("o _tellChatSlot passa o lugar da Conversa (e o nenhum) para o _chatSide", () => {
    const a = new App();
    a._embedChat = true;
    const seenItems = [];
    a._chatSide = (r) => seenItems.push(r);
    a._tellChatSlot();
    const slot = { getBoundingClientRect: () => ({ left: 900, top: 80, width: 500, height: 700 }) };
    a.renderRoot.querySelector = () => slot;
    a._tellChatSlot();
    assert.deepEqual(seenItems, [null, { left: 900, top: 80, width: 500, height: 700 }]);
  });
  it("o CSS: a .sheet entre a borda esquerda e a Conversa; a larga com a largura do lugar livre", () => {
    const s = read("styles.js");
    assert.match(s, /:host\(\[chat-lado\]\) \.sheet \{ left: 0; right: var\(--chat-livre, 0px\); \}/);
    assert.match(s, /:host\(\[chat-lado\]\) \.sheet\.larga \{ max-width: min\(1280px, calc\(100vw - var\(--chat-livre, 0px\) - 48px\)\); \}/);
  });
  it("a ficha: o Quem fez em duas colunas de 50 px (o Todos também), Pular, Amanhã e Hoje iguais, Duplicar e Editar iguais, a lixeira quadrada", () => {
    const c = read("cal-styles.js");
    assert.match(c, /\.who-grid\.inline \{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); \}/);
    assert.match(c, /\.who-grid\.inline \.who-btn \{ flex-direction: row; justify-content: center; min-width: 0; min-height: 50px; padding: 0 10px;/);
    assert.match(c, /\.kind-later\.two \{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); \}/);
    assert.match(c, /\.kind-later\.three \{ grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); \}/);
    const s = read("styles.js");
    assert.match(s, /\.sheet-actions > \.btn:not\(\.danger\) \{ min-width: 0; \}/);
    assert.match(s, /\.sheet-actions > \.btn\.lixeira \{ width: 50px; padding: 0; \}/);
    assert.match(s, /\.sheet-actions > \.btn\.primary \{ border: 1\.5px solid transparent; \}/);
    assert.match(read("cronologia-app.js"), /<button class="btn danger lixeira" @click=\$\{\(\) => this\._askDelete\(e\)\} aria-label="Apagar">/);
  });
});
