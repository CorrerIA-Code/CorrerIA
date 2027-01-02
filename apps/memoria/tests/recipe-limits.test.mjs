// Os limites da receita que vem de um site: a fundura em que ela ainda é achada, o maior tempo, qual das receitas da página vale e onde começa e acaba o
// Modo de preparo; e a lista de funções para quem não tem ajustes. As páginas e as receitas são inventadas.
import test from "node:test";
import assert from "node:assert/strict";
import { checkVideoSites, pageRecipe, pageText, textSteps, timeOf } from "../rootfs/app/services/recipe.js";
import { featuresOf } from "../rootfs/app/ai/tool-list.js";

const SITE = "https://receitas.exemplo/bolo";
const page = (...data) => data.map((d) => `<script type="application/ld+json">${JSON.stringify(d)}</script>`).join("");
const recipe = (more = {}) => ({ "@type": "Recipe", name: "Bolo da Ana", recipeIngredient: ["2 ovos"], ...more });
const read = (...data) => pageRecipe(page(...data), SITE);
/** O mesmo valor dentro de tantas caixas. */
const wrap = (v, times, key) => (times ? { [key]: wrap(v, times - 1, key) } : v);
const steps = (recipeInstructions) => read(recipe({ recipeInstructions })).passos.map((s) => s.texto);

test("a receita é achada até oito caixas para dentro", () => {
  assert.equal(read(wrap(recipe(), 8, "graph"))?.titulo, "Bolo da Ana");
  assert.equal(read(wrap(recipe(), 9, "graph")), null);
});

test("um campo vazio antes da receita não a esconde", () => {
  assert.equal(read({ publisher: null, graph: [recipe()] })?.titulo, "Bolo da Ana");
});

test("só o que é receita vale, mesmo com mais ingredientes", () => {
  const product = { "@type": "Product", name: "Mistura pronta", recipeIngredient: ["farinha", "açúcar", "fermento"] };
  assert.equal(read(product, recipe()).titulo, "Bolo da Ana");
  assert.equal(read(product), null);
});

test("de duas receitas, vale a que tem mais linhas, somados os ingredientes e os passos", () => {
  const many = recipe({ name: "Bolo inteiro", recipeIngredient: ["ovos", "farinha", "leite", "açúcar", "sal"], recipeInstructions: ["Misture tudo."] });
  const few = recipe({ name: "Calda", recipeIngredient: ["água", "açúcar"], recipeInstructions: ["Ferva a água.", "Junte o açúcar.", "Espere esfriar."] });
  assert.equal(read(many, few).titulo, "Bolo inteiro");
  assert.equal(read(few, many).titulo, "Bolo inteiro");
});

test("os passos são lidos até quatro caixas para dentro", () => {
  assert.deepEqual(steps(wrap("Bata os ovos.", 4, "itemListElement")), ["Bata os ovos."]);
  assert.deepEqual(steps(wrap("Bata os ovos.", 5, "itemListElement")), []);
});

test("um passo vazio na página não derruba os outros", () => {
  assert.deepEqual(steps([null, "Bata os ovos.", 5, { text: "Asse." }]), ["Bata os ovos.", "Asse."]);
});

test("uma imagem em branco dá a vez para a seguinte", () => {
  assert.equal(read(recipe({ image: ["", "/bolo.jpg"] })).foto, "https://receitas.exemplo/bolo.jpg");
});

test("o tempo vale até sete dias", () => {
  assert.deepEqual([timeOf("P7D"), timeOf("P7DT1M"), timeOf("PT90M")], ["168 h", "", "1 h 30 min"]);
});

test("o texto para a IA começa 1500 letras antes dos ingredientes", () => {
  const { texto } = pageText(`<p>${"a".repeat(3000)}</p><h2>Ingredientes</h2><p>2 ovos</p>`, SITE);
  assert.equal(texto.indexOf("Ingredientes"), 1500);
  assert.equal(texto.slice(1500), "Ingredientes\n2 ovos");
});

test("o título do Modo de preparo tem menos de 60 letras, e o passo logo abaixo já vale", () => {
  const title = (letters) => "Modo de preparo ".padEnd(letters, "x");
  const text = (letters) => `${title(letters)}\nBata os ovos com o açúcar.\nAsse por meia hora.`;
  assert.deepEqual(textSteps(text(59)).map((s) => s.texto), ["Bata os ovos com o açúcar.", "Asse por meia hora."]);
  assert.deepEqual(textSteps(text(60)), []);
});

test("os passos acabam na primeira linha curta ou sem ponto", () => {
  const list = (line) => textSteps(`Modo de preparo\nBata os ovos com o açúcar.\n${line}\nAsse por meia hora.`).length;
  assert.equal("Sirva bem frio.".length, 15);
  assert.equal(list("Sirva bem frio."), 3);
  assert.equal(list("Sirva já frio."), 1); // 14 letras
  assert.equal(list("Receitas parecidas com esta aqui"), 1);
});

test("a lista dos sites de vídeo vai até 200", () => {
  const sites = (n) => ({ sites: Array.from({ length: n }, (_, i) => `video${i}.exemplo`) });
  assert.doesNotThrow(() => checkVideoSites(sites(200)));
  assert.throws(() => checkVideoSites(sites(201)), /sites de vídeo/);
});

test("sem ajustes gravados, a IA tem as funções que já nascem ligadas", () => {
  const on = (app) => Object.entries(featuresOf(app)).filter(([, v]) => v).map(([k]) => k).sort();
  assert.deepEqual(on(null), ["categorias", "ia", "responsaveis"]);
});
