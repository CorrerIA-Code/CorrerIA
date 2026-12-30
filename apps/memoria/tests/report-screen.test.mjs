// O Relatório numa tela do app (frontend/src/shared/report-screen.js, igual no ResolvIA): o <rel-corpo> põe a parte que o servidor
// fez num Shadow DOM só dela, o Baixar PDF baixa pela página de cima (o app do Home Assistant no Android), o nome do
// arquivo leva o dia, as escolhas e os emojis que faltam vêm no <main>, e o app desenha esses emojis num canvas.
// Uma página de mentira, mínima, posta antes do import (o arquivo procura o HTMLElement e o customElements ao carregar).
import { test, afterEach } from "node:test";
import assert from "node:assert/strict";

const defined = new Map();
globalThis.HTMLElement = class {
  attachShadow(o) {
    this.shadowRoot = { mode: o.mode, innerHTML: "", trocas: 0 };
    let html = "";
    Object.defineProperty(this.shadowRoot, "innerHTML", {
      get: () => html,
      set: (v) => {
        html = v;
        this.shadowRoot.trocas++;
      },
    });
    return this.shadowRoot;
  }
};
globalThis.customElements = { get: (n) => defined.get(n), define: (n, c) => defined.set(n, c) };
const { ReportBody, downloadAtTop, nameOfDay, partData, drawEmojis } = await import("../frontend/src/shared/report-screen.js");

const stored = { window: globalThis.window, document: globalThis.document, MouseEvent: globalThis.MouseEvent };
afterEach(() => Object.assign(globalThis, stored));

test("o <rel-corpo> é registrado uma vez e põe o relatório no Shadow DOM dele, sem desenhar de novo o mesmo", () => {
  assert.equal(defined.get("rel-corpo"), ReportBody);
  const el = new ReportBody();
  assert.equal(el.html, "", "vazio antes de receber");
  el.html = "<style>h1{}</style><main><h1>Relatório de blocos</h1></main>";
  assert.equal(el.shadowRoot.mode, "open");
  assert.equal(el.shadowRoot.innerHTML, "<style>h1{}</style><main><h1>Relatório de blocos</h1></main>");
  assert.equal(el.html, "<style>h1{}</style><main><h1>Relatório de blocos</h1></main>");
  el.html = "<style>h1{}</style><main><h1>Relatório de blocos</h1></main>";
  assert.equal(el.shadowRoot.trocas, 1, "o mesmo texto não desenha de novo");
  el.html = null;
  assert.equal(el.shadowRoot.innerHTML, "");
  assert.equal(el.html, "");
  el.html = undefined;
  assert.equal(el.shadowRoot.trocas, 2);
});

/** Uma página de cima de mentira: o link criado, o clique e se saiu da página depois. */
function topPage() {
  const doc = {
    criados: [],
    body: {
      filhos: [],
      appendChild(l) {
        this.filhos.push(l);
      },
      removeChild(l) {
        this.filhos = this.filhos.filter((x) => x !== l);
      },
    },
    createElement(tag) {
      const l = { tag, style: {}, cliques: [], dispatchEvent(ev) {
        this.cliques.push(ev.type);
        this.naPagina = doc.body.filhos.includes(this);
      } };
      doc.criados.push(l);
      return l;
    },
  };
  globalThis.MouseEvent = class {
    constructor(type) {
      this.type = type;
    }
  };
  globalThis.window = { top: { document: doc } };
  return doc;
}

test("Baixar PDF: o link vai para a página de cima, com o nome do arquivo, e o clique daqui não segue", () => {
  const doc = topPage();
  let hasStopped = 0;
  const a = { href: "https://casa.local/api/hassio_ingress/x/relatorio.pdf", getAttribute: (k) => (k === "download" ? "memoria-2026-12-01.pdf" : null) };
  assert.equal(downloadAtTop({ currentTarget: a, preventDefault: () => hasStopped++ }), true);
  const [l] = doc.criados;
  assert.equal(l.tag, "a");
  assert.equal(l.href, a.href);
  assert.equal(l.download, "memoria-2026-12-01.pdf");
  assert.equal(l.target, "_blank");
  assert.equal(l.style.display, "none");
  assert.deepEqual(l.cliques, ["click"]);
  assert.equal(l.naPagina, true, "clicado já na página");
  assert.deepEqual(doc.body.filhos, [], "e tirado depois");
  assert.equal(hasStopped, 1);
  // sem o download no link: o nome fica com o navegador
  const without = { href: "/relatorio.pdf", getAttribute: () => null };
  assert.equal(downloadAtTop({ currentTarget: without, preventDefault() {} }), true);
  assert.equal(doc.criados[1].download, "");
});

test("Baixar PDF: sem o link, sem endereço ou noutra origem (a página de cima não deixa), o link baixa como sempre", () => {
  topPage();
  assert.equal(downloadAtTop(null), false);
  assert.equal(downloadAtTop({}), false);
  assert.equal(downloadAtTop({ currentTarget: { href: "" } }), false);
  let hasStopped = 0;
  globalThis.window = {
    get top() {
      throw new Error("SecurityError: outra origem");
    },
  };
  assert.equal(downloadAtTop({ currentTarget: { href: "/r.pdf", getAttribute: () => null }, preventDefault: () => hasStopped++ }), false);
  assert.equal(hasStopped, 0);
});

test("o nome do arquivo leva o dia: pendencias-2026-03-04.pdf", () => {
  assert.equal(nameOfDay("memoria", new Date(2026, 2, 4, 23, 59)), "memoria-2026-03-04.pdf");
  assert.equal(nameOfDay("memoria", new Date(2026, 11, 25)), "memoria-2026-12-25.pdf");
  const today = new Date();
  assert.equal(nameOfDay("x"), `x-${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}.pdf`);
});

test("as escolhas e os emojis que faltam vêm no <main>, com as entidades do HTML desfeitas", () => {
  const esc = (o) => JSON.stringify(o).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/'/g, "&#39;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const choices = { categoria: "Casa & Jardim", bloco: "<Mercado> d'Ana", blocos: [{ id: "b1", nome: "Mercado" }] };
  const part = `<style>main{}</style><main class="rel" data-escolhas="${esc(choices)}" data-faltam="${esc(["🍕", "🎉"])}"><h1>Relatório</h1></main>`;
  assert.deepEqual(partData(part), { escolhas: choices, faltam: ["🍕", "🎉"] });
  // sem <main>, sem os dados ou com um JSON quebrado: o vazio de cada um
  assert.deepEqual(partData("<p>erro</p>"), { escolhas: null, faltam: [] });
  assert.deepEqual(partData(null), { escolhas: null, faltam: [] });
  assert.deepEqual(partData("<main>sem dados</main>"), { escolhas: null, faltam: [] });
  assert.deepEqual(partData('<main data-escolhas="{quebrado" data-faltam="[1,">'), { escolhas: null, faltam: [] });
});

/** Um canvas de mentira: cada emoji pinta (ou não) um pixel, e o que foi pedido ao contexto fica guardado. */
function fakeCanvas(paint) {
  const requests = [];
  globalThis.document = {
    createElement(tag) {
      assert.equal(tag, "canvas");
      const c = {
        getContext(kind, op) {
          requests.push(["contexto", kind, op.willReadFrequently, c.width, c.height]);
          let current = "";
          return {
            clearRect: (...a) => requests.push(["limpa", ...a]),
            fillText: (t, x, y) => {
              current = t;
              requests.push(["escreve", t, x, y]);
            },
            getImageData: (x, y, w, h) => {
              const data = new Uint8ClampedArray(w * h * 4);
              const a = paint[current];
              if (a != null) data.set([20, 26, 34, a], 4 * 100);
              return { data };
            },
          };
        },
      };
      return c;
    },
  };
  return requests;
}

test("os emojis do PDF: o app desenha 48 × 48 os que faltam e manda os bytes; o que não aparece no aparelho fica de fora", () => {
  const requests = fakeCanvas({ "🍕": 255, "🎉": 5 });
  const g = drawEmojis(["🍕", "🎉", "🙂"]);
  assert.deepEqual(Object.keys(g), ["🍕"], "o 🎉 quase transparente (5) e o 🙂 sem pixel nenhum não vão");
  const bytes = Buffer.from(g["🍕"], "base64");
  assert.equal(bytes.length, 48 * 48 * 4);
  assert.deepEqual([...bytes.subarray(400, 404)], [20, 26, 34, 255]);
  assert.deepEqual(requests[0], ["contexto", "2d", true, 48, 48]);
  assert.deepEqual(requests.filter((p) => p[0] === "escreve").map((p) => p.slice(1)), [["🍕", 24, 26], ["🎉", 24, 26], ["🙂", 24, 26]]);
  assert.equal(requests.filter((p) => p[0] === "limpa").length, 3);
  // nada a desenhar
  assert.deepEqual(drawEmojis(null), {});
  assert.deepEqual(drawEmojis([]), {});
});

test("os emojis do PDF: sem canvas (um aparelho que não deixa), nada vai, e o PDF sai como antes", () => {
  globalThis.document = {
    createElement: () => ({ getContext: () => null }),
  };
  assert.deepEqual(drawEmojis(["🍕"]), {});
  globalThis.document = undefined;
  assert.deepEqual(drawEmojis(["🍕"]), {});
});
