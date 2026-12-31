// frontend/src: usage-panel.js (Uso da IA), look.js (Aparência), swipe.js (arrastar para trocar de aba)
// and data-panel.js (Mais › Configurações › Dados).
import "./_lit.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { html } from "../frontend/vendor/lit-all.min.js";
import { text, click, fire, labels, controls, render, fakeHass, hostOf } from "./_lit.mjs";
import { usagePanel, kTokens, usageStyles } from "../frontend/src/shared/usage-panel.js";
import { USAGE_NAMES } from "../frontend/src/helpers/usage-names.js";
import { themePicker, colorPicker, lookStyles, colorOfDay } from "../frontend/src/shared/look.js";
import { swipeStart, swipeEnd, slideIn } from "../frontend/src/shared/swipe.js";
import { DataMixin } from "../frontend/src/screens/data-panel.js";
import { NoticeDataMixin } from "../frontend/src/shared/data-notice.js";
import { PALETTE } from "../frontend/src/helpers/util.js";
import { local } from "./_helpers.mjs";
import { ofPanel } from "./_panel.mjs";

const NOW = local(2026, 11, 2, 15, 30); // a Monday
const icon = (n) => html`<i data-icon=${n}></i>`;

// ------------------------------------------------------------------ usage-panel.js

describe("usage panel", () => {
  beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW }));
  afterEach(() => mock.timers.reset());
  const days = [
    { dia: "2026-10-27", chamadas: 0 },
    { dia: "2026-10-28", chamadas: 4, erros: 1 },
    { dia: "2026-10-29", chamadas: 2, cota: 2 },
    { dia: "2026-10-30", chamadas: 0 },
    { dia: "2026-10-31", chamadas: 1 },
    { dia: "2026-11-01", chamadas: 0 },
    { dia: "2026-11-02", chamadas: 8 },
  ];
  const U = (over = {}) => ({
    hoje: { chamadas: 8, tokens: 950 },
    semana: { chamadas: 15, tokens: 12345, erros: 1, tipos: { fotos: 3, mensagem: 10, outra: 2 }, ias: { "ai_task.google_ai_task": 15 } },
    mes: { chamadas: 40, tokens: 50000, cota: 2, ias: {} },
    dias: days,
    ultimas: [
      { tipo: "fotos", ia: "ai_task.google_ai_task", resultado: "ok", segundos: 3.25, tokens: 1500, imagens: 2, quando: "2026-11-02T14:05:00-03:00" },
      { tipo: "mensagem", ia: "ai_task.meu_ollama", resultado: "cota", segundos: 0.4, tokens: 0, quando: "2026-10-30T09:07:00-03:00" },
      { tipo: "sugestao", ia: "", resultado: "formato", segundos: 1, tokens: 800, imagens: 1, quando: "não é data" },
    ],
    ...over,
  });
  it("kTokens: up to 999 as is, then in thousands with a comma", () => {
    assert.deepEqual([0, 849.6, 999, 1000, 1250, 12345, undefined].map(kTokens), ["0", "850", "999", "1 mil", "1,3 mil", "12,3 mil", "0"]);
  });
  it("loading while there is no summary", () => {
    assert.equal(text(usagePanel({ u: null, head: html`<h2>Uso</h2>` })), "Uso Carregando…");
    assert.equal(text(usagePanel({ u: {}, head: "" })), "Carregando…");
  });
  it("today, 7 days and the month: tokens, errors or the quota", () => {
    const t = text(usagePanel({ u: U(), head: "", app: "ResolvIA" }));
    assert.match(t, /^Hoje 8 ≈ 950 tokens 7 dias 15 1 com erro Este mês 40 2 recusados pelo limite/);
  });
  it("a bar per day, today chosen; tapping another says that day", () => {
    let picked = null;
    const v = usagePanel({ u: U(), onDay: (d) => (picked = d), head: "" });
    assert.deepEqual(labels(v), ["ter: 0 pedidos", "qua: 4 pedidos", "qui: 2 pedidos", "sex: 0 pedidos", "sáb: 1 pedido", "dom: 0 pedidos", "hoje: 8 pedidos"]);
    const bars = controls(v);
    assert.match(bars[6].attrs, /aria-pressed="true"/);
    assert.match(bars[6].attrs, /class="usage-bar today"/);
    assert.match(render(v).html, /<i style="height:50%"><\/i>/, "4 of 8 calls: half the height");
    assert.match(render(v).html, /<i style="height:0%"><\/i>/);
    assert.doesNotMatch(render(v).html, /usage-cap/, "o dia de hoje já está no quadrinho Hoje");
    click(v, "qua: 4 pedidos");
    assert.equal(picked, "2026-10-28");
    assert.match(text(usagePanel({ u: U(), day: "2026-10-28", head: "" })), /qua, 28\/10: 4 pedidos, 1 com erro\./);
    assert.match(text(usagePanel({ u: U(), day: "2026-10-29", head: "" })), /qui, 29\/10: 2 pedidos, 2 recusados pelo limite\./);
  });
  it("sem o Em 7 dias", () => {
    assert.doesNotMatch(render(usagePanel({ u: U(), head: "" })).html, /Em 7 dias|uso-kinds|Nos últimos 7 dias/);
    assert.doesNotMatch(text(usagePanel({ u: U(), head: "" })), /Mensagens 10|Fotos 3|outra 2/, "nem os tipos da semana");
  });
  it("the last calls: kind, AI (friendly name or from the id), result, seconds, tokens, images, when", () => {
    const t = text(usagePanel({ u: U(), head: "", names: { "ai_task.google_ai_task": "Google AI Task" } }));
    assert.match(t, /Fotos Google AI Task 3,3 s · ≈ 1,5 mil tokens · 2 imagens · hoje 14:05/);
    assert.match(t, /Mensagens Meu Ollama recusado pelo limite 0,4 s · ≈ 0 tokens · 30\/10 09:07/);
    assert.match(t, /Sugestões padrão do Home Assistant resposta que não deu para ler 1 s · ≈ 800 tokens · 1 imagem ·/);
    assert.match(text(usagePanel({ u: U({ ultimas: [] }), head: "" })), /Nenhum pedido\./);
  });
  it("organized like the CorrerIA: the day, the cost, the notes folded and Últimos pedidos at the end", () => {
    const u = U({ hoje: { chamadas: 8, tokens: 950, custo_usd: 0.004 }, semana: { ...U().semana, custo_usd: 0.09 }, mes: { ...U().mes, custo_usd: 1.234 } });
    const h = render(usagePanel({ u, day: "2026-10-28", head: "", using: "ai_task.google_ai_task" })).html;
    const at = ['class="usage-tiles"', 'class="usage-chart"', 'class="usage-days"', 'class="usage-cap"', "Custo pelo CorrerIA", 'class="usage-tile money-tile"', 'class="usage-last usage-where"', 'class="usage-note"', 'class="usage-last"'].map((s) => h.indexOf(s));
    assert.ok(at.every((x, i) => x >= 0 && (i === 0 || x > at[i - 1])), `in order (${at})`);
    assert.match(text(usagePanel({ u, head: "", using: "ai_task.google_ai_task" })), /Custo pelo CorrerIA Hoje US\$ 0 menos de 1 centavo 7 dias US\$ 0,09 Este mês US\$ 1,23 Onde ver o consumo e o saldo Gemini: /);
    assert.doesNotMatch(text(usagePanel({ u, head: "", using: "ai_task.google_ai_task" })), /estima o custo/, "");
    const without = render(usagePanel({ u: U(), head: "" })).html;
    assert.ok(!without.includes("Custo") && !without.includes("Em 7 dias") && without.includes('class="usage-last"'), "no cost: no Custo");
  });
  it("where to see the exact use and the balance: a line for each provider of the AIs in use", () => {
    const panel = (using, ais = {}, names = {}) => usagePanel({ u: U({ semana: { chamadas: 0, ias: ais }, mes: { chamadas: 0 } }), head: "", using, names });
    // the notes come before the Últimos pedidos, the last thing in the card
    const note = (...a) => text(panel(...a)).split("Últimos pedidos")[0];
    assert.match(note("ai_task.google_generative_ai"), /Gemini: veja o consumo e o limite no Google AI Studio, em Dashboard › Usage\. O saldo fica em Billing\./);
    assert.doesNotMatch(note("ai_task.google_generative_ai"), /Cloud Console/, "the Gemini API is in AI Studio, not in the Cloud Console");
    assert.match(note("", { "ai_task.openai_ai_task": 1 }), /OpenAI: veja o consumo e o custo em platform\.openai\.com\/usage\./);
    assert.match(note("ai_task.claude"), /Claude: veja o consumo e o custo no Claude Console\. O saldo fica em Billing\./);
    assert.doesNotMatch(render(panel("ai_task.ollama")).html, /class="usage-note"/, "T5: no note that does not say where");
    // one to chat and another to read photos: both, each with its link
    const two = render(panel(["ai_task.google_conversa", "ai_task.claude_leitura"])).html;
    assert.equal((two.match(/class="usage-note"/g) || []).length, 2);
    for (const href of ["https://aistudio.google.com/", "https://platform.claude.com/usage", "https://platform.claude.com/settings/billing"]) assert.ok(two.includes(`href="${href}"`), href);
    assert.match(note(["ai_task.google_conversa", "ai_task.claude_leitura"]), /Gemini: .*Claude: /);
    // by the name of the entity too, and an empty one of the list does not count
    assert.match(note(["ai_task.minha", ""], {}, { "ai_task.minha": "Claude Leitura" }), /Claude Console/);
    assert.equal((render(panel(["ai_task.claude", "ai_task.claude_2"])).html.match(/class="usage-note"/g) || []).length, 1, "the same provider once");
    // the AIs in use all by the central of the CorrerIA (DIRETO): only its line, even with calls of before with the key of
    // the app
    const direct = panel(["correria.claude", "correria.gemini"], { "ai_task.google_generative_ai": 3, "ai_task.claude": 2 });
    assert.equal((render(direct).html.match(/class="usage-note"/g) || []).length, 1, "only the CorrerIA line");
    assert.match(note(["correria.claude", "correria.gemini"], { "ai_task.google_generative_ai": 3 }), /Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos\./);
    assert.doesNotMatch(text(direct), /Google AI Studio|Claude Console/);
    assert.equal((render(panel("correria.gemini", { "ai_task.claude": 1 })).html.match(/class="usage-note"/g) || []).length, 1, "one, by the central");
    // one by the central and the other with the key of the app: its line and the CorrerIA's
    assert.match(note(["correria.claude", "ai_task.google_leitura"]), /Gemini: .*Claude, Gemini e ChatGPT pelo CorrerIA/);
  });
  it("as notas de onde ver numa dobra fechada de início", () => {
    const v = () => usagePanel({ u: U(), head: "", using: ["ai_task.google_conversa", "ai_task.claude_leitura"] });
    const fold = (h) => /<details class="usage-last usage-where"([^>]*)>([\s\S]*?)<\/details>/.exec(h);
    let d = fold(render(v()).html);
    assert.ok(d, "a dobra");
    assert.doesNotMatch(d[1], /\bopen\b/, "fechada de início");
    assert.match(text(d[0]), /^Onde ver o consumo e o saldo Gemini: .*Claude: /);
    const opens = (open) => controls(v()).find((c) => c.on.toggle).on.toggle({ target: { open } });
    opens(true);
    d = fold(render(v()).html);
    assert.match(d[1], /\bopen\b/, "aberta, a sessão lembra");
    for (const href of ["https://aistudio.google.com/", "https://platform.claude.com/usage"]) assert.ok(d[2].includes(`href="${href}"`), href);
    opens(false);
    assert.doesNotMatch(fold(render(v()).html)[1], /\bopen\b/, "fechada de novo");
    assert.doesNotMatch(render(usagePanel({ u: U({ semana: { chamadas: 0 }, mes: { chamadas: 0 } }), head: "", using: "ai_task.ollama" })).html, /usage-where/, "sem nota, sem dobra");
  });
  it("o nome de cada tipo vem do app, o que é e de onde vem", () => {
    const u = U({ semana: { ...U().semana, tipos: { sugestao: 2, anexo: 1, arquivo: 1, fotos: 1 } }, ultimas: [{ tipo: "sugestao", ia: "", resultado: "ok", segundos: 1, tokens: 800, quando: "2026-11-02T14:05:00-03:00" }] });
    const t = text(usagePanel({ u, head: "", kinds: USAGE_NAMES }));
    assert.doesNotMatch(t, /Em 7 dias/);
    assert.match(t, /Últimos pedidos \(1\) Sugestões de tarefas para começar padrão do Home Assistant/);
    assert.doesNotMatch(t, /(Sugestões|Mensagens|Fotos|Anexos|Arquivos pelo CorrerIA) (\d|padrão)|sugestao|\bmensagem \d|\bfotos \d/, "nem o nome genérico nem a chave crua");
    // cada tipo que o servidor deste app grava tem o seu nome
    assert.deepEqual(Object.keys(USAGE_NAMES).sort(), ["anexo", "arquivo", "conversa", "fotos", "mensagem", "sugestao", "tempo", "voz"]);
    // sem o mapa do app, o nome genérico (os testes de cima); com um tipo desconhecido, a chave
    const newItem = [{ tipo: "novo", ia: "", resultado: "ok", segundos: 1, tokens: 1, quando: "2026-11-02T14:05:00-03:00" }];
    assert.match(text(usagePanel({ u: U({ ultimas: newItem }), head: "", kinds: USAGE_NAMES })), /Últimos pedidos \(1\) novo /);
  });
  it("vira «pedido» e «cota» vira «limite» (só o texto)", () => {
    const v = usagePanel({ u: U(), day: "2026-10-29", head: "" });
    const t = text(v);
    assert.doesNotMatch(t, /chamada|\bcota\b/i, "nenhuma «chamada» nem «cota» na tela");
    assert.match(t, /Este mês 40 2 recusados pelo limite/);
    assert.match(t, /qui, 29\/10: 2 pedidos, 2 recusados pelo limite\./);
    assert.match(t, /Últimos pedidos \(\d+\)/);
    assert.match(render(v).html, /aria-label="Pedidos à IA nos últimos 7 dias"/);
    assert.match(text(usagePanel({ u: U({ ultimas: [] }), head: "" })), /Nenhum pedido\./);
  });

  it("Últimos pedidos: the last thing in the card, after the notes; the arrow then the clock, like the CorrerIA", () => {
    const h = render(usagePanel({ u: U(), head: "", using: "ai_task.claude" })).html;
    const det = h.search(/<details class="usage-last"[\s>]/); // in the .usage-cons
    assert.ok(det > h.lastIndexOf('class="usage-note"') && h.lastIndexOf('class="usage-note"') > 0, "after the last note");
    assert.match(h.slice(det), /^<details class="usage-last"[^>]*>\s*<summary><svg class="ic-s"[^>]*><path d="m9 18 6-6-6-6"\/><\/svg><svg class="ic-s"[^>]*><circle cx="12" cy="12" r="9"\/><path d="M12 7v5l3 2"\/><\/svg>Últimos pedidos \(3\)<\/summary>/);
    assert.match(h.slice(det), /<\/details>\s*<\/div><\/div>\s*<\/div>\s*$/, "nothing after it in the card");
    assert.equal((h.slice(det).match(/<svg/g) || []).length, 2, "no arrow at the end");
    assert.match(render(usagePanel({ u: U({ ultimas: [] }), head: "" })).html, /<\/svg>Últimos pedidos<\/summary>/, "none: no count");
    assert.match(usageStyles, /\.usage-last\[open\] summary > \.ic-s:first-child \{ transform: rotate\(90deg\); \}/, "the arrow turns when open");
  });
  it("the styles are plain CSS", () => {
    assert.match(usageStyles, /\.usage-tiles \{/);
    // the tiles with a border, the bars in gray and the chosen day in the app color
    assert.match(usageStyles, /\.usage-tile \{ background: var\(--rv-surface\); border: 1px solid var\(--rv-line\);/, "the tiles with a border");
    assert.match(usageStyles, /\.usage-bar i \{[^}]*background: color-mix\(in srgb, var\(--rv-muted\) 50%, transparent\)/, "the bars in gray");
    assert.match(usageStyles, /\.usage-bar\[aria-pressed="true"\] i \{ background: var\(--rv-accent\); \}/, "the chosen day in the app color");
    assert.doesNotMatch(usageStyles, /opacity: 0\.45|\.usage-bar\.today i/, "no faded app color on every bar");
    assert.match(lookStyles, /\.tag-swatches \{/);
  });
});

// ------------------------------------------------------------------ look.js

describe("look: Aparência", () => {
  it("three themes, the chosen one marked; a tap says which", () => {
    let got = null;
    const v = themePicker({ theme: "dark", onTheme: (k) => (got = k), icon });
    assert.deepEqual(labels(v), ["Sistema", "Claro", "Escuro"]);
    const c = controls(v);
    assert.deepEqual(c.map((x) => /aria-checked="true"/.test(x.attrs)), [false, false, true]);
    assert.match(c[2].attrs, /class="on"/);
    click(v, "Claro");
    assert.equal(got, "light");
    assert.match(render(v).html, /data-icon="smartphone".*data-icon="sun".*data-icon="moon"/s);
  });
  it("the colors as tags with their names; the chosen one checked", () => {
    let got = null;
    const palette = [
      { id: "vermelho", label: "Vermelho", fill: "#FF5A4F" },
      { id: "azul", label: "Azul", fill: "#2D8CFF" },
    ];
    const v = colorPicker({ palette, value: "azul", onPick: (id) => (got = id) });
    assert.deepEqual(labels(v), ["Vermelho", "Azul"]);
    const c = controls(v);
    assert.match(c[0].attrs, /style="--a:#FF5A4F"/);
    assert.match(c[1].attrs, /class="tsw on"/);
    assert.match(c[1].attrs, /aria-checked="true"/);
    click(v, "Vermelho");
    assert.equal(got, "vermelho");
  });
  describe("Cor do dia", () => {
    const palette = ["vermelho", "rosa", "grafite", "azul", "menta"].map((id) => ({ id }));
    const day = (y, m, d, h = 12, min = 0) => colorOfDay(palette, new Date(y, m - 1, d, h, min)).id;
    it("the same color all day, the next one tomorrow, round and round", () => {
      assert.equal(day(2026, 11, 3, 0, 0), day(2026, 11, 3, 23, 59));
      const week = [3, 4, 5, 6, 7, 8, 9].map((d) => day(2026, 11, d));
      const order = ["vermelho", "rosa", "azul", "menta"];
      const start = order.indexOf(week[0]);
      assert.deepEqual(week, week.map((_, i) => order[(start + i) % 4]));
      assert.notEqual(day(2026, 11, 3, 23, 59), day(2026, 11, 4, 0, 0), "it changes at midnight");
    });
    it("never the gray one, also across months, years and before 1970", () => {
      for (const [y, m, d] of [[2026, 12, 31], [2027, 1, 1], [2028, 2, 29], [1969, 12, 31], [1960, 1, 1]]) assert.notEqual(day(y, m, d), "grafite");
      const seen = new Set();
      for (let i = 0; i < 8; i++) seen.add(colorOfDay(palette, new Date(2026, 10, 28 + i)).id);
      assert.deepEqual([...seen].sort(), ["azul", "menta", "rosa", "vermelho"]);
    });
    it("a known day (the same on every device: by the local date only)", () => {
      // 2026-11-03 is day 20760 since 1970-01-01; 20760 % 4 = 0
      assert.equal(day(2026, 11, 3), "vermelho");
      assert.equal(day(2026, 11, 4), "rosa");
      assert.equal(colorOfDay(palette).id.length > 0, true, "today by default");
    });
    it("2.53.0: with the palette of the family, the same color as every app on the same day (the 11 without Grafite)", () => {
      const eleven = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa"];
      const of = (y, m, d) => colorOfDay(PALETTE, new Date(y, m - 1, d, 21, 30)).id;
      for (const [y, m, d] of [[1970, 1, 1], [2026, 11, 9], [2026, 11, 10], [2027, 2, 28], [2030, 6, 15]]) {
        assert.equal(of(y, m, d), eleven[Math.floor(Date.UTC(y, m - 1, d) / 86400000) % 11], `${d}/${m}/${y}`);
      }
      assert.equal(of(1970, 1, 1), "vermelho");
      assert.equal(of(2026, 11, 9), "lilas", "9/11/2026 is day 20766; 20766 % 11 = 9");
    });
  });
});

// ------------------------------------------------------------------ swipe.js

describe("swipe", () => {
  class El {
    constructor(matches = false, overflow = "visible", sw = 0, cw = 0) {
      Object.assign(this, { m: matches, st: { overflowX: overflow }, scrollWidth: sw, clientWidth: cw });
    }
    matches() {
      return this.m;
    }
  }
  const root = {};
  const touch = (x, y, path = []) => ({ touches: [{ clientX: x, clientY: y }], composedPath: () => [...path, root], currentTarget: root });
  beforeEach(() => {
    globalThis.Element = El;
    globalThis.getComputedStyle = (el) => el.st;
    globalThis.window.innerWidth = 390;
    globalThis.window.matchMedia = () => ({ matches: false });
    mock.timers.enable({ apis: ["Date"], now: 1000000 });
  });
  afterEach(() => {
    mock.timers.reset();
    delete globalThis.window.matchMedia;
  });
  it("starts with one finger away from the edges, on the phone", () => {
    assert.deepEqual(swipeStart(touch(200, 300)), { x: 200, y: 300, at: 1000000 });
    assert.equal(swipeStart({ touches: [{}, {}] }), null, "two fingers: zoom");
    assert.equal(swipeStart({}), null);
    assert.equal(swipeStart(touch(10, 300)), null, "left edge: the menu of the Home Assistant");
    assert.equal(swipeStart(touch(380, 300)), null, "right edge: Voltar of the phone");
    window.matchMedia = (q) => ({ matches: /min-width: 1000px/.test(q) });
    assert.equal(swipeStart(touch(200, 300)), null, "the computer has the side bar");
  });
  it("not on fields, the grip, data-noswipe, what was asked to skip, or a row that scrolls sideways", () => {
    assert.equal(swipeStart(touch(200, 300, [new El(true)])), null);
    assert.equal(swipeStart(touch(200, 300, [new El(false, "auto", 800, 390)])), null);
    assert.ok(swipeStart(touch(200, 300, [new El(false, "auto", 391, 390)])), "2 px of scroll don't count");
    assert.ok(swipeStart(touch(200, 300, [new El(false, "hidden", 800, 390), { not: "an element" }])));
    let asked = "";
    const el = new El();
    el.matches = (sel) => ((asked = sel), false);
    swipeStart(touch(200, 300, [el]), ".mes-grid");
    assert.match(asked, /input, textarea, select, \[contenteditable\], \.grip, \[data-noswipe\], \.mes-grid$/);
  });
  it("ends: 70 px sideways, mostly sideways, in under 0.8 s", () => {
    const s = { x: 200, y: 300, at: 1000000 };
    const end = (x, y) => swipeEnd({ changedTouches: [{ clientX: x, clientY: y }] }, s);
    assert.equal(end(100, 310), 1, "to the left: the next tab");
    assert.equal(end(290, 300), -1);
    assert.equal(end(150, 300), 0, "50 px is not a swipe");
    assert.equal(end(100, 360), 0, "too diagonal");
    assert.equal(swipeEnd({ changedTouches: [] }, s), 0);
    assert.equal(swipeEnd({ changedTouches: [{ clientX: 0, clientY: 300 }] }, null), 0);
    mock.timers.tick(900);
    assert.equal(end(100, 300), 0, "too slow");
  });
  it("slideIn: the new page comes from the side of the finger (unless motion is reduced)", async () => {
    const anims = [];
    const page = { animate: (k, o) => anims.push([k, o]) };
    const host = { _view: () => ({ name: "lista" }), updateComplete: Promise.resolve(), renderRoot: { querySelector: () => page } };
    await slideIn(host, "lista", 1);
    await slideIn(host, "lista", -1);
    assert.deepEqual(anims.map(([k]) => k[0].transform), ["translateX(40px)", "translateX(-40px)"]);
    assert.equal(anims[0][1].duration, 280);
    window.matchMedia = (q) => ({ matches: /reduce/.test(q) });
    await slideIn(host, "lista", 1);
    assert.equal(anims.length, 2);
    await slideIn({ ...host, renderRoot: { querySelector: () => null } }, "lista", 1);
  });
});

// ------------------------------------------------------------------ data-panel.js

describe("data panel: Mais › Configurações › Dados", () => {
  class Base extends NoticeDataMixin(hostOf(DataMixin)) {
    constructor(api) {
      super(fakeHass());
      this.hass.resolvia = api === undefined ? {} : { data: api };
      this.loaded = 0;
      this.input = { value: "x", clicks: 0, click() { this.clicks++; } };
      this.renderRoot = { querySelector: (s) => (s === "#rv-data-import" ? this.input : null) };
    }
    async _loadPrefs() {
      this.loaded++;
    }
  }
  const api = (over = {}) => ({
    calls: [],
    url: (fmt) => `/api/export/${fmt}`,
    backups: async () => ({ available: true, backups: [{ name: "resolvia-2026-11-01.zip", date: local(2026, 11, 1, 9, 5).getTime(), size: 2 * 1048576 + 300000 }, { name: "pequeno.zip", date: local(2026, 10, 30, 22, 0).getTime(), size: 300 }] }),
    createBackup: async () => ({ folder: "share/resolvia", name: "resolvia-novo.zip" }),
    import: async () => ({ added: 2, rules: 1, missing: ["todo.velha"], unsupported: 1, failed: 0 }),
    restoreBackup: async () => ({ added: 0, rules: 3 }),
    versions: async () => [{ name: "v1", when: local(2026, 11, 2, 8, 0).getTime(), lists: 2, rules: 1, reason: "antes-de-importar" }, { name: "v2", when: local(2026, 11, 1, 8, 0).getTime(), lists: 1, rules: 0, reason: "x" }],
    restoreVersion: async () => ({}),
    erase: async () => ({ rules: 2, points: 1, rooms: 0, equips: 0, ext: 0 }),
    ...over,
  });
  const P = (a = api()) => new Base(a);

  it("outside the app: no panel", () => {
    assert.equal(text(new Base(undefined)._renderDataPanel()), "");
    assert.equal(new Base(undefined)._data(), null);
  });
  it("date and time in Brazilian format", () => assert.equal(P()._dateTime(local(2026, 3, 4, 5, 6).getTime()), "04/03/2026 às 05:06"));
  it("Criar backup diz a lista que não respondeu e ficou de fora", async () => {
    const said = async (fora) => {
      const p = P(api({ createBackup: async () => ({ name: "x.zip", fora }) }));
      await p._createBackup();
      return p.toasts;
    };
    assert.deepEqual([await said([]), await said(["Alexa"]), await said(["Alexa", "Google"])], [["Backup criado"], ["Backup criado sem Alexa: a lista não respondeu."], ["Backup criado sem Alexa e Google: as listas não responderam."]]);
  });
  it("exports, backups (size in MB or KB), import and versions", async () => {
    const p = P();
    await p._loadBackups();
    const t = text(p._renderDataPanel());
    assert.match(t, /Planilha \(CSV\).*Baixar CSV.*Baixar JSON.*Baixar ZIP.*Banco de dados \(SQLite\) .*Baixar banco de dados/);
    // The backups in a window, Ver backups
    assert.match(t, /Criar backup Ver backups Criar backup sozinho Um por semana\. Mais opções Apagados O que você apaga nas listas fica aqui por 30 dias\. Ver apagados Mais opções Importar/);
    assert.doesNotMatch(t, /pequeno\.zip/);
    click(p._renderDataPanel(), /Ver backups/);
    assert.equal(p._sheet, "backups");
    await p._openBackups();
    const w = text(p._renderBackups());
    assert.match(w, /^Backups 01\/11\/2026 às 09:05 2,3 MB · resolvia-2026-11-01\.zip Restaurar 30\/10\/2026 às 22:00 1 KB · pequeno\.zip Restaurar$/);
    controls(p._renderBackups()).filter((c) => c.text === "Restaurar")[1].on.click();
    assert.equal(p._form.title, "Restaurar este backup?");
    assert.match(p._form.text, /30\/10\/2026 às 22:00/, "the one tapped");
    const none = P(api({ backups: async () => ({ available: true, backups: [] }) }));
    await none._openBackups();
    assert.match(text(none._renderBackups()), /Nenhum backup\. Toque em Criar backup\./);
    none._backups = null;
    assert.match(text(none._renderBackups()), /Carregando…/);
    none._backups = { available: false, backups: [] };
    assert.match(text(none._renderBackups()), /O ResolvIA não consegue gravar na pasta do Home Assistant onde ficam os backups\./);
    assert.match(t, /Escolher arquivo.*Ver versões/);
    assert.deepEqual([...render(p._renderDataPanel()).html.matchAll(/href="([^"]+)"/g)].map((m) => m[1]), ["/api/export/csv", "/api/export/json", "/api/export/zip", "/api/export/banco"]);
  });
  it("the data did not open: Exportar and Criar backup are off, with the reason on top; the rest works", () => {
    const p = P();
    p._dados = { voltou: "", nao_abriu: true, falha: "" };
    const v = p._renderDataPanel();
    assert.match(text(v), /^Os dados não abriram .*Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma casa vazia\. Exportar /);
    assert.doesNotMatch(render(v).html, /href="/, "no file to download");
    assert.equal((render(v).html.match(/<button class="btn outline sm" disabled>/g) || []).length, 4);
    assert.match(controls(v).find((c) => c.text === "Criar backup").attrs, /disabled/);
    for (const b of [/Ver backups/, /Escolher arquivo/, /Ver versões/]) assert.doesNotMatch(controls(v).find((c) => b.test(c.text)).attrs, /disabled/);
  });
  it("in the preview (no file urls) a download says so instead", () => {
    const p = P(api({ url: () => "" }));
    let prevented = false;
    click(p._renderDataPanel(), /Baixar CSV/, { preventDefault: () => (prevented = true) });
    assert.equal(prevented, true);
    assert.deepEqual(p.toasts, ["Na prévia os arquivos não são baixados."]);
    const q = P();
    let prev2 = false;
    click(q._renderDataPanel(), /Baixar JSON/, { preventDefault: () => (prev2 = true) });
    assert.equal(prev2, false, "in the app the link downloads");
  });
  it("no share folder: Criar backup off, and says why", async () => {
    const p = P(api({ backups: async () => ({ available: false, backups: [] }) }));
    await p._loadBackups();
    const v = p._renderDataPanel();
    assert.match(text(v), /O ResolvIA não consegue gravar na pasta do Home Assistant onde ficam os backups\./);
    assert.match(controls(v).find((c) => /Criar backup/.test(c.text)).attrs, /disabled/);
    let stopped = true;
    const q = P(api({ backups: async () => (stopped ? Promise.reject(new Error("sem share")) : { backups: [] }) }));
    await q._loadBackups();
    // Sem a resposta do app, dizia que a pasta não deixa gravar
    assert.deepEqual(q._backups, { erro: "O ResolvIA não respondeu.", backups: [] });
    assert.doesNotMatch(text(q._renderDataPanel()), /não consegue gravar/);
    assert.equal(text(q._renderBackups()), "Backups O ResolvIA não respondeu. Tentar de novo");
    stopped = false;
    const run = click(q._renderBackups(), /Tentar de novo/);
    assert.match(text(q._renderBackups()), /Carregando…/);
    await run;
    assert.match(text(q._renderBackups()), /Nenhum backup\. Toque em Criar backup\./);
  });
  it("Criar backup: Criando…, then where it went; an error says it", async () => {
    const p = P();
    const run = click(p._renderDataPanel(), /Criar backup/);
    assert.match(text(p._renderDataPanel()), /Criando…/);
    await run;
    assert.deepEqual(p.toasts, ["Backup criado"]);
    assert.deepEqual([p.haptics, p._dataBusy], [["success"], null]);
    const q = P(api({ createBackup: async () => Promise.reject(new Error("disco cheio")) }));
    await q._createBackup();
    assert.deepEqual(q.toasts, ["Não consegui criar o backup. disco cheio"]);
  });
  it("2.185.0: Criar backup sozinho, on from the start: only off is kept", () => {
    const p = P();
    assert.match(render(p._renderDataPanel()).html, /checked="true"[^>]*aria-label="Criar backup sozinho"/);
    fire(p._renderDataPanel(), "Criar backup sozinho", "change", { target: { checked: false } });
    assert.deepEqual(p.prefs.at(-1), { backup_auto: false });
    assert.match(render(p._renderDataPanel()).html, /checked="false"[^>]*aria-label="Criar backup sozinho"/);
    fire(p._renderDataPanel(), "Criar backup sozinho", "change", { target: { checked: true } });
    assert.deepEqual(p.prefs.at(-1), { backup_auto: null });
  });
  it("2.185.0: less than 2 GB free: the card says that Criar backup sozinho stopped, while it is on; the button still works", async () => {
    const p = P(api({ backups: async () => ({ available: true, sem_espaco: true, backups: [] }) }));
    const sentence = /Ver backups O backup sozinho está parado: falta espaço livre no Home Assistant\. Libere espaço\. Criar backup sozinho/;
    assert.doesNotMatch(text(p._renderDataPanel()), sentence, "before the answer, nothing");
    await p._loadBackups();
    assert.match(text(p._renderDataPanel()), sentence);
    assert.doesNotMatch(controls(p._renderDataPanel()).find((c) => c.text === "Criar backup").attrs, /disabled/);
    fire(p._renderDataPanel(), "Criar backup sozinho", "change", { target: { checked: false } });
    assert.doesNotMatch(text(p._renderDataPanel()), /está parado/);
  });
  it("Escolher arquivo opens the picker (cleared, so the same file can be chosen again)", () => {
    const p = P();
    click(p._renderDataPanel(), /Escolher arquivo/);
    assert.deepEqual([p.input.value, p.input.clicks], ["", 1]);
    const q = P();
    q.renderRoot = { querySelector: () => null };
    q._pickDataImport();
  });
  it("importing asks first, then says what came back", async () => {
    const p = P();
    const target = { files: [{ name: "resolvia-backup.zip" }], value: "c:/x" };
    p._onDataImport({ target });
    assert.equal(target.value, "");
    assert.equal(p._sheet, "confirm");
    assert.match(p._form.text, /passam a ser os de “resolvia-backup\.zip”/);
    await p._form.run();
    assert.deepEqual(p.toasts, ["Importando…", "Importado: 2 voltaram para as listas, 1 repetição. Lista não encontrada: todo.velha. 1 ficou de fora (a lista não deixa adicionar)"]);
    assert.equal(p.loaded, 1);
    P()._onDataImport({ target: { files: [], value: "" } });
  });
  it("an import that fails says why", async () => {
    const p = P(api({ import: async () => Promise.reject(new Error("arquivo inválido")) }));
    p._onDataImport({ target: { files: [{ name: "x.json" }] } });
    await p._form.run();
    assert.equal(p.toasts.at(-1), "Não consegui importar. arquivo inválido");
  });
  it("the line of what came back covers every case", () => {
    const p = P();
    assert.equal(p._restoredText({ added: 0, rules: 0 }, "Importado"), "Importado: nada faltava nas listas, 0 repetições");
    assert.equal(p._restoredText({ added: 1, rules: 2 }, "X"), "X: 1 voltou para as listas, 2 repetições");
    assert.equal(p._restoredText({ rules: 1 }, "X"), "X: 1 repetição");
    assert.equal(p._restoredText({ rules: 0, missing: ["a", "b"], unsupported: 2, failed: 3 }, "X"), "X: 0 repetições. Listas não encontradas: a, b. 2 ficaram de fora (a lista não deixa adicionar). 3 falharam");
    assert.equal(p._restoredText({ added: 1, rules: 0, faltou: [{ nome: "Alexa", tarefas: 3 }], fora: [] }, "X"), "X: 1 voltou para as listas, 0 repetições. Sem Alexa: a lista não respondeu. Tente de novo mais tarde");
    assert.equal(p._restoredText({ rules: 0, faltou: [], fora: ["Alexa", "Casa", "Google"] }, "X"), "X: 0 repetições. O backup foi criado sem Alexa, Casa e Google: as listas não responderam no dia");
  });
  it("restoring a backup asks first, then says what came back; an error shows", async () => {
    const p = P();
    p._confirmRestoreBackup({ name: "b.zip", date: local(2026, 11, 1, 9, 5).getTime() });
    assert.match(p._form.text, /as do backup de 01\/11\/2026 às 09:05/);
    await p._form.run();
    assert.deepEqual(p.toasts, ["Restaurando…", "Backup restaurado: nada faltava nas listas, 3 repetições"]);
    const q = P(api({ restoreBackup: async () => Promise.reject(new Error("backup corrompido")) }));
    q._confirmRestoreBackup({ name: "b.zip", date: 0 });
    await q._form.run();
    assert.equal(q.toasts.at(-1), "Não consegui restaurar. backup corrompido");
  });
  it("versions: loading, the list with why each was kept, restore", async () => {
    const p = P();
    const loading = p._openVersions();
    assert.match(text(p._renderVersions()), /Versões anteriores Carregando…/);
    await loading;
    const v = p._renderVersions();
    assert.match(text(v), /02\/11\/2026 às 08:00 2 listas personalizadas · 1 repetição · antes de importar Restaurar 01\/11\/2026 às 08:00 1 lista personalizada · automática Restaurar/); // Sem o que é zero
    assert.deepEqual([{}, { items: 0, lists: 0, rules: 0, reason: "antes-de-apagar" }, { items: 1, rules: 2 }].map((x) => p._whatItHas(x)), ["Automática", "Antes de começar do zero", "1 pendente · 2 repetições · automática"]);
    p._confirmRestoreVersion({ name: "v1", when: local(2026, 11, 2, 8, 0).getTime() });
    assert.match(p._form.text, /voltam a ser as de 02\/11\/2026 às 08:00\. O que está nas listas não muda\./);
    await p._form.run();
    assert.deepEqual([p.toasts.at(-1), p.loaded], ["Versão restaurada", 1]);
  });
  it("versions: none yet, an error, and a restore that fails", async () => {
    const p = P(api({ versions: async () => [] }));
    await p._openVersions();
    assert.match(text(p._renderVersions()), /Nenhuma versão anterior\./);
    const q = P(api({ versions: async () => Promise.reject(new Error("sem dados")) }));
    await q._openVersions();
    assert.match(text(q._renderVersions()), /Versões anteriores O ResolvIA não respondeu\. Tentar de novo$/);
    const r = P(api({ restoreVersion: async () => Promise.reject(new Error("não deu")) }));
    r._confirmRestoreVersion({ name: "v", when: 0 });
    await r._form.run();
    assert.equal(r.toasts.at(-1), "Não consegui restaurar. não deu");
  });
  it("2.53.0: the sections in the order of every app, Começar do zero last", () => {
    const t = text(P()._renderDataPanel());
    const at = ["Exportar", "Backup na pasta share", "Importar", "Versões anteriores", "Onde ficam os dados", "Começar do zero"].map((h) => t.search(new RegExp(`${h} (?!não)`)));
    assert.ok(at.every((x, i) => x >= 0 && (i === 0 || x > at[i - 1])), `in order (${at})`);
    assert.match(t, /Começar do zero Apaga tudo o que está nas listas ligadas aqui, as repetições, os pontos, os cômodos, os equipamentos, quem faz, os consertos, os passos, os lugares e o histórico dos Gráficos\. As configurações ficam\. Antes, o ResolvIA guarda uma cópia em Versões anteriores\. Apagar tudo$/);
    // The common sentences like the other apps
    assert.match(t, /Backup na pasta share Uma cópia completa do ResolvIA, para restaurar quando precisar\./);
    assert.match(t, /Versões anteriores O ResolvIA guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero\. Ver versões/);
    assert.match(t, /Onde ficam os dados Os backups do Home Assistant guardam as listas e as configurações\. Mais opções Começar do zero/);
  });
  it("Começar do zero asks first, then erases and reloads; an error says it", async () => {
    let erased = 0;
    const p = P(api({ erase: async () => (erased++, {}) }));
    click(p._renderDataPanel(), /Apagar tudo/);
    assert.equal(p._sheet, "confirm");
    assert.equal(p._form.title, "Começar do zero?");
    assert.equal(p._form.text, "Apaga tudo o que está nas listas ligadas aqui e o que o ResolvIA guarda: repetições, pontos, cômodos, equipamentos, quem faz, consertos, passos, lugares e o histórico dos Gráficos. As configurações continuam. Antes, o ResolvIA guarda uma cópia em Versões anteriores, e restaurar traz de volta o que estava pendente.");
    Object.assign(p, { _hist: { p: 1 }, _histAt: NOW });
    assert.equal(p._form.label, "Apagar tudo");
    assert.equal(erased, 0, "nothing before confirming");
    await p._form.run();
    assert.deepEqual([erased, p.loaded, p.toasts.at(-1)], [1, 1, "Pronto: começando do zero. A cópia está em Versões anteriores."]);
    assert.deepEqual([p._hist, p._histAt], [null, 0], "2.176.0: os Gráficos leem o histórico de novo, já sem o de antes");
    const q = P(api({ erase: async () => Promise.reject(new Error("sem disco")) }));
    q._confirmErase();
    await q._form.run();
    assert.equal(q.toasts.at(-1), "Não consegui apagar. sem disco");
    // revisão: sem a cópia, nada foi apagado, e o aviso diz isso como veio
    const noCopy = Object.assign(new Error("Não consegui guardar a cópia em Versões anteriores. Nada foi apagado."), { code: "no_copy" });
    const r = P(api({ erase: async () => Promise.reject(noCopy) }));
    r._confirmErase();
    await r._form.run();
    assert.deepEqual([r.loaded, r.toasts.at(-1)], [0, "Não consegui guardar a cópia em Versões anteriores. Nada foi apagado."]);
  });
  it("2.176.0 (RE-F14): Começar do zero diz de quais listas os itens ficam: as que não deixam apagar e devolver", () => {
    const L = (name, over = {}) => ({ name, features: 127, hidden: false, unavailable: false, items: [{ uid: "1", status: "needs_action" }], ...over });
    const question = (...allLists) => {
      const p = P();
      p._L = allLists;
      p._confirmErase();
      return p._form.text;
    };
    assert.match(question(L("Casa"), L("Chamados", { features: 6 })), /o histórico dos Gráficos\. O que está em Chamados fica: essa lista não deixa o ResolvIA apagar e devolver\. As configurações continuam\./);
    assert.match(question(L("Chamados", { features: 6 }), L("Avisos", { features: 0 })), / O que está em Chamados e Avisos fica: essas listas não deixam o ResolvIA apagar e devolver\. /);
    assert.match(question(...["A", "B", "C"].map((n) => L(n, { features: 1 }))), / O que está em A, B e C fica: /);
    assert.match(question(...["A", "B", "C", "D"].map((n) => L(n, { features: 1 }))), / O que está em A, B e mais 2 listas fica: /);
    // fora da conta: a que não está ligada aqui, a que o Home Assistant perdeu e a que não tem nada
    const nothingVal = [L("Fora", { features: 0, hidden: true }), L("Sumida", { features: 0, unavailable: true }), L("Vazia", { features: 0, items: [] }), L("Ainda", { features: 0, items: null })];
    assert.doesNotMatch(question(L("Casa"), ...nothingVal), /ficam?:/);
  });
  it("quem não administra não vê o que importa, restaura ou apaga tudo", () => {
    const beto = P();
    beto._manages = () => false;
    const v = beto._renderDataPanel();
    const t = text(v);
    for (const outside of ["Importar", "Escolher arquivo", "Versões anteriores", "Ver versões", "Ver backups", "Começar do zero", "Apagar tudo"]) assert.ok(!t.includes(outside), outside);
    assert.match(t, /^Exportar .*Baixar CSV.*Baixar JSON.*Baixar ZIP Backup na pasta share .* Criar backup Criar backup sozinho .* Ver apagados Onde ficam os dados /);
    assert.doesNotMatch(render(v).html, /rv-data-import|sec-actions two/, "o Criar backup fica na largura do botão sozinho");
    beto._dados = { voltou: "", nao_abriu: true, falha: "" };
    assert.match(text(beto._renderDataPanel()), /Quem administra pode restaurar uma versão\. Até lá, /);
    // a Ana e quem o app não sabe quem é (a prévia) veem tudo
    assert.match(text(P()._renderDataPanel()), /Criar backup Ver backups .* Ver apagados Mais opções Importar .* Versões anteriores .* Começar do zero /);
  });
  it("2.176.0: quem administra é o que o Home Assistant em volta diz; sem saber, sim", () => {
    const manages = new Function(`return ({ ${ofPanel("_manages")} })._manages`)();
    const src = (hass) => manages.call({ hass });
    assert.deepEqual([{ user: { is_admin: true } }, { user: { is_admin: false } }, { user: {} }, {}, null].map(src), [true, false, true, true, true]);
  });
  it("2.176.0: a resposta que já diz tudo vai como veio, sem o «Não consegui…» na frente", async () => {
    const deny = (code, message) => async () => Promise.reject(Object.assign(new Error(message), { code }));
    const cases = [
      ["unauthorized", "Só quem administra apaga tudo."],
      ["unavailable", "Não consegui conferir quem administra. Espere um pouco e tente de novo."],
    ];
    for (const [code, sentence] of cases) {
      const p = P(api({ erase: deny(code, sentence), import: deny(code, sentence), restoreBackup: deny(code, sentence), restoreVersion: deny(code, sentence) }));
      p._confirmErase();
      await p._form.run();
      p._onDataImport({ target: { files: [{ name: "x.zip", size: 1 }] } });
      await p._form.run();
      p._confirmRestoreBackup({ name: "b.zip", date: 0 });
      await p._form.run();
      p._confirmRestoreVersion({ name: "v", when: 0 });
      await p._form.run();
      assert.deepEqual(p.toasts, [sentence, "Importando…", sentence, "Restaurando…", sentence, sentence]);
      assert.equal(p.loaded, 0);
    }
    const noNetwork = P(api({ import: deny("disconnected", "Failed to fetch") }));
    noNetwork._onDataImport({ target: { files: [{ name: "x.zip", size: 1 }] } });
    await noNetwork._form.run();
    assert.equal(noNetwork.toasts.at(-1), "Sem conexão com o Home Assistant. Tente de novo.");
  });
  it("a version kept before erasing says so", async () => {
    const p = P(api({ versions: async () => [{ name: "v", when: local(2026, 11, 2, 8, 0).getTime(), lists: 1, rules: 0, items: 3, reason: "antes-de-apagar" }] }));
    await p._openVersions();
    assert.match(text(p._renderVersions()), /3 pendentes · 1 lista personalizada · antes de começar do zero/);
    click(p._renderVersions(), /Restaurar/);
    assert.match(p._form.text, /O que estava pendente e não está mais nas listas volta, sem duplicar\./, "2.107.0: the copy brings the items back");
  });
  it("the list of versions arriving after the sheet closed is dropped", async () => {
    let done;
    const p = P(api({ versions: () => new Promise((r) => (done = r)) }));
    const run = p._openVersions();
    p._sheet = null;
    p._form = { other: 1 };
    done([{ name: "v" }]);
    await run;
    assert.deepEqual(p._form, { other: 1 });
  });
});
