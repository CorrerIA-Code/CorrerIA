// CronologIA: a chuva nos compromissos, a faixa do INMET no Agora e o cartão Tempo das Integrações. Tudo inventado.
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
const { click, fire, render, text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const { noticeLink } = await import("../../rootfs/app/integrations/inmet.js");

const H = 3600000;
const fullScreen = (t) => Math.floor(t / H) * H;
const nothingVal = text;
/** O app da prévia com a previsão: seco e 27° nas próximas 2 horas, chuva e 22° daí em diante. */
async function newApp(duration = {}, options = { tempo_on: true }) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 40 && !(app._ready && app._home); i++) await new Promise((r) => setTimeout(r, 25));
  const h0 = fullScreen(app._now);
  const hourList = Array.from({ length: 30 }, (_, i) => (i < 2 ? [h0 + i * H, 27, 10, null, "sunny"] : [h0 + i * H, 22, 75, 3, "rainy"]));
  app._home = { ...app._home, tempo: { tem: true, horas: hourList, dias: [], ...duration } };
  app._prefs = { ...app._prefs, app: { ...app._prefs.app, ...options } };
  app.salvou = [];
  app._saveAppPrefs = (p) => {
    app.salvou.push(p);
    app._prefs = { ...app._prefs, app: { ...app._prefs.app, ...p } };
  };
  return app;
}
const event = (app, src, until, more = {}) => toEvent(app._cals()[0].id, { uid: "x", summary: "Churrasco", start: new Date(app._now + src * H).toISOString(), end: new Date(app._now + until * H).toISOString(), ...more });

describe("o tempo nos compromissos", () => {
  it("a linha e a ficha dizem a hora da chuva e a temperatura do começo", async () => {
    const app = await newApp();
    const e = event(app, 1, 4, { location: "Parque" });
    const h = new Date(fullScreen(app._now) + 2 * H).getHours();
    assert.equal(app._timeText(e), `Chuva às ${h}h · 27°`);
    assert.match(nothingVal(app._renderRow(e, new Date(app._now))), new RegExp(`Chuva às ${h}h · 27° · Parque`));
    assert.match(nothingVal(app._renderTimeFact(e)), new RegExp(`^Chuva às ${h}h · 27° · 75% de chance$`));
    const dry = event(app, 0.01, 0.5);
    assert.match(nothingVal(app._renderRow(dry, new Date(app._now))), /27°/);
    assert.equal(/Chuva/.test(app._timeText(dry)), false);
  });
  it("desligado, sem previsão, pela internet, com ninguém em casa ou de outro tipo: nada", async () => {
    const app = await newApp();
    assert.equal(app._timeText(event(app, 1, 2, { location: "https://meet.google.com/abc" })), "");
    assert.equal(app._timeText({ ...event(app, 1, 2), kind: { kind: "remedio" } }), "");
    assert.notEqual(app._timeText(event(app, 1, 2)), "");
    const day = new Date(app._now - 86400000).toISOString().slice(0, 10);
    app._prefs.app.away = { from: day, to: "2099-01-01" };
    assert.equal(app._timeText(event(app, 1, 2)), "");
    assert.equal((await newApp({}, {}))._timeText(event(app, 1, 2)), "", "a chave desligada");
    assert.equal((await newApp({ horas: undefined }))._timeText(event(app, 1, 2)), "", "sem a previsão");
    const empty = await newApp({}, {});
    assert.equal(empty._renderTime(event(app, 1, 2)), "");
    assert.equal(nothingVal(empty._renderTimeFact(event(app, 1, 2))), "");
  });
  it("o de dia todo leva a previsão do dia, na ficha", async () => {
    const app = await newApp();
    const d = new Date(app._now + 3 * 86400000);
    const [y, m, dd] = [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"), String(d.getDate()).padStart(2, "0")];
    app._home.tempo.dias = [[`${y}-${m}-${dd}`, 25, 17, null, null, "cloudy"]];
    const end = new Date(y, d.getMonth(), d.getDate() + 1);
    const e = toEvent(app._cals()[0].id, { uid: "d", summary: "Feira", start: `${y}-${m}-${dd}`, end: `${end.getFullYear()}-${String(end.getMonth() + 1).padStart(2, "0")}-${String(end.getDate()).padStart(2, "0")}` });
    assert.equal(nothingVal(app._renderTimeFact(e)), "17° a 25°");
    assert.equal(app._timeText(e), "", "só na ficha");
    assert.equal(app._renderTime(e), "");
  });
});

describe("os avisos do INMET", () => {
  const notice = (app, more = {}) => ({ id: "101", evento: "Tempestade", grau: 2, inicio: app._now - H, fim: app._now + 2 * H, texto: "Chuva forte.", ...more });
  it("uma faixa por aviso no alto do Agora, com até quando e o link; o que acabou sai", async () => {
    const app = await newApp();
    app._home.tempo.avisos = [notice(app, { id: "7", grau: 3 }), notice(app), notice(app, { fim: app._now - 1 })];
    const screen = app._renderWeatherNotices();
    assert.equal(screen.length, 2);
    assert.match(screen.map(nothingVal).join(" "), /Tempestade: grande perigo Até .* Chuva forte\. Ver no INMET Tempestade: perigo Até/);
    const [serious, common] = screen.map((x) => render(x).html);
    assert.ok(/time-notice serious/.test(serious) && !/time-notice serious/.test(common));
    assert.ok(serious.includes(noticeLink({ id: "7" }, "https://avisos.inmet.gov.br")));
    assert.equal((await newApp({ avisos: undefined }))._renderWeatherNotices().length, 0);
  });
  it("os avisos que não chegam há horas também aparecem no Agora", async () => {
    const app = await newApp({ silent: [{ fonte: "do INMET", desde: Date.now() }, { fonte: "da Defesa Civil", desde: Date.now(), mudou: true }] });
    const [band, ...rest] = app._renderWeatherNotices();
    assert.deepEqual(rest, []);
    assert.match(nothingVal(band), /^Os avisos de tempo não estão chegando Os do INMET, desde hoje às \d\d:\d\d; Os da Defesa Civil, desde hoje às .*A lista mudou de formato, e o CronologIA não consegue ler\. .*a previsão continua.* Ver no INMET$/);
  });
  it("o da Defesa Civil diz o que fazer, quem mandou e leva à página do governo", async () => {
    const app = await newApp();
    app._home.tempo.avisos = [notice(app, { fonte: "defesa", evento: "Vendaval", texto: "Ventos de 90 km/h.", fazer: "Ligue 199.", quem: "Defesa Civil de Goiás", link: "https://www.gov.br/x/saiba-como-agir" })];
    const [band] = app._renderWeatherNotices();
    assert.match(nothingVal(band), /Vendaval: alerta da Defesa Civil Até .* Ventos de 90 km\/h\. Ligue 199\. Fonte: Defesa Civil de Goiás\. O que fazer em cada caso$/);
    assert.ok(render(band).html.includes("saiba-como-agir"));
    app._home.tempo.avisos = [notice(app, { fonte: "defesa", evento: "Vendaval", texto: "Ventos.", quem: "Defesa Civil" })];
    assert.doesNotMatch(nothingVal(app._renderWeatherNotices()[0]), /O que fazer em cada caso/, "sem o link do alerta, nenhum link");
  });
});

describe("Configurações › Integrações › Tempo", () => {
  const dashboard = (app) => app._renderWeatherPanel();
  const change = (screen, label, value) => fire(screen, label, "change", { target: typeof value === "boolean" ? { checked: value } : { value: value } });
  it("as duas chaves gravam a opção; desligar tira", async () => {
    const app = await newApp({}, {});
    const screen = dashboard(app);
    assert.match(nothingVal(screen), /^Tempo A chuva na sua agenda e os avisos de tempestade\. Mostrar o tempo nos compromissos .* Avisar na véspera se vai chover No celular de quem tem o compromisso\. Avisos de tempestade Desligados/);
    change(screen, "Mostrar o tempo nos compromissos", true);
    change(screen, "Avisar na véspera se vai chover", true);
    change(screen, "Mostrar o tempo nos compromissos", false);
    assert.deepEqual(app.salvou, [{ tempo_on: true }, { chuva_vespera: true }, { tempo_on: null }]);
  });
  it("sem previsão no Home Assistant, diz o que falta; os avisos do INMET continuam", async () => {
    const app = await newApp({ tem: false });
    const t = nothingVal(dashboard(app));
    assert.match(t, /adicione uma previsão do tempo no Home Assistant/);
    assert.match(t, /Avisos de tempestade/);
    assert.equal(/Mostrar o tempo/.test(t), false);
  });
  it("o estado abre as regiões dele; a região liga; trocar de estado ou Desligados desliga; o Distrito Federal liga na hora", async () => {
    const app = await newApp({}, {});
    change(dashboard(app), "Estado", "GO");
    assert.deepEqual(app.salvou, [], "só o estado ainda não liga nada");
    assert.match(nothingVal(dashboard(app)), /Região Escolha a região Centro Goiano Leste Goiano/);
    change(dashboard(app), "Região", "Norte Goiano");
    assert.deepEqual(app.salvou.at(-1), { inmet: "Norte Goiano" });
    assert.match(nothingVal(dashboard(app)), /Perigo e Grande Perigo chegam no celular de todos da casa\. Fonte: INMET\. Alertas da Defesa Civil/);
    app._home.tempo.mudo = true;
    assert.match(nothingVal(dashboard(app)), /O INMET não está respondendo\. O CronologIA tenta de novo sozinho\. Alertas da Defesa Civil/);
    change(dashboard(app), "Estado", "DF");
    assert.deepEqual(app.salvou.at(-1), { inmet: "Distrito Federal" });
    change(dashboard(app), "Estado", "");
    assert.deepEqual(app.salvou.at(-1), { inmet: null });
    assert.equal(/Região/.test(nothingVal(dashboard(app))), false);
  });
  it("a cidade: busca as da região, liga, desliga e sai junto com a região; sem a lista, o Tentar de novo", async () => {
    const app = await newApp({}, { inmet: "Centro Goiano" });
    const cities = (a) => nothingVal(dashboard(a)).split(" Não avisar entre")[0]; // sem o que vem depois da cidade
    const requested = [];
    let failure = true;
    app.api.cidadesDaRegiao = async (region) => {
      requested.push(region);
      if (failure) throw new Error("fora do ar");
      return [{ ibge: "5200050", nome: "Abadia de Goiás" }, { ibge: "5208707", nome: "Goiânia" }];
    };
    const back = () => new Promise((ok) => setTimeout(ok, 5));
    assert.match(cities(app), /Alertas da Defesa Civil Buscando as cidades…$/);
    await back();
    assert.match(cities(app), /Não consegui buscar a lista de cidades\. Toque em Tentar de novo\. Tentar de novo$/);
    failure = false;
    app._loadCities("Centro Goiano");
    await back();
    assert.match(cities(app), /Alertas da Defesa Civil Desligados Abadia de Goiás Goiânia$/);
    change(dashboard(app), "Cidade", "5208707");
    assert.deepEqual(app.salvou.at(-1), { defesa: { ibge: "5208707", nome: "Goiânia" } });
    assert.match(cities(app), /Os alertas altos e extremos chegam no celular de todos da casa\.$/);
    app._home.tempo.defesaMuda = { desde: Date.now() };
    assert.match(cities(app), /A Defesa Civil não está respondendo desde hoje às \d\d:\d\d\. O CronologIA tenta de novo sozinho\.$/);
    app._home.tempo.defesaMuda.mudou = true;
    assert.match(cities(app), /A lista da Defesa Civil mudou de formato, e os alertas estão parados desde hoje às/);
    change(dashboard(app), "Cidade", "");
    assert.deepEqual(app.salvou.at(-1), { defesa: null });
    change(dashboard(app), "Cidade", "5200050");
    change(dashboard(app), "Região", "Sul Goiano");
    assert.deepEqual(app.salvou.at(-1), { inmet: "Sul Goiano", defesa: null });
    cities(app);
    assert.deepEqual(requested, ["Centro Goiano", "Centro Goiano", "Sul Goiano"]);
  });

  it("o Não avisar entre e de quanto em quanto ler: só com uma região; com o CorrerIA, é o de lá", async () => {
    const app = await newApp({}, {});
    assert.doesNotMatch(nothingVal(dashboard(app)), /Não avisar entre|Ler os avisos/);
    app._prefs.app.inmet = "Centro Goiano";
    app._home.tempo.leitura = 15 * 1024 * 1024;
    assert.match(nothingVal(dashboard(app)), /Avisar sempre Outro .*Mais opções(?! Ler)/, "a dobra começa fechada");
    app._copyNumbers.open("weather");
    assert.match(nothingVal(dashboard(app)), /Não avisar entre 22:00 às 07:00 23:00 às 08:00 Avisar sempre Outro .*Mais opções Ler os avisos a cada 15 min 30 min 1 hora 3 horas 6 horas Outro Gasta perto de 720 MB de internet por dia\./);
    click(dashboard(app), "Avisar sempre");
    assert.deepEqual(app.salvou.at(-1), { nao_avisar: { de: "", ate: "" } });
    click(dashboard(app), "6 horas");
    assert.deepEqual(app.salvou.at(-1), { tempo_cada: 360 });
    assert.match(nothingVal(dashboard(app)), /Gasta perto de 60 MB/);
    app._home.nao_avisar = { de: "23:00", ate: "09:00", correria: true };
    assert.match(nothingVal(dashboard(app)), /Não avisar entre Das 23:00 às 09:00, como no CorrerIA\. Mude lá/);
  });
});
