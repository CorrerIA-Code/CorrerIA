// CronologIA: o Aparelho no Opções da rotina: a lista da casa, a busca, Marcar sozinha e Lembrar depois, o Salvar no Editar (com Desfazer) e no
// Adicionar, e a rotina que não aparece no dia em que o aparelho não terminou. Tudo inventado (a prévia).
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const guardado = {};
globalThis.localStorage = { getItem: (k) => (k in guardado ? guardado[k] : null), setItem: (k, v) => (guardado[k] = String(v)), removeItem: (k) => delete guardado[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [nome, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[nome] !== "function") history[nome] = fn;
const { click, text: comNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { parseKind } = await import("../../rootfs/app/services/kinds.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => comNbsp(t).replaceAll("\u00a0", " ");

async function novoApp() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await espera(10);
  app.avisos = [];
  app._showToast = (frase, desfazer) => app.avisos.push([frase, desfazer]);
  return app;
}
function umaRotina(app) {
  for (const [cal, c] of Object.entries(app.api.model.calendars)) for (const e of c.events) if ((parseKind(e.description) || {}).kind === "rotina" && e.uid) return { cal, e };
  throw new Error("sem rotina na prévia");
}
const editar = (app) => {
  const { cal, e } = umaRotina(app);
  const f = { mode: "edit", kind: "rotina", raw: e, uid: e.uid, origCal: cal };
  app._sheet = "form";
  app._form = f;
  return f;
};

describe("o Aparelho no Opções da rotina", () => {
  it("no Editar: a lista da casa, Marcar sozinha, o Desfazer, mudar para Lembrar depois e tirar", async () => {
    const app = await novoApp();
    const f = editar(app);
    assert.match(text(app._renderAparelho(f)), /^Aparelho O robô ou a lavadora marca Feito, ou diz a hora de fazer\. Escolher$/);
    click(app._renderAparelho(f), "Escolher");
    assert.equal(app._sheet, "aparelho");
    assert.match(text(app._renderAparelhoSheet()), /Procurando os aparelhos…/);
    await espera(260);
    const janela = () => app._renderAparelhoSheet();
    assert.match(text(janela()), /Marcar sozinha Lembrar depois A rotina aparece feita\. Os pontos não vão para ninguém\. Quando/);
    assert.match(text(janela()), /Robô aspirador Termina · Sala/);
    assert.match(text(janela()), /Tomada da lavadora Termina · Lavanderia Tomada da lavadora Desliga · Lavanderia/);
    assert.doesNotMatch(text(janela()), /Procurar/, "até 8, sem busca");
    app._recusar = (campo) => (app.recusou = campo);
    await app._saveAparelho();
    assert.deepEqual([app.recusou, app.avisos.at(-1)[0]], ["aparelho", "Escolha o aparelho"]);
    click(janela(), /^Robô aspirador/);
    await app._saveAparelho();
    assert.equal(app._sheet, "form");
    assert.deepEqual([app.avisos.at(-1)[0], app.avisos.at(-1)[1].label], ["Aparelho ligado à rotina", "Desfazer"]);
    await espera(20);
    assert.match(text(app._renderAparelho(app._form)), /Quando Robô aspirador termina, marca Feito\. Mudar$/);
    click(app._renderAparelho(app._form), "Mudar");
    await espera(260);
    click(janela(), "Lembrar depois");
    assert.match(text(janela()), /A rotina só aparece no dia em que isso acontece, com um aviso no celular de quem faz\./);
    await app._saveAparelho();
    await espera(20);
    assert.match(text(app._renderAparelho(app._form)), /Quando Robô aspirador termina, a rotina aparece\./);
    assert.deepEqual(app._aparelhoDo(app._form.raw).dias, []);
    click(app._renderAparelho(app._form), "Mudar");
    await espera(260);
    click(janela(), "Tirar o aparelho");
    await espera(120);
    assert.equal(app._aparelhoDo(app._form.raw), null);
    const [frase, desfazer] = app.avisos.at(-1);
    assert.equal(frase, "Aparelho tirado da rotina");
    await desfazer.run();
    assert.equal(app._aparelhoDo(app._form.raw).modo, "lembra");
    app.api.guardarAparelho = () => Promise.reject(new Error("fora"));
    await desfazer.run();
    assert.match(app.avisos.at(-1)[0], /^Não consegui voltar/);
    click(app._renderAparelho(app._form), "Mudar");
    await espera(260);
    await app._saveAparelho();
    assert.match(app.avisos.at(-1)[0], /^Não consegui guardar o aparelho/);
    assert.deepEqual([app._sheet, app._form.saving], ["aparelho", false]);
    app._setForm({ saving: true });
    assert.match(text(janela()), /Salvando…/);
    assert.equal(await app._saveAparelho(), undefined);
  });
  it("no Adicionar, vai junto ao salvar; sem Desfazer", async () => {
    const app = await novoApp();
    app._sheet = "form";
    app._form = { mode: "add", kind: "rotina", aparelho: null };
    click(app._renderAparelho(app._form), "Escolher");
    await espera(260);
    click(app._renderAparelhoSheet(), /^Lava-louças/);
    await app._saveAparelho();
    assert.deepEqual(app._form.aparelho, { id: "sensor.lava_lou_as_0", faz: "terminou", modo: "marca", aparelho: "Lava-louças" });
    assert.deepEqual(app.avisos.at(-1), ["Aparelho ligado à rotina", undefined]);
    await app.api.createEvent("calendar.casa", { summary: "Guardar a louça", description: umaRotina(app).e.description, start: "2030-01-01", end: "2030-01-02", dtstart: "2030-01-01", dtend: "2030-01-02" }, { aparelho: app._form.aparelho });
    assert.ok(Object.keys(app.api.aparelhos).some((k) => k.startsWith("rotina|guardar a lou")));
  });
  it("muitos aparelhos: a busca; nenhum; e sem resposta, o Tentar de novo", async () => {
    const app = await novoApp();
    const f = editar(app);
    const um = (i) => ({ nome: `Tomada ${i}`, onde: i === 9 ? "Sótão" : "", opcoes: [{ id: `switch.t${i}`, faz: "desligou", nome: i === 1 ? "Saída 1" : "" }] });
    app.api.aparelhosDaCasa = async () => ({ aparelhos: Array.from({ length: 9 }, (_, i) => um(i + 1)) });
    app._abreAparelho(f);
    await espera(5);
    app._busca = { aparelho: "sotao" };
    let t = text(app._renderAparelhoSheet());
    assert.match(t, /Tomada 9 Desliga · Sótão/);
    assert.doesNotMatch(t, /Tomada 1 · Saída 1/);
    app._busca = { aparelho: "geladeira" };
    assert.match(text(app._renderAparelhoSheet()), /Limpar/);
    app._voltarAoPai();
    app._abreAparelho(f);
    assert.ok(!app._buscando("aparelho"), "a busca de antes não fica");
    app.api.aparelhosDaCasa = async () => ({ aparelhos: [] });
    await app._leAparelhos();
    assert.match(text(app._renderAparelhoSheet()), /Nenhum aparelho diz quando termina, abre ou desliga\./);
    app.api.aparelhosDaCasa = () => Promise.reject(new Error("x"));
    await app._leAparelhos();
    t = app._renderAparelhoSheet();
    assert.match(text(t), /O CronologIA não respondeu\./);
    app.api.aparelhosDaCasa = async () => ({ aparelhos: [um(3)] });
    click(t, "Tentar de novo");
    await espera(5);
    assert.match(text(app._renderAparelhoSheet()), /Tomada 3/);
  });
  it("a máquina que fala com outras palavras: os estados que ela já teve, e o Salvar pede um", async () => {
    const app = await novoApp();
    app._form = { mode: "add", kind: "rotina", aparelho: null };
    click(app._renderAparelho(app._form), "Escolher");
    await espera(230);
    const janela = () => app._renderAparelhoSheet();
    click(janela(), /^Lava-louças/); // a que o CronologIA conhece: Automático, e dá para dizer outro
    await espera(150);
    assert.match(text(janela()), /Terminou quando o estado é Automático Roupa seca Resfriando/);
    click(janela(), "Outro aparelho");
    await espera(230);
    assert.match(text(janela()), /Forno Termina · Cozinha Secadora Termina · Lavanderia Voltar aos conhecidos/);
    click(janela(), /^Secadora/);
    assert.match(text(janela()), /Procurando os estados…/);
    await espera(150);
    assert.doesNotMatch(text(janela()), /Automático/);
    await app._saveAparelho();
    assert.deepEqual([app.recusou, app.avisos.at(-1)[0]], ["estados", "Toque no estado que quer dizer que terminou"]);
    click(janela(), "Roupa seca");
    click(janela(), "Resfriando");
    click(janela(), "Resfriando");
    await app._saveAparelho();
    assert.deepEqual(app._form.aparelho, { id: "sensor.secadora_0", faz: "terminou", modo: "marca", aparelho: "Secadora", estados: ["Roupa seca"] });
    click(app._renderAparelho(app._form), "Mudar"); // aberto de novo, cai na lista dela, com o estado marcado
    await espera(600);
    assert.equal(app._form.outros, true);
    assert.match(text(janela()), /Terminou quando o estado é Roupa seca/);
    app.api.estadosDoAparelho = () => Promise.reject(new Error("x"));
    await app._leEstados("sensor.secadora_0");
    assert.match(text(janela()), /O CronologIA não respondeu\./);
    app.api.estadosDoAparelho = async () => ({ estados: [] });
    app._form.estados = [];
    await app._leEstados("sensor.secadora_0");
    assert.match(text(janela()), /Nenhum estado encontrado\. Use o aparelho uma vez/);
    click(janela(), "Voltar aos conhecidos");
    await espera(230);
    assert.match(text(janela()), /Robô aspirador/);
  });
  it("no Mês, a que espera o aparelho não deixa o dia em vermelho até ele terminar", async () => {
    const app = await novoApp();
    const agora = new Date(2026, 10, 18, 10);
    const ontem = new Date(2026, 10, 17);
    const e = { uid: "u1", summary: "Estender a roupa", kind: { kind: "rotina", who: "Ana" }, description: umaRotina(app).e.description };
    app._checkOf = () => null;
    const dias = (d) => (app._aparelhoDo = () => (d ? { modo: "lembra", dias: d } : null));
    dias(null);
    assert.equal(app._dayState([e], ontem, agora), "left");
    dias([]);
    assert.equal(app._dayState([e], ontem, agora), "");
    dias(["2026-11-17"]);
    assert.equal(app._dayState([e], ontem, agora), "left");
  });
});
