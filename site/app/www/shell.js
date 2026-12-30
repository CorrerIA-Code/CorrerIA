/* A casca: a página em volta de cada app do site, no lugar da do Home Assistant. Os apps já esperam por ela: o <home-assistant> com
   quem é a pessoa e o tema, o resto do endereço por mensagem (home-assistant/properties) e o location-changed para abrir outro app.
   Aqui o endereço é /correria/<app>, e a lista de apps fica dentro de cada app (window.correriaSite). */
import { NO_APP, aoApp, quandoApp } from "./android-app.js";
import { casca, daCasca, doPainel } from "./addresses.js";
import { ICONES } from "./icons.js";
import { aoAbrir, conferir } from "./receive-notices.js";

const D = JSON.parse(document.getElementById("dados").textContent);
const escuro = matchMedia("(prefers-color-scheme: dark)");
const ha = document.querySelector("home-assistant");
/* A demonstração solta (demo/build.py) abre de qualquer pasta, sem servidor: o endereço de cada lugar vai depois do #. */
const PAGINA = location.pathname;
const aqui = () => (D.solta && location.pathname === PAGINA ? location.hash.slice(1) || casca("correria") : location.pathname + location.search + location.hash);
const caminho = () => aqui().replace(/[?#].*/, "");
const por = (u, estado = null, troca = false) => history[troca ? "replaceState" : "pushState"](estado, "", D.solta ? `${PAGINA}#${u}` : u);
// o que o servidor manda entra na página como endereço e como texto, nunca como marcação
const esc = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const safeUrl = (u) => encodeURI(decodeURI(u));
const CONTA = D.solta ? new URL("sobre.html", document.baseURI).href : `${D.site}/conta`;
let quadro = null, janela = null, atual = "", certo = aqui();

function tema() {
  ha.hass = { user: { id: D.pessoa.id, name: D.pessoa.nome, is_admin: D.pessoa.admin, is_owner: false }, themes: { darkMode: escuro.matches }, language: "pt-BR" };
}

function mandar() {
  if (!quadro || !quadro.contentWindow) return;
  const c = daCasca(caminho()) || { resto: "" };
  quadro.contentWindow.postMessage({ type: "home-assistant/properties", narrow: innerWidth < 870, route: { prefix: casca(atual), path: c.resto } }, location.origin);
}

/** O endereço mudou: o app dele no quadro (o mesmo app só recebe o resto do endereço). */
function olhar() {
  if (janela) fechar();
  const today = doPainel(aqui());
  if (today) por(today, history.state, true); // um link ou um atalho de antes
  const c = daCasca(caminho());
  const app = c && D.apps.find((a) => a.id === c.id);
  if (!app) return semApp(c);
  certo = aqui();
  if (app.id === atual && quadro) return mandar();
  atual = app.id;
  document.title = app.nome;
  const novo = document.createElement("iframe");
  novo.title = app.nome;
  novo.allow = "camera; microphone; geolocation; clipboard-read; clipboard-write; fullscreen; autoplay; display-capture; screen-wake-lock; web-share";
  novo.allowFullscreen = true;
  novo.src = safeUrl(app.tela);
  novo.addEventListener("load", () => novo.contentWindow && novo.contentWindow.focus());
  document.querySelector(".aviso-site")?.remove();
  if (quadro) quadro.replaceWith(novo);
  else document.body.append(novo);
  quadro = novo;
  window.correriaSite.atual = atual;
}

function semApp(c) {
  // o CorrerIA pode estar fechado para a pessoa: o começo é o primeiro app que ela abre
  if (c && c.id === "correria" && !c.resto && D.apps.length) {
    por(casca(D.apps[0].id), null, true);
    return olhar();
  }
  if (quadro) quadro.remove();
  quadro = null;
  atual = "";
  document.querySelector(".aviso-site")?.remove();
  const m = document.createElement("main");
  m.className = "caixa aviso-site";
  m.innerHTML = '<h1></h1><p></p><a class="btn"></a>';
  m.querySelector("h1").textContent = "Este módulo não está liberado para você";
  m.querySelector("p").textContent = "Peça a quem administra para liberar, nas Opções do módulo.";
  const a = m.querySelector("a");
  a.textContent = D.apps.length ? `Abrir o ${D.apps[0].nome}` : "A sua conta";
  a.href = safeUrl(D.apps.length ? D.apps[0].endereco : CONTA);
  document.body.append(m);
}

/** A lista de apps, por cima da tela: o nome do app no alto, no celular, e a barra lateral recolhida, no computador. */
function escolher() {
  if (janela) return;
  janela = document.createElement("div");
  janela.className = "fundo";
  janela.innerHTML = `<div class="folha" role="dialog" aria-modal="true" aria-labelledby="apps-t"><header><h2 id="apps-t">Módulos</h2><button type="button" class="redondo" data-fecha tabindex="-1" aria-label="Fechar" title="Fechar"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg></button></header>
    <nav class="apps" aria-label="Módulos"></nav><a class="btn" href="${esc(safeUrl(CONTA))}"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/></svg><span></span></a>${D.pessoa.admin && !D.demo ? `<a class="btn" href="/correria/admin"><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 5H3"/><path d="M12 19H3"/><path d="M14 3v4"/><path d="M16 17v4"/><path d="M21 12h-9"/><path d="M21 19h-5"/><path d="M21 5h-7"/><path d="M8 10v4"/><path d="M8 12H3"/></svg>Administrar o site</a>` : ""}</div>`;
  janela.querySelector("a.btn span").textContent = D.solta ? "Sobre a demonstração" : "A sua conta";
  janela.querySelector(".apps").innerHTML = D.apps.map((a) => `<a class="app" href="${esc(safeUrl(a.endereco))}" data-app="${esc(a.id)}"${a.id === atual ? ' aria-current="page"' : ""}>${ICONES[a.id]}<span>${esc(a.nome)}</span></a>`).join("");
  janela.addEventListener("click", (e) => {
    const a = e.target.closest("[data-app]");
    if (a && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
      e.preventDefault();
      history.back(); // o passo da janela sai do histórico antes de o outro app entrar
      depois = () => window.correriaSite.abrir(a.dataset.app);
    } else if (e.target === janela || e.target.closest("[data-fecha]")) history.back();
  });
  janela.addEventListener("keydown", (e) => {
    if (e.key === "Escape") history.back();
    const de = [...janela.querySelectorAll("[data-app], a.btn")], i = de.indexOf(document.activeElement);
    const passo = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 2, ArrowUp: -2 }[e.key];
    if (passo && i >= 0) {
      e.preventDefault();
      de[Math.max(0, Math.min(de.length - 1, i + passo))].focus();
    } else if (e.key === "Tab") {
      e.preventDefault(); // o foco fica na janela
      de[(i + (e.shiftKey ? de.length - 1 : 1)) % de.length].focus();
    }
  });
  document.body.append(janela);
  history.pushState({ janela: true }, ""); // o Voltar do celular fecha a janela, e o app fica
  (janela.querySelector("[aria-current]") || janela.querySelector("a")).focus({ focusVisible: false });
}

let depois = null;
function fechar() {
  janela.remove();
  janela = null;
  if (quadro && quadro.contentWindow) quadro.contentWindow.focus();
}

/** Um app mudou o endereço daqui (pushState): outro app, um lugar do mesmo app ou uma página do Home Assistant. */
function mudou() {
  const novo = aqui(), u = doPainel(novo);
  if (u) por(u, history.state, true);
  else if (!daCasca(caminho())) {
    por(certo, history.state, true);
    if (D.ha) window.open(D.ha + novo, "_blank", "noopener");
    return;
  }
  olhar();
}

window.correriaSite = {
  base: D.base, // "ha" ou "site": de onde vêm as pessoas, as listas e as agendas
  aparelhos: D.aparelhos, // as luzes, os sensores e o medidor do Home Assistant estão ligados
  apps: D.apps.map(({ id, nome, endereco }) => ({ id, nome, endereco, icone: ICONES[id] })),
  pessoa: D.pessoa.nome,
  admin: D.pessoa.admin,
  conta: CONTA,
  atual: "",
  escolher,
  abrir(id) {
    if (janela) fechar();
    // o app em que a pessoa já está volta ao começo
    if (id === atual && quadro) {
      quadro.remove();
      quadro = null;
    }
    if (aqui().replace(/#.*/, "") !== casca(id)) por(casca(id));
    olhar();
  },
};

window.addEventListener("message", (e) => {
  if (!quadro || e.source !== quadro.contentWindow || e.origin !== location.origin || !e.data) return;
  if (e.data.type === "home-assistant/subscribe-properties") mandar();
});
window.addEventListener("location-changed", mudou);
window.addEventListener("popstate", () => {
  const fazer = depois;
  depois = null;
  if (janela) fechar();
  else olhar();
  if (fazer) fazer();
});
escuro.addEventListener("change", () => {
  tema();
  mandar();
});
/** O toque num aviso com o site aberto: o lugar abre aqui mesmo. */
aoAbrir((lugar) => {
  if (lugar.startsWith(`${D.site}/`) || !daCasca(lugar.replace(/[?#].*/, ""))) return location.assign(lugar); // uma página do próprio site
  if (janela) fechar();
  if (location.pathname + location.search + location.hash !== lugar) history.pushState(null, "", lugar);
  olhar();
});

/** A foto ou o PDF que a pessoa compartilhou com o aplicativo vai para a Conversa do CorrerIA, como um arquivo colado nela. */
async function compartilhado() {
  const { arquivos } = await aoApp("compartilhado");
  if (!arquivos.length) return;
  const caixa = () => atual === "correria" && quadro.contentDocument && quadro.contentDocument.querySelector("#ch-txt:not(:disabled)");
  if (D.apps.some((a) => a.id === "correria")) window.correriaSite.abrir("correria");
  for (let i = 0; i < 100 && !caixa(); i++) await new Promise((ok) => setTimeout(ok, 100));
  if (!caixa()) return aoApp("dizer", { texto: "Para mandar uma foto ou um PDF, ligue o Usar IA no CorrerIA." });
  const v = new DataTransfer();
  for (const a of arquivos) v.items.add(new File([Uint8Array.from(atob(a.dados), (c) => c.charCodeAt(0))], a.nome, { type: a.tipo }));
  quadro.contentDocument.dispatchEvent(new quadro.contentWindow.ClipboardEvent("paste", { clipboardData: v, bubbles: true, cancelable: true }));
}
if (NO_APP && !D.demo) {
  quandoApp("compartilhado", compartilhado);
  compartilhado();
}
if (!D.demo) conferir(D.pessoa.id, D.base === "ha" || !!D.aparelhos, D.base === "ha").catch((e) => console.warn("Avisos:", e.message));
tema();
olhar();
