// A receita que uma página traz (services/recipe.js), nos cantos: o que o site escreveu pela metade, a receita dentro de outra coisa, a de verdade entre
// duas, e onde o modo de preparo acaba. Páginas inventadas, sem rede.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { checkVideoSites, pageRecipe, textSteps, timeOf } from "../rootfs/app/services/recipe.js";

const URL_OF = "https://exemplo.com.br/bolo";
/** Uma página com estes dados arrumados. */
const page = (...data) => pageRecipe(`<html>${data.map((d) => `<script type="application/ld+json">${JSON.stringify(d)}</script>`).join("")}</html>`, URL_OF);
const recipe = (extra = {}) => ({ "@type": "Recipe", name: "Bolo de fubá", recipeIngredient: ["2 ovos"], recipeInstructions: ["Misture."], ...extra });
/** O mesmo valor dentro de n caixas. */
const inside = (value, n, box) => (n ? box(inside(value, n - 1, box)) : value);

describe("a receita arrumada da página", () => {
  it("um pedaço vazio antes dela não a esconde", () => {
    assert.equal(page({ autor: null, lista: [null, 5, "texto"], "@graph": [null, recipe()] }).titulo, "Bolo de fubá");
  });

  it("é achada até oito níveis para dentro, e não mais", () => {
    const nested = (n) => page(inside(recipe(), n, (x) => ({ mainEntity: x })));
    assert.equal(nested(8).titulo, "Bolo de fubá");
    assert.equal(nested(9), null);
  });

  it("outra coisa com nome e ingredientes não é uma receita", () => {
    assert.equal(page(recipe({ "@type": "HowTo" })), null);
    assert.equal(page(recipe({ "@type": ["Thing", "https://schema.org/Recipe"] })).titulo, "Bolo de fubá");
  });

  it("entre duas, vale a que tem mais ingredientes e passos juntos", () => {
    const small = recipe({ name: "Cobertura", recipeInstructions: ["Misture.", "Aqueça.", "Espere."] }); // 1 e 3
    const big = recipe({ name: "Bolo", recipeIngredient: ["2 ovos", "1 xícara de fubá", "leite", "sal", "açúcar"] }); // 5 e 1
    for (const two of [[small, big], [big, small]]) assert.equal(page(...two).titulo, "Bolo");
  });

  it("os passos vêm de dentro das partes, até quatro níveis, e um vazio no meio não atrapalha", () => {
    const steps = (recipeInstructions) => page(recipe({ recipeInstructions })).passos.map((p) => p.texto);
    assert.deepEqual(steps([null, "Misture.", 5, { text: "Asse." }, {}]), ["Misture.", "Asse."]);
    const nested = (n) => steps(inside([{ text: "Asse." }], n, (x) => [{ "@type": "HowToSection", itemListElement: x }]));
    assert.deepEqual([nested(1), nested(4), nested(5)], [["Asse."], ["Asse."], []]);
  });

  it("a foto é a primeira que tem um endereço", () => {
    for (const image of [["", "/b.jpg"], [{}, { url: "/b.jpg" }], [null, "", { contentUrl: "/b.jpg" }], "/b.jpg"]) assert.equal(page(recipe({ image })).foto, "https://exemplo.com.br/b.jpg", JSON.stringify(image));
    assert.equal(page(recipe({ image: ["", {}] })).foto, "");
  });

  it("o tempo vale até uma semana inteira", () => {
    assert.deepEqual(["PT1M", "PT1H30M", "P7D", "P7DT1M", "P8D", "PT0M"].map(timeOf), ["1 min", "1 h 30 min", "168 h", "", "", ""]);
  });
});

it("o modo de preparo do texto: desde o primeiro passo, até a primeira linha que não é uma frase", () => {
  const steps = (...rows) => textSteps(["Bolo", "2 ovos", "Modo de preparo", ...rows].join("\n")).map((p) => p.texto);
  assert.deepEqual(steps("Misture os ovos e o fubá.", "Asse por quarenta minutos.", "Compartilhe esta receita com os amigos", "Outra receita que vem depois."), ["Misture os ovos e o fubá.", "Asse por quarenta minutos."]);
  assert.deepEqual(steps("Misture os ovos e o fubá.", "Veja mais!", "Outra receita que vem depois."), ["Misture os ovos e o fubá."]);
  assert.deepEqual([steps("Misture a água."), steps("Misture o sal.")], [["Misture a água."], []], "com menos de 15 letras, é o nome de um botão");
});

it("a lista dos sites de vídeo tem de um a 200 endereços", () => {
  const sites = (n) => Array.from({ length: n }, (_, i) => `video${i}.exemplo`);
  for (const n of [1, 200]) assert.doesNotThrow(() => checkVideoSites({ sites: sites(n) }));
  for (const bad of [sites(0), sites(201), ["sem ponto"], null]) assert.throws(() => checkVideoSites({ sites: bad }), /os sites de vídeo/);
});
