// A receita de um site vira folha. O app só abre endereços da internet, lê a receita arrumada que a página leva (JSON-LD) e só chama a IA na página
// que não a leva. Os sites daqui são inventados.
import { after, afterEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import http from "node:http";
import path from "node:path";
import zlib from "node:zlib";
import { fromInternet, validAddress, Pages } from "../rootfs/app/integrations/web-page.js";
import { checkVideoSites, useVideoSites, isVideo, recipeSheet, readRecipe, textSteps, aiRecipe, pageRecipe, timeOf, pageText } from "../rootfs/app/services/recipe.js";
import { sheetItems } from "../rootfs/app/services/ingredients.js";
import { callTool, listTools, linkRecipe, featuresOf, ToolError } from "../rootfs/app/ai/tools.js";
import { Store } from "../rootfs/app/data/store.js";
import { tmpDir } from "./_helpers.mjs";
import { enable, close } from "./_server.mjs";

const ld = (o) => `<html><head><title>Receitas</title><script type="application/ld+json">${typeof o === "string" ? o : JSON.stringify(o)}</script></head><body>…</body></html>`;
const CAKE = {
  "@context": "https://schema.org", "@type": "Recipe", name: "Bolo de cenoura", recipeYield: "8 porções", totalTime: "PT1H30M", image: ["/fotos/bolo.jpg"],
  recipeIngredient: ["3 cenouras m&eacute;dias", "4 ovos", " 2  xícaras de açúcar "],
  recipeInstructions: [{ "@type": "HowToStep", text: "Bata a cenoura com os ovos." }, { "@type": "HowToStep", text: "2) Asse por <b>40 minutos</b>." }],
};
const CAKE_URL = "https://www.receitas.exemplo/bolo-de-cenoura";
const SHEET = `Bolo de cenoura
Rende 8 porções · 1 h 30 min

**Ingredientes**
- 3 cenouras médias
- 4 ovos
- 2 xícaras de açúcar

**Modo de preparo**
1. Bata a cenoura com os ovos.
2. Asse por 40 minutos.

[Receita do site receitas.exemplo](${CAKE_URL})`;
// o menor JPEG que o app aceita: o tamanho está no cabeçalho dele
const JPEG = Buffer.concat([Buffer.from("ffd8ffc0001108000a000a03011100021100031100", "hex"), Buffer.alloc(20, 7), Buffer.from("ffd9", "hex")]);

const VIDEOS = JSON.parse(fs.readFileSync(new URL("../../../shared/tables/video-sites.json", import.meta.url), "utf8")).data;
checkVideoSites(VIDEOS);
useVideoSites(VIDEOS);

describe("o endereço", () => {
  it("só o que é da internet: nada da rede da casa, do próprio computador nem reservado", () => {
    for (const ip of ["192.168.0.10", "10.1.2.3", "172.20.0.1", "172.30.32.1", "127.0.0.1", "169.254.169.254", "100.100.1.1", "0.0.0.0", "224.0.0.1", "255.255.255.255", "::1", "::", "fe80::1", "fd00::1", "fc00::5", "::ffff:192.168.0.1", "2002:c0a8:1::", "2001:0:1::", "2001:db8::1", "nada"]) assert.equal(fromInternet(ip), false, ip);
    for (const ip of ["93.184.216.34", "172.32.0.1", "100.128.0.1", "2606:4700::1111", "2804:14c::1"]) assert.equal(fromInternet(ip), true, ip);
  });
  it("sem o https ele entra; o que não é de um site é recusado", () => {
    assert.equal(validAddress(" receitas.exemplo/bolo#fim ").href, "https://receitas.exemplo/bolo");
    assert.equal(validAddress("http://receitas.exemplo/a?b=1").href, "http://receitas.exemplo/a?b=1");
    for (const v of ["", null, "bolo de cenoura", "bolo", "ftp://receitas.exemplo", "javascript:alert(1)", "file:///etc/passwd", "https://ana:senha@receitas.exemplo", "http://receitas.exemplo:8123/", "receitas.exemplo:8123", "http://homeassistant/", "http://"]) assert.throws(() => validAddress(v), { code: "endereco" }, String(v));
  });
  it("um IP da casa, ou um nome que aponta para ela, não abre", async () => {
    const p = new Pages();
    await assert.rejects(p.html("http://192.168.0.1/"), { code: "casa" });
    await assert.rejects(p.html("http://[::1]/"), { code: "casa" });
    const error = await new Promise((ok) => p._lookup("localhost", {}, ok));
    assert.equal(error.code, "casa");
    assert.equal((await new Promise((ok) => p._lookup("nao-existe.invalid", {}, ok))).code, "ENOTFOUND");
    const free = new Pages({ publico: () => true });
    assert.equal(await new Promise((ok) => free._lookup("localhost", { family: 4 }, (e, ip) => ok(ip))), "127.0.0.1");
    assert.equal((await new Promise((ok) => free._lookup("localhost", { all: true, family: 4 }, (e, l) => ok(l))))[0].address, "127.0.0.1");
  });
});

const sites = [];
/** Um site inventado neste computador: {url, pedidos}. rotas: {caminho: [status, cabeçalhos, corpo]}. */
async function site(routeList) {
  const requests = [];
  const known = new Map(Object.entries(routeList));
  const s = http.createServer((req, res) => {
    requests.push({ url: req.url, h: req.headers });
    const r = known.get(req.url);
    if (typeof r === "function") return r(req, res);
    const [st, h, body] = r || [404, {}, ""];
    res.writeHead(st, { "content-type": "text/html; charset=utf-8", ...h });
    return res.end(body);
  });
  await new Promise((ok) => s.listen(0, "127.0.0.1", ok));
  sites.push(s);
  return { url: `http://127.0.0.1:${s.address().port}`, pedidos: requests };
}
afterEach(() => sites.splice(0).forEach((s) => (s.closeAllConnections(), s.close())));

describe("abrir a página", () => {
  const p = new Pages({ publico: () => true, porta: true, prazo: 3000 });
  it("segue os desvios, descompacta e lê as letras do jeito da página", async () => {
    const s = await site({
      "/a": [302, { location: "/b" }, ""],
      "/b": [200, { "content-encoding": "gzip" }, zlib.gzipSync("<p>açúcar</p>")],
      "/br": [200, { "content-encoding": "br" }, zlib.brotliCompressSync("<p>pão</p>")],
      "/velha": [200, { "content-type": "text/html" }, Buffer.from('<meta charset="iso-8859-1"><p>maçã</p>', "latin1")],
      "/windows": [200, { "content-type": "text/html; charset=ISO-8859-1" }, Buffer.concat([Buffer.from("<p>2"), Buffer.from([0x96]), Buffer.from("3 ovos</p>")])],
      "/outra": [200, { "content-type": "text/html; charset=nao-existe" }, Buffer.from("<p>pão</p>", "latin1")],
    });
    assert.deepEqual(await p.html(`${s.url}/a`), { url: `${s.url}/b`, html: "<p>açúcar</p>" });
    assert.equal((await p.html(`${s.url}/br`)).html, "<p>pão</p>");
    assert.match((await p.html(`${s.url}/velha`)).html, /maçã/);
    assert.equal((await p.html(`${s.url}/windows`)).html, "<p>2–3 ovos</p>", "sem o traço, 2–3 virava 23");
    assert.equal((await p.html(`${s.url}/outra`)).html, "<p>pão</p>");
    assert.equal(s.pedidos[0].h["user-agent"], "Mozilla/5.0 (compatible; MemorIA)");
    assert.equal(s.pedidos[0].h.cookie, undefined);
  });
  it("um site que desvia para a rede da casa não leva o app até lá", async () => {
    const home = await site({ "/": [200, {}, "roteador"] });
    const s = await site({ "/": [302, { location: `${home.url.replace("127.0.0.1", "127.0.0.2")}/` }, ""] });
    const so = new Pages({ publico: (ip) => ip === "127.0.0.1", porta: true });
    await assert.rejects(so.html(`${s.url}/`), { code: "casa" });
    assert.equal(home.pedidos.length, 0);
  });
  it("o que o site responde vira uma frase", async () => {
    const s = await site({
      "/barra": [403, {}, ""], "/volta": [302, { location: "/volta" }, ""], "/pdf": [200, { "content-type": "application/pdf" }, "%PDF"], "/caiu": (req, res) => res.destroy(),
      "/ruim": [200, { "content-encoding": "gzip" }, "isto não é gzip"], "/lento": () => {}, "/arquivo": [302, { location: "file:///etc/passwd" }, ""],
    });
    await assert.rejects(p.html(`${s.url}/barra`), { code: "barrou" });
    await assert.rejects(p.html(`${s.url}/nada`), { code: "sumiu" });
    for (const c of ["volta", "caiu", "ruim"]) await assert.rejects(p.html(`${s.url}/${c}`), { code: "site" }, c);
    await assert.rejects(p.html(`${s.url}/pdf`), { code: "endereco" });
    await assert.rejects(p.html(`${s.url}/arquivo`), { code: "endereco" });
    await assert.rejects(new Pages({ publico: () => true, porta: true, prazo: 150 }).html(`${s.url}/lento`), { code: "site" });
  });
  it("uma página enorme para no meio, também a que só cresce depois de descompactada", async () => {
    const s = await site({ "/g": [200, {}, "a".repeat(5000)], "/z": [200, { "content-encoding": "gzip" }, zlib.gzipSync("a".repeat(500000))] });
    await assert.rejects(p.abre(`${s.url}/g`, { max: 1000 }), { code: "grande" });
    await assert.rejects(p.abre(`${s.url}/z`, { max: 1000 }), { code: "grande" });
  });
  it("a imagem: só foto; sem ela, null", async () => {
    const s = await site({ "/f": [200, { "content-type": "image/jpg" }, JPEG], "/t": [200, {}, "<p>"], "/v": [200, { "content-type": "image/png" }, ""] });
    assert.deepEqual(await p.imagem(`${s.url}/f`), { mime: "image/jpeg", data: JPEG.toString("base64") });
    for (const c of ["t", "v", "nada"]) assert.equal(await p.imagem(`${s.url}/${c}`), null, c);
  });
});

describe("a receita que a página leva", () => {
  it("vira a folha, e os ingredientes servem à lista de compras", () => {
    const r = pageRecipe(ld(CAKE), CAKE_URL);
    assert.equal(r.foto, "https://www.receitas.exemplo/fotos/bolo.jpg");
    assert.equal(recipeSheet(r, CAKE_URL), SHEET);
    assert.equal(sheetItems(SHEET).length, 3);
  });
  it("os jeitos que os sites têm de escrever", () => {
    const steps = (v) => pageRecipe(ld({ ...CAKE, recipeInstructions: v }), CAKE_URL).passos.map((x) => (x.parte ? `${x.parte}|${x.texto}` : x.texto));
    assert.deepEqual(steps("1. Bata tudo.\n\n2 - Asse."), ["Bata tudo.", "Asse."]);
    assert.deepEqual(steps("<p>Bata tudo.</p><p>Asse.</p>"), ["Bata tudo.", "Asse."]);
    assert.deepEqual(steps([{ "@type": "HowToSection", name: "Massa", itemListElement: [{ text: "Bata." }] }, { "@type": "HowToSection", name: "Cobertura:", itemListElement: { name: "Derreta." } }, 7, "Sirva."]), ["Massa|Bata.", "Cobertura:|Derreta.", "Sirva."]);
    assert.deepEqual(steps({ "@type": "ItemList", itemListElement: [{ text: "Bata." }] }), ["Bata."]);
    assert.deepEqual(steps(undefined), []);
    const src = (o) => pageRecipe(ld(o), CAKE_URL);
    assert.equal(src({ "@graph": [{ "@type": "WebPage" }, { ...CAKE, "@type": ["Recipe", "NewsArticle"] }] }).titulo, "Bolo de cenoura");
    assert.equal(src([{ mainEntity: { ...CAKE, "@type": "http://schema.org/Recipe" } }]).titulo, "Bolo de cenoura");
    assert.equal(src({ ...CAKE, image: { "@type": "ImageObject", url: ["https://f.exemplo/a.jpg"] } }).foto, "https://f.exemplo/a.jpg");
    assert.equal(src({ ...CAKE, image: "http://" }).foto, "");
    assert.equal(src({ ...CAKE, image: undefined }).foto, "");
    assert.equal(src({ ...CAKE, name: "Pão &amp;amp; &Aacute;gua [fácil] **já**" }).titulo, "Pão & Água (fácil) já");
    assert.deepEqual(["6", 1, ["8", "8 fatias"], { value: "4 pessoas" }, "Rendimento: 2 pães", null].map((recipeYield) => src({ ...CAKE, recipeYield }).rende), ["6 porções", "1 porção", "8 fatias", "4 pessoas", "2 pães", ""]);
    assert.equal(src({ ...CAKE, totalTime: "", cookTime: "PT20M" }).tempo, "20 min");
    assert.deepEqual(src({ ...CAKE, recipeIngredient: undefined, ingredients: "2 ovos\n1 xícara de leite" }).ingredientes, ["2 ovos", "1 xícara de leite"]);
  });
  it("a quantidade com ponto ou de tanto a tanto fica inteira; o número do passo sai", () => {
    const amounts = ["1.5 kg de farinha", "1.500 g de carne", "2-3 ovos", "2 – 3 dentes de alho", "10-12 folhas de manjericão"];
    const steps = ["1. 200 g de farinha entram agora.", "2-Misture tudo.", "3) Asse.", "1.5 litro de água vai na panela."];
    const r = pageRecipe(ld({ ...CAKE, recipeIngredient: [...amounts, "- Sal"], recipeInstructions: steps }), CAKE_URL);
    assert.deepEqual(r.ingredientes, [...amounts, "Sal"]);
    assert.deepEqual(r.passos.map((p) => p.texto), ["200 g de farinha entram agora.", "Misture tudo.", "Asse.", "1.5 litro de água vai na panela."]);
  });
  it("o modo de preparo num parágrafo só, comprido, chega inteiro", () => {
    const steps = `${"Mexa sempre no mesmo sentido, em fogo baixo. ".repeat(60)}Sirva gelado.`;
    assert.ok(pageRecipe(ld({ ...CAKE, recipeInstructions: steps }), CAKE_URL).passos.at(-1).texto.endsWith("fogo baixo. Sirva gelado."));
  });
  it("o JSON com a quebra de linha crua se lê; o quebrado, o sem ingredientes e o de outra coisa, não", () => {
    assert.equal(pageRecipe(ld(JSON.stringify(CAKE).replace("Bata a cenoura", "Bata\na cenoura")), CAKE_URL).passos[0].texto, "Bata a cenoura com os ovos.");
    assert.equal(pageRecipe(ld("{quebrado"), CAKE_URL), null);
    assert.equal(pageRecipe(ld({ ...CAKE, recipeIngredient: [] }), CAKE_URL), null);
    assert.equal(pageRecipe(ld({ "@type": "RecipeBook", name: "x" }), CAKE_URL), null);
    assert.equal(pageRecipe(null, CAKE_URL), null);
    // duas receitas: a mais completa
    assert.equal(pageRecipe(ld([{ ...CAKE, name: "Cobertura", recipeInstructions: [], recipeIngredient: ["1 ovo"] }, CAKE]), CAKE_URL).titulo, "Bolo de cenoura");
  });
  it("o tempo", () => {
    assert.deepEqual(["PT40M", "PT1H", "PT1H30M", "P1DT2H", "PT0M", "40 minutos", "", "P30D"].map(timeOf), ["40 min", "1 h", "1 h 30 min", "26 h", "", "", "", ""]);
  });
  it("a folha sem o rendimento e com as partes; o link com parênteses não quebra", () => {
    const f = recipeSheet({ titulo: "Torta", rende: "Uma forma", tempo: "", ingredientes: ["Massa:", "2 ovos"], passos: [{ parte: "Massa:", texto: "Bata." }, { parte: "Massa:", texto: "Asse." }, { parte: "Recheio", texto: "Misture." }] }, "https://receitas.exemplo/torta_(doce)");
    assert.equal(f, "Torta\nRende uma forma\n\n**Ingredientes**\nMassa:\n- 2 ovos\n\n**Modo de preparo**\nMassa:\n1. Bata.\n2. Asse.\nRecheio:\n1. Misture.\n\n[Receita do site receitas.exemplo](https://receitas.exemplo/torta_%28doce%29)");
    assert.equal(recipeSheet({ titulo: "Chá", rende: "", tempo: "", ingredientes: ["Água"], passos: [] }, "https://a.exemplo/"), "Chá\n\n**Ingredientes**\n- Água\n\n[Receita do site a.exemplo](https://a.exemplo/)");
  });
});

const PAGE = `<html><head><title>Blog da Ana</title><meta content='/f.jpg' property="og:image"><meta property="og:title" content="Pudim &amp; calda"><style>p{}</style></head><body><nav>Menu</nav>
<h1>Pudim</h1><p>Aprendi com a Maria Aparecida.</p><h2>Ingredientes</h2><ul><li>1 lata de leite condensado</li><li>3 ovos</li></ul><h2>Modo de preparo</h2><ol><li>1</li><li>Bata tudo no liquidificador.</li><li>Asse em banho-maria por 1 hora.</li></ol><p>Leia mais</p><p>Outra receita com muitas palavras.</p><script>x()</script></body></html>`;

describe("a página que não a leva arrumada", () => {
  it("o texto dela, sem menu nem programa, e os passos de Modo de preparo", () => {
    const t = pageText(PAGE, "https://blog.exemplo/pudim");
    assert.deepEqual([t.titulo, t.foto], ["Pudim & calda", "https://blog.exemplo/f.jpg"]);
    assert.doesNotMatch(t.texto, /Menu|x\(\)|p\{\}|Blog/);
    assert.deepEqual(textSteps(t.texto).map((x) => x.texto), ["Bata tudo no liquidificador.", "Asse em banho-maria por 1 hora."]);
    assert.deepEqual(textSteps("Modo de fazer\nPara a massa:\nMisture bem a farinha."), [{ parte: "", texto: "Misture bem a farinha." }]);
    assert.deepEqual(textSteps("Só um texto."), []);
    assert.deepEqual(pageText("<title> Um só </title>", "https://a.exemplo"), { titulo: "Um só", texto: "Um só", foto: "" });
    assert.deepEqual(pageText("", "https://a.exemplo"), { titulo: "", texto: "", foto: "" });
  });
  it("o que a IA devolve é conferido", () => {
    assert.deepEqual(aiRecipe({ titulo: "Pudim", rende: "8", tempo: "1 h", ingredientes: ["- 3 ovos", 4], passos: "1. Bata.\n2. Asse." }), { titulo: "Pudim", rende: "8 porções", tempo: "1 h", ingredientes: ["3 ovos"], passos: [{ parte: "", texto: "Bata." }, { parte: "", texto: "Asse." }] });
    for (const v of [null, "x", { titulo: "Pudim" }, { ingredientes: ["ovo"] }]) assert.equal(aiRecipe(v), null);
  });
  it("lerReceita: sem IA quando dá; com ela quando falta; e as frases de cada caso", async () => {
    const src = (html) => ({ html: async () => ({ url: "https://blog.exemplo/pudim", html }) });
    const never = async () => assert.fail("não precisava da IA");
    const r = await readRecipe("https://blog.exemplo/pudim", { paginas: src(ld(CAKE)), ia: never });
    assert.deepEqual([r.titulo, r.passos, r.site, r.provider], ["Bolo de cenoura", 2, "blog.exemplo", undefined]);
    // os ingredientes arrumados e os passos só no texto: também sem a IA
    const halfHour = PAGE.replace("<style>", `<script type="application/ld+json">${JSON.stringify({ ...CAKE, recipeInstructions: [] })}</script><style>`);
    assert.match((await readRecipe("blog.exemplo/pudim", { paginas: src(halfHour), ia: never })).texto, /1\. Bata tudo no liquidificador\.\n2\. Asse em banho/);
    const requests = [];
    const ia = async (x) => (requests.push(x), { provider: "IA da casa", dados: { titulo: "Pudim", ingredientes: ["3 ovos"], passos: ["Bata."] } });
    const read = await readRecipe("https://blog.exemplo/pudim", { paginas: src(PAGE), ia });
    assert.deepEqual([read.provider, read.foto, read.passos], ["IA da casa", "https://blog.exemplo/f.jpg", 1]);
    assert.match(requests[0].texto, /leite condensado/);
    await assert.rejects(readRecipe("x.exemplo", { paginas: src(PAGE) }), /precisa da IA .* Colar mensagem/);
    await assert.rejects(readRecipe("x.exemplo", { paginas: src(PAGE), ia: async () => ({ dados: {} }) }), /Não achei uma receita/);
    // com os ingredientes do site, a IA que falha não tira a folha
    const noSteps = await readRecipe("x.exemplo", { paginas: src(ld({ ...CAKE, recipeInstructions: [] })), ia: async () => { throw new Error("fora"); } });
    assert.deepEqual([noSteps.passos, noSteps.provider], [0, undefined]);
    assert.equal((await readRecipe("x.exemplo", { paginas: src(ld({ ...CAKE, recipeInstructions: [] })), ia: async () => ({ dados: null }) })).passos, 0);
    for (const v of ["https://www.instagram.com/p/x", "youtu.be/x", "m.facebook.com/x"]) await assert.rejects(readRecipe(v, { paginas: null }), { code: "video" });
    assert.equal(isVideo("https://naoinstagram.com.br"), false);
    assert.equal(isVideo("https://videos.exemplo/x"), false);
    useVideoSites({ sites: [...VIDEOS.sites, "videos.exemplo"] });
    assert.equal(isVideo("https://www.videos.exemplo/x"), true, "um site novo, pela tabela");
    useVideoSites(VIDEOS);
    for (const bad of [null, {}, { sites: [] }, { sites: ["Instagram.com"] }, { sites: ["instagram"] }, { sites: ["a.com/x"] }]) assert.throws(() => checkVideoSites(bad));
    await assert.rejects(readRecipe("x.exemplo", { paginas: { html: async () => { throw Object.assign(new Error("Não deixa."), { code: "barrou" }); } } }), /Não deixa\. Copie o texto/);
    await assert.rejects(readRecipe(null, { paginas: new Pages() }), { code: "endereco" });
  });
});

describe("pelo CorrerIA", () => {
  const home = () => {
    const s = new Store(tmpDir("memoria-rec-"), console);
    const b = s.saveBlock({ name: "Receitas" });
    return { s, b };
  };
  const how = (o = {}) => ({ ler: async () => ({ texto: SHEET, titulo: "Bolo de cenoura", site: "receitas.exemplo", foto: "https://f/a.jpg", passos: 2 }), foto: async () => "foto000001", autor: (fn) => fn(), ...o });
  it("cria a folha com a foto embaixo do nome", async () => {
    const { s, b } = home();
    const r = await linkRecipe(s, { url: CAKE_URL, bloco: "receitas" }, how());
    assert.match(r.texto, /^Folha criada com a receita de receitas\.exemplo: .*Bolo de cenoura.*id: /);
    assert.equal(r.events[0].page.block, b.id);
    assert.match(r.events[0].page.text, /^Bolo de cenoura\n\[Foto foto000001\]\nRende 8/);
    const without = await linkRecipe(s, { url: CAKE_URL, bloco: b.id }, how({ foto: async () => "", ler: async () => ({ texto: SHEET, site: "receitas.exemplo", foto: "", passos: 0 }) }));
    assert.match(without.texto, /Sem a foto\. O site não trouxe o modo de preparo\./);
    assert.equal(without.events[0].page.text, SHEET);
  });
  it("desligada, sem o link, com um bloco que não existe ou um site que falha: a frase", async () => {
    const { s } = home();
    await assert.rejects(linkRecipe(s, { url: "x", bloco: "Receitas" }, null), /desligada no MemorIA/);
    await assert.rejects(linkRecipe(s, { bloco: "Receitas" }, how()), /Falta a url/);
    await assert.rejects(linkRecipe(s, { url: "x", bloco: "Nada" }, how()), /Bloco não encontrado/);
    await assert.rejects(linkRecipe(s, { url: "x", bloco: "Receitas", outra: 1 }, how()), /outra/);
    await assert.rejects(linkRecipe(s, null, how()), /Falta a url/);
    await assert.rejects(linkRecipe(s, { url: "x", bloco: "Receitas" }, how({ ler: async () => { throw Object.assign(new Error("Não abriu."), { code: "site" }); } })), (e) => e instanceof ToolError && e.message === "Não abriu.");
    await assert.rejects(linkRecipe(s, { url: "x", bloco: "Receitas" }, how({ ler: async () => { throw new TypeError("programa"); } })), TypeError);
    assert.throws(() => callTool("receita_do_link", { url: "x", bloco: "Receitas" }, { store: s }), /desligada no MemorIA/);
    assert.equal(listTools(featuresOf({})).ferramentas.some((f) => f.nome === "receita_do_link"), false);
    assert.equal(listTools(featuresOf({ receita_on: true })).ferramentas.some((f) => f.nome === "receita_do_link"), true);
  });
});

describe("o servidor", () => {
  after(close);
  it("a rota só com a chave ligada: a receita, a foto e o erro; e a ferramenta grava a foto", async () => {
    const s = await site({ "/bolo": [200, {}, ld({ ...CAKE, image: "/f.jpg" })], "/f.jpg": [200, { "content-type": "image/jpeg" }, JPEG], "/pudim": [200, {}, PAGE], "/barra": [403, {}, ""] });
    const dir = tmpDir("memoria-serv-");
    const c = await enable({ blocks: [{ id: "receitas001", name: "Receitas", order: 1, created: 1 }], pages: [] }, { dir, env: { MEMORIA_SITE_TESTE: "1" } });
    const ana = await c.tela("u-ana");
    const asks = async (url) => {
      const r = await fetch(`${c.url}/api/receita`, { method: "POST", body: typeof url === "string" ? JSON.stringify({ url }) : url });
      return [r.status, await r.json()];
    };
    assert.deepEqual((await asks(`${s.url}/bolo`)).map((x) => x.code || x), [409, "receita_off"]);
    await ana("settings/save", { app: { receita_on: true, correria: true } });
    const [st, r] = await asks(`${s.url}/bolo`);
    assert.deepEqual([st, r.titulo, r.passos, r.foto], [200, "Bolo de cenoura", 2, { mime: "image/jpeg", data: JPEG.toString("base64") }]);
    assert.equal((await asks("bolo de cenoura"))[0], 400);
    assert.equal((await asks(Buffer.from("{")))[0], 400);
    assert.equal((await asks(`${s.url}/${"a".repeat(11000)}`))[0], 413);
    assert.equal((await asks("https://www.tiktok.com/x"))[0], 409);
    assert.deepEqual((await asks(`${s.url}/barra`)).map((x) => x.code || x), [502, "barrou"]);
    // a página sem a receita arrumada vai à IA (a do Home Assistant de mentira não devolve uma receita)
    const [, noIncome] = await asks(`${s.url}/pudim`);
    assert.ok(noIncome.error, JSON.stringify(noIncome));
    await ana("settings/save", { app: { ai_off: true } });
    assert.match((await asks(`${s.url}/pudim`))[1].error, /precisa da IA/);
    // o CorrerIA: a folha e a foto guardada
    const { chave: key } = JSON.parse(fs.readFileSync(path.join(c.share, "correria.json"), "utf8"));
    const uses = await fetch(`${c.url}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${key}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: "receita_do_link", argumentos: { url: `${s.url}/bolo`, bloco: "Receitas" }, pessoa: { id: "person.ana", nome: "Ana" } }) });
    const spoken = await uses.json();
    assert.match(String(spoken.texto), /^Folha criada com a receita de 127\.0\.0\.1/, JSON.stringify(spoken));
    const sheet = (await ana("bootstrap")).data.pages.find((p) => /^Bolo de cenoura/.test(p.text));
    const id = /\[Foto (\w+)\]/.exec(sheet.text)[1];
    assert.equal((await fetch(`${c.url}/foto/${id}`)).status, 200);
  });
});
