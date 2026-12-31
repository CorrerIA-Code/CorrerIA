/* A casca: a página em volta de cada app do site, no lugar da do Home Assistant. Os apps já esperam por ela: o <home-assistant> com
   quem é a pessoa e o tema, o resto do endereço por mensagem (home-assistant/properties) e o location-changed para abrir outro app.
   Aqui o endereço é /correria/<app>, e a lista de apps fica dentro de cada app (window.correriaSite). */
import { NO_APP, toApp, whenApp } from "./android-app.js";
import { shellUi, ofShell, ofPanel } from "./addresses.js";
import { ICON_SET } from "./icons.js";
import { onOpen, check } from "./receive-notices.js";

const D = JSON.parse(document.getElementById("dados").textContent);
const darkTone = matchMedia("(prefers-color-scheme: dark)");
const ha = document.querySelector("home-assistant");
/* A demonstração solta (demo/build.py) abre de qualquer pasta, sem servidor: o endereço de cada lugar vai depois do #. */
const PAGE = location.pathname;
const here = () => (D.solta && location.pathname === PAGE ? location.hash.slice(1) || shellUi("correria") : location.pathname + location.search + location.hash);
const path = () => here().replace(/[?#].*/, "");
const by = (u, state = null, swap = false) => history[swap ? "replaceState" : "pushState"](state, "", D.solta ? `${PAGE}#${u}` : u);
// o que o servidor manda entra na página como endereço e como texto, nunca como marcação
const esc = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const safeUrl = (u) => encodeURI(decodeURI(u));
const ACCOUNT = D.solta ? new URL("sobre.html", document.baseURI).href : `${D.site}/conta`;
let board = null, dialog = null, current = "", correct = here();

function themeName() {
  ha.hass = { user: { id: D.pessoa.id, name: D.pessoa.nome, is_admin: D.pessoa.admin, is_owner: false }, themes: { darkMode: darkTone.matches }, language: "pt-BR" };
}

function doSend() {
  if (!board || !board.contentWindow) return;
  const c = ofShell(path()) || { resto: "" };
  board.contentWindow.postMessage({ type: "home-assistant/properties", narrow: innerWidth < 870, route: { prefix: shellUi(current), path: c.resto } }, location.origin);
}

/** O endereço mudou: o app dele no quadro (o mesmo app só recebe o resto do endereço). */
function lookAt() {
  if (dialog) close();
  const today = ofPanel(here());
  if (today) by(today, history.state, true); // um link ou um atalho de antes
  const c = ofShell(path());
  const app = c && D.apps.find((a) => a.id === c.id);
  if (!app) return noApp(c);
  correct = here();
  if (app.id === current && board) return doSend();
  current = app.id;
  document.title = app.nome;
  const newItem = document.createElement("iframe");
  newItem.title = app.nome;
  newItem.allow = "camera; microphone; geolocation; clipboard-read; clipboard-write; fullscreen; autoplay; display-capture; screen-wake-lock; web-share";
  newItem.allowFullscreen = true;
  newItem.src = safeUrl(app.tela);
  newItem.addEventListener("load", () => newItem.contentWindow && newItem.contentWindow.focus());
  document.querySelector(".notice-site")?.remove();
  if (board) board.replaceWith(newItem);
  else document.body.append(newItem);
  board = newItem;
  window.correriaSite.atual = current;
}

function noApp(c) {
  // o CorrerIA pode estar fechado para a pessoa: o começo é o primeiro app que ela abre
  if (c && c.id === "correria" && !c.resto && D.apps.length) {
    by(shellUi(D.apps[0].id), null, true);
    return lookAt();
  }
  if (board) board.remove();
  board = null;
  current = "";
  document.querySelector(".notice-site")?.remove();
  const m = document.createElement("main");
  m.className = "box notice-site";
  m.innerHTML = '<h1></h1><p></p><a class="btn"></a>';
  m.querySelector("h1").textContent = "Este módulo não está liberado para você";
  m.querySelector("p").textContent = "Peça a quem administra para liberar, nas Opções do módulo.";
  const a = m.querySelector("a");
  a.textContent = D.apps.length ? `Abrir o ${D.apps[0].nome}` : "A sua conta";
  a.href = safeUrl(D.apps.length ? D.apps[0].endereco : ACCOUNT);
  document.body.append(m);
}

/** A lista de apps, por cima da tela: o nome do app no alto, no celular, e a barra lateral recolhida, no computador. */
function choose() {
  if (dialog) return;
  dialog = document.createElement("div");
  dialog.className = "backdrop";
  dialog.innerHTML = `<div class="page-sheet" role="dialog" aria-modal="true" aria-labelledby="apps-t"><header><h2 id="apps-t">Módulos</h2><button type="button" class="round" data-fecha tabindex="-1" aria-label="Fechar" title="Fechar"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg></button></header>
    <nav class="apps" aria-label="Módulos"></nav><a class="btn" href="${esc(safeUrl(ACCOUNT))}"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/></svg><span></span></a>${D.pessoa.admin && !D.demo ? `<a class="btn" href="/correria/admin"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 5H3"/><path d="M12 19H3"/><path d="M14 3v4"/><path d="M16 17v4"/><path d="M21 12h-9"/><path d="M21 19h-5"/><path d="M21 5h-7"/><path d="M8 10v4"/><path d="M8 12H3"/></svg>Administrar o site</a>` : ""}</div>`;
  dialog.querySelector("a.btn span").textContent = D.solta ? "Sobre a demonstração" : "A sua conta";
  dialog.querySelector(".apps").innerHTML = D.apps.map((a) => `<a class="app" href="${esc(safeUrl(a.endereco))}" data-app="${esc(a.id)}"${a.id === current ? ' aria-current="page"' : ""}>${ICON_SET[a.id]}<span>${esc(a.nome)}</span></a>`).join("");
  dialog.addEventListener("click", (e) => {
    const a = e.target.closest("[data-app]");
    if (a && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
      e.preventDefault();
      history.back(); // o passo da janela sai do histórico antes de o outro app entrar
      after = () => window.correriaSite.abrir(a.dataset.app);
    } else if (e.target === dialog || e.target.closest("[data-fecha]")) history.back();
  });
  dialog.addEventListener("keydown", (e) => {
    if (e.key === "Escape") history.back();
    const src = [...dialog.querySelectorAll("[data-app], a.btn")], i = src.indexOf(document.activeElement);
    const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 2, ArrowUp: -2 }[e.key];
    if (step && i >= 0) {
      e.preventDefault();
      src[Math.max(0, Math.min(src.length - 1, i + step))].focus();
    } else if (e.key === "Tab") {
      e.preventDefault(); // o foco fica na janela
      src[(i + (e.shiftKey ? src.length - 1 : 1)) % src.length].focus();
    }
  });
  document.body.append(dialog);
  history.pushState({ janela: true }, ""); // o Voltar do celular fecha a janela, e o app fica
  (dialog.querySelector("[aria-current]") || dialog.querySelector("a")).focus({ focusVisible: false });
}

let after = null;
function close() {
  dialog.remove();
  dialog = null;
  if (board && board.contentWindow) board.contentWindow.focus();
}

/** Um app mudou o endereço daqui (pushState): outro app, um lugar do mesmo app ou uma página do Home Assistant. */
function changed() {
  const newItem = here(), u = ofPanel(newItem);
  if (u) by(u, history.state, true);
  else if (!ofShell(path())) {
    by(correct, history.state, true);
    if (D.ha) window.open(D.ha + newItem, "_blank", "noopener");
    return;
  }
  lookAt();
}

window.correriaSite = {
  base: D.base, // "ha" ou "site": de onde vêm as pessoas, as listas e as agendas
  aparelhos: D.aparelhos, // as luzes, os sensores e o medidor do Home Assistant estão ligados
  apps: D.apps.map(({ id, nome: name, endereco: address }) => ({ id, nome: name, endereco: address, icone: ICON_SET[id] })),
  pessoa: D.pessoa.nome,
  admin: D.pessoa.admin,
  conta: ACCOUNT,
  atual: "",
  escolher: choose,
  abrir(id) {
    if (dialog) close();
    // o app em que a pessoa já está volta ao começo
    if (id === current && board) {
      board.remove();
      board = null;
    }
    if (here().replace(/#.*/, "") !== shellUi(id)) by(shellUi(id));
    lookAt();
  },
};

window.addEventListener("message", (e) => {
  if (!board || e.source !== board.contentWindow || e.origin !== location.origin || !e.data) return;
  if (e.data.type === "home-assistant/subscribe-properties") doSend();
});
window.addEventListener("location-changed", changed);
window.addEventListener("popstate", () => {
  const make = after;
  after = null;
  if (dialog) close();
  else lookAt();
  if (make) make();
});
darkTone.addEventListener("change", () => {
  themeName();
  doSend();
});
/** O toque num aviso com o site aberto: o lugar abre aqui mesmo. */
onOpen((place) => {
  if (place.startsWith(`${D.site}/`) || !ofShell(place.replace(/[?#].*/, ""))) return location.assign(place); // uma página do próprio site
  if (dialog) close();
  if (location.pathname + location.search + location.hash !== place) history.pushState(null, "", place);
  lookAt();
});

/** A foto ou o PDF que a pessoa compartilhou com o aplicativo vai para a Conversa do CorrerIA, como um arquivo colado nela. */
async function shared() {
  const { arquivos: files } = await toApp("compartilhado");
  if (!files.length) return;
  const box = () => current === "correria" && board.contentDocument && board.contentDocument.querySelector("#ch-txt:not(:disabled)");
  // Com a Conversa já à vista, o arquivo vai nela: abrir de novo recarregaria o quadro, e o que estava escrito se perderia
  if (box()) {
    if (dialog) close();
  } else if (D.apps.some((a) => a.id === "correria")) window.correriaSite.abrir("correria");
  for (let i = 0; i < 100 && !box(); i++) await new Promise((ok) => setTimeout(ok, 100));
  if (!box()) return toApp("dizer", { texto: "Para mandar uma foto ou um PDF, ligue o Usar IA no CorrerIA." });
  const v = new DataTransfer();
  for (const a of files) v.items.add(new File([Uint8Array.from(atob(a.dados), (c) => c.charCodeAt(0))], a.nome, { type: a.tipo }));
  board.contentDocument.dispatchEvent(new board.contentWindow.ClipboardEvent("paste", { clipboardData: v, bubbles: true, cancelable: true }));
}
if (NO_APP && !D.demo) {
  whenApp("compartilhado", shared);
  shared();
}
if (!D.demo) check(D.pessoa.id, D.base === "ha" || !!D.aparelhos, D.base === "ha").catch((e) => console.warn("Avisos:", e.message));
themeName();
lookAt();
