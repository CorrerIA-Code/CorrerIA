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
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { click, text: withNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { parseKind } = await import("../../rootfs/app/services/kinds.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => withNbsp(t).replaceAll("\u00a0", " ");

async function newApp() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  app.avisos = [];
  app._showToast = (sentence, undo) => app.avisos.push([sentence, undo]);
  return app;
}
function oneRoutine(app) {
  for (const [cal, c] of Object.entries(app.api.model.calendars)) for (const e of c.events) if ((parseKind(e.description) || {}).kind === "rotina" && e.uid) return { cal, e };
  throw new Error("sem rotina na prévia");
}
const edit = (app) => {
  const { cal, e } = oneRoutine(app);
  const f = { mode: "edit", kind: "rotina", raw: e, uid: e.uid, origCal: cal };
  app._sheet = "form";
  app._form = f;
  return f;
};

describe("o Aparelho no Opções da rotina", () => {
  it("no Editar: a lista da casa, Marcar sozinha, o Desfazer, mudar para Lembrar depois e tirar", async () => {
    const app = await newApp();
    const f = edit(app);
    assert.match(text(app._renderDevice(f)), /^Aparelho O robô ou a lavadora marca Feito, ou diz a hora de fazer\. Escolher$/);
    click(app._renderDevice(f), "Escolher");
    assert.equal(app._sheet, "aparelho");
    assert.match(text(app._renderDeviceSheet()), /Procurando os aparelhos…/);
    await waits(260);
    const dialog = () => app._renderDeviceSheet();
    assert.match(text(dialog()), /Marcar sozinha Lembrar depois A rotina aparece feita\. Os pontos não vão para ninguém\. Quando/);
    assert.match(text(dialog()), /Robô aspirador Termina · Sala/);
    assert.match(text(dialog()), /Tomada da lavadora Termina · Lavanderia Tomada da lavadora Desliga · Lavanderia/);
    assert.doesNotMatch(text(dialog()), /Procurar/, "até 8, sem busca");
    app._refuse = (field) => (app.recusou = field);
    await app._saveDevice();
    assert.deepEqual([app.recusou, app.avisos.at(-1)[0]], ["aparelho", "Escolha o aparelho"]);
    click(dialog(), /^Robô aspirador/);
    await app._saveDevice();
    assert.equal(app._sheet, "form");
    assert.deepEqual([app.avisos.at(-1)[0], app.avisos.at(-1)[1].label], ["Aparelho ligado à rotina", "Desfazer"]);
    await waits(20);
    assert.match(text(app._renderDevice(app._form)), /Quando Robô aspirador termina, marca Feito\. Mudar$/);
    click(app._renderDevice(app._form), "Mudar");
    await waits(260);
    click(dialog(), "Lembrar depois");
    assert.match(text(dialog()), /A rotina só aparece no dia em que isso acontece, com um aviso no celular de quem faz\./);
    await app._saveDevice();
    await waits(20);
    assert.match(text(app._renderDevice(app._form)), /Quando Robô aspirador termina, a rotina aparece\./);
    assert.deepEqual(app._deviceOfThe(app._form.raw).dias, []);
    click(app._renderDevice(app._form), "Mudar");
    await waits(260);
    click(dialog(), "Tirar o aparelho");
    await waits(120);
    assert.equal(app._deviceOfThe(app._form.raw), null);
    const [sentence, undo] = app.avisos.at(-1);
    assert.equal(sentence, "Aparelho tirado da rotina");
    await undo.run();
    assert.equal(app._deviceOfThe(app._form.raw).modo, "lembra");
    app.api.storeDevice = () => Promise.reject(new Error("fora"));
    await undo.run();
    assert.match(app.avisos.at(-1)[0], /^Não consegui voltar/);
    click(app._renderDevice(app._form), "Mudar");
    await waits(260);
    await app._saveDevice();
    assert.match(app.avisos.at(-1)[0], /^Não consegui guardar o aparelho/);
    assert.deepEqual([app._sheet, app._form.saving], ["aparelho", false]);
    app._setForm({ saving: true });
    assert.match(text(dialog()), /Salvando…/);
    assert.equal(await app._saveDevice(), undefined);
  });
  it("no Adicionar, vai junto ao salvar; sem Desfazer", async () => {
    const app = await newApp();
    app._sheet = "form";
    app._form = { mode: "add", kind: "rotina", aparelho: null };
    click(app._renderDevice(app._form), "Escolher");
    await waits(260);
    click(app._renderDeviceSheet(), /^Lava-louças/);
    await app._saveDevice();
    assert.deepEqual(app._form.aparelho, { id: "sensor.lava_lou_as_0", faz: "terminou", modo: "marca", aparelho: "Lava-louças" });
    assert.deepEqual(app.avisos.at(-1), ["Aparelho ligado à rotina", undefined]);
    await app.api.createEvent("calendar.casa", { summary: "Guardar a louça", description: oneRoutine(app).e.description, start: "2030-01-01", end: "2030-01-02", dtstart: "2030-01-01", dtend: "2030-01-02" }, { aparelho: app._form.aparelho });
    assert.ok(Object.keys(app.api.aparelhos).some((k) => k.startsWith("rotina|guardar a lou")));
  });
  it("muitos aparelhos: a busca; nenhum; e sem resposta, o Tentar de novo", async () => {
    const app = await newApp();
    const f = edit(app);
    const one = (i) => ({ nome: `Tomada ${i}`, onde: i === 9 ? "Sótão" : "", opcoes: [{ id: `switch.t${i}`, faz: "desligou", nome: i === 1 ? "Saída 1" : "" }] });
    app.api.homeDevices = async () => ({ aparelhos: Array.from({ length: 9 }, (_, i) => one(i + 1)) });
    app._openDevice(f);
    await waits(5);
    app._search = { aparelho: "sotao" };
    let t = text(app._renderDeviceSheet());
    assert.match(t, /Tomada 9 Desliga · Sótão/);
    assert.doesNotMatch(t, /Tomada 1 · Saída 1/);
    app._search = { aparelho: "geladeira" };
    assert.match(text(app._renderDeviceSheet()), /Limpar/);
    app._backToParent();
    app._openDevice(f);
    assert.ok(!app._searching("aparelho"), "a busca de antes não fica");
    app.api.homeDevices = async () => ({ aparelhos: [] });
    await app._readDevices();
    assert.match(text(app._renderDeviceSheet()), /Nenhum aparelho diz quando termina, abre ou desliga\./);
    app.api.homeDevices = () => Promise.reject(new Error("x"));
    await app._readDevices();
    t = app._renderDeviceSheet();
    assert.match(text(t), /O CronologIA não respondeu\./);
    app.api.homeDevices = async () => ({ aparelhos: [one(3)] });
    click(t, "Tentar de novo");
    await waits(5);
    assert.match(text(app._renderDeviceSheet()), /Tomada 3/);
  });
  it("a máquina que fala com outras palavras: os estados que ela já teve, e o Salvar pede um", async () => {
    const app = await newApp();
    app._refuse = (field) => (app.recusou = field); // a de verdade espera a tela se desenhar
    app._sheet = "form";
    app._form = { mode: "add", kind: "rotina", aparelho: null };
    click(app._renderDevice(app._form), "Escolher");
    await waits(230);
    const dialog = () => app._renderDeviceSheet();
    click(dialog(), /^Lava-louças/); // a que o CronologIA conhece: Automático, e dá para dizer outro
    await waits(150);
    assert.match(text(dialog()), /Terminou quando o estado é Automático Roupa seca Resfriando/);
    click(dialog(), "Outro aparelho");
    await waits(230);
    assert.match(text(dialog()), /Forno Termina · Cozinha Secadora Termina · Lavanderia Voltar aos conhecidos/);
    click(dialog(), /^Secadora/);
    assert.match(text(dialog()), /Procurando os estados…/);
    await waits(150);
    assert.doesNotMatch(text(dialog()), /Automático/);
    await app._saveDevice();
    assert.deepEqual([app.recusou, app.avisos.at(-1)[0]], ["estados", "Toque no estado que quer dizer que terminou"]);
    click(dialog(), "Roupa seca");
    click(dialog(), "Resfriando");
    click(dialog(), "Resfriando");
    await app._saveDevice();
    assert.deepEqual(app._form.aparelho, { id: "sensor.secadora_0", faz: "terminou", modo: "marca", aparelho: "Secadora", estados: ["Roupa seca"] });
    click(app._renderDevice(app._form), "Mudar"); // aberto de novo, cai na lista dela, com o estado marcado
    await waits(600);
    assert.equal(app._form.outros, true);
    assert.match(text(dialog()), /Terminou quando o estado é Roupa seca/);
    app.api.estadosDoAparelho = () => Promise.reject(new Error("x"));
    await app._leEstados("sensor.secadora_0");
    assert.match(text(dialog()), /O CronologIA não respondeu\./);
    app.api.estadosDoAparelho = async () => ({ estados: [] });
    app._form.estados = [];
    await app._leEstados("sensor.secadora_0");
    assert.match(text(dialog()), /Nenhum estado encontrado\. Use o aparelho uma vez/);
    click(dialog(), "Voltar aos conhecidos");
    await waits(230);
    assert.match(text(dialog()), /Robô aspirador/);
  });
  it("os watts com o ponto dos milhares: 1.500 é 1500, e o que passa do limite é recusado", async () => {
    const app = await newApp();
    app._refuse = () => {};
    for (const [written, stays] of [["1.500", 1500], ["7,5", 7.5], ["", undefined], ["0", null], ["9.000", null]]) {
      app._sheet = "form";
      app._form = { mode: "add", kind: "rotina", aparelho: null };
      app._openSubSheet("aparelho", { modo: "marca", id: "sensor.tomada", faz: "terminou", aparelho: "Tomada", estados: [], ligado: written, outros: false });
      await app._saveDevice();
      if (stays === null) assert.deepEqual([app._sheet, app.avisos.at(-1)[0]], ["aparelho", "Escreva os watts, até 5000"], written);
      else assert.deepEqual([app._sheet, app._form.aparelho.ligado], ["form", stays], written);
    }
  });
  it("fechar a janela enquanto a lista dos aparelhos vem não quebra a tela", async () => {
    const app = await newApp();
    edit(app);
    const reading = app._readDevices();
    app._form = null;
    await reading;
    assert.equal(app._form, null);
  });
  it("no Mês, a que espera o aparelho não deixa o dia em vermelho até ele terminar", async () => {
    const app = await newApp();
    const now = new Date(2026, 10, 18, 10);
    const yesterday = new Date(2026, 10, 17);
    const e = { uid: "u1", summary: "Estender a roupa", kind: { kind: "rotina", who: "Ana" }, description: oneRoutine(app).e.description };
    app._checkOf = () => null;
    const days = (d) => (app._deviceOfThe = () => (d ? { modo: "lembra", dias: d } : null));
    days(null);
    assert.equal(app._dayState([e], yesterday, now), "left");
    days([]);
    assert.equal(app._dayState([e], yesterday, now), "");
    days(["2026-11-17"]);
    assert.equal(app._dayState([e], yesterday, now), "left");
  });
});
