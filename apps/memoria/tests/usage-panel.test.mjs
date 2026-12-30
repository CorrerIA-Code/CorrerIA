// frontend/src/shared/usage-panel.js (Mais › Configurações › Uso da IA): igual no ResolvIA, na CronologIA e no MemorIA, e estes
// testes são os do tests/frontend-panels.test.mjs do ResolvIA (no GitHub, a cobertura de ramos do MemorIA, com o
// server.js medido no Linux, ficou em 94,92% na 1.108.0: o painel tinha só os testes da central).
import "./_lit.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { html } from "../frontend/vendor/lit-all.min.js";
import { text, click, labels, controls, render } from "./_lit.mjs";
import { usagePanel, kTokens, usageStyles } from "../frontend/src/shared/usage-panel.js";
import { USAGE_NAMES } from "../frontend/src/helpers/usage-names.js";
import { local } from "./_helpers.mjs";

const NOW = local(2026, 11, 2, 15, 30); // a Monday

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
    const t = text(usagePanel({ u: U(), head: "", app: "MemorIA" }));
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
    const u = U({ semana: { ...U().semana, tipos: { mensagem: 2, fotos: 1, conversa: 1 } }, ultimas: [{ tipo: "mensagem", ia: "", resultado: "ok", segundos: 1, tokens: 800, quando: "2026-11-02T14:05:00-03:00" }] });
    const t = text(usagePanel({ u, head: "", kinds: USAGE_NAMES }));
    assert.doesNotMatch(t, /Em 7 dias/);
    assert.match(t, /Últimos pedidos \(1\) Ler mensagem colada padrão do Home Assistant/);
    assert.doesNotMatch(t, /(Sugestões|Mensagens|Fotos|Anexos|Arquivos pelo CorrerIA) (\d|padrão)|sugestao|\bmensagem \d|\bfotos \d/, "nem o nome genérico nem a chave crua");
    // cada tipo que o servidor deste app grava tem o seu nome
    assert.deepEqual(Object.keys(USAGE_NAMES).sort(), ["conversa", "fotos", "gravada", "mensagem", "olhar", "receita", "resumo", "voz"]);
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
  });
});
