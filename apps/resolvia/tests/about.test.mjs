// ResolvIA: o cartão Novidades da versão do Sobre (about.js, igual nos três em Lit) e o pedido dele ao servidor (o _loadNews do painel).
import { render, text } from "./_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { AiPanels } from "../frontend/src/shared/ai-panels.js";
import { ofPanel } from "./_panel.mjs";
import { aboutPage, newsItemsCard, PRODUCTS } from "../frontend/src/shared/about.js";

const v = (version, ...items) => ({ versao: version, itens: items });

describe("2.185.0 Sobre › Novidades da versão", () => {
  it("a de agora à vista, as de antes numa linha que dobra; sem elas, sem o cartão", () => {
    const with_ = (newsItems) => render(aboutPage({ app: "ResolvIA", version: "1.2.0", novidades: newsItems }));
    for (const nothingVal of [undefined, null, []]) assert.doesNotMatch(with_(nothingVal).html, /about-news/);
    const so = with_([v("1.2.0", "**Salvar**: fica à vista.", "Um ** sozinho")]).html;
    assert.match(so, /Novidades da versão<\/h2>/);
    assert.match(so, /Versão 1\.2\.0<\/h3>[\s\S]*<li><b>Salvar<\/b>: fica à vista\.<\/li>\s*<li>Um \*\* sozinho<\/li>/);
    assert.doesNotMatch(so, /Versões anteriores/, "só uma: nada para dobrar");
    const t = text(aboutPage({ app: "ResolvIA", version: "1.2.0", novidades: [v("1.2.0", "a"), v("1.1.0", "b"), v("1.0.0", "c")] }));
    assert.match(t, /desenvolvimento de softwares .*Novidades da versão Versão 1\.2\.0 a Versões anteriores Versão 1\.1\.0 b Versão 1\.0\.0 c Por que CorrerIA\?/);
    for (const [name] of PRODUCTS) assert.match(t, new RegExp(`${name.slice(0, -2)} ?${name.slice(-2)}`));
    assert.match(t, /Este módulo · v1\.2\.0/);
  });
  it("Versões anteriores: um toque mostra, outro esconde, e o leitor de tela sabe", () => {
    const { html, fns } = render(newsItemsCard([v("1.2.0", "a"), v("1.1.0", "b")]));
    assert.match(html, /class="news-before is-closed"[\s\S]*class="grouping-l" tabindex="-1" aria-expanded="false"/);
    const classes = new Set(["is-closed"]);
    const row = { parentElement: { classList: { toggle: (c) => (classes.has(c) ? (classes.delete(c), false) : (classes.add(c), true)) } }, setAttribute: (k, x) => (row[k] = x) };
    fns[0]({ currentTarget: row });
    assert.deepEqual([classes.size, row["aria-expanded"]], [0, "true"]);
    fns[0]({ currentTarget: row });
    assert.deepEqual([classes.has("is-closed"), row["aria-expanded"]], [true, "false"]);
  });
  it("pedidas ao abrir o Sobre, uma vez; o que não veio é pedido na próxima, sem aviso nenhum", async () => {
    const t = Object.assign(new (AiPanels(class {}))(), { desenhos: 0, requestUpdate: () => t.desenhos++ });
    await t._loadNews(); // antes da conexão: nada
    let requests = 0, failure = true;
    t.hass = { resolvia: {}, callWS: async (m) => ((requests++, assert.deepEqual(m, { type: "resolvia/novidades" })), failure ? Promise.reject(new Error("caiu")) : { versoes: [v("1.2.0", "a")] }) };
    await t._loadNews();
    assert.deepEqual([t._newsItems || null, t.desenhos], [null, 0]);
    failure = false;
    await t._loadNews();
    await t._loadNews();
    assert.deepEqual([t._newsItems[0].versao, requests, t.desenhos], ["1.2.0", 2, 1]);
    assert.match(ofPanel("updated"), /if \(changed\.has\("_path"\) && view\.name === "sobre"\) this\._loadNews\(\);/);
  });
});
