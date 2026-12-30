// O Abrir tudo e o Fechar tudo, numa página de mentira (tests/_page.mjs) com o app num Shadow DOM..
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { newPage } from "./_page.mjs";

newPage();
await import("../frontend/src/shared/fold-all.js");
const { dobrarTudo: foldAll } = window;
const tickMark = () => new Promise((r) => setTimeout(r, 0));

/** O app: o HTML num Shadow DOM; o toque num título fecha ou abre (como o _toggleFold), e cada toque fica contado. */
function app(html, options) {
  const p = newPage();
  const host = p.html("<app-teste></app-teste>");
  const root = host.attachShadow({ mode: "open" });
  p.html(html, root);
  const taps = [];
  root.addEventListener("click", (e) => {
    const h = e.target.closest && e.target.closest("[aria-expanded]");
    if (!h || h.classList.contains("fold-all-button")) return;
    taps.push(h.textContent.trim());
    h.setAttribute("aria-expanded", h.getAttribute("aria-expanded") === "false" ? "true" : "false");
  });
  foldAll.observar(root, options);
  p.quadros();
  const $ = (s) => root.querySelector(s);
  const openItems = () => root.querySelectorAll("[aria-expanded]").filter((h) => !h.classList.contains("fold-all-button") && h.getAttribute("aria-expanded") !== "false").map((h) => h.textContent.trim());
  return { p, raiz: root, $, toques: taps, abertos: openItems };
}
const label = (b) => b.textContent.trim();

const CONFIG = `
  <div class="page">
    <div class="search-line"><input type="search"><button class="fold-all-button" data-cabecas=".panel > .fold-head" data-escopo=".page" hidden></button></div>
    <section class="panel"><div class="fold-head" aria-expanded="true">Integrações</div><p>…</p></section>
    <section class="panel"><div class="fold-head" aria-expanded="false">Dados</div></section>
    <section class="panel"><div class="fold-head" aria-expanded="true">Aparência</div></section>
    <section class="panel" hidden><div class="fold-head" aria-expanded="true">Escondido</div></section>
  </div>
  <section class="panel"><div class="fold-head" aria-expanded="true">Fora da tela</div></section>`;

describe("dobrartudo: o rótulo", () => {
  it("com algum aberto, «Fechar tudo»; o ícone, o nome no title e fora do Tab", () => {
    const { $ } = app(CONFIG);
    const b = $(".fold-all-button");
    assert.equal(b.hidden, false);
    assert.equal(label(b), "Fechar tudo");
    assert.equal(b.title, "Fechar tudo");
    assert.equal(b.getAttribute("data-estado"), "fechar");
    assert.ok(b.querySelector("svg.dt-ic"), "o ícone");
    assert.equal(b.getAttribute("tabindex"), "-1", "o Tab não para nele");
    assert.equal(b.tabIndex, -1);
  });

  it("com todos fechados, «Abrir tudo»; com um título à vista, já aparece; data-min=2 pede dois", () => {
    const closed = app(CONFIG.replace(/aria-expanded="true"/g, 'aria-expanded="false"'));
    assert.equal(label(closed.$(".fold-all-button")), "Abrir tudo");
    assert.equal(closed.$(".fold-all-button").getAttribute("data-estado"), "abrir");
    const one = `<button class="fold-all-button" data-cabecas=".grp-h"></button><button class="fold-all-button" id="min" data-cabecas=".grp-h" data-min="2"></button>
      <div class="grp-h" aria-expanded="true">Cozinha</div><div class="grp-h" aria-expanded="true" hidden>Sala</div>`;
    const { p, $, abertos: openItems } = app(one);
    assert.equal($(".fold-all-button").hidden, false, "um título só: já aparece");
    assert.equal($("#min").hidden, true, "data-min=2: com um, escondido");
    p.evento("click", $(".fold-all-button"));
    assert.deepEqual(openItems(), ["Sala"], "o escondido fica como está");
  });

  it("sem data-cabecas, todo título com aria-expanded (menos o próprio botão); o escopo que não existe é a tela toda", () => {
    const { $ } = app(`<button class="fold-all-button" aria-expanded="false" data-escopo=".nao-existe"></button>
      <div aria-expanded="false">Um</div><div aria-expanded="false">Dois</div>`);
    assert.equal(label($(".fold-all-button")), "Abrir tudo", "o botão não conta como um título aberto");
    const far = app('<button class="fold-all-button" data-escopo="^.grupo"></button><div aria-expanded="true">Um</div><div aria-expanded="true">Dois</div>');
    assert.equal(far.$(".fold-all-button").hidden, true, "«^»: nenhum em volta do botão");
  });

  it("a pessoa fecha um título: o rótulo muda no quadro seguinte (o MutationObserver), um quadro só para várias mudanças", async () => {
    const { p, $ } = app(CONFIG);
    let boards = 0;
    const raf = globalThis.requestAnimationFrame;
    globalThis.requestAnimationFrame = (fn) => (boards++, raf(fn));
    $(".panel .fold-head").click();
    await tickMark();
    [...$(".page").querySelectorAll(".fold-head")][2].click();
    await tickMark();
    assert.equal(boards, 1, "o quadro já pedido serve");
    assert.equal(label($(".fold-all-button")), "Fechar tudo", "antes do quadro, como estava");
    p.quadros();
    assert.equal(label($(".fold-all-button")), "Abrir tudo");
  });
});

describe("dobrartudo: o toque", () => {
  it("fecha cada título aberto do escopo (uma vez cada) e vira «Abrir tudo»; de novo, abre todos", async () => {
    const { p, $, toques: taps, abertos: openItems } = app(CONFIG);
    const ev = p.evento("click", $(".fold-all-button"));
    assert.ok(ev.defaultPrevented);
    assert.deepEqual(taps, ["Integrações", "Aparência"], "o fechado, o escondido e o de fora da .page ficam");
    assert.deepEqual(openItems(), ["Escondido", "Fora da tela"]);
    assert.equal(label($(".fold-all-button")), "Abrir tudo");
    p.evento("click", $(".fold-all-button .dt-l"));
    assert.deepEqual(taps.slice(2), ["Integrações", "Dados", "Aparência"]);
    assert.equal(label($(".fold-all-button")), "Fechar tudo");
    await new Promise((r) => setTimeout(r, 100)); // e o rótulo de novo, depois de o app desenhar
    assert.equal(label($(".fold-all-button")), "Fechar tudo");
  });

  it("alternar(b, quer): o Ctrl+> abre os fechados e o Ctrl+< fecha os abertos, pelo que se quer e não pelo rótulo", async () => {
    const { $, toques: taps, abertos: openItems } = app(CONFIG);
    assert.equal(label($(".fold-all-button")), "Fechar tudo");
    await foldAll.alternar($(".fold-all-button"), "abrir");
    assert.deepEqual(taps, ["Dados"], "com algum aberto, o «abrir» abre o fechado (o toque fecharia)");
    assert.deepEqual(openItems(), ["Integrações", "Dados", "Aparência", "Escondido", "Fora da tela"]);
    await foldAll.alternar($(".fold-all-button"), "abrir");
    assert.deepEqual(taps, ["Dados"], "tudo aberto: nada a fazer");
    await foldAll.alternar($(".fold-all-button"), "fechar");
    assert.deepEqual(taps.slice(1), ["Integrações", "Dados", "Aparência"]);
    assert.equal(label($(".fold-all-button")), "Abrir tudo");
  });

  it("um toque fora do botão (ou na própria raiz) não faz nada", () => {
    const { p, raiz: root, toques: taps } = app(CONFIG);
    p.evento("click", root.querySelector("p"));
    root.dispatchEvent(new CustomEvent("click"));
    assert.deepEqual(taps, []);
  });

  it("observar duas vezes a mesma raiz não liga o toque duas vezes; sem raiz, nada", () => {
    const { p, raiz: root, $, abertos: openItems } = app(CONFIG);
    foldAll.observar(root);
    p.evento("click", $(".fold-all-button"));
    assert.deepEqual(openItems(), ["Escondido", "Fora da tela"], "fechou uma vez (duas abririam de novo)");
    foldAll.observar(null);
    foldAll.rotular(null);
    foldAll.rotular({});
  });

  it("data-todas: o app desenha as outras abas antes (detail.espera) e volta depois; fecha os cartões de todas", async () => {
    const { raiz: root, $, abertos: openItems } = app(`
      <div class="page"><div class="search-line"><button class="fold-all-button" data-todas data-cabecas=".panel > .fold-head" data-escopo=".page"></button></div>
        <section class="panel"><div class="fold-head" aria-expanded="true">IA</div></section>
        <section class="panel"><div class="fold-head" aria-expanded="true">Falar</div></section>
        <section class="panel outra" hidden><div class="fold-head" aria-expanded="true">Tema</div></section>
        <section class="panel outra" hidden><div class="fold-head" aria-expanded="false">Cor</div></section>
      </div>`);
    const notices = [];
    root.addEventListener("dobrartudo-todas", (e) => {
      notices.push(e.detail.liga);
      e.detail.espera = tickMark().then(() => root.querySelectorAll(".outra").forEach((s) => (s.hidden = !e.detail.liga)));
    });
    await foldAll.alternar($(".fold-all-button")); // o mesmo do toque, esperando o fim
    assert.deepEqual(notices, [true, false]);
    assert.deepEqual(openItems(), [], "as abas que não estavam à vista também");
    assert.ok(root.querySelectorAll(".outra").every((s) => s.hidden), "e voltam a ficar escondidas");
    assert.equal(label($(".fold-all-button")), "Abrir tudo");
  });

  it("data-todas num app que não responde: só o que está à vista", async () => {
    const { $, abertos: openItems } = app(`<div class="page"><button class="fold-all-button" data-todas data-escopo=".page"></button>
      <div aria-expanded="true">Um</div><div aria-expanded="true">Dois</div><div aria-expanded="true" hidden>Três</div></div>`);
    await foldAll.alternar($(".fold-all-button"));
    assert.deepEqual(openItems(), ["Três"]);
  });
});

describe("dobrartudo: as janelas", () => {
  const RULE = { janelas: [{ janela: ".sheet", cabeca: ".sheet-head", cabecas: ".field.foldable > [aria-expanded]" }] };
  const fields = (...names) => names.map((n) => `<div class="field foldable"><span class="flabel" aria-expanded="true">${n}</span><div class="chip-row"><button>A</button></div></div>`).join("");
  const X = '<button class="x" aria-label="Fechar">x</button>';

  it("o botão no cabeçalho de cada janela, antes do X, já com um campo que fecha; sem a linha fina", () => {
    const { $, raiz: root } = app(`
      <div class="sheet" id="nova"><div class="sheet-head"><h2>Nova tarefa</h2>${X}</div>${fields("Onde", "Prazo")}</div>
      <div class="sheet" id="um"><div class="sheet-head"><h2>Um campo</h2>${X}</div>${fields("Onde")}</div>`, RULE);
    const hdr = $("#nova .sheet-head");
    const b = hdr.querySelector(".fold-all-button");
    assert.ok(b.classList.contains("dt-header"));
    assert.equal(b.nextElementSibling, hdr.querySelector(".x"), "logo antes do X");
    assert.equal(b.getAttribute("data-escopo"), "^.sheet");
    assert.equal(b.getAttribute("data-cabecas"), ".field.foldable > [aria-expanded]");
    assert.equal(b.type, "button");
    assert.equal(b.tabIndex, -1);
    assert.equal(label(b), "Fechar tudo");
    assert.equal(b.getAttribute("aria-label"), "Fechar tudo", "só o ícone numa tela estreita: o nome no aria-label");
    assert.equal($("#um .fold-all-button").hidden, false, "um campo só: o botão aparece");
    assert.equal(root.querySelectorAll(".dt-window").length, 0, "nenhuma linha fina");
  });

  it("um cabeçalho sem o X: o botão no fim dele", () => {
    const { $ } = app(`<div class="sheet"><div class="sheet-head"><h2>Nova</h2><span>3</span></div>${fields("Onde", "Prazo")}</div>`, RULE);
    const hdr = $(".sheet-head");
    assert.equal(hdr.children[hdr.children.length - 1].className, "fold-all-button dt-header");
  });

  it("o toque fecha só os campos da janela do botão", () => {
    const { p, $, abertos: openItems } = app(`
      <div class="sheet" id="a"><div class="sheet-head">A${X}</div>${fields("Onde", "Prazo")}</div>
      <div class="sheet" id="b"><div class="sheet-head">B${X}</div>${fields("Quem", "Cor")}</div>`, RULE);
    p.evento("click", $("#b .fold-all-button"));
    assert.deepEqual(openItems(), ["Onde", "Prazo"]);
    assert.equal(label($("#b .fold-all-button")), "Abrir tudo");
    assert.equal(label($("#a .fold-all-button")), "Fechar tudo");
  });

  it("o cabeçalho ao lado da janela (topo): o botão nele, e o toque acha a janela no mesmo pai", () => {
    const { p, $, abertos: openItems } = app(`
      <div class="dlg" id="d1"><div class="dlg-h"><h2>Item</h2>${X}</div><form class="dlg-b">${fields("Onde", "Prazo")}</form></div>
      <div class="dlg" id="d2"><div class="dlg-h"><h2>Outro</h2>${X}</div><form class="dlg-b">${fields("Quem", "Cor")}</form></div>`,
      { janelas: [{ janela: ".dlg-b", topo: ".dlg-h", cabecas: ".field.foldable > [aria-expanded]" }] });
    const b = $("#d2 .dlg-h .fold-all-button");
    assert.equal(b.getAttribute("data-escopo"), "^.dlg-b");
    assert.equal($("#d2 .dlg-b .fold-all-button"), null, "nada dentro do corpo");
    p.evento("click", b);
    assert.deepEqual(openItems(), ["Onde", "Prazo"], "só a janela do botão");
    assert.equal(label(b), "Abrir tudo");
  });

  it("a janela com data-sem-dobrar ou com o botão dela fica como está; sem o título, a linha vai no começo", () => {
    const { $ } = app(`
      <div class="sheet" id="sem" data-sem-dobrar><div class="sheet-head">Sem${X}</div>${fields("Um", "Dois")}</div>
      <div class="sheet" id="dela"><div class="sheet-head">Dela${X}</div><div class="fold-all-line"><button class="fold-all-button" data-escopo="^.sheet" data-cabecas=".flabel"></button></div>${fields("Um", "Dois")}</div>
      <div class="sheet" id="nocab"><div class="sheet-head">No cabeçalho<button class="fold-all-button" data-escopo="^.sheet" data-cabecas=".flabel"></button>${X}</div>${fields("Um", "Dois")}</div>
      <div class="sheet" id="solta">${fields("Um", "Dois")}</div>`, RULE);
    assert.equal($("#sem .fold-all-button"), null);
    assert.equal($("#dela").querySelectorAll(".fold-all-button").length, 1);
    assert.equal($("#dela .dt-header"), null);
    assert.equal($("#nocab").querySelectorAll(".fold-all-button").length, 1, "o botão que o app pôs no cabeçalho: nenhum outro");
    assert.ok($("#solta").firstElementChild.classList.contains("dt-window"));
  });

  it("o app desenha a janela de novo: o botão volta para o cabeçalho, um só; a linha de antes sai", async () => {
    const { p, $ } = app(`<div class="sheet" id="j"><div class="sheet-head">Nova${X}</div><div class="fold-all-line dt-window"><button class="fold-all-button"></button></div>${fields("Onde", "Prazo")}</div>
      <div class="sheet" id="solta">${fields("Um", "Dois")}</div>`, RULE);
    assert.equal($("#j .dt-window"), null, "a linha fina de antes saiu");
    $("#j .sheet-head").innerHTML = `Nova de novo${X}`;
    const row = $("#solta .dt-window");
    $("#solta").appendChild(row); // a linha da janela sem título, fora do lugar, continua dela
    await tickMark();
    p.quadros();
    assert.equal($("#j").querySelectorAll(".fold-all-button").length, 1);
    assert.ok($("#j .sheet-head .fold-all-button.dt-header"));
    // o botão que foi parar fora do cabeçalho sai, e o cabeçalho ganha um
    $("#j").appendChild($("#j .dt-header"));
    await tickMark();
    p.quadros();
    assert.equal($("#j").querySelectorAll(".fold-all-button").length, 1);
    assert.equal($("#j .dt-header").parentElement, $("#j .sheet-head"));
    assert.equal($("#solta").querySelectorAll(".dt-window").length, 1);
    assert.equal($("#solta .dt-window"), row);
  });

  it("a linha de uma janela sem título que foi parar dentro de outra coisa: sai, e a janela ganha uma no começo", async () => {
    const { p, $ } = app(`<div class="sheet" id="solta">${fields("Um", "Dois")}<div class="backdrop"></div></div>`, RULE);
    const row = $("#solta .dt-window");
    $("#solta .backdrop").appendChild(row);
    await tickMark();
    p.quadros();
    assert.equal(row.isConnected, false);
    assert.ok($("#solta").firstElementChild.classList.contains("dt-window"));
    assert.equal($("#solta").querySelectorAll(".dt-window").length, 1);
  });

  it("uma janela que o app desenha de novo a cada toque: a janela é achada de novo pela posição", async () => {
    const { p, raiz: root, $, abertos: openItems } = app(`<div class="sheet" id="fixa"><div class="sheet-head">Fixa${X}</div>${fields("Fixo 1", "Fixo 2")}</div><div id="lugar"></div>`, RULE);
    const state = { Onde: true, Prazo: true, Quando: false, Quem: true };
    const draw = () => {
      $("#lugar").innerHTML = `<div class="sheet"><div class="sheet-head">Nova${X}</div>${Object.entries(state)
        .map(([n, on]) => `<div class="field foldable"><span class="flabel" data-n="${n}" aria-expanded="${on}">${n}</span></div>`)
        .join("")}</div>`;
    };
    root.addEventListener("click", (e) => {
      const n = e.target.getAttribute && e.target.getAttribute("data-n");
      if (!n) return;
      state[n] = !state[n];
      draw(); // o título tocado já virou no toque; a janela inteira é nova
    }, true);
    draw();
    await tickMark();
    p.quadros();
    const b = $("#lugar .fold-all-button");
    assert.equal(label(b), "Fechar tudo");
    p.evento("click", b);
    assert.equal(b.isConnected, false, "o botão saiu com a janela de antes");
    assert.deepEqual(state, { Onde: false, Prazo: false, Quando: false, Quem: false });
    assert.deepEqual(openItems(), ["Fixo 1", "Fixo 2"], "a outra janela fica");
    assert.equal(label($("#lugar .fold-all-button")), "Abrir tudo", "a janela nova ganha o botão");
  });

  it("a janela de cima some no meio do toque: para", () => {
    const { p, raiz: root, $, abertos: openItems } = app(`<div class="sheet"><div class="sheet-head">Nova${X}</div>${fields("Onde", "Prazo")}</div>`, RULE);
    root.addEventListener("click", (e) => {
      if (e.target.classList && e.target.classList.contains("flabel")) root.querySelector(".sheet").remove();
    });
    p.evento("click", $(".fold-all-button"));
    assert.deepEqual(openItems(), []);
    assert.equal($(".sheet"), null);
  });

  it("observar de novo com outras janelas soma as regras; uma regra sem o cabeçalho ao lado: a linha no começo", () => {
    const { p, raiz: root, $ } = app(`<div class="sheet"><div class="sheet-head">A${X}</div>${fields("Um", "Dois")}</div>
      <div class="box"><h3>B</h3>${fields("Três", "Quatro")}</div>`, RULE);
    assert.equal($(".box .fold-all-button"), null);
    foldAll.observar(root, { janelas: [{ janela: ".box", cabeca: "h3", cabecas: ".flabel" }, { janela: ".wall-panel", topo: ".nao-ha", cabecas: ".flabel" }] });
    p.quadros();
    assert.equal(label($(".box h3 .fold-all-button")), "Fechar tudo");
    assert.ok($(".sheet .fold-all-button"));
    p.html(`<div class="wall-panel">${fields("Cinco", "Seis")}</div>`, root);
    foldAll.rotular(root);
    assert.ok($(".wall-panel").firstElementChild.classList.contains("dt-window"), "uma regra sem o título: no começo");
  });
});

// O teste de antes (padroes-campos): o Abrir tudo e o Fechar tudo fora do Tab, também na linha que o arquivo põe
it("1.146.0: o Abrir tudo e o Fechar tudo ficam fora do Tab, também o que o app desenha com tabindex", () => {
  const { $ } = app('<button class="fold-all-button" tabindex="0"></button><div aria-expanded="true">Um</div><div aria-expanded="true">Dois</div>');
  assert.equal($(".fold-all-button").getAttribute("tabindex"), "-1");
});

it("hidden=until-found: beforematch abre a seção fechada correspondente", () => {
  const { p, raiz: root, $, toques: taps } = app(`<div class="panel fold folded"><h2 aria-expanded="false">Dados</h2><div hidden="until-found"><p id="alvo">Texto</p></div></div>`);
  p.evento("beforematch", $("#alvo"));
  assert.deepEqual(taps, ["Dados"]);
  root.dispatchEvent(new CustomEvent("beforematch"));
  assert.deepEqual(taps, ["Dados"]);
});
