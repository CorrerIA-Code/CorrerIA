/* Desenhar a tela inteira e trocar de tela. */
function renderView(navigated) {
  const view = $("#view");
  const key = hashOf(base);
  const focus = navigated ? null : captureFocus();
  const y = window.scrollY;
  let html;
  if (navigated) { for (const k of Object.keys(BUSCA)) delete BUSCA[k]; cadaOutro = ""; confSai(); } // a busca (e o Outro sem número) é da tela de onde se saiu
  try {
    if (base.name !== SEL_TELA || (base.name === "room" && (base.id !== SEL_ROOM || base.conferir))) SEL = null; // A seleção é da tela onde começou (o Buscar ou os Consumíveis)
    switch (S.naoAbriu && !/^(menu|data|about)$/.test(base.name) ? "sem-dados" : base.name) {
      case "sem-dados": html = avisoDados(); break;
      case "room": html = base.conferir ? viewConferir(base.id) : viewRoom(base.id, zonaAqui()); break;
      case "search": case "itens": html = viewSearch(base.q, base.name === "itens"); break;
      case "report": html = viewReport(); break;
      case "rooms": html = viewRooms(); break;
      case "menu": html = viewMenu(); break;
      case "news": html = viewPesq(); break;
      case "cats": html = `<div class="mscreen cats">${viewCats()}</div>`; break;
      case "charts": html = viewCharts(); break;
      case "bens": html = viewBens(); break;
      case "cons": html = viewCons(); break;
      case "vendas": html = viewVendas(); break;
      case "amados": html = viewAmados(); break;
      case "data": html = viewData(); break;
      case "about": html = viewAbout(); break;
      default: html = viewHome();
    }
  } catch (e) {
    console.error(e);
    html = `<div class="empty"><h2>Algo deu errado nesta tela</h2><p>Recarregue a página para tentar de novo.</p><div class="acts"><a class="btn" href="#/">${ic("home")}Voltar ao início</a></div></div>`;
  }
  view.innerHTML = html;
  rendered = key;
  renderSide();
  renderTop();
  pintaConta(); // O número ao lado do Agora
  conferirLista();
  conferirPilhas();
  conferirLuz();
  marcarAbas();
  foldPanels();
  foldSecs();
  document.title = base.name === "home" ? "InventarIA" : `InventarIA – ${viewTitle(base)}`;
  if (navigated) {
    const memo = scrollMemo.get(key);
    window.scrollTo(0, memo || 0);
  } else {
    window.scrollTo(0, y);
    restoreFocus(focus);
  }
  if (navigated) navCount++;
  afterRender(navigated);
  aplicarBuscas();
}
// No computador, abrir pelo menu uma tela que tem busca já deixa o cursor nela, pronto para digitar
// (Buscar, a busca do Início e o filtro do cômodo). A primeira tela, ao abrir o app, não puxa o cursor.
let navCount = 0;
const focusFree = () => { const a = document.activeElement; return !a || a === document.body || !!a.closest("#side, #tabbar"); };
function refreshAll() { if (S.loaded) renderView(false); if (sheet) { const it = D.itemById.get(parseHash().id); if (it) showItemSheet(it); } }
// o foco do teclado, que a tela redesenhada perderia: o campo (com o cursor) e, 1.223.0, o botão de uma linha (o − e o + de um
// consumível redesenham a cada toque). Num cartão do Agora, a linha que saiu passa o foco à seguinte
function captureFocus() {
  const a = document.activeElement;
  if (!a || !a.dataset || !$("#view").contains(a)) return null;
  if (a.dataset.input) return { key: a.dataset.input, start: a.selectionStart, end: a.selectionEnd };
  const li = a.closest(".ilist > li, .nlist > li"), sec = li && li.closest("section.sec[id]");
  return li ? { act: a.dataset.act || "", id: a.dataset.id || "", v: a.dataset.v || "", sec: sec ? sec.id : "", n: [...li.parentElement.children].indexOf(li) } : null;
}
function restoreFocus(f) {
  if (!f) return;
  if ("act" in f) {
    const mesmo = f.act && f.id ? $(`#view [data-act="${f.act}"][data-id="${CSS.escape(f.id)}"]${f.v ? `[data-v="${CSS.escape(f.v)}"]` : ""}`) : null, lis = f.sec ? $$(`#${f.sec} li`) : [];
    const li = lis[Math.min(f.n, lis.length - 1)], b = mesmo || (li && ((f.act && li.querySelector(`[data-act="${f.act}"]`)) || li.querySelector("button, a")));
    if (b) b.focus({ preventScroll: true });
    return;
  }
  const el = $(`#view [data-input="${f.key}"]`);
  if (!el) return;
  el.focus({ preventScroll: true });
  try { el.setSelectionRange(f.start, f.end); } catch { /* select */ }
}
function afterRender(navigated = false) {
  if (base.name === "home" && firstHome) {
    firstHome = false;
    const t = $(".tagswing");
    if (t && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      t.classList.add("go");
      t.addEventListener("animationend", () => t.classList.remove("go"), { once: true });
    }
  }
  if (eBusca(base.name)) {
    const inp = $('#view [data-input="search-q"]');
    if (inp && (focusSearch || (!COARSE && focusFree()))) {
      inp.focus({ preventScroll: true });
      try { inp.setSelectionRange(inp.value.length, inp.value.length); } catch { /* ok */ }
    }
    focusSearch = false;
  } else if (navigated && navCount > 1 && !COARSE && focusFree() && !document.querySelector("dialog[open]")) {
    const box = base.name === "home" ? $('#view [data-input="home-q"]') : base.name === "room" ? $('#view [data-input="room-filter"]') : null;
    box?.focus({ preventScroll: true });
  }
  if (base.name === "data") loadDataPanels();
  if (base.name === "about") loadNovidadesVersao();
  if (base.name === "charts") { loadExtApis(); loadUsoGraf(); }  // E o Uso da IA
  if (base.name === "news") loadPesq();
  if (base.name === "charts" || base.name === "report") drawArea();
  if (base.name === "charts" || base.name === "report") mosaico();
  if (base.name === "data") cfgPares();
  if (navigated && slideFrom) { // a tela nova entra pelo lado para onde o dedo foi
    const dir = slideFrom;
    slideFrom = 0;
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches && $("#view").animate) {
      $("#view").animate([{ opacity: 0, transform: `translateX(${dir > 0 ? 40 : -40}px)` }, { opacity: 1, transform: "none" }], { duration: 280, easing: "cubic-bezier(0.2, 0.8, 0.2, 1)" });
    }
  }
}
