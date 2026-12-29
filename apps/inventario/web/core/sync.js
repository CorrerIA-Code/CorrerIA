/* O endereço que o Home Assistant passa, as mudanças dos outros aparelhos e a volta da conexão. */
import { API, loadData } from "../api/server.js";
import { correriaUsoTxt } from "../components/ai-usage.js";
import { stack } from "../components/fields.js";
import { nav } from "../components/nav.js";
import { toast } from "../components/toast.js";
import { loadVoice } from "../components/voice.js";
import { $, $$, PREVIEW, ic, norm } from "../helpers/format.js";
import { abrirCaminho } from "../screens/chat.js";
import { confVolta } from "../screens/check-room.js";
import { conferirLista, conferirLuz, conferirPilhas, contaDia, emptyMark, pintaAgora, poeNotas, usaPend } from "../screens/home.js";
import { zonaDe } from "../screens/room.js";
import { caminhoDoHA } from "../shared/home-assistant.js";
import { desenhar, html } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { JANELA } from "../shared/window-mode.js";
import { refreshAll } from "./render.js";
import { hashOf, onRoute } from "./router.js";
import { abrirJanelaNovo, novoDe } from "./add-window.js";
import { D, S, consOn } from "./state.js";

// No Home Assistant, o painel do app (/app/<app>/novidades, o link do aviso) passa o resto do endereço por mensagem: o aviso das novidades abre
// direto nelas. Cada endereço conta uma vez (a mesma mensagem volta quando a largura muda). /consumiveis e /comodo/<nome ou id> (o link de uma ronda
// do CorrerIA): a tela dos consumíveis ou a do cômodo. Antes de os dados chegarem, espera por eles, o tempo que for: com o app fora do ar, o link
// abre depois do Tentar de novo (parava em 15 s, e abria o Agora). Vale o último link que chegou.
let haVez = null;
function haOpen(p) {
  clearTimeout(haVez);
  if (!S.loaded) { haVez = setTimeout(() => haOpen(p), 300); return; }
  const nv = /^\/novo\/([a-z_]+)$/.exec(p);
  // O Adicionar do CorrerIA sem o endereço da janela: a tela do tipo atrás e a janela aberta, com a entrada de sempre
  if (nv) {
    const n = novoDe(nv[1]);
    if (!n) return;
    // a janela abre depois que a tela de trás mudou (o onRoute do hashchange), para a entrada dela ficar por cima
    if (location.hash === n[0]) n[2]();
    else { window.addEventListener("hashchange", () => setTimeout(n[2], 0), { once: true }); nav(n[0]); }
    return;
  }
  const z = /^(\/comodo\/.+?)\/zona\/(.+)$/.exec(p), m = /^\/comodo\/(.+)$/.exec(z ? z[1] : p); // E a zona (a etiqueta)
  if (p === "/agora") { nav("#/"); return; } // O aviso de mais de uma garantia
  // Com os consumíveis desligados, o link deles fica onde estava (desde a 1.128.0 caía na rota geral e abria o Mais)
  if (p === "/consumiveis") { if (consOn()) nav("#/consumiveis"); }
  else if (m) {
    let alvo = m[1];
    try { alvo = decodeURIComponent(alvo); } catch { /* fica como veio */ }
    const r = D.rooms.find((x) => x.id === alvo) || D.rooms.find((x) => norm(x.name).trim() === norm(alvo).trim());
    if (r) {
      let nome = z ? z[2] : "";
      try { nome = decodeURIComponent(nome); } catch { /* fica como veio */ }
      const zona = zonaDe(r.id, nome);
      nav(hashOf({ name: "room", id: r.id, q: zona ? { zona } : {} }));
      if (z && !zona) toast(`A zona «${nome}» não tem itens. Este é o cômodo todo.`);
    } else toast("Este cômodo não existe mais.", { error: true });
  }
  else if (p.startsWith("/ir/")) { // O Abrir da Conversa do CorrerIA
    try { abrirCaminho(p.slice(4)); } catch { /* um endereço quebrado */ }
  }
  // As telas da barra lateral (a aba nova do botão do meio do mouse): o resto do endereço é a rota da tela. A página de um item (/i/<id>, o
  // aviso de um recall)
  else if (/^\/([ci]\/[^/]+|[a-z]+(\/[a-z]+)?)$/.test(p)) nav(`#${p}`);
}
if (window.INV_TESTE === true) window.__haOpen = haOpen; // só nos testes
// Na janela do CorrerIA, o caminho é dele
if (!PREVIEW && !JANELA) caminhoDoHA((p) => (p === "/novidades" || p === "/pesquisas" ? nav(`#${p}`) : haOpen(p)));

// atualização quando outro aparelho mexer no inventário
export async function checkRev() {
  if (document.hidden || !S.loaded || PREVIEW) return;
  if (contaDia && contaDia !== new Date().toDateString()) pintaAgora(); // Virou o dia com a tela aberta
  conferirLista();
  conferirPilhas();
  conferirLuz();
  try {
    const desde = Date.now(), r = await API.get("api/rev");
    if (r && usaPend("novas", r.novas, desde)) pintaAgora(); // A conferência sozinha achou uma, ou outro aparelho leu
    if (r) poeNotas(r.notas, desde); // outro aparelho leu, lançou ou dispensou uma nota
    if (r && "correria_uso" in r) { // o CorrerIA leu algo (uma leitura não muda a rev): a linha de Integrações diz quando
      S.correriaUso = r.correria_uso || null;
      const el = $('#view [data-slot="correria-uso"]');
      if (el) el.textContent = correriaUsoTxt();
    }
    if (r && (r.rev !== S.rev || (r.nao_abriu === true) !== S.naoAbriu || (r.voltou || "") !== S.voltou)) { // E o aviso dos dados
      if (stack.some((m) => !m.routed)) { S.stale = true; return; }
      await loadData();
      refreshAll();
    }
  } catch { /* tenta de novo depois */ }
}
setInterval(checkRev, 30000);
document.addEventListener("visibilitychange", checkRev);
// O que não carregou por falta de conexão carrega sozinho na volta: a cada 5 segundos, com a tela à vista, e quando o aparelho diz que a rede
// voltou. É o toque no Tentar de novo (na tela, um só: ele refaz todos os cartões). Se o app responde e o cartão não carrega mesmo assim, a espera
// dobra a cada vez, até um minuto. Com algo escrito num campo da tela e ainda não salvo (uma chave das Integrações), espera o toque: refazer os
// cartões apagaria o que a pessoa escreveu
const VOLTA = { passo: 5, quando: 0 };
const porSalvar = () => $$("#view :is(input[type=text], input[type=password], input[type=number], textarea)").some((c) => c.value !== c.defaultValue);
async function conferirVolta(e) {
  const quais = () => [!porSalvar() && $("#view [data-volta] .btn"), ...$$("dialog [data-volta] .btn")].filter((b) => b && !b.disabled);
  if (document.hidden || !quais().length || (!e && Date.now() < VOLTA.quando)) return;
  try { await API.get("api/rev"); } catch { VOLTA.passo = 5; return; }
  VOLTA.passo = Math.min(VOLTA.passo * 2, 60);
  VOLTA.quando = Date.now() + VOLTA.passo * 1000;
  quais().forEach((b) => b.click());
}
setInterval(conferirVolta, 5000);
window.addEventListener("online", conferirVolta);

// ------------------------------------------------------------------ início
// retry: o toque da pessoa no Tentar de novo (o que tenta sozinho deixa o aviso na tela)
export async function boot(retry = false) {
  const view = $("#view");
  if (retry) { desenhar("", view); opening(true); }
  try {
    await loadData();
  } catch (e) {
    desenhar(html`<div class="empty" ?data-volta=${e.semRede}>${emptyMark()}<h2>${e.semRede ? e.curto : "Não consegui abrir o inventário"}</h2>${e.semRede ? "" : html`<p>${e.message}</p>`}<div class="acts"><button type="button" class="btn" data-act="retry">${ic("refresh")}Tentar de novo</button></div></div>`, view);
    return;
  } finally {
    opening(false);
  }
  if (JANELA) { abrirJanelaNovo(); return; } // Só a janela de cadastro, sem a tela atrás
  confVolta();
  onRoute();
  loadVoice();
}
