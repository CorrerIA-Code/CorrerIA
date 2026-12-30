// tests/ui: CronologIA: a cor de cada cômodo (a do InventarIA, que o ResolvIA passa no integracao.json dele) no botão do Cômodo (o pontinho;
// marcado, o .pick.list.on), na etiqueta da tarefa e da rotina, no ícone do grupo de Agrupar por › Cômodo (e › Quem faz, na cor da pessoa) e no
// Cômodos do Alterar várias. O sem cor fica como era (a porta).
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { render } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { colorById, colorVars } = await import("../../frontend/src/helpers/util.js");
const { placeTags } = await import("../../frontend/src/components/place-tags.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

// a casa (inventada): a Cozinha laranja, o Quarto azul e o Escritório sem cor; a Ana rosa
const ROOMS = [
  { id: "cozinha", nome: "Cozinha", cor: "laranja" },
  { id: "quarto", nome: "Quarto", cor: "azul" },
  { id: "escritorio", nome: "Escritório" },
];
const color = (id, dark = false) => colorVars(colorById(id), dark);
const cat = (kind, summary, over = {}) => ({ key: `c|${summary}`, cal: "calendar.casa", uid: `u-${summary}`, kind, summary, next: "2026-11-20", late: 0, who: "", dose: "", location: "", start: "2026-11-20", end: "2026-11-21", description: `#${kind}`, ...over });

async function newApp() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  app._home = {
    ...(app._home || {}),
    people: [{ name: "Ana", person: "person.ana", cor: "rosa" }],
    todos: { lists: [], items: [], app: { comodos: ROOMS.map((r) => ({ ...r })), equipamentos: [] } },
    catalog: [cat("rotina", "Lavar a louça", { rooms: ["Cozinha"], who: "Ana" }), cat("rotina", "Arrumar a mesa", { rooms: ["Escritório"] }), cat("rotina", "Regar", {})],
  };
  app._dark = false;
  return app;
}

describe("1.214.0: a cor dos cômodos", () => {
  it("a cor do cômodo pelo id ou pelo nome (sem acento); sem cor ou fora da lista, nenhuma", async () => {
    const app = await newApp();
    assert.equal(app._roomColor("cozinha"), color("laranja"));
    assert.equal(app._roomColor("COZINHA"), color("laranja"), "pelo nome, sem caixa");
    assert.equal(app._roomColor("quarto"), color("azul"));
    assert.equal(app._roomColor("Escritório"), "", "o sem cor: neutro");
    assert.equal(app._roomColor("Garagem"), "", "fora da lista: neutro");
    assert.equal(app._roomColor(""), "");
    assert.equal(app._roomColor(null), "");
    app._dark = true;
    assert.equal(app._roomColor("cozinha"), color("laranja", true), "no escuro, as variáveis do escuro");
  });

  it("a etiqueta de um cômodo na cor dele; vários cômodos, todos e os equipamentos, neutros", () => {
    const colorOf = (n) => (n === "Cozinha" ? color("laranja") : "");
    const one = render(placeTags(["Cozinha"], ["Fogão"], [], colorOf)).html;
    assert.ok(one.includes(`<span class="tag room color" style="${color("laranja")}" title="Cozinha">`), "a Cozinha em laranja");
    assert.equal((one.match(/class="tag room"/g) || []).length, 1, "o equipamento neutro");
    assert.equal((render(placeTags(["Escritório"], [], [], colorOf)).html.match(/class="tag room"/g) || []).length, 1, "o sem cor, neutro");
    assert.doesNotMatch(render(placeTags(["Cozinha", "Quarto"], [], [], colorOf)).html, /tag room color/, "Vários cômodos, neutro");
    assert.doesNotMatch(render(placeTags(["Cozinha", "Quarto"], [], ["Cozinha", "Quarto"], colorOf)).html, /tag room color/, "Todos os cômodos, neutro");
    assert.doesNotMatch(render(placeTags(["Cozinha"])).html, /tag room color/, "sem o corDe (antes), neutro");
  });

  it("o Cômodo de Novo › Tarefa e da rotina: o pontinho na cor; marcado, o .pick.list.on; o sem cor com a porta", async () => {
    const app = await newApp();
    const h = render(app._renderRoomEquipFields({ rooms: ["cozinha"], room: "cozinha" }, { equips: false, multiRoom: true })).html;
    assert.ok(h.includes(`class="pick list on" style="${color("laranja")}"`), "a Cozinha marcada, tingida");
    assert.match(h, /class="pick list " style="[^"]*#62B5FF[^"]*"[^>]*><span class="dot"><\/span><span>Quarto<\/span>/, "o Quarto com o pontinho azul");
    assert.match(h, /class="pick  " style=""[^>]*><svg[^>]*>[\s\S]*?<\/svg><span>Escritório<\/span>/, "o Escritório sem cor, com a porta");
  });

  it("Mais › Rotinas: a etiqueta na cor; Agrupar por › Cômodo e › Quem faz com o ícone na cor (os sem, na do app)", async () => {
    const app = await newApp();
    kept["cronologia-rotinas-agrupar"] = '"tipo"';
    const t = render(app._renderCatalog()).html;
    assert.ok(t.includes(`<span class="tag room color" style="${color("laranja")}" title="Cozinha">`), "a etiqueta da Cozinha");
    kept["cronologia-rotinas-agrupar"] = '"comodo"';
    const g = render(app._renderCatalog()).html;
    assert.ok(g.includes(`<span class="sec-ic color" style="${color("laranja")}">`), "o grupo da Cozinha com o ícone laranja");
    assert.match(g, /data-card="agrupar-comodo-Escritório">\s*<div class="chores-head sec-head "><span class="sec-ic accent">/, "o Escritório sem cor: o ícone na cor do app");
    assert.match(g, /data-card="agrupar-comodo-sem">\s*<div class="chores-head sec-head "><span class="sec-ic accent">/, "Sem cômodo: na cor do app");
    kept["cronologia-rotinas-agrupar"] = '"quem"';
    const q = render(app._renderCatalog()).html;
    assert.ok(q.includes(`<span class="sec-ic color" style="${color("rosa")}">`), "o grupo da Ana com o ícone rosa");
    assert.match(q, /data-card="agrupar-quem-sem">\s*<div class="chores-head sec-head "><span class="sec-ic accent">/, "Sem quem faz: na cor do app");
    kept["cronologia-rotinas-agrupar"] = '"tipo"';
  });

  it("Alterar várias › Cômodos: o pontinho na cor; marcado, tingido", async () => {
    const app = await newApp();
    app._cselPicked = () => [{ kind: "rotina" }, { kind: "rotina" }];
    app._openSheet("catbulk", { kind: "rotina", quem: undefined, pontos: undefined, comodos: ["Cozinha"], saving: false });
    const h = render(app._renderCatBulkSheet()).html;
    assert.ok(h.includes(`class="pick list on" style="${color("laranja")}"`), "a Cozinha marcada");
    assert.match(h, /class="pick list " style="[^"]*#62B5FF[^"]*"[^>]*><span class="dot"><\/span><span>Quarto<\/span>/);
    assert.match(h, /class="pick  " style=""[^>]*><svg[^>]*>[\s\S]*?<\/svg><span>Escritório<\/span>/);
  });
});
