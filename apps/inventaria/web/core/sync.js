/* O endereço que o Home Assistant passa, as mudanças dos outros aparelhos e a volta da conexão. */
import { API, loadData } from "../api/server.js";
import { correriaUsageTxt } from "../components/ai-usage.js";
import { stack } from "../components/fields.js";
import { nav } from "../components/nav.js";
import { toast } from "../components/toast.js";
import { loadVoice } from "../components/voice.js";
import { $, $$, PREVIEW, ic, norm } from "../helpers/format.js";
import { openPath } from "../screens/chat.js";
import { confReturn } from "../screens/check-room.js";
import { checkList, checkElectricity, checkBatteries, dayCount, emptyMark, renderNow, putNotes, usesPend } from "../screens/home.js";
import { zoneOf } from "../screens/room.js";
import { haPath } from "../shared/home-assistant.js";
import { draw, html } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { DIALOG } from "../shared/window-mode.js";
import { refreshAll } from "./render.js";
import { hashOf, onRoute } from "./router.js";
import { openNewDialog, newItemOf } from "./add-window.js";
import { D, S, consOn } from "./state.js";

// No Home Assistant, o painel do app (/app/<app>/novidades, o link do aviso) passa o resto do endereço por mensagem: o aviso das novidades abre
// direto nelas. Cada endereço conta uma vez (a mesma mensagem volta quando a largura muda). /consumiveis e /comodo/<nome ou id> (o link de uma ronda
// do CorrerIA): a tela dos consumíveis ou a do cômodo. Antes de os dados chegarem, espera por eles, o tempo que for: com o app fora do ar, o link
// abre depois do Tentar de novo (parava em 15 s, e abria o Agora). Vale o último link que chegou.
let haTimer = null;
function haOpen(p) {
  clearTimeout(haTimer);
  if (!S.loaded) { haTimer = setTimeout(() => haOpen(p), 300); return; }
  const nv = /^\/novo\/([a-z_]+)$/.exec(p);
  // O Adicionar do CorrerIA sem o endereço da janela: a tela do tipo atrás e a janela aberta, com a entrada de sempre
  if (nv) {
    const n = newItemOf(nv[1]);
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
    let target = m[1];
    try { target = decodeURIComponent(target); } catch { /* fica como veio */ }
    const r = D.rooms.find((x) => x.id === target) || D.rooms.find((x) => norm(x.name).trim() === norm(target).trim());
    if (r) {
      let name = z ? z[2] : "";
      try { name = decodeURIComponent(name); } catch { /* fica como veio */ }
      const zone = zoneOf(r.id, name);
      nav(hashOf({ name: "room", id: r.id, q: zone ? { zona: zone } : {} }));
      if (z && !zone) toast(`A zona «${name}» não tem itens. Este é o cômodo todo.`);
    } else toast("Este cômodo não existe mais.", { error: true });
  }
  else if (p.startsWith("/ir/")) { // O Abrir da Conversa do CorrerIA
    try { openPath(p.slice(4)); } catch { /* um endereço quebrado */ }
  }
  // As telas da barra lateral (a aba nova do botão do meio do mouse): o resto do endereço é a rota da tela. A página de um item (/i/<id>, o
  // aviso de um recall)
  else if (/^\/([ci]\/[^/]+|[a-z]+(\/[a-z]+)?)$/.test(p)) nav(`#${p}`);
}
if (window.INV_TESTE === true) window.__haOpen = haOpen; // só nos testes
// Na janela do CorrerIA, o caminho é dele
if (!PREVIEW && !DIALOG) haPath((p) => (p === "/novidades" || p === "/pesquisas" ? nav(`#${p}`) : haOpen(p)));

// atualização quando outro aparelho mexer no inventário
export async function checkRev() {
  if (document.hidden || !S.loaded || PREVIEW) return;
  if (dayCount && dayCount !== new Date().toDateString()) renderNow(); // Virou o dia com a tela aberta
  checkList();
  checkBatteries();
  checkElectricity();
  try {
    const since = Date.now(), r = await API.get("api/rev");
    if (r && usesPend("novas", r.novas, since)) renderNow(); // A conferência sozinha achou uma, ou outro aparelho leu
    if (r) putNotes(r.notas, since); // outro aparelho leu, lançou ou dispensou uma nota
    if (r && "correria_uso" in r) { // o CorrerIA leu algo (uma leitura não muda a rev): a linha de Integrações diz quando
      S.correriaUso = r.correria_uso || null;
      const el = $('#view [data-slot="correria-uso"]');
      if (el) el.textContent = correriaUsageTxt();
    }
    if (r && (r.rev !== S.rev || (r.nao_abriu === true) !== S.naoAbriu || (r.voltou || "") !== S.voltou)) { // E o aviso dos dados
      if (stack.some((m) => !m.routed) || unsaved()) { S.stale = true; return; } // Com uma janela aberta, ou algo escrito e ainda não salvo na tela, espera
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
const RETURN = { passo: 5, quando: 0 };
const unsaved = () => $$("#view :is(input[type=text], input[type=password], input[type=number], textarea)").some((c) => c.value !== c.defaultValue);
async function checkReturn(e) {
  const whichOnes = () => [!unsaved() && $("#view [data-volta] .btn"), ...$$("dialog [data-volta] .btn")].filter((b) => b && !b.disabled);
  if (document.hidden || !whichOnes().length || (!e && Date.now() < RETURN.quando)) return;
  try { await API.get("api/rev"); } catch { RETURN.passo = 5; return; }
  RETURN.passo = Math.min(RETURN.passo * 2, 60);
  RETURN.quando = Date.now() + RETURN.passo * 1000;
  whichOnes().forEach((b) => b.click());
}
setInterval(checkReturn, 5000);
window.addEventListener("online", checkReturn);

// ------------------------------------------------------------------ início
// retry: o toque da pessoa no Tentar de novo (o que tenta sozinho deixa o aviso na tela)
export async function boot(retry = false) {
  const view = $("#view");
  if (retry) { draw("", view); opening(true); }
  try {
    await loadData();
  } catch (e) {
    draw(html`<div class="empty" ?data-volta=${e.semRede}>${emptyMark()}<h2>${e.semRede ? e.curto : "Não consegui abrir o inventário"}</h2>${e.semRede ? "" : html`<p>${e.message}</p>`}<div class="acts"><button type="button" class="btn" data-act="retry">${ic("refresh")}Tentar de novo</button></div></div>`, view);
    return;
  } finally {
    opening(false);
  }
  if (DIALOG) { openNewDialog(); return; } // Só a janela de cadastro, sem a tela atrás
  confReturn();
  onRoute();
  loadVoice();
}
