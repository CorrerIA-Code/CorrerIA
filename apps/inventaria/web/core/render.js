/* Desenhar a tela inteira e trocar de tela. */
import { foldPanels, foldSecs } from "../components/folds.js";
import { cfgPares, mosaico } from "../components/mosaic.js";
import { renderSide, renderTop, viewTitle } from "../components/nav.js";
import { BUSCA, aplicarBuscas } from "../components/search-box.js";
import { $, $$, COARSE, ic } from "../helpers/format.js";
import { viewCats } from "../screens/categories.js";
import { drawArea, loadUsoGraf, viewCharts } from "../screens/charts.js";
import { confSai, viewConferir } from "../screens/check-room.js";
import { viewCons } from "../screens/consumables.js";
import { viewBens } from "../screens/goods.js";
import { avisoDados, conferirLista, conferirLuz, conferirPilhas, pintaConta, viewHome } from "../screens/home.js";
import { showItemSheet } from "../screens/item-sheet.js";
import { viewAmados } from "../screens/loved-and-hated.js";
import { loadNovidadesVersao, viewAbout, viewMenu } from "../screens/more.js";
import { failedReceipts, viewReport } from "../screens/report.js";
import { loadPesq, viewPesq } from "../screens/research.js";
import { viewRoom, viewRooms, zonaAqui } from "../screens/room.js";
import { viewVendas } from "../screens/sales.js";
import { SEL_ROOM, SEL_TELA, setSEL, viewSearch } from "../screens/search.js";
import { viewData } from "../screens/settings-data.js";
import { setCadaOutro } from "../screens/settings-news.js";
import { loadDataPanels, loadExtApis } from "../screens/settings.js";
import { desenhar, html, keyed } from "../shared/lit.js";
import { marcarAbas } from "../shared/tab-edges.js";
import { setSlideFrom, slideFrom } from "./events-input.js";
import { base, hashOf, parseHash, scrollMemo, setRendered, sheet } from "./router.js";
import { D, S, eBusca, firstHome, focusSearch, setFirstHome, setFocusSearch } from "./state.js";

function screenTemplate() {
  try {
    if (base.name !== SEL_TELA || (base.name === "room" && (base.id !== SEL_ROOM || base.conferir))) setSEL(null); // A seleção é da tela onde começou (o Buscar ou os Consumíveis)
    switch (S.naoAbriu && !/^(menu|data|about)$/.test(base.name) ? "sem-dados" : base.name) {
      case "sem-dados": return avisoDados();
      case "room": return base.conferir ? viewConferir(base.id) : viewRoom(base.id, zonaAqui());
      case "search": case "itens": return viewSearch(base.q, base.name === "itens");
      case "report": return viewReport();
      case "rooms": return viewRooms();
      case "menu": return viewMenu();
      case "news": return viewPesq();
      case "cats": return html`<div class="mscreen cats">${viewCats()}</div>`;
      case "charts": return viewCharts();
      case "bens": return viewBens();
      case "cons": return viewCons();
      case "vendas": return viewVendas();
      case "amados": return viewAmados();
      case "data": return viewData();
      case "about": return viewAbout();
      default: return viewHome();
    }
  } catch (e) {
    console.error(e);
    return html`<div class="empty"><h2>Algo deu errado nesta tela</h2><p>Recarregue a página para tentar de novo.</p><div class="acts"><a class="btn" href="#/">${ic("home")}Voltar ao início</a></div></div>`;
  }
}
/* Cada ida a uma tela nasce de novo (o número dela); a mesma tela, desenhada de novo, só muda o que mudou. */
let viewId = 0;
export const paintScreen = () => desenhar(keyed(viewId, screenTemplate()), $("#view"));
export function renderView(navigated) {
  const key = hashOf(base);
  const focus = navigated ? null : captureFocus();
  const y = window.scrollY;
  if (navigated) { for (const k of Object.keys(BUSCA)) delete BUSCA[k]; setCadaOutro(""); confSai(); failedReceipts.clear(); } // a busca (e o Outro sem número) é da tela de onde se saiu
  if (navigated) viewId++;
  paintScreen();
  setRendered(key);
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
export function refreshAll() { if (S.loaded) renderView(false); if (sheet) { const it = D.itemById.get(parseHash().id); if (it) showItemSheet(it); } }
// o foco do teclado, que a tela redesenhada perderia: o campo (com o cursor) e o botão de uma linha (o − e o + de um consumível redesenham
// a cada toque). Num cartão do Agora, a linha que saiu passa o foco à seguinte
export function captureFocus() {
  const a = document.activeElement;
  if (!a || !a.dataset || !$("#view").contains(a)) return null;
  if (a.dataset.input) return { key: a.dataset.input, start: a.selectionStart, end: a.selectionEnd };
  const li = a.closest(".ilist > li, .nlist > li"), sec = li && li.closest("section.sec[id]");
  return li ? { act: a.dataset.act || "", id: a.dataset.id || "", v: a.dataset.v || "", sec: sec ? sec.id : "", n: [...li.parentElement.children].indexOf(li) } : null;
}
export function restoreFocus(f) {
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
    setFirstHome(false);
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
    setFocusSearch(false);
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
    setSlideFrom(0);
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches && $("#view").animate) {
      $("#view").animate([{ opacity: 0, transform: `translateX(${dir > 0 ? 40 : -40}px)` }, { opacity: 1, transform: "none" }], { duration: 280, easing: "cubic-bezier(0.2, 0.8, 0.2, 1)" });
    }
  }
}
