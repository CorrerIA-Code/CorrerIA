// ResolvIA: as telas de uma lista, de Tarefas e do Catálogo, com listas inventadas: os atrasados contados do mesmo jeito em todo lugar, a cor da
// lista só no que é dela, um Selecionar só, de que lista é cada linha, o cartão do Catálogo, os Concluídos como o último grupo e a casa sem nenhuma
// lista.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { screenOf, ofPanel } from "./_panel.mjs";
import { render, text, click, controls, labels, noSite } from "./_lit.mjs";
import { summarize } from "../frontend/src/screens/charts.js";
import { F, ymd, brands } from "../frontend/src/helpers/util.js";
import { pendingIssues, charts } from "../rootfs/app/reports/report.js";

const TODAY = new Date();
const day = (n) => ymd(new Date(TODAY.getFullYear(), TODAY.getMonth(), TODAY.getDate() + n));
const done = (summary, x = {}) => ({ summary, status: "completed", ...x });
const NO_DATE = 127 & ~(F.DUE_DATE | F.DUE_DATETIME); // a lista que não aceita prazo: a data vem da integração
const HOME = () => ({
  "todo.casa": { nome: "Casa", itens: [{ summary: "Pagar a luz", due: day(-2) }, { summary: "Trocar o filtro", due: day(0) }, { summary: "Varrer" }, { summary: "Podar", due: day(20) }, done("Lavar o carro"), done("Regar")] },
  "todo.estudo": { nome: "Estudo", itens: [{ summary: "Ler o livro", due: day(-3) }, { summary: "Rever as notas" }] },
  "todo.avisos": { nome: "Avisos", faz: NO_DATE, itens: [{ summary: "Sensor fora do ar", due: day(-60) }] },
});
/** As datas de Estudo são só informação (Personalizar › Controlar prazos desligado). */
const PREFS = { "todo.estudo": { dates_info: true, color: "menta" }, "todo.casa": { color: "azul" } };
const home = (o = {}) => screenOf(HOME(), { prefs: PREFS, ...o });
const html = (v) => render(v).html;
const group = (h, id) => {
  const i = h.indexOf(`data-group="${id}"`);
  return i < 0 ? "" : h.slice(h.lastIndexOf("<div", i), (h.indexOf("data-group=", i + 12) + 1 || h.length + 1) - 1);
};

describe("RE-T05 e RE-T06: os atrasados são os mesmos em toda tela", () => {
  const total = 7; // as pendentes das três listas
  const ofServer = (p) => pendingIssues({ lists: p._L.map((l) => ({ id: l.id, name: l.name, owner: "", hidden: false, due: !l.noDue })), items: new Map(p._L.map((l) => [l.id, l.items])), now: Date.now() });

  it("no Agora, em Tarefas, dentro das listas, no Catálogo, nos Gráficos e no Relatório", () => {
    const p = home();
    const now = p._dueRows().filter((r) => r.d.overdue).length;
    assert.equal(now, 1, "só o Pagar a luz: a data de Estudo é só informação, e a de Avisos é da integração");
    const tasks = p._byDue(p._L.map((l) => ({ l, hits: l.items })));
    assert.equal(tasks.find((g) => g.id === "prazo:late").rows.length, now, "Tarefas, por prazo");
    assert.equal(p._L.flatMap((l) => p._listGroups(l, l.items.filter((i) => i.status !== "completed"), "prazo").filter((g) => g.id === "prazo:late").flatMap((g) => g.rows)).length, now, "dentro de cada lista");
    assert.equal(p._L.reduce((n, l) => n + l.late, 0), now, "as etiquetas do Catálogo");
    assert.equal(summarize({ lists: p._L }).due.find((x) => x.key === "late").n, now, "os Gráficos");
    assert.equal(ofServer(p).late, now, "o Relatório");
    assert.deepEqual(tasks.find((g) => g.id === "prazo:none").rows.map((r) => r.i.summary).sort(), ["Ler o livro", "Rever as notas", "Sensor fora do ar", "Varrer"], "a data que não é prazo: Sem prazo");
  });

  it("Por prazo: a soma dos Gráficos é a das pendentes, e os números são os do Relatório", () => {
    const p = home();
    const screen = summarize({ lists: p._L }).due;
    assert.equal(screen.reduce((n, x) => n + x.n, 0), total);
    assert.deepEqual(screen.map((x) => x.n), charts(ofServer(p)).due.rows.map((x) => x.n));
  });
});

describe("RE-T08: dentro de uma lista o app continua na cor dele", () => {
  it("a cor da lista no ícone do título e na linha do progresso; a tela, os grupos e as linhas sem ela", () => {
    const h = html(home()._renderList("todo.casa"));
    const blue = /--c:#[0-9A-Fa-f]{6}/;
    assert.match(h, /<section class="page ">/, "a tela inteira sem a cor da lista");
    assert.match(/<span class="more-ic page-ic"[^>]*>/.exec(h)[0], blue);
    assert.match(/<div class="progress"[^>]*>/.exec(h)[0], blue);
    for (const m of h.matchAll(/<div class="(?:panel|item)[^>]*>/g)) assert.doesNotMatch(m[0], blue, m[0]);
  });
  it("a moldura não olha mais a lista aberta: a cor e a letra de cima são sempre as do app", () => {
    const frame = ofPanel("render");
    assert.doesNotMatch(frame, /_list\(view\.id\)|local\.fill/);
    assert.match(frame, /`--rv-accent:\$\{accent\.fill\};/);
  });
});

describe("RE-T13: um Selecionar só", () => {
  const opens = (o) => {
    const p = home(o);
    p._startSelect(p._list("todo.casa"));
    return p;
  };
  it("a mesma tela: o título, o Agrupar por, os grupos e as etiquetas; em cima o X, quantos e o Todos; embaixo Apagar, Mover e Alterar", () => {
    const p = opens();
    const h = html(p._renderList("todo.casa"));
    assert.match(h, /<h1 class="display">Casa<\/h1>/);
    assert.match(h, /id="list-grouping"/);
    assert.deepEqual([...h.matchAll(/data-group="([^"]+)"/g)].map((m) => m[1]), ["prazo:late", "prazo:today", "prazo:later", "prazo:none"], "os grupos por prazo, sem os Concluídos");
    assert.match(group(h, "prazo:late"), /item selecting[\s\S]*Pagar a luz[\s\S]*tag late/, "a linha com a etiqueta do prazo");
    assert.doesNotMatch(h, /fold-all-button/, "selecionando, sem o Abrir tudo, como em Tarefas");
    const v = p._renderList("todo.casa");
    click(v, "Todos");
    assert.match(text(p._renderList("todo.casa")), /4 selecionados/);
    const bar = h.slice(h.indexOf('class="sel-bar'));
    assert.match(bar, /^class="sel-bar three-cols"/);
    assert.deepEqual(labels(p._renderList("todo.casa")).slice(-3), ["Apagar", "Mover", "Alterar"], "quantos já está em cima");
    click(p._renderList("todo.casa"), "Nenhum");
    assert.equal(p._sel.keys.size, 0);
    click(p._renderList("todo.casa"), "Cancelar seleção");
    assert.equal(p._sel, null);
    assert.match(html(p._renderList("todo.casa")), /data-group="feitos"/, "de volta: os Concluídos no fim");
  });
  it("a que vem do CronologIA fica com o cadeado e não entra no Todos, como em Tarefas", () => {
    const p = home();
    p._pts = { on: false, espelho: { "todo.casa": { "todo.casa-2": { pontos: 10, tipo: "rotina" } } } };
    const l = p._list("todo.casa");
    const holds = (k) => typeof controls(p._renderList(l.id)).find((c) => c.attrs.includes(`data-key="todo.casa-${k}"`)).on.contextmenu;
    assert.deepEqual([holds(1), holds(2)], ["function", "object"], "segurar o dedo nela não começa a seleção");
    p._startSelect(l);
    const h = html(p._renderList(l.id));
    assert.match(/<div class="item[^>]*data-key="todo\.casa-2"[^>]*>/.exec(h)[0], /locked/);
    click(p._renderList(l.id), "Todos");
    assert.deepEqual([...p._sel.keys].sort(), ["todo.casa-0", "todo.casa-1", "todo.casa-3"]);
    p._toggleSel(l.items[2]); // marcada antes de virar uma tarefa de lá: fica fora da conta, do Mover e do Alterar
    assert.match(text(p._renderList(l.id)), /3 selecionados/);
    p._form = { listId: l.id };
    assert.match(text(p._renderMoveSheet()), /Mover 3 tarefas para/);
  });
  it("Tarefas e a lista com o mesmo alto; a lista que não apaga, só Mover e Alterar", () => {
    const p = opens();
    const topEdge = (v) => /<div class="result-head sel-head">[\s\S]*?<\/div>/.exec(html(v))[0].replace(/data-on-click="\d+"/g, "");
    const itemList = topEdge(p._renderList("todo.casa"));
    p._sel = null;
    p._startBulk();
    assert.equal(topEdge(p._renderSearch()), itemList);
    const so = screenOf({ "todo.casa": { nome: "Casa", faz: 127 & ~F.DELETE, itens: [{ summary: "Varrer" }] } });
    so._startSelect(so._list("todo.casa"));
    assert.match(html(so._renderList("todo.casa")), /class="sel-bar two-cols"/);
  });
});

describe("RE-T14: em Tarefas, cada linha diz de que lista é", () => {
  it("por Prazo e por Cômodo, a etiqueta da lista com a cor dela; por Lista, não (o grupo já diz)", () => {
    const p = home();
    p._searchGroup = "prazo";
    const h = html(p._renderSearch());
    assert.match(group(h, "prazo:late"), /--c:#[0-9A-Fa-f]{6}[\s\S]*Pagar a luz[\s\S]*<span class="tag list">[\s\S]*?Casa<\/span>/);
    p._startBulk();
    assert.equal([...html(p._renderSearch()).matchAll(/class="tag list"/g)].length, 7, "selecionando também");
    p._bsel = null;
    p._searchGroup = "lista";
    assert.doesNotMatch(html(p._renderSearch()), /class="tag list"/);
  });
});

describe("RE-T16: o cartão da lista no Catálogo", () => {
  const card = (l, o) => {
    const p = screenOf({ "todo.x": { nome: "Casa", itens: [], ...l } }, o);
    const v = p._renderListCard(p._L[0], false);
    return { h: html(v), t: text(v), num: text(/<span class="lc-num[\s\S]*?<\/span>\s*<\/button>/.exec(html(v))[0]) };
  };
  it("os pendentes só no número; quantos atrasados em palavras; sem nada a dizer, sem a linha", () => {
    const c = card({ itens: [{ summary: "a", due: day(-1) }, { summary: "b", due: day(-2) }, { summary: "c", due: day(0) }, done("d")] });
    assert.equal(c.num, "3");
    assert.doesNotMatch(c.t, /pendente/);
    assert.match(c.t, /2 atrasados 1 hoje/);
    assert.match(card({ itens: [{ summary: "a", due: day(-1) }] }).t, /1 atrasado /);
    assert.doesNotMatch(card({ itens: [{ summary: "a" }] }).h, /lc-meta/);
  });
  it("o que não responde e o que ainda carrega: um traço, nunca o ✓ de tudo resolvido", () => {
    const outside = card({ fora: true });
    assert.deepEqual([outside.num, /Indisponível/.test(outside.t), /list-card off/.test(outside.h)], ["–", true, true]);
    assert.deepEqual([card({ itens: null }).num, /Carregando/.test(card({ itens: null }).t)], ["–", true]);
    const ready = card({ itens: [done("a")] });
    assert.match(ready.h, /lc-num zero[\s\S]*data-i="circle-check"/);
    assert.match(ready.t, /Nada pendente/);
  });
  it("o ponto entre as palavras não fica sozinho no fim da linha", () => {
    const p = home();
    const l = { ...p._L.find((x) => x.id === "todo.casa"), group: "Notas da Alexa", pending: 0, late: 0, today: 0 };
    assert.match(html(p._renderListCard(l, true)), /Notas da Alexa\u00a0·\u00a0Nada pendente\u00a0·\u00a02 /);
  });
});

describe("RE-T22: os Concluídos são o último grupo", () => {
  it("o cabeçalho dos outros grupos, fechado de início; aberto, os itens e o Limpar no fim", () => {
    const p = home();
    const closed = group(html(p._renderList("todo.casa")), "feitos");
    assert.match(closed, /^<div class="panel items search-list list-grp completed-list"[^>]*>\s*<button type="button" class="grp-h"[^>]*aria-expanded="false"/);
    assert.match(text(closed), /Concluídos 2 tarefas/);
    assert.doesNotMatch(closed, /Limpar|class="item/);
    click(p._renderList("todo.casa"), /^Concluídos/);
    const isOpen = group(html(p._renderList("todo.casa")), "feitos");
    assert.ok(isOpen.indexOf("Regar") > 0 && isOpen.indexOf("Limpar") > isOpen.indexOf("Regar"), "o Limpar embaixo dos itens");
    p._confirmClearDone = (l) => (p.limpa = l.id);
    click(p._renderList("todo.casa"), "Limpar");
    assert.equal(p.limpa, "todo.casa");
    const so = screenOf({ "todo.casa": { nome: "Casa", faz: 127 & ~F.DELETE, itens: [done("a")] } }, { app: { show_done: true } });
    assert.match(html(so._renderList("todo.casa")), /aria-expanded="true"/, "Mostrar os concluídos: já aberto");
    assert.doesNotMatch(text(so._renderList("todo.casa")), /Limpar/, "a lista que não apaga");
  });
});

describe("RE-T04: a casa sem nenhuma lista", () => {
  const newList = (p) => (Object.assign(p, { _openNewList: () => (p.nova = (p.nova || 0) + 1) }), p);
  it("o Catálogo e Tarefas: Crie a primeira lista, com o Nova lista; o + cria a lista em qualquer tela", () => {
    const p = newList(screenOf({}));
    p._prefsRemote = true;
    for (const v of [p._renderLists(), p._renderSearch()]) {
      assert.match(text(v), /^(Catálogo|Tarefas) Crie a primeira lista Nova lista$/);
      click(v, "Nova lista");
    }
    for (const name of ["agora", "buscar", "minhas-listas"]) {
      assert.equal(p._addButtonLabel({ name }), "Adicionar: nova lista");
      p._addHere({ name });
    }
    p._openAdd(); // o atalho do teclado
    assert.equal(p.nova, 6);
    assert.deepEqual(p.toasts, []);
  });
  it("quem não administra sabe quem cria; o + avisa", () => {
    const p = newList(screenOf({}, { user: { name: "Beto", is_admin: false } }));
    assert.match(text(p._renderLists()), /^Catálogo Crie a primeira lista Quem administra pode criar\.$/);
    p._addHere({ name: "agora" });
    assert.deepEqual([p.nova, p.toasts], [undefined, ["Nenhuma lista deixa adicionar nada"]]);
  });
  it("2.179.0 (o começo igual nos 8 apps): no Agora, o «Vamos começar»; com listas e nenhuma tarefa até hoje, a primeira tarefa", () => {
    const data = { _dataFailedToOpen: () => false, _manages: () => true };
    const p = Object.assign(newList(screenOf({})), data);
    p._prefsRemote = true;
    assert.match(text(p._renderSuggest()), /^Agora Vamos começar Crie a primeira lista da casa\. Nova lista/);
    click(p._renderSuggest(), "Nova lista");
    assert.equal(p.nova, 1);
    const q = Object.assign(screenOf(HOME()), data);
    const hist = (days = {}, doneList = []) => Object.assign(q, { _histLoad: () => {}, _hist: { dias: days, feitas: doneList } });
    Object.assign(q, { _visible: () => [{ id: "todo.casa", items: [] }], _openAdd: () => (q.abriu = true) });
    hist();
    assert.match(text(q._start()), /^Vamos começar Escreva a primeira tarefa da casa\. Nova tarefa/);
    click(q._start(), "Nova tarefa");
    assert.equal(q.abriu, true);
    hist({ "2026-12-20": { l: { "todo.casa": { p: 2 } } } });
    assert.equal(q._start(), null, "já teve tarefa: com tudo feito e limpo, a casa não é nova");
    hist({}, [{ em: 1 }]);
    assert.equal(q._start(), null, "já concluiu uma");
    hist();
    q._visible = () => [{ id: "todo.casa", items: [{ summary: "Pilha" }] }];
    assert.equal(q._start(), null, "com o primeiro item, some");
    q._visible = () => [{ id: "todo.casa" }];
    assert.equal(q._start(), null, "a lista que ainda não veio");
  });
  it("todas desligadas: onde se ligam; sem a conexão, nada (as listas ainda não vieram)", () => {
    const p = screenOf(HOME(), { prefs: Object.fromEntries(Object.keys(HOME()).map((id) => [id, { hidden: true }])) });
    const v = p._renderLists();
    assert.match(text(v), /Nenhuma lista ativa Ligue as que você usa em Mais › Listas\. Listas$/);
    click(v, "Listas");
    assert.deepEqual(p.idas, ["/listas"]);
    const outside = screenOf({});
    outside._hass.connected = false;
    assert.equal(text(outside._renderLists()), "Catálogo");
  });
  it("com uma lista que não aceita itens, o + continua avisando", () => {
    const p = newList(screenOf({ "todo.a": { nome: "Avisos", faz: 0, itens: [] } }));
    p._addHere({ name: "agora" });
    assert.deepEqual([p.nova, p.toasts], [undefined, ["Nenhuma lista deixa adicionar nada"]]);
  });
});

describe("Procurar em Tarefas: as palavras em qualquer ordem, como nas outras buscas", () => {
  const marked = (text, q) => brands(text, q).map(([src, until]) => text.slice(src, until));
  const findings = (p, q) => {
    p._query = q;
    return [...text(p._renderSearch()).matchAll(/Pagar a luz|Trocar o filtro|Varrer|Podar|Ler o livro|Rever as notas|Sensor fora do ar/g)].map((m) => m[0]);
  };

  it("no nome, na observação, no cômodo, no equipamento e em quem faz, todos juntos", () => {
    const p = home();
    p._items.get("todo.casa")[1].description = "O da geladeira nova";
    Object.assign(p, { _searchRooms: true, _searchEquips: true, _rooms: { on: true, equips_on: true, encontrado: true, comodos: [{ id: "cozinha", nome: "Cozinha" }], itens: [{ id: "gel", nome: "Geladeira", comodo: "cozinha" }], map: { "todo.casa": { "trocar o filtro": "cozinha" } }, emap: { "todo.casa": { "trocar o filtro": "gel" } } } });
    assert.deepEqual(findings(p, "filtro trocar"), ["Trocar o filtro"], "noutra ordem");
    assert.deepEqual(findings(p, "FILTRO nova"), ["Trocar o filtro"], "uma no nome, outra na observação");
    assert.deepEqual(findings(p, "cozinha trocar"), ["Trocar o filtro"], "uma no cômodo, outra no nome");
    assert.deepEqual(findings(p, "o filtro"), ["Trocar o filtro"], "a frase, como sempre");
    assert.deepEqual(findings(p, "filtro luz"), [], "falta uma");
    assert.match(text(p._renderSearch()), /Nada com esse nome\. Tente outra palavra\./);
    assert.equal(findings(p, "").length, 7, "sem nada escrito, todas");
  });

  it("o De quem é esconde as que faltam: diz que é o filtro, e o Limpar filtros traz todas", () => {
    const of = (open) => screenOf(
      { "todo.ana": { nome: "Da Ana", itens: [done("Regar")] }, "todo.beto": { nome: "Do Beto", itens: [open ? { summary: "Trocar o filtro" } : done("Trocar o filtro")] } },
      { prefs: { "todo.ana": { owner: "Ana" }, "todo.beto": { owner: "Beto" } }, app: { owners_on: true } },
    );
    const p = of(true);
    p._searchWho = "Ana";
    const t = text(p._renderSearch());
    assert.match(t, /Nenhuma tarefa com esses filtros\. Limpar filtros$/);
    assert.doesNotMatch(t, /Tudo concluído/);
    p._query = "filtro";
    assert.match(text(p._renderSearch()), /Nenhuma tarefa com esses filtros\./, "a palavra só na lista do Beto");
    p._query = "";
    click(p._renderSearch(), "Limpar filtros");
    assert.match(text(p._renderSearch()), /Trocar o filtro/);
    const none = of(false);
    none._searchWho = "Ana";
    assert.match(text(none._renderSearch()), /Nada pendente Tudo concluído nas listas\.$/, "ninguém deve nada: é isso mesmo");
  });

  it("cada palavra achada fica marcada; a frase inteira, onde ela está", () => {
    const p = home();
    p._query = "filtro trocar";
    assert.match(html(p._renderSearch()), /<mark>Trocar<\/mark> o <mark>filtro<\/mark>/);
    p._query = "o filtro";
    assert.match(html(p._renderSearch()), /Trocar <mark>o filtro<\/mark>/);
    assert.deepEqual(marked("A cidade da vó, com bolo de lá", "bolo vó de"), ["vó", "bolo", "de"], "a palavra de até duas letras, só sozinha");
    assert.deepEqual(marked("Bolinhos", "bolinho linhos"), ["Bolinhos"], "duas no mesmo lugar: uma marca só");
    assert.deepEqual(marked("🛒🐶 Ração do Rex", "rex ração"), ["Ração", "Rex"], "um emoji antes não empurra a marca");
    assert.deepEqual([marked("Bolo", "pão"), marked("Bolo", "")], [[], []]);
  });
});

describe("Integrações: sem resposta do Home Assistant, os cartões dizem isso, sem os passos de instalar", () => {
  const STEPS = /Como configurar/;
  const screen = (o = {}) =>
    Object.assign(screenOf({}, { mais: ["_renderVoicePanel", "_renderAiPanel", "_aiInfo", "_loadVoice", "_refreshAi"] }), { _secHead: (ic, name) => name, _aiOn: () => true }, o);

  it("o Falar com o Gemini do CorrerIA escolhido: para onde o áudio vai; sem ele lá, só que não foi encontrado", () => {
    const itemList = [{ id: "stt.w", name: "Whisper" }, { id: "correria.gemini", name: "Gemini (pelo CorrerIA)", notice: "O áudio vai para o Google, na frase da tabela." }];
    const v = screen({ _app: () => "correria.gemini", _voice: { ready: true, name: itemList[1].name, missing: false, options: itemList, auto: { name: "Whisper" } } });
    assert.match(text(v._renderVoicePanel()), /Transcreve com Gemini \(pelo CorrerIA\)\. .*O áudio vai para o Google, na frase da tabela\./);
    v._voice = { ready: true, name: "Whisper", missing: true, options: itemList.slice(0, 1), auto: { name: "Whisper" } };
    const r = text(v._renderVoicePanel());
    assert.match(r, /Gemini \(pelo CorrerIA\) \(não encontrado\)/);
    assert.doesNotMatch(r, /vai para o Google/);
    // O ChatGPT, com o aviso dele
    const c = screen({ _app: () => "correria.chatgpt", _voice: { ready: true, name: "ChatGPT (pelo CorrerIA)", missing: false, options: [{ id: "correria.chatgpt", name: "ChatGPT (pelo CorrerIA)", notice: "O áudio vai para a OpenAI." }], auto: null } });
    assert.match(text(c._renderVoicePanel()), /Transcreve com ChatGPT \(pelo CorrerIA\)\. .*O áudio vai para a OpenAI\./);
    c._voice = { ready: true, name: "Whisper", missing: true, options: itemList.slice(0, 1), auto: { name: "Whisper" } };
    assert.match(text(c._renderVoicePanel()), /ChatGPT \(pelo CorrerIA\) \(não encontrado\)/);
  });
  it("o Falar: sem a resposta, o porquê e o Tentar de novo; sem nenhum motor, os passos", async () => {
    const p = screen({ _voice: { ready: false, fora: true, reason: "O Home Assistant não respondeu. Espere um pouco e tente de novo.", options: [] } });
    // O cartão diz quem não respondeu, e não «Sem fala para texto»
    assert.match(text(p._renderVoicePanel()), /^Falar O Home Assistant não respondeu Espere um pouco e tente de novo\. Tentar de novo$/);
    p._voice = { ready: false, reason: "Crie um assistente de voz.", options: [] };
    assert.match(text(p._renderVoicePanel()), /^Falar Sem fala para texto Crie um assistente de voz\. Verificar de novo Como configurar/);
    p._hass.resolvia = { voiceStatus: async () => Promise.reject(new TypeError("Failed to fetch")) };
    await p._loadVoice(true);
    assert.deepEqual(p._voice, { ready: false, fora: true, reason: "Sem conexão com o Home Assistant. Tente de novo." });
    assert.match(text(p._renderVoicePanel()), /^Falar Sem conexão com o Home Assistant Tente de novo\. Tentar de novo$/);
  });

  it("no site sem o Home Assistant: os passos daqui, sem falar dele", () => {
    const back = noSite({ base: "site" });
    try {
      const v = screen({ _voice: { ready: false, reason: "Crie um assistente de voz no Home Assistant.", options: [] }, _ai: { entities: [], ready: false, sem_ia: true, reason: "Sem IA configurada." } });
      const speech = text(v._renderVoicePanel()), ia = text(v._renderAiPanel());
      assert.match(speech, /Sem fala para texto Veja abaixo como ligar\. .*cole a chave do Gemini ou do ChatGPT\./);
      assert.match(ia, /Não configurada Nenhuma IA escolhida\. Siga os passos abaixo\. .*cole a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter\./);
      assert.doesNotMatch(speech + ia, /Home Assistant/);
    } finally {
      back();
    }
  });

  it("a IA: «Não configurada» e os passos só sem nenhuma IA na casa", () => {
    const card = (ai) => text(screen({ _ai: { entities: [], ...ai } })._renderAiPanel());
    const noneFound = card({ ready: false, sem_ia: true, reason: "Sem IA configurada." });
    assert.match(noneFound, /Não configurada Nenhuma IA no Home Assistant\. Siga os passos abaixo\./);
    assert.match(noneFound, STEPS);
    const outside = card({ ready: false, reason: "O Home Assistant não respondeu. Espere um pouco e tente de novo." });
    assert.match(outside, /A IA não está pronta O Home Assistant não respondeu\. Espere um pouco e tente de novo\./);
    assert.doesNotMatch(outside, STEPS);
    const hasLeft = card({ ready: false, reason: "O Claude pelo CorrerIA não está disponível." });
    assert.doesNotMatch(hasLeft, STEPS, "a escolhida saiu: o porquê basta");
    const message = card({ ready: true, images: false, using: { id: "ai_task.a", name: "Casa" }, reason: "Nenhuma IA do Home Assistant lê fotos." });
    assert.match(message, /Só lê mensagens/);
    assert.match(message, STEPS, "sem quem leia fotos, os passos dizem qual modelo escolher");
    assert.doesNotMatch(card({ ready: true, images: true, using: { id: "ai_task.a", name: "Casa" } }), STEPS);
  });
});
