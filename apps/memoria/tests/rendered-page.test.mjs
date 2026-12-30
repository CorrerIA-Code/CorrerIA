// A receita de uma página que só se monta num navegador, pelo Leitor de página do CorrerIA: só quando a leitura simples veio em branco, e a frase que diz onde
// ligar. O site e a Central do CorrerIA são de mentira.
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { after, describe, it } from "node:test";
import { needsBrowser, renderedPage } from "../rootfs/app/integrations/rendered-page.js";
import { readRecipe } from "../rootfs/app/services/recipe.js";
import { readCentral } from "../rootfs/app/shared/correria.js";
import { tmpDir } from "./_helpers.mjs";
import { close, enable } from "./_server.mjs";

const SHELL = '<html><body><div id="root"></div><script src="/app.js"></script></body></html>';
const RECIPE = `<script type="application/ld+json">${JSON.stringify({ "@type": "Recipe", name: "Bolo de fubá", recipeIngredient: ["2 xícaras de fubá", "3 ovos"], recipeInstructions: ["Misture tudo.", "Asse por 40 minutos."] })}</script>`;
const TURN_ON = "Essa página só aparece num navegador. No CorrerIA, ligue Mais › Configurações › Integrações › Leitor de página.";

/** Um servidor neste computador: {url, asked, close}. answer(req, body) → [status, corpo]. */
async function serve(answer) {
  const asked = [];
  const server = http.createServer((req, res) => {
    let body = "";
    req.on("data", (c) => (body += c));
    req.on("end", () => {
      asked.push([req.url, req.headers["x-app"], body]);
      const [status, text, type = "text/html"] = answer(req, body);
      res.writeHead(status, { "content-type": type });
      res.end(text);
    });
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  return { url: `http://127.0.0.1:${server.address().port}`, asked, close: () => new Promise((ok) => server.close(ok)) };
}

describe("a página que veio em branco", () => {
  it("só os scripts, ou quase nada à vista", () => {
    assert.equal(needsBrowser(SHELL), true);
    assert.equal(needsBrowser(`<noscript>${"Ligue o JavaScript. ".repeat(60)}</noscript><p>Carregando…</p><script>x</script>`), true);
    assert.equal(needsBrowser(`<p>${"Uma página de verdade. ".repeat(40)}</p><script>x</script>`), false);
    assert.equal(needsBrowser("<p>Curta, sem script.</p>"), false);
    assert.equal(needsBrowser(null), false);
  });
  it("vai ao navegador antes da IA, e só ela", async () => {
    const asked = [];
    const browser = async (url) => (asked.push(url), { url: "https://site.exemplo/bolo", html: RECIPE });
    const src = (html) => ({ html: async () => ({ url: "https://site.exemplo/p", html }) });
    const r = await readRecipe("site.exemplo", { paginas: src(SHELL), navegador: browser });
    assert.deepEqual([r.titulo, r.passos, r.site, asked], ["Bolo de fubá", 2, "site.exemplo", ["https://site.exemplo/p"]]);
    await readRecipe("site.exemplo", { paginas: src(RECIPE), navegador: browser });
    await readRecipe("site.exemplo", { paginas: src("<p>Ingredientes: fubá e ovos</p><script>1</script>"), navegador: browser, ia: async () => ({ dados: { titulo: "Bolo", ingredientes: ["fubá"] }, provider: "x" }) });
    assert.equal(asked.length, 1, "a que já traz a receita, ou o texto dela, não vai");
    await assert.rejects(readRecipe("site.exemplo", { paginas: src(SHELL), navegador: async () => { throw Object.assign(new Error("O site não deixa."), { code: "navegador" }); } }), /^Error: O site não deixa\. Você também pode copiar o texto da receita e usar Colar mensagem\.$/);
  });
  it("sem o leitor, diz onde ligar; o que não é a página, recusa", async () => {
    const centralFile = path.join(tmpDir("memoria-nav-"), "central.json");
    const publish = (o) => fs.writeFileSync(centralFile, JSON.stringify({ versao: 1, url: "http://127.0.0.1:9", ...o }));
    const correria = (o) => ({ enabled: () => true, centralFile, _askFor: async () => ({ url: "https://a.exemplo/", html: "<p>oi</p>" }), ...o });
    publish({ pagina: { rota: "/api/central/pagina" } });
    assert.deepEqual(await renderedPage(correria(), "https://b.exemplo/"), { url: "https://a.exemplo/", html: "<p>oi</p>" });
    await assert.rejects(renderedPage(correria({ enabled: () => false }), "x"), /Ligue Usar com o CorrerIA/);
    await assert.rejects(renderedPage(correria({ _askFor: async () => ({ html: "" }) }), "x"), /Não deu para ler a resposta do Leitor de página/);
    assert.equal((await renderedPage(correria({ _askFor: async () => ({ url: "file:///x", html: "<p>" }) }), "https://b.exemplo/")).url, "https://b.exemplo/");
    publish({});
    await assert.rejects(renderedPage(correria(), "x"), { code: "navegador", message: TURN_ON });
  });
});

describe("com o servidor e a Central", () => {
  after(close);
  it("a receita, o motivo da recusa e o leitor desligado", async () => {
    let reply = [200, JSON.stringify({ url: "https://site.exemplo/bolo", titulo: "Bolo", texto: "x", html: RECIPE }), "application/json"];
    const site = await serve(() => [200, SHELL]);
    const central = await serve(() => reply);
    const c = await enable({ blocks: [], pages: [] }, { dir: tmpDir("memoria-nav-"), env: { MEMORIA_SITE_TESTE: "1" } });
    const file = path.join(path.dirname(c.share), "correria", "central.json");
    const publish = (extra) => (fs.mkdirSync(path.dirname(file), { recursive: true }), fs.writeFileSync(file, JSON.stringify({ versao: 1, url: central.url, ip_url: null, ...extra })));
    const ask = async () => {
      const r = await fetch(`${c.url}/api/receita`, { method: "POST", body: JSON.stringify({ url: `${site.url}/bolo` }) });
      return [r.status, await r.json()];
    };
    try {
      const ana = await c.tela("u-ana");
      await ana("settings/save", { app: { receita_on: true, correria: true } });
      publish({});
      assert.equal(readCentral(file).pagina, undefined);
      const [status, off] = await ask();
      assert.deepEqual([status, off.code], [409, "navegador"]);
      assert.ok(off.error.startsWith(TURN_ON), off.error);
      publish({ pagina: { rota: "/api/central/pagina" } });
      const [ok, r] = await ask();
      assert.deepEqual([ok, r.titulo, r.passos], [200, "Bolo de fubá", 2], JSON.stringify(r));
      assert.deepEqual(central.asked.map(([route, app, body]) => [route, app, JSON.parse(body)]), [["/api/central/pagina", "memoria", { url: `${site.url}/bolo` }]]);
      reply = [502, JSON.stringify({ erro: "O site não deixa programas lerem essa página.", motivo: "robots" }), "application/json"];
      assert.match((await ask())[1].error, /^O site não deixa programas lerem essa página\. Você também pode/);
      reply = [429, JSON.stringify({ erro: "x", espera: 7200 }), "application/json"];
      assert.match((await ask())[1].error, /^O limite do dia no CorrerIA acabou\. Tente de novo em 2 h\./);
    } finally {
      await site.close();
      await central.close();
    }
  });
});
