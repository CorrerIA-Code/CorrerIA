// CronologIA: a chuva nos compromissos, a faixa do INMET no Agora e o cartão Tempo das Integrações. Tudo inventado.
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
const { fire, render, text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const { linkDoAviso } = await import("../../rootfs/app/integrations/inmet.js");

const H = 3600000;
const cheia = (t) => Math.floor(t / H) * H;
const nada = text;
/** O app da prévia com a previsão: seco e 27° nas próximas 2 horas, chuva e 22° daí em diante. */
async function novoApp(tempo = {}, opcoes = { tempo_on: true }) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 40 && !(app._ready && app._home); i++) await new Promise((r) => setTimeout(r, 25));
  const h0 = cheia(app._now);
  const horas = Array.from({ length: 30 }, (_, i) => (i < 2 ? [h0 + i * H, 27, 10, null, "sunny"] : [h0 + i * H, 22, 75, 3, "rainy"]));
  app._home = { ...app._home, tempo: { tem: true, horas, dias: [], ...tempo } };
  app._prefs = { ...app._prefs, app: { ...app._prefs.app, ...opcoes } };
  app.salvou = [];
  app._saveAppPrefs = (p) => {
    app.salvou.push(p);
    app._prefs = { ...app._prefs, app: { ...app._prefs.app, ...p } };
  };
  return app;
}
const evento = (app, de, ate, mais = {}) => toEvent(app._cals()[0].id, { uid: "x", summary: "Churrasco", start: new Date(app._now + de * H).toISOString(), end: new Date(app._now + ate * H).toISOString(), ...mais });

describe("o tempo nos compromissos", () => {
  it("a linha e a ficha dizem a hora da chuva e a temperatura do começo", async () => {
    const app = await novoApp();
    const e = evento(app, 1, 4, { location: "Parque" });
    const h = new Date(cheia(app._now) + 2 * H).getHours();
    assert.equal(app._tempoTexto(e), `Chuva às ${h}h · 27°`);
    assert.match(nada(app._renderRow(e, new Date(app._now))), new RegExp(`Chuva às ${h}h · 27° · Parque`));
    assert.match(nada(app._renderTempoFato(e)), new RegExp(`^Chuva às ${h}h · 27° · 75% de chance$`));
    const seco = evento(app, 0.01, 0.5);
    assert.match(nada(app._renderRow(seco, new Date(app._now))), /27°/);
    assert.equal(/Chuva/.test(app._tempoTexto(seco)), false);
  });
  it("desligado, sem previsão, pela internet, com ninguém em casa ou de outro tipo: nada", async () => {
    const app = await novoApp();
    assert.equal(app._tempoTexto(evento(app, 1, 2, { location: "https://meet.google.com/abc" })), "");
    assert.equal(app._tempoTexto({ ...evento(app, 1, 2), kind: { kind: "remedio" } }), "");
    assert.notEqual(app._tempoTexto(evento(app, 1, 2)), "");
    const dia = new Date(app._now - 86400000).toISOString().slice(0, 10);
    app._prefs.app.away = { from: dia, to: "2099-01-01" };
    assert.equal(app._tempoTexto(evento(app, 1, 2)), "");
    assert.equal((await novoApp({}, {}))._tempoTexto(evento(app, 1, 2)), "", "a chave desligada");
    assert.equal((await novoApp({ horas: undefined }))._tempoTexto(evento(app, 1, 2)), "", "sem a previsão");
    const vazio = await novoApp({}, {});
    assert.equal(vazio._renderTempo(evento(app, 1, 2)), "");
    assert.equal(nada(vazio._renderTempoFato(evento(app, 1, 2))), "");
  });
  it("o de dia todo leva a previsão do dia, na ficha", async () => {
    const app = await novoApp();
    const d = new Date(app._now + 3 * 86400000);
    const [y, m, dd] = [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"), String(d.getDate()).padStart(2, "0")];
    app._home.tempo.dias = [[`${y}-${m}-${dd}`, 25, 17, null, null, "cloudy"]];
    const fim = new Date(y, d.getMonth(), d.getDate() + 1);
    const e = toEvent(app._cals()[0].id, { uid: "d", summary: "Feira", start: `${y}-${m}-${dd}`, end: `${fim.getFullYear()}-${String(fim.getMonth() + 1).padStart(2, "0")}-${String(fim.getDate()).padStart(2, "0")}` });
    assert.equal(nada(app._renderTempoFato(e)), "17° a 25°");
    assert.equal(app._tempoTexto(e), "", "só na ficha");
    assert.equal(app._renderTempo(e), "");
  });
});

describe("os avisos do INMET", () => {
  const aviso = (app, mais = {}) => ({ id: "101", evento: "Tempestade", grau: 2, inicio: app._now - H, fim: app._now + 2 * H, texto: "Chuva forte.", ...mais });
  it("uma faixa por aviso no alto do Agora, com até quando e o link; o que acabou sai", async () => {
    const app = await novoApp();
    app._home.tempo.avisos = [aviso(app, { id: "7", grau: 3 }), aviso(app), aviso(app, { fim: app._now - 1 })];
    const tela = app._renderTempoAvisos();
    assert.equal(tela.length, 2);
    assert.match(tela.map(nada).join(" "), /Tempestade: grande perigo Até .* Chuva forte\. Ver no INMET Tempestade: perigo Até/);
    const [grave, comum] = tela.map((x) => render(x).html);
    assert.ok(/tempo-aviso grave/.test(grave) && !/tempo-aviso grave/.test(comum));
    assert.ok(grave.includes(linkDoAviso({ id: "7" })));
    assert.equal((await novoApp({ avisos: undefined }))._renderTempoAvisos().length, 0);
  });
  it("os avisos que não chegam há horas também aparecem no Agora", async () => {
    const app = await novoApp({ silent: [{ fonte: "do INMET", desde: Date.now() }, { fonte: "da Defesa Civil", desde: Date.now(), mudou: true }] });
    const [faixa, ...resto] = app._renderTempoAvisos();
    assert.deepEqual(resto, []);
    assert.match(nada(faixa), /^Os avisos de tempo não estão chegando Os do INMET, desde hoje às \d\d:\d\d; Os da Defesa Civil, desde hoje às .*A lista mudou de formato, e o CronologIA não consegue ler\. .*a previsão continua.* Ver no INMET$/);
  });
  it("o da Defesa Civil diz o que fazer, quem mandou e leva à página do governo", async () => {
    const app = await novoApp();
    app._home.tempo.avisos = [aviso(app, { fonte: "defesa", evento: "Vendaval", texto: "Ventos de 90 km/h.", fazer: "Ligue 199.", quem: "Defesa Civil de Goiás", link: "https://www.gov.br/x/saiba-como-agir" })];
    const [faixa] = app._renderTempoAvisos();
    assert.match(nada(faixa), /Vendaval: alerta da Defesa Civil Até .* Ventos de 90 km\/h\. Ligue 199\. Fonte: Defesa Civil de Goiás\. O que fazer em cada caso$/);
    assert.ok(render(faixa).html.includes("saiba-como-agir"));
    app._home.tempo.avisos = [aviso(app, { fonte: "defesa", evento: "Vendaval", texto: "Ventos.", quem: "Defesa Civil" })];
    assert.doesNotMatch(nada(app._renderTempoAvisos()[0]), /O que fazer em cada caso/, "sem o link do alerta, nenhum link");
  });
});

describe("Configurações › Integrações › Tempo", () => {
  const painel = (app) => app._renderTempoPanel();
  const muda = (tela, rotulo, valor) => fire(tela, rotulo, "change", { target: typeof valor === "boolean" ? { checked: valor } : { value: valor } });
  it("as duas chaves gravam a opção; desligar tira", async () => {
    const app = await novoApp({}, {});
    const tela = painel(app);
    assert.match(nada(tela), /^Tempo A chuva na sua agenda e os avisos de tempestade\. Mostrar o tempo nos compromissos .* Avisar na véspera se vai chover Às 18h, no celular de quem tem o compromisso\. Avisos de tempestade Desligados/);
    muda(tela, "Mostrar o tempo nos compromissos", true);
    muda(tela, "Avisar na véspera se vai chover", true);
    muda(tela, "Mostrar o tempo nos compromissos", false);
    assert.deepEqual(app.salvou, [{ tempo_on: true }, { chuva_vespera: true }, { tempo_on: null }]);
  });
  it("sem previsão no Home Assistant, diz o que falta; os avisos do INMET continuam", async () => {
    const app = await novoApp({ tem: false });
    const t = nada(painel(app));
    assert.match(t, /adicione uma previsão do tempo no Home Assistant/);
    assert.match(t, /Avisos de tempestade/);
    assert.equal(/Mostrar o tempo/.test(t), false);
  });
  it("o estado abre as regiões dele; a região liga; trocar de estado ou Desligados desliga; o Distrito Federal liga na hora", async () => {
    const app = await novoApp({}, {});
    muda(painel(app), "Estado", "GO");
    assert.deepEqual(app.salvou, [], "só o estado ainda não liga nada");
    assert.match(nada(painel(app)), /Região Escolha a região Centro Goiano Leste Goiano/);
    muda(painel(app), "Região", "Norte Goiano");
    assert.deepEqual(app.salvou.at(-1), { inmet: "Norte Goiano" });
    assert.match(nada(painel(app)), /Perigo e Grande Perigo chegam no celular de todos da casa\. Fonte: INMET\. Alertas da Defesa Civil/);
    app._home.tempo.mudo = true;
    assert.match(nada(painel(app)), /O INMET não está respondendo\. O CronologIA tenta de novo sozinho\. Alertas da Defesa Civil/);
    muda(painel(app), "Estado", "DF");
    assert.deepEqual(app.salvou.at(-1), { inmet: "Distrito Federal" });
    muda(painel(app), "Estado", "");
    assert.deepEqual(app.salvou.at(-1), { inmet: null });
    assert.equal(/Região/.test(nada(painel(app))), false);
  });
  it("a cidade: busca as da região, liga, desliga e sai junto com a região; sem a lista, o Tentar de novo", async () => {
    const app = await novoApp({}, { inmet: "Centro Goiano" });
    const pedidas = [];
    let falha = true;
    app.api.cidadesDaRegiao = async (regiao) => {
      pedidas.push(regiao);
      if (falha) throw new Error("fora do ar");
      return [{ ibge: "5200050", nome: "Abadia de Goiás" }, { ibge: "5208707", nome: "Goiânia" }];
    };
    const volta = () => new Promise((ok) => setTimeout(ok, 5));
    assert.match(nada(painel(app)), /Alertas da Defesa Civil Buscando as cidades…$/);
    await volta();
    assert.match(nada(painel(app)), /A lista de cidades não veio do IBGE\. Tentar de novo$/);
    falha = false;
    app._loadCities("Centro Goiano");
    await volta();
    assert.match(nada(painel(app)), /Alertas da Defesa Civil Desligados Abadia de Goiás Goiânia$/);
    muda(painel(app), "Cidade", "5208707");
    assert.deepEqual(app.salvou.at(-1), { defesa: { ibge: "5208707", nome: "Goiânia" } });
    assert.match(nada(painel(app)), /Os alertas altos e extremos chegam no celular de todos da casa\.$/);
    app._home.tempo.defesaMuda = { desde: Date.now() };
    assert.match(nada(painel(app)), /A Defesa Civil não está respondendo desde hoje às \d\d:\d\d\. O CronologIA tenta de novo sozinho\.$/);
    app._home.tempo.defesaMuda.mudou = true;
    assert.match(nada(painel(app)), /A lista da Defesa Civil mudou de formato, e os alertas estão parados desde hoje às/);
    muda(painel(app), "Cidade", "");
    assert.deepEqual(app.salvou.at(-1), { defesa: null });
    muda(painel(app), "Cidade", "5200050");
    muda(painel(app), "Região", "Sul Goiano");
    assert.deepEqual(app.salvou.at(-1), { inmet: "Sul Goiano", defesa: null });
    nada(painel(app));
    assert.deepEqual(pedidas, ["Centro Goiano", "Centro Goiano", "Sul Goiano"]);
  });
});
