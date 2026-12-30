// tests/ui: o cartão IA de Integrações (o _renderAiPanel, no app inteiro com a MockApi da prévia) em cada estado: desligada
// (só a chave), verificando, pronta para fotos (com a IA usada, a padrão ou a escolhida, e a das fotos), só lê mensagens,
// não configurada (o Como configurar), a escolhida que sumiu; e pequenos ajudantes: escolher arquivos, o foco no texto da
// janela, mudar um card de lugar dentro dos limites, a busca das Configurações e a Agora sem calendários.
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
const { render, text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  return app;
}

const t = (v) => text(v).replace(/\s+/g, " ");

describe("the card IA", () => {
  it("off: only the switch; checking; ready for photos with the one in use and the one for photos", async () => {
    const app = await open();
    await app._saveAppPrefs({ ai_off: true });
    assert.doesNotMatch(t(app._renderAiPanel()), /Para conversar|Como configurar/);
    await app._saveAppPrefs({ ai_off: null, ai_entity: null, ai_photos: null });
    app._aiChecking = true;
    app._ai = { ready: true, images: true, entities: [] };
    assert.match(t(app._renderAiPanel()), /Verificando…/);
    app._aiChecking = false;
    app._ai = { ready: true, images: true, using: { name: "Claude" }, photos: { name: "Gemini" }, entities: [{ id: "ai_task.a", name: "Claude", available: true, images: true }, { id: "ai_task.b", name: "Ollama", available: false }] };
    const r = t(app._renderAiPanel());
    assert.match(r, /Pronta para ler fotos Usando Claude, a IA padrão do Home Assistant\. Para fotos, Gemini\./);
    assert.match(r, /Ollama \(indisponível\)/);
    assert.doesNotMatch(r, /Como configurar/);
  });
  it("only messages; not set up (how to set it up, with the reason); the chosen ones that are gone", async () => {
    const app = await open();
    await app._saveAppPrefs({ ai_off: null, ai_entity: "ai_task.sumiu", ai_photos: "ai_task.foi" });
    app._aiChecking = false;
    app._ai = { ready: true, images: false, using: { name: "Ollama" }, entities: [] };
    let r = t(app._renderAiPanel());
    assert.match(r, /Só lê mensagens Usando Ollama\./);
    // A escolhida que saiu fica na caixa só pelo nome (cabe no celular); o porquê vai no alto do cartão
    assert.match(r, /Sumiu/);
    assert.match(r, /Foi/);
    assert.doesNotMatch(r, /não encontrada/);
    assert.match(r, /Como configurar/);
    await app._saveAppPrefs({ ai_entity: null, ai_photos: null });
    app._ai = { ready: false, reason: "Nenhuma tarefa de IA." };
    r = t(app._renderAiPanel());
    assert.match(r, /A IA não está pronta Nenhuma tarefa de IA\./);
    assert.doesNotMatch(r, /Para conversar/);
    // Sem IA nenhuma, os passos estão embaixo; com o Claude ou o Gemini do CorrerIA, a lista
    app._ai = { ready: false, sem_ia: true, reason: "Sem IA configurada.", entities: [] };
    assert.match(t(app._renderAiPanel()), /Não configurada Nenhuma IA no Home Assistant\. Siga os passos abaixo\. .*Como configurar/);
    app._ai.entities = [{ id: "correria.claude", name: "Claude (pelo CorrerIA)", available: true, images: true }];
    assert.match(t(app._renderAiPanel()), /Não configurada Nenhuma IA no Home Assistant\. Escolha uma na lista abaixo\. .*Para conversar/);
  });
});

describe("small helpers", () => {
  it("choosing files clicks the right hidden field, emptied first; none on the page: nothing", async () => {
    const app = await open();
    const fields = { "#cr-scan": { value: "a", cliques: 0, click() { this.cliques++; } }, "#cr-ics": { value: "b", cliques: 0, click() { this.cliques++; } } };
    Object.defineProperty(app, "renderRoot", { value: { querySelector: (s) => fields[s] || null, querySelectorAll: () => [] }, configurable: true });
    app._pickFiles("scan");
    app._pickFiles("ics");
    app._pickFiles("fotos");
    assert.deepEqual(Object.values(fields).map((c) => [c.value, c.cliques]), [["", 1], ["", 1]]);
  });
  it("the focus on the text of the window, after drawing; no text: nothing", async () => {
    const app = await open();
    const ta = { focos: 0, focus() { this.focos++; } };
    let has = true;
    Object.defineProperty(app, "renderRoot", { value: { querySelector: () => (has ? ta : null), querySelectorAll: () => [] }, configurable: true });
    Object.defineProperty(app, "updateComplete", { get: () => Promise.resolve(true), configurable: true });
    app._focusSheetText();
    await new Promise((r) => setImmediate(r));
    has = false;
    app._focusSheetText();
    await new Promise((r) => setImmediate(r));
    assert.equal(ta.focos, 1);
  });
  it("a card moves one place, not past the ends; one that is not there: nothing", async () => {
    const app = await open();
    const savedItems = [];
    app._saveNowOrder = (ids) => savedItems.push(ids.slice(0, 2));
    const [a, b] = app._nowOrder();
    app._moveNowCard(a, -1);
    app._moveNowCard("nada", 1);
    app._moveNowCard(app._nowOrder().at(-1), 1);
    app._moveNowCard(a, 1);
    assert.deepEqual(savedItems, [[b, a]]);
  });
  it("the search of Configurações: hides what does not match and says when nothing did; no page: nothing", async () => {
    const app = await open();
    app._searchConfig();
    const nothingVal = { hidden: true };
    Object.defineProperty(app, "renderRoot", { value: { querySelector: (s) => (s === "#config-nothing" ? nothingVal : {}), querySelectorAll: () => [] }, configurable: true });
    app._searchCards = () => false;
    app._searching = () => true;
    app._searchConfig();
    assert.equal(nothingVal.hidden, false);
    app._searchCards = () => true;
    app._searchConfig();
    assert.equal(nothingVal.hidden, true);
    // cleared: the box of the results goes away, and the phrase with it
    nothingVal.hidden = false;
    Object.defineProperty(app, "renderRoot", { value: { querySelector: (s) => (s === "#config-nothing" ? nothingVal : null), querySelectorAll: () => [] }, configurable: true });
    app._searchConfig();
    assert.equal(nothingVal.hidden, true);
  });
  it("Agora without calendars: how to begin one", async () => {
    const app = await open();
    assert.match(t(app._renderNoCalendars()), /Agora Vamos começar O CronologIA mostra os calendários do Home Assistant\. Adicione o primeiro\. Adicionar calendários/);
  });
});

describe("the card Falar", () => {
  it("checking; ready (the chosen one missing: the automatic); not ready with how to set it up; the chosen one gone from the list", async () => {
    const app = await open();
    app._voice = null;
    assert.match(t(app._renderVoicePanel()), /Verificando…/);
    await app._saveAppPrefs({ voice_engine: "stt.sumiu" });
    app._voice = { ready: true, name: "Whisper", missing: true, options: [{ id: "stt.w", name: "Whisper" }], auto: { name: "Whisper" } };
    let r = t(app._renderVoicePanel());
    assert.match(r, /Pronto para ouvir Transcreve com Whisper\. O escolhido não foi encontrado: usando o automático\./);
    assert.match(r, /Automático: Whisper/);
    assert.match(r, /stt\.sumiu \(não encontrado\)/);
    assert.doesNotMatch(r, /Como configurar/);
    // O Gemini do CorrerIA escolhido: para onde o áudio vai; sem ele lá, só que não foi encontrado
    await app._saveAppPrefs({ voice_engine: "correria.gemini" });
    app._voice = { ready: true, name: "Gemini (pelo CorrerIA)", missing: false, options: [{ id: "correria.gemini", name: "Gemini (pelo CorrerIA)", notice: "O áudio vai para o Google, na frase da tabela." }], auto: null };
    assert.match(t(app._renderVoicePanel()), /Transcreve com Gemini \(pelo CorrerIA\)\. .*O áudio vai para o Google, na frase da tabela\./);
    app._voice = { ready: true, name: "Whisper", missing: true, options: [{ id: "stt.w", name: "Whisper" }], auto: { name: "Whisper" } };
    r = t(app._renderVoicePanel());
    assert.match(r, /Gemini \(pelo CorrerIA\) \(não encontrado\)/);
    assert.doesNotMatch(r, /vai para o Google/);
    // O ChatGPT, com o aviso dele
    await app._saveAppPrefs({ voice_engine: "correria.chatgpt" });
    assert.match(t(app._renderVoicePanel()), /ChatGPT \(pelo CorrerIA\) \(não encontrado\)/);
    app._voice = { ready: true, name: "ChatGPT (pelo CorrerIA)", missing: false, options: [{ id: "correria.chatgpt", name: "ChatGPT (pelo CorrerIA)", notice: "O áudio vai para a OpenAI." }], auto: null };
    assert.match(t(app._renderVoicePanel()), /Transcreve com ChatGPT \(pelo CorrerIA\)\. .*O áudio vai para a OpenAI\./);
    await app._saveAppPrefs({ voice_engine: null });
    app._voice = { ready: false };
    r = t(app._renderVoicePanel());
    assert.match(r, /Sem fala para texto/);
    assert.match(r, /Como configurar/);
    assert.doesNotMatch(r, /Passar a fala para texto Automático/, "no options and nothing chosen: no list");
  });
  it("Verificar de novo reads again; a failure says why; no way to ask: nothing", async () => {
    const app = await open();
    app.api.voiceStatus = async () => Promise.reject(new Error("sem resposta"));
    await app._loadVoice(true);
    assert.deepEqual(app._voice, { ready: false, fora: true, reason: "sem resposta" });
    app.api.voiceStatus = async () => Promise.reject(new TypeError("Failed to fetch"));
    await app._loadVoice(true);
    assert.match(app._voice.reason, /^Sem conexão com o /, "without the connection: the family's sentence");
    app.api.voiceStatus = undefined;
    app._voice = { ready: true };
    await app._loadVoice(true);
    assert.deepEqual(app._voice, { ready: true });
  });
});

describe("the clock of a ticket, the order of the cards and the app offline", () => {
  it("the clock: a long appointment is the whole dial; a short one has its arc, and while it goes on, the part gone by; none: only the hands", async () => {
    const app = await open();
    const d = (h, m = 0) => new Date(2026, 10, 17, h, m);
    const h = (v) => render(v).html;
    assert.match(h(app._clock({ start: d(8), end: d(21) }, d(12))), /A 34 34 0 1 1 39\.99 6/, "12 hours or more: the whole circle");
    const alive = h(app._clock({ start: d(11), end: d(13) }, d(12), true));
    assert.match(alive, /class="span faint"/);
    assert.equal((alive.match(/class="span"/g) || []).length, 1, "the part gone by");
    const far = h(app._clock({ start: d(1), end: d(10) }, d(12)));
    assert.match(far, /A 34 34 0 1 1 /, "more than half the dial: the large arc");
    assert.doesNotMatch(h(app._clock(null, d(12))), /span/);
    assert.doesNotMatch(h(app._clock({ start: d(8), end: d(21) }, d(12), true)), /class="span"/, "a long one going on: no part gone by");
  });
  it("a card dropped on another goes to its place; on itself or on nothing, nothing; Voltar à ordem de sempre disabled in the order of always (1.199.3)", async () => {
    const app = await open();
    const savedItems = [];
    app._saveNowOrder = (ids) => savedItems.push(ids);
    const ids = app._nowOrder();
    app._dropNowCard(ids[0], ids[0]);
    app._dropNowCard("nada", ids[0]);
    app._dropNowCard(ids[0], ids[2]);
    assert.equal(savedItems.length, 1);
    assert.deepEqual(savedItems[0].slice(0, 3), [ids[1], ids[2], ids[0]]);
    // Sempre; na ordem de sempre, desativado
    assert.match(render(app._renderNowCardsSheet()).html, /<div class="sheet-actions">\s*<button class="btn outline" disabled/);
    app._nowOrder = () => [...ids].reverse();
    assert.match(render(app._renderNowCardsSheet()).html, /<div class="sheet-actions">\s*<button class="btn outline"\s+data-on-click/);
  });
  it("1.230.0 (como no ResolvIA): escondidos todos os que apareceriam, o Agora diz onde mostrar; com um à vista, ou sem nada para mostrar, não", async () => {
    const SENTENCE = /Todos os cartões estão escondidos\. Mostre algum em Ordem dos cartões\. Ordem dos cartões$/;
    const app = await open();
    for (let i = 0; i < 100 && !(app._home && (app._ix().meds || []).length); i++) await waits(10);
    const allItems = app._nowOrder();
    const some = async (ids) => {
      await app._saveAppPrefs({ now_hidden: ids.length ? { [app._nowKey()]: ids } : null });
      return [false, true].map((desk) => ((app._desk = desk), t(app._renderNow()).trim()));
    };
    for (const h of await some([])) assert.doesNotMatch(h, /estão escondidos/);
    for (const h of await some(allItems)) assert.match(h, SENTENCE);
    for (const h of await some(allItems.filter((id) => id !== "search"))) assert.match(h, SENTENCE, "só com a Busca à vista, também");
    for (const h of await some(allItems.filter((id) => id !== "meds"))) {
      assert.match(h, /Remédios de hoje/);
      assert.doesNotMatch(h, /estão escondidos/);
    }
    // os escondidos sem nada para mostrar hoje: não é por estarem escondidos que o Agora está vazio
    for (const f of ["_renderAwayBanner", "_renderMedsPanel", "_renderBillsPanel", "_renderGerenciaNotices", "_renderMemoryPanel", "_renderHomePanel", "_renderTodosPanel"]) app[f] = () => "";
    app._events = () => [];
    for (const h of await some(allItems)) assert.doesNotMatch(h, /estão escondidos/);
    await some([]);
    app._desk = false;
  });
  it("the switch Mostrar; a card off leaves Agora, per person", async () => {
    const app = await open();
    let h = render(app._renderNowCardsSheet()).html;
    assert.match(t(app._renderNowCardsSheet()), /^Ordem dos cartões A ordem do Agora e quais cartões aparecem, só para você\./);
    assert.equal((h.match(/aria-label="Mostrar /g) || []).length, 10, "one switch a card");
    assert.match(h, /checked="true"[^>]*aria-label="Mostrar Busca"/);
    assert.match(render(app._renderNow()).html, /now-search/, "the Busca in Agora");
    app._showNowCard("search", false);
    await waits(20);
    const key = app._nowKey();
    assert.deepEqual(app._app("now_hidden", null), { [key]: ["search"] });
    assert.doesNotMatch(render(app._renderNow()).html, /now-search|home-search/, "off: not in Agora");
    h = render(app._renderNowCardsSheet()).html;
    assert.match(h, /class="row nc-row off" data-card="search"/);
    assert.match(h, /checked="false"[^>]*aria-label="Mostrar Busca"/);
    // one with a line under it (empty or the integration off): hidden, without the line
    app._showNowCard("home", false);
    await waits(20);
    assert.doesNotMatch(render(app._renderNowCardsSheet()).html, /data-card="home">(?:(?!<\/li>)[\s\S])*class="hint"/);
    // the computer: the Busca off leaves the side too
    app._desk = true;
    assert.doesNotMatch(render(app._renderNow()).html, /now-search|home-search/);
    app._desk = false;
    // another person: nothing hidden
    const who = app._nowKey;
    app._nowKey = () => "Outra";
    assert.equal(app._nowHidden().size, 0);
    app._nowKey = who;
    // Voltar à ordem de sempre: only the order
    app._saveNowOrder([...app._nowOrder()].reverse());
    await waits(20);
    app._saveNowOrder(null);
    await waits(20);
    assert.deepEqual([...app._nowHidden()], ["search", "home"]);
    // the switch brings them back; none hidden: the setting goes away
    app._showNowCard("home", true);
    await waits(20);
    app._showNowCard("search", true);
    await waits(20);
    assert.equal(app._app("now_hidden", null), null);
    assert.match(render(app._renderNow()).html, /now-search/);
  });
  it("1.219.0: o cartão escondido na Ordem dos cartões não conta no número vermelho do Agora", async () => {
    const app = await open();
    // um remédio atrasado, uma conta vencida, uma rotina de ontem e uma manutenção vencida
    const account = () => {
      const { _ix, _billsList } = app;
      const real = app._ix();
      app._ix = () => ({ ...real, meds: [{ state: "atrasado" }], routines: [{ yesterday: true }], maint: [{ state: "vencida" }] });
      app._billsList = () => [{ overdue: true }];
      try {
        return app._nowAttention();
      } finally {
        Object.assign(app, { _ix, _billsList });
      }
    };
    assert.equal(account(), 4);
    for (const [card, n] of [["meds", 3], ["bills", 2], ["home", 0]]) {
      app._showNowCard(card, false);
      await waits(20);
      assert.equal(account(), n, card);
    }
    for (const card of ["meds", "bills", "home"]) {
      app._showNowCard(card, true);
      await waits(20);
    }
    assert.equal(account(), 4);
  });
  it("offline: the warning on top, once, with who is away: the app or Home Assistant", async () => {
    const app = await open();
    app._path = "";
    assert.doesNotMatch(t(app.render()), /Reconectando/);
    app._onHa(false);
    assert.equal(t(app.render()).match(/Reconectando/g).length, 1);
    assert.match(t(app.render()), /Sem conexão com o Home Assistant\. Reconectando…/);
    app._online = false;
    assert.equal(t(app.render()).match(/Reconectando/g).length, 1);
    assert.match(t(app.render()), /Sem conexão com o CronologIA\. Reconectando…/);
  });
  it("Home Assistant is back: the AI, the Falar and the events are read again; before the app opens, the message of the loading", async () => {
    const app = await open();
    const done = [];
    app._refreshAi = () => done.push("ia");
    app._loadVoice = (fresh) => done.push(`falar ${fresh}`);
    app._store = { ...app._store, reloadAll: () => done.push("eventos") };
    app._onHa(false);
    assert.deepEqual(done, []);
    app._onHa(true);
    assert.deepEqual(done, ["ia", "falar true", "eventos"]);
    app._ready = false;
    app._onHa(false);
    assert.match(t(app.render()), /Sem conexão com o Home Assistant\. Reconectando…/);
    app._onHa(true);
    assert.equal(t(app.render()), "", "the logo of the opening, which is in the page");
    assert.equal(done.length, 3, "not open yet: the boot reads it all");
  });
});

describe("Mais › Calendários: what each line says; the sidebar", () => {
  it("did not load, unavailable, creates and edits, only creates, only reads; the device in front", async () => {
    const app = await open();
    const color = { id: "azul", fill: "#4dabf7", ink: "#1c7ed6" };
    const c = (id, o) => ({ id, name: id, group: "Local", icon: "calendar", color: color, ...o });
    app._cals = () => [c("a", { device: "Google", canCreate: true, canUpdate: true }), c("b", { unavailable: true }), c("x", { canCreate: true }), c("d", {}), c("e", { hidden: true })];
    app._store = { ...app._store, errors: () => new Map([["a", "falhou"]]) };
    const r = t(app._renderCalendarsTab());
    assert.match(r, /a Google · não carregou/);
    assert.match(r, /b indisponível/);
    assert.match(r, /x cria compromissos/);
    assert.match(r, /d só leitura/);
  });
  it("the sidebar: the calendars (shown of all), and the version at the foot", async () => {
    const app = await open();
    app._version = "1.2.3";
    app._wide = app._desk = true;
    globalThis.innerWidth = 1280;
    app._path = "";
    const r = t(app.render());
    assert.match(r, /CronologIA 1\.2\.3/);
    app._version = "";
    assert.match(t(app.render()), /CronologIA/);
  });
});
