// Na tela e nos textos (frontend/src, a página de abertura e as contas), sem navegador. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "./_source.mjs";
import "./_lit.mjs"; // o window e o appsDoSite.casa, que a página do app sempre tem
import { memoriaChartStats, memoryCards } from "../rootfs/app/services/chart-data.js";

const read = (path) => readFileSync(new URL(`../${path}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const app = read("frontend/src/core/memoria-app.js");
/** Um método da classe do app, para rodar com um this de mentira. */
const method = (name, uses = {}) => {
  const i = app.indexOf(`\n  ${name}(`);
  assert.ok(i > 0, name);
  return new Function(...Object.keys(uses), `return function ${app.slice(i + 3, app.indexOf("\n  }\n", i) + 4)}`)(...Object.values(uses));
};

describe("1.121.0: o cursor não tira a pessoa do campo em que ela já tocou", () => {
  const dialog = {}, another = {};
  const field = (name, na = dialog) => ({ nome: name, matches: () => name !== "botão", closest: () => na, focus() { this.focou = true; } });
  const opens = async (active, target = field("Nome")) => {
    const t = { updateComplete: Promise.resolve(), renderRoot: { querySelector: () => target, activeElement: active === "ele" ? target : active }, _cursorNo: method("_cursorNo") };
    t._cursorNo(".sheet input");
    await t.updateComplete;
    await Promise.resolve();
    return !!(target && target.focou);
  };
  it("sem nada escolhido, num botão ou na tela de trás, o cursor vai; noutro campo da janela, fica onde está", async () => {
    assert.deepEqual([await opens(null), await opens(field("botão")), await opens(field("Procurar", another)), await opens("ele")], [true, true, true, true]);
    assert.equal(await opens(field("De quem é")), false);
    assert.equal(await opens(null, null), false, "a janela já fechou");
  });
  it("todo cursor posto depois do desenho passa por ele (o da folha fica com o caderno)", () => {
    for (const f of ["memoria-app.js", "chat-panel.js"]) {
      const loose = [...read(`frontend/src/${f}`).matchAll(/updateComplete\.then\(([\s\S]{0,260}?)\.focus\(/g)].map((m) => m[1]).filter((x) => !/textarea\.ink|\.sheet"\)|querySelector\((?:selector|box)\)/.test(x));
      assert.deepEqual(loose, [], f);
    }
  });
});

describe("1.121.0: a resposta que demora e acha outra janela aberta", () => {
  it("o bloco e a categoria só chegam à lista: a janela de agora não fecha nem muda", async () => {
    const done = [];
    const t = {
      _form: { name: "Feira de sábado", periods: [], times: [] },
      _stores: { sheet: "block" },
      _sheet: "block",
      _setForm(f) { this._form = { ...this._form, ...f }; },
      _block: () => null,
      _roomsOn: () => false,
      _equipsOn: () => false,
      _closeSheet: () => done.push("fechou"),
      _onEvent: (e) => done.push(e.kind),
      _putCategory: (c) => done.push(c.name),
      _showToast: (x) => done.push(x),
      _openPage: () => done.push("abriu a folha"),
      _dialogSaved: () => done.push("salvou"),
    };
    const uses = { ownerName: (x) => x, fold: (x) => x, failedMsg: (o, e) => `${o}: ${e.message}` };
    for (const [name, api, arrived] of [["_saveBlockSheet", "saveBlock", ["block"]], ["_saveCategorySheet", "saveCategory", ["Feira de sábado"]]]) {
      // o método é async: o cabeçalho dele entra no lugar do «function»
      const i = app.indexOf(`\n  async ${name}(`);
      const fn = new Function(...Object.keys(uses), `return async function ${app.slice(i + 9, app.indexOf("\n  }\n", i) + 4)}`)(...Object.values(uses));
      for (const [end, awaited] of [["ok", arrived], ["largado", []]]) {
        done.length = 0;
        t._stores = { sheet: "block" };
        t._form = { name: "Feira de sábado", periods: [], times: [], busy: false };
        let release;
        t.api = { [api]: () => new Promise((ok, failed) => (release = { ok, falhou: failed })) };
        const isGoing = fn.call(t);
        t._stores = { sheet: "block" }; // fechou e abriu outra
        t._form = { name: "Feira de domingo", busy: true };
        if (end === "ok") release.ok({ id: "b1", name: "Feira de sábado" });
        else release.falhou(Object.assign(new Error("Sem conexão"), { code: "largado" }));
        await isGoing;
        assert.deepEqual([done, t._form], [awaited, { name: "Feira de domingo", busy: true }], `${name} ${end}`);
      }
    }
  });
});

describe("1.121.0: o app que não abriu diz uma coisa só", () => {
  it("sem conexão, reconectando; outro motivo, tentando de novo (antes, «…: Sem conexão com o Home Assistant. Tente de novo.. Tentando de novo…»)", async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    const i = app.indexOf("\n  async _boot(again)");
    const boot = new Function(`return async function ${app.slice(i + 9, app.indexOf("\n  }\n", i) + 4)}`)();
    const opens = async (e) => {
      const screen = { _ready: false, _gone: new Set(), api: { bootstrap: async () => { throw e; } } };
      await boot.call(screen, false);
      return screen._bootError;
    };
    assert.deepEqual(await opens(Object.assign(new Error("Sem conexão com o Home Assistant. Tente de novo."), { code: "disconnected" })), ["wifi-off", "Sem conexão com o Home Assistant. Reconectando…"]);
    assert.deepEqual(await opens(new Error("Erro inesperado")), ["circle-alert", "Não consegui abrir o MemorIA. Tentando de novo…"]);
    assert.match(app, /class="boot-msg">\$\{this\._bootError \? html`\$\{icon\(this\._bootError\[0\]\)\}<span>\$\{this\._bootError\[1\]\}<\/span>`/);
  });
});

describe("1.121.0: os números com a vírgula, também no Node só com o inglês (a imagem do app)", () => {
  it("a média do Ritmo de escrita", (t) => {
    t.mock.method(Number.prototype, "toLocaleString", function () {
      return String(this); // como o Node da imagem: «3.8»
    });
    const now = new Date(2026, 11, 20, 12).getTime();
    const pace = (byMonth) => {
      const sheets = byMonth.flatMap((n, i) => Array.from({ length: n }, (_, k) => ({ id: `p${i}x${k}`, block: "b1", text: "Feira", created: new Date(2026, 6 + i, 10).getTime(), updated: new Date(2026, 6 + i, 10).getTime() })));
      const st = memoriaChartStats({ blocks: [{ id: "b1", name: "Mercado", created: new Date(2025, 0, 1).getTime() }], pages: sheets }, { now: now });
      return memoryCards(st).find((x) => x.id === "ritmo").sub;
    };
    assert.deepEqual([pace([4, 4, 4, 3, 1, 0]), pace([4, 4, 4, 4, 5, 0]), pace([1301, 1301, 1301, 1300, 1, 0])], ["nov: menos da metade da média (3,8 por mês)", "nov: na média ou acima (4 por mês)", "nov: menos da metade da média (1.300,8 por mês)"]);
  });
  it("nada no servidor depende do idioma do Node", () => {
    const folder = "rootfs/app";
    for (const f of readdirSync(new URL(`../${folder}/`, import.meta.url)))
      assert.doesNotMatch(read(`${folder}/${f}`).replace(/^\s*(\/\/|\/?\*).*$/gm, ""), /\.toLocale|\bIntl\./, f);
  });
});

describe("1.121.0: letra que se lê", () => {
  const css = read("frontend/src/styles/styles.js");
  it("o cinza mais claro (--rv-faint) só em ícones e traços", () => {
    const uses = [...css.matchAll(/([^{}]+)\{[^{}]*?[^-]color:\s*var\(--rv-faint\)/g)].map((m) => m[1].replace(/\/\*[\s\S]*?\*\//g, "").trim());
    assert.deepEqual(uses, [".grip", ".imp-opt > .i", ".icon-btn.mini", ".tab-arrow", ".day-row > .i"]);
  });
  it("a caixa marcada e o horário que passou ficam apagados sem sumir", () => {
    for (const s of [/\.chk-line\.done \.chk ~ \* \{[^}]*opacity: 0\.7;/, /\.day-row\.over \.label \{\s*opacity: 0\.7;/]) assert.match(css, s);
  });
  it("a página abre com a logo, antes do memoria.js, e a frase de quem não abriu não encosta na borda", () => {
    const page = read("rootfs/app/www/index.html");
    assert.match(page, /<div id="opening" role="status"><svg[\s\S]*<span>Abrindo…<\/span><\/div>\s*<div id="app"><\/div>\s*<script src="\.\/memoria\.js">/);
    assert.match(css, /\.boot-msg \{[^}]*padding: 24px;[^}]*color: var\(--rv-muted\);[^}]*text-align: center;/);
  });
});

describe("1.121.0: os itens da lista", () => {
  const css = read("frontend/src/styles/styles.js"), graph = read("frontend/src/screens/charts.js");
  /** O valor de uma propriedade na regra que tem exatamente esse seletor ("" sem ela). */
  const isValid = (sel, prop, src = css) => {
    const i = src.indexOf(`\n  ${sel} {\n`);
    assert.ok(i > 0, sel);
    return (new RegExp(`\\n\\s+${prop}: ([^;]+);`).exec(src.slice(i, src.indexOf("}", i))) || [])[1] || "";
  };
  it("o nome da linha sai inteiro em toda lista: sem «…» e sem limite de linhas", () => {
    for (const s of [".block-row .label", ".shelf-grp > .grp-h b", ".sl-name", ".cover .sticker b"]) for (const p of ["text-overflow", "-webkit-line-clamp"]) assert.equal(isValid(s, p), "", `${s}: ${p}`);
    assert.equal(isValid(".chart-bar-name > span", "text-overflow", graph), "", "nos Gráficos também");
  });
  it("a folha é «folha» em todo lugar, e não «trecho»", () => {
    assert.deepEqual([...app.matchAll(/"[^"\n]*\btrechos?\b[^"\n]*"/gi)].map((m) => m[0]), []);
    const parts = method("_whenParts", { periodTimes: () => ({}), periodOf: () => null, plural: (n, one, more) => `${n} ${n === 1 ? one : more}` });
    assert.deepEqual(parts.call({ _pagesOf: () => [{ times: ["10:00"] }, { times: ["11:00"] }, {}] }, { times: [] }).map((x) => x.label), ["2 folhas com horário"]);
  });
  it("o Selecionar fica em Blocos, em Lista, e acaba ao sair dali", () => {
    const can = method("_canSel");
    const home = (usesCat, cats, owners) => can.call({ _catsOn: () => usesCat, _cats: () => cats, _ownersOn: () => owners });
    assert.deepEqual([home(true, [1], false), home(true, [], false), home(false, [1], true), home(false, [1], false)], [true, false, true, false]);
    assert.match(app, /const itemList = this\._shelfList\(\);\n\s+const sel = itemList && !!this\._sel;/);
    assert.match(app, /if \(v\.name !== "shelf"\) this\._sel = null;/);
    assert.ok(!/_selStart|data-sel-/.test(read("frontend/src/screens/pages.js")));
  });
  it("em Blocos, o que se procura é marcado só nos resultados (o keyboard-keys.js pula a .busca)", () => {
    assert.match(app, /<div class="panel upper-list search">/);
    assert.match(app, /<div class="sel-head search">/);
    assert.match(read("frontend/src/shared/keyboard-keys.js"), /const OUT_MARK = "[^"]*, \.search,/);
  });
  it("um bloco que não existe mais: o alto de sempre, com o Voltar e o título Blocos", () => {
    const t = method("_renderBlock", { html: (p, ...v) => p.raw.map((x, i) => x + (typeof v[i] === "string" ? v[i] : "")).join(""), icon: () => "", colorVars: () => "" });
    const h = t.call({ _block: () => null, _accent: () => null, _renderBlockHead: (name) => `[alto ${name}]` }, "sumiu");
    assert.match(h, /\[alto Blocos\][\s\S]*Bloco não encontrado[\s\S]*Ver blocos/);
    assert.ok(!/style=/.test(h));
  });
  it("sem o nome da categoria ou sem o link, a janela diz o que falta, com os botões ligados", () => {
    assert.match(app, /this\._missing === "name" \? html`<span class="field-error" role="alert">Escreva o nome\.<\/span>`/);
    assert.match(app, /if \(!\(f\.url \|\| ""\)\.trim\(\)\) return this\._refuse\("url"\);\n\s+const url = normalizeUrl/);
    assert.match(app, /f\.error \|\| "Escreva o link\."/);
  });
  it("o Apagar tudo diz, antes, que fica uma cópia", () => {
    let c;
    method("_confirmErase", { plural: (n, one, more) => `${n} ${n === 1 ? one : more}` }).call({ _data: { blocks: [1, 2], pages: [1] }, _openConfirm: (x) => (c = x) });
    assert.equal(c.text, "Saem 2 blocos e 1 folha. Uma cópia fica guardada em Versões anteriores.");
  });
  it("a janela que espera diz o que está fazendo: Lendo, Organizando ou Transcrevendo", () => {
    const i = app.indexOf("const what = /^(Organizando|Transcrevendo)/");
    const title = new Function("f", `${app.slice(i, app.indexOf("\n", i))}\nreturn what ? what[0] + "…" : "Lendo…";`);
    assert.deepEqual(["Organizando com IA…", "Transcrevendo o que você disse…", "Lendo a foto com IA…", "Preparando as fotos…", ""].map((loadingText) => title({ loadingText })), ["Organizando…", "Transcrevendo…", "Lendo…", "Lendo…", "Lendo…"]);
  });
  it("falando, um Pronto só; e ele tem o desenho dos outros botões, 50 px com os mesmos cantos", () => {
    assert.equal(app.split("this._finishVoice()}").length - 1, 1);
    assert.deepEqual([isValid(".ink-done", "height"), isValid(".ink-done", "border-radius")], ["50px", "var(--rv-r-ctl)"]);
  });
  it("os cantos dos 8 apps: o cartão com 20 px; o botão, a escolha e o campo com 12", () => {
    assert.match(css, /--rv-r-card: 20px;/);
    assert.match(css, /--rv-r-ctl: 12px;/);
    for (const sel of [".panel", ".shelf-grp"]) assert.equal(isValid(sel, "border-radius"), "var(--rv-r-card)", sel);
    for (const sel of [".btn", ".seg button", ".pick", ".select", ".search-box", ".quick form"]) assert.equal(isValid(sel, "border-radius"), "var(--rv-r-ctl)", sel);
  });
  it("os itens abertos: há quanto tempo está o mais antigo, e a barra do bloco na cor do app", () => {
    const now = new Date(2026, 11, 24, 12).getTime(), day = 86400000;
    const items = (n) => memoryCards(memoriaChartStats({ blocks: [{ id: "m", name: "Mercado", color: "vermelho" }], pages: [{ id: "f", block: "m", text: "☐ Leite", created: now - n * day, updated: now - n * day }] }, { now: now })).find((c) => c.id === "checklists").sub;
    assert.deepEqual([items(25), items(40), items(2)], ["Há mais tempo: 25 dias", "1 item aberto há 30 dias ou mais", "Nenhum item aberto há 30 dias"]);
    assert.match(graph, /l\.ruim \? "var\(--rv-late\)" : l\.cor && c\.id === "pessoas" \? hexColor\(l\.cor\) : "var\(--rv-accent-ink\)"/);
  });
});
