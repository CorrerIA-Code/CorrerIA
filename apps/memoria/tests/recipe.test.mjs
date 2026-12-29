// A receita de um site vira folha. O app só abre endereços da internet, lê a receita arrumada que a página leva (JSON-LD) e só chama a IA na página
// que não a leva. Os sites daqui são inventados.
import { after, afterEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import http from "node:http";
import path from "node:path";
import zlib from "node:zlib";
import { daInternet, enderecoCerto, Paginas } from "../rootfs/app/integrations/web-page.js";
import { ehVideo, folhaDaReceita, lerReceita, passosDoTexto, receitaDaIa, receitaDaPagina, tempoDe, textoDaPagina } from "../rootfs/app/services/recipe.js";
import { itensDaFolha } from "../rootfs/app/services/ingredients.js";
import { callTool, listTools, receitaDoLink, recursosDe, ToolError } from "../rootfs/app/ai/tools.js";
import { Store } from "../rootfs/app/data/store.js";
import { tmpDir } from "./_helpers.mjs";
import { ligar, fechar } from "./_server.mjs";

const ld = (o) => `<html><head><title>Receitas</title><script type="application/ld+json">${typeof o === "string" ? o : JSON.stringify(o)}</script></head><body>…</body></html>`;
const BOLO = {
  "@context": "https://schema.org", "@type": "Recipe", name: "Bolo de cenoura", recipeYield: "8 porções", totalTime: "PT1H30M", image: ["/fotos/bolo.jpg"],
  recipeIngredient: ["3 cenouras m&eacute;dias", "4 ovos", " 2  xícaras de açúcar "],
  recipeInstructions: [{ "@type": "HowToStep", text: "Bata a cenoura com os ovos." }, { "@type": "HowToStep", text: "2) Asse por <b>40 minutos</b>." }],
};
const URL_BOLO = "https://www.receitas.exemplo/bolo-de-cenoura";
const FOLHA = `Bolo de cenoura
Rende 8 porções · 1 h 30 min

**Ingredientes**
- 3 cenouras médias
- 4 ovos
- 2 xícaras de açúcar

**Modo de preparo**
1. Bata a cenoura com os ovos.
2. Asse por 40 minutos.

[Receita do site receitas.exemplo](${URL_BOLO})`;
// o menor JPEG que o app aceita: o tamanho está no cabeçalho dele
const JPEG = Buffer.concat([Buffer.from("ffd8ffc0001108000a000a03011100021100031100", "hex"), Buffer.alloc(20, 7), Buffer.from("ffd9", "hex")]);

describe("o endereço", () => {
  it("só o que é da internet: nada da rede da casa, do próprio computador nem reservado", () => {
    for (const ip of ["192.168.0.10", "10.1.2.3", "172.20.0.1", "172.30.32.1", "127.0.0.1", "169.254.169.254", "100.100.1.1", "0.0.0.0", "224.0.0.1", "255.255.255.255", "::1", "::", "fe80::1", "fd00::1", "fc00::5", "::ffff:192.168.0.1", "2002:c0a8:1::", "2001:0:1::", "2001:db8::1", "nada"]) assert.equal(daInternet(ip), false, ip);
    for (const ip of ["93.184.216.34", "172.32.0.1", "100.128.0.1", "2606:4700::1111", "2804:14c::1"]) assert.equal(daInternet(ip), true, ip);
  });
  it("sem o https ele entra; o que não é de um site é recusado", () => {
    assert.equal(enderecoCerto(" receitas.exemplo/bolo#fim ").href, "https://receitas.exemplo/bolo");
    assert.equal(enderecoCerto("http://receitas.exemplo/a?b=1").href, "http://receitas.exemplo/a?b=1");
    for (const v of ["", null, "bolo de cenoura", "bolo", "ftp://receitas.exemplo", "javascript:alert(1)", "file:///etc/passwd", "https://ana:senha@receitas.exemplo", "http://receitas.exemplo:8123/", "receitas.exemplo:8123", "http://homeassistant/", "http://"]) assert.throws(() => enderecoCerto(v), { code: "endereco" }, String(v));
  });
  it("um IP da casa, ou um nome que aponta para ela, não abre", async () => {
    const p = new Paginas();
    await assert.rejects(p.html("http://192.168.0.1/"), { code: "casa" });
    await assert.rejects(p.html("http://[::1]/"), { code: "casa" });
    const erro = await new Promise((ok) => p._lookup("localhost", {}, ok));
    assert.equal(erro.code, "casa");
    assert.equal((await new Promise((ok) => p._lookup("nao-existe.invalid", {}, ok))).code, "ENOTFOUND");
    const livre = new Paginas({ publico: () => true });
    assert.equal(await new Promise((ok) => livre._lookup("localhost", { family: 4 }, (e, ip) => ok(ip))), "127.0.0.1");
    assert.equal((await new Promise((ok) => livre._lookup("localhost", { all: true, family: 4 }, (e, l) => ok(l))))[0].address, "127.0.0.1");
  });
});

const sites = [];
/** Um site inventado neste computador: {url, pedidos}. rotas: {caminho: [status, cabeçalhos, corpo]}. */
async function site(rotas) {
  const pedidos = [];
  const known = new Map(Object.entries(rotas));
  const s = http.createServer((req, res) => {
    pedidos.push({ url: req.url, h: req.headers });
    const r = known.get(req.url);
    if (typeof r === "function") return r(req, res);
    const [st, h, corpo] = r || [404, {}, ""];
    res.writeHead(st, { "content-type": "text/html; charset=utf-8", ...h });
    return res.end(corpo);
  });
  await new Promise((ok) => s.listen(0, "127.0.0.1", ok));
  sites.push(s);
  return { url: `http://127.0.0.1:${s.address().port}`, pedidos };
}
afterEach(() => sites.splice(0).forEach((s) => (s.closeAllConnections(), s.close())));

describe("abrir a página", () => {
  const p = new Paginas({ publico: () => true, porta: true, prazo: 3000 });
  it("segue os desvios, descompacta e lê as letras do jeito da página", async () => {
    const s = await site({
      "/a": [302, { location: "/b" }, ""],
      "/b": [200, { "content-encoding": "gzip" }, zlib.gzipSync("<p>açúcar</p>")],
      "/br": [200, { "content-encoding": "br" }, zlib.brotliCompressSync("<p>pão</p>")],
      "/velha": [200, { "content-type": "text/html" }, Buffer.from('<meta charset="iso-8859-1"><p>maçã</p>', "latin1")],
    });
    assert.deepEqual(await p.html(`${s.url}/a`), { url: `${s.url}/b`, html: "<p>açúcar</p>" });
    assert.equal((await p.html(`${s.url}/br`)).html, "<p>pão</p>");
    assert.match((await p.html(`${s.url}/velha`)).html, /maçã/);
    assert.equal(s.pedidos[0].h["user-agent"], "Mozilla/5.0 (compatible; MemorIA)");
    assert.equal(s.pedidos[0].h.cookie, undefined);
  });
  it("um site que desvia para a rede da casa não leva o app até lá", async () => {
    const casa = await site({ "/": [200, {}, "roteador"] });
    const s = await site({ "/": [302, { location: `${casa.url.replace("127.0.0.1", "127.0.0.2")}/` }, ""] });
    const so = new Paginas({ publico: (ip) => ip === "127.0.0.1", porta: true });
    await assert.rejects(so.html(`${s.url}/`), { code: "casa" });
    assert.equal(casa.pedidos.length, 0);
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
    await assert.rejects(new Paginas({ publico: () => true, porta: true, prazo: 150 }).html(`${s.url}/lento`), { code: "site" });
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
    const r = receitaDaPagina(ld(BOLO), URL_BOLO);
    assert.equal(r.foto, "https://www.receitas.exemplo/fotos/bolo.jpg");
    assert.equal(folhaDaReceita(r, URL_BOLO), FOLHA);
    assert.equal(itensDaFolha(FOLHA).length, 3);
  });
  it("os jeitos que os sites têm de escrever", () => {
    const passos = (v) => receitaDaPagina(ld({ ...BOLO, recipeInstructions: v }), URL_BOLO).passos.map((x) => (x.parte ? `${x.parte}|${x.texto}` : x.texto));
    assert.deepEqual(passos("1. Bata tudo.\n\n2 - Asse."), ["Bata tudo.", "Asse."]);
    assert.deepEqual(passos("<p>Bata tudo.</p><p>Asse.</p>"), ["Bata tudo.", "Asse."]);
    assert.deepEqual(passos([{ "@type": "HowToSection", name: "Massa", itemListElement: [{ text: "Bata." }] }, { "@type": "HowToSection", name: "Cobertura:", itemListElement: { name: "Derreta." } }, 7, "Sirva."]), ["Massa|Bata.", "Cobertura:|Derreta.", "Sirva."]);
    assert.deepEqual(passos({ "@type": "ItemList", itemListElement: [{ text: "Bata." }] }), ["Bata."]);
    assert.deepEqual(passos(undefined), []);
    const de = (o) => receitaDaPagina(ld(o), URL_BOLO);
    assert.equal(de({ "@graph": [{ "@type": "WebPage" }, { ...BOLO, "@type": ["Recipe", "NewsArticle"] }] }).titulo, "Bolo de cenoura");
    assert.equal(de([{ mainEntity: { ...BOLO, "@type": "http://schema.org/Recipe" } }]).titulo, "Bolo de cenoura");
    assert.equal(de({ ...BOLO, image: { "@type": "ImageObject", url: ["https://f.exemplo/a.jpg"] } }).foto, "https://f.exemplo/a.jpg");
    assert.equal(de({ ...BOLO, image: "http://" }).foto, "");
    assert.equal(de({ ...BOLO, image: undefined }).foto, "");
    assert.equal(de({ ...BOLO, name: "Pão &amp;amp; &Aacute;gua [fácil] **já**" }).titulo, "Pão & Água (fácil) já");
    assert.deepEqual(["6", 1, ["8", "8 fatias"], { value: "4 pessoas" }, "Rendimento: 2 pães", null].map((recipeYield) => de({ ...BOLO, recipeYield }).rende), ["6 porções", "1 porção", "8 fatias", "4 pessoas", "2 pães", ""]);
    assert.equal(de({ ...BOLO, totalTime: "", cookTime: "PT20M" }).tempo, "20 min");
    assert.deepEqual(de({ ...BOLO, recipeIngredient: undefined, ingredients: "2 ovos\n1 xícara de leite" }).ingredientes, ["2 ovos", "1 xícara de leite"]);
  });
  it("o JSON com a quebra de linha crua se lê; o quebrado, o sem ingredientes e o de outra coisa, não", () => {
    assert.equal(receitaDaPagina(ld(JSON.stringify(BOLO).replace("Bata a cenoura", "Bata\na cenoura")), URL_BOLO).passos[0].texto, "Bata a cenoura com os ovos.");
    assert.equal(receitaDaPagina(ld("{quebrado"), URL_BOLO), null);
    assert.equal(receitaDaPagina(ld({ ...BOLO, recipeIngredient: [] }), URL_BOLO), null);
    assert.equal(receitaDaPagina(ld({ "@type": "RecipeBook", name: "x" }), URL_BOLO), null);
    assert.equal(receitaDaPagina(null, URL_BOLO), null);
    // duas receitas: a mais completa
    assert.equal(receitaDaPagina(ld([{ ...BOLO, name: "Cobertura", recipeInstructions: [], recipeIngredient: ["1 ovo"] }, BOLO]), URL_BOLO).titulo, "Bolo de cenoura");
  });
  it("o tempo", () => {
    assert.deepEqual(["PT40M", "PT1H", "PT1H30M", "P1DT2H", "PT0M", "40 minutos", "", "P30D"].map(tempoDe), ["40 min", "1 h", "1 h 30 min", "26 h", "", "", "", ""]);
  });
  it("a folha sem o rendimento e com as partes; o link com parênteses não quebra", () => {
    const f = folhaDaReceita({ titulo: "Torta", rende: "Uma forma", tempo: "", ingredientes: ["Massa:", "2 ovos"], passos: [{ parte: "Massa:", texto: "Bata." }, { parte: "Massa:", texto: "Asse." }, { parte: "Recheio", texto: "Misture." }] }, "https://receitas.exemplo/torta_(doce)");
    assert.equal(f, "Torta\nRende uma forma\n\n**Ingredientes**\nMassa:\n- 2 ovos\n\n**Modo de preparo**\nMassa:\n1. Bata.\n2. Asse.\nRecheio:\n1. Misture.\n\n[Receita do site receitas.exemplo](https://receitas.exemplo/torta_%28doce%29)");
    assert.equal(folhaDaReceita({ titulo: "Chá", rende: "", tempo: "", ingredientes: ["Água"], passos: [] }, "https://a.exemplo/"), "Chá\n\n**Ingredientes**\n- Água\n\n[Receita do site a.exemplo](https://a.exemplo/)");
  });
});

const PAGINA = `<html><head><title>Blog da Ana</title><meta content='/f.jpg' property="og:image"><meta property="og:title" content="Pudim &amp; calda"><style>p{}</style></head><body><nav>Menu</nav>
<h1>Pudim</h1><p>Aprendi com a Maria Aparecida.</p><h2>Ingredientes</h2><ul><li>1 lata de leite condensado</li><li>3 ovos</li></ul><h2>Modo de preparo</h2><ol><li>1</li><li>Bata tudo no liquidificador.</li><li>Asse em banho-maria por 1 hora.</li></ol><p>Leia mais</p><p>Outra receita com muitas palavras.</p><script>x()</script></body></html>`;

describe("a página que não a leva arrumada", () => {
  it("o texto dela, sem menu nem programa, e os passos de Modo de preparo", () => {
    const t = textoDaPagina(PAGINA, "https://blog.exemplo/pudim");
    assert.deepEqual([t.titulo, t.foto], ["Pudim & calda", "https://blog.exemplo/f.jpg"]);
    assert.doesNotMatch(t.texto, /Menu|x\(\)|p\{\}|Blog/);
    assert.deepEqual(passosDoTexto(t.texto).map((x) => x.texto), ["Bata tudo no liquidificador.", "Asse em banho-maria por 1 hora."]);
    assert.deepEqual(passosDoTexto("Modo de fazer\nPara a massa:\nMisture bem a farinha."), [{ parte: "", texto: "Misture bem a farinha." }]);
    assert.deepEqual(passosDoTexto("Só um texto."), []);
    assert.deepEqual(textoDaPagina("<title> Um só </title>", "https://a.exemplo"), { titulo: "Um só", texto: "Um só", foto: "" });
    assert.deepEqual(textoDaPagina("", "https://a.exemplo"), { titulo: "", texto: "", foto: "" });
  });
  it("o que a IA devolve é conferido", () => {
    assert.deepEqual(receitaDaIa({ titulo: "Pudim", rende: "8", tempo: "1 h", ingredientes: ["- 3 ovos", 4], passos: "1. Bata.\n2. Asse." }), { titulo: "Pudim", rende: "8 porções", tempo: "1 h", ingredientes: ["3 ovos"], passos: [{ parte: "", texto: "Bata." }, { parte: "", texto: "Asse." }] });
    for (const v of [null, "x", { titulo: "Pudim" }, { ingredientes: ["ovo"] }]) assert.equal(receitaDaIa(v), null);
  });
  it("lerReceita: sem IA quando dá; com ela quando falta; e as frases de cada caso", async () => {
    const de = (html) => ({ html: async () => ({ url: "https://blog.exemplo/pudim", html }) });
    const nunca = async () => assert.fail("não precisava da IA");
    const r = await lerReceita("https://blog.exemplo/pudim", { paginas: de(ld(BOLO)), ia: nunca });
    assert.deepEqual([r.titulo, r.passos, r.site, r.provider], ["Bolo de cenoura", 2, "blog.exemplo", undefined]);
    // os ingredientes arrumados e os passos só no texto: também sem a IA
    const meia = PAGINA.replace("<style>", `<script type="application/ld+json">${JSON.stringify({ ...BOLO, recipeInstructions: [] })}</script><style>`);
    assert.match((await lerReceita("blog.exemplo/pudim", { paginas: de(meia), ia: nunca })).texto, /1\. Bata tudo no liquidificador\.\n2\. Asse em banho/);
    const pedidos = [];
    const ia = async (x) => (pedidos.push(x), { provider: "IA da casa", dados: { titulo: "Pudim", ingredientes: ["3 ovos"], passos: ["Bata."] } });
    const lida = await lerReceita("https://blog.exemplo/pudim", { paginas: de(PAGINA), ia });
    assert.deepEqual([lida.provider, lida.foto, lida.passos], ["IA da casa", "https://blog.exemplo/f.jpg", 1]);
    assert.match(pedidos[0].texto, /leite condensado/);
    await assert.rejects(lerReceita("x.exemplo", { paginas: de(PAGINA) }), /precisa da IA .* Colar mensagem/);
    await assert.rejects(lerReceita("x.exemplo", { paginas: de(PAGINA), ia: async () => ({ dados: {} }) }), /Não achei uma receita/);
    // com os ingredientes do site, a IA que falha não tira a folha
    const semPassos = await lerReceita("x.exemplo", { paginas: de(ld({ ...BOLO, recipeInstructions: [] })), ia: async () => { throw new Error("fora"); } });
    assert.deepEqual([semPassos.passos, semPassos.provider], [0, undefined]);
    assert.equal((await lerReceita("x.exemplo", { paginas: de(ld({ ...BOLO, recipeInstructions: [] })), ia: async () => ({ dados: null }) })).passos, 0);
    for (const v of ["https://www.instagram.com/p/x", "youtu.be/x", "m.facebook.com/x"]) await assert.rejects(lerReceita(v, { paginas: null }), { code: "video" });
    assert.equal(ehVideo("https://naoinstagram.com.br"), false);
    await assert.rejects(lerReceita("x.exemplo", { paginas: { html: async () => { throw Object.assign(new Error("Não deixa."), { code: "barrou" }); } } }), /Não deixa\. Copie o texto/);
    await assert.rejects(lerReceita(null, { paginas: new Paginas() }), { code: "endereco" });
  });
});

describe("pelo CorrerIA", () => {
  const casa = () => {
    const s = new Store(tmpDir("memoria-rec-"), console);
    const b = s.saveBlock({ name: "Receitas" });
    return { s, b };
  };
  const como = (o = {}) => ({ ler: async () => ({ texto: FOLHA, titulo: "Bolo de cenoura", site: "receitas.exemplo", foto: "https://f/a.jpg", passos: 2 }), foto: async () => "foto000001", autor: (fn) => fn(), ...o });
  it("cria a folha com a foto embaixo do nome", async () => {
    const { s, b } = casa();
    const r = await receitaDoLink(s, { url: URL_BOLO, bloco: "receitas" }, como());
    assert.match(r.texto, /^Folha criada com a receita de receitas\.exemplo: .*Bolo de cenoura.*id: /);
    assert.equal(r.events[0].page.block, b.id);
    assert.match(r.events[0].page.text, /^Bolo de cenoura\n\[Foto foto000001\]\nRende 8/);
    const sem = await receitaDoLink(s, { url: URL_BOLO, bloco: b.id }, como({ foto: async () => "", ler: async () => ({ texto: FOLHA, site: "receitas.exemplo", foto: "", passos: 0 }) }));
    assert.match(sem.texto, /Sem a foto\. O site não trouxe o modo de preparo\./);
    assert.equal(sem.events[0].page.text, FOLHA);
  });
  it("desligada, sem o link, com um bloco que não existe ou um site que falha: a frase", async () => {
    const { s } = casa();
    await assert.rejects(receitaDoLink(s, { url: "x", bloco: "Receitas" }, null), /desligada no MemorIA/);
    await assert.rejects(receitaDoLink(s, { bloco: "Receitas" }, como()), /Falta a url/);
    await assert.rejects(receitaDoLink(s, { url: "x", bloco: "Nada" }, como()), /Bloco não encontrado/);
    await assert.rejects(receitaDoLink(s, { url: "x", bloco: "Receitas", outra: 1 }, como()), /outra/);
    await assert.rejects(receitaDoLink(s, null, como()), /Falta a url/);
    await assert.rejects(receitaDoLink(s, { url: "x", bloco: "Receitas" }, como({ ler: async () => { throw Object.assign(new Error("Não abriu."), { code: "site" }); } })), (e) => e instanceof ToolError && e.message === "Não abriu.");
    await assert.rejects(receitaDoLink(s, { url: "x", bloco: "Receitas" }, como({ ler: async () => { throw new TypeError("programa"); } })), TypeError);
    assert.throws(() => callTool("receita_do_link", { url: "x", bloco: "Receitas" }, { store: s }), /desligada no MemorIA/);
    assert.equal(listTools(recursosDe({})).ferramentas.some((f) => f.nome === "receita_do_link"), false);
    assert.equal(listTools(recursosDe({ receita_on: true })).ferramentas.some((f) => f.nome === "receita_do_link"), true);
  });
});

describe("o servidor", () => {
  after(fechar);
  it("a rota só com a chave ligada: a receita, a foto e o erro; e a ferramenta grava a foto", async () => {
    const s = await site({ "/bolo": [200, {}, ld({ ...BOLO, image: "/f.jpg" })], "/f.jpg": [200, { "content-type": "image/jpeg" }, JPEG], "/pudim": [200, {}, PAGINA], "/barra": [403, {}, ""] });
    const dir = tmpDir("memoria-serv-");
    const c = await ligar({ blocks: [{ id: "receitas001", name: "Receitas", order: 1, created: 1 }], pages: [] }, { dir, env: { MEMORIA_SITE_TESTE: "1" } });
    const ana = await c.tela("u-ana");
    const pede = async (url) => {
      const r = await fetch(`${c.url}/api/receita`, { method: "POST", body: typeof url === "string" ? JSON.stringify({ url }) : url });
      return [r.status, await r.json()];
    };
    assert.deepEqual((await pede(`${s.url}/bolo`)).map((x) => x.code || x), [409, "receita_off"]);
    await ana("settings/save", { app: { receita_on: true, correria: true } });
    const [st, r] = await pede(`${s.url}/bolo`);
    assert.deepEqual([st, r.titulo, r.passos, r.foto], [200, "Bolo de cenoura", 2, { mime: "image/jpeg", data: JPEG.toString("base64") }]);
    assert.equal((await pede("bolo de cenoura"))[0], 400);
    assert.equal((await pede(Buffer.from("{")))[0], 400);
    assert.equal((await pede(`${s.url}/${"a".repeat(11000)}`))[0], 413);
    assert.equal((await pede("https://www.tiktok.com/x"))[0], 409);
    assert.deepEqual((await pede(`${s.url}/barra`)).map((x) => x.code || x), [502, "barrou"]);
    // a página sem a receita arrumada vai à IA (a do Home Assistant de mentira não devolve uma receita)
    const [, semReceita] = await pede(`${s.url}/pudim`);
    assert.ok(semReceita.error, JSON.stringify(semReceita));
    await ana("settings/save", { app: { ai_off: true } });
    assert.match((await pede(`${s.url}/pudim`))[1].error, /precisa da IA/);
    // o CorrerIA: a folha e a foto guardada
    const { chave } = JSON.parse(fs.readFileSync(path.join(c.share, "correria.json"), "utf8"));
    const usa = await fetch(`${c.url}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${chave}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: "receita_do_link", argumentos: { url: `${s.url}/bolo`, bloco: "Receitas" }, pessoa: { id: "person.ana", nome: "Ana" } }) });
    const dito = await usa.json();
    assert.match(String(dito.texto), /^Folha criada com a receita de 127\.0\.0\.1/, JSON.stringify(dito));
    const folha = (await ana("bootstrap")).data.pages.find((p) => /^Bolo de cenoura/.test(p.text));
    const id = /\[Foto (\w+)\]/.exec(folha.text)[1];
    assert.equal((await fetch(`${c.url}/foto/${id}`)).status, 200);
  });
});
